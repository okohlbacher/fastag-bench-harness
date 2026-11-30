"""Task-folder identity between two tasks roots over one plan (PLACEMENT.md "After the post-step change"): same file
set per task (record.json and fastag.log apart), sha256 of every output decompressed (tags.top.tsv.gz,
tags.census.tsv.gz, tags.census_summary.tsv, qc.tsv, ...), and the summed on-disk size of the .gz files.

    python3 -I tools/postfast/identity.py PLAN.json TASKS_A TASKS_B
"""
import gzip, hashlib, json, os, sys
from collections import Counter
from multiprocessing import Pool

SKIP = {"record.json", "fastag.log"}


def h(p):
    o = gzip.open if p.endswith(".gz") else open
    with o(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def one(args):
    tid, a, b = args
    da, db = os.path.join(a, tid), os.path.join(b, tid)
    if not (os.path.isdir(da) and os.path.isdir(db)):
        return tid, "missing", [], 0, 0
    fa, fb = set(os.listdir(da)) - SKIP, set(os.listdir(db)) - SKIP
    diff = [f + ":presence" for f in sorted(fa ^ fb)] + [f for f in sorted(fa & fb) if h(os.path.join(da, f)) != h(os.path.join(db, f))]
    gz = lambda d, fs: sum(os.path.getsize(os.path.join(d, f)) for f in fs if f.endswith(".gz"))
    return tid, "same" if not diff else "diff", diff, gz(da, fa), gz(db, fb)


plan, A, B = sys.argv[1:4]
ids = [t["id"] for t in json.load(open(plan))["tasks"]]
with Pool(32) as p:
    res = p.map(one, [(i, A, B) for i in ids], chunksize=4)
c = Counter(r[1] for r in res)
files = sorted({f for r in res for f in (set(os.listdir(os.path.join(A, r[0]))) - SKIP if r[1] != "missing" else [])})
print(f"{len(ids)} tasks: {dict(c)}; files compared per task: {', '.join(files)}")
print("differences:", Counter(d for r in res for d in r[2]).most_common(10) or "none")
print(f".gz on disk: A {sum(r[3] for r in res) / 1e9:.2f} GB, B {sum(r[4] for r in res) / 1e9:.2f} GB")
sys.exit(0 if c.get("same", 0) == len(ids) else 1)
