"""Ways to score an answer from 0 to 1. Add your own with --check mymodule:function (answer, row) -> 0..1."""
import importlib
import re


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.%-]", " ", str(s).lower())).strip(" .")


def exact(text, row):
    return float(_norm(text) == _norm(row["answer"]))


def contains(text, row):
    return float(f" {_norm(row['answer'])} " in f" {_norm(text)} ")


def number(text, row):
    """The last number in the answer."""
    found = re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3})", "", text))
    return float(bool(found) and abs(float(found[-1]) - float(str(row["answer"]).replace(",", ""))) < 1e-6)


def choice(text, row):
    """A single letter: the one after 'answer', else the first letter standing alone."""
    m = re.search(r"answer\W+(?:is\W+)?\(?([A-J])\b", text, re.I) or re.search(r"\b([A-J])\b", text)
    return float(bool(m) and m[1].upper() == str(row["answer"]).strip().upper())


def get(name):
    if ":" in name:
        module, function = name.split(":")
        return getattr(importlib.import_module(module), function)
    return dict(exact=exact, contains=contains, number=number, choice=choice)[name]
