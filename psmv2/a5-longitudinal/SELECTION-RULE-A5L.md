# A5-L: selection rule for a longitudinal QC series (written 2026-12-16, committed 10:21 CET as 2f31228, before any search)

**Status 2026-12-17: A5-L dropped by the owner; PXD042233 is spent (R1 was developed from its file list). See
AMENDMENT-A5L-draft.md (last section) and `psmv2/DEVIATIONS-after-G5.md`.**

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

## Result of the rule (2026-12-16, PRIDE listing fetched 10:22:11-10:42:06 CET, 428 pages, 42,790 projects; `screen/`)

- Implementation: `screen_a5l.py` (stage 1 on the listing, stage 2 on each stage-1 project's file list, fetched
  10:26:57-10:44:25; sha256 in `screen/filelists-2026-12-16.SHA256SUMS`). Listing page sha256 in
  `screen/listing-2026-12-16.SHA256SUMS`; per-project verdicts in `screen/stage1.tsv` and
  `screen/candidates-rule.tsv` (first written 10:43:01 and 10:44:25 by an earlier script version; the committed
  copies were regenerated at 14:00:04 with the committed script, same rows and verdicts, see "Corrections after
  review").
- 98 projects have a QC word, a standard digest and an S1-S3 instrument; 83 pass stage 1; **none passes stage 2**.
  The QC word also matches biology ("protein quality control"), so most stage-1 projects are not QC series; stage 2
  (≥ 15 standard runs over ≥ 28 days with a search output) removes them.
- **Step 1 as run (differs from the text above).** The screen read the full PRIDE listing instead of the keyword
  search of step 1; the listing is a superset of any keyword search, so no keyword hit can be missed. Five keyword
  queries were also run and saved (10:35:06-10:35:40: `longitudinal`, `HeLa QC`, `system suitability`,
  `QC standard`, `instrument performance`; sha256 in `screen/keyword-queries-2026-12-16.SHA256SUMS`), not the 12
  of step 1, and two of them are not in its list verbatim (`longitudinal`: the list has `longitudinal quality
  control`; `QC standard`: it has `quality control standard`). They decide nothing. One of them (`instrument performance`) is
  the source of the near misses PXD048836, PXD048839 and PXD048840 (MPC Bochum, an A549 standard on Velos Plus,
  Q Exactive HF and Exploris 480: 10 raw files each), which are not in the listing screen's stage 1 (no standard
  digest word of the rule).
- **QC word "performance (monitoring)".** `screen_a5l.py` reads it as "performance monitoring" (plus "instrument
  performance"), not as bare "performance". That reading made the result above (10:43:01), before R1; the committed
  script gives the same 98 stage-1 projects. Read as bare "performance" (`screen_a5l_sensitivity.py`, run
  13:55-13:57 on the same listing, the 83 cached file lists and 51 more fetched then;
  `screen/sensitivity-performance/`), the same screen admits 83 more projects with a QC word, a digest and an
  instrument, 51 of which pass stage 1. Of these, 2 pass stage 2 and 1 is pending on dates, with or without R1:
  - PXD055252, "Deep Learning Predicts Peptide Transmission Profiles through FAIMS Directly from Sequence"
    (Orbitrap Fusion, 304 runs named K562, yeast or E. coli, each at a FAIMS CV setting, 2022-05-05 to
    2022-06-16, 42 days);
  - PXD029269, "Boost-DiLeu: Enhanced Isobaric N,N-Dimethyl Leucine Tagging Strategy …" (Fusion Lumos, 36
    HeLa-named glycopeptide method runs, 207 days);
  - pending: PXD062536, "High-performance proteomics using nano-, capillary- and micro-flow chromatographic
    separations" (an LC flow-rate comparison; file names carry no date).
  In all three, "performance" means a method's performance or "high-performance", and none is a QC stream of one
  instrument; the rule as written does not remove them, a reader would. So "0 eligible" holds for the narrow
  reading only. The amendment should state the narrow reading when it is frozen (owner question on R1).

## Revision R1 (2026-12-16, after the rule found nothing; metadata only; not blind)

Timeline (CET): the rule's stage 2 finished at 10:44:25 with 0 eligible. The breakdown of PXD042233's PRIDE file
list, `pxd042233_breakdown.py`, was written at 10:45:28; its output is `screen/PXD042233-instrument-groups.txt`.
The R1 code (`--v2`) in `screen_a5l.py` was last changed at 10:46:38, R1 ran at 10:47:03-10:47:04, and this section
was committed with the result at 10:48:56 (ae7a583). (The first version of this section said "~10:55 CET"; that was
wrong.)

R1 was made after the stage-1/stage-2 table **and after a dedicated breakdown of PXD042233's file list** (file
names, sizes and categories from the PRIDE API: runs per instrument token, dates, GB per run). That breakdown's
`<model>_<number>` file-name pattern became R1 item 3. So R1 was built around the one project it admits, after its
file list had been read: it is a post-hoc revision, and it needs the owner's approval in its own right (REPORT
owner questions). It stayed metadata only: no spectrum, no search result, no SDRF/metadata file inside a project,
and no FASTag or Sage output of any candidate was opened. Reason: the one large QC collection in the listing,
PXD042233 ("Large collection of HeLa LFQ quality control and maintenance runs"), failed stage 2 on two mechanical
points of the rule, not on its design:
- its file names carry no hela/qc/std token (every file of the project is a HeLa QC run, as its title says);
- its dates are written yyyy_mm_dd, which the rule's date pattern did not read.
R1 changes (implemented as `screen_a5l.py --v2`; result `screen/candidates-R1.tsv`):
1. A project whose title names both a QC word and a standard digest counts every raw file as a standard run.
2. Dates are also read as yyyy_mm_dd and yyyy-mm-dd.
3. Runs are grouped by an instrument token in the file name (model + number); each group is a candidate series
   (one instrument). The largest group is reported.
Result: PXD042233 passes (largest group Q Exactive HF-X "6070": 564 runs, 2017-12-13 to 2020-06-02; per-run
MaxQuant output deposited for every raw file, 7,444 SEARCH zips). Instrument groups: 31 with a numeric serial in the
file name (`screen/PXD042233-instrument-groups.txt`); the other 432 raw files carry an alphanumeric serial (5
instruments: Orbitrap Fusion Lumos FSN20115, 226 runs; Orbitrap Exploris 480 MA10132C 105, MA10134C 67, MA10215C 32,
MA10130C 2; `screen/PXD042233-unparsed-instruments.txt`, `pxd042233_unparsed.py`), which neither pattern parses.
`screen_a5l.py --v2` puts those 432 into one unnamed group, so `candidates-R1.tsv` says "32 instrument groups"
(31 + 1). Two other R1 "pending" projects are not QC series (PXD037835: yeast proteostasis mutants, its title's
"protein quality control" triggered item 1; PXD011069: the v1 study's RawTools series, excluded). PXD029548
(mitochondrial complexome) fails on span (24 days) and is no QC series either.

**PXD042233 is excluded by item 3 of the rule:** `exclude-psmv2.tsv` lists it as "prereg", because the 2026-12-02
alkylation db-free prescreen (`output/wave-2026-12-02/alkylation-dbfree/sel/prescreen.tsv`, draw rank 9566,
"no_keyword") names it. That prescreen read PRIDE metadata only; no data file of PXD042233 was ever fetched or
read (touched files 0; only its PRIDE file list was read, by this screen), and no other tree names it. Whether such a metadata-only mention spends a data set is an owner
decision (AMENDMENT-A5L-draft.md, question Q2). Without it, no longitudinal QC series is eligible in PRIDE under
this rule and R1 (narrow reading of "performance"; the wide reading adds only the method studies listed above).

## Corrections after review (2026-12-16)

- Exact times: the listing was fetched 10:22:11-10:42:06 (not "10:22-10:52"); R1 was committed at 10:48:56 (not
  written "~10:55").
- R1 is disclosed as built after a breakdown of PXD042233's file list (`pxd042233_breakdown.py`, now committed
  verbatim; it reproduces `screen/PXD042233-instrument-groups.txt` byte for byte), not "after reading the
  stage-1/stage-2 table only".
- One instrument-group count: 31 groups with a numeric serial, plus 432 runs of 5 instruments with an alphanumeric
  serial (the "32" in `candidates-R1.tsv` is 31 + 1 unnamed group). Earlier text said 30.
- `screen/stage1.tsv` and `screen/candidates-rule.tsv` were written by an earlier, uncommitted version of
  `screen_a5l.py` (shorter "excluded" text; `candidates-rule.tsv` also lacked the `whole_project_qc` and
  `series_group` columns, which `stage1.tsv` never had). They are now regenerated with the committed script on the
  same listing and file lists (14:00:04): same rows, same verdicts; `stage1.tsv` differs only in the "excluded"
  text (44 of 98 rows), `candidates-rule.tsv` in that text and the two columns. `screen/candidates-R1.tsv` was already the committed script's output
  (byte-identical on rerun).
- Step 1 as run and the "performance" reading are now stated, with the sensitivity result (see "Result of the
  rule").

## Corrections, round 3 (2026-12-16)

- "Result of the rule": the times 10:43:01 and 10:44:25 are those of the first outputs; the committed
  `stage1.tsv` and `candidates-rule.tsv` are the 14:00:04 regeneration.
- Step 1 as run: `longitudinal` is not in the keyword list verbatim either (it has `longitudinal quality control`),
  besides `QC standard`. No outcome changes.
- Regenerated files: only `candidates-rule.tsv` lacked the two columns. The first `stage1.tsv` (10:43:01) has the
  same columns as the committed one and differs only in the "excluded" text.
- The pre-search rule (steps 1-6) is unchanged.
