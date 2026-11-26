"""SCIEX identifiability (PXD079630): reuses item6-sciex analyze.py and census_ident.py (labels) unchanged.

Benchmark key evaluate.pairs: [{name, census: <arm>, sage: <arm>}]. For each pair, per run: the census arm's
tags.census.tsv joined (census_ident.py labels: exact native-id join, q <= 0.01) with the Sage arm's
results.sage.tsv. Runs of different arms are matched by a run key: <wiff base>#<sample index>
(Drive mzML <base>__[k-]<base>_<k>.mzML, msconvert <base>.mzML = sample 1 or <base>-<sample name>.mzML).
The per-pair view is the item6 layout <D>/runs/<run>/fastag_joint/{tags.census.tsv,labels.tsv}, run named
<base>__<base>_<k>; <D>/mzid/<base>.mzid = the deposited Mascot result from the mirror (when there).
analyze.py reads the census column `identified`, which only exists with -census_ids: when absent the view's
census copy gets an empty `identified` column and idxml_identified_agree is set to NA.

Writes <pair>/{per_run,deciles,mascot}.tsv + summary.json + labels/, compare.tsv (run key x pair: ms2,
sage_identified, rate, AUC) and ms2_check.tsv (every census input: FASTag MS2 count, ok = MS2 > 0).
"""
import csv, json, os, re, shutil
from _common import vendor


def run_key(stem):
    s = stem.split("/")[-1]
    if "__" in s:                                   # Drive: <base>__<base>_<k> or <base>__<k>-<base>_<k>
        base, rest = s.split("__", 1)
        return f"{base}#{re.search(r'_(\d+)$', rest).group(1)}"
    # msconvert multi-sample wiff: <base>-<sample name>.mzML, then <base>-<sample name> (k).mzML for repeats
    m = re.match(r"^(.+?)-(.+?)(?: \((\d+)\))?$", s)
    if m and m.group(2).startswith(m.group(1)):
        return f"{m.group(1)}#{m.group(3) or 1}"
    return f"{s}#1"


def ms2_of(task):
    log = open(os.path.join(task["out"], "fastag.log"), errors="replace").read()
    m = re.search(r"(\d+) MS2 spectra", log)
    return int(m.group(1)) if m else 0


def one_pair(here, pair, tasks, man, data_root, ds, out):
    by = {}
    for t in tasks:
        if t["params_name"] in (pair["census"], pair["sage"]):
            by.setdefault(run_key(t["stem"]), {})[t["params_name"]] = t
    D = os.path.join(out, ".view"); os.makedirs(os.path.join(D, "tools")); os.makedirs(os.path.join(D, "mzid"))
    shutil.copyfile(os.path.join(here, "evaluators", "vendor", "item6-sciex", "census_ident.py"),
                    os.path.join(D, "tools", "census_ident.py"))
    os.makedirs(os.path.join(out, "labels")); added = False; n = 0
    for key, a in sorted(by.items()):
        if pair["census"] not in a or pair["sage"] not in a:
            continue
        base, k = key.split("#"); run = f"{base}__{base}_{k}"; n += 1
        F = os.path.join(D, "runs", run, "fastag_joint"); os.makedirs(F)
        src = os.path.join(a[pair["census"]]["out"], "tags.census.tsv"); dst = os.path.join(F, "tags.census.tsv")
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
        sage = a[pair["sage"]]
        with open(os.path.join(out, "labels", run + ".labels.json"), "w") as lj:
            vendor(here, "item6-sciex/census_ident.py", "labels", "--census", dst, "--sage",
                   os.path.join(sage["out"], "results.sage.tsv"), "--mzml", os.path.basename(sage["input"]),
                   "--out", os.path.join(F, "labels.tsv"), stdout=lj)
        m = man.get(base + ".mzid")
        if m and m.get("status") == "ok" and not os.path.exists(os.path.join(D, "mzid", base + ".mzid")):
            os.symlink(os.path.join(data_root, ds, m["path"]), os.path.join(D, "mzid", base + ".mzid"))
    if n == 0:
        shutil.rmtree(D); return 0
    with open(os.path.join(out, "summary.log"), "w") as lg:
        vendor(here, "item6-sciex/analyze.py", D, out, stdout=lg)
    if added:
        p = os.path.join(out, "per_run.tsv"); rows = list(csv.reader(open(p), delimiter="\t"))
        i = rows[0].index("idxml_identified_agree")
        for r in rows[1:]:
            r[i] = "NA"
        with open(p, "w") as f:
            f.writelines("\t".join(r) + "\n" for r in rows)
    for f in ("runs.tsv", "summary.log"):
        if os.path.exists(os.path.join(out, f)):
            os.unlink(os.path.join(out, f))
    shutil.rmtree(D)
    return n


def evaluate(tasks, bm, ev, out, here):
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"]); b = bench.backend_cfg(cfg, None)
    pairs = ev.get("pairs") or [{"name": "default", "census": "census", "sage": "sage-closed"}]
    census_arms = {p["census"] for p in pairs}
    with open(os.path.join(out, "ms2_check.tsv"), "w") as f:
        f.write("arm\tinput\tms2\tok\n")
        for t in sorted(tasks, key=lambda t: (t["params_name"], t["input"])):
            if t["params_name"] in census_arms:
                n = ms2_of(t); f.write(f"{t['params_name']}\t{t['input']}\t{n}\t{n > 0}\n")
    comp = {}
    for p in pairs:
        od = os.path.join(out, p["name"]); os.makedirs(od)
        if one_pair(here, p, tasks, man, b["data"], bm["dataset"], od):
            for r in csv.DictReader(open(os.path.join(od, "per_run.tsv")), delimiter="\t"):
                comp.setdefault(r["run"], {})[p["name"]] = r
    cols = ["ms2", "sage_identified", "rate", "auc_ident_unweighted", "top10_rate"]
    with open(os.path.join(out, "compare.tsv"), "w") as f:
        f.write("run\t" + "\t".join(f"{p['name']}_{c}" for p in pairs for c in cols) + "\n")
        for run in sorted(comp):
            f.write(run + "\t" + "\t".join(comp[run].get(p["name"], {}).get(c, "NA") for p in pairs for c in cols) + "\n")
