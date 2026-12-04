"""Name the commits that moved each moved golden case (scratch, never committed).

usage: python attr.py ART EXPECTED SORT_TSV OUT
  ART       the sort run's artifacts: sort-libm/goldens-libm (the final commit's bless),
            sort-maths/goldens-maths (the bless at the maths-only commit: the C library's
            build plus only the maths through libm)
  EXPECTED  the stored goldens
  SORT_TSV  sort2.py's rows (unit, case, kind, detail): every case the final commit moved
  OUT       attr.tsv (unit, case, kind, by) and attr-counts.txt

by: MATHS when the final commit's line is the maths-only commit's (the maths moved it alone),
CODE when the maths-only commit's line is the stored one (the pull request's other commits
moved it), BOTH otherwise. Lines are read as JSON without "input_hash".
"""
import json
import os
import sys
from collections import Counter, defaultdict


def lines(path):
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


def main():
    art, expected, sort_tsv, out = sys.argv[1:5]
    final_dir = os.path.join(art, "sort-libm", "goldens-libm")
    maths_dir = os.path.join(art, "sort-maths", "goldens-maths")
    cache = {}

    def unit_lines(d, unit):
        key = (d, unit)
        if key not in cache:
            cache[key] = lines(os.path.join(d, f"{unit}.jsonl"))
        return cache[key]

    counts = Counter()
    per = defaultdict(Counter)
    rows = []
    for line in open(sort_tsv, encoding="utf-8"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 3:
            continue
        unit, case, kind = parts[0], parts[1], parts[2]
        f = unit_lines(final_dir, unit).get(case)
        m = unit_lines(maths_dir, unit).get(case)
        s = unit_lines(expected, unit).get(case)
        if f == m:
            by = "MATHS"
        elif m == s:
            by = "CODE"
        else:
            by = "BOTH"
        rows.append((unit, case, kind, by))
        counts[(kind, by)] += 1
        per[unit][(kind, by)] += 1
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "attr.tsv"), "w", encoding="utf-8", newline="\n") as w:
        for r in rows:
            w.write("\t".join(r) + "\n")
    with open(os.path.join(out, "attr-counts.txt"), "w", encoding="utf-8", newline="\n") as w:
        for (kind, by), n in sorted(counts.items()):
            w.write(f"{kind}\t{by}\t{n}\n")
        w.write("\n")
        for unit in sorted(per):
            w.write(unit + "\t" + " ".join(f"{k}/{b}={n}" for (k, b), n in sorted(per[unit].items())) + "\n")
    for (kind, by), n in sorted(counts.items()):
        print(kind, by, n)
    for r in rows:
        if r[3] != "MATHS":
            print("\t".join(r))


if __name__ == "__main__":
    main()
