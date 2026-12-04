"""Read every golden case main named (scratch, never committed): the full stored, new and
cross lines and what in them moved, element by element.

usage: python read2.py ART EXPECTED OUT
  ART       the g3 artifacts: sort-libm/, sort-clib/, sort-cross/, sort-read/
  EXPECTED  the stored goldens (crates/goldens/expected)
  OUT       one file per unit: read/<unit>.txt

Cases read: every a-DISAGREE, b-STRUCTURAL and b-FAIL row of sort-read/sort.tsv, and every
moved case of blend.fillet_executive_p3 and topology.api_files. A write_bytes file
(topology.api_files `rec`: 0, 0, n, bytes...) is decoded: an ASCII file token by token (each
moved number with its relative move and its distance in ulps), a binary file by its moved
byte runs, each read as the 8-byte little-endian double that holds it.
"""
import json
import math
import os
import struct
import sys
from collections import defaultdict

NAMED_UNITS = {"blend.fillet_executive_p3", "topology.api_files"}
READ_KINDS = {"a-DISAGREE", "b-STRUCTURAL", "b-FAIL"}


def lines_by_case(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i == 0 or not line.strip():
                continue
            v = json.loads(line)
            v.pop("input_hash", None)
            out[v["case"]] = v
    return out


def inputs_by_case(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                v = json.loads(line)
                out[v["name"]] = v["inputs"]
    return out


def ulps(a, b):
    if not (math.isfinite(a) and math.isfinite(b)):
        return float("inf")

    def key(x):
        i = struct.unpack("<q", struct.pack("<d", x))[0]
        return i if i >= 0 else -(i & 0x7FFFFFFFFFFFFFFF)

    return abs(key(a) - key(b))


def short(x, n=600):
    s = json.dumps(x) if not isinstance(x, str) else x
    return s if len(s) <= n else s[:n] + f"... ({len(s)} chars)"


def num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    return {"NaN": float("nan"), "inf": float("inf"), "-inf": float("-inf")}.get(x)


def file_of(rec):
    if not isinstance(rec, list) or len(rec) < 3 or rec[0] != 0 or rec[1] != 0:
        return None
    return bytes(c & 0xFF for c in rec[3:])


def is_text(b):
    return all(c in (9, 10, 13) or 32 <= c < 127 for c in b)


def read_file_move(w, a, b):
    w.write(f"    file: {len(a)} -> {len(b)} bytes, {'ASCII' if is_text(a) else 'binary'}\n")
    if is_text(a) and is_text(b):
        ta, tb = a.decode().split(), b.decode().split()
        w.write(f"    tokens: {len(ta)} -> {len(tb)}\n")
        if len(ta) != len(tb):
            import difflib

            for line in list(difflib.unified_diff(a.decode().splitlines(), b.decode().splitlines(), lineterm="", n=1))[:120]:
                w.write(f"      {line}\n")
            return
        moved = [(i, x, y) for i, (x, y) in enumerate(zip(ta, tb)) if x != y]
        nonnum = 0
        worst_rel, worst_ulps = 0.0, 0
        for i, x, y in moved:
            try:
                fx, fy = float(x), float(y)
            except ValueError:
                nonnum += 1
                w.write(f"      token {i}: {x!r} -> {y!r} (not a number)\n")
                continue
            scale = max(abs(fx), abs(fy))
            rel = abs(fx - fy) / scale if scale else 0.0
            u = ulps(fx, fy)
            worst_rel, worst_ulps = max(worst_rel, rel), max(worst_ulps, u)
        w.write(f"    moved tokens {len(moved)} (not numbers {nonnum}); worst relative {worst_rel:.3g}, worst ulps {worst_ulps}\n")
        for i, x, y in moved[:60]:
            ctx = " ".join(ta[max(0, i - 3):i])
            w.write(f"      token {i} after [{ctx}]: {x} -> {y}\n")
        return
    if len(a) != len(b):
        w.write("    binary lengths differ\n")
        return
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    runs = []
    for i in diff:
        if runs and i - runs[-1][1] <= 8:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    w.write(f"    moved bytes {len(diff)} in {len(runs)} runs (each double's place inferred; the file read and written as ASCII is in binary-as-ascii.txt)\n")
    for s, e in runs[:20]:
        best = None
        for start in range(max(0, e - 7), s + 1):
            if start + 8 > len(a):
                continue
            (x,) = struct.unpack("<d", a[start:start + 8])
            (y,) = struct.unpack("<d", b[start:start + 8])
            if not (math.isfinite(x) and math.isfinite(y)) or max(abs(x), abs(y)) == 0:
                continue
            rel = abs(x - y) / max(abs(x), abs(y))
            if best is None or rel < best[0]:
                best = (rel, start, x, y)
        hx = f"{a[s:e + 1].hex()} -> {b[s:e + 1].hex()}"
        if best is None:
            w.write(f"      bytes {s}..{e}: {hx}\n")
        else:
            w.write(f"      bytes {s}..{e}: {hx}; as the double at {best[1]}: {best[2]!r} -> {best[3]!r}\n")


def element_diff(w, label, old, new):
    for field in ["error", "deferred", "rejected"]:
        if old.get(field) != new.get(field):
            w.write(f"    {label} {field}: {short(old.get(field))} -> {short(new.get(field))}\n")
    if old.get("topology") != new.get("topology"):
        to, tn = old.get("topology") or {}, new.get("topology") or {}
        if isinstance(to, dict) and isinstance(tn, dict):
            for k in sorted(set(to) | set(tn)):
                if to.get(k) != tn.get(k):
                    w.write(f"    {label} topology.{k}: {short(to.get(k), 300)} -> {short(tn.get(k), 300)}\n")
        else:
            w.write(f"    {label} topology: {short(to)} -> {short(tn)}\n")
    io, inn = old.get("ints") or {}, new.get("ints") or {}
    for k in sorted(set(io) | set(inn)):
        a, b = io.get(k), inn.get(k)
        if a == b:
            continue
        if k == "rec" and file_of(a) is not None and file_of(b) is not None:
            w.write(f"    {label} ints.rec: a written file\n")
            read_file_move(w, file_of(a), file_of(b))
            continue
        if isinstance(a, list) and isinstance(b, list):
            w.write(f"    {label} ints.{k}: len {len(a)} -> {len(b)}\n")
            moved = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
            for i, x, y in moved[:80]:
                w.write(f"      [{i}] {x} -> {y}\n")
            if len(a) != len(b):
                w.write(f"      tail old {short(a[len(b):], 300)} new {short(b[len(a):], 300)}\n")
        else:
            w.write(f"    {label} ints.{k}: {short(a)} -> {short(b)}\n")
    vo, vn = old.get("values") or {}, new.get("values") or {}
    for k in sorted(set(vo) | set(vn)):
        a, b = vo.get(k), vn.get(k)
        if a == b:
            continue
        if isinstance(a, list) and isinstance(b, list):
            na, nb = [num(x) for x in a], [num(x) for x in b]
            s = max([abs(x) for x in na + nb if x is not None and math.isfinite(x)], default=0.0)
            w.write(f"    {label} values.{k}: len {len(a)} -> {len(b)}, S {s:.6g}\n")
            for i, (x, y) in enumerate(zip(na, nb)):
                if x != y and not (x != x and y != y):
                    if x is None or y is None:
                        w.write(f"      [{i}] {a[i]!r} -> {b[i]!r}\n")
                        continue
                    r = abs(x - y) / s if s and math.isfinite(x) and math.isfinite(y) else float("inf")
                    w.write(f"      [{i}] {x!r} -> {y!r} |d|/S {r:.3g} ulps {ulps(x, y)}\n")
            if len(a) != len(b):
                w.write(f"      tail old {short(a[len(b):], 300)} new {short(b[len(a):], 300)}\n")
        else:
            w.write(f"    {label} values.{k}: {short(a, 400)} -> {short(b, 400)}\n")


def main():
    art, expected, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    rows = defaultdict(list)
    with open(os.path.join(art, "sort-read", "sort.tsv"), encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and (p[2] in READ_KINDS or p[0] in NAMED_UNITS):
                rows[p[0]].append((p[1], p[2], p[3] if len(p) > 3 else ""))
    for unit, cases in sorted(rows.items()):
        stored = lines_by_case(os.path.join(expected, f"{unit}.jsonl"))
        now = lines_by_case(os.path.join(art, "sort-libm", "goldens-libm", f"{unit}.jsonl"))
        cross = lines_by_case(os.path.join(art, "sort-cross", "goldens-cross", f"{unit}.jsonl"))
        ia = inputs_by_case(os.path.join(art, "sort-libm", "inputs-libm", f"{unit}.inputs.jsonl"))
        ib = inputs_by_case(os.path.join(art, "sort-clib", "inputs-clib", f"{unit}.inputs.jsonl"))
        with open(os.path.join(out, f"{unit}.txt"), "w", encoding="utf-8", newline="\n") as w:
            for case, kind, detail in cases:
                w.write(f"== {case} {kind} {detail}\n")
                old, new = stored.get(case, {}), now.get(case, {})
                if kind.startswith("a-"):
                    w.write(f"  inputs libm: {short(ia.get(case), 1500)}\n")
                    w.write(f"  inputs clib: {short(ib.get(case), 1500)}\n")
                    w.write(f"  stored: {short(old, 1500)}\n")
                    w.write(f"  libm:   {short(new, 1500)}\n")
                    w.write(f"  clib on libm's inputs: {short(cross.get(case), 1500)}\n")
                    element_diff(w, "libm -> clib-on-libm-inputs", new, cross.get(case, {}))
                    element_diff(w, "stored -> libm", old, new)
                else:
                    if unit != "topology.api_files":
                        w.write(f"  stored: {short(old, 1500)}\n")
                        w.write(f"  libm:   {short(new, 1500)}\n")
                    element_diff(w, "stored -> libm", old, new)
    print("read", sum(len(v) for v in rows.values()), "cases in", len(rows), "units")


if __name__ == "__main__":
    main()
