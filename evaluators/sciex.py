"""SCIEX identifiability (PXD079630): reuses item6-sciex analyze.py and census_ident.py (labels) unchanged.

Per run: census arm (tags.census.tsv) + sage-closed arm (results.sage.tsv). The view is the item6 layout
<D>/runs/<run>/fastag_joint/{tags.census.tsv,labels.tsv}, <D>/tools/census_ident.py, <D>/mzid/<stem>.mzid
(deposited Mascot, only if the mirror holds it). labels.tsv = census_ident.py labels (exact join, q <= 0.01).
analyze.py reads the census column `identified`, which only exists with -census_ids (an idXML/mzid of the run;
native Sage writes TSV): when it is absent the view's census copy gets an empty `identified` column and the
output column idxml_identified_agree is replaced by NA. Writes per_run.tsv, deciles.tsv, mascot.tsv, runs.tsv,
summary.json, labels/<run>.labels.json.
"""
import csv, os, shutil
from _common import vendor


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"]); b = bench.backend_cfg(cfg, None)
    D = os.path.join(out, ".view"); os.makedirs(os.path.join(D, "tools")); os.makedirs(os.path.join(D, "mzid"))
    shutil.copyfile(os.path.join(here, "evaluators", "vendor", "item6-sciex", "census_ident.py"),
                    os.path.join(D, "tools", "census_ident.py"))
    by = {}
    for t in tasks:
        by.setdefault(t["stem"], {})[t["params_name"]] = t
    os.makedirs(os.path.join(out, "labels")); added = False
    for run, a in sorted(by.items()):
        if "census" not in a or "sage-closed" not in a:
            continue
        F = os.path.join(D, "runs", run, "fastag_joint"); os.makedirs(F)
        src = os.path.join(a["census"]["out"], "tags.census.tsv"); dst = os.path.join(F, "tags.census.tsv")
        with open(src) as f:
            head = f.readline().rstrip("\n").split("\t")
        if "identified" in head:
            os.symlink(src, dst)
        else:
            added = True
            with open(src) as f, open(dst, "w") as o:
                o.write(f.readline().rstrip("\n") + "\tidentified\n")
                for line in f:
                    o.write(line.rstrip("\n") + "\t\n")
        with open(os.path.join(out, "labels", run + ".labels.json"), "w") as lj:
            vendor(here, "item6-sciex/census_ident.py", "labels", "--census", dst, "--sage",
                   os.path.join(a["sage-closed"]["out"], "results.sage.tsv"), "--mzml", run + ".mzML",
                   "--out", os.path.join(F, "labels.tsv"), stdout=lj)
        stem = run.split("__")[0]; m = man.get(stem + ".mzid")
        if m and m.get("status") == "ok":
            os.symlink(os.path.join(b["data"], bm["dataset"], m["path"]), os.path.join(D, "mzid", stem + ".mzid"))
    with open(os.path.join(out, "summary.log"), "w") as lg:
        vendor(here, "item6-sciex/analyze.py", D, out, stdout=lg)
    if added:
        p = os.path.join(out, "per_run.tsv"); rows = list(csv.reader(open(p), delimiter="\t"))
        i = rows[0].index("idxml_identified_agree")
        for r in rows[1:]:
            r[i] = "NA"
        with open(p, "w") as f:
            f.writelines("\t".join(r) + "\n" for r in rows)
    os.unlink(os.path.join(out, "runs.tsv")) if os.path.exists(os.path.join(out, "runs.tsv")) else None
    shutil.rmtree(D)
