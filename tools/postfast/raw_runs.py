"""Raw outputs (tags.tsv kept, no post step) of K tasks spread over a benchmark's census arm, for profiling the post step:
    python3 -I tools/postfast/raw_runs.py BENCH OUTDIR K THREADS     (on an IBMI node; OUTDIR on /scratch)
"""
import sys, os, json, shutil, subprocess, time
R = "/ceph/ibmi/abi/oliver/fastag-bench"; sys.path.insert(0, R + "/code"); import bench
bn, outd, k, th = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
cfg = bench.load_config(R + "/code/config.yaml"); b = bench.backend_cfg(cfg, "node-spock")
tasks = bench.make_plan(cfg, bench.load_benchmark(cfg, bn))[0]
tasks = [t for t in tasks if t["params_name"] == "census"]
pick = [tasks[i * len(tasks) // k] for i in range(k)]
for t in pick:
    d = os.path.join(outd, t["id"]); od = d + "/out"
    if os.path.exists(od + "/done"): continue
    os.makedirs(d + "/in", exist_ok=True); os.makedirs(od, exist_ok=True)
    dst = bench.stage(b, t, d + "/in")
    exe, v = bench.tool_exe(b, t)
    sub = dict(input=dst, out=od, threads=th, stem=t.get("stem", ""), tmp=d, dep="")
    cmd = exe + [a.format(**sub) for a in t["params"]]
    t0 = time.time(); subprocess.run(cmd, stdout=open(od + "/fastag.log", "w"), stderr=subprocess.STDOUT, check=True)
    json.dump(dict(t, wall=time.time() - t0), open(d + "/task.json", "w"), indent=1)
    shutil.rmtree(d + "/in"); open(od + "/done", "w").close()
    print(t["id"], t["input"], round(time.time() - t0, 1), flush=True)
