"""SILAC heavy Lys8/Arg10 call (new evaluator; no earlier evaluation existed).

Per run: FASTag -label_out heavy section (K8.share, R10.share, K/R tag counts, gate) and label_call silac,
against truth derived here from the deposited FragPipe protein_<sample>.tsv of the same sample (manifest
role truth): heavy = the column "Razor Assigned Modifications" holds at least `min_heavy_entries`
K(8.0142) + R(10.0083) entries. Run <-> table by sample key (run name between '30SPD_' and '_S<n>-',
FC_/FiC_ dropped, lower case without '_'; protein_<key>.tsv likewise).
Scores: call_ok = (label_call silac != none) == truth heavy; also reported: K8/R10 shares for heavy vs light runs.
Writes calls.tsv and summary.tsv.
"""
import csv, os, re
from _labelreport import report, v, write


def key_run(stem):
    m = re.search(r"30SPD_(?:FC_|FiC_)?(.*?)_S\d+-", stem) or re.search(r"(?:FiC_)?30SPD_(.*?)_S\d+-", stem)
    s = m.group(1) if m else stem
    s = re.sub(r"^(FC|FiC)_", "", s)
    return s.replace("_", "").lower()


def key_table(name):
    return name[len("protein_"):-len(".tsv")].replace("_", "").lower()


def truth_counts(path):
    heavy = total = 0
    for r in csv.DictReader(open(path), delimiter="\t"):
        for m in (r.get("Razor Assigned Modifications") or "").split(","):
            m = m.strip()
            if not m:
                continue
            total += 1
            if re.search(r"K\(8\.014|R\(10\.008", m):
                heavy += 1
    return heavy, total


def evaluate(tasks, bm, ev, out, here):
    import sys
    sys.path.insert(0, here)   # python3 -I does not put the script directory on sys.path
    import bench
    cfg = bench.load_config(os.path.join(here, "config.yaml"))
    man = bench.load_manifest(cfg, bm["dataset"]); b = bench.backend_cfg(cfg, None)
    tables = {key_table(n): (r["path"] if os.path.isabs(r["path"]) else os.path.join(b["data"], bm["dataset"], r["path"]))
              for n, r in man.items() if n.startswith("protein_") and r["role"] == "truth"}
    mn = int(ev.get("min_heavy_entries", 20)); rows = []
    for t in sorted(tasks, key=lambda t: t["stem"]):
        k = key_run(t["stem"]); tp = tables.get(k)
        h, n = truth_counts(tp) if tp else (None, None)
        th = None if h is None else h >= mn
        lab = report(os.path.join(t["out"], "label.tsv"))
        silac = v(lab, "label_call", "silac"); called = silac not in ("none", "NA")
        rows.append(dict(run=t["stem"], sample_key=k, truth_table=os.path.basename(tp) if tp else "none",
                         truth_heavy_entries=h, truth_mod_entries=n, truth_heavy=th,
                         K8_share=v(lab, "heavy", "K8.share"), R10_share=v(lab, "heavy", "R10.share"),
                         K_tags=v(lab, "heavy", "K.tags"), R_tags=v(lab, "heavy", "R.tags"), gate=v(lab, "heavy", "gate"),
                         label_call=v(lab, "label_call", "label"), silac_call=silac,
                         call_ok="n/a" if th is None else str(called == th)))
    write(os.path.join(out, "calls.tsv"), list(rows[0]), rows)
    s = [dict(truth_heavy=str(x), runs=sum(1 for r in rows if r["truth_heavy"] == x),
              called_silac=sum(1 for r in rows if r["truth_heavy"] == x and r["silac_call"] not in ("none", "NA")),
              correct=sum(1 for r in rows if r["truth_heavy"] == x and r["call_ok"] == "True")) for x in (True, False)]
    write(os.path.join(out, "summary.tsv"), ["truth_heavy", "runs", "called_silac", "correct"], s)
