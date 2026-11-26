#!/usr/bin/env python3
"""Write manifests/<ACC>.tsv for each data set YAML: file, size, checksum, role, path, status.

    manifest.py DATASETS_DIR OUT_DIR [ACC ...]

PRIDE files: every file of the current PRIDE inventory that the data set's `fetch` patterns select, with
PRIDE's MD5 (`md5:<hex>`); status `ok` if the mirror holds a verified copy, else `missing`. Path is relative
to the mirror data set (raw/<file>). External files (`external:` in the YAML, e.g. vendor-converted mzML
that PRIDE does not hold) get `sha256:<hex>` (cached by size+mtime in OUT_DIR/.sha256-cache.json) and an
absolute path. Read-only on the mirror.
"""
import glob, hashlib, io, json, os, re, sys, urllib.request, zipfile
import yaml

ROOT = os.environ.get("PXD_ROOT", "/ceph/ibmi/abi/data/PXD")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_plan import patterns  # noqa: E402


def sha256(p, cache):
    st = os.stat(p); k = f"{p}|{st.st_size}|{st.st_mtime_ns}"
    if k not in cache:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for blk in iter(lambda: f.read(1 << 24), b""):
                h.update(blk)
        cache[k] = h.hexdigest()
    return cache[k]


class HTTPRange(io.RawIOBase):
    """Seekable read-only view of a URL by HTTP byte ranges (enough for zipfile to read a central directory)."""
    def __init__(self, url):
        self.url, self.pos = url, 0
        r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60)
        self.size = int(r.headers["Content-Length"])
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]; return self.pos
    def read(self, n=-1):
        if n < 0: n = self.size - self.pos
        if n == 0 or self.pos >= self.size: return b""
        z = min(self.size, self.pos + n) - 1
        r = urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{z}"}), timeout=120)
        b = r.read(); self.pos += len(b); return b
    def readinto(self, buf):
        b = self.read(len(buf)); buf[:len(b)] = b; return len(b)


def https_url(entry):
    for l in entry.get("publicFileLocations", []):
        if l.get("value", "").startswith("ftp://ftp.pride.ebi.ac.uk/"):
            return "https://" + l["value"][len("ftp://"):]
    return ""


def zip_rows(d, z, inv_by_name, role):
    """One row per stored member of a deposited archive: checksum crc32, path zip:raw/<archive>@<local header>."""
    url = https_url(inv_by_name[z["archive"]])
    local = os.path.join(d, "raw", z["archive"])
    f = open(local, "rb") if os.path.exists(local) and os.path.getsize(local) == int(inv_by_name[z["archive"]]["fileSizeBytes"]) else HTTPRange(url)
    rx = re.compile(z.get("match", "."))
    out = []
    with zipfile.ZipFile(f) as zf:
        for i in zf.infolist():
            if i.is_dir() or not rx.search(i.filename):
                continue
            if i.compress_type != zipfile.ZIP_STORED:
                raise SystemExit(f"{z['archive']}!{i.filename} is compressed; range reads need stored members")
            out.append((os.path.basename(i.filename), str(i.file_size), "crc32:%08x" % i.CRC, role(i.filename),
                        f"zip:raw/{z['archive']}@{i.header_offset}", "member", url, f"member of {z['archive']}"))
    return out


def main():
    dsdir, out, only = sys.argv[1], sys.argv[2], set(sys.argv[3:])
    os.makedirs(out, exist_ok=True)
    cp = os.path.join(out, ".sha256-cache.json")
    cache = json.load(open(cp)) if os.path.exists(cp) else {}
    for y in sorted(glob.glob(os.path.join(dsdir, "*.yaml"))):
        ds = yaml.safe_load(open(y)); acc = ds["accession"]
        if only and acc not in only:
            continue
        d = os.path.join(ROOT, acc)
        gen = open(os.path.join(d, "metadata", "CURRENT")).read().strip()
        inv = json.load(open(os.path.join(d, "metadata", gen, "files.json")))
        man = json.load(open(os.path.join(d, "manifest.json"))).get("files", {}) if os.path.exists(os.path.join(d, "manifest.json")) else {}
        ck = {}
        cpath = os.path.join(d, "metadata", gen, "checksum.tsv")
        if os.path.exists(cpath):
            for line in open(cpath):
                f = line.rstrip("\n").split("\t")
                if len(f) >= 2 and re.fullmatch(r"[0-9a-f]{32}", f[1]):
                    ck[f[0]] = f[1]
        pats = patterns(ds, "fetch")
        roles = [(re.compile(p), r) for p, r in ds["roles"]]
        role = lambda n: next(r for p, r in roles if p.search(n))
        rows = []
        inv_by_name = {e["fileName"]: e for e in inv}
        for z in ds.get("zip_members", []):
            rows += zip_rows(d, z, inv_by_name, role)
        for c in (json.load(open(os.path.join(d, "manifest.json"))).get("conversions", {}).values()
                  if os.path.exists(os.path.join(d, "manifest.json")) else []):
            if c.get("status") == "ok" and c.get("format") == "mzML":
                tl = c.get("tool", {})
                rows.append((os.path.basename(c["output_path"]), str(c["output_size"]), "md5:" + c["output_md5"],
                             "run-mzml", c["output_path"], "ok", "",
                             f"pxd convert {tl.get('name')} {tl.get('version')} from {c['source_name']} (md5 {c['source_md5']})"))
        for e in inv:
            n = e["fileName"]
            if not any(p.search(n) for p in pats):
                continue
            m = man.get(n) or {}
            md5 = m.get("md5_pride") or m.get("md5") or ck.get(n, "")
            rows.append((n, str(e.get("fileSizeBytes") or m.get("size") or 0), f"md5:{md5}" if md5 else "",
                         role(n), m.get("path", f"raw/{n}"), "ok" if m.get("status") == "ok" else "missing",
                         https_url(e), "PRIDE"))
        for x in ds.get("external", []):
            for p in sorted(glob.glob(os.path.join(x["dir"], x["glob"]))):
                rows.append((x.get("name_prefix", "") + os.path.basename(p), str(os.path.getsize(p)), "sha256:" + sha256(p, cache), x["role"], p,
                             "external", "", x.get("provenance", "").replace("\t", " ").replace("\n", " ")))
        tmp = os.path.join(out, f".{acc}.tsv.tmp")
        with open(tmp, "w") as f:
            f.write("file\tsize\tchecksum\trole\tpath\tstatus\turl\tprovenance\n")
            for r in sorted(rows):
                f.write("\t".join(r) + "\n")
        os.replace(tmp, os.path.join(out, acc + ".tsv"))
        json.dump(cache, open(cp, "w"))
        n_ok = sum(r[5] in ("ok", "external", "member") for r in rows)
        print(f"{acc}: {len(rows)} files, {n_ok} present, {sum(int(r[1]) for r in rows)/1e9:.2f} GB")


if __name__ == "__main__":
    main()
