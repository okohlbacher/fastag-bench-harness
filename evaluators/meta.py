"""Metaproteomics shortlist: runs the vendored, unmodified item7-metaproteomics/score_heldout.py in its dev mode.

The script reads <R>/{fullrun,red,fastag,twostep}/<run>/ and the constant META = "/scratch/kohlbach/meta"
(splits.tsv, db/<group>_full.fasta). The wrapper builds that tree as a view of the task outputs and executes the
unmodified source with exactly one textual substitution, META -> the view's meta folder (recorded in
substitution.txt with the script's sha256). The view's splits.tsv lists only the evaluated runs as `dev`, so the
script scores exactly the slice.

Two-step comparator (PREREG S3): when the benchmark has the arms `twostep-db` (tools/twostep_db.py on the
sage-full results: proteins with a target PSM at protein_q <= 0.05) and `sage-twostep` (the same Sage search on that
database), twostep/<run>/ holds their db.fasta, results.sage.tsv and time.txt (wall of the second search plus the
filter step). Without them its inputs are empty placeholders and every *_twostep / t_twostep column is NA.
Writes per_run.tsv (= heldout_runs.tsv), summary.tsv (per matrix: E1 with bootstrap CI, E2 per spike organism,
E3, E4; timing columns go to timing.tsv), gate.json (the prereg gate; needs M1 and M2, so not computed on an M2-only slice) and stdout.txt.
"""
import csv, hashlib, json, os, shutil, subprocess, sys

TIME_COLS = ("t_fastag", "t_red", "t_full", "t_twostep", "t_fastag_plus_red")


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    by = {}
    for t in tasks:
        by.setdefault(t["stem"], {})[t["params_name"]] = t
    view = os.path.join(out, ".view"); R = os.path.join(view, "R"); M = os.path.join(view, "meta")
    os.makedirs(os.path.join(M, "db"))
    g = ev["group"]
    os.symlink(man[f"{g}_full.fasta"]["path"], os.path.join(M, "db", f"{g}_full.fasta"))
    runs = []
    two = all({"twostep-db", "sage-twostep"} <= set(a) for a in by.values())
    for run, arms in sorted(by.items()):
        if set(arms) < {"fastag", "sage-full", "sage-reduced"}:
            raise SystemExit(f"{run}: missing arms {sorted({'fastag', 'sage-full', 'sage-reduced'} - set(arms))}")
        runs.append(run)
        rec = lambda a: json.load(open(os.path.join(arms[a]["out"], "record.json")))
        for sub, a, files in (("fullrun", "sage-full", ["results.sage.tsv"]), ("red", "sage-reduced", ["results.sage.tsv"]),
                              ("fastag", "fastag", ["reduced.fasta"])):
            d = os.path.join(R, sub, run); os.makedirs(d)
            for f in files:
                os.symlink(os.path.join(arms[a]["out"], f), os.path.join(d, f))
            r = rec(a)   # time.txt as `/usr/bin/time -f "%e %M"` wrote it: wall seconds, peak KB
            open(os.path.join(d, "time.txt"), "w").write(f"{r['wall_s']} {r['peak_rss_kb']}\n")
        d = os.path.join(R, "twostep", run); os.makedirs(d)
        if two:
            os.symlink(os.path.join(arms["sage-twostep"]["out"], "results.sage.tsv"), os.path.join(d, "results.sage.tsv"))
            os.symlink(os.path.join(arms["twostep-db"]["out"], "db.fasta"), os.path.join(d, "db.fasta"))
            r1, r2 = rec("twostep-db"), rec("sage-twostep")
            open(os.path.join(d, "time.txt"), "w").write(f"{round(r1['wall_s'] + r2['wall_s'], 2)} {r2['peak_rss_kb']}\n")
        else:   # comparator not run: empty placeholders
            open(os.path.join(d, "results.sage.tsv"), "w").write("peptide\tproteins\tlabel\tpeptide_q\n")
            open(os.path.join(d, "db.fasta"), "w").close()
    src_p = man["splits.tsv"]["path"]
    with open(src_p) as f, open(os.path.join(M, "splits.tsv"), "w") as o:
        rd = csv.DictReader(f, delimiter="\t"); w = csv.DictWriter(o, rd.fieldnames, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rd:
            if r["file"][:-4] in runs:
                if r["split"] != "dev":
                    raise SystemExit(f"{r['file']} is a {r['split']} run; only dev runs may be scored here")
                w.writerow(r)
    script = os.path.join(here, "evaluators", "vendor", "item7-metaproteomics", "score_heldout.py")
    code = open(script).read(); old = 'META = "/scratch/kohlbach/meta"'
    assert code.count(old) == 1
    open(os.path.join(out, "substitution.txt"), "w").write(
        f"score_heldout.py sha256 {hashlib.sha256(code.encode()).hexdigest()}\nexecuted with {old!r} -> META = <view>/meta\n"
        f"interpreter: {ev.get("python", sys.executable)}\nargv: <view>/R dev\ntwo-step comparator: {'arms twostep-db + sage-twostep' if two else 'not run (placeholders; *_twostep set to NA)'}\n")
    patched = os.path.join(view, "score_heldout_view.py"); open(patched, "w").write(code.replace(old, f"META = {M!r}"))
    with open(os.path.join(out, "stdout.txt"), "w") as so:
        py = ev.get("python", sys.executable)   # the script needs pandas (not in the system python3)
        rc = subprocess.run([py, "-I", patched, R, "dev"], stdout=so, stderr=subprocess.STDOUT).returncode
    # the script's gate indexes M1 and M2; on a one-matrix slice it stops there (KeyError) after writing the tables
    if not os.path.exists(os.path.join(R, "results", "heldout_summary.json")):
        raise SystemExit(f"score_heldout.py failed (exit {rc}):\n" + "".join(open(os.path.join(out, "stdout.txt")).readlines()[-12:]))
    res = os.path.join(R, "results")
    rows = list(csv.DictReader(open(os.path.join(res, "heldout_runs.tsv")), delimiter="\t"))
    keep = [c for c in rows[0] if c not in TIME_COLS]
    for r in rows if not two else []:
        for c in ("hit_twostep", "E3_twostep"):
            r[c] = "NA"
    with open(os.path.join(out, "per_run.tsv"), "w") as f:
        w = csv.DictWriter(f, keep, delimiter="\t", extrasaction="ignore", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, "timing.tsv"), "w") as f:
        w = csv.DictWriter(f, ["run"] + [c for c in rows[0] if c in TIME_COLS], delimiter="\t", extrasaction="ignore", lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    s = json.load(open(os.path.join(res, "heldout_summary.json")))
    cols = sorted({k for v in s.values() for k in v if not k.startswith("t_")})
    with open(os.path.join(out, "summary.tsv"), "w") as f:
        f.write("group\t" + "\t".join(cols) + "\n")
        for grp, v in sorted(s.items()):
            f.write(grp + "\t" + "\t".join("NA" if "twostep" in c and not two else
                                           (f"{v[c]:.4f}" if isinstance(v.get(c), float) else str(v.get(c, ""))) for c in cols) + "\n")
    v = os.path.join(res, "heldout_verdict.json")
    if os.path.exists(v):
        shutil.copyfile(v, os.path.join(out, "gate.json"))
    else:
        open(os.path.join(out, "gate.json"), "w").write(json.dumps(
            {"gate": None, "note": f"not computed: the prereg gate needs M1 and M2 (script exit {rc})"}) + "\n")
    shutil.rmtree(view)
