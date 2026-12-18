"""Compare two summary.tsv files for the same search group. No external dependencies."""
import argparse
import csv
from pathlib import Path


def load(path):
    result = {}
    with Path(path).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            key = row.get("group", ""), row["run"]
            if key in result:
                raise ValueError(f"{path}: duplicate {key}")
            result[key] = row
    if not result:
        raise ValueError(f"Empty summary: {path}")
    return result


def compare(before, after):
    if before.keys() != after.keys():
        raise ValueError(f"Changed input keys: {before.keys() ^ after.keys()}")
    for key in sorted(before):
        old, new = before[key], after[key]
        for col in ("queries", "targets", "decoys", "pepxml_sha256"):
            if not old[col] or old[col] != new[col]:
                raise ValueError(f"{key}: changed or missing {col}")
        yield (*key, int(old["psms_1pct"]), int(new["psms_1pct"]), int(new["decoys"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    args = p.parse_args()
    rows = list(compare(load(args.before), load(args.after)))
    print("group", "run", "old", "new", "decoys", sep="\t")
    for row in rows:
        print(*row, sep="\t")
