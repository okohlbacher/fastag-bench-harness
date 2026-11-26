"""Broccoli (PXD069532): reuses features-1.16/item5-broccoli 00_xlsx2tsv.py and 05_analyze.py unchanged.

View: runs/<run>.{A,B}.* (task outputs of arms A and B), db/{plant,micro,outgrp}.fasta (item5 databases,
manifest role reference), pride/TS.<sheet>.tsv (00_xlsx2tsv.py on the mirrored TS.xlsx). Writes the tables
05_analyze.py writes (into out/) and analyze.log (its stdout).
"""
import os, shutil
from _common import vendor


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"]); b = bench.backend_cfg(cfg, None)
    path = lambda r: r["path"] if os.path.isabs(r["path"]) else os.path.join(b["data"], bm["dataset"], r["path"])
    view = os.path.join(out, ".view"); runs, db, pr = (os.path.join(view, x) for x in ("runs", "db", "pride"))
    for d in (runs, db, pr):
        os.makedirs(d)
    for t in tasks:
        arm = t["params_name"]
        for f in os.listdir(t["out"]):
            if f.startswith(arm + "."):
                os.symlink(os.path.join(t["out"], f), os.path.join(runs, f"{t['stem']}.{f}"))
    for f in ("plant.fasta", "micro.fasta", "outgrp.fasta"):
        os.symlink(path(man[f]), os.path.join(db, f))
    with open(os.path.join(out, "xlsx2tsv.log"), "w") as lg:
        vendor(here, "item5-broccoli/00_xlsx2tsv.py", path(man["TS.xlsx"]), os.path.join(pr, "TS"), stdout=lg)
    res = os.path.join(out, "tables"); os.makedirs(res)
    with open(os.path.join(out, "analyze.log"), "w") as lg:
        vendor(here, "item5-broccoli/05_analyze.py", runs, db, pr, res, str(ev.get("emax", 0.1)), stdout=lg)
    shutil.rmtree(view)
