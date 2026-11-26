"""Species workflow evaluation: reuses pxd046053-species/scripts/collect.py unchanged on a view of the task outputs.

Writes per_file.tsv and genus_long.tsv (backend-invariant: counts, calls) and timing.tsv (wall, RSS).
Benchmark keys: evaluate.selection = the pilot selection TSV (columns file, stratum, bv_status, nugent, sti).
"""
import json, os, shutil
from _common import gnu_time, record, split_timing, vendor


def evaluate(tasks, bm, ev, out, here):
    view = os.path.join(out, ".view"); os.makedirs(view)
    for t in tasks:
        b = t["input"].rsplit(".", 1)[0]; rec = record(t); o = t["out"]
        shutil.copyfile(os.path.join(o, "fastag.log"), os.path.join(view, b + ".log"))
        open(os.path.join(view, b + ".time"), "w").write(gnu_time(rec))
        if os.path.exists(os.path.join(o, "species.tsv")):
            os.symlink(os.path.join(o, "species.tsv"), os.path.join(view, b + ".species.tsv"))
        s = json.load(open(os.path.join(o, "tags.summary.json")))
        open(os.path.join(view, b + ".tagged_spectra"), "w").write(f"{s['tagged_spectra']}\n")
        open(os.path.join(view, b + ".tag_rows"), "w").write(f"{s['tag_rows'] + 1}\n")
    sel = os.path.join(here, "benchmarks", ev["selection"])
    vendor(here, "pxd046053-species/collect.py", view, sel, os.path.join(out, ".raw"))
    split_timing(os.path.join(out, ".raw.per_file.tsv"), os.path.join(out, "per_file.tsv"), os.path.join(out, "timing.tsv"), ["file"])
    os.replace(os.path.join(out, ".raw.genus_long.tsv"), os.path.join(out, "genus_long.tsv"))
    os.unlink(os.path.join(out, ".raw.per_file.tsv")); shutil.rmtree(view)
