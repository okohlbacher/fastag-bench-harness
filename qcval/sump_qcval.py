"""Summed-probability comparator of PREREG-qc-validation (estimand c). Uses tools/idprob.py (models of IDPROB.md).

    python sump_qcval.py features RUN_OUT_DIR WORK_DIR RUN_ID OUT_TSV_GZ   (one run)
    python sump_qcval.py train CLASS MODEL_PKL FEATURES_GLOB [FEATURES_GLOB ...]
    python sump_qcval.py predict MODELS_DIR RUNS_TSV OUT_TSV   (RUNS_TSV: run, class, features path)

features  one row per census MS2 row: run, scan (spectrum key), identified (Sage rank-1 target, spectrum_q <= 0.01),
          the census columns idprob.load needs, max_len_gapless (longest ungapped tag among the 25 best rows of
          tags.tsv) and n_rows_e01.
train     logistic + boosted (idprob.fit, seed 20261127, at most 3 M spectra) on the class's calibration spectra.
predict   per run: sum_p_logistic, sum_p_boosted. The scorer's sum_p column is the boosted sum (fixed at G3).
"""
import glob, gzip, os, pickle, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SEED, ROWS = 20261127, 3_000_000
FEAT = ["rt", "n_peaks", "n_peaks_kept", "n_edges", "n_compl", "int_gini", "tic", "xrea", "status", "n_found",
        "n_reported", "best_evalue", "best_len", "max_len", "res_cover", "tag_cover"]


def key(s):
    m = re.search(r"precursor=(\d+)", s)       # Bruker: FASTag's precursor id == Sage/timsrust scannr (checked G3)
    if m:
        return m.group(1)
    if s.strip().isdigit():
        return s.strip()
    m = re.search(r"scan=(\d+)", s)
    if m:
        return m.group(1)
    m = re.search(r"index=(\d+)", s)
    return m.group(1) if m else s.strip()


def sage_ids(path):
    ids = set()
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= 0.01:
                ids.add(key(c[ix["scannr"]]))
    return ids


def features(out_dir, work_dir, run, dst):
    ids = sage_ids(os.path.join(out_dir, "results.sage.tsv.gz"))
    best = {}
    tpath = os.path.join(work_dir, "tags.tsv")
    with open(tpath) as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            k = c[0]; r = best.setdefault(k, [0, 0, 0])  # rows seen, max ungapped length, rows E<=0.01
            if r[0] < 25:
                r[0] += 1
                if c[ix["gapped"]] == "0":
                    r[1] = max(r[1], int(c[ix["length"]]))
            if float(c[ix["evalue"]]) <= 0.01:
                r[2] += 1
    with gzip.open(os.path.join(out_dir, "tags.census.tsv.gz"), "rt") as f, gzip.open(dst + ".part", "wt") as o:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        o.write("run\tscan\tidentified\t" + "\t".join(FEAT) + "\tmax_len_gapless\tn_rows_e01\n")
        for line in f:
            c = line.rstrip("\n").split("\t")
            sp = c[ix["spectrum"]]; b = best.get(sp, [0, 0, 0])
            o.write(f"{run}\t{key(sp)}\t{int(key(sp) in ids)}\t" + "\t".join(c[ix[x]] for x in FEAT)
                    + f"\t{b[1]}\t{b[2]}\n")
    os.replace(dst + ".part", dst)


def train(cls, pkl, globs):
    import pandas as pd
    import idprob as ip
    files = sorted(p for g in globs for p in glob.glob(g))
    d = pd.concat([ip.load(p, lambda r: r) for p in files], ignore_index=True)
    models = ip.fit(d, ROWS, SEED)
    pickle.dump(dict(cls=cls, models=models, files=[os.path.basename(p) for p in files], spectra=len(d),
                     id_rate=float(d["identified"].mean())), open(pkl, "wb"))
    print(cls, len(files), "runs", len(d), "spectra", "id rate", round(float(d["identified"].mean()), 4))


def predict(mdir, runs_tsv, out):
    import csv
    import idprob as ip
    M = {}
    with open(out, "w") as o:
        o.write("run\tsum_p_logistic\tsum_p_boosted\tn_rows\n")
        for r in csv.DictReader(open(runs_tsv), delimiter="\t"):
            c = r["class"]
            if c not in M:
                M[c] = pickle.load(open(os.path.join(mdir, f"sump-{c}.pkl"), "rb"))["models"]
            d = ip.load(r["features"], lambda x: x)
            p = ip.predict(M[c], d)
            o.write(f"{r['run']}\t{p['logistic'].sum():.3f}\t{p['boosted'].sum():.3f}\t{len(d)}\n")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "features":
        features(*sys.argv[2:6])
    elif cmd == "train":
        train(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif cmd == "predict":
        predict(*sys.argv[2:5])
    else:
        sys.exit(__doc__)
