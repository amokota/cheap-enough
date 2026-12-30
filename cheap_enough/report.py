"""One self-contained HTML page with the answer, the reason and the questions that got worse."""
from html import escape as e

from .run import money

SAY = {"switch": "Yes, switch", "keep": "No, keep the one you have", "too close": "Too close to call"}


def pct(x):
    return f"{100 * x:.0f}%"


def points(x):
    n = abs(round(100 * x, 1))
    return f"{n:g} point{'' if n == 1 else 's'}"


def why(r):
    d = points(r["drop"])
    if r["answer"] == "switch":
        return f"The new model is less than {d} worse, or better. The test would say this wrongly at most 5 times in 100."
    if r["answer"] == "keep":
        return f"The new model is more than {d} worse. The test would say this wrongly at most 5 times in 100."
    return f"After {r['questions']} questions the gap is still too near your limit of {d}. Add questions, or accept a larger drop."


def chart(r):
    H = [h for h in r["history"] if h["half"]]
    if not H:
        return ""
    w, h, left, right, top, bottom = 720, 250, 68, 16, 14, 40
    lo = min(min(x["gap"] - x["half"] for x in H), -r["drop"]) - 0.02
    hi = max(max(x["gap"] + x["half"] for x in H), 0) + 0.02
    y = lambda v: top + (hi - v) / (hi - lo) * (h - top - bottom)
    X = lambda i: left + (i + 0.5) * (w - left - right) / len(H)
    s = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Gap between the models at each look">']
    s.append(f'<rect x="{left}" y="{y(-r["drop"]):.1f}" width="{w-left-right}" height="{h-bottom-y(-r["drop"]):.1f}" class="bad"/>')
    for v, name in ((0, "equal"), (-r["drop"], f"limit −{100*r['drop']:g}")):
        s.append(f'<line x1="{left}" x2="{w-right}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="{"zero" if v == 0 else "lim"}"/><text x="{left-8}" y="{y(v)+4:.1f}" text-anchor="end">{name}</text>')
    for i, x in enumerate(H):
        a, b = y(x["gap"] + x["half"]), y(x["gap"] - x["half"])
        s.append(f'<g><title>After {x["n"]} questions: gap {100*x["gap"]:+.1f} points, between {100*(x["gap"]-x["half"]):+.1f} and {100*(x["gap"]+x["half"]):+.1f}</title>'
                 f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{a:.1f}" y2="{b:.1f}" class="range"/><circle cx="{X(i):.1f}" cy="{y(x["gap"]):.1f}" r="5" class="dot"/></g>'
                 f'<text x="{X(i):.1f}" y="{h-20}" text-anchor="middle">{x["n"]}</text>')
    s.append(f'<text x="{left+(w-left-right)/2}" y="{h-3}" text-anchor="middle">questions asked</text></svg>')
    return "".join(s)


def html(r, prices=None, monthly=None):
    rows = [("Right answers", pct(r["right_now"]), pct(r["right_new"]))]
    t = r["tokens"]
    rows.append(("Tokens per question", *(f"{(t[m][0]+t[m][1])/r['questions']:.0f}" for m in (r["now"], r["new"]))))
    note = ""
    if prices:
        cost = [money(t[m], p) for m, p in zip((r["now"], r["new"]), prices)]
        rows.append(("Cost per 1,000 questions", *(f"${1000*c/r['questions']:.2f}" for c in cost)))
        if monthly:
            note = f"<p>At {monthly:,} questions a month the new model costs ${monthly*cost[1]/r['questions']:,.0f} instead of ${monthly*cost[0]/r['questions']:,.0f}.</p>"
    table = "".join(f"<tr><th scope=row>{a}</th><td>{b}</td><td>{c}</td></tr>" for a, b, c in rows)
    lost = "".join(f"<details><summary>{e(str(x['question'])[:160])}</summary><dl><dt>Right answer</dt><dd>{e(str(x['answer']))}</dd><dt>Now</dt><dd>{e(x['now'][:600])}</dd><dt>New</dt><dd>{e(x['new'][:600])}</dd></dl></details>" for x in r["lost"][:12])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cheap Enough: {SAY[r['answer']]}</title><style>
:root{{--bg:#f7f8f6;--ink:#1c2420;--soft:#5b665f;--line:#d5dbd6;--key:#1f6b4f;--bad:#f3ded6}}@media(prefers-color-scheme:dark){{:root{{--bg:#151a18;--ink:#e9eeeb;--soft:#a3b0a9;--line:#36403b;--key:#7cc9a8;--bad:#43281f}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,sans-serif}}main{{max-width:780px;margin:auto;padding:40px 20px 64px}}
.q{{color:var(--soft);margin:0;overflow-wrap:anywhere}}h1{{font-size:clamp(34px,7vw,54px);line-height:1.08;margin:8px 0 14px;letter-spacing:-.02em}}.count{{font-size:20px}}h2{{font-size:20px;margin:38px 0 8px}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:10px 8px;text-align:left;border-bottom:1px solid var(--line);overflow-wrap:anywhere}}td{{font-variant-numeric:tabular-nums}}thead th{{color:var(--soft);font-weight:500}}tbody th{{font-weight:500}}
svg{{width:100%;height:auto}}svg text{{fill:var(--soft);font-size:13px}}.bad{{fill:var(--bad)}}.zero{{stroke:var(--line)}}.lim{{stroke:var(--ink);stroke-dasharray:5 4}}.range{{stroke:var(--key);stroke-width:3}}.dot{{fill:var(--key);stroke:var(--bg);stroke-width:2}}
details{{border-bottom:1px solid var(--line);padding:10px 0}}summary{{cursor:pointer}}dt{{color:var(--soft);font-size:14px}}dd{{margin:0 0 8px;white-space:pre-wrap;overflow-wrap:anywhere}}.soft{{color:var(--soft)}}</style></head><body><main>
<p class="q">May I replace {e(r['now'])} with {e(r['new'])}?</p><h1>{SAY[r['answer']]}.</h1><p>{why(r)}</p>
<p class="count">It took <strong>{r['questions']}</strong> of your {r['available']:,} questions.</p>{note}
<h2>Side by side</h2><table><thead><tr><th></th><th>{e(r['now'])}</th><th>{e(r['new'])}</th></tr></thead><tbody>{table}</tbody></table>
<h2>How the answer became certain</h2>{chart(r)}<p class="soft">Each bar is the range the true gap may lie in. The test stops when a whole bar is above or below the dashed limit.</p>
<h2>Questions that got worse</h2><p class="soft">{len(r['lost'])} got worse, {r['won']} got better. Read these before you switch.</p>{lost or '<p>None.</p>'}
</main></body></html>"""
