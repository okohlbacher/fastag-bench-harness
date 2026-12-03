# RESULT-psm-v2: held-out test of FASTag's PSM estimate v2

**Verdict:**
- **C1, anchored estimate: does not hold.** A1–A3 and A4 (S1) pass; A5 fails narrowly on the only series, 0.155
  against ≤ 0.15.
- **C2, QC flag: holds.**
- **C3, near-empty premise: holds.**
- No defaults change, no mzQC term, and the shipped table stays `validated` 0 (§6).

Run and scored on 2026-12-02/03 under `PREREG-psm-v2.md` (owner-approved 2026-12-02).

## Commits (branch `prereg/psm-v2`, okohlbacher/fastag-bench-harness)

| Gate | Commit | What |
|---|---|---|
| G1 freeze | **53d4ecd57a2103ec0012665124ec751727ea188b** | protocol (FASTag b710427c filled in), run lists, scorer (selftest PASS, max \|diff\| 4.8e-05), runner, `G1-freeze-notes.md` |
| G2 | b193262 | frozen binary installed, identity gate 10/10 byte-identical vs main ddfd4b0c |
| G3 truth | 577bb6f | `g3/truth-psmv2.tsv` sha256 03af3dde…7718, before any FASTag run of this study |
| G4 anchors | 6193fde | 10 anchor tables + sha256 (`g4/SHA256SUMS-anchors`), before any FASTag run on a predicted run |
| G5 | the commit adding this file | `g5/score/` (endpoints, per run, descriptive, figure), post-hoc supplement |

## Software and data

**Software**
- FASTag b710427c66f35cac72113e1d1a348ec9db5922cf: CI run 46918808734, artifact `FASTag-linux-x64-portable`, sha256
  1a3356cd…30bf. It reports itself as FASTag 1.17.0.
- Shipped table `psmv2-dev-20261202-r3` (sha256 4d2d1b45…edf3).
- `tools/psm_anchor.py` of b710427c, run with its defaults.
- Sage 0.14.7 with v1's configs, one search per run, 1 % PSM FDR.

**Data**
- 123 runs from 21 projects, all public PRIDE data, all downloaded (no Tier B left after the exclusions), PRIDE
  SHA-1 checked.

| Set | Projects (runs) | Scored for A (anchored) | Notes |
|---|---|---|---|
| S1 Orbitrap HCD | 6 (36) | 6 projects, 18 predicted runs | 4 of 6 original picks replaced by reserves (DIA, ion-trap MS2) |
| S2 ion trap | 4 (24) | 3 projects, 9 predicted runs | reserves exhausted (most "LTQ Orbitrap" projects acquire MS2 in the Orbitrap); PXD069669 (faecal samples) 0 identified, so psm_anchor.py refused it |
| S3 timsTOF | 6 (36) | none | the frozen binary gives no estimate on Bruker `.d` (finding below) |
| SE series | 1 (15) | 12 predicted runs | PXD014124, the only series that qualified |
| S5 short gradients | 4 (12) | no anchors by design | PXD022477 (2-DE spots) has 0–165 identified |

## Endpoints (frozen scorer `score_psmv2.py`; cluster bootstrap by project, 2,000 resamples, seed 20261215; Wilson 95 %)

| Endpoint | Scope | Value [95 %] | Runs (projects) | Pass rule | Verdict |
|---|---|---|---|---|---|
| **A1** median abs. rel. error, anchored | S1–S3 pooled (S1+S2) | **6.2 %** [2.8, 17.3] | 27 (9) | ≤ 25 % | **PASS** |
| **A2** bias | same | **+3.7 %** [−4.8, +14.3] | 27 (9) | within ±15 % | **PASS** |
| **A3** coverage of ×/÷ 2.8 | same | **27/27 = 1.00** (Wilson 0.875–1.00) | 27 (9) | ≥ 0.80, Wilson contains 0.90 | **PASS** |
| **A4** per set | S1 | 4.5 % [2.0, 10.2] | 18 (6) | ≤ 35 % | **PASS** |
| | S2 | 17.3 % [5.1, 23.6] | 9 (3) | ≤ 35 % | descriptive (< 4 scored projects) |
| | S3 | not estimable | 0 | – | no estimate (finding) |
| **A5** series | PXD014124 | **15.5 %** | 12 (1) | ≤ 15 % | **FAIL** |
| **F1** false flags | S1–S3, SE, S5 | **0/123** (Wilson upper 0.030) | 123 (21) | ≤ 5 %, upper ≤ 12 % | **PASS** |
| **F2** S5 flagged | S5 | **0 of 12** | 12 (4) | ≤ 1 | **PASS** |
| **N1** identified share of near-empty MS2 | all runs | **0 of 136,707** (Wilson upper 2.8e-05) | 123 (21) | ≤ 0.5 % | **PASS** |

**Decisions (§6)**
- **C1 does not hold.** A1, A2 and A3 pass, but A5 fails. So the documentation may not use the sentence
  "anchored on 3 searched runs … within 25 % (median) on held-out projects" as a tested claim.
- A4 passes for FTMS (S1), so on its own it would describe anchored Orbitrap HCD use as tested. That description
  rests on C1, which fails, so the anchored estimate is not described as tested for any class. The S1 figures can
  be quoted as held-out numbers.
- S2 is descriptive; S3 is not estimable.
- **C2 holds.** The tag-yield flag may be described as tested against false flags: 0 of 123 runs, 0 of 12
  short-gradient runs.
- **C3 holds.** No MS2 with fewer than 15 peaks was identified.

## Why C1 failed (A5)

- The series' anchors are the first 3 runs by name, all on the µPAC column (1 h gradient, 15k resolution).
- Half of the 12 predicted runs were acquired on a PepMap column.
  - The 5 µPAC predicted runs are within 1–5 %.
  - The PepMap runs are overestimated by 26–89 % (`g5/score/supplement-posthoc.tsv`, SE_run rows).
- Anchoring transfers within one LC setup, not across a column change. The series was a method comparison, not a
  longitudinal QC series (G1 notes); it was the only SE candidate left after the exclusions.
- The miss is 0.5 points on one series, and A5 had no other series to test on.

## Finding: no PSM estimate on Bruker .d input (not a deviation)

- **What:** the frozen binary writes `psm_estimate_class n/a` for every timsTOF run, with "No PSM estimate: the MS2
  analyser class is not known".
- **Cause:** RunQC `psmClass()` returns `unknown_analyser` before it checks the timsTOF flag. The Bruker reader
  records no MS2 analyser. The same code path is in v1 and in 1.18.0.
- **Effect on the study:** the 6 S3 projects have neither a shipped nor an anchored estimate, so they count for C2
  and C3 only. Their QC check reads n/a, which is never a flag; see the F1 note below. S3 A4 is not estimable.
- **Fix:** in a separate PR (#221, draft). The study stays on b710427c.
- **Post hoc, for a later rerun with a fixed binary; decides nothing; not FASTag output** (computed from the
  census bins with the frozen formulas, `supplement-posthoc.tsv`):
  - The shipped timsTOF rates give 18.8 % median error (bias −4.3 %) over 24 S3 runs with ≥ 100 identified MS2
    (4 projects).
  - A 3-anchor refit by psm_anchor.py's rule gives 4.7 % (bias 0.0 %, 12/12 within ×/÷ 2.8) on 12 predicted runs.
  - PXD064272 and PXD063231 have 0 identified in every run (tag yields 0.20–0.38 and 0.15–0.17).
  - Per-run truth, MS2, near-empty MS2 and tag yield are in the S3_run rows.

## F1 restricted to runs with a QC value (note)

- The frozen F1 denominator counts every run, including the 36 S3 runs whose QC check is n/a and can never flag.
- Over the 87 runs that have a shipped QC value (S1, S2, SE, S5), F1 is **0/87**, Wilson upper 0.042. It still
  passes.
- Both flagged runs (`low_tag_yield`) are PXD069669 runs with 0 identified MS2, so they are true flags. Its other 4
  runs, also with 0 identified, were not flagged.

## Descriptive (decides nothing)

- **Shipped table, unanchored** (v1 endpoints; every run of a set):
  - Errors are much smaller than in v1, whose held-out test gave 82 / 41 / 100 % median error for S1 / S2 / S3. The
    level still varies by lab: per-project η² 0.81.

  | Set | Runs ≥ 100 id | Median abs. error | Bias | ρ (rate) | 95 % limits of est/obs |
  |---|---|---|---|---|---|
  | S1 | 36 | 17.0 % | −5.4 % | 0.50 | ×0.54–×1.65 |
  | S2 | 18 | 33.7 % | +12.0 % | 0.94 | ×0.30–×4.20 |
  | S1+S2 pooled | 54 | 25.4 % | +0.1 % | 0.73 | ×0.41–×2.43 |
  | SE | 15 | 33.9 % | −37.8 % | 0.66 | ×0.45–×0.86 |
  | S5 | 10 | 33.7 % | −25.1 % | 0.63 | ×0.37–×1.50 |

- **Anchored, rank correlation of the rate across projects:** ρ 0.95 (S1 0.90, S2 0.98, SE 0.87). Within a
  project, 3 predicted runs cannot rank (ρ −0.5 to 1).
- **Flag sensitivity:**
  - No predicted run was overestimated 4-fold or more by the anchored estimate.
  - 10 runs were overestimated 4-fold or more by the shipped table, or had obs = 0: PXD069669 ×6 (0 identified;
    2 flagged), PXD070154 ×2 (S2, ~1,900 identified vs ~7,800 estimated; not flagged) and PXD022477 ×2 (0
    identified; not flagged).
- **Anchoring with fewer anchors** (all subsets; median error refit / scale-only):
  - S1: 1, 2, 3 anchors 4.5 / 4.0 / 4.5 % (scale-only 4.7 / 4.3 / 4.7 %).
  - S2: 8.2 / 15.5 / 17.3 % (scale-only 7.2 / 15.7 / 16.8 %).
  - SE: 15.5 % with any number of anchors (scale-only 38.7 %).
  - A single typical anchor run already gives most of the gain.
- **FASTag's anchored numbers** equal the recomputation from the census bins exactly (39 runs, max rel. diff 0).
- **Residual log2(est/obs), one-way η² by group:**
  - Anchored: model 0.38 (6 models), serial 0.40, project 0.40.
  - Shipped: model 0.28, serial 0.81, project 0.81.
  - Anchoring removes most of the per-lab offset.
- **Figure** `g5/score/pred_vs_obs.png/.pdf`: (A) shipped table on all runs, (B) anchored estimate on predicted runs,
  identity line and ×/÷ 2.8. Flagged runs are marked in red, but the only two flagged runs (PXD069669) have 0
  identified and cannot be drawn on log axes; they are listed above.

## Deviations (each recorded when it happened)

- **G3-D0** (2026-12-02 ~17:10): G3 downloads started while the G2 artifact was being fetched. No FASTag run touched
  study data before G2 passed.
- **G3-D1** (2026-12-02 20:40): runner fix made after the freeze and before any PXD063434 spectrum was searched.
  - Its Bruker zips also hold a `__MACOSX/` resource-fork copy of the `.d`, and `run_psmv2.py` refused two `.d`
    folders. All 6 runs would have been "unreadable" and the project replaced.
  - The runner now ignores `__MACOSX/`. Sage and FASTag read the same staged `.d`, and the copy is never an input.
- **G3-D2** (2026-12-03 00:50): batched header pre-screen.
  - The remaining eligible runs of the 6 projects still in play (226 runs) were fetched and header-checked in one
    batch, header only (`g3b.sh`, `sync_prescreen.py`, `untried.py`).
  - The frozen planner then took the next passing run in name order: same rule and order as round by round
    (v1 G4-D2).
  - Reason: projects whose runs fail one after another (DIA, other analyser) were replaced 6 runs per 1–2 h round,
    and PXD078430 has 130 eligible runs.
- **G5-D1** (2026-12-03 ~06:25): runner bug; the score ran twice.
  - The first G5 run did not run the anchored FASTag step: `run_psmv2.py` overwrote the `--tables` path with an
    empty map before reading it.
  - Its score therefore had no anchored number: A1–A5 n/a, while F1, F2 and N1 were as above. It is kept as
    `g5/score-run1-no-anchored/`.
  - The runner was fixed, the anchored step run, and `collect` + `score` run once more on the complete input.
  - The A endpoints were scored once, by this second run. The first run showed no anchored value.
- **Post-hoc supplement** (`g5/supp_psmv2.py`, written after scoring; decides nothing): F1 restricted to runs with a
  QC value, S3 descriptive values, anchor subsets by set, SE per run.

**Other notes, not deviations**
- **Protocol rules applied as frozen:**
  - S2 ended with 4 of 6 projects (reserves exhausted).
  - Projects whose runs all have 0 identified (PXD069669, PXD064272, PXD063231) were kept as scored; the v1 search
    check was examined and the truth kept. Error endpoints need ≥ 100 identified, and psm_anchor.py refuses anchors
    with none.
  - PXD058898 (S5): its `.rar` archives use a method the installed 7z cannot unpack, so it was replaced by the
    frozen rule.
- **Gateway outage:** the CS ssh gateways were down 2026-12-02 ~17:45–~20:30 from the laptop; the job on data ran
  on.
- **Cosmetic:** the scorer's `verdict.txt` lists the S5 projects among "refused" projects. They have no anchors by
  design, which has no effect on any endpoint.

## Open items

- Merge the timsTOF class fix (#221), then rerun S3 with the fixed binary: a new held-out test, since the frozen run
  is not changed.
- A5 was tested on one method-comparison series with no reserve. A longitudinal QC series (one LC setup) would test
  the within-lab claim directly.
- Scratch on data: `/scratch/kohlbach/psmv2-study/` (~760 GB: downloads 484 GB, work 275 GB, runs 1.3 GB). Nothing was deleted. Moving it
  to `.to-delete-2026-12-16-*` is left to the owner.
