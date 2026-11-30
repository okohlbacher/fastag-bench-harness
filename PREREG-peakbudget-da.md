# PREREG-peakbudget-da: held-out test of 9 peaks per window for MS2 tagged at a Da tolerance, on top of `-gaps_da off`

**FROZEN 2026-11-30 02:02 UTC, before any FASTag run of the candidate arm on the tested held-out runs (sets H and L).**
Owner's approval to run it: 2026-11-30 (task to the agent). Precondition met: PREREG-gaps-da passed (2026-11-28),
and `-gaps_da off` is the default since FASTag 1.16.6. Development used only the 18 development patients of PXD001945
(benchmark `peakbudget-dev`, results `results/peakbudget-dev/peakbudget-spock-4c032ae96048`, report
`output/perf-exp/PEAKBUDGET-dev.md`). No peak-budget arm (`-max_peaks` or `-peaks_per_window` other than the defaults,
or `-peaks_per_window_da`) has been run on a held-out patient or on set L. The held-out runs have been tagged with the
baseline settings (`-gaps_da off`, 10 peaks per window) by the gaps-da test and by the 1.16.6 CPTAC re-run; those
results are not reused. Nothing below changes after the freeze; any later change is a listed deviation in the result.

This file is the draft `output/perf-exp/PREREG-peakbudget-da-DRAFT.md` (2026-11-28), finalised. The arms, sets, metrics
and criteria P1-P5, L1, L2 and G1-G3 are unchanged. The development data show no flaw in them. Three points of the
draft are settled here, before any held-out run:
- **P6 is not evaluated.** The draft made P6 conditional on re-running the 1.16.x defaults (`-gaps_da on`) on H in the
  same window. That arm is not run: the baseline of this test is the current default, and the comparison with 1.16.5
  is PREREG-gaps-da's. P6 is reported as "not run" and does not gate.
- **Option and scope:** a Da-only `-peaks_per_window_da` (FASTag PR #179). The general per-analyser peak budget of
  the draft's open points is not built.
- **Dev baseline:** the development deltas were against `-gaps 0`. `-gaps_da off` differs from it only in that the
  complement-window probe keeps its gaps. The probe also ignores `-peaks_per_window_da`, so the development candidate
  (`-gaps 0 -peaks_per_window 9`; every CPTAC MS2 is ITMS) equals the candidate here up to that window.

## 0. Freeze record

| Item | Frozen value |
|---|---|
| Source | FASTag `feat/ppw-da` (PR #179, `-peaks_per_window_da <n>`, default -1 = `-peaks_per_window`, on origin/main 8f7cbfc7 = v1.16.6) **5a088db5e0ce5ea6f384d8b671968748ba7a63c3** |
| Binary | CI run 46337178424, artifact `FASTag-linux-x64-portable`: tarball sha256 **f65ebe8d51f6a26ae32eea6d2326998a1e4f962facf9fce9599c8a36757e2c35**, `FASTag/FASTag.bin` sha256 **10c5c39b5aba6d927cbd47d0c04a6de7a96f9753b134ebc4421f509a991afe87**; installed read-only as `/ceph/ibmi/abi/oliver/fastag-bench/fastag/peakbudget-5a088db5/` (`VERSION.txt`) |
| Harness | `okohlbacher/fastag-bench-harness`, the commit of this file (branch `prereg/peakbudget-da`); benchmarks `benchmarks/peakbudget-heldout.yaml`, `benchmarks/peakbudget-pandey-guard.yaml`. Unchanged from PREREG-gaps-da: `evaluators/gaps_da.py` sha256 1a4c8403d4b5a606caac7e4ee00c5d120a3ae8022f5aeef56916e8774ee667e4, `tools/gaps_da_stats.py` 0f9a311418898280f36dfed3fee9c3fd0a814c74df046170aa4e3f83574c56cc, `tools/gaps_da_lowres.py` 95e6b2d6d8ac4b5d04d2cd4f9d95899597ce4a98347945627135154f93542c04, `evaluators/gaps_da_guard.py` a748c559e0369a48b17daf57c4becf26a06a6a246226cce4afe5491ba44e6bc4. Runner: the deployed `/ceph/ibmi/abi/oliver/fastag-bench/code/` (`bench.py` sha256 19bf12cd1afca1ab77eed6c8a0f888a05120a597330493308f2cf707480d7ad3, as of harness f1dc069; post step gzip level 9, the same as for gapsda-heldout and peakbudget-dev) |
| Sets | H: `benchmarks/inputs/gapsda-cptac-heldout-frozen.tsv` sha256 b5f2d7f5063559c75d8dbfec69f7d99919b823eef0e4a08e07222ee9167a7363 (69 patients, 1,080 runs). G1: `benchmarks/inputs/gapsda-pandey-guard.tsv` sha256 5b607a08e09952a240f6be962c002270b48efd5a25a13788ab01e7d264f97ed7 (30 runs). L, G2, G3: `/scratch/kohlbach/lowres-def/heldout/runs_heldout.tsv` on ibminode05, sha256 7ff2e3f049f382def50f8a8e109bc995fab0303c7f1bc5f2e6805d3791dde81d (35 ITMS runs, 10 FTMS guard runs, 16 mixed runs) |

Implementation check before the freeze (PR #179): at its default `-peaks_per_window_da` gives output byte-identical
to origin/main 8f7cbfc7. That is 122 SAME and 4 ADDED interface comparisons in `baseline_identity_test`, and 192 SAME in
`score_identity_test`'s cases. A value acts on Da spectra only. Under `-tolerance_by_analyzer`, ppm MS2, the FTMS
spectra of a mixed run and the measured complement window stay as they are (`ppw_da_cli_test`,
`tolerance_by_analyzer_cli_test`). `-max_peaks` stays at 400.

## 1. What is tested

Development (300 runs; Δ vs `-gaps 0`). 9 instead of 10 peaks per 100 Da window at Da cut CPU to 0.922 of gaps-off,
for top-1 -0.0017, top-5 -0.0012, AUC of best E -0.0012, matched P(id) -0.0007. Against the 1.16.x defaults the
combination was: CPU 0.487, top-1 -0.0008, top-5 +0.0005, AUC -0.0020, matched P(id) -0.0007. `-max_peaks` 150-200
had no effect; 100, and 8 or fewer peaks per window, cost more. It is the one setting tested:

- **Candidate** (`gapsoff_ppw9`): `-gaps_da off -peaks_per_window_da 9`.
- **Baseline** (`gapsoff`): the same binary with `-gaps_da off`; `-peaks_per_window_da` at its default, which uses
  `-peaks_per_window` 10.

Question: on held-out ion-trap runs, does 9 peaks per window cut CPU per file by at least 5 % at a quality loss
within the margins below, and is it inert at ppm?

## 2. Commands

Both arms: `FASTag -in <run> -out tags.tsv -qc_out qc.tsv -census -threads 8 -no_progress -gaps_da off`, plus
`-peaks_per_window_da 9` for the candidate. Every other option stays at the frozen build's defaults
(`-tolerance_by_analyzer on`, ion trap 0.5 Da). Post steps as in PREREG-gaps-da: the 25 best rows per spectrum
(`tags.top.tsv.gz`) and the census, gzipped. G1 keeps the whole `tags.tsv`, census and census summary, gzipped.

## 3. Held-out sets (as PREREG-gaps-da)

- **H (primary):** PXD001945, 69 held-out patients, 1,080 runs. Benchmark `peakbudget-heldout` (arms `gapsoff`,
  `gapsoff_ppw9`, interleaved per run) on backend `gapsda-spock` (spock, 20 workers × 8 threads). Both arms run on
  that node in the same window. Truth: D. Tabb's MSFragger 4.4.1 PSMs; identified = the top hit is a target at
  per-RAW target-decoy q ≤ 0.01.
- **L:** the 35 ITMS runs of the lowres held-out (PREREG-lowres-defaults; 5 projects; Sage 0.14.7 truth, rank 1,
  target, spectrum_q ≤ 0.01). They are run with `tools/gaps_da_lowres.py run` on ibminode05, one FASTag process at a
  time: all runs of the baseline arm first, then the candidate arm. Output goes to `/scratch/kohlbach/peakbudget-L/`.
- **G (guards):** G1, the 30 Pandey runs (Orbitrap HCD, 20 ppm), benchmark `peakbudget-pandey-guard`, after H. G2,
  the 10 FTMS guard runs of the lowres held-out. G3, the FTMS spectra of its 16 mixed ITMS/FTMS runs. G2 and G3 run
  together with L (`gaps_da_lowres.py run` covers every run of `runs_heldout.tsv`; `guard` compares them).

## 4. Metrics

As PREREG-gaps-da §4: evaluator `gaps_da`, pooled over spectra. The paired bootstrap resamples patients (H) or
projects (L), 2,000 resamples, seed 20261128. The baseline arm is `gapsoff`. `p_id_matched`, the primary
P(id | tagged), is taken at the baseline's count of spectra with best E ≤ 0.01. `cpu_ratio` = summed FASTag
user + sys CPU, candidate / baseline, over the runs both arms have. Reported, not gating: top-25, `p_id_tagged` and
`yield_id` at E ≤ 0.01, chance rates, CPU per run.

## 5. Pass criteria (Δ = candidate − `gapsoff` baseline, pooled point estimates; bootstrap intervals reported)

| | Set | Criterion | Dev value |
|---|---|---|---|
| P1 | H | top1 Δ ≥ −0.0025 | −0.0017 |
| P2 | H | top5 Δ ≥ −0.0020 | −0.0012 |
| P3 | H | p_id_matched Δ ≥ −0.0015 | −0.0007 |
| P4 | H | auc_e Δ ≥ −0.0020 | −0.0012 |
| P5 | H | cpu_ratio ≤ 0.95 (at least 5 % less CPU per file) | 0.922 |
| P6 | H | not run (see above) | - |
| L1 | L | top1 Δ ≥ −0.01, top5 Δ ≥ −0.005, p_id_matched Δ ≥ −0.01, auc_e Δ ≥ −0.01 | - |
| L2 | L | cpu_ratio ≤ 0.97 | - |
| G1-G3 | G | candidate = baseline byte for byte: tags, census and QC for G1 (and the census summary) and G2; the FTMS tag rows of G3 | - |

PASS requires every one of P1-P5, L1, L2 and G1-G3. A run that fails in either arm is re-run once; a run that fails
twice is excluded from both arms and listed. More than 1 % of H excluded = FAIL. No change to software, sets, metrics
or criteria after the freeze. A FAIL is reported as FAIL, and `-peaks_per_window_da` then stays opt-in (default -1,
that is 10 at Da). On PASS, a follow-up PR (not merged by the agent) sets the Da default to 9, documented in the
CHANGELOG, README and Help.
