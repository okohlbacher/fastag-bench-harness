# RESULT, deviation S3-R1: the timsTOF stratum of PREREG-psm-v2 rerun with FASTag 1.18.1 (2026-12-16)

**Verdict (frozen scorer, frozen rules, S3 rows replaced):**
- **A4 S3 (timsTOF anchored): 4.7 % [0.6, 10.9], 12 runs of 4 projects: PASS** (bar ≤ 35 %; first time scored).
- **A3 now FAILS:** 39/39 predicted runs lie within ×/÷ 2.8, Wilson 95 % 0.910-1.00, which no longer contains 0.90.
  At G5 it was 27/27 with Wilson 0.875-1.00 and passed. The interval factor 2.8 is wider than a 90 % interval.
- A1 6.2 % [2.6, 11.7] PASS, A2 +2.5 % [-3.6, +9.7] PASS, A5 0.155 FAIL (unchanged, not rerun).
- **C1 still does not hold** (A3 and A5 fail). C2 holds (F1 0/123, F2 0/12). C3 holds (N1 0 of 136,707).
- As for S1 at G5, the S3 pass is a held-out number but does not make the anchored use "tested" for timsTOF: that
  description rests on C1. No default, no mzQC term, `validated` stays 0.

Protocol of this rerun: `DEVIATION-S3-rerun.md`, committed (7915f43) before any FASTag 1.18.1 or Sage run on a study
run. Anchor tables committed (c4438ef) before any FASTag run on a predicted S3 run. Score: `g5/score/`, run once.

## What changed and what did not

- Binary on the 36 S3 runs: FASTag 1.18.1 (release tarball sha256 bfec3a1e…adcf, `FASTag.bin` 27ca936f…1ee2).
  Everything else as frozen: run list, committed truth, command, `psm_anchor-b710427c.py` with defaults, scorer.
  The S1, S2, SE and S5 rows are the committed G5 rows.
- Operational: dax instead of data; downloads by `pxd --root` (private root on dax scratch, PRIDE MD5) and the
  frozen file list's SHA-1 (36/36 ok); conda-forge p7zip 16.02 for the `.zip` runs; Sage 0.14.7 run again because
  the original results were deleted with the study tree.

## Checks (all passed; `checks/`, `g5/bin-check.tsv`)

| Check | Result |
|---|---|
| Development mzML, b710427c vs 1.18.1 (5 runs: PXD003531, PXD014764, PXD040407, PXD004541, PXD010783), frozen command and `-qc_psm_calibration` with two G4 tables | `tags.tsv`, `tags.census.tsv`, `qc.tsv` and both anchored `qc.tsv` identical apart from the version rows (25/25 files) |
| Two S3 anchor runs (PXD064672, PXD063434), b710427c vs 1.18.1 | census and tags byte-identical; only the `psm_estimate*` rows differ (n/a → a value) |
| FASTA files | sha256 equal to G3 (`g3/SHA256SUMS-proteomes`): human, mouse from the v1 FASTA directory, UP000230709 rebuilt from UniProt 2026_04 |
| Sage rerun vs committed truth | identified count equal on 36/36 runs |
| Census bins of 1.18.1 + rerun Sage vs committed G5 bins (n_ms2, n_sparse, n_tn, n_un, obs_join, y_tn, y_un, y_sp) | equal on 36/36 runs |
| FASTag anchored number vs recomputation from the bins (scorer check) | 51 rows, max rel. diff 0 |

## S3 anchors and predicted runs

- Tables (`g4/tables.tsv`, sha256 in `g4/SHA256SUMS-anchors`): PXD063397 (p_tagged 0.636, p_untagged 0.344),
  PXD063434 (0.557, 0.342), PXD064202 (0.474, 0.267), PXD064672 (0.699, 0.409). PXD063231 and PXD064272 refused
  (0 identified in every run, as at G3): C2/C3 only.
- Predicted runs (anchored error): PXD064672 −0.2, −0.6, −0.6 %; PXD064202 −0.4, +0.6, +6.8 %; PXD063434 −2.8,
  −15.0, +34.4 %; PXD063397 +6.7, −10.7, −10.3 %. Median 4.7 %, bias +0.0 %, 12/12 within ×/÷ 2.8.
- The same numbers were known post hoc before this rerun: RESULT-psm-v2.md's supplement computed a 3-anchor refit
  from the census bins, 4.7 % (bias 0.0 %). This rerun shows the released binary produces them.

## Descriptive (decides nothing)

- Shipped table, unanchored, S3: 18.8 % median error (24 runs with ≥ 100 identified), bias −4.3 %, ρ 0.75.
- Flag sensitivity: the 12 S3 runs of PXD063231 and PXD064272 have 0 identified MS2, yet the shipped table
  estimates 28,700-52,500 for each and none is flagged (their tag yields, 0.15-0.38, are above the timsTOF limit). Runs
  shipped ≥ 4× observed: 22 (was 10), 2 flagged (the PXD069669 runs). C2 tests false flags only; it says nothing
  about missed failures, and on timsTOF the tag-yield flag missed all 12 zero-ID runs.
- Residual η² (anchored, predicted S1-S3): model 0.35, serial 0.37, project 0.38.

## Footprint

dax:/scratch/kohlbach/w1216-psm-v2/ (~244 GB: private pxd root 112 GB, unpacked runs and Sage/FASTag work). Nothing
deleted. It can go to `.to-delete-<date>` once this result is accepted.
