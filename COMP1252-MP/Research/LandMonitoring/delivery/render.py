"""Local, printable view of delivery times and paired decisions."""
from datetime import datetime

from cloud_fonts import embedded_css
from field_quality_report import _STYLE
from land_sources.delivery import LONDON


def local(value):
    if not value:
        return "—"
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(LONDON).strftime("%d %b %H:%M")


def page(summary, cases):
    old, new = summary["original"], summary["morning"]
    total = new["assessments"]
    names = {"optical": "Optical only", "rtc_only": "Optical + Microsoft",
             "uk_index_only": "Optical + UK catalogue", "uk_direct_only": "Optical + direct UK files",
             "combined": "Optical + either radar route", "lag_2h": "With two hours of radar delay",
             "delayed": "With one more day of radar delay"}
    rows = "".join(f"<tr><th scope='row'>{name}</th><td>{old[k]}</td><td>{new[k]}</td>"
                   f"<td>{new[k] - old[k]:+}</td></tr>" for k, name in names.items())
    choices = []
    for date in sorted({row["day_end"] for row in cases}):
        group = [row for row in cases if row["day_end"] == date]
        selections = []
        for r in sorted(group, key=lambda row: row["box"]):
            picked = {"rtc": "Microsoft", "uk_direct": "UK file", "uk_index": "UK index"}.get(r["selected"])
            label = picked or ("Optical" if r["next_morning"] == "compare" else "Open")
            selections.append(f'<td class="{"ready" if picked else ""}">{label}</td>')
        choices.append(f'<tr><th scope="row">{local(group[0]["morning"])}</th>{"".join(selections)}</tr>')
    timings = summary["timings"]
    def median(name):
        return timings[name]["median"]
    return f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<title>East Anglia · Morning review</title><style>{embedded_css()}
{_STYLE}
main {{max-width:930px}} td,th {{padding:.5em .15em}}
article p {{max-width:80ch}} table {{margin:.7rem 0}}
table.methods th:first-child {{width:45%}} th[scope=row], .cases td {{font: .96rem/1.4 var(--sans)}}
nav {{display:flex;flex-wrap:wrap;gap:1rem;margin-top:1rem}} a {{color:inherit;text-underline-offset:.18em}}
@media(max-width:560px){{th[scope=row], .cases td {{font-size:.8rem}} .cases th:first-child {{width:23%}}}}
</style></head><body><main><header>
<div class="row"><span class="brand">Land monitoring</span><span>East Anglia · 2025 replay</span></div>
<h1>What changes by eight in the morning?</h1>
<p>Same three test areas, same four sensing windows. Only the time allowed for delivery changes.</p>
<div class="counts"><span><b>{old['combined']} / {total}</b> at day-end</span>
<span><b>{new['rtc_only']} / {total}</b> next morning with Microsoft</span>
<span><b>{new['combined']} / {total}</b> including direct UK files</span></div></header>
<section class="plan"><h2>{summary['changed']} additional opportunities for review</h2>
<p>File timestamps suggest the radar views could have been ready. The archive cannot show
when an adviser first received them. The replay measures coverage, with no verified field outcomes.</p></section>
<article><h2>Coverage by route</h2>
<p>Counts out of {total}. Day-end is 23:59:59 UTC. Morning is 08:00 UK time the next day.
Each route keeps the same optical checks. The last two rows test extra processing time on both routes.</p>
<table class="methods"><thead><tr><th>Available evidence</th><th>Day-end</th><th>Morning</th><th>Gain</th></tr></thead>
<tbody>{rows}</tbody></table></article>
<article><h2>Which evidence could be reviewed?</h2>
<p>Each radar pair uses one processing chain and the same spacecraft and track.
Open means there was insufficient evidence. No inspection slot changes automatically.</p>
<table class="cases"><thead><tr><th>Local review</th><th>EA1</th><th>EA2</th><th>EA3</th></tr></thead>
<tbody>{''.join(choices)}</tbody></table>
<p>The UK file route uses dates and orbit information available through Earth Search.
Waiting for the UK catalogue record can lose that opportunity.</p></article>
<article><h2>Publication and transfer</h2>
<p>Eight acquisitions. Median time from sensing end to Copernicus publication was
{median('cdse_standard_minutes'):.1f} min for standard GRD. Further processing is needed for terrain correction.</p>
<p>Median measured transfer for the required radar image ranges was {median('rtc_ranges_seconds'):.2f} s
from Microsoft and {median('uk_ranges_seconds'):.2f} s from CEDA. These downloads used different files and byte counts.
The live measurement took place separately from the historical replay.</p>
<nav><a href="decisions.csv">Paired decisions</a><a href="timings.csv">Acquisition timings</a>
<a href="summary.json">Run summary</a><a href="evidence.json">Review evidence</a></nav></article>
<footer>Contains modified Copernicus Sentinel data 2025. Microsoft Planetary Computer RTC by Catalyst, CC BY 4.0.
Defra and JNCC. Sentinel-1 analysis-ready data processed by JNCC and supplied under the Open Government Licence v3 via the CEDA Archive [archive.ceda.ac.uk].
Sentinel-1 accessed via the AWS Registry of Open Data. Catalogue records from CDSE, Earth Search and NASA CMR.</footer>
</main></body></html>"""
