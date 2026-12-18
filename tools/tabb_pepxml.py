"""PSM tables from D. Tabb's MSFragger pepXMLs (PXD000561 Pandey, PXD001945 CPTAC, PXD000865 Kuster), read straight out of the Drive zip.

    python3 -I tabb_pepxml.py ZIP OUTDIR [--procs N] [--only REGEX] [--strip SUFFIX]

--only keeps the members whose name matches; --strip removes SUFFIX from the run name (PXD000865 archives of
2026-12-09: `<run>-FT.pepXML` is the search of the Orbitrap MS2 of a RAW that also has ion-trap MS2).

The zip is untrusted input: members are only read (never extracted or executed); member names must be plain
`<run>.pepXML` (no directories). ElementTree does not resolve external entities.

Per member, OUTDIR/<run>.psms.tsv.gz: one row per spectrum_query (MSFragger topN 1):
scan, native_id, charge, peptide (plain sequence), expect, hyperscore, decoy (1 when every protein of the hit is
`rev_`), q. q = per-RAW target-decoy q-value on the MSFragger expect (sorted ascending; FDR = decoys/targets at
each complete score block, withholding calls without any observed decoys; q = running minimum from the worst end). The raw MSFragger pepXML carries no FDR of its own
(no PeptideProphet/Percolator), so this q is the identification criterion of the benchmark.
OUTDIR/summary.tsv: run, queries, targets, decoys, psms_1pct (targets with q <= 0.01), expect_1pct (largest
expect among them), member sha256 (of the decompressed pepXML).
"""
import math, itertools, tempfile, argparse, gzip, hashlib, os, re, sys, zipfile
import xml.etree.ElementTree as ET
from multiprocessing import Pool

NS = "{http://regis-web.systemsbiology.net/pepXML}"
SAFE = re.compile(r"^[A-Za-z0-9_.+-]+\.pepXML$")


def qvalues(rows):
    """rows: list of dicts with expect, decoy; sets r['q']."""
    for row in rows:
        if not math.isfinite(row["expect"]) or row["expect"] < 0:
            raise ValueError("Missing or invalid MSFragger expect score")
    # Walk from worst to best. A score threshold cannot split a tie.
    d = sum(r["decoy"] for r in rows)
    t = len(rows) - d
    if not d:
        for row in rows:
            row["q"] = 1.0
        return
    best = 1.0
    key = lambda row: row["expect"]
    for _, block in itertools.groupby(sorted(rows, key=key, reverse=True), key):
        best = min(best, d / t if t else 1.0)
        for row in block:
            row["q"] = best
            d -= row["decoy"]
            t -= 1 - row["decoy"]


def run_name(member, strip):
    if not SAFE.fullmatch(member):
        raise ValueError(f"Invalid member: {member!r}")
    run = member[:-len(".pepXML")]
    if strip and run.endswith(strip):
        run = run[:-len(strip)]
    if not run or run in (".", ".."):
        raise ValueError("Empty or invalid run name")
    return run


class Hasher:
    def __init__(self, f):
        self.f, self.h = f, hashlib.sha256()
    def read(self, n=-1):
        b = self.f.read(n); self.h.update(b); return b


def one(args):
    zpath, member, outdir, strip = args
    run = run_name(member, strip)
    rows = []
    with zipfile.ZipFile(zpath) as z, z.open(member) as raw:
        f = Hasher(raw)
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag != NS + "spectrum_query":
                continue
            hit = el.find(f"{NS}search_result/{NS}search_hit")
            if hit is not None:
                if hit.get("hit_rank") != "1":
                    raise ValueError(f"{member}: first hit is not rank 1")
                prots = [hit.get("protein", "")] + [a.get("protein", "") for a in hit.findall(NS + "alternative_protein")]
                if not all(prots):
                    raise ValueError(f"{member}: missing protein accession")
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
    if len({r["scan"] for r in rows}) != len(rows):
        raise ValueError(f"{member}: duplicate scan in top-1 search")
    qvalues(rows)
    if rows and not any(r["decoy"] for r in rows):
        print(f"{member}: no rev_ decoys observed, withholding calls", file=sys.stderr)
    tmp = os.path.join(outdir, f".{run}.psms.tsv.gz.tmp")
    with gzip.open(tmp, "wt") as o:
        o.write("scan\tnative_id\tcharge\tpeptide\texpect\thyperscore\tdecoy\tq\n")
        for r in sorted(rows, key=lambda r: r["scan"]):
            o.write(f"{r['scan']}\t{r['native_id']}\t{r['charge']}\t{r['peptide']}\t{r['expect']:.6g}\t"
                    f"{r['hyperscore']}\t{r['decoy']}\t{r['q']:.6g}\n")
    # Atomic no-clobber publication, even for direct callers of one().
    os.link(tmp, os.path.join(outdir, f"{run}.psms.tsv.gz"))
    os.unlink(tmp)
    ok = [r for r in rows if not r["decoy"] and r["q"] <= 0.01]
    return (run, len(rows), sum(1 for r in rows if not r["decoy"]), sum(r["decoy"] for r in rows), len(ok),
            max((r["expect"] for r in ok), default=float("nan")), f.h.hexdigest())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("zip"); ap.add_argument("outdir")
    ap.add_argument("--procs", type=int, default=16); ap.add_argument("--only", default="")
    ap.add_argument("--strip", default="")
    a = ap.parse_args()
    with zipfile.ZipFile(a.zip) as z:
        names = [n for n in z.namelist() if n.endswith(".pepXML")]
    bad = [n for n in names if not SAFE.match(n)]
    if bad:
        sys.exit(f"unexpected member names: {bad[:5]}")
    if a.only:
        rx = re.compile(a.only); names = [n for n in names if rx.search(n)]
    runs = [run_name(n, a.strip).casefold() for n in names]
    if not runs or len(set(runs)) != len(runs):
        sys.exit("No matching pepXMLs or duplicate normalized run names")
    destination = os.path.abspath(a.outdir)
    if os.path.exists(destination) and os.listdir(destination):
        sys.exit("Use a new or empty output directory")
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destination)) as temp:
        a.outdir = os.path.join(temp, "results")
        os.mkdir(a.outdir)
        process(a, names)
        os.rename(a.outdir, destination)


def process(a, names):
    with Pool(a.procs) as p:
        res = sorted(p.imap_unordered(one, [(a.zip, n, a.outdir, a.strip) for n in names]))
    if not any(r[3] for r in res):
        sys.exit("No rev_ decoys in selected archive members. Verify the search and prefix.")
    with open(os.path.join(a.outdir, "summary.tsv"), "w") as o:
        o.write("run\tqueries\ttargets\tdecoys\tpsms_1pct\texpect_1pct\tpepxml_sha256\n")
        for r in res:
            o.write("\t".join(str(x) if not isinstance(x, float) else f"{x:.6g}" for x in r) + "\n")
    print(f"{len(res)} pepXMLs, {sum(r[4] for r in res)} target PSMs at q <= 0.01")


if __name__ == "__main__":
    main()
