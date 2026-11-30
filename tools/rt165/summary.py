"""Runtime rerun summary (output/tabb-pepxml/RUNTIME-1.16.5.md; rt166-* runs of 1.16.6: UPDATE-1.16.6.md): one row per run of tools/rt165/run.sh, then the
output identity of every run against the 1.16.4 r1 run of its set and of that run against the paper's task folders.

    python3 -I tools/rt165/summary.py > logs/rt165/summary.tsv

Throughput is over the whole set (t0 = workers started .. t1 = last worker gone): staging, post steps and the tail
included. Per RAW: FASTag wall and CPU (user + sys) from record.json, mean over all tasks and over the census arm.
Node load from cpusample.py: node busy CPUs (mean, from /proc/stat); own CPUs estimated as the tasks' FASTag CPU +
post step / elapsed; other users' CPUs = node busy - own (includes kernel I/O threads of our staging), and the median
of the sampler's per-owner column. Identity: sha256 of the decompressed
tags.top.tsv.gz and tags.census.tsv.gz, and of tags.census_summary.tsv and qc.tsv without their `run<TAB>version`
line; tasks are paired by (input, arm). Any other differing line is counted and named.
"""
import glob, gzip, hashlib, json, os
from collections import Counter
from multiprocessing import Pool

R = "/ceph/ibmi/abi/oliver/fastag-bench"; L = R + "/logs/rt165"
FILES = ("tags.top.tsv.gz", "tags.census.tsv.gz", "tags.census_summary.tsv", "qc.tsv")


def content(p):
    if not os.path.exists(p):
        return None
    o = gzip.open if p.endswith(".gz") else open
    with o(p, "rb") as f:
        b = f.read()
    raw = hashlib.sha256(b).hexdigest()
    if p.endswith(".tsv"):
        b = b"".join(l for l in b.splitlines(True) if not l.startswith(b"run\tversion\t"))
    return raw, hashlib.sha256(b).hexdigest()


def task_row(d):
    r = json.load(open(os.path.join(d, "record.json")))
    for line in open(os.path.join(d, "qc.tsv")):
        c = line.split("\t")
        if c[0] == "qc" and c[1] == "count_ms2":
            r["ms2"] = int(c[2])
    r["hash"] = {f: content(os.path.join(d, f)) for f in FILES}; r["dir"] = d
    return r


def linediff(a, b):
    la, lb = open(a).read().splitlines(), open(b).read().splitlines()
    return {"\t".join(x.split("\t")[:2]) for x, y in zip(la, lb) if x != y and not x.startswith("run\tversion\t")} | \
        ({"#lines"} if len(la) != len(lb) else set())


def compare(rs, ref):
    """-> (identical except version lines, raw identical, differ, Counter of differing files/lines, paired)"""
    same = raw = diff = n = 0; what = Counter()
    for k, r in rs.items():
        if k not in ref:
            continue
        n += 1; q = ref[k]; bad = []
        for f in FILES:
            a, b = r["hash"][f], q["hash"][f]
            if (a is None) != (b is None):
                bad.append(f + ":presence")
            elif a and a[1] != b[1]:
                if f.endswith(".tsv"):
                    bad += [f + ":" + x for x in linediff(os.path.join(r["dir"], f), os.path.join(q["dir"], f))] or [f]
                else:
                    bad.append(f)
        if bad:
            diff += 1; what.update(bad)
        else:
            same += 1; raw += all(r["hash"][f] == q["hash"][f] for f in FILES)
    return same, raw, diff, what, n


def main():
    import yaml
    cfg = yaml.safe_load(open(R + "/code/config.yaml"))
    runs = []
    for t0 in sorted(glob.glob(L + "/rt16[56]-*.t0"), key=os.path.getmtime):
        b, k, rep = os.path.basename(t0)[:-3].rsplit(".", 2)
        if os.path.exists(t0[:-3] + ".t1"):
            runs.append((b, k, rep, t0[:-3], f"{cfg['backends'][k]['tasks']}.{b}.{rep}"))
    recs = {}
    with Pool(48) as p:
        for b, k, rep, base, tdir in runs:
            ds = sorted(d for d in glob.glob(tdir + "/*") if os.path.exists(d + "/record.json"))
            recs[(b, k, rep)] = {(r["input"], r["params_name"]): r for r in p.map(task_row, ds, chunksize=4)}
    cols = ["bench", "backend", "rep", "workers", "threads", "pin", "tasks", "failed", "start", "elapsed_s", "runs_per_h",
            "spectra_per_s", "wall_per_run_s", "cpu_per_run_s", "census_wall_s", "census_cpu_s", "stage_s", "post_s",
            "rss_med_mb", "rss_max_mb", "node_busy_mean", "own_cpus_est", "others_cpus_est", "others_cpus_median", "load1_median",
            "node_avail_min_gb", "version"]
    print("\t".join(cols))
    for b, k, rep, base, tdir in runs:
        bk = cfg["backends"][k]; x = list(recs[(b, k, rep)].values()); n = len(x)
        if not n:
            continue
        t0, t1 = int(open(base + ".t0").read()), int(open(base + ".t1").read()); el = t1 - t0
        cpu = [l.split() for l in open(base + ".cpu")] if os.path.exists(base + ".cpu") else []
        cs = [r for r in x if r["params_name"] == "census"]
        rss = sorted(r["peak_rss_kb"] / 1024 for r in x)
        m = lambda v: round(sum(v) / len(v), 2) if v else "NA"
        med = lambda v: sorted(v)[len(v) // 2] if v else "NA"
        nb = m([float(c[1]) for c in cpu]); own = round(sum(r["user_s"] + r["sys_s"] + r.get("post_s", 0) for r in x) / el, 1)
        row = [b, k, rep, sum(bk["hosts"].values()), bk["threads"], bk.get("pin", "-"), n,
               len(glob.glob(tdir + "/.failed/*.json")), __import__("time").strftime("%H:%M", __import__("time").localtime(t0)),
               el, round(n / el * 3600), round(sum(r.get("ms2", 0) for r in x) / el),
               m([r["wall_s"] for r in x]), m([r["user_s"] + r["sys_s"] for r in x]),
               m([r["wall_s"] for r in cs]), m([r["user_s"] + r["sys_s"] for r in cs]),
               m([r["stage_s"] for r in x]), m([r.get("post_s", 0) for r in x]), round(rss[n // 2]), round(rss[-1]),
               nb, own, round(nb - own, 1) if cpu else "NA", med([float(c[3]) for c in cpu]), med([float(c[4]) for c in cpu]),
               min((int(c[6]) for c in cpu), default="NA"),
               sorted({r["fastag_version"].splitlines()[0] for r in x})[0]]
        print("\t".join(map(str, row)))
    print("\n# identity vs the 1.16.4 r1 run of the same set (paired by input and arm)")
    print("\t".join(["bench", "backend", "rep", "ref", "paired", "identical_except_version", "raw_identical", "differ", "what"]))
    for b, k, rep, base, tdir in runs:
        s = b.split("-")[1]
        ref = next(((rb, rk, rr) for rb, rk, rr, _, _ in runs if rb == f"rt165-{s}-164" and rr == "r1"), None)
        if ref is None or ref == (b, k, rep):
            continue
        same, raw, diff, what, n = compare(recs[(b, k, rep)], recs[ref])
        print("\t".join(map(str, [b, k, rep, ".".join(ref), n, same, raw, diff, dict(what.most_common(8)) or "-"])))
    print("\n# settings: each later run vs the first run of the same benchmark")
    for b, k, rep, base, tdir in runs:
        first = next((rb, rk, rr) for rb, rk, rr, _, _ in runs if rb == b)
        if first != (b, k, rep):
            same, raw, diff, what, n = compare(recs[(b, k, rep)], recs[first])
            print("\t".join(map(str, [b, k, rep, ".".join(first), n, same, raw, diff, dict(what.most_common(8)) or "-"])))
    print("\n# 1.16.4 r1 vs the paper's task folders (tasks/, same task ids)")
    for b, k, rep, base, tdir in runs:
        if b.endswith("-164") and rep == "r1":
            with Pool(48) as p:
                ds = [os.path.join(R, "tasks", os.path.basename(r["dir"])) for r in recs[(b, k, rep)].values()]
                old = {(r["input"], r["params_name"]): r for r in p.map(task_row, [d for d in ds if os.path.exists(d + "/record.json")], chunksize=4)}
            same, raw, diff, what, n = compare(recs[(b, k, rep)], old)
            print("\t".join(map(str, [b, k, rep, "tasks/", n, same, raw, diff, dict(what.most_common(8)) or "-"])))


if __name__ == "__main__":
    main()
