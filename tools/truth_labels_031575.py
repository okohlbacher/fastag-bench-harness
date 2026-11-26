#!/usr/bin/env python3
"""Per-run label truth for PXD031575 from its deposited MaxQuant search zips (read-only; run on an IBMI node).

    truth_labels_031575.py MIRROR_DATASET_DIR OUT.tsv

For every *.zip in <dir>/raw: each mqpar.xml member gives the raw files (<filePaths>) and the isobaric labels of
their parameter group (<isobaricLabels> ... <internalLabel>); else a summary.txt member gives "Raw file" with
the label read from the zip name. Labels are mapped to TMT6 TMT10 TMT11 TMTpro16 TMTpro18 iTRAQ4 iTRAQ8.
UNTESTED until the PXD031575 files are in the mirror (2026-11-26: queued in the fetch). Rows without a decided
label get 'unknown' and are scored n/a by evaluators/labels.py.
"""
import csv, io, os, re, sys, zipfile
import xml.etree.ElementTree as ET


def norm(s):
    s = s.lower()
    for pat, lab in ((r"tmtpro.?18|tmt.?18", "TMTpro18"), (r"tmtpro.?16|tmt.?16|tmtpro", "TMTpro16"),
                     (r"tmt.?11", "TMT11"), (r"tmt.?10", "TMT10"), (r"tmt.?6", "TMT6"),
                     (r"itraq.?8", "iTRAQ8"), (r"itraq.?4|itraq", "iTRAQ4")):
        if re.search(pat, s):
            return lab
    return None


def stem(p):
    return re.split(r"[\\/]", p)[-1].rsplit(".", 1)[0]


def main():
    d, out = sys.argv[1], sys.argv[2]
    rows = {}
    for z in sorted(f for f in os.listdir(os.path.join(d, "raw")) if f.lower().endswith(".zip")):
        zf = zipfile.ZipFile(os.path.join(d, "raw", z))
        for m in zf.namelist():
            base = m.split("/")[-1]
            if base.lower() == "mqpar.xml":
                root = ET.fromstring(zf.read(m))
                files = [e.text for e in root.iter("string") if e.text and e.text.lower().endswith(".raw")]
                groups = [e.text for e in root.iter("paramGroupIndices") for e in e.iter("int")]
                pg = list(root.iter("parameterGroup"))
                labs = []
                for g in pg:
                    il = [e.text for e in g.iter("internalLabel") if e.text]
                    labs.append(norm(" ".join(il)) if il else None)
                for i, f in enumerate(files):
                    gi = int(groups[i]) if i < len(groups) and groups[i] is not None else 0
                    lab = labs[gi] if gi < len(labs) and labs[gi] else norm(z)
                    rows[stem(f)] = (lab or "unknown", f"{z}!{m}")
            elif base.lower() == "summary.txt":
                for r in csv.DictReader(io.TextIOWrapper(zf.open(m), encoding="utf-8", errors="replace"), delimiter="\t"):
                    rf = r.get("Raw file") or ""
                    if rf and rf.lower() != "total" and rf not in rows:
                        rows[rf] = (norm(z) or "unknown", f"{z}!{m} (label from the zip name)")
    with open(out, "w") as f:
        f.write("run\tlabel\tsource\n# PXD031575 truth from the deposited MaxQuant search zips (tools/truth_labels_031575.py)\n")
        for k in sorted(rows):
            f.write(f"{k}\t{rows[k][0]}\t{rows[k][1]}\n")
    print(f"{len(rows)} runs -> {out}")


if __name__ == "__main__":
    main()
