# PREREG-psm-v2: held-out test of the PSM estimate v2 as an anchored within-lab estimate and a QC flag

**Status: approved to run by the owner (Oliver Kohlbacher, they/them) on 2026-12-02 ("run the held-out test of v2 at
full scope ... freeze PREREG-psm-v2 ... run G1→G5 without stopping"). FROZEN at the G1 commit on branch
`prereg/psm-v2` of okohlbacher/fastag-bench-harness (hash in §0), before any run of this study was selected by its
spectra, downloaded, searched or tagged.** Nothing below changes after the freeze; any later change is a listed
deviation in the result. Draft history: `output/wave-2026-12-02/psm-v2/PREREG-psm-v2-draft.md`.

## 0. Freeze record

| Item | Frozen value |
|---|---|
| G1 freeze commit | (filled by the commit that adds this file; recorded in RESULT-psm-v2.md) |
| FASTag | commit **b710427c66f35cac72113e1d1a348ec9db5922cf** of okohlbacher/FASTag (PR #215, branch feat/psm-estimate-v2), CI artifact `FASTag-linux-x64-portable.tar.gz` of its build run; installed read-only at G2 on node scratch, sha256 in `VERSION.txt` |
| FASTag command | `FASTag -in <run> -out tags.tsv -qc_out qc.tsv -qc_psm_estimate_v2 -census -threads {t} -no_progress` (all else default); for predicted runs of a project also `... -qc_out qc-anchored.tsv -qc_psm_calibration <project table>` |
| Shipped v2 table | `data/digest/psm_calibration_v2.tsv`, version `psmv2-dev-20261202-r3`, as in that commit (sha256 at G2) |
| Anchor tool | `tools/psm_anchor.py` of that commit, defaults (`--min-spectra 100`, `--factor 2.8`, `--fdr 0.01`), base = the shipped v2 table |
| Truth | Sage 0.14.7 (`/ceph/ibmi/abi/oliver/opt/sage-0.14.7/`), the v1 study's frozen configs `qcval/sage/{FTMS,ITMS,timsTOF}.json` and FASTA rules (v1 PREREG §4); identified MS2 = rank-1 target with `spectrum_q` ≤ 0.01, one search per run |
| Selection | `psmv2/select_psmv2.py` (this commit) on a PRIDE listing snapshot taken at G1, seed **20261215** |
| Scorer | `psmv2/score_psmv2.py` (this commit); its selftest reproduces `g5dev/g5_summary.tsv` of the v2 development analysis (anchor_refit_loo and v2 rows, 1e-4) |

## 1. Claims under test

v1's held-out test (RESULT-qc-validation.md) failed on level (+40 to +160 % on new projects) while ranking runs of one
class well. v2 claims no absolute count across labs. Tested:

- **C1 anchored estimate:** with rates refitted by `tools/psm_anchor.py` on 3 searched runs of a project, FASTag's
  estimate (`psm_estimate_unflagged` with `-qc_psm_calibration`) for that project's other runs is close to the truth.
- **C2 QC flag:** the shipped table's `qc_failure` (tag yield of the non-near-empty MS2 below the class limit) does not
  fire on ordinary runs, including short-gradient runs.
- **C3 near-empty premise:** MS2 with fewer than 15 peaks of positive intensity are (almost) never identified.

Descriptive only: the shipped table's unanchored errors (expected to fail as v1 did).

## 2. Data

### 2.1 Exclusions (before selection)

- Every PXD in the v1 study (`qcval/manifest-qcval.tsv`, `manifest-qcval-reserves-ext.tsv`, `exclude-qcval.tsv`,
  `g3/g3-replacements.tsv`, `g4/g4-replacements.tsv`), PXD000561, PXD001945, every PXD named in v1's §3.3 exclusion
  list, and every lab (PI + affiliation, v1's `lab_key`) that supplied a v1 test, interval, calibration or series PXD.
- v1's scope rules (OUT words, trypsin, DIA, organisms with a UniProt reference proteome, single-cell, etc.) and file
  rules (BAD_FILE names, size window) unchanged.

### 2.2 Strata and projects

| Set | Content | Size |
|---|---|---|
| S1 | Orbitrap HCD (Q Exactive family, Exploris, Fusion/Lumos/Eclipse/Ascend), FTMS MS2 | 6 projects × 6 runs |
| S2 | ion-trap CID (LTQ, LTQ Orbitrap XL/Velos/Elite, LTQ FT), ITMS MS2 | 6 projects × 6 runs |
| S3 | timsTOF (Pro/Pro 2/HT/Ultra/SCP/fleX, ddaPASEF) | 6 projects × 6 runs |
| SE | performance series: one lab, one instrument class S1–S3, ≥ 15 runs of a standard digest (HeLa, K562, yeast or E. coli standard, "QC", "performance", "longitudinal" in title/description) | 2 series × 15 runs |
| S5 | short gradients: methods text states an active gradient of 10–25 min, or Evosep 60/100 SPD; any of S1–S3 | 4 projects × 3 runs |

- **Order and passes as v1** (§3.2): newest submission first; Tier B (mirror) projects first at W0–W2, then downloads
  (Tier A/B) at W0; S2 widens W1, W2, W3 while it has < 6 projects. A multi-instrument project goes to the scarcest
  set (S3, S2, S1). One project per lab per set; a project is used in one set only (SE, S5 picked after S1–S3).
- **Runs per project:** the project's eligible DDA runs sorted by file name; 6 runs at positions spread evenly
  (indices round(k·(n−1)/5), k = 0..5; a project needs ≥ 6 eligible runs). **Anchors = positions 0, 2, 4; predicted =
  1, 3, 5.** SE: the first 3 runs by name are anchors, then 12 runs spread evenly over the rest are predicted. S5:
  3 runs spread evenly (no anchors).
- **Reserves:** the next 4 eligible projects per set in the same order (replacement by v1's header-check rule: a run
  that fails the header check is replaced by the next run of its project in name order; a project with fewer than
  6 passing runs (S5: 3) is replaced as a whole by the next reserve project).
- **Header check (before Sage or FASTag):** DDA (isolation targets distinct, v1 G3-D1), MS2 analyser class of the set
  (≥ 90 %), readable; v1's rule and code.

## 3. Truth

As v1 §4: Thermo runs converted once with the pinned FileConverter recipe; Bruker `.d` read by both tools. Sage per
run. The truth table (run, identified MS2) and its sha256 are committed (G3) before any FASTag run of this study.

## 4. Procedure

- **G2:** install the frozen FASTag; identity gate: on 10 development runs (5 PXD000561, 5 PXD001945 of the v1
  development subsample, mzML on node scratch) `qc.tsv` without the new options is byte-identical to that of FASTag
  main ddfd4b0c built the same way, apart from the run-section version row (G2 fails otherwise).
- **G3:** fetch (PRIDE, checksums), header check, convert, Sage on every selected run; truth committed.
- **G4 anchors:** FASTag (frozen command) on the anchor runs only; `psm_anchor.py --class <the run's psm_estimate_class>`
  on each project's 3 anchors (census + `results.sage.tsv.gz`) → one table per project, committed with sha256 before
  any FASTag run on a predicted run. An anchor run with fewer than 100 identified MS2 stays an anchor (a lab's anchors
  are what it searched; no outcome-based choice); if psm_anchor.py refuses the project (too few spectra), the project
  is scored for C2/C3 only and listed.
- **G5:** FASTag on predicted, series and S5 runs (frozen command; predicted and series runs also with their project
  table); `score_psmv2.py score` once; `RESULT-psm-v2.md`.

## 5. Endpoints

Relative error = (est − obs) / obs on runs with ≥ 100 identified MS2; cluster bootstrap by project (2,000 resamples,
seed 20261215); Wilson intervals for proportions.

| | Endpoint | Pass |
|---|---|---|
| **A1** | median abs. relative error of the anchored estimate, predicted runs of S1–S3 pooled | ≤ 25 % |
| **A2** | bias 2^mean(log2(est/obs)) − 1, same runs | within ±15 % |
| **A3** | coverage of [est/2.8, est·2.8] (the anchored table's factor), same runs | ≥ 0.80 and its Wilson 95 % interval contains 0.90 |
| **A4** | A1 per stratum S1, S2, S3 | ≤ 35 % each (a stratum with < 4 scored projects: descriptive) |
| **A5** | median abs. relative error of the anchored estimate over each series' predicted runs | ≤ 15 % for each series |
| **F1** | false flags: runs with `psm_estimate_qc` = qc_failure (shipped table) whose `psm_estimate_unflagged` is within ×/÷ 2 of observed, over every run of S1–S3, SE and S5 | ≤ 5 %, Wilson upper bound ≤ 12 % |
| **F2** | S5 runs with `psm_estimate_qc` = qc_failure | ≤ 1 of 12 |
| **N1** | identified share of MS2 with < 15 peaks (census `n_peaks`), all runs pooled | ≤ 0.5 % |

Descriptive (decide nothing): the shipped table's unanchored errors and ρ (v1 endpoints P1–P2c per stratum); Spearman
ρ of the anchored rate within and across projects; flag sensitivity (runs the anchored estimate overestimates ≥ 4×,
and whether they were flagged); anchoring with 1 and 2 of the 3 anchors (all subsets); a scale-only anchor; residual
by model / serial / project; the predicted-vs-observed figure (shipped vs anchored, flagged runs marked).

## 6. Decision rule

- **C1 holds** if A1, A2, A3 and A5 pass. Then the documentation may say: "anchored on 3 searched runs of the same
  lab and instrument, the estimate was within 25 % (median) on held-out projects", and `psm_anchor.py`'s factor 2.8 is
  the tested one. A4 says per class whether the anchored use is described as tested for it. The shipped table's
  `validated` stays 0 (its unanchored level is not what was tested).
- **C2 holds** if F1 and F2 pass; the tag-yield flag may then be described as tested against false flags.
- **C3 holds** if N1 passes.
- Whatever the outcome: defaults unchanged; no mzQC term (never MS:1003251); `-qc_psm_estimate` stays v1 unless the
  owner decides otherwise; no value is refitted on these data.

## 7. Conduct

Node scratch only (Ceph `/ceph/ibmi/abi` is full); nodes claimed with the lease tool; jobs niced; nothing deleted
(superseded files → `.to-delete-2026-12-16-*`). The study tree on scratch: `/scratch/kohlbach/psmv2-study/`. Every
deviation is listed in the result with its reason; failures are reported as they happen, and the run continues where
the rules allow.
