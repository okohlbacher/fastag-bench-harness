"""Patient split of the CPTAC (PXD001945) runs for the gaps-da comparison (2026-11-28).

    python3 -I tools/gaps_da_split.py

Patient = the TCGA participant (first 12 characters, e.g. TCGA-A6-3807); 90 patients, 95 samples, 1,425 runs.
Patients are ordered by sha256("gaps-da-2026-11-28:" + patient); the first round(0.2 * 90) = 18 are development,
the other 72 held out. Writes benchmarks/inputs/gapsda-cptac-{dev,heldout}.tsv (column file) and
gapsda-cptac-split.tsv (patient, set, runs).
"""
import hashlib, os

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
inp = os.path.join(here, "benchmarks", "inputs")
runs = [l.strip() for l in open(os.path.join(inp, "tagyield-cptac-all.tsv")) if l.strip()][1:]
pat = {}
for r in runs:
    pat.setdefault(r[:12], []).append(r)
order = sorted(pat, key=lambda p: hashlib.sha256(f"gaps-da-2026-11-28:{p}".encode()).hexdigest())
n_dev = round(0.2 * len(order))
dev = set(order[:n_dev])
for name, keep in (("dev", True), ("heldout", False)):
    with open(os.path.join(inp, f"gapsda-cptac-{name}.tsv"), "w") as f:
        f.write("file\n")
        for r in runs:
            if (r[:12] in dev) == keep:
                f.write(r + "\n")
with open(os.path.join(inp, "gapsda-cptac-split.tsv"), "w") as f:
    f.write("patient\tset\truns\n")
    for p in sorted(pat):
        f.write(f"{p}\t{'dev' if p in dev else 'heldout'}\t{len(pat[p])}\n")
print(f"{len(order)} patients: {n_dev} dev ({sum(len(pat[p]) for p in dev)} runs), "
      f"{len(order) - n_dev} held out ({sum(len(pat[p]) for p in order[n_dev:])} runs)")
