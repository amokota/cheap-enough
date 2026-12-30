"""Decide with as few questions as possible whether a new model is at most `drop` worse than the one in use.

Both models answer the same questions. For each question d = new score - old score, between -1 and 1.
The test looks at the data only at a few planned moments. Looking often makes lucky streaks count, so the
limits at each look are stricter than those of a single test; `calibrate.py` sets them by simulation.
"""
import json
import math
from pathlib import Path

LIMITS = json.loads((Path(__file__).parent / "limits.json").read_text())


def looks(cap):
    """Moments to look at the data: 50 questions, then steps of about 1.5x, up to the cap."""
    out, n = [], 50
    while n < cap * 0.8:
        out.append(n)
        n = int(round(n * 1.5 / 5) * 5)
    return out + [cap]


def z_value(total, squares, n, drop):
    """Distance from the limit, in standard errors.

    The spread is never taken below drop*(1-drop): with a true gap of exactly -drop it cannot be smaller,
    and trusting a tiny observed spread is what makes the ordinary test wrong when models rarely differ.
    """
    mean = total / n
    var = max(squares / n - mean * mean, drop * (1 - drop)) * n / (n - 1)
    return (mean + drop) / math.sqrt(var / n)


def limits_for(drop, cap):
    key = f"{drop:g}/{cap}"
    if key not in LIMITS:
        have = ", ".join(sorted(LIMITS))
        raise ValueError(f"no limits for drop/cap {key}; run calibrate.py or use one of: {have}")
    return LIMITS[key]


class Test:
    __test__ = False  # not a pytest class

    """Feed differences one at a time; `answer` is None until the test is over."""

    def __init__(self, drop=0.05, cap=1000):
        self.drop, self.cap = drop, cap
        self.looks, self.z = looks(cap), limits_for(drop, cap)
        self.n, self.total, self.squares = 0, 0.0, 0.0
        self.answer, self.history = None, []

    def next_look(self):
        return next((k for k in self.looks if k > self.n), None)

    def add(self, d):
        if self.answer:
            return self.answer
        if not -1 <= d <= 1:
            raise ValueError("scores must lie between 0 and 1")
        self.n += 1
        self.total += d
        self.squares += d * d
        if self.n in self.looks:
            z = z_value(self.total, self.squares, self.n, self.drop)
            limit = self.z[self.looks.index(self.n)]
            half = limit * (self.total / self.n + self.drop) / z if z else None
            self.history.append(dict(n=self.n, gap=self.total / self.n, half=abs(half) if half else None))
            if z >= limit:
                self.answer = "switch"
            elif z <= -limit:
                self.answer = "keep"
            elif self.n == self.cap:
                self.answer = "too close"
        return self.answer

    def finish(self):
        """Out of questions before the cap: no claim is made."""
        self.answer = self.answer or "too close"
        return self.answer
