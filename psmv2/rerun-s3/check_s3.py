"""Deviation S3-R1 checks (decide nothing about endpoints): (1) the rerun's Sage identified count per run vs the
committed truth; (2) census bins and census-joined Sage bins of the rerun vs the committed g5/runs-scoring.tsv.

    python3 -I check_s3.py TRUTH_S3_TSV RUNS_ROOT COMMITTED_RUNS_SCORING NEW_RUNS_SCORING(optional) OUT_TSV
"""
import csv, gzip, os, sys


def ident(p):
    ids = set()
    with gzip.open(p, "rt") as f:
        hd = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(hd)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= 0.01:
                ids.add(c[ix["scannr"]])
    return len(ids)


def main():
    truth, root, old, new, out = sys.argv[1:6]
    O = {(r["pxd"], r["run"]): r for r in csv.DictReader(open(old), delimiter="\t") if r["set"] == "S3"}
    N = {(r["pxd"], r["run"]): r for r in csv.DictReader(open(new), delimiter="\t")} if os.path.exists(new) else {}
    cols = ["obs_join", "n_ms2", "n_sparse", "n_tn", "n_un", "y_tn", "y_un", "y_sp"]
    rows, nd = [], 0
    for t in csv.DictReader(open(truth), delimiter="\t"):
        p = os.path.join(root, t["set"], t["pxd"], t["run"], "results.sage.tsv.gz")
        got = ident(p) if os.path.exists(p) else ""
        same = str(got) == t["identified"]
        nd += not same
        row = dict(pxd=t["pxd"], run=t["run"], role=t["role"], truth=t["identified"], rerun_identified=got,
                   truth_same=int(same))
        if N:
            n, o = N.get((t["pxd"], t["run"]), {}), O[(t["pxd"], t["run"])]
            diffs = [c for c in cols if n.get(c) != o.get(c)]
            row["bins_same"] = int(not diffs); row["bins_diff"] = ";".join(f"{c}:{o.get(c)}->{n.get(c)}" for c in diffs)
            nd += bool(diffs)
        rows.append(row)
    with open(out, "w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t"); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} runs, {sum(r['truth_same'] for r in rows)} with the committed truth"
          + (f", {sum(r['bins_same'] for r in rows)} with the committed bins" if N else ""), "| differences:", nd)


if __name__ == "__main__":
    main()
