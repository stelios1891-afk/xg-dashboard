# -*- coding: utf-8 -*-
"""el_neutral_all_test.py — ΕΥΡΩΛΙΓΚΑ: ΟΛΑ τα ματς εκτος κανονικης εδρας, ιστορικα (E2017-E2026), μαζι (16/12/2026, Στελιος).
ΠΩΣ ΜΕΤΡΑΜΕ (το βασικο προβλημα: τα ουδετερα ειναι λιγα, και η διαφορα σκορ εξαρταται κυριως απο το ποιος ειναι καλυτερος):
  1) ΚΑΘΕ ομαδα παιρνει μια «δυναμη» ανα σεζον, που βγαινει απο ΟΛΑ τα ματς της σεζον (~34-40 ανα ομαδα).
  2) Διαφορα σκορ καθε ματς = δυναμη γηπεδουχου − δυναμη φιλοξενουμενου + πλεονεκτημα του ΤΥΠΟΥ γηπεδου.
  3) Ελαχιστα τετραγωνα σε ολα τα ~3.000 ματς μαζι → ενας αριθμος (± σφαλμα) για καθε τυπο γηπεδου.
  Ετσι ενα ουδετερο ματς Ρεαλ-Χαποελ δεν «μετραει» οτι κερδισε η Ρεαλ (ηταν καλυτερη)· μετραει μονο ποσο ΠΑΡΑΠΑΝΩ/ΛΙΓΟΤΕΡΟ απο το αναμενομενο.
ΤΥΠΟΙ ΓΗΠΕΔΟΥ (απο την αποσταση του γηπεδου απο την ΠΡΑΓΜΑΤΙΚΗ πολη της ομαδας, ορια 300 χλμ):
  Κ   κανονικη εδρα (≤300 χλμ)
  Κ0  κανονικη εδρα 2020-21 (κεκλεισμενων θυρων λογω COVID) — αναφορα «εδρα χωρις κοσμο»
  Σ   ΣΤΑΘΕΡΗ ξενη εδρα (>300 χλμ, η ομαδα επαιξε ≥5 εντος της σεζον εκτος πολης — σε οποιο γηπεδο: π.χ. Μακαμπι Βελιγραδι/Λεμεσος, Χαποελ Σοφια, Ντουμπαι Σεραγεβο)
  Π   ΠΕΡΙΣΤΑΣΙΑΚΟ ουδετερο (>300 χλμ, <5 ματς εκει: π.χ. Φενερ στο Μοναχο/Κaunas με ισραηλινες)
  FF  Final Four (ο «γηπεδουχος» οριζεται τυχαια → αναμενομενο 0 = ΕΛΕΓΧΟΣ οτι η μεθοδος δουλευει)
  FFτ Final Four με ομαδα στην πολη της (≤50 χλμ, Ολυμπιακος στην Αθηνα 2026): +1 αν ειναι γηπεδουχος, −1 αν φιλοξενουμενος
ΠΡΑΓΜΑΤΙΚΗ ΠΟΛΗ: το πιο συχνο γηπεδο της ομαδας σε ολες τις σεζον (εκτος FF)· ρητα: Μακαμπι/Χαποελ = Τελ Αβιβ, Ντουμπαι = Ντουμπαι,
  Παρι = Παρισι, Μπεσικτας = Κωνσταντινουπολη. Λεμεσος (λειπει απο τον πινακα) μπαινει εδω: 34.68, 33.04.
ΑΓΟΡΑ: ιδια εξισωση με το κλεισιμο Pinnacle (υπαρχει μονο E2023-26) → ποσο δινει η αγορα σε καθε τυπο.
Τιποτα δεν αλλαζει στο live."""
import json, collections, math, os
import numpy as np, pandas as pd
ROOT = r'C:\Users\steli\My Drive\Betting Model'; os.chdir(ROOT)
import el_travel as T
T.CITY['SPYROS KYPRIANOU ATHLETIC CENTER'] = (34.68, 33.04)
out = []
def P(s=''): print(s, flush=True); out.append(str(s))
S = json.load(open('el_sched.json', encoding='utf-8'))
SEAS = sorted(S)
cnt = collections.defaultdict(collections.Counter)
for s in SEAS:
    for x in S[s]:
        if x['phase'] != 'FF': cnt[x['hcode']][x['vname']] += 1
HOME = {k: T.ll(v.most_common(1)[0][0]) for k, v in cnt.items()}
HOME.update({'TEL': (32.05, 34.79), 'HTA': (32.05, 34.79), 'DUB': (25.21, 55.27), 'BES': (41.04, 29.00), 'PRS': (48.89, 2.36)})
rows = []; nomiss = collections.Counter()
for s in SEAS:
    away_n = collections.Counter(x['hcode'] for x in S[s] if x['phase'] != 'FF' and T.ll(x['vname']) and HOME.get(x['hcode']) and T.km(HOME[x['hcode']], T.ll(x['vname'])) > 300)
    for x in S[s]:
        if not x.get('played') or x.get('hs') is None: continue
        h, a, v = x['hcode'], x['acode'], T.ll(x['vname'])
        if v is None or HOME.get(h) is None: nomiss[x['vname']] += 1; continue
        dh = T.km(HOME[h], v); da = T.km(HOME[a], v) if HOME.get(a) else 9999
        loc = 0
        if x['phase'] == 'FF':
            cat = 'FF'
            if dh <= 50: cat, loc = 'FFτ', 1
            elif da <= 50: cat, loc = 'FFτ', -1
        elif dh <= 300: cat = 'Κ0' if s == 'E2020' else 'Κ'
        else: cat = 'Σ' if away_n[h] >= 5 else 'Π'
        rows.append(dict(season=s, code=x['code'], key=f"{s}_{x['code']}", h=h, a=a, v=x['vname'], cat=cat, loc=loc, dh=round(dh), act=x['hs'] - x['as_']))
D = pd.DataFrame(rows)
if nomiss: P(f'χωρις συντεταγμενες (εξω): {dict(nomiss)}')
MP = pd.read_csv('el_model_preds.csv')[['key', 'm_mkt']]; D = D.merge(MP, on='key', how='left')
cl = {}
for ln in open('el_pin_hist.jsonl', encoding='utf-8'):
    r = json.loads(ln); sp = r.get('sp') or {}
    if r['t'][:16] > r['start'][:16].replace('Z', ''): continue
    if sp.get('line') is not None: cl[r['code']] = -float(sp['line'])
m26 = D.season == 'E2026'; D.loc[m26, 'm_mkt'] = [cl.get(c, np.nan) for c in D.loc[m26, 'code']]
CATS = ['Κ', 'Κ0', 'Σ', 'Π', 'FF', 'FFτ']
P(f'ματς: {len(D)} (E2017-E2026) · ' + ' · '.join(f'{c} {int((D.cat == c).sum())}' for c in CATS))
P(''); P('ΛΙΣΤΑ μη κανονικων (Σ ανα ομαδα/σεζον/γηπεδο · Π και FF ενα-ενα):')
for (s, h, v), g in D[D.cat == 'Σ'].groupby(['season', 'h', 'v']): P(f'  Σ  {s} {h} @ {v.title()} ({g.dh.iloc[0]} χλμ απο το σπιτι): {len(g)} ματς · διαφορες ' + ' '.join(f'{a:+d}' for a in g.act))
for r in D[D.cat == 'Π'].itertuples(): P(f'  Π  {r.season} {r.h}-{r.a} @ {r.v.title()} ({r.dh} χλμ) {r.act:+d}')
for r in D[D.cat.isin(['FF', 'FFτ'])].itertuples(): P(f'  {r.cat:3s} {r.season} {r.h}-{r.a} @ {r.v.title()} {r.act:+d}' + (f' (τοπικη: {"γηπ" if r.loc == 1 else "φιλ"})' if r.cat == 'FFτ' else ''))
def fit(y, mask):
    d = D[mask].reset_index(drop=True)
    teams = sorted({(r.season, t) for r in d.itertuples() for t in (r.h, r.a)}); ix = {t: i for i, t in enumerate(teams)}; nT = len(teams)
    cats = [c for c in CATS if (d.cat == c).any()]
    X = np.zeros((len(d), nT + len(cats)))
    for i, r in enumerate(d.itertuples()):
        X[i, ix[(r.season, r.h)]] += 1; X[i, ix[(r.season, r.a)]] -= 1
        X[i, nT + cats.index(r.cat)] = r.loc if r.cat == 'FFτ' else 1
    R = np.eye(X.shape[1]) * 1e-3; R[nT:, nT:] = 0
    yy = d[y].values.astype(float); A = np.linalg.inv(X.T @ X + R); b = A @ X.T @ yy; e = yy - X @ b
    se = np.sqrt(np.diag(A) * (e @ e) / (len(yy) - X.shape[1]))
    return {c: (b[nT + j], se[nT + j], int((d.cat == c).sum())) for j, c in enumerate(cats)}
P(''); P('################ ΠΛΕΟΝΕΚΤΗΜΑ ΓΗΠΕΔΟΥΧΟΥ ανα τυπο γηπεδου (ποντοι, μετα τη δυναμη των ομαδων ανα σεζον) ################')
NM = {'Κ': 'κανονικη εδρα', 'Κ0': 'κανονικη, χωρις κοσμο 2020-21', 'Σ': 'ΣΤΑΘΕΡΗ ξενη εδρα', 'Π': 'περιστασιακο ουδετερο', 'FF': 'Final Four (ελεγχος, αναμ. 0)', 'FFτ': 'Final Four, ομαδα στην πολη της'}
mk = D.m_mkt.notna()
RES = {}
for lab, y, m in (('ΑΠΟΤΕΛΕΣΜΑΤΑ E2017-26', 'act', D.act.notna()), ('ΑΠΟΤΕΛΕΣΜΑΤΑ E2023-26 (ιδια ματς με αγορα)', 'act', mk), ('ΑΓΟΡΑ (κλεισιμο) E2023-26', 'm_mkt', mk)):
    RES[lab] = fit(y, m); P(f'  -- {lab} --')
    for c, (b, se, n) in RES[lab].items(): P(f'     {NM[c]:34s} {n:5d} ματς · {b:+5.2f} ± {se:.2f}')
P(''); P('  ΣΤΑΘΕΡΗ ξενη εδρα ανα ομαδα (αποτελεσματα, ολες οι σεζον· οι υπολοιπες κατηγοριες μενουν ιδιες):')
for h in sorted(D[D.cat == 'Σ'].h.unique()):
    D['cat_bak'] = D.cat; D.loc[(D.cat == 'Σ') & (D.h != h), 'cat'] = 'Π'
    r = fit('act', D.act.notna())['Σ']; D['cat'] = D.cat_bak
    P(f'     {h}: {r[2]} ματς · {r[0]:+.2f} ± {r[1]:.2f}')
P(''); P('  τελικο − κλεισιμο (υπερ γηπεδουχου), E2023-26:')
def tt(x): return x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if len(x) > 2 else float('nan')
for c in CATS:
    x = (D.act - D.m_mkt)[mk & (D.cat == c)]
    if c == 'FFτ': x = x * D.loc[x.index, 'loc']
    if len(x): P(f'     {NM[c]:34s} {len(x):4d} ματς · {x.mean():+.2f} (t {tt(x):+.1f}) · καλυψη {(x > 0).mean() * 100:.0f}%')
open('el_neutral_all_test_out.txt', 'w', encoding='utf-8').write('\n'.join(out))
