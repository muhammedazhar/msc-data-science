"""Orchestrate source adapters independently of the acquisition CLI and scoring."""
from . import optical
from .boundaries import fields
from .catalogues import hls, landsat
from .hydrology import rainfall, river
from .land import crops, ground, terrain
from .radar import radar
from .review import radar_pairs, review
from .windows import measure
from .woodland import woodland

PERIOD = {"rainfall": rainfall, "river": river, "landsat": landsat, "hls": hls}
CONTEXT = {**PERIOD, "terrain": terrain, "crops": crops,
           "ground": ground, "fields": fields, "woodland": woodland}
SOURCES = ("radar", "optical", *CONTEXT)


class Acquisition:
    def __init__(self, client, sources, *, direct_radar=False):
        self.client, self.sources = client, sources
        self.direct_radar = direct_radar
        self.radar_issues = []
        self.errors = []
        self.context = {}
        self.candidates = {}
        self.samples = {}

    def attempt(self, source, key, function, *args):
        try:
            return function(*args)
        except (OSError, ValueError) as error:
            message = str(error)[:160]
            issues = self.radar_issues if self.direct_radar and source in ("grd", "rtc", "uk_direct") else self.errors
            issues.append(dict(source=source, key=key, error=message))
            print(source, key, message, flush=True)
            return None

    def observations(self, kind, case, scenes):
        results = []
        for scene in scenes:
            key = f"{case['id']}/{scene['id']}"
            if key not in self.samples:
                sample = self.attempt(kind, key, measure, self.client, case, scene, kind)
                self.samples[key] = {**scene, **(sample or {})}
            results.append(self.samples[key])
        return results

    def assess(self, case, evaluated, start, end, deadline, *, cutoff=None):
        key = f"{case['id']}/{start}/{end}"
        print(key, deadline.date(), flush=True)
        radar_data, optical_data = [], []
        if evaluated["state"] == "open":
            point = (self.client, *case["probe"])
            for name, source in CONTEXT.items():
                if name not in self.sources:
                    continue
                daily = name in PERIOD
                ref = (key if daily else case["id"]) + "/" + name
                if ref not in self.context:
                    args = (*point, start, end) if daily else point
                    self.context[ref] = self.attempt(name, ref, source, *args)
            radar_ok = "radar" in self.sources and evaluated["quality"] and evaluated["quality"]["shape_ok"]
            if radar_ok and not self.direct_radar:
                if key not in self.candidates:
                    self.candidates[key] = self.attempt("radar", key, radar, *point, start, end)
                pairs = radar_pairs(self.candidates[key] or [], start, deadline)
                scenes = {s["id"]: s for pair in pairs for s in pair}
                radar_data = self.observations("radar", case, scenes.values())
            if "optical" in self.sources:
                scenes = self.attempt("optical", key, optical.scenes, case["scenes"],
                                      evaluated["quality"], deadline)
                optical_data = self.observations("optical", case, scenes or [])
            if radar_ok and self.direct_radar:
                from .radar_chain import assess
                result = assess(self, case, evaluated, optical_data, start, end, deadline, cutoff or deadline)
                return dict(box=case["id"], deadline=deadline.date().isoformat(), **result)
        return dict(box=case["id"], deadline=deadline.date().isoformat(),
                    **({"radar_source": None} if self.direct_radar else {}),
                    **review(evaluated, radar_data, optical_data, start, deadline))
