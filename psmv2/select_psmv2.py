"""Run selection of PREREG-psm-v2 (section 2), applied once at the G1 freeze; metadata only.

    python3 -I select_psmv2.py LISTING_DIR EXCLUDE_TSV CATALOG_SQLITE CACHE_DIR V1_QCVAL_DIR OUT_DIR

LISTING_DIR     PRIDE archive v3 project listing snapshot (p*.json, listing_psmv2.py)
EXCLUDE_TSV     exclude-psmv2.tsv (exclude_psmv2.py)
CATALOG_SQLITE  copy of the PRIDE mirror catalog (Tier B = on the mirror with 1-2 RAW files, not excluded)
CACHE_DIR       PRIDE file lists (<PXD>.files.json, fetched from /pride/ws/archive/v3/projects/<PXD>/files/all when
                missing) and the UniProt reference-proteome cache (uniprot-refproteomes.json)
V1_QCVAL_DIR    the v1 study's qcval/ (labs to exclude, section 2.1)
Writes OUT_DIR/manifest-psmv2.tsv (one row per selected or reserve run), manifest-psmv2.log (every candidate and
why it was taken or skipped), eligible-psmv2.tsv (each picked or reserve project's eligible runs in name order:
the replacement order of the header check), pxd-organisms-psmv2.tsv (FASTA build), v1-labs-psmv2.tsv.

Rules (PREREG-psm-v2 section 2; v1 = select_qcval.py of the v1 study, whose scope and file rules are reused as is):
- Sets S1 Orbitrap HCD, S2 ion-trap CID, S3 timsTOF (6 projects x 6 runs each); SE performance series (2 x 15 runs);
  S5 short gradients (4 x 3 runs). Projects newest submission first. S3, S2, S1 are filled first (scarcest first, so a
  multi-instrument project goes to the scarcest set), then SE, then S5. A project is used in one set only; one
  project per lab per set; no lab that supplied a v1 test, interval, calibration or series PXD (v1 lab_key).
- Passes as v1: Tier B (mirror) projects at W0-W2 first, then downloads (Tier A or B) at W0; S2 then opens W1, W2,
  W3 in turn. A set's reserves are the next 4 projects of the same sequence.
- Scope (v1): trypsin named, no out-of-scope word, not DIA, 1-3 organisms each with a UniProt reference proteome.
- Files (v1): RAW category, .raw (Thermo) or a Bruker archive (timsTOF), 20 MB - 6 GB, no BAD_FILE token; if any file
  has a DDA token, only those. SE only: the tokens qc/std/standard are not bad (a QC series names its runs so).
- S1-S3: the project's eligible runs sorted by name, n >= 6; positions round(k (n-1) / 5), k = 0..5; anchors are
  positions 0, 2, 4, predicted 1, 3, 5.
- SE: one instrument class (S1, S2 or S3 instruments only); a standard digest in title/description (HeLa, K562, or a
  yeast / E. coli standard or digest) and a series word (QC, quality control, performance, longitudinal); n >= 15
  eligible runs of the standard digest (file name with hela, k562, yeast, ecoli, or a qc / std / standard token); the first 3 by name are anchors, then 12 spread evenly over the rest (round(k (m-1) / 11)) predicted.
- S5: the methods text states a gradient of 10-25 min (every gradient length stated in the protocol text lies in
  10-25 min) or Evosep 60 / 100 SPD (and no other SPD); instruments of S1-S3 only; n >= 3 eligible runs; 3 runs at
  indices 0, round((n-1)/2), n-1.
- cam = 0 (Sage without fixed carbamidomethyl C) only when the protocol text names no alkylation (v1 section 4);
  label = silac / dimethyl for W3 projects (searched with the label masses as variable modifications).
No spectrum, search result or tag output is read.
"""
import collections, csv, glob, hashlib, json, os, re, sqlite3, sys, urllib.request

SEED = 20261215          # recorded; the rule has no random step
N_PROJ = {"S1": 6, "S2": 6, "S3": 6, "SE": 2, "S5": 4}
N_RESERVE = 4
SIZE_MIN, SIZE_MAX = 20e6, 6e9
CLASS = {"S1": "FTMS", "S2": "ITMS", "S3": "timsTOF"}
MIRROR_MAX_LEVEL = 2

# ---- v1 rules (select_qcval.py, unchanged) ----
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
BAD_FILE_SE = re.compile(r"(?:^|[_\-. ])(dia|swath|diapasef|prm|srm|mrm|blank|blk|wash|clean|empty|test|lib|library|"
                         r"gpf)(?:$|[_\-. 0-9])", re.I)
DDA_FILE = re.compile(r"(?:^|[_\-. ])(dda|ddapasef)(?:$|[_\-. 0-9])", re.I)

# ---- PREREG-psm-v2 additions ----
SE_DIGEST = re.compile(r"\b(hela|k562)\b|\b(yeast|e\.?\s?coli|escherichia coli|saccharomyces)\b[^.]{0,60}?"
                       r"\b(standards?|digests?)\b|\b(standards?|digests?)\b[^.]{0,30}?\b(yeast|e\.?\s?coli)\b", re.I)
SE_SERIES = re.compile(r"\b(qc|quality control|performance|longitudinal)\b", re.I)
SE_RUN = re.compile(r"hela|k562|yeast|ecoli|e\.coli|e_coli|(?:^|[_\-. ])(qc|std|standard)(?:$|[_\-. 0-9])", re.I)
GRAD = [re.compile(r"(\d+(?:\.\d+)?)\s*-?\s*(?:min|mins|minutes?)\b[^.;]{0,60}?\bgradients?\b", re.I),
        re.compile(r"\bgradients?\b[^.;]{0,80}?\b(?:over|in|of|for|within|lasting)\s+(?:a\s+)?(?:total\s+of\s+)?"
                   r"(\d+(?:\.\d+)?)\s*-?\s*(?:min|mins|minutes?)\b", re.I)]
EVOSEP = re.compile(r"\bevosep\b", re.I)
SPD = re.compile(r"\b(\d+)\s*-?\s*(?:spd|samples[ /-]?per[ /-]?day|samples/day)\b", re.I)
ALKYL = re.compile(r"iodoacetamide|iodoacetic|chloroacetamide|carbamidomethyl|alkylat\w*|\b(iaa|iam|caa|ica|nem|mmts)\b|"
                   r"n-ethylmaleimide|methyl methanethiosulfonate|acrylamide|vinylpyridine", re.I)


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


def text_of(p):
    t = " ".join(p.get(k) or "" for k in ("title", "projectDescription", "sampleProcessingProtocol",
                                           "dataProcessingProtocol"))
    return t + " " + " ".join(p.get("keywords") or [])


def level_of(p):
    title = p.get("title") or ""
    t = text_of(p)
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


def refp(cache):
    path = os.path.join(cache, "uniprot-refproteomes.json")
    if not _REFP and os.path.exists(path):
        _REFP.update(json.load(open(path)))
    return path


def upids(p, cache):
    """UniProt reference proteome per organism ('' if none); cached per taxon."""
    path = refp(cache)
    out = []
    for o in p.get("organisms") or []:
        tax = (o.get("accession") or "").split(":")[-1]
        if not tax.isdigit():
            return None
        if tax not in _REFP:
            url = ("https://rest.uniprot.org/proteomes/search?query=organism_id:%s%%20AND%%20reference:true"
                   "&format=tsv&size=1" % tax)
            try:
                lines = urllib.request.urlopen(url, timeout=120).read().decode().strip().splitlines()
                _REFP[tax] = lines[1].split("\t")[0] if len(lines) > 1 else ""
            except OSError:
                _REFP[tax] = ""
            json.dump(_REFP, open(path, "w"), indent=0, sort_keys=True)
        if not _REFP[tax]:
            return None
        out.append((tax, _REFP[tax], o.get("name", "")))
    return out


def lab_key(p):
    pi = (p.get("labPIs") or [{}])[0]
    sub = (p.get("submitters") or [{}])[0]
    k = (pi.get("lastName", "") + "|" + (pi.get("affiliation") or sub.get("affiliation") or "")).lower()
    k = re.sub(r"[^a-z|]", "", k)[:60]
    return hashlib.sha1(k.encode()).hexdigest()[:10]


def file_ok(name, size, stratum, series=False):
    n = name.lower()
    if stratum == "S3":
        if not re.search(r"\.(d\.zip|d\.7z|d\.rar|d\.tar|zip|7z|rar)$", n) or ".raw." in n:
            return False
    elif not n.endswith(".raw"):
        return False
    if size is None or not SIZE_MIN <= size <= SIZE_MAX:
        return False
    return not (BAD_FILE_SE if series else BAD_FILE).search(name)


def file_list(cache, acc):
    p = os.path.join(cache, acc + ".files.json")
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        url = f"https://www.ebi.ac.uk/pride/ws/archive/v3/projects/{acc}/files/all"
        data = urllib.request.urlopen(url, timeout=300).read()
        open(p + ".part", "wb").write(data); os.replace(p + ".part", p)
    try:
        return [(f["fileName"], f.get("fileSizeBytes"), f.get("checksum", ""))
                for f in json.load(open(p)) if f.get("fileCategory", {}).get("value") == "RAW"]
    except (ValueError, KeyError, TypeError):
        return []


def gradient_minutes(p):
    t = " ".join(p.get(k) or "" for k in ("sampleProcessingProtocol", "dataProcessingProtocol", "projectDescription"))
    mins = []
    for rx in GRAD:
        mins += [float(m.group(1)) for m in rx.finditer(t)]
    spd = [int(m.group(1)) for m in SPD.finditer(t)] if EVOSEP.search(t) else []
    return mins, spd


def short_gradient(p):
    mins, spd = gradient_minutes(p)
    if mins and all(10 <= m <= 25 for m in mins):
        return True, f"gradient {'/'.join('%g' % m for m in mins)} min"
    if spd and set(spd) <= {60, 100} and not mins:
        return True, f"Evosep {'/'.join(map(str, sorted(set(spd))))} SPD"
    return False, (f"gradient {mins} min, SPD {spd}" if (mins or spd) else "no gradient length stated")


def main():
    listing, exclude, catalog, cache, v1dir, outdir = sys.argv[1:7]
    os.makedirs(cache, exist_ok=True); os.makedirs(outdir, exist_ok=True)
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

    # ---- labs of the v1 study's test / interval / calibration / series PXDs (section 2.1) ----
    v1_pxd, v1_lab = set(), {}
    for f in ("manifest-qcval.tsv", "manifest-qcval-reserves-ext.tsv"):
        for r in csv.DictReader(open(os.path.join(v1dir, f)), delimiter="\t"):
            if r["role"] in ("test", "interval", "calibration", "series"):
                v1_pxd.add(r["pxd"])
                if r.get("lab"):
                    v1_lab.setdefault(r["pxd"], set()).add(r["lab"])
    for f in ("g4/truth-qcval.tsv", "g3/runs-calib.tsv"):
        v1_pxd |= {r["pxd"] for r in csv.DictReader(open(os.path.join(v1dir, f)), delimiter="\t")}
    for f in ("g3/g3-replacements.tsv", "g4/g4-replacements.tsv"):
        v1_pxd |= set(re.findall(r"PXD\d{6}", open(os.path.join(v1dir, f)).read()))
    bad_labs = set()
    with open(os.path.join(outdir, "v1-labs-psmv2.tsv"), "w") as o:
        o.write("pxd\tlab_now\tlab_v1\n")
        for a in sorted(v1_pxd):
            now = lab_key(L[a]) if a in L else ""
            old = ";".join(sorted(v1_lab.get(a, set())))
            bad_labs |= {k for k in [now] + old.split(";") if k}
            o.write(f"{a}\t{now}\t{old}\n")

    rows, log, elig_rows, org_rows = [], [], [], {}
    used_pxd, labs = set(), collections.defaultdict(set)

    def tier(acc):
        st = ex.get(acc, {}).get("status")
        return "B" if st == "tierB" else ("A" if acc not in mirror else "B")

    def eligible(acc, stratum, series=False):
        fs = file_list(cache, acc) + [(n, s, "") for n, (s, _, _) in mirror.get(acc, {}).items()]
        fs = [f for f in fs if file_ok(f[0], f[1], stratum, series)]
        if any(DDA_FILE.search(f[0]) for f in fs):
            fs = [f for f in fs if DDA_FILE.search(f[0])]
        seen, uniq = set(), []
        for f in sorted(fs, key=lambda x: (x[0], x[2] == "")):
            if f[0] not in seen:
                seen.add(f[0]); uniq.append(f)
        return uniq

    def scope(acc, sets_allowed, max_level, tier_only, exact, setname):
        """None if the project may enter set `setname` here, else the reason."""
        p = L[acc]
        if acc in used_pxd:
            return "used"
        st = stratum_of([i["name"] for i in p.get("instruments") or []])
        if not st or not st <= sets_allowed:
            return "instrument"
        if ex.get(acc, {}).get("status") == "excluded":
            return "excluded"
        if tier_only and tier(acc) != tier_only:
            return "tier"
        lvl, why = level_of(p)
        if lvl is None or lvl > max_level or (exact is not None and lvl != exact):
            return "level"
        return None

    def candidates(setname, seq):
        """Projects in the pass sequence of a set: (acc, tier, level, stratum) not yet used or skipped."""
        seen = set()
        for tier_only, max_level, exact in seq:
            for acc in order:
                if acc in seen:
                    continue
                p = L[acc]
                st = stratum_of([i["name"] for i in p.get("instruments") or []])
                if setname in ("S1", "S2", "S3"):
                    # a multi-instrument project goes to the scarcest set (S3, S2, S1); Astral is no set here
                    if setname not in st:
                        continue
                    allowed = st - {"S4"}
                    scarcest = next(s for s in ("S3", "S2", "S1") if s in allowed)
                    if scarcest != setname:
                        continue
                    why = scope(acc, st, max_level, tier_only, exact, setname)
                elif setname == "SE":
                    why = scope(acc, {"S1", "S2", "S3"}, max_level, tier_only, exact, setname)
                    if why is None and len(st) != 1:
                        why = "instrument"
                else:  # S5
                    why = scope(acc, {"S1", "S2", "S3"}, max_level, tier_only, exact, setname)
                if why in ("used", "instrument", "tier", "level"):
                    continue
                seen.add(acc)
                if why == "excluded":
                    continue
                lk = lab_key(p)
                if lk in bad_labs:
                    log.append((setname, acc, "skip", "lab supplied a v1 test/interval/calibration/series PXD"))
                    continue
                if lk in labs[setname]:
                    log.append((setname, acc, "skip", "same lab as an earlier pick of this set"))
                    continue
                if setname == "SE":
                    t = (p.get("title") or "") + " " + (p.get("projectDescription") or "")
                    if not (SE_DIGEST.search(t) and SE_SERIES.search(t)):
                        continue
                if setname == "S5":
                    ok, why5 = short_gradient(p)
                    if not ok:
                        continue
                ups = upids(p, cache)
                if ups is None:
                    log.append((setname, acc, "skip", "an organism without a UniProt reference proteome"))
                    continue
                lvl, _ = level_of(p)
                yield acc, tier(acc), lvl, sorted(st), ups, (why5 if setname == "S5" else "")

    def picks_for(setname, acc, st):
        stratum = st[0] if setname in ("SE",) else (setname if setname in CLASS else None)
        if setname == "S5":
            # Thermo or Bruker by the project's instruments (S3 alone: Bruker archives)
            stratum = "S3" if st == ["S3"] else ("S1" if "S3" not in st else None)
            if stratum is None:
                return None, [], "S5 project with timsTOF and Thermo instruments"
        fs = eligible(acc, stratum, series=(setname == "SE"))
        if setname == "SE":   # "runs of a standard digest": the run's file name names it (or QC / std / standard)
            fs = [f for f in fs if SE_RUN.search(f[0])]
        n = len(fs)
        if setname in CLASS:
            if n < 6:
                return None, fs, f"{n} eligible runs (< 6)"
            idx = [round(k * (n - 1) / 5) for k in range(6)]
            return [(fs[i], ("anchor" if k % 2 == 0 else "predicted"), k) for k, i in enumerate(idx)], fs, ""
        if setname == "SE":
            if n < 15:
                return None, fs, f"{n} eligible runs (< 15)"
            rest = fs[3:]
            m = len(rest)
            idx = [round(k * (m - 1) / 11) for k in range(12)]
            return ([(fs[i], "anchor", i) for i in range(3)] +
                    [(rest[i], "predicted", 3 + k) for k, i in enumerate(idx)]), fs, ""
        if n < 3:
            return None, fs, f"{n} eligible runs (< 3)"
        idx = [0, round((n - 1) / 2), n - 1]
        return [(fs[i], "s5", k) for k, i in enumerate(idx)], fs, ""

    def add(setname, rank, role_prefix, acc, tr, lvl, st, picks, fs, ups, note):
        p = L[acc]
        sp = p.get("sampleProcessingProtocol") or ""
        cam = "1" if ALKYL.search(sp + " " + (p.get("dataProcessingProtocol") or "")) else "0"
        label = ""
        if lvl == 3:
            t = text_of(p)
            label = "dimethyl" if re.search(r"\bdimethyl", t, re.I) else "silac"
        cls = CLASS.get(setname) or ({"S1": "FTMS", "S2": "ITMS", "S3": "timsTOF"}[st[0]] if setname == "SE" else "auto")
        names = [f[0] for f in fs]
        for (name, size, ck), role, pos in picks:
            m = mirror.get(acc, {}).get(name)
            rows.append(dict(set=setname, project_rank=rank, role=role if role_prefix == "" else role_prefix + role,
                             pxd=acc, tier=tr, level=lvl, lab=lab_key(p), instruments=";".join(st), cls=cls, cam=cam,
                             label=label, file=name, name_index=names.index(name), position=pos, size=size or "",
                             checksum=(("md5:" + m[1]) if m else ("sha1:" + ck if ck else "")),
                             source="mirror" if m else "download", mirror_path=m[2] if m else "", note=note))
        for i, (name, size, ck) in enumerate(fs):
            elig_rows.append((setname, acc, str(i), name, str(size or ""), ("sha1:" + ck) if ck else ""))
        org_rows[acc] = ups

    seqs = {
        "S3": [("B", MIRROR_MAX_LEVEL, None), (None, 0, 0)],
        "S2": [("B", MIRROR_MAX_LEVEL, None), (None, 0, 0), (None, 1, 1), (None, 2, 2), (None, 3, 3)],
        "S1": [("B", MIRROR_MAX_LEVEL, None), (None, 0, 0)],
        "SE": [("B", MIRROR_MAX_LEVEL, None), (None, 0, 0)],
        "S5": [("B", MIRROR_MAX_LEVEL, None), (None, 0, 0)],
    }
    for setname in ("S3", "S2", "S1", "SE", "S5"):
        got, res = 0, 0
        for acc, tr, lvl, st, ups, note in candidates(setname, seqs[setname]):
            if res >= N_RESERVE:
                break
            picks, fs, why = picks_for(setname, acc, st)
            if picks is None:
                log.append((setname, acc, "skip", why))
                continue
            used_pxd.add(acc); labs[setname].add(lab_key(L[acc]))
            if got < N_PROJ[setname]:
                got += 1
                add(setname, got, "", acc, tr, lvl, st, picks, fs, ups, note)
                log.append((setname, acc, "pick", f"project {got}, tier {tr}, W{lvl}, {len(fs)} eligible runs; {note}"))
            else:
                res += 1
                add(setname, res, "reserve-", acc, tr, lvl, st, picks, fs, ups, note)
                log.append((setname, acc, "reserve", f"reserve {res}, tier {tr}, W{lvl}, {len(fs)} eligible runs; {note}"))
        log.append((setname, "-", "summary", f"{got} projects, {res} reserves"))

    cols = ["set", "project_rank", "role", "pxd", "tier", "level", "lab", "instruments", "cls", "cam", "label", "file",
            "name_index", "position", "size", "checksum", "source", "mirror_path", "note"]
    with open(os.path.join(outdir, "manifest-psmv2.tsv"), "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[c]) for c in cols) + "\n")
    with open(os.path.join(outdir, "manifest-psmv2.log"), "w") as fh:
        for r in log:
            fh.write("\t".join(r) + "\n")
    with open(os.path.join(outdir, "eligible-psmv2.tsv"), "w") as fh:
        fh.write("set\tpxd\tname_index\tfile\tsize\tchecksum\n")
        for r in elig_rows:
            fh.write("\t".join(r) + "\n")
    with open(os.path.join(outdir, "pxd-organisms-psmv2.tsv"), "w") as fh:
        fh.write("pxd\ttaxa\tupids\tnames\n")
        for a, ups in org_rows.items():
            fh.write(f"{a}\t{','.join(u[0] for u in ups)}\t{','.join(u[1] for u in ups)}\t{'; '.join(u[2] for u in ups)}\n")
    print(collections.Counter((r["set"], r["role"]) for r in rows))


if __name__ == "__main__":
    main()
