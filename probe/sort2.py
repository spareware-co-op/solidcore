"""Sort every golden case the maths through libm moves, by the yardstick of decision 32.112
item 8 (scratch, never committed; the rule was written into the decision before this ran).

usage: python sort2.py ART EXPECTED OUT
  ART       the sort run's artifacts: sort-libm/, sort-clib/, sort-cross/
  EXPECTED  the stored goldens (crates/goldens/expected)
  OUT       counts.txt, sort.tsv (one row per moved case), detail/<unit>.txt (every moved
            field of every moved case: stored -> new, its S and its ratio)

A case moved when its line in sort-libm/goldens-libm differs from EXPECTED (both read as JSON
without "input_hash", which a bless adds). Each moved case:
  (a) its dumped inputs differ between the builds: the C library's build was run on libm's
      inputs against libm's outputs (sort-cross/goldens-cross is that run's bless): AGREE
      when that left the line unchanged, else DISAGREE (read to its cause);
  (b) same inputs: STRUCTURAL when anything but a float moved (error, deferred, rejected,
      topology, ints, a key, an array's length, a block count); else each moved float
      a -> b must hold |a - b| <= 1e-9 S + f (f: the unit's documented floor for the key),
      S the size of the quantity it belongs to (the largest magnitude under its key in the
      stored and new lines; a mass_properties record split as certify::trim_tolerance scales
      it); a block-stored array's three sums against 1e-9 times the key's largest block
      absolute sum (the weighted sum times the block's length), plus f times the block's
      length. PASS when every moved float holds, else FAIL (read to its cause).
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

REL_TOL = 1e-9
BLOCK = 256
# the units' documented absolute floors (crates/goldens: UnitDiff::abs_floors), by unit and key
FLOORS = {
    "topology.assert_valid": {"edge_test13_max_gap": 1e-12, "vertex_test1_max_gap_3d": 1e-12},
}


def num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if x == "NaN":
        return float("nan")
    if x == "inf":
        return float("inf")
    if x == "-inf":
        return float("-inf")
    return None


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


def finite(xs):
    return [abs(x) for x in xs if x is not None and math.isfinite(x)]


def mass_scales(g, n):
    """S per index of a 12-value mass_properties record, from the stored and new records
    (area; volume and mass; R for a centroid coordinate; the largest moment for moments and
    products; R = sqrt(largest axial inertia / volume), or the largest centroid coordinate)."""
    both = [g, n]
    area = max(finite([r[0] for r in both]), default=0.0)
    vol = max(finite([r[i] for r in both for i in (1, 2)]), default=0.0)
    mom = max(finite([r[i] for r in both for i in range(6, 12)]), default=0.0)
    axial = max(finite([r[i] for r in both for i in (6, 7, 8)]), default=0.0)
    cen = max(finite([r[i] for r in both for i in (3, 4, 5)]), default=0.0)
    radius = math.sqrt(axial / vol) if vol > 0 else 0.0
    radius = max(radius, cen)
    return [area, vol, vol, radius, radius, radius] + [mom] * 6


class Case:
    def __init__(self, unit):
        self.unit = unit
        self.structural = []  # (field, stored, new)
        self.floats = []  # (field, a, b, S, ratio) every moved float
        self.fail = False
        self.worst = 0.0
        self.where = ""

    def float_move(self, field, a, b, s, f, weight=1.0, pad_len=1.0):
        if a == b or (a != a and b != b):
            return
        if not (math.isfinite(a) and math.isfinite(b)):
            self.floats.append((field, a, b, s, float("inf")))
            self.fail = True
            self.worst = float("inf")
            self.where = field
            return
        allowed = REL_TOL * weight * s + f * pad_len
        d = abs(a - b)
        ratio = d / allowed if allowed > 0 else float("inf")
        self.floats.append((field, a, b, s, ratio))
        if d > allowed:
            self.fail = True
        if ratio > self.worst:
            self.worst = ratio
            self.where = field


def compare(unit, old, new):
    c = Case(unit)
    for field in ["error", "deferred", "rejected", "topology", "ints"]:
        if old.get(field) != new.get(field):
            c.structural.append((field, old.get(field), new.get(field)))
    gv, nv = old.get("values") or {}, new.get("values") or {}
    floors = FLOORS.get(unit, {})
    for key in list(gv) + [k for k in nv if k not in gv]:
        field = f"values.{key}"
        if key not in gv or key not in nv:
            c.structural.append((field, gv.get(key), nv.get(key)))
            continue
        g, n = gv[key], nv[key]
        f = floors.get(key, 0.0)
        if isinstance(g, list) and isinstance(n, list):
            if len(g) != len(n):
                c.structural.append((field + ".len", len(g), len(n)))
                continue
            gn, nn = [num(x) for x in g], [num(x) for x in n]
            if any(x is None for x in gn + nn):
                if g != n:
                    c.structural.append((field, g, n))
                continue
            if key.endswith("mass_properties") and len(gn) == 12:
                scales = mass_scales(gn, nn)
            else:
                s = max(finite(gn + nn), default=0.0)
                scales = [s] * len(gn)
            for i, (a, b) in enumerate(zip(gn, nn)):
                c.float_move(f"{field}[{i}]", a, b, scales[i], f)
        elif isinstance(g, dict) and isinstance(n, dict):
            if g.get("n") != n.get("n") or len(g.get("blocks", [])) != len(n.get("blocks", [])):
                c.structural.append((field + ".n", g.get("n"), n.get("n")))
                continue
            total = g.get("n") or 0
            gb, nb = g.get("blocks", []), n.get("blocks", [])
            parsed = []
            for a, b in zip(gb, nb):
                pa, pb = [num(x) for x in a], [num(x) for x in b]
                if len(pa) != 3 or len(pb) != 3 or any(x is None for x in pa + pb):
                    c.structural.append((field + ".block", a, b))
                    parsed = None
                    break
                parsed.append((pa, pb))
            if parsed is None:
                continue
            s = max(finite([p[1] for pa_pb in parsed for p in pa_pb]), default=0.0)
            for i, (pa, pb) in enumerate(parsed):
                length = float(min(BLOCK, total - i * BLOCK)) if total else float(BLOCK)
                for j, name in enumerate(["sum", "abs_sum", "weighted_sum"]):
                    weight = length if j == 2 else 1.0
                    c.float_move(f"{field}.block[{i}].{name}", pa[j], pb[j], s, f, weight, length)
        elif g != n:
            c.structural.append((field, g, n))
    return c


def short(x, n=160):
    s = json.dumps(x) if not isinstance(x, str) else x
    return s if len(s) <= n else s[:n] + "..."


def main():
    art, expected, out = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(os.path.join(out, "detail"), exist_ok=True)
    libm_dir = os.path.join(art, "sort-libm", "goldens-libm")
    cross_dir = os.path.join(art, "sort-cross", "goldens-cross")
    in_libm = os.path.join(art, "sort-libm", "inputs-libm")
    in_clib = os.path.join(art, "sort-clib", "inputs-clib")
    with open(os.path.join(art, "sort-libm", "moved-libm.txt"), encoding="utf-8") as f:
        units = [u.strip() for u in f if u.strip()]
    rows = []
    counts = Counter()
    per_unit = defaultdict(Counter)
    passing_ratios = []
    for unit in units:
        stored = lines_by_case(os.path.join(expected, f"{unit}.jsonl"))
        now = lines_by_case(os.path.join(libm_dir, f"{unit}.jsonl"))
        cross = lines_by_case(os.path.join(cross_dir, f"{unit}.jsonl"))
        ia = inputs_by_case(os.path.join(in_libm, f"{unit}.inputs.jsonl"))
        ib = inputs_by_case(os.path.join(in_clib, f"{unit}.inputs.jsonl"))
        det = open(os.path.join(out, "detail", f"{unit}.txt"), "w", encoding="utf-8", newline="\n")
        for case in sorted(set(stored) | set(now)):
            if stored.get(case) == now.get(case):
                continue
            if case not in stored or case not in now:
                kind, detail, c = "ADDED-OR-REMOVED", "", None
            elif case not in ia or case not in ib:
                kind, detail, c = "NO-INPUTS", "", compare(unit, stored[case], now[case])
            elif ia[case] != ib[case]:
                if cross.get(case) == now.get(case):
                    kind, detail, c = "a-AGREE", "", None
                else:
                    c = compare(unit, now[case], cross.get(case, {}))
                    kind = "a-DISAGREE"
                    detail = f"libm vs clib-on-libm-inputs: structural={len(c.structural)} worst={c.worst:.3g} at {c.where}"
            else:
                c = compare(unit, stored[case], now[case])
                if c.structural:
                    kind = "b-STRUCTURAL"
                elif c.fail:
                    kind = "b-FAIL"
                else:
                    kind = "b-PASS"
                    passing_ratios.append(c.worst)
                detail = f"structural={len(c.structural)} worst={c.worst:.3g} at {c.where}"
            counts[kind] += 1
            per_unit[unit][kind] += 1
            rows.append((unit, case, kind, detail))
            det.write(f"== {case} {kind} {detail}\n")
            if c is not None:
                for field, a, b in c.structural[:200]:
                    det.write(f"  S {field}: {short(a)} -> {short(b)}\n")
                for field, a, b, s, ratio in c.floats[:400]:
                    det.write(f"  F {field}: {a!r} -> {b!r} S={s:.6g} ratio={ratio:.3g}\n")
        det.close()
    with open(os.path.join(out, "sort.tsv"), "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    with open(os.path.join(out, "counts.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"units {len(units)}, cases {len(rows)}\n")
        for k, v in sorted(counts.items()):
            f.write(f"{k} {v}\n")
        if passing_ratios:
            passing_ratios.sort()
            q = lambda p: passing_ratios[min(len(passing_ratios) - 1, int(p * len(passing_ratios)))]
            f.write(f"b-PASS worst |a-b| / allowed: median {q(0.5):.3g}, 90% {q(0.9):.3g}, max {passing_ratios[-1]:.3g}\n")
        f.write("\nper unit:\n")
        for unit in units:
            f.write(f"{unit} " + " ".join(f"{k}={v}" for k, v in sorted(per_unit[unit].items())) + "\n")
    print(open(os.path.join(out, "counts.txt"), encoding="utf-8").read())


if __name__ == "__main__":
    main()
