"""Create a private satellite quality sheet. No network or model calls."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import sys
from time import perf_counter


def describe(q, state):
    if state == "disputed":
        return "hold", "Hold this decision and sharing pending a boundary and permission review."
    if state == "withdrawn":
        return "withdraw", "Trace earlier copies and log unresolved withdrawals. Check authority before reissuing."
    if state == "reported":
        return "keep", "Work reported for this area. Reopen if its dates or extent fail to match."
    if q is None:
        return "keep", "No satellite assessment requested. Keep the independent review."
    if not q["shape_ok"]:
        return "review", "Insufficient interior for this comparison. Keep a human follow-up on the list."
    if q["stale"]:
        return "check_gap", "Consider checking the gap on the normal route. The field condition is unknown."
    if q["comparable"]:
        return "compare", "Check the work diary, crop stage and visible evidence before drawing a conclusion."
    return "review", "Wait on the image conclusion. Keep any independently justified inspection."


def propose(cases, enabled):
    """At most one exchange per private group. A tie needs a human decision."""
    changes = []
    if not enabled:
        return changes
    for group in sorted({c["group"] for c in cases if c["group"]}):
        pool = [c for c in cases if c["group"] == group and c["flexible"]
                and c["quality"] and c["state"] == "open"]
        old = [c for c in pool if c["slot"] and not c["quality"]["shape_ok"]]
        new = [c for c in pool if not c["slot"] and c["on_route"] and c["quality"]["shape_ok"]
               and c["quality"]["stale"] and c["quality"]["history"][-1]["target_cloud"] > 0]
        if len(old) == len(new) == 1:
            outgoing, incoming = old[0], new[0]
            outgoing["proposed_slot"] = None
            incoming["proposed_slot"] = outgoing["slot"]
            changes.append(f"{group} · Consider {incoming['id']} in place of {outgoing['id']} "
                           f"in slot {outgoing['slot']}. Revisit the displaced field at the next review.")
    return changes


def available(row, deadline):
    """Exclude late deliveries before opening files or choosing a grid."""
    from field_quality import utc

    items = row.get("scenes")
    if not isinstance(items, list) or not 1 <= len(items) <= 64:
        raise ValueError("Supply 1 to 64 scene records per open case")
    chosen = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"path", "pass_id", "sensed", "received"}:
            raise ValueError("Each file needs its path, pass_id, sensed and received timestamps")
        received = utc(item["received"])
        if received < utc(item["sensed"]):
            raise ValueError("A file cannot arrive before acquisition")
        if received <= deadline:
            chosen.append(item)
    return dict(row, scenes=chosen), len(items)-len(chosen)


def assess(spec, base, loader=None):
    from field_quality import screen, utc
    from field_quality_input import load_field

    from_disk = loader is None
    loader = loader or load_field
    if not isinstance(spec, dict) or set(spec) - {"as_of", "title", "source", "cases", "allow_swap"}:
        raise ValueError("Unexpected field sheet options")
    deadline = utc(spec.get("as_of"))
    rows = spec.get("cases")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError("Supply 1 to 64 fields per sheet")
    if type(spec.get("allow_swap", False)) is not bool:
        raise ValueError("allow_swap must be true or false")
    title = spec.get("title", "Field observation quality")
    source = spec.get("source", "Local Sentinel-2 Level-2A scene classification")
    if any(not isinstance(x, str) or not 1 <= len(x) <= 500 for x in (title, source)):
        raise ValueError("Supply a short title and source")
    cases, seen, slots = [], set(), set()
    allowed = {"id", "label", "group", "slot", "flexible", "on_route", "state",
               "scenes", "field", "target", "reference"}
    for row in rows:
        if not isinstance(row, dict) or set(row) - allowed:
            raise ValueError("Unexpected case fields")
        name = row.get("id")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}", name) or name in seen:
            raise ValueError("Provide unique short alphanumeric aliases")
        seen.add(name)
        label, group = row.get("label", name), row.get("group", "")
        if any(not isinstance(x, str) or len(x) > 120 for x in (label, group)):
            raise ValueError("Supply short case and group labels")
        slot = row.get("slot")
        if slot is not None:
            if not group or type(slot) is not int or slot < 1 or (group, slot) in slots:
                raise ValueError("Use unique positive slots within a named group")
            slots.add((group, slot))
        if any(type(row.get(k, False)) is not bool for k in ("flexible", "on_route")):
            raise ValueError("Use Boolean visit permissions")
        state = row.get("state", "open")
        if state not in ("open", "reported", "disputed", "withdrawn", "manual"):
            raise ValueError("Unknown case state")
        q = None
        excluded = 0
        if state == "open":
            request, excluded = available(row, deadline) if from_disk else (row, 0)
            if not from_disk or request["scenes"]:
                q = screen(*loader(request, base), as_of=spec["as_of"])
                if excluded:
                    q["flags"].append(f"{excluded} late file(s) excluded before reading.")
        action, reason = describe(q, state)
        if state == "open" and q is None:
            action, reason = "review", "No file available by the deadline. Keep the authorised plan."
        proposed = None if state in ("disputed", "withdrawn") else slot
        cases.append(dict(id=name, label=label, group=group, slot=slot, proposed_slot=proposed,
                          excluded_late=excluded,
                          flexible=row.get("flexible", False), on_route=row.get("on_route", False),
                          state=state, quality=q, action=action, reason=reason))
    changes = propose(cases, spec.get("allow_swap", False))
    return dict(title=title, source=source, as_of=spec["as_of"], cases=cases, changes=changes)


def save_report(report, output):
    from field_quality_report import render_report

    (output / "evidence.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (output / "index.html").write_text(render_report(report), encoding="utf-8")
    columns = ["field_pixels", "interior_pixels", "shared_pixels", "last_clear", "age_days",
               "files", "passes", "dates", "shadow_target", "shadow_reference", "comparable", "status"]
    with (output / "checks.csv").open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "action", "slot", "proposed_slot", *columns])
        for case in report["cases"]:
            writer.writerow([case[k] for k in ("id", "action", "slot", "proposed_slot")] +
                            [(case["quality"] or {}).get(k) for k in columns])


def write_metadata(output, details):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    details["worker_high_water_rss_mib"] = round(rss / (2**20 if sys.platform == "darwin" else 1024), 2)
    (output / "metadata.json").write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")


def main():
    from validate_sample import run_guarded
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="Local JSON file with fields and SCL paths")
    mode.add_argument("--demo", action="store_true", help="Use fictional aligned arrays only")
    parser.add_argument("--output", type=Path, required=True, help="A new private output directory")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.max_seconds, args.max_rss_mib, args.min_available_gib = 180, 512, 1.5
    if not args.worker_output:
        run_guarded(args, script_path=__file__, operation="field-quality", gdal_cache_mib=8, warp_memory_mib=0)
        return
    os.nice(10)
    start = perf_counter()
    if args.demo:
        from field_quality_demo import example
        report = example()
        metadata = {"mode": "fictional"}
    else:
        if args.input.suffix.lower() != ".json" or not args.input.is_file() or args.input.stat().st_size > 2**20:
            raise ValueError("Use a local JSON input no larger than 1 MiB")
        raw = args.input.read_bytes()
        report = assess(json.loads(raw), args.input.resolve().parent)
        metadata = {"mode": "local", "input_sha256": sha256(raw).hexdigest()}
    metadata["assessment_seconds"] = round(perf_counter() - start, 6)
    save_report(report, args.worker_output)
    write_metadata(args.worker_output, metadata)


if __name__ == "__main__":
    main()
