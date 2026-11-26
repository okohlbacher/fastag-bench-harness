"""Readers for FASTag -label_out and -qc_out reports (section key value n description), shared by labels/silac."""
import csv, os


def report(path):
    d = {}
    if os.path.exists(path):
        for r in csv.reader(open(path), delimiter="\t"):
            if len(r) >= 4 and r[0] != "section":
                d[(r[0], r[1])] = (r[2], r[3])
    return d


def v(d, sec, key, default="NA"):
    return d.get((sec, key), (default,))[0]


def write(path, cols, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rows)
