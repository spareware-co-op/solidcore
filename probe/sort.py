"""Sort every golden case the maths through libm moves (scratch, never committed).

usage: python sort.py ART EXPECTED OUT
  ART       the sort run's artifacts: sort-libm/, sort-clib/, sort-cross/
  EXPECTED  the clib commit's crates/goldens/expected (the stored goldens)
  OUT       where the per-case table (sort.tsv) and the counts (counts.txt) go

A case moved when its line in sort-libm/goldens-libm differs from EXPECTED, both read as
JSON without the "input_hash" key the probe runner's bless adds. For each moved case:
  (a) its inputs differ between the two builds (inputs-libm vs inputs-clib): the clib build
      was run on libm's inputs against libm's outputs; the case AGREES when that cross bless
      left its line unchanged (sort-cross/goldens-cross equal to goldens-libm), else it
      DISAGREES (a real difference, to read to its cause);
  (b) same inputs: the largest distance in ulps between the stored and the new floats
      (values, and the sums of block-stored arrays, reported apart); any other field that
      differs (ints, error, topology, deferred, a length, a missing key) is STRUCTURAL.
"""
import json
import os
import struct
import sys
from collections import Counter, defaultdict


def lines_by_case(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i == 0:
                continue
            line = line.rstrip("\n")
            if not line:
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


def ordered(x):
    b = struct.unpack("<q", struct.pack("<d", x))[0]
    return b if b >= 0 else -(b & 0x7FFFFFFFFFFFFFFF)


def ulps(a, b):
    if a == b:
        return 0
    if a != a and b != b:
        return 0
    if a != a or b != b or a in (float("inf"), float("-inf")) or b in (float("inf"), float("-inf")):
        return float("inf")
    return abs(ordered(a) - ordered(b))


class Worst:
    def __init__(self):
        self.values = 0
        self.blocks = 0
        self.structural = []
        self.where = ""

    def float_pair(self, a, b, key, in_block):
        d = ulps(float(a), float(b))
        if in_block:
            self.blocks = max(self.blocks, d)
        elif d > self.values:
            self.values = d
            self.where = f"{key}: {a!r} -> {b!r}"


def walk(old, new, key, w, in_values=False, in_block=False):
    """Floats are compared in ulps only under `values`; everything else must be equal."""
    if not in_values:
        if isinstance(old, dict) and isinstance(new, dict) and key == "":
            if set(old) != set(new):
                w.structural.append("keys")
                return
            for k in old:
                walk(old[k], new[k], k, w, k == "values", False)
            return
        if old != new:
            w.structural.append(key)
        return
    if isinstance(old, bool) or isinstance(new, bool) or old is None or new is None:
        if old != new:
            w.structural.append(key)
        return
    if isinstance(old, (int, float)) and isinstance(new, (int, float)):
        w.float_pair(old, new, key, in_block)
        return
    if isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            w.structural.append(f"{key}.len")
            return
        for i, (a, b) in enumerate(zip(old, new)):
            walk(a, b, f"{key}[{i}]", w, True, in_block)
        return
    if isinstance(old, dict) and isinstance(new, dict):
        if set(old) != set(new):
            w.structural.append(f"{key}.keys")
            return
        for k in old:
            if k == "n":
                if old[k] != new[k]:
                    w.structural.append(f"{key}.n")
                continue
            walk(old[k], new[k], f"{key}.{k}", w, True, in_block or k == "blocks")
        return
    if old != new:
        w.structural.append(key)


def main():
    art, expected, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    libm_dir = os.path.join(art, "sort-libm", "goldens-libm")
    cross_dir = os.path.join(art, "sort-cross", "goldens-cross")
    in_libm = os.path.join(art, "sort-libm", "inputs-libm")
    in_clib = os.path.join(art, "sort-clib", "inputs-clib")
    with open(os.path.join(art, "sort-libm", "moved-libm.txt"), encoding="utf-8") as f:
        units = [u.strip() for u in f if u.strip()]
    rows = []
    counts = Counter()
    per_unit = defaultdict(Counter)
    for unit in units:
        stored = lines_by_case(os.path.join(expected, f"{unit}.jsonl"))
        now = lines_by_case(os.path.join(libm_dir, f"{unit}.jsonl"))
        cross = lines_by_case(os.path.join(cross_dir, f"{unit}.jsonl"))
        ia = inputs_by_case(os.path.join(in_libm, f"{unit}.inputs.jsonl"))
        ib = inputs_by_case(os.path.join(in_clib, f"{unit}.inputs.jsonl"))
        for case in sorted(set(stored) | set(now)):
            if stored.get(case) == now.get(case):
                continue
            if case not in stored or case not in now:
                kind, detail = "ADDED-OR-REMOVED", ""
            elif case not in ia or case not in ib:
                kind, detail = "NO-INPUTS", ""
            elif ia[case] != ib[case]:
                if cross.get(case) == now.get(case):
                    kind, detail = "a-AGREE", ""
                else:
                    w = Worst()
                    walk(now[case], cross.get(case, {}), "", w)
                    kind = "a-DISAGREE"
                    detail = f"structural={','.join(w.structural[:4])} values_ulps={w.values} {w.where}"
            else:
                w = Worst()
                walk(stored[case], now[case], "", w)
                if w.structural:
                    kind = "b-STRUCTURAL"
                elif w.values <= 1 and w.blocks <= 1:
                    kind = "b-1ULP"
                else:
                    kind = "b-BEYOND"
                detail = (
                    f"structural={','.join(w.structural[:4])} values_ulps={w.values} "
                    f"block_ulps={w.blocks} {w.where}"
                )
            counts[kind] += 1
            per_unit[unit][kind] += 1
            rows.append((unit, case, kind, detail))
    with open(os.path.join(out, "sort.tsv"), "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    with open(os.path.join(out, "counts.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"units {len(units)}, cases {len(rows)}\n")
        for k, v in sorted(counts.items()):
            f.write(f"{k} {v}\n")
        f.write("\nper unit:\n")
        for unit in units:
            f.write(f"{unit} " + " ".join(f"{k}={v}" for k, v in sorted(per_unit[unit].items())) + "\n")
    print(open(os.path.join(out, "counts.txt"), encoding="utf-8").read())


if __name__ == "__main__":
    main()
