#!/usr/bin/env python3
"""Per-run label truth for PXD031575 from its deposited search zips (read-only; run on an IBMI node).

    truth_labels_031575.py MIRROR_DATASET_DIR OUT.tsv

PXD031575 ("iTRAQ and TMTpro datasets rescored with Prosit") deposits one zip per source data set
(D1_PXD017472.zip ... D9_PXD024275.zip). They hold Percolator inputs/outputs and MaxQuant msms.txt, no
mqpar.xml. Per zip:
  - runs: the distinct "Raw file" values of msms.txt;
  - label: from the source data set folder the depositors' own andromeda.log names
    (.../ProteomeTools/TMT/datasets/<NAME>/<SUB>/percolator/...), e.g. iTRAQ_4_PXD017472, TMTPro_PXD027089,
    TMT18_PXD024275/tmt16; checked against the number of "Reporter intensity N" columns of msms.txt where
    MaxQuant wrote them (4 = iTRAQ4, 8 = iTRAQ8).
A run whose label cannot be decided gets 'unknown' (scored n/a by evaluators/labels.py).
Writes TSV: run, label, source (zip, folder, reporter channels).
"""
import collections, csv, io, os, re, sys, zipfile


def label_of(name, sub, nrep):
    s = f"{name}/{sub}".lower()
    if "itraq" in s:
        k = re.search(r"itraq[_-]?(\d+)", s)
        lab = {"4": "iTRAQ4", "8": "iTRAQ8"}.get(k.group(1) if k else "", None)
        if lab is None and nrep in (4, 8):
            lab = f"iTRAQ{nrep}"
        return lab or "unknown"
    if "tmt" in s:
        if re.search(r"tmt[_-]?18|tmtpro[_-]?18", sub.lower()) or (re.search(r"tmt[_-]?18", name.lower()) and not re.search(r"tmt[_-]?16", sub.lower())):
            return "TMTpro18"
        if "tmtpro" in s or re.search(r"tmt[_-]?16", s):
            return "TMTpro16"
        if re.search(r"tmt[_-]?11", s):
            return "TMT11"
        if re.search(r"tmt[_-]?10", s):
            return "TMT10"
        return "TMT6"
    return "unknown"


def main():
    d, out = sys.argv[1], sys.argv[2]
    rows, decided = [], {}
    for z in sorted(f for f in os.listdir(os.path.join(d, "raw")) if f.lower().endswith(".zip")):
        zf = zipfile.ZipFile(os.path.join(d, "raw", z))
        log = next((m for m in zf.namelist() if m.endswith("andromeda.log")), None)
        name = sub = "?"
        if log:
            m = re.search(r"/datasets/([^/\s]+)/(?:([^/\s]+)/)?percolator/", zf.read(log).decode("utf8", "replace"))
            if m:
                name, sub = m.group(1), m.group(2) or ""
        ms = next(m for m in zf.namelist() if m.endswith("msms.txt"))
        r = csv.reader(io.TextIOWrapper(zf.open(ms), errors="replace"), delimiter="\t")
        h = next(r)
        rep = [int(x.group(1)) for c in h for x in [re.match(r"Reporter intensity (?:corrected )?(\d+)$", c)] if x]
        nrep = max(rep) if rep else 0
        ir = h.index("Raw file")
        runs = sorted({row[ir] for row in r})
        lab = label_of(name, sub, nrep)
        if nrep and lab.startswith("iTRAQ") and int(lab[5:]) != nrep:
            lab = "unknown"   # folder name and reporter channels disagree
        src = f"{z}: {name}/{sub}; reporter channels {nrep or 'n/a'}"
        acc = re.search(r"PXD\d+", z).group(0)
        if lab == "unknown" and acc in decided:   # zip without logs: same source accession as a decided zip
            lab = decided[acc]; src += f"; no andromeda.log, label of the other {acc} zip"
        elif lab != "unknown":
            decided[acc] = lab
        for run in runs:
            rows.append((run, lab, src))
        print(f"{z}: {name}/{sub}, reporter channels {nrep}, {len(runs)} runs -> {lab}")
    with open(out, "w") as f:
        f.write("# PXD031575 per-run label truth, built by tools/truth_labels_031575.py from the deposited zips\n")
        f.write("run\tlabel\tsource\n")
        for row in rows:
            f.write("\t".join(row) + "\n")
    print(collections.Counter(r[1] for r in rows))


if __name__ == "__main__":
    main()
