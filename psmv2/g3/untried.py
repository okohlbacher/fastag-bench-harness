# list untried eligible runs of the projects still pending (header pre-screen candidates); writes OUT if given
import csv, os, re, json, sys
stem = lambda n: re.sub(r"(\.d)?\.(raw|zip|7z|rar|tar|tar\.gz)$", "", n, flags=re.I)
cur = {(r["set"], r["pxd"]) for r in csv.DictReader(open("plan/runs-current.tsv"), delimiter="\t") if r["status"] == "pending"}
busy = set()
for f in os.listdir("plan"):
    if f.startswith("tasks-round"):
        busy |= {(r["pxd"], r["file"]) for r in csv.DictReader(open("plan/" + f), delimiter="\t")}
man = {(r["set"], r["pxd"]): r for r in csv.DictReader(open("code/manifest-psmv2.tsv"), delimiter="\t")}
E = list(csv.DictReader(open("code/eligible-psmv2.tsv"), delimiter="\t"))
out = []
for s, p in sorted(cur):
    e = [r for r in E if r["set"] == s and r["pxd"] == p]
    st = {}
    for r in e:
        f = "runs/%s/%s/%s/record.json" % (s, p, stem(r["file"]))
        st[r["file"]] = json.load(open(f)).get("status") if os.path.exists(f) else "-"
    rest = [r for r in e if st[r["file"]] == "-" and (p, r["file"]) not in busy]
    print(s, p, len(e), "eligible;", sum(v == "header-fail" for v in st.values()), "header-fail;",
          sum(v == "ok" for v in st.values()), "ok; untried and not scheduled", len(rest),
          round(sum(float(r["size"] or 0) for r in rest) / 1e9, 1), "GB")
    m = man[(s, p)]
    out += [(s, "prescreen", p, r["file"], m["cls"], m["cam"], m["label"]) for r in rest]
if len(sys.argv) > 1:
    with open(sys.argv[1], "w") as o:
        o.write("set\trole\tpxd\tfile\tcls\tcam\tlabel\n")
        for r in out:
            o.write("\t".join(r) + "\n")
