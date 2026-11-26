#!/usr/bin/env python3
"""Collect the -qc_out reports of the QC showcase into one TSV per run and print totals.

    collect.py <qcfull dir> <out.tsv>
"""
import csv, os, statistics as st, sys
from collections import Counter, defaultdict

root, out = sys.argv[1], sys.argv[2]
timing = {}  # last runs.log line per run (copy s, fastag s, bytes, load)
for log in ("runs.log",):
    for row in csv.reader(open(os.path.join(root, log)), delimiter="\t"):
        if len(row) >= 7 and row[2] == "0":
            timing[(row[0], row[1].rsplit(".", 1)[0])] = (int(row[3]), float(row[4]), float(row[5]), float(row[6]))

def fnum(x):
    try: return float(x)
    except ValueError: return float("nan")

rows = []
for pxd in sorted(os.listdir(os.path.join(root, "out"))):
    d = os.path.join(root, "out", pxd)
    for f in sorted(os.listdir(d)):
        if not f.endswith(".qc.tsv") or not os.path.exists(os.path.join(d, f[:-7] + ".done")):
            continue
        q = {}
        for r in csv.reader(open(os.path.join(d, f)), delimiter="\t"):
            if len(r) >= 4 and r[0] == "qc":
                q[r[1]] = (r[2], r[3])
        run = f[:-7]
        ms2 = int(q["count_ms2"][0])
        ch = Counter()
        for k, (v, _) in q.items():
            if k.startswith("precursor_charge_") and not k.endswith("_share"):
                z = int(k.rsplit("_", 1)[1]); ch[min(z, 4) if z else 0] += int(v)
        an = {k[len("count_ms2_"):]: int(v) for k, (v, _) in q.items() if k.startswith("count_ms2_")}
        an1 = {k[len("count_ms1_"):]: int(v) for k, (v, _) in q.items() if k.startswith("count_ms1_")}
        t = timing.get((pxd, run))
        rows.append(dict(
            pxd=pxd, run=run, ms1=int(q["count_ms1"][0]), ms2=ms2,
            ms1_analyzers=",".join(f"{k}:{v}" for k, v in sorted(an1.items())),
            ms2_analyzers=",".join(f"{k}:{v}" for k, v in sorted(an.items())),
            res_ms1=q.get("resolution_FTMS_ms1", ("n/a",))[0], res_ms2=q.get("resolution_FTMS_ms2", ("n/a",))[0],
            z1=ch[1] / ms2 if ms2 else 0, z2=ch[2] / ms2 if ms2 else 0, z3=ch[3] / ms2 if ms2 else 0,
            z4p=ch[4] / ms2 if ms2 else 0, z0=ch[0] / ms2 if ms2 else 0,
            isobaric=q.get("reporter_compatible_kits", ("",))[0] or "none",
            itraq=q.get("reporter_observed_iTRAQ", ("none",))[0],
            tag_yield=fnum(q["tag_yield"][0]), redundancy=fnum(q.get("redundancy_share", ("nan",))[0]),
            redundancy_tag=fnum(q.get("redundancy_tag_share", ("nan",))[0]),
            bytes=t[0] if t else "", copy_s=t[1] if t else "", fastag_s=t[2] if t else "", load=t[3] if t else ""))

keys = list(rows[0])
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, keys, delimiter="\t"); w.writeheader(); w.writerows(rows)

def pct(xs, p): xs = sorted(xs); return xs[min(len(xs) - 1, int(p * len(xs)))]
for pxd in sorted({r["pxd"] for r in rows}):
    R = [r for r in rows if r["pxd"] == pxd]
    ft = [r for r in R if r["fastag_s"] != ""]
    print(f"== {pxd}: {len(R)} runs, MS1 {sum(r['ms1'] for r in R):,}, MS2 {sum(r['ms2'] for r in R):,}, "
          f"{sum(r['bytes'] for r in ft) / 1e12:.2f} TB")
    print("  MS2 analyzer mix:", Counter(r["ms2_analyzers"].split(":")[0] if "," not in r["ms2_analyzers"] else "mixed:" + r["ms2_analyzers"].replace(":", "").translate(str.maketrans("", "", "0123456789")) for r in R).most_common(6))
    print("  MS1 res:", Counter(r["res_ms1"] for r in R).most_common(5), " MS2 res:", Counter(r["res_ms2"] for r in R).most_common(5))
    print("  isobaric:", Counter(r["isobaric"] for r in R).most_common(5), " iTRAQ observed runs:", sum(r["itraq"] != "none" for r in R))
    for z in ("z1", "z2", "z3", "z4p", "z0"):
        print(f"  {z} median {st.median(r[z] for r in R if r["ms2"]):.3f}", end="")
    print()
    ty = [r["tag_yield"] for r in R if r["tag_yield"] == r["tag_yield"]]; rd = [r["redundancy"] for r in R if r["redundancy"] == r["redundancy"]]
    print(f"  runs without MS2 or tag yield: {len(R) - len(ty)}")
    print(f"  tag_yield median {st.median(ty):.3f} [p5 {pct(ty, .05):.3f}, p95 {pct(ty, .95):.3f}], runs < 0.05: {sum(y < 0.05 for y in ty)}")
    print(f"  redundancy median {st.median(rd):.3f} [p5 {pct(rd, .05):.3f}, p95 {pct(rd, .95):.3f}]")
    if ft:
        print(f"  per run: copy median {st.median(r['copy_s'] for r in ft):.1f} s, FASTag median {st.median(r['fastag_s'] for r in ft):.1f} s "
              f"[p95 {pct([r['fastag_s'] for r in ft], .95):.1f}], sum FASTag {sum(r['fastag_s'] for r in ft) / 3600:.2f} h, sum copy {sum(r['copy_s'] for r in ft) / 3600:.2f} h")
