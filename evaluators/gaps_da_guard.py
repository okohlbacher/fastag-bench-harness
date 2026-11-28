"""gaps-da guard (PREREG-gaps-da.md G1): per run, the candidate arm's outputs equal the baseline arm's byte for
byte after decompression (tags.tsv, tags.census.tsv, tags.census_summary.tsv, qc.tsv). Writes guard.tsv."""
import gzip, hashlib, os


def digest(path):
    if os.path.exists(path + ".gz"):
        with gzip.open(path + ".gz", "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    if os.path.exists(path):
        return hashlib.sha256(open(path, "rb").read()).hexdigest()
    return "MISSING"


def evaluate(tasks, bm, ev, out, here):
    b, c = ev.get("baseline", "base"), ev.get("candidate", "gapsoff")
    by = {}
    for t in tasks:
        by.setdefault(t["stem"], {})[t["params_name"]] = t["out"]
    files = ("tags.tsv", "tags.census.tsv", "tags.census_summary.tsv", "qc.tsv")
    n_same = n = 0
    with open(os.path.join(out, "guard.tsv"), "w") as f:
        f.write("run\t" + "\t".join(files) + "\tresult\n")
        for stem in sorted(by):
            d = by[stem]
            if b not in d or c not in d:
                f.write(f"{stem}\t" + "\t".join("NA" for _ in files) + "\tINCOMPLETE\n"); n += 1; continue
            res = []
            for x in files:
                hb, hc = digest(os.path.join(d[b], x)), digest(os.path.join(d[c], x))
                res.append("same" if hb == hc and hb != "MISSING" else ("MISSING" if "MISSING" in (hb, hc) else "DIFF"))
            ok = all(r == "same" for r in res); n += 1; n_same += ok
            f.write(f"{stem}\t" + "\t".join(res) + f"\t{'identical' if ok else 'DIFFERENT'}\n")
    open(os.path.join(out, "summary.txt"), "w").write(f"{n_same} of {n} runs identical\n")
    print(f"{n_same} of {n} runs identical")
