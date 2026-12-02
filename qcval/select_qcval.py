"""Run selection of PREREG-qc-validation (sections 3.2-3.6), applied once at the freeze.

    python3 -I select_qcval.py LISTING_DIR EXCLUDE_TSV CATALOG_SQLITE FILELIST_CACHE OUT_TSV

LISTING_DIR     PRIDE archive v3 project listing (pages p*.json of /projects?pageSize=100&page=N), the snapshot
EXCLUDE_TSV     output of exclude_qcval.py
CATALOG_SQLITE  copy of the PRIDE mirror catalog
FILELIST_CACHE  directory for PRIDE file lists (<PXD>.files.json); missing ones are fetched from
                https://www.ebi.ac.uk/pride/ws/archive/v3/projects/<PXD>/files/all (metadata only)
Writes OUT_TSV (the manifest) and OUT_TSV.log (every candidate considered and why it was taken or skipped).
"""
import collections, csv, glob, hashlib, json, os, random, re, sqlite3, sys, urllib.request

SEED = 20261201
TARGET, MIN_RUNS, MIN_PXD, MAX_PER_PXD, DL_RUNS, CAL_RUNS = 15, 10, 3, 6, 3, 3
SERIES = {"PXD011069": 20, "PXD001006": 20}
DEV = {"PXD000561": 150, "PXD001945": 150}
SIZE_MAX = {"S1": 6e9, "S2": 6e9, "S3": 6e9, "S4": 10e9}
SIZE_MIN = 20e6
CACHE = "."
MIRROR_MAX_LEVEL = 2   # the mirror pass also takes fractionated (W1) and non-whole-lysate (W2) projects

OUT = re.compile(r"\b(tmt\w*|itraq\w*|isobaric|tandem mass tags?|phospho(?!ric)\w*|glycopeptid\w*|glycoprote\w*|"
                 r"glycosyl\w*|glycans?|glycomic\w*|ubiquitin\w*|di-?gly|"
                 r"immuno-?precipitat\w*|co-?ip|ap-ms|affinity purification|pull-?downs?|interactom\w*|bioid|turboid|"
                 r"apex2?|proximity label\w*|cross-?link\w*|xl-ms|hla|mhc|immunopeptidom\w*|peptidom\w*|"
                 r"single[- ]cell|metaproteom\w*|chymotrypsin|glu-?c|asp-?n|lys-?n|elastase|pepsin|proalanase|"
                 r"top-?down|intact proteins?|nitrosyl\w*|redox|cysteine reactivity|acetylom\w*|succinyl\w*|"
                 r"crotonyl\w*|lactyl\w*|methylom\w*|sumo\w*|prm|srm|mrm)\b", re.I)
LABEL = re.compile(r"\b(silac|dimethyl\w*|heavy[- ]labell?ed|13c6|15n)\b", re.I)
FRACT = re.compile(r"\b(fractionat\w*|scx|high[- ]ph|basic (?:ph )?revers\w*|brp|gel bands?|in-gel|sds-page)\b", re.I)
MATERIAL = re.compile(r"\b(secretom\w*|exosom\w*|extracellular vesicles?|evs?|omvs?|outer membrane vesicles?|plasma(?! membrane)|"
                      r"serum|urine|cerebrospinal|csf|saliva|sputum|bronchoalveolar|balf?|synovial fluid|seminal|"
                      r"milk|tears|sweat|subcellular|organelles?|membrane fraction|chloroplasts?|microsom\w*|"
                      r"nuclear (?:fraction|proteome|extract)|mitochondrial (?:fraction|proteome|isolat\w*))\b", re.I)
DIA_T = re.compile(r"\b(dia|swath|data[- ]independent|dia-?pasef|diapasef)\b", re.I)
DDA_T = re.compile(r"\b(dda|data[- ]dependent|top\s?\d+|dda-?pasef|ddapasef)\b", re.I)
BAD_FILE = re.compile(r"(?:^|[_\-. ])(dia|swath|diapasef|prm|srm|mrm|blank|blk|wash|clean|empty|test|lib|library|gpf|"
                      r"std|standard|qc)(?:$|[_\-. 0-9])", re.I)
DDA_FILE = re.compile(r"(?:^|[_\-. ])(dda|ddapasef)(?:$|[_\-. 0-9])", re.I)


def stratum_of(instruments):
    s = set()
    for i in instruments:
        i = i.lower()
        if "astral" in i:
            s.add("S4")
        elif "tims" in i:
            s.add("S3")
        elif any(k in i for k in ("exactive", "exploris", "fusion", "lumos", "eclipse", "ascend")):
            s.add("S1")
        elif any(k in i for k in ("velos", "elite", "ltq")):
            s.add("S2")
    return s


def level_of(p):
    """Widening level at which a project enters (0..3), or None if it is out at every level."""
    title = p.get("title") or ""
    t = " ".join(p.get(k) or "" for k in ("title", "projectDescription", "sampleProcessingProtocol",
                                           "dataProcessingProtocol"))
    t += " " + " ".join(p.get("keywords") or [])
    if OUT.search(t) or not re.search(r"tryp", t, re.I):
        return None, "out-of-scope words or no trypsin"
    if DIA_T.search(title) or (DIA_T.search(t) and not DDA_T.search(t)):
        return None, "DIA"
    orgs = p.get("organisms") or []
    if not 1 <= len(orgs) <= 3:
        return None, f"{len(orgs)} organisms"
    lvl = 0
    if FRACT.search(t):
        lvl = 1
    if MATERIAL.search(t):
        lvl = 2
    if LABEL.search(t):
        lvl = 3
    return lvl, ""


_REFP = {}


def has_reference_proteomes(p, cache):
    """Every organism of the project has a UniProt reference proteome (reference:true); cached per taxon."""
    path = os.path.join(cache, "uniprot-refproteomes.json")
    if not _REFP and os.path.exists(path):
        _REFP.update(json.load(open(path)))
    ok = True
    for o in p.get("organisms") or []:
        tax = (o.get("accession") or "").split(":")[-1]
        if not tax.isdigit():
            return False
        if tax not in _REFP:
            url = ("https://rest.uniprot.org/proteomes/search?query=organism_id:%s%%20AND%%20reference:true"
                   "&format=tsv&size=1" % tax)
            try:
                lines = urllib.request.urlopen(url, timeout=120).read().decode().strip().splitlines()
                _REFP[tax] = lines[1].split("\t")[0] if len(lines) > 1 else ""
            except OSError:
                _REFP[tax] = ""
            json.dump(_REFP, open(path, "w"), indent=0, sort_keys=True)
        ok = ok and bool(_REFP[tax])
    return ok


def lab_key(p):
    pi = (p.get("labPIs") or [{}])[0]
    sub = (p.get("submitters") or [{}])[0]
    k = (pi.get("lastName", "") + "|" + (pi.get("affiliation") or sub.get("affiliation") or "")).lower()
    k = re.sub(r"[^a-z|]", "", k)[:60]
    return hashlib.sha1(k.encode()).hexdigest()[:10]


def file_ok(name, size, stratum):
    n = name.lower()
    if stratum == "S3":
        if not re.search(r"\.(d\.zip|d\.7z|d\.rar|d\.tar|zip|7z|rar)$", n) or ".raw." in n:
            return False
    elif not n.endswith(".raw"):
        return False
    if size is None or not SIZE_MIN <= size <= SIZE_MAX[stratum]:
        return False
    return not BAD_FILE.search(name)


def even(files, k):
    files = sorted(files)
    n = len(files)
    if n <= k:
        return files
    return [files[round(i * (n - 1) / (k - 1))] for i in range(k)] if k > 1 else [files[0]]


def file_list(cache, acc):
    p = os.path.join(cache, acc + ".files.json")
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        url = f"https://www.ebi.ac.uk/pride/ws/archive/v3/projects/{acc}/files/all"
        data = urllib.request.urlopen(url, timeout=180).read()
        open(p, "wb").write(data)
    try:
        return [(f["fileName"], f.get("fileSizeBytes"), f.get("checksum", ""))
                for f in json.load(open(p)) if f.get("fileCategory", {}).get("value") == "RAW"]
    except (ValueError, KeyError):
        return []


def main():
    listing, exclude, catalog, cache, out = sys.argv[1:6]
    os.makedirs(cache, exist_ok=True)
    global CACHE
    CACHE = cache
    L = {}
    for f in glob.glob(os.path.join(listing, "p*.json")):
        for p in json.load(open(f)):
            L[p["accession"]] = p
    order = sorted(L, key=lambda a: (L[a].get("submissionDate") or "", a), reverse=True)
    ex = {r["pxd"]: r for r in csv.DictReader(open(exclude), delimiter="\t")}
    db = sqlite3.connect(f"file:{catalog}?mode=ro", uri=True)
    mirror = collections.defaultdict(dict)
    for acc, name, size, md5, path in db.execute(
            "select accession, name, size, md5_pride, path from files where category = 'RAW' and deleted is null"):
        mirror[acc][name] = (size, md5, path)
    rows, log = [], []
    used_pxd, labs = set(SERIES) | set(DEV), collections.defaultdict(set)

    def add(stratum, role, acc, tier, lvl, picks, src):
        for name, size, ck in picks:
            m = mirror.get(acc, {}).get(name)
            rows.append(dict(stratum=stratum, role=role, pxd=acc, tier=tier, level=lvl, lab=lab_key(L[acc]) if acc in L else "",
                             file=name, size=size or "", checksum=(("md5:" + m[1]) if m else ("sha1:" + ck if ck else "")),
                             source="mirror" if m else "download", mirror_path=m[2] if m else ""))

    def candidates(stratum, max_level, tier_only=None, exact=None):
        for acc in order:
            p = L[acc]
            if acc in used_pxd or stratum not in stratum_of([i["name"] for i in p.get("instruments") or []]):
                continue
            st = ex.get(acc, {}).get("status")
            if st == "excluded":
                continue
            if tier_only and ("B" if st == "tierB" else "A") != tier_only:
                continue
            lvl, why = level_of(p)
            if lvl is None or lvl > max_level or (exact is not None and lvl != exact):
                continue
            if not has_reference_proteomes(p, CACHE):
                log.append((stratum, acc, "skip", "an organism without a UniProt reference proteome"))
                continue
            if lab_key(p) in labs[stratum]:
                log.append((stratum, acc, "skip", "same lab as an earlier pick"))
                continue
            yield acc, ("B" if st == "tierB" else "A"), lvl

    def eligible(acc, stratum, mirrored_only):
        if mirrored_only:
            fs = [(n, s, "") for n, (s, _, _) in mirror.get(acc, {}).items()]
        else:
            fs = file_list(cache, acc)
            touched = set(ex.get(acc, {}).get("touched_files", "").split(";")) if ex.get(acc, {}).get("status") == "tierB" else set()
            fs = [f for f in fs if f[0] not in touched] + [(n, s, "") for n, (s, _, _) in mirror.get(acc, {}).items()]
        fs = [f for f in fs if file_ok(f[0], f[1], stratum)]
        if any(DDA_FILE.search(f[0]) for f in fs):
            fs = [f for f in fs if DDA_FILE.search(f[0])]
        seen, uniq = set(), []
        for f in sorted(fs):
            if f[0] not in seen:
                seen.add(f[0]); uniq.append(f)
        return uniq

    def take(stratum, role, acc, tier, lvl, picks, why):
        used_pxd.add(acc); labs[stratum].add(lab_key(L[acc]))
        add(stratum, role, acc, tier, lvl, picks, "")
        log.append((stratum, acc, role, f"tier {tier}, level W{lvl}, {len(picks)} runs; {why}"))

    for stratum in ("S4", "S3", "S2", "S1"):          # scarcest first, so a multi-instrument PXD goes there
        max_level = {"S2": 3, "S4": 2}.get(stratum, 0)
        test_runs, test_pxd = 0, 0
        # pass M: Tier B projects (levels W0-W2), their mirrored eligible runs (no download)
        for acc, tier, lvl in candidates(stratum, MIRROR_MAX_LEVEL, "B"):
            if test_runs >= TARGET:
                break
            fs = eligible(acc, stratum, True)[:MAX_PER_PXD]
            if not fs:
                continue
            take(stratum, "test", acc, tier, lvl, fs, "mirror")
            test_runs += len(fs); test_pxd += 1
        # pass D: downloads, DL_RUNS evenly spread per PXD, widening levels in order (S2 only)
        for lv in range(0, max_level + 1):
            if test_runs >= TARGET and test_pxd >= MIN_PXD:
                break
            if lv > 0 and test_runs >= MIN_RUNS and test_pxd >= MIN_PXD:
                break
            for acc, tier, lvl in candidates(stratum, lv, exact=lv):
                if test_runs >= TARGET and test_pxd >= MIN_PXD:
                    break
                fs = eligible(acc, stratum, False)
                if len(fs) < DL_RUNS:
                    log.append((stratum, acc, "skip", f"{len(fs)} eligible files"))
                    continue
                picks = even(fs, DL_RUNS)
                take(stratum, "test", acc, tier, lvl, picks, "download")
                test_runs += len(picks); test_pxd += 1
        # calibration (S3, S4: rates and interval) or interval set (S1, S2): 2 PXDs, CAL_RUNS runs each
        role = "calibration" if stratum in ("S3", "S4") else "interval"
        if stratum == "S2" and (test_runs < MIN_RUNS or test_pxd < MIN_PXD):
            n_cal = 0
        else:
            n_cal = 2
        got = 0
        cal_order = [("B", lv) for lv in range(0, MIRROR_MAX_LEVEL + 1)] + [("A", lv) for lv in range(0, max_level + 1)]
        for want_tier, lv in cal_order:
            if got >= n_cal:
                break
            for acc, tier, lvl in candidates(stratum, lv, want_tier, exact=lv):
                if got >= n_cal:
                    break
                fs = eligible(acc, stratum, False)
                if len(fs) < CAL_RUNS:
                    log.append((stratum, acc, "skip", f"{len(fs)} eligible files (calibration)"))
                    continue
                mirrored = [f for f in fs if f[0] in mirror.get(acc, {})]
                rest = [f for f in fs if f[0] not in mirror.get(acc, {})]
                picks = (mirrored + even(rest, CAL_RUNS - len(mirrored)))[:CAL_RUNS] if len(mirrored) < CAL_RUNS else mirrored[:CAL_RUNS]
                take(stratum, role, acc, tier, lvl, picks, "calibration")
                got += 1
            if got >= n_cal:
                break
        # reserves: the next 3 eligible PXDs (replacement at the header check, in this order)
        r = 0
        for acc, tier, lvl in candidates(stratum, max_level):
            if r >= int(os.environ.get("QCVAL_RESERVES", "3")):   # G3 deviation: longer reserve list on demand
                break
            fs = eligible(acc, stratum, False)
            if len(fs) < DL_RUNS:
                continue
            add(stratum, "reserve", acc, tier, lvl, even(fs, DL_RUNS), "")
            log.append((stratum, acc, "reserve", f"tier {tier}, level W{lvl}"))
            used_pxd.add(acc); r += 1
        log.append((stratum, "-", "summary", f"test {test_runs} runs in {test_pxd} PXDs; {role} {got} PXDs"))

    # performance series: evenly spaced by injection order (trailing number), else by name
    for acc, k in SERIES.items():
        fs = [f for f in file_list(cache, acc) if f[0].lower().endswith(".raw")]
        key = lambda f: (int(m.group(1)) if (m := re.search(r"_(\d+)\.raw$", f[0], re.I)) else 0, f[0])
        fs = sorted(fs, key=key)
        n = len(fs)
        picks = [fs[round(i * (n - 1) / (k - 1))] for i in range(k)] if n > k else fs
        add("series", "series", acc, "A", 0, picks, "")
    # development subsample: round-robin over groups (tissue / TCGA sample) in a seeded order
    rng = random.Random(SEED)
    for acc, k in DEV.items():
        names = sorted(n for n in mirror.get(acc, {}) if n.lower().endswith(".raw"))
        grp = (lambda n: (m.group(1) + "_" + m.group(2)) if (m := re.match(r"^(Adult|Fetal)_(.+?)_(bRP|Gel)_", n)) else n) \
            if acc == "PXD000561" else (lambda n: n.split("_")[0])
        groups = collections.defaultdict(list)
        for n in names:
            groups[grp(n)].append(n)
        keys = sorted(groups); rng.shuffle(keys)
        for g in keys:
            rng.shuffle(groups[g])
        picks, i = [], 0
        while len(picks) < k and any(groups.values()):
            for g in keys:
                if groups[g] and len(picks) < k:
                    picks.append(groups[g].pop(0))
        reserves = [n for g in keys for n in groups[g]][:20]
        add("dev", "dev", acc, "-", 0, [(n, mirror[acc][n][0], "") for n in picks], "")
        add("dev", "dev-reserve", acc, "-", 0, [(n, mirror[acc][n][0], "") for n in reserves], "")
    cols = ["stratum", "role", "pxd", "tier", "level", "lab", "file", "size", "checksum", "source", "mirror_path"]
    with open(out, "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[c]) for c in cols) + "\n")
    with open(out + ".log", "w") as fh:
        for r in log:
            fh.write("\t".join(r) + "\n")


if __name__ == "__main__":
    main()
