import json
import math
import random

import pytest

from cheap_enough import checks, models, report
from cheap_enough.__main__ import main
from cheap_enough.run import compare, money
from cheap_enough.stats import LIMITS, Test, looks, z_value


def feed(diffs, **k):
    t = Test(**k)
    for d in diffs:
        if t.add(d):
            break
    return t


def test_looks_end_at_the_cap_and_every_setting_has_limits():
    for key, z in LIMITS.items():
        drop, cap = key.split("/")
        assert looks(int(cap))[-1] == int(cap) and len(looks(int(cap))) == len(z)
        assert min(z) > 1.64  # looking several times must be stricter than looking once


def test_equal_models_can_be_switched_without_using_every_question():
    t = feed([0] * 1000)
    assert t.answer == "switch" and t.n < 200


def test_much_worse_model_is_refused_at_the_first_look():
    t = feed([-1, 0] * 500)
    assert (t.answer, t.n) == ("keep", 50)


def test_exactly_at_the_limit_gives_no_answer():
    t = feed(([0] * 19 + [-1]) * 50)
    assert (t.answer, t.n) == ("too close", 1000)


def test_nothing_changes_after_the_answer():
    t = feed([-1] * 60)
    n = t.n
    t.add(1)
    assert t.n == n


def test_wrong_answers_stay_under_five_percent_at_the_limit():
    rng, wrong = random.Random(5), 0
    for _ in range(1500):
        t = feed((1 if u < .03 else -1 if u < .11 else 0 for u in iter(rng.random, None)), cap=300)
        wrong += t.answer == "switch"
    assert wrong / 1500 < 0.05 + 3 * math.sqrt(.05 * .95 / 1500)


def test_spread_has_a_floor():
    assert z_value(0, 0, 50, .05) == pytest.approx(.05 / math.sqrt(.0475 * 50 / 49 / 50))


def test_unknown_setting_is_refused():
    with pytest.raises(ValueError):
        Test(drop=.04)


@pytest.mark.parametrize("name,text,answer,want", [
    ("choice", "The answer is (C).", "C", 1), ("choice", "B", "C", 0), ("choice", "A fault in D. Answer: D", "D", 1), ("choice", "", "A", 0),
    ("number", "So 3 x 4 = 1,200.", "1200", 1), ("number", "none", "3", 0), ("exact", " Paris. ", "paris", 1),
    ("contains", "It is Paris, France", "paris", 1), ("contains", "comparison", "paris", 0)])
def test_checks(name, text, answer, want):
    assert checks.get(name)(text, dict(answer=answer)) == want


def fake(rate):
    rng = random.Random(1)
    calls = []

    def ask(model, prompt, limit):
        calls.append(model)
        return ("yes" if rng.random() < rate[model] else "no"), 10, 2
    return ask, calls


def rows(n):
    return [dict(question=f"q{i}", answer="yes") for i in range(n)]


def test_stops_early_and_counts_tokens(tmp_path):
    ask, calls = fake({"old": .95, "bad": .4})
    r = compare(rows(1000), "old", "bad", checks.exact, models.Saved(tmp_path / "a.jsonl", ask), workers=1)
    assert r["answer"] == "keep" and r["questions"] == 50 and len(calls) == 100
    assert r["tokens"]["old"] == [500, 100] and money([1e6, 1e6], (1, 2)) == 3
    assert len(r["lost"]) - r["won"] == -round(r["gap"] * 50)


def test_too_few_questions_is_never_a_yes(tmp_path):
    ask, _ = fake({"old": .8, "new": .8})
    assert compare(rows(60), "old", "new", checks.exact, models.Saved(tmp_path / "a", ask), drop=.02)["answer"] == "too close"
    with pytest.raises(ValueError):
        compare(rows(20), "old", "new", checks.exact, ask)


def test_second_run_pays_nothing(tmp_path):
    q = tmp_path / "q.jsonl"
    q.write_text("\n".join(map(json.dumps, rows(300))))
    ask, calls = fake({"old": 1, "new": 1})
    a = [str(q), "--now", "old", "--new", "new", "--check", "exact", "--out", str(tmp_path / "r.html"), "--saved", str(tmp_path / "s.jsonl"), "--price-now", "1", "2", "--price-new", ".1", ".2", "--monthly", "100000"]
    r = main(a, ask)
    paid = len(calls)
    assert main(a, ask)["answer"] == r["answer"] == "switch" and len(calls) == paid == 2 * r["questions"]
    page = (tmp_path / "r.html").read_text(encoding="utf8")
    assert "Yes, switch" in page and "At 100,000 questions a month" in page


def test_report_escapes_model_output(tmp_path):
    ask = lambda m, p, k: ("<script>x</script>" if m == "new" else "yes", 1, 1)
    r = compare(rows(200), "old", "new", checks.exact, models.Saved(tmp_path / "s", ask))
    assert "<script>" not in report.html(r)


def test_claude_refusal_is_an_empty_answer(monkeypatch):
    class R:
        stop_reason, content = "refusal", []
        usage = type("U", (), dict(input_tokens=5, output_tokens=0))
    monkeypatch.setattr(models, "_client", type("C", (), dict(messages=type("M", (), dict(create=staticmethod(lambda **k: R))))))
    assert models.ask("claude-opus-5-6", "hi") == ("", 5, 0)
    with pytest.raises(ValueError):
        models.ask("something", "hi")
