"""Label / reporter-kit detection vs truth (new evaluator; the label-discovery scripts evaluated the
-label_discovery_out report, which FASTag removed in 1.14, so they cannot be reused on 1.16 outputs).

Per run: FASTag -label_out label_call (label, basis, status), isobaric tag-end shares, and -qc_out
reporter_kit / reporter_compatible_kits, against the truth table `evaluate.truth` (TSV: run, label, source;
labels TMT6 TMT10 TMT11 TMTpro16 TMTpro18 iTRAQ4 iTRAQ8 SILAC label-free).
Scores: label_ok = label_call's family equals the truth family (TMT, TMTpro, iTRAQ4; iTRAQ8 has no label_out
mass of its own: its 304.2054 Da sits 1.7 mDa from TMTpro, so it is scored n/a), kit_ok = reporter_kit equals the
truth kit. Writes calls.tsv (per run) and confusion.tsv (truth x label_call, truth x reporter_kit).
"""
import collections, csv, os
from _labelreport import report, v, write

FAMILY = {"TMT6": "TMT", "TMT10": "TMT", "TMT11": "TMT", "TMTpro16": "TMTpro", "TMTpro18": "TMTpro",
          "iTRAQ4": "iTRAQ4", "iTRAQ8": None, "SILAC": "SILAC", "label-free": "label-free"}
KIT = {"TMT6": "tmt6plex", "TMT10": "tmt10plex", "TMT11": "tmt11plex", "TMTpro16": "tmt16plex", "TMTpro18": "tmt18plex",
       "iTRAQ4": "itraq4plex", "iTRAQ8": "itraq8plex", "SILAC": "none", "label-free": "none"}


def evaluate(tasks, bm, ev, out, here):
    truth = {}
    for r in csv.reader(open(os.path.join(here, "benchmarks", ev["truth"])), delimiter="\t"):
        if r and not r[0].startswith("#") and r[0] != "run":
            truth[r[0]] = r[1]
    rows = []
    for t in sorted(tasks, key=lambda t: t["stem"]):
        lab = report(os.path.join(t["out"], "label.tsv")); qc = report(os.path.join(t["out"], "qc.tsv"))
        tl = truth.get(t["stem"], "unknown"); call = v(lab, "label_call", "label"); kit = v(qc, "qc", "reporter_kit")
        fam = FAMILY.get(tl)
        rows.append(dict(run=t["stem"], truth=tl, label_call=call, call_status=v(lab, "label_call", "status"),
                         basis=v(lab, "label_call", "basis"), silac=v(lab, "label_call", "silac"),
                         TMT_share=v(lab, "nlabel", "TMT.share"), TMTpro_share=v(lab, "nlabel", "TMTpro.share"),
                         iTRAQ4_share=v(lab, "nlabel", "iTRAQ4.share"), reporter_kit=kit,
                         compatible_kits=v(qc, "qc", "reporter_compatible_kits"),
                         label_ok="n/a" if fam is None or tl == "unknown" else str(call == fam),
                         kit_ok="n/a" if tl == "unknown" else str(kit == KIT.get(tl))))
    cols = list(rows[0]) if rows else ["run"]
    write(os.path.join(out, "calls.tsv"), cols, rows)
    conf = collections.Counter((r["truth"], "label_call", r["label_call"]) for r in rows)
    conf.update((r["truth"], "reporter_kit", r["reporter_kit"]) for r in rows)
    write(os.path.join(out, "confusion.tsv"), ["truth", "report", "call", "runs"],
          [dict(truth=a, report=b, call=c, runs=n) for (a, b, c), n in sorted(conf.items())])
