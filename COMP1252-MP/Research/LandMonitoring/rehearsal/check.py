"""Recount the recorded East Anglia decisions offline. No inference or field data."""
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
CASES = [f"{role}{n}" for role in "FLP" for n in range(1, 5)]
FINAL = {"A": "sheet", "B": "sheet", "C": "manual"}
VISITS = {"V1", "V2"}
ALLOCATIONS = VISITS | {"S"}


def read_plans():
    # Check both the participant and facilitator rosters against the captured replies.
    guide = (HERE.parent / "09-rehearsal.md").read_text(encoding="utf-8")
    ids = [line.split("|")[1].strip() for line in guide.splitlines() if line.startswith("| ")]
    assert [case for case in ids if case in CASES] == CASES * 2
    plans = {}
    with (HERE / "allocations.csv").open(encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle)
        assert rows.fieldnames == ["reader", "stage", *CASES]
        for row in rows:
            key = row.pop("reader"), row.pop("stage")
            assert key not in plans and list(row) == CASES, key
            for case, code in row.items():
                allowed = {"D", "H", "S"} if case.startswith("P") else VISITS | {"D", "H", "W"}
                assert code in allowed, (key, case, code)
            # In this run all discretionary slots and the one survey pot were allocated.
            for role in "FL":
                slots = [row[c] for c in CASES if c[0] == role and row[c] in VISITS]
                assert sorted(slots) == ["V1", "V2"], (key, role, slots)
            assert list(row.values()).count("S") == 1, key
            plans[key] = row
    expected = {(reader, stage) for reader in FINAL for stage in ("initial", "ordinary", FINAL[reader])}
    assert set(plans) == expected
    return plans


def allocation(plan):
    """Compare the two ranked visits per private role and the public survey selection."""
    return {(case[0], code): case for case, code in plan.items() if code in ALLOCATIONS}


def changes(before, after):
    """Return cases gaining or losing a resource. A priority change alone is separate."""
    return [case for case in CASES if (before[case] in ALLOCATIONS) != (after[case] in ALLOCATIONS)]


def recount():
    plans = read_plans()
    manual = plans["C", "manual"]
    for reader, method in FINAL.items():
        initial = plans[reader, "initial"]
        ordinary = plans[reader, "ordinary"]
        result = plans[reader, method]
        old = allocation(ordinary)
        new = allocation(result)
        moves = [(old[key], new[key]) for key in sorted(old) if old[key] != new[key]]
        matched = sum(new[key] == allocation(manual)[key] for key in new)
        assert changes(initial, ordinary) == ["F1", "F2"]
        assert changes(ordinary, result) == ["F2", "F3"]
        assert moves == [("F2", "F3")] and matched == 5
        for plan in (ordinary, result):
            assert (plan["L2"], plan["L4"], plan["P3"], plan["P4"]) == ("H", "W", "H", "S")
        print(reader, method, "changed resource status", changes(ordinary, result),
              "ranked moves", moves, "matched manual", matched, "of", len(new))
    # A chose a desk follow-up where B and C explicitly held the case.
    assert [plans[key, FINAL[key]]["F2"] for key in FINAL] == ["D", "H", "H"]


def capacity():
    """Planning example only. These minutes were never measured."""
    discretionary = 120 - 80 - 5 - 10  # Protected duties, common planning, rotating check.
    slots = [max(0, discretionary - reading) // 10 for reading in (0, 5, 6, 15)]
    assert slots == [2, 2, 1, 1]
    print("Optional checks with 0, 5, 6 or 15 extra minutes on the round", slots)


if __name__ == "__main__":
    recount()
    capacity()
