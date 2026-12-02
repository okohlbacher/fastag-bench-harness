"""PRIDE listing snapshot of PREREG-psm-v2 (taken once at G1; metadata only).

    python3 -I listing_psmv2.py OUT_DIR [--workers 4]

Fetches https://www.ebi.ac.uk/pride/ws/archive/v3/projects?pageSize=100&page=N for N = 0, 1, ... until a page is
empty, as OUT_DIR/p<N>.json (the format select_qcval.py read in the v1 study), then writes OUT_DIR/SHA256SUMS.
"""
import concurrent.futures as cf, hashlib, json, os, sys, time, urllib.request

URL = "https://www.ebi.ac.uk/pride/ws/archive/v3/projects?pageSize=100&page=%d"


def get(n, out):
    p = os.path.join(out, f"p{n}.json")
    if os.path.exists(p) and os.path.getsize(p) > 2:
        return n, len(json.load(open(p)))
    for attempt in range(8):
        try:
            data = urllib.request.urlopen(URL % n, timeout=300).read()
            rows = json.loads(data)
            open(p + ".part", "wb").write(data); os.replace(p + ".part", p)
            return n, len(rows)
        except (OSError, ValueError):
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"page {n} failed")


def main():
    out = sys.argv[1]
    w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    os.makedirs(out, exist_ok=True)
    n, last = 0, False
    with cf.ThreadPoolExecutor(w) as ex:
        while not last:
            res = list(ex.map(lambda k: get(k, out), range(n, n + 40)))
            for k, c in res:
                if c == 0:
                    last = True
                    os.remove(os.path.join(out, f"p{k}.json"))
            n += 40
    files = sorted((f for f in os.listdir(out) if f.startswith("p") and f.endswith(".json")),
                   key=lambda f: int(f[1:-5]))
    tot = 0
    with open(os.path.join(out, "SHA256SUMS"), "w") as o:
        for f in files:
            b = open(os.path.join(out, f), "rb").read()
            tot += len(json.loads(b))
            o.write(f"{hashlib.sha256(b).hexdigest()}  {f}\n")
    print(len(files), "pages", tot, "projects")


if __name__ == "__main__":
    main()
