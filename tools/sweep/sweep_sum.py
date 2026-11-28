import json, os, datetime as dt, glob
R = "/ceph/ibmi/abi/oliver/fastag-bench"; L = R + "/logs/sweep-cptac"
plan = json.load(open(R + "/plans/tagyield-census-cptac-5d4221563f82.json"))["tasks"]
recs = []
for t in plan:
    d = os.path.join(R, "tasks", t["id"])
    if os.path.exists(d + "/record.json"):
        r = json.load(open(d + "/record.json"))
        for line in open(d + "/qc.tsv"):
            c = line.split("\t")
            if c[0] == "qc" and c[1] == "count_ms2":
                r["ms2"] = int(c[2])
        r["t"] = dt.datetime.strptime(r["started"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
        recs.append(r)
print("config\tworkers\tthreads\ttasks\twindow_s\truns_per_h\tspectra_per_s\tsteady_runs_per_h\tmean_wall_s\tmean_cpu_s\tmean_stage_s\tmean_post_s\tstage_share\tmax_rss_mb\trss_x_workers_gb\tmin_avail_gb\tswap_gb_max\tload_max")
for b in ["tagyield12x16", "sweep-7x32", "sweep-14x16", "sweep-28x8", "sweep-56x4", "sweep-112x2"]:
    x = [r for r in recs if r["backend"] == b]
    if not x:
        continue
    cfg = b.split("-", 1)[1] if b.startswith("sweep") else "12x16"
    w, th = map(int, cfg.split("x"))
    if os.path.exists(f"{L}/{cfg}.t0") and b.startswith("sweep"):
        t0 = int(open(f"{L}/{cfg}.t0").read()); t1 = int(open(f"{L}/{cfg}.t1").read())
        mem = [l.split() for l in open(f"{L}/{cfg}.mem")]
        av = min(int(m[2]) for m in mem); sw = max(int(m[3]) for m in mem); ld = max(float(m[4]) for m in mem)
    else:
        t0 = min(r["t"] - r["stage_s"] for r in x); t1 = max(r["t"] + r["wall_s"] for r in x); av = sw = ld = "NA"
    win = t1 - t0; n = len(x); S = sum(r["ms2"] for r in x)
    cyc = sum(r["stage_s"] + r["wall_s"] + r.get("post_s", 0) for r in x) / n
    st = sum(r["stage_s"] for r in x) / sum(r["stage_s"] + r["wall_s"] + r.get("post_s", 0) for r in x)
    rss = max(r["peak_rss_kb"] for r in x) / 1024
    print("\t".join(map(str, [cfg, w, th, n, round(win), round(n / win * 3600), round(S / win), round(w * 3600 / cyc),
          round(sum(r["wall_s"] for r in x) / n, 1), round(sum(r["user_s"] + r["sys_s"] for r in x) / n, 1),
          round(sum(r["stage_s"] for r in x) / n, 1), round(sum(r.get("post_s", 0) for r in x) / n, 1), round(st, 3),
          round(rss), round(rss * w / 1024, 1), av, sw, ld])))
