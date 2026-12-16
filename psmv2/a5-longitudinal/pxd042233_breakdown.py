import json, re, collections, datetime, sys
fl = json.load(open(sys.argv[1]))
raw = [f for f in fl if (f.get("fileCategory") or {}).get("value") == "RAW"]
rx = re.compile(r"^(\d{4})_(\d\d)_(\d\d)_(\d\d)_(\d\d)_(.+?)_(\d+)\.raw$")
g = collections.defaultdict(list)
bad = 0
for f in raw:
    m = rx.match(f["fileName"])
    if not m:
        bad += 1
        continue
    d = datetime.date(int(m[1]), int(m[2]), int(m[3]))
    g[(m[6], m[7])].append((d, f["fileSizeBytes"]))
print("raw", len(raw), "unparsed", bad)
for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
    ds = sorted(x[0] for x in v)
    print(k, len(v), ds[0], ds[-1], (ds[-1] - ds[0]).days, "d", round(sum(x[1] for x in v) / len(v) / 1e9, 2), "GB/run")
print([f["fileName"] for f in fl if (f.get("fileCategory") or {}).get("value") in ("OTHER", "EXPERIMENTAL DESIGN", "FASTA")])
