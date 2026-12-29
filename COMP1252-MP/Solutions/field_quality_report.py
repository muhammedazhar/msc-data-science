"""Render the field quality checks as one printable, offline HTML document."""

from html import escape

if __package__:
    from . import cloud_fonts
else:
    import cloud_fonts


_ACTIONS = {
    "review": "Review",
    "hold": "Hold",
    "keep": "Keep the usual plan",
    "withdraw": "Withdraw",
    "compare": "Compare views",
    "check_gap": "Consider a field check",
}


def _text(value):
    """Keep source text and case labels literal, including in saved copies."""
    return escape(str(value))


def _items(lines):
    return "<ul>" + "".join(f"<li>{_text(line)}</li>" for line in lines) + "</ul>"


def _count(value, unit):
    plural = "es" if unit == "pass" else "s"
    return f"{_text(value)} {unit}{'' if value == 1 else plural}"


def _history(history):
    """Keep the evidence visible on paper as well as on screen."""
    if not history:
        return "<p>No observation dates available.</p>"
    rows = []
    for observation in history:
        clear = "Yes" if observation["clear"] else "No"
        reference = "Yes" if observation["reference_clear"] else "No"
        rows.append(f"""
          <tr>
            <th scope="row">{_text(observation['date'])} · {_text(observation['sensed'][11:16])}</th>
            <td>{_text(observation['usable'])}</td>
            <td>{_text(observation['target_shadow'])}</td>
            <td>{_text(observation['reference_shadow'])}</td>
            <td class="clear">{clear} / {reference}</td>
          </tr>""")
    return f"""
      <table>
        <caption>Observation history · UTC · 20 m cells</caption>
        <thead>
          <tr><th scope="col" rowspan="2">Date</th><th scope="col" rowspan="2">Usable</th>
              <th scope="colgroup" colspan="2">Shadow</th>
              <th scope="col" rowspan="2">Clear?<br>Target / ref.</th></tr>
          <tr><th scope="col">Target</th><th scope="col">Ref.</th></tr>
        </thead>
        <tbody>{''.join(rows)}</tbody>
      </table>"""


def _checks(q):
    common = (f"{q['shared_pixels']} shared across dates" if q["comparable"]
              else "No valid three-date comparison")
    shadow = (f"{_count(q['shadow_target'], 'target cell')} · "
              f"{_count(q['shadow_reference'], 'reference cell')}"
              if q["history"] and q["shape_ok"] else "Unavailable")
    last = _text(q["last_clear"]) if q["last_clear"] else "Unknown"
    age = q["age_days"]
    elapsed = "No clear target date" if q["last_clear"] is None else "Age unknown"
    if age is not None:
        elapsed = f"{_count(age, 'day')} ago"
    return f"""
      <dl>
        <div>
          <dt>Field interior</dt>
          <dd>{_text(q['interior_pixels'])} of {_count(q['field_pixels'], 'cell')}</dd>
          <dd>{_text(common)}</dd>
        </div>
        <div>
          <dt>Last clear target</dt>
          <dd>{last}</dd>
          <dd>{elapsed}</dd>
        </div>
        <div>
          <dt>Distinct views</dt>
          <dd>{_count(q['dates'], 'date')}</dd>
          <dd>{_count(q['files'], 'file')} · {_count(q['passes'], 'pass')}</dd>
        </div>
        <div>
          <dt>Latest shadow</dt>
          <dd>{shadow}</dd>
        </div>
      </dl>"""


def _case(case):
    q = case["quality"]
    action = _ACTIONS[case["action"]]
    reason = f"<p>{_text(case['reason'])}</p>"
    evidence = reason
    if q is not None:
        status = "Comparable" if q["comparable"] else "Comparison unavailable"
        colour = "ready" if q["comparable"] else "limited"
        flags = _items(q["flags"]) if q["flags"] else ""
        evidence = f"""
          <div class="evidence">
            <div>
              <p class="{colour}"><strong>{status}</strong> · {_text(q['status'])}</p>
              {reason}{flags}
            </div>
            {_history(q['history'])}
          </div>
          {_checks(q)}"""
    return f"""
      <article>
        <div class="row">
          <h3><code>{_text(case['id'])}</code> {_text(case['label'])}</h3>
          <strong class="action">{action}</strong>
        </div>
        {evidence}
      </article>"""


def render_report(report: dict) -> str:
    """Present supplied findings and optional changes without re-ranking cases."""
    cases = report["cases"]
    quality = [case["quality"] for case in cases if case["quality"] is not None]
    comparable = sum(q["comparable"] for q in quality)
    title = _text(report["title"])
    changes = _items(report["changes"]) if report["changes"] else "<p>No change proposed.</p>"
    cards = "".join(_case(case) for case in cases) or "<p>No cases supplied.</p>"
    return f"""<!doctype html>
<html lang="en-GB">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'">
  <title>{title}</title>
  <style>{cloud_fonts.embedded_css()}
{_STYLE}</style>
</head>
<body>
<main>
  <header>
    <div class="row">
      <span class="brand">
        <svg width="27" height="27" viewBox="0 0 32 32" fill="currentColor" aria-hidden="true">
          <path d="M2 10 16 3l14 7-14 7Z"/>
          <path d="m3 16 13 6.5L29 16M3 22l13 6.5L29 22" fill="none" stroke="currentColor" stroke-width="2.5"/>
        </svg>
        Land monitoring
      </span>
      <span>Evidence as of <time>{_text(report['as_of'])}</time></span>
    </div>
    <h1>{title}</h1>
    <p>{_text(report['source'])}</p>
    <div class="counts">
      <span><b>{len(cases)}</b> {'case' if len(cases) == 1 else 'cases'}</span>
      <span><b>{len(quality)}</b> with image checks</span>
      <span><b>{comparable}</b> comparable</span>
    </div>
  </header>
  <section class="plan">
    <h2>Optional changes to the round</h2>
    {changes}
    <p>Confirm access, authority and the current version before changing a visit.
       Keep required visits and the rotating check. If reading costs a check or the
       version is uncertain, keep the usual authorised plan.</p>
    <p>Record any displaced check for the next review. Its condition stays unknown.</p>
  </section>
  <section class="cases">
    <h2>Case evidence</h2>
    <p>A gap in the images can justify a voluntary inspection. It tells us nothing
       about damage. Comparable views alone cannot establish the cause of a change.</p>
    {cards}
  </section>
  <footer>
    <h2>How to read the four checks</h2>
    <ol>
      <li><b>Interior.</b> Excluding field edges can leave no usable image cells.
          Shared cells are usable on the same ground across the selected dates.</li>
      <li><b>Visibility.</b> The last clear date refers to the target block.
          Its age is measured at the report date. A missing date leaves visibility unknown.</li>
      <li><b>Views.</b> Several files can cover one satellite pass.
          Overlapping tiles from that pass count as one observation.</li>
      <li><b>Shadow.</b> Check the target and reference separately. Each required
          area needs a clear 3 × 3 block of 20 m cells for comparison.
          Zero cloud-shadow cells alone cannot establish visibility.</li>
    </ol>
  </footer>
</main>
</body>
</html>"""


_STYLE = """
:root {
  color-scheme: dark;
  --ground: #0C230F;
  --accent: #5DB441;
  --cream: #F7F9ED;
  --panel: #091A0B;
  --rule: #3e593f;
  --muted: #c1ceb9;
  --amber: #f5c56e;
}
* { box-sizing: border-box }
body {
  margin: 0;
  background: var(--ground);
  color: var(--cream);
  font: 1rem/1.45 var(--sans);
  overflow-wrap: anywhere;
}
main { width: min(1060px, 93%); margin: 0 auto 3rem }
h1, h2, h3, p, ul, ol, dl, dd { margin: 0 }
h1 { font-size: clamp(1.8rem, 4vw, 3.1rem); line-height: 1.24; margin: .7em 0 .2em }
h2 { font-size: 1.5rem; line-height: 1.3; margin-bottom: .4em; break-after: avoid }
h3 { font-size: 1.15rem; line-height: 1.25; font-weight: 600 }
ul, ol { padding-left: 1.25em }
li + li, p + p, p + ul, ul + p { margin-top: .35em }
.row, .counts { display: flex; align-items: center; flex-wrap: wrap; gap: .5rem 1.4rem }
.row { justify-content: space-between; border-bottom: 1px solid var(--rule); padding-bottom: .7rem }
header .row { padding-top: 1rem; color: var(--muted); font-size: .9rem }
.brand { color: var(--accent); font-size: 1.3rem }
.brand svg { vertical-align: middle; margin-right: .35rem }
time, dt, caption { font: .8rem/1.4 var(--mono) }
.counts { margin: 1.1rem 0; color: var(--muted) }
.counts b { font: 1.45em var(--figures); color: var(--cream); margin-right: .15em }
.plan, article { padding: 1.15rem 1.3rem; border-radius: .65rem; break-inside: avoid }
.plan { background: var(--cream); border-left: .4rem solid var(--accent); color: var(--ground); margin-bottom: 2rem }
.plan ul { font-size: 1.07em; font-weight: 600 }
.plan p, article, footer { font-size: .94rem }
article { background: var(--panel); border: 1px solid var(--rule); margin-top: .9rem }
article .row { margin-bottom: .7rem }
code { color: var(--accent); font-size: .9em; margin-right: .5em }
.action { border: 1px solid var(--rule); border-radius: .3rem; padding: .15em .65em }
.ready, li::marker { color: var(--accent) }
.plan li::marker { color: var(--ground) }
.limited { color: var(--amber) }
.evidence { display: grid; grid-template-columns: 1.25fr 1fr; gap: 1.2rem; align-items: start }
.evidence ul, .cases > p, footer, caption, dt, dd + dd, thead th { color: var(--muted) }
dl, ol { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .8rem }
dl { margin-top: .9rem; border-top: 1px solid var(--rule); padding-top: .8rem }
dt { margin-bottom: .3em }
dd { font-weight: 600 }
dd + dd { font-size: .92em; font-weight: 400 }
table { width: 100%; border-collapse: collapse; text-align: right; table-layout: fixed }
caption { text-align: left; margin-bottom: .25rem }
th, td { border-bottom: 1px solid var(--rule); padding: .2em 0 }
th, .clear { font: .8rem/1.3 var(--mono) }
thead tr:first-child th:first-child, tbody th { text-align: left; width: 32% }
thead th[colspan] { text-align: center }
footer { margin-top: 1.75rem; break-inside: avoid }
ol { grid-template-columns: 1fr 1fr; column-gap: 2.5rem }
ol li + li { margin: 0 }
@media screen and (max-width: 860px) {
  .evidence { grid-template-columns: 1fr }
  dl { grid-template-columns: 1fr 1fr }
}
@media screen and (max-width: 560px) {
  .plan, article { padding: .85rem }
  ol { grid-template-columns: 1fr }
  th, thead th, .clear { font-size: .68rem }
  td { font-size: .85rem }
  .counts { gap: .4rem 1rem; font-size: .9rem }
}
@page { margin: 12mm }
@media print {
  :root {
    color-scheme: light;
    --ground: white;
    --panel: white;
    --cream: #111;
    --accent: #17421c;
    --muted: #333;
    --amber: #603800;
    --rule: #999;
    font-size: 13px;
  }
  main { width: 100%; margin: 0 }
  header .row { padding-top: 0 }
  h1 { font-size: 1.9rem }
  .plan { background: white; color: #111; margin-bottom: 1rem }
  .plan li::marker { color: #111 }
  .plan, article { padding: .6rem .9rem }
  td { font-size: .95rem }
  tr { break-inside: avoid }
  section > p { break-after: avoid }
}
"""
