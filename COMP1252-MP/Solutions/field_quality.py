"""Screen the visibility of a land patch and a reference on native 20 m SCL grids."""
from collections import defaultdict
from datetime import datetime, timedelta
import re

import numpy as np


def utc(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", value):
        raise ValueError("Use an explicit UTC timestamp such as 2025-07-28T12:00:00Z")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def blocks(mask):
    """Centres of complete 3 by 3 blocks. False padding also excludes field edges."""
    h, w = mask.shape
    padded = np.pad(mask, 1, constant_values=False)
    result = np.ones_like(mask)
    for row in range(3):
        for col in range(3):
            result &= padded[row:row+h, col:col+w]
    return result


def group_passes(scenes, deadline):
    groups = defaultdict(list)
    identity = {}
    for scene in scenes:
        key = scene["pass_id"]
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", key):
            raise ValueError("Use a stable acquisition identity, excluding tile and revision")
        sensed, received = utc(scene["sensed"]), utc(scene["received"])
        if received < sensed:
            raise ValueError("A file cannot arrive before acquisition")
        if received > deadline:
            continue
        if identity.setdefault(sensed, key) != key:
            raise ValueError("Conflicting pass identifiers for the same sensing time")
        groups[key].append((sensed, scene["scl"]))
    passes = []
    for key, members in groups.items():
        times = [t for t, _ in members]
        if max(times) - min(times) > timedelta(minutes=5):
            raise ValueError("One pass identifier spans incompatible sensing times")
        # A repeated or overlapping tile can supply coverage but cannot create a new look.
        merged = np.zeros_like(members[0][1])
        conflict = np.zeros_like(merged, dtype=bool)
        shadow_seen = np.zeros_like(merged, dtype=bool)
        for _, data in members:
            shadow_seen |= data == 3
            conflict |= (merged != 0) & (data != 0) & (merged != data)
            take = (merged == 0) & (data != 0)
            merged[take] = data[take]
        merged[conflict] = 0
        passes.append((max(times), key, merged, conflict, len(members), shadow_seen & conflict))
    return sorted(passes, key=lambda record: record[:2])


def select_support(looks, deadline):
    """Require the latest pass and two earlier distinct days on the same two blocks."""
    if not looks:
        return []
    last = looks[-1]
    if deadline - last[0] > timedelta(days=7) or not last[2].any() or not last[3].any():
        return []
    recent = [x for x in looks[:-1] if deadline - x[0] <= timedelta(days=14)
              and x[0].date() < last[0].date() and x[2].any() and x[3].any()]
    for i in range(len(recent) - 1, 0, -1):
        second = recent[i]
        patch, ref = second[2] & last[2], second[3] & last[3]
        if not patch.any() or not ref.any():
            continue
        for first in reversed(recent[:i]):
            if first[0].date() < second[0].date() and (patch & first[2]).any() and (ref & first[3]).any():
                return [first, second, last]
    return []


def screen(field, target, reference, scenes, as_of):
    """Return JSON-safe evidence. The unit of observation is a pass, never a file."""
    deadline = utc(as_of)
    if field.ndim != 2 or not 1 <= max(field.shape) <= 512 or min(field.shape) == 0:
        raise ValueError("Use a non-empty grid up to 512 by 512")
    if any(a.dtype != bool or a.shape != field.shape for a in (field, target, reference)):
        raise ValueError("All three regions must be aligned Boolean masks")
    if (target & reference).any() or ((target | reference) & ~field).any():
        raise ValueError("Use separate target and reference areas inside the field")
    if len(scenes) > 64:
        raise ValueError("At most 64 local SCL files per field")
    for scene in scenes:
        data = scene["scl"]
        if data.dtype != np.uint8 or data.shape != field.shape or (data > 11).any():
            raise ValueError("Use aligned uint8 classifications in the range 0 to 11")

    inside = blocks(field)
    patch, control = target & inside, reference & inside
    shape_ok = bool(blocks(patch).any() and blocks(control).any())
    passes = group_passes(scenes, deadline)
    history, looks, flags = [], [], []
    last_clear = None
    for stamp, key, scl, conflict, count, disputed_shadow in passes:
        # Class 2 cast shadow and class 7 unclassified are not cloud-shadow class 3.
        usable = inside & ((scl == 4) | (scl == 5))
        patch_centres = blocks(usable & patch)
        control_centres = blocks(usable & control)
        if patch_centres.any():
            last_clear = stamp
        shadow = scl == 3
        history.append(dict(date=stamp.date().isoformat(), sensed=stamp.isoformat(),
                            pass_id=key, files=count, usable=int(usable.sum()),
                            clear=bool(patch_centres.any()), reference_clear=bool(control_centres.any()),
                            target_shadow=int((shadow & patch).sum()),
                            reference_shadow=int((shadow & control).sum()),
                            disputed_target_shadow=int((disputed_shadow & patch).sum()),
                            disputed_reference_shadow=int((disputed_shadow & control).sum()),
                            conflicting=int((conflict & inside).sum()),
                            target_cloud=int((np.isin(scl, [8, 9, 10]) & patch).sum())))
        looks.append((stamp, usable, patch_centres, control_centres))

    chosen = select_support(looks, deadline)
    shared = int((chosen[0][1] & chosen[1][1] & chosen[2][1]).sum()) if chosen else 0
    latest = history[-1] if history else {}
    age = (deadline - last_clear).days if last_clear else None
    included = sum(row["files"] for row in history)
    dates = len({row["date"] for row in history})
    if included < len(scenes):
        flags.append(f"{len(scenes)-included} file(s) unavailable by the deadline were excluded.")
    if included > len(passes):
        flags.append("Multiple files share an acquisition. Overlap adds no independent view.")
    if len(passes) > dates:
        flags.append("Separate passes on the same UTC day count as one date for persistence.")
    if any(row["conflicting"] for row in history):
        flags.append("Disagreeing overlap cells were treated as unknown.")
    for row in history:
        affected = row["disputed_target_shadow"] + row["disputed_reference_shadow"]
        if affected:
            flags.append(f"{row['date']} at {row['sensed'][11:16]} UTC · Cloud shadow disputed "
                         f"on {row['disputed_target_shadow']} target and "
                         f"{row['disputed_reference_shadow']} reference cells.")
    if latest.get("target_shadow"):
        flags.append("Cloud shadow affects the latest target. Check the remaining usable area.")
    if latest.get("reference_shadow"):
        flags.append("Cloud shadow affects the latest reference. Check the remaining usable area.")
    stale = bool(last_clear and deadline - last_clear > timedelta(days=7))
    if not shape_ok:
        status = "Unsupported shape"
        flags.append("After edge removal, both regions need a separate complete 3 × 3 block.")
    elif not history:
        status = "No observations available"
    elif not latest["clear"]:
        status = "Target unavailable"
    elif not latest["reference_clear"]:
        status = "Reference unavailable"
    elif stale:
        status = "Latest observation is too old"
    elif not chosen:
        status = "Insufficient common evidence"
    else:
        status = "Three comparable dates"
    if stale:
        flags.append("The last clear target is more than seven days old.")
    if shape_ok and not chosen:
        flags.append("No valid three-date comparison by the deadline. A gap is not an all-clear.")
    return dict(field_pixels=int(field.sum()), interior_pixels=int(inside.sum()),
                target_pixels=int(patch.sum()), reference_pixels=int(control.sum()),
                shared_pixels=shared, shape_ok=shape_ok, files=included, passes=len(passes),
                dates=dates, shadow_target=latest.get("target_shadow", 0),
                shadow_reference=latest.get("reference_shadow", 0),
                last_clear=last_clear.date().isoformat() if last_clear else None,
                age_days=age, stale=stale, comparable=bool(chosen),
                comparison_dates=[x[0].date().isoformat() for x in chosen],
                history=history, status=status, flags=flags)
