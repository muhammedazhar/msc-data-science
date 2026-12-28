"""Read the two frozen cloud references without opening the app or any model outputs."""

from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
from zipfile import BadZipFile, ZipFile

from cloud_review_db import CLASSES, Conflict, EMPTY, PIXELS, UNCERTAIN, summary
from prepare_cloud_review import DEFAULT, ROOT, SIZE, data, require, verified_rows, verify

REFERENCE = DEFAULT.parent / "ua-ai-reference-v1/reference"
PACKET = ROOT / "Docs/Reviews/CloudReviewV1/packet.json"
AI_RECEIPT = "30db64a8bcb0c3525f779c10e911c2a76ab60732b258f87f3de88345e8a86f44"
COUNT = 64
CODES = {**dict(enumerate(CLASSES)), UNCERTAIN: "uncertain", EMPTY: "unlabelled"}


def sha256(content):
    return hashlib.sha256(content).hexdigest()


@contextmanager
def locked_review(root):
    """Keep the lock check and all subsequent label reads in the same SQLite snapshot."""
    database = (root / "annotations.sqlite3").resolve()
    packet = data.json_read(PACKET)
    identity = data.object_hash(packet)
    try:
        with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            packets = db.execute("SELECT id, frozen FROM packet").fetchall()
            require(len(packets) == 1 and packets[0][0] == identity,
                    "Human annotations belong to another review packet")
            frozen = packets[0][1]
            total, done = db.execute("SELECT COUNT(*), COUNT(CASE WHEN reviewed=1 THEN 1 END) "
                                     "FROM labels").fetchone()
            require(total == COUNT, "Incomplete human review roster")
            if not frozen or done != COUNT:
                raise Conflict(f"{done}/{COUNT} reviewed. The comparison needs a completed, "
                               "locked human review in Cloud Review.")
            require(isinstance(frozen, str) and re.fullmatch("[0-9a-f]{64}", frozen), "Invalid human lock")
            yield db, packet, identity, frozen
    except sqlite3.Error as error:
        raise ValueError("Cannot read the existing Cloud Review database") from error


def human_lock(root=DEFAULT):
    """Cheap launcher preflight. Only load() authenticates the actual masks."""
    with locked_review(Path(root)) as (_, _, _, frozen):
        return frozen


def human_masks(db, rows, identity, frozen):
    masks = {}
    for key, labelled, uncertain, mask in db.execute(
            "SELECT scene, labelled, uncertain, mask FROM labels ORDER BY rowid"):
        require(isinstance(mask, bytes) and summary(mask) == (labelled, uncertain) and labelled == PIXELS,
                "Incomplete human mask or incorrect pixel counts")
        masks[key] = mask
    require(list(masks) == [r["id"] for r in rows], "Human observation order or identifiers changed")
    require(any(mask.count(UNCERTAIN) < PIXELS for mask in masks.values()), "No definite human labels")
    # Match Labels.fingerprint without constructing a writable Labels connection.
    hashes = {key: sha256(mask) for key, mask in masks.items()}
    require(data.object_hash([identity, hashes]) == frozen, "Locked human masks changed")
    return masks


def checked_bytes(path, expected):
    content = path.read_bytes()
    require(sha256(content) == expected, f"AI reference file changed: {path.name}")
    return content


def ai_masks(reference, rows, config):
    from PIL import Image

    receipt = json.loads(checked_bytes(reference / "freeze.json", AI_RECEIPT))
    raw = checked_bytes(reference / "manifest.json", receipt["manifest_sha256"])
    manifest = json.loads(raw)
    require(receipt["reference"] == manifest["reference"] == "AI only"
            and receipt["observations"] == len(manifest["records"]) == len(rows)
            and manifest["human_reviewed"] is False and manifest["version"] == "UA-AI-1"
            and manifest["selection"] == config["selection"] and manifest["input_digest"] == config["inputs"]
            and manifest["resolution_m"] == 10 and manifest["dimensions"] == [SIZE, SIZE]
            and manifest["classes"] == {str(k): v for k, v in CODES.items()},
            "AI reference does not match this review")
    masks, fingerprints, totals = {}, [], Counter()
    archive = checked_bytes(reference / "AI-masks.zip", receipt["archive_sha256"])
    with ZipFile(io.BytesIO(archive)) as files:
        require(files.read("manifest.json") == raw, "Conflicting AI manifests")
        for row, record in zip(rows, manifest["records"]):
            key = row["id"]
            require(all(record[k] == v for k, v in row.items()) and row["crs"] == manifest["crs"],
                    "AI observation or grid changed")
            name = key+".png"
            png = files.read(name)
            require(sha256(png) == manifest["files"][name], "AI mask file changed")
            with Image.open(io.BytesIO(png)) as image:
                require(image.format == "PNG" and image.mode == "P" and image.size == (SIZE, SIZE),
                        "Expected a full-size indexed AI mask")
                mask = image.tobytes()
            require(summary(mask)[0] == PIXELS and sha256(mask) == record["sha256"],
                    "Incomplete or changed AI mask")
            counts = {label: mask.count(code) for code, label in CODES.items()}
            require(counts == record["counts"], "AI pixel counts changed")
            totals.update(counts)
            masks[key] = mask
            fingerprints.append([key, record["sha256"]])
    require(dict(totals) == receipt["counts"] == manifest["counts"]
            and data.object_hash(fingerprints) == receipt["labels_sha256"], "AI freeze mismatch")
    return masks, receipt["labels_sha256"]


def load(root=DEFAULT, reference=REFERENCE):
    """Validate human labels first. Never access AI files before this succeeds."""
    root = Path(root)
    try:
        with locked_review(root) as (db, packet, identity, frozen):
            require(data.json_read(root / "packet.json") == packet, "Review packet changed")
            config = packet["config"]
            rows = verified_rows(root)
            require(data.object_hash(rows) == config["selection"], "Review roster changed")
            human = human_masks(db, rows, identity, frozen)
        require(data.object_hash(verify(root, rows)) == config["inputs"], "Review inputs changed")
        ai, ai_frozen = ai_masks(Path(reference), rows, config)
    except (OSError, KeyError, TypeError, BadZipFile) as error:
        raise ValueError("Missing or invalid review inputs or frozen AI reference") from error
    return rows, human, ai, dict(packet=identity, human_frozen=frozen, ai_frozen=ai_frozen)
