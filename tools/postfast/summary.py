"""Post-step speed-up summary (output/perf-exp/PLACEMENT.md "After the post-step change"): one row per run of
tools/postfast/run.sh (postfast-* and placement-* sets; columns as tools/rt165/summary.py), then the output identity of every run against the stored
placement run of the same set (tasks-place/place-a.placement-<set>-pr154.r1, old post step; same task ids).

    python3 -I tools/postfast/summary.py > logs/postfast/summary.tsv
"""
import glob, importlib.util, os, sys, time
from multiprocessing import Pool

_sp = importlib.util.spec_from_file_location("rt165_summary", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rt165", "summary.py"))
_rt = importlib.util.module_from_spec(_sp); sys.modules["rt165_summary"] = _rt; _sp.loader.exec_module(_rt)
task_row, compare = _rt.task_row, _rt.compare   # sha256 of the decompressed outputs, paired by (input, arm)

R = "/ceph/ibmi/abi/oliver/fastag-bench"; L = R + "/logs/postfast"; C = R + "/code-postfast"
REF = {"cptac": R + "/tasks-place/place-a.placement-cptac-pr154.r1", "pandey": R + "/tasks-place/place-a.placement-pandey-pr154.r1"}


def main():
    import yaml
    cfg = yaml.safe_load(open(C + "/config.yaml"))
    runs = []
    for t0 in sorted((p for p in glob.glob(L + "/*.t0") if not os.path.basename(p).startswith("warm.")), key=os.path.getmtime):
        b, k, rep = os.path.basename(t0)[:-3].rsplit(".", 2)
        if os.path.exists(t0[:-3] + ".t1"):
            runs.append((b, k, rep, t0[:-3], f"{cfg['backends'][k]['tasks']}.{b}.{rep}"))
    recs = {}
    with Pool(48) as p:
        for b, k, rep, base, tdir in runs:
            ds = sorted(d for d in glob.glob(tdir + "/*") if os.path.exists(d + "/record.json"))
            recs[(b, k, rep)] = {(r["input"], r["params_name"]): r for r in p.map(task_row, ds, chunksize=4)}
    cols = ["bench", "backend", "rep", "workers", "threads", "pin", "tasks", "failed", "start", "elapsed_s", "runs_per_h",
            "spectra_per_s", "wall_per_run_s", "cpu_per_run_s", "stage_s", "post_s", "rss_med_mb", "node_busy_mean",
            "own_cpus_est", "others_cpus_est", "load1_median"]
    print("\t".join(cols))
    m = lambda v: round(sum(v) / len(v), 2) if v else "NA"
    med = lambda v: sorted(v)[len(v) // 2] if v else "NA"
    for b, k, rep, base, tdir in runs:
        bk = cfg["backends"][k]; x = list(recs[(b, k, rep)].values()); n = len(x)
        if not n:
            continue
        t0, t1 = int(open(base + ".t0").read()), int(open(base + ".t1").read()); el = t1 - t0
        cpu = [l.split() for l in open(base + ".cpu")] if os.path.exists(base + ".cpu") else []
        rss = sorted(r["peak_rss_kb"] / 1024 for r in x)
        nb = m([float(c[1]) for c in cpu]); own = round(sum(r["user_s"] + r["sys_s"] + r.get("post_s", 0) for r in x) / el, 1)
        row = [b, k, rep, sum(bk["hosts"].values()), bk["threads"], bk.get("pin", "-"), n,
               len(glob.glob(tdir + "/.failed/*.json")), time.strftime("%H:%M", time.localtime(t0)), el,
               round(n / el * 3600), round(sum(r.get("ms2", 0) for r in x) / el), m([r["wall_s"] for r in x]),
               m([r["user_s"] + r["sys_s"] for r in x]), m([r["stage_s"] for r in x]), m([r.get("post_s", 0) for r in x]),
               round(rss[n // 2]), nb, own, round(nb - own, 1) if cpu else "NA", med([float(c[4]) for c in cpu])]
        print("\t".join(map(str, row)))
    print("\n# identity vs the stored placement run of the same set (old post step; sha256 of the decompressed files)")
    print("\t".join(["bench", "backend", "rep", "ref", "paired", "identical", "raw_identical", "differ", "what"]))
    refs = {}
    for b, k, rep, base, tdir in runs:
        s = "cptac" if "cptac" in b else "pandey"
        have = {os.path.basename(r["dir"]) for r in refs.setdefault(s, {}).values()}
        want = {os.path.basename(r["dir"]) for r in recs[(b, k, rep)].values()} - have
        if want:   # reference rows of this run's tasks not read yet (the 300-run subset, then the whole set)
            with Pool(48) as p:
                ds = [os.path.join(REF[s], i) for i in sorted(want) if os.path.exists(os.path.join(REF[s], i, "record.json"))]
                refs[s].update({(r["input"], r["params_name"]): r for r in p.map(task_row, ds, chunksize=4)})
        same, raw, diff, what, n = compare(recs[(b, k, rep)], refs[s])
        print("\t".join(map(str, [b, k, rep, os.path.basename(REF[s]), n, same, raw, diff, dict(what.most_common(8)) or "-"])))


if __name__ == "__main__":
    main()
