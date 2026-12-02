# RESULT-qc-validation: held-out test of FASTag's run-level QC estimates — **FAIL** (no mzQC export of estimated identified MS2; no claim that tag yield tracks the ID rate)

Run and scored once on 2026-12-02 under `PREREG-qc-validation.md`, in this order:
- G1 freeze, branch `prereg/qc-validation` of okohlbacher/fastag-bench-harness: 0d33cad3.
- Amendment 1: 3bd0879f. Amendment 2: 52522fab. Both were made before any test data.
- G3 calibration freeze: 00c7eeaf.
- G4 truth commit: a280c427, made before any FASTag run on test or series data.
- G5 scoring: the commit that adds this file.

Software:
- FASTag v1.16.10 (release asset, sha256 ab2ac13e…d4a8).
- Sage 0.14.7 at 1 % PSM FDR, one search per run.
- Frozen scorer `qcval/score_qcval.py` (selftest PASS).

Outputs:
- `qcval/g5/` in the harness branch: `per_run.tsv`, `endpoints.tsv`, `verdict.txt`, `residual_by_instrument.tsv`, `pred_vs_obs.png/.pdf`.
- A local copy in `output/mzqc/qc-validation/g5/`.

## Verdict (frozen rules with Amendments 1 and 2)

| Decision | Rule | Outcome |
|---|---|---|
| Tag yield linked to identification | pooled ρ ≥ 0.55 with bootstrap lower bound ≥ 0.35, no conclusive stratum below 0.20 | **FAIL**: pooled ρ 0.505 (95 % 0.084–0.795) |
| Estimated identified MS2, FTMS (S1) | pooled P1 + stratum ρ ≥ 0.20 + P2a–c, P3, P4 | **FAIL** (pooled P1, P2a, P2b, P2c) |
| Estimated identified MS2, ITMS (S2) | same | **FAIL** (pooled P1, P2a, P2b, P2c) |
| Estimated identified MS2, timsTOF (S3) | same | **FAIL** (pooled P1, P2a, P2b, P2c) |
| Estimated identified MS2, Astral (S4) | same | **INCONCLUSIVE**: no calibration, 6 runs from 2 PXDs (owner, 2026-12-02) |

Consequences, as fixed in §6:
- Tag yield stays in the TSV as an ID-free count. It carries no claim about identifications, and no mzQC term request may say it tracks the ID rate.
- "Estimated identified MS2" is exported for no class. It stays a TSV column marked "not validated", or is dropped; that choice is the owner's.
- No defaults change.

## Endpoints (two-bin estimator; cluster bootstrap by PXD, 2,000 resamples)

| Scope | Runs (PXDs) | P1 ρ [95 %] | P2a median abs. error | P2b bias | P2c 95 % limits | P3 coverage [Wilson] | P4 vs baseline |
|---|---|---|---|---|---|---|---|
| S1 FTMS | 16 (10) | 0.865 [0.660, 0.957] | 0.82 (≤ 0.25: n) | +149 % (n) | ×0.27–×23.1 (n) | 0.81 [0.57, 0.93] (y) | −62 points (y) |
| S2 ITMS | 15 (8) | 0.825 [0.382, 0.964] | 0.41 (n) | +40 % (n) | ×0.21–×9.4 (n) | 0.93 [0.69, 0.99] (y) | −0.0 points (y) |
| S3 timsTOF | 16 (6) | 0.203 [−0.686, 0.817] | 1.00 (n) | +162 % (n) | ×0.26–×26.1 (n) | 0.81 [0.57, 0.93] (y) | −0.1 points (y) |
| Pooled | 47 (24) | **0.505 [0.084, 0.795]** | 0.67 (≤ 0.20: n) | +113 % (n) | ×0.24–×18.9 (n) | 0.85 [0.72, 0.92] (y) | −38 points (y) |

- Per-stratum ρ is descriptive (Amendment 1). All conclusive strata are above the 0.20 floor (S3: 0.203).
- The stated 90 % intervals pass only because they are very wide (×/÷ 7.4–8.2, frozen at G3).
- Comparator, summed probabilities (boosted, frozen G3 models):
  - S1: ρ 0.84, bias +43 %.
  - S2: ρ 0.59, bias +17 %.
  - S3: ρ 0.10, bias +142 %.
  - Pooled: ρ 0.48, bias +61 %, median error 0.57.
  - Same picture as the two-bin estimator: good ranking on Orbitrap, none on timsTOF, and level errors far beyond the bars everywhere.
- Baseline (MS2 count × P(id)): its ID-rate ranking is undefined, because its rate is constant within a class. Pooled count error is 1.06.

## Figure

`qc-validation/g5/score/pred_vs_obs.png`:
- Predicted against observed identified MS2 per test run, log–log, with the identity line.
- Colour marks the stratum, shape marks the PXD.
- Left panel: two-bin estimator. Right panel: summed probabilities.
- Most points lie above the identity line: both estimators overpredict, most strongly for low-identification runs and for timsTOF.

## Descriptive (decides nothing)

- **Ranking within a class is real; the level does not transfer.**
  - Raw tag yield against observed ID rate: ρ 0.624 pooled without calibration, higher than the calibrated pooled two-bin ρ (0.505). The per-class rates misalign the classes.
  - S1 ρ 0.86 and S2 ρ 0.83 match or beat the development figures (0.62–0.66).
  - timsTOF does not rank (0.20; leave-one-PXD-out −0.23 to 0.70).
- **Leave-one-PXD-out, pooled two-bin ρ:** 0.44–0.61. S1 0.84–0.91, S2 0.70–0.93.
- **Within PXDs with 3 runs:** ρ ranges from −1 to 1. Three runs cannot rank.
- **Counts:**

  | Stratum | ρ, predicted vs observed count | ρ, MS2 count vs observed count |
  |---|---|---|
  | S1 | 0.84 | 0.79 |
  | S2 | 0.83 | 0.64 |
  | S3 | 0.43 | 0.44 |

- **Series** (within-series ρ of tag yield vs ID rate, descriptive under Amendment 2):
  - PXD011069 (RawTools, 20 runs): ρ **0.946**.
  - PXD001006 (CompRef, near-training, 20 runs): ρ **0.899**.
  - Both have fewer than 5 runs below 0.7 × the series median (4 and 2), so no detection AUC is computed.
- **Astral (S4), 6 runs from 2 PXDs, no calibration:**
  - Tag yield vs ID rate ρ 0.886.
  - The two PXDs differ in tag yield (0.35–0.39 vs 0.64–0.68) far more than in ID rate (0.28–0.32).
- **Residual log2(predicted/observed) by instrument** (one-way η², descriptive; serial number and PXD are largely the same grouping here):

  | Stratum | Model | Serial | PXD |
  |---|---|---|---|
  | S1 | 0.52 (7 models) | 0.66 (9 serials) | 0.77 (10 PXDs) |
  | S2 | 0.61 (4) | 0.72 (8) | 0.72 (8) |
  | S3 | 0.84 (4) | 0.98 (6) | 0.98 (6) |

  The level error is a per-project offset. A calibration per instrument or serial could absorb some of it, but cannot transfer to an unseen instrument (§5.3).
- **By tier, pooled two-bin ρ:** Tier A 0.54 (33 runs), Tier B 0.40 (13 runs).
- **Odd run:** PXD000136 EUJU595 (LTQ FT, 766 MS2) has 0 identified MS2. It is kept as scored.

## Why it failed

- **Level:** the two-bin rates are fitted on Pandey, CPTAC and two timsTOF projects. On new projects they overpredict by 40–160 %, with project-specific offsets.
  - G3 already showed this: interval-set log offsets ran from −2.44 to +0.56.
  - Database, sample type and instrument settings move P(id | tagged) far more than tag yield can absorb.
- **Ranking:** good on Orbitrap and ion trap (ρ 0.83–0.86). Absent on timsTOF.
- **Pooling:** the class rates misalign the classes, so the pooled ρ falls below the 0.55 bar.

## Deviations (all recorded in the preregistration with the owner's knowledge)

- **G2:** one empty Pandey run replaced by its reserve. Identity gate: v1.16.10 tags more ion-trap MS2 than the 1.16.4 development build (CPTAC tag yield 0.40 → 0.57; 1.16.6 set `-gaps_da` off for ITMS). Orbitrap 20/20 identical.
- **G3-D1 to D9:**
  - D1: narrow-window DIA added to the header check.
  - D2: 7z unpacking.
  - D3: PXD-wide replacement reading (owner-accepted).
  - D4: Ceph quota. Downloads and conversions moved to scratch; 319 mirror conversions moved and removed through `pxd delete --derived-only` (owner-approved).
  - D5: extended reserve list from the frozen script.
  - D6: PXD077382 dropped (single-neuron, owner-confirmed).
  - D7: timsTOF spectrum keys.
  - D8: boosted sum as `sum_p`.
  - D9: identity gate (as under G2).
  - Astral had no calibration: all seven frozen candidates were DIA or Orbitrap.
- **G4-D1 to D6:**
  - D1: Ceph full, so all G4/G5 work ran on node scratch.
  - D2: reserves fetched in pairs and used in frozen order (PXD080257 searched, not used).
  - D3: FASTA for PXD084037 built on scratch.
  - D4: flat Bruker archives rewrapped.
  - D5: S4 role "descriptive".
  - D6: observed = committed Sage count.
- **Replacements:** 27 test runs failed the header check (analyser or DIA) and 3 were unreadable. Every replacement followed the frozen order (`qcval/g3/g3-replacements.tsv`, `qcval/g4/g4-replacements.tsv`).

## Housekeeping

- Scratch on data still holds the run data:
  - `/scratch/kohlbach/qcval*`: downloads, moved mzML and work directories, several hundred GB.
  - `/scratch/kohlbach/qcval-work`.
- Nothing was deleted except the 319 owner-approved, verified-moved mirror conversions.
- Moving the scratch folders to `.to-delete-2026-12-15-*` is left to the owner's OK.
