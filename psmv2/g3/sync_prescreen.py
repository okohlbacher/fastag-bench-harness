"""G3-D2: copy the header-check failures of the batched pre-screen (runs-prescreen/) into runs/ for runs that have no
record there yet, so plan_psmv2.py skips them in name order. Passing runs are not copied: the planner schedules them
and run_psmv2.py repeats their header check on the same staged input (same work directory)."""
import json, os, shutil, sys
pre, runs = sys.argv[1:3]
n = 0
for s in os.listdir(pre):
    for p in os.listdir(os.path.join(pre, s)):
        for r in os.listdir(os.path.join(pre, s, p)):
            src = os.path.join(pre, s, p, r)
            rec = os.path.join(src, "record.json")
            if not os.path.exists(rec) or json.load(open(rec)).get("status") != "header-fail":
                continue
            dst = os.path.join(runs, s, p, r)
            if os.path.exists(os.path.join(dst, "record.json")):
                continue
            os.makedirs(dst, exist_ok=True)
            for f in ("record.json", "header.json"):
                if os.path.exists(os.path.join(src, f)):
                    shutil.copyfile(os.path.join(src, f), os.path.join(dst, f))
            n += 1
print(n, "header-check failures copied")
