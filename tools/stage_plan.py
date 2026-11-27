#!/usr/bin/env python3
"""Stage the PRIDE inputs of a bench plan onto another cluster's file system (e.g. a BinAC2 workspace).

    stage_plan.py PLAN.json DATA_ROOT [--jobs 4] [--index I --of N]

For every task input (and {ref:} file) whose manifest path is raw/<file> and that has a PRIDE URL, ensure
DATA_ROOT/<ACC>/raw/<file> exists with the PRIDE MD5 and size from the plan: download from PRIDE over HTTPS
(resuming a .part file, up to 10 attempts), verify, then rename into place. Verified files are skipped, so
reruns and concurrent stagers are safe. Used where the IBMI PXD mirror (pxd stage) cannot reach the target:
the bytes are PRIDE's, checked against the same MD5 the mirror verified. With --index/--of a Slurm array
element stages only every N-th file.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, sys, time, urllib.request


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def fetch(item, root):
    acc, path, url, want, size = item
    dst = os.path.join(root, acc, path); os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) == size and md5(dst) == want:
        return f"skip {path}"
    part = f"{dst}.part.{os.uname().nodename}.{os.getpid()}"
    for attempt in range(10):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
            r = urllib.request.urlopen(req, timeout=120)
            if have and r.status != 206:      # server ignored the range: start over instead of appending
                have = 0
            with r, open(part, "ab" if have else "wb") as o:
                for b in iter(lambda: r.read(1 << 22), b""):
                    o.write(b)
            if os.path.getsize(part) == size:
                break
        except OSError as e:
            print(f"retry {path} at {have} bytes: {e}", flush=True)
            time.sleep(min(120, 15 * (attempt + 1)))
    got = os.path.getsize(part) if os.path.exists(part) else -1
    if got != size or md5(part) != want:
        if os.path.exists(part):
            os.unlink(part)
        return f"FAILED {path} (size {got} of {size}{', md5 mismatch' if got == size else ''})"
    os.replace(part, dst)
    return f"ok {path}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("plan"); ap.add_argument("root")
    ap.add_argument("--jobs", type=int, default=4); ap.add_argument("--index", type=int); ap.add_argument("--of", type=int, default=1)
    a = ap.parse_args()
    items = {}
    for t in json.load(open(a.plan))["tasks"]:
        for x in [t] + [r for r in t.get("refs", []) if "path" in r]:
            if x.get("url") and x["path"].startswith("raw/") and x["checksum"].startswith("md5:"):
                items[(x["dataset"], x["path"])] = (x["dataset"], x["path"], x["url"], x["checksum"][4:], int(x["size"]))
    todo = sorted(items.values())
    if a.index is not None:
        todo = todo[a.index::a.of]
    print(f"{len(todo)} files, {sum(i[4] for i in todo) / 1e9:.1f} GB", flush=True)
    bad = 0
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for r in ex.map(lambda i: fetch(i, a.root), todo):
            print(r, flush=True); bad += r.startswith("FAILED")
    print(f"STAGE_END failed={bad}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
