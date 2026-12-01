"""Scorer of PREREG-qc-validation (sections 2.3, 5 and 6). Frozen at G1; run once at G5.

    python3 -I score_qcval.py calibrate SPECTRA_TSV RUNS_TSV OUT_DIR
    python3 -I score_qcval.py score     RUNS_TSV CALIBRATION_TSV OUT_DIR
    python3 -I score_qcval.py selftest  PSMCOUNT_PER_RUN_TSV PSMCOUNT_SUMMARY_TSV

calibrate  SPECTRA_TSV: one row per MS2 of the calibration runs: run, pxd, class, role (dev|calibration|interval),
           tagged (0/1, best tag E <= 0.01), identified (0/1, Sage rank-1 target at spectrum q <= 0.01).
           RUNS_TSV: run, pxd, class, role, n_ms2, n_tagged, observed.
           Writes calibration-qcval.tsv: class, p_tagged, p_untagged, p_all, n_runs, s_w, s_b, s_c, factor, sources.
score      RUNS_TSV: run, pxd, stratum (S1..S4|series), class, role (test|series), n_ms2, n_tagged, observed,
           sum_p (optional), instrument_model, instrument_serial_number, tier, level.
           Writes per_run.tsv, endpoints.tsv, verdict.txt, secondary.tsv, residual_by_instrument.tsv and the
           figure pred_vs_obs.png / .pdf.
selftest   reproduces PSMCOUNT summary.tsv (two_bin and ms2_rate: median abs. rel. error, Spearman of the rate)
           from its per_run.tsv, with the training rates solved from the per-run estimates (development data only).

Amendment 1 (2026-12-01, before any calibration or test spectrum was searched or tagged): P3 and the P1 decision
as below; the export of a class needs the pooled P1 pass, its stratum's rho >= 0.20, and P2a-c, P3, P4 there.
Amendment 2 (2026-12-01, before any series or test spectrum was searched, tagged or downloaded): the series rho (PS)
is descriptive and no longer a condition of the tag-yield claim.

Endpoint definitions (fixed at the freeze, as amended):
  rate_pred = estimate / n_ms2; rate_obs = observed / n_ms2
  P1  Spearman(rate_pred, rate_obs)                          pooled >= 0.55 and boot lo >= 0.35; per stratum
                                                             descriptive, but no conclusive stratum < 0.20 (Amendment 1)
  P2a median |est/obs - 1| (runs with observed >= 100)        stratum <= 0.25; pooled <= 0.20
  P2b 2^mean(log2(est/obs)) - 1                              |.| <= 0.15
  P2c 95 % limits of agreement 2^(mean +- 1.96 sd) of log2    within [1/1.6, 1.6]
  P3  share of runs with obs in [est/factor, est*factor]     >= 0.80 and Wilson 95 % interval contains 0.90
                                                             (Amendment 1; the 0.97 cap is dropped)
  P4  P2a(two_bin) - P2a(baseline)                           <= +0.02
  PS  Spearman(tag_yield, rate_obs) within a series           descriptive (Amendment 2; was >= 0.50)
  Bootstrap: 2,000 resamples of PXDs (cluster bootstrap), seed 20261201, percentile 95 % interval.
"""
import os, sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

SEED, BOOT = 20261201, 2000
Z90 = 1.6448536269514722
MIN_OBS = 100
TH = dict(p1_stratum=0.50, p1_pooled=0.55, p1_pooled_lo=0.35, p2a_stratum=0.25, p2a_pooled=0.20, p2b=0.15,
          p2c=1.6, p3_lo=0.80, p3_target=0.90, p4=0.02, ps=0.50, p1_floor=0.20)
STRATA = ["S1", "S2", "S3", "S4"]
NEAR_TRAINING_SERIES = {"PXD001006"}


# ---------- calibration (section 2.3) ----------
def rates(spec):
    t = spec[spec.tagged == 1]["identified"]
    u = spec[spec.tagged == 0]["identified"]
    return float(t.mean()), float(u.mean()), float(spec["identified"].mean())


def two_bin(n_ms2, n_tagged, p_t, p_u):
    return n_tagged * p_t + (n_ms2 - n_tagged) * p_u


def calibrate(spec_path, runs_path, out):
    spec = pd.read_csv(spec_path, sep="\t")
    runs = pd.read_csv(runs_path, sep="\t")
    rows, offsets, within = [], [], {}
    for c in sorted(runs["class"].unique()):
        rc, sc = runs[runs["class"] == c], spec[spec["class"] == c]
        # rates: development data for FTMS/ITMS, the calibration PXDs (pooled) for timsTOF/Astral
        src = "dev" if (sc.role == "dev").any() else "calibration"
        p_t, p_u, p_a = rates(sc[sc.role == src])
        e_by_pxd = {}
        for pxd, rp in rc.groupby("pxd"):
            if src == "calibration" and rp.role.iloc[0] == "calibration" and sc[sc.role == "calibration"].pxd.nunique() > 1:
                other = sc[(sc.role == "calibration") & (sc.pxd != pxd)]
                qt, qu, _ = rates(other)                       # leave one PXD out
            else:
                qt, qu = p_t, p_u
            rp = rp[rp.observed >= MIN_OBS]
            if rp.empty:
                continue
            e = np.log(rp.observed.values / two_bin(rp.n_ms2.values, rp.n_tagged.values, qt, qu))
            e_by_pxd[pxd] = (e, rp.role.iloc[0])
        resid = np.concatenate([e - e.mean() for e, _ in e_by_pxd.values()]) if e_by_pxd else np.array([])
        dof = len(resid) - len(e_by_pxd)
        within[c] = float(np.sum(resid ** 2) / dof) if dof > 0 else np.nan
        for pxd, (e, role) in e_by_pxd.items():
            # dev PXDs are left out of s_b (their rates come from themselves); a single calibration PXD whose
            # rates come from itself adds no offset either (owner's decision on draft 2)
            if role == "dev" or (role == "calibration" and sc[sc.role == "calibration"].pxd.nunique() == 1):
                continue
            offsets.append(float(e.mean()))
        rows.append(dict(**{"class": c}, p_tagged=p_t, p_untagged=p_u, p_all=p_a, n_runs=len(rc), source=src,
                         sources=",".join(sorted(rc.pxd.unique()))))
    s_b2 = float(np.mean(np.square(offsets))) if offsets else 0.0
    for r in rows:
        r["s_w"] = float(np.sqrt(within[r["class"]]))
        r["s_b"] = float(np.sqrt(s_b2))
        r["n_offsets"] = len(offsets)
        r["s_c"] = float(np.sqrt(s_b2 + within[r["class"]]))
        r["factor"] = float(np.exp(Z90 * r["s_c"]))
    os.makedirs(out, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(out, "calibration-qcval.tsv"), sep="\t", index=False, float_format="%.6f")


# ---------- endpoints (section 5) ----------
def rho(x, y):
    return float(spearmanr(x, y).statistic) if len(x) >= 3 else np.nan


def cluster_boot(df, fn, seed=SEED, n=BOOT):
    rng = np.random.default_rng(seed)
    groups = {k: g for k, g in df.groupby("pxd")}
    keys = np.array(sorted(groups))
    vals = []
    for _ in range(n):
        pick = rng.choice(keys, size=len(keys), replace=True)
        d = pd.concat([groups[k] for k in pick])
        v = fn(d)
        if np.isfinite(v):
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (np.nan, np.nan)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def endpoint_rows(d, scope, est, base="baseline", pooled=False):
    r = dict(scope=scope, estimator=est, runs=len(d), pxds=d.pxd.nunique())
    rate_obs = d.observed / d.n_ms2
    r["P1_rho"] = rho(d[est] / d.n_ms2, rate_obs)
    r["P1_lo"], r["P1_hi"] = cluster_boot(d, lambda x: rho(x[est] / x.n_ms2, x.observed / x.n_ms2))
    q = d[d.observed >= MIN_OBS]
    r["runs_rel"] = len(q)
    rel = q[est] / q.observed - 1
    r["P2a_mdape"] = float(np.median(np.abs(rel))) if len(q) else np.nan
    l2 = np.log2(q[est] / q.observed)
    r["P2b_bias"] = float(2 ** l2.mean() - 1) if len(q) else np.nan
    sd = float(l2.std(ddof=1)) if len(q) > 1 else np.nan
    r["P2c_loa_lo"], r["P2c_loa_hi"] = (float(2 ** (l2.mean() - 1.96 * sd)), float(2 ** (l2.mean() + 1.96 * sd))) \
        if len(q) > 1 else (np.nan, np.nan)
    if "factor" in d and est == "two_bin":
        inside = ((q.observed >= q[est] / q.factor) & (q.observed <= q[est] * q.factor))
        r["P3_cov"] = float(inside.mean()) if len(q) else np.nan
        r["P3_lo"], r["P3_hi"] = wilson(int(inside.sum()), len(q))
    if base in d and est != base:
        b = np.median(np.abs(q[base] / q.observed - 1)) if len(q) else np.nan
        r["P4_diff"] = float(r["P2a_mdape"] - b)
    if est == "two_bin":
        p1_need = TH["p1_pooled"] if pooled else TH["p1_stratum"]
        p2a_need = TH["p2a_pooled"] if pooled else TH["p2a_stratum"]
        r["P1_pass"] = r["P1_rho"] >= p1_need and (not pooled or r["P1_lo"] >= TH["p1_pooled_lo"])
        r["P2a_pass"] = r["P2a_mdape"] <= p2a_need
        r["P2b_pass"] = abs(r["P2b_bias"]) <= TH["p2b"]
        r["P2c_pass"] = r["P2c_loa_lo"] >= 1 / TH["p2c"] and r["P2c_loa_hi"] <= TH["p2c"]
        r["P3_pass"] = (r.get("P3_cov", np.nan) >= TH["p3_lo"]
                        and r.get("P3_lo", np.nan) <= TH["p3_target"] <= r.get("P3_hi", np.nan))
        r["P4_pass"] = r.get("P4_diff", np.inf) <= TH["p4"]
        r["conclusive"] = len(q) >= 10 and d.pxd.nunique() >= 3
    return r


def score(runs_path, cal_path, out):
    os.makedirs(out, exist_ok=True)
    d = pd.read_csv(runs_path, sep="\t")
    cal = pd.read_csv(cal_path, sep="\t").set_index("class")
    d["p_tagged"] = d["class"].map(cal.p_tagged)
    d["p_untagged"] = d["class"].map(cal.p_untagged)
    d["factor"] = d["class"].map(cal.factor)
    d["two_bin"] = two_bin(d.n_ms2, d.n_tagged, d.p_tagged, d.p_untagged)
    d["baseline"] = d.n_ms2 * d["class"].map(cal.p_all)
    d["tag_yield"] = d.n_tagged / d.n_ms2
    d["log2_resid"] = np.log2(d.two_bin / d.observed.clip(lower=1))
    d.to_csv(os.path.join(out, "per_run.tsv"), sep="\t", index=False, float_format="%.6g")
    t = d[d.role == "test"]
    ests = ["two_bin", "baseline"] + (["sum_p"] if "sum_p" in d and d.sum_p.notna().any() else [])
    rows = []
    for est in ests:
        for s in STRATA:
            ds = t[t.stratum == s]
            if len(ds):
                rows.append(endpoint_rows(ds, s, est))
        rows.append(endpoint_rows(t, "pooled", est, pooled=True))
    ser = []
    for pxd, g in d[d.role == "series"].groupby("pxd"):
        ser.append(dict(scope="series:" + pxd, estimator="tag_yield", runs=len(g), pxds=1,
                        P1_rho=rho(g.tag_yield, g.observed / g.n_ms2),
                        PS_pass=rho(g.tag_yield, g.observed / g.n_ms2) >= TH["ps"],
                        near_training=pxd in NEAR_TRAINING_SERIES))
    ep = pd.DataFrame(rows + ser)
    ep.to_csv(os.path.join(out, "endpoints.tsv"), sep="\t", index=False, float_format="%.4f")
    verdict(ep, out)
    residual_by_instrument(t, out)
    figure(d, out)


def verdict(ep, out):
    tb = ep[ep.estimator == "two_bin"].set_index("scope")
    lines = []
    concl = [s for s in STRATA if s in tb.index and tb.loc[s, "conclusive"]]
    p1_strata = [s for s in concl if tb.loc[s, "P1_rho"] >= TH["p1_stratum"]]   # descriptive (Amendment 1)
    low = [s for s in concl if tb.loc[s, "P1_rho"] < TH["p1_floor"]]
    series = ep[ep.scope.str.startswith("series:") & ~ep.get("near_training", False).astype(bool)]
    ps_ok = bool(len(series)) and bool(series.PS_pass.all())
    ty = bool(tb.loc["pooled", "P1_pass"]) and not low          # series rho descriptive (Amendment 2)
    lines.append(f"tag yield linked to identification: {'PASS' if ty else 'FAIL'} (pooled P1 "
                 f"{tb.loc['pooled', 'P1_rho']:.3f} [{tb.loc['pooled', 'P1_lo']:.3f}, {tb.loc['pooled', 'P1_hi']:.3f}]; "
                 f"strata with rho >= 0.50 (descriptive): {p1_strata}; conclusive: {concl}; below 0.20: {low}; "
                 f"series rho >= 0.50 (descriptive): {ps_ok})")
    for s in STRATA:
        if s not in tb.index:
            lines.append(f"{s}: no runs")
            continue
        r = tb.loc[s]
        floor_ok = r["P1_rho"] >= TH["p1_floor"]
        allp = bool(tb.loc["pooled", "P1_pass"]) and floor_ok and all(
            bool(r[k]) for k in ("P2a_pass", "P2b_pass", "P2c_pass", "P3_pass", "P4_pass"))
        state = "INCONCLUSIVE" if not r["conclusive"] else ("PASS" if allp else "FAIL")
        lines.append(f"{s} estimated identified MS2 export: {state} pooledP1={'y' if bool(tb.loc['pooled', 'P1_pass']) else 'n'} "
                     f"rho>=0.20={'y' if floor_ok else 'n'} (stratum P1 descriptive) "
                     + " ".join(f"{k}={'y' if bool(r[k]) else 'n'}" for k in
                                ("P1_pass", "P2a_pass", "P2b_pass", "P2c_pass", "P3_pass", "P4_pass")))
    open(os.path.join(out, "verdict.txt"), "w").write("\n".join(lines) + "\n")


def residual_by_instrument(t, out):
    """Descriptive only (D. Tabb's request): share of the log residual's variance explained by instrument model
    and by serial number within each stratum (one-way ANOVA eta^2), plus group counts. Not a pass criterion."""
    rows = []
    for s, ds in t.groupby("stratum"):
        y = ds.log2_resid.values
        sst = float(np.sum((y - y.mean()) ** 2))
        for key in ("instrument_model", "instrument_serial_number", "pxd"):
            if key not in ds:
                continue
            g = ds.groupby(ds[key].fillna("unknown"))["log2_resid"]
            ssb = float(sum(len(v) * (v.mean() - y.mean()) ** 2 for _, v in g))
            rows.append(dict(stratum=s, factor=key, groups=g.ngroups, groups_with_2plus=int((g.size() >= 2).sum()),
                             runs=len(ds), eta2=ssb / sst if sst > 0 else np.nan))
    pd.DataFrame(rows).to_csv(os.path.join(out, "residual_by_instrument.tsv"), sep="\t", index=False,
                              float_format="%.4f")


def figure(d, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = d[d.role == "test"]
    ests = [("two_bin", "two-bin estimator")] + ([("sum_p", "summed probabilities")]
                                                  if "sum_p" in t and t.sum_p.notna().any() else [])
    colors = dict(S1="#1b6ca8", S2="#d1495b", S3="#2e8b57", S4="#8a5cc2")
    markers = "osD^v<>phX*P8Hd"
    fig, axes = plt.subplots(1, len(ests), figsize=(6 * len(ests), 5.6), squeeze=False)
    pxds = sorted(t.pxd.unique())
    for ax, (col, title) in zip(axes[0], ests):
        for i, pxd in enumerate(pxds):
            g = t[t.pxd == pxd]
            ax.scatter(g.observed.clip(lower=1), g[col].clip(lower=1), s=28, c=colors.get(g.stratum.iloc[0], "grey"),
                       marker=markers[i % len(markers)], edgecolors="none", alpha=0.85)
        lo = max(1, min(t.observed.min(), t[col].min()) * 0.7)
        hi = max(t.observed.max(), t[col].max()) * 1.4
        ax.plot([lo, hi], [lo, hi], color="black", lw=0.8)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
        ax.set_xlabel("observed identified MS2 (Sage, 1 % PSM FDR)")
        ax.set_ylabel("predicted identified MS2")
        ax.set_title(title)
    for s, c in colors.items():
        axes[0][0].scatter([], [], c=c, label=s)
    axes[0][0].legend(title="stratum (shape = PXD)", frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "pred_vs_obs.png"), dpi=200)
    fig.savefig(os.path.join(out, "pred_vs_obs.pdf"))


# ---------- self-test on development data ----------
def selftest(per_run, summary):
    pr = pd.read_csv(per_run, sep="\t")
    sm = pd.read_csv(summary, sep="\t").set_index(["split", "estimator"])
    ok = True
    for split, g in pr.groupby("split"):
        A = np.c_[g.n_tagged.values, (g.n_ms2 - g.n_tagged).values]
        (p_t, p_u), *_ = np.linalg.lstsq(A, g.two_bin.values, rcond=None)
        p_a = float(np.median(g.ms2_rate / g.n_ms2))
        d = g.assign(two_bin=two_bin(g.n_ms2, g.n_tagged, p_t, p_u), baseline=g.n_ms2 * p_a, pxd=split)
        for est, name in (("two_bin", "two_bin"), ("baseline", "ms2_rate")):
            rel = d[est] / d.observed.clip(lower=1) - 1
            mdape = float(np.median(np.abs(rel)))
            r = rho(d[est] / d.n_ms2, d.observed / d.n_ms2) if est == "two_bin" else np.nan
            ref = sm.loc[(split, name)]
            good = abs(mdape - ref.median_abs_rel_err) < 1e-3 and (est != "two_bin" or abs(r - ref.spearman_rate) < 1e-3)
            ok &= good
            print(f"{split:18s} {name:9s} mdape {mdape:.4f} (ref {ref.median_abs_rel_err:.4f})"
                  + (f" rho {r:.4f} (ref {ref.spearman_rate:.4f})" if est == "two_bin" else "") + ("" if good else "  MISMATCH"))
    print("selftest", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "calibrate":
        calibrate(*sys.argv[2:5])
    elif cmd == "score":
        score(*sys.argv[2:5])
    elif cmd == "selftest":
        sys.exit(0 if selftest(*sys.argv[2:4]) else 1)
    else:
        sys.exit(__doc__)
