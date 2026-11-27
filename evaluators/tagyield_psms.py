"""Tag yield vs PSMs (PXD000561, Pandey draft human proteome): FASTag tags against D. Tabb's MSFragger PSMs.

Truth: per run `tabb-pepxml/<run>.psms.tsv.gz` (manifest role truth-tabb; tools/tabb_pepxml.py from Dave's
MSFragger 4.4.1 pepXMLs). A spectrum is identified when its top MSFragger hit is a target with per-RAW
target-decoy q <= evaluate.psm_q (default 0.01) on the expect value (the raw pepXML has no FDR of its own).
FASTag: per task `tags.top.tsv.gz` (first 5 rows per spectrum of the default tags.tsv, i.e. the 5 best by E) and
qc.tsv (count_ms2, tag_yield). A spectrum is tagged when its best tag has E <= evaluate.tag_e (default 0.01, the
QC tag_yield rule). Join on the Thermo scan number of the native id.

Agreement (identified and tagged spectra): the best tag, I/L folded (FASTag writes I as L), occurs in the PSM
peptide as written (`fwd`) or reversed (`either`; a tag read off b ions is written reversed); `any5`: any of
the top-5 rows with E <= tag_e matches either way. `chance_either`: the best tag against the peptide of another
identified spectrum of the same run (pairs shifted by half the list), the rate a random peptide would give.
Same test for tagged spectra whose top hit is not identified: `agree_lowq_target` (target, q above the cut) and
`agree_decoy` (decoy top hit; the floor for a wrong peptide of matching mass).
AUC: identified vs unidentified MS2 ranked by -log10(best E) (untagged spectra ranked last, ties shared).

Writes per_run.tsv, per_tissue.tsv (sums over the runs of one stage_tissue), by_length.tsv (best-tag length x
agreement), summary.txt (pooled numbers + Spearman of tag_yield vs psms and vs id_rate over runs),
truth.tsv (truth file checksums) and timing.tsv.
"""
import csv, gzip, json, math, os, re, sys

NAME = re.compile(r"^(Adult|Fetal)_(.+?)_(bRP|Gel)_(Velos|Elite)_(\d+)_f(\d+)$")


def qc_values(path):
    v = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        if r["section"] == "qc":
            v[r["key"]] = r["value"]
    return v


def read_tags(path, tag_e):
    """scan -> (best tag, best E, length, gapped, [tags with E <= tag_e among the top rows])"""
    out = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            m = re.search(r"scan=(\d+)", c[0])
            if not m:
                continue
            s = int(m.group(1)); e = float(c[ix["evalue"]]); tag = c[ix["tag"]]
            if s not in out:
                out[s] = [tag, e, int(c[ix["length"]]), c[ix["gapped"]] == "1", []]
            if e <= tag_e:
                out[s][4].append(tag)
    return out


def read_psms(path, psm_q):
    """identified scans -> peptide; other top hits: scan -> (peptide, decoy)"""
    ids, low, n = {}, {}, 0
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            n += 1; pep = r["peptide"].upper().replace("I", "L")
            if r["decoy"] == "0" and float(r["q"]) <= psm_q:
                ids[int(r["scan"])] = pep
            else:
                low[int(r["scan"])] = (pep, r["decoy"] == "1")
    return ids, low, n


def clean(tag):
    return re.sub(r"[^A-Z]", "", tag.upper()).replace("I", "L")


def hit(tag, pep):
    t = clean(tag)
    return bool(t) and t in pep, bool(t) and (t in pep or t[::-1] in pep)


def auc(pos, neg):
    """Mann-Whitney AUC of score lists (higher = more identifiable), ties count half."""
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank, i, rs = 1, 0, 0.0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        r = (rank + rank + (j - i) - 1) / 2
        rs += r * sum(1 for k in range(i, j) if allv[k][1])
        rank += j - i; i = j
    P, N = len(pos), len(neg)
    return (rs - P * (P + 1) / 2) / (P * N) if P and N else float("nan")


def spearman(x, y):
    def ranks(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j < len(o) and v[o[j]] == v[o[i]]:
                j += 1
            for k in range(i, j):
                r[o[k]] = (i + j - 1) / 2
            i = j
        return r
    if len(x) < 3:
        return float("nan")
    a, b = ranks(x), ranks(y); ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
    return num / den if den else float("nan")


def med(v):
    v = sorted(x for x in v if x == x)
    return v[len(v) // 2] if v else float("nan")


def frac(a, b):
    return f"{a / b:.4f}" if b else "NA"


def evaluate(tasks, bm, ev, out, here):
    bench = sys.modules["__main__"]
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    psm_q = float(ev.get("psm_q", 0.01)); tag_e = float(ev.get("tag_e", 0.01))
    rows, timing, truth, bylen = [], [], [], {}
    for t in sorted(tasks, key=lambda t: t["stem"]):
        run = t["stem"]; tr = man.get(f"tabb-pepxml/{run}.psms.tsv.gz")
        if not tr:
            raise SystemExit(f"{run}: no Tabb PSM table in the manifest (excluded RAW?)")
        truth.append((run, tr["checksum"]))
        ids, low, queries = read_psms(tr["path"], psm_q)
        tags = read_tags(os.path.join(t["out"], "tags.top.tsv.gz"), tag_e)
        qc = qc_values(os.path.join(t["out"], "qc.tsv"))
        ms2 = int(qc["count_ms2"])
        tagged = {s for s, v in tags.items() if v[1] <= tag_e}
        id_tag = [s for s in ids if s in tagged]
        n_id = len(ids); n_un = ms2 - n_id
        fwd = eith = any5 = 0
        for s in id_tag:
            b = tags[s]; f_, e_ = hit(b[0], ids[s]); fwd += f_; eith += e_
            any5 += any(hit(x, ids[s])[1] for x in b[4])
            L = bylen.setdefault(b[2], [0, 0]); L[0] += 1; L[1] += e_
        lt = [s for s, v in low.items() if s in tagged and not v[1]]; ld = [s for s, v in low.items() if s in tagged and v[1]]
        low_t = sum(hit(tags[s][0], low[s][0])[1] for s in lt); low_d = sum(hit(tags[s][0], low[s][0])[1] for s in ld)
        scans = sorted(id_tag); k = len(scans) // 2
        chance = sum(hit(tags[s][0], ids[scans[(i + k) % len(scans)]])[1] for i, s in enumerate(scans)) if len(scans) > 1 else 0
        score = lambda s: -math.log10(max(tags[s][1], 1e-300)) if s in tags else -1e9
        pos = [score(s) for s in ids]
        neg = [score(s) for s in tags if s not in ids] + [-1e9] * max(0, n_un - sum(1 for s in tags if s not in ids))
        m = NAME.match(run)
        stage, tissue, frac_m, inst, sample, fr = m.groups() if m else ("?", run, "?", "?", "?", "?")
        rows.append(dict(run=run, stage=stage, tissue=tissue, fractionation=frac_m, instrument=inst, sample=sample,
                         fraction=fr, ms2=ms2, psm_queries=queries, identified=n_id, id_rate=frac(n_id, ms2),
                         tag_yield_qc=qc.get("tag_yield", "NA"), tagged=len(tagged),
                         identified_tagged=len(id_tag), yield_identified=frac(len(id_tag), n_id),
                         yield_unidentified=frac(len(tagged) - len(id_tag), n_un),
                         identified_no_tag_row=sum(1 for s in ids if s not in tags),
                         agree_fwd=frac(fwd, len(id_tag)), agree_either=frac(eith, len(id_tag)),
                         agree_any5=frac(any5, len(id_tag)), chance_either=frac(chance, len(scans)),
                         lowq_target_tagged=len(lt), agree_lowq_target=frac(low_t, len(lt)),
                         decoy_tagged=len(ld), agree_decoy=frac(low_d, len(ld)),
                         auc_best_e=f"{auc(pos, neg):.4f}",
                         _n=dict(tagged_un=len(tagged) - len(id_tag), un=n_un, fwd=fwd, eith=eith, any5=any5, chance=chance,
                                 lt=len(lt), low_t=low_t, ld=len(ld), low_d=low_d)))
        rec = json.load(open(os.path.join(t["out"], "record.json")))
        timing.append(dict(run=run, wall_s=rec["wall_s"], peak_rss_mb=round(rec["peak_rss_kb"] / 1024), host=rec["host"],
                           fastag_version=rec["fastag_version"].splitlines()[0]))
    cols = [c for c in rows[0] if not c.startswith("_")]
    with open(os.path.join(out, "per_run.tsv"), "w") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", extrasaction="ignore", lineterminator="\n"); w.writeheader(); w.writerows(rows)

    def pool(rs):
        S = lambda k: sum(r[k] for r in rs); N = lambda k: sum(r["_n"][k] for r in rs)
        it = S("identified_tagged")
        return dict(runs=len(rs), ms2=S("ms2"), identified=S("identified"), id_rate=frac(S("identified"), S("ms2")),
                    yield_identified=frac(it, S("identified")), yield_unidentified=frac(N("tagged_un"), N("un")),
                    agree_fwd=frac(N("fwd"), it), agree_either=frac(N("eith"), it), agree_any5=frac(N("any5"), it),
                    chance_either=frac(N("chance"), it), agree_lowq_target=frac(N("low_t"), N("lt")),
                    agree_decoy=frac(N("low_d"), N("ld")))
    groups = {}
    for r in rows:
        groups.setdefault(f"{r['stage']}_{r['tissue']}", []).append(r)
    with open(os.path.join(out, "per_tissue.tsv"), "w") as f:
        keys = list(pool(rows))
        f.write("tissue\t" + "\t".join(keys) + "\n")
        for g, rs in sorted(groups.items()):
            p = pool(rs); f.write(g + "\t" + "\t".join(str(p[k]) for k in keys) + "\n")
    with open(os.path.join(out, "by_length.tsv"), "w") as f:
        f.write("best_tag_length\tidentified_tagged\tagree_either\n")
        for L, (n, a) in sorted(bylen.items()):
            f.write(f"{L}\t{n}\t{frac(a, n)}\n")
    P = pool(rows)
    ok = [r for r in rows if r["tag_yield_qc"] != "NA" and r["ms2"]]
    ty = [float(r["tag_yield_qc"]) for r in ok]; ps = [r["identified"] for r in ok]; ir = [r["identified"] / r["ms2"] for r in ok]
    with open(os.path.join(out, "summary.txt"), "w") as f:
        f.write(f"identified: MSFragger 4.4.1 top hit, target, per-RAW target-decoy q <= {psm_q} on expect\n"
                f"tagged: best FASTag tag E <= {tag_e}; {', '.join(sorted({x['fastag_version'] for x in timing}))}\n")
        for k, v in P.items():
            f.write(f"{k}\t{v}\n")
        f.write(f"spearman(tag_yield_qc, identified)\t{spearman(ty, ps):.3f}\n"
                f"spearman(tag_yield_qc, id_rate)\t{spearman(ty, ir):.3f}\n"
                f"median auc_best_e\t{med([float(r['auc_best_e']) for r in rows]):.4f}\n")
    with open(os.path.join(out, "truth.tsv"), "w") as f:
        f.write("run\tpsms_checksum\n"); f.writelines(f"{a}\t{b}\n" for a, b in truth)
    with open(os.path.join(out, "timing.tsv"), "w") as f:
        w = csv.DictWriter(f, list(timing[0]), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(timing)
