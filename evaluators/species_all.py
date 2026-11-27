"""Species workflow on a whole data set: per run MS2, tag rows, tagged spectra, spectra with taxon evidence,
Homo and non-Homo evidence, and the top genus calls (rank, name, observed, q-value) from species.tsv.
(The pilot evaluator, species.py, needs the pilot selection table with strata; this one needs none.)
Writes per_run.tsv (backend-invariant), genus_long.tsv and timing.tsv.
"""
import csv, json, os, re


def evaluate(tasks, bm, ev, out, here):
    pr = open(os.path.join(out, "per_run.tsv"), "w"); gl = open(os.path.join(out, "genus_long.tsv"), "w")
    tm = open(os.path.join(out, "timing.tsv"), "w")
    pr.write("run\tms2\ttag_rows\ttagged_spectra\tevidence_spectra\thomo\tnonhomo_share\ttop_nonhomo_genus\n")
    gl.write("run\trank_order\trank\ttaxid\tname\tobserved\tqvalue\n"); tm.write("run\thost\twall_s\tpeak_rss_mb\tstage_s\n")
    for t in sorted(tasks, key=lambda t: t["stem"]):
        o = t["out"]; log = open(os.path.join(o, "fastag.log"), errors="replace").read()
        g = lambda p: (lambda m: int(m.group(1)) if m else None)(re.search(p, log))
        ms2, ev_ = g(r"(\d+) MS2 spectra, \d+ tags"), g(r"Species: (\d+) spectra contributed taxon evidence")
        s = json.load(open(os.path.join(o, "tags.summary.json")))
        rows = list(csv.DictReader(open(os.path.join(o, "species.tsv")), delimiter="\t")) if os.path.exists(os.path.join(o, "species.tsv")) else []
        homo = next((int(r["observed"]) for r in rows if r["name"] == "Homo"), 0)
        top = next((r["name"] for r in rows if r["name"] != "Homo"), "")
        share = f"{(ev_ - homo) / ev_:.4f}" if ev_ else "NA"
        pr.write(f"{t['stem']}\t{ms2}\t{s['tag_rows']}\t{s['tagged_spectra']}\t{ev_}\t{homo}\t{share}\t{top}\n")
        for i, r in enumerate(rows, 1):
            gl.write(f"{t['stem']}\t{i}\t{r['rank']}\t{r['taxid']}\t{r['name']}\t{r['observed']}\t{r['qvalue']}\n")
        rec = json.load(open(os.path.join(o, "record.json")))
        tm.write(f"{t['stem']}\t{rec['host']}\t{rec['wall_s']}\t{rec['peak_rss_kb'] / 1024:.0f}\t{rec['stage_s']}\n")
    for f in (pr, gl, tm):
        f.close()
