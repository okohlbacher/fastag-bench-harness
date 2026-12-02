"""Scorer input of PREREG-psm-v2 (G5): one row per run of the study (truth status ok), for score_psmv2.py score.

    python3 -I collect_psmv2.py TRUTH_TSV RUNS_ROOT TABLES_TSV OUT_TSV

obs       = the committed truth (Sage identified MS2; v1 G4-D6: FASTag's spectrum keys are not used for it)
obs_join  = identified spectra found in the census by spectrum key (scan=N, Bruker precursor=N = Sage scannr)
n_ms2     = census MS2 rows; n_sparse = census n_peaks < 15; n_tn / n_un = the other MS2 with best_evalue <= 0.01 /
            above or none; y_* = identified among them (the rule of tools/psm_anchor.py and the development code)
ship_*    = the frozen FASTag's qc.tsv (-qc_psm_estimate_v2, shipped table): psm_estimate_unflagged, _qc,
            _qc_reasons, _class, _sparse_ms2
anch_*    = qc-anchored.tsv (-qc_psm_calibration <the project's table>), predicted and series runs only
anchor_table = ok | refused: <message> (anchors_psmv2.py tables.tsv)
model, serial = qc.tsv instrument_model, instrument_serial_number
"""
import csv, gzip, os, re, sys


def key(s):
    s = s.strip()
    if s.isdigit():
        return int(s)
    for pat in (r"precursor=(\d+)", r"scan=(\d+)"):
        m = re.search(pat, s)
        if m:
            return int(m.group(1))
    m = re.search(r"index=(\d+)", s)
    return ("i", int(m.group(1))) if m else s


def qc(path):
    v = {}
    if os.path.exists(path):
        for line in open(path):
            c = line.rstrip("\n").split("\t")
            if len(c) >= 3 and c[0] == "qc":
                v[c[1]] = c[2]
    return v


def sage_ids(path):
    ids = set()
    with gzip.open(path, "rt") as f:
        hd = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(hd)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= 0.01:
                ids.add(key(c[ix["scannr"]]))
    return ids


def main():
    truth, root, tables, out = sys.argv[1:5]
    tab = {r["pxd"]: r for r in csv.DictReader(open(tables), delimiter="\t")}
    cols = ["set", "role", "position", "pxd", "run", "cls", "obs", "obs_join", "n_ms2", "n_sparse", "n_tn", "n_un",
            "y_tn", "y_un", "y_sp", "ship_unflagged", "ship_qc", "ship_reasons", "ship_class", "ship_sparse",
            "anch_unflagged", "anch_qc", "anch_class", "anch_calibration", "anchor_table", "model", "serial"]
    n = 0
    with open(out, "w") as o:
        o.write("\t".join(cols) + "\n")
        for t in csv.DictReader(open(truth), delimiter="\t"):
            if t["status"] != "ok":
                continue
            d = os.path.join(root, t["set"], t["pxd"], t["run"])
            q = qc(os.path.join(d, "qc.tsv"))
            if not q:
                print("no qc.tsv:", t["set"], t["pxd"], t["run"]); continue
            qa = qc(os.path.join(d, "qc-anchored.tsv"))
            ids = sage_ids(os.path.join(d, "results.sage.tsv.gz"))
            c = dict(n_ms2=0, n_sparse=0, n_tn=0, n_un=0, y_tn=0, y_un=0, y_sp=0, obs_join=0)
            with gzip.open(os.path.join(d, "tags.census.tsv.gz"), "rt") as f:
                r = csv.DictReader(f, delimiter="\t")
                for row in r:
                    y = 1 if key(row["spectrum"]) in ids else 0
                    be = row["best_evalue"]
                    try:
                        tagged = be != "" and float(be) <= 0.01
                    except ValueError:
                        tagged = False
                    c["n_ms2"] += 1; c["obs_join"] += y
                    if int(row["n_peaks"]) < 15:
                        c["n_sparse"] += 1; c["y_sp"] += y
                    elif tagged:
                        c["n_tn"] += 1; c["y_tn"] += y
                    else:
                        c["n_un"] += 1; c["y_un"] += y
            tb = tab.get(t["pxd"], {})
            at = "ok" if tb.get("status") == "ok" else ("refused: " + tb.get("message", "no anchors"))[:200]
            row = dict(set=t["set"], role=t["role"], position=t["position"], pxd=t["pxd"], run=t["run"],
                       cls=t["header_class"], obs=t["identified"], **c,
                       ship_unflagged=q.get("psm_estimate_unflagged", ""), ship_qc=q.get("psm_estimate_qc", ""),
                       ship_reasons=q.get("psm_estimate_qc_reasons", ""), ship_class=q.get("psm_estimate_class", ""),
                       ship_sparse=q.get("psm_estimate_sparse_ms2", ""),
                       anch_unflagged=qa.get("psm_estimate_unflagged", ""), anch_qc=qa.get("psm_estimate_qc", ""),
                       anch_class=qa.get("psm_estimate_class", ""), anch_calibration=qa.get("psm_estimate_calibration", ""),
                       anchor_table=at, model=q.get("instrument_model", ""), serial=q.get("instrument_serial_number", ""))
            o.write("\t".join(str(row[k]).replace("\t", " ") for k in cols) + "\n"); n += 1
    print(n, "rows")


if __name__ == "__main__":
    main()
