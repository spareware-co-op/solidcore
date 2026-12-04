"""topology.api_files' moved binary files, read as ASCII (scratch, never committed).

usage: python bins.py extract ART EXPECTED DIR   each moved case's binary file, stored and
                                                 new: DIR/<case>.old.bin, DIR/<case>.new.bin
       python bins.py diff DIR OUT               after the probe wrote each .bin read and
                                                 written as ASCII (.txt): the token diff
"""
import os
import sys

from read2 import file_of, is_text, lines_by_case, read_file_move

UNIT = "topology.api_files"


def extract(art, expected, d):
    os.makedirs(d, exist_ok=True)
    stored = lines_by_case(os.path.join(expected, f"{UNIT}.jsonl"))
    now = lines_by_case(os.path.join(art, "sort-libm", "goldens-libm", f"{UNIT}.jsonl"))
    n = 0
    for case in sorted(stored):
        old, new = stored[case], now.get(case)
        if new is None or old == new:
            continue
        a = file_of((old.get("ints") or {}).get("rec"))
        b = file_of((new.get("ints") or {}).get("rec"))
        if a is None or b is None or is_text(a):
            continue
        open(os.path.join(d, f"{case}.old.bin"), "wb").write(a)
        open(os.path.join(d, f"{case}.new.bin"), "wb").write(b)
        n += 1
    print("binary files", n)


def diff(d, out):
    with open(out, "w", encoding="utf-8", newline="\n") as w:
        for name in sorted(os.listdir(d)):
            if not name.endswith(".old.bin"):
                continue
            case = name[: -len(".old.bin")]
            ta, tb = os.path.join(d, f"{case}.old.txt"), os.path.join(d, f"{case}.new.txt")
            w.write(f"== {case} (binary, read and written as ASCII)\n")
            if not (os.path.exists(ta) and os.path.exists(tb)):
                w.write("    not converted (see the probe's lines)\n")
                continue
            read_file_move(w, open(ta, "rb").read(), open(tb, "rb").read())


if __name__ == "__main__":
    if sys.argv[1] == "extract":
        extract(*sys.argv[2:5])
    else:
        diff(*sys.argv[2:4])
