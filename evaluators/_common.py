"""Helpers shared by evaluators: split timing columns off a table so the result table is backend-invariant."""
import csv, json, os, subprocess, sys

TIMING = {"wall_s", "peak_rss_mb", "user_s", "fastag_wall_s", "fastag_peak_mb", "bytes", "copy_s", "fastag_s", "load"}


def split_timing(src, table, timing, key_cols):
    rows = list(csv.DictReader(open(src), delimiter="\t"))
    if not rows:
        open(table, "w").close(); open(timing, "w").close(); return 0
    cols = list(rows[0]); keep = [c for c in cols if c not in TIMING]; tcols = key_cols + [c for c in cols if c in TIMING]
    for path, cs in ((table, keep), (timing, tcols)):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, cs, delimiter="\t", extrasaction="ignore", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    return len(rows)


def gnu_time(rec):
    """The two /usr/bin/time -v lines the earlier collect scripts parse, rebuilt from record.json."""
    w = rec["wall_s"]; m, s = divmod(w, 60); h, m = divmod(int(m), 60)
    el = f"{h}:{m:02d}:{s:05.2f}" if h else f"{m}:{s:05.2f}"
    return (f"\tUser time (seconds): {rec['user_s']}\n\tElapsed (wall clock) time (h:mm:ss or m:ss): {el}\n"
            f"\tMaximum resident set size (kbytes): {rec['peak_rss_kb']}\n\tExit status: {rec['exit_code']}\n")


def record(t):
    return json.load(open(os.path.join(t["out"], "record.json")))


def vendor(here, rel, *args, stdout=None):
    subprocess.run([sys.executable, "-I", os.path.join(here, "evaluators", "vendor", rel), *args], check=True, stdout=stdout)
