"""Remove the verified, moved mzML conversions from the mirror through `pxd delete --derived-only` (owner-approved).

    python3 -I delete_moved_qcval.py MANIFEST_TSV LOG

Per accession: preview with --derived-only --files <raws of verified rows>; proceed only if every previewed item is
a conversion whose path is one of the manifest's verified mirror paths and the counts agree; then confirm with the
token. Anything else is reported and left alone.
"""
import csv, re, subprocess, sys
from collections import defaultdict

PXD = "/ceph/ibmi/abi/opt/pxd-mirror/bin/pxd"


def main():
    man, logp = sys.argv[1:3]
    rows = defaultdict(list)
    for r in csv.DictReader(open(man), delimiter="\t"):
        if r["status"] == "verified":
            rows[r["acc"]].append(r)
    log = open(logp, "a")
    for acc, rr in sorted(rows.items()):
        raws = [r["raw"] for r in rr]
        want = {r["mirror_path"] for r in rr}
        p = subprocess.run([PXD, "delete", acc, "--derived-only", "--files", *raws], capture_output=True, text=True)
        out = p.stdout + p.stderr
        items = [l.split("\t") for l in out.splitlines() if "\t" in l and not l.startswith("[")]
        tok = re.search(r"confirmation token (\w+)", out)
        ok = (tok and len(items) == len(want) and all(i[0] == "conversion" and i[-1] in want for i in items))
        log.write(f"== {acc}: preview {len(items)} items, manifest {len(want)}, {'OK' if ok else 'REFUSED'}\n{out}\n")
        if not ok:
            print(acc, "preview does not match the manifest: left alone"); continue
        d = subprocess.run([PXD, "delete", acc, "--derived-only", "--files", *raws, "--yes", "--confirm", tok.group(1)],
                           capture_output=True, text=True)
        log.write(d.stdout + d.stderr + "\n")
        print(acc, "removed" if d.returncode == 0 else f"delete rc={d.returncode}", len(items))


if __name__ == "__main__":
    main()
