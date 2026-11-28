import json, os, sys, datetime as dt
root = "/ceph/ibmi/abi/oliver/fastag-bench"
def ms2(d):
    for line in open(os.path.join(d, "qc.tsv")):
        c = line.split("\t")
        if c[0] == "qc" and c[1] == "count_ms2":
            return int(c[2])
def summ(label, plan, pred):
    ts = json.load(open(os.path.join(root, "plans", plan)))["tasks"]
    rs = []
    for t in ts:
        d = os.path.join(root, "tasks", t["id"]); p = os.path.join(d, "record.json")
        if os.path.exists(p):
            r = json.load(open(p))
            if pred(r, t):
                r["ms2"] = ms2(d); r["pn"] = t["params_name"]; rs.append(r)
    st = [dt.datetime.strptime(r["started"], "%Y-%m-%dT%H:%M:%S%z") for r in rs]
    t0 = min(st); t1 = max(s + dt.timedelta(seconds=r["stage_s"] + r["wall_s"]) for s, r in zip(st, rs))
    el = (t1 - t0).total_seconds(); n = len(rs); S = sum(r["ms2"] for r in rs); W = sum(r["wall_s"] for r in rs)
    C = sum(r["user_s"] + r["sys_s"] for r in rs)
    print("\t".join(map(str, [label, n, {r["host"] for r in rs}, {r["threads"] for r in rs}, {r["fastag_version"].splitlines()[0] for r in rs},
          f"{W/n:.2f}", f"{C/n:.1f}", f"{sum(r['stage_s'] for r in rs)/n:.2f}", max(r["peak_rss_kb"] for r in rs)//1024,
          f"{S/W:.0f}", f"{el/60:.1f}", f"{n/(el/3600):.0f}", f"{S/el:.0f}", S])))
print("setup\ttasks\thost\tthreads\tversion\tmean_wall_s\tmean_cpu_s\tmean_stage_s\tmax_rss_mb\tspectra_per_fastag_wall_s\telapsed_min\ttasks_per_h\tspectra_per_elapsed_s\tms2")
summ("128t x1 (census arm)", "tagyield-census-e4a64c04e935.json", lambda r, t: r["backend"] == "tagyield128")
summ("16t x12 (census arm)", "tagyield-census-e4a64c04e935.json", lambda r, t: r["backend"] == "tagyield12x16" and t["params_name"] == "census")
summ("16t x12 (ext6 arm)", "tagyield-census-e4a64c04e935.json", lambda r, t: r["backend"] == "tagyield12x16" and t["params_name"] == "ext6")
import glob
p = [os.path.basename(x) for x in glob.glob(os.path.join(root, "plans", "tagyield-psms-*.json")) if "pilot" not in x]
for x in p:
    try: summ(f"12t x10 1.16.3 ({x})", x, lambda r, t: True)
    except Exception as e: print(x, e)
