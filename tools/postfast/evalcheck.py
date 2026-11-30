"""Evaluator results of two task sets are identical (output/perf-exp/PLACEMENT.md "After the post-step change"):
every file of the two result folders, gzip members decompressed, except timing.tsv (FASTag wall/CPU of the runs) and
evaluation.json (backend name; its task list is compared). Exit 1 on any difference.

    python3 -I tools/postfast/evalcheck.py RESULT_DIR_A RESULT_DIR_B
"""
import gzip, hashlib, json, os, sys

SKIP = {"timing.tsv", "evaluation.json"}


def files(d):
    out = {}
    for root, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(root, f); rel = os.path.relpath(p, d)
            if rel in SKIP:
                continue
            b = gzip.open(p).read() if f.endswith(".gz") else open(p, "rb").read()
            out[rel] = (hashlib.sha256(b).hexdigest(), len(b))
    return out


a, b = sys.argv[1], sys.argv[2]
fa, fb = files(a), files(b)
ta, tb = (json.load(open(os.path.join(x, "evaluation.json")))["tasks"] for x in (a, b))
bad = sorted(k for k in set(fa) | set(fb) if fa.get(k, (None,))[0] != fb.get(k, (None,))[0])
print(f"tasks: {len(ta)} vs {len(tb)}, same list: {sorted(ta) == sorted(tb)}")
for k in sorted(set(fa) | set(fb)):
    print(f"  {k}\t{fa.get(k, ('-', 0))[1]} bytes\t{'identical' if k not in bad else 'DIFFERENT'}\t{fa.get(k, ('-',))[0][:16]}")
print("IDENTICAL" if not bad and sorted(ta) == sorted(tb) else f"DIFFERENT: {bad}")
sys.exit(1 if bad or sorted(ta) != sorted(tb) else 0)
