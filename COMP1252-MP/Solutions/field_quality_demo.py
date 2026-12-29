"""Invented grids illustrating the four quality problems from the paper rehearsal."""
import numpy as np


def regions():
    field = np.ones((5, 10), dtype=bool)
    target = np.zeros_like(field)
    target[1:4, 1:4] = True
    reference = np.zeros_like(field)
    reference[1:4, 6:9] = True
    return field, target, reference


def scene(day, grid, key=None):
    return dict(pass_id=key or f"flight-{day}", sensed=f"2025-07-{day:02}T10:00:00Z",
                received=f"2025-07-{day:02}T14:00:00Z", scl=grid.copy())


def grids(row, base):
    field, target, reference = regions()
    clear = np.full(field.shape, 4, dtype=np.uint8)
    if row["id"] == "F2":
        field = np.ones((50, 1), dtype=bool)
        target = np.zeros_like(field)
        target[:25] = True
        reference = ~target
        scenes = [scene(day, np.full(field.shape, 4, np.uint8)) for day in (18, 24, 27)]
    elif row["id"] == "F3":
        cloud = clear.copy()
        cloud[target] = 9
        scenes = [scene(7, clear)] + [scene(day, cloud) for day in (10, 16, 21, 27)]
    elif row["id"] == "F4":
        scenes = [scene(27, clear), scene(27, clear)]
    elif row["id"] == "L3":
        shadow = clear.copy()
        shadow[reference] = 3
        scenes = [scene(21, clear), scene(27, shadow)]
    else:
        raise ValueError("No example for this alias")
    return field, target, reference, scenes


def example():
    from field_round import assess

    cases = [
        dict(id="F1", label="Harvested west block", state="reported"),
        dict(id="F2", label="Narrow strip", group="Farm", slot=2, flexible=True),
        dict(id="F3", label="Low spot", group="Farm", on_route=True, flexible=True),
        dict(id="F4", label="Unexplained patch", group="Farm", slot=1, flexible=True),
        dict(id="L1", label="Opening with uncertain history", group="Landowner", slot=2, state="manual"),
        dict(id="L2", label="Disputed boundary", state="disputed"),
        dict(id="L3", label="Western extension", group="Landowner", slot=1, flexible=True),
        dict(id="L4", label="Superseded finding", state="withdrawn"),
    ]
    return assess(dict(title="East Anglia · paper rehearsal", as_of="2025-07-28T12:00:00Z",
                       source="Fictional inputs for the East Anglia rehearsal. No farm observations.",
                       allow_swap=True, cases=cases), None, loader=grids)
