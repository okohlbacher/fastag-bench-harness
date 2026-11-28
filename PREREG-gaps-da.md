# PREREG-gaps-da: held-out test of `-gaps_da off` (no gaps for MS2 tagged at a Da tolerance)

**FROZEN 2026-11-28 13:21 UTC, before any FASTag run of either arm on the tested held-out runs (sets H and L).** Development used only the 18 development
patients of PXD001945 (benchmark `gapsda-dev`, results `results/gapsda-dev/gapsda-spock-ef3906b79cb1`); the
held-out runs below have not been tagged by any gaps-da build. Nothing below changes after the freeze; any later
change is a listed deviation in the result.

## 0. Freeze record

| Item | Frozen value |
|---|---|
| Source | `feat/gaps-da` **88433a73a3e9ff54c026cb86a1896b35db159f7f** (on top of PR #154, the output-identical scoring speedups) |
| Binary | CI run 46147862556, artifact `FASTag-linux-x64-portable`: tarball sha256 **0e8c723216bd1069272cd593c07d335376cbf0bc66b353779d3d64c6ada069eb**, `FASTag/FASTag.bin` sha256 **cf811d22cd860d6e66adb93d5f802c743ee62d9e3de7f336ed14f89aac5194aa**; installed read-only as `/ceph/ibmi/abi/oliver/fastag-bench/fastag/gapsda-88433a73/` (`VERSION.txt`) |
| Harness | `okohlbacher/fastag-bench-harness` commit of this file; evaluator `evaluators/gaps_da.py` sha256 1a4c8403d4b5a606caac7e4ee00c5d120a3ae8022f5aeef56916e8774ee667e4, `tools/gaps_da_stats.py` sha256 0f9a311418898280f36dfed3fee9c3fd0a814c74df046170aa4e3f83574c56cc, `tools/gaps_da_lowres.py` sha256 95e6b2d6d8ac4b5d04d2cd4f9d95899597ce4a98347945627135154f93542c04, `evaluators/gaps_da_guard.py` sha256 a748c559e0369a48b17daf57c4becf26a06a6a246226cce4afe5491ba44e6bc4 |
| Split | `tools/gaps_da_split.py`: `benchmarks/inputs/gapsda-cptac-heldout.tsv` sha256 0d638eb32ecf0bc3ffb8a93a68e4b537abb04a93d6e3be77bedc174d297a4c4c (72 patients, 1,125 runs), `gapsda-cptac-split.tsv` sha256 4c643302339b33d6e33e36a080df17cd0021019b0cb31d40122a9d3c88ae644c; **tested list** `gapsda-cptac-heldout-frozen.tsv` sha256 b5f2d7f5063559c75d8dbfec69f7d99919b823eef0e4a08e07222ee9167a7363 (69 patients, 1,080 runs; exclusion below) |

Exclusion before the freeze: three held-out patients had runs measured with gaps off or with the gap strategies
before this freeze, CPU only, no tag-quality comparison against the PSMs: TCGA-AA-3525 (FR03 was the local
step-0 timing and identity file, a spock smoke run printed CPU and tag counts for the default, `-gap_masses_da 1`
and `-gaps 0`, and the evaluator smoke test scored the default arm alone), TCGA-AG-3593 and TCGA-AA-3848 (the
profiling agent's `-gaps 0` ablation, quoted in the task). All 45 of their runs are left out of H.

## 1. What is tested

At ion-trap fragment tolerances (0.5 Da) almost every peak pair 114-372 Da apart becomes a gap edge, and each
gapped path is spelled up to eight times; the spellings dominate CPU. Development (300 runs) compared seven
Da-only strategies against the step-0 build (smaller spelling budgets 4 and 2 nearest-first, gap edges only where
the window holds 1 or 2 distinct pair masses, gap windows of 0.5 and 0.25 x the tolerance, gaps off). Gaps off
halved CPU (ratio 0.52) and raised top-1/5/25 agreement (+0.0008, +0.0017, +0.0034) at an AUC change of -0.0008;
at the baseline's tagged count P(identified) was unchanged (0.58303 vs 0.58301). It is the one strategy tested:

- **Candidate:** `-gaps_da off`: MS2 tagged at a Da fragment tolerance are tagged without gap edges; MS2 at a ppm
  tolerance keep `-gaps`. The complement-window probe keeps its gaps, so the run's window does not change.
- **Baseline:** the same binary with its defaults (`-gaps_da on`, the 1.16.4 tagging).

Question: on held-out ion-trap runs, does `-gaps_da off` keep tag quality (agreement with database-search PSMs,
ranking of identified spectra) while cutting CPU by at least 35 %, and is it inert at ppm?

## 2. Commands

Both arms: `FASTag -in <run> -out tags.tsv -qc_out qc.tsv -census -threads 8 -no_progress` (+ `-gaps_da off`
for the candidate); every other option at the frozen build's defaults (`-tolerance_by_analyzer on`, ion trap
0.5 Da). Post steps as `tagyield-census-cptac`: the 25 best rows per spectrum (`tags.top.tsv.gz`), census gzipped.

## 3. Held-out sets

- **H (primary): PXD001945, 69 of the 72 held-out patients, 1,080 RAW runs** (all ITMS CID MS2), harness benchmark
  `gapsda-heldout` (arms `base`, `gapsoff`, interleaved per run), backend `gapsda-spock` (spock, 20 workers x 8
  threads; both arms on the same node in the same window). Truth: D. Tabb's MSFragger 4.4.1 PSMs, identified =
  top hit a target at per-RAW target-decoy q <= 0.01 (`tabb-pepxml/<run>.psms.tsv.gz`).
- **L (second ion-trap set): the 35 ITMS runs of the lowres-benchmark held-out** (PREREG-lowres-defaults,
  `/scratch/kohlbach/lowres-def/heldout/runs_heldout.tsv` on ibminode05: PXD000865 sub-projects 0247 (25) and 0689
  (1), PXD060978 (3), PXD067416 (3), PXD077995 (3); 5 projects). Truth: the Sage 0.14.7 searches of that held-out,
  identified = rank 1, target, spectrum_q <= 0.01. Run with `tools/gaps_da_lowres.py run` on ibminode05, one
  FASTag process at a time, base then candidate per arm.
- **G (guards, ppm and mixed):** (G1) 30 PXD000561 (Pandey, Orbitrap HCD, 20 ppm) runs,
  `benchmarks/inputs/gapsda-pandey-guard.tsv` (sha256 5b607a08e09952a240f6be962c002270b48efd5a25a13788ab01e7d264f97ed7:
  every 74th of the 2,205 name-sorted RAWs of `tagyield-pandey-all.tsv`), benchmark `gapsda-pandey-guard`;
  (G2) the 10 FTMS guard runs of the lowres held-out (PXD000865); (G3) the 16 mixed ITMS/FTMS runs (PXD000865
  1834, iTRAQ4), FTMS spectra only.

## 4. Metrics (evaluator `gaps_da`, pooled over spectra; paired bootstrap over patients (H) or projects (L), 2,000 resamples, seed 20261128)

- `top1`, `top5`: share of identified spectra with a PSM-peptide match (either direction, I = L) among the 1 / 5
  best rows (rows of any E-value); `top25` reported.
- `p_id_matched` (**primary P(id|tagged)**, the owner's decision of 2026-11-28): P(identified) among the k MS2
  spectra with the best (lowest) best-tag E, k = the baseline arm's number of spectra with best E <= 0.01, from
  the pooled score histograms (0.01 bins in -log10 E, pro rata within the bin at k); `tools/gaps_da_stats.py`.
- `auc_e`: AUC of -log10(best E) for identified vs not, all census MS2 spectra, untagged lowest.
- `cpu_ratio`: summed FASTag user + sys CPU of the candidate over the baseline, the runs both have.
- Secondary, **not gating**: `p_id_tagged` and `yield_id` at the fixed cut E <= 0.01 (expected: P(id|tagged)
  lower, yield higher, because fewer spellings shrink the E-value's candidate count, so more spectra pass), top25,
  chance rates, CPU per run.

## 5. Pass criteria

PASS requires every one of:

| | Set | Criterion |
|---|---|---|
| C1 | H | top1(cand) - top1(base) >= -0.002 |
| C2 | H | top5(cand) - top5(base) >= 0 |
| C3 | H | p_id_matched(cand) - p_id_matched(base) >= -0.002 |
| C4 | H | auc_e(cand) - auc_e(base) >= -0.003 |
| C5 | H | cpu_ratio <= 0.65 (CPU per file at least 35 % lower) |
| L1 | L | top1 delta >= -0.01 and top5 delta >= -0.005 |
| L2 | L | p_id_matched delta >= -0.01 and auc_e delta >= -0.01 |
| L3 | L | cpu_ratio <= 0.65 |
| G1-G3 | G | candidate = baseline byte for byte: `tags.tsv`, census, QC for every G1 and G2 run; every tag row of the FTMS spectra of the G3 runs |

The deltas are the pooled point estimates; the bootstrap intervals are reported. A run that fails in either arm
is re-run once; a run that fails twice is excluded from both arms and listed (more than 1 % of H excluded = FAIL).
No change to software, sets, metrics or criteria after the freeze. FAIL is reported as FAIL, and then
`-gaps_da` stays opt-in (default `on`). On PASS the PR switches the default to `off` and documents the E-scale
change at a Da tolerance (more ion-trap spectra pass E <= 0.01, at a lower identified share).
