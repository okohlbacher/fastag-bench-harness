"""Sage 0.14.7 configuration of PREREG-psm-v2 section 3: the v1 study's sage_qcval.py, only this docstring changed
(PREREG-qc-validation section 4), one search per run (per-run FDR).

    python3 -I sage_psmv2.py CLASS OUT_JSON [--no-cam] [--label silac|dimethyl]

CLASS: FTMS | ITMS | timsTOF | Astral (the run's MS2 class). FASTA and the input file are given on the Sage
command line (-f FASTA, the run as the last argument). Everything not listed here is Sage's default.
Identified MS2 (truth): rank-1 PSM, label target (not decoy), spectrum_q <= 0.01; contaminants count.
"""
import argparse, json

TOL = {  # precursor ppm, fragment (unit, value)
    "FTMS": (10.0, ("ppm", 20.0)),
    "ITMS": (10.0, ("da", 0.5)),
    "timsTOF": (20.0, ("ppm", 20.0)),
    "Astral": (10.0, ("ppm", 20.0)),
}
LABELS = {  # W3 only: variable label masses
    "silac": {"K": [8.014199, 4.025107], "R": [10.008269, 6.020129]},
    "dimethyl": {"K": [28.0313, 32.056407, 36.075670], "^": [28.0313, 32.056407, 36.075670]},
}


def config(cls, cam=True, label=None):
    prec, (unit, frag) = TOL[cls]
    static = {"C": 57.021464} if cam else {}
    variable = {"M": [15.994915]}
    if label:
        for k, v in LABELS[label].items():
            variable.setdefault(k, []).extend(v)
    return {
        "database": {"bucket_size": 32768,
                     "enzyme": {"missed_cleavages": 2, "min_len": 7, "max_len": 50, "cleave_at": "KR", "restrict": "P"},
                     "fragment_min_mz": 150.0, "fragment_max_mz": 2000.0,
                     "peptide_min_mass": 500.0, "peptide_max_mass": 5000.0,
                     "ion_kinds": ["b", "y"], "min_ion_index": 2,
                     "static_mods": static, "variable_mods": variable, "max_variable_mods": 2,
                     "decoy_tag": "rev_", "generate_decoys": True},
        "precursor_tol": {"ppm": [-prec, prec]},
        "fragment_tol": {unit: [-frag, frag]},
        "isotope_errors": [-1, 3], "deisotope": False, "chimera": False, "wide_window": False,
        "predict_rt": True, "min_peaks": 15, "max_peaks": 150, "report_psms": 1,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cls", choices=sorted(TOL)); ap.add_argument("out")
    ap.add_argument("--no-cam", action="store_true"); ap.add_argument("--label", choices=sorted(LABELS))
    a = ap.parse_args()
    json.dump(config(a.cls, not a.no_cam, a.label), open(a.out, "w"), indent=1)
