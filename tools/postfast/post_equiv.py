"""Post step before vs after (PLACEMENT.md "After the post-step change"): decompressed outputs identical, and timing.
    git show 44f4181:bench.py > /scratch/$USER/bench_old.py
    python3 -I tools/postfast/post_equiv.py /scratch/$USER/bench_old.py bench.py                 # synthetic edge cases
    python3 -I tools/postfast/post_equiv.py /scratch/$USER/bench_old.py bench.py RAWDIR/*/out    # raw task outputs (raw_runs.py)
"""
import sys, os, gzip, hashlib, shutil, tempfile, time, importlib.util
def load(path, name):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
old, new = load(sys.argv[1], "bench_old"), load(sys.argv[2], "bench_new")
STEPS = {"top_tags": {"file": "tags.tsv", "n": 25, "out": "tags.top.tsv.gz"}, "gzip": ["tags.census.tsv"], "drop": ["tags.tsv"]}
def dig(d):
    r = {}
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        b = gzip.open(p).read() if f.endswith(".gz") else open(p, "rb").read()
        r[f] = hashlib.sha256(b).hexdigest()
    return r
def run(mod, src, tmp, **kw):
    d = tempfile.mkdtemp(dir=tmp)
    for f in ("tags.tsv", "tags.census.tsv"):
        if os.path.exists(os.path.join(src, f)): shutil.copy(os.path.join(src, f), d)
    t = time.perf_counter(); mod.post(STEPS, d, **kw); dt = time.perf_counter() - t
    return d, dt
tmp = tempfile.mkdtemp(dir=os.environ.get("TMPBASE", "."))
srcs = sys.argv[3:]
if not srcs:
    cases = {
        "empty": b"", "header_only_nl": b"spectrum\ttag\n", "header_only_nonl": b"spectrum\ttag",
        "basic": b"h\tx\n" + b"".join(b"s%d\tT%d\n" % (i // 30, i) for i in range(300)),
        "no_final_nl": b"h\tx\n" + b"".join(b"s%d\tT%d\n" % (i // 30, i) for i in range(299)) + b"s9\tlast",
        "noncontig": b"h\tx\n" + b"a\t1\n" * 3 + b"b\t1\n" + b"a\t2\n" * 30,
        "tabless": b"h\tx\nX\nX\tfoo\nX\nX\nY",
        "blank_lines": b"h\tx\n\n\n" + b"a\t1\n" * 30 + b"\n",
        "crlf": b"h\tx\r\n" + b"a\t1\r\n" * 30 + b"b\t2\r\n",
        "lone_cr": b"h\tx\n" + b"a\t1\rb\t3\n" * 30,
        "utf8": "h\tx\n".encode() + "é\tz\n".encode() * 40,
        "big": b"h\tx\n" + b"".join(b"spec%07d\t%s\n" % (i // 37, b"ACDE" * 40) for i in range(160000)),   # > 16 MB: chunk borders
    }
    ok = True
    for name, data in cases.items():
        sd = os.path.join(tmp, "src-" + name); os.makedirs(sd)
        open(os.path.join(sd, "tags.tsv"), "wb").write(data); open(os.path.join(sd, "tags.census.tsv"), "wb").write(data[:1000])
        a, _ = run(old, sd, tmp); b, _ = run(new, sd, tmp)
        same = dig(a) == dig(b); ok &= same
        print(f"{name:16s} {'same' if same else 'DIFFERENT'} {len(data)}")
    print("ALL SAME" if ok else "MISMATCH"); shutil.rmtree(tmp); sys.exit(0 if ok else 1)
print("task\told_s\tnew_s\tspeedup\tnew_l6_s\told_MB\tnew_MB\tsame")
to, tn = 0, 0
for s in srcs:
    a, dto = run(old, s, tmp); b, dtn = run(new, s, tmp); c, dt6 = run(new, s, tmp, level=6)
    same = dig(a) == dig(b) == dig(c)
    sz = lambda d: sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) / 1e6
    print(f"{s.split('/')[-2][:8]}\t{dto:.3f}\t{dtn:.3f}\t{dto/dtn:.1f}\t{dt6:.3f}\t{sz(a):.2f}\t{sz(b):.2f}\t{same}", flush=True)
    to += dto; tn += dtn
print(f"total\t{to:.2f}\t{tn:.2f}\t{to/tn:.1f}")
shutil.rmtree(tmp)
