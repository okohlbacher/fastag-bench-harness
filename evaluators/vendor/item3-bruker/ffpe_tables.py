#!/usr/bin/env python3
"""Markdown tables for RESULT-FFPE.md from ffpe_aggregate.py output (runs.tsv, shifts.tsv, conditions.tsv).

    ffpe_tables.py <results dir>
"""
import csv, statistics as st, sys

R = sys.argv[1]
runs = list(csv.DictReader(open(f"{R}/runs.tsv"), delimiter="\t"))
shifts = list(csv.DictReader(open(f"{R}/shifts.tsv"), delimiter="\t"))
conds = list(csv.DictReader(open(f"{R}/conditions.tsv"), delimiter="\t"))

ms2 = sum(int(r["ms2_read"]) for r in runs)
placed = sum(int(r["ms2_placed"]) for r in runs)
samp = sum(int(r["samples"]) for r in runs)
gap = sum(int(r["samples_gap_region"]) for r in runs)
share = [int(r["ms2_placed"]) / int(r["ms2_read"]) for r in runs]
print(f"**Runs:** {len(runs)}; MS2 {ms2:,}; placed {placed:,} ({placed / ms2:.1%}; per run {min(share):.1%}-{max(share):.1%}); "
      f"samples {samp:,}, of which {gap:,} gapped.\n")

print("| Δ mass (Da) | spectra | runs | localized | main sites | FASTag names (Unimod) | class |")
print("|---|---|---|---|---|---|---|")
n = 0
for s in shifts:
    d = float(s["delta"])
    if abs(d) < 0.02:
        continue
    names = (s["unimod"].split(";")[0] if s["unimod"] not in ("", "-") else "—").replace("|", "·")
    sites = ", ".join(x for x in s["residues"].split(",")[:4] if x).replace("|", "·")
    print(f"| {d:+.4f} | {int(s['spectra']):,} | {s['runs']} | {float(s['localized_share']):.0%} | {sites or '—'} | {names} | {s['class'].split(',')[0]} |")
    n += 1
    if n >= 20:
        break

print("\n| Shift | spectra | localized | top sites | " + " | ".join(c.split(" (")[0] for c in list(conds[0].keys())[4:]) + " |")
print("|---|---|---|---|" + "---|" * (len(conds[0]) - 4))
for c in conds:
    vals = [c[k].split(" (")[0] for k in list(c.keys())[4:]]
    top = c["top_residues"].replace("|", "·") or "—"
    print(f"| {c['shift']} | {int(c['spectra']):,} | {c['localized']} | {top} | " + " | ".join(vals) + " |")
