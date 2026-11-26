#!/usr/bin/env python3
"""Item 5 analysis of the FASTag runs (04_run_fastag.sh).
usage: 05_analyze.py <runs_dir> <db_dir> <pride_dir> <out_dir> [Emax=0.1]
Spectrum-level attribution from exact placements (both flanks agree) of tags with E <= Emax.
A spectrum's placements are pooled over all its tags; its class is decided by the set of
databases it places on (a spectrum on BRAOL and DAUCS counts as Brassica-compatible)."""
import sys, csv, os, re, glob, collections
runs, dbd, prd, out = sys.argv[1:5]; EMAX = float(sys.argv[5]) if len(sys.argv) > 5 else 0.1
os.makedirs(out, exist_ok=True)
csv.field_size_limit(10**9)
def fold(s): return s.replace('I', 'L')
def read_fa(fn):
    h=None; s=[]
    for l in open(fn):
        if l.startswith('>'):
            if h: yield h, ''.join(s)
            h=l[1:].strip(); s=[]
        else: s.append(l.strip())
    if h: yield h, ''.join(s)
# organism of each plant entry, group/genus of each fungal entry
ORG = {}
for h, s in read_fa(f'{dbd}/plant.fasta'):
    acc = h.split()[0]
    ORG[acc] = 'contam' if acc.startswith('contam_') else acc.rsplit('_', 1)[1]
BRAOL_SEQ = '#'.join(fold(s) for h, s in read_fa(f'{dbd}/plant.fasta') if h.split()[0].endswith('_BRAOL'))
FUNG = {}
for g in ('micro', 'outgrp'):
    for h, s in read_fa(f'{dbd}/{g}.fasta'):
        FUNG[h.split()[0]] = h.split()[1].split('=')[1]   # micro:Aureobasidium_pullulans
RES = {'micro': 51917115, 'outgrp': 47226573}
def pclass(prot):
    """database class of a recon protein accession"""
    if prot.startswith('shuffled_'):
        a = prot[9:]
        if a in FUNG: return FUNG[a].split(':')[0] + '_shuf', FUNG[a]
        return 'plant_shuf', ORG.get(a, '?')
    if prot in FUNG: return FUNG[prot].split(':')[0], FUNG[prot]
    return 'plant', ORG.get(prot, '?')
def load(n, step):
    E = {}; L = {}
    for r in csv.DictReader(open(f'{runs}/{n}.{step}.tags.tsv'), delimiter='\t'):
        k = (r['spectrum'], r['tag']); e = float(r['evalue'])
        if e < E.get(k, 1e99): E[k] = e
    P = collections.defaultdict(list)
    for r in csv.DictReader(open(f'{runs}/{n}.{step}.recon.tsv'), delimiter='\t'):
        if r['nterm_match'] != '1' or r['cterm_match'] != '1': continue
        e = E.get((r['spectrum'], r['tag']), 1e99)
        if e > EMAX: continue
        c, sub = pclass(r['protein'])
        P[r['spectrum']].append((c, sub, r['protein'], r['peptide'], e))
    return P
# Spectrum Mill peptides per TS sheet (PRIDE Sample_N order)
SM = {}
for i in range(1, 13):
    fn = f'{prd}/TS.{i}.tsv'
    if os.path.exists(fn):
        rows = list(csv.reader(open(fn), delimiter='\t'))[2:]
        SM[i] = {fold(r[16].upper()) for r in rows if len(r) > 16 and r[16]}
names = sorted(os.path.basename(f).split('.')[0] for f in glob.glob(f'{runs}/*.A.recon.tsv'))
sumA = []; sumB = []; overlap = []; daucs_rows = []; braot_rows = []; micro_rows = []
for idx, n in enumerate(names, 1):
    P = load(n, 'A')
    cnt = collections.Counter(); peps = collections.defaultdict(set)
    for sp, pl in P.items():
        cl = {c for c, *_ in pl}; orgs = {sub for c, sub, *_ in pl if c == 'plant'}
        if cl == {'plant_shuf'}:
            so = {sub for c, sub, *_ in pl}
            cnt['shuf'] += 1
            for o in so: cnt['shuf_' + o] += 1
            continue
        if 'plant' not in cl: continue
        if 'plant_shuf' in cl: cnt['target_and_shuf'] += 1
        if orgs & {'BRAOL', 'BRAOT'}:
            cnt['brassica'] += 1
            if 'DAUCS' in orgs: cnt['brassica_daucs_shared'] += 1
            if orgs & {'BRAOL'}: cnt['braol'] += 1
            if 'BRAOT' in orgs and 'BRAOL' not in orgs:
                cnt['braot_only'] += 1
                for c, sub, prot, pep, e in pl:
                    if sub == 'BRAOT': braot_rows.append((n, sp, prot, pep, f'{e:.3g}', 'in_BRAOL_seq' if fold(pep) in BRAOL_SEQ else 'absent_from_BRAOL'))
            for c, sub, prot, pep, e in pl:
                if sub in ('BRAOL', 'BRAOT'): peps['brassica'].add(fold(pep))
        elif orgs == {'DAUCS'}:
            cnt['daucs_only'] += 1
            for c, sub, prot, pep, e in pl:
                if c == 'plant': daucs_rows.append((n, sp, prot, pep, f'{e:.3g}'))
        elif orgs == {'contam'}: cnt['contam_only'] += 1
        elif 'contam' in orgs and 'DAUCS' in orgs: cnt['daucs_contam'] += 1
    tgt = cnt['brassica'] + cnt['daucs_only'] + cnt['contam_only'] + cnt['daucs_contam']
    sl = collections.Counter()
    for r in csv.reader((l for l in open(f'{runs}/{n}.A.shortlist.tsv') if not l.startswith('#')), delimiter='\t'):
        if r[0] == 'rank' or len(r) < 11 or r[10] != '1': continue
        sl[ORG.get(r[1], '?')] += 1
    sumA.append(dict(run=n, sample_assumed=f'Sample_{idx}', spectra_target=tgt, brassica=cnt['brassica'],
        brassica_share=f"{cnt['brassica']/max(tgt,1):.3f}", braol=cnt['braol'], braot_only=cnt['braot_only'],
        daucs_only=cnt['daucs_only'], brassica_daucs_shared=cnt['brassica_daucs_shared'],
        contam_only=cnt['contam_only'], shuffled_only=cnt['shuf'], shuf_BRAOL=cnt['shuf_BRAOL'],
        shuf_BRAOT=cnt['shuf_BRAOT'], shuf_DAUCS=cnt['shuf_DAUCS'],
        shortlist_kept_BRAOL=sl['BRAOL'], shortlist_kept_BRAOT=sl['BRAOT'], shortlist_kept_DAUCS=sl['DAUCS'],
        shortlist_kept_contam=sl['contam'], fastag_brassica_peptides=len(peps['brassica'])))
    overlap.append([n] + [len(peps['brassica'] & SM[i]) for i in sorted(SM)])
    # microbiome run
    PB = load(n, 'B')
    good = set()
    for r in csv.DictReader(open(f'{runs}/{n}.A.tags.census.tsv'), delimiter='\t'):
        if r['best_evalue'] and float(r['best_evalue']) <= 0.01: good.add(r['spectrum'])
    cb = collections.Counter(); gen = collections.Counter()
    for sp in good:
        pl = PB.get(sp, [])
        cl = {c for c, *_ in pl}
        if 'plant' in cl: cb['plant'] += 1; continue
        if not cl: cb['unplaced'] += 1; continue
        if 'plant_shuf' in cl: cl.discard('plant_shuf')
        key = '+'.join(sorted(cl)) or 'other'
        cb[key] += 1
        if cl == {'micro'}:
            for g in {sub.split(':')[1] for c, sub, *_ in pl}: gen[g] += 1
            for c, sub, prot, pep, e in pl: micro_rows.append((n, sp, sub, prot, pep, f'{e:.3g}'))
    unexpl = len(good) - cb['plant']
    sumB.append(dict(run=n, good_spectra_E001=len(good), placed_plant=cb['plant'], unexplained=unexpl,
        unexplained_unplaced=cb['unplaced'], micro_only=cb['micro'], micro_shuf_only=cb['micro_shuf'],
        outgrp_only=cb['outgrp'], outgrp_shuf_only=cb['outgrp_shuf'],
        micro_and_outgrp=cb['micro+outgrp'], other_mixed=sum(v for k, v in cb.items() if '+' in k and k != 'micro+outgrp'),
        micro_genera=';'.join(f'{g}:{v}' for g, v in gen.most_common())))
def wt(fn, rows, header=None):
    with open(f'{out}/{fn}', 'w') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        if rows and isinstance(rows[0], dict):
            w.writerow(rows[0].keys()); [w.writerow(r.values()) for r in rows]
        else:
            if header: w.writerow(header)
            w.writerows(rows)
wt('organism_per_run.tsv', sumA); wt('microbiome_per_run.tsv', sumB)
wt('daucs_only_placements.tsv', daucs_rows, ['run', 'spectrum', 'protein', 'peptide', 'evalue'])
wt('braot_only_placements.tsv', braot_rows, ['run', 'spectrum', 'protein', 'peptide', 'evalue', 'peptide_in_BRAOL'])
wt('microbiome_only_placements.tsv', micro_rows, ['run', 'spectrum', 'group', 'protein', 'peptide', 'evalue'])
wt('overlap_fastag_vs_spectrummill.tsv', overlap, ['run'] + [f'SM_Sample_{i}' for i in sorted(SM)])
print('Emax', EMAX)
for f in ('organism_per_run.tsv', 'microbiome_per_run.tsv', 'overlap_fastag_vs_spectrummill.tsv'):
    print('==', f); print(open(f'{out}/{f}').read())
