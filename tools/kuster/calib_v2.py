"""MSFragger fragment tolerance per search set, from console_v2.py's per-RAW table.

    python3 -I calib_v2.py console_per_run.tsv > calibration_per_set.tsv

FTMS-TMT is split: the 25 1818_* TMT6 RAWs (MSFragger switched them to low-resolution mode) and the other 186.
Tolerances in ppm: the first search (after MSFragger's Da -> ppm conversion or low-res switch) and the value its
parameter optimisation chose (min / median / max, and the count per value); mass_cal_not_enough_data = RAWs whose
mass calibration did not run.
"""
import collections, csv, statistics, sys


def main():
    rows = list(csv.DictReader(open(sys.argv[1]), delimiter="\t"))
    groups = collections.OrderedDict()
    for r in rows:
        k = r["set"]
        if k == "FTMS-TMT":
            k = "FTMS-TMT (1818_* TMT6)" if r["run"].startswith("1818") else "FTMS-TMT (other 186)"
        groups.setdefault(k, []).append(r)
    print("set\traws\tlowres_switch\tfirst_fragment_tol_ppm\tafter_min\tafter_median\tafter_max\t"
          "mass_cal_not_enough_data\tafter_counts\tno_search")
    for k, g in groups.items():
        v = [float(r["fragment_tol_after_calibration"].split()[0]) for r in g if r["fragment_tol_after_calibration"]]
        c = collections.Counter(int(x) for x in v)
        first = ";".join(sorted({r["first_fragment_tol"] for r in g if r["first_fragment_tol"]}))
        print("\t".join(map(str, [k, len(g), sum(r["lowres_switch"] == "yes" for r in g), first, f"{min(v):g}",
                                  f"{statistics.median(v):g}", f"{max(v):g}",
                                  sum(r["mass_calibration"] == "not_enough_data" for r in g),
                                  " ".join(f"{a}:{b}" for a, b in sorted(c.items())),
                                  sum(1 for r in g if not r["first_fragment_tol"])])))


if __name__ == "__main__":
    main()
