# PREREG-qc-validation: held-out test of FASTag's run-level QC estimates against search-engine ID rates

**FROZEN 2026-12-01 15:15 UTC, before any calibration or test spectrum was searched or tagged for this study.** Owner:
Oliver Kohlbacher (they/them). Freeze commit: branch `prereg/qc-validation` of the bench harness
(okohlbacher/fastag-bench-harness), the commit that adds this file, the run lists, the
selection and exclusion scripts, the scorer and the Sage parameter files under `qcval/`. Nothing below changes after
this point; any later change is a listed deviation in the result. Drafts: `PREREG-qc-validation-draft.md` (kept).

## 0. Freeze record and decisions

| Item | Frozen value |
|---|---|
| FASTag | release v1.16.10 (tag 133223e4), asset `FASTag-1.16.10-linux-x64.tar.gz`; installed read-only at G2 as `/ceph/ibmi/abi/oliver/fastag-bench/fastag/qcval-1.16.10/` with its sha256 in `VERSION.txt` (recorded in the G2 report) |
| FASTag command | `FASTag -in <run> -out tags.tsv -qc_out qc.tsv -census -threads {threads} -no_progress`; all else default (fragment tolerance by analyser). `qc.tsv` gives `ms2_read`, `ms2_tagged_e001`, `tag_yield`, `instrument_model`, `instrument_serial_number` |
| Sage | 0.14.7 at `/ceph/ibmi/abi/oliver/opt/sage-0.14.7/` (binary sha256 d3820543…4625, prints 0.14.6; bundles timsrust 0.2.3, so it reads Bruker `.d`); configs `qcval/sage/{FTMS,ITMS,timsTOF,Astral}.json` made by `qcval/sage_qcval.py` |
| Run list | `qcval/manifest-qcval.tsv` (sha256 ff704da4…187d), made by `qcval/select_qcval.py` (sha256 f08a6dc6…96fb) from the PRIDE listing snapshot of 2026-12-01 (42,489 public projects; `qcval/inputs/pride-listing-2026-12-01.sha256`) |
| Exclusions | `qcval/exclude-qcval.tsv` (sha256 d5a4d2cc…799d), made by `qcval/exclude_qcval.py` (sha256 3008c593…e9cd) from the mirror catalog copy of 2026-11-28 (sha256 533f240c…bdc0) and the project trees |
| Scorer | `qcval/score_qcval.py` (sha256 9f8a36de…7745); its `selftest` reproduces PSMCOUNT summary.tsv on development data (two_bin and ms2_rate, 3 splits, all to 1e-4: PASS); its `calibrate` step implements §2.3 |
| Calibration table, truth table | produced at G2–G4 by the frozen scripts; each committed with its sha256 before the next gate |

**Owner's decisions.**
- On draft 1 (2026-12-01):
  - Sage 0.14.7 is the primary truth; the development data are re-searched with Sage and the FTMS/ITMS calibration
    is re-derived from them; MSFragger (Dave Tabb's pepXMLs) is a cross-check on development data only.
  - Tier B PXDs are allowed.
  - Archives may be unpacked; FASTag and Sage read the same files.
  - CompRef PXD001006 is a near-training series, reported apart.
  - Astral is a full stratum with its own calibration.
  - The interval is widened by the between-PXD spread.
  - The thresholds are accepted.
  - Ion-trap selection widens by a fixed ladder.
- On draft 2: if Astral is short, 1 calibration PXD (its rates from that PXD alone, no leave-one-PXD-out offset to
  s_b); s_b pooled over classes; timsTOF read as the same file by both tools; W3 kept as the last ion-trap level;
  the tag-yield claim needs ρ ≥ 0.50 in 3 of 4 strata.
- Before the freeze (downsizing): 10–20 test runs per stratum, mirror first, small calibration sets, development
  re-search on a stratified subsample, thresholds kept with an honest statement of what n = 10–20 means (§5.2).
- D. Tabb's additions (relayed before the freeze): instrument model and serial number per run; the
  predicted-vs-observed figure; a descriptive residual analysis by model and serial (§5.3).

**Owner's OK items** (resolved by Amendment 1; listed in §9):
OK-1 mirror runs touched by earlier unrelated surveys are used as test runs; OK-2 the mirror pass takes W1/W2
projects in every stratum, and S4 downloads widen to W2; OK-3 P3's upper cap at n ≈ 15; OK-4 per-stratum P1 power.

## Amendment 1 (2026-12-01, pre-data)

Made on the owner's answers to the G1 report, **before any calibration, interval, test or series spectrum had been
searched or tagged for this study and before any of those runs was downloaded** (only metadata had been read).
Freeze commit 0d33cad3; this amendment is commit 3bd0879f. It overrides the sections it names; the
scorer (`qcval/score_qcval.py`) implements it.

1. **OK-1 accepted:** mirror runs touched by earlier unrelated surveys are used as test runs.
2. **OK-2 accepted:** the mirror pass takes W1/W2 projects in every stratum, and S4 downloads widen to W2.
3. **P3 (§5.1, §6), replacing the 0.80–0.97 band:** P3 passes if the coverage of the stated 90 % interval is
   ≥ 0.80 **and** its Wilson 95 % interval contains 0.90. The 0.97 cap is dropped.
4. **P1 (§5.1, §6), replacing the per-stratum ρ ≥ 0.50 bar and the "3 of 4 strata" rule:** per-stratum ρ is
   descriptive. The tag-yield claim is decided on the pooled ρ ≥ 0.55 with cluster-bootstrap 95 % lower bound
   ≥ 0.35, plus no conclusive stratum below ρ 0.20. The series clause (PS for PXD011069) is unchanged.
   Consequence for the per-class export (§6): a class needs the pooled P1 pass, its stratum's ρ ≥ 0.20, and P2a,
   P2b, P2c, P3 and P4 in its stratum.

## Amendment 2 (2026-12-01, pre-data)

Made on the owner's answers to the Amendment 1 report, **before any series or test spectrum had been searched,
tagged or downloaded** (G2 had only begun on the development subsample PXD000561/PXD001945). This amendment is
commit 52522fab; the scorer implements it.

1. **Series (§5.1 PS, §6):** the within-series ρ of PXD011069 (RawTools) is **descriptive**; it is no longer a
   condition of the tag-yield claim. The claim rests on Amendment 1, item 4 alone (pooled ρ ≥ 0.55 with lower
   bound ≥ 0.35, no conclusive stratum below 0.20).
2. **Per-class export (§6), confirmed as stated in Amendment 1, item 4:** pooled P1 pass, the class's stratum
   ρ ≥ 0.20, and P2a, P2b, P2c, P3 and P4 in that stratum.

## G3 freeze record (2026-12-02, before any test or series spectrum was searched or tagged)

Commit 00c7eeaf (`qcval/g3/`). Frozen here: `calibration-qcval.tsv` (sha256 a6fabcee…6679), the comparison models
`sump-{FTMS,ITMS,timsTOF}.pkl` (sha256 7c3a1475…, f8ef545b…, b945986e…), the per-PXD FASTA files
(`SHA256SUMS-proteomes`, UniProt 2026_04), the replacement log `g3-replacements.tsv`.

| Class | P(id \| tagged) | P(id \| untagged) | P(id) | Rates from | s_w | f_c (90 % interval factor) |
|---|---|---|---|---|---|---|
| FTMS | 0.5155 | 0.2079 | 0.3774 | PXD000561 dev subsample (150 runs) | 0.397 | 8.15 |
| ITMS | 0.4985 | 0.1305 | 0.3478 | PXD001945 dev subsample (150 runs) | 0.226 | 7.60 |
| timsTOF | 0.5825 | 0.3037 | 0.3744 | PXD077038 + PXD075284 (6 runs) | 0.075 | 7.37 |
| Astral | – | – | – | none (see below) | – | – |

s_b = 1.212 (pooled over 6 offsets): the interval PXDs sit far from the development rates (mean log offsets FTMS
PXD083028 −0.93, PXD086642 −2.44; ITMS PXD078397 +0.56, PXD082336 −1.28; timsTOF leave-one-out near 0). The
stated 90 % intervals are therefore very wide (×/÷ 7.4–8.2). This is the frozen rule's result, recorded as is.

**Astral:** every Astral candidate of the frozen ordering failed the header check (PXD070324, PXD070540, PXD061105,
PXD059610, PXD056894, PXD054065: DIA; PXD068827: Orbitrap MS2). Astral has no calibration, so no two-bin
estimate and no export (owner, 2026-12-02). S4 test runs that pass the header check are scored descriptively
(tag yield vs observed ID rate).

**Deviations up to G3** (each with the owner's knowledge; details in `g3-replacements.tsv` and the commit log):
- G3-D1 header check: narrow-window DIA is also flagged (isolation targets < 5 % distinct), since the 4 Th width
  criterion missed it; FASTag's own refusal is recorded.
- G3-D2 Bruker archives unpacked with 7z (Python's zip reader failed on one archive).
- G3-D3 replacement reading (owner-accepted): a PXD whose chosen runs all fail for one PXD-wide reason (analyser,
  DIA, unreadable format) is dropped as a whole and the next reserve PXD taken.
- G3-D4 storage (owner-approved): the mirror's Ceph quota was full. New RAWs go to node scratch, checked
  against PRIDE's SHA-1 and size. Conversions use the pinned FileConverter with the registry's environment and
  write to scratch. The study's 319 mirror conversions were copied to scratch, sha256-verified and removed from
  the mirror with `pxd delete --derived-only` (`mzml-move-manifest.tsv`, `mzml-delete.log`).
- G3-D5 reserves beyond the first three come from the frozen selection script with a longer reserve list
  (`QCVAL_RESERVES`); the frozen test, calibration and series picks are identical (`manifest-qcval-reserves-ext.tsv`).
- G3-D6 PXD077382 dropped (owner-confirmed): single-neuron work, excluded in spirit by the single-cell rule, and no
  run reaches 100 identified MS2 at 1 % FDR.
- G3-D7 timsTOF join: FASTag's `precursor=N` equals Sage's (timsrust) scan number (m/z identical on 5,002 PSMs).
- G3-D8 the scorer's `sum_p` is the boosted model's sum; the logistic sum is reported as secondary.
- G3-D9 identity gate: v1.16.10 tags more ion-trap MS2 than the 1.16.4 development build (CPTAC tag yield 0.40 →
  0.57, 0/20 identical); expected, as 1.16.6 turned `-gaps_da` off for ion-trap MS2. Orbitrap 20/20 identical.

## G4 truth record (2026-12-02, before any FASTag run on a test or series run)

The commit that adds this section (`qcval/g4/`): `truth-qcval.tsv` (sha256 5216a551…ffc8): Sage identified MS2 per run for 93
runs (S1 16 runs/10 PXDs, S2 15/9, S3 16/6, S4 6/2 descriptive, series 40/2), plus every header failure.
Replacements in `g4-replacements.tsv`. Deviations:
- G4-D1 Ceph full (other users; 1.8 GB left): G4/G5 work, outputs and downloads moved to node scratch
  (`/scratch/kohlbach/qcval/`); Ceph only read.
- G4-D2 replacement batches: the next two frozen reserves of a stratum were fetched and searched together; they are
  used strictly in frozen order until the stratum has 15 runs (PXD080257 searched, not used).
- G4-D3 a reserve organism outside the first FASTA build (PXD084037, Bombyx mori) got its FASTA on scratch
  (UniProt 2026_04, UP000005204).
- G4-D4 Bruker archives holding the `.d` contents without the folder get the folder rebuilt by the runner.
- G4-D5 S4 runs carry role "descriptive" in the scorer input, so the frozen scorer leaves them out of the endpoints
  (no Astral calibration; owner, 2026-12-02).
- G4-D6 observed = the committed Sage count; FASTag's spectrum keys are not used for it.

## 1. What is tested

Question: on public DDA runs not used to build or tune FASTag, do FASTag's ID-free run QC values track the
identification rate a database search reaches, closely enough to export them in mzQC (PROPOSAL-mzQC.md, Phase 2,
C3 and E)?

Estimands per run (from FASTag's `qc.tsv`):
- **(a) Tag yield** = `ms2_tagged_e001` / `ms2_read`: the fraction of MS2 whose best tag has E ≤ 0.01.
- **(b) Estimated identified MS2 (two-bin)** = n_tagged × P_c(id | tagged) + (n_ms2 − n_tagged) × P_c(id | untagged),
  with the calibration of the run's class c (§2).
- **(c) Summed probabilities (secondary comparator)** = Σ p over the run's MS2 from the logistic and boosted
  models of IDPROB.md (7 census features), trained per class on that class's calibration spectra with Sage labels,
  seed 20261127.
- **Baseline** = n_ms2 × P_c(id).

Within one class the two-bin rate is a linear, increasing function of tag yield, so (a) and (b) rank runs
identically there; P1 tests both, P2–P4 test (b) alone.

## 2. Calibration (fixed before any test spectrum is searched or tagged)

### 2.1 Classes and sources

Classes follow the run's MS2 analyser; Astral (ASTMS) is split from timsTOF. A run belongs to a class if ≥ 90 % of
its MS2 do; otherwise it is excluded and listed.

| Class | Rates from | Interval offsets (s_b) from |
|---|---|---|
| FTMS | development subsample of PXD000561: 150 runs | 2 interval PXDs (S1 rows of the manifest) |
| ITMS | development subsample of PXD001945: 150 runs | 2 interval PXDs (S2 rows) |
| timsTOF | the 2 calibration PXDs, pooled | the same 2 PXDs, leave one PXD out |
| Astral | the 2 calibration PXDs, pooled (1 if S4 is short) | the same, leave one PXD out (none if 1) |

- **Development subsample (fixed by `select_qcval.py`, seed 20261201):** 150 runs per data set, stratified by
  stage/tissue (PXD000561, 30 groups) and by TCGA sample (PXD001945): groups in a seeded order, one run per group per
  round until 150. All 300 are on the mirror. A run without an MSFragger pepXML or that fails conversion is
  replaced by the next reserve run (20 listed per data set). The FTMS and ITMS rates are re-derived from Sage on
  this subsample only.
- **Rates:** identified among tagged MS2, pooled over the source runs (spectrum weighted); likewise untagged and
  all. Tagged = best tag E ≤ 0.01 from the frozen FASTag; identified = §4, joined by scan number.
- **MSFragger cross-check (the 300 development runs only, decides nothing):** per-run Spearman of Sage vs MSFragger
  identified MS2, their ratio, and the MSFragger rates (FTMS 0.527 / 0.204, ITMS 0.589 / 0.171) beside the Sage
  rates. **Stop rule:** per-run Spearman < 0.8 in either data set stops G2 and goes to the owner.

### 2.2 Interval (widened by the between-PXD spread)

For run r of calibration PXD k in class c (runs with ≥ 100 identified MS2): e_r = ln(observed_r / two-bin_r). For a
timsTOF or Astral calibration PXD, two-bin_r uses the rates of the other calibration PXD of its class (leave one PXD
out); otherwise the frozen class rates. m_k = mean of e_r over PXD k.

- s_w,c² = Σ_k Σ_r (e_r − m_k)² / (N_c − K_c), over all calibration PXDs of class c, development included.
- s_b² = (1/K) Σ_k m_k² over the interval PXDs (FTMS, ITMS) and the leave-one-out calibration PXDs (timsTOF,
  Astral), pooled over classes. Development PXDs, and a single Astral calibration PXD, add no offset (their rates
  come from themselves). m_k is not centred.
- Stated 90 % interval of a run of class c: [b / f_c, b · f_c] with f_c = exp(1.645 · √(s_b² + s_w,c²)), b the
  two-bin estimate. f_c goes into the calibration table and into the mzQC metric description.

## 3. Data

### 3.1 Strata, sizes and conclusiveness

| Stratum | Instruments (PRIDE model; class confirmed from the run's headers) | Test runs | Calibration / interval |
|---|---|---|---|
| S1 Orbitrap HCD | Q Exactive family, Exploris, Fusion/Lumos/Eclipse/Ascend | 15 (10–20) | 2 interval PXDs × 3 runs |
| S2 Ion-trap CID | LTQ, LTQ Orbitrap (XL/Velos/Elite), LTQ FT | 15 (10–20) | 2 interval PXDs × 3 runs |
| S3 timsTOF | timsTOF Pro/Pro 2/HT/Ultra/SCP/fleX, ddaPASEF | 15 (10–20) | 2 calibration PXDs × 3 runs |
| S4 Astral | Orbitrap Astral, Astral Zoom, DDA | 15 (10–20) | 2 calibration PXDs × 3 runs (1 if short) |

- **Conclusive stratum:** ≥ 10 scored test runs from ≥ 3 PXDs (replaces the ≥ 30-run minimum of draft 2).
- **Per PXD:** at most 6 test runs; mirrored PXDs contribute their eligible mirrored runs (1–2), downloaded PXDs
  3 runs spread evenly by name (indices 0, ⌊(n−1)/2⌉, n−1).
- At most one PXD per lab (PI and affiliation) in a stratum.
- Performance series (§3.5) are scored apart.

### 3.2 Selection rule (`select_qcval.py`, applied once at the freeze; metadata only)

1. Projects with a stratum instrument, newest submission first; a multi-instrument project goes to the scarcest
   stratum (S4, S3, S2, S1) and is used once.
2. In scope at level W0: tryptic (trypsin named); none of the out-of-scope words (isobaric labels, PTM enrichment,
   IP/AP-MS/proximity labelling, cross-linking, HLA/peptidomics, single-cell, metaproteomics, non-tryptic
   proteases, top-down, targeted PRM/SRM/MRM); not DIA (DIA in the title, or DIA named without DDA); 1–3
   organisms, each with a UniProt reference proteome.
3. **Pass M (mirror):** Tier B projects (§3.4) at W0–W2 (OK-2), their eligible mirrored runs, until the stratum
   has 15 runs.
4. **Pass D (download):** if the stratum has < 15 runs or < 3 PXDs: Tier A or B projects at W0, 3 runs each, until
   ≥ 15 runs and ≥ 3 PXDs. S2 then opens W1, W2, W3 (each level through the whole listing) and S4 opens W1, W2
   (OK-2) while the stratum has < 10 runs or < 3 PXDs.
5. **Calibration / interval PXDs:** the next eligible projects, mirror (Tier B) first, then downloads; 3 runs each
   (mirrored runs topped up from the same PXD). S2 interval PXDs only once S2 is conclusive.
6. **Eligible files:** RAW category; `.raw` (S1, S2, S4) or a Bruker archive (S3: `.d.zip`, `.d.7z`, `.d.rar`,
   `.d.tar`, or plain `.zip/.7z/.rar` that is not a `.raw` archive); 20 MB to 6 GB (10 GB for Astral); no
   DIA/SWATH/PRM/blank/wash/library/QC/standard token in the name; if any file has a DDA token, only DDA-token
   files; runs touched by earlier FASTag work are kept only on the mirror pass (OK-1).
7. **Header check (at G3/G4, before any search):** a run whose MS2 class differs from its stratum, that is DIA,
   or that cannot be read is replaced by the next eligible file of the same PXD, then by the PXD's reserve in the
   manifest's order. The replacement is logged; no replacement uses FASTag tag output or search results.

Widening levels (S2 to W3, S4 to W2): W1 fractionated deposits; W2 non-whole-lysate material (secretome,
vesicles, body fluids, subcellular fractions); W3 SILAC/dimethyl (searched with the label masses as variable
modifications). Never: isobaric labels, PTM enrichment, IP/AP-MS, cross-linking, HLA, single-cell, metaproteomes.

### 3.3 Frozen selection

| Stratum | Role | PXD | Tier | Level | Runs (mirror) | GB | Instrument (PRIDE) | Organism | Title |
|---|---|---|---|---|---|---|---|---|---|
| S1 | test | PXD087517 | B | W0 | 1 (1) | 0.7 | Orbitrap Fusion Lumos | Homo sapiens | Engineered Human Mitral Valve Mimetics as a Novel Platform f |
| S1 | test | PXD085135 | B | W1 | 1 (1) | 3.2 | Orbitrap Exploris 480 | Homo sapiens | Proteomics of the effects of HDAC4 or HDAC5 knockdown in uve |
| S1 | test | PXD082567 | B | W2 | 1 (1) | 1.0 | Orbitrap Fusion | Homo sapiens | A Proteomics approaches to investigate lead toxicity in indu |
| S1 | test | PXD075029 | B | W0 | 1 (1) | 1.4 | Q Exactive | Salmonella enterica subsp. ent | A synthetic rationally designed antimicrobial peptide attenu |
| S1 | test | PXD067072 | B | W2 | 1 (1) | 0.1 | Q Exactive HF | Zea mays | Proteomic analysis in root tip of maize under salt and osmot |
| S1 | test | PXD066108 | B | W1 | 1 (1) | 2.0 | Q Exactive HF | Macaca mulatta | A proteomics data of 30 tissues in aging female rhesus macaq |
| S1 | test | PXD063744 | B | W0 | 1 (1) | 0.1 | Orbitrap Exploris 480 | Pseudomonas putida kt2440 | Automation of a CRISPRi platform for enhanced isoprenol prod |
| S1 | test | PXD057432 | B | W2 | 1 (1) | 0.3 | Q Exactive HF | Mus musculus | Proteomics on mouse obese and non-obese visceral adipose tis |
| S1 | test | PXD043676 | B | W0 | 1 (1) | 1.9 | Orbitrap Eclipse | Danio rerio | ACBD6-related progressive neurodevelopmental disorder – chem |
| S1 | test | PXD036512 | B | W1 | 1 (1) | 0.3 | Orbitrap Fusion Lumos | Drosophila melanogaster | Serine ADP-ribosylation in Drosophila provides insights into |
| S1 | test | PXD028672 | B | W0 | 1 (1) | 1.5 | Orbitrap Fusion | Solanum lycopersicum | Deciphering BTH-induced response of tomato (Solanum lycopers |
| S1 | test | PXD026214 | B | W1 | 1 (1) | 1.3 | Q Exactive | Mus musculus | Consequences of sEH deletion in the polyoma middle T (PyMT)  |
| S1 | test | PXD004143 | B | W1 | 1 (1) | 0.3 | Q Exactive | Homo sapiens | Allele-Specific Protein Abundance in Human Brain |
| S1 | test | PXD002767 | B | W0 | 1 (1) | 1.5 | Q Exactive | Solanum tuberosum | Time-course Investigation of Phytophthora infestans infectio |
| S1 | test | PXD086807 | A | W0 | 3 (0) | 3.4 | Q Exactive HF | Mus musculus | Proteome analysis of mouse soleus muscle deficient for METTL |
| S1 | interval | PXD084665 | B | W2 | 3 (0) | 3.4 | Orbitrap Eclipse | Homo sapiens | A Self-Organized Tri-Lineage Bone Model in Liquefied Microca |
| S1 | interval | PXD083028 | B | W2 | 3 (0) | 2.0 | Q Exactive HF | Mus musculus | GDF15 Resolves Liver Inflammation in MASH Independently of R |
| S1 | reserve | PXD086642 | A | W0 | 3 (0) | 1.9 | Q Exactive HF | Mus musculus | Standardized Kit-Based Sample Preparation for Multi-Attribut |
| S1 | reserve | PXD086304 | A | W0 | 3 (0) | 2.4 | Q Exactive HF | Rattus norvegicus | Hippocampal proteomic profiling at three and six weeks after |
| S1 | reserve | PXD086050 | A | W0 | 3 (0) | 3.3 | Orbitrap Fusion Lumos | Mus musculus | Versican E441A mouse heart ECM proteomics |
| S2 | test | PXD045331 | B | W2 | 1 (1) | 0.2 | LTQ FT | Zea mays | Nucleoid-Enriched Proteomes in Developing Plastids and Chlor |
| S2 | test | PXD042904 | B | W2 | 1 (1) | 0.0 | LTQ Orbitrap | Mus musculus | Inhibition of miR-199a-3p in a murine hypertrophic cardiomyo |
| S2 | test | PXD024702 | B | W1 | 1 (1) | 0.3 | LTQ Orbitrap XL | Bacillus cereus | Bacillus cereus proteomics under fermentative anoxic conditi |
| S2 | test | PXD000136 | B | W2 | 2 (2) | 0.2 | LTQ FT | Arabidopsis thaliana | Proteomic analysis of subchloroplastic compartments |
| S2 | test | PXD005137 | B | W1 | 1 (1) | 0.5 | LTQ Orbitrap | Danio rerio | Proteomic portraits of egg quality in zebrafish (Danio rerio |
| S2 | test | PXD085650 | A | W0 | 3 (0) | 1.4 | LTQ Orbitrap Elite | Malus domestica | LC-MS/MS label-free quantification of Mal d 1 isoforms in ap |
| S2 | test | PXD083552 | A | W0 | 3 (0) | 2.6 | Q Exactive HF-X;LTQ Orbitrap Elite | Ovis aries | Proteomic Profiles of Uterine Flushing Fluid During the Estr |
| S2 | test | PXD082879 | A | W0 | 3 (0) | 3.8 | LTQ Orbitrap Velos | Homo sapiens | Reprocessed quantitative dataset: Participant- and peptide-r |
| S2 | interval | PXD082336 | A | W0 | 3 (0) | 2.7 | LTQ Orbitrap Velos | Mus musculus | Sickle cell retinopathy molecular investigation through prot |
| S2 | interval | PXD078397 | A | W0 | 3 (0) | 1.1 | LTQ Orbitrap Elite | Mus musculus | Proteomics of primary hepatocytes from hepatocyte-specific P |
| S2 | reserve | PXD083904 | A | W2 | 3 (0) | 3.3 | LTQ Orbitrap Elite;Q Exactive HF | Homo sapiens | Comparative Proteomic Profiling of Conditioned Media from De |
| S2 | reserve | PXD082340 | A | W1 | 3 (0) | 1.7 | LTQ Orbitrap Velos | Synechococcus elongatus | Label-free quantitative proteomic analysis reveals the effec |
| S2 | reserve | PXD080257 | A | W2 | 3 (0) | 5.7 | LTQ Orbitrap Elite | Mus musculus | Proteomics of extracellular vesicles isolated from cell cult |
| S3 | test | PXD072994 | B | W2 | 1 (1) | 5.7 | timsTOF Pro 2 | Mus musculus | Inhibition of KDEL receptors remodels the tumor microenviron |
| S3 | test | PXD085007 | A | W0 | 3 (0) | 11.3 | timsTOF SCP | Homo sapiens | Evidence for Maternal Autoantibodies in the Pathogenesis of  |
| S3 | test | PXD084305 | A | W0 | 3 (0) | 7.4 | Bruker Daltonics timsTOF series | Homo sapiens | Rewiring Oncogenic Transcriptional Complexes with Domain-ALT |
| S3 | test | PXD084081 | A | W0 | 3 (0) | 3.7 | timsTOF Pro 2 | Homo sapiens | Proteomic changes upon selective huntingtin silencing in hum |
| S3 | test | PXD082285 | A | W0 | 3 (0) | 1.9 | timsTOF HT | Homo sapiens | Development of a laser injury model using human cardiac sphe |
| S3 | test | PXD079050 | A | W0 | 3 (0) | 7.7 | timsTOF HT | Chryseobacterium nematophagum | Rhs toxin complexes secreted via the type IX secretion syste |
| S3 | calibration | PXD074553 | B | W2 | 3 (0) | 10.7 | timsTOF Pro | Homo sapiens | Integrin beta 1 and mannose receptor 2 are involved in the a |
| S3 | calibration | PXD077382 | A | W0 | 3 (0) | 9.3 | timsTOF Pro | Mus musculus | Proteome-Driven Phenotyping of Identified Single Neurons in  |
| S3 | reserve | PXD077038 | A | W0 | 3 (0) | 6.7 | timsTOF Pro 2 | Mus musculus | Proteomic description of CT26 and KPC after FUS treatment an |
| S3 | reserve | PXD075284 | A | W0 | 3 (0) | 5.3 | timsTOF Pro | Pseudomonas umsongensis | LysR type transcriptional regulator TtdR regulates both ethy |
| S3 | reserve | PXD075276 | A | W0 | 3 (0) | 6.4 | timsTOF | Homo sapiens | Placental 4D Label-free quantitative proteome and malonylati |
| S4 | test | PXD071864 | A | W0 | 3 (0) | 14.7 | Orbitrap Astral | Lucilia cuprina | Proteome of Cas9- and dCas9-expressing Lucilia cuprina larva |
| S4 | test | PXD064613 | A | W0 | 3 (0) | 5.1 | Orbitrap Astral | Mus musculus | Mouse brain endothelial cells LC-MS/MS |
| S4 | test | PXD084437 | A | W2 | 3 (0) | 23.6 | Orbitrap Astral Zoom | Bacteroides thetaiotaomicron | WCL Proteomic comparison of WT Δglk (ΔrokA), ΔG6PDH (ΔBT122) |
| S4 | test | PXD071549 | B | W2 | 3 (0) | 1.5 | Q Exactive HF-X;Orbitrap Astral | Homo sapiens | Systemic effects of cystic fibrosis transmembrane conductanc |
| S4 | test | PXD070997 | A | W2 | 3 (0) | 8.8 | Orbitrap Astral | Homo sapiens | Proteomics analysis of Control and Palbociclib-treated HeLa  |
| S4 | calibration | PXD070540 | A | W2 | 3 (0) | 9.2 | Orbitrap Astral | Homo sapiens | Plasma Proteomics Identifies Insulin Resistance Signatures P |
| S4 | calibration | PXD070324 | A | W2 | 3 (0) | 10.1 | Orbitrap Astral | Homo sapiens | Benchmarking workflows for plasma proteomics |
| S4 | reserve | PXD068827 | A | W2 | 3 (0) | 1.3 | Orbitrap Astral | Homo sapiens | Comparative Analysis of Lysine-Specific Peptidases for Optim |
| S4 | reserve | PXD061105 | A | W2 | 3 (0) | 16.7 | Orbitrap Astral | Homo sapiens | Towards sensitive, streamlined high throughput protein therm |
| S4 | reserve | PXD059610 | A | W2 | 3 (0) | 25.5 | Orbitrap Astral | Homo sapiens | Harnessing hydrodynamics for high-yield production of extrac |
| series | series | PXD011069 | A | W0 | 20 (0) | 3.4 | LTQ Orbitrap Velos | Homo sapiens | RawTools Parsing of Orbitrap Raw Data Files -Quality control |

**Counts (test runs; on the mirror; downloads).**

| Stratum | Test runs (PXDs) | Already on the mirror | Calibration / interval | Download for test + calibration |
|---|---|---|---|---|
| S1 Orbitrap HCD | 17 (15) | 14 runs in 14 PXDs | 2 interval PXDs × 3 runs (download) | 9 runs, 8.8 GB |
| S2 Ion trap | 15 (8) | 6 runs in 5 PXDs | 2 interval PXDs × 3 runs (download) | 15 runs, 11.6 GB |
| S3 timsTOF | 16 (6) | 1 run | 2 calibration PXDs × 3 runs (download) | 21 runs, 52.1 GB |
| S4 Astral | 15 (5) | none | 2 calibration PXDs × 3 runs (download) | 21 runs, 73.0 GB |
| Series | 40 (2) | none | – | 40 runs, 12.4 GB |
| Development | 300 (2) + 40 reserves | all | – | none |

Total download ≈ 158 GB (106 runs). Reserves (3 PXDs × 3 runs per stratum) are fetched only when the header check
needs them. Known header-check risks: PXD071549 (S4) and PXD083552 (S2) list two instruments, and the selected files
may come from the Orbitrap; PXD042904 (S2) has a 49 MB file. The rule of §3.2 step 7 replaces such runs.

### 3.4 Exclusions (`exclude_qcval.py`)

First match wins:
- named by the owner: PXD000561, PXD001945 (development only), PXD067551, PXD045734, PXD003531, PXD020401, and the
  22 SILAC held-out PXDs;
- a bench-harness data set;
- named in the tree of any preregistered FASTag test (a directory holding a PREREG*.md), in a file named
  heldout/held-out/manifest, or in the harness's `benchmarks/inputs/` (exclusion lists themselves are not
  evidence);
- named in a development tree that set a tag-scoring, tolerance or E-value default (tag-score, lowres benchmark,
  compltol, perf-exp, gaps-da);
- named in the FASTag repository's `test/`;
- on the mirror with more than 2 RAW files;
- named anywhere else in the project trees but not on the mirror (use unknown).

**Tier B** = on the mirror with 1–2 RAW files and none of the above (315 PXDs). **Tier A** = never touched.
Result: 2,727 PXDs excluded (named 28, harness 8, preregistered trees 1,047, test fixtures 4, mirror > 2 runs 10, noted elsewhere 1,630); 315 Tier B.

### 3.5 Performance series (scored apart; 20 runs each, evenly spaced by injection order or name)

- **RawTools HeLa QC, PXD011069** (Tier A): 140 consecutive HeLa injections on an Orbitrap Velos; 20 taken.
- **CPTAC CompRef, VU, PXD001006** (Tier A): near-training (same centre and instrument type as PXD001945),
  reported apart and outside the series criterion of §6; 20 of 90 taken.
- The multi-centre series PXD054073 proposed in draft 2 is **excluded by rule**: it is in the tag validator's
  held-out table (`output/tag-validator/results/decoy_heldout.tsv`).

## 4. Truth

**Identified MS2** per run = MS2 scans whose rank-1 Sage PSM is a target with `spectrum_q` ≤ 0.01 (contaminants
count). **Observed ID rate** = identified MS2 / FASTag's `ms2_read`.

**Input.** Thermo runs: both tools read the same mzML, converted once with the mirror's pinned FileConverter recipe
(deployment-tree sha256 checked before use). Bruker runs: both read the same unpacked `.d` (Sage through its
bundled timsrust). FASTag's identity gate at G2: on 20 + 20 development runs, `ms2_read` and `ms2_tagged_e001` from
the mzML equal those of the development build `census-xrea-f2541d5a` from the vendor file (differences listed; the
frozen binary's values are used throughout).

**Sage (one invocation per run, so the FDR is per run):**

| Setting | FTMS | ITMS | timsTOF | Astral |
|---|---|---|---|---|
| `precursor_tol` | ±10 ppm | ±10 ppm (Orbitrap MS1) | ±20 ppm | ±10 ppm |
| `fragment_tol` | ±20 ppm | ±0.5 Da | ±20 ppm | ±20 ppm |

Common to all classes (`qcval/sage/*.json`; Sage defaults otherwise):
- **Enzyme:** trypsin, `cleave_at` KR, `restrict` P, 2 missed cleavages; length 7–50, mass 500–5,000 Da.
- **Ions:** fragment m/z 150–2,000; b and y, `min_ion_index` 2.
- **Modifications:** carbamidomethyl C fixed (dropped with `--no-cam` only when the protocol names no
  alkylation); oxidised M variable; at most 2 variable modifications; W3 label masses as variable modifications.
- **Search options:** isotope errors −1 to 3; `deisotope`, `chimera` and `wide_window` off; `predict_rt` on;
  15–150 peaks; `report_psms` 1.
- **Database:** UniProt reviewed canonical proteome for human, mouse, yeast and *E. coli*, otherwise the UniProt
  reference proteome (upid in the selection cache), concatenated for multi-species projects, plus cRAP; release
  fixed at G2; reversed decoys by Sage (`rev_`).
- **FDR:** Sage's LDA-rescored target-decoy `spectrum_q`; peptide- and protein-level q are not used.

**Deposited results are never the truth**; they serve as a search-error check (a run below half the deposited
count is examined before the truth is committed; fixes logged) and as a descriptive comparison. A run that cannot
be searched is replaced by the header-check rule (§3.2, step 7), not given deposited truth.

**Per run also recorded:** `instrument_model` and `instrument_serial_number` from FASTag's `qc.tsv` (empty if the
file does not state them), the Sage spectrum count (timsTOF runs differing from `ms2_read` by > 10 % are flagged and
kept), tier and widening level. The truth table is committed with its sha256 before FASTag runs on any test or
series run.

## 5. Endpoints

### 5.1 Pass thresholds (accepted by the owner, unchanged)

Per stratum (S1–S4) and pooled; series apart. Cluster bootstrap by PXD (2,000 resamples, seed 20261201); Wilson
for proportions. Relative error on runs with ≥ 100 identified MS2.

| | Endpoint | Pass per stratum | Pass pooled |
|---|---|---|---|
| **P1** ranking (a, b) | Spearman ρ, two-bin rate vs observed ID rate | ρ ≥ 0.50 | ρ ≥ 0.55 and bootstrap 95 % lower bound ≥ 0.35 |
| **P2a** count error | median abs. relative error | ≤ 25 % | ≤ 20 % |
| **P2b** bias | 2^mean(log2(est/obs)) − 1 | within ±15 % | within ±15 % |
| **P2c** agreement | 95 % limits of agreement of log2(est/obs) | within ×/÷ 1.6 | within ×/÷ 1.6 |
| **P3** interval | share of runs with observed in [b/f_c, b·f_c] | 0.80–0.97 | 0.80–0.97 |
| **P4** vs baseline | P2a(two-bin) − P2a(baseline) | ≤ +2 points | ≤ +2 points |
| **PS** series | Spearman ρ, tag yield vs observed ID rate, within a series | ρ ≥ 0.50 | – |

### 5.2 What n = 10–20 per stratum means (honest statement; thresholds unchanged)

- **Spearman ρ.** At a true ρ of 0.6 the 95 % interval of the observed ρ (Fisher z, Bonett–Wright SE) is
  about −0.11 to 0.90 at n = 10, 0.08–0.86 at n = 15, 0.18–0.84 at n = 20. A stratum with a true ρ of 0.6 reaches
  the per-stratum bar (ρ ≥ 0.50) with probability ≈ 0.68 at n = 15. The tag-yield claim (3 of 4 strata ≥ 0.50, none
  below 0.35) then succeeds with probability ≈ 0.6. Pooled (n ≈ 60), the interval at ρ = 0.6 is 0.39–0.75, and the
  pooled rule (ρ ≥ 0.55, lower bound ≥ 0.35) passes with probability ≈ 0.62 at a true 0.6 and ≈ 0.8 at 0.65.
  Per-stratum ρ is therefore weak evidence either way (OK-4).
- **P3 coverage.** At n = 15 and a true coverage of 0.90, 15/15 covered (probability ≈ 0.21) exceeds the 0.97 cap
  and fails; the band 12–14 of 15 is reached with probability ≈ 0.74 (OK-3).
- **P2a–c.** With a log-ratio SD near 0.25, the bias is estimated to about ±13 % (95 %) at n = 15: close to the
  ±15 % bar, so a pass is informative, a narrow fail less so.
- **Clustering.** Most mirror runs are 1 per PXD (good spread); downloaded PXDs give 3 runs each. The bootstrap
  resamples PXDs.

### 5.3 Primary figure and secondary analyses (decide nothing)

- **Primary figure:** predicted vs observed identified MS2 per test run, log–log, identity line, colour by stratum,
  shape by PXD; one panel for the two-bin estimator and one for summed probabilities (`pred_vs_obs.png/.pdf`).
- **Residual by instrument (D. Tabb):** within each stratum, the share of the variance of log2(predicted/observed)
  explained by instrument model, by serial number and by PXD (one-way ANOVA η²), with group counts. Descriptive
  only: a serial-specific calibration cannot transfer to an unseen instrument, so it is no pass criterion; with
  1–3 runs per PXD, serial and PXD are largely confounded. The development analysis of serial numbers on
  PXD000561/PXD001945 is done separately (output/tabb-pepxml/) and is not repeated here.
- P1–P3 for summed probabilities and the paired difference to two-bin; raw tag yield pooled without calibration;
  within-PXD ρ where a PXD has ≥ 3 runs; ρ of counts with the MS2-count ranking as comparator; leave-one-PXD-out
  ranges; endpoints by tier and widening level; the CompRef series; flagged timsTOF count mismatches; deposited
  rates where available.

## 6. Decision rule (fixed; no default changes in any case)

- **Tag yield linked to identification:** P1 passes pooled; ρ ≥ 0.50 in at least 3 of the 4 strata (all four
  conclusive), no conclusive stratum below 0.35; PS passes for PXD011069. Then the mzQC term request and the
  documentation may say that tag yield tracks the ID rate, citing the held-out ρ per stratum with its interval.
  Otherwise tag yield stays in the TSV as an ID-free count, with no claim about identifications. If fewer than 4
  strata are conclusive, the claim is not made.
- **Estimated identified MS2 in mzQC, per class:** P1, P2a–c, P3 and P4 all pass in that class's conclusive
  stratum. Then FASTag may export the count and fraction for runs of that class, with the calibration row (rates,
  Sage 0.14.7 at 1 % PSM FDR, sources, f_c) in the metric description, never as MS:1003251. Astral needs its own
  row, so the writer must tell Astral from timsTOF (an export-side change). A class that fails or is inconclusive
  gets no estimate (TSV column marked "not validated", or dropped: owner's choice after the result).
- No value is refitted on held-out data; a recalibrated estimator needs a new preregistered test on new data.

## 7. Gates (stop and report at each)

- **G1 freeze:** this document, manifest, exclusion list, scripts, Sage configs committed and pushed; hash above.
- **G2 development:** install FASTag v1.16.10; identity gate; convert and Sage-search the 300 development runs;
  frozen FASTag on them; FTMS/ITMS rates; MSFragger cross-check with its stop rule.
- **G3 calibration:** fetch (public PRIDE, checksums recorded) and header-check the calibration and interval runs;
  Sage and FASTag on them; `score_qcval.py calibrate`; commit `calibration-qcval.tsv` and the sum_p models.
- **G4 truth:** fetch and header-check test and series runs; Sage; commit the truth table and its sha256 before
  any FASTag run on them.
- **G5 score once:** FASTag on test and series runs; `score_qcval.py score`; `RESULT-qc-validation.md`.

Jobs run niced on claimed nodes; outputs under `/ceph/ibmi/abi/oliver/fastag-bench/qc-validation/`; nothing is
deleted (superseded files go to `.to-delete-2026-12-15-*`). The FASTag repository is not touched until the owner acts
on the result.

## 8. Cost (estimate)

Sage measured on PXD001945 runs on `data`: ~20 s wall, ~1,300–1,700 CPU-s, 5 GB peak.

| Item | Estimate |
|---|---|
| Development re-search | 300 runs (on the mirror; ~150 GB read): conversion ~3 s/run; Sage ≈ 110–150 CPU-h, ~1–2 h wall; FASTag minutes |
| New runs | 63 test (21 on the mirror) + 24 calibration/interval + 40 series; 106 to download |
| Download | ≈ 158 GB (Astral 73 GB, timsTOF 52 GB); 2.5–4 h at 11–19 MB/s |
| Sage on new runs | ≈ 0.4 CPU-h per Orbitrap/ion-trap run, more for timsTOF/Astral: ≈ 60–120 CPU-h, ~1–2 h wall |
| FASTag on new runs | < 5 CPU-h |
| Total | ≈ 200–300 CPU-h; ~4–6 h wall on one node; 2–3 working days with the gates |

## 9. Items put to the owner at the freeze (all resolved by Amendment 1)

- **OK-1 Touched mirror runs as test runs.** Using the mirror means using the runs already on it, which earlier
  FASTag surveys touched (species, alkylation, label, charge work; none in a preregistered test, a default-setting
  tree or the tag validator). Draft 2 dropped touched runs; this freeze keeps them on the mirror pass.
- **OK-2 Wider scope on the mirror and for Astral.** The mirror pass accepts W1 (fractionated) and W2
  (non-whole-lysate) projects in every stratum; S4 downloads widen to W2 because only 2 Astral projects qualify at
  W0.
- **OK-3 P3 at n ≈ 15.** Proposed: pass if coverage ≥ 0.80 and its Wilson 95 % interval contains 0.90 (instead of
  the 0.97 cap, which 15/15 fails).
- **OK-4 Per-stratum P1.** Proposed: per-stratum ρ descriptive; the tag-yield claim decided on the pooled P1 plus
  "no conclusive stratum below 0.20". Until the owner says otherwise, §6 stands as accepted.
