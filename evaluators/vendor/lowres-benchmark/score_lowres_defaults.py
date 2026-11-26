"""PREREG-lowres-defaults scorer (H1-H4, S1, S2). Run once on the held-out runs; dry-run on development runs.

    score_lowres_defaults.py RUNS.tsv ROOT OUT_DIR

RUNS.tsv columns: project ds run input truth analyzer [role]
  truth     Sage results.sage.tsv of the run (per-run search, sage_def.py); target, rank 1, spectrum_q <= 0.01
  analyzer  analyzer_map.py output of the run (scan -> ITMS/FTMS/TOF/unknown)
  role      optional: "guard" for the Orbitrap guard runs (H3 only), else empty
Arm outputs: ROOT/<ds>/<arm>/<run>/{tags.tsv,run.log,time.txt}, arms default-old, manual-best, new, a-da002.

Correct rank-1 tag: substring of the PSM peptide or its reverse (I=L) with one flank mass within 0.5 Da (ITMS
spectra; unknown analyzer counts as ITMS) or 0.05 Da (FTMS, TOF); length and caps as the arms ran.
Paired differences on the same identified spectra; 95 % CI by a two-level cluster bootstrap (projects, then runs
within projects), 2,000 resamples, seed 1.
H1  ITMS spectra, all non-guard runs: new - manual-best; pass if lower CI > -0.02
H2  mixed runs (both ITMS and FTMS spectra identified): new - best single global setting, the better of
    default-old and manual-best per run on the run's identified spectra; pass if lower CI > 0
H3  guard runs: tags.tsv of new identical to default-old, byte for byte; pass if all
H4  ITMS spectra: manual-best (0.5 Da, complement auto) - a-da002 (0.5 Da, complement 0.02 Da); pass if lower CI > 0
S1  ITMS spectra: new - default-old (reported)
S2  CPU seconds per MS2 (user + system), new vs default-old (reported)
"""
import filecmp, json, os, re, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_score as S  # noqa: E402

ARMS = ["default-old", "manual-best", "new", "a-da002"]
SCAN = re.compile(r"scan=(\d+)")
TOL = {"ITMS": 0.5, "unknown": 0.5, "FTMS": 0.05, "TOF": 0.05}


def scan_of(s):
    m = SCAN.search(str(s))
    return int(m.group(1)) if m else -1


def truth(path):
    t = pd.read_csv(path, sep="\t", usecols=["scannr", "peptide", "label", "rank", "spectrum_q"])
    t = t[(t.label == 1) & (t["rank"] == 1) & (t.spectrum_q <= 0.01)].copy()
    t["scan"] = t.scannr.map(scan_of)
    return t.drop_duplicates("scan")[["scan", "peptide"]]


def rank1(tags_path):
    df = pd.read_csv(tags_path, sep="\t", dtype={"spectrum": str, "tag": str}, keep_default_na=False,
                     usecols=lambda c: c in {"spectrum", "tag", "nterm_mass", "cterm_mass"})
    df = df.drop_duplicates("spectrum", keep="first")   # rows are in rank order per spectrum
    df["scan"] = df.spectrum.map(scan_of)
    return df.set_index("scan")[["tag", "nterm_mass", "cterm_mass"]]


def correct(r1, gt, an):
    out = {}
    cache = {}
    for scan, pep in zip(gt.scan, gt.peptide):
        ok = False
        if scan in r1.index:
            t, n, c = r1.loc[scan]
            if S.tag_matches(t, pep):
                if pep not in cache:
                    cache[pep] = S.peptide_masses(pep)
                ok = S.tag_correct_flank(t, float(n), float(c), *cache[pep], tol=TOL.get(an.get(scan, "unknown"), 0.5))
        out[scan] = ok
    return out


def cpu_per_ms2(d):
    try:
        t = open(os.path.join(d, "time.txt")).read()
        u = float(re.search(r"User time \(seconds\): ([\d.]+)", t).group(1))
        s = float(re.search(r"System time \(seconds\): ([\d.]+)", t).group(1))
        n = int(re.search(r"^(\d+) MS2 spectra", open(os.path.join(d, "run.log")).read(), re.M).group(1))
        return (u + s) / n if n else float("nan")
    except (OSError, AttributeError, ValueError):
        return float("nan")


def boot(df, col_a, col_b, reps=2000, seed=1):
    """Paired difference of means (a - b) over spectra; two-level cluster bootstrap (project, run)."""
    rng = np.random.default_rng(seed)
    per = df.groupby(["project", "run"]).agg(a=(col_a, "sum"), b=(col_b, "sum"), n=(col_a, "size")).reset_index()
    est = (per.a.sum() - per.b.sum()) / per.n.sum()
    projects = [g for _, g in per.groupby("project")]
    vals = []
    for _ in range(reps):
        pick = [projects[i] for i in rng.integers(0, len(projects), len(projects))]
        a = b = n = 0
        for g in pick:
            gg = g.iloc[rng.integers(0, len(g), len(g))]
            a += gg.a.sum(); b += gg.b.sum(); n += gg.n.sum()
        vals.append((a - b) / n if n else 0.0)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {"diff": est, "lo": lo, "hi": hi, "n_spectra": int(per.n.sum()), "n_runs": len(per), "n_projects": len(projects)}


def main(runs_tsv, root, out):
    runs = pd.read_csv(runs_tsv, sep="\t", dtype=str, keep_default_na=False)
    if "role" not in runs:
        runs["role"] = ""
    os.makedirs(out, exist_ok=True)
    rows, h3, cpu = [], [], []
    for r in runs.itertuples():
        dirs = {a: os.path.join(root, r.ds, a, r.run) for a in ARMS}
        if r.role == "guard":
            ta, tb = os.path.join(dirs["new"], "tags.tsv"), os.path.join(dirs["default-old"], "tags.tsv")
            h3.append({"run": r.run, "identical": os.path.exists(ta) and os.path.exists(tb) and filecmp.cmp(ta, tb, shallow=False)})
            continue
        gt = truth(r.truth)
        an = dict(pd.read_csv(r.analyzer, sep="\t").itertuples(index=False, name=None))
        per = {a: correct(rank1(os.path.join(dirs[a], "tags.tsv")), gt, an) for a in ARMS}
        for scan in gt.scan:
            rows.append({"project": r.project, "ds": r.ds, "run": r.run, "scan": scan, "analyzer": an.get(scan, "unknown"),
                         **{a: bool(per[a][scan]) for a in ARMS}})
        cpu.append({"run": r.run, "cpu_new": cpu_per_ms2(dirs["new"]), "cpu_old": cpu_per_ms2(dirs["default-old"])})
    sp = pd.DataFrame(rows)
    sp.to_csv(os.path.join(out, "spectra.tsv.gz"), sep="\t", index=False)
    it = sp[sp.analyzer.isin(["ITMS", "unknown"])]
    runs_an = sp.groupby("run").analyzer.agg(lambda s: set(s))
    mixed_runs = [k for k, v in runs_an.items() if "ITMS" in v and ("FTMS" in v or "TOF" in v)]
    mx = sp[sp.run.isin(mixed_runs)].copy()
    res = {}
    res["H1"] = boot(it, "new", "manual-best") if len(it) else None
    if len(mx):
        best = {}
        for run, g in mx.groupby("run"):
            best[run] = "default-old" if g["default-old"].mean() >= g["manual-best"].mean() else "manual-best"
        mx["best_single"] = [row[best[row["run"]]] for _, row in mx.iterrows()]
        res["H2"] = {**boot(mx, "new", "best_single"), "best_single_per_run": best}
    else:
        res["H2"] = None
    res["H3"] = {"identical": sum(x["identical"] for x in h3), "runs": len(h3), "detail": h3}
    res["H4"] = boot(it, "manual-best", "a-da002") if len(it) else None
    res["S1"] = boot(it, "new", "default-old") if len(it) else None
    c = pd.DataFrame(cpu)
    res["S2"] = {"cpu_per_ms2_new_median": float(c.cpu_new.median()) if len(c) else None,
                 "cpu_per_ms2_old_median": float(c.cpu_old.median()) if len(c) else None}
    res["rates"] = {a: {"ITMS": float(it[a].mean()) if len(it) else None, "mixed_all": float(mx[a].mean()) if len(mx) else None}
                    for a in ARMS}
    res["gate"] = {
        "H1": bool(res["H1"] and res["H1"]["lo"] > -0.02),
        "H2": bool(res["H2"] and res["H2"]["lo"] > 0),
        "H3": bool(res["H3"]["runs"] and res["H3"]["identical"] == res["H3"]["runs"]),
        "H4": bool(res["H4"] and res["H4"]["lo"] > 0)}
    g = res["gate"]
    res["verdict"] = "A and B" if g["H1"] and g["H2"] and g["H3"] else ("A alone" if g["H4"] else "neither")
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), indent=1, default=float)
    print(json.dumps({k: res[k] for k in ("H1", "H2", "H4", "S1", "S2", "rates", "gate", "verdict")}, indent=1, default=float))
    print("H3:", res["H3"]["identical"], "of", res["H3"]["runs"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
