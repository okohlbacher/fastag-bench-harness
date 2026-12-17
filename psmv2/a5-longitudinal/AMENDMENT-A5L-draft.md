# AMENDMENT-A5L (DRAFT, not approved, not frozen): the anchored PSM estimate on longitudinal QC series

**Status 2026-12-17: DROPPED by the owner (never approved, frozen or run). Its only candidate, PXD042233, is spent;
see the last section and `psmv2/DEVIATIONS-after-G5.md`.**

Status: draft for the owner, 2026-12-16. Nothing of it has run. No spectrum, search result or metadata file inside
the candidate project has been opened; its PRIDE file list (names, sizes, categories) has been read, and the
selection rule's revision R1 was written after that (SELECTION-RULE-A5L.md, "Revision R1"). It becomes a protocol
only when the owner approves it and it is frozen.

## 1. Why

- PREREG-psm-v2 A5 (the within-lab endpoint of C1) was decided on one series, PXD014124. That series was a column
  and gradient comparison, not a QC stream: the 5 predicted runs on the anchors' column were within 1-5 %, the 6 on
  another column 26-89 % too high, and A5 failed at 0.155 against 0.15.
- The frozen protocol has no substitute series (SELECTION-RULE-A5L.md, first section), so the within-lab claim
  ("anchor on a few searched QC runs, then follow the instrument") is untested. This amendment is a new,
  separate test of that claim. It does not change the psm-v2 verdicts: C1 there stays "does not hold".

## 2. Claim under test

**C1-L:** on one instrument of one lab, anchored on its first 3 searched QC runs of a standard digest
(`tools/psm_anchor.py`, defaults), FASTag's estimate (`psm_estimate_unflagged` with `-qc_psm_calibration`) for the
lab's later QC runs of the same standard and LC method is within 15 % (median absolute relative error).

## 3. Data

- Source: PXD042233, "Large collection of HeLa LFQ quality control and maintenance runs" (7,444 HeLa QC raw files
  2013-2020, a MaxQuant output per raw file). By file name: 31 instrument groups with a numeric serial, plus 432
  runs of 5 instruments with an alphanumeric serial that the grouping pattern does not parse (not candidates under
  this draft; the largest, 226 runs, would not rank among the 6 picked below anyway). It is the only PRIDE project
  that passes the A5-L rule with revision R1 (`screen/candidates-R1.tsv`; with the narrow reading of "performance",
  question Q0); it is excluded today only because the 2026-12-02 alkylation prescreen names it (question Q2).
- Series: an instrument group (file-name token `<model>_<number>`, e.g. `Q-Exactive-HF-X-Orbitrap_6070`).
  Groups ordered by run count (`screen/PXD042233-instrument-groups.txt`); the first two of different models are the
  series, the next 4 the reserves. With today's file list: QE HF-X 6070 (564 runs) and QE HF 207 (412 runs); reserves
  QE HF-X 6071, 6075, 6101 and 6096 (the next 4 groups by run count).
- Window (question Q5): the series' first 8-week window, in acquisition order (date and time in the file name),
  that holds at least 15 runs passing the header check. Anchors = its first 3 runs; predicted = 12 runs spread
  evenly over its other runs (indices round(k·(m-1)/11), k = 0..11).
- Header check (before Sage or FASTag; v1/psm-v2 code): DDA, FTMS MS2 ≥ 90 %, readable, and the last MS2 retention
  time within ±10 % of the median of the 3 anchors (same gradient). A failing run is replaced by the next run in
  time order inside the window; a window that cannot reach 15 runs moves to the next window; a group without one is
  replaced by the next reserve.
- Read before the freeze: only PRIDE file names, sizes and categories. `pride_metadata.csv`, `mq_summaries.csv`, the
  SDRFs and every per-run MaxQuant zip stay closed until the truth is committed.

## 4. Truth

- Primary: Sage 0.14.7 with the frozen psm-v2 configuration (`sage/FTMS.json`, cam 1, human reviewed proteome +
  cRAP, sha256 as psm-v2 G3), one search per run, rank-1 targets at spectrum q ≤ 0.01. Committed with sha256 before
  any FASTag run.
- Author identifications (descriptive only): the run's MaxQuant `summary.txt` "MS/MS identified" from its zip,
  read after the truth is committed; Spearman ρ against Sage per series.

## 5. Software (question Q4)

- FASTag release current at the freeze (today 1.23.2), the user-facing path since 1.21:
  `-in <run> -out tags.tsv -qc_out qc.tsv -census_out census.tsv` on the anchors;
  `... -qc_psm_calibration <series table>` on the predicted runs.
- `tools/psm_anchor.py` of the same release, defaults (`--min-spectra 100 --factor 2.8 --fdr 0.01`),
  `--class FTMS --base data/digest/psm_calibration_v2.tsv`.
- The estimator's arithmetic is the same as psm-v2's (1.18.1 to 1.23.2 changed only table reading, messages and the
  removal of the shipped-table mode). The census can differ because tagging defaults changed since 1.18.1 (for
  example the alias budget in 1.22.0); anchors and predicted runs use the same binary, so the test holds for it.

## 6. Endpoint and decision

- **A5-L:** median |est − obs| / obs over each series' predicted runs with ≥ 100 identified MS2: ≤ 0.15 for each
  series (the frozen A5 bar).
- Descriptive (decide nothing): bias 2^mean(log2(est/obs)) − 1, coverage of ×/÷ 2.8, Spearman ρ within the series,
  the full-span version (anchors = the group's first 3 runs, 12 predicted spread over all later runs), and the
  author-ID cross-check.
- **C1-L holds** if A5-L passes on both series. Then the documentation may say: "On two instruments of one lab's
  HeLa QC series, anchored on 3 searched QC runs, the estimate was within 15 % (median) over the following 8 weeks."
  Nothing about other labs. No default changes, no mzQC term, `validated` stays 0 in shipped tables.

## 7. Owner questions (recommended answer first)

- **Q0. Approve revision R1 of the selection rule itself?** R1 was written after the rule found nothing and after
  PXD042233's file list had been broken down by instrument; its file-name pattern comes from that breakdown, so R1
  was built around the one project it admits. It is metadata only and its three changes (whole-project QC titles,
  yyyy_mm_dd dates, one series per instrument token) follow the rule's intent, but it is not a blind rule. Approve it together with the
  narrow reading of the QC word "performance (monitoring)" (= "performance monitoring", "instrument
  performance"), which is the reading the screen used; read as bare "performance", two method studies pass stage 2
  (PXD055252, PXD029269) and a third is pending on dates (PXD062536), none a QC stream. Recommended: approve both
  and state in the frozen amendment that R1 is post hoc. If not, A5-L has no QC series.
- **Q1. Approve A5-L as a new preregistered test?** Recommended: yes. It is the test the psm-v2 result asked for,
  and the data cost is small (2 × 15 runs of ~2.5 GB, plus reserves).
- **Q2. Does a mention in a metadata-only prescreen list spend a data set?** PXD042233 appears only in the
  alkylation prescreen (`sel/prescreen.tsv`, "no_keyword", no file fetched or read). Recommended: no, provided no
  file of it was read. Add that rule for later selections too; it frees most of the 11,035 prescreen PXDs that
  psm-v2's exclusion list counted as used. If the answer is yes, PRIDE has no eligible longitudinal series and A5-L
  cannot run.
- **Q3. Two series from one lab and one project?** Recommended: accept, and state it as a limitation (one lab's QC
  stream). The psm-v2 rule "one project per lab per set" was written for cross-lab endpoints.
- **Q4. Binary: the current release (1.23.2) or 1.18.1 with the frozen psm-v2 command?** Recommended: the current
  release. It is what users run, and `-qc_psm_estimate_v2` no longer exists.
- **Q5. Window: 8 weeks from the first eligible run (primary) and the full span (descriptive)?** Recommended: yes.
  A QC stream changes columns and gradients over months; 8 weeks keeps one LC setup likely without reading the
  lab's metadata before the freeze.

## Corrections after review (2026-12-16)

- The instrument-group count is now one count (31 with a numeric serial, plus 432 runs of 5 instruments that the
  pattern does not parse; `candidates-R1.tsv`'s "32" counts those as one unnamed group). The draft said 30.
- The status line now says that PXD042233's file list was read and that R1 came after it; Q0 asks the owner to
  approve R1 itself, with the narrow reading of "performance".

## Owner decision (2026-12-17): A5-L dropped

- **A5-L is dropped.** Its only candidate, PXD042233, is spent under the owner's PRIDE rule (2026-12-16): PRIDE
  metadata fields that a frozen rule reads keep a PXD eligible, but reading its result or search files, or browsing
  it by hand, spends it, and an agent reading a project's text to develop a rule counts as by hand. Revision R1 was
  written after PXD042233's PRIDE file list had been broken down by instrument (`pxd042233_breakdown.py`,
  10:45:28), and R1's grouping item comes from that breakdown.
- Without R1 the rule finds no QC series (narrow reading of "performance (monitoring)"); the bare reading adds only
  method studies that are not QC streams (PXD055252, PXD029269; PXD062536 pending on dates).
- **A5 stays: no eligible longitudinal series under the frozen rule.** PREREG-psm-v2 A5 rests on PXD014124 alone
  (15.5 %, FAIL), and C1 does not hold.
- Q0-Q5 above are closed with the amendment. PXD042233 counts as spent for later selections. Nothing of A5-L was
  run, and no data file of PXD042233 was fetched or read.
