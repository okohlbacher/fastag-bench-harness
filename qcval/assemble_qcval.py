"""Scorer input for G5 (PREREG-qc-validation): one row per scored test/series run.

    python3 -I assemble_qcval.py TRUTH_TSV RUNS_ROOT SUMP_TSV OUT_TSV

observed = the committed truth (Sage identified MS2); n_ms2, n_tagged, instrument model and serial from the
frozen FASTag's qc.tsv; sum_p = the boosted comparison model's sum (sum_p_logistic kept as a secondary column).
S4 (Astral) runs get role 'descriptive' (no calibration; owner, 2026-12-02), so the frozen scorer leaves them
out of the endpoints; they are scored descriptively in the result.
"""
import csv, os, sys


def qc_values(path):
    v = {}
    for line in open(path):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[0] == "qc":
            v[c[1]] = (c[2], c[3])
    return v


def main():
    truth, root, sump, out = sys.argv[1:5]
    sp = {r["run"]: r for r in csv.DictReader(open(sump), delimiter="\t")} if os.path.exists(sump) else {}
    cols = ["run", "pxd", "stratum", "class", "role", "n_ms2", "n_tagged", "observed", "sum_p", "sum_p_logistic",
            "instrument_model", "instrument_serial_number", "tier", "level", "header_ms2"]
    n = 0
    with open(out, "w") as o:
        o.write("\t".join(cols) + "\n")
        for t in csv.DictReader(open(truth), delimiter="\t"):
            if t["status"] != "ok":
                continue
            d = os.path.join(root, t["role"], t["pxd"], t["run"])
            q = os.path.join(d, "qc.tsv")
            if not os.path.exists(q):
                print("no qc.tsv:", t["run"]); continue
            qc = qc_values(q)
            s = sp.get(t["run"], {})
            row = dict(run=t["run"], pxd=t["pxd"], stratum=t["stratum"], **{"class": t["header_class"]},
                       role="descriptive" if t["stratum"] == "S4" else t["role"],
                       n_ms2=qc["ms2_tagged_e001"][1], n_tagged=qc["ms2_tagged_e001"][0], observed=t["identified"],
                       sum_p=s.get("sum_p_boosted", ""), sum_p_logistic=s.get("sum_p_logistic", ""),
                       instrument_model=qc.get("instrument_model", ("", ""))[0],
                       instrument_serial_number=qc.get("instrument_serial_number", ("", ""))[0],
                       tier=t["tier"], level=t["level"], header_ms2=t["header_ms2"])
            o.write("\t".join(str(row[c]) for c in cols) + "\n"); n += 1
    print(n, "rows")


if __name__ == "__main__":
    main()
