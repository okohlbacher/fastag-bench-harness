"""Scorer of PREREG-psm-v2 (section 5), frozen at G1. Run `score` once, at G5.

    python score_psmv2.py selftest DEV_DIR CAL_V2_TSV G5DEV_SUMMARY_TSV
    python score_psmv2.py score RUNS_SCORING_TSV OUT_DIR

selftest  reproduces the v2 development analysis (output/wave-2026-12-02/psm-v2/code/anchor_v2.py) from its inputs:
          DEV_DIR/g5.spectra.parquet and g5.runs.tsv (the v1 study's test and series runs, development data for v2),
          the shipped v2 table (rates only), and checks every `v2` and `anchor_refit_loo` row of g5dev/g5_summary.tsv
          (runs, runs_ge100, median_abs_rel_err, bias, spearman_rate, total_rel_err) to 1e-4. The endpoint code below
          (metrics, rank correlation) is the code the selftest exercises.
score     RUNS_SCORING_TSV = collect_psmv2.py output, one row per run of the study with: set, role (anchor,
          predicted, s5), pxd, run, cls, obs (= the committed truth: Sage rank-1 targets at spectrum_q <= 0.01),
          n_ms2, bin counts from the census joined with the Sage ids (n_sparse, n_tn, n_un, y_tn, y_un, y_sp;
          n = near-empty < 15 peaks, tn/un = the other tagged/untagged MS2, y = identified among them), the shipped
          v2 rows of qc.tsv (ship_unflagged, ship_qc, ship_reasons, ship_class), the anchored rows of qc-anchored.tsv
          (anch_unflagged, anch_qc, anch_calibration; empty for anchors and S5), anchor_table (ok | refused: why),
          model, serial. Writes OUT_DIR/endpoints.tsv, per_run.tsv, descriptive.tsv, verdict.txt,
          pred_vs_obs.png/.pdf.

Endpoints (PREREG-psm-v2 section 5). Relative error (est - obs) / obs on runs with >= 100 identified MS2; cluster
bootstrap by project (2,000 resamples, seed 20261215) gives the 95 % intervals of A1, A2, A3, A4 (descriptive; pass
rules use the point values as written); Wilson 95 % intervals (z = 1.959964) for proportions.
  A1  median |rel. error| of the anchored estimate (anch_unflagged), predicted runs of S1-S3 pooled     <= 0.25
  A2  2^mean(log2(est/obs)) - 1, same runs                                                              within +-0.15
  A3  share of the same runs with obs in [est/2.8, est*2.8]: >= 0.80 and its Wilson interval contains 0.90
  A4  A1 per set S1, S2, S3 <= 0.35 each; a set with < 4 scored projects is descriptive
  A5  A1 over each series' predicted runs (set SE) <= 0.15 for each series
  F1  share of runs (every run of S1-S3, SE, S5) with ship_qc = qc_failure whose ship_unflagged lies within x/2 of
      obs (est > 0, obs > 0, 1/2 <= est/obs <= 2): <= 0.05 and Wilson upper bound <= 0.12
  F2  S5 runs with ship_qc = qc_failure: <= 1
  N1  identified share of the near-empty MS2 (census n_peaks < 15), all runs pooled: sum(y_sp) / sum(n_sparse) <= 0.005
"Scored project" (A4): a project with an anchored table (anchor_table ok) and >= 1 predicted run with >= 100
identified MS2. Projects whose table psm_anchor.py refused are scored for F1, F2, N1 only and listed. A predicted
run without an anchored number (n/a) is listed and left out of A1-A5.
Decision (section 6): C1 = A1, A2, A3, A5 pass; C2 = F1, F2 pass; C3 = N1 passes. A4 per class decides whether the
anchored use is described as tested for that class.
Descriptive (decide nothing): the shipped table's unanchored errors and rank correlation (v1 endpoints P1, P2a, P2b,
P2c per set); Spearman of the anchored rate within and across projects; flag sensitivity (runs the anchored estimate
overestimates >= 4x, flagged or not); anchoring with 1 and 2 of the 3 anchors (all subsets; rates refitted as
tools/psm_anchor.py does: p_sparse only from >= 100 near-empty MS2, else 0; refused below 100 tagged or untagged
MS2); a scale-only anchor (shipped estimate x sum(obs) / sum(shipped) over the anchors); residual log2(est/obs) by
model, serial and project (one-way eta squared); the figure (shipped vs anchored, flagged runs marked).
"""
import itertools, os, sys
import numpy as np
import pandas as pd

SEED = 20261215
B = 2000
Z = 1.959963984540054
FACTOR = 2.8


# ---------------------------------------------------------------------------------------------- shared code
def spearman(x, y):
    x, y = pd.Series(np.asarray(x, float)), pd.Series(np.asarray(y, float))
    if len(x) < 3:
        return np.nan
    rx, ry = x.rank(method="average"), y.rank(method="average")
    if rx.std() == 0 or ry.std() == 0:
        return np.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def metrics(pred, obs, n):
    """As anchor_v2.py: errors on runs with >= 100 identified MS2; rank correlation of the rates over all runs."""
    pred, obs, n = (np.asarray(a, float) for a in (pred, obs, n))
    ok = obs >= 100
    rel = (pred - obs) / np.maximum(obs, 1)
    l2 = np.log2(np.maximum(pred, 1) / np.maximum(obs, 1))
    return dict(runs=int(len(pred)), runs_ge100=int(ok.sum()),
                median_abs_rel_err=float(np.median(np.abs(rel[ok]))) if ok.any() else np.nan,
                bias=float(2 ** np.mean(l2[ok]) - 1) if ok.any() else np.nan,
                spearman_rate=spearman(pred / n, obs / n) if len(pred) > 2 else np.nan,
                total_rel_err=float(pred.sum() / max(obs.sum(), 1) - 1))


def wilson(k, n, z=Z):
    if n == 0:
        return np.nan, np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def read_table(path):
    from io import StringIO
    rows = [l for l in open(path) if not l.startswith("#")]
    return pd.read_csv(StringIO("".join(rows)), sep="\t", dtype=str, keep_default_na=False).set_index("class")


def refit(a, min_spectra=100):
    """tools/psm_anchor.py's rates from anchor rows a (bin counts); None if it would refuse."""
    nt, nu, ns = a["n_tn"].sum(), a["n_un"].sum(), a["n_sparse"].sum()
    if a["obs_join"].sum() == 0 or nt < min_spectra or nu < min_spectra:
        return None
    ps = a["y_sp"].sum() / ns if ns >= min_spectra else 0.0
    return a["y_tn"].sum() / nt, a["y_un"].sum() / nu, ps


# ---------------------------------------------------------------------------------------------- selftest
def selftest(dev, cal2, summary):
    sp = pd.read_parquet(os.path.join(dev, "g5.spectra.parquet"))
    runs = pd.read_csv(os.path.join(dev, "g5.runs.tsv"), sep="\t", dtype={"serial": str}, keep_default_na=False)
    t2 = read_table(cal2)
    sparse = sp["n_peaks"] < 15
    g = sp.assign(tn=~sparse & sp["tagged"], un=~sparse & ~sp["tagged"],
                  y_tn=sp["identified"] & ~sparse & sp["tagged"], y_un=sp["identified"] & ~sparse & ~sp["tagged"]
                  ).groupby("run_i")
    r = runs.set_index("run_i").join(pd.DataFrame({"n": g.size(), "n_tn": g["tn"].sum(), "n_un": g["un"].sum(),
                                                   "obs": g["identified"].sum(), "y_tn": g["y_tn"].sum(),
                                                   "y_un": g["y_un"].sum()}))
    r = r[r["cls"].isin(["FTMS", "ITMS", "timsTOF"])].copy()
    k2 = t2.loc[r["cls"]]
    r["v2"] = r["n_tn"].to_numpy() * k2["p_tagged"].astype(float).to_numpy() + \
        r["n_un"].to_numpy() * k2["p_untagged"].astype(float).to_numpy()
    r["anchor_refit_loo"] = np.nan
    for pxd, d in r[r["role"] == "test"].groupby("pxd"):
        if len(d) < 2:
            continue
        for i in d.index:
            a = d.drop(index=i)
            pt = a["y_tn"].sum() / max(a["n_tn"].sum(), 1)
            pu = a["y_un"].sum() / max(a["n_un"].sum(), 1)
            r.loc[i, "anchor_refit_loo"] = r.loc[i, "n_tn"] * pt + r.loc[i, "n_un"] * pu
    got = {}
    for scope, m in [("S1 FTMS", r["stratum"] == "S1"), ("S2 ITMS", r["stratum"] == "S2"),
                     ("S3 timsTOF", r["stratum"] == "S3"), ("S1-S3 pooled", r["role"] == "test"),
                     ("series PXD011069", r["pxd"] == "PXD011069"), ("series PXD001006", r["pxd"] == "PXD001006")]:
        d = r[m]
        got[(scope, "v2")] = metrics(d["v2"], d["obs"], d["n"])
        dd = d[d["anchor_refit_loo"].notna()]
        if len(dd):
            got[(scope, "anchor_refit_loo")] = metrics(dd["anchor_refit_loo"], dd["obs"], dd["n"])
    want = pd.read_csv(summary, sep="\t")
    want = want[want["estimator"].isin(["v2", "anchor_refit_loo"])]
    cols = ["runs", "runs_ge100", "median_abs_rel_err", "bias", "spearman_rate", "total_rel_err"]
    worst, rows = 0.0, 0
    for _, w in want.iterrows():
        gv = got.get((w["scope"], w["estimator"]))
        if gv is None:
            print("MISSING", w["scope"], w["estimator"]); return 1
        for c in cols:
            a, b = float(gv[c]), float(w[c])
            dlt = 0.0 if (np.isnan(a) and np.isnan(b)) else abs(a - b)
            worst = max(worst, dlt)
            if not dlt <= 1e-4:
                print(f"FAIL {w['scope']} {w['estimator']} {c}: {a:.6f} vs {b:.6f}")
                return 1
        rows += 1
    if rows != 10:
        print("FAIL: expected 10 rows (6 v2 + 4 anchor_refit_loo), checked", rows); return 1
    print(f"selftest PASS: {rows} rows (v2 x 6 scopes, anchor_refit_loo x 4 scopes), max |diff| {worst:.2e}")
    return 0


# ---------------------------------------------------------------------------------------------- score
def boot(df, stat, rng):
    """Cluster bootstrap by project: 95 % percentile interval of stat(rows)."""
    groups = {k: v for k, v in df.groupby("pxd")}
    keys = list(groups)
    if len(keys) < 2:
        return np.nan, np.nan
    vals = []
    for _ in range(B):
        pick = rng.choice(len(keys), size=len(keys), replace=True)
        d = pd.concat([groups[keys[i]] for i in pick])
        v = stat(d)
        if np.isfinite(v):
            vals.append(v)
    return (float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))) if vals else (np.nan, np.nan)


def mare(d, col="anch"):
    return float(np.median(np.abs((d[col] - d["obs"]) / d["obs"]))) if len(d) else np.nan


def bias(d, col="anch"):
    return float(2 ** np.mean(np.log2(np.maximum(d[col], 1) / d["obs"])) - 1) if len(d) else np.nan


def cover(d, col="anch"):
    return float(((d["obs"] >= d[col] / FACTOR) & (d["obs"] <= d[col] * FACTOR)).mean()) if len(d) else np.nan


def eta2(y, g):
    y = np.asarray(y, float)
    if len(y) < 2 or np.var(y) == 0:
        return np.nan
    df = pd.DataFrame({"y": y, "g": list(g)})
    ss_b = sum(len(v) * (v["y"].mean() - y.mean()) ** 2 for _, v in df.groupby("g"))
    return float(ss_b / ((y - y.mean()) ** 2).sum())


def num(s):
    return pd.to_numeric(s.replace({"n/a": np.nan, "qc_failure": np.nan, "": np.nan}), errors="coerce")


def score(runs_tsv, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(SEED)
    r = pd.read_csv(runs_tsv, sep="\t", dtype=str, keep_default_na=False)
    for c in ("obs", "obs_join", "n_ms2", "n_sparse", "n_tn", "n_un", "y_tn", "y_un", "y_sp"):
        r[c] = pd.to_numeric(r[c]).astype(float)
    r["ship"] = num(r["ship_unflagged"])
    r["anch"] = num(r["anch_unflagged"])
    r["flag"] = r["ship_qc"] == "qc_failure"
    E, lines = [], []

    def end(name, scope, value, passed, n_runs="", n_proj="", lo="", hi="", note=""):
        E.append(dict(endpoint=name, scope=scope, value=value, ci_low=lo, ci_high=hi, runs=n_runs, projects=n_proj,
                      passed=passed, note=note))

    # ---- A: anchored estimate on predicted runs ----
    pred = r[(r["role"] == "predicted") & (r["anchor_table"] == "ok")]
    no_num = pred[pred["anch"].isna()]
    scored = pred[pred["anch"].notna() & (pred["obs"] >= 100)]
    s13 = scored[scored["set"].isin(["S1", "S2", "S3"])]
    a1 = mare(s13); lo, hi = boot(s13, mare, rng)
    end("A1", "S1-S3 pooled", a1, bool(a1 <= 0.25), len(s13), s13["pxd"].nunique(), lo, hi, "<= 0.25")
    a2 = bias(s13); lo, hi = boot(s13, bias, rng)
    end("A2", "S1-S3 pooled", a2, bool(abs(a2) <= 0.15), len(s13), s13["pxd"].nunique(), lo, hi, "within +-0.15")
    k = int(((s13["obs"] >= s13["anch"] / FACTOR) & (s13["obs"] <= s13["anch"] * FACTOR)).sum())
    p, wl, wh = wilson(k, len(s13))
    end("A3", "S1-S3 pooled", p, bool(p >= 0.80 and wl <= 0.90 <= wh), len(s13), s13["pxd"].nunique(), wl, wh,
        f"{k}/{len(s13)} covered; >= 0.80 and Wilson 95 % contains 0.90")
    a4 = {}
    for st in ("S1", "S2", "S3"):
        d = scored[scored["set"] == st]
        npj = d["pxd"].nunique()
        v = mare(d); lo, hi = boot(d, mare, rng)
        concl = npj >= 4
        a4[st] = (bool(v <= 0.35) if concl and np.isfinite(v) else None)
        end("A4", st, v, a4[st] if concl else "descriptive", len(d), npj, lo, hi,
            "<= 0.35" + ("" if concl else f"; {npj} scored projects (< 4): descriptive"))
    a5 = []
    se = scored[scored["set"] == "SE"]
    for pxd in sorted(r.loc[r["set"] == "SE", "pxd"].unique()):
        d = se[se["pxd"] == pxd]
        v = mare(d)
        ok = bool(np.isfinite(v) and v <= 0.15)
        a5.append(ok)
        end("A5", f"series {pxd}", v, ok if len(d) else "no scored run", len(d), 1, note="<= 0.15")
    a5_pass = bool(a5) and all(a5)
    if not a5:
        end("A5", "series", np.nan, "no series", note="no series in the study")

    # ---- F, N ----
    fl = r[r["set"].isin(["S1", "S2", "S3", "SE", "S5"])]
    within2 = (fl["ship"] > 0) & (fl["obs"] > 0) & (fl["ship"] / fl["obs"].where(fl["obs"] > 0) <= 2) & \
        (fl["ship"] / fl["obs"].where(fl["obs"] > 0) >= 0.5)
    kf = int((fl["flag"] & within2).sum())
    p, wl, wh = wilson(kf, len(fl))
    end("F1", "S1-S3, SE, S5", p, bool(p <= 0.05 and wh <= 0.12), len(fl), fl["pxd"].nunique(), wl, wh,
        f"{kf} false flags of {len(fl)} runs ({int(fl['flag'].sum())} flagged); <= 0.05, Wilson upper <= 0.12")
    s5 = r[r["set"] == "S5"]
    kf2 = int(s5["flag"].sum())
    end("F2", "S5", kf2, bool(kf2 <= 1), len(s5), s5["pxd"].nunique(), note=f"{kf2} of {len(s5)} flagged; <= 1 of 12")
    ns, ys = r["n_sparse"].sum(), r["y_sp"].sum()
    n1 = ys / ns if ns else np.nan
    p, wl, wh = wilson(int(ys), int(ns))
    end("N1", "all runs", n1, bool(n1 <= 0.005), len(r), r["pxd"].nunique(), wl, wh,
        f"{int(ys)} identified of {int(ns)} near-empty MS2; <= 0.005")

    ev = {(e["endpoint"], e["scope"]): e["passed"] for e in E}
    c1 = bool(ev[("A1", "S1-S3 pooled")] is True and ev[("A2", "S1-S3 pooled")] is True and
              ev[("A3", "S1-S3 pooled")] is True and a5_pass)
    c2 = bool(ev[("F1", "S1-S3, SE, S5")] is True and ev[("F2", "S5")] is True)
    c3 = bool(ev[("N1", "all runs")] is True)
    pd.DataFrame(E).to_csv(os.path.join(out, "endpoints.tsv"), sep="\t", index=False, float_format="%.4f")

    # ---- descriptive ----
    D = []

    def desc(what, scope, **kw):
        D.append(dict(analysis=what, scope=scope, **kw))

    # shipped table, unanchored (v1 endpoints P1-P2c), every run of a set
    for scope, m in [("S1", r["set"] == "S1"), ("S2", r["set"] == "S2"), ("S3", r["set"] == "S3"),
                     ("S1-S3 pooled", r["set"].isin(["S1", "S2", "S3"])), ("SE", r["set"] == "SE"),
                     ("S5", r["set"] == "S5")]:
        d = r[m & r["ship"].notna()]
        mt = metrics(d["ship"], d["obs"], d["n_ms2"])
        dd = d[d["obs"] >= 100]
        l2 = np.log2(np.maximum(dd["ship"], 1) / dd["obs"])
        desc("shipped_unanchored", scope, runs=mt["runs"], runs_ge100=mt["runs_ge100"],
             median_abs_rel_err=mt["median_abs_rel_err"], bias=mt["bias"], spearman_rate=mt["spearman_rate"],
             loa_low=float(2 ** (l2.mean() - 1.96 * l2.std(ddof=1))) if len(l2) > 1 else np.nan,
             loa_high=float(2 ** (l2.mean() + 1.96 * l2.std(ddof=1))) if len(l2) > 1 else np.nan,
             projects=d["pxd"].nunique())
    # anchored: rank correlation across and within projects
    for scope, m in [("S1-S3 pooled", pred["set"].isin(["S1", "S2", "S3"])), ("S1", pred["set"] == "S1"),
                     ("S2", pred["set"] == "S2"), ("S3", pred["set"] == "S3"), ("SE", pred["set"] == "SE")]:
        d = pred[m & pred["anch"].notna()]
        mt = metrics(d["anch"], d["obs"], d["n_ms2"]) if len(d) else {}
        desc("anchored_across", scope, runs=len(d), spearman_rate=mt.get("spearman_rate", np.nan),
             total_rel_err=mt.get("total_rel_err", np.nan), coverage_2_8=cover(d[d["obs"] >= 100]))
    for pxd, d in pred[pred["anch"].notna()].groupby("pxd"):
        desc("anchored_within", pxd, set=d["set"].iloc[0], runs=len(d),
             spearman_rate=spearman(d["anch"] / d["n_ms2"], d["obs"] / d["n_ms2"]),
             median_abs_rel_err=mare(d[d["obs"] >= 100]))
    # flag sensitivity
    over = pred[pred["anch"].notna() & ((pred["obs"] == 0) | (pred["anch"] / pred["obs"].where(pred["obs"] > 0) >= 4))]
    desc("flag_sensitivity", "predicted runs, anchored >= 4x obs", runs=len(over), flagged=int(over["flag"].sum()),
         list=";".join(f"{a}:{b}" for a, b in zip(over["pxd"], over["run"])))
    allover = r[r["ship"].notna() & ((r["obs"] == 0) | (r["ship"] / r["obs"].where(r["obs"] > 0) >= 4))]
    desc("flag_sensitivity", "all runs, shipped >= 4x obs", runs=len(allover), flagged=int(allover["flag"].sum()))
    # subsets of anchors (1, 2, 3) and scale-only, recomputed from the bin counts
    sub = []
    for pxd, d in r[r["set"].isin(["S1", "S2", "S3", "SE"])].groupby("pxd"):
        an = d[d["role"] == "anchor"]
        pr = d[(d["role"] == "predicted") & (d["obs"] >= 100)]
        if not len(pr):
            continue
        for kk in (1, 2, 3):
            for combo in itertools.combinations(an.index, kk):
                a = an.loc[list(combo)]
                rt = refit(a)
                if rt is None:
                    sub.append(dict(pxd=pxd, set=d["set"].iloc[0], k=kk, anchors=len(combo), refused=1)); continue
                est = pr["n_tn"] * rt[0] + pr["n_un"] * rt[1] + pr["n_sparse"] * rt[2]
                scale = pr["ship"] * a["obs"].sum() / max(a["ship"].sum(), 1e-9)
                for i in pr.index:
                    sub.append(dict(pxd=pxd, set=d["set"].iloc[0], k=kk, run=pr.loc[i, "run"], refused=0,
                                    obs=pr.loc[i, "obs"], refit=est[i], scale=scale[i], fastag=pr.loc[i, "anch"]))
    sub = pd.DataFrame(sub)
    if len(sub):
        sub.to_csv(os.path.join(out, "anchor_subsets.tsv"), sep="\t", index=False, float_format="%.4f")
        ok = sub[sub["refused"] == 0]
        for scope, m in [("S1-S3 pooled", ok["set"].isin(["S1", "S2", "S3"])), ("SE", ok["set"] == "SE")]:
            for kk in (1, 2, 3):
                d = ok[m & (ok["k"] == kk)]
                if len(d):
                    desc("anchor_subsets", f"{scope}, {kk} anchor(s)", rows=len(d),
                         median_abs_rel_err_refit=mare(d, "refit"), bias_refit=bias(d, "refit"),
                         median_abs_rel_err_scale=mare(d, "scale"), bias_scale=bias(d, "scale"),
                         refused=int(((sub["k"] == kk) & (sub["refused"] == 1) &
                                      (sub["set"].isin(["S1", "S2", "S3"]) if scope != "SE" else sub["set"] == "SE")).sum()))
        d3 = ok[(ok["k"] == 3) & ok["fastag"].notna()]
        if len(d3):
            desc("check", "FASTag anchored vs recomputed (3 anchors)", rows=len(d3),
                 max_rel_diff=float(np.max(np.abs(d3["fastag"] - d3["refit"]) / np.maximum(d3["refit"], 1))))
    # residual by model / serial / project
    for est in ("anch", "ship"):
        d = (s13 if est == "anch" else r[r["set"].isin(["S1", "S2", "S3"]) & r["ship"].notna() & (r["obs"] >= 100)])
        if len(d) > 2:
            y = np.log2(np.maximum(d[est], 1) / d["obs"])
            desc("residual_eta2", "anchored, predicted S1-S3" if est == "anch" else "shipped, all S1-S3",
                 runs=len(d), model=eta2(y, d["model"]), n_model=d["model"].nunique(),
                 serial=eta2(y, d["serial"]), n_serial=d["serial"].nunique(),
                 project=eta2(y, d["pxd"]), n_project=d["pxd"].nunique())
    pd.DataFrame(D).to_csv(os.path.join(out, "descriptive.tsv"), sep="\t", index=False, float_format="%.4f")

    # ---- per run ----
    pr_cols = ["set", "role", "pxd", "run", "cls", "model", "serial", "n_ms2", "n_sparse", "obs", "ship", "ship_qc",
               "ship_reasons", "anch", "anch_qc", "anchor_table"]
    pr = r[pr_cols].copy()
    pr["ship_rel_err"] = (r["ship"] - r["obs"]) / r["obs"].where(r["obs"] > 0)
    pr["anch_rel_err"] = (r["anch"] - r["obs"]) / r["obs"].where(r["obs"] > 0)
    pr["anch_covered_2_8"] = np.where(r["anch"].notna() & (r["obs"] > 0),
                                      ((r["obs"] >= r["anch"] / FACTOR) & (r["obs"] <= r["anch"] * FACTOR)).astype(int), "")
    pr["in_A"] = r.index.isin(scored.index).astype(int)
    pr.to_csv(os.path.join(out, "per_run.tsv"), sep="\t", index=False, float_format="%.4f")

    # ---- figure ----
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        col = {"S1": "#1f77b4", "S2": "#ff7f0e", "S3": "#2ca02c", "SE": "#9467bd", "S5": "#8c564b"}
        fig, ax = plt.subplots(1, 2, figsize=(11, 5.2), sharex=True, sharey=True)
        for k, (est, title, dd) in enumerate([("ship", "A  shipped v2 table (unanchored), all runs", r),
                                              ("anch", "B  anchored (3 anchors), predicted runs", pred)]):
            d = dd[dd[est].notna() & (dd["obs"] > 0)]
            for s, g in d.groupby("set"):
                f = g["flag"]
                ax[k].scatter(g.loc[~f, "obs"], g.loc[~f, est].clip(lower=1), s=18, c=col.get(s, "k"), label=s,
                              alpha=0.8, edgecolors="none")
                if f.any():
                    ax[k].scatter(g.loc[f, "obs"], g.loc[f, est].clip(lower=1), s=60, facecolors="none",
                                  edgecolors="red", linewidths=1.4, label=f"{s} flagged (qc_failure)")
            lim = [10, 2e5]
            ax[k].plot(lim, lim, "k-", lw=0.8)
            ax[k].plot(lim, [x * FACTOR for x in lim], "k:", lw=0.6)
            ax[k].plot(lim, [x / FACTOR for x in lim], "k:", lw=0.6)
            ax[k].set_xscale("log"); ax[k].set_yscale("log"); ax[k].set_xlim(lim); ax[k].set_ylim(lim)
            ax[k].set_title(title, fontsize=10); ax[k].set_xlabel("observed identified MS2 (Sage, 1 % PSM FDR)")
            ax[k].legend(fontsize=7, loc="upper left")
        ax[0].set_ylabel("estimated identified MS2 (psm_estimate_unflagged)")
        fig.suptitle("PREREG-psm-v2 held-out test: predicted vs observed (dotted: x/÷ 2.8)", fontsize=11)
        fig.tight_layout()
        fig.savefig(os.path.join(out, "pred_vs_obs.png"), dpi=150); fig.savefig(os.path.join(out, "pred_vs_obs.pdf"))
    except Exception as e:  # noqa: BLE001
        print("figure failed:", e)

    def yn(v):
        return "PASS" if v is True else ("FAIL" if v is False else str(v))
    with open(os.path.join(out, "verdict.txt"), "w") as o:
        for e in E:
            o.write(f"{e['endpoint']}\t{e['scope']}\t{e['value']}\t{yn(e['passed'])}\t{e['note']}\n")
        o.write(f"C1 anchored estimate: {'HOLDS' if c1 else 'DOES NOT HOLD'}\n")
        o.write(f"C2 QC flag: {'HOLDS' if c2 else 'DOES NOT HOLD'}\n")
        o.write(f"C3 near-empty premise: {'HOLDS' if c3 else 'DOES NOT HOLD'}\n")
        o.write("A4 per class: " + ", ".join(f"{k} {yn(v) if v is not None else 'descriptive'}" for k, v in a4.items()) + "\n")
        if len(no_num):
            o.write("predicted runs without an anchored number: " + ";".join(no_num["run"]) + "\n")
        ref = r.loc[r["anchor_table"].str.startswith("refused"), "pxd"].unique()
        if len(ref):
            o.write("projects whose table psm_anchor.py refused (C2/C3 only): " + ";".join(ref) + "\n")
    print(open(os.path.join(out, "verdict.txt")).read())
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        sys.exit(selftest(*sys.argv[2:5]))
    elif sys.argv[1] == "score":
        sys.exit(score(*sys.argv[2:4]))
    sys.exit(__doc__)
