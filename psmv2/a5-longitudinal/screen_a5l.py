"""A5-L candidate screen (SELECTION-RULE-A5L.md), metadata only: PRIDE listing pages + per-candidate file lists.

    python3 -I screen_a5l.py LISTING_DIR FILELIST_CACHE EXCLUDE_TSV V1_LABS_TSV OUT_DIR [--v2]

--v2 (rule revision A5L-R1, metadata only, see SELECTION-RULE-A5L.md): a project whose title names both a QC word and a
standard digest counts every raw file as a standard run; dates are also read as yyyy_mm_dd / yyyy-mm-dd; runs are
grouped by an instrument token in the file name (model + number), and the largest group is the series.

Stage 1 (listing): QC word, standard digest, S1-S3 instrument, no DIA/targeted word, no LC-method comparison, trypsin.
Stage 2 (file list, /pride/ws/archive/v3/projects/<acc>/files/all, cached): >= 15 raw files of the standard (name), span
>= 28 days by file-name dates (or "dates unknown"), a deposited search output. Exclusions: exclude-psmv2.tsv (the
frozen study's 17,157 PXDs incl. v1), PXD014124, v1 lab keys; the tree grep is done afterwards on the candidates.
Writes OUT_DIR/stage1.tsv, OUT_DIR/candidates.tsv (every stage-1 project with its stage-2 verdict and reasons).
"""
import collections, csv, datetime, hashlib, json, os, re, sys, time, urllib.request

QC = re.compile(r"\b(quality control|qc|longitudinal|system suitability|performance monitoring|instrument performance|"
                r"standard runs?)\b", re.I)
DIGEST = re.compile(r"\b(hela|k562|hek\s?-?293\w*|yeast|e\.?\s?coli|escherichia coli|saccharomyces)\b|"
                    r"\b(pierce|promega|thermo|waters|bruker)\b[^.]{0,60}?\b(digest|standard)s?\b", re.I)
DIA = re.compile(r"\b(dia|swath|dia-?pasef|diapasef|data[- ]independent|prm|srm|mrm|parallel reaction monitoring|"
                 r"selected reaction monitoring|multiple reaction monitoring)\b", re.I)
LCTERM = r"(columns?|gradients?|methods?|instruments?|lc|chromatograph\w*|settings?|flow rates?|resolutions?)"
CMPTERM = r"(comparisons?|compared|comparing|compare|vs\.?|versus|optimi[sz]\w*|benchmark\w*)"
METHODCMP = re.compile(rf"\b{LCTERM}\W+(?:\w+\W+){{0,4}}?{CMPTERM}\b|\b{CMPTERM}\W+(?:\w+\W+){{0,4}}?{LCTERM}\b", re.I)
INSTR = {"S1": re.compile(r"q exactive|exploris|orbitrap fusion|lumos|eclipse|ascend|orbitrap id-x", re.I),
         "S2": re.compile(r"\bltq\b|velos|orbitrap elite|ltq orbitrap|ltq ft", re.I),
         "S3": re.compile(r"timstof", re.I)}
ENZ_OTHER = re.compile(r"\b(chymotrypsin|lys-?c only|glu-?c|asp-?n|pepsin|proteinase k|elastase|thermolysin)\b", re.I)
TRYP = re.compile(r"trypsin|tryptic", re.I)
RAW = re.compile(r"\.(raw|d\.zip|d\.tar|d\.7z|d\.rar|d)$", re.I)
STD = re.compile(r"hela|k562|hek|yeast|ecoli|e\.coli|e_coli|(?:^|[_\-. ])(qc|std|standard)(?:$|[_\-. 0-9])", re.I)
BAD = re.compile(r"(?:^|[_\-. ])(dia|swath|diapasef|prm|srm|mrm|blank|blk|wash|clean|empty|test|lib|library|gpf)"
                 r"(?:$|[_\-. 0-9])", re.I)
SEARCH = re.compile(r"msms|evidence|txt\.zip|combined|\.mzid|mzidentml|\.mztab|pepxml|pep\.xml|\.pdresult|\.msf$|"
                    r"psm\.tsv|peptides?\.txt|proteingroups|search|results?|\.dat$|\.zip$", re.I)
D8 = re.compile(r"(?<!\d)(20[12]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")
D8S = re.compile(r"(?<!\d)(20[12]\d)[_-](0[1-9]|1[0-2])[_-](0[1-9]|[12]\d|3[01])(?!\d)")
INSTR_TOKEN = re.compile(r"((?:q-?exactive|exactive|exploris|orbitrap|lumos|fusion|eclipse|ascend|timstof|velos|elite)"
                         r"[-\w]*?)_(\d+|invalid_sn_\d+)(?=[_.])", re.I)
V2 = "--v2" in sys.argv
D6 = re.compile(r"(?<!\d)([12]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)")


def lab_key(p):   # select_psmv2.py's rule
    pi = (p.get("labPIs") or [{}])[0]
    sub = (p.get("submitters") or [{}])[0]
    k = (pi.get("lastName", "") + "|" + (pi.get("affiliation") or sub.get("affiliation") or "")).lower()
    k = re.sub(r"[^a-z|]", "", k)[:60]
    return hashlib.sha1(k.encode()).hexdigest()[:10]


def fdate(name):
    m = D8.search(name) or (D8S.search(name) if V2 else None)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    m = D6.search(name)
    if m:
        try:
            return datetime.date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    return None


def files(acc, cache):
    p = os.path.join(cache, acc + ".files.json")
    if not os.path.exists(p):
        url = f"https://www.ebi.ac.uk/pride/ws/archive/v3/projects/{acc}/files/all"
        for k in range(5):
            try:
                data = urllib.request.urlopen(url, timeout=300).read(); json.loads(data)
                open(p + ".part", "wb").write(data); os.replace(p + ".part", p); break
            except (OSError, ValueError):
                time.sleep(15 * (k + 1))
        else:
            return None
    return json.load(open(p))


def text(p, *keys):
    return " ".join(str(p.get(k) or "") for k in keys) + " " + " ".join(p.get("keywords") or [])


def main():
    listing, cache, excl, v1labs, out = sys.argv[1:6]
    os.makedirs(cache, exist_ok=True); os.makedirs(out, exist_ok=True)
    exr = {r["pxd"]: r for r in csv.DictReader(open(excl), delimiter="\t")}
    ex = {k: r["rule"] + (f" ({r['evidence'][:90]}; files touched {r['touched_files']})" if r.get("evidence") else "")
          for k, r in exr.items()}
    ex["PXD014124"] = "psm-v2 SE series"
    labs = set()
    for r in csv.DictReader(open(v1labs), delimiter="\t"):
        labs.update(x for x in (r["lab_now"], r["lab_v1"]) if x)
    P = {}
    for f in sorted(os.listdir(listing)):
        if f.startswith("p") and f.endswith(".json"):
            for p in json.load(open(os.path.join(listing, f))):
                P[p["accession"]] = p
    s1 = []
    for acc, p in P.items():
        tt = text(p, "title", "projectDescription")
        inst = " ; ".join(i.get("name", "") for i in (p.get("instruments") or []))
        sets = [s for s, rx in INSTR.items() if rx.search(inst)]
        why = []
        if not QC.search(tt): why.append("no QC word")
        if not DIGEST.search(tt): why.append("no standard digest")
        if not sets: why.append("no S1-S3 instrument")
        if why:
            continue
        if DIA.search(tt + " " + str(p.get("dataProcessingProtocol") or "")): why.append("DIA/targeted word")
        if METHODCMP.search(str(p.get("title") or "") + " " + str(p.get("projectDescription") or "")):
            why.append("LC-method comparison words")
        sp = str(p.get("sampleProcessingProtocol") or "")
        if ENZ_OTHER.search(sp) and not TRYP.search(sp): why.append("enzyme not trypsin")
        s1.append(dict(pxd=acc, submitted=p.get("submissionDate", ""), sets=",".join(sets), instruments=inst,
                       excluded=ex.get(acc, ""), v1_lab=int(lab_key(p) in labs), stage1="pass" if not why else "fail",
                       stage1_why="; ".join(why), title=re.sub(r"\s+", " ", str(p.get("title") or ""))[:160]))
    s1.sort(key=lambda r: r["submitted"], reverse=True)
    cols = list(s1[0])
    with open(os.path.join(out, "stage1.tsv"), "w") as o:
        w = csv.DictWriter(o, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(s1)
    print(len(P), "projects;", len(s1), "with QC word + digest + S1-S3 instrument;",
          sum(r["stage1"] == "pass" for r in s1), "pass stage 1")
    rows = []
    for r in s1:
        if r["stage1"] != "pass":
            continue
        fl = files(r["pxd"], cache)
        if fl is None:
            r.update(stage2="no file list"); rows.append(r); continue
        raw = [f for f in fl if RAW.search(f["fileName"]) and
               ((f.get("fileCategory") or {}).get("value", "RAW") in ("RAW", "OTHER"))]
        whole = V2 and QC.search(r["title"]) and DIGEST.search(r["title"])
        std = [f for f in raw if (whole or STD.search(f["fileName"])) and not BAD.search(f["fileName"])]
        group = ""
        if V2:
            gs = collections.defaultdict(list)
            for f in std:
                m = INSTR_TOKEN.search(f["fileName"])
                gs[(m.group(1) + "_" + m.group(2)) if m else ""].append(f)
            if gs and (len(gs) > 1 or "" not in gs):
                group, std = max(gs.items(), key=lambda kv: len(kv[1]))
                group = f"{group} ({len(gs)} instrument groups)"
        dates = [d for d in (fdate(f["fileName"]) for f in std) if d]
        span = (max(dates) - min(dates)).days if len(dates) >= 2 else ""
        srch = [f["fileName"] for f in fl if (f.get("fileCategory") or {}).get("value") in ("SEARCH", "RESULT")
                and SEARCH.search(f["fileName"])]
        ext = collections.Counter(RAW.search(f["fileName"]).group(1).lower() for f in std)
        why = []
        if len(std) < 15: why.append(f"{len(std)} standard runs (< 15)")
        if len(dates) >= 15 and span != "" and span < 28: why.append(f"span {span} d (< 28)")
        if len(dates) < 15: why.append(f"dates in names for {len(dates)} runs only: span unknown")
        if not srch: why.append("no search output deposited")
        hard = [x for x in why if "span unknown" not in x]
        r.update(raw=len(raw), whole_project_qc=int(bool(whole)), series_group=group, std_runs=len(std), dated=len(dates), span_days=span,
                 first=min(dates).isoformat() if dates else "", last=max(dates).isoformat() if dates else "",
                 raw_types=",".join(f"{k}:{v}" for k, v in ext.items()),
                 std_gb=round(sum(f.get("fileSizeBytes", 0) for f in std) / 1e9, 1),
                 search_files=len(srch), search_example=(srch[0] if srch else "")[:80],
                 stage2="pass" if not why else ("pending (dates)" if not hard else "fail"), stage2_why="; ".join(why))
        rows.append(r)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(out, "candidates.tsv"), "w") as o:
        w = csv.DictWriter(o, fieldnames=cols, delimiter="\t", restval=""); w.writeheader(); w.writerows(rows)
    c = collections.Counter((r.get("stage2"), bool(r["excluded"]), r["v1_lab"]) for r in rows)
    for k, v in sorted(c.items(), key=str):
        print(k, v)


if __name__ == "__main__":
    main()
