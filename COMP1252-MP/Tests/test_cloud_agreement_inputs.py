"""Exercise the comparison gate and both label fingerprints on disposable packets."""

from collections import Counter
from contextlib import contextmanager
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Solutions"))
import cloud_agreement_inputs as inputs
from cloud_review_db import Conflict, Labels, PIXELS
from prepare_cloud_review import MODES, SIZE, data, folder


def make_inputs(root, rows):
    hashes = {}
    for index in range(8):
        batch = folder(root, index+1)
        batch.mkdir(parents=True)
        files = {}
        for row in rows[index*8:index*8+8]:
            key = row["id"]
            (batch / (key+".npy")).write_bytes(b"fixture")
            files[key+".npy"] = data.digest(batch / (key+".npy"))
            for mode, colour in zip(MODES, ("#667363", "#8c4965", "#4e7c57")):
                name = f"{key}-{mode}.png"
                Image.new("RGB", (SIZE, SIZE), colour).save(batch / name)
                files[name] = data.digest(batch / name)
        hashes.update(files)
        data.json_write(batch / "metadata.json", dict(identity=data.object_hash(rows), files=files))
    return dict(selection=data.object_hash(rows), inputs=data.object_hash(hashes))


def make_reference(reference, rows, config):
    reference.mkdir()
    manifest = dict(version="UA-AI-1", reference="AI only", human_reviewed=False, crs="EPSG:32636",
                    classes=inputs.CODES, resolution_m=10, dimensions=[SIZE, SIZE],
                    selection=config["selection"], input_digest=config["inputs"], records=[], files={})
    totals = Counter()
    archive = reference / "AI-masks.zip"
    with ZipFile(archive, "w") as files:
        for i, row in enumerate(rows):
            mask = bytes([i])*(PIXELS//2) + bytes([99])*(PIXELS//8) + bytes([(i+1)%4])*(3*PIXELS//8)
            counts = {name: mask.count(k) for k, name in inputs.CODES.items()}
            totals.update(counts)
            manifest["records"].append(dict(**row, sha256=inputs.sha256(mask), counts=counts))
            image = Image.frombytes("P", (SIZE, SIZE), mask)
            image.putpalette(list(range(256))*3)
            png = io.BytesIO()
            image.save(png, format="PNG")
            name = row["id"]+".png"
            files.writestr(name, png.getvalue())
            manifest["files"][name] = inputs.sha256(png.getvalue())
        manifest["counts"] = dict(totals)
        data.json_write(reference / "manifest.json", manifest)
        files.write(reference / "manifest.json", "manifest.json")
    labels = [[r["id"], r["sha256"]] for r in manifest["records"]]
    receipt = dict(reference="AI only", observations=len(rows), archive_sha256=data.digest(archive),
                   manifest_sha256=data.digest(reference / "manifest.json"),
                   labels_sha256=data.object_hash(labels), counts=dict(totals))
    data.json_write(reference / "freeze.json", receipt)


@contextmanager
def synthetic_packet(locked=True):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "human"
        reference = Path(temp) / "ai"
        public = Path(temp) / "public.json"
        rows = [dict(id=site+"-"+day.replace("-", ""), site=site, date=day,
                     west=500000, north=5500000, crs="EPSG:32636")
                for site in ("Test-01", "Test-02") for day in ("2018-05-01", "2018-06-01")]
        config = make_inputs(root, rows)
        make_reference(reference, rows, config)
        packet = dict(config=config)
        data.json_write(public, packet)
        data.json_write(root / "packet.json", packet)
        db = Labels(root, rows, data.object_hash(packet))
        for i, row in enumerate(rows):
            mask = bytes([i])*(PIXELS*3//4) + bytes([(i+1)%4])*(PIXELS//4)
            db.save(row["id"], 0, mask, locked or i == 0)
        if locked:
            db.freeze(db.state()["digest"])
        with patch.multiple(inputs, COUNT=len(rows), PACKET=public,
                            AI_RECEIPT=data.digest(reference / "freeze.json")), \
                patch.object(inputs, "verified_rows", return_value=rows):
            yield root, reference, db


class AgreementInputTests(unittest.TestCase):
    def test_locked_masks_in_order_and_no_writes(self):
        with synthetic_packet() as (root, reference, db):
            before = data.digest(db.path)
            rows, human, ai, provenance = inputs.load(root, reference)
            self.assertEqual(list(human), [r["id"] for r in rows])
            self.assertEqual(list(ai), list(human))
            self.assertEqual(human, db.snapshot(require_frozen=True)[1])
            self.assertEqual(ai[db.ids[-1]].count(99), PIXELS//8)
            self.assertEqual(provenance["human_frozen"], inputs.human_lock(root))
            self.assertEqual(provenance["packet"], db.packet_id)
            self.assertEqual(provenance["ai_frozen"], data.json_read(reference / "freeze.json")["labels_sha256"])
            self.assertEqual(data.digest(db.path), before)

    def test_missing_database_is_never_created(self):
        with synthetic_packet() as (root, reference, db):
            db.path.unlink()
            with self.assertRaises(ValueError):
                inputs.load(root, reference)
            self.assertFalse(db.path.exists())

    def test_no_ai_access_before_lock_even_if_reviewed(self):
        with synthetic_packet(locked=False) as (root, reference, db), patch.object(inputs, "ai_masks") as read:
            with self.assertRaisesRegex(Conflict, "1/4"):
                inputs.load(root, reference)
            for key in db.ids[1:]:
                db.save(key, 1, bytes(PIXELS), True)
            with self.assertRaisesRegex(Conflict, "4/4"):
                inputs.human_lock(root)
            with self.assertRaises(Conflict):
                inputs.load(root, reference)
            read.assert_not_called()

    def test_tampered_human_masks_or_status_rejected_before_ai_access(self):
        for change in ("reviewed=0", "labelled=0", "uncertain=1", "mask=zeroblob(65536)", "scene='wrong'"):
            with self.subTest(change=change), synthetic_packet() as (root, reference, db), \
                    patch.object(inputs, "ai_masks") as read:
                with db.connect() as connection:
                    connection.execute("UPDATE labels SET "+change+" WHERE scene=?", (db.ids[0],))
                with self.assertRaises((ValueError, Conflict)):
                    inputs.load(root, reference)
                read.assert_not_called()

    def test_wrong_packet_and_changed_preview_rejected(self):
        with synthetic_packet() as (root, reference, db), patch.object(inputs, "ai_masks") as read:
            packet = root / "packet.json"
            data.json_write(packet, {})
            with self.assertRaisesRegex(ValueError, "packet"):
                inputs.load(root, reference)
            packet.write_bytes(inputs.PACKET.read_bytes())
            (folder(root, 1) / (db.ids[0]+"-rgb.png")).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "batch"):
                inputs.load(root, reference)
            read.assert_not_called()

    def test_ai_files_must_match_frozen_receipt(self):
        with synthetic_packet() as (root, reference, _):
            for name in ("freeze.json", "manifest.json", "AI-masks.zip"):
                path = reference / name
                old = path.read_bytes()
                path.write_bytes(old+b"changed")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "AI reference file changed"):
                    inputs.load(root, reference)
                path.write_bytes(old)

    def test_different_grid_is_rejected_even_with_consistent_ai_receipt(self):
        with synthetic_packet() as (root, reference, _):
            moved = reference.parent / "moved"
            rows = [dict(row, west=row["west"]+10) for row in inputs.verified_rows(root)]
            make_reference(moved, rows, data.json_read(root / "packet.json")["config"])
            with patch.object(inputs, "AI_RECEIPT", data.digest(moved / "freeze.json")), \
                    self.assertRaisesRegex(ValueError, "grid"):
                inputs.load(root, moved)

    def test_ai_pixel_fingerprint_checked_independently_of_archive_hash(self):
        with synthetic_packet() as (root, reference, _):
            path = reference / "freeze.json"
            receipt = data.json_read(path)
            receipt["labels_sha256"] = "incorrect"
            data.json_write(path, receipt)
            with patch.object(inputs, "AI_RECEIPT", data.digest(path)), self.assertRaisesRegex(ValueError, "freeze"):
                inputs.load(root, reference)
