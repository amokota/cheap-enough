"""Ask both models in small batches and stop as soon as the answer is certain."""
import random
from concurrent.futures import ThreadPoolExecutor

from .stats import Test


def compare(rows, now, new, score, ask, drop=0.05, cap=1000, limit=400, workers=4, seed=0, say=lambda *_: None):
    """rows: list of dicts with 'question' (and what `score` needs). ask(model, prompt, limit) -> dict(text, tokens_in, tokens_out)."""
    if len(rows) < 50:
        raise ValueError("at least 50 questions are needed")
    rows = list(rows)
    random.Random(seed).shuffle(rows)  # a sorted file would let the first block decide
    test, use = Test(drop, cap), {now: [0, 0], new: [0, 0]}
    good, lost, won, order = {now: 0.0, new: 0.0}, [], 0, (now, new)
    while test.answer is None and test.n < len(rows):
        batch = rows[test.n:min(test.next_look(), len(rows))]
        got = {}
        with ThreadPoolExecutor(workers) as pool:
            for model in order:  # one model at a time: a small computer holds only one
                got[model] = list(pool.map(lambda r: ask(model, r["question"], limit), batch))
        order = order[::-1]  # start the next batch with the model that is already loaded
        for i, row in enumerate(batch):
            s = {}
            for model in (now, new):
                a = got[model][i]
                use[model][0] += a["tokens_in"]
                use[model][1] += a["tokens_out"]
                s[model] = float(score(a["text"], row))
                good[model] += s[model]
            if s[new] < s[now]:
                lost.append(dict(question=row["question"], answer=row.get("answer"), now=got[now][i]["text"], new=got[new][i]["text"]))
            won += s[new] > s[now]
            test.add(s[new] - s[now])
        say(test)
    test.finish()
    return dict(answer=test.answer, questions=test.n, available=len(rows), drop=drop, cap=cap, now=now, new=new,
                right_now=good[now] / test.n, right_new=good[new] / test.n, gap=test.total / test.n,
                history=test.history, tokens=use, lost=lost, won=won)


def money(tokens, price):
    """price: dollars per million tokens in and out."""
    return (tokens[0] * price[0] + tokens[1] * price[1]) / 1e6
