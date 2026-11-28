# Identity check: the clean single-setting CPTAC run vs the existing mixed-setting tasks.
# Compares sha256 of the decompressed tags.top.tsv.gz and tags.census.tsv.gz (gzip headers carry mtimes),
# tags.census_summary.tsv and qc.tsv (lines naming threads or times are reported apart).
import gzip, hashlib, json, os, sys
from multiprocessing import Pool
R = "/ceph/ibmi/abi/oliver/fastag-bench"; A = R + "/tasks"; B = sys.argv[1]
plan = json.load(open(R + "/plans/tagyield-census-cptac-5d4221563f82.json"))["tasks"]
def h(p):
    o = gzip.open if p.endswith(".gz") else open
    with o(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()
def lines(p):
    return open(p).read().splitlines()
def one(t):
    a, b = os.path.join(A, t["id"]), os.path.join(B, t["id"])
    if not os.path.exists(b):
        return (t["id"], t["params_name"], "missing", [])
    diff = []
    for f in ("tags.top.tsv.gz", "tags.census.tsv.gz", "tags.census_summary.tsv", "qc.tsv"):
        pa, pb = os.path.join(a, f), os.path.join(b, f)
        if os.path.exists(pa) != os.path.exists(pb):
            diff.append(f + ":presence")
        elif os.path.exists(pa) and h(pa) != h(pb):
            if f.endswith(".tsv"):
                d = [x for x, y in zip(lines(pa), lines(pb)) if x != y]
                diff.append(f + ":" + ";".join(x.split("\t")[1] if "\t" in x else x for x in d[:5]))
            else:
                diff.append(f)
    return (t["id"], t["params_name"], "same" if not diff else "diff", diff)
with Pool(32) as p:
    res = p.map(one, plan, chunksize=8)
from collections import Counter
print(Counter((r[1], r[2]) for r in res))
print(Counter(d for r in res for d in r[3]).most_common(10))
