# -*- coding: utf-8 -*-
"""el_exile_home_test.py — ΕΥΡΩΛΙΓΚΑ: δινει πλεονεκτημα η «ξενη εδρα» των ισραηλινων ομαδων; (16/12/2026, Στελιος «ναι»)
ΕΡΩΤΗΜΑ: Μακαμπι/Χαποελ παιζουν τα εντος τους εκτος Ισραηλ (Βελιγραδι, Σοφια, Μποτεβγκραντ, Λεμεσος). Ο «γηπεδουχος» εκει παιρνει
  πλεονεκτημα σαν κανονικη εδρα, κανενα (ουδετερο), ή κατι ενδιαμεσο;
ΔΕΙΓΜΑ: Ευρωλιγκα E2023-E2026 (2023-24 ως φετος), κανονικη περιοδος + playoffs/play-in (οχι Final Four), μονο ματς που εχουν παιχτει.
  Κατηγοριες γηπεδουχου: ΚΑΝΟΝΙΚΗ εδρα · ΞΕΝΗ (TEL/HTA εκτος Ισραηλ) · ΑΛΛΟ-ΟΥΔΕΤΕΡΟ (π.χ. Φενερ στο Μοναχο — ξεχωριστα, δεν μετραει).
  Ελεγχος «ιδια ομαδα»: 2025-26 Μακαμπι & Χαποελ επαιξαν και ματς πισω στο Ισραηλ (Menora/Pais) → μετρανε ΚΑΝΟΝΙΚΗ.
ΜΕΤΡΗΣΗ 1 (αποτελεσματα): διαφορα σκορ = δυναμη γηπ − δυναμη φιλ (ανα σεζον) + Η·κανονικη + Ξ·ξενη + Ο·αλλο (ελαχιστα τετραγωνα).
  Ξ = πλεονεκτημα «ξενης εδρας» σε ποντους· Η = κανονικο πλεονεκτημα εδρας. Ξ ≈ 0 → ουδετερο · Ξ ≈ Η → σαν κανονικη εδρα.
ΜΕΤΡΗΣΗ 2 (αγορα): ιδια εξισωση με το ΚΛΕΙΣΙΜΟ (Pinnacle: el_model_preds.csv E2023-25, el_pin_hist φετος) → ποσο πλεονεκτημα δινει η αγορα.
ΜΕΤΡΗΣΗ 3: τελικο − κλεισιμο στα ματς ξενης εδρας (εκανε λαθος η αγορα;), ανα σεζον/ομαδα.
ΤΙΠΟΤΑ ΔΕΝ ΑΛΛΑΖΕΙ ΣΤΟ LIVE — η αποφαση για τη Λεμεσο ειναι του Στελιου."""
import json, collections, math
import numpy as np, pandas as pd
ROOT = r'C:\Users\steli\My Drive\Betting Model'
import os; os.chdir(ROOT)
out = []
def P(s=''): print(s, flush=True); out.append(str(s))
S = json.load(open('el_sched.json', encoding='utf-8'))
ISR = {'MENORA MIVTACHIM ARENA', 'PAIS ARENA JERUSALEM'}
import el_travel as T
SEAS = ['E2023', 'E2024', 'E2025', 'E2026']
# συνηθισμενο γηπεδο καθε (σεζον, ομαδα) = το πιο συχνο· «αλλο-ουδετερο» = >300 χλμ απο αυτο (για μη ισραηλινες)
rows = []
for s in SEAS:
    usual = {}
    for code, c in collections.Counter((x['hcode'], x['vname']) for x in S[s]).items(): pass
    cnt = collections.defaultdict(collections.Counter)
    for x in S[s]: cnt[x['hcode']][x['vname']] += 1
    usual = {k: v.most_common(1)[0][0] for k, v in cnt.items()}
    for x in S[s]:
        if x['phase'] == 'FF' or not x.get('played') or x.get('hs') is None: continue
        h = x['hcode']
        if h in ('TEL', 'HTA'): cat = 'κανονικη' if x['vname'] in ISR else 'ξενη'
        else:
            a, b = T.ll(usual[h]), T.ll(x['vname'])
            far = a is not None and b is not None and T.km(a, b) > 300
            cat = 'αλλο' if (far or x.get('neutral')) else 'κανονικη'
        rows.append(dict(season=s, code=x['code'], key=f"{s}_{x['code']}", utc=x['utc'], h=h, a=x['acode'], v=x['vname'], cat=cat, act=x['hs'] - x['as_']))
D = pd.DataFrame(rows)
# ---- αγορα ----
MP = pd.read_csv('el_model_preds.csv')[['key', 'm_mkt']]
D = D.merge(MP, on='key', how='left')
cl = {}
for ln in open('el_pin_hist.jsonl', encoding='utf-8'):
    r = json.loads(ln); sp = r.get('sp') or {}
    if r['t'][:16] > r['start'][:16].replace('Z', ''): continue
    if sp.get('line') is not None: cl[r['code']] = -float(sp['line'])
m26 = D.season == 'E2026'; D.loc[m26, 'm_mkt'] = [cl.get(c, np.nan) for c in D.loc[m26, 'code']]
P(f'ματς: {len(D)} · ' + ' · '.join(f'{k} {v}' for k, v in D.cat.value_counts().items()) + f' · με κλεισιμο {int(D.m_mkt.notna().sum())}')
P('ξενη εδρα ανα σεζον/ομαδα/γηπεδο: ' + ' · '.join(f'{s[-2:]} {h} {v.title()} {n}' for (s, h, v), n in D[D.cat == 'ξενη'].groupby(['season', 'h', 'v']).size().items()))
P('αλλο-ουδετερο: ' + ' · '.join(f"{r.season[-2:]} {r.h}-{r.a} @{r.v.title()}" for r in D[D.cat == 'αλλο'].itertuples()))
def fit(y, mask):
    d = D[mask].reset_index(drop=True); teams = sorted({(r.season, t) for r in d.itertuples() for t in (r.h, r.a)}); ix = {t: i for i, t in enumerate(teams)}
    X = np.zeros((len(d), len(teams) + 3))
    for i, r in enumerate(d.itertuples()):
        X[i, ix[(r.season, r.h)]] += 1; X[i, ix[(r.season, r.a)]] -= 1
        X[i, len(teams) + {'κανονικη': 0, 'ξενη': 1, 'αλλο': 2}[r.cat]] = 1
    # δυναμεις: αθροισμα 0 ανα σεζον (μικρο ridge μονο στις δυναμεις)
    R = np.eye(X.shape[1]) * 1e-3; R[-3:, -3:] = 0
    yy = d[y].values.astype(float); b = np.linalg.solve(X.T @ X + R, X.T @ yy); e = yy - X @ b
    cov = np.linalg.inv(X.T @ X + R) * (e @ e) / (len(yy) - X.shape[1]); se = np.sqrt(np.diag(cov))
    return b[-3:], se[-3:], len(d), int((d.cat == 'ξενη').sum())
P(''); P('################ 1-2. ΠΛΕΟΝΕΚΤΗΜΑ ΕΔΡΑΣ σε ποντους (γηπεδουχος − φιλοξενουμενος, μετα τις δυναμεις ομαδων ανα σεζον) ################')
P('  Η = κανονικη εδρα · Ξ = ξενη εδρα ισραηλινων · Ο = αλλο ουδετερο (λιγα ματς)')
mk = D.m_mkt.notna()
for lab, y, m in (('ΑΠΟΤΕΛΕΣΜΑΤΑ (ολα τα ματς)', 'act', D.act.notna()), ('ΑΠΟΤΕΛΕΣΜΑΤΑ (ιδια ματς με την αγορα)', 'act', mk), ('ΑΓΟΡΑ (κλεισιμο)', 'm_mkt', mk)):
    b, se, n, nx = fit(y, m)
    P(f'  {lab:38s} {n} ματς ({nx} ξενης) · Η {b[0]:+.2f} ± {se[0]:.2f} · Ξ {b[1]:+.2f} ± {se[1]:.2f} · Ο {b[2]:+.2f} ± {se[2]:.2f}')
P('  ανα σεζον (αποτελεσματα / αγορα), Ξ:')
for s in SEAS:
    m = (D.season == s) & mk
    if (D[m].cat == 'ξενη').sum() == 0: continue
    br, sr, n, nx = fit('act', m); bm, sm_, _, _ = fit('m_mkt', m)
    P(f'    {s}: {nx} ξενης · αποτελεσματα Η {br[0]:+.1f} Ξ {br[1]:+.1f}±{sr[1]:.1f} · αγορα Η {bm[0]:+.1f} Ξ {bm[1]:+.1f}±{sm_[1]:.1f}')
P(''); P('################ 3. ΤΕΛΙΚΟ − ΚΛΕΙΣΙΜΟ (υπερ γηπεδουχου) — εκανε λαθος η αγορα; ################')
def tt(x): return x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if len(x) > 2 else float('nan')
for lab, m in (('κανονικη εδρα (ολοι)', mk & (D.cat == 'κανονικη')), ('ξενη εδρα (ολες)', mk & (D.cat == 'ξενη'))):
    x = (D.act - D.m_mkt)[m]; P(f'  {lab:24s} {len(x):4d} ματς · {x.mean():+.2f} (t {tt(x):+.1f}) · καλυψη γηπ {((D.act - D.m_mkt)[m] > 0).mean() * 100:.0f}%')
for (s, h), g in D[mk & (D.cat == 'ξενη')].groupby(['season', 'h']):
    x = g.act - g.m_mkt; P(f'    {s} {h}: {len(x):2d} ματς · τελικο−κλεισιμο {x.mean():+.2f} · καλυψη γηπ {(x > 0).mean() * 100:.0f}%')
P(''); P('################ ΕΛΕΓΧΟΣ ΙΔΙΑΣ ΟΜΑΔΑΣ: 2025-26, εντος στο Ισραηλ vs εκτος Ισραηλ (τελικο − κλεισιμο, υπερ ισραηλινης) ################')
for h in ('TEL', 'HTA'):
    for lab, m in (('Ισραηλ', (D.season == 'E2025') & (D.h == h) & (D.cat == 'κανονικη')), ('ξενη', (D.season == 'E2025') & (D.h == h) & (D.cat == 'ξενη'))):
        g = D[m & mk]; x = g.act - g.m_mkt
        P(f'  {h} {lab:7s} {len(g):2d} ματς · κλεισιμο μ.ο. {g.m_mkt.mean():+.1f} · τελικο μ.ο. {g.act.mean():+.1f} · τελικο−κλεισιμο {x.mean():+.2f}')
open('el_exile_home_test_out.txt', 'w', encoding='utf-8').write('\n'.join(out))
