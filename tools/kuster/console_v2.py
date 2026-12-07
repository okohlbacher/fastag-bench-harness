"""Per-RAW MSFragger facts from D. Tabb's console logs of the complete PXD000865 searches (2026-12-07).

    python3 -I console_v2.py EXTRACTED_DIR > console_per_run.tsv

EXTRACTED_DIR: refs/tabb-pepxml/extracted-2026-12-08/, one folder per search set with its *console-output*.txt.
One row per RAW block (`<raw>: Scans = ...`): set, raw, MS2 ITMS / FTMS flags and instrument as MSFragger reports
them, whether MSFragger switched to its low-resolution mode ("The data appears to be low resolution MS/MS"), the
fragment tolerance of the first search (after that switch or the Da -> ppm conversion), the tolerance its parameter
optimisation chose (`New fragment_mass_tolerance`), and whether its mass calibration ran ("Not enough data" = not).
"""
import glob, os, re, sys

HEAD = re.compile(r"^(\S+\.(?:raw|RAW)): Scans = (\d+); MS2 ITMS = (\w+); MS2 FTMS = (\w+).*Instrument = (.*)$")


def main():
    print("set\trun\tscans\tms2_itms\tms2_ftms\tinstrument\tfirst_fragment_tol\tfragment_tol_after_calibration\t"
          "mass_calibration\tlowres_switch")
    for d in sorted(glob.glob(os.path.join(sys.argv[1], "*"))):
        s = os.path.basename(d)
        for log in sorted(glob.glob(os.path.join(d, "*console-output*.txt"))):
            cur = None; rows = []
            for line in open(log, errors="replace"):
                line = line.rstrip("\r\n")
                m = HEAD.match(line.strip())
                if m:
                    cur = dict(run=re.sub(r"\.(raw|RAW)$", "", m.group(1)), scans=m.group(2), itms=m.group(3),
                               ftms=m.group(4), inst=m.group(5).strip(), first="", new="", cal="ok", low="no")
                    rows.append(cur); continue
                if cur is None:
                    continue
                m = re.match(r"^fragment_mass_tolerance = ([\d.]+)", line)
                if m and not cur["first"]:
                    cur["first"] = m.group(1)
                m = re.match(r"^New fragment_mass_tolerance = ([\d.]+) (\w+)", line)
                if m:
                    cur["new"] = f"{float(m.group(1)):g} {m.group(2).lower()}"
                if "The data appears to be low resolution MS/MS" in line:
                    cur["low"] = "yes"
                if "Not enough data to perform mass calibration" in line:
                    cur["cal"] = "not_enough_data"
            for r in rows:
                print("\t".join([s, r["run"], r["scans"], r["itms"], r["ftms"], r["inst"], r["first"], r["new"],
                                 r["cal"], r["low"]]))


if __name__ == "__main__":
    main()
