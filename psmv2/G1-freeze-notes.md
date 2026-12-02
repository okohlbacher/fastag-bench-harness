# PREREG-psm-v2, G1 freeze notes (2026-12-02, before any run was downloaded, searched or tagged)

How the frozen scripts implement points PREREG-psm-v2.md leaves open. They were fixed on metadata only (PRIDE listing,
file lists, mirror catalog) and are part of the freeze; they are not deviations.

## Exclusions (`exclude_psmv2.py`, `exclude-psmv2.tsv`)

- v1's rules rerun on today's trees (`output/`, `work/bench-harness*`, `work/FASTag/acceptance`, `work/FASTag/test`)
  and today's mirror catalog. This study's own files (PREREG-psm-v2, `psmv2/`, `psm-v2/`) are not evidence.
- "Every PXD in the v1 study" is read literally: every PXD named in `manifest-qcval.tsv`,
  `manifest-qcval-reserves-ext.tsv`, `exclude-qcval.tsv` (all rows, Tier B included), `g3/g3-replacements.tsv`,
  `g4/g4-replacements.tsv` and `PREREG-qc-validation.md`. The last covers the protocol's "§3.3 exclusion list" either
  way: v1's §3.3 is its selection table, its named exclusion list is §3.4; both are in.
- Result: 17,157 PXDs excluded (v1 study 3,111; preregistered trees 14,038; noted 8), no Tier B left. Most of the
  preregistered-tree hits come from the 2026-12-02 tracks' candidate lists (alkylation db-free prescreen 11,035
  PXDs), which v1's rule counts as named in a preregistered tree. So every pick is a download (Tier A).
- The lab rule (labs that supplied a v1 test, interval, calibration or series PXD) is applied in `select_psmv2.py`.
  Labs come from v1 manifest roles test/interval/calibration/series, the v1 truth table, the v1 calibration-run
  table and the v1 replacement logs. Both the lab key from today's listing and v1's recorded key are used
  (`v1-labs-psmv2.tsv`).

## Selection (`select_psmv2.py`, `manifest-psmv2.tsv`, `manifest-psmv2.log`, `eligible-psmv2.tsv`)

- **SE.** The protocol's definition is "≥ 15 runs of a standard digest". It is implemented as:
  - a standard-digest word in title/description and a series word;
  - ≥ 15 eligible runs whose file name names the standard (hela, k562, yeast, ecoli) or carries a qc/std/standard
    token. v1's bad-file tokens qc/std/standard are not applied to SE.
- **SE history.** A first metadata pass without the file-name condition also took PXD014524: HEK293 dilution runs,
  not named for a standard digest. The file-name condition was added before the freeze.
- **Only one series qualifies:** PXD014124, a HeLa digest (Pierce) on one Q Exactive HF-X, with µPAC and PepMap
  columns at 1–3 h gradients and 15k–60k resolution. It is a method-comparison series, not a longitudinal QC series.
  SE therefore has 1 series and 0 reserves, and A5 is decided on this one series.
- **S5.** A project qualifies if either holds:
  - every gradient length stated in its protocol text lies in 10–25 min;
  - Evosep with 60 or 100 SPD only.
  The regular expressions are in the script. The run's class comes from the header check (task class `auto`; it
  must be FTMS, ITMS or timsTOF).
- **Astral.** Not a set here. An Astral + Orbitrap project can enter S1, and its Astral runs fail the class check.
- **cam.** `cam` = 0 (Sage without fixed carbamidomethyl C) only when the protocol text names no alkylation (v1 §4),
  by the word list in the script. There is no W3 project, so no label search.
- **Positions.** Python's `round` (half to even), as v1.

## Header-check replacement (`plan_psmv2.py`)

- A failing run is replaced by the next eligible run of its project in name order that is not already selected.
- If there is none after it, the search wraps to the earlier runs (a failing last-position run would otherwise
  force a project replacement).
- A conversion or search failure counts as a header-check failure (v1: "a run that cannot be searched is replaced by
  the header-check rule"). Failures are retried once before the planner is run.

## FASTag runs (`run_psmv2.py`)

- Frozen command: `-in <input> -out tags.tsv -qc_out qc.tsv -qc_psm_estimate_v2 -census -threads T -no_progress`.
- Predicted and series predicted runs: a second run of the same command with `-qc_out qc-anchored.tsv
  -qc_psm_calibration <project table>`.
- Anchor tables (`anchors_psmv2.py`): `tools/psm_anchor.py` of the frozen commit, run on the 3 anchors (census +
  `results.sage.tsv.gz`) with `--class` = the anchors' `psm_estimate_class` and the defaults.

## Scorer (`score_psmv2.py`)

- Endpoints exactly as PREREG §5. Interval endpoints (A1–A4) get cluster-bootstrap 95 % intervals for reporting;
  the pass rules use the point values.
- **F1** "within ×/÷ 2" means est > 0, obs > 0 and 1/2 ≤ est/obs ≤ 2. F1 is over every run of S1–S3, SE and S5,
  anchors included.
- **N1** pools the near-empty MS2 of every scored run.
- **Observed** = the committed truth count (v1 G4-D6).
- **Selftest:** PASS (10 rows: the `v2` rows of 6 scopes and the `anchor_refit_loo` rows of 4 scopes of
  g5dev/g5_summary.tsv; max |diff| 4.8e-05). It reads the shipped table of the frozen commit
  (`inputs/psm_calibration_v2-b710427c.tsv`, r3), whose rates equal r2's used by the development analysis.
- A pre-freeze smoke run of `score` on development data (the v1 study's runs) ran end to end. It is not part of
  the study.
