"""Placement experiment summary (output/perf-exp/PLACEMENT.md): one row per benchmark x backend x repetition run by
tools/placement/run.sh, plus an output identity check against a reference placement.

    python3 -I tools/placement/summary.py [--ref place-a] [--ref-rep r1] > placement.tsv

Throughput is over the whole set: elapsed = workers started .. last worker gone (t0, t1 of run.sh), so it includes
staging, post steps and the tail. CPU per run = FASTag user + sys (record.json). RSS = peak of the FASTag process.
node_used_max_gb = the largest `free` used memory while it ran (all users). Identity: sha256 of the decompressed
tags.top.tsv.gz and tags.census.tsv.gz, and of tags.census_summary.tsv and qc.tsv, per task against the reference
backend's tasks of the same benchmark; qc.tsv lines that differ are named (threads, times).
"""
import argparse, glob, gzip, hashlib, json, os, re
from multiprocessing import Pool

R = "/ceph/ibmi/abi/oliver/fastag-bench"; L = R + "/logs/placement"
FILES = ("tags.top.tsv.gz", "tags.census.tsv.gz", "tags.census_summary.tsv", "qc.tsv")


def h(p):
    if not os.path.exists(p):
        return None
    o = gzip.open if p.endswith(".gz") else open
    with o(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def task_row(d):
    r = json.load(open(os.path.join(d, "record.json")))
    for line in open(os.path.join(d, "qc.tsv")):
        c = line.split("\t")
        if c[0] == "qc" and c[1] == "count_ms2":
            r["ms2"] = int(c[2])
    r["hash"] = {f: h(os.path.join(d, f)) for f in FILES}
    return r


def qc_diff(a, b):
    la, lb = open(a).read().splitlines(), open(b).read().splitlines()
    return sorted({(x.split("\t")[1] if "\t" in x else x) for x, y in zip(la, lb) if x != y} | ({"#lines"} if len(la) != len(lb) else set()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ref", default="place-a"); ap.add_argument("--ref-rep", default="r1")
    a = ap.parse_args()
    import yaml
    cfg = yaml.safe_load(open(R + "/code/config.yaml"))
    runs = []
    for t0 in sorted(glob.glob(L + "/*.t0")):
        parts = os.path.basename(t0)[:-3].rsplit(".", 2)
        if len(parts) != 3:   # warm.t0
            continue
        b, k, rep = parts
        if not os.path.exists(t0[:-3] + ".t1"):
            continue
        tdir = f"{cfg['backends'][k]['tasks']}.{b}.{rep}"
        runs.append((b, k, rep, t0[:-3], tdir))
    with Pool(48) as p:
        recs = {}
        for b, k, rep, base, tdir in runs:
            ds = sorted(d for d in glob.glob(tdir + "/*") if os.path.exists(d + "/record.json"))
            recs[(b, k, rep)] = dict(zip([os.path.basename(d) for d in ds], p.map(task_row, ds, chunksize=4)))
    cols = ["bench", "backend", "rep", "workers", "threads", "pin", "env", "tasks", "failed", "elapsed_s", "runs_per_h",
            "spectra_per_s", "cpu_per_run_s", "wall_per_run_s", "stage_s", "post_s", "node_cpu_util", "rss_med_mb",
            "rss_max_mb", "node_used_max_gb", "node_avail_min_gb", "load1_max", "identical", "differ", "qc_lines_differ",
            "version"]
    print("\t".join(cols))
    for b, k, rep, base, tdir in runs:
        bk = cfg["backends"][k]; rs = recs[(b, k, rep)]; x = list(rs.values()); n = len(x)
        if not n:
            continue
        el = int(open(base + ".t1").read()) - int(open(base + ".t0").read())
        mem = [l.split() for l in open(base + ".mem")] if os.path.exists(base + ".mem") else []
        failed = len(glob.glob(tdir + "/.failed/*.json"))
        ref = recs.get((b, a.ref, a.ref_rep), {})
        same = diff = 0; qcd = set()
        rtdir = f"{cfg['backends'][a.ref]['tasks']}.{b}.{a.ref_rep}"
        for tid, r in rs.items():
            if tid not in ref:
                continue
            hr = ref[tid]["hash"]
            if all(r["hash"][f] == hr[f] for f in FILES):
                same += 1
            elif all(r["hash"][f] == hr[f] for f in FILES if f != "qc.tsv"):
                same += 1; qcd.update(qc_diff(os.path.join(tdir, tid, "qc.tsv"), os.path.join(rtdir, tid, "qc.tsv")))
            else:
                diff += 1
        cpu = [r["user_s"] + r["sys_s"] for r in x]; rss = sorted(r["peak_rss_kb"] / 1024 for r in x)
        row = [b, k, rep, sum(bk["hosts"].values()), bk["threads"], bk.get("pin", "-"),
               ",".join(f"{e}={v}" for e, v in bk.get("env", {}).items()) or "-", n, failed, el, round(n / el * 3600),
               round(sum(r.get("ms2", 0) for r in x) / el), round(sum(cpu) / n, 2), round(sum(r["wall_s"] for r in x) / n, 2),
               round(sum(r["stage_s"] for r in x) / n, 2), round(sum(r.get("post_s", 0) for r in x) / n, 2),
               round(sum(cpu) / el / os.cpu_count(), 3), round(rss[n // 2]), round(rss[-1]),
               round(max(int(m[1]) for m in mem) / 1024) if mem else "NA", round(min(int(m[2]) for m in mem) / 1024) if mem else "NA",
               max(float(m[4]) for m in mem) if mem else "NA", same if ref else "NA", diff if ref else "NA",
               ";".join(sorted(qcd)) or "-", sorted({r["fastag_version"].splitlines()[0] for r in x})[0]]
        print("\t".join(map(str, row)))


if __name__ == "__main__":
    main()
