"""Audit FASTag reference and engine tables. Usage: python3 tools/check_publication.py tables"""
import csv
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path


def check(ok, context):
    if not ok:
        raise ValueError(context)


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def ranks(values):
    counts = Counter(values)
    rank = {}
    seen = 0
    for value, n in sorted(counts.items()):
        rank[value] = seen + (n + 1) / 2
        seen += n
    return [rank[x] for x in values]


def audit(folder):
    refs = {}
    counts = Counter()
    for r in rows(folder / "reference-audit.tsv"):
        key = r["group"], r["run"]
        check(key not in refs and len(r["sha256"]) == 64, key)
        prev, ties, final = (int(r[c]) for c in ("previous", "ties_only", "corrected"))
        check(prev - ties == int(r["lost_ties"]) >= 0, key)
        check(ties - final == int(r["withheld"]) >= 0, key)
        check(final == (ties if int(r["decoys"]) else 0), key)
        lost = r["dropped_scans"].split(",") if r["dropped_scans"] else []
        check(len(set(lost)) == len(lost) == prev - final, key)
        refs[key] = final
        counts.update(previous=prev, corrected=final, ties=prev-ties, withheld=ties-final)
    check(len(refs) == 5035, "incomplete reference set")
    print("Reference inputs", len(refs), dict(counts))
    engines = {"mf": "MSFragger", "sage": "Sage", "prose": "ProSE"}
    data = defaultdict(dict)
    for r in rows(folder / "scan-joins.tsv"):
        key = r["group"], r["run"]
        label = engines[r["engine"]]
        check(label not in data[key], key)
        data[key][label] = int(r["identified"])
        for col in ("ms2", "tagged"):
            check(data[key].setdefault(col, int(r[col])) == int(r[col]), key)
    check(len(data) == 1405, "incomplete engine set")
    for key, d in data.items():
        ref = ("recovery", "local") if key[1] == "2520_F1_R1_P55510A08_ITRAQ" else key
        check(d["MSFragger"] == refs[ref] and len(d) == 5, key)
    for cohort in ("extended", "public"):
        by_group = defaultdict(lambda: defaultdict(Counter))
        for (group, run), d in data.items():
            if cohort == "public" and run == "2520_F1_R1_P55510A08_ITRAQ":
                continue
            by_group[group][run].update(d)
            by_group["All RAW files"][run].update(d)
        summary = rows(folder / f"Table-S5-{cohort}.tsv")
        check(len(summary) == len(by_group) == len({r["group"] for r in summary}), cohort)
        for r in summary:
            runs = list(by_group[r["group"]].values())
            check(len(runs) == int(r["inputs"]), r["group"])
            for col in ("ms2", "tagged", *engines.values()):
                check(sum(d[col] for d in runs) == int(r["MS2" if col == "ms2" else col]), col)
            for name in engines.values():
                rho = statistics.correlation(ranks([d["tagged"]/d["ms2"] for d in runs]),
                                             ranks([d[name]/d["ms2"] for d in runs]))
                check(math.isclose(rho, float(r[name+"_rho"]), abs_tol=1e-7), (cohort, r["group"], name))
        print(cohort, len(summary), "groups including pooled RAW, all counts and correlations verified")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
