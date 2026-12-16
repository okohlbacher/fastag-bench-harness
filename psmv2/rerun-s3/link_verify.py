"""Deviation S3-R1: check each file fetched by pxd into the private root against the frozen PRIDE file list (size and
SHA-1, as fetch_psmv2.py does), then link it where run_psmv2.stage() looks (DOWNLOADS/<pxd>/<name> + <name>.sha1).

    python3 -I link_verify.py TASKS_TSV FILELIST_DIR PXD_ROOT DOWNLOADS
"""
import csv, hashlib, json, os, sys


def main():
    tasks, fl, root, dest = sys.argv[1:5]
    bad = 0
    for t in csv.DictReader(open(tasks), delimiter="\t"):
        pxd, name = t["pxd"], t["file"]
        src = os.path.join(root, pxd, "raw", name)
        meta = next(f for f in json.load(open(os.path.join(fl, pxd + ".files.json"))) if f["fileName"] == name)
        size, sha1 = meta["fileSizeBytes"], meta.get("checksum", "")
        d = os.path.join(dest, pxd); os.makedirs(d, exist_ok=True)
        p = os.path.join(d, name)
        if os.path.exists(p + ".sha1"):
            print("exists", name); continue
        if not os.path.exists(src):
            print("missing", name); bad += 1; continue
        if os.path.getsize(src) != size:
            print("size", name, os.path.getsize(src), size); bad += 1; continue
        h = hashlib.sha1()
        with open(src, "rb") as f:
            for b in iter(lambda: f.read(1 << 22), b""):
                h.update(b)
        if sha1 and h.hexdigest() != sha1:
            print("sha1 mismatch", name); bad += 1; continue
        if not os.path.exists(p):
            os.symlink(src, p)
        open(p + ".sha1", "w").write(f"{h.hexdigest()}  {name}  size={size}  pxd-root={root}\n")
        print("ok", name)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
