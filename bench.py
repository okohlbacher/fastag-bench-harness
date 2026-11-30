#!/usr/bin/env python3
"""bench: stateless, distributed FASTag benchmarks.

    bench.py [--config config.yaml] plan     BENCH [--backend B]
    bench.py [--config config.yaml] run      BENCH [--backend B] [--wait]
    bench.py [--config config.yaml] status   BENCH [--backend B]
    bench.py [--config config.yaml] evaluate BENCH [--backend B]
    bench.py [--config config.yaml] worker   PLAN  --backend B (--shard K --of N | --index I)

A task is (data set, input file + its checksum, FASTag version, parameter set). Its output folder is
<tasks>/<id>, id = sha256 of exactly these fields. A worker skips a task whose folder exists, builds the
output on node-local scratch, and renames it into place only on success, with record.json. Nothing
depends on a coordinator: `run` only writes a content-addressed plan and starts workers; workers take a
static shard of the plan, so any number of reruns, crashes or concurrent runs converge on the same tree.
"""
import argparse, glob, gzip, hashlib, io, json, os, re, shutil, signal, socket, subprocess, sys, tarfile, threading, time
import urllib.request

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
TASK_FORMAT = 1
USER = os.environ.get("USER", "user")


# ---------------------------------------------------------------- configuration

def expand(v, **kw):
    if isinstance(v, str):
        return os.path.expanduser(v.format(user=USER, **kw))
    return v


def load_config(path):
    cfg = yaml.safe_load(open(path))
    cfg.setdefault("root", HERE)
    return cfg


def backend_cfg(cfg, name):
    """Backend `name`; without one (no --backend), the benchmark's `backend` key, else config `default_backend`."""
    name = name or cfg.get("default_backend")
    if name not in cfg["backends"]:
        sys.exit(f"unknown backend {name!r}; configured: {', '.join(cfg['backends'])}")
    b = dict(cfg["backends"][name]); b["name"] = name
    root = expand(b.get("root", cfg["root"]))
    b["root"] = root
    for k, d in (("data", cfg.get("data", "/ceph/ibmi/abi/data/PXD")), ("tasks", root + "/tasks"),
                 ("fastag_dir", root + "/fastag"), ("scratch", "/scratch/{user}/fastag-bench-tmp"),
                 ("results", root + "/results"), ("code", root + "/code")):
        b[k] = expand(b.get(k, d), root=root)
    b.setdefault("threads", 8)
    b["cfg"] = cfg
    return b


def load_benchmark(cfg, name):
    p = name if name.endswith(".yaml") else os.path.join(HERE, "benchmarks", name + ".yaml")
    bm = yaml.safe_load(open(p)); bm.setdefault("name", os.path.basename(p)[:-5])
    return bm


def load_manifest(cfg, acc):
    """manifests/<ACC>.tsv: file size checksum role path (path relative to the mirror data set, or absolute)."""
    p = os.path.join(expand(cfg.get("manifests", os.path.join(HERE, "manifests"))), acc + ".tsv")
    rows = {}
    with open(p) as f:
        head = f.readline().rstrip("\n").split("\t")
        for line in f:
            r = dict(zip(head, line.rstrip("\n").split("\t")))
            rows[r["file"]] = r
    return rows


# ---------------------------------------------------------------- planning

def task_id(spec):
    """sha256 over exactly what determines the output. Fields added after format 1 enter only when used,
    so the ids of earlier FASTag-only tasks stay valid."""
    key = {k: spec[k] for k in ("dataset", "input", "checksum", "fastag", "params", "post")}
    for k in ("tool", "refs", "dep"):
        if spec.get(k):
            key[k] = spec[k]
    key["format"] = TASK_FORMAT
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]


def stem(name):
    n = name.split("/")[-1]
    for e in (".d.zip", ".mzML.gz", ".mzml", ".mzML", ".raw", ".RAW", ".mgf", ".d", ".wiff", ".mzpeak", ".zip"):
        if n.endswith(e):
            return n[: -len(e)]
    return n.rsplit(".", 1)[0]


def select_inputs(sel, man, ctx=None):
    if "list" in sel:   # TSV with a header; column `column` (default: file)
        p = os.path.join(HERE, "benchmarks", sel["list"])
        with open(p) as f:
            head = f.readline().rstrip("\n").split("\t"); c = head.index(sel.get("column", "file"))
            names = [l.rstrip("\n").split("\t")[c] for l in f if l.strip()]
        if "limit" in sel:
            names = names[: int(sel["limit"])]
    elif "same_runs_as" in sel and ctx is not None:   # this arm's role, the stems of another arm's inputs
        want = {stem(n) for n in ctx[sel["same_runs_as"]]}
        names = sorted(n for n, r in man.items() if r["role"] == sel.get("role", "run") and stem(n) in want
                       and r.get("status") != "missing")
        got = {stem(n) for n in names}
        if want - got:
            sys.exit(f"role {sel.get('role')}: no file for runs {sorted(want - got)[:5]} (e.g. pxd convert first)")
    else:
        rx = re.compile(sel.get("match", "."))
        names = sorted(n for n, r in man.items() if rx.search(n) and r["role"] == sel.get("role", "run"))
        if sel.get("order") == "size":
            names.sort(key=lambda n: (int(man[n]["size"]), n))
        if "spread" in sel:   # N inputs evenly spaced over the sorted list
            k = int(sel["spread"]); names = [names[i * len(names) // k] for i in range(min(k, len(names)))]
        if "limit" in sel:
            names = names[: int(sel["limit"])]
    missing = [n for n in names if n not in man or man[n].get("status") == "missing"]
    if missing:
        sys.exit(f"inputs not in the mirror/manifest: {missing[:5]} ... ({len(missing)})")
    return names


def arms_of(bm):
    """Benchmark arms: `arms:` list, or the older `params:` dict (all FASTag, shared inputs)."""
    if "arms" in bm:
        return bm["arms"]
    return [dict(name=k, args=v) for k, v in bm["params"].items()]


REF = re.compile(r"\{ref:([^}]+)\}")
HARN = re.compile(r"\{harness:([^}]+)\}")


def resolve_refs(cfg, bm, args, mans):
    """{ref:FILE} or {ref:ACC/FILE} -> a manifest file (staged with the task); {harness:PATH} -> a file of
    this repository. Both enter the task id with their checksum."""
    refs = []
    for a in args:
        for m in REF.finditer(a):
            acc, f = m.group(1).split("/", 1) if "/" in m.group(1) else (bm["dataset"], m.group(1))
            if acc not in mans:
                mans[acc] = load_manifest(cfg, acc)
            r = mans[acc].get(f)
            if not r or r.get("status") == "missing":
                sys.exit(f"reference {acc}/{f} not in the manifest (or missing)")
            refs.append(dict(token=m.group(1), dataset=acc, path=r["path"], checksum=r["checksum"], size=int(r["size"]),
                             url=r.get("url", "")))
        for m in HARN.finditer(a):
            p = os.path.join(HERE, m.group(1))
            refs.append(dict(token="harness:" + m.group(1), harness=m.group(1),
                             checksum="sha256:" + hashlib.sha256(open(p, "rb").read()).hexdigest()))
    return refs


def make_plan(cfg, bm):
    mans = {bm["dataset"]: load_manifest(cfg, bm["dataset"])}
    man = mans[bm["dataset"]]
    tasks, ctx, by_arm = [], {}, {}
    for arm in arms_of(bm):
        names = select_inputs(arm["inputs"] if "inputs" in arm else bm["inputs"], man, ctx)
        ctx[arm["name"]] = names
        tool = arm.get("tool", "fastag")
        vers = [str(v) for v in arm.get("versions", bm.get("fastag", []))] if tool == "fastag" else \
            [str(cfg["tools"][tool]["version"])]
        refs = resolve_refs(cfg, bm, arm["args"], mans)
        for name in names:
            r = man[name]
            for ver in vers:
                spec = dict(dataset=bm["dataset"], input=name, checksum=r["checksum"], size=int(r["size"]),
                            path=r["path"], url=r.get("url", ""), fastag=ver, params=arm["args"],
                            params_name=arm["name"], post=arm.get("post", bm.get("post", {})), stem=stem(name))
                if tool != "fastag":
                    spec["tool"] = tool
                if refs:
                    spec["refs"] = refs
                if arm.get("after"):
                    d = by_arm.get((arm["after"], stem(name), ver if tool == "fastag" else None)) or \
                        next((t for (a, s_, _), t in by_arm.items() if a == arm["after"] and s_ == stem(name)), None)
                    if d is None:
                        sys.exit(f"arm {arm['name']}: no {arm['after']} task for {name}")
                    spec["dep"] = d["id"]
                spec["id"] = task_id(spec)
                by_arm[(arm["name"], spec["stem"], ver)] = spec
                tasks.append(spec)
    plan = {"benchmark": bm["name"], "tasks": tasks}
    if bm.get("interleave"):
        plan["interleave"] = True
    body = json.dumps(plan, sort_keys=True, indent=1)
    return tasks, body, hashlib.sha256(body.encode()).hexdigest()[:12]


def write_plan(cfg, bm, local_root):
    tasks, body, h = make_plan(cfg, bm)
    d = os.path.join(local_root, "plans"); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{bm['name']}-{h}.json")
    if not os.path.exists(p):
        tmp = p + f".tmp{os.getpid()}"
        open(tmp, "w").write(body); os.replace(tmp, p)
    return tasks, p, h


# ---------------------------------------------------------------- FASTag installs

def fastag_install(b, ver):
    """<fastag_dir>/<ver>/ from the GitHub release tarball, installed atomically (tmp + rename)."""
    dest = os.path.join(b["fastag_dir"], ver)
    exe = os.path.join(dest, "FASTag", "FASTag")
    if os.path.exists(os.path.join(dest, "VERSION.txt")):
        return exe, open(os.path.join(dest, "VERSION.txt")).read().strip()
    os.makedirs(b["fastag_dir"], exist_ok=True)
    host = socket.gethostname().split(".")[0]
    sweep(b["fastag_dir"], host)
    tmp = f"{dest}.tmp.{host}.{os.getpid()}"
    os.makedirs(tmp)
    url = f"https://github.com/okohlbacher/FASTag/releases/download/v{ver}/FASTag-{ver}-linux-x64.tar.gz"
    tb = os.path.join(tmp, "release.tar.gz")
    urllib.request.urlretrieve(url, tb)
    sha = hashlib.sha256(open(tb, "rb").read()).hexdigest()
    with tarfile.open(tb) as t:
        t.extractall(tmp, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(tmp)
    os.unlink(tb)
    v = subprocess.run([os.path.join(tmp, "FASTag", "FASTag"), "--version"], capture_output=True, text=True)
    open(os.path.join(tmp, "VERSION.txt"), "w").write(
        f"{(v.stdout + v.stderr).strip().splitlines()[0] if (v.stdout + v.stderr).strip() else ver}\n"
        f"source {url}\nsha256 {sha}\n")
    try:
        os.rename(tmp, dest)
    except OSError:   # another worker won the race
        shutil.rmtree(tmp, ignore_errors=True)
    return exe, open(os.path.join(dest, "VERSION.txt")).read().strip()


# ---------------------------------------------------------------- one task

def pid_alive(pid):
    try:
        os.kill(pid, 0); return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def sweep(d, host, prefix=""):
    """Remove leftovers (<x>.<host>.<pid>) of dead workers on this host: scratch dirs and .part folders."""
    for p in glob.glob(os.path.join(d, f"{prefix}*.{host}.*")):
        try:
            pid = int(p.rsplit(".", 1)[1])
        except ValueError:
            continue
        if not pid_alive(pid):
            shutil.rmtree(p, ignore_errors=True)


def input_path(b, t):
    return t["path"] if os.path.isabs(t["path"]) else os.path.join(b["data"], t["dataset"], t["path"])


def _die_with_parent():
    """Linux: FASTag gets SIGKILL when its worker dies (even by SIGKILL), so no orphan keeps writing."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)   # PR_SET_PDEATHSIG
    except OSError:
        pass


class Abort(Exception):
    pass


def tool_env(b, t):
    """Extra environment of a non-FASTag tool (config tools.<name>.env), e.g. RUST_MIN_STACK for Sage."""
    if t.get("tool", "fastag") == "fastag":
        return {}
    c = dict(b["cfg"]["tools"][t["tool"]]); c.update(b.get("tools", {}).get(t["tool"], {}))
    return {k: str(v) for k, v in c.get("env", {}).items()}


def _cpulist(text):
    out = []
    for part in text.strip().split(","):
        if part:
            a, _, z = part.partition("-"); out += range(int(a), int(z or a) + 1)
    return out


def placement(b, slot):
    """Backend key `pin` (worker slot `slot` on its host) -> argv prefix for the tool, read from this host's
    topology and restricted to the worker's own affinity:
      numa      numactl --cpunodebind=N --membind=N, N = slot mod the number of NUMA nodes (half the slots per
                socket on a 2-node host)
      physical  numactl --physcpubind=<one hardware thread of every core> (no SMT siblings; all slots share it)
      cores     numactl --physcpubind=<`threads` cores of its own, one hardware thread each> --localalloc
                (disjoint per slot, cores in node order: slot k takes cores k*threads ...; wraps when over)
      smt       numactl --physcpubind=<threads/2 cores of its own with both SMT siblings> --localalloc (disjoint)
    Backend key `env` (e.g. {OMP_PROC_BIND: close, OMP_PLACES: cores}) is added to the tool's environment.
    Neither enters the task id: placement must not change the output."""
    mode = b.get("pin")
    if not mode or mode == "none":
        return []
    allowed = os.sched_getaffinity(0)
    sysd = "/sys/devices/system"
    nodes = {}
    for d in sorted(glob.glob(f"{sysd}/node/node[0-9]*"), key=lambda x: int(x.rsplit("node", 1)[1])):
        cpus = [c for c in _cpulist(open(d + "/cpulist").read()) if c in allowed]
        if cpus:
            nodes[int(d.rsplit("node", 1)[1])] = cpus
    if mode == "numa":
        n = sorted(nodes)[slot % len(nodes)]
        return ["numactl", f"--cpunodebind={n}", f"--membind={n}"]
    node_of = {c: n for n, cs in nodes.items() for c in cs}
    first = {}
    for c in sorted(allowed):
        sib = _cpulist(open(f"{sysd}/cpu/cpu{c}/topology/thread_siblings_list").read())
        first.setdefault(min(sib), c)
    cores = sorted(first.values(), key=lambda c: (node_of.get(c, 0), c))
    if mode == "physical":
        mine = cores
    elif mode == "cores":
        t = int(b["threads"]); mine = [cores[(slot * t + i) % len(cores)] for i in range(t)]
    elif mode == "smt":
        t = max(1, int(b["threads"]) // 2); own = [cores[(slot * t + i) % len(cores)] for i in range(t)]
        mine = [x for c in own for x in _cpulist(open(f"{sysd}/cpu/cpu{c}/topology/thread_siblings_list").read())
                if x in allowed]
    else:
        sys.exit(f"backend {b['name']}: unknown pin {mode!r} (numa, physical, cores, smt)")
    return ["numactl", "--physcpubind=" + ",".join(map(str, sorted(mine))), "--localalloc"]


def tool_exe(b, t):
    """[argv prefix], version text. FASTag from the release; other tools from config `tools:` (per backend
    `tools:` overrides), e.g. sage: {path: ..., version: 0.14.7}; `prefix` for interpreters (java -jar)."""
    if t.get("tool", "fastag") == "fastag":
        exe, v = fastag_install(b, t["fastag"]); return [exe], v
    c = dict(b["cfg"]["tools"][t["tool"]]); c.update(b.get("tools", {}).get(t["tool"], {}))
    argv = [expand(x) for x in c.get("prefix", [])] + [expand(c["path"])]
    try:
        vo = subprocess.run(argv + c.get("version_args", ["--version"]), capture_output=True, text=True, timeout=60)
        vtxt = (vo.stdout + vo.stderr).strip().splitlines()[0] if (vo.stdout + vo.stderr).strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        vtxt = ""
    sha = hashlib.sha256(open(expand(c["path"]), "rb").read()).hexdigest()
    return argv, f"{t['tool']} {c['version']} ({vtxt}); {expand(c['path'])} sha256 {sha}"


def zip_member(src_open, lho, size, crc, dst):
    """Copy one STORED zip member (local header at byte `lho`) to dst and check its CRC-32."""
    import struct, zlib
    with src_open(lho, lho + 29) as f:
        h = f.read(30)
    if h[:4] != b"PK\x03\x04":
        raise RuntimeError("no local file header at offset %d" % lho)
    method, nl, el = struct.unpack("<H", h[8:10])[0], *struct.unpack("<HH", h[26:30])
    if method != 0:
        raise RuntimeError(f"member is compressed (method {method}); only stored members are read by range")
    a = lho + 30 + nl + el; c = 0
    with src_open(a, a + size - 1) as f, open(dst, "wb") as o:
        n = 0
        for blk in iter(lambda: f.read(1 << 24), b""):
            o.write(blk); c = zlib.crc32(blk, c); n += len(blk)
    if n != size or "%08x" % (c & 0xffffffff) != crc:
        raise RuntimeError(f"member CRC/size mismatch: got {c & 0xffffffff:08x}/{n}, want {crc}/{size}")


def stage(b, t, d):
    """Copy an input or reference to node-local d; returns the staged path. Zip members
    (path zip:<archive>@<offset>, checksum crc32:<hex>) come from the mirrored archive if it is there,
    else by HTTPS byte ranges from `url`."""
    path = t["path"]
    if path.startswith("zip:"):
        arc, lho = path[4:].rsplit("@", 1); lho = int(lho)
        dst = os.path.join(d, t.get("input") or os.path.basename(t["token"]))
        local = arc if os.path.isabs(arc) else os.path.join(b["data"], t["dataset"], arc)
        if os.path.exists(local):
            def op(a, z):
                f = open(local, "rb"); f.seek(a); return _Bounded(f, z - a + 1)
            t["via"] = "local archive"
        else:
            def op(a, z):
                return _RangeReader(t["url"], a, z)
            t["via"] = "https range"
        zip_member(op, lho, t["size"], t["checksum"].split(":", 1)[1], dst)
        return dst
    src = path if os.path.isabs(path) else os.path.join(b["data"], t["dataset"], path)
    for a_, z_ in b.get("path_map", {}).items():   # absolute (external) paths on another cluster
        if src.startswith(a_):
            src = expand(z_) + src[len(a_):]
    dst = os.path.join(d, os.path.basename(src))
    (shutil.copytree if os.path.isdir(src) else shutil.copyfile)(src, dst)
    if os.path.isfile(dst) and os.path.getsize(dst) != t["size"]:
        raise RuntimeError(f"staged size {os.path.getsize(dst)} != manifest {t['size']}")
    return dst


class _RangeReader:
    """Bytes a..z of a URL by HTTP Range; a dropped or short response resumes at the current offset
    (up to 20 reconnects, backoff 10-60 s)."""
    def __init__(self, url, a, z):
        self.url, self.pos, self.z, self.r, self.fails = url, a, z, None, 0
    def _open(self):
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{self.z}"})
        self.r = urllib.request.urlopen(req, timeout=120)
        if self.r.status != 206:
            raise RuntimeError(f"server ignored the byte range (HTTP {self.r.status})")
    def read(self, k=1 << 24):
        while self.pos <= self.z:
            try:
                if self.r is None:
                    self._open()
                b_ = self.r.read(min(k, self.z - self.pos + 1))
                if b_:
                    self.pos += len(b_); return b_
                raise OSError("connection closed early")
            except OSError as e:
                self.fails += 1; self.r = None
                if self.fails > 20:
                    raise RuntimeError(f"range read failed at byte {self.pos}: {e}")
                time.sleep(min(60, 10 * self.fails))
        return b""
    def __enter__(self):
        return self
    def __exit__(self, *a):
        if self.r is not None:
            self.r.close()


class _Bounded:
    def __init__(self, f, n):
        self.f, self.n = f, n
    def read(self, k=-1):
        k = self.n if k < 0 else min(k, self.n); b_ = self.f.read(k); self.n -= len(b_); return b_
    def __enter__(self):
        return self
    def __exit__(self, *a):
        self.f.close()


def run_task(b, t, log=print):
    out = os.path.join(b["tasks"], t["id"])
    if os.path.exists(out):
        pf = b.get("_pf", {}).pop(t["id"], None)
        if pf:
            pf["thread"].join(); shutil.rmtree(pf["dir"], ignore_errors=True)
        return "skip"
    host = socket.gethostname().split(".")[0]
    os.makedirs(b["tasks"], exist_ok=True)
    scratch = expand(os.environ.get("BENCH_SCRATCH", b["scratch"]))
    os.makedirs(scratch, exist_ok=True)
    sweep(scratch, host); sweep(b["tasks"], host, ".part-")
    tag = f"{host}.{os.getpid()}"
    tmp = os.path.join(scratch, f"{t['id']}.{tag}")
    part = os.path.join(b["tasks"], f".part-{t['id']}.{tag}")
    child = {}

    def on_signal(sig, _):
        p = child.get("p")
        if p and p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
        raise Abort(sig)

    old = {s: signal.signal(s, on_signal) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    try:
        if t.get("dep") and not os.path.exists(os.path.join(b["tasks"], t["dep"])):
            return "blocked"
        exe, version = tool_exe(b, t)
        os.makedirs(os.path.join(tmp, "in")); od = os.path.join(tmp, "out"); os.makedirs(od)
        t0 = time.time()
        pf = b.get("_pf", {}).pop(t["id"], None)   # backend key prefetch: staged while the previous task ran
        dst = None
        if pf:
            pf["thread"].join()
            if pf.get("dst"):
                os.rmdir(os.path.join(tmp, "in")); os.rename(os.path.join(pf["dir"], "in"), os.path.join(tmp, "in"))
                dst = os.path.join(tmp, "in", os.path.relpath(pf["dst"], os.path.join(pf["dir"], "in")))
                t["via"] = "prefetch, " + t.get("via", "copy")
            shutil.rmtree(pf["dir"], ignore_errors=True)
        if dst is None:
            dst = stage(b, t, os.path.join(tmp, "in"))
        reps = {}
        for r in t.get("refs", []):
            if "harness" in r:
                reps["{" + r["token"] + "}"] = os.path.join(HERE, r["harness"])
            else:
                rd = os.path.join(tmp, "ref"); os.makedirs(rd, exist_ok=True)
                reps["{ref:" + r["token"] + "}"] = stage(b, r, rd)
        stage_s = time.time() - t0
        sub = dict(input=dst, out=od, threads=str(b["threads"]), stem=t.get("stem", ""), tmp=tmp,
                   dep=os.path.join(b["tasks"], t.get("dep") or "none"))
        def fill(a):
            for k, v in reps.items():
                a = a.replace(k, v)
            return a.format(**sub)
        cmd = b.get("_pin", []) + exe + [fill(a) for a in t["params"]]
        t1 = time.time()
        with open(os.path.join(od, "fastag.log" if t.get("tool", "fastag") == "fastag" else "tool.log"), "w") as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=_die_with_parent,
                                 env=dict(os.environ, OPENMS_TMPDIR=tmp, TMPDIR=tmp, **tool_env(b, t), **b.get("_env", {})))
            child["p"] = p
            _, status, ru = os.wait4(p.pid, 0)
            p.returncode = os.waitstatus_to_exitcode(status)
        wall = time.time() - t1
        rec = dict(id=t["id"], dataset=t["dataset"], input=t["input"], checksum=t["checksum"], size=t["size"],
                   tool=t.get("tool", "fastag"), fastag=t["fastag"], fastag_version=version,
                   refs=[{k: r.get(k) for k in ("token", "checksum")} for r in t.get("refs", [])], dep=t.get("dep"),
                   staged_via=t.get("via", "copy"), tool_env=tool_env(b, t), params_name=t["params_name"], params=t["params"],
                   command=cmd, exit_code=p.returncode, wall_s=round(wall, 2), stage_s=round(stage_s, 2),
                   peak_rss_kb=ru.ru_maxrss, user_s=round(ru.ru_utime, 2), sys_s=round(ru.ru_stime, 2),
                   host=host, backend=b["name"], threads=b["threads"],
                   placement=dict(pin=b.get("pin"), slot=b.get("_slot"), prefix=b.get("_pin", []), env=b.get("_env", {})),
                   started=time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t1)))
        if p.returncode != 0:
            fd = os.path.join(b["tasks"], ".failed"); os.makedirs(fd, exist_ok=True)
            for lg in ("fastag.log", "tool.log"):   # keep the tail of the tool's log with the failure record
                if os.path.exists(os.path.join(od, lg)):
                    rec["log_tail"] = open(os.path.join(od, lg), errors="replace").read()[-4000:]
            json.dump(rec, open(os.path.join(fd, f"{t['id']}.{tag}.json"), "w"), indent=1)
            return f"failed:{p.returncode}"
        t2 = time.time()
        lvl = int(b.get("gzip_level", GZ_LEVEL))
        post(t.get("post", {}), od, lvl)
        rec["post_s"] = round(time.time() - t2, 2)   # post steps (top_tags, gzip, drop), not FASTag
        rec["post_gzip_level"] = lvl
        json.dump(rec, open(os.path.join(od, "record.json"), "w"), indent=1, sort_keys=True)
        shutil.copytree(od, part)
        try:
            os.rename(part, out)
        except OSError:
            shutil.rmtree(part, ignore_errors=True)
            return "skip"
        return "ok"
    except Abort:
        shutil.rmtree(part, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for s, h in old.items():
            signal.signal(s, h)


GZ_LEVEL = 1   # post-step gzip level; backend key `gzip_level` overrides (not in the task id: only the compressed
               # bytes change, never the decompressed content; level 9 took ~90 % of the post step, PLACEMENT.md)
_CHUNK = 1 << 24


def _gz(path, level):
    """gzip writer with mtime 0: the compressed bytes depend only on content and level."""
    return gzip.GzipFile(path, "wb", compresslevel=level, mtime=0)


def _top_tags_text(src, dst, n, level):
    """Reference implementation (the post step up to 2026-11-30, text mode); used when a chunk holds a CR, which
    text mode would read as a line break."""
    with open(src) as fh, _gz(dst, level) as g, io.TextIOWrapper(g) as o:
        o.write(fh.readline()); last, k = None, 0
        for line in fh:
            sid = line.split("\t", 1)[0]
            if sid != last:
                last, k = sid, 0
            if k < n:
                o.write(line)
            k += 1


def top_tags(src, dst, n, level=GZ_LEVEL):
    """First n rows of each run of equal first fields (FASTag writes a spectrum's rows together, by E-value), header
    kept, gzipped. Streams the file in 16 MB blocks as bytes, split at LF only; rows and keys as in _top_tags_text,
    so the decompressed output is the same (a file with a CR goes to _top_tags_text)."""
    g = _gz(dst, level)
    try:
        with open(src, "rb") as fh:
            carry, last, k, head = b"", None, 0, True
            while True:
                chunk = fh.read(_CHUNK)
                if b"\r" in chunk:
                    g.close()
                    return _top_tags_text(src, dst, n, level)
                buf = carry + chunk
                if chunk:
                    cut = buf.rfind(b"\n") + 1
                    buf, carry = buf[:cut], buf[cut:]
                lines = buf.splitlines(True)   # bytes: LF (no CR here); each row keeps its newline, as in text mode
                if head and lines:
                    g.write(lines[0]); lines = lines[1:]; head = False
                out = []
                for line in lines:
                    sid = line.split(b"\t", 1)[0]
                    if sid != last:
                        last, k = sid, 0
                    if k < n:
                        out.append(line)
                    k += 1
                g.write(b"".join(out))
                if not chunk:
                    return
    finally:
        g.close()


def gzip_file(f, level=GZ_LEVEL):
    with open(f, "rb") as fh, _gz(f + ".gz", level) as o:
        shutil.copyfileobj(fh, o, _CHUNK)
    os.unlink(f)


def post(steps, od, level=GZ_LEVEL):
    """Optional reductions of the raw outputs (benchmark key `post`)."""
    if "count_tags" in steps:   # distinct spectrum ids (first column) and rows of a tag table
        f = os.path.join(od, steps["count_tags"]); ids, rows = set(), 0
        with open(f) as fh:
            fh.readline()
            for line in fh:
                rows += 1; ids.add(line.split("\t", 1)[0])
        json.dump({"tag_rows": rows, "tagged_spectra": len(ids)}, open(os.path.join(od, "tags.summary.json"), "w"))
    if "top_tags" in steps:     # first n rows of each spectrum (FASTag sorts a spectrum's rows by E-value), gzipped
        s = steps["top_tags"]
        top_tags(os.path.join(od, s["file"]), os.path.join(od, s["out"]), int(s.get("n", 5)), level)
    for g in steps.get("gzip", []):   # keep a large table gzipped (e.g. tags.census.tsv -> tags.census.tsv.gz)
        f = os.path.join(od, g)
        if os.path.exists(f):
            gzip_file(f, level)
    for g in steps.get("drop", []):
        for f in glob.glob(os.path.join(od, g)):
            os.unlink(f)


# ---------------------------------------------------------------- worker and backends

def prefetch(b, mine, i):
    """Backend key `prefetch: true`: stage the input of the next unfinished task of this worker (in a thread, into
    <scratch>/pf-<id>.<host>.<pid>/in) while task i runs; run_task takes it over by rename and records the wait
    as stage_s. Tasks with refs or dependencies stage themselves."""
    if any(k != mine[i]["id"] for k in b["_pf"]):   # one prefetch ahead of the task about to run
        return
    for t in mine[i + 1:]:
        if os.path.exists(os.path.join(b["tasks"], t["id"])):
            continue
        if t.get("refs") or t.get("dep"):
            return
        host = socket.gethostname().split(".")[0]
        scratch = expand(os.environ.get("BENCH_SCRATCH", b["scratch"]))
        d = os.path.join(scratch, f"pf-{t['id']}.{host}.{os.getpid()}"); os.makedirs(os.path.join(d, "in"), exist_ok=True)
        job = {"dir": d}

        def go(job=job, t=t):
            try:
                job["dst"] = stage(b, t, os.path.join(job["dir"], "in"))
            except Exception as e:   # run_task stages again and records the error there
                job["error"] = f"{type(e).__name__}: {e}"
        job["thread"] = threading.Thread(target=go, daemon=True); job["thread"].start()
        b["_pf"][t["id"]] = job
        return


def cmd_worker(cfg, a):
    b = backend_cfg(cfg, a.backend)
    tasks = json.load(open(a.plan))["tasks"]
    b["_slot"] = a.slot if a.slot is not None else a.shard
    b["_pin"] = placement(b, b["_slot"]); b["_env"] = {k: str(v) for k, v in b.get("env", {}).items()}
    stems = sorted({t.get("stem", t["input"]) for t in tasks})
    if a.index is not None:   # Slurm array element = one run (all arms of it, in plan order)
        mine = [t for t in tasks if t.get("stem", t["input"]) == stems[a.index]]
    else:                     # all arms of a run in one shard, so dependencies resolve in order
        k = {s_: i % a.of for i, s_ in enumerate(stems)}
        mine = [t for t in tasks if k[t.get("stem", t["input"])] == a.shard]
    if json.load(open(a.plan)).get("interleave"):   # benchmark key `interleave: true`: the arms of one run back to back
        order = {s_: i for i, s_ in enumerate(stems)}
        mine.sort(key=lambda t: order[t.get("stem", t["input"])])   # stable: arm order kept within a run
    if a.reverse:   # an extra helper worker can take the plan from the end (duplicates are discarded on rename)
        mine.reverse()
    n = {"ok": 0, "skip": 0, "failed": 0, "blocked": 0}
    b["_pf"] = {}
    for i, t in enumerate(mine):
        if b.get("prefetch"):
            prefetch(b, mine, i)
        try:
            r = run_task(b, t)
        except Abort as e:
            print(f"ABORT signal {e}", flush=True); sys.exit(143)
        except Exception as e:   # staging/tool errors: record, go on with the next task
            fd = os.path.join(b["tasks"], ".failed"); os.makedirs(fd, exist_ok=True)
            json.dump({"id": t["id"], "input": t["input"], "error": f"{type(e).__name__}: {e}",
                       "host": socket.gethostname().split(".")[0]},
                      open(os.path.join(fd, f"{t['id']}.{socket.gethostname().split('.')[0]}.{os.getpid()}.json"), "w"))
            r = "failed:error"
        n[r.split(":")[0]] += 1
        print(f"{time.strftime('%H:%M:%S')} {t['id']} {t['input']} {t['params_name']} {r}", flush=True)
    print(f"WORKER_END ok={n['ok']} skip={n['skip']} failed={n['failed']} blocked={n['blocked']}", flush=True)
    sys.exit(1 if n["failed"] or n["blocked"] else 0)


def worker_cmd(cfg_path, b, plan, extra):
    return (f"{b.get('python', 'python3')} -I {b['code']}/bench.py --config {cfg_path} worker {plan} "
            f"--backend {b['name']} {extra}")


def cmd_run(cfg, a):
    bm = load_benchmark(cfg, a.benchmark); b = backend_cfg(cfg, a.backend or bm.get("backend"))
    t = b["type"]
    if t == "slurm":
        return run_slurm(cfg, a, b, bm)
    tasks, plan, h = write_plan(cfg, bm, b["root"])
    todo = [x for x in tasks if not os.path.exists(os.path.join(b["tasks"], x["id"]))]
    print(f"plan {plan}: {len(tasks)} tasks, {len(tasks) - len(todo)} done, {len(todo)} to run")
    if not todo:
        return
    cfgp = os.path.abspath(a.config)
    if t == "local":
        n = int(b.get("slots", 1))
        procs = [subprocess.Popen(worker_cmd(cfgp, b, plan, f"--shard {k} --of {n} --slot {k}").split()) for k in range(n)]
        sys.exit(max(p.wait() for p in procs))
    if t == "ssh":
        slots = [(h_, k) for h_, s in b["hosts"].items() for k in range(int(s))]
        launcher = expand(b.get("launcher", "~/.claude/skills/waiter-healthcheck/waitcheck.sh"))
        keys = []
        for i, (host, k) in enumerate(slots):
            key = f"bench-{bm['name']}-{h}-{host}-{k}"
            wc = worker_cmd(cfgp, b, plan, f"--shard {i} --of {len(slots)} --slot {k}")
            target = "-" if host == socket.gethostname().split(".")[0] else host
            subprocess.run([launcher, "run", target, key, wc], check=True)
            keys.append((host, key))
        json.dump(keys, open(plan[:-5] + f".{b['name']}.workers.json", "w"))
        print("workers:", " ".join(f"{h_}:{k}" for h_, k in keys))
        if a.wait:
            rc = 0
            for host, key in keys:
                target = "-" if host == socket.gethostname().split(".")[0] else host
                rc |= subprocess.run([launcher, "block", target, key]).returncode
            sys.exit(rc)
        return
    sys.exit(f"unknown backend type {t}")


def run_slurm(cfg, a, b, bm):
    """Plan locally, copy code + config + plan to the cluster root, submit one array element per run.
    --plan-file submits a plan made elsewhere (e.g. on an IBMI node, where the manifests are) from a host
    that holds the cluster login (the BinAC2 ssh master lives on the laptop)."""
    if a.plan_file:
        body = open(a.plan_file).read(); tasks = json.loads(body)["tasks"]
        h = hashlib.sha256(body.encode()).hexdigest()[:12]
    else:
        tasks, body, h = make_plan(cfg, bm)
    login = b["login"]; R = b["root"]
    plan = f"{R}/plans/{bm['name']}-{h}.json"
    loc = os.path.join(HERE, ".slurm", f"{bm['name']}-{h}"); os.makedirs(loc, exist_ok=True)
    open(os.path.join(loc, "plan.json"), "w").write(body)
    S = b.get("cpus_per_task", 16)
    script = f"""#!/bin/bash
#SBATCH --job-name=bench-{bm['name']}
#SBATCH --partition={b.get('partition', 'compute')}
#SBATCH --array=0-{len({t.get('stem', t['input']) for t in tasks}) - 1}%{b.get('max_parallel', 50)}
#SBATCH --cpus-per-task={S}
#SBATCH --mem={b.get('mem', '32G')}
#SBATCH --time={b.get('time', '02:00:00')}
#SBATCH --output={R}/logs/%x-%A_%a.out
export BENCH_SCRATCH=$TMPDIR
{b.get('setup', '')}
exec {worker_cmd(R + '/code/config.yaml', b, plan, '--index $SLURM_ARRAY_TASK_ID')}
"""
    open(os.path.join(loc, "job.sbatch"), "w").write(script)
    if a.dry_run:
        print(script); print(f"# dry run: plan and script in {loc}; nothing copied or submitted"); return
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=30", login]
    subprocess.run(ssh + [f"mkdir -p {R}/code/benchmarks {R}/code/evaluators {R}/plans {R}/logs {R}/tasks"], check=True)
    files = [os.path.join(HERE, "bench.py"), os.path.abspath(a.config)]
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", files[0], f"{login}:{R}/code/bench.py"], check=True)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", files[1], f"{login}:{R}/code/config.yaml"], check=True)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", os.path.join(loc, "plan.json"), f"{login}:{plan}"], check=True)
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", os.path.join(loc, "job.sbatch"), f"{login}:{R}/plans/{bm['name']}-{h}.sbatch"], check=True)
    r = subprocess.run(ssh + [f"sbatch --parsable {R}/plans/{bm['name']}-{h}.sbatch"], capture_output=True, text=True, check=True)
    print(f"submitted array job {r.stdout.strip()} ({len(tasks)} tasks, one array element per run) on {login}")


def task_states(b, tasks):
    failed = {os.path.basename(p).split(".")[0] for p in glob.glob(os.path.join(b["tasks"], ".failed", "*.json"))}
    st = {}
    for t in tasks:
        st[t["id"]] = ("done" if os.path.exists(os.path.join(b["tasks"], t["id"]))
                       else "failed" if t["id"] in failed else "pending")
    return st


def cmd_plan(cfg, a):
    bm = load_benchmark(cfg, a.benchmark); b = backend_cfg(cfg, a.backend or bm.get("backend"))
    tasks, body, h = make_plan(cfg, bm)
    st = task_states(b, tasks) if b["type"] != "slurm" else {}
    for t in tasks:
        print(f"{t['id']}\t{st.get(t['id'], '?')}\t{t['dataset']}\t{t['input']}\t{t['fastag']}\t{t['params_name']}")
    print(f"# {len(tasks)} tasks, plan hash {h}", file=sys.stderr)


def cmd_status(cfg, a):
    bm = load_benchmark(cfg, a.benchmark); b = backend_cfg(cfg, a.backend or bm.get("backend"))
    tasks, _, h = make_plan(cfg, bm)
    st = task_states(b, tasks)
    c = {k: list(st.values()).count(k) for k in ("done", "pending", "failed")}
    print(f"{bm['name']} on {b['name']} (plan {h}): {len(tasks)} tasks, done {c['done']}, "
          f"pending {c['pending']}, failed {c['failed']}; tasks root {b['tasks']}")
    if a.verbose:
        for t in tasks:
            print(f"  {st[t['id']]:8s} {t['id']} {t['input']} {t['params_name']}")


def cmd_evaluate(cfg, a):
    """Stateless: reads the task folders and truth, writes <results>/<bench>/<backend>-<hash>/ atomically."""
    import importlib.util
    bm = load_benchmark(cfg, a.benchmark); b = backend_cfg(cfg, a.backend or bm.get("backend"))
    tasks, _, _ = make_plan(cfg, bm)
    st = task_states(b, tasks)
    done = [t for t in tasks if st[t["id"]] == "done"]
    if len(done) < len(tasks) and not a.partial:
        sys.exit(f"{len(tasks) - len(done)} of {len(tasks)} tasks not done (use --partial to evaluate anyway)")
    ev = bm["evaluate"]; mod = os.path.join(HERE, "evaluators", ev["evaluator"] + ".py")
    code = open(mod, "rb").read() + open(os.path.join(HERE, "evaluators", "_common.py"), "rb").read() + \
        b"".join(open(f, "rb").read() for f in sorted(glob.glob(os.path.join(HERE, "evaluators", "vendor", "*", "*.py"))))
    h = hashlib.sha256(code + json.dumps([t["id"] for t in done]).encode()
                       + json.dumps(ev, sort_keys=True).encode()).hexdigest()[:12]
    out = os.path.join(b["results"], bm["name"], f"{b['name']}-{h}")
    if os.path.exists(out):
        print(f"exists: {out}"); return
    tmp = f"{out}.tmp-{socket.gethostname()}.{os.getpid()}"; os.makedirs(tmp)
    sys.path[:0] = [os.path.join(HERE, "evaluators"), HERE]   # evaluators may `import bench` (-I drops the script dir)
    spec = importlib.util.spec_from_file_location(ev["evaluator"], mod); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        m.evaluate([dict(t, out=os.path.join(b["tasks"], t["id"])) for t in done], bm, ev, tmp, HERE)
        json.dump({"benchmark": bm["name"], "backend": b["name"], "tasks": [t["id"] for t in done],
                   "evaluator": ev, "evaluator_sha256": hashlib.sha256(code).hexdigest()},
                  open(os.path.join(tmp, "evaluation.json"), "w"), indent=1)
        os.rename(tmp, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(out)
    for f in sorted(os.listdir(out)):
        print(f"  {f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=os.path.join(HERE, "config.yaml"))
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("plan", "run", "status", "evaluate"):
        p = sp.add_parser(c); p.add_argument("benchmark"); p.add_argument("--backend")
        if c == "run":
            p.add_argument("--wait", action="store_true")
            p.add_argument("--dry-run", action="store_true", help="slurm: write the sbatch script, do not submit")
            p.add_argument("--plan-file", help="slurm: submit this plan JSON instead of planning here")
        if c == "status": p.add_argument("-v", "--verbose", action="store_true")
        if c == "evaluate": p.add_argument("--partial", action="store_true")
    p = sp.add_parser("worker"); p.add_argument("plan"); p.add_argument("--backend", required=True)
    p.add_argument("--shard", type=int, default=0); p.add_argument("--of", type=int, default=1)
    p.add_argument("--index", type=int)
    p.add_argument("--slot", type=int, help="slot on this host (placement, backend key pin); default: --shard")
    p.add_argument("--reverse", action="store_true")
    a = ap.parse_args()
    cfg = load_config(a.config)
    {"plan": cmd_plan, "run": cmd_run, "status": cmd_status, "evaluate": cmd_evaluate, "worker": cmd_worker}[a.cmd](cfg, a)


if __name__ == "__main__":
    main()
