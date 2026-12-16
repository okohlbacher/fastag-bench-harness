"""Deviation S3-R1, review fix (2026-12-16): which scored runs of PREREG-psm-v2 have a SHA-1 in the frozen PRIDE file
lists. fetch_psmv2.py (G3) and link_verify.py (this rerun) compare SHA-1 only `if sha1`, so a run without one was
checked on size only when it was downloaded.

    python3 -I filelist_sha1.py FILELISTS_TAR_GZ TRUTH_TSV OUT_TSV
"""
import collections, csv, json, os, sys, tarfile


def main():
    tgz, truth, out = sys.argv[1:4]
    lists = {}
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            if m.isfile() and m.name.endswith(".files.json"):
                lists[os.path.basename(m.name).split(".")[0]] = json.load(t.extractfile(m))
    c = collections.Counter()
    for r in csv.DictReader(open(truth), delimiter="\t"):
        if r["status"] != "ok":
            continue
        meta = [f for f in lists.get(r["pxd"], []) if f["fileName"] == r["file"]]
        c[(r["set"], "not in list" if not meta else ("sha1" if meta[0].get("checksum") else "no sha1"))] += 1
    with open(out, "w") as o:
        o.write("set\tlist_checksum\truns\n")
        for (s, k), v in sorted(c.items()):
            o.write(f"{s}\t{k}\t{v}\n")
    print(open(out).read(), end="")


if __name__ == "__main__":
    main()
