# FASTag bench harness

[Reproducing the reference identifications and testing locally](PUBLICATION.md)

Stateless, distributed FASTag benchmarks. Python 3.8+ standard library plus PyYAML. One CLI:

```
python3 -I bench.py [--config config.yaml] plan|run|status|evaluate BENCH [--backend NAME]
```

Deployed copy (what the workers execute): `/ceph/ibmi/abi/oliver/fastag-bench/code/`. Run the CLI on an
IBMI node (it needs the Ceph manifests); the ssh backend starts workers from there.

## Model

- **Task** = (data set, input file, input checksum, FASTag version, parameter set, post steps). Its output
  folder is `<tasks>/<id>`, where `id` = first 20 hex of sha256 over exactly these fields (`task_id()`).
- **Worker** (`bench.py worker PLAN --shard K --of N`, or `--index I` for Slurm arrays): for each task of
  its static shard, skip it if `<tasks>/<id>` exists; otherwise stage the input from Ceph to node-local
  scratch, run FASTag with outputs in scratch, write `record.json` (command, FASTag version + release
  sha256, exit code, wall time, user/sys time, peak RSS of that process, host, backend, threads, stage
  time), copy to `<tasks>/.part-<id>.<host>.<pid>` and `rename()` it to `<tasks>/<id>`. A failed FASTag
  run writes only `<tasks>/.failed/<id>.<host>.<pid>.json` and is retried on the next run. SIGTERM/INT/HUP
  kill FASTag and remove scratch and `.part`; leftovers of a SIGKILLed worker are removed by the next
  worker on that host (pid not alive). A rename that loses a race discards its copy.
- **Plan** = the task list, written content-addressed to `<root>/plans/<bench>-<hash>.json`. No coordinator:
  reruns, concurrent runs and crashed runs all converge on the same `<tasks>` tree.
- **FASTag** versions are installed on first use from the GitHub release tarball
  (`FASTag-<ver>-linux-x64.tar.gz`) into `<root>/fastag/<ver>/`, atomically; `VERSION.txt` records the
  `--version` line, URL and tarball sha256.
- **Evaluate** reads the finished task folders plus truth and writes
  `<results>/<bench>/<backend>-<hash>/` (hash over evaluator code, task ids and evaluator settings) via a
  temporary folder and rename. Result tables carry no timing; timing goes to `timing.tsv`.

## Inputs that are not plain files

- `zip_members` in a dataset YAML lists the stored members of a deposited archive (central directory read by
  HTTPS ranges); each becomes a manifest row with checksum `crc32:<hex>` and path `zip:raw/<archive>@<offset>`.
  A task stages only its member: by seek when the archive is mirrored, else by HTTPS byte ranges (resuming
  after drops), and checks the CRC-32 before the tool runs (`record.json` field `staged_via`).
- `{ref:FILE}` / `{harness:PATH}` in arm arguments stage a manifest file or use a repository file; both
  enter the task id with their checksum. `{dep}` is the output folder of the `after:` arm of the same run.
- `tool: sage` (or any entry in `config.yaml` `tools:`) runs another program as a task; its version line and
  binary sha256 go into `record.json`.

## Files

| Path | What |
|---|---|
| `bench.py` | the CLI, worker, backends |
| `config.yaml` | roots and backends |
| `datasets/<ACC>.yaml` | per data set: use case, which PRIDE files are fetched (`fetch` regexes; `SUBSET` is replaced by `subset`), file roles, external (non-PRIDE) inputs |
| `benchmarks/<name>.yaml` | data set, input selection, FASTag versions, parameter sets, post steps, evaluator |
| `evaluators/<name>.py` | `evaluate(tasks, bm, ev, out, here)`; `vendor/` holds the unmodified earlier scripts they call |
| `tools/survey.py` | mirror vs PRIDE file list (read-only) |
| `tools/fetch_plan.py` | missing files per data set, sizes, 3 TB / 8 TB stop rule, `pxd get --file-list` inputs |
| `tools/tabb_pepxml.py` | PSM tables (top hit, decoy flag, per-RAW q) from Dave Tabb's pepXML zip, read in place |
| `tools/tagyield_table.py` | SUMMARY.md rows of a tagyield_topn result (identified share, P(id \| tagged), top-N agreement, best-E AUC, Spearman over runs, runtime) and the two-bin PSM estimate with fixed rates; `--exclude` drops runs (mokapot env) |
| `tools/kuster/run.sh` | one timed whole-set run per step (t0/t1, CPU sampler), tasks root kept for `evaluate` |
| `tools/idprob.py` | identification probability from census features: per-feature AUC, held-out logistic and boosted models, calibration (numpy/pandas/sklearn: mokapot env) |
| `tools/manifest.py` | `manifests/<ACC>.tsv`: file, size, checksum (`md5:` PRIDE or `sha256:`), role, path, status |
| `tools/postfast/` | post-step speed-up: throughput driver (`run.sh`, pf-*/pb-* backends), `summary.py` (runs/h, identity vs the stored placement runs), `evalcheck.py` (two evaluator result folders identical) |

## Add a data set

1. Write `datasets/PXDnnnnnn.yaml` (copy one): `fetch` patterns, `roles` (first match wins: run, run-alt,
   raw-vendor, truth, metadata), optional `subset`, optional `external` (dir, glob, role, provenance).
2. On an IBMI node: `pxd refresh PXDnnnnnn`; `python3 -I code/tools/survey.py survey.tsv PXDnnnnnn`;
   `python3 -I code/tools/fetch_plan.py survey.tsv code/datasets fetch` (prints sizes, stops over the
   limits); `pxd get PXDnnnnnn --file-list fetch/PXDnnnnnn.fetch.txt` under `waitcheck.sh run`.
3. `python3 -I code/tools/manifest.py code/datasets manifests PXDnnnnnn`.

## Add a backend

Edit `config.yaml` only:

- another IBMI node: add `hostname: slots` under `backends.ibmi.hosts`, or a second ssh backend with
  its own `hosts`. Workers run under `waitcheck.sh run <host> <key>`, so they survive disconnects;
  `waitcheck.sh block|job <host> <key>` waits on them.
- another Slurm cluster: a `type: slurm` entry with `login`, `root` (shared file system there), `data`,
  `partition`, `cpus_per_task`, `threads`, `mem`, `time`, `max_parallel`, `setup`. `run` copies code,
  config and plan to `<root>` and submits one array element per task; inputs must be staged there first
  (`pxd stage ACC --files ... --to <login>:<data>/ACC`), using the mirror layout `<data>/<ACC>/raw/`.
- placement (ssh and local backends): `pin: numa` (numactl --cpunodebind/--membind, slot k on node k mod nodes),
  `physical` (one hardware thread per core, shared), `cores` (`threads` own physical cores per slot), `smt` (threads/2
  own cores with both siblings); `env: {...}` for the tool (e.g. OMP_PROC_BIND); `prefetch: true` stages the next
  input while a task runs. Recorded in record.json (`placement`), not in the task id. Measured in
  output/perf-exp/PLACEMENT.md (winner: `throughput-84x4`, the default of tagyield-census, tagyield-census-cptac and
  tagyield-psms via their `backend` key; tasks root tasks/, so `--backend ibmi` and the others still see the same tasks).
- `code`: the harness copy the workers run (default `<root>/code`), e.g. a development copy next to a running job.
- `type: local` runs `slots` workers on the current machine (smoke tests). Give it its own `tasks` root
  to compare results with another backend.

## Add a benchmark

Write `benchmarks/<name>.yaml`:

```yaml
dataset: PXD000561
inputs: {match: '\.raw$', role: run, order: size, limit: 20}     # or {list: inputs/x.tsv, column: file}
fastag: ['1.16.1']
params:                                     # name -> argument list; {input} {out} {threads} are filled in
  default: [-in, '{input}', -out, '{out}/tags.tsv', -qc_out, '{out}/qc.tsv', -threads, '{threads}']
post: {count_tags: tags.tsv, drop: [tags.tsv]}                    # optional reductions inside the task
# also: top_tags: {file: tags.tsv, n: 5, out: tags.top.tsv.gz} keeps the n best rows per spectrum, gzipped;
#       gzip: [tags.census.tsv] keeps a table gzipped
evaluate: {evaluator: qc}
backend: throughput-84x4                    # optional: the backend when no --backend is given (else default_backend)
```

Post steps run in the worker after the tool. `top_tags` streams the table as bytes (16 MB blocks, split at LF; a file
with a CR takes the earlier text-mode path), and both it and `gzip` write gzip level 1 with mtime 0 (`bench.GZ_LEVEL`;
backend key `gzip_level` overrides; recorded as `post_gzip_level` in record.json). The level is not part of the task id:
it changes only the compressed bytes, never the decompressed content, which is what every evaluator and identity check
reads (gzip headers carried mtimes before, so compressed bytes never compared). Level 9 took ~90 % of the step; the
step is ~6x faster now (output/perf-exp/PLACEMENT.md). FASTag's own `-max_tags 25` gives the same tag rows but changes
the census (n_found, n_reported, tag_cover, res_cover), qc.tsv and the census summary, so the harness filter stays.

Every combination of input x version x parameter set is a task. Changing any of them (or the input's
checksum) gives new task ids; nothing old is overwritten.

## Commands

```
bench.py plan qc-561 --backend ibmi          # task ids and state
bench.py run qc-561 --backend ibmi [--wait]  # start workers (ssh: under waitcheck.sh; local: foreground)
bench.py status qc-561 --backend ibmi [-v]
bench.py evaluate qc-561 --backend ibmi [--partial]
```

## Evaluation coverage (2026-11-26, evaluated on 1-2 run slices)

| Benchmark | Data set | Evaluator | Reused (vendor/, unmodified) | Truth |
|---|---|---|---|---|
| species-pilot | PXD046053 | species | pxd046053-species/collect.py | authors' genera (evaluate.py not wrapped yet) |
| qc-561, qc-561-spread | PXD000561 | qc | qc-full/collect.py | - (QC report) |
| lowres-001945, lowres-000865 | PXD001945, PXD000865 | lowres | lowres-benchmark/score_lowres_defaults.py, harness_score.py, analyzer_map.py, sage_def.py | Sage arm per run (mirror mzML) |
| blindmod-045734 | PXD045734 | blindmod | item1-dev/compare_open.py | MSFragger 4.4.1 open search (external) |
| ffpe-survey | PXD040281 | ffpe | item3-bruker/ffpe_aggregate.py, ffpe_stats.py, ffpe_tables.py | deposited conditions CSV (hypotheses, no pass/fail) |
| sciex-ident | PXD079630 | sciex | item6-sciex/analyze.py, census_ident.py | Sage closed arm (BoneDB t/d) + deposited Mascot mzid |
| broccoli | PXD069532 | broccoli | item5-broccoli/05_analyze.py, 00_xlsx2tsv.py | deposited Spectrum Mill TS.xlsx |
| meta-shortlist | PXD045390 | meta | item7-metaproteomics/score_heldout.py (dev mode, documented path substitution) | Sage full-DB arm vs Sage reduced arm (`after: fastag`) |
| labels-000001, labels-031575 | PXD000001, PXD031575 | labels (new) | - (label-discovery scripts score -label_discovery_out, removed in FASTag 1.14) | deposited metadata / MaxQuant zips (tools/truth_labels_031575.py) |
| silac-067551 | PXD067551 | silac (new) | - | deposited FragPipe protein tables (K8/R10 assignments) |
| tagyield-psms-pilot, tagyield-psms | PXD000561 | tagyield_psms (new) | - | Dave Tabb's MSFragger 4.4.1 pepXMLs (2205 runs; tools/tabb_pepxml.py: per-RAW target-decoy q on expect) |
| tagyield-census, tagyield-census-cptac | PXD000561, PXD001945 | tagyield_topn (new; top-N agreement + per-spectrum features; models: tools/idprob.py) | - | Tabb MSFragger pepXMLs (Pandey 2205 runs, CPTAC 1425 runs) |
| tagyield-kuster-pilot, -orbi, -itms (2026-12-04) | PXD000865 | tagyield_topn; table rows and out-of-sample two-bin estimate: tools/tagyield_table.py | - | Tabb MSFragger pepXMLs (Kuster label-free: 1055 Orbitrap-MS2, 25 ion-trap-MS2 runs; reported apart) |

Evaluators that need pandas set `evaluate.python` (the mokapot env); system python3 on the nodes has none.
Memory: a Sage BoneDB search takes ~400 GB; two in parallel on ibminode05 (1 TB) aborted one (rerun ok).
Give such arms a backend with one slot per node.

## Licence

BSD 3-Clause (`LICENSE`), the licence of OpenMS. The licence also covers earlier commits, including 4f13c1f, the commit archived with the FASTag paper.
