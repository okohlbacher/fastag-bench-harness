"""Top-N tag agreement with D. Tabb's MSFragger PSMs, plus the per-spectrum feature table for the
identification-probability models (tools/idprob.py). PXD000561 (Pandey) and PXD001945 (CPTAC colon).

Truth as in tagyield_psms: `<truth_prefix><run>.psms.tsv.gz` (evaluate.truth_prefix, default `tabb-pepxml/`; the
complete PXD000865 searches of 2026-12-07 are `tabb-2026-12-08/`); a spectrum is identified when its top MSFragger hit
is a target at per-RAW target-decoy q <= evaluate.psm_q (0.01). Join on the Thermo scan number.
FASTag: per task `tags.top.tsv.gz` (the first `post.top_tags.n` rows of each spectrum, FASTag's E-value order) and,
when the arm ran with -census, `tags.census.tsv.gz`.

Top-N agreement (either direction, I = L; a b-ion read is written reversed): a spectrum agrees at N when any of
its N best rows occurs in the PSM peptide. Two denominators:
  all   identified spectra (a spectrum without a tag row counts as not agreeing); rows of any E-value (<= 20,
        FASTag's -max_evalue).
  e01   identified spectra whose best tag has E <= tag_e (0.01; "tagged" in tagyield_psms); only rows with
        E <= tag_e count.
Chance at N: the same rows against the peptide of another identified spectrum of the same run (scan-ordered
list shifted by half), the rate a random peptide gives.

evaluate.scan_analyzer {dir, keep} (optional): for runs that mix ion-trap and Orbitrap MS2, `<dir>/<run>.tsv` (scan,
analyzer ITMS/FTMS, MS level) restricts both the identified spectra and the census rows to the MS2 scans of analyzer
`keep`; runs without a file are used whole.

Writes topn.tsv (pooled, per arm x N x denominator), topn_per_run.tsv, best_len.tsv (best-tag length x
agreement per arm), features.tsv.gz (census arm: one row per census MS2 row, with `identified`), timing.tsv.
"""
import csv, gzip, json, os, re, sys
from multiprocessing import Pool

NS = (1, 2, 5, 10, 25)


def clean(tag):
    return re.sub(r"[^A-Z]", "", tag.upper()).replace("I", "L")


def hit(tag, pep):
    return bool(tag) and (tag in pep or tag[::-1] in pep)


def read_psms(path, psm_q):
    ids = {}
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["decoy"] == "0" and float(r["q"]) <= psm_q:
                ids[int(r["scan"])] = r["peptide"].upper().replace("I", "L")
    return ids


def read_tags(path):
    """scan -> [(clean tag, E, length, gapped)] in file order (best first)."""
    out = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        ie, il, ig, it = ix["evalue"], ix["length"], ix["gapped"], ix["tag"]
        for line in f:
            c = line.rstrip("\n").split("\t")
            m = re.search(r"scan=(\d+)", c[0])
            if m:
                out.setdefault(int(m.group(1)), []).append((clean(c[it]), float(c[ie]), int(c[il]), c[ig] == "1"))
    return out


FEAT = ["rt", "n_peaks", "n_peaks_kept", "n_edges", "n_compl", "int_gini", "tic", "xrea", "status", "n_found",
        "n_reported", "best_evalue", "best_len", "max_len", "res_cover", "tag_cover"]


def scan_keep(sa, run):
    """Scans of analyzer sa['keep'] (MS2 only) for a run with a map in sa['dir'], else None (use all)."""
    p = os.path.join(sa["dir"], f"{run}.tsv") if sa else ""
    if not p or not os.path.exists(p):
        return None
    out = set()
    for line in open(p):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 3 and c[2] == "2" and c[1] == sa["keep"]:
            out.add(int(c[0]))
    return out


def one(job):
    run, arm, tdir, truth, psm_q, tag_e, feat_dir, sa = job
    ids = read_psms(truth, psm_q)
    keep = scan_keep(sa, run)
    if keep is not None:
        ids = {s: p for s, p in ids.items() if s in keep}
    tags = read_tags(os.path.join(tdir, "tags.top.tsv.gz"))
    scans = sorted(ids); k = len(scans) // 2
    cnt = {}
    for den in ("all", "e01"):
        for N in NS:
            cnt[(den, N)] = [0, 0, 0]   # denominator, agree, chance
    lens = {}
    for i, s in enumerate(scans):
        rows = tags.get(s, [])
        other = ids[scans[(i + k) % len(scans)]] if len(scans) > 1 else ""
        pep = ids[s]
        for den in ("all", "e01"):
            if den == "e01":
                if not rows or rows[0][1] > tag_e:
                    continue
                rr = [r for r in rows if r[1] <= tag_e]
            else:
                rr = rows
            for N in NS:
                c = cnt[(den, N)]; c[0] += 1
                c[1] += any(hit(r[0], pep) for r in rr[:N])
                c[2] += any(hit(r[0], other) for r in rr[:N])
        if rows and rows[0][1] <= tag_e:
            L = lens.setdefault(rows[0][2], [0, 0]); L[0] += 1; L[1] += hit(rows[0][0], pep)
    feat_rows = 0
    cpath = os.path.join(tdir, "tags.census.tsv.gz")
    if feat_dir and os.path.exists(cpath):
        op = os.path.join(feat_dir, f"{run}.tsv.gz")
        with gzip.open(cpath, "rt") as f, gzip.open(op + ".tmp", "wt") as o:
            h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
            miss = [c for c in FEAT if c not in ix]
            if miss:
                raise SystemExit(f"{run}: census lacks {miss}")
            o.write("run\tscan\tidentified\t" + "\t".join(FEAT) + "\tmax_len_gapless\tn_rows_e01\n")
            for line in f:
                c = line.rstrip("\n").split("\t")
                m = re.search(r"scan=(\d+)", c[ix["spectrum"]])
                if not m:
                    continue
                s = int(m.group(1))
                if keep is not None and s not in keep:
                    continue
                rows = tags.get(s, [])
                mlg = max((r[2] for r in rows if not r[3]), default=0)
                ne = sum(1 for r in rows if r[1] <= tag_e)
                o.write(f"{run}\t{s}\t{int(s in ids)}\t" + "\t".join(c[ix[x]] for x in FEAT) + f"\t{mlg}\t{ne}\n")
                feat_rows += 1
        os.replace(op + ".tmp", op)
    rec = json.load(open(os.path.join(tdir, "record.json")))
    ms2 = ""
    for line in open(os.path.join(tdir, "qc.tsv")):
        c = line.rstrip("\n").split("\t")
        if len(c) > 2 and c[0] == "qc" and c[1] == "count_ms2":
            ms2 = int(c[2])
    return dict(run=run, arm=arm, n_id=len(ids), cnt={f"{a}|{b}": v for (a, b), v in cnt.items()}, lens=lens,
                feat_rows=feat_rows, wall_s=rec["wall_s"], user_s=rec.get("user_s", ""), sys_s=rec.get("sys_s", ""),
                stage_s=rec.get("stage_s", ""), staged_via=rec.get("staged_via", ""), threads=rec.get("threads", ""),
                size=rec.get("size", ""), ms2=ms2, rss=round(rec["peak_rss_kb"] / 1024), host=rec["host"],
                started=rec.get("started", ""), ver=rec["fastag_version"].splitlines()[0])


def evaluate(tasks, bm, ev, out, here):
    bench = sys.modules["__main__"]
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    psm_q = float(ev.get("psm_q", 0.01)); tag_e = float(ev.get("tag_e", 0.01))
    fdir = os.path.join(out, "features"); os.makedirs(fdir, exist_ok=True)
    jobs = []
    for t in sorted(tasks, key=lambda t: (t["params_name"], t["stem"])):
        tr = man.get(f"{ev.get('truth_prefix', 'tabb-pepxml/')}{t['stem']}.psms.tsv.gz")
        if not tr:
            raise SystemExit(f"{t['stem']}: no Tabb PSM table in the manifest")
        jobs.append((t["stem"], t["params_name"], t["out"], tr["path"], psm_q, tag_e,
                     fdir if t["params_name"] == ev.get("features_arm", "census") else None, ev.get("scan_analyzer")))
    import importlib   # the harness loads this file by path; Pool needs the importable module's function
    worker = importlib.import_module("tagyield_topn").one
    with Pool(int(ev.get("procs", 48))) as p:
        res = list(p.imap_unordered(worker, jobs, chunksize=4))
    res.sort(key=lambda r: (r["arm"], r["run"]))
    arms = sorted({r["arm"] for r in res})
    with open(os.path.join(out, "topn.tsv"), "w") as f:
        f.write("arm\tdenominator\tN\truns\tspectra\tagree\tchance\n")
        for a in arms:
            rs = [r for r in res if r["arm"] == a]
            for den in ("all", "e01"):
                for N in NS:
                    d = sum(r["cnt"][f"{den}|{N}"][0] for r in rs); g = sum(r["cnt"][f"{den}|{N}"][1] for r in rs)
                    c = sum(r["cnt"][f"{den}|{N}"][2] for r in rs)
                    f.write(f"{a}\t{den}\t{N}\t{len(rs)}\t{d}\t{g / d if d else float('nan'):.4f}\t"
                            f"{c / d if d else float('nan'):.4f}\n")
    with open(os.path.join(out, "topn_per_run.tsv"), "w") as f:
        cols = [f"{den}_{w}{N}" for den in ("all", "e01") for N in NS for w in ("agree", "chance")]
        f.write("arm\trun\tidentified\t" + "\t".join(cols) + "\n")
        for r in res:
            v = []
            for den in ("all", "e01"):
                for N in NS:
                    d, g, c = r["cnt"][f"{den}|{N}"]
                    v += [f"{g / d:.4f}" if d else "NA", f"{c / d:.4f}" if d else "NA"]
            f.write(f"{r['arm']}\t{r['run']}\t{r['n_id']}\t" + "\t".join(v) + "\n")
    with open(os.path.join(out, "best_len.tsv"), "w") as f:
        f.write("arm\tbest_tag_length\tidentified_tagged\tagree_either\n")
        for a in arms:
            L = {}
            for r in res:
                if r["arm"] == a:
                    for k, (n, g) in r["lens"].items():
                        x = L.setdefault(int(k), [0, 0]); x[0] += n; x[1] += g
            for k, (n, g) in sorted(L.items()):
                f.write(f"{a}\t{k}\t{n}\t{g / n:.4f}\n")
    feats = sorted(os.listdir(fdir))
    if feats:
        with open(os.path.join(out, "features.tsv.gz"), "wb") as o:
            for i, fn in enumerate(feats):   # gzip members concatenate; keep one header
                with gzip.open(os.path.join(fdir, fn), "rb") as fh:
                    data = fh.read()
                if i:
                    data = data.split(b"\n", 1)[1]
                o.write(gzip.compress(data, 6))
    for fn in feats:
        os.unlink(os.path.join(fdir, fn))
    os.rmdir(fdir)
    with open(os.path.join(out, "timing.tsv"), "w") as f:
        # FASTag process only (wall, user+sys CPU, peak RSS); staging (copy from Ceph to node-local scratch) apart
        f.write("arm\trun\thost\tthreads\tfastag_version\tstarted\tinput_bytes\tms2\twall_s\tuser_s\tsys_s\tcpu_s\t"
                "peak_rss_mb\tspectra_per_s\tstage_s\tstaged_via\n")
        for r in res:
            cpu = (r["user_s"] or 0) + (r["sys_s"] or 0)
            sps = f"{r['ms2'] / r['wall_s']:.0f}" if r["ms2"] != "" and r["wall_s"] else "NA"
            f.write(f"{r['arm']}\t{r['run']}\t{r['host']}\t{r['threads']}\t{r['ver']}\t{r['started']}\t{r['size']}\t"
                    f"{r['ms2']}\t{r['wall_s']}\t{r['user_s']}\t{r['sys_s']}\t{cpu:.2f}\t{r['rss']}\t{sps}\t"
                    f"{r['stage_s']}\t{r['staged_via']}\n")
