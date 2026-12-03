"""PREREG-psm-v2 G5, post-hoc supplement (written after scoring; decides nothing).

    python supp_psmv2.py SCORE_DIR RUNS_SCORING_TSV OUT_TSV

1. F1 restricted to the runs that have a shipped QC value (psm_estimate_qc pass or qc_failure): the frozen F1 counts
   every run, including the S3 runs whose estimate the frozen binary reports n/a (timsTOF class bug).
2. S3 (timsTOF), for a later rerun with a fixed binary: per run, truth, MS2, tag yield, near-empty MS2, and the
   estimates the frozen formulas would give computed from the census bins: shipped v2 rates (timsTOF row of
   psm_calibration_v2.tsv r3) and the 3-anchor refit (psm_anchor.py's rule). These are not FASTag output.
3. The anchor-subset analysis split by set (the frozen descriptive pools S3's recomputed refit into "S1-S3").
4. SE per-run errors (A5).
"""
import sys
import numpy as np
import pandas as pd

Z = 1.959963984540054


def wilson(k, n):
    p = k / n; d = 1 + Z * Z / n; c = (p + Z * Z / (2 * n)) / d
    h = Z * np.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return p, max(0, c - h), min(1, c + h)


def mare(e, o):
    return float(np.median(np.abs((e - o) / o))) if len(o) else np.nan


def bias(e, o):
    return float(2 ** np.mean(np.log2(np.maximum(e, 1) / o)) - 1) if len(o) else np.nan


score, runs, out = sys.argv[1:4]
r = pd.read_csv(runs, sep="\t", dtype={"serial": str}, keep_default_na=False)
for c in ("obs", "n_ms2", "n_sparse", "n_tn", "n_un", "y_tn", "y_un", "y_sp"):
    r[c] = pd.to_numeric(r[c]).astype(float)
rows = []
q = r[r["ship_qc"].isin(["pass", "qc_failure"])]
est = pd.to_numeric(q["ship_unflagged"], errors="coerce")
fl = q["ship_qc"] == "qc_failure"
w2 = (est > 0) & (q["obs"] > 0) & (est / q["obs"].where(q["obs"] > 0)).between(0.5, 2)
k = int((fl & w2).sum()); p, lo, hi = wilson(k, len(q))
rows.append(dict(analysis="F1_runs_with_qc", scope="S1, S2, SE, S5 (runs with a shipped QC value)", runs=len(q),
                 value=p, ci_low=lo, ci_high=hi, note=f"{k} false flags, {int(fl.sum())} flagged"))
s3 = r[r["set"] == "S3"].copy()
s3["tag_yield"] = (s3["n_tn"]) / (s3["n_ms2"] - s3["n_sparse"]).where(s3["n_ms2"] > s3["n_sparse"])
s3["ship_formula"] = s3["n_tn"] * 0.582533 + s3["n_un"] * 0.304522
s3["refit3"] = np.nan
for pxd, d in s3.groupby("pxd"):
    a = d[d["role"] == "anchor"]
    if a["obs"].sum() == 0 or a["n_tn"].sum() < 100 or a["n_un"].sum() < 100:
        continue
    pt, pu = a["y_tn"].sum() / a["n_tn"].sum(), a["y_un"].sum() / a["n_un"].sum()
    ps = a["y_sp"].sum() / a["n_sparse"].sum() if a["n_sparse"].sum() >= 100 else 0.0
    i = d[d["role"] == "predicted"].index
    s3.loc[i, "refit3"] = s3.loc[i, "n_tn"] * pt + s3.loc[i, "n_un"] * pu + s3.loc[i, "n_sparse"] * ps
for _, x in s3.iterrows():
    rows.append(dict(analysis="S3_run", scope=x["pxd"], run=x["run"], role=x["role"], obs=x["obs"], n_ms2=x["n_ms2"],
                     n_sparse=x["n_sparse"], tag_yield=x["tag_yield"], ship_formula=x["ship_formula"],
                     refit3=x["refit3"], model=x["model"]))
pr = s3[(s3["role"] == "predicted") & (s3["obs"] >= 100) & s3["refit3"].notna()]
al = s3[s3["obs"] >= 100]
rows.append(dict(analysis="S3_summary", scope="shipped-rate formula, all S3 runs >= 100 identified", runs=len(al),
                 projects=al["pxd"].nunique(), median_abs_rel_err=mare(al["ship_formula"], al["obs"]),
                 bias=bias(al["ship_formula"], al["obs"])))
rows.append(dict(analysis="S3_summary", scope="3-anchor refit, predicted S3 runs >= 100 identified", runs=len(pr),
                 projects=pr["pxd"].nunique(), median_abs_rel_err=mare(pr["refit3"], pr["obs"]),
                 bias=bias(pr["refit3"], pr["obs"]),
                 coverage_2_8=float(((pr["obs"] >= pr["refit3"] / 2.8) & (pr["obs"] <= pr["refit3"] * 2.8)).mean())))
sub = pd.read_csv(f"{score}/anchor_subsets.tsv", sep="\t")
sub = sub[sub["refused"] == 0]
for s in ("S1", "S2", "S3", "SE"):
    for kk in (1, 2, 3):
        d = sub[(sub["set"] == s) & (sub["k"] == kk)]
        if len(d):
            rows.append(dict(analysis="anchor_subsets_by_set", scope=f"{s}, {kk} anchor(s)", runs=len(d),
                             median_abs_rel_err=mare(d["refit"], d["obs"]), bias=bias(d["refit"], d["obs"]),
                             median_abs_rel_err_scale=mare(d["scale"].dropna(), d.loc[d["scale"].notna(), "obs"])))
se = r[(r["set"] == "SE") & (r["role"] == "predicted")]
for _, x in se.iterrows():
    a = float(x["anch_unflagged"])
    rows.append(dict(analysis="SE_run", scope=x["pxd"], run=x["run"], obs=x["obs"], anchored=a,
                     rel_err=(a - x["obs"]) / x["obs"], ship=float(x["ship_unflagged"])))
pd.DataFrame(rows).to_csv(out, sep="\t", index=False, float_format="%.4f")
print(pd.DataFrame(rows).drop(columns=[c for c in ("model",) if c in rows[0]], errors="ignore").to_string())
