"""Truth table of PREREG-qc-validation (G4): Sage identified MS2 per test/series run, made before any FASTag run.

    python3 -I truth_qcval.py TASKS_TSV RUNS_ROOT MANIFEST_TSV OUT_TSV

identified = distinct spectra whose rank-1 Sage PSM is a target with spectrum_q <= 0.01 (contaminants count).
Also: header class and MS2 count, DIA flag, status, tier and level (from the manifest), Sage PSM rows.
"""
import csv, gzip, json, os, re, sys


def main():
    tasks, root, man, out = sys.argv[1:5]
    meta = {(r["pxd"], r["file"]): r for r in csv.DictReader(open(man), delimiter="\t")}
    rows = []
    for t in csv.DictReader(open(tasks), delimiter="\t"):
        stem = re.sub(r"(\.d)?\.(raw|zip|7z|rar|tar|tar\.gz)$", "", t["file"], flags=re.I)
        d = os.path.join(root, t["role"], t["pxd"], stem)
        rec = json.load(open(os.path.join(d, "record.json"))) if os.path.exists(os.path.join(d, "record.json")) else {}
        h = json.load(open(os.path.join(d, "header.json"))) if os.path.exists(os.path.join(d, "header.json")) else {}
        m = meta.get((t["pxd"], t["file"]), {})
        ids, n = set(), 0
        sp = os.path.join(d, "results.sage.tsv.gz")
        if rec.get("status") == "ok" and os.path.exists(sp):
            with gzip.open(sp, "rt") as f:
                hd = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(hd)}
                for line in f:
                    c = line.rstrip("\n").split("\t"); n += 1
                    if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= 0.01:
                        ids.add(c[ix["scannr"]])
        rows.append(dict(run=stem, pxd=t["pxd"], stratum=t["stratum"], role=t["role"], file=t["file"],
                         status=rec.get("status", "missing"), header_class=h.get("class", ""), header_ms2=h.get("ms2", ""),
                         dia=h.get("dia", ""), tier=m.get("tier", "reserve"), level=m.get("level", ""), cam=t.get("cam", ""),
                         sage_psm_rows=n if n else "", identified=len(ids) if rec.get("status") == "ok" else ""))
    cols = list(rows[0])
    with open(out, "w") as o:
        o.write("\t".join(cols) + "\n")
        for r in rows:
            o.write("\t".join(str(r[c]) for c in cols) + "\n")
    print({s: sum(r["status"] == s for r in rows) for s in {r["status"] for r in rows}})


if __name__ == "__main__":
    main()
