"""Time gates and review options. This module has no network or file access."""
from datetime import timedelta
from itertools import combinations

from field_quality import utc


def radar_pairs(scenes, start, deadline):
    """Never mix spacecraft, orbits or directions, or count a slice twice."""
    rows = sorted((r for r in scenes if start <= utc(r["sensed"]).date()
                   and utc(r["sensed"]) <= deadline), key=lambda r: (utc(r["sensed"]), r["id"]))
    pairs = []
    for a, b in combinations(rows, 2):
        if (a["pass_id"] == b["pass_id"] or a["sensed"][:10] == b["sensed"][:10]
                or deadline - utc(b["sensed"]) > timedelta(days=7)
                or any(a[k] != b[k] for k in ("platform", "orbit", "direction"))):
            continue
        pairs.append((a, b))
    return sorted(pairs, key=lambda p: tuple((utc(r["sensed"]), r["id"]) for r in reversed(p)),
                  reverse=True)


def available(scene, deadline, lag=0):
    if not scene.get("values") or len(scene.get("modified", [])) != 2:
        return False
    times = scene["modified"] + ([scene["received"]] if scene.get("received") else [])
    if not all(times):
        return False
    stamps = [utc(t) for t in times]
    return utc(scene["sensed"]) <= min(stamps) and max(stamps) + timedelta(days=lag) <= deadline


def review(case, radar, optical, start, deadline):
    q = case["quality"]
    action = case["action"]
    result = dict(original=action, assisted=action, radar_pair=[], optical_series=[],
                  radar_after_delay=False, earliest_pair_time=None,
                  optical_eligible=bool(q and q["comparable"]))
    if not q or not q["shape_ok"] or case["state"] != "open":
        return result
    # Post-hoc diagnostic only. Freeze the sensing window and ask when either
    # pair could first have been read. This cannot change the as-of action.
    measured = [r for r in radar if r.get("values") and all(r["modified"])]
    times = [max(utc(t) for r in pair for t in [*r["modified"], r["received"]] if t)
             for pair in radar_pairs(measured, start, deadline)]
    if times:
        result["earliest_pair_time"] = min(times).isoformat().replace("+00:00", "Z")
    for lag in (0, 1):
        eligible = [r for r in radar if available(r, deadline, lag)]
        pairs = radar_pairs(eligible, start, deadline)
        if lag:
            result["radar_after_delay"] = bool(pairs)
        elif pairs:
            result["radar_pair"] = [s["id"] for s in pairs[0]]
            if action == "review":
                result["assisted"] = "review_radar"
    if q["comparable"]:
        series = []
        for day in q["comparison_dates"]:
            # The existing test boxes always have a single complete 3 x 3 block per region.
            choices = [h for h in q["history"] if h["date"] == day and h["clear"] and h["reference_clear"]]
            match = [r for r in optical if r["pass_id"] == choices[-1]["pass_id"]
                     and available(r, deadline)]
            if len(match) != 1:
                break
            series.append(match[0]["id"])
        if len(series) == 3:
            result["optical_series"] = series
    return result
