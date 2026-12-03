"""Task runner of PREREG-psm-v2 (gates G2-G5), adapted from the v1 study's run_qcval.py. Runs on an IBMI node, on
node scratch only; nothing is deleted.

    python3 -I run_psmv2.py TASKS_TSV OUT_ROOT --steps header,sage|fastag|anchored [--workers N] [--threads T]
        [--fasta-map FASTA_MAP_TSV] [--tables TABLE_MAP_TSV] [--fastag DIR]

TASKS_TSV  columns: set, role, pxd, file, cls (FTMS|ITMS|timsTOF|auto), cam (1|0), label (''|silac|dimethyl)
           ('auto' = S5: any class of S1-S3 by the header check)
OUT_ROOT   /scratch/kohlbach/psmv2-study/runs; per task <set>/<pxd>/<stem>/ with header.json, results.sage.tsv.gz,
           sage.json, qc.tsv, tags.census.tsv.gz, qc-anchored.tsv, record.json
Steps
  header    input staged (mirror raw or a verified scratch download -> mzML by the pinned FileConverter; Bruker
            archives unpacked), MS2 headers counted (v1 rule and code: analyser token, isolation width, distinct
            isolation targets, Bruker DIA tables). Never reads tags or search output. A run fails if it is DIA, its
            top MS2 class has < 90 % of the MS2, or the class differs from the task's (auto: not FTMS/ITMS/timsTOF).
  sage      Sage 0.14.7 with sage/<class>.json (+ --no-cam / label as given), FASTA from FASTA_MAP (pxd -> path)
  fastag    the frozen FASTag (PREREG-psm-v2 section 0):
            -in <input> -out tags.tsv -qc_out qc.tsv -qc_psm_estimate_v2 -census -threads T -no_progress
  anchored  predicted and series runs: the same command with -qc_out qc-anchored.tsv -qc_psm_calibration <table>
            (TABLE_MAP: pxd -> the project's psm_anchor.py table); its tags/census go to the work dir only
Both tools read the same staged input file. A step whose output exists is skipped (rerun = resume).
"""
import argparse, concurrent.futures as cf, csv, gzip, hashlib, json, os, re, resource, shutil, socket, sqlite3, \
    subprocess, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "/scratch/kohlbach/psmv2-study"
MIRROR = "/ceph/ibmi/abi/data/PXD"
SAGE = "/ceph/ibmi/abi/oliver/opt/sage-0.14.7/sage-v0.14.7-x86_64-unknown-linux-gnu/sage"
SCRATCH = STUDY + "/work"
DOWNLOADS = STUDY + "/downloads"
CONVERTER = "/ceph/ibmi/abi/opt/pxd-mirror/tools/openms-develop-70cebcd144-vendor"   # v1's pinned FileConverter
NICE = ["nice", "-n", "10"]
CLASSES = ("FTMS", "ITMS", "timsTOF")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd, log, env=None, cwd=None):
    t0 = time.time(); r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(log, "ab") as lf:
        lf.write(("$ " + " ".join(cmd) + "\n").encode())
        p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=cwd, stdin=subprocess.DEVNULL)
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(rc=p.returncode, wall_s=round(time.time() - t0, 2), user_s=round(r1.ru_utime - r0.ru_utime, 2),
                sys_s=round(r1.ru_stime - r0.ru_stime, 2), maxrss_kb=r1.ru_maxrss)


def stage(t, work, log):
    """The input file both tools read (mzML for Thermo, unpacked .d for Bruker), staged on node scratch."""
    name, pxd = t["file"], t["pxd"]
    low = name.lower()
    raw = os.path.join(MIRROR, pxd, "raw", name)
    if not os.path.exists(raw):
        raw = os.path.join(DOWNLOADS, pxd, name)
        if not os.path.exists(raw + ".sha1"):
            raise RuntimeError("input neither in the mirror nor verified in the scratch downloads")
    if low.endswith(".raw"):
        dst = os.path.join(work, re.sub(r"\.raw$", ".mzML", name, flags=re.I))
        if not os.path.exists(dst):                   # pinned FileConverter, same argv and env as the pxd recipe
            tj = json.load(open("/ceph/ibmi/abi/opt/pxd-mirror/site/tools.json"))["openms-fileconverter"]
            env = dict(os.environ, **tj["env"])
            r = run(NICE + [os.path.join(CONVERTER, "bin", "FileConverter"), "-in", raw, "-out", dst + ".part.mzML",
                            "-out_type", "mzML", "-no_progress", "-threads", "4"], log, env=env)
            if r["rc"] != 0:
                raise RuntimeError(f"convert failed rc={r['rc']}")
            os.replace(dst + ".part.mzML", dst)
        return dst, raw
    src = raw
    outd = os.path.join(work, "unpacked")
    if not os.path.isdir(outd):
        os.makedirs(outd + ".part", exist_ok=True)
        if low.endswith(".zip"):
            with zipfile.ZipFile(src) as z:
                for m in z.namelist():
                    if m.startswith("/") or ".." in m.split("/"):
                        raise RuntimeError(f"unsafe member {m}")
            r = run(NICE + ["7z", "x", "-y", "-o" + outd + ".part", src], log)
            if r["rc"] != 0:
                raise RuntimeError("7z failed")
        elif low.endswith((".7z", ".rar")):
            r = run(NICE + ["7z", "x", "-y", "-o" + outd + ".part", src], log)
            if r["rc"] != 0:
                raise RuntimeError("7z failed")
        elif low.endswith(".tar") or low.endswith(".tar.gz"):
            r = run(NICE + ["tar", "xf", src, "-C", outd + ".part", "--no-same-owner"], log)
            if r["rc"] != 0:
                raise RuntimeError("tar failed")
        os.replace(outd + ".part", outd)
    # G3-D1 (2026-12-02): macOS resource-fork copies (__MACOSX/) are not runs
    ds = [os.path.join(d, x) for d, dirs, _ in os.walk(outd) for x in dirs
          if x.lower().endswith(".d") and "__MACOSX" not in os.path.relpath(os.path.join(d, x), outd).split(os.sep)]
    if not ds and os.path.exists(os.path.join(outd, "analysis.tdf")):   # v1 G4: archive holds the .d contents flat
        dd = os.path.join(outd, re.sub(r"(\.d)?\.(zip|7z|rar|tar|tar\.gz)$", "", name, flags=re.I) + ".d")
        os.makedirs(dd, exist_ok=True)
        for x in os.listdir(outd):
            if os.path.join(outd, x) != dd:
                os.replace(os.path.join(outd, x), os.path.join(dd, x))
        ds = [dd]
    if len(ds) != 1:
        raise RuntimeError(f"{len(ds)} .d directories in {name}")
    return ds[0], src


MS2_RE = re.compile(rb'<spectrum [^>]*>(.*?)</spectrum>', re.S)


def header_thermo(mzml):   # v1 (run_qcval.py), unchanged
    tok, widths, n2, targets = {}, [], 0, []
    lvl = re.compile(rb'accession="MS:1000511"[^>]*value="(\d+)"')
    flt = re.compile(rb'accession="MS:1000512"[^>]*value="([^"]*)"')
    lo = re.compile(rb'accession="MS:1000828"[^>]*value="([0-9.eE+-]+)"')
    hi = re.compile(rb'accession="MS:1000829"[^>]*value="([0-9.eE+-]+)"')
    tg = re.compile(rb'accession="MS:1000827"[^>]*value="([0-9.eE+-]+)"')
    buf = b""
    with open(mzml, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            buf += chunk
            last = buf.rfind(b"</spectrum>")
            if last < 0:
                continue
            block, buf = buf[:last + 11], buf[last + 11:]
            for m in MS2_RE.finditer(block):
                s = m.group(1)
                ml = lvl.search(s)
                if not ml or ml.group(1) != b"2":
                    continue
                n2 += 1
                fs = flt.search(s)
                k = fs.group(1).split()[0].decode() if fs else "unknown"
                tok[k] = tok.get(k, 0) + 1
                a, b = lo.search(s), hi.search(s)
                if a and b and len(widths) < 20000:
                    widths.append(float(a.group(1)) + float(b.group(1)))
                c = tg.search(s)
                if c and len(targets) < 20000:
                    targets.append(round(float(c.group(1)), 1))
    widths.sort()
    med = widths[len(widths) // 2] if widths else None
    distinct = len(set(targets)) / len(targets) if targets else None
    dia = bool(med and med > 4.0) or bool(len(targets) >= 1000 and distinct < 0.05)
    return dict(ms2=n2, analyser=tok, median_isolation_width=med, distinct_target_share=distinct, dia=dia)


def header_bruker(d):   # v1, unchanged
    db = sqlite3.connect(f"file:{os.path.join(d, 'analysis.tdf')}?mode=ro", uri=True)
    tabs = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    dda = db.execute("select count(*) from PasefFrameMsMsInfo").fetchone()[0] if "PasefFrameMsMsInfo" in tabs else 0
    dia = db.execute("select count(*) from DiaFrameMsMsWindows").fetchone()[0] if "DiaFrameMsMsWindows" in tabs else 0
    prec = db.execute("select count(*) from Precursors").fetchone()[0] if "Precursors" in tabs else 0
    return dict(ms2=prec, analyser={"TOF": prec}, pasef_msms_rows=dda, dia_windows=dia, dia=bool(dia and not dda))


def klass(h):
    a = h.get("analyser", {})
    tot = sum(a.values()) or 1
    top = max(a, key=a.get) if a else "unknown"
    share = a.get(top, 0) / tot
    m = {"FTMS": "FTMS", "ITMS": "ITMS", "ASTMS": "Astral", "TOF": "timsTOF"}.get(top, "unknown")
    return m, share


def stem_of(name):
    return re.sub(r"(\.d)?\.(raw|zip|7z|rar|tar|tar\.gz)$", "", name, flags=re.I)


def header_fail(t, h):
    if not h:
        return None
    if h.get("dia"):
        return "DIA"
    if h.get("ms2", 0) == 0:
        return "no MS2"
    if h.get("class_share", 1) < 0.9:
        return f"top MS2 class {h.get('class')} only {h.get('class_share'):.2f}"
    if t["cls"] == "auto":
        return None if h.get("class") in CLASSES else f"class {h.get('class')} (not S1-S3)"
    return None if h.get("class") == t["cls"] else f"class {h.get('class')} (set wants {t['cls']})"


def fastag(a, inp, work, log, qc_name, extra):
    r = run(NICE + [a.fastag, "-in", inp, "-out", os.path.join(work, "tags" + extra[0] + ".tsv"), "-qc_out",
                    os.path.join(work, qc_name), "-qc_psm_estimate_v2", "-census", "-threads", str(a.threads),
                    "-no_progress"] + extra[1], log)
    refused = re.findall(r"FASTAG_REFUSED [^\n]*", open(log, errors="replace").read())
    return r, (refused[-1] if refused else "")


def one(t, a):
    stem = stem_of(t["file"])
    out = os.path.join(a.out, t["set"], t["pxd"], stem)
    os.makedirs(out, exist_ok=True)
    work = os.path.join(SCRATCH, t["set"], t["pxd"], stem)
    os.makedirs(work, exist_ok=True)
    log = os.path.join(out, "task.log")
    recp = os.path.join(out, "record.json")
    rec = json.load(open(recp)) if os.path.exists(recp) else dict(task=t, host=socket.gethostname())
    try:
        inp, src = stage(t, work, log)
        rec["input"] = inp; rec["source"] = src
        hp = os.path.join(out, "header.json")
        if "header" in a.steps and not os.path.exists(hp):
            h = header_bruker(inp) if inp.endswith(".d") else header_thermo(inp)
            h["class"], h["class_share"] = klass(h)
            if inp.endswith(".mzML"):
                h["input_sha256"] = sha256(inp)
            json.dump(h, open(hp, "w"), indent=1)
        h = json.load(open(hp)) if os.path.exists(hp) else {}
        why = header_fail(t, h)
        if why:
            rec["status"] = "header-fail"; rec["header_fail"] = why
            json.dump(rec, open(recp, "w"), indent=1); return t, "header-fail"
        cls = t["cls"] if t["cls"] != "auto" else h.get("class", "unknown")
        if "sage" in a.steps and not os.path.exists(os.path.join(out, "results.sage.tsv.gz")):
            fasta = a.fasta.get(t["pxd"]) or a.fasta.get("*")
            cfgp = os.path.join(out, "sage.json")
            args = [sys.executable, "-I", os.path.join(HERE, "sage_psmv2.py"), cls, cfgp]
            if t.get("cam", "1") == "0":
                args.append("--no-cam")
            if t.get("label"):
                args += ["--label", t["label"]]
            subprocess.run(args, check=True)
            sw = os.path.join(work, "sage"); os.makedirs(sw, exist_ok=True)
            env = dict(os.environ, RUST_MIN_STACK="268435456", RAYON_NUM_THREADS=str(a.threads))
            r = run(NICE + [SAGE, cfgp, "-f", fasta, "-o", sw, "--disable-telemetry-i-dont-want-to-improve-sage", inp],
                    log, env=env)
            rec["sage"] = r; rec["fasta"] = fasta
            if r["rc"] != 0:
                raise RuntimeError(f"Sage rc={r['rc']}")
            with open(os.path.join(sw, "results.sage.tsv"), "rb") as f, \
                    gzip.open(os.path.join(out, "results.sage.tsv.gz.part"), "wb") as o:
                shutil.copyfileobj(f, o)
            os.replace(os.path.join(out, "results.sage.tsv.gz.part"), os.path.join(out, "results.sage.tsv.gz"))
        if "fastag" in a.steps and not os.path.exists(os.path.join(out, "qc.tsv")):
            r, refused = fastag(a, inp, work, log, "qc.tsv", ("", []))
            rec["fastag"] = r
            if refused:
                rec["fastag_refused"] = refused
            if r["rc"] != 0:
                raise RuntimeError(f"FASTag rc={r['rc']}")
            with open(os.path.join(work, "tags.census.tsv"), "rb") as f, \
                    gzip.open(os.path.join(out, "tags.census.tsv.gz.part"), "wb") as o:
                shutil.copyfileobj(f, o)
            os.replace(os.path.join(out, "tags.census.tsv.gz.part"), os.path.join(out, "tags.census.tsv.gz"))
            shutil.copyfile(os.path.join(work, "qc.tsv"), os.path.join(out, "qc.tsv"))
        if "anchored" in a.steps and t["role"] == "predicted" and \
                not os.path.exists(os.path.join(out, "qc-anchored.tsv")):
            table = a.tables.get(t["pxd"])
            if table:
                r, refused = fastag(a, inp, work, log, "qc-anchored.tsv",
                                    ("-anchored", ["-qc_psm_calibration", table]))
                rec["fastag_anchored"] = r; rec["anchor_table"] = table
                if r["rc"] != 0:
                    raise RuntimeError(f"FASTag (anchored) rc={r['rc']}")
                shutil.copyfile(os.path.join(work, "qc-anchored.tsv"), os.path.join(out, "qc-anchored.tsv"))
            else:
                rec["anchor_table"] = "none"
        rec["status"] = "ok"
    except Exception as e:  # noqa: BLE001
        rec["status"] = "failed"; rec["error"] = str(e)[:500]
    json.dump(rec, open(recp, "w"), indent=1)
    return t, rec["status"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks"); ap.add_argument("out")
    ap.add_argument("--steps", default="header,sage"); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--threads", type=int, default=16); ap.add_argument("--fasta-map", default="")
    ap.add_argument("--tables", default=""); ap.add_argument("--fastag", default="")
    a = ap.parse_args()
    a.steps = set(a.steps.split(","))
    if a.steps & {"fastag", "anchored"} and not a.fastag:
        sys.exit("--fastag (the frozen binary) is required for the fastag/anchored steps")
    tables_tsv = a.tables   # G5-D1 (2026-12-03): the path was overwritten by the map before it was read
    a.fasta, a.tables = {}, {}
    if a.fasta_map:
        for r in csv.DictReader(open(a.fasta_map), delimiter="\t"):
            a.fasta[r["pxd"]] = r["fasta"]
    if tables_tsv:
        for r in csv.DictReader(open(tables_tsv), delimiter="\t"):
            if r["status"] == "ok":
                a.tables[r["pxd"]] = r["table"]
    tasks = list(csv.DictReader(open(a.tasks), delimiter="\t"))
    print(f"{len(tasks)} tasks, steps {sorted(a.steps)}, {a.workers} workers x {a.threads} threads", flush=True)
    done = {}
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for f in cf.as_completed([ex.submit(one, t, a) for t in tasks]):
            t, st = f.result()
            done[st] = done.get(st, 0) + 1
            print(f"{st}\t{t['set']}\t{t['pxd']}\t{t['file']}\t{done}", flush=True)
    print("DONE", done, flush=True)


if __name__ == "__main__":
    main()
