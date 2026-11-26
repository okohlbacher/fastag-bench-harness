#!/usr/bin/env python3
"""Aggregate the FASTag mass-shift survey of the PXD040281 Bulk runs (FFPE tonsil, dda-PASEF).

    ffpe_aggregate.py <out dir with SA_xx/> <Metadata_Glycerol_Nordmann_et_al.csv> <result dir>

Writes runs.tsv (per-run counts), shifts.tsv (shifts merged across runs: delta rows within 8 mDa clustered),
conditions.tsv (selected shifts per 1000 sampled spectra, mean and SD per condition) and prints summaries.
Standard library only.
"""
import collections, csv, glob, math, os, re, statistics as st, sys

out, meta, res = sys.argv[1:4]
os.makedirs(res, exist_ok=True)
cond = {}
for r in csv.DictReader(open(meta, encoding="utf-8-sig")):
    m = re.search(r"_SA_(\d+)_", r["Raw_File_Names"])
    if m and r["Experiment"].startswith("Bulk"):
        cond[f"SA_{m.group(1)}"] = r["Condition"]

runs, rows = {}, []
for d in sorted(glob.glob(os.path.join(out, "SA_*"))):
    sa = os.path.basename(d)
    if not os.path.exists(os.path.join(d, "counts.tsv")) or open(os.path.join(d, "rc")).read().strip() != "0":
        continue
    c = dict(l.rstrip("\n").split("\t") for l in open(os.path.join(d, "counts.tsv")) if "\t" in l)
    runs[sa] = c
    for r in csv.DictReader(open(os.path.join(d, "delta.tsv")), delimiter="\t"):
        r["run"] = sa
        rows.append(r)
with open(os.path.join(res, "runs.tsv"), "w") as f:
    keys = ["ms2_read", "ms2_tagged", "ms2_placed", "samples", "samples_exact", "samples_gap_region", "gap_fragment_localized",
            "gap_sequence_constrained", "gap_ambiguous", "gap_unlocalized", "samples_charge_assumed"]
    f.write("run\tcondition\t" + "\t".join(keys) + "\n")
    for sa, c in runs.items():
        f.write(f"{sa}\t{cond.get(sa, '?')}\t" + "\t".join(c.get(k, "") for k in keys) + "\n")

# cluster delta rows across runs: sorted by delta, a new cluster starts after a gap > 8 mDa
rows.sort(key=lambda r: float(r["delta"]))
clusters, cur, last = [], [], None
for r in rows:
    d = float(r["delta"])
    if last is not None and d - last > 0.008:
        clusters.append(cur); cur = []
    cur.append(r); last = d
if cur:
    clusters.append(cur)

def merge_counts(field, rs):
    c = collections.Counter()
    for r in rs:
        v = r.get(field, "-")
        if v in ("", "-"):
            continue
        for part in v.split(","):
            if ":" in part:
                k, n = part.rsplit(":", 1)
                try:
                    c[k] += int(n)
                except ValueError:
                    pass
    return c

tab = []
for cl in clusters:
    n = sum(int(r["spectra"]) for r in cl)
    if n < 20:
        continue
    centre = sum(float(r["delta"]) * int(r["spectra"]) for r in cl) / n
    big = max(cl, key=lambda r: int(r["spectra"]))
    loc = sum(int(r["fragment_localized"]) + int(r["sequence_constrained"]) for r in cl)
    res_c = merge_counts("residues", cl)
    cls = merge_counts("class", cl)
    tab.append(dict(delta=round(centre, 4), spectra=n, runs=len({r["run"] for r in cl}),
                    localized=loc, localized_share=round(loc / n, 3),
                    residues=",".join(f"{k}:{v}" for k, v in res_c.most_common(6)),
                    unimod=big.get("unimod", "-")[:160], psimod=big.get("psimod", "-")[:120],
                    cls=",".join(f"{k}:{v}" for k, v in cls.most_common(3)), isobars=big.get("isobars", "-")[:80],
                    per_run={sa: sum(int(r["spectra"]) for r in cl if r["run"] == sa) for sa in runs}))
tab.sort(key=lambda t: -t["spectra"])
with open(os.path.join(res, "shifts.tsv"), "w") as f:
    f.write("delta\tspectra\truns\tlocalized\tlocalized_share\tresidues\tclass\tunimod\tpsimod\tisobars\n")
    for t in tab:
        f.write("\t".join(str(t[k]) for k in ("delta", "spectra", "runs", "localized", "localized_share", "residues",
                                              "cls", "unimod", "psimod", "isobars")) + "\n")

# formaldehyde-related and reference shifts per condition (spectra per 1000 sampled spectra of the run)
TARGETS = [("+12.000 methylene/Schiff base", 12.000), ("+30.011 methylol (CH2O)", 30.0106), ("+24.000 double methylene", 24.000),
           ("+27.995 formyl", 27.9949), ("+14.016 methyl", 14.0157), ("+28.031 dimethyl", 28.0313), ("+26.016 (C2H2)", 26.0157),
           ("+15.995 oxidation", 15.9949), ("+0.984 deamidation", 0.9840), ("-17.027 pyro-Glu (Q)", -17.0265),
           ("-18.011 dehydration / pyro-Glu (E)", -18.0106), ("+57.021 carbamidomethyl (non-C)", 57.0215),
           ("-57.021 carbamidomethyl missing on C", -57.0215), ("+42.011 acetyl", 42.0106), ("+43.006 carbamyl", 43.0058)]
crow, perrun_rows = [], []
for name, m in TARGETS:
    per = {sa: sum(int(r["spectra"]) for r in rows if r["run"] == sa and abs(float(r["delta"]) - m) <= 0.010) for sa in runs}
    loc = sum(int(r["fragment_localized"]) + int(r["sequence_constrained"]) for r in rows if abs(float(r["delta"]) - m) <= 0.010)
    res_c = merge_counts("residues", [r for r in rows if abs(float(r["delta"]) - m) <= 0.010])
    norm = {sa: 1000 * per[sa] / int(runs[sa]["samples"]) for sa in runs}
    bycond = collections.defaultdict(list)
    for sa, v in norm.items():
        bycond[cond.get(sa, "?")].append(v)
    perrun_rows.extend((name, sa, cond.get(sa, "?"), per[sa], int(runs[sa]["samples"]), norm[sa]) for sa in runs)
    crow.append((name, sum(per.values()), loc, res_c, {k: (st.mean(v), st.stdev(v) if len(v) > 1 else 0.0, len(v)) for k, v in sorted(bycond.items())}))
conds = sorted({c for c in cond.values()})
with open(os.path.join(res, "conditions.tsv"), "w") as f:
    f.write("shift\tspectra\tlocalized\ttop_residues\t" + "\t".join(f"{c} (mean±sd per 1000)" for c in conds) + "\n")
    for name, n, loc, res_c, bc in crow:
        f.write(f"{name}\t{n}\t{loc}\t" + ",".join(f"{k}:{v}" for k, v in res_c.most_common(5)) + "\t" +
                "\t".join(f"{bc[c][0]:.2f}±{bc[c][1]:.2f} (n={bc[c][2]})" if c in bc else "-" for c in conds) + "\n")

with open(os.path.join(res, "conditions_runs.tsv"), "w") as f:
    f.write("shift\trun\tcondition\tspectra\tsamples\tper_1000\n")
    for r in perrun_rows:
        f.write("\t".join(map(str, r)) + "\n")

tot = {k: sum(int(c.get(k, 0)) for c in runs.values()) for k in ("ms2_read", "ms2_tagged", "ms2_placed", "samples", "samples_gap_region")}
print(f"runs {len(runs)}; MS2 {tot['ms2_read']:,}; placed {tot['ms2_placed']:,} ({tot['ms2_placed'] / tot['ms2_read']:.1%}); "
      f"samples {tot['samples']:,}; gapped {tot['samples_gap_region']:,}")
print("top shifts (excluding |delta| < 0.02):")
for t in [t for t in tab if abs(t["delta"]) >= 0.02][:25]:
    print(f"  {t['delta']:+9.4f} {t['spectra']:6d} spectra {t['runs']:2d} runs loc {t['localized_share']:.2f} {t['residues'][:60]} | {t['unimod'][:70]}")
print("targets:")
for name, n, loc, res_c, bc in crow:
    print(f"  {name:40s} {n:5d} spectra, localized {loc:4d}; " + "; ".join(f"{c} {bc[c][0]:.2f}±{bc[c][1]:.2f}" for c in conds if c in bc))
