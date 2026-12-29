"""Evidence available at the decision time, apart from the later archive audit."""
import csv
from html import escape

from cloud_fonts import embedded_css
from field_quality_report import _STYLE

NOTICE = """Contains modified Copernicus Sentinel data 2025. Sentinel-1 RTC processed by
Catalyst via Microsoft Planetary Computer, CC BY 4.0. Contains Environment Agency data
licensed under the Open Government Licence v3.0. © Environment Agency copyright and/or
database right 2022. All rights reserved. © Rural Payments Agency copyright and/or
database right 2024. All rights reserved. © Forestry Commission copyright. Contains
Ordnance Survey data © Crown copyright and database right 2026. Landsat data courtesy
of USGS. HLS metadata from NASA Earthdata. Global Fields of the World, second edition,
Taylor Geospatial and Fields of the World, CC BY 4.0."""

RADAR_NOTICE = """ Data from Sentinel-1 on AWS. Defra and JNCC (2020). Sentinel-1
analysis-ready data processed by JNCC and supplied under the Open Government Licence v3
via the CEDA Archive [archive.ceda.ac.uk]. EGM2008 from NGA via PROJ.
Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space
GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA. All rights reserved."""
ROUTES = {"grd": "Local GRD", "rtc": "Microsoft", "uk_direct": "CEDA"}


def summarise(rows):
    if not rows or len({(r["box"], r["deadline"]) for r in rows}) != len(rows):
        raise ValueError("Supply one decision per field and deadline")
    count = len(rows)
    optical = sum(r["optical_eligible"] for r in rows)
    added = sum(r["assisted"] == "review_radar" for r in rows)
    return dict(assessments=count, optical_eligible=optical,
                optical_measured=sum(bool(r["optical_series"]) for r in rows),
                radar_on_time=sum(bool(r["radar_pair"]) for r in rows),
                radar_with_extra_day_delay=sum(r["radar_after_delay"] for r in rows),
                radar_late_only=sum(bool(r["earliest_pair_time"]) and not r["radar_pair"] for r in rows),
                decisions_changed=sum(r["original"] != r["assisted"] for r in rows),
                additional_review_options=added, total_review_options=optical+added,
                change_percentage_points=round(100 * added / count, 2))


def save_table(folder, decisions):
    keys = list(decisions[0])
    with (folder / "decisions.csv").open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for row in decisions:
            writer.writerow({k: " ".join(v) if isinstance(v, list) else v for k, v in row.items()})


def evidence_rows(decisions, samples):
    rows = []
    for decision in decisions:
        for key in decision["optical_series"] + decision["radar_pair"]:
            scene = samples[decision["box"] + "/" + key]
            name = escape(f"{decision['box']} · {scene['sensed'][:10]}")
            if scene.get("route"):
                coefficient = "σ⁰" if scene["route"] == "grd" else "γ⁰"
                name += f" · {ROUTES[scene['route']]} {coefficient}"
            for band in ("dvi", "vv", "vh"):
                if band not in scene["values"]["target"]:
                    continue
                target, reference = [scene["values"][k][band] for k in ("target", "reference")]
                rows.append(f"<tr><th scope='row'>{name}</th><td>{band.upper()}</td>"
                            f"<td>{target:.4f}</td><td>{reference:.4f}</td></tr>")
    if not rows:
        return ""
    return f"""<article><h2>Measurements available in time</h2>
<p>Block medians for each selected series. DVI measures near-infrared minus red reflectance.
Radar VV and VH measure backscatter in decibels. None establishes the cause of a change.</p>
<table class="measure"><thead><tr><th>Area · sensed</th><th>Signal</th><th>Target</th><th>Reference</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></article>"""


def page(summary, decisions, baseline, errors, sources, samples):
    scope = "East Anglia · 2025 replay" if baseline else "Local assessment"
    direct = "radar_source" in decisions[0]
    if direct and decisions[0].get("sensing_cutoff") != decisions[0].get("review_time"):
        scope += " · 08:00 UK"
    count = summary["assessments"]
    headline = ("Incomplete acquisition" if errors else
                f"{summary['decisions_changed']} of {count} review decisions changed")
    body = []
    for r in sorted(decisions, key=lambda row: (row["deadline"], row["box"])):
        original = escape(r["original"].replace("_", " ").capitalize())
        assisted = escape(r["assisted"].replace("_", " ").capitalize())
        ready = r["earliest_pair_time"]
        if "radar" not in sources:
            radar = "Excluded"
        elif not ready:
            radar = "No pair"
        else:
            status = "Ready" if r["radar_pair"] else "Late"
            radar = f"{status} · {escape(ready[5:16].replace('T', ' '))}"
            if r.get("radar_source"):
                radar += " · " + ROUTES[r["radar_source"]]
        style = "ready" if original != assisted else ""
        body.append(f"""<tr><th scope="row">{escape(r['deadline'])} · {escape(r['box'])}</th>
<td>{original}</td><td class="{style}">{assisted}</td><td>{radar}</td></tr>""")
    note = ""
    if baseline:
        note = f"""<article><h2>Fictional visits</h2>
<p>The ordinary plan agreed with {baseline['ordinary_slot_matches']} of 4 manual choices.
The original assistant agreed with {baseline['manual_slot_matches']} of 4.
These four cases have no matching real coordinates. The new sources cannot be scored
against them. No actual visits were observed.</p></article>"""
    warning = (f'<p class="limited">{len(errors)} source errors. Treat missing evidence as unknown. '
               '<a href="errors.json">Inspect errors</a></p>' if errors else "")
    extra = ""
    if direct:
        rejected = sum(bool(s.get("nonpositive")) for s in samples.values())
        extra = f"""<article><h2>Radar processing</h2>
<p>Direct GRD times include five minutes after all required input versions.
{rejected} field observations failed the positive power check. If the direct pair is
unavailable, try Microsoft then CEDA. Compare values within one route only.
Local σ⁰ and archive γ⁰ have different processing.</p>
<a href="radar_issues.json">Radar source issues</a></article>"""
    return f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<title>Land monitoring · {scope}</title><style>{embedded_css()}
{_STYLE}
main {{max-width:960px}} a {{color:inherit;text-underline-offset:.2em}}
td {{font: .94rem var(--sans)}} th, td {{padding:.58em .18em}}
td:last-child {{font: .82rem var(--mono)}}
.measure td:nth-last-child(-n+2) {{font: .95rem var(--figures)}}
thead tr:first-child th:first-child, tbody th {{width:24%}}
nav {{display:flex;gap:.8em 1.2em;flex-wrap:wrap;margin:1em 0}}
@media(max-width:560px){{td,td:last-child,thead th,tbody th {{font-size:.72rem}}}}
</style></head><body><main>
<header><div class="row"><span class="brand">Land monitoring</span><span>{scope}</span></div>
<h1>{headline}</h1>{warning}
<div class="counts"><span><b>{summary['optical_eligible']} / {count}</b> optical comparisons supported</span>
<span><b>{summary['radar_on_time']}</b> radar pairs on time</span>
<span><b>{summary['radar_late_only']}</b> only available later</span></div></header>
<section class="plan"><h2>What could the reviewer see?</h2>
<p>Keep the original optical rules. Offer a separate radar review only when both blocks have
two matched passes by the deadline. This measures evidence coverage. Field accuracy and
time saved remain unknown.</p></section>
<article><h2>Decision record</h2>
<p>Review means the image conclusion stays open. Radar times show the earliest qualifying
pair by archive timestamps, in month-day and UTC time. Actual delivery times are unknown.</p>
<table><thead><tr><th>Deadline · area</th><th>Original</th><th>Assisted</th><th>Radar pair</th></tr></thead>
<tbody>{''.join(body)}</tbody></table>
<nav><a href="decisions.csv">Decision CSV</a><a href="measurements.json">Block measurements</a>
<a href="baseline.json">Original checks</a></nav></article>{extra}{evidence_rows(decisions, samples)}{note}
<article><h2>Evidence kept separate</h2>
<p>Annual maps, field predictions, archive searches and gauge histories provide context.
None changes a historical decision. A missing measurement leaves the field condition unknown.</p>
<nav><a href="context.json">Historical context</a><a href="inventory.json">Radar catalogue</a>
<a href="receipts.json">Source receipts</a><a href="metadata.json">Run details</a></nav>
<p>Selected sources · {escape(', '.join(sources))}</p></article>
<footer>{NOTICE}{RADAR_NOTICE if direct else ""}</footer></main></body></html>"""
