"""Per-spectrum MS2 analyzer of an mzML (ITMS / FTMS / TOF / unknown): filter string first, else the scan's
instrumentConfigurationRef, else the run's default configuration. Usage: analyzer_map.py in.mzML out.tsv"""
import re, sys
SCAN = re.compile(r"scan=(\d+)")
def cls(text):
    t = text.lower()
    if "itms" in t or "ion trap" in t or "iontrap" in t: return "ITMS"
    if "ftms" in t or "orbitrap" in t or "fourier" in t or "cyclotron" in t: return "FTMS"
    if "tof" in t: return "TOF"
    return "unknown"
src, out = sys.argv[1:3]
cfg, cur_cfg, default_cfg = {}, None, None
rows, spec, level, filt, ref = [], None, None, None, None
with open(src, errors="replace") as fh:
    for line in fh:
        if "<instrumentConfiguration " in line:
            cur_cfg = re.search(r'id="([^"]*)"', line).group(1)
        elif cur_cfg and "<analyzer" in line:
            cfg.setdefault(cur_cfg, "")
        elif cur_cfg and 'accession="MS:' in line and cfg.get(cur_cfg, None) == "" and "<cvParam" in line:
            c = cls(line)
            if c != "unknown": cfg[cur_cfg] = c
        elif "</instrumentConfiguration>" in line:
            cur_cfg = None
        elif "<run " in line:
            m = re.search(r'defaultInstrumentConfigurationRef="([^"]*)"', line); default_cfg = m.group(1) if m else None
        elif "<spectrum " in line:
            spec = re.search(r' id="([^"]*)"', line).group(1); level = filt = ref = None
        elif spec and 'name="ms level"' in line:
            level = re.search(r'value="(\d+)"', line).group(1)
        elif spec and 'name="filter string"' in line:
            filt = re.search(r'value="([^"]*)"', line).group(1)
        elif spec and "<scan " in line and "instrumentConfigurationRef" in line:
            ref = re.search(r'instrumentConfigurationRef="([^"]*)"', line).group(1)
        elif spec and "</spectrum>" in line:
            if level == "2":
                a = cls(filt) if filt else "unknown"
                if a == "unknown": a = cfg.get(ref or default_cfg, "") or "unknown"
                m = SCAN.search(spec)
                rows.append((int(m.group(1)) if m else -1, a))
            spec = None
with open(out, "w") as o:
    o.write("scan\tanalyzer\n")
    for s, a in rows: o.write(f"{s}\t{a}\n")
