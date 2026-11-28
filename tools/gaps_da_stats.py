"""Pooled metrics and paired comparisons for the gaps_da evaluator (gaps-da, 2026-11-28).

    python -I gaps_da_stats.py PER_RUN_JSONL OUTDIR [--baseline base] [--boot 2000] [--seed 20261128]

Reads per_run.jsonl (one row per run x arm) and writes
  summary.tsv   per arm: runs, MS2, identified, tagged, P(id|tagged), yield among identified, top-1/5/25 agreement
                and chance, AUC of -log10 best E, CPU per run (mean, median), CPU ratio to the baseline
                (sum over the runs both arms have)
  p_id_matched  P(identified) among the k spectra with the best best-tag E, k = the baseline's count at E <= tag_e
                (the primary P(id|tagged) of PREREG-gaps-da; the fixed-cut p_id_tagged moves with the E scale)
  delta.tsv     per arm vs the baseline, over the runs both have: point difference and 95 % percentile bootstrap
                interval, resampling patients with replacement (--boot resamples, fixed seed)
  per_run.tsv   the per-run values
Metrics are pooled over spectra (ratios of summed counts), the AUC over the pooled histograms.
"""
import argparse, json, os
import numpy as np

NS = ("1", "5", "25")


def load(path):
    rows = [json.loads(l) for l in open(path)]
    nb = 1 + max(max((int(k) for r in rows for k in r["hp"]), default=0),
                 max((int(k) for r in rows for k in r["hn"]), default=0))
    return rows, nb


def vec(r, nb):
    """Count vector of one run: n_ms2, n_id, n_tagged, n_tagged_id, n_id_tagged, top N (den, agree, chance) x 3,
    cpu; plus the two histograms."""
    v = [r["n_ms2"], r["n_id"], r["n_tagged"], r["n_tagged_id"], r["n_id_tagged"]]
    for N in NS:
        v += r["top"][N]
    v.append(r["cpu_s"])
    hp = np.zeros(nb); hn = np.zeros(nb)
    for k, c in r["hp"].items():
        hp[int(k)] = c
    for k, c in r["hn"].items():
        hn[int(k)] = c
    return np.array(v, dtype=float), hp, hn


def auc(hp, hn):
    P, N = hp.sum(), hn.sum()
    if P == 0 or N == 0:
        return float("nan")
    below = np.cumsum(hn) - hn          # negatives in lower bins
    return float((hp * (below + 0.5 * hn)).sum() / (P * N))


def matched(hp, hn, k):
    """P(identified) among the k spectra with the best (highest -log10) best-tag E: whole bins from the top,
    then the bin holding the k-th spectrum pro rata. Bin 0 (untagged) is the lowest."""
    if not k or k <= 0:
        return float("nan")
    p = hp[::-1]; n = hn[::-1]; cp = np.cumsum(p); tot = cp + np.cumsum(n)
    i = int(np.searchsorted(tot, k))
    if i >= len(tot):
        return float(cp[-1] / tot[-1]) if tot[-1] else float("nan")
    prev_p = cp[i - 1] if i else 0.0; prev_t = tot[i - 1] if i else 0.0
    frac = (k - prev_t) / (p[i] + n[i]) if (p[i] + n[i]) else 0.0
    return float((prev_p + frac * p[i]) / k)


def metrics(v, hp, hn, k=None):
    n_ms2, n_id, n_t, n_tid, n_idt = v[:5]
    m = {"p_id_tagged": n_tid / n_t if n_t else float("nan"), "yield_id": n_idt / n_id if n_id else float("nan"),
         "tagged_share": n_t / n_ms2 if n_ms2 else float("nan")}
    for i, N in enumerate(NS):
        d, g, c = v[5 + 3 * i: 8 + 3 * i]
        m[f"top{N}"] = g / d if d else float("nan"); m[f"chance{N}"] = c / d if d else float("nan")
    m["auc_e"] = auc(hp, hn)
    m["p_id_matched"] = matched(hp, hn, k if k is not None else n_t)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("per_run"); ap.add_argument("out")
    ap.add_argument("--baseline", default="base"); ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261128)
    a = ap.parse_args()
    rows, nb = load(a.per_run)
    by = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["run"]] = r
    arms = sorted(by)
    keys = ["p_id_tagged", "yield_id", "tagged_share", "top1", "chance1", "top5", "chance5", "top25", "chance25", "auc_e",
            "p_id_matched"]
    with open(os.path.join(a.out, "per_run.tsv"), "w") as f:
        f.write("arm\trun\tpatient\tms2\tidentified\ttagged\tcpu_s\twall_s\tthreads\thost\t" + "\t".join(keys) + "\n")
        for arm in arms:
            for run, r in sorted(by[arm].items()):
                v, hp, hn = vec(r, nb); m = metrics(v, hp, hn)
                f.write(f"{arm}\t{run}\t{r['patient']}\t{r['n_ms2']}\t{r['n_id']}\t{r['n_tagged']}\t{r['cpu_s']}\t"
                        f"{r['wall_s']}\t{r['threads']}\t{r['host']}\t" + "\t".join(f"{m[k]:.5f}" for k in keys) + "\n")
    base = by.get(a.baseline, {})
    k_base = sum(r["n_tagged"] for r in base.values()) or None   # p_id_matched: at the baseline's tagged count
    with open(os.path.join(a.out, "summary.tsv"), "w") as f:
        f.write("arm\truns\tms2\tidentified\ttagged\t" + "\t".join(keys) +
                "\tcpu_mean_s\tcpu_median_s\tcpu_ratio_to_baseline\n")
        for arm in arms:
            rs = by[arm]; tot = None; hp = np.zeros(nb); hn = np.zeros(nb); cpus = []
            for r in rs.values():
                v, p_, n_ = vec(r, nb); tot = v if tot is None else tot + v; hp += p_; hn += n_; cpus.append(r["cpu_s"])
            m = metrics(tot, hp, hn, k_base)
            common = [run for run in rs if run in base]
            ratio = (sum(rs[x]["cpu_s"] for x in common) / sum(base[x]["cpu_s"] for x in common)) if common else float("nan")
            f.write(f"{arm}\t{len(rs)}\t{int(tot[0])}\t{int(tot[1])}\t{int(tot[2])}\t" +
                    "\t".join(f"{m[k]:.5f}" for k in keys) +
                    f"\t{np.mean(cpus):.2f}\t{np.median(cpus):.2f}\t{ratio:.4f}\n")
    # paired bootstrap over patients
    rng = np.random.default_rng(a.seed)
    dkeys = ["p_id_matched", "p_id_tagged", "yield_id", "top1", "top5", "top25", "auc_e", "cpu_ratio"]
    with open(os.path.join(a.out, "delta.tsv"), "w") as f:
        f.write("arm\tmetric\tbaseline\tarm_value\tdelta\tci_lo\tci_hi\truns\tpatients\n")
        for arm in arms:
            if arm == a.baseline:
                continue
            common = sorted(run for run in by[arm] if run in base)
            if not common:
                continue
            pats = sorted({by[arm][x]["patient"] for x in common})
            pi = {p: i for i, p in enumerate(pats)}
            nv = len(vec(by[arm][common[0]], nb)[0])
            VA = np.zeros((len(pats), nv)); VB = np.zeros((len(pats), nv))
            HA = np.zeros((len(pats), 2, nb)); HB = np.zeros((len(pats), 2, nb))
            for x in common:
                i = pi[by[arm][x]["patient"]]
                v, p_, n_ = vec(by[arm][x], nb); VA[i] += v; HA[i, 0] += p_; HA[i, 1] += n_
                v, p_, n_ = vec(base[x], nb); VB[i] += v; HB[i, 0] += p_; HB[i, 1] += n_

            def stat(w):
                va = (VA * w[:, None]).sum(0); vb = (VB * w[:, None]).sum(0)
                ha = (HA * w[:, None, None]).sum(0); hb = (HB * w[:, None, None]).sum(0)
                ma = metrics(va, ha[0], ha[1], vb[2]); mb = metrics(vb, hb[0], hb[1], vb[2])
                ma["cpu_ratio"] = va[-1] / vb[-1]; mb["cpu_ratio"] = 1.0
                return ma, mb

            ma, mb = stat(np.ones(len(pats)))
            boots = {k: [] for k in dkeys}
            for _ in range(a.boot):
                w = np.bincount(rng.integers(0, len(pats), len(pats)), minlength=len(pats)).astype(float)
                xa, xb = stat(w)
                for k in dkeys:
                    boots[k].append(xa[k] - xb[k] if k != "cpu_ratio" else xa[k])
            for k in dkeys:
                lo, hi = np.percentile(boots[k], [2.5, 97.5]) if a.boot else (float("nan"), float("nan"))
                d = ma[k] - mb[k] if k != "cpu_ratio" else ma[k]
                f.write(f"{arm}\t{k}\t{mb[k]:.5f}\t{ma[k]:.5f}\t{d:+.5f}\t{lo:+.5f}\t{hi:+.5f}\t{len(common)}\t{len(pats)}\n")


if __name__ == "__main__":
    main()
