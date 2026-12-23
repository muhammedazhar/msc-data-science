"""Local annotation revisions and the irreversible transition to a blind scoring set."""

from contextlib import contextmanager
import hashlib
import sqlite3

from prepare_cloud_review import SIZE, data, require

PIXELS = SIZE*SIZE
UNCERTAIN, EMPTY = 99, 255
CLASSES = ("clear", "thick", "thin", "shadow")
CODES = bytes((0, 1, 2, 3, UNCERTAIN, EMPTY))
BLANK = bytes([EMPTY])*PIXELS


class Conflict(Exception):
    """A second tab, a reviewed scene or a frozen packet prevented a write."""


def summary(mask):
    require(len(mask) == PIXELS and not mask.translate(None, CODES), "Invalid annotation")
    return PIXELS-mask.count(EMPTY), mask.count(UNCERTAIN)


class Labels:
    def __init__(self, root, rows, packet_id):
        self.path = root / "annotations.sqlite3"
        self.ids = [r["id"] for r in rows]
        self.packet_id = packet_id
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS packet (id TEXT PRIMARY KEY, frozen TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS labels (
                scene TEXT PRIMARY KEY, version INTEGER, reviewed INTEGER,
                labelled INTEGER, uncertain INTEGER, mask BLOB)""")
            if db.execute("SELECT COUNT(*) FROM packet").fetchone()[0] == 0:
                db.execute("INSERT INTO packet VALUES (?, NULL)", (packet_id,))
                db.executemany("INSERT INTO labels VALUES (?, 0, 0, 0, 0, ?)",
                               ((key, BLANK) for key in self.ids))
            require(db.execute("SELECT id FROM packet").fetchall() == [(packet_id,)]
                    and db.execute("SELECT scene FROM labels ORDER BY rowid").fetchall()
                    == [(key,) for key in self.ids], "Annotation database belongs to a different packet")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    @staticmethod
    def status(db):
        frozen, = db.execute("SELECT frozen FROM packet").fetchone()
        records = {scene: dict(version=v, reviewed=bool(done), labelled=n, uncertain=u)
                   for scene, v, done, n, u in db.execute(
                       "SELECT scene, version, reviewed, labelled, uncertain FROM labels")}
        return dict(labels=records, digest=data.object_hash(records), frozen=frozen)

    def state(self):
        with self.connect() as db:
            return self.status(db)

    def get(self, key):
        require(key in self.ids, "Unknown observation")
        with self.connect() as db:
            return db.execute("SELECT version, reviewed, mask FROM labels WHERE scene=?", (key,)).fetchone()

    def save(self, key, version, mask, reviewed):
        require(key in self.ids, "Unknown observation")
        n, u = summary(mask)
        require(not reviewed or n == PIXELS, "Finish labelling every pixel or mark it uncertain")
        with self.connect() as db:
            current, done, old = db.execute(
                "SELECT version, reviewed, mask FROM labels WHERE scene=?", (key,)).fetchone()
            if db.execute("SELECT frozen FROM packet").fetchone()[0]:
                raise Conflict("The packet is locked for scoring")
            if current != version:
                raise Conflict("A newer revision exists. Reload before editing this observation.")
            if done and (reviewed or old != mask):
                raise Conflict("Reopen the observation before editing it")
            db.execute("UPDATE labels SET version=?, reviewed=?, labelled=?, uncertain=?, mask=? WHERE scene=?",
                       (version+1, int(reviewed), n, u, mask, key))
            return self.status(db)

    def fingerprint(self, masks):
        hashes = {k: hashlib.sha256(v).hexdigest() for k, v in masks.items()}
        return data.object_hash([self.packet_id, hashes])

    def freeze(self, digest):
        with self.connect() as db:
            state = self.status(db)
            if state["frozen"] or digest != state["digest"]:
                raise Conflict("Review status has changed. Reload and check the labels.")
            masks = dict(db.execute("SELECT scene, mask FROM labels WHERE reviewed=1"))
            require(len(masks) == len(self.ids) and all(summary(m)[0] == PIXELS for m in masks.values()),
                    "Review every observation before locking")
            require(any(m.count(UNCERTAIN) < PIXELS for m in masks.values()), "No scorable pixels")
            frozen = self.fingerprint(masks)
            db.execute("UPDATE packet SET frozen=?", (frozen,))
            return frozen

    def snapshot(self, require_frozen=False):
        with self.connect() as db:
            state = self.status(db)
            masks = dict(db.execute("SELECT scene, mask FROM labels"))
            if require_frozen and not state["frozen"]:
                raise Conflict("Predictions stay hidden until the whole packet is locked")
            if state["frozen"]:
                require(self.fingerprint(masks) == state["frozen"], "Locked labels changed")
            return state, masks
