import json, os
R = "/ceph/ibmi/abi/oliver/fastag-bench"; T = R + "/tasks-cptac-28x8"; L = R + "/logs/clean-cptac-28x8"
plan = json.load(open(R + "/plans/tagyield-census-cptac-5d4221563f82.json"))["tasks"]
t0 = int(open(L + "/t0").read()); t1 = int(open(L + "/t1").read()); el = t1 - t0
rs = []
for t in plan:
    d = os.path.join(T, t["id"]); r = json.load(open(d + "/record.json"))
    for line in open(d + "/qc.tsv"):
        c = line.split("\t")
        if c[0] == "qc" and c[1] == "count_ms2": r["ms2"] = int(c[2])
    r["arm"] = t["params_name"]; rs.append(r)
mem = [l.split() for l in open(L + "/mem")]
print(f"elapsed {el} s = {el/60:.1f} min; tasks {len(rs)}; runs/h {len(rs)/el*3600:.0f}; spectra/s {sum(r['ms2'] for r in rs)/el:.0f}; "
      f"MS2 {sum(r['ms2'] for r in rs)}; min avail {min(int(m[2]) for m in mem)} GB; swap max {max(int(m[3]) for m in mem)} GB; load max {max(float(m[4]) for m in mem)}")
for arm in ("census", "ext6"):
    x = [r for r in rs if r["arm"] == arm]; n = len(x)
    tot = sum(r["stage_s"] + r["wall_s"] + r.get("post_s", 0) for r in x)
    print(arm, n, "wall", round(sum(r["wall_s"] for r in x) / n, 2), "cpu", round(sum(r["user_s"] + r["sys_s"] for r in x) / n, 1),
          "stage", round(sum(r["stage_s"] for r in x) / n, 2), "post", round(sum(r.get("post_s", 0) for r in x) / n, 2),
          "stage_share", round(sum(r["stage_s"] for r in x) / tot, 3), "rss_max_mb", max(r["peak_rss_kb"] for r in x) // 1024,
          "rss_med_mb", sorted(r["peak_rss_kb"] for r in x)[n // 2] // 1024, "spectra_per_fastag_s", round(sum(r["ms2"] for r in x) / sum(r["wall_s"] for r in x)),
          {r["threads"] for r in x}, {r["host"] for r in x}, {r["fastag_version"].splitlines()[0] for r in x})
