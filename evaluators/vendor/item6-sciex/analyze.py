#!/usr/bin/env python3
"""Item 6 (SCIEX PXD079630) summary: identifiability deciles, top-k shares, Mascot cross-check. Stdlib only.

analyze.py <sciex dir> <out dir>
Per run (runs/<run>/): fastag_joint/tags.census.tsv (ident_score, identified), fastag_joint/labels.tsv (Sage TSV exact join),
optional mzid/<stem>.mzid (deposited Mascot, rank-1 passThreshold). Writes deciles.tsv, per_run.tsv, mascot.tsv,
runs.tsv (input for census_ident.py eval) and prints a JSON summary.
"""
import json, os, re, sys

D, O = sys.argv[1], sys.argv[2]
os.makedirs(O, exist_ok=True)
sys.path.insert(0, os.path.join(D, "tools"))
import census_ident as ci  # noqa: E402  (wauc, clusters, cluster_weights, read_table)


def read(path):
    with open(path) as f:
        h = f.readline().rstrip("\n").split("\t")
        return h, [l.rstrip("\n").split("\t") for l in f]


def mascot(path):
    """native id -> (pass, peptide, exp m/z) for rank-1 items; only spectra with a result are listed."""
    out = {}
    sir = None
    title_re = re.compile(r'NativeID:&quot;([^&]*)&quot;')
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.startswith("<SpectrumIdentificationResult "):
                sir = {"r1": None}
            elif sir is not None:
                if s.startswith("<SpectrumIdentificationItem ") and 'rank="1"' in s and sir["r1"] is None:
                    a = dict(re.findall(r'(\w+)="([^"]*)"', s))
                    sir["r1"] = (a.get("passThreshold") == "true", a.get("peptide_ref"), float(a["experimentalMassToCharge"]))
                elif 'name="spectrum title"' in s:
                    m = title_re.search(s)
                    sir["id"] = m.group(1) if m else None
                elif s.startswith("</SpectrumIdentificationResult>"):
                    if sir.get("id") and sir["r1"]:
                        prev = out.get(sir["id"])
                        if prev is None or (sir["r1"][0] and not prev[0]):
                            out[sir["id"]] = sir["r1"]
                    sir = None
    return out


runs = sorted(r for r in os.listdir(os.path.join(D, "runs")) if os.path.exists(os.path.join(D, "runs", r, "fastag_joint", "labels.tsv")))
dec_n = [0] * 10
dec_id = [0] * 10
dec_ma = [0] * 10
dec_ma_n = [0] * 10
per, mas_rows, tsv_runs = [], [], []
tot = {"ms2": 0, "id": 0}
for r in runs:
    R = os.path.join(D, "runs", r)
    cpath = os.path.join(R, "fastag_joint", "tags.census.tsv")
    h, rows = ci.read_table(cpath)
    c = {n: i for i, n in enumerate(h)}
    lh, lrows = read(os.path.join(R, "fastag_joint", "labels.tsv"))
    assert len(lrows) == len(rows) and all(a[0] == b[c["spectrum"]] for a, b in zip(lrows, rows)), r
    y = [int(l[1]) for l in lrows]
    s = [float(x[c["ident_score"]]) for x in rows]
    ident_col = [x[c["identified"]] for x in rows]
    w = ci.cluster_weights(ci.clusters(h, rows, cpath))
    n = len(rows)
    order = sorted(range(n), key=lambda i: (-s[i], i))
    dec = [0] * n
    for k, i in enumerate(order):
        dec[i] = min(9, k * 10 // n)  # 0 = highest score decile
    for i in range(n):
        dec_n[dec[i]] += 1
        dec_id[dec[i]] += y[i]
    # Mascot cross-check (deposited ids, other conversion of the same acquisition)
    stem = r.split("__")[0]
    mz = os.path.join(D, "mzid", stem + ".mzid")
    mrow = {"run": r}
    my = None
    if os.path.exists(mz):
        m = mascot(mz)
        ids = {x[c["spectrum"]]: i for i, x in enumerate(rows)}
        matched = [k for k in m if k in ids]
        bad_mz = sum(1 for k in matched
                     if abs(m[k][2] - float(rows[ids[k]][c["precursor_mz"]])) > 20e-6 * m[k][2])
        my = [0] * n
        for k in matched:
            if m[k][0]:
                my[ids[k]] = 1
        both = sum(1 for i in range(n) if my[i] and y[i])
        mrow.update({"mascot_results": len(m), "mascot_matched": len(matched), "mascot_mz_gt20ppm": bad_mz,
                     "mascot_pass": sum(my), "sage_acc": sum(y), "both": both,
                     "auc_ident_vs_mascot": ci.wauc(s, my, w) if sum(my) else None})
        for i in range(n):
            dec_ma[dec[i]] += my[i]
            dec_ma_n[dec[i]] += 1
        mas_rows.append(mrow)
    k10 = max(1, round(0.1 * n))
    k20 = max(1, round(0.2 * n))
    top10 = sum(y[i] for i in order[:k10]) / k10
    top20 = sum(y[i] for i in order[:k20]) / k20
    ids_total = sum(y)
    per.append({"run": r, "ms2": n, "sage_identified": ids_total, "rate": ids_total / n,
                "top10_rate": top10, "top20_rate": top20,
                "ids_in_top20": (sum(y[i] for i in order[:k20]) / ids_total) if ids_total else None,
                "ids_in_top50": (sum(y[i] for i in order[:n // 2]) / ids_total) if ids_total else None,
                "auc_ident_unweighted": ci.wauc(s, y, [1.0] * n), "auc_ident_cw": ci.wauc(s, y, w),
                "idxml_identified_agree": sum(1 for a, b in zip(ident_col, y) if a == str(b)) / n})
    tot["ms2"] += n
    tot["id"] += ids_total
    sem = os.path.join(R, "semi", "results.sage.tsv")
    tsv_runs.append([r, r.split("__")[0], cpath, os.path.join(R, "fastag_joint", "labels.tsv"), sem if os.path.exists(sem) else "",
                     r + ".mzML"])


def wr(path, header, rows):
    with open(path, "w") as f:
        f.write("\t".join(header) + "\n")
        for x in rows:
            f.write("\t".join("" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v)) for v in x) + "\n")


wr(os.path.join(O, "deciles.tsv"), ["decile(1=highest ident_score)", "spectra", "sage_identified", "rate",
                                     "mascot_pass", "mascot_rate"],
   [[d + 1, dec_n[d], dec_id[d], dec_id[d] / dec_n[d] if dec_n[d] else None, dec_ma[d],
     dec_ma[d] / dec_ma_n[d] if dec_ma_n[d] else None] for d in range(10)])
keys = list(per[0].keys()) if per else []
wr(os.path.join(O, "per_run.tsv"), keys, [[p[k] for k in keys] for p in per])
mk = ["run", "mascot_results", "mascot_matched", "mascot_mz_gt20ppm", "mascot_pass", "sage_acc", "both",
      "auc_ident_vs_mascot"]
wr(os.path.join(O, "mascot.tsv"), mk, [[m.get(k) for k in mk] for m in mas_rows])
wr(os.path.join(O, "runs.tsv"), ["run", "sample", "census", "labels", "second", "mzml"], tsv_runs)


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


summary = {"runs": len(per), "ms2": tot["ms2"], "sage_identified": tot["id"], "pooled_rate": tot["id"] / tot["ms2"],
           "mean_auc_unweighted": mean(p["auc_ident_unweighted"] for p in per),
           "mean_auc_cw": mean(p["auc_ident_cw"] for p in per),
           "mean_top10_rate": mean(p["top10_rate"] for p in per), "mean_top20_rate": mean(p["top20_rate"] for p in per),
           "mean_ids_in_top20": mean(p["ids_in_top20"] for p in per),
           "mean_ids_in_top50": mean(p["ids_in_top50"] for p in per),
           "decile_rates": [round(dec_id[d] / dec_n[d], 4) for d in range(10) if dec_n[d]],
           "mascot_runs": len(mas_rows),
           "mascot_mean_auc": mean(m.get("auc_ident_vs_mascot") for m in mas_rows),
           "mascot_matched_share": (sum(m["mascot_matched"] for m in mas_rows) / sum(m["mascot_results"] for m in mas_rows))
           if mas_rows else None,
           "mascot_pass": sum(m["mascot_pass"] for m in mas_rows), "mascot_both": sum(m["both"] for m in mas_rows),
           "mascot_sage_acc": sum(m["sage_acc"] for m in mas_rows),
           "mascot_decile_rates": [round(dec_ma[d] / dec_ma_n[d], 4) for d in range(10) if dec_ma_n[d]]}
json.dump(summary, open(os.path.join(O, "summary.json"), "w"), indent=1)
print(json.dumps(summary, indent=1))
