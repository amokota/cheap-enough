"""Find the limits. For every (drop, cap) the wrong answer must come up at most 5% of the time in the worst case:
the true gap sits exactly on the limit, for models that differ on few or on many questions."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, ".")
OUT = "cheap_enough/limits.json"


def looks(cap):
    out, n = [], 50
    while n < cap * 0.8:
        out.append(n)
        n = int(round(n * 1.5 / 5) * 5)
    return out + [cap]


def paths(drop, ks, up, runs, rng):
    """z at every look when the new model wins `up` of the questions and loses up+drop of them."""
    win = lose = np.zeros(runs)
    prev, zs = 0, []
    for k in ks:
        w = rng.binomial(k - prev, up, runs)
        l = rng.binomial(k - prev - w, (up + drop) / (1 - up))
        win, lose, prev = win + w, lose + l, k
        mean = (win - lose) / k
        var = np.maximum((win + lose) / k - mean**2, drop * (1 - drop)) * k / (k - 1)
        zs.append((mean + drop) / np.sqrt(var / k))
    return np.array(zs)


def spend(ks, alpha, rng, runs=300000):
    """Limits for a smooth random walk, spending the error as alpha*sqrt(share of questions)."""
    w, alive, prev, spent, out = np.zeros(runs), np.ones(runs, bool), 0, 0.0, []
    for k in ks:
        w += rng.normal(size=runs) * np.sqrt(k - prev)
        prev, z = k, w / np.sqrt(k)
        target = alpha * (k / ks[-1]) ** 0.5
        out.append(np.sort(z[alive])[-max(int((target - spent) * runs), 1)])
        alive &= z < out[-1]
        spent = target
    return np.array(out)


def error(zs, lim):
    """Share of runs that cross one side before the other; both sides are wrong or right only by a hair, take the larger."""
    up, down = zs >= lim[:, None], zs <= -lim[:, None]
    fu = np.where(up.any(0), up.argmax(0), 99)
    fd = np.where(down.any(0), down.argmax(0), 99)
    return max((fu < fd).mean(), (fd < fu).mean())


def one(job):
    drop, cap = job
    rng, ks = np.random.default_rng(int(drop * 1000) * 10000 + cap), looks(cap)
    rates = [r for r in (0, .002, .005, .01, .02, .03, .05, .08, .12, .2, .3, .4) if 2 * r + drop < 1]
    Z = [paths(drop, ks, r, 60000, rng) for r in rates]
    alpha = 0.05
    while True:
        lim = spend(ks, alpha, np.random.default_rng(1))
        worst = max(error(z, lim) for z in Z)
        if worst <= 0.049:
            break
        alpha *= max(0.8, 0.047 / worst)
    fresh = max(error(paths(drop, ks, r, 60000, rng), lim) for r in rates)
    return f"{drop:g}/{cap}", [round(float(v), 3) for v in lim], round(alpha, 4), worst, fresh


if __name__ == "__main__":
    jobs = [(d, c) for d in (.02, .03, .05, .1) for c in (200, 300, 500, 1000, 2000)]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(one, jobs))
    for key, lim, alpha, worst, fresh in rows:
        print(f"{key:10} alpha {alpha:.4f} worst error {worst:.3f}, on new runs {fresh:.3f}")
    json.dump({k: v for k, v, *_ in rows}, open(OUT, "w"), indent=0)
