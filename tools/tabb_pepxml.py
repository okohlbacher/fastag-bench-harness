"""PSM tables from D. Tabb's MSFragger pepXMLs (PXD000561 Pandey, PXD001945 CPTAC, PXD000865 Kuster), read straight out of the Drive zip.

    python3 -I tabb_pepxml.py ZIP OUTDIR [--procs N] [--only REGEX] [--strip SUFFIX]

--only keeps the members whose name matches; --strip removes SUFFIX from the run name (PXD000865 archives of
2026-12-09: `<run>-FT.pepXML` is the search of the Orbitrap MS2 of a RAW that also has ion-trap MS2).

The zip is untrusted input: members are only read (never extracted or executed); member names must be plain
`<run>.pepXML` (no directories). ElementTree does not resolve external entities.

Per member, OUTDIR/<run>.psms.tsv.gz: one row per spectrum_query (MSFragger topN 1):
scan, native_id, charge, peptide (plain sequence), expect, hyperscore, decoy (1 when every protein of the hit is
`rev_`), q. q = per-RAW target-decoy q-value on the MSFragger expect (sorted ascending; FDR = decoys/targets at
each cut; q = running minimum from the worst end). The raw MSFragger pepXML carries no FDR of its own
(no PeptideProphet/Percolator), so this q is the identification criterion of the benchmark.
OUTDIR/summary.tsv: run, queries, targets, decoys, psms_1pct (targets with q <= 0.01), expect_1pct (largest
expect among them), member sha256 (of the decompressed pepXML).
"""
import argparse, gzip, hashlib, os, re, sys, zipfile
import xml.etree.ElementTree as ET
from multiprocessing import Pool

NS = "{http://regis-web.systemsbiology.net/pepXML}"
SAFE = re.compile(r"^[A-Za-z0-9_.+-]+\.pepXML$")


def qvalues(rows):
    """rows: list of dicts with expect, decoy; sets r['q']."""
    order = sorted(range(len(rows)), key=lambda i: rows[i]["expect"])
    t = d = 0; fdr = [0.0] * len(order)
    for k, i in enumerate(order):
        if rows[i]["decoy"]:
            d += 1
        else:
            t += 1
        fdr[k] = d / t if t else 1.0
    m = 1.0
    for k in range(len(order) - 1, -1, -1):
        m = min(m, fdr[k]); rows[order[k]]["q"] = m


class Hasher:
    def __init__(self, f):
        self.f, self.h = f, hashlib.sha256()
    def read(self, n=-1):
        b = self.f.read(n); self.h.update(b); return b


def one(args):
    zpath, member, outdir, strip = args
    run = member[: -len(".pepXML")]
    if strip and run.endswith(strip):
        run = run[: -len(strip)]
    rows = []
    with zipfile.ZipFile(zpath) as z, z.open(member) as raw:
        f = Hasher(raw)
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag != NS + "spectrum_query":
                continue
            hit = el.find(f"{NS}search_result/{NS}search_hit")
            if hit is not None and hit.get("hit_rank", "1") == "1":
                prots = [hit.get("protein", "")] + [a.get("protein", "") for a in hit.findall(NS + "alternative_protein")]
                sc = {s.get("name"): s.get("value") for s in hit.findall(NS + "search_score")}
                nid = el.get("spectrumNativeID", "")
                m = re.search(r"scan=(\d+)", nid)
                rows.append(dict(scan=int(m.group(1)) if m else int(el.get("start_scan")), native_id=nid,
                                 charge=el.get("assumed_charge"), peptide=hit.get("peptide"),
                                 expect=float(sc.get("expect", "inf")), hyperscore=sc.get("hyperscore", ""),
                                 decoy=int(all(p.startswith("rev_") for p in prots))))
            el.clear()
        while f.read(1 << 20):   # hash to the end
            pass
    qvalues(rows)
    tmp = os.path.join(outdir, f".{run}.psms.tsv.gz.tmp")
    with gzip.open(tmp, "wt") as o:
        o.write("scan\tnative_id\tcharge\tpeptide\texpect\thyperscore\tdecoy\tq\n")
        for r in sorted(rows, key=lambda r: r["scan"]):
            o.write(f"{r['scan']}\t{r['native_id']}\t{r['charge']}\t{r['peptide']}\t{r['expect']:.6g}\t"
                    f"{r['hyperscore']}\t{r['decoy']}\t{r['q']:.6g}\n")
    os.replace(tmp, os.path.join(outdir, f"{run}.psms.tsv.gz"))
    ok = [r for r in rows if not r["decoy"] and r["q"] <= 0.01]
    return (run, len(rows), sum(1 for r in rows if not r["decoy"]), sum(r["decoy"] for r in rows), len(ok),
            max((r["expect"] for r in ok), default=float("nan")), f.h.hexdigest())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("zip"); ap.add_argument("outdir")
    ap.add_argument("--procs", type=int, default=16); ap.add_argument("--only", default="")
    ap.add_argument("--strip", default="")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    with zipfile.ZipFile(a.zip) as z:
        names = [n for n in z.namelist() if n.endswith(".pepXML")]
    bad = [n for n in names if not SAFE.match(n)]
    if bad:
        sys.exit(f"unexpected member names: {bad[:5]}")
    if a.only:
        rx = re.compile(a.only); names = [n for n in names if rx.search(n)]
    with Pool(a.procs) as p:
        res = sorted(p.imap_unordered(one, [(a.zip, n, a.outdir, a.strip) for n in names]))
    with open(os.path.join(a.outdir, "summary.tsv"), "w") as o:
        o.write("run\tqueries\ttargets\tdecoys\tpsms_1pct\texpect_1pct\tpepxml_sha256\n")
        for r in res:
            o.write("\t".join(str(x) if not isinstance(x, float) else f"{x:.6g}" for x in r) + "\n")
    print(f"{len(res)} pepXMLs, {sum(r[4] for r in res)} target PSMs at q <= 0.01")


if __name__ == "__main__":
    main()
