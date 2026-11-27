#!/usr/bin/env python3
"""Broccoli re-placement database (PXD069532): item5 plant set with BRAOL swapped for the var. italica protein calls.

    build_gwh_db.py PLANT_FASTA GWH_PROTEIN_FAA[.gz] OUT_FASTA

PLANT_FASTA = item5 plant.fasta (BRAOL UP000032141 + DAUCS UP000077755 + BRAOT taxon 36774 + 118 contam_).
GWH = GWHBKLA00000000.Protein.faa (NGDC Genome Warehouse assembly 26384, B. oleracea var. italica, 59,398
protein calls). Output = GWH (accession <GWHP id>_BRAIT, so the mnemonic after the last '_' names the source)
+ DAUCS + BRAOT + contaminants + an equal-size peptide-level shuffled control of every non-contaminant target,
built exactly like item5 02_build_dbs.py (tryptic peptide keeps its C-terminal K/R and composition, residues
before it permuted, seed 69532, accession shuffled_<acc>). Terminal '*' of the GWH calls is removed.
"""
import gzip, random, sys

plant, gwh, out = sys.argv[1:4]


def read(fn):
    op = gzip.open if fn.endswith(".gz") else open
    h, s = None, []
    with op(fn, "rt") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith(">"):
                if h is not None:
                    yield h, "".join(s)
                h, s = line[1:], []
            else:
                s.append(line.strip())
    if h is not None:
        yield h, "".join(s)


def shuffle_seq(seq, rng):   # verbatim logic of item5 02_build_dbs.py
    o, pep = [], []
    for c in seq:
        pep.append(c)
        if c in "KR":
            body = pep[:-1]; rng.shuffle(body); o += body + [pep[-1]]; pep = []
    body = pep; rng.shuffle(body); o += body
    return "".join(o)


G = []
for h, s in read(gwh):
    f = h.split("\t"); acc = f[0].split()[0]
    kv = dict(x.split("=", 1) for x in f[1:] if "=" in x)
    G.append((f"{acc}_BRAIT {kv.get('OriID', '')} OS=Brassica oleracea var. italica GWHBKLA00000000 "
              f"{kv.get('OriSeqID', '')}", s.rstrip("*")))
P = [(h, s) for h, s in read(plant) if not h.split()[0].endswith("_BRAOL")]
T = G + [(h, s) for h, s in P if not h.startswith("contam_")]
C = [(h, s) for h, s in P if h.startswith("contam_")]
rng = random.Random(69532)
S = []
for h, s in T:
    acc, rest = (h.split(" ", 1) + [""])[:2]
    S.append(("shuffled_" + acc + " SHUFFLED " + rest, shuffle_seq(s, rng)))
n = r = 0
with open(out, "w") as o:
    for h, s in G + [x for x in P if not x[0].startswith("contam_")] + C + S:
        o.write(">" + h + "\n")
        for i in range(0, len(s), 60):
            o.write(s[i:i + 60] + "\n")
        n += 1; r += len(s)
print(out, n, "proteins", r, "residues;", len(G), "GWH,", len(T) - len(G), "DAUCS+BRAOT,", len(C), "contam,", len(S), "shuffled")
