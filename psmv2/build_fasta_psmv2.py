"""FASTA per PXD for PREREG-psm-v2 section 3 = PREREG-qc-validation section 4 (the v1 study's build_fasta_qcval.py,
docstring only changed; UniProt release recorded; built once, then read-only).

    python3 -I build_fasta_psmv2.py PXD_ORGANISMS_TSV FASTA_DIR OUT_MAP_TSV

Reviewed canonical entries for human (UP000005640) and mouse (UP000000589); the whole reference proteome
otherwise; concatenated for multi-organism projects; plus cRAP (FASTA_DIR/crap.tagged.fasta). Writes
pxd -> fasta map and SHA256SUMS-proteomes.
"""
import csv, hashlib, os, sys, urllib.request

REVIEWED = {"UP000005640", "UP000000589"}


def fetch(upid, path):
    q = f"%28proteome%3A{upid}%29" + ("%20AND%20%28reviewed%3Atrue%29" if upid in REVIEWED else "")
    url = f"https://rest.uniprot.org/uniprotkb/stream?format=fasta&query={q}"
    with urllib.request.urlopen(url, timeout=600) as r:
        rel = r.headers.get("X-UniProt-Release", "")
        data = r.read()
    open(path + ".part", "wb").write(data); os.replace(path + ".part", path)
    return rel


def main():
    org, d, out = sys.argv[1:4]
    crap = open(os.path.join(d, "crap.tagged.fasta"), "rb").read()
    rels, rows = {}, []
    for r in csv.DictReader(open(org), delimiter="\t"):
        parts = []
        for up in r["upids"].split(","):
            p = os.path.join(d, f"uniprot-{up}{'-sp' if up in REVIEWED else ''}.fasta")
            if not os.path.exists(p):
                rels[up] = fetch(up, p)
            parts.append(p)
        name = "+".join(os.path.basename(p)[8:-6] for p in parts) + "-crap.fasta"
        comb = os.path.join(d, name)
        if not os.path.exists(comb):
            with open(comb + ".part", "wb") as o:
                for p in parts:
                    o.write(open(p, "rb").read())
                o.write(crap)
            os.replace(comb + ".part", comb)
        rows.append((r["pxd"], comb))
    with open(out, "w") as o:
        o.write("pxd\tfasta\n")
        for a, p in rows:
            o.write(f"{a}\t{p}\n")
    with open(os.path.join(d, "SHA256SUMS-proteomes"), "a") as o:
        for p in sorted({p for _, p in rows}):
            n = open(p, "rb").read().count(b">")
            o.write(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.basename(p)}  entries={n}\n")
        for up, rel in rels.items():
            o.write(f"# {up} UniProt release {rel}\n")


if __name__ == "__main__":
    main()
