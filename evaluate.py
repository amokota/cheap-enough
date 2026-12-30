"""Check the test on public results: 11 models, five sets of questions (RouterBench, Hu et al. 2024).

    curl -L -o data/routerbench.pkl https://huggingface.co/datasets/withmartian/routerbench/resolve/main/routerbench_0shot.pkl
"""
import itertools
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from cheap_enough.stats import limits_for, looks


class Safe(pickle.Unpickler):
    """A pickle can run code. This one may only build pandas and numpy objects."""

    def find_class(self, module, name):
        if module.split(".")[0] in ("pandas", "numpy") or (module, name) == ("builtins", "slice"):
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"blocked: {module}.{name}")


def stop(D, drop, cap):
    """The test in cheap_enough.stats, for many shuffled runs at once."""
    ks, lim = looks(cap), limits_for(drop, cap)
    a, b = D.cumsum(1), (D**2).cumsum(1)
    n, r = np.full(len(D), cap), np.zeros(len(D), int)
    for k, z in zip(ks, lim):
        mean = a[:, k - 1] / k
        var = np.maximum(b[:, k - 1] / k - mean**2, drop * (1 - drop)) * k / (k - 1)
        s, on = (mean + drop) / np.sqrt(var / k), (r == 0) & (n == cap)
        for sign in (1, -1):
            hit = on & (sign * s >= z) & (r == 0)
            n[hit], r[hit] = k, sign
    return n, r


def fixed(D, drop, N, z=1.645):
    X = D[:, :N] + drop
    s = X.mean(1) / (X.std(1) / np.sqrt(N) + 1e-9)
    return np.full(len(D), N), np.where(s > z, 1, np.where(s < -z, -1, 0))


def peek(D, drop, cap, z=1.645):
    """What people do by hand: look after every question from the 20th and stop when it looks certain."""
    X, k = D[:, :cap] + drop, np.arange(1, cap + 1)
    mean = X.cumsum(1) / k
    s = mean / np.sqrt(np.maximum((X**2).cumsum(1) / k - mean**2, 1e-9) / k)
    s[:, :20] = 0
    hit = np.abs(s) > z
    i = np.where(hit.any(1), hit.argmax(1), cap - 1)
    return i + 1, np.where(hit.any(1), np.sign(s[np.arange(len(D)), i]), 0).astype(int)


def main(path="data/routerbench.pkl", drop=0.05, cap=1000, runs=60):
    t = Safe(open(path, "rb")).load()
    models = [c for c in t.columns if "|" not in c and c not in ("sample_id", "prompt", "eval_name", "oracle_model_to_route_to")]
    S = t[models].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy(float)
    C = t[[m + "|total_cost" for m in models]].to_numpy(float)
    task = t.eval_name.str.replace(r"^mmlu.*", "mmlu", regex=True).to_numpy()
    ways = {"this test": lambda D: stop(D, drop, cap), "peeking": lambda D: peek(D, drop, cap)}
    ways.update({f"fixed {N}": (lambda D, N=N: fixed(D, drop, N)) for N in (100, 200, 300, 400, 500, 700, 1000)})
    out = {}
    for part, names in (("used to choose the method", ("grade-school-math", "arc-challenge")), ("held out", ("mmlu", "hellaswag", "winogrande"))):
        rng, got, pairs = np.random.default_rng(3), {w: [] for w in ways}, 0
        for name in names:
            I = np.where(task == name)[0]
            mean, cost = S[I].mean(0), C[I].mean(0)
            for new, now in itertools.permutations(range(len(models)), 2):
                if cost[new] >= cost[now] or mean[now] <= 0.4:
                    continue
                d = S[I, new] - S[I, now]
                truth, pairs = (1 if d.mean() > -drop else -1), pairs + 1
                D = np.stack([d[rng.permutation(len(d))[:1000]] for _ in range(runs)])
                for w, f in ways.items():
                    n, r = f(D)
                    got[w].append((n.mean(), (r == truth).mean(), ((r != 0) & (r != truth)).mean(), abs(d.mean() + drop) < 0.02))
        print(f"\n{part}: {pairs} pairs of models x {runs} shuffles")
        for w, q in got.items():
            q = np.array(q, float)
            near = q[q[:, 3] == 1]
            row = dict(questions=round(q[:, 0].mean()), median=round(np.median(q[:, 0])), right=round(100 * q[:, 1].mean(), 1), wrong=round(100 * q[:, 2].mean(), 2), wrong_near_limit=round(100 * near[:, 2].mean(), 1))
            out.setdefault(part, dict(pairs=pairs))[w] = row
            print(f"  {w:10} questions {row['questions']:5} (median {row['median']:4})  right {row['right']:5}%  wrong {row['wrong']:5}%  wrong when near the limit {row['wrong_near_limit']}%")
    Path("reports").mkdir(exist_ok=True)
    json.dump(out, open("reports/evaluation.json", "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
