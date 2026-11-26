# FASTag bench harness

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
| `tools/manifest.py` | `manifests/<ACC>.tsv`: file, size, checksum (`md5:` PRIDE or `sha256:`), role, path, status |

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
evaluate: {evaluator: qc}
```

Every combination of input x version x parameter set is a task. Changing any of them (or the input's
checksum) gives new task ids; nothing old is overwritten.

## Commands

```
bench.py plan qc-561 --backend ibmi          # task ids and state
bench.py run qc-561 --backend ibmi [--wait]  # start workers (ssh: under waitcheck.sh; local: foreground)
bench.py status qc-561 --backend ibmi [-v]
bench.py evaluate qc-561 --backend ibmi [--partial]
```

## Evaluation coverage (2026-11-26)

| Data set | Use case | Evaluator here | Earlier script to wrap next | Missing |
|---|---|---|---|---|
| PXD046053 | Species workflow | `species` (wraps pxd046053-species/scripts/collect.py) | evaluate.py (custom index, needs the fgt index files) | - |
| PXD000561, PXD000865 | run QC | `qc` (wraps features-1.16/qc-full/collect.py) | - | tag yield vs PSMs per RAW: Dave Tabb's pepXMLs have not arrived |
| PXD001945 (+ PXD000865 ITMS) | low-res tagging | - | lowres-benchmark/scripts/score_lowres_defaults.py, harness_score.py | the Sage 0.14.7 truth search is not a harness task yet |
| PXD045734 | blind mod search | - | features-1.16/item1-dev/compare_open.py (MSFragger open search) | MSFragger truth as a task |
| PXD040281 | FFPE dda-PASEF | - | features-1.16/item3-bruker/scripts/ffpe_*.py | Bulk.zip members must be unpacked (or read per member) first |
| PXD079630 | SCIEX | - | features-1.16/item6-sciex/scripts/analyze.py (deposited mzid/Mascot) | - |
| PXD069532 | Agilent Q-TOF | - | features-1.16/item5-broccoli/scripts/05_analyze.py | - |
| PXD045390 | metaproteomics DB reduction | - | features-1.16/item7-metaproteomics/scripts/score_heldout.py, score_reduced.py | Sage reference searches as tasks |
| PXD031575, PXD000001, PXD067551 | label detection | - | label-discovery/eval/scripts/analyse.py, cls.py | PXD067551 (SILAC timsTOF) has no earlier evaluation; PXD031575 truth = deposited search zips, no script |
