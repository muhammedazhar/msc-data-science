"""Rebuild the *original* artificial boxes and score the unchanged decision checks."""
from contextlib import redirect_stdout
from datetime import date
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace

QUALITY = Path(__file__).resolve().parents[1] / "quality"
sys.path.insert(0, str(QUALITY))
from benchmark import ROSTER, score, table
from prepare import PROBES, box, prepare
from land_sources.optical import bands


def sheets(client, folder, local=None):
    # Always regenerate inputs in scratch space. Never edit the original run.
    settings = SimpleNamespace(folder=folder, download=False)
    for month, name, days in [(7, "july", (21, 28)), (4, "april", (7, 14))]:
        for row in table(QUALITY / (name + ".csv")):
            filename = row["item"] + ".tif"
            if local:
                path = local / filename
                if path.stat().st_size > 8 * 2**20:
                    raise ValueError("Invalid pinned mask size")
                data = path.read_bytes()
            else:
                data = client.get(bands(filename)["scl"])
            if sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("Changed classification file " + filename)
            (folder / filename).write_bytes(data)
        with redirect_stdout(StringIO()):
            prepare(settings, month, name, days)
    for key in ROSTER:
        spec = json.loads((folder / f"{key}.json").read_bytes())
        for case, probe in zip(spec["cases"], PROBES):
            case["probe"] = probe
        yield key, spec, date(2025, 7, 15) if key.startswith("july") else date(2025, 4, 1)


def baseline(reports):
    from field_quality_demo import example

    values = score(reports, example())
    if not all(n == 12 for n in values["checks_matched"].values()):
        raise ValueError("Stop and investigate disagreement with the original desk worksheet")
    return values


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Write the artificial EA1 discovery example locally")
    parser.add_argument("--example", type=Path, required=True)
    path = parser.parse_args().example
    path.parent.mkdir(parents=True, exist_ok=True)
    case = box(1, *PROBES[0], [])
    del case["scenes"]
    case["probe"] = PROBES[0]
    spec = dict(title="East Anglia · public test box", as_of="2025-04-07T23:59:59Z",
                source="Contains modified Copernicus Sentinel data 2025. Artificial boundary.",
                cases=[case])
    with path.open("x", encoding="utf-8") as handle:
        json.dump(spec, handle, indent=2)
        handle.write("\n")
