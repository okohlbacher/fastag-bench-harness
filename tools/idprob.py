"""Per-spectrum identification probability from FASTag census features (D. Tabb's follow-up, 2026-11-27).

    python idprob.py PANDEY_FEATURES CPTAC_FEATURES OUTDIR [--train-rows N] [--seed S]

Inputs: features.tsv.gz of the tagyield_topn evaluator (one row per census MS2 row, `identified` = MSFragger
top hit a target at per-RAW target-decoy q <= 0.01). Needs numpy, pandas, scikit-learn (mokapot env).

Features (Dave Tabb's list):
  log_tic        log10 of the census `tic` (summed intensity of the MS2 peaks as read; 0 -> log10(1))
  n_peaks_kept   peaks after the precursor cut, m/z collapse, deisotoping and the peak budget
  rt_dist        |rt - median MS2 rt of the run| / (IQR of the run's MS2 rt / 2)
  n_found        tags found (before -fasta; capped at -max_tags 50)
  max_len_gapless  longest ungapped tag among the 25 best rows (0 = none)
  n_compl        kept peaks with a 1+ complement (precursor and fragment masses)
  xrea           Xrea (Na & Paek 2006), census format 4
Reported alongside, not in the models: max_len (census; a gap counts as its two residues), int_gini,
neg_log_best_e (-log10 best tag E; untagged = -log10(20) - 1).

Writes: auc_features.tsv (per feature: pooled AUC and per-run median/IQR, per data set), p_id_tagged.tsv,
model_heldout.tsv (AUCs of the held-out splits), calibration.tsv (deciles of the predicted probability),
importances.tsv (logistic coefficients on standardized features; permutation AUC drop for the boosted model).
Splits: Pandey by tissue (half of the stage_tissue groups train, the other half test, fixed seed); CPTAC by
patient (half of the TCGA samples train); transfer: train on all Pandey, test on all CPTAC.
"""
import argparse, os, re
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.preprocessing import StandardScaler

MODEL = ["log_tic", "n_peaks_kept", "rt_dist", "n_found", "max_len_gapless", "n_compl", "xrea"]
EXTRA = ["max_len", "int_gini", "neg_log_best_e"]
NUM = ["rt", "n_peaks", "n_peaks_kept", "n_edges", "n_compl", "int_gini", "tic", "xrea", "n_found", "n_reported",
       "best_evalue", "best_len", "max_len", "res_cover", "tag_cover", "max_len_gapless", "n_rows_e01"]


def load(path, group_of):
    d = pd.read_csv(path, sep="\t", dtype={"run": "category", "status": "category"})
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["log_tic"] = np.log10(d["tic"].fillna(0).clip(lower=0) + 1)
    for c in ("n_peaks_kept", "n_found", "n_compl", "max_len", "max_len_gapless", "int_gini", "xrea"):
        d[c] = d[c].fillna(0)
    g = d.groupby("run", observed=True)["rt"]
    med = g.transform("median"); iqr = g.transform(lambda x: x.quantile(0.75) - x.quantile(0.25))
    d["rt_dist"] = (d["rt"] - med).abs() / (iqr / 2).replace(0, np.nan)
    d["rt_dist"] = d["rt_dist"].fillna(d["rt_dist"].median())
    d["neg_log_best_e"] = (-np.log10(d["best_evalue"].where(d["best_evalue"] > 0))).fillna(-np.log10(20) - 1)
    d["tagged"] = (d["best_evalue"] <= 0.01).astype(int)
    d["group"] = d["run"].astype(str).map(group_of).astype("category")
    return d


def pandey_group(run):
    m = re.match(r"^(Adult|Fetal)_(.+?)_(bRP|Gel)_", run)
    return f"{m.group(1)}_{m.group(2)}" if m else run


def cptac_group(run):
    return run.split("_")[0]   # TCGA sample


def auc(y, s):
    return roc_auc_score(y, s) if 0 < y.sum() < len(y) else np.nan


def feature_aucs(d, name):
    rows = []
    for f in MODEL + EXTRA:
        per = d.groupby("run", observed=True).apply(lambda x: auc(x["identified"].values, x[f].values),
                                                    include_groups=False).dropna()
        rows.append(dict(dataset=name, feature=f, pooled_auc=auc(d["identified"].values, d[f].values),
                         run_median=per.median(), run_q25=per.quantile(0.25), run_q75=per.quantile(0.75),
                         runs=len(per)))
    return rows


def split(d, seed):
    gs = np.array(sorted(d["group"].cat.categories))
    rng = np.random.default_rng(seed); rng.shuffle(gs)
    tr = set(gs[: len(gs) // 2])
    m = d["group"].isin(tr).values
    return d[m], d[~m]


def sample(d, n, seed):
    return d.sample(n=n, random_state=seed) if len(d) > n else d


def fit(train, n_rows, seed):
    t = sample(train, n_rows, seed)
    X = t[MODEL].values.astype(float); y = t["identified"].values
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(max_iter=1000).fit(sc.transform(X), y)
    hgb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                                         early_stopping=True, random_state=seed).fit(X, y)
    return sc, lr, hgb


def predict(models, d):
    sc, lr, hgb = models
    X = d[MODEL].values.astype(float)
    return {"logistic": lr.predict_proba(sc.transform(X))[:, 1], "boosted": hgb.predict_proba(X)[:, 1]}


def evaluate_split(name, train, test, n_rows, seed, out):
    models = fit(train, n_rows, seed)
    pr = predict(models, test)
    y = test["identified"].values
    res, cal, imp = [], [], []
    for m, p in pr.items():
        per = pd.DataFrame({"run": test["run"].values, "y": y, "p": p}).groupby("run", observed=True).apply(
            lambda x: auc(x["y"].values, x["p"].values), include_groups=False).dropna()
        res.append(dict(split=name, model=m, train_runs=train["run"].nunique(), test_runs=test["run"].nunique(),
                        train_groups=train["group"].nunique(), test_groups=test["group"].nunique(),
                        test_spectra=len(test), test_id_rate=y.mean(), pooled_auc=auc(y, p),
                        run_median_auc=per.median(), run_q25=per.quantile(0.25), run_q75=per.quantile(0.75),
                        brier=brier_score_loss(y, p), mean_pred=p.mean()))
        q = pd.qcut(p, 10, labels=False, duplicates="drop")
        for k in sorted(set(q)):
            s = q == k
            cal.append(dict(split=name, model=m, decile=int(k) + 1, n=int(s.sum()), p_lo=p[s].min(), p_hi=p[s].max(),
                            mean_pred=p[s].mean(), observed=y[s].mean()))
    sc, lr, hgb = models
    for f, c in zip(MODEL, lr.coef_[0]):
        imp.append(dict(split=name, model="logistic", feature=f, value=c, kind="coef_std"))
    ts = sample(test, 300000, seed + 1)
    X = ts[MODEL].values.astype(float); yy = ts["identified"].values
    base = auc(yy, hgb.predict_proba(X)[:, 1])
    rng = np.random.default_rng(seed)
    for j, f in enumerate(MODEL):
        drops = []
        for _ in range(3):
            Xp = X.copy(); Xp[:, j] = rng.permutation(Xp[:, j])
            drops.append(base - auc(yy, hgb.predict_proba(Xp)[:, 1]))
        imp.append(dict(split=name, model="boosted", feature=f, value=float(np.mean(drops)), kind="perm_auc_drop"))
    return res, cal, imp


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pandey"); ap.add_argument("cptac"); ap.add_argument("out")
    ap.add_argument("--train-rows", type=int, default=3000000); ap.add_argument("--seed", type=int, default=20261127)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    P = load(a.pandey, pandey_group); C = load(a.cptac, cptac_group) if a.cptac != "-" else None   # "-": Pandey only
    sets = [("PXD000561", P)] + ([("PXD001945", C)] if C is not None else [])
    rows = []
    for name, d in sets:
        t = d["tagged"] == 1
        rows.append(dict(dataset=name, runs=d["run"].nunique(), ms2=len(d), identified=int(d["identified"].sum()),
                         tagged=int(t.sum()), p_id_given_tagged=d.loc[t, "identified"].mean(),
                         p_id_given_untagged=d.loc[~t, "identified"].mean(), p_id=d["identified"].mean()))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "p_id_tagged.tsv"), sep="\t", index=False, float_format="%.4f")
    pd.DataFrame([r for name, d in sets for r in feature_aucs(d, name)]).to_csv(
        os.path.join(a.out, "auc_features.tsv"), sep="\t", index=False, float_format="%.4f")
    res, cal, imp = [], [], []
    splits = [("pandey_by_tissue", split(P, a.seed))]
    if C is not None:
        splits += [("cptac_by_patient", split(C, a.seed)), ("pandey_to_cptac", (P, C))]
    for name, (tr, te) in splits:
        r, c, i = evaluate_split(name, tr, te, a.train_rows, a.seed, a.out)
        res += r; cal += c; imp += i
        print(name, [(x["model"], round(x["pooled_auc"], 4)) for x in r], flush=True)
    pd.DataFrame(res).to_csv(os.path.join(a.out, "model_heldout.tsv"), sep="\t", index=False, float_format="%.4f")
    pd.DataFrame(cal).to_csv(os.path.join(a.out, "calibration.tsv"), sep="\t", index=False, float_format="%.4f")
    pd.DataFrame(imp).to_csv(os.path.join(a.out, "importances.tsv"), sep="\t", index=False, float_format="%.4f")


if __name__ == "__main__":
    main()
