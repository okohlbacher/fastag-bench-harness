"""Blind mod search vs MSFragger: reuses features-1.16/item1-dev/compare_open.py unchanged.

View: msf/<run>.tsv (the MSFragger truth of the same runs, from the PXD045734 manifest, role truth) and
fa/<run>.spectra.tsv + fa/<run>.delta.tsv (task outputs). Writes summary.tsv and watch_spectra.tsv.
"""
import csv, os, shutil, sys
from _common import vendor


def evaluate(tasks, bm, ev, out, here):
    bench = sys.modules["__main__"]   # bench.py itself (python -I does not put its folder on sys.path)
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    view = os.path.join(out, ".view"); msf, fa = os.path.join(view, "msf"), os.path.join(view, "fa")
    os.makedirs(msf); os.makedirs(fa)
    for t in tasks:
        run = t["stem"]; truth = man.get(run + ".tsv")
        if not truth or truth["role"] != "truth":
            raise SystemExit(f"no MSFragger truth for {run}")
        os.symlink(truth["path"], os.path.join(msf, run + ".tsv"))
        for f in ("spectra", "delta"):
            os.symlink(os.path.join(t["out"], f + ".tsv"), os.path.join(fa, f"{run}.{f}.tsv"))
    vendor(here, "item1-dev/compare_open.py", msf, fa, os.path.join(out, ""))
    shutil.rmtree(view)
