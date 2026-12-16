# A5-L: selection rule for a longitudinal QC series (written 2026-12-16, committed 10:21 CET as 2f31228, before any search)

Written before any PRIDE search for this purpose and before any FASTag or Sage run on a candidate. No FASTag result
exists for any candidate. The rule uses PRIDE metadata only (title, description, keywords, instruments, submission
date, file names, sizes and file categories); no result file, SDRF or spectrum of a candidate is opened.

## Does the frozen protocol allow a substitute series? No.

- PREREG-psm-v2 §2.2 defines SE as 2 series picked by the frozen `select_psmv2.py` from the PRIDE listing snapshot
  taken at G1 (2026-12-02), with the next 4 eligible projects as reserves. The G1 notes record that only one
  series qualified (PXD014124) and that SE had 0 reserves.
- A series picked now would come from a later listing and a new rule (the frozen rule found nothing else), so it is
  not a reserve under §2.2. §0 says nothing changes after the freeze except as a listed deviation.
- §6: C1 needs A5 ≤ 0.15 "for each series". A5 already failed on PXD014124 (0.155). Adding a series cannot change
  the C1 verdict, and dropping PXD014124 after its result would be an outcome-driven exclusion.
- Therefore a longitudinal series is a new test (an amendment the owner must approve and freeze), not part of the
  frozen one. This branch stops at the candidate list and the amendment draft.

## Rule (for the candidate list; to be frozen with the amendment)

1. Source: PRIDE Archive REST API v3 (`/pride/ws/archive/v3/search/projects` with the keywords below, then
   `/projects/{acc}` and `/projects/{acc}/files` for each hit). The raw answers are saved with sha256.
   Keywords: `HeLa quality control`, `HeLa QC`, `longitudinal quality control`, `quality control standard`,
   `system suitability`, `instrument performance`, `QC samples`, `HeLa standard`, `K562 standard`,
   `yeast standard digest`, `QC runs`, `performance monitoring`.
2. Eligible project (all must hold):
   - public; DDA (no DIA/SWATH/diaPASEF/PRM/SRM word in title, description, keywords or data-acquisition fields);
     trypsin (no other enzyme named as the main one);
   - a QC word in title, description or keywords: quality control, QC, longitudinal, system suitability,
     performance (monitoring), standard runs;
   - a standard digest named: HeLa, K562, HEK293, yeast, E. coli, or a commercial digest standard (Pierce,
     Promega, Thermo, Waters, Bruker);
   - an instrument of the S1–S3 classes (Orbitrap HCD: Q Exactive family, Exploris, Fusion/Lumos/Eclipse/Ascend;
     ion trap: LTQ family; timsTOF ddaPASEF);
   - ≥ 15 raw files whose name names the standard (hela, k562, hek, yeast, ecoli) or carries a qc/std/standard
     token, from one instrument model (by file name or the project's instrument list);
   - the series spans ≥ 28 days, from dates in the file names (yyyymmdd, yymmdd) or, if names carry none, from
     the header check's acquisition start time (then the project stays a candidate until checked);
   - one LC setup: no method-comparison word in title or description (column, gradient, method or
     instrument comparison, optimisation, "vs", benchmark of LC settings);
   - author identifications deposited: at least one file of category SEARCH or RESULT whose name shows a search
     output (MaxQuant txt/zip with msms or evidence, mzIdentML, mzTab, pepXML, Proteome Discoverer .pdResult/.msf,
     FragPipe/MSFragger psm.tsv, Spectronaut/DIA-NN excluded as DIA).
3. Excluded: every PXD in the psm-v2 study (`manifest-psmv2.tsv`, `eligible-psmv2.tsv`, `exclude-psmv2.tsv`),
   PXD014124, the v1 study's PXDs and labs (as `exclude_psmv2.py` and the lab rule of `select_psmv2.py`), and every
   PXD named in a FASTag preregistration or development tree since 2026-12-02 (grep of output/, work/bench-harness*,
   FASTag acceptance/ and test/).
4. Order and size: newest submission first; 2 series and 4 reserves (the frozen SE size).
5. Runs of a series (for the amendment): the eligible standard runs of the one instrument, sorted by acquisition
   time (file-name date, then name); anchors = the first 3; predicted = 12 spread evenly over the rest (indices
   round(k·(n−1)/11) of the remaining runs). Header check as the frozen protocol; runs whose gradient length or MS2
   analyser differs from the anchors' are replaced by the next run in time order.
6. Truth: Sage 0.14.7 with the frozen configs (PREREG-psm-v2 §3, primary). The deposited author identifications are
   a descriptive cross-check only (per-run author PSM or MS2 counts vs Sage counts, Spearman ρ).

## Result of the rule (2026-12-16, PRIDE listing of 10:22-10:52 CET, 42,790 projects; `screen/`)

- Implementation: `screen_a5l.py` (stage 1 on the listing, stage 2 on each stage-1 project's file list). Listing page
  sha256 in `screen/listing-2026-12-16.SHA256SUMS`; per-project verdicts in `screen/stage1.tsv` and
  `screen/candidates-rule.tsv`.
- 98 projects have a QC word, a standard digest and an S1-S3 instrument; 83 pass stage 1; **none passes stage 2**.
  The QC word also matches biology ("protein quality control"), so most stage-1 projects are not QC series; stage 2
  (≥ 15 standard runs over ≥ 28 days with a search output) removes them.

## Revision R1 (written 2026-12-16 ~10:55 CET, after the rule found nothing; metadata only)

Made after reading the stage-1/stage-2 table only: no spectrum, no search result, no SDRF/metadata file inside a
project, and no FASTag or Sage output of any candidate was opened. Reason: the one large QC collection in the
listing, PXD042233 ("Large collection of HeLa LFQ quality control and maintenance runs"), failed stage 2 on two
mechanical points of the rule, not on its design:
- its file names carry no hela/qc/std token (every file of the project is a HeLa QC run, as its title says);
- its dates are written yyyy_mm_dd, which the rule's date pattern did not read.
R1 changes (implemented as `screen_a5l.py --v2`; result `screen/candidates-R1.tsv`):
1. A project whose title names both a QC word and a standard digest counts every raw file as a standard run.
2. Dates are also read as yyyy_mm_dd and yyyy-mm-dd.
3. Runs are grouped by an instrument token in the file name (model + number); each group is a candidate series
   (one instrument). The largest group is reported.
Result: PXD042233 passes (largest group Q Exactive HF-X "6070": 564 runs, 2017-12-13 to 2020-06-02; 30 instrument
groups in all, `screen/PXD042233-instrument-groups.txt`; per-run MaxQuant output deposited for every raw file, 7,444
SEARCH zips). Two other R1 "pending" projects are not QC series (PXD037835: yeast proteostasis mutants, its title's
"protein quality control" triggered item 1; PXD011069: the v1 study's RawTools series, excluded). PXD029548
(mitochondrial complexome) fails on span (24 days) and is no QC series either.

**PXD042233 is excluded by item 3 of the rule:** `exclude-psmv2.tsv` lists it as "prereg", because the 2026-12-02
alkylation db-free prescreen (`output/wave-2026-12-02/alkylation-dbfree/sel/prescreen.tsv`, draw rank 9566,
"no_keyword") names it. That prescreen read PRIDE metadata only; no file of PXD042233 was ever fetched or read
(touched files 0), and no other tree names it. Whether such a metadata-only mention spends a data set is an owner
decision (AMENDMENT-A5L-draft.md, question Q2). Without it, no eligible longitudinal series exists in PRIDE under
this rule.
