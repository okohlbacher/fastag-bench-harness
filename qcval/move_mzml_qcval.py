"""Move this study's derived mzML conversions from the mirror (Ceph) to node scratch (owner's approval, 2026-12-01).

    python3 -I move_mzml_qcval.py CATALOG_COPY DEST MANIFEST_TSV TASKS_TSV [TASKS_TSV ...]

Selects conversions started on 2026-12-01 from 16:00 UTC (G2 onwards) whose source RAW is in one of this study's
task lists; copies each mzML to DEST/<ACC>/<name>, checks sha256(source) == sha256(copy) and md5(copy) == the
catalogue's output_md5, and writes MANIFEST_TSV. Nothing is removed here: removal goes through `pxd delete
--derived-only --files <raw>` afterwards, for verified rows only.
"""
import csv, hashlib, os, shutil, sqlite3, sys

MIRROR = "/ceph/ibmi/abi/data/PXD"


def digests(p):
    s, m = hashlib.sha256(), hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            s.update(b); m.update(b)
    return s.hexdigest(), m.hexdigest()


def main():
    cat, dest, man = sys.argv[1:4]
    mine = set()
    for t in sys.argv[4:]:
        for r in csv.DictReader(open(t), delimiter="\t"):
            mine.add((r["pxd"], r["file"]))
    db = sqlite3.connect(f"file:{cat}?mode=ro", uri=True)
    rows = db.execute("select accession, source_name, output_path, output_md5, output_size, recipe from conversions "
                      "where status = 'ok' and format = 'mzML' and started >= '2026-12-01T16:00:00Z'").fetchall()
    out = []
    for acc, src_name, opath, omd5, osize, recipe in rows:
        if (acc, src_name) not in mine:
            continue
        src = opath if opath.startswith("/") else os.path.join(MIRROR, acc, opath)
        dst = os.path.join(dest, acc, os.path.basename(src))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            shutil.copyfile(src, dst + ".part"); os.replace(dst + ".part", dst)
        s1, _ = digests(src); s2, m2 = digests(dst)
        ok = s1 == s2 and (not omd5 or m2 == omd5) and os.path.getsize(dst) == osize
        out.append((acc, src_name, src, dst, s2, m2, omd5, osize, recipe, "verified" if ok else "MISMATCH"))
        print(out[-1][0], out[-1][1], out[-1][-1], flush=True)
    with open(man, "w") as o:
        o.write("acc\traw\tmirror_path\tscratch_path\tsha256\tmd5\tcatalog_md5\tsize\trecipe\tstatus\n")
        for r in out:
            o.write("\t".join(map(str, r)) + "\n")
    print(len(out), "rows;", sum(r[-1] == "verified" for r in out), "verified")


if __name__ == "__main__":
    main()
