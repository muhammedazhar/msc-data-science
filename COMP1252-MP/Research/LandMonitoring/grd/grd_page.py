"""A self-contained comparison of radar availability at the two deadlines."""
from cloud_fonts import embedded_css
from field_quality_report import _STYLE
from land_sources.report import RADAR_NOTICE, ROUTES
from render import local


def page(summary, results):
    day, morning = summary["original"], summary["morning"]
    total = summary["assessments"]
    names = dict(optical="Optical alone", previous="Microsoft + CEDA", local="Direct alone",
                 combined="Direct with both fallbacks", no_microsoft="Without Microsoft",
                 no_ceda="Without CEDA", previous_2h="Previous + 2 h delay", delay_2h="New + 2 h delay",
                 previous_24h="Previous + 24 h delay", delay_24h="New + 24 h delay")
    rows = "".join(f'<tr><th scope="row">{title}</th><td>{day[k]}</td><td>{morning[k]}</td></tr>'
                   for k, title in names.items())
    timing, choices = [], []
    paired = zip(results["original"], results["morning"], strict=True)
    for original, following in sorted(paired, key=lambda pair: (pair[0]["row"]["window_end"], pair[0]["row"]["box"])):
        a, b = original["row"], following["row"]
        # The original deadline falls on the following calendar day in summer in the UK.
        label = a["box"] + " · " + a["window_end"][5:]
        cells = []
        for entry in (a, b):
            source = entry["source"]
            route = dict(ROUTES, optical="Optical", open="Open")[source]
            cells.append(f'<td class="{source}">{route}</td>')
        choices.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
        if b["earlier_minutes"] is not None:
            gain = round(b["earlier_minutes"]/60, 1)
            timing.append(f'<tr><th scope="row">{label}</th><td>{local(b["previous_first"])}</td>'
                          f'<td>{local(b["first"])}</td><td>{gain:.1f} h</td></tr>')
    return f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<title>Direct radar · East Anglia</title><style>{embedded_css()}
{_STYLE}
main {{max-width:970px}} article p {{max-width:80ch}} h1 {{max-width:23ch}}
table {{margin:1rem 0}} td,th {{padding:.56em .15em}} .breakdown th:first-child {{width:50%}}
th[scope=row],.choices td {{font: .96rem/1.35 var(--sans)}} .choices .grd {{color:var(--accent)}}
.choices .rtc,.choices .uk_direct {{color:var(--amber)}} .open {{color:var(--muted)}}
.time td {{font:.86rem/1.4 var(--mono)}} nav {{display:flex;gap:1rem;flex-wrap:wrap;margin:1.5rem 0}}
a {{color:inherit;text-underline-offset:.18em}}
@media(max-width:560px){{article {{padding:.8rem}} .time td, th[scope=row],.choices td {{font-size:.78rem}}}}
</style></head><body><main>
<header><div class="row"><span class="brand">Land monitoring</span><span>East Anglia · 2025 replay</span></div>
<h1>How early could the field team review radar?</h1>
<p>Three test areas, four observation windows and two review times. Each deadline uses the same passes.</p>
<div class="counts"><span><b>{day['previous']} → {day['combined']}</b> day-end</span>
<span><b>{morning['previous']} → {morning['combined']}</b> next morning</span>
<span><b>{total}</b> checks at each deadline</span></div></header>
<section class="plan"><h2>{day['changed']} changes at day-end · {morning['changed']} the next morning</h2>
<p>Counts represent opportunities to compare optical views or inspect a radar pair.
No visit changed automatically. The study has no field outcome labels.</p></section>
<article><h2>Which source could the team use?</h2>
<p>Window end is shown as month-day. The first check is at 23:59:59 UTC, the second at
08:00 UK time next day. Open means the usual follow-up is still needed.</p>
<table class="choices"><thead><tr><th>Area · end</th><th>Day-end</th><th>08:00 UK</th></tr></thead>
<tbody>{''.join(choices)}</tbody></table></article>
<article><h2>First possible radar review</h2>
<p>Times are UK local. Previous uses Microsoft or CEDA. New includes local processing
with a five-minute allowance after the last input. An earlier pair can use an older pass
than the latest pair chosen at the deadline. These estimates use archive timestamps.</p>
<table class="time"><thead><tr><th>Area · end</th><th>Previous</th><th>New</th><th>Earlier</th></tr></thead>
<tbody>{''.join(timing)}</tbody></table></article>
<article><h2>What if delivery slips?</h2>
<p>Coverage out of {total}. Every row includes the same optical checks. Delays apply to all radar sources.</p>
<table class="breakdown"><thead><tr><th>Sources</th><th>Day-end</th><th>08:00 UK</th></tr></thead>
<tbody>{rows}</tbody></table></article>
<article><h2>Measurement quality</h2>
<p>{summary['accepted']} of {summary['samples']} area and scene combinations passed on both bands.
{summary['invalid_centres']} output samples fell at or below the noise floor. A single failure removes
that observation from direct review. No measurements from different processors were combined.</p>
<p>The maximum discrepancy against the satellite’s own grid was {summary['max_error_px']:.3f} pixels.
Ground accuracy and actual delivery to advisers remain unmeasured.</p>
<nav><a href="decisions.csv">Decision CSV</a><a href="evidence.json">Evidence by route</a>
<a href="summary.json">Summary</a></nav></article>
<footer>Contains modified Copernicus Sentinel data 2025. Microsoft Planetary Computer RTC by
Catalyst, CC BY 4.0.{RADAR_NOTICE}</footer></main></body></html>"""
