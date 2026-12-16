# A5-L: selection rule for a longitudinal QC series (written 2026-12-16 10:25 CET, before any search)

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
