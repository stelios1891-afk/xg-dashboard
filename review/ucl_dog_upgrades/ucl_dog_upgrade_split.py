# -*- coding: utf-8 -*-
"""review/ucl_dog_upgrades/ucl_dog_upgrade_split.py — 1/12/2026 (chat ελεγκτη, Στελιος «οκ τρεξτο»).

ΕΡΩΤΗΜΑ: τα αουτσαιντερ Champions League που ΠΡΩΤΟΕΜΦΑΝΙΖΟΝΤΑΙ με edge 4-10% και ΑΡΓΟΤΕΡΑ περνουν το 10% («αναβαθμισεις», απο 1/12 παιζονται
κανονικα) — περασαν το 10% επειδη (α) ΑΛΛΑΞΕ Η ΤΙΜΗ (η αγορα εφυγε κοντρα στο αουτσαιντερ) ή (β) ΑΛΛΑΞΕ ΤΟ ΜΟΝΤΕΛΟ (ανανεωση δυναμεων);
Και πως πηγε το καθε ειδος;

ΜΗΧΑΝΗ: ο καθαρος πινακας 5/11 (euro_clean_rules.py, ο κωδικας του εκτελειται αυτουσιος ως τους ορισμους, με τα ΑΠΟΘΗΚΕΥΜΕΝΑ αρχεια της 5/11):
  χαντικαπ = euro_m8_dump_0.6 (κοκκινες emps, 90′, Μ8 0.5, γ −0.47, κ 1.16, ισοπαλιες ×0.85), αουτσαιντερ με p_cover (οπως live), MARGIN 3%.
  Κατηγορια Α (FotMob και οι δυο), γραμμη ≥ +0.5, τιμη 1.70-2.10, Crown & SBOBET (καθε βιβλιο = μισο pick).
  Σημεια ελεγχου: 168/144/120/96/72/60/48/36/24/18/12/8/6/4/2 ωρες πριν τη σεντρα.
  «Τιμιος χρονος» οπως στο 5/11: >120ω το μοντελο ειναι οπως ηταν 7 μερες πριν, 96-120ω οπως 4 μερες πριν, ≤72ω οπως τη μερα του ματς.
  ⇒ το μοντελο στο τεστ εχει ΜΟΝΟ 3 καταστασεις· «αλλαξε το μοντελο» = το pick περασε ενα απο τα δυο συνορα (120→96ω, 96→72ω).
ΟΡΙΣΜΟΙ: πρωτη εμφανιση = πρωτο σημειο με edge ≥4%. Αναβαθμιση = πρωτη εμφανιση με edge <10% και αργοτερο σημειο με edge ≥10% (εκει παιζεται).
  Αιτια (αντιγεγονοτα): edge με ΝΕΟ μοντελο + ΠΑΛΙΑ τιμη ≥10% → «μοντελο» · edge με ΠΑΛΙΟ μοντελο + ΝΕΑ τιμη ≥10% → «αγορα» ·
  και τα δυο μονα τους ≥10% → «ειτε-ειτε» · κανενα μονο του → «μαζι».
ΜΕΤΡΗΣΕΙΣ: picks, ROI & μοναδες στην τιμη της αναβαθμισης, κινηση αγορας απο την πρωτη εμφανιση ως την αναβαθμιση και απο την αναβαθμιση ως το
  κλεισιμο (γκολ δικαιης γραμμης, + = προς το αουτσαιντερ μας), ανα σεζον. Νεα μορφη 2024-26 και 4 σεζον 2022-26.
ΚΡΙΤΗΡΙΟ: κανενα — περιγραφικο τεστ (το δειγμα ειναι ~20-30 picks· δειχνει μονο κατι χτυπητο).
Τρεχει απο τη ριζα του repo:  python review/ucl_dog_upgrades/ucl_dog_upgrade_split.py > review/ucl_dog_upgrades/ucl_dog_upgrade_split_out.txt
"""
import sys, os
sys.path.insert(0, os.getcwd())
import numpy as np, pandas as pd

SRC = open('euro_clean_rules.py', encoding='utf-8').read()
CUT = '# ---------- ΧΑΝΤΙΚΑΠ LIVE'
assert SRC.count(CUT) == 1
g = {'__name__': 'cr'}
_out = sys.stdout
try:
    exec(compile(SRC[:SRC.index(CUT)], 'euro_clean_rules.py', 'exec'), g)
finally:
    sys.stdout = _out
sys.stdout.reconfigure(encoding='utf-8')
P6, GD, MIDS, SEA, COMP, FM = g['P6'], g['GD'], g['MIDS'], g['SEA'], g['COMP'], g['FM']
snap, sdist, edge, fair, picks = g['snap'], g['sdist'], g['edge'], g['fair'], g['picks']
R4, R7, H_UCL, NEW, SEAS = g['R4'], g['R7'], g['H_UCL'], g['NEW'], g['SEAS']
LL = P6['INS']
UCLA = (COMP == 'ChampionsLeague') & FM


def lam(i, h):
    lh, la = LL[0][i], LL[1][i]
    if h > 120: return lh * R7[0][i], la * R7[1][i], 'πριν 7μ'
    if h >= 96: return lh * R4[0][i], la * R4[1][i], 'πριν 4μ'
    return lh, la, 'μερα ματς'


def e_of(i, h_model, side, ln, o):
    lh, la, _ = lam(i, h_model)
    pw, pp = picks.p_cover(sdist(lh, la), side, ln)
    return edge(pw, pp, o)


rows = []
for i in np.where(UCLA)[0]:
    mid = MIDS[i]
    for bk in ('Crown', 'SBOBET'):
        cl = snap(mid, bk, 0)
        for side in (1, -1):
            q = []
            for h in H_UCL:
                s = snap(mid, bk, h)
                if not s: continue
                L, oh, oa = s; ln = L if side == 1 else -L; o = oh if side == 1 else oa
                if ln < 0.5 or not (1.70 <= o <= 2.10): continue
                q.append(dict(h=h, L=L, oh=oh, oa=oa, ln=ln, o=o, e=e_of(i, h, side, ln, o)))
            first = next((x for x in q if x['e'] >= .04), None)
            if first is None: continue
            base = dict(i=i, bk=bk, side=side, sea=SEA[i], h0=first['h'], e0=first['e'])
            if first['e'] >= .10:
                rows.append(dict(base, kind='πρωτη εμφανιση ≥10%', h1=first['h'], e1=first['e'], pnl=picks.settle(float(GD[i]), side, first['ln'], first['o']),
                                 mv01=np.nan, clv=side * (fair(cl[0], cl[1], cl[2]) - fair(first['L'], first['oh'], first['oa'])) if cl else np.nan, why=''))
                continue
            up = next((x for x in q if x['h'] < first['h'] and x['e'] >= .10), None)
            if up is None:
                rows.append(dict(base, kind='4-10% που ΔΕΝ περασε ποτε το 10%', h1=first['h'], e1=first['e'], pnl=picks.settle(float(GD[i]), side, first['ln'], first['o']),
                                 mv01=np.nan, clv=side * (fair(cl[0], cl[1], cl[2]) - fair(first['L'], first['oh'], first['oa'])) if cl else np.nan, why=''))
                continue
            em = e_of(i, up['h'], side, first['ln'], first['o'])        # νεο μοντελο, παλια τιμη
            ek = e_of(i, first['h'], side, up['ln'], up['o'])           # παλιο μοντελο, νεα τιμη
            why = 'ειτε-ειτε' if (em >= .10 and ek >= .10) else ('μοντελο' if em >= .10 else ('αγορα' if ek >= .10 else 'μαζι'))
            rows.append(dict(base, kind='ΑΝΑΒΑΘΜΙΣΗ', h1=up['h'], e1=up['e'], pnl=picks.settle(float(GD[i]), side, up['ln'], up['o']),
                             mv01=side * (fair(up['L'], up['oh'], up['oa']) - fair(first['L'], first['oh'], first['oa'])),
                             clv=side * (fair(cl[0], cl[1], cl[2]) - fair(up['L'], up['oh'], up['oa'])) if cl else np.nan, why=why,
                             pnl0=picks.settle(float(GD[i]), side, first['ln'], first['o']), m0=lam(i, first['h'])[2], m1=lam(i, up['h'])[2],
                             em=em, ek=ek, mid=mid))
Z = pd.DataFrame(rows)


def line(z):
    if not len(z): return '   0 picks'
    se = 100 * z.groupby('i').pnl.mean().std() / np.sqrt(max(z.i.nunique(), 1)) if z.i.nunique() > 1 else float('nan')
    per = ' '.join(f"{s[2:]}:{100 * z[z.sea == s].pnl.mean():+.0f}%({len(z[z.sea == s]) / 2:.1f})" for s in SEAS if (z.sea == s).any())
    mv = f" · κινηση αγορας πρωτη εμφανιση→αναβαθμιση {z.mv01.mean():+.3f} γκολ" if z.mv01.notna().any() else ''
    return (f"{len(z) / 2:5.1f} picks ({z.i.nunique()} ματς) · ROI {100 * z.pnl.mean():+6.1f}% · {z.pnl.sum() / 2:+5.1f} μοναδες · ±{se:4.1f} (τυπικο σφαλμα ROI) │ {per}"
            f"{mv} · κινηση μετα ως το κλεισιμο {z.clv.mean():+.3f} γκολ")


print('ΤΕΣΤ: αναβαθμισεις αουτσαιντερ Champions League (πρωτη εμφανιση 4-10% → αργοτερα ≥10%) — απο τιμη ή απο μοντελο;')
print('Μηχανη καθαρου πινακα 5/11 (αποθηκευμενα αρχεια) · κατηγορια Α · Crown & SBOBET (καθε βιβλιο μισο pick) · ROI στην τιμη που παιζεται το pick ·')
print('κινηση αγορας σε γκολ δικαιης γραμμης (+ = προς το αουτσαιντερ μας, − = η αγορα εφυγε κοντρα του).')
for lab, pool in (('ΝΕΑ ΜΟΡΦΗ 2024-26', Z[Z.sea.isin(NEW)]), ('4 ΣΕΖΟΝ 2022-26', Z)):
    print('\n' + '=' * 140 + f'\n{lab}')
    for k in ('πρωτη εμφανιση ≥10%', 'ΑΝΑΒΑΘΜΙΣΗ', '4-10% που ΔΕΝ περασε ποτε το 10%'):
        print(f'  {k:34s} {line(pool[pool.kind == k])}')
    U = pool[pool.kind == 'ΑΝΑΒΑΘΜΙΣΗ']
    both = pool[pool.kind.isin(['πρωτη εμφανιση ≥10%', 'ΑΝΑΒΑΘΜΙΣΗ'])]
    print(f"  {'κανονας live απο 1/12 (τα δυο πρωτα μαζι)':34s} {line(both)}")
    if len(U):
        print(f"  οι αναβαθμισεις αν παιζονταν στην τιμη της ΠΡΩΤΗΣ εμφανισης: ROI {100 * U.pnl0.mean():+.1f}% · {U.pnl0.sum() / 2:+.1f} μοναδες")
        print('  ΑΙΤΙΑ της αναβαθμισης:')
        for w, d in (('αγορα', 'μονο η αλλαγη τιμης αρκουσε'), ('μοντελο', 'μονο η αλλαγη μοντελου αρκουσε'), ('ειτε-ειτε', 'το καθενα μονο του αρκουσε'), ('μαζι', 'χρειαστηκαν και τα δυο')):
            print(f"     {w:10s} ({d:32s}) {line(U[U.why == w])}")
        print('  ΠΟΤΕ εγινε η αναβαθμιση (ωρες πριν τη σεντρα): ' + ' · '.join(f"{int(h)}ω: {n / 2:.1f}" for h, n in U.h1.value_counts().sort_index(ascending=False).items()))
        print('  κατασταση μοντελου στην πρωτη εμφανιση → στην αναβαθμιση: ' + ' · '.join(f"{a}→{b}: {n / 2:.1f}" for (a, b), n in U.groupby(['m0', 'm1']).size().items()))
        ag = U[U.mv01 <= -0.10]; pr = U[U.mv01 > -0.10]
        print(f"  αγορα εφυγε κοντρα ≥0.10 γκολ ως την αναβαθμιση: {line(ag)}")
        print(f"  αγορα σταθερη ή προς εμας (> −0.10 γκολ):          {line(pr)}")
        ag4 = U[U.mv01 <= -0.25]
        print(f"  αγορα εφυγε κοντρα ≥0.25 γκολ:                     {line(ag4)}")
