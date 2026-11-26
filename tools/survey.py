#!/usr/bin/env python3
"""Compare the PXD mirror with PRIDE's file list (read-only; run on an IBMI node).

    survey.py OUT.tsv ACC [ACC ...]

Uses the current PRIDE inventory generation of each data set (metadata/CURRENT/files.json; run
`pxd refresh ACC` first for data sets that have none) and the manifest's file status. Writes one row per
PRIDE file: acc, file, category, extension, size, pride md5, mirror status. Prints a per-data-set summary
of present/missing files and bytes by category and extension.
"""
import collections, json, os, sys

ROOT = os.environ.get("PXD_ROOT", "/ceph/ibmi/abi/data/PXD")


def ext_of(name):
    n = name.lower()
    for e in (".d.zip", ".d.rar", ".d.tar", ".wiff.scan", ".raw.zip", ".mzml.gz", ".mgf.gz", ".tar.gz"):
        if n.endswith(e):
            return e
    return os.path.splitext(n)[1] or "(none)"


def main():
    out, accs = sys.argv[1], sys.argv[2:]
    w = open(out, "w")
    w.write("acc\tfile\tcategory\text\tsize\tpride_md5\tstatus\n")
    for acc in accs:
        d = os.path.join(ROOT, acc)
        try:
            gen = open(os.path.join(d, "metadata", "CURRENT")).read().strip()
            inv = json.load(open(os.path.join(d, "metadata", gen, "files.json")))
        except OSError:
            print(f"{acc}: no inventory (run pxd refresh {acc})")
            continue
        md5 = {}
        ck = os.path.join(d, "metadata", gen, "checksum.tsv")
        if os.path.exists(ck):
            for line in open(ck):
                f = line.rstrip("\n").split("\t")
                if len(f) >= 2:
                    md5[f[0]] = f[1]
        try:
            man = json.load(open(os.path.join(d, "manifest.json"))).get("files", {})
        except OSError:
            man = {}
        summ = collections.defaultdict(lambda: [0, 0, 0, 0])  # present n, bytes, missing n, bytes
        for e in inv:
            name, size = e["fileName"], int(e.get("fileSizeBytes") or 0)
            cat = (e.get("fileCategory") or {}).get("value", "?")
            st = (man.get(name) or {}).get("status", "missing")
            k = (cat, ext_of(name))
            s = summ[k]
            if st == "ok":
                s[0] += 1; s[1] += size
            else:
                s[2] += 1; s[3] += size
            w.write(f"{acc}\t{name}\t{cat}\t{ext_of(name)}\t{size}\t{md5.get(name, '')}\t{st}\n")
        print(f"== {acc} (inventory {gen})")
        for (cat, ext), (pn, pb, mn, mb) in sorted(summ.items()):
            print(f"  {cat:8s} {ext:12s} present {pn:5d} {pb/1e9:9.2f} GB   missing {mn:5d} {mb/1e9:9.2f} GB")


if __name__ == "__main__":
    main()
