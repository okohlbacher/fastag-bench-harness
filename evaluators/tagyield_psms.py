"""STUB: tag yield vs PSMs per RAW (PXD000561/PXD000865), Dave Tabb's question.

Needs Dave's per-run pepXMLs as truth (not arrived as of 2026-11-26). When they do: register them as
`external` truth in datasets/PXD000561.yaml (dir, glob '*.pep.xml', provenance), then join per run
qc.tsv tag_yield (from the `qc` arm) with the number of PSMs at 1 % FDR per pepXML, and write
per_run.tsv (run, ms2, tag_yield, psms, psm_rate) plus a Spearman correlation in summary.txt.
"""


def evaluate(tasks, bm, ev, out, here):
    raise SystemExit("tagyield_psms: truth missing (Dave Tabb's pepXMLs have not arrived); evaluator is a stub")
