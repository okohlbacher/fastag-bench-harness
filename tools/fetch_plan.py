#!/usr/bin/env python3
"""Decide which PRIDE files of each data set the benchmarks need, from survey.tsv and datasets/*.yaml.

    fetch_plan.py SURVEY.tsv DATASETS_DIR OUT_DIR [--max-ds-tb 3] [--max-total-tb 8]

Writes OUT_DIR/<ACC>.fetch.txt (missing files to `pxd get --file-list`) and prints the size per data set.
Exit 3 (and nothing written) if one data set would add more than --max-ds-tb or all together more than
--max-total-tb. A dataset's `subset` regex replaces the literal SUBSET in its fetch patterns.
"""
import argparse, collections, csv, glob, os, re, sys
import yaml


def patterns(ds, key):
    sub = ds.get("subset", "")
    rep = "^(?:" + sub.lstrip("^") + ")" if sub else ""
    v = ds.get(key, [])
    return [re.compile(p.replace("SUBSET", rep)) for p in ([v] if isinstance(v, str) else v)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("survey"); ap.add_argument("datasets"); ap.add_argument("out")
    ap.add_argument("--max-ds-tb", type=float, default=3.0); ap.add_argument("--max-total-tb", type=float, default=8.0)
    a = ap.parse_args()
    rows = collections.defaultdict(list)
    for r in csv.DictReader(open(a.survey), delimiter="\t"):
        rows[r["acc"]].append(r)
    plan, total = {}, 0
    for y in sorted(glob.glob(os.path.join(a.datasets, "*.yaml"))):
        ds = yaml.safe_load(open(y)); acc = ds["accession"]
        pats = patterns(ds, "fetch")
        need = [r for r in rows.get(acc, []) if any(p.search(r["file"]) for p in pats)]
        miss = [r for r in need if r["status"] != "ok"]
        b = sum(int(r["size"]) for r in miss)
        plan[acc] = miss; total += b
        print(f"{acc}: needed {len(need):5d} files, missing {len(miss):5d}, adds {b/1e9:9.2f} GB")
        if b > a.max_ds_tb * 1e12:
            print(f"STOP: {acc} would add {b/1e12:.2f} TB > {a.max_ds_tb} TB"); sys.exit(3)
    print(f"TOTAL adds {total/1e9:.2f} GB")
    if total > a.max_total_tb * 1e12:
        print(f"STOP: total {total/1e12:.2f} TB > {a.max_total_tb} TB"); sys.exit(3)
    os.makedirs(a.out, exist_ok=True)
    for acc, miss in plan.items():
        if miss:
            with open(os.path.join(a.out, acc + ".fetch.txt"), "w") as f:
                f.writelines(r["file"] + "\n" for r in miss)


if __name__ == "__main__":
    main()
