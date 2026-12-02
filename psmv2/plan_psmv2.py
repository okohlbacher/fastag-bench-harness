"""Task planner with the header-check replacement rule of PREREG-psm-v2 section 2.2 (G3). Reads no tag output and no
search result: only each run's record.json status (header-fail, failed, ok) written by run_psmv2.py.

    python3 -I plan_psmv2.py MANIFEST_TSV ELIGIBLE_TSV RUNS_ROOT OUT_DIR

Rule: a run that fails the header check (DIA, wrong MS2 class, unreadable; also a run that cannot be converted or
searched) is replaced by the next run of its project in name order (eligible-psmv2.tsv) that is not selected yet; the
replacement takes the failed run's role and position. A project that cannot reach its runs (S1-S3: 6, SE: 15,
S5: 3) from its eligible runs is replaced as a whole by the next reserve project of its set (rank order), with that
reserve's frozen picks. Iterate: plan -> fetch -> run header,sage -> plan, until no task is pending.
Writes OUT_DIR/tasks-pending.tsv (runs without a record yet: fetch and run these), OUT_DIR/runs-current.tsv (every
run in play with its status), OUT_DIR/replacements.tsv (every replacement, in order).
"""
import csv, json, os, re, sys
from collections import defaultdict

NEED = {"S1": 6, "S2": 6, "S3": 6, "SE": 15, "S5": 3}


def stem_of(name):
    return re.sub(r"(\.d)?\.(raw|zip|7z|rar|tar|tar\.gz)$", "", name, flags=re.I)


def main():
    man, elig, root, out = sys.argv[1:5]
    os.makedirs(out, exist_ok=True)
    M = list(csv.DictReader(open(man), delimiter="\t"))
    E = defaultdict(list)
    for r in csv.DictReader(open(elig), delimiter="\t"):
        E[(r["set"], r["pxd"])].append(r["file"])
    proj = defaultdict(list)          # (set, pxd) -> manifest rows
    order = defaultdict(list)          # set -> main projects in rank order, then reserves
    for r in M:
        k = (r["set"], r["pxd"])
        if k not in proj:
            order[r["set"]].append((r["role"].startswith("reserve"), int(r["project_rank"]), r["pxd"]))
        proj[k].append(r)

    def status(s, pxd, f):
        p = os.path.join(root, s, pxd, stem_of(f), "record.json")
        if not os.path.exists(p):
            return "pending", ""
        rec = json.load(open(p))
        st = rec.get("status", "pending")
        return st, rec.get("header_fail", rec.get("error", ""))

    runs, repl = [], []
    for s in ("S3", "S2", "S1", "SE", "S5"):
        mains = sorted(x for x in order[s] if not x[0])
        reserves = sorted(x for x in order[s] if x[0])
        queue = [x[2] for x in reserves]
        for _, rank, pxd in mains:
            cur = pxd
            while cur is not None:
                files = E[(s, cur)]
                slots = [(r["role"].replace("reserve-", ""), int(r["position"]), r["file"]) for r in proj[(s, cur)]]
                chosen = {f for _, _, f in slots}
                tried = []
                ok_project = True
                final = []
                for role, pos, f in sorted(slots, key=lambda x: x[1]):
                    while True:
                        st, why = status(s, cur, f)
                        tried.append(f)
                        if st in ("header-fail", "failed"):
                            nxt = next((g for g in files[files.index(f) + 1:] + files[:files.index(f)]
                                        if g not in chosen), None) if f in files else None
                            # "next run in name order": after the failed run, then (wrapping) the earlier ones
                            repl.append(dict(set=s, pxd=cur, role=role, position=pos, failed=f, reason=why,
                                             replacement=nxt or "none"))
                            if nxt is None:
                                ok_project = False
                                break
                            chosen.add(nxt); f = nxt
                            continue
                        final.append(dict(set=s, project_rank=rank, pxd=cur, role=role, position=pos, file=f,
                                          status=st))
                        break
                    if not ok_project:
                        break
                if ok_project:
                    runs += final
                    cur = None
                else:
                    nxt_p = queue.pop(0) if queue else None
                    repl.append(dict(set=s, pxd=cur, role="project", position="", failed=cur,
                                     reason=f"fewer than {NEED[s]} runs pass", replacement=nxt_p or "none"))
                    cur = nxt_p
    cols = ["set", "project_rank", "pxd", "role", "position", "file", "status"]
    meta = {(r["set"], r["pxd"]): r for r in M}
    with open(os.path.join(out, "runs-current.tsv"), "w") as o:
        o.write("\t".join(cols) + "\n")
        for r in runs:
            o.write("\t".join(str(r[c]) for c in cols) + "\n")
    with open(os.path.join(out, "tasks-pending.tsv"), "w") as o:
        o.write("set\trole\tpxd\tfile\tcls\tcam\tlabel\n")
        n = 0
        for r in runs:
            if r["status"] == "pending":
                m = meta[(r["set"], r["pxd"])]
                o.write(f"{r['set']}\t{r['role']}\t{r['pxd']}\t{r['file']}\t{m['cls']}\t{m['cam']}\t{m['label']}\n")
                n += 1
    with open(os.path.join(out, "replacements.tsv"), "w") as o:
        o.write("set\tpxd\trole\tposition\tfailed\treason\treplacement\n")
        for r in repl:
            o.write("\t".join(str(r[c]) for c in ("set", "pxd", "role", "position", "failed", "reason",
                                                  "replacement")) + "\n")
    from collections import Counter
    print("runs", len(runs), Counter(r["status"] for r in runs), "pending", n, "replacements", len(repl))


if __name__ == "__main__":
    main()
