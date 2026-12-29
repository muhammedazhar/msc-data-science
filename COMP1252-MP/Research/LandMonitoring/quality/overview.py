"""Build a local, printable index linking the five benchmark sheets."""
from html import escape

from cloud_fonts import embedded_css
from field_quality_report import _STYLE


def index_page(result, runs):
    names = {"F2": "Narrow strip", "F3": "Low spot", "F4": "Unexplained patch",
             "L3": "Western extension"}
    labels = {"": "No slot", "V1": "First", "V2": "Second"}
    choices = {entry["case"]: entry["proposed"] for entry in result["decisions"]}
    swap = choices == {"F2": "", "F3": "V2", "F4": "V1", "L3": "V1"}
    heading = "One possible swap" if swap else "Check the proposed plan"
    message = ("Check the cloudy low spot on the usual route. Carry the narrow strip forward as unassessed."
               if swap else "Review each proposed slot before making any changes.")
    if result["manual_slot_matches"] == len(choices):
        message += " A careful manual review made the same choices."
    rows = []
    for r in result["decisions"]:
        key = r["case"]
        cells = "".join(f"<td>{labels[r[c]]}</td>" for c in ("ordinary", "proposed", "manual"))
        rows.append(f"<tr><th scope='row'>{key} · {names[key]}</th>{cells}</tr>")
    dates = []
    for key in runs:
        deadline = runs[key]["as_of"][:10]
        group = [r for r in result["records"] if r["deadline"] == deadline]
        good = sum(r["latest_pass_required"] for r in group)
        older = sum(r["allow_older_pair_dates"] for r in group)
        agreement = sum(all(r["matches"].values()) for r in group)
        dates.append(f"""<tr><th scope="row"><a href="{escape(key)}/index.html">{escape(deadline)}</a></th>
          <td>{good} of {len(group)}</td><td>{older} of {len(group)}</td><td>{agreement} of {len(group)}</td></tr>""")
    total = result["box_deadlines"]
    scores = result["checks_matched"]
    checks = "".join(f"<div><dt>{name}</dt><dd>{scores[key]} of {total} agree</dd></div>"
                     for key, name in [("geometry", "Usable area"), ("visibility", "Last clear view"),
                                       ("identity", "Distinct passes"), ("shadow", "Cloud shadow")])
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<title>East Anglia · Quality benchmark</title><style>
{embedded_css()}
{_STYLE}
a {{color:var(--cream); text-underline-offset:.2em}}
a:hover, a:focus {{color:var(--accent)}}
main {{max-width:960px}}
article {{margin-top:1.2rem}}
article p {{max-width:82ch}}
article table {{margin:1.1rem 0}}
td, th {{padding:.48em .15em}}
.plan p {{max-width:80ch}}
dt {{color:var(--muted)}}
dd {{font:1.25rem var(--figures)}}
@media(max-width:560px){{th, thead th, td {{font-size:.75rem}} dd {{font-size:1rem}}}}
</style></head>
<body><main>
<header>
<div class="row"><span class="brand">Land monitoring</span><span>East Anglia · 2025 imagery</span></div>
<h1>Which checks changed the plan?</h1>
<p>Fictional visit choices and real satellite quality masks are scored separately.</p>
<div class="counts"><span><b>{result['manual_slot_matches']} / {len(rows)}</b> manual choices matched</span>
<span><b>{result['comparable']} / {total}</b> comparisons supported</span>
<span><b>{result['median_seconds_per_12']:.2f} s</b> median for {total} assessments</span></div>
</header>
<section class="plan">
<h2>{heading}</h2>
<p>{message} No visit has a verified field outcome.</p>
</section>
<article>
<h2>Visit priorities</h2>
<p>Only four paper cases received new quality evidence. The farmer and landowner each have their own slots.</p>
<table><thead><tr><th>Paper case</th><th>Ordinary plan</th><th>Automated</th><th>Manual review</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p><a href="paper/index.html">Inspect the paper decisions and evidence</a></p>
</article>
<article>
<h2>Public satellite checks</h2>
<p>Three artificial boxes at four deadlines. Select a date for the area, pass history and decision at each box.</p>
<table><thead><tr><th>Deadline</th><th>Latest required</th><th>Older allowed</th><th>Desk match</th></tr></thead>
<tbody>{''.join(sorted(dates))}</tbody></table>
<p>Requiring the newest pass permits {result['comparable']} comparisons. Accepting a clear set ending within seven days
even if a newer image is obscured permits {result['older_allowed']}. Older evidence can miss a recent change.</p>
<dl>{checks}</dl>
</article>
<footer><h2>What this establishes</h2>
<p>The separate AI desk review used the same classification masks. Agreement measures interpretation of those masks.
Real field conditions, human time savings and the value of the visit remain unknown.</p>
<p>Median of five warm local runs, excluding download, report generation and human review.
<a href="comparison.json">Detailed results</a> · {escape(result['attribution'])}.</p></footer>
</main></body></html>"""
