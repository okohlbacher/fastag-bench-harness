"""FASTag -max_tags 25 vs the harness top-25 filter on one raw task (raw_runs.py folder): tag rows per spectrum, and
whether census, census summary and qc.tsv stay identical.   python3 -I tools/postfast/maxtags_cmp.py TASKDIR
"""
import sys, os, json, subprocess, collections, shutil
R = "/ceph/ibmi/abi/oliver/fastag-bench"; sys.path.insert(0, R + "/code"); import bench
d = sys.argv[1]; t = json.load(open(d + "/task.json"))
cfg = bench.load_config(R + "/code/config.yaml"); b = bench.backend_cfg(cfg, "node-spock")
os.makedirs(d + "/in", exist_ok=True); od = d + "/mt25"; os.makedirs(od, exist_ok=True)
dst = bench.stage(b, t, d + "/in"); exe, v = bench.tool_exe(b, t)
cmd = exe + [a.format(input=dst, out=od, threads="8") for a in t["params"]] + ["-max_tags", "25"]
subprocess.run(cmd, stdout=open(od + "/fastag.log", "w"), stderr=subprocess.STDOUT, check=True); shutil.rmtree(d + "/in")
def rows(p):
    g = collections.defaultdict(list)
    with open(p) as f:
        h = f.readline()
        for l in f: g[l.split("\t", 1)[0]].append(l)
    return g
full, mt = rows(d + "/out/tags.tsv"), rows(od + "/tags.tsv")
top = {k: v[:25] for k, v in full.items()}
n_same = sum(top.get(k) == mt.get(k) for k in set(top) | set(mt))
print("spectra full/top25-harness/max_tags25:", len(full), len(top), len(mt))
print("rows harness top-25:", sum(map(len, top.values())), " rows -max_tags 25:", sum(map(len, mt.values())))
print("spectra with identical row lists:", n_same, "of", len(set(top) | set(mt)))
print("spectra with >25 rows under -max_tags 25:", sum(len(v) > 25 for v in mt.values()))
for f in ("tags.census.tsv", "tags.census_summary.tsv", "qc.tsv"):
    a, c = open(d + "/out/" + f, "rb").read(), open(od + "/" + f, "rb").read()
    print(f, "identical" if a == c else "differs")
diff = [l for l in open(od + "/tags.census_summary.tsv") if "max_tags" in l]; print(diff)
