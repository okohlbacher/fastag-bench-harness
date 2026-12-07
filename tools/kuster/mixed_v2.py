"""Which analyzer MSFragger searched in the PXD000865 RAWs that pair ion-trap and Orbitrap MS2 (1818_* TMT6, 1834_* iTRAQ).

    python3 -I mixed_v2.py SCAN_ANALYZER_DIR PSMS_DIR > mixed_runs.tsv

SCAN_ANALYZER_DIR/<run>.tsv: scan, analyzer (ITMS/FTMS), MS level (eval: OpenMS FileConverter + filter strings).
PSMS_DIR/<set>/<run>.psms.tsv.gz: tools/tabb_pepxml.py tables. Per run and analyzer: MS2, pepXML queries, target
PSMs at per-RAW q <= 0.01.
"""
import collections, csv, glob, gzip, os, sys


def main():
    sa, pd = sys.argv[1], sys.argv[2]
    print("set\trun\tanalyzer\tms2\tqueries\tpsms_1pct")
    for f in sorted(glob.glob(os.path.join(sa, "*.tsv"))):
        run = os.path.basename(f)[:-4]
        st = "FTMS-TMT" if run.startswith("1818") else "ITMS-iTRAQ"
        an, ms2 = {}, collections.Counter()
        for line in open(f):
            s, a, lv = line.rstrip("\n").split("\t")
            if lv == "2":
                an[int(s)] = a; ms2[a] += 1
        q, i = collections.Counter(), collections.Counter()
        with gzip.open(os.path.join(pd, st, run + ".psms.tsv.gz"), "rt") as g:
            for r in csv.DictReader(g, delimiter="\t"):
                a = an.get(int(r["scan"]), "none"); q[a] += 1
                i[a] += r["decoy"] == "0" and float(r["q"]) <= 0.01
        for a in sorted(set(ms2) | set(q)):
            print(f"{st}\t{run}\t{a}\t{ms2[a]}\t{q[a]}\t{i[a]}")


if __name__ == "__main__":
    main()
