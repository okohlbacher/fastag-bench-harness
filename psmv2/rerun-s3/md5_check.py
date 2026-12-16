"""Deviation S3-R1, review fix (2026-12-16): record the input integrity of the 36 S3 files as it really is.

link_verify.py compared size and, only when the frozen PRIDE file list gives one, SHA-1. The frozen lists give no
SHA-1 for any of the 36 files (empty "checksum"), so that step compared size only. The integrity check that did run
is pxd's PRIDE MD5 (the catalog of the private pxd root). This script reads both, read-only, and writes one row per
file.

    python3 -I md5_check.py TASKS_TSV FILELIST_DIR PXD_ROOT OUT_TSV
"""
import csv, json, os, sqlite3, sys


def main():
    tasks, fl, root, out = sys.argv[1:5]
    db = sqlite3.connect(f"file:{os.path.join(root, 'catalog.sqlite')}?mode=ro", uri=True)
    cols = ["pxd", "file", "list_size", "list_sha1", "size", "size_ok", "md5_pride", "md5", "md5_ok",
            "verification", "status", "method"]
    n = ok = 0
    with open(out, "w") as o:
        w = csv.writer(o, delimiter="\t", lineterminator="\n")
        w.writerow(cols)
        for t in csv.DictReader(open(tasks), delimiter="\t"):
            pxd, name = t["pxd"], t["file"]
            meta = next(f for f in json.load(open(os.path.join(fl, pxd + ".files.json"))) if f["fileName"] == name)
            row = db.execute("select size, md5_pride, md5, verification, status, method from files "
                             "where accession=? and name=?", (pxd, name)).fetchone() or ("",) * 6
            size, md5p, md5, ver, st, meth = row
            size_ok = int(size == meta["fileSizeBytes"])
            md5_ok = int(bool(md5p) and md5p == md5 and ver == "pride-md5" and st == "ok")
            w.writerow([pxd, name, meta["fileSizeBytes"], meta.get("checksum", ""), size, size_ok, md5p, md5, md5_ok,
                        ver, st, meth])
            n += 1
            ok += size_ok and md5_ok
    print(f"{ok}/{n} files: size equal to the frozen list and PRIDE MD5 ok")
    sys.exit(0 if ok == n else 1)


if __name__ == "__main__":
    main()
