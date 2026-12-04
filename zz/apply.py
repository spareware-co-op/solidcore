"""Apply a goldens bless case by case (scratch tool for the runner; never committed).

usage: python3 -I apply.py ORIG BLESS OUT TSV KNOWN_W VERDICTS

ORIG: the goldens directory before the bless. BLESS: a copy of it after
`goldens --unit U --bless --goldens-dir BLESS` of every unit that moved. OUT: where the result
goes (may be ORIG). TSV: one line per case to bless (unit, case, kind, verdict, cause).
KNOWN_W: {"unit": {"case": "issue: what is wrong"}}, the cases kept out of the bless; each
loses its golden line and is listed in known_failing.json. VERDICTS: the verdicts applied
(e.g. "C" or "C,M"); with "C" alone the W cases are left as they are.

A blessed case takes the bless's line; every other line stays byte for byte as ORIG has it
(the harness would also add an input fingerprint to every legacy line of a blessed unit; that
is left to a later bless, so the diff is the blessed cases alone). Fails unless every case
the bless changed (beyond the fingerprint) is blessed or W, and every blessed case changed.
"""
import json
import os
import sys

orig, bless, out, tsv, known_w, verdicts = sys.argv[1:7]
verdicts = set(verdicts.split(","))
KF = "known_failing.json"


def lines(path):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    assert text.endswith("\n"), path
    ls = text[:-1].split("\n")
    head, cases = ls[0], {}
    order = []
    for raw in ls[1:]:
        name = json.loads(raw)["case"]
        assert name not in cases, (path, name)
        cases[name] = raw
        order.append(name)
    return head, cases, order


def bare(raw):
    v = json.loads(raw)
    v.pop("input_hash", None)
    return v


rows = {}
with open(tsv, encoding="utf-8") as f:
    assert f.readline() == "unit\tcase\tkind\tverdict\tcause\n"
    for line in f:
        unit, case, kind, verdict, cause = line.rstrip("\n").split("\t")
        assert verdict in ("M", "C") and cause, (unit, case)
        assert (unit, case) not in rows, (unit, case)
        rows[(unit, case)] = verdict
with open(known_w, encoding="utf-8") as f:
    w = json.load(f)
wcases = {(u, c) for u in w for c in w[u]}
assert not wcases & set(rows), wcases & set(rows)

# Every case the bless moved, over every unit: it must be blessed or W.
moved = set()
for name in sorted(os.listdir(bless)):
    if not name.endswith(".jsonl"):
        continue
    ho, co, _ = lines(os.path.join(orig, name))
    hb, cb, _ = lines(os.path.join(bless, name))
    assert ho == hb, name
    assert set(co) == set(cb), (name, set(co) ^ set(cb))
    unit = json.loads(ho)["unit"]
    assert name == unit + ".jsonl", name
    for case in co:
        # A stored fingerprint that changed is a move too (the harness compares it first).
        ho_hash = json.loads(co[case]).get("input_hash")
        hb_hash = json.loads(cb[case]).get("input_hash")
        if bare(co[case]) != bare(cb[case]) or (ho_hash is not None and ho_hash != hb_hash):
            moved.add((unit, case))
stray = moved - set(rows) - wcases
assert not stray, sorted(stray)[:20]
unmoved = (set(rows) | wcases) - moved
assert not unmoved, sorted(unmoved)[:20]

apply = {k for k, v in rows.items() if v in verdicts}
drop = wcases if "M" in verdicts else set()
units = sorted({u for u, _ in apply | drop})
n_set = n_drop = 0
for unit in units:
    name = unit + ".jsonl"
    ho, co, order = lines(os.path.join(orig, name))
    _, cb, _ = lines(os.path.join(bless, name))
    keep = []
    for case in order:
        if (unit, case) in drop:
            n_drop += 1
            continue
        if (unit, case) in apply:
            keep.append(cb[case])
            n_set += 1
        else:
            keep.append(co[case])
    with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([ho] + keep) + "\n")

with open(os.path.join(orig, KF), encoding="utf-8") as f:
    text = f.read()
known = json.loads(text)
assert json.dumps(known, indent=2, sort_keys=True) + "\n" == text, "known_failing.json layout"
if drop:
    for unit, case in sorted(drop):
        assert case not in known.get(unit, {}), (unit, case)
        entry = w[unit][case]
        assert entry.isascii() and ": " in entry and "—" not in entry, (unit, case)
        known.setdefault(unit, {})[case] = entry
with open(os.path.join(out, KF), "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(known, indent=2, sort_keys=True) + "\n")
print(f"moved {len(moved)}; set {n_set} lines in {len(units)} units; W dropped {n_drop}")
