import argparse
import json
import sys
from pathlib import Path

from . import checks, models, report
from .run import compare, money


def main(argv=None, ask=None):
    p = argparse.ArgumentParser(prog="cheap_enough", description="May I switch to the cheaper model?")
    p.add_argument("questions", help='JSON lines: {"question": "...", "answer": "..."}')
    p.add_argument("--now", required=True, help="model in use: ollama/NAME, claude-..., NAME@https://host/v1")
    p.add_argument("--new", required=True, help="cheaper model")
    p.add_argument("--drop", type=float, default=5, choices=[2, 3, 5, 10], help="points you can accept to lose")
    p.add_argument("--cap", type=int, default=1000, choices=[200, 300, 500, 1000, 2000], help="most questions to ask")
    p.add_argument("--check", default="contains", help="exact, contains, number, choice or module:function")
    p.add_argument("--price-now", type=float, nargs=2, metavar=("IN", "OUT"), help="dollars per million tokens")
    p.add_argument("--price-new", type=float, nargs=2, metavar=("IN", "OUT"))
    p.add_argument("--monthly", type=int, help="questions per month, to show the saving")
    p.add_argument("--max-tokens", type=int, default=400)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", default="report.html")
    p.add_argument("--saved", default="answers.jsonl", help="answers are kept here and not paid for twice")
    a = p.parse_args(argv)
    if a.now == a.new:
        p.error("--now and --new are the same model")
    rows = [json.loads(x) for x in Path(a.questions).read_text(encoding="utf8").splitlines() if x.strip()]

    def say(t):
        h = t.history[-1] if t.history and t.history[-1]["n"] == t.n else None
        print(f"{t.n:5} questions, gap {100*t.total/t.n:+.1f} points" + (f" (between {100*(h['gap']-h['half']):+.1f} and {100*(h['gap']+h['half']):+.1f})" if h and h["half"] else ""), file=sys.stderr, flush=True)

    try:
        r = compare(rows, a.now, a.new, checks.get(a.check), models.Saved(a.saved, ask or models.ask), a.drop / 100, a.cap, a.max_tokens, a.workers, say=say)
    except ValueError as err:
        p.error(str(err))
    prices = (a.price_now, a.price_new) if a.price_now and a.price_new else None
    Path(a.out).write_text(report.html(r, prices, a.monthly), encoding="utf8")
    print(f"{report.SAY[r['answer']]}. {report.why(r)}")
    print(f"Asked {r['questions']} of {r['available']} questions. Right: {report.pct(r['right_now'])} now, {report.pct(r['right_new'])} new. Report: {a.out}")
    return r


if __name__ == "__main__":
    main()
