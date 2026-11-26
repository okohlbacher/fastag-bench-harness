"""FFPE mass-shift survey per antigen-retrieval condition: reuses item3-bruker ffpe_aggregate.py, ffpe_stats.py and
ffpe_tables.py unchanged. View: out/SA_xx/{counts.tsv,delta.tsv,rc} per task; run -> condition from the deposited
Metadata_Glycerol_Nordmann_et_al.csv (PXD040281 manifest). Writes runs.tsv, shifts.tsv, conditions.tsv,
conditions_runs.tsv, condition_tests.tsv, tables.md.
"""
import os, re, shutil, subprocess, sys
from _common import vendor


def evaluate(tasks, bm, ev, out, here):
    bench = sys.modules["__main__"]   # bench.py itself (python -I does not put its folder on sys.path)
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"])
    b = bench.backend_cfg(cfg, None)
    meta = man["Metadata_Glycerol_Nordmann_et_al.csv"]
    meta_p = meta["path"] if os.path.isabs(meta["path"]) else os.path.join(b["data"], bm["dataset"], meta["path"])
    view = os.path.join(out, ".view", "out")
    for t in tasks:
        sa = re.search(r"_(SA_\d+)_", t["input"]).group(1); d = os.path.join(view, sa); os.makedirs(d)
        for f in ("counts.tsv", "delta.tsv"):
            os.symlink(os.path.join(t["out"], f), os.path.join(d, f))
        open(os.path.join(d, "rc"), "w").write("0\n")
    with open(os.path.join(out, "aggregate.log"), "w") as lg:
        vendor(here, "item3-bruker/ffpe_aggregate.py", view, meta_p, out, stdout=lg)
    with open(os.path.join(out, "stats.log"), "w") as lg:
        vendor(here, "item3-bruker/ffpe_stats.py", out, stdout=lg)
    with open(os.path.join(out, "tables.md"), "w") as lg:
        vendor(here, "item3-bruker/ffpe_tables.py", out, stdout=lg)
    shutil.rmtree(os.path.join(out, ".view"))
