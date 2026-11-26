"""Held-out scoring for PREREG-shortlist.md (frozen 2026-11-20). Run once.

Inputs under /scratch/kohlbach/meta/heldout/: fullrun/<run>/ (reference: full DB per run), red/<run>/ (FASTag
reduced DB), twostep/<run>/ (two-step comparator), fastag/<run>/ (FASTag outputs: reduced.fasta, time.txt),
twostep/<run>/db.fasta. Writes results/ and prints the endpoint table and the verdict.

E1  pooled over a matrix's held-out runs: sum |F & R| / sum |F|, F/R = target non-entrapment peptides at 1 % peptide
    FDR (Sage peptide_q) of the reference / reduced search of the same run. 95 % CI: bootstrap over samples
    (2000 resamples, seed 1); M3 (one sample): over its replicate runs, reported, not gating.
E2  E1 restricted to peptides whose first listed protein has the spike prefix (BTH_, CHR_, Ecoli, RL3841,
    Tthermophilus), pooled per matrix.
E3  proteins in -fasta_out / proteins in the full DB, mean over runs; residues likewise.
E4  entrapment PSMs (every listed protein ENTRAP_) per million entrapment residues searched, full vs reduced.
Pass: E1 lower CI >= 0.95 in M1 and M2; E2 >= 0.90 for every spike organism in M1 and M2; E3 <= 0.25 in M1.
"""
import csv, glob, json, os, random, sys
import pandas as pd

R = sys.argv[1] if len(sys.argv) > 1 else "/scratch/kohlbach/meta/heldout"
SPIKES = ["BTH", "CHR", "Ecoli", "RL3841", "Tthermophilus"]
ent = lambda s: all(p.startswith("ENTRAP_") for p in s.split(";"))


def psms(path):
    t = pd.read_csv(path, sep="\t", usecols=["peptide", "proteins", "label", "peptide_q"])
    return t[(t.label == 1) & (t.peptide_q <= 0.01)]


def fasta_stats(path):
    n = res = ent_res = 0
    cur_ent = False
    for line in open(path):
        if line.startswith(">"):
            n += 1
            cur_ent = line[1:].startswith("ENTRAP_")
        else:
            k = len(line.strip())
            res += k
            ent_res += k if cur_ent else 0
    return n, res, ent_res


def secs(path):
    try:
        return float(open(path).read().split()[-2])
    except (OSError, ValueError, IndexError):
        return float("nan")


SPLIT = sys.argv[2] if len(sys.argv) > 2 else "heldout"     # "dev": dry check of the scorer on dev runs only
META = "/scratch/kohlbach/meta"
splits = {r["file"][:-4]: r for r in csv.DictReader(open(f"{META}/splits.tsv"), delimiter="\t")}
runs = sorted(r for r, s in splits.items() if s["split"] == SPLIT and s["group"] != "isolate")
full_db = {}
rows, pep = [], {}
for run in runs:
    g, smp = splits[run]["group"], splits[run]["sample"]
    if g not in full_db:
        full_db[g] = fasta_stats(f"{META}/db/{g}_full.fasta")
    F, Rd = psms(f"{R}/fullrun/{run}/results.sage.tsv"), psms(f"{R}/red/{run}/results.sage.tsv")
    T = psms(f"{R}/twostep/{run}/results.sage.tsv")
    fset = {p for p, pr in zip(F.peptide, F.proteins) if not ent(pr)}
    first = {p: pr.split(";")[0] for p, pr in zip(F.peptide, F.proteins)}
    rset = {p for p, pr in zip(Rd.peptide, Rd.proteins) if not ent(pr)}
    tset = {p for p, pr in zip(T.peptide, T.proteins) if not ent(pr)}
    rn, rres, rent = fasta_stats(f"{R}/fastag/{run}/reduced.fasta")
    tn, tres, tent = fasta_stats(f"{R}/twostep/{run}/db.fasta")
    fn, fres, fent = full_db[g]
    row = dict(run=run, group=g, sample=smp, ref=len(fset), hit=len(fset & rset), only_red=len(rset - fset),
               hit_twostep=len(fset & tset), E3=rn / fn, E3_res=rres / fres, E3_twostep=tn / fn,
               ent_full=int(F.proteins.map(ent).sum()), ent_red=int(Rd.proteins.map(ent).sum()),
               ent_res_full=fent, ent_res_red=rent,
               t_fastag=secs(f"{R}/fastag/{run}/time.txt"), t_red=secs(f"{R}/red/{run}/time.txt"),
               t_full=secs(f"{R}/fullrun/{run}/time.txt"), t_twostep=secs(f"{R}/twostep/{run}/time.txt"))
    for sp in SPIKES:
        s = {p for p in fset if first[p].startswith(sp)}
        row[f"ref_{sp}"], row[f"hit_{sp}"] = len(s), len(s & rset)
    rows.append(row)
df = pd.DataFrame(rows)
os.makedirs(f"{R}/results", exist_ok=True)
df.to_csv(f"{R}/results/heldout_runs.tsv", sep="\t", index=False)


def boot(sub, unit):
    rng = random.Random(1)
    groups = [g for _, g in sub.groupby(unit)]
    vals = []
    for _ in range(2000):
        pick = [groups[rng.randrange(len(groups))] for _ in groups]
        h = sum(x.hit.sum() for x in pick); n = sum(x.ref.sum() for x in pick)
        vals.append(h / n)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


out = {}
for g, sub in df.groupby("group"):
    unit = "sample" if sub["sample"].nunique() > 1 else "run"
    lo, hi = boot(sub, unit)
    e = dict(n_runs=len(sub), n_samples=int(sub["sample"].nunique()), bootstrap_unit=unit,
             E1=sub.hit.sum() / sub.ref.sum(), E1_lo=lo, E1_hi=hi,
             E1_twostep=sub.hit_twostep.sum() / sub.ref.sum(),
             E3=sub.E3.mean(), E3_res=sub.E3_res.mean(), E3_twostep=sub.E3_twostep.mean(),
             E4_full=sub.ent_full.sum() / (sub.ent_res_full.sum() / 1e6), E4_red=sub.ent_red.sum() / max(sub.ent_res_red.sum() / 1e6, 1e-9),
             only_red_per_run=sub.only_red.mean(),
             t_fastag_plus_red=(sub.t_fastag + sub.t_red).mean(), t_full=sub.t_full.mean(), t_twostep=sub.t_twostep.mean())
    for sp in SPIKES:
        n = sub[f"ref_{sp}"].sum()
        e[f"E2_{sp}"] = sub[f"hit_{sp}"].sum() / n if n else float("nan")
    out[g] = e
json.dump(out, open(f"{R}/results/heldout_summary.json", "w"), indent=1, default=float)

gate = {"E1 (lower CI >= 0.95, M1 and M2)": bool(all(out[g]["E1_lo"] >= 0.95 for g in ("M1", "M2"))),
        "E2 (>= 0.90 every spike, M1 and M2)": bool(all(out[g][f"E2_{sp}"] >= 0.90 for g in ("M1", "M2") for sp in SPIKES)),
        "E3 (<= 0.25 proteins, M1)": bool(out["M1"]["E3"] <= 0.25)}
pd.set_option("display.width", 250)
print(pd.DataFrame(out).T.round(4).to_string())
for k, v in gate.items():
    print(f"{k}: {'PASS' if v else 'FAIL'}")
print("VERDICT:", "PASS" if all(gate.values()) else "FAIL")
json.dump({"gate": gate, "verdict": all(gate.values())}, open(f"{R}/results/heldout_verdict.json", "w"), indent=1)
