"""Build examples/routing.jsonl: 1,000 real car complaints, and the department the US agency filed each under.

Needs the public complaint file: https://static.nhtsa.gov/odi/ffdd/cmpl/COMPLAINTS_RECEIVED_2025-2026.zip
"""
import io
import json
import random
import re
import sys
import zipfile

PARTS = {"A": ("ENGINE",), "B": ("POWER TRAIN",), "C": ("SERVICE BRAKES",), "D": ("STEERING",), "E": ("ELECTRICAL SYSTEM",), "F": ("AIR BAGS",), "G": ("EXTERIOR LIGHTING",), "H": ("VISIBILITY/WIPER", "VISIBILITY")}
NAMES = dict(A="Engine", B="Transmission and drivetrain", C="Brakes", D="Steering", E="Electrical system", F="Air bags", G="Exterior lights", H="Windows, mirrors and wipers")
ASK = "A car owner wrote this complaint. Which department should get it?\n\n{list}\n\nComplaint: {text}\n\nReply with the letter only."


def main(path):
    z = zipfile.ZipFile(path)
    by, count = {}, {}
    for line in io.TextIOWrapper(z.open(z.infolist()[0]), encoding="latin1"):
        c = line.split("\t")
        if len(c) > 19:
            count[c[1]] = count.get(c[1], 0) + 1
            by[c[1]] = (c[11], c[19])
    pool = {k: [] for k in PARTS}
    for i, (part, text) in by.items():
        letter = next((k for k, v in PARTS.items() if part.split(":")[0] in v), None)
        text = re.sub(r"\s+", " ", text).strip()
        # one department only, short enough to read, no phone numbers, e-mail addresses or car numbers
        if letter and count[i] == 1 and 80 <= len(text) <= 700 and not re.search(r"@|\b[A-HJ-NPR-Z0-9]{11,17}\b|\d{3}\W?\d{3}\W?\d{4}|\bmy name\b", text, re.I):
            pool[letter].append(text)
    rng, rows = random.Random(4), []
    for k in PARTS:
        rows += [(k, t) for t in rng.sample(sorted(pool[k]), 125)]
    rng.shuffle(rows)
    menu = "\n".join(f"{k}. {v}" for k, v in NAMES.items())
    with open("examples/routing.jsonl", "w", encoding="utf8") as f:
        for k, t in rows:
            f.write(json.dumps(dict(question=ASK.format(list=menu, text=t), answer=k), ensure_ascii=False) + "\n")
    print({k: len(v) for k, v in pool.items()})


if __name__ == "__main__":
    main(sys.argv[1])
