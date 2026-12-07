"""Runtime of the 283 RAWs tagged by tagyield-kuster2-tag284 (record.json + qc.tsv per task; whole set from
tools/kuster/run.sh t0/t1). Writes results/kuster-tables-v2/tag284.timing.tsv and tag284.summary.txt."""
import json, statistics, os
R = "/ceph/ibmi/abi/oliver/fastag-bench"
plan = json.load(open(R + "/plans/tagyield-kuster2-tag284-fb39be242f88.json"))
w = []; c = []; m = []; st = []; ms2 = 0; n = 0; sz = 0; out = []
for t in plan["tasks"]:
    p = R + "/tasks-kuster/full/" + t["id"]
    if not os.path.exists(p + "/record.json"):
        print("no record", t["input"]); continue
    r = json.load(open(p + "/record.json")); n += 1
    k = 0
    for l in open(p + "/qc.tsv"):
        x = l.split("\t")
        if x[0] == "qc" and x[1] == "count_ms2": k = int(x[2])
    ms2 += k
    cpu = r.get("user_s", 0) + r.get("sys_s", 0)
    w.append(r["wall_s"]); c.append(cpu); m.append(r["peak_rss_kb"] / 1024); st.append(r.get("stage_s") or 0); sz += r.get("size", 0)
    out.append(f"{t['stem']}\t{k}\t{r['wall_s']}\t{cpu:.2f}\t{r['peak_rss_kb']/1024:.0f}\t{r.get('stage_s')}\t{r.get('size')}")
t0 = int(open(R + "/logs/kuster/tagyield-kuster2-tag284.kuster-28x8.t0").read()); t1 = int(open(R + "/logs/kuster/tagyield-kuster2-tag284.kuster-28x8.t1").read())
el = t1 - t0
open(R + "/results/kuster-tables-v2/tag284.timing.tsv", "w").write("run\tms2\twall_s\tcpu_s\tpeak_rss_mb\tstage_s\tinput_bytes\n" + "\n".join(out) + "\n")
s = (f"runs {n} ms2 {ms2} input_gb {sz/1e9:.1f} wall_mean {statistics.mean(w):.2f} cpu_mean {statistics.mean(c):.2f} stage_mean {statistics.mean(st):.2f} "
     f"rss_median {statistics.median(m):.0f} rss_max {max(m):.0f} whole_s {el} raw_per_h {n/el*3600:.0f} spectra_per_s {ms2/el:.0f}")
open(R + "/results/kuster-tables-v2/tag284.summary.txt", "w").write(s + "\n"); print(s)
