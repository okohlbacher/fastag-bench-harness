"""Sage config of PREREG-lowres-defaults (truth): per run, SwissProt + cRAP, trypsin 2 mc, C fixed, M ox variable,
TMT6/iTRAQ4 fixed on K and N-term when given, precursor 10 ppm, fragment 0.5 Da, 1 % FDR downstream.
Usage: sage_def.py FASTA MZML OUTDIR [tmt6|itraq4|tmtpro|none]"""
import json, os, sys
fasta, mzml, out = sys.argv[1:4]
label = sys.argv[4] if len(sys.argv) > 4 else "none"
static = {"C": 57.021464}
mass = {"tmt6": 229.162932, "itraq4": 144.102063, "itraq8": 304.205360, "tmtpro": 304.207146}.get(label)
if mass:
    static.update({"K": mass, "^": mass})
cfg = {"database": {"bucket_size": 32768, "enzyme": {"missed_cleavages": 2, "min_len": 7, "max_len": 50, "cleave_at": "KR", "restrict": "P"},
       "fragment_min_mz": 150.0, "fragment_max_mz": 2000.0, "peptide_min_mass": 500.0, "peptide_max_mass": 5000.0,
       "ion_kinds": ["b", "y"], "min_ion_index": 2, "static_mods": static, "variable_mods": {"M": [15.994915]},
       "max_variable_mods": 2, "decoy_tag": "rev_", "generate_decoys": True, "fasta": fasta},
       "precursor_tol": {"ppm": [-10.0, 10.0]}, "fragment_tol": {"da": [-0.5, 0.5]}, "isotope_errors": [-1, 3],
       "deisotope": False, "chimera": False, "wide_window": False, "predict_rt": True, "min_peaks": 15, "max_peaks": 150,
       "report_psms": 1, "mzml_paths": [mzml]}
os.makedirs(out, exist_ok=True)
json.dump(cfg, open(os.path.join(out, "sage.json"), "w"), indent=1)
