"""Headline table of KUSTER-PXD000865-v2.md from results/kuster-tables-v2 (tagyield_table.py outputs).

    python3 -I report_v2.py TABLES_DIR > headline.md

One column per set: <set>.table.tsv (metric, value) and <set>.psmcount.tsv (two-bin estimate, fixed rates).
"""
import csv, os, sys

SETS = [("ftms-labelfree", "FTMS label-free"), ("ftms-chymo", "FTMS Chymo"), ("ftms-lysc", "FTMS LysC"),
        ("ftms-itraq", "FTMS iTRAQ"), ("ftms-silac3", "FTMS SILAC3"), ("ftms-tmt", "FTMS TMT (186)"),
        ("ftms-tmt-labelled", "FTMS TMT, labelled (176)"), ("itms-itraq", "ITMS iTRAQ"),
        ("itms-labelfree", "ITMS label-free"), ("orbi-all", "Orbitrap all (1,055)")]


def table(d, s):
    p = os.path.join(d, s + ".table.tsv")
    return {r["metric"]: r["value"] for r in csv.DictReader(open(p), delimiter="\t")} if os.path.exists(p) else None


def psm(d, s):
    p = os.path.join(d, s + ".psmcount.tsv")
    return {r["rates"]: r for r in csv.DictReader(open(p), delimiter="\t")} if os.path.exists(p) else {}


def f(x, k=1, pct=False):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "–"
    return f"{100 * v:.{k}f} %" if pct else f"{v:.{k}f}"


def main():
    d = sys.argv[1]
    cols = [(s, n, table(d, s), psm(d, s)) for s, n in SETS]
    cols = [c for c in cols if c[2]]
    rows = []
    def row(name, fn):
        rows.append("| " + name + " | " + " | ".join(fn(t, p) for _, _, t, p in cols) + " |")
    print("| | " + " | ".join(n for _, n, _, _ in cols) + " |")
    print("|---|" + "---|" * len(cols))
    row("RAWs / MS2", lambda t, p: f"{int(float(t['runs'])):,} / {float(t['ms2']) / 1e6:.2f} M")
    row("Identified share of MS2", lambda t, p: f(t["identified_share"], pct=True))
    row("Tagged share of MS2", lambda t, p: f(t["tagged_share"], pct=True))
    row("P(id \\| tagged) / P(id \\| not tagged)", lambda t, p: f"{f(t['p_id_tagged'], 3)} / {f(t['p_id_untagged'], 3)}")
    row("Odds ratio", lambda t, p: f(t["odds_ratio"], 1))
    def ag(t, N):
        a = t.get(f"agree_all_N{N}"); c = t.get(f"chance_all_N{N}")
        return f"{f(a, pct=True)} ({f(c, pct=True)})"
    row("Best tag in peptide (chance)", lambda t, p: ag(t, 1))
    row("Any of best 5 (chance)", lambda t, p: ag(t, 5))
    row("Any of best 25 (chance)", lambda t, p: ag(t, 25))
    row("AUC −log10 best E, pooled (run median)",
        lambda t, p: f"{f(t['auc_neg_log_best_e_pooled'], 3)} ({f(t['auc_neg_log_best_e_run_median'], 3)})")
    row("Spearman tag yield vs identified / vs ID rate",
        lambda t, p: f"{f(t['spearman_tagyield_vs_identified'], 2)} / {f(t['spearman_tagyield_vs_idrate'], 2)}")
    for r, nm in (("pandey", "Pandey"), ("cptac", "CPTAC")):
        row(f"Two-bin, {nm} rates: median abs. error / total / ρ rate",
            lambda t, p, r=r: (f"{f(p[r]['median_abs_rel_err'], 1, True)} / {float(p[r]['total_rel_err']) * 100:+.0f} % / "
                               f"{f(p[r]['spearman_rate'], 2)}") if r in p else "–")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
