"""Broccoli re-placement (PXD069532): the same FASTag run placed on the item5 UniProt plant set (arm A: BRAOL
UP000032141 + DAUCS + BRAOT + contaminants + shuffled control) and on the same set with BRAOL replaced by the
var. italica protein calls of GWH assembly GWHBKLA00000000 (arm G, tools/build_gwh_db.py; 69.0 M vs 69.1 M
residues). Rules as item5 05_analyze.py: a spectrum counts for a database when a tag with E <= Emax has an exact
placement there (both flanks agree), pooled over its tags; Brassica = BRAOL/BRAIT (GWH)/BRAOT.

Tag E-values do not depend on the database; the evaluator checks that the tag tables of A and G are identical.
Writes per_run_<E>.tsv (per arm and the A/G cross table), summary_<E>.tsv (pooled), gained_<E>.tsv / lost_<E>.tsv
(peptides of spectra Brassica-placed only with G / only with A, with whether the peptide occurs, I/L-folded, in
the other reference), for E in ev.emax (default [0.1, all]).
"""
import collections, csv, os

csv.field_size_limit(10 ** 9)
BRASSICA = {"BRAOL", "BRAIT", "BRAOT"}


def fold(s):
    return s.replace("I", "L")


def read_fa(fn):
    h, s = None, []
    for l in open(fn):
        if l.startswith(">"):
            if h:
                yield h, "".join(s)
            h, s = l[1:].strip(), []
        else:
            s.append(l.strip())
    if h:
        yield h, "".join(s)


def cls(prot):
    if prot.startswith("shuffled_"):
        return "shuf"
    if prot.startswith("contam_"):
        return "contam"
    return prot.split()[0].rsplit("_", 1)[1]


def load(d, arm, emax):
    E = {}
    with open(os.path.join(d, f"{arm}.tags.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            k = (r["spectrum"], r["tag"]); e = float(r["evalue"])
            if e < E.get(k, 1e99):
                E[k] = e
    P = collections.defaultdict(list)   # spectrum -> [(class, protein, peptide, tag)]
    with open(os.path.join(d, f"{arm}.recon.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["nterm_match"] != "1" or r["cterm_match"] != "1":
                continue
            if E.get((r["spectrum"], r["tag"]), 1e99) > emax:
                continue
            P[r["spectrum"]].append((cls(r["protein"]), r["protein"], r["peptide"], r["tag"]))
    return E, P


def arm_stats(E, P, emax):
    tags = {k for k, e in E.items() if e <= emax}
    placed_tags = {(sp, tg) for sp, pl in P.items() for c, _, _, tg in pl if c != "shuf"}
    spectra = {sp for sp, _ in tags}
    c = collections.Counter()
    bras = set()
    for sp, pl in P.items():
        cl = {x[0] for x in pl}
        tgt = cl - {"shuf"}
        if not tgt:
            c["shuffled_only"] += 1; continue
        c["spectra_target"] += 1
        if tgt & BRASSICA:
            c["brassica"] += 1; bras.add(sp)
        elif tgt == {"DAUCS"}:
            c["daucs_only"] += 1
        elif tgt == {"contam"}:
            c["contam_only"] += 1
        else:
            c["other_target"] += 1
    return dict(tags_E=len(tags), tags_placed=len(placed_tags & tags),
                placed_tag_share=round(len(placed_tags & tags) / max(len(tags), 1), 4),
                spectra_E=len(spectra), spectra_target=c["spectra_target"],
                placed_spectrum_share=round(c["spectra_target"] / max(len(spectra), 1), 4),
                brassica=c["brassica"], brassica_share=round(c["brassica"] / max(c["spectra_target"], 1), 4),
                daucs_only=c["daucs_only"], contam_only=c["contam_only"], other_target=c["other_target"],
                shuffled_only=c["shuffled_only"]), bras


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    braol = "#".join(fold(s) for h, s in read_fa(man["plant.fasta"]["path"]) if h.split()[0].endswith("_BRAOL"))
    gwh = "#".join(fold(s) for h, s in read_fa(man["G_gwh_ctrl.fasta"]["path"]) if h.split()[0].endswith("_BRAIT"))
    by = collections.defaultdict(dict)
    for t in tasks:
        by[t["stem"]][t["params_name"]] = t["out"]
    for em in ev.get("emax", [0.1, "all"]):
        emax = 1e98 if em == "all" else float(em)
        rows, pooled = [], collections.Counter()
        gained, lost = collections.defaultdict(lambda: [0, set()]), collections.defaultdict(lambda: [0, set()])
        for run in sorted(by):
            if set(by[run]) < {"A", "G"}:
                raise SystemExit(f"{run}: needs arms A and G, has {sorted(by[run])}")
            EA, PA = load(by[run]["A"], "A", emax); EG, PG = load(by[run]["G"], "G", emax)
            if EA != EG:
                raise SystemExit(f"{run}: tag tables of A and G differ")
            sa, ba = arm_stats(EA, PA, emax); sg, bg = arm_stats(EG, PG, emax)
            best = {}
            for (sp, _), e in EA.items():
                best[sp] = min(e, best.get(sp, 1e99))
            good = {sp for sp, e in best.items() if e <= 0.01}
            tA = {sp for sp, pl in PA.items() if any(x[0] != "shuf" for x in pl)}
            tG = {sp for sp, pl in PG.items() if any(x[0] != "shuf" for x in pl)}
            dA = {sp for sp, pl in PA.items() if {x[0] for x in pl} - {"shuf"} == {"DAUCS"}}
            row = dict(run=run)
            row.update({f"A_{k}": v for k, v in sa.items()}); row.update({f"G_{k}": v for k, v in sg.items()})
            row.update(brassica_both=len(ba & bg), brassica_A_only=len(ba - bg), brassica_G_only=len(bg - ba),
                       well_tagged=len(good), well_unexplained_A=len(good - tA), well_unexplained_G=len(good - tG),
                       well_unexplained_A_placed_by_G=len((good - tA) & tG),
                       well_unexplained_G_placed_by_A=len((good - tG) & tA),
                       daucs_only_A_now_brassica_G=len(dA & bg))
            rows.append(row)
            for k, v in row.items():
                if k != "run" and not k.endswith("share"):
                    pooled[k] += v
            for sps, P, other, acc in ((bg - ba, PG, braol, gained), (ba - bg, PA, gwh, lost)):
                for sp in sps:
                    for c, prot, pep, _ in P[sp]:
                        if c in BRASSICA:
                            acc[fold(pep)][0] += 1; acc[fold(pep)][1].add(prot.split()[0])
        with open(os.path.join(out, f"per_run_{em}.tsv"), "w") as f:
            w = csv.DictWriter(f, list(rows[0]), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
        s = dict(pooled)
        for a in ("A", "G"):
            s[f"{a}_placed_tag_share"] = round(s[f"{a}_tags_placed"] / max(s[f"{a}_tags_E"], 1), 4)
            s[f"{a}_placed_spectrum_share"] = round(s[f"{a}_spectra_target"] / max(s[f"{a}_spectra_E"], 1), 4)
            s[f"{a}_brassica_share"] = round(s[f"{a}_brassica"] / max(s[f"{a}_spectra_target"], 1), 4)
        with open(os.path.join(out, f"summary_{em}.tsv"), "w") as f:
            f.write(f"runs\t{len(rows)}\n" + "".join(f"{k}\t{v}\n" for k, v in sorted(s.items())))
        for fn, acc, other in ((f"gained_{em}.tsv", gained, "in_BRAOL"), (f"lost_{em}.tsv", lost, "in_GWH")):
            ref = braol if other == "in_BRAOL" else gwh
            with open(os.path.join(out, fn), "w") as f:
                f.write(f"peptide\tplacements\tproteins\t{other}\n")
                for pep, (n, prots) in sorted(acc.items(), key=lambda x: (-x[1][0], x[0])):
                    f.write(f"{pep}\t{n}\t{';'.join(sorted(prots)[:5])}\t{int(pep in ref)}\n")
