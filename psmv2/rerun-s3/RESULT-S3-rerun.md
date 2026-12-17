# RESULT, deviation S3-R1: the timsTOF stratum of PREREG-psm-v2 rerun with FASTag 1.18.1 (2026-12-16)

**Verdict (frozen scorer, frozen rules, S3 rows replaced):**
- **A4 S3 (timsTOF anchored): 4.7 % [0.6, 10.9], 12 runs of 4 projects: PASS** (bar ≤ 35 %; first time scored).
- **A3 now FAILS:** 39/39 predicted runs lie within ×/÷ 2.8, Wilson 95 % 0.910-1.00, which no longer contains 0.90.
  At G5 it was 27/27 with Wilson 0.875-1.00 and passed. The interval factor 2.8 is wider than a 90 % interval.
- A1 6.2 % [2.6, 11.7] PASS, A2 +2.5 % [-3.6, +9.7] PASS, A5 0.155 FAIL (unchanged, not rerun).
- **C1 still does not hold** (A3 and A5 fail). C2 holds (F1 0/123, F2 0/12). C3 holds (N1 0 of 136,707).
- As for S1 at G5, the S3 pass is a held-out number but does not make the anchored use "tested" for timsTOF: that
  description rests on C1. No default, no mzQC term, `validated` stays 0.

Protocol of this rerun: `DEVIATION-S3-rerun.md`, committed (7915f43, 10:20:19) before any header check, Sage or
FASTag run on a study run. It came after the development-data identity check (1.18.1 on 5 development mzML,
10:14:40-10:14:53), whose result was known when the note was written (corrected in the note). Anchor tables
committed (c4438ef) before any FASTag run on a predicted S3 run. Score: `g5/score/`, run once.

## What changed and what did not

- Binary on the 36 S3 runs: FASTag 1.18.1 (release tarball sha256 bfec3a1e…adcf, `FASTag.bin` 27ca936f…1ee2).
  Everything else as frozen: run list, committed truth, command, `psm_anchor-b710427c.py` with defaults, scorer.
  The S1, S2, SE and S5 rows are the committed G5 rows.
- The full b710427c..v1.18.1 diff also moves OpenMS (develop `70cebcd144`, 2026-11-02, to develop `db4a504491`,
  2026-12-02, plus the mzQC reader, pinned commit `8024a93964`). The identity checks below cover it.
- Operational: dax instead of data; downloads by `pxd --root` (private root on dax scratch): PRIDE MD5 ok and size
  equal to the frozen file list on 36/36 (`g5/md5-check.tsv`). The frozen file list has no SHA-1 for any of the 36
  files, so `link_verify.py`'s SHA-1 step was skipped (size only); the frozen `fetch_psmv2.py` has the same silent
  skip, which made G3's "PRIDE SHA-1 checked" a size check for every S1-S3 file it downloaded (96 scored S1-S3 runs
  have no SHA-1 in the lists, `g5/filelist-sha1.tsv`). conda-forge p7zip 16.02 for the `.zip` runs; Sage 0.14.7 run
  again because the original results were deleted with the study tree.

## Checks (all passed)

Files: `checks/identity-dev.tsv`, `checks/identity-s3.tsv`, `g5/truth-check.tsv`, `g5/bin-check.tsv`,
`g5/md5-check.tsv`. `checks/truth-check.tsv` is the snapshot committed with the anchor tables (c4438ef): 35/36,
because PXD064202 `220826_Jc2_1_Astro_Slot1-45_1_2452` was not yet downloaded and searched. The final check is
`g5/truth-check.tsv`, 36/36.

| Check | Result |
|---|---|
| Development mzML, b710427c vs 1.18.1 (5 runs: PXD003531, PXD014764, PXD040407, PXD004541, PXD010783), frozen command and `-qc_psm_calibration` with two G4 tables | `tags.tsv`, `tags.census.tsv`, `qc.tsv` and both anchored `qc.tsv` identical apart from the version rows (25/25 files) |
| Two S3 anchor runs (PXD064672, PXD063434), b710427c vs 1.18.1 | census and tags byte-identical; only the `psm_estimate*` rows differ (n/a → a value) |
| FASTA files | sha256 equal to G3 (`g3/SHA256SUMS-proteomes`): human, mouse from the v1 FASTA directory, UP000230709 rebuilt from UniProt 2026_04 |
| Inputs (pxd catalog) | PRIDE MD5 ok and size equal to the frozen file list on 36/36 (the list carries no SHA-1) |
| Sage rerun vs committed truth (`g5/truth-check.tsv`) | identified count equal on 36/36 runs |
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

## Corrections after review (2026-12-16)

- The input check named the frozen file list's SHA-1 (36/36). The list has no SHA-1 for these files; only size was
  compared there. The integrity evidence is pxd's PRIDE MD5, now recorded per file (`md5_check.py`,
  `g5/md5-check.tsv`: 36/36). The frozen `fetch_psmv2.py` has the same silent skip (`g5/filelist-sha1.tsv`).
- The checks pointed at `checks/`, whose `truth-check.tsv` is the 35/36 snapshot from c4438ef. They now point at
  `g5/truth-check.tsv` (36/36).
- The protocol line now says that the development-data identity check ran before the deviation note, and the OpenMS
  move inside b710427c..v1.18.1 is named. The helper scripts that ran on dax (`identity_dev.sh`, `fetch_s3.sh`,
  `fetch_s3_rev.sh`, `driver_sage.sh`) are committed verbatim.
- No number or verdict changed.

## Owner decision (2026-12-17)

Recorded by the owner as the planned continuation of PREREG-psm-v2 (deviation S3-R1), with the A3 FAIL. No refit;
documentation unchanged. See DEVIATION-S3-rerun.md (last section) and `psmv2/DEVIATIONS-after-G5.md`.
