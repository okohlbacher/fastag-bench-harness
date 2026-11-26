#!/usr/bin/env python3
"""Condition effect per shift: Kruskal-Wallis H over the 6 antigen-retrieval conditions (per-run values per 1000
sampled spectra), permutation p (10,000 label shuffles, seed 1), Benjamini-Hochberg across shifts. Exploratory.

    ffpe_stats.py <results dir>   (reads conditions_runs.tsv, writes condition_tests.tsv)
"""
import collections, csv, random, sys

R = sys.argv[1]
data = collections.defaultdict(list)
for r in csv.DictReader(open(f"{R}/conditions_runs.tsv"), delimiter="\t"):
    data[r["shift"]].append((r["condition"], float(r["per_1000"])))


def kw(groups):
    vals = sorted((v, i) for i, g in enumerate(groups) for v in g)
    ranks, j = {}, 0
    while j < len(vals):
        k = j
        while k + 1 < len(vals) and vals[k + 1][0] == vals[j][0]:
            k += 1
        for t in range(j, k + 1):
            ranks[t] = (j + k) / 2 + 1
        j = k + 1
    n = len(vals)
    rs = collections.defaultdict(float)
    for t, (v, i) in enumerate(vals):
        rs[i] += ranks[t]
    return 12 / (n * (n + 1)) * sum(rs[i] ** 2 / len(g) for i, g in enumerate(groups)) - 3 * (n + 1)


rows = []
rng = random.Random(1)
for shift, xs in data.items():
    conds = sorted({c for c, _ in xs})
    labels = [c for c, _ in xs]; vals = [v for _, v in xs]
    groups = lambda lab: [[v for l, v in zip(lab, vals) if l == c] for c in conds]
    h = kw(groups(labels))
    ge = 0
    for _ in range(10000):
        lab = labels[:]; rng.shuffle(lab)
        ge += kw(groups(lab)) >= h - 1e-12
    p = (ge + 1) / 10001
    means = {c: sum(v for l, v in zip(labels, vals) if l == c) / labels.count(c) for c in conds}
    hi, lo = max(means, key=means.get), min(means, key=means.get)
    rows.append([shift, round(h, 2), p, hi, round(means[hi], 2), lo, round(means[lo], 2)])
rows.sort(key=lambda r: r[2])
m = len(rows)
q, prev = [0] * m, 1.0
for i in range(m - 1, -1, -1):
    prev = min(prev, rows[i][2] * m / (i + 1)); q[i] = prev
with open(f"{R}/condition_tests.tsv", "w") as f:
    f.write("shift\tH\tp_perm\tq_BH\thighest\tmean_hi\tlowest\tmean_lo\n")
    for r, qq in zip(rows, q):
        f.write("\t".join(map(str, r[:3] + [round(qq, 4)] + r[3:])) + "\n")
        print(f"{r[0]:40s} H={r[1]:6.2f} p={r[2]:.4f} q={qq:.4f}  high {r[3]} {r[4]}  low {r[5]} {r[6]}")
