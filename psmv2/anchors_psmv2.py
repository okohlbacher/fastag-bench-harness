"""Anchor tables of PREREG-psm-v2 (G4): tools/psm_anchor.py of the frozen FASTag commit, defaults, on each project's
3 anchor runs (census + results.sage.tsv.gz), base = the shipped v2 table, --class = the anchors' psm_estimate_class
from the frozen FASTag's qc.tsv. Committed with sha256 before any FASTag run on a predicted run.

    python3 -I anchors_psmv2.py TRUTH_TSV RUNS_ROOT PSM_ANCHOR_PY BASE_TABLE OUT_DIR

Writes OUT_DIR/<pxd>.psm_calibration.tsv per project and OUT_DIR/tables.tsv (set, pxd, class, status ok |
refused, table, sha256, message). An anchor with fewer than 100 identified MS2 stays an anchor (section 4); a
project whose anchors are not all available, or whose table psm_anchor.py refuses, is scored for C2/C3 only.
"""
import csv, hashlib, os, re, subprocess, sys
from collections import defaultdict


def qcv(path, key):
    for line in open(path):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 3 and c[0] == "qc" and c[1] == key:
            return c[2]
    return ""


def main():
    truth, root, tool, base, out = sys.argv[1:6]
    os.makedirs(out, exist_ok=True)
    an = defaultdict(list)
    for r in csv.DictReader(open(truth), delimiter="\t"):
        if r["role"] == "anchor":
            an[(r["set"], r["pxd"])].append(r)
    rows = []
    for (s, pxd), rs in sorted(an.items()):
        dirs = [os.path.join(root, s, pxd, r["run"]) for r in rs if r["status"] == "ok"]
        cls = {qcv(os.path.join(d, "qc.tsv"), "psm_estimate_class") for d in dirs if os.path.exists(os.path.join(d, "qc.tsv"))}
        tab = os.path.join(out, f"{pxd}.psm_calibration.tsv")
        if len(dirs) != 3 or len(cls) != 1 or not all(os.path.exists(os.path.join(d, "tags.census.tsv.gz")) for d in dirs):
            rows.append((s, pxd, ";".join(sorted(cls)), "refused", "", "",
                         f"{len(dirs)} anchors with Sage and FASTag output, classes {sorted(cls)}"))
            continue
        c = cls.pop()
        cmd = [sys.executable, "-I", tool, "--class", c, "--base", base, "-o", tab]
        for d in dirs:
            cmd += ["--run", os.path.join(d, "tags.census.tsv.gz"), os.path.join(d, "results.sage.tsv.gz")]
        p = subprocess.run(cmd, capture_output=True, text=True)
        msg = re.sub(r"\s+", " ", (p.stdout + " " + p.stderr).strip())[:400]
        if p.returncode == 0 and os.path.exists(tab):
            rows.append((s, pxd, c, "ok", tab, hashlib.sha256(open(tab, "rb").read()).hexdigest(), msg))
        else:
            rows.append((s, pxd, c, "refused", "", "", msg))
    with open(os.path.join(out, "tables.tsv"), "w") as o:
        o.write("set\tpxd\tclass\tstatus\ttable\tsha256\tmessage\n")
        for r in rows:
            o.write("\t".join(r) + "\n")
    print({st: sum(r[3] == st for r in rows) for st in ("ok", "refused")})


if __name__ == "__main__":
    main()
