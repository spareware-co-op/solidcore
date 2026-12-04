"""Compare the full outputs of the cases read to their cause (scratch, never committed).

usage: python cmp_full.py LIBM CLIB CROSS CASES DISAGREE OUT
  LIBM, CLIB, CROSS  dirs of <unit>.outputs.jsonl ({"name", "out": Debug of the Output})
  CASES              "unit<TAB>case" lines: every case to read
  DISAGREE           the a-DISAGREE lines among them (compared libm against CROSS, the C
                     library's build on libm's inputs; the others libm against CLIB)
  OUT                one file per unit: OUT/<unit>.txt

Each named float array is compared element by element: every moved element with its old and
new value, its distance in ulps, and |d| over the array's largest finite magnitude (S). Each
integer array likewise. Errors, deferrals, rejections and the topology record are compared as
text.
"""
import json
import math
import os
import re
import struct
import sys
from collections import defaultdict


def load(d, unit):
    out = {}
    p = os.path.join(d, f"{unit}.outputs.jsonl")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.strip():
                v = json.loads(line)
                out[v["name"]] = v["out"]
    return out


def block(text, field):
    i = text.find(field + ": ")
    if i < 0:
        return ""
    j = i + len(field) + 2
    if text[j] != "{":
        return text[j:text.find(",", j)]
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j:k + 1]
    return text[j:]


def num(s):
    s = s.strip()
    return {"inf": math.inf, "-inf": -math.inf, "NaN": math.nan}.get(s, None) if s in ("inf", "-inf", "NaN") else float(s)


def arrays(text, field):
    b = block(text, field)
    return {m.group(1): [x for x in m.group(2).split(",") if x.strip()] for m in re.finditer(r'"([^"]+)": \[([^\]]*)\]', b)}


def rest(text):
    """the Output's Debug text with its values and ints taken out"""
    t = text
    for f in ("values", "ints"):
        b = block(t, f)
        if b:
            t = t.replace(f + ": " + b, f + ": <...>", 1)
    return t


def ulps(a, b):
    if not (math.isfinite(a) and math.isfinite(b)):
        return math.inf

    def key(x):
        i = struct.unpack("<q", struct.pack("<d", x))[0]
        return i if i >= 0 else -(i & 0x7FFFFFFFFFFFFFFF)

    return abs(key(a) - key(b))


def compare(w, label, a, b):
    if a is None or b is None:
        w.write(f"  {label}: missing ({'old' if a is None else 'new'})\n")
        return
    if a == b:
        w.write(f"  {label}: equal\n")
        return
    ra, rb = rest(a), rest(b)
    if ra != rb:
        w.write(f"  {label} other fields: {ra[:1500]}\n    -> {rb[:1500]}\n")
    va, vb = arrays(a, "values"), arrays(b, "values")
    for key in sorted(set(va) | set(vb)):
        x, y = va.get(key), vb.get(key)
        if x == y:
            continue
        if x is None or y is None:
            w.write(f"  {label} values.{key}: only in {'new' if x is None else 'old'}\n")
            continue
        fx, fy = [num(s) for s in x], [num(s) for s in y]
        s = max([abs(v) for v in fx + fy if math.isfinite(v)], default=0.0)
        nonfinite = sum(1 for v in fx if not math.isfinite(v))
        w.write(f"  {label} values.{key}: len {len(fx)} -> {len(fy)}, S {s:.6g}, non-finite elements {nonfinite}\n")
        moved = [(i, p, q) for i, (p, q) in enumerate(zip(fx, fy)) if not (p == q or (p != p and q != q))]
        for i, p, q in moved[:60]:
            r = abs(p - q) / s if s and math.isfinite(p) and math.isfinite(q) else math.inf
            w.write(f"    [{i}] {p!r} -> {q!r} ulps {ulps(p, q)} |d|/S {r:.3g}\n")
        if len(moved) > 60:
            w.write(f"    ... {len(moved)} moved in all\n")
        if len(fx) != len(fy):
            w.write(f"    tail old {x[len(y):][:20]} new {y[len(x):][:20]}\n")
    ia, ib = arrays(a, "ints"), arrays(b, "ints")
    for key in sorted(set(ia) | set(ib)):
        x, y = ia.get(key), ib.get(key)
        if x == y:
            continue
        if x is None or y is None:
            w.write(f"  {label} ints.{key}: only in {'new' if x is None else 'old'}\n")
            continue
        w.write(f"  {label} ints.{key}: len {len(x)} -> {len(y)}\n")
        moved = [(i, p.strip(), q.strip()) for i, (p, q) in enumerate(zip(x, y)) if p.strip() != q.strip()]
        for i, p, q in moved[:60]:
            w.write(f"    [{i}] {p} -> {q}\n")
        if len(moved) > 60:
            w.write(f"    ... {len(moved)} moved in all\n")
        if len(x) != len(y):
            w.write(f"    tail old {x[len(y):][:30]} new {y[len(x):][:30]}\n")


def main():
    libm, clib, cross, cases, disagree, out = sys.argv[1:7]
    os.makedirs(out, exist_ok=True)
    want = defaultdict(list)
    for line in open(cases, encoding="utf-8"):
        if line.strip():
            u, c = line.rstrip("\n").split("\t")
            want[u].append(c)
    dis = {tuple(l.rstrip("\n").split("\t")) for l in open(disagree, encoding="utf-8") if l.strip()}
    for unit, names in sorted(want.items()):
        a, b, x = load(libm, unit), load(clib, unit), load(cross, unit)
        with open(os.path.join(out, f"{unit}.txt"), "w", encoding="utf-8", newline="\n") as w:
            for name in names:
                w.write(f"== {name}\n")
                if (unit, name) in dis:
                    compare(w, "clib-on-libm-inputs -> libm", x.get(name), a.get(name))
                    compare(w, "clib (own inputs) -> libm", b.get(name), a.get(name))
                else:
                    compare(w, "clib -> libm", b.get(name), a.get(name))
    print("compared", sum(len(v) for v in want.values()), "cases")


if __name__ == "__main__":
    main()
