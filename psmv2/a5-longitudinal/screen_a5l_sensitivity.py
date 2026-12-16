"""A5-L screen, sensitivity check (review fix 2026-12-16): the rule's QC word list says "performance (monitoring)", but
screen_a5l.py's QC pattern reads only "performance monitoring" and "instrument performance". This runs the committed
screen_a5l.py unchanged except that bare "performance" also counts as a QC word, and reports the projects it adds.
Metadata only (listing pages and PRIDE file lists), like the screen itself.

    python3 -I screen_a5l_sensitivity.py LISTING_DIR FILELIST_CACHE EXCLUDE_TSV V1_LABS_TSV OUT_DIR [--v2]

Writes OUT_DIR/stage1.tsv and OUT_DIR/candidates.tsv as screen_a5l.py does, plus OUT_DIR/added.tsv: the stage-1 rows
that only the wider QC pattern admits, with their stage-2 verdict.
"""
import csv, importlib.util, json, os, re, sys

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("screen_a5l", os.path.join(here, "screen_a5l.py"))
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)          # reads --v2 from sys.argv, as the screen does
narrow = screen.QC
screen.QC = re.compile(narrow.pattern.replace("performance monitoring|", "performance monitoring|performance|"), re.I)
assert screen.QC.pattern != narrow.pattern
screen.main()

out = sys.argv[5]
listing = sys.argv[1]
P = {}
for f in sorted(os.listdir(listing)):
    if f.startswith("p") and f.endswith(".json"):
        for p in json.load(open(os.path.join(listing, f))):
            P[p["accession"]] = p
added = {acc for acc, p in P.items() if not narrow.search(screen.text(p, "title", "projectDescription"))}
s1 = [r for r in csv.DictReader(open(os.path.join(out, "stage1.tsv")), delimiter="\t") if r["pxd"] in added]
s2 = {r["pxd"]: r for r in csv.DictReader(open(os.path.join(out, "candidates.tsv")), delimiter="\t")}
cols = ["pxd", "submitted", "excluded", "stage1", "stage1_why", "stage2", "stage2_why", "std_runs", "span_days", "title"]
with open(os.path.join(out, "added.tsv"), "w") as o:
    w = csv.DictWriter(o, fieldnames=cols, delimiter="\t", extrasaction="ignore", restval="")
    w.writeheader()
    for r in s1:
        w.writerow({**r, **{k: v for k, v in s2.get(r["pxd"], {}).items() if k in cols and k not in r}})
print(len(s1), "stage-1 projects added by bare 'performance';",
      sum(r["stage1"] == "pass" for r in s1), "pass stage 1;",
      sum(s2.get(r["pxd"], {}).get("stage2") == "pass" for r in s1), "pass stage 2;",
      sum(s2.get(r["pxd"], {}).get("stage2", "").startswith("pending") for r in s1), "pending")
