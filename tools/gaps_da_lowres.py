"""gaps-da second held-out set: the lowres-benchmark held-out runs (PREREG-lowres-defaults, 2026-11-20) with their
Sage 0.14.7 truth, on ibminode05 (/scratch/kohlbach/lowres-def/heldout). Stdlib only.

    python3 -I gaps_da_lowres.py run   RUNS_TSV OUT FASTAG ARM_NAME [extra FASTag args...]   (one arm, all runs)
    python3 -I gaps_da_lowres.py score RUNS_TSV OUT ARM [ARM ...]                             (-> OUT/per_run.jsonl)
    python3 -I gaps_da_lowres.py guard RUNS_TSV OUT ARM_A ARM_B                               (-> OUT/guard.tsv)

RUNS_TSV: runs_heldout.tsv of that held-out (project, ds, run, input mzML, truth results.sage.tsv, analyzer map,
role). `run` executes FASTag -in <mzML> -out tags.tsv -qc_out qc.tsv -census -threads 8 -no_progress per run
(sequentially, one process at a time) and keeps tags.top.tsv.gz (25 best rows per spectrum), tags.census.tsv.gz
and record.json (user/sys CPU of FASTag from wait4). `score` writes the gaps_da evaluator's per_run.jsonl rows
(identified = Sage rank 1, label 1 (target), spectrum_q <= 0.01; patient := project, the bootstrap unit) for the
ITMS runs (role empty and every MS2 ITMS by the analyzer map); tools/gaps_da_stats.py then pools them. `guard`
compares two arms byte for byte: whole files for the FTMS guard runs, and the rows of FTMS spectra (analyzer map)
in the mixed runs.

For the gaps-da builds (FASTag 1.16.x) only: FASTag 1.21 removed -census (use -census_out auto, the same
tags.census.tsv) and -gaps_da (no replacement), so a 1.21 binary exits 6 on this command line.
"""
import gzip, json, math, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "evaluators"))
import gaps_da  # noqa: E402  (one(), read_tags(), read_census(), bin_of(), hit())


def runs(path):
    with open(path) as f:
        h = f.readline().rstrip("\n").split("\t")
        return [dict(zip(h, l.rstrip("\n").split("\t") + [""] * 8)) for l in f if l.strip()]


def run_arm(rt, out, fastag, arm, extra):
    for r in runs(rt):
        d = os.path.join(out, arm, r["run"])
        if os.path.exists(os.path.join(d, "record.json")):
            continue
        os.makedirs(d, exist_ok=True)
        cmd = [fastag, "-in", r["input"], "-out", os.path.join(d, "tags.tsv"), "-qc_out", os.path.join(d, "qc.tsv"),
               "-census", "-threads", "8", "-no_progress"] + extra
        t0 = time.time()
        with open(os.path.join(d, "fastag.log"), "w") as log:
            p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
            _, status, ru = os.wait4(p.pid, 0)
        wall = time.time() - t0
        if os.waitstatus_to_exitcode(status) != 0:
            raise SystemExit(f"{r['run']}: FASTag exit {status}")
        seen = {}
        with open(os.path.join(d, "tags.tsv")) as f, gzip.open(os.path.join(d, "tags.top.tsv.gz"), "wt") as o:
            o.write(f.readline())
            for line in f:
                k = line.split("\t", 1)[0]; seen[k] = seen.get(k, 0) + 1
                if seen[k] <= 25:
                    o.write(line)
        for src, dst in (("tags.census.tsv", "tags.census.tsv.gz"),):
            with open(os.path.join(d, src), "rb") as f, gzip.open(os.path.join(d, dst), "wb") as o:
                o.write(f.read())
        ver = subprocess.run([fastag, "--version"], capture_output=True, text=True)
        json.dump({"cmd": cmd, "user_s": round(ru.ru_utime, 3), "sys_s": round(ru.ru_stime, 3), "wall_s": round(wall, 2),
                   "peak_rss_kb": ru.ru_maxrss, "threads": 8, "host": os.uname().nodename.split(".")[0],
                   "fastag_version": (ver.stdout + ver.stderr).strip()}, open(os.path.join(d, "record.json"), "w"))
        print(f"{time.strftime('%H:%M:%S')} {arm} {r['run']} cpu {ru.ru_utime + ru.ru_stime:.1f}s", flush=True)


def analyzers(path):
    out = {}
    with open(path) as f:
        f.readline()
        for l in f:
            s, a = l.rstrip("\n").split("\t")[:2]
            out[int(s)] = a
    return out


def sage_ids(path, q=0.01):
    ids = {}
    with open(path) as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for l in f:
            c = l.rstrip("\n").split("\t")
            if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= q:
                m = re.search(r"scan=(\d+)", c[ix["scannr"]])
                if m:
                    ids[int(m.group(1))] = gaps_da.clean(c[ix["peptide"]])
    return ids


def score(rt, out, arms):
    rows = []
    for r in runs(rt):
        if r["role"]:
            continue
        an = analyzers(r["analyzer"])
        if not an or any(v != "ITMS" for v in an.values()):
            continue   # mixed runs are a guard only
        ids = sage_ids(r["truth"])
        for arm in arms:
            d = os.path.join(out, arm, r["run"])
            tags = gaps_da.read_tags(os.path.join(d, "tags.top.tsv.gz"))
            best = gaps_da.read_census(os.path.join(d, "tags.census.tsv.gz"))
            tagged = {s for s, e in best.items() if e <= 0.01}
            hp, hn = {}, {}
            for s, e in best.items():
                b = gaps_da.bin_of(e); dd = hp if s in ids else hn; dd[b] = dd.get(b, 0) + 1
            scans = sorted(s for s in ids if s in best); k = len(scans) // 2
            top = {N: [0, 0, 0] for N in gaps_da.NS}
            for i, s in enumerate(scans):
                rr = tags.get(s, []); pep = ids[s]
                other = ids[scans[(i + k) % len(scans)]] if len(scans) > 1 else ""
                for N in gaps_da.NS:
                    c = top[N]; c[0] += 1
                    c[1] += any(gaps_da.hit(x[0], pep) for x in rr[:N])
                    c[2] += any(gaps_da.hit(x[0], other) for x in rr[:N])
            rec = json.load(open(os.path.join(d, "record.json")))
            rows.append(dict(run=r["run"], arm=arm, patient=r["project"], n_ms2=len(best), n_psm=len(ids),
                             n_id=len(scans), n_tagged=len(tagged), n_tagged_id=sum(1 for s in tagged if s in ids),
                             n_id_tagged=sum(1 for s in scans if s in tagged), top={str(N): v for N, v in top.items()},
                             hp=hp, hn=hn, cpu_s=round(rec["user_s"] + rec["sys_s"], 3), wall_s=rec["wall_s"],
                             threads=8, host=rec["host"], rss_mb=round(rec["peak_rss_kb"] / 1024),
                             ver=rec["fastag_version"].splitlines()[0]))
    with open(os.path.join(out, "per_run.jsonl"), "w") as f:
        for x in rows:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    print(f"{len(rows)} rows -> {os.path.join(out, 'per_run.jsonl')}")


def guard(rt, out, a, b):
    res = []
    for r in runs(rt):
        da, db = os.path.join(out, a, r["run"]), os.path.join(out, b, r["run"])
        if r["role"] == "guard":
            same = all(open(os.path.join(da, x), "rb").read() == open(os.path.join(db, x), "rb").read()
                       for x in ("tags.tsv", "tags.census.tsv", "qc.tsv"))
            res.append((r["run"], "ftms-guard", "whole files", "identical" if same else "DIFFERENT"))
            continue
        an = analyzers(r["analyzer"]) if r["analyzer"] else {}
        if not an or all(v == "ITMS" for v in an.values()):
            continue
        ftms = {s for s, v in an.items() if v != "ITMS"}

        def rows(d):
            keep = []
            with open(os.path.join(d, "tags.tsv")) as f:
                f.readline()
                for l in f:
                    m = re.search(r"scan=(\d+)", l.split("\t", 1)[0])
                    if m and int(m.group(1)) in ftms:
                        keep.append(l)
            return keep
        ra, rb = rows(da), rows(db)
        res.append((r["run"], "mixed", f"{len(ra)} FTMS rows", "identical" if ra == rb else "DIFFERENT"))
    with open(os.path.join(out, "guard.tsv"), "w") as f:
        f.write("run\tclass\tcompared\tresult\n")
        for x in res:
            f.write("\t".join(x) + "\n")
    print(f"{sum(1 for x in res if x[3] == 'identical')} of {len(res)} identical -> {os.path.join(out, 'guard.tsv')}")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "run":
        run_arm(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:])
    elif mode == "score":
        score(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif mode == "guard":
        guard(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
