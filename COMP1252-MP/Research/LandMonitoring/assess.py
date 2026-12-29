"""Recheck published counts, illustrative choices and synthetic costs. Standard library only."""
from collections import Counter
import csv
from itertools import product
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Judgements for discovery only, in the order reference, channel, inclusion.
RATINGS = {
    "East Anglia": (4, 3, 2),
    "Maharashtra": (2, 3, 4),
    "Mato Grosso": (2, 3, 2),
    "Western Ukraine": (1, 2, 3),
}


def shortlist():
    with (HERE / "catalogue-summary.csv").open(encoding="utf-8") as handle:
        data = list(csv.DictReader(handle))
    def scores(weights, policy="low", ratings=RATINGS):
        result = {}
        for name, marks in ratings.items():
            rows = [r for r in data if r["region"] == name]
            rate = sum(int(r[policy + "_pairs"]) for r in rows) / sum(int(r["windows"]) for r in rows)
            result[name] = sum(w*m for w, m in zip(weights, (*marks, 4*rate))) / 4
        return result
    default = (40, 25, 15, 20)
    for weights, rule in [(default, "low"), (default, "loose"), (default, "strict"),
                          ((25, 25, 25, 25), "low"), ((20, 20, 45, 15), "low")]:
        print(weights, rule, {k: round(v, 1) for k, v in scores(weights, rule).items()})
    for region, mark in [("East Anglia", 3), ("East Anglia", 2),
                         ("Maharashtra", 3), ("Mato Grosso", 4)]:
        alternatives = {**RATINGS, region: (mark, *RATINGS[region][1:])}
        print(region, "reference", mark, round(scores(default, ratings=alternatives)[region], 1))
    for rule in ("low", "strict", "loose"):
        winners = Counter()
        for weights in product(range(10, 55, 5), repeat=4):
            if sum(weights) == 100:
                table = scores(weights, rule)
                best = [k for k, v in table.items() if abs(v-max(table.values())) < 1e-9]
                winners[" + ".join(best)] += 1
        print(rule, sum(winners.values()), winners)


def quality():
    path = HERE.parents[1] / "Docs/Reviews/UkraineCloudsV1/observations.csv"
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    crops = [r for r in rows if r["region"] == "crop"]
    assert len(crops) == len({(r["site"], r["date"]) for r in crops}) == 149
    def both(row):
        return int(row["qa_flagged"]) == 0, int(row["v2_clear"]) == int(row["pixels"])
    counts = Counter(map(both, crops))
    assert [counts[key] for key in product((True, False), repeat=2)] == [90, 11, 1, 47]
    print("Whole crops", counts)
    contexts = [r for r in rows if r["region"] in ("anchor_context", "control_context")]
    assert len(contexts) == 26 and {r["site"] for r in contexts} == {"site-09"}
    pairs = Counter()
    for day in sorted({r["date"] for r in contexts}):
        scans = [r for r in contexts if r["date"] == day]
        assert len(scans) == len({r["region"] for r in scans}) == 2
        pairs[tuple(all(v) for v in zip(*map(both, scans)))] += 1
    assert pairs == {(True, True): 7, (False, False): 6}
    print("Paired contexts", pairs)


def policy():
    strata = [(1200, 200, 100), (6800, 300, 30), (2000, 150, 30)]
    area = sum(a for a, n, y in strata)
    estimate = variance = 0
    for a, n, y in strata:
        p = y/n
        estimate += a*p
        variance += (a/area)**2 * (1-n/(100*a)) * p*(1-p)/(n-1)
    half = area * 1.96 * sqrt(variance)
    assert estimate == 1680 and round(half) == 277
    print("Policy example", estimate, variance, estimate-half, estimate+half)


def economics():
    # All values are hypotheses, GBP, per group per four-week cycle.
    for minutes in (5, 15, 30):
        direct = (40 * minutes / 60 + 4) * 30 + 45
        price = 600
        margin = price - direct
        print("Review minutes, direct cost, contribution, price for 40% gross margin",
              minutes, round(direct), round(margin), round(direct/0.6, 2))
    for prior in (0.01, 0.05, 0.15):
        useful = 1000 * prior * 0.8
        false = 1000 * (1-prior) * 0.05
        print("Prior, expected useful flags, false flags and precision",
              prior, useful, false, round(useful/(useful+false), 4))
    print("Illustrative cluster sample", 1.96**2 * 0.7 * 0.3 / 0.1**2, 1 + (5-1)*0.1)
    operating = 2 * ((40 * 15 / 60 + 4) * 30 + 45)
    for checks in (40, 120):
        print("Pilot checks and cost", checks, operating + (24 + 12) * 30 + checks * 60)
    print("Minutes per case at 40% gross margin", (600*0.6 - 45 - 4*30) / 30 * 60 / 40)


def marginal_time():
    """Loop 01. Count only stops saved beyond the same call and existing tools."""
    extra_minutes = 12 + 8*3
    scenarios = [(3, 10), (3, 40), (0, 0)]
    savings = [stops*minutes - extra_minutes for stops, minutes in scenarios]
    assert savings == [-6, 84, -36]
    print("Extra minutes saved for adjacent stops, detours and no added value", savings)
    print("Break-even minutes per stop for three or one avoided", extra_minutes/3, extra_minutes)


def optional_checks():
    """Loop 02. Floor at whole optional checks after protected work."""
    counts = [max(0, 120 - 80 - brief) // 10 for brief in (0, 36, 10)]
    assert counts == [4, 0, 3]
    print("Optional checks for 0, 36 and 10 minutes preparation", counts)


def reply_budget():
    """Loop 03. Include the operator's time even when the service pays nothing."""
    minutes = 8 * 0.5 + 4 * 1
    chase = 4 * 0.5
    net = [10 - minutes, -minutes, 10 - minutes - chase]
    assert net == [2, -8, 0]
    print("One decision changed, none and one with chasing", net)


def disclosure_cases():
    """Loop 04. A proposed task release rule, independent of correction duties."""
    combinations = list(product((False, True), repeat=3))
    issue = [(allowed, dispute, expired) for allowed, dispute, expired in combinations
             if allowed and not dispute and not expired]
    assert issue == [(True, False, False)]
    recipients = {"former operator", "adviser"}
    acknowledged = {"adviser"}
    outstanding = recipients - acknowledged
    assert outstanding == {"former operator"}
    print("Release scenarios, permitted, unacknowledged", len(combinations), len(issue), len(outstanding))


def visibility():
    """Loop 05. Equal annual summaries can conceal opposite seasonal answers."""
    from datetime import date, timedelta
    from catalogue import summarise

    one_hectare = [(100, 100), (20, 500), (40, 250)]
    interiors = [(w // 10 - 2, h // 10 - 2) for w, h in one_hectare]
    assert [w * h for w, h in interiors] == [64, 0, 46]
    assert [min(pair) >= 3 for pair in interiors] == [True, False, False]
    first = [200, 205, 210]
    calendars = [first, sorted(366 - d for d in first)]
    summaries = []
    for days in calendars:
        rows = [(str(d), (date(2025, 1, 1) + timedelta(days=d-1)).isoformat(), 0) for d in days]
        summaries.append(summarise(rows, 2025))
    assert summaries[0] == summaries[1] and summaries[0]["low_pairs"] == 14
    assert [sum(199 <= d <= 212 for d in days) for days in calendars] == [3, 0]
    with (HERE / "catalogue-summary.csv").open(encoding="utf-8") as handle:
        data = list(csv.DictReader(handle))
    empty = [max(int(r["low_gap"]) for r in data if r["region"] == name) - 13
             for name in ("East Anglia", "Maharashtra")]
    assert empty == [49, 141]
    print("Trimmed grids, annual pairs and empty windows", interiors, summaries[0]["low_pairs"], empty)


def residual_change():
    """Loop 06. A fictional comparison with equal blocks and the same initial NDVI."""
    routine = (0.25, 0.25, 0.68, 0.68)
    additional = (0.25, 0.25, 0.45, 0.68)
    widespread = (0.40,) * 4
    pairs = [(routine, routine), (additional, additional),
             (widespread, widespread), (additional, routine)]
    falls = [round(0.70 - sum(after) / 4, 4) for _, after in pairs]
    assert falls == [0.235, 0.2925, 0.30, 0.235]

    def remains(dates):
        if any(day[3] is None for day in dates):
            return None
        return all(day[3] - day[2] >= 0.15 for day in dates)

    assert [remains(pair) for pair in pairs] == [False, True, False, False]
    assert remains((additional, (0.25, 0.25, 0.45, None))) is None
    print("Mean NDVI falls on repeat, and additional false detections per extra mowing event",
          falls, round((157 - 76) / 21, 2))


def survey_budget():
    """Loop 07. Planning variance with fixed rates, then a separate missingness test."""
    groups = [(1200, 200, 0.5), (6800, 300, 0.1), (2000, 150, 0.2)]
    widths = []
    for selected in range(len(groups)):
        variance = 0
        for index, (area, size, rate) in enumerate(groups):
            n = size + (100 if index == selected else 0)
            variance += area**2 * (1 - n / (100 * area)) * rate * (1 - rate) / (n - 1)
        widths.append(round(1.96 * sqrt(variance)))
    assert widths == [273, 252, 265]
    scenarios = [1000 + 6800 * (21 + x) / 300 for x in (0, 1, 2, 90)]
    assert scenarios[0] == 1476 and scenarios[-1] == 3516
    assert scenarios[1] < 1500 < scenarios[2]
    print("Survey half-widths, and conditional missingness scenarios in hectares", widths, scenarios)


def supply_limits():
    """Loop 08. One sample, 16-bit outputs, no additional multipliers."""
    plans = [(512, [6]), (512, [6, 10]), (1024, [6, 10])]
    jobs = 100 * 6 * 1.2
    loads = [(jobs * len(bands), jobs * (side / 512)**2 * sum(bands) / 3)
             for side, bands in plans]
    assert loads == [(720, 1440), (1440, 3840), (1440, 15360)]
    assert [max(plan) <= 8000 for plan in loads] == [True, True, False]
    values = []
    for count in (1, 0, 2):
        red, nir = [(dn - 1000 * count) / 10000 for dn in (3000, 7000)]
        values.append(round((nir - red) / (nir + red), 3))
    assert values == [0.5, 0.4, 0.667]
    print("Monthly requests and units, NDVI with one, zero and two corrections", loads, values)


def verification_limits():
    """Loop 09. Approximate effective size for one proportion, not trial power."""
    evaluated = 80 - 16
    counts = [round(evaluated / (1 + 4 * rho)) for rho in (0.10, 0.20)]
    upper = 1 - 0.05 ** (1 / 40)
    rates = [100 * 45 / evaluated, 100 * 45 / 80, 100 * (45 + 16) / 80]
    assert counts == [46, 36] and round(upper * 100, 1) == 7.2
    assert rates == [70.3125, 56.25, 76.25]
    assert 2 - 4 * 0.5 == 0
    print("Effective size, upper prevalence and usefulness percentages", counts, round(upper, 4), rates)


def two_ledgers():
    """Loop 10. Do not double count time, transfers or the research budget."""
    from math import ceil

    extra = (2 + 4 / 4) * 30
    cost = 465 + extra
    price = cost / 0.6
    burden = 2 * 60 + 2 * 30
    benefit = 12 * 60 - burden
    assert (cost, price, benefit) == (555, 925, 540)
    assert (600 - cost) / 600 == 0.075
    assert ceil((price + burden) / 60) == 19
    fixed = 2 * 465 + (24 + 12) * 30
    assert [fixed + n * 60 for n in (40, 120)] == [4410, 9210]
    stress = fixed + 2 * extra + 120 * (2 * 60 + 0.10 * 60)
    assert stress == 17310
    print("Provider cost, target fee, buyer benefit, trial stress cost", cost, price, benefit, stress)


def single_choice():
    """Loop 11. Model time on the round separately from provider preparation."""
    from math import ceil

    spare = 120 - 80 - 5
    slots = [max(0, spare - extra) // 10 for extra in (0, 5, 6, 36)]
    assert slots == [3, 3, 2, 0] and 36 > spare
    cost = 4 * 30 + 45 + 90 + 8 * 15 / 60 * 30
    price = cost / 0.6
    detours = ceil((price + 180) / 60)
    assert (cost, price, detours) == (315, 525, 12)
    assert 8 * 60 < price + 180
    print("Available checks, provider cost, price and required detours", slots, cost, price, detours)


def combined_rehearsal():
    """Loop 12. Exercise a paper decision rule with fictional inputs only."""
    # Days relative to route freeze. The two blocks must remain in all three views.
    good = {"permitted": True, "disputed": False, "current_source": True,
            "ages": (13, 6, 2), "received": True, "overlap": True,
            "unexplained": True, "discretion": True, "minutes": 5,
            "issued": False, "confirmed_current": True}

    def review(case):
        if case["issued"] and (case["disputed"] or not case["current_source"]
                               or not case["permitted"]):
            return "withdraw"
        if not case["permitted"] or case["disputed"]:
            return "hold"
        if not case["current_source"] or not case["received"] or not case["overlap"]:
            return "unknown"
        dates = case["ages"]
        if (len(set(dates)) != 3 or max(dates) > 14 or min(dates) > 7 or min(dates) < 0):
            return "unknown"
        if not case["confirmed_current"]:
            return "hold"
        if not case["unexplained"] or not case["discretion"] or case["minutes"] > 5:
            return "usual"
        return "compare"

    scenarios = [
        ({}, "compare"),
        ({"received": False}, "unknown"),
        ({"ages": (13, 2, 2)}, "unknown"),
        ({"ages": (13, 10, 8)}, "unknown"),
        ({"overlap": False}, "unknown"),
        ({"unexplained": False}, "usual"),
        ({"discretion": False}, "usual"),
        ({"minutes": 6}, "usual"),
        ({"issued": True, "confirmed_current": False}, "hold"),
        ({"disputed": True}, "hold"),
        ({"issued": True, "current_source": False}, "withdraw"),
        ({"issued": True, "permitted": False, "disputed": True,
          "current_source": False, "received": False}, "withdraw"),
    ]
    outcomes = [review({**good, **changes}) for changes, _ in scenarios]
    assert outcomes == [expected for _, expected in scenarios]
    print("Synthetic paper decisions", dict(Counter(outcomes)))

    # Two rounds weekly for eight weeks, at most two distinct choices per round.
    rounds = 2 * 8
    reviewed = 2 * rounds + 40
    fixed = 2 * 315 + 36 * 30
    budgets = [fixed + reviewed * unit for unit in (60, 126)]
    assert (35 - 15) // 10 == 2
    assert reviewed == 72 and budgets == [6030, 10782]
    print("Narrower eight-week example, checks and two cost assumptions", reviewed, budgets)


if __name__ == "__main__":
    quality()
    shortlist()
    policy()
    economics()
    marginal_time()
    optional_checks()
    reply_budget()
    disclosure_cases()
    visibility()
    residual_change()
    survey_budget()
    supply_limits()
    verification_limits()
    two_ledgers()
    single_choice()
    combined_rehearsal()
