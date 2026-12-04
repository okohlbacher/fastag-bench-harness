"""The SUMMARY.md rows of a tagyield_topn result folder (Pandey, CPTAC, Kuster), plus the two-bin PSM estimate.

    python tagyield_table.py RESULT_DIR OUT_PREFIX [--rates NAME:P_TAGGED:P_UNTAGGED ...] [--t0 EPOCH --t1 EPOCH]
                             [--exclude REGEX]

RESULT_DIR: a `bench.py evaluate` folder of the tagyield_topn evaluator (features.tsv.gz, topn.tsv, timing.tsv).
Definitions as tagyield_topn / idprob.py / psmcount.py (output/tabb-pepxml/SUMMARY.md, IDPROB.md, PSMCOUNT.md):
  identified   MSFragger top hit a target at per-RAW target-decoy q <= 0.01 (column `identified`)
  tagged       best FASTag tag E <= 0.01 (census `best_evalue`)
  AUC          identified vs not by -log10 best E (untagged = -log10(20) - 1), pooled and per-run median
  Spearman     over runs: tag yield (tagged / MS2) vs identified spectra, and vs identification rate
  two_bin      tagged x P(id | tagged) + untagged x P(id | untagged), rates fixed beforehand (--rates; e.g. all of
               Pandey for Orbitrap MS2, all of CPTAC for ion-trap MS2): out-of-sample, nothing is fitted here
--exclude drops the runs whose name matches (e.g. the chymotrypsin digests of PXD000865); the top-N rows of the `all`
denominator are then the per-run agreement of topn_per_run.tsv weighted by identified spectra (4-decimal rounding),
the `e01` rows are left out, and runtime covers the remaining runs.
Runtime from timing.tsv (FASTag process: wall, user+sys CPU, peak RSS; staging apart); the whole-set time from --t0/--t1.
Writes OUT_PREFIX.table.tsv (metric, value), OUT_PREFIX.per_run.tsv and OUT_PREFIX.psmcount.tsv. Needs numpy, pandas,
scipy, scikit-learn (mokapot env).
"""
import argparse, os
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score


def auc(y, s):
    return roc_auc_score(y, s) if 0 < y.sum() < len(y) else np.nan


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("res"); ap.add_argument("out")
    ap.add_argument("--rates", nargs="*", default=[]); ap.add_argument("--t0", type=float); ap.add_argument("--t1", type=float)
    ap.add_argument("--exclude")
    a = ap.parse_args()
    keep = (lambda r: ~r.astype(str).str.contains(a.exclude, regex=True)) if a.exclude else (lambda r: r == r)
    d = pd.read_csv(os.path.join(a.res, "features.tsv.gz"), sep="\t", usecols=["run", "scan", "identified", "best_evalue"],
                    dtype={"run": "category"})
    d = d[keep(d["run"])].copy(); d["run"] = d["run"].cat.remove_unused_categories()
    d["best_evalue"] = pd.to_numeric(d["best_evalue"], errors="coerce")
    d["tagged"] = (d["best_evalue"] <= 0.01).astype(int)
    d["score"] = (-np.log10(d["best_evalue"].where(d["best_evalue"] > 0))).fillna(-np.log10(20) - 1)
    T = []
    n = len(d); ni = int(d["identified"].sum()); nt = int(d["tagged"].sum())
    pt = d.loc[d["tagged"] == 1, "identified"].mean(); pu = d.loc[d["tagged"] == 0, "identified"].mean()
    T += [("runs", d["run"].nunique()), ("ms2", n), ("identified", ni), ("identified_share", ni / n),
          ("tagged", nt), ("tagged_share", nt / n), ("p_id_tagged", pt), ("p_id_untagged", pu),
          ("odds_ratio", (pt / (1 - pt)) / (pu / (1 - pu))),
          ("tagged_share_identified", d.loc[d["identified"] == 1, "tagged"].mean()),
          ("tagged_share_unidentified", d.loc[d["identified"] == 0, "tagged"].mean()),
          ("auc_neg_log_best_e_pooled", auc(d["identified"].values, d["score"].values))]
    g = d.groupby("run", observed=True)
    pr = pd.DataFrame({"ms2": g.size(), "identified": g["identified"].sum(), "tagged": g["tagged"].sum()})
    pr["auc"] = g.apply(lambda x: auc(x["identified"].values, x["score"].values), include_groups=False)
    pr["tag_yield"] = pr["tagged"] / pr["ms2"]; pr["id_rate"] = pr["identified"] / pr["ms2"]
    T += [("auc_neg_log_best_e_run_median", pr["auc"].median()),
          ("auc_neg_log_best_e_run_q25", pr["auc"].quantile(0.25)), ("auc_neg_log_best_e_run_q75", pr["auc"].quantile(0.75)),
          ("spearman_tagyield_vs_identified", spearmanr(pr["tag_yield"], pr["identified"]).statistic),
          ("spearman_tagyield_vs_idrate", spearmanr(pr["tag_yield"], pr["id_rate"]).statistic),
          ("run_id_rate_median", pr["id_rate"].median()), ("run_tag_yield_median", pr["tag_yield"].median())]
    if a.exclude:
        tp = pd.read_csv(os.path.join(a.res, "topn_per_run.tsv"), sep="\t")
        tp = tp[(tp["arm"] == "census") & keep(tp["run"])]
        for N in (1, 5, 25):
            for w in ("agree", "chance"):
                v = pd.to_numeric(tp[f"all_{w}{N}"], errors="coerce").fillna(0)
                T.append((f"{w}_all_N{N}", float((v * tp["identified"]).sum() / tp["identified"].sum())))
    else:
        tn = pd.read_csv(os.path.join(a.res, "topn.tsv"), sep="\t")
        tn = tn[tn["arm"] == "census"]
        for den in ("all", "e01"):
            for N in (1, 5, 25):
                r = tn[(tn["denominator"] == den) & (tn["N"] == N)].iloc[0]
                T += [(f"agree_{den}_N{N}", r["agree"]), (f"chance_{den}_N{N}", r["chance"])]
    tm = pd.read_csv(os.path.join(a.res, "timing.tsv"), sep="\t")
    tm = tm[(tm["arm"] == "census") & keep(tm["run"])]
    T += [("fastag_version", ";".join(sorted(tm["fastag_version"].unique()))), ("threads", ";".join(map(str, sorted(tm["threads"].unique())))),
          ("wall_s_per_raw_mean", tm["wall_s"].mean()), ("cpu_s_per_raw_mean", tm["cpu_s"].mean()),
          ("stage_s_per_raw_mean", pd.to_numeric(tm["stage_s"], errors="coerce").mean()),
          ("peak_rss_mb_median", tm["peak_rss_mb"].median()), ("peak_rss_mb_max", tm["peak_rss_mb"].max()),
          ("fastag_wall_s_sum", tm["wall_s"].sum()), ("input_gb", tm["input_bytes"].sum() / 1e9)]
    if a.t0 and a.t1:
        el = a.t1 - a.t0
        T += [("whole_set_s", el), ("raw_per_h", len(tm) / el * 3600), ("spectra_per_s", tm["ms2"].sum() / el)]
    P = []
    obs = pr["identified"].astype(float).values
    for spec in a.rates:
        name, p_t, p_u = spec.split(":"); p_t, p_u = float(p_t), float(p_u)
        est = pr["tagged"] * p_t + (pr["ms2"] - pr["tagged"]) * p_u
        rel = (est.values - obs) / np.maximum(obs, 1)
        pr["two_bin_" + name] = est
        P.append(dict(rates=name, p_tagged=p_t, p_untagged=p_u, runs=len(pr), total_observed=int(obs.sum()),
                      total_estimated=float(est.sum()), total_rel_err=float(est.sum() / obs.sum() - 1),
                      median_rel_err=float(np.median(rel)), median_abs_rel_err=float(np.median(np.abs(rel))),
                      p90_abs_rel_err=float(np.quantile(np.abs(rel), 0.9)),
                      median_abs_rel_err_runs_ge1000=float(np.median(np.abs(rel[obs >= 1000]))) if (obs >= 1000).any() else np.nan,
                      runs_ge1000=int((obs >= 1000).sum()),
                      spearman_count=float(spearmanr(est, obs).statistic),
                      spearman_rate=float(spearmanr(est / pr["ms2"], obs / pr["ms2"]).statistic)))
    pd.DataFrame(T, columns=["metric", "value"]).to_csv(a.out + ".table.tsv", sep="\t", index=False, float_format="%.4f")
    pr.reset_index().to_csv(a.out + ".per_run.tsv", sep="\t", index=False, float_format="%.4f")
    if P:
        pd.DataFrame(P).to_csv(a.out + ".psmcount.tsv", sep="\t", index=False, float_format="%.4f")
    for k, v in T:
        print(f"{k}\t{v}")
    for p in P:
        print(p)


if __name__ == "__main__":
    main()
