# -*- coding: utf-8 -*-
"""el_exile_bets_test.py — ΕΥΡΩΛΙΓΚΑ ΧΑΝΤΙΚΑΠ: ΤΙ ΘΑ ΓΙΝΟΤΑΝ ΣΤΑ PICKS αν η «ξενη εδρα» επαιρνε πλεονεκτημα (16/12/2026, Στελιος «ναι»).
ΑΦΟΡΜΗ: el_neutral_all_test → σταθερη ξενη εδρα +2.6±1.6 π. (2/3 της κανονικης 3.8)· το live (κανονας «>300 χλμ = ουδετερο», 24/9) δινει 0.
ΠΑΡΑΛΛΑΓΕΣ (ΜΟΝΟ στα «εντος» >300 χλμ απο την πραγματικη πολη, εκτος Final Four — ολα τα αλλα ματς ιδια):
  Υ0 = live (0 εδρα) · Υ⅔ = +2.4 π. (2/3 της εδρας του live, h 5/100 ≈ 3.6 π.) · Υ1 = +3.6 (σαν κανονικη εδρα)
ΔΕΙΓΜΑ & ΠΑΙΞΙΜΟ:
  Α) E2021-25: μοντελο = ιστορικες προβλεψεις του live μοντελου (el_newmodel_preds h_new, εδρα 0 στα «εκτος πολης»)·
     γραμμη = ΑΝΟΙΓΜΑ Crown (el_line_timing)· pick = edge ≥8%, σ 11.5 (οπως el_picks)· ΧΩΡΙΣ απουσιες (ιδιο για ολες τις παραλλαγες).
  Β) E2026 (φετος): μοντελο = el_projections margin (το live, χωρις απουσιες)· γραμμη = 1η τιμη Pinnacle (el_pin_hist).
     Προσοχη: φετος η Λεμεσος ειχε ΗΔΗ πληρη εδρα κατα λαθος· εδω ολες οι παραλλαγες ξεκινουν απο 0 (αφαιρειται) και προσθετουν τη δικη τους.
ΚΡΙΤΗΡΙΟ (προ-δηλωμενο): Υ⅔ vs Υ0 στα ματς ξενης εδρας — μοναδες περισσοτερες ΣΥΝΟΛΙΚΑ ΚΑΙ σε ≥3 απο τις 4 σεζον με τετοια ματς
  (E2023, E2024, E2025, E2026). Σημειωση: ~90 ματς → μικρο δειγμα, δειχνεται και p(τυχη) με αναδειγματοληψια.
ΣΗΜΕΙΩΣΗ ΙΣΤΟΡΙΑΣ: el_mech_tests (24/9) «χωρις κανονα ουδετερου» b +0.319 vs +0.305 βαση (καλυτερο συνολικα) αλλα 2/6 σεζον →
  ο κανονας «περασε»· οι 3 σεζον χωρις ξενη εδρα (2020-22) δεν μπορουσαν να διαφερουν. Τιποτα δεν αλλαζει στο live."""
import sys, io, os, json, contextlib, math, collections
import numpy as np, pandas as pd
ROOT = r'C:\Users\steli\My Drive\Betting Model'; os.chdir(ROOT)
from statistics import NormalDist
Phi = NormalDist().cdf
class _B(io.StringIO):
    def reconfigure(self, **k): pass
A = {}
with contextlib.redirect_stdout(_B()):
    exec(open('el_absence_v2_test.py', encoding='utf-8').read().split("P(''); P('## ΣΥΝΤΕΛΕΣΤΕΣ")[0], A)
sys.stdout.reconfigure(encoding='utf-8')
rows, keys = A['rows'], A['keys']
out = []
def P(s=''): print(s, flush=True); out.append(str(s))
import el_travel as T
T.CITY['SPYROS KYPRIANOU ATHLETIC CENTER'] = (34.68, 33.04)
S = json.load(open('el_sched.json', encoding='utf-8'))
cnt = collections.defaultdict(collections.Counter)
for s in S:
    for x in S[s]:
        if x['phase'] != 'FF': cnt[x['hcode']][x['vname']] += 1
HOME = {k: T.ll(v.most_common(1)[0][0]) for k, v in cnt.items()}
HOME.update({'TEL': (32.05, 34.79), 'HTA': (32.05, 34.79), 'DUB': (25.21, 55.27), 'BES': (41.04, 29.00), 'PRS': (48.89, 2.36)})
VEN = {}
for s in S:
    for x in S[s]: VEN[(s, x['hcode'], x['acode'], x['utc'][:10])] = x
def exile(x):
    if x is None or x['phase'] == 'FF': return False
    v = T.ll(x['vname']); return v is not None and HOME.get(x['hcode']) is not None and T.km(HOME[x['hcode']], v) > 300
import datetime as dt
EX = []
for r, (sea, hc, ac, ts) in zip(rows, keys):
    d = dt.datetime.utcfromtimestamp(ts).strftime('%Y-%m-%d'); x = VEN.get((sea, hc, ac, d))
    if x is None:
        d2 = (dt.datetime.utcfromtimestamp(ts) - dt.timedelta(days=1)).strftime('%Y-%m-%d'); x = VEN.get((sea, hc, ac, d2))
    EX.append(exile(x))
EX = np.array(EX); YS = np.array([r['y'] for r in rows])
P(f'Α) E2021-25: {len(rows)} ματς · ξενης εδρας {int(EX.sum())} (' + ' · '.join(f'{s[-2:]} {int((EX & (YS == s)).sum())}' for s in sorted(set(YS))) + ')')
def pick(m, Lh, o1, o2, act):
    if abs(Lh - round(Lh)) < 1e-9: pw = Phi((m + Lh - .5) / 11.5); pl = Phi((-m - Lh - .5) / 11.5)
    else: pw = Phi((m + Lh) / 11.5); pl = 1 - pw
    pp = 1 - pw - pl; e1, e2 = pw * o1 + pp - 1, pl * o2 + pp - 1; sd, e, od = (1, e1, o1) if e1 >= e2 else (-1, e2, o2)
    if e < .08: return 0, np.nan
    x = (act + Lh) * sd; return sd, (od - 1) if x > 0 else (0 if x == 0 else -1.0)
HF = {'Υ0 (live, 0)': 0.0, 'Υ⅔ (+2.4)': 2.4, 'Υ1 (+3.6)': 3.6}
RES = {}
for nm, add in HF.items():
    sd_, u_ = zip(*[pick(r['m'] + (add if ex else 0.0), *r['op'], r['act']) for r, ex in zip(rows, EX)]); RES[nm] = (np.array(sd_), np.array(u_, float))
# ---- Β) E2026 ----
PRJ = {g['code']: g for g in json.load(open('el_projections.json', encoding='utf-8'))['games']}
first = {}
for ln in open('el_pin_hist.jsonl', encoding='utf-8'):
    q = json.loads(ln); sp = q.get('sp') or {}
    if q['t'][:16] > q['start'][:16].replace('Z', ''): continue
    if sp.get('line') is not None and sp.get('oh') and sp.get('oa') and q['code'] not in first: first[q['code']] = (float(sp['line']), float(sp['oh']), float(sp['oa']))
R26 = []
for x in S['E2026']:
    g = PRJ.get(x['code'])
    if not x.get('played') or x.get('hs') is None or not g or x['code'] not in first or x['phase'] == 'FF': continue
    ex = exile(x); base = float(g['margin'])
    if ex and not g.get('neutral'): base -= 3.6                      # Λεμεσος: αφαιρειται η εδρα που μπηκε κατα λαθος
    R26.append(dict(code=x['code'], h=x['hcode'], a=x['acode'], v=x['vname'], ex=ex, base=base, op=first[x['code']], act=x['hs'] - x['as_']))
P(f'Β) E2026: {len(R26)} ματς με 1η τιμη Pinnacle · ξενης εδρας {sum(r["ex"] for r in R26)}')
RES26 = {}
for nm, add in HF.items():
    sd_, u_ = zip(*[pick(r['base'] + (add if r['ex'] else 0.0), *r['op'], r['act']) for r in R26]); RES26[nm] = (np.array(sd_), np.array(u_, float))
EX26 = np.array([r['ex'] for r in R26])
# ---- πινακες ----
SEAS = ['E2023', 'E2024', 'E2025', 'E2026']
def sea_units(nm):
    d = {}
    for s in ['E2023', 'E2024', 'E2025']:
        sd, u = RES[nm]; m = EX & (YS == s) & (sd != 0); d[s] = (int(m.sum()), float(np.nansum(u[m])))
    sd, u = RES26[nm]; m = EX26 & (sd != 0); d['E2026'] = (int(m.sum()), float(np.nansum(u[m])))
    return d
P(''); P('################ ΜΟΝΟ ΤΑ ΜΑΤΣ ΞΕΝΗΣ ΕΔΡΑΣ: picks (μοναδες) ανα σεζον ################')
SU = {nm: sea_units(nm) for nm in HF}
for nm in HF:
    d = SU[nm]; tot_n = sum(v[0] for v in d.values()); tot_u = sum(v[1] for v in d.values())
    P(f'  {nm:12s} ' + ' · '.join(f'{s[-2:]}: {d[s][0]} picks {d[s][1]:+.1f}μ' for s in SEAS) + f' || ΣΥΝΟΛΟ {tot_n} picks {tot_u:+.1f}μ (ROI {tot_u / max(tot_n, 1) * 100:+.1f}%)')
P(''); P('  αναλυση picks ξενης εδρας (Υ0 vs Υ⅔): υπερ γηπεδουχου / υπερ φιλοξενουμενου')
for nm in HF:
    tot = collections.Counter(); uu = collections.Counter()
    for sd, u, m in ((RES[nm][0], RES[nm][1], EX), (RES26[nm][0], RES26[nm][1], EX26)):
        for side, lab in ((1, 'γηπ'), (-1, 'φιλ')):
            k = m & (sd == side); tot[lab] += int(k.sum()); uu[lab] += float(np.nansum(u[k]))
    P(f'  {nm:12s} υπερ «γηπεδουχου» (ισραηλινης κλπ) {tot["γηπ"]} picks {uu["γηπ"]:+.1f}μ · υπερ φιλοξενουμενου {tot["φιλ"]} picks {uu["φιλ"]:+.1f}μ')
P(''); P('  αλλαγες Υ⅔ σε σχεση με Υ0 (ματς ξενης εδρας): ')
for lab, (s0, u0), (s1, u1), m in (('E2021-25', RES['Υ0 (live, 0)'], RES['Υ⅔ (+2.4)'], EX), ('E2026', RES26['Υ0 (live, 0)'], RES26['Υ⅔ (+2.4)'], EX26)):
    cut = m & (s0 != 0) & (s1 == 0); new = m & (s0 == 0) & (s1 != 0); flip = m & (s0 != 0) & (s1 != 0) & (s0 != s1)
    P(f'    {lab}: κομμενα {int(cut.sum())} (θα εφερναν {np.nansum(u0[cut]):+.1f}μ) · νεα {int(new.sum())} ({np.nansum(u1[new]):+.1f}μ) · αλλαγη πλευρας {int(flip.sum())} ({np.nansum(u1[flip]) - np.nansum(u0[flip]):+.1f}μ)')
# τυχη: αναδειγματοληψια διαφορας μοναδων ανα ματς ξενης εδρας
d = np.r_[np.nan_to_num(RES['Υ⅔ (+2.4)'][1][EX]) - np.nan_to_num(RES['Υ0 (live, 0)'][1][EX]), np.nan_to_num(RES26['Υ⅔ (+2.4)'][1][EX26]) - np.nan_to_num(RES26['Υ0 (live, 0)'][1][EX26])]
rng = np.random.default_rng(1612); bs = np.array([d[rng.integers(0, len(d), len(d))].sum() for _ in range(10000)])
P(f'  Υ⅔ − Υ0: {d.sum():+.1f}μ σε {len(d)} ματς ξενης εδρας ({int((d != 0).sum())} με διαφορα) · p(τυχη, Υ⅔ οχι καλυτερο) {np.mean(bs <= 0):.2f}')
P(''); P('  ελεγχος: ολα τα υπολοιπα ματς ιδια σε ολες τις παραλλαγες → ' + str(all(np.array_equal(np.nan_to_num(RES[n][1][~EX]), np.nan_to_num(RES['Υ0 (live, 0)'][1][~EX])) for n in HF)))
d0 = SU['Υ0 (live, 0)']; d1 = SU['Υ⅔ (+2.4)']
better = sum(d1[s][1] > d0[s][1] for s in SEAS); tot = sum(d1[s][1] for s in SEAS) > sum(d0[s][1] for s in SEAS)
P(''); P(f'################ ΚΡΙΣΗ: Υ⅔ vs Υ0 — συνολο {"✓" if tot else "✗"} ({sum(d1[s][1] for s in SEAS):+.1f} vs {sum(d0[s][1] for s in SEAS):+.1f}) · σεζον καλυτερες {better}/4 {"✓" if better >= 3 else "✗"} → {"ΠΕΡΝΑ" if tot and better >= 3 else "ΔΕΝ ΠΕΡΝΑ"} ################')
open('el_exile_bets_test_out.txt', 'w', encoding='utf-8').write('\n'.join(out))
