"""Gap strategy at Da tolerance (gaps-da, 2026-11-28): per-arm tag quality against D. Tabb's MSFragger PSMs and CPU.

Truth as in tagyield_topn: `tabb-pepxml/<run>.psms.tsv.gz`; identified = top MSFragger hit a target at per-RAW
target-decoy q <= evaluate.psm_q (0.01). FASTag per task: `tags.top.tsv.gz` (25 best rows per spectrum),
`tags.census.tsv.gz` (one row per MS2 spectrum read; best_evalue = the first row's printed E), record.json.

Per run and arm (stdlib, parallel), then pooled and compared with the baseline arm by tools/gaps_da_stats.py
(numpy; evaluate.python):
  tagged          best E <= tag_e (0.01), over all census MS2 spectra
  p_id_tagged     P(identified | tagged)
  yield_id        share of identified spectra that are tagged
  topN (N = 1, 5, 25), all identified spectra, rows of any E: any of the N best rows occurs in the PSM peptide
                  (either direction, I = L); chance: the same rows against another identified spectrum's peptide
                  of the same run (scan-ordered list shifted by half)
  auc_e           AUC of -log10(best E) for identified vs not over all census MS2 spectra; untagged spectra rank
                  lowest; scores binned at 0.01 (ties within a bin count one half)
  cpu_s           FASTag user + sys (record.json)
Patient = the first 12 characters of the run (TCGA participant); the stats script bootstraps over patients.
"""
import gzip, json, math, os, re, subprocess, sys
from multiprocessing import Pool

NS = (1, 5, 25)
LO, HI, STEP = -4.0, 40.0, 0.01
NB = int(round((HI - LO) / STEP)) + 1     # bin 0 = untagged, 1.. = score bins


def clean(tag):
    return re.sub(r"[^A-Z]", "", tag.upper()).replace("I", "L")


def hit(tag, pep):
    return bool(tag) and (tag in pep or tag[::-1] in pep)


def read_psms(path, psm_q):
    ids = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["decoy"]] == "0" and float(c[ix["q"]]) <= psm_q:
                ids[int(c[ix["scan"]])] = c[ix["peptide"]].upper().replace("I", "L")
    return ids


def read_tags(path):
    out = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        it, ie = ix["tag"], ix["evalue"]
        for line in f:
            c = line.rstrip("\n").split("\t")
            m = re.search(r"scan=(\d+)", c[0])
            if m:
                out.setdefault(int(m.group(1)), []).append((clean(c[it]), float(c[ie])))
    return out


def read_census(path):
    """scan -> best E (inf when untagged)."""
    out = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        isp, ib = ix["spectrum"], ix["best_evalue"]
        for line in f:
            c = line.rstrip("\n").split("\t")
            m = re.search(r"scan=(\d+)", c[isp])
            if not m:
                continue
            v = c[ib]
            try:
                e = float(v)
            except ValueError:
                e = math.inf
            out[int(m.group(1))] = e if (e == e) else math.inf
    return out


def bin_of(e):
    if not math.isfinite(e) or e <= 0:
        return 0 if not (e <= 0) else NB - 1
    s = -math.log10(e)
    return 1 + min(NB - 2, max(0, int((s - LO) / STEP)))


def one(job):
    run, arm, tdir, truth, psm_q, tag_e = job
    ids = read_psms(truth, psm_q)
    tags = read_tags(os.path.join(tdir, "tags.top.tsv.gz"))
    best = read_census(os.path.join(tdir, "tags.census.tsv.gz"))
    n_ms2 = len(best)
    tagged = {s for s, e in best.items() if e <= tag_e}
    n_id = sum(1 for s in ids if s in best)
    n_tagged = len(tagged); n_tagged_id = sum(1 for s in tagged if s in ids)
    hp, hn = {}, {}   # sparse score histograms, identified / not
    for s, e in best.items():
        b = bin_of(e); d = hp if s in ids else hn; d[b] = d.get(b, 0) + 1
    scans = sorted(ids); k = len(scans) // 2
    top = {N: [0, 0, 0] for N in NS}   # denominator, agree, chance
    for i, s in enumerate(scans):
        rows = tags.get(s, [])
        pep = ids[s]; other = ids[scans[(i + k) % len(scans)]] if len(scans) > 1 else ""
        for N in NS:
            c = top[N]; c[0] += 1
            c[1] += any(hit(r[0], pep) for r in rows[:N])
            c[2] += any(hit(r[0], other) for r in rows[:N])
    rec = json.load(open(os.path.join(tdir, "record.json")))
    cpu = (rec.get("user_s") or 0) + (rec.get("sys_s") or 0)
    return dict(run=run, arm=arm, patient=run[:12], n_ms2=n_ms2, n_psm=len(ids), n_id=n_id, n_tagged=n_tagged,
                n_tagged_id=n_tagged_id, n_id_tagged=sum(1 for s in ids if s in tagged),
                top={str(N): v for N, v in top.items()}, hp=hp, hn=hn, cpu_s=round(cpu, 3),
                wall_s=rec.get("wall_s"), threads=rec.get("threads"), host=rec.get("host"),
                rss_mb=round(rec.get("peak_rss_kb", 0) / 1024), ver=rec["fastag_version"].splitlines()[0])


def evaluate(tasks, bm, ev, out, here):
    bench = sys.modules["__main__"]
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    psm_q = float(ev.get("psm_q", 0.01)); tag_e = float(ev.get("tag_e", 0.01))
    jobs = []
    for t in sorted(tasks, key=lambda t: (t["params_name"], t["stem"])):
        tr = man.get(f"tabb-pepxml/{t['stem']}.psms.tsv.gz")
        if not tr:
            raise SystemExit(f"{t['stem']}: no Tabb PSM table in the manifest")
        jobs.append((t["stem"], t["params_name"], t["out"], tr["path"], psm_q, tag_e))
    import importlib
    worker = importlib.import_module("gaps_da").one
    with Pool(int(ev.get("procs", 48))) as p:
        res = list(p.imap_unordered(worker, jobs, chunksize=2))
    res.sort(key=lambda r: (r["arm"], r["run"]))
    pr = os.path.join(out, "per_run.jsonl")
    with open(pr, "w") as f:
        for r in res:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    py = ev.get("python", sys.executable)
    subprocess.run([py, "-I", os.path.join(here, "tools", "gaps_da_stats.py"), pr, out,
                    "--baseline", ev.get("baseline", "base"), "--boot", str(ev.get("boot", 2000))], check=True)
