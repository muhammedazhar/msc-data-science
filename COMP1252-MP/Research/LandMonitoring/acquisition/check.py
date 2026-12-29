"""Verify the published replay using only its local outputs and the original worksheet."""
import argparse
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def audit(folder):
    """Recount pair availability independently of the decision code."""
    def load(name):
        return json.loads((folder / (name + ".json")).read_bytes())

    if load("errors") or load("metadata")["incomplete"]:
        raise ValueError("Incomplete acquisition")
    baseline = load("baseline")
    inventory, samples = load("inventory"), load("measurements")
    with (HERE.parent / "quality/desk.csv").open() as file:
        desk = {(r["box"], r["deadline"]): r["comparable"] == "yes" for r in csv.DictReader(file)}
    receipts = load("receipts")
    headers = {r["request"]["url"]: stamp(r["modified"]) for r in receipts.values()
               if r["request"]["range"] == [0, 65535] and r["modified"]}
    rows = load("decisions")
    ready, late, optical = 0, 0, 0
    for row in rows:
        box, day = row["box"], row["deadline"]
        if row["optical_eligible"] != desk.pop((box, day)):
            raise ValueError("Changed original optical decision")
        deadline = stamp(day + "T23:59:59Z")
        scene_sets = [items for key, items in inventory.items()
                      if key.startswith(box + "/") and key.split("/")[1] <= day <= key.split("/")[2]]
        scenes, = scene_sets
        times = []
        for a, b in combinations(sorted(scenes, key=lambda s: stamp(s["sensed"])), 2):
            if (a["pass_id"] == b["pass_id"] or a["sensed"][:10] == b["sensed"][:10]
                    or not deadline - timedelta(days=7) <= stamp(b["sensed"]) <= deadline
                    or any(a[key] != b[key] for key in ["direction", "orbit", "platform"])):
                continue
            available = []
            for scene in (a, b):
                measured = samples[box + "/" + scene["id"]]
                if not all(measured["values"][region]["pixels"] >= 9 for region in ["target", "reference"]):
                    raise ValueError("Incomplete radar sample")
                available.extend(headers[scene[channel]] for channel in ("vv", "vh"))
                if scene.get("received"):
                    available.append(stamp(scene["received"]))
            times.append(max(available))
        earliest = min(times) if times else None
        if (stamp(row["earliest_pair_time"]) if row["earliest_pair_time"] else None) != earliest:
            raise ValueError("Radar availability disagrees with receipts")
        eligible = bool(earliest and earliest <= deadline)
        if eligible != bool(row["radar_pair"]):
            raise ValueError("Incorrect deadline filter")
        ready += eligible
        late += bool(earliest and earliest > deadline)
        if row["optical_series"]:
            for item in row["optical_series"]:
                sample = samples[box + "/" + item]
                if max(stamp(sample["received"]), headers[sample["nir"]], headers[sample["red"]]) > deadline:
                    raise ValueError("Late optical measurement")
            optical += 1
    counts = dict(assessments=len(rows), optical_measured=optical, radar_on_time=ready,
                  radar_late_only=late, decisions_changed=sum(r["original"] != r["assisted"] for r in rows))
    summary = load("summary")
    if desk or any(summary[k] != v for k, v in counts.items()) or baseline["box_deadlines"] != len(rows):
        raise ValueError("Incomplete roster or inconsistent summary")
    names = ["baseline", "decisions", "inventory", "measurements", "context", "summary", "masks"]
    return dict(counts=counts, sha256={k: sha256((folder / (k + ".json")).read_bytes()).hexdigest()
                                       for k in names})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    result = audit(parser.parse_args().folder)
    if result != json.loads((HERE / "snapshot.json").read_bytes()):
        raise SystemExit("This run differs from the archived comparison. Review source and output versions.")
    print("Verified the published replay", result["counts"])
