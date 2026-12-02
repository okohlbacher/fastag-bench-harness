"""Download public PRIDE files to node scratch (PREREG-psm-v2 G3; the v1 study's fetch_qcval.py, docstring only changed).

    python3 -I fetch_psmv2.py TASKS_TSV FILELIST_DIR DEST [--workers N]

Only files that are not already in the mirror (raw/) are fetched. URL and checksum come from the PRIDE archive v3
file list (<PXD>.files.json, frozen in qcval/inputs). Each file goes to DEST/<PXD>/<name>.part over HTTPS
(curl, resumable), is checked against PRIDE's size and SHA-1, then renamed; DEST/<PXD>/<name>.sha1 records it.
A mismatch leaves <name>.bad (never deleted) and is reported.
"""
import concurrent.futures as cf, csv, hashlib, json, os, subprocess, sys, time

MIRROR = "/ceph/ibmi/abi/data/PXD"


def entry(fl, pxd, name):
    for f in json.load(open(os.path.join(fl, pxd + ".files.json"))):
        if f["fileName"] == name:
            url = next((l["value"] for l in f.get("publicFileLocations", []) if l["value"].startswith("ftp://")), "")
            return url.replace("ftp://ftp.pride.ebi.ac.uk", "https://ftp.pride.ebi.ac.uk"), f.get("fileSizeBytes"), \
                f.get("checksum", "")
    raise KeyError(name)


def one(t, fl, dest):
    pxd, name = t["pxd"], t["file"]
    if os.path.exists(os.path.join(MIRROR, pxd, "raw", name)):
        return name, "mirror"
    d = os.path.join(dest, pxd); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    if os.path.exists(p) and os.path.exists(p + ".sha1"):
        return name, "exists"
    url, size, sha1 = entry(fl, pxd, name)
    for attempt in range(8):        # HTTPS, then FTP (PRIDE's HTTPS gave empty replies on 2026-12-01), resumable
        u = url if attempt % 2 == 0 else url.replace("https://", "ftp://")
        r = subprocess.run(["nice", "-n", "10", "curl", "-sS", "-L", "--retry", "5", "--retry-delay", "30",
                            "--speed-limit", "100000", "--speed-time", "120", "-C", "-", "-o", p + ".part", u],
                           stdin=subprocess.DEVNULL)
        if os.path.exists(p + ".part") and os.path.getsize(p + ".part") == size:
            break
        time.sleep(60)
    if os.path.getsize(p + ".part") != size:
        return name, f"size {os.path.getsize(p + '.part')} != {size}"
    h = hashlib.sha1()
    with open(p + ".part", "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    if sha1 and h.hexdigest() != sha1:
        os.replace(p + ".part", p + ".bad")
        return name, "sha1 mismatch"
    os.replace(p + ".part", p)
    open(p + ".sha1", "w").write(f"{h.hexdigest()}  {name}  size={size}  url={url}\n")
    return name, "ok"


def main():
    tasks, fl, dest = sys.argv[1:4]
    w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    rows = list(csv.DictReader(open(tasks), delimiter="\t"))
    bad = 0
    with cf.ThreadPoolExecutor(w) as ex:
        for f in cf.as_completed([ex.submit(one, t, fl, dest) for t in rows]):
            n, st = f.result(); print(f"{st}\t{n}", flush=True); bad += st not in ("ok", "exists", "mirror")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
