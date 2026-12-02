"""Exclusion list of PREREG-psm-v2 (section 2.1), built once at the G1 freeze.

    python3 -I exclude_psmv2.py CATALOG_SQLITE OUT_TSV V1_QCVAL_DIR ROOT [ROOT ...]

The v1 study's exclusion rules (exclude_qcval.py, PREREG-qc-validation section 3.4), rerun on today's trees and
mirror catalog, plus PREREG-psm-v2 section 2.1:
  v1-study     every PXD in the v1 study's files (V1_QCVAL_DIR = the harness's qcval/ of branch
               prereg/qc-validation): manifest-qcval.tsv, manifest-qcval-reserves-ext.tsv, exclude-qcval.tsv (all
               rows, Tier B included: read literally), g3/g3-replacements.tsv, g4/g4-replacements.tsv, and every PXD
               named in PREREG-qc-validation.md (its selection table and its named exclusion list); checked first
The lab rule of section 2.1 (labs that supplied a v1 test, interval, calibration or series PXD) needs the PRIDE
listing and is applied by select_psmv2.py. This study's own files (PREREG-psm-v2, psmv2/, psm-v2/) are not evidence.

CATALOG_SQLITE: a copy of the PRIDE mirror catalog (/ceph/ibmi/abi/data/PXD/catalog.sqlite).
ROOTs: the FASTag project trees whose text files are scanned for PXD accessions (output/, the bench harness
checkouts, the FASTag repository's acceptance/ and test/). Files of this preregistration are skipped.

Rules (in order; first match wins):
  named        the owner's list and the 22 SILAC held-out PXDs
  harness      a bench-harness data set (datasets/*.yaml under any root)
  prereg       named in the tree of a preregistered test (a directory holding a PREREG*.md, and its
               subdirectories), in a file whose name contains heldout, held-out or manifest, or in the harness's
               benchmarks/inputs/; files whose name contains "exclude" are not evidence (they list earlier uses)
  defaults     named in a development tree that set a tag-scoring, tolerance or E-value default
               (notes-archive/tag-score, lowres-benchmark, compltol, perf-exp, gaps-da files)
  fixture      named in the FASTag repository's test/ directory
  mirror>2     in the mirror catalog with more than 2 RAW-category files (touched runs)
  tierB        in the mirror catalog with 1-2 RAW-category files and none of the above: allowed; those files
               are listed in column touched_files and dropped from selection
  noted        named anywhere else in the scanned trees but not in the mirror (unknown use): excluded
Output columns: pxd, status (excluded|tierB), rule, touched_files (';'-joined), evidence (first file found).
"""
import os, re, sqlite3, sys

NAMED = """PXD000561 PXD001945 PXD067551 PXD045734 PXD003531 PXD020401
PXD031924 PXD039806 PXD042191 PXD046238 PXD047063 PXD048421 PXD054505 PXD056725 PXD061306 PXD061384
PXD064721 PXD065282 PXD065290 PXD066221 PXD066863 PXD079138 PXD079349 PXD079678 PXD079824 PXD086085
PXD087065 PXD087114""".split()
PXD = re.compile(rb"PXD\d{6}")
PREREG_NAME = re.compile(r"heldout|held-out|manifest", re.I)
DEFAULTS = re.compile(r"notes-archive/tag-score|lowres-benchmark|/compltol/|/perf-exp/|gaps[-_]?da|gapsda", re.I)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".worktrees", "target", "build"}
SELF = re.compile(r"PREREG-psm-v2|/psmv2/|/psm-v2/")


def prereg_trees(roots):
    trees = []
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            if any(f.startswith("PREREG") and f.endswith(".md") and not SELF.search(f) for f in files):
                trees.append(d.rstrip("/") + "/")
    return trees


BASE = "/"


def scan(roots):
    global BASE
    BASE = os.path.commonpath([os.path.abspath(r) for r in roots])
    hits = {}  # pxd -> {rule: first path}
    trees = prereg_trees(roots)
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for f in files:
                p = os.path.join(d, f)
                if SELF.search(p) or f.endswith((".gz", ".zip", ".png", ".jpg", ".pdf", ".docx", ".raw", ".mzML",
                                                 ".parquet", ".sqlite", ".bin", ".pyc", ".7z", ".tar")):
                    continue
                try:
                    if os.path.getsize(p) > 200_000_000:
                        continue
                    data = open(p, "rb").read()
                except OSError:
                    continue
                accs = set(m.decode() for m in PXD.findall(data))
                if not accs:
                    continue
                rel = os.path.relpath(p, BASE)
                kinds = ["noted"]
                if "/datasets/" in p and p.endswith(".yaml"):
                    kinds.append("harness")
                if "exclude" not in f.lower() and (PREREG_NAME.search(f) or "/benchmarks/inputs/" in p
                                                   or any(p.startswith(t) for t in trees)):
                    kinds.append("prereg")
                if DEFAULTS.search(p):
                    kinds.append("defaults")
                if "/FASTag/test/" in p:
                    kinds.append("fixture")
                for a in accs:
                    for k in kinds:
                        hits.setdefault(a, {}).setdefault(k, rel)
    return hits


V1_FILES = ["manifest-qcval.tsv", "manifest-qcval-reserves-ext.tsv", "exclude-qcval.tsv", "g3/g3-replacements.tsv",
            "g4/g4-replacements.tsv", "PREREG-qc-validation.md"]


def v1_study(d):
    s = set()
    for f in V1_FILES:
        s |= set(m.decode() for m in PXD.findall(open(os.path.join(d, f), "rb").read()))
    return s


def main():
    cat, out, v1dir, roots = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    V1 = v1_study(v1dir)
    db = sqlite3.connect(f"file:{cat}?mode=ro", uri=True)
    raw = {}
    for acc, name in db.execute("select accession, name from files where category = 'RAW' and deleted is null"):
        raw.setdefault(acc, []).append(name)
    mirror = {a for (a,) in db.execute("select accession from datasets")}
    hits = scan(roots)
    rows = []
    for a in sorted(set(hits) | mirror | set(NAMED) | V1):
        h = hits.get(a, {})
        touched = sorted(raw.get(a, []))
        if a in V1:
            rule, ev = "v1-study", ""
        elif a in NAMED:
            rule, ev = "named", ""
        else:
            rule = next((k for k in ("harness", "prereg", "defaults", "fixture") if k in h), None)
            ev = h.get(rule, "") if rule else ""
            if rule is None and a in mirror:
                rule = "mirror>2" if len(touched) > 2 else "tierB"
                ev = "catalog"
            elif rule is None:
                rule, ev = "noted", h.get("noted", "")
        status = "tierB" if rule == "tierB" else "excluded"
        rows.append((a, status, rule, ";".join(touched) if status == "tierB" else str(len(touched)), ev))
    with open(out, "w") as fh:
        fh.write("pxd\tstatus\trule\ttouched_files\tevidence\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")
    from collections import Counter
    print(Counter(r[2] for r in rows))


if __name__ == "__main__":
    main()
