#!/usr/bin/env python3
"""Two-step comparator database (PREREG-shortlist.md section 2/4, item7 heldout.sh step 5, logic unchanged):
the proteins with a target PSM at Sage protein_q <= 0.05 in the per-run full-database search, written in the order
and with the lines of the full FASTA.

    twostep_db.py RESULTS_SAGE_TSV FULL_FASTA OUT_FASTA [MAX_PROTEIN_Q=0.05]
"""
import csv, sys

res, fa, out = sys.argv[1:4]
qmax = float(sys.argv[4]) if len(sys.argv) > 4 else 0.05
csv.field_size_limit(10 ** 9)
keep = set()
for row in csv.DictReader(open(res), delimiter="\t"):
    if row["label"] == "1" and float(row["protein_q"]) <= qmax:
        keep.update(row["proteins"].split(";"))
w = False; n = 0
with open(out, "w") as o:
    for line in open(fa):
        if line.startswith(">"):
            w = line[1:].split()[0] in keep
            n += w
        if w:
            o.write(line)
print(f"{len(keep)} accessions with a target PSM at protein_q <= {qmax}; {n} written to {out}")
