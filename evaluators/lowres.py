"""Low-resolution tagging (PREREG-lowres-defaults): reuses lowres-benchmark/scripts/score_lowres_defaults.py,
harness_score.py and analyzer_map.py unchanged.

View, as score_lowres_defaults.py expects it:
  ROOT/<ds>/<arm>/<run>/{tags.tsv, run.log, time.txt}   arms default-old, manual-best, new, a-da002 (task outputs)
  RUNS.tsv: project ds run input truth analyzer [role]   truth = the Sage arm's results.sage.tsv of the run,
            analyzer = analyzer_map.py on the run's mzML (the Sage arm's input, read in place from the mirror).
The scripts need pandas/numpy: benchmark key evaluate.python names the interpreter (it runs with -I).
Writes summary.json and summary.txt (the script's output), rates.tsv (per run and arm: identified spectra and
correct rank-1 tags by analyzer; backend-invariant), RUNS.tsv (paths of this evaluation).
spectra.tsv.gz of the script is dropped: gzip stores a time stamp, so it differs between evaluations.
"""
import collections, csv, gzip, json, os, shutil, subprocess, sys

ARMS = ["default-old", "manual-best", "new", "a-da002"]


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml")); b = bench.backend_cfg(cfg, None)
    py = ev.get("python", sys.executable); ds = bm["dataset"]
    vend = os.path.join(here, "evaluators", "vendor", "lowres-benchmark")
    view = os.path.join(out, ".view"); root = os.path.join(view, "root")
    by = collections.defaultdict(dict)
    for t in tasks:
        by[t["stem"]][t["params_name"]] = t
    runs = []
    for run in sorted(by):
        arms = by[run]
        if "sage" not in arms or any(a not in arms for a in ARMS):
            continue   # incomplete run (evaluate --partial): left out
        for a in ARMS:
            d = os.path.join(root, ds, a, run); os.makedirs(d)
            o = arms[a]["out"]; rec = json.load(open(os.path.join(o, "record.json")))
            os.symlink(os.path.join(o, "tags.tsv"), os.path.join(d, "tags.tsv"))
            os.symlink(os.path.join(o, "fastag.log"), os.path.join(d, "run.log"))
            open(os.path.join(d, "time.txt"), "w").write(
                f"\tUser time (seconds): {rec['user_s']}\n\tSystem time (seconds): {rec['sys_s']}\n"
                f"\tMaximum resident set size (kbytes): {rec['peak_rss_kb']}\n\tExit status: {rec['exit_code']}\n")
        s = arms["sage"]
        mz = s["path"] if os.path.isabs(s["path"]) else os.path.join(b["data"], ds, s["path"])
        an = os.path.join(view, run + ".analyzer.tsv")
        subprocess.run([sys.executable, "-I", os.path.join(vend, "analyzer_map.py"), mz, an], check=True)
        runs.append([ev.get("project", ds), ds, run, mz, os.path.join(s["out"], "results.sage.tsv"), an, ""])
    if not runs:
        raise SystemExit("no run has all four FASTag arms and the Sage arm")
    rt = os.path.join(out, "RUNS.tsv")
    with open(rt, "w") as f:
        f.write("project\tds\trun\tinput\ttruth\tanalyzer\trole\n")
        f.writelines("\t".join(r) + "\n" for r in runs)
    sc = os.path.join(view, "scored")
    with open(os.path.join(out, "summary.txt"), "w") as so:
        subprocess.run([py, "-I", os.path.join(vend, "score_lowres_defaults.py"), rt, root, sc], check=True, stdout=so)
    shutil.copyfile(os.path.join(sc, "summary.json"), os.path.join(out, "summary.json"))
    agg = collections.defaultdict(lambda: [0] * (1 + len(ARMS)))
    with gzip.open(os.path.join(sc, "spectra.tsv.gz"), "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            k = (r["run"], r["analyzer"]); agg[k][0] += 1
            for i, a in enumerate(ARMS):
                agg[k][i + 1] += r[a] == "True"
    with open(os.path.join(out, "rates.tsv"), "w") as f:
        f.write("run\tanalyzer\tidentified\t" + "\t".join(f"{a}_correct\t{a}_rate" for a in ARMS) + "\n")
        for (run, an), v in sorted(agg.items()):
            f.write(f"{run}\t{an}\t{v[0]}\t" + "\t".join(f"{v[i + 1]}\t{v[i + 1] / v[0]:.4f}" for i in range(len(ARMS))) + "\n")
    shutil.rmtree(view)
