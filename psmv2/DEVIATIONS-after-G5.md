# PREREG-psm-v2: deviations and amendments after G5 (record, 2026-12-17)

The frozen protocol (§0) lists every change after the freeze as a deviation in the result. `RESULT-psm-v2.md` is
covered by `SHA256SUMS` (G5, be771ee), so it stays as committed; the changes after G5 are listed here, each with the
owner's decision. Branch `w1216-psm-v2` of okohlbacher/fastag-bench-harness, from `prereg/psm-v2` at be771ee; the
frozen branch is not changed. Nothing was refitted on study data for this record.

## Deviations after G5 (each recorded when it happened)

- **S3-R1** (protocol committed 2026-12-16 10:20 CET, 7915f43; anchor tables 11:23, c4438ef; scored once 11:30,
  efd0c91; **recorded by the owner on 2026-12-17 as the planned continuation of this test**): the S3 (timsTOF)
  stratum rerun with FASTag **1.18.1**, the first release with the Bruker class fix (FASTag #221).
  - Why: at G5 the frozen binary gave no PSM estimate on Bruker `.d` input, so S3 counted for C2/C3 only and A4 S3
    was not estimable (RESULT-psm-v2.md, "Finding: no PSM estimate on Bruker .d input").
  - The one change is the binary on the 36 S3 runs. Run list, committed truth, command, anchor tool
    (`g2/psm_anchor-b710427c.py`), scorer, seed and the S1, S2, SE and S5 rows are as frozen. The diff
    b710427c..v1.18.1 also moves OpenMS (develop 70cebcd144 to db4a504491 plus the mzQC reader); the identity checks
    cover it (25/25 development files identical apart from version rows; census and tags byte-identical on 2 S3
    anchors; census bins equal on 36/36 S3 runs; Sage rerun equal to the committed truth on 36/36).
  - Result (frozen scorer, run once; `rerun-s3/g5/score/`):

    | Endpoint | G5 (2026-12-03) | S3-R1 | Bar | Verdict |
    |---|---|---|---|---|
    | A1 pooled | 6.2 % (27 runs, 9 projects) | 6.2 % [2.6, 11.7] (39, 13) | ≤ 25 % | PASS |
    | A2 pooled | +3.7 % | +2.5 % [−3.6, +9.7] | within ±15 % | PASS |
    | A3 pooled | 27/27, Wilson 0.875–1.00 | **39/39, Wilson 0.910–1.00** | ≥ 0.80, Wilson contains 0.90 | **FAIL** (was PASS) |
    | A4 S3 | not estimable | **4.7 % [0.6, 10.9]** (12 runs, 4 projects) | ≤ 35 % | **PASS** |
    | A5 PXD014124 | 15.5 % | not rerun | ≤ 15 % | FAIL |
    | F1 / F2 / N1 | 0/123, 0/12, 0/136,707 | 0/123, 0/12, 0/136,707 | §5 | PASS |

  - **A3 fails by over-coverage:** every predicted run lies within ×/÷ 2.8, so the factor 2.8 is wider than a 90 %
    interval.
  - Decisions (§6) after S3-R1: **C1 does not hold** (A3 and A5 fail). C2 and C3 hold. The A4 S3 pass is a held-out
    number; it does not make the anchored use "tested" for timsTOF, because that rests on C1.
  - **Owner, 2026-12-17:** S3-R1 is recorded as the planned continuation, with the A3 FAIL. The documentation stays
    as it is: the anchored estimate is described as untested for every class. The factor 2.8 is not refitted on
    these held-out data; a calibrated factor needs development data. No default, no mzQC term; the shipped table's
    `validated` stays 0.
  - It closes RESULT-psm-v2.md's open item "rerun S3 with the fixed binary: a new held-out test".
  - Records: `rerun-s3/DEVIATION-S3-rerun.md` (protocol, with its corrections after review),
    `rerun-s3/RESULT-S3-rerun.md` (result and checks), `rerun-s3/g4/`, `rerun-s3/g5/`.

## Amendments

- **A5-L** (selection rule 2026-12-16 10:21 CET, 2f31228; screen, revision R1 and amendment draft 10:48, ae7a583;
  **dropped by the owner on 2026-12-17**): a new test of the within-lab claim (C1-L) on a longitudinal QC series. It
  was never approved or frozen, and nothing of it ran.
  - Reason: its only candidate, **PXD042233, is spent** under the owner's PRIDE rule (2026-12-16): PRIDE metadata
    fields that a frozen rule reads keep a PXD eligible, but reading its result or search files, or browsing it by
    hand, spends it, and an agent reading a project's text to develop a rule counts as by hand. Revision R1 was
    written after PXD042233's PRIDE file list had been broken down by instrument (`pxd042233_breakdown.py`,
    10:45:28), and R1's grouping item comes from that breakdown (SELECTION-RULE-A5L.md, "Revision R1").
  - Without R1 the rule finds no QC series under the narrow reading of "performance (monitoring)". The
    bare-"performance" reading adds only method studies that are not QC streams (PXD055252 and PXD029269 pass
    stage 2; PXD062536 is pending on dates).
  - So **A5 stays: no eligible longitudinal series under the frozen rule.** A5 rests on PXD014124 alone (15.5 %,
    FAIL), and C1 does not hold.
  - The draft's owner questions Q0–Q5 are closed with it. PXD042233 counts as spent for later selections.
  - Records: `a5-longitudinal/SELECTION-RULE-A5L.md`, `a5-longitudinal/AMENDMENT-A5L-draft.md` (both with this
    decision at the end), `a5-longitudinal/screen/`.

## Open after these decisions

- Development follow-ups, on development data only, no default change: a calibrated interval factor in place of
  2.8; a QC flag that catches timsTOF runs with no identifications (the tag-yield flag missed all 12 zero-ID S3
  runs, PXD063231 and PXD064272).
- Scratch: `dax:/scratch/kohlbach/w1216-psm-v2/` (~244 GB, the S3-R1 tree) goes to `.to-delete-2026-12-17` on the
  owner's order of 2026-12-17, after this record is pushed. The scored evidence and the scripts are in this branch
  (the tree's `code/` scripts are byte-identical to the committed ones). The per-run QC outputs, logs and anchor
  inputs (444 small files, 3.8 MB; no raw data, tag or census tables, or Sage PSM tables) are copied to the
  project's `output/w1216-psm-v2/dax-results/`.
