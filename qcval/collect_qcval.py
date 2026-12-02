"""Collect per-run and per-spectrum tables from run_qcval.py outputs (PREREG-qc-validation).

    python3 -I collect_qcval.py runs RUNS_ROOT TASKS_TSV OUT_DIR --roles R1,R2 --tag NAME [--spectra]
    python3 -I collect_qcval.py dev RUNS_ROOT TASKS_TSV OUT_DIR [--plans P1.json,P2.json] [--tasks-root DIR]
        [--tabb PXD=DIR,...] [--gate-n 20]

dev: G2. Writes into OUT_DIR
  runs-dev.tsv       run, pxd, class, role, n_ms2, n_tagged, observed (Sage), msfragger (Tabb pepXML, q<=0.01),
                     census_rows, instrument_model, instrument_serial_number, status
  spectra-dev.tsv.gz run, pxd, class, role, tagged, identified, identified_msfragger
  identity-gate.tsv  first N dev runs per PXD: frozen FASTag (mzML) vs development build census-xrea (vendor file)
  g2-summary.json    Sage rates per class, MSFragger rates on the same runs, per-PXD Spearman Sage vs MSFragger,
                     stop rule (Spearman < 0.8 in either data set)
Identified (Sage): rank 1, label 1 (target), spectrum_q <= 0.01, one per scan. Tagged: census best_evalue <= 0.01.
"""
import argparse, csv, gzip, json, os, re, sys
from collections import defaultdict


def scan_of(s):
    """Spectrum key shared by FASTag (census/tags) and Sage: Thermo scan number, else index, else the id."""
    m = re.search(r"precursor=(\d+)", s)       # Bruker: FASTag's precursor id == Sage/timsrust scannr (checked G3)
    if m:
        return int(m.group(1))
    if s.strip().isdigit():
        return int(s.strip())
    m = re.search(r"scan=(\d+)", s)
    if m:
        return int(m.group(1))
    m = re.search(r"index=(\d+)", s)
    return ("i", int(m.group(1))) if m else s.strip()


def qc_values(path):
    v = {}
    for line in open(path):
        c = line.rstrip("\n").split("\t")
        if len(c) >= 4 and c[0] == "qc":
            v[c[1]] = (c[2], c[3])
    return v


def sage_ids(path):
    ids = set()
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["rank"]] == "1" and c[ix["label"]] == "1" and float(c[ix["spectrum_q"]]) <= 0.01:
                s = scan_of(c[ix["scannr"]])
                if s is not None:
                    ids.add(s)
    return ids


def census_tagged(path):
    out = {}
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            s = scan_of(c[ix["spectrum"]])
            e = c[ix["best_evalue"]]
            out[s] = int(e != "" and float(e) <= 0.01)
    return out


def tabb_ids(path):
    ids = set()
    if not os.path.exists(path):
        return None
    with gzip.open(path, "rt") as f:
        h = f.readline().rstrip("\n").split("\t"); ix = {c: i for i, c in enumerate(h)}
        for line in f:
            c = line.rstrip("\n").split("\t")
            if c[ix["decoy"]] == "0" and float(c[ix["q"]]) <= 0.01:
                ids.add(int(c[ix["scan"]]))
    return ids


def spearman(x, y):
    def ranks(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    if len(x) < 3:
        return float("nan")
    rx, ry = ranks(x), ranks(y); n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def collect_runs(a):
    """Any role: per-run table and per-spectrum table (tagged, identified) for the tasks of the given roles."""
    roles = set(a.roles.split(","))
    tasks = [t for t in csv.DictReader(open(a.tasks), delimiter="\t") if t["role"] in roles]
    rows = []
    sp = gzip.open(os.path.join(a.out, f"spectra-{a.tag}.tsv.gz"), "wt")
    sp.write("run\tpxd\tclass\trole\ttagged\tidentified\n")
    for t in tasks:
        stem = re.sub(r"(\.d)?\.(raw|zip|7z|rar|tar|tar\.gz)$", "", t["file"], flags=re.I)
        d = os.path.join(a.runs_root, t["role"], t["pxd"], stem)
        rp = os.path.join(d, "record.json")
        rec = json.load(open(rp)) if os.path.exists(rp) else {}
        hp = os.path.join(d, "header.json")
        h = json.load(open(hp)) if os.path.exists(hp) else {}
        row = dict(run=stem, pxd=t["pxd"], stratum=t["stratum"], role=t["role"], status=rec.get("status", "missing"),
                   header_class=h.get("class", ""), header_ms2=h.get("ms2", ""), dia=h.get("dia", ""))
        row["class"] = t["class"] if t["class"] != "auto" else h.get("class", "")
        if row["status"] == "ok" and os.path.exists(os.path.join(d, "qc.tsv")):
            qc = qc_values(os.path.join(d, "qc.tsv"))
            row["n_tagged"] = int(qc["ms2_tagged_e001"][0]); row["n_ms2"] = int(qc["ms2_tagged_e001"][1])
            row["instrument_model"] = qc.get("instrument_model", ("", ""))[0]
            row["instrument_serial_number"] = qc.get("instrument_serial_number", ("", ""))[0]
            if os.path.exists(os.path.join(d, "results.sage.tsv.gz")):
                ids = sage_ids(os.path.join(d, "results.sage.tsv.gz"))
                tg = census_tagged(os.path.join(d, "tags.census.tsv.gz"))
                row["observed"] = len(ids & set(tg)); row["sage_ids_all"] = len(ids); row["census_rows"] = len(tg)
                row["joined_share"] = round(len(ids & set(tg)) / len(ids), 4) if ids else ""
                if a.spectra:
                    for k, g in tg.items():
                        sp.write(f"{stem}\t{t['pxd']}\t{row['class']}\t{t['role']}\t{g}\t{int(k in ids)}\n")
            if row["header_ms2"] and row.get("n_ms2"):
                row["count_mismatch"] = int(abs(row["header_ms2"] / row["n_ms2"] - 1) > 0.10)
        rows.append(row)
    sp.close()
    cols = ["run", "pxd", "stratum", "class", "role", "status", "header_class", "dia", "header_ms2", "n_ms2",
            "n_tagged", "census_rows", "observed", "sage_ids_all", "joined_share", "count_mismatch",
            "instrument_model", "instrument_serial_number"]
    with open(os.path.join(a.out, f"runs-{a.tag}.tsv"), "w") as o:
        o.write("\t".join(cols) + "\n")
        for r in rows:
            o.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")
    print({s_: sum(1 for r in rows if r["status"] == s_) for s_ in {r["status"] for r in rows}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode"); ap.add_argument("runs_root"); ap.add_argument("tasks"); ap.add_argument("out")
    ap.add_argument("--plans", default=""); ap.add_argument("--tasks-root", default="")
    ap.add_argument("--tabb", default=""); ap.add_argument("--gate-n", type=int, default=20)
    ap.add_argument("--roles", default=""); ap.add_argument("--tag", default="")
    ap.add_argument("--spectra", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.mode == "runs":
        return collect_runs(a)
    tabb = dict(x.split("=", 1) for x in a.tabb.split(",") if x)
    tasks = [t for t in csv.DictReader(open(a.tasks), delimiter="\t") if t["role"] == "dev"]
    runs, rates = [], defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # class: t_n, t_id, u_n, u_id, t_idF, u_idF
    sp = gzip.open(os.path.join(a.out, "spectra-dev.tsv.gz"), "wt")
    sp.write("run\tpxd\tclass\trole\ttagged\tidentified\tidentified_msfragger\n")
    for t in tasks:
        stem = re.sub(r"\.raw$", "", t["file"], flags=re.I)
        d = os.path.join(a.runs_root, "dev", t["pxd"], stem)
        rec = json.load(open(os.path.join(d, "record.json"))) if os.path.exists(os.path.join(d, "record.json")) else {}
        row = dict(run=stem, pxd=t["pxd"], **{"class": t["class"]}, role="dev", status=rec.get("status", "missing"))
        if row["status"] != "ok":
            runs.append(row); continue
        qc = qc_values(os.path.join(d, "qc.tsv"))
        row["n_tagged"] = int(qc["ms2_tagged_e001"][0]); row["n_ms2"] = int(qc["ms2_tagged_e001"][1])
        row["instrument_model"] = qc.get("instrument_model", ("", ""))[0]
        row["instrument_serial_number"] = qc.get("instrument_serial_number", ("", ""))[0]
        ids = sage_ids(os.path.join(d, "results.sage.tsv.gz"))
        tg = census_tagged(os.path.join(d, "tags.census.tsv.gz"))
        fr = tabb_ids(os.path.join(tabb.get(t["pxd"], ""), stem + ".psms.tsv.gz")) if t["pxd"] in tabb else None
        row["observed"] = len(ids & set(tg)); row["census_rows"] = len(tg)
        row["census_tagged"] = sum(tg.values())
        row["msfragger"] = len(fr & set(tg)) if fr is not None else ""
        if fr is None:
            row["status"] = "no-msfragger"
        r = rates[t["class"]]
        for s, g in tg.items():
            i = int(s in ids); f_ = int(fr is not None and s in fr)
            if g:
                r[0] += 1; r[1] += i; r[4] += f_
            else:
                r[2] += 1; r[3] += i; r[5] += f_
            sp.write(f"{stem}\t{t['pxd']}\t{t['class']}\tdev\t{g}\t{i}\t{'' if fr is None else f_}\n")
        runs.append(row)
    sp.close()
    cols = ["run", "pxd", "class", "role", "status", "n_ms2", "n_tagged", "census_rows", "census_tagged", "observed",
            "msfragger", "instrument_model", "instrument_serial_number"]
    with open(os.path.join(a.out, "runs-dev.tsv"), "w") as o:
        o.write("\t".join(cols) + "\n")
        for r in runs:
            o.write("\t".join(str(r.get(c, "")) for c in cols) + "\n")
    # identity gate: frozen FASTag (mzML) vs the census-xrea development build (vendor file)
    gate = []
    if a.plans:
        tid = {}
        for p in a.plans.split(","):
            for t in json.load(open(p))["tasks"]:
                if t.get("params_name") == "census":
                    tid[(t["dataset"], t["stem"])] = t["id"]
        per = defaultdict(int)
        for r in runs:
            if r["status"] not in ("ok", "no-msfragger") or per[r["pxd"]] >= a.gate_n:
                continue
            per[r["pxd"]] += 1
            k = tid.get((r["pxd"], r["run"]))
            ref = qc_values(os.path.join(a.tasks_root, k, "qc.tsv")) if k else {}
            rt, rn = (int(ref["ms2_tagged_e001"][0]), int(ref["ms2_tagged_e001"][1])) if "ms2_tagged_e001" in ref else ("", "")
            gate.append(dict(pxd=r["pxd"], run=r["run"], task=k or "", n_ms2=r["n_ms2"], n_tagged=r["n_tagged"],
                             ref_n_ms2=rn, ref_n_tagged=rt, same=(rn == r["n_ms2"] and rt == r["n_tagged"])))
        with open(os.path.join(a.out, "identity-gate.tsv"), "w") as o:
            ks = ["pxd", "run", "task", "n_ms2", "ref_n_ms2", "n_tagged", "ref_n_tagged", "same"]
            o.write("\t".join(ks) + "\n")
            for g in gate:
                o.write("\t".join(str(g[k]) for k in ks) + "\n")
    summ = dict(rates={}, rates_msfragger={}, crosscheck={}, identity_gate={})
    for c, (tn, ti, un, ui, tf, uf) in rates.items():
        summ["rates"][c] = dict(p_tagged=ti / tn if tn else None, p_untagged=ui / un if un else None,
                                p_all=(ti + ui) / (tn + un) if tn + un else None, n_tagged=tn, n_untagged=un)
        summ["rates_msfragger"][c] = dict(p_tagged=tf / tn if tn else None, p_untagged=uf / un if un else None)
    stop = False
    for pxd in sorted({r["pxd"] for r in runs}):
        rr = [r for r in runs if r["pxd"] == pxd and r["status"] == "ok" and r.get("msfragger") != ""]
        x = [r["observed"] for r in rr]; y = [r["msfragger"] for r in rr]
        rho = spearman(x, y)
        ratio = sorted(a_ / b for a_, b in zip(x, y) if b) if rr else []
        summ["crosscheck"][pxd] = dict(runs=len(rr), spearman_counts=rho,
                                       spearman_rates=spearman([r["observed"] / r["n_ms2"] for r in rr],
                                                               [r["msfragger"] / r["n_ms2"] for r in rr]),
                                       median_ratio_sage_over_msfragger=ratio[len(ratio) // 2] if ratio else None)
        stop |= not (rho >= 0.8)
    summ["stop_rule_triggered"] = stop
    if gate:
        summ["identity_gate"] = dict(runs=len(gate), identical=sum(g["same"] for g in gate))
    summ["status_counts"] = {s: sum(1 for r in runs if r["status"] == s) for s in {r["status"] for r in runs}}
    json.dump(summ, open(os.path.join(a.out, "g2-summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
