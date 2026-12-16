"""A5-L, review fix (2026-12-16): the PXD042233 raw files that pxd042233_breakdown.py does not group (its pattern wants
a numeric instrument serial). Counts them by the instrument token after the date and time. PRIDE file list only.

    python3 -I pxd042233_unparsed.py PXD042233.files.json
"""
import collections, json, re, sys

fl = json.load(open(sys.argv[1]))
raw = [f["fileName"] for f in fl if (f.get("fileCategory") or {}).get("value") == "RAW"]
rx = re.compile(r"^(\d{4})_(\d\d)_(\d\d)_(\d\d)_(\d\d)_(.+?)_(\d+)\.raw$")      # pxd042233_breakdown.py's pattern
un = [n for n in raw if not rx.match(n)]
c = collections.Counter(re.sub(r"^\d{4}_\d\d_\d\d_\d\d_\d\d_", "", n).rsplit(".", 1)[0] for n in un)
print("raw", len(raw), "unparsed", len(un), "instruments", len(c))
for k, v in c.most_common():
    print(k, v)
