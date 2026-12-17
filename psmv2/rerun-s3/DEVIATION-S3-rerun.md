# PREREG-psm-v2, deviation S3-R1: the timsTOF stratum rerun with the fixed binary (written 2026-12-16, committed 10:20 CET)

**Owner decision 2026-12-17: recorded as the planned continuation of PREREG-psm-v2 (see the last section and
`psmv2/DEVIATIONS-after-G5.md`).**

Committed (7915f43, 10:20:19 CET) before any header check, Sage run or FASTag run on a study run of this rerun (the
header and Sage step started 10:20:58; the anchor FASTag step 11:19:46). It was **not** written before every FASTag
1.18.1 run: identity check 1 below, on development mzML, had already run (`identity_dev.sh`, 10:14:25-10:14:54;
1.18.1 at 10:14:40-10:14:53), and the download of the 36 study files had started (10:07:30). See "Corrections after
review" at the end; the text as committed before the runs is 7915f43. Branch `w1216-psm-v2` of
okohlbacher/fastag-bench-harness, from `prereg/psm-v2` at be771ee (the frozen protocol, G1 53d4ecd, is not changed).

## Why

- At G5 the frozen binary (b710427c) wrote `psm_estimate_class n/a` on every Bruker `.d` run ("the MS2 analyser class
  is not known"). So S3 (6 projects, 36 runs) had no shipped and no anchored estimate and counted for C2/C3 only
  (RESULT-psm-v2.md, "Finding: no PSM estimate on Bruker .d input").
- The fix is FASTag PR #221 (merge d75ee9cf, 2026-12-03), first released in 1.18.1. RESULT-psm-v2.md and the BACKLOG
  list this rerun as the open continuation of the test.

## The one change: the FASTag binary on the S3 runs

- Used: release **FASTag 1.18.1**, `FASTag-1.18.1-linux-x64.tar.gz` (GitHub release v1.18.1, sha256
  bfec3a1e8b223b3adc2cd08dd90ba4be51318b1b12b31d3757d3222eadd3adcf; `FASTag.bin` sha256
  27ca936f8ce1a029656729c03d02fe3f0ee45dd705192836904f538a4a391ee2; reports "FASTag 1.18.1 (OpenMS
  3.7.0-pre-HEAD-2026-12-02)").
- Why this release:
  - It is the first release that contains #221 (`git merge-base --is-ancestor d75ee9cf v1.18.1`; v1.18.0 does not).
  - `git diff b710427c v1.18.1 -- src/RunQC.cpp src/RunQC.h` is the #221 hunk only (psmClass(): an unknown MS2
    analyser takes the timsTOF class on a Bruker input or a model naming timsTOF, Astral excepted).
  - The shipped v2 table is byte-identical (`share-FASTag-digest/psm_calibration_v2.tsv` sha256 4d2d1b45…edf3 in
    both bundles, version psmv2-dev-20261202-r3), and `tools/psm_anchor.py` is unchanged between the two commits.
    The anchor tables are made with the frozen copy `g2/psm_anchor-b710427c.py` anyway.
  - Both frozen options (`-qc_psm_estimate_v2`, `-qc_psm_calibration`) exist in 1.18.1 with the frozen meaning.
  - Not only the estimator moves: the full diff b710427c..v1.18.1 (105 files) also moves OpenMS from develop
    `70cebcd144` (2026-11-02) to develop `db4a504491` (2026-12-02) plus `MzQCFile::load` (OpenMS/OpenMS#11039, pinned
    commit `8024a93964`; FASTag CHANGELOG 1.18.0). The binaries report OpenMS 3.7.0-pre-HEAD-2026-11-02 (b710427c)
    and 3.7.0-pre-HEAD-2026-12-02 (1.18.1). The CHANGELOG states byte-identical outputs on mzML, MGF, Thermo `.raw`
    and Bruker `.d` except two OpenMS fixes (`-out_spectra` mzPeak filter strings; `-recon_id_out` mzIdentML
    userParams), neither of which the frozen command uses. That statement is not evidence for these runs; the
    identity checks below are. (Added after review, see the end.)
- Why not 1.23.2: `-qc_psm_estimate_v2` was removed in 1.21 (CHANGELOG 1.21.0 "Removed"; exit 6). The frozen command
  and the shipped-table rows that C2 (F1) scores cannot be produced by it.
- Identity checks (reported in RESULT-S3-rerun.md):
  1. Development mzML, not study data (5 runs on dax /scratch/kohlbach/gate-in: PXD003531, PXD014764, PXD040407,
     PXD004541, PXD010783): b710427c vs 1.18.1 with the frozen command and with `-qc_psm_calibration` (two committed
     G4 tables). Expected: `tags.tsv` and `tags.census.tsv` byte-identical; `qc.tsv` identical apart from version
     rows and the rows qc_version 5 added. (This check had already run, 10:14:25-10:14:54, when this note was
     written: its "Expected" text and the stop rule below were written with its passing result on disk.
     Development data only, so no held-out data was seen.)
  2. On the S3 runs: the census bins of 1.18.1 (n_ms2, n_sparse, n_tn, n_un) must equal the frozen binary's bins in
     the committed `g5/runs-scoring.tsv`. In addition, b710427c is run once more on 2 S3 anchor runs and its census
     is compared byte for byte with 1.18.1's. (The frozen binary's output on these runs was already produced and
     scored at G5; this repeats it and reveals nothing new.)
  If check 1 or 2 fails, the rerun stops and the difference is reported; nothing is scored.

## Unchanged

- Run list: the 36 S3 runs of the committed truth table `g3/truth-psmv2.tsv` (status ok), with their roles
  (anchors = positions 0, 2, 4; predicted = 1, 3, 5): `rerun-s3/tasks-s3.tsv`, `rerun-s3/truth-s3.tsv`.
  No reselection, no replacement.
- Truth: the committed G3 counts (`identified`) are `obs`. Not recomputed for scoring.
- Command: `-in <run> -out tags.tsv -qc_out qc.tsv -qc_psm_estimate_v2 -census -threads 16 -no_progress`; predicted
  runs also `-qc_out qc-anchored.tsv -qc_psm_calibration <project table>` (frozen `run_psmv2.py`, unchanged).
- Anchor tables: frozen `anchors_psmv2.py` with `g2/psm_anchor-b710427c.py`, defaults, base = the shipped v2 table,
  `--class` = the anchors' `psm_estimate_class`. Committed with sha256 before any FASTag run on a predicted S3 run
  (the G4 rule). A project psm_anchor.py refuses (0 identified: PXD064272, PXD063231 expected) is C2/C3 only.
- Scorer: frozen `score_psmv2.py score`, run once, on `g5/runs-scoring.tsv` with its 36 S3 rows replaced by the
  rerun's rows (`collect_psmv2.py`, unchanged). Every other row (S1, S2, SE, S5) stays as committed at G5. Same
  endpoints, pass rules, seed and bootstrap.

## Operational changes (no effect on content)

- Node and tree: dax, `/scratch/kohlbach/w1216-psm-v2/` (the study tree on data was moved away on 2026-12-08). The
  runner's path constants (STUDY, SCRATCH, DOWNLOADS) are set by `rerun-s3/run_w1216.py`, which imports the frozen
  `run_psmv2.py` unchanged.
- Inputs: the study's downloads are gone, so the 36 files are fetched again with the group's `pxd` tool into a
  private root on dax scratch (`pxd --root .../pxdroot get`, PRIDE MD5 and size; the group mirror lacks them and its
  Ceph quota is tight; precedent: silac-v5 D1), then checked against the SHA-1 and size of the frozen PRIDE file
  list (`inputs/pride-filelists-2026-12-02.tar.gz`) as `fetch_psmv2.py` does, and linked where `stage()` looks.
  **Correction:** the frozen list has no SHA-1 for any of the 36 files (empty `checksum`), and `link_verify.py`,
  like `fetch_psmv2.py`, compares SHA-1 only `if sha1`. So this step compared size only. The integrity check that
  ran is pxd's PRIDE MD5 (36/36 ok, `g5/md5-check.tsv`).
- Unpacking: dax has no system `7z`; the frozen `stage()` calls `7z x` for the `.zip` runs, so conda-forge p7zip
  16.02 is installed in a scratch env (`/scratch/kohlbach/w1216-psm-v2/env7z`) and put first on PATH. `.tar` runs
  use `tar` as before.
- Sage: the original `results.sage.tsv.gz` were deleted with the study tree, but `collect_psmv2.py` and
  `psm_anchor.py` need the per-spectrum identifications. Sage 0.14.7 is therefore run again on the 36 runs (frozen
  `sage_psmv2.py`, `sage/timsTOF.json`, cam as committed). FASTA files: the frozen G3 files; their sha256 equal
  `g3/SHA256SUMS-proteomes` (human and mouse copied from the v1 FASTA directory on Ceph; UP000230709 rebuilt with
  the frozen rule from UniProt release 2026_04, the release recorded at G3).
  Check: per run, the rerun's identified count must equal the committed truth, and the census-joined bins
  (obs_join, y_tn, y_un, y_sp) must equal the committed values. If they differ, `obs` stays the committed truth, the
  anchor tables use the rerun's identifications, and the difference is reported.

## What the rerun can decide

- C1 cannot hold whatever S3 gives: it needs A5, which failed on the frozen series (PXD014124, 0.155 > 0.15) and is
  not rerun. A1-A3 pooled are rescored with S3 included and reported.
- A4 S3 (timsTOF) is scored for the first time. As for S1 at G5, a pass is reported as a held-out number but does
  not make the anchored estimate "tested" for timsTOF, because that description rests on C1.
- F1 and N1 are rescored with the S3 runs' QC values; F2 (S5) does not change. A change of the C2 or C3 verdict
  is reported as such.
- No default, no mzQC term, no refit on these data. The shipped table's `validated` stays 0.

## Corrections after review (2026-12-16, after the result)

An independent review of the rerun found three statements in this note that were wrong or incomplete. They are
corrected above, marked in place; the text as committed before the runs is 7915f43. None of them changes a run, a
number or a verdict.
- **Timeline.** The note said "Written before any FASTag 1.18.1 run". In fact `identity_dev.sh` had run 1.18.1 on the
  5 development mzML (10:14:40-10:14:53) before the branch existed (10:16) and before this note was committed
  (10:20:19); its result (25/25 files identical apart from version rows) was on disk when check 1's "Expected" text
  and the stop rule were written. The 36 downloads had also started (10:07:30). What the note did precede: every
  header check and Sage run on a study run (that step started 10:20:58) and every FASTag run on a study run (the
  anchor step started 11:19:46).
- **Input integrity.** The SHA-1 check against the frozen file list did not happen: the list has no SHA-1 for any S3
  file, and `link_verify.py` skipped the step silently (size only). The PRIDE MD5 check by pxd did happen: 36/36 ok,
  sizes equal to the frozen list (`g5/md5-check.tsv`, `md5_check.py`). The same silent skip is in the frozen
  `fetch_psmv2.py` (pre-existing): in the frozen lists, all 96 scored S1-S3 runs have no SHA-1 (S5 and SE, 27 runs,
  have one; `g5/filelist-sha1.tsv`), so G3's "PRIDE SHA-1 checked" was a size check for every S1-S3 file that
  `fetch_psmv2.py` downloaded.
- **OpenMS.** "Only the binary changes" cited only the RunQC diff. The OpenMS move inside b710427c..v1.18.1 is now
  named above. The identity checks cover it empirically (25/25 development files, census and tags byte-identical on
  2 S3 anchors, bins equal on 36/36 S3 runs).

## Owner decision (2026-12-17)

- The owner records this rerun as the planned continuation of PREREG-psm-v2: deviation **S3-R1**, binary FASTag
  1.18.1, with its result as scored once (RESULT-S3-rerun.md): A4 S3 4.7 % [0.6, 10.9] PASS; A3 FAILS by
  over-coverage (39/39 within ×/÷ 2.8, Wilson 0.910-1.00); C1 still does not hold (A3 and A5); C2 and C3 hold.
- The documentation stays as it is (the anchored estimate is untested for every class). Nothing is refitted on
  these data; the factor 2.8 stays, and a calibrated factor needs development data.
- The list of deviations after G5 is `psmv2/DEVIATIONS-after-G5.md` (RESULT-psm-v2.md is covered by `SHA256SUMS`
  and stays as committed at G5).
