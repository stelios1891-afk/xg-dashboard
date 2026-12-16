# -*- coding: utf-8 -*-
"""bk_bigedge_source.py — ΠΗΓΗ ΤΗΣ ΔΙΑΦΩΝΙΑΣ στα picks μεγαλου edge (EL / EC / BCL, 2026-27 live) + διαγνωστικα BCL (15/10/2026).
ΠΕΡΙΓΡΑΦΙΚΟ — καμια αλλαγη live. Γραφει ΜΟΝΟ bk_bigedge_source_out.txt (καθε αλλη εγγραφη των scripts που εκτελουνται → scratchpad).
ΕΝΟΤΗΤΑ A: επισημα (οχι καταγραφη) picks με δηλωμενο edge ≥20% (+ 15-20% αναφορα), παιγμενα ή εκκρεμη (loaders ιδιοι με bk_live_review_1510):
  προβλεψη μοντελου ΠΡΙΝ το τζαμπολ (git *_projections.json) vs αγορα (Pinnacle ανοιγμα/κλεισιμο, δικαιη γραμμη) → αναλυση σε συνιστωσες
  ξανατρεχοντας αντιγραφο της live μηχανης (χωρις δικτυο):
   EL  (el_refresh v4 Β1): αφετηρια = περσινη ομαδα (0.5/0.7·carry) + 0.42·BasketNews + φιλικα κ.5 → ματς φετος (K12, HL60) + εδρα + ταξιδι + απουσιες
   EC  (ec_refresh ec1):   0.2·περσινο EC + 4·z ειδικων + .5·φιλικα + εγχωρια κ1 → ματς EC + εδρα
   BCL (bcl_refresh):      .25·Μ1 (μονο BCL, περσι ×1.4) + .75·Μ2 (κοινη κλιμακα: περσι 1.3, εγχωρια ×1.5, φιλικα ×.5, BCL, αλλη Ευρωπη, αποδοσεις
                           νικητη μεσα στην αφετηρια ως 13/10) + ορος αποδοσεων εκτος μηχανης απο 13/10
  Η μηχανη ειναι γραμμικη ως προς την αφετηρια/δεδομενα → καθε συνιστωσα = ιδια εξισωση με μονο αυτη (ακριβες αθροισμα).
ΕΝΟΤΗΤΑ B: BCL ακριβεια φετος (Μ1 / Μ2 / μιξη / μιξη χωρις αποδοσεις / ανοιγμα / κλεισιμο) + συνολα ανα ημερα."""
import os
for _v in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ[_v] = '1'
import sys, json, math, subprocess, collections, builtins, io, contextlib, time, re, unicodedata, datetime as dt, statistics as stt
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.abspath(__file__)); os.chdir(ROOT)
SCR = r'C:\Users\steli\AppData\Local\Temp\claude\C--Users-steli-My-Drive-Betting-Model\67d4ba59-0c37-4db7-a951-badbf5076962\scratchpad'
os.makedirs(SCR, exist_ok=True)
OUTF = 'bk_bigedge_source_out.txt'
_real_open = builtins.open
def _guard(file, mode='r', *a, **k):
    if isinstance(file, (str, os.PathLike)) and any(c in mode for c in 'wax+'):
        bn = os.path.basename(str(file))
        if bn != OUTF: file = os.path.join(SCR, bn)
    return _real_open(file, mode, *a, **k)
builtins.open = _guard
SNAP0 = {f: os.path.getmtime(f) for f in os.listdir('.') if os.path.isfile(f)}
class _Buf(io.StringIO):
    def reconfigure(self, **k): pass
T0 = time.time()
out = []
def P(s=''): out.append(str(s))
def prog(s): print(f'[{time.time() - T0:5.0f}s] {s}', flush=True)
NOW = dt.datetime.now(dt.timezone.utc)
CUR = 2026

# =============================== ΚΟΙΝΑ (ιδια με bk_live_review_1510) ===============================
def ts(s):
    s = str(s).replace('Z', '+00:00'); t = dt.datetime.fromisoformat(s)
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t
def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def probs(m, thr, sig):
    if abs(thr - round(thr)) < 1e-9:
        hi = Phi((thr + 0.5 - m) / sig); lo = Phi((thr - 0.5 - m) / sig); return 1 - hi, hi - lo
    return 1 - Phi((thr - m) / sig), 0.0
def fair(thr, o_over, o_under, sig, lo, hi):
    q = (1 / o_over) / (1 / o_over + 1 / o_under)
    for _ in range(80):
        mid = (lo + hi) / 2; w, p = probs(mid, thr, sig); r = w / (1 - p) if p < 1 else 0.5
        if r < q: lo = mid
        else: hi = mid
    return (lo + hi) / 2
import pickle
def git_versions(fname, since='2026-09-10'):
    cf = os.path.join(SCR, f'gitv_{fname}_{since}.pkl')
    head = subprocess.run(['git', '-C', ROOT, 'log', '-1', '--format=%H', '--', fname], capture_output=True, text=True).stdout.strip()
    if os.path.exists(cf):
        hv, vv = pickle.load(_real_open(cf, 'rb'))
        if hv == head: return vv
    vv = _git_versions(fname, since); pickle.dump((head, vv), _real_open(cf, 'wb')); return vv
def _git_versions(fname, since):
    lines = subprocess.run(['git', '-C', ROOT, 'log', f'--since={since}', '--format=%H|%cI', '--', fname],
                           capture_output=True, text=True, encoding='utf-8').stdout.split('\n')
    vers = []
    for ln in lines:
        if not ln.strip(): continue
        h, ci = ln.split('|')
        raw = subprocess.run(['git', '-C', ROOT, 'show', f'{h}:{fname}'], capture_output=True).stdout
        try: d = json.loads(raw.decode('utf-8'))
        except Exception: continue
        gen = d.get('generated') or d.get('built') or ci
        try: gt = ts(gen)
        except Exception: gt = ts(ci)
        vers.append((gt, ts(ci), d))
    return vers
def market_series(f):
    S = collections.defaultdict(list)
    for ln in _real_open(f + '_odds_hist.jsonl', encoding='utf-8'):
        try: r = json.loads(ln)
        except Exception: continue
        hc = (r['line'], r['oh'], r['oa']) if r.get('line') is not None and r.get('oh') and r.get('oa') else None
        to = (r['tl'], r['to'], r['tu']) if r.get('tl') is not None and r.get('to') and r.get('tu') else None
        S[str(r['code'])].append((ts(r['t']), hc, to))
    for ln in _real_open(f + '_pin_hist.jsonl', encoding='utf-8'):
        try: r = json.loads(ln)
        except Exception: continue
        if r.get('code') is None: continue
        sp = r.get('sp') or {}; tt = r.get('tot') or {}
        hc = (sp['line'], sp['oh'], sp['oa']) if sp.get('line') is not None and sp.get('oh') and sp.get('oa') else None
        to = (tt['line'], tt['oo'], tt['ou']) if tt.get('line') is not None and tt.get('oo') and tt.get('ou') else None
        S[str(r['code'])].append((ts(r['t']), hc, to))
    for k in S: S[k].sort(key=lambda x: x[0])
    return S
def snap(series, upto, kind, first=False):
    rows = [r for r in series if r[0] < upto and r[kind] is not None]
    if not rows: return None
    return rows[0][kind] if first else rows[-1][kind]
def dir_of(p): return str(p['side']) if p['mkt'] == 'hcap' else str(p.get('bet') or '').split(' ')[0]
def f1(x, d=1, sgn=True):
    if x is None or (isinstance(x, float) and not math.isfinite(x)): return '—'
    return f'{x:+.{d}f}' if sgn else f'{x:.{d}f}'

COMPS = {'EL': 'el', 'EC': 'ec', 'BCL': 'bcl'}
SIG = {'EC': (11.5, 16.7), 'BCL': (12.0, 17.3)}
DATA = {}
for C, f in COMPS.items():
    prog(f'φορτωση {C} (git εκδοσεις προβλεψεων)')
    cur = json.load(_real_open(f + '_projections.json', encoding='utf-8'))
    sm, stt_ = SIG.get(C) or (cur['sigma_margin'], cur['sigma_total'])
    games = {str(g['code']): g for g in cur['games']}
    vers = git_versions(f + '_projections.json')
    pre = {}
    for k, g in games.items():
        tip = ts(g['utc']); best = None
        for gt, ct, d in vers:
            if gt >= tip or ct >= tip: continue
            gg = next((x for x in d.get('games', []) if str(x.get('code')) == k), None)
            if gg is None or gg.get('margin') is None: continue
            if best is None or gt > best[0]: best = (gt, gg)
        pre[k] = best if best else (None, dict(g, _src='τρεχον'))
    ms = market_series(f)
    MK = {}
    for k, g in games.items():
        tip = ts(g['utc']); upto = min(tip, NOW); ser = ms.get(k, [])
        o1, c1, o2, c2 = snap(ser, upto, 1, True), snap(ser, upto, 1), snap(ser, upto, 2, True), snap(ser, upto, 2)
        MK[k] = dict(om=fair(-o1[0], o1[1], o1[2], sm, -80, 80) if o1 else None, cm=fair(-c1[0], c1[1], c1[2], sm, -80, 80) if c1 else None,
                     ot=fair(o2[0], o2[1], o2[2], stt_, 90, 280) if o2 else None, ct=fair(c2[0], c2[1], c2[2], stt_, 90, 280) if c2 else None,
                     ol=o1[0] if o1 else None, cl=c1[0] if c1 else None, otl=o2[0] if o2 else None, ctl=c2[0] if c2 else None)
    DATA[C] = dict(cur=cur, games=games, pre=pre, sm=sm, st=stt_, MK=MK, nvers=len(vers), vers=vers)

# ---- επισημα picks ----
ALLP = []
for C, f in COMPS.items():
    rows = [json.loads(l) for l in _real_open(f + '_clv_bets.jsonl', encoding='utf-8') if l.strip()]
    grp = collections.defaultdict(list)
    for r in rows: grp[f"{r['code']}|{r['mkt']}|{dir_of(r)}"].append(r)
    for k, rs in grp.items():
        rs.sort(key=lambda r: r['seen'])
        nonp = [r for r in rs if not r.get('paper')]
        if not nonp: continue
        off = nonp[0]; code = str(off['code']); g = DATA[C]['games'].get(code)
        played = g is not None and g.get('hs') is not None and g.get('as_') is not None
        ALLP.append(dict(C=C, r=off, code=code, g=g, played=played))
def settle(x):
    g = x['g']; r = x['r']; mar = g['hs'] - g['as_']; tot = g['hs'] + g['as_']; L = float(r['hcap']); o = float(r['odds'])
    if r['mkt'] == 'hcap': v = (mar if int(r['side']) == 1 else -mar) + L
    else: v = (tot - L) if str(r.get('bet', '')).startswith('Over') else (L - tot)
    if abs(v) < 1e-9: return 'P', 0.0
    return ('W', o - 1) if v > 0 else ('L', -1.0)
BIG = [x for x in ALLP if x['r']['edge'] >= 0.15 and x['g'] is not None]
for x in BIG:
    if x['played']: x['res'], x['ret'] = settle(x)
prog(f'picks edge ≥15%: {len(BIG)} (≥20%: {sum(x["r"]["edge"] >= .2 for x in BIG)})')

# =============================== EL: αντιγραφο μηχανης ===============================
prog('EL: χτισιμο μηχανης (3 εκδοχες)')
def el_setup():
    src = _real_open('el_refresh.py', encoding='utf-8').read()
    head = src.split('# ---- 1. προγραμμα ----')[0].replace("sys.stdout.reconfigure(encoding='utf-8')", '')
    mid = src.split('# ---- 3. μοντελο ----')[1].split('state, CTX = build(dict(ENG_SPREAD, experts=True))')[0]
    ns = {'__name__': 'elx'}
    with contextlib.redirect_stdout(_Buf()):
        exec(head + "\nS = json.load(open('el_sched.json', encoding='utf-8'))\n" + mid, ns)
    return ns
ELN = el_setup()
E_SP = ELN['ENG_SPREAD']; EL_SEASON = ELN['SEASON']
_, ELCF = ELN['build'](dict(E_SP, experts=True))
_, ELCR = ELN['build'](dict(E_SP, experts=False, preseason=False))
_, ELCT = ELN['build'](ELN['ENG_TOTAL'])
prog('EL: μηχανη ετοιμη')
EL_S = ELN['S'][EL_SEASON]; EL_X = {str(x['code']): x for x in EL_S}
EL_d0 = ELN['D'].date.iloc[0]
EL_GNO, _cnt = {}, {}
for y in sorted(EL_S, key=lambda y: y['utc']):
    if y['phase'] != 'RS': continue
    for t in (y['hcode'], y['acode']): _cnt[t] = _cnt.get(t, 0) + 1
    EL_GNO[str(y['code'])] = max(_cnt[y['hcode']], _cnt[y['acode']])
try:
    import el_travel
    EL_TRAVEL = el_travel.adjustments(EL_S, neutral=lambda x: ELN['is_neutral'](x))[0]
except Exception as e:
    EL_TRAVEL = {}; prog(f'ΠΡΟΣΟΧΗ ταξιδι: {e}')
EXP = ELN['EXPERTS']; PRES = ELN['PRESEASON']
tl_el = ELCF['tl']; ix_el = ELCF['ix']
assert tl_el == ELCR['tl']
el_eo = np.array([EXP['w_exp'] * EXP['rating'][t] / 2 if t in EXP['rating'] else 0.0 for t in tl_el])
el_po = np.array([PRES['kappa'] * PRES['r'].get(t, 0.0) * 100 / 72 / 2 for t in tl_el]) if PRES else np.zeros(len(tl_el))
el_lo = ELCF['o0'] - el_eo - el_po; el_ld = ELCF['d0'] + el_eo + el_po
_k = EXP['w_team'] / EXP['v1_carry']
EL_CHK = max(abs((el_lo[i] - el_ld[i]) - _k * (ELCR['o0'][i] - ELCR['d0'][i])) for i, t in enumerate(tl_el) if t in EXP['rating'])
EL_PREVNET = {t: ((ELCR['o0'][i] - ELCR['d0'][i]) / E_SP['carry'] if t not in ELN['NEWCOMER_PRIOR'] else (ELCR['o0'][i] - ELCR['d0'][i])) for i, t in enumerate(tl_el)}
def el_part(C, cut, o_, d_):
    eng = C['eng']
    past = (C['dn'] < cut) if C['hi'] is not None else np.array([], bool)
    if past.any():
        w = 0.5 ** ((cut - C['dn'][past]) / eng['HL']); z = np.zeros(int(past.sum()))
        _, O, Dd = ELN['fit_eff_mu'](C['hi'][past], C['ai'][past], z, z, z, w, C['n'], o_, d_, eng.get('lam', ELN['LAM']), 0.0, eng['mu_w'])
        return O, Dd
    return o_, d_
# EL αποδοσεις νικητη (Bwin 2026-27 / Novibet 2025-26) → z
EL_ORMAP = {'Ολυμπιακός': 'OLY', 'Παναθηναϊκός': 'PAN', 'Φενέρμπαχτσε': 'ULK', 'Ρεάλ Μαδρίτης': 'MAD', 'Ντουμπάι': 'DUB', 'Μπαρτσελόνα': 'BAR',
            'Χάποελ Τελ Αβίβ': 'HTA', 'Χαποέλ Τελ Αβίβ': 'HTA', 'Ζάλγκιρις': 'ZAL', 'Ζάλγκιρις Κάουνας': 'ZAL', 'Βιλερμπάν': 'ASV', 'Έφες': 'IST',
            'Αναντολού Έφες': 'IST', 'Ερυθρός Αστέρας': 'RED', 'Παρτίζαν': 'PAR', 'Βαλένθια': 'PAM', 'Μακάμπι Τελ Αβίβ': 'TEL', 'Ολίμπια Μιλάνο': 'MIL',
            'Αρμάνι Μιλάνο': 'MIL', 'Μπεσίκτας': 'BES', 'Μπασκόνια': 'BAS', 'Μπάγερν': 'MUN', 'Μπάγερν Μονάχου': 'MUN', 'Παρί': 'PRS', 'Βίρτους': 'VIR',
            'Βίρτους Μπολόνια': 'VIR', 'Μονακό': 'MCO'}
def or_z(lst):
    x = {EL_ORMAP.get(n, n): -math.log(o) for n, o in lst}; v = np.array(list(x.values()))
    return {t: (val - v.mean()) / v.std() for t, val in x.items()}
_ELOR = json.load(_real_open('el_outrights.json', encoding='utf-8'))
EL_Z26 = or_z(_ELOR['2026-27 (Bwin)']); EL_Z25 = or_z(_ELOR['2025-26 (Novibet;)'])

def el_hcap(code):
    x = EL_X[code]; h, a = x['hcode'], x['acode']; neu = ELN['is_neutral'](x)
    cut = (pd.Timestamp(x['utc']).date() - EL_d0).days
    gno = EL_GNO.get(code, 1); stretch = E_SP['stretch'] if gno >= E_SP['stretch_from'] else 1.0
    st = ELN['state_at'](ELCF, cut, False); _hf = ELN['hfa_frac'](x) if 'hfa_frac' in ELN else (0.0 if neu else 1.0); mg, _, poss = ELN['predict'](st, h, a, neu, E_SP['h'], _hf)
    ix = ix_el; comps = collections.OrderedDict()
    for lab, o_, d_ in (('περσινη χρονια', el_lo, el_ld), ('ειδικοι', el_eo, -el_eo), ('φιλικα', el_po, -el_po)):
        O, Dd = el_part(ELCF, cut, o_, d_); comps[lab] = poss * (O[ix[h]] + Dd[ix[a]] - O[ix[a]] - Dd[ix[h]]) / 100
    home = poss * E_SP['h'] / 100 * _hf   # 16/12: ξενη εδρα 2/3
    comps['ματς φετος'] = mg - sum(comps.values()) - home
    for k in comps: comps[k] *= stretch
    home *= stretch
    tr = (EL_TRAVEL.get(x['code']) or EL_TRAVEL.get(code) or {}).get('adj', 0.0)
    comps['ταξιδι'] = tr
    model = mg * stretch + tr
    # θεασεις
    exp_only = poss * (EXP['rating'].get(h, 0) - EXP['rating'].get(a, 0)) / 100 + home
    last_only = poss * (EL_PREVNET[h] - EL_PREVNET[a]) / 100 + home
    info = dict(views={'ειδικων': exp_only, 'περσινης': last_only}, neu=neu, poss=poss, gno=gno, exp_only=exp_only, last_only=last_only,
                rk=(dict(EXP['rank']).get(h), dict(EXP['rank']).get(a)), rt=(EXP['rating'].get(h), EXP['rating'].get(a)),
                pre_r=(PRES['r'].get(h, 0) if PRES else 0, PRES['r'].get(a, 0) if PRES else 0), prevnet=(EL_PREVNET[h], EL_PREVNET[a]),
                z26=(EL_Z26.get(h), EL_Z26.get(a)), z25=(EL_Z25.get(h), EL_Z25.get(a)),
                ng=(sum(1 for y in EL_S if y.get('played') and pd.Timestamp(y['utc']).date() < pd.Timestamp(x['utc']).date() and h in (y['hcode'], y['acode'])),
                    sum(1 for y in EL_S if y.get('played') and pd.Timestamp(y['utc']).date() < pd.Timestamp(x['utc']).date() and a in (y['hcode'], y['acode']))))
    return model, comps, home, info
ELCT0 = dict(ELCT, o0=np.zeros_like(ELCT['o0']), d0=np.zeros_like(ELCT['d0']), p0=np.zeros_like(ELCT['p0']), cache={})
def el_tot(code):
    x = EL_X[code]; h, a = x['hcode'], x['acode']; neu = ELN['is_neutral'](x)
    cut = (pd.Timestamp(x['utc']).date() - EL_d0).days; gno = EL_GNO.get(code, 1)
    st = ELN['state_at'](ELCT, cut); st0 = ELN['state_at'](ELCT0, cut)
    tt = ELN['predict'](st, h, a, neu, ELN['ENG_TOTAL']['h'])[1]; tt0 = ELN['predict'](st0, h, a, neu, ELN['ENG_TOTAL']['h'])[1]
    L0 = st0['pm'] * 2 * st0['mu'] / 100
    curve = ELN['CURVE_A'] + ELN['CURVE_B'] * gno
    preT = (PRES.get('kappa_T', .25) * (PRES['rT'].get(h, 0.0) + PRES['rT'].get(a, 0.0))) if (PRES and PRES.get('rT') and gno <= ELN['PRE_T_UNTIL']) else 0.0
    if pd.Timestamp(x['utc']).date() < dt.date(2026, 10, 1): preT = 0.0        # φιλικα στα συνολα live απο 1/10
    comps = collections.OrderedDict([('επιπεδο', L0 + curve), ('περσινη χρονια', tt - tt0), ('ματς φετος', tt0 - L0), ('φιλικα', preT)])
    return sum(comps.values()), comps

# =============================== EC: αντιγραφο μηχανης ===============================
prog('EC: χτισιμο μηχανης')
def ec_setup():
    src = _real_open('ec_refresh.py', encoding='utf-8').read()
    head = src.split('# ---- 1. προγραμμα ----')[0].replace("sys.stdout.reconfigure(encoding='utf-8')", '')
    body = src.split('# ---- 3. μηχανη (ιδια με τα τεστ EuroCup) ----')[1]
    os.environ['EC_PROJ_F'] = os.path.join(SCR, 'ec_proj_bigedge.json')
    ns = {'__name__': 'ecx'}
    with contextlib.redirect_stdout(_Buf()):
        exec(head + "\nS = json.load(open('ec_sched.json', encoding='utf-8'))\n" + body, ns)
    return ns
ECN = ec_setup()
prog('EC: μηχανη ετοιμη')
EC_SEASON = ECN['SEASON']; EC_S = ECN['S'][EC_SEASON]; EC_X = {str(x['code']): x for x in EC_S}
ECC = ECN['CTX']; ECPR = ECN['PRIOR']
def ec_hcap(code):
    x = EC_X[code]; h, a = x['hcode'], x['acode']; neu = bool(x.get('neutral'))
    gd = pd.Timestamp(x['utc']).date(); cut = (gd - ECN['d0date']).days
    st = ECN['state_at'](ECC, cut); mg, _, poss = ECN['predict'](st, h, a, neu)
    tl, ix, n = ECC['tl'], ECC['ix'], ECC['n']
    sh = np.array([ECN['DOMSHIFT'](t, cut) for t in tl]) if ECN['DOMSHIFT'] else np.zeros(n)
    prev = ECC['prev']; KX, KP, CARRY = ECN['KX'], ECN['KP'], ECN['CARRY']
    zz = np.array([KX * ECPR['z'].get(t, 0) * 100 / 72 / 2 for t in tl]); pp = np.array([KP * ECPR['pre'].get(t, 0) * 100 / 72 / 2 for t in tl])
    parts = collections.OrderedDict([
        ('περσινη χρονια', (np.array([CARRY * (prev.get(t) or (0, 0, 0))[0] for t in tl]), np.array([CARRY * (prev.get(t) or (0, 0, 0))[1] for t in tl]))),
        ('ειδικοι', (zz, -zz)), ('φιλικα', (pp, -pp)), ('εγχωρια', (sh / 2, -sh / 2))])
    so = sum(v[0] for v in parts.values()); sd = sum(v[1] for v in parts.values())
    chk = max(np.max(np.abs(so - (ECC['o0'] + sh / 2))), np.max(np.abs(sd - (ECC['d0'] - sh / 2))))
    past = ECC['dn'] < cut; npst = int(past.sum())
    comps = collections.OrderedDict()
    for k_, (o_, d_) in parts.items():
        if npst:
            w = 0.5 ** ((cut - ECC['dn'][past]) / ECN['HL']); z0 = np.zeros(npst)
            _, O_, D_ = ECN['fit_eff'](ECC['hi'][past], ECC['ai'][past], z0, z0, z0, w, n, o_, d_, ECN['LAM'], 0.0)
        else:
            O_, D_ = o_, d_
        comps[k_] = poss * (O_[ix[h]] + D_[ix[a]] - O_[ix[a]] - D_[ix[h]]) / 100
    home = 0.0 if neu else poss * ECN['H'] / 100
    comps['ματς φετος'] = mg - sum(comps.values()) - home
    pv = lambda t: (prev[t][0] - prev[t][1]) if prev.get(t) else None
    _pvn = lambda t: (prev[t][0] - prev[t][1]) if prev.get(t) else 0.0
    info = dict(views={'ειδικων': poss * KX * (ECPR['z'].get(h, 0) - ECPR['z'].get(a, 0)) * 100 / 72 / 100 + home,
                       'περσινης': poss * (_pvn(h) - _pvn(a)) / 100 + home}, poss=poss, chk=chk, z=(ECPR['z'].get(h), ECPR['z'].get(a)), pre=(ECPR['pre'].get(h), ECPR['pre'].get(a)),
                exp_only=poss * KX * (ECPR['z'].get(h, 0) - ECPR['z'].get(a, 0)) * 100 / 72 / 100 + home,
                prevnet=(pv(h), pv(a)), dom=(ECN['_ddelta'](h, cut) if ECN['DOMSHIFT'] else 0, ECN['_ddelta'](a, cut) if ECN['DOMSHIFT'] else 0),
                dmap=(ECN['MAPT'].get(h, ('—',))[0], ECN['MAPT'].get(a, ('—',))[0]),
                ng=(sum(1 for y in EC_S if y.get('played') and y['utc'] < x['utc'] and h in (y['hcode'], y['acode'])),
                    sum(1 for y in EC_S if y.get('played') and y['utc'] < x['utc'] and a in (y['hcode'], y['acode']))))
    return mg, comps, home, info
ECCT0 = dict(ECN['CTXT'], o0=np.zeros_like(ECN['CTXT']['o0']), d0=np.zeros_like(ECN['CTXT']['d0']), p0=np.zeros_like(ECN['CTXT']['p0']), cache={})
def ec_tot(code):
    x = EC_X[code]; h, a = x['hcode'], x['acode']
    gd = pd.Timestamp(x['utc']).date(); cut = (gd - ECN['d0date']).days; gts = pd.Timestamp(x['utc']).timestamp()
    GNo = max(sum(1 for y in EC_S if y['played'] and y.get('hs') is not None and (c in (y['hcode'], y['acode'])) and y['utc'] < x['utc']) for c in (h, a))
    st = ECN['stateT'](ECN['CTXT'], cut); st0 = ECN['stateT'](ECCT0, cut)
    eng = ECN['predictT'](st, h, a); eng0 = ECN['predictT'](st0, h, a); L0 = st0['pm'] * 2 * st0['mu'] / 100
    th, lh = ECN['dom_tot'](h, gts); ta, la = ECN['dom_tot'](a, gts)
    comps = collections.OrderedDict([('επιπεδο', L0 + ECN['CURVE_A'] + ECN['CURVE_B'] * GNo), ('περσινη χρονια', eng - eng0), ('ματς φετος', eng0 - L0),
                                     ('εγχωρια', ECN['T_KD'] * (th + ta) + ECN['T_KL'] * (lh + la)),
                                     ('φιλικα', (ECN['T_KT'] * (ECN['RT'].get(h, 0.0) + ECN['RT'].get(a, 0.0)) if GNo <= 9 else 0.0))])
    return sum(comps.values()), comps

# =============================== BCL: αντιγραφο μηχανης ===============================
prog('BCL: κοινη κλιμακα (ιστορικο)')
import bcl_common as BC
BROWS = BC.load(pre=True)
_EXZ = json.load(_real_open('bcl_expert_z.json', encoding='utf-8'))
ADJH = {int(y): {t: 4.5 * v for t, v in d.items()} for y, d in _EXZ.items() if int(y) != CUR}
_, _stH = BC.run([r for r in BROWS if r[0] < CUR], 1.3, 1.5, 9999.0, 25.0, kf=0.5, wo=1.5, want_state=True, prior_adj=ADJH or None)
PREVR = _stH[CUR - 1]['r']
RCUR = [r for r in BROWS if r[0] == CUR]
BTEAMS = sorted({r[3] for r in RCUR} | {r[4] for r in RCUR}); BIX = {t: i for i, t in enumerate(BTEAMS)}; BN = len(BTEAMS)
def _tk(x):
    x = unicodedata.normalize('NFKD', x or '').encode('ascii', 'ignore').decode().lower()
    return {w for w in re.split(r'[^a-z0-9]+', x) if len(w) >= 3 and w not in {'basket', 'basketball', 'club', 'the', 'bc', 'bk', 'kk', 'cb', 'sc', 'fc', 'baskets'}}
_FG = json.load(_real_open('fs_bk_games.json', encoding='utf-8')); _nm = {}
for _k, _L in _FG.items():
    if int(_k.rsplit('_', 1)[1]) < CUR - 1: continue
    for _e in _L:
        for _t, _n in ((_e.get('hid'), _e.get('home')), (_e.get('aid'), _e.get('away'))):
            if _t and _n: _nm.setdefault(_t, set()).add(_n)
_BOR = json.load(_real_open('bcl_outrights.json', encoding='utf-8'))
def bcl_z(both):
    Z = {}
    for k, v in _BOR.items():
        if not (k.startswith(f'U{CUR}') if both else k == f'U{CUR}'): continue
        p = {n: 1 / o for n, o in v['odds'].items() if o and o > 1}; s = sum(p.values())
        lp = {n: math.log(x / s) for n, x in p.items()}; mu = np.mean(list(lp.values())); sd = np.std(list(lp.values())) or 1
        for n, x in lp.items():
            tn = _tk(n); best = (0, None)
            for t, ns in _nm.items():
                for nn in ns:
                    tt = _tk(nn)
                    if tt and tn and len(tn & tt) / min(len(tn), len(tt)) > best[0]: best = (len(tn & tt) / min(len(tn), len(tt)), t)
            if best[0] >= .5: Z.setdefault(best[1], []).append((x - mu) / sd)
    return {t: float(np.mean(v)) for t, v in Z.items()}
BZ_BOTH, BZ_NOVI = bcl_z(True), bcl_z(False)
GRP = lambda c: 'BCL' if c == 'BCL' else ('PRE' if c == 'PRE' else ('EURO' if c in ('EC', 'EL', 'FEC') else 'DOM'))
_M2C = {}
def m2_solve(cut_ts, zin):
    key = (int(cut_ts), id(zin) if zin else 0)
    if key in _M2C: return _M2C[key]
    n = BN; M = np.zeros((n + 1, n + 1)); bg = {g: np.zeros(n + 1) for g in ('BCL', 'PRE', 'EURO', 'DOM')}
    cnt = collections.defaultdict(collections.Counter)
    for r in RCUR:
        if r[2] >= cut_ts or r[5] is None: continue
        g = GRP(r[1]); i, j = BIX[r[3]], BIX[r[4]]; yv = float(np.clip(r[5] - r[6], -25, 25))
        wt = 0.5 if g == 'PRE' else (1.0 if g == 'BCL' else 1.5)
        v = np.zeros(n + 1); v[i] = 1; v[j] = -1; v[n] = 0 if g == 'PRE' else 1
        for a_ in (i, j, n):
            for c_ in (i, j, n): M[a_, c_] += wt * v[a_] * v[c_]
            bg[g][a_] += wt * v[a_] * yv
        cnt[r[3]][g] += 1; cnt[r[4]][g] += 1
    A = M.copy(); A[:n, :n] += 1.5 * np.eye(n); A[n, n] += 50.0
    src = dict(bg)
    src['LAST'] = np.r_[1.5 * np.array([1.3 * PREVR.get(t, 0.0) for t in BTEAMS]), 0.0]
    src['ADJ'] = np.r_[1.5 * np.array([4.5 * (zin or {}).get(t, 0.0) for t in BTEAMS]), 0.0]
    src['H0'] = np.r_[np.zeros(n), 50.0 * 2.5]
    X = {k: np.linalg.solve(A, v) for k, v in src.items()}
    X['tot'] = sum(X[k] for k in src)
    _M2C[key] = (X, cnt); return X, cnt
prog('BCL: Μ1 (μονο BCL)')
_src = _real_open('dom_bk_engine_test.py', encoding='utf-8').read().split("LIVE = (.7, 8, 9999, .5, False)")[0]
_src = _src.replace("sys.stdout.reconfigure(encoding='utf-8')", '', 1).replace("ARGS = [a for a in sys.argv[1:] if not a.startswith('--')] or ['ACB', 'LBA']", "ARGS = ['BCL']")
_src = _src.replace("src = open('dom_bk_screen.py', encoding='utf-8').read()", "src = open('dom_bk_screen.py', encoding='utf-8').read().replace('YRS = range(2020, 2026)', 'YRS = range(2020, %d)')" % (CUR + 1))
M1NS = {'__name__': 'm1x'}
with contextlib.redirect_stdout(_Buf()):
    exec(_src, M1NS)
G1, EFF1, FIT1 = M1NS['G'], M1NS['EFF'], M1NS['fit']
G1TS = np.array([pd.Timestamp(t).tz_localize('UTC').timestamp() if pd.Timestamp(t).tzinfo is None else pd.Timestamp(t).timestamp() for t in G1.t])
M1CFG = dict(carry=1.4, lam=8, HL=9999, w=0.5)
EH1, EA1, PC1 = EFF1[M1CFG['w']]
IDX1 = np.where(G1.lg.values == 'BCL')[0]
_prior1, _h01, _mu01 = {}, 4.0, float(np.mean(np.r_[EH1[IDX1], EA1[IDX1]]))
for y in sorted(set(G1.y.values[IDX1])):
    if y >= CUR: continue
    sidx = IDX1[G1.y.values[IDX1] == y]
    teams = sorted(set(G1.hid.values[sidx]) | set(G1.aid.values[sidx])); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    hi = np.array([ix[t] for t in G1.hid.values[sidx]]); ai = np.array([ix[t] for t in G1.aid.values[sidx]])
    o0 = np.array([M1CFG['carry'] * _prior1.get(t, (0, 0))[0] for t in teams]); d0 = np.array([M1CFG['carry'] * _prior1.get(t, (0, 0))[1] for t in teams])
    dn = G1.d.values[sidx]; w = 0.5 ** ((dn.max() - dn) / M1CFG['HL'])
    mu, h, O, D, _ = FIT1(hi, ai, EH1[sidx], EA1[sidx], w, n, o0, d0, _h01, _mu01, M1CFG['lam'], False)
    _prior1 = {t: (O[i], D[i]) for t, i in ix.items()}; _h01, _mu01 = h, mu
_M1C = {}
def m1_at(cut_ts):
    if int(cut_ts) in _M1C: return _M1C[int(cut_ts)]
    sidx = IDX1[(G1.y.values[IDX1] == CUR) & (G1TS[IDX1] < cut_ts)]
    if len(sidx):
        teams = sorted(set(G1.hid.values[sidx]) | set(G1.aid.values[sidx])); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
        hi = np.array([ix[t] for t in G1.hid.values[sidx]]); ai = np.array([ix[t] for t in G1.aid.values[sidx]])
        o0 = np.array([M1CFG['carry'] * _prior1.get(t, (0, 0))[0] for t in teams]); d0 = np.array([M1CFG['carry'] * _prior1.get(t, (0, 0))[1] for t in teams])
        dn = G1.d.values[sidx]; w = 0.5 ** ((dn.max() - dn) / M1CFG['HL'])
        mu, h, O, D, _ = FIT1(hi, ai, EH1[sidx], EA1[sidx], w, n, o0, d0, _h01, _mu01, M1CFG['lam'], False)
        m = dict(O={t: float(O[i]) for t, i in ix.items()}, D={t: float(D[i]) for t, i in ix.items()}, h=float(h), pace=float(np.mean(PC1[sidx])), n=len(sidx))
        for t, v in _prior1.items():
            if t not in m['O']: m['O'][t] = M1CFG['carry'] * float(v[0]); m['D'][t] = M1CFG['carry'] * float(v[1])
    else:
        m = dict(O={t: M1CFG['carry'] * v[0] for t, v in _prior1.items()}, D={t: M1CFG['carry'] * v[1] for t, v in _prior1.items()}, h=float(_h01),
                 pace=float(np.mean(PC1[IDX1])), n=0)
    _M1C[int(cut_ts)] = m; return m
prog('BCL: git εκδοσεις bcl_state')
BST = sorted(git_versions('bcl_state.json', since='2026-10-05'), key=lambda v: v[1])
BCL_SPLIT = ts('2026-10-13T13:08:00Z')       # 7e96d71d3: μονο Novibet
def bcl_state_at(t):
    c = [v for v in BST if v[1] <= t]
    return c[-1] if c else BST[0]
def bcl_predict_state(st, h, a):
    m2 = st['m2']; r = m2['r']
    p2 = (r[h] - r[a] + m2['h']) if h in r and a in r else None
    m1 = st.get('m1') or {}; p1 = None
    if h in m1.get('O', {}) and a in m1.get('O', {}):
        p1 = m1['pace'] * (m1['h'] + m1['O'][h] + m1['D'][a] - m1['O'][a] - m1['D'][h]) / 100
    if p1 is None and p2 is None: return None, None, None, 0.0
    mg = p2 if p1 is None else (p1 if p2 is None else (1 - st['A']) * p1 + st['A'] * p2)
    orr = st.get('outright') or {}; ort = 0.0
    if orr.get('z'):
        z, nb = orr['z'], orr.get('nbcl', {}); r_ = (nb.get(h, 0) + nb.get(a, 0)) / 2
        ort = orr['kx'] * (z.get(h, 0.0) - z.get(a, 0.0)) * orr['k'] / (orr['k'] + r_)
    return mg + ort, p1, p2, ort
BCL_M2MEAN = float(np.mean([1.3 * PREVR[t] for t in BST[-1][2]['bcl_teams'] if t in PREVR]))
DOMCUR = collections.Counter()
for r in RCUR:
    if GRP(r[1]) == 'DOM' and r[5] is not None: DOMCUR[r[3]] += 1; DOMCUR[r[4]] += 1
def bcl_hcap(h, a, t_at):
    """αναλυση της προβλεψης με το bcl_state που ισχυε τη στιγμη t_at."""
    gt, ct, st = bcl_state_at(t_at)
    cut_ts = ts(st['built']).timestamp()
    inside = 'outright' not in st
    zin = (BZ_BOTH if ct < BCL_SPLIT else BZ_NOVI) if inside else None
    X, cnt = m2_solve(cut_ts, zin)
    i, j = BIX.get(h), BIX.get(a)
    git_mg, git_p1, git_p2, git_or = bcl_predict_state(st, h, a)
    if i is None or j is None: return None
    m2c = {k: X[k][i] - X[k][j] for k in ('LAST', 'ADJ', 'DOM', 'PRE', 'BCL', 'EURO')}
    m2home = X['tot'][BN]; p2 = X['tot'][i] - X['tot'][j] + m2home
    m1 = m1_at(cut_ts); p1 = None
    if h in m1['O'] and a in m1['O']:
        p1 = m1['pace'] * (m1['h'] + m1['O'][h] + m1['D'][a] - m1['O'][a] - m1['D'][h]) / 100
        op = lambda t: M1CFG['carry'] * _prior1.get(t, (0, 0))[0]; dp = lambda t: M1CFG['carry'] * _prior1.get(t, (0, 0))[1]
        p1_prior = m1['pace'] * (op(h) + dp(a) - op(a) - dp(h)) / 100; p1_home = m1['pace'] * m1['h'] / 100; p1_games = p1 - p1_prior - p1_home
    w1 = (1 - st['A']) if p1 is not None else 0.0; w2 = 1 - w1
    orr = st.get('outright') or {}
    if inside:
        ort = 0.0; adj = w2 * m2c['ADJ']
    else:
        z, nb = orr.get('z', {}), orr.get('nbcl', {}); r_ = (nb.get(h, 0) + nb.get(a, 0)) / 2
        ort = orr['kx'] * (z.get(h, 0.0) - z.get(a, 0.0)) * orr['k'] / (orr['k'] + r_); adj = ort
    comps = collections.OrderedDict([
        ('M1 περσινο BCL', w1 * p1_prior if p1 is not None else 0.0), ('M1 φετινα BCL', w1 * p1_games if p1 is not None else 0.0),
        ('περσινη χρονια (M2)', w2 * m2c['LAST']), ('αποδοσεις νικητη', adj), ('εγχωρια', w2 * m2c['DOM']), ('φιλικα', w2 * m2c['PRE']),
        ('BCL φετος (M2)', w2 * m2c['BCL']), ('αλλη Ευρωπη', w2 * m2c['EURO'])])
    home = (w1 * p1_home if p1 is not None else 0.0) + w2 * m2home
    model = sum(comps.values()) + home
    zz = (zin or orr.get('z') or {})
    zv = (zin or orr.get('z') or {})
    views = {'αποδοσεων': 4.5 * (zv.get(h, 0.0) - zv.get(a, 0.0)) + home, 'περσινης': 1.3 * (PREVR.get(h, 0.0) - PREVR.get(a, 0.0)) + home}
    few = any((sum(cc_.get(k_, 0) for k_ in ('DOM', 'BCL', 'EURO')) < 3) or DOMCUR[t_] == 0 for cc_, t_ in ((dict(cnt.get(h, {})), h), (dict(cnt.get(a, {})), a)))
    info = dict(few=few, views=views, st_ct=ct, built=st['built'], inside=inside, p1=p1, p2=p2, git=(git_mg, git_p1, git_p2, git_or), m2_noor=p2 - m2c['ADJ'],
                ort=ort, adj_in=m2c['ADJ'], w1=w1,
                z=(zz.get(h), zz.get(a)), last=(1.3 * PREVR.get(h, 0.0) if h in PREVR else None, 1.3 * PREVR.get(a, 0.0) if a in PREVR else None),
                m1prev=(h in _prior1, a in _prior1), cnt=(dict(cnt.get(h, {})), dict(cnt.get(a, {}))), domcur=(DOMCUR[h], DOMCUR[a]),
                lowinfo=(h in (st.get('lowinfo') or {}), a in (st.get('lowinfo') or {})),
                m1prior_net=(M1CFG['carry'] * (_prior1[h][0] - _prior1[h][1]) if h in _prior1 else None,
                             M1CFG['carry'] * (_prior1[a][0] - _prior1[a][1]) if a in _prior1 else None))
    return model, comps, home, info
def bcl_tot_state(h, a, t_at):
    gt, ct, st = bcl_state_at(t_at); tt = st.get('tot') or {}
    s = tt.get('s', {})
    if h not in s or a not in s: return None
    return collections.OrderedDict([('επιπεδο', tt['mu_bcl']), ('ομαδες (s)', s[h] + s[a])]), st['built']

# =============================== ΑΝΑΛΥΣΗ PICKS ===============================
prog('αναλυση picks')
def main_source(attr, gap, model, mc, views):
    """1) συνιστωσα που σπρωχνει ΠΡΟΣ τη διαφωνια ≥ max(1 π., 25% της διαφωνιας) → αυτη.
       2) αλλιως (ολες μικρες ή προς την αγορα = «συμπιεση»): αν μια «καθαρη θεαση» (μονο ειδικοι / μονο περσινη / μονο αποδοσεις, πληρες βαρος + εδρα)
          ειναι πιο κοντα στην αγορα απο το μοντελο → «υποβαρος <θεασης>»· αλλιως «συμπιεση (αγορα πιο ακραια)»."""
    if abs(gap) < 1.5: return 'μικρη διαφωνια (<1.5 π.)', None
    s = 1 if gap >= 0 else -1
    cand = [(k, v) for k, v in attr.items() if v is not None]
    k, v = max(cand, key=lambda kv: kv[1] * s)
    if v * s >= max(1.0, 0.25 * abs(gap)): return k, v
    better = [(lab, val) for lab, val in (views or {}).items() if val is not None and abs(val - mc) < abs(model - mc)]
    if better:
        lab, val = min(better, key=lambda lv: abs(lv[1] - mc))
        return f'υποβαρος {lab}', val - model
    return 'συμπιεση (αγορα πιο ακραια)', None
def round_key(C, g):
    return g.get('round') if C != 'BCL' else g['utc'][:10]
# μεσος ορος ανα αγωνιστικη/ημερα (για τα συνολα): μοντελο − κλεισιμο και συνιστωσες
TOTREF = {}
def tot_ref(C, rk, t_at=None):
    if (C, rk, t_at) in TOTREF: return TOTREF[(C, rk, t_at)]
    D = DATA[C]; rows = []
    for k, g in D['games'].items():
        if round_key(C, g) != rk or D['MK'][k]['ct'] is None: continue
        pg = D['pre'][k][1]
        try:
            if C == 'EL': mt, cp = el_tot(k)
            elif C == 'EC': mt, cp = ec_tot(k)
            else:
                rr = bcl_tot_state(g['hcode'], g['acode'], t_at or D['pre'][k][0] or ts(g['utc']))
                if rr is None: continue
                cp = rr[0]; mt = sum(cp.values())
        except Exception:
            continue
        rows.append(dict(mt=mt if (C == 'BCL' or pg.get('total') is None) else pg.get('total'), ct=D['MK'][k]['ct'], cp=cp))
    if not rows: TOTREF[(C, rk, t_at)] = None; return None
    ref = dict(n=len(rows), bias=float(np.mean([r['mt'] - r['ct'] for r in rows])), close=float(np.mean([r['ct'] for r in rows])),
               cp={c: float(np.mean([r['cp'][c] for r in rows])) for c in rows[0]['cp']})
    TOTREF[(C, rk, t_at)] = ref; return ref

RES = []
for x in sorted(BIG, key=lambda x: (x['C'], x['g']['utc'])):
    C = x['C']; r = x['r']; g = x['g']; code = x['code']; D = DATA[C]; mk = D['MK'][code]
    kind = 1 if r['mkt'] == 'hcap' else 2
    pre_t, pg = D['pre'][code]
    lab = r.get('bet') or f"{(r['home'] if int(r['side']) == 1 else r['away'])} {float(r['hcap']):+g}"
    rec = dict(x=x, C=C, lab=lab, kind=kind, edge=r['edge'], date=g['utc'][:10], rnd=g.get('round'))
    act = (g['hs'] - g['as_'] if kind == 1 else g['hs'] + g['as_']) if x['played'] else None
    rec['act'] = act
    if kind == 1:
        d = 1 if int(r['side']) == 1 else -1
        m_pick = -float(r['model_line']) if r.get('model_line') is not None else None
        m_pre = pg.get('margin'); mo, mc = mk['om'], mk['cm']
        try:
            if C == 'EL': model, comps, home, info = el_hcap(code); comps['απουσιες'] = float(r.get('abs_adj') or 0.0); model += comps['απουσιες']
            elif C == 'EC': model, comps, home, info = ec_hcap(code)
            else:
                rr_ = bcl_hcap(g['hcode'], g['acode'], ts(r['seen']))
                model, comps, home, info = rr_
        except Exception as e:
            prog(f'σφαλμα αναλυσης {C} {code}: {e}'); model, comps, home, info = None, {}, 0.0, {}
        attr = {k: v for k, v in comps.items()}
        ref_mkt = mc if mc is not None else mo
        gap = (model - ref_mkt) if (model is not None and ref_mkt is not None) else None
    else:
        d = 1 if str(r.get('bet', '')).startswith('Over') else -1
        m_pick = float(r['model_total']) if r.get('model_total') is not None else None
        m_pre = pg.get('total') if pg.get('total_src', 'μοντελο') == 'μοντελο' else None; mo, mc = mk['ot'], mk['ct']
        rk = round_key(C, g); ref = tot_ref(C, rk, ts(r['seen']) if C == 'BCL' else None)
        try:
            if C == 'EL':
                model, comps = el_tot(code); comps['απουσιες'] = float(r.get('abs_tot') or 0.0); model += comps['απουσιες']
            elif C == 'EC': model, comps = ec_tot(code)
            else:
                rr_ = bcl_tot_state(g['hcode'], g['acode'], ts(r['seen'])); comps = rr_[0]; model = sum(comps.values())
        except Exception as e:
            prog(f'σφαλμα συνολου {C} {code}: {e}'); model, comps = None, {}
        home = 0.0; info = dict(ref=ref)
        ref_mkt = mc if mc is not None else mo
        gap = (model - ref_mkt) if (model is not None and ref_mkt is not None) else None
        attr = {}
        if ref and gap is not None:
            attr['επιπεδο'] = ref['bias']
            for k, v in comps.items():
                if k == 'επιπεδο': continue
                attr[k] = v - ref['cp'].get(k, 0.0) if k in ref['cp'] else v
    rec.update(d=d, m_pick=m_pick, m_pre=m_pre, mo=mo, mc=mc, model=model, comps=comps, home=home, info=info, gap=gap, attr=attr,
               ol=mk['ol'] if kind == 1 else mk['otl'], cl=mk['cl'] if kind == 1 else mk['ctl'])
    if gap is not None and attr:
        rec['src'], rec['src_v'] = main_source(attr, gap, model, ref_mkt, (info or {}).get('views'))
    else:
        rec['src'], rec['src_v'] = '—', None
    rec['gap_o'] = (model - mo) if (model is not None and mo is not None) else None
    if rec['gap_o'] is not None and attr:
        attr_o = dict(attr)
        if kind == 2 and info.get('ref') and 'επιπεδο' in attr_o: attr_o['επιπεδο'] = attr['επιπεδο'] + (mc - mo if mc is not None else 0.0)   # επιπεδο vs ανοιγμα (προσεγγιση: ιδια μετακινηση)
        rec['src_o'], rec['src_o_v'] = main_source(attr_o, rec['gap_o'], model, mo, (info or {}).get('views'))
    else:
        rec['src_o'], rec['src_o_v'] = '—', None
    rec['few'] = bool(info.get('few')) if isinstance(info, dict) else False
    m_ref = m_pre if m_pre is not None else m_pick
    if act is not None and mc is not None and m_ref is not None:
        rec['closer'] = 'αγορα' if abs(act - mc) < abs(act - m_ref) else ('μοντελο' if abs(act - mc) > abs(act - m_ref) else 'ισο')
        rec['mkt_way'] = (act - mc) * (m_ref - mc) < 0
        rec['mv_model'] = (1 if m_ref >= mc else -1) * (act - mc)        # + = το πραγματικο βγηκε προς την πλευρα του μοντελου (ποντοι)
    RES.append(rec)
prog('αναλυση picks ετοιμη')

# =============================== ΕΞΟΔΟΣ A ===============================
P('=' * 120)
P(f'ΠΗΓΗ ΤΗΣ ΔΙΑΦΩΝΙΑΣ ΣΤΑ PICKS ΜΕΓΑΛΟΥ EDGE · EL / EC / BCL 2026-27 live · δημιουργηθηκε {NOW.strftime("%Y-%m-%d %H:%M")} UTC')
P('=' * 120)
P('ΤΙ ΔΕΙΧΝΕΙ: για καθε επισημο pick (πρωτη εμφανιση, οχι καταγραφη) με δηλωμενο edge ≥15%: προβλεψη ΜΟΝΤΕΛΟΥ (στο pick απο το ledger, και η')
P('  τελευταια ΠΡΙΝ το τζαμπολ απο το git) vs ΑΓΟΡΑ (Pinnacle, δικαιη γραμμη απο τις αποδοσεις: πρωτη τιμη = «ανοιγμα», τελευταια πριν το τζαμπολ = «κλεισιμο»).')
P('  ΧΑΝΤΙΚΑΠ: ολα σε «διαφορα γηπεδουχου» (+ = κερδιζει ο γηπεδουχος). ΣΥΝΟΛΑ: συνολικοι ποντοι.')
P('  ΣΥΝΙΣΤΩΣΕΣ: η μηχανη ειναι γραμμικη (ridge) ως προς την αφετηρια και τα δεδομενα, αρα η προβλεψη = ακριβες αθροισμα: καθε κομματι της αφετηριας')
P('  (περσινη χρονια / ειδικοι / φιλικα / εγχωρια / αποδοσεις) ΟΠΩΣ ΕΧΕΙ ΣΒΗΣΕΙ μετα τα φετινα ματς + τα φετινα ματς + εδρα (+ ταξιδι, απουσιες).')
P('  «αναπαρ.» = αθροισμα του αντιγραφου της μηχανης· η διαφορα του απο το git/ledger δειχνει ποσο πιστη ειναι η αναλυση (π.χ. αλλαγη δεδομενων/αρχειων μετα).')
P('  ΚΥΡΙΑ ΠΗΓΗ: η συνιστωσα (εκτος εδρας) με τη μεγαλυτερη συνεισφορα ΠΡΟΣ ΤΗΝ ΚΑΤΕΥΘΥΝΣΗ της διαφωνιας (μοντελο − κλεισιμο).')
P('  ΣΤΑ ΣΥΝΟΛΑ: «επιπεδο» = μεση διαφορα μοντελο − κλεισιμο ΟΛΩΝ των ματς της ιδιας αγωνιστικης (EL/EC) ή ημερας (BCL)· οι αλλες συνιστωσες ως')
P('  αποκλιση απο τον μεσο ορο της αγωνιστικης/ημερας (ετσι δειχνει τι ειναι ιδιαιτερο σε ΑΥΤΟ το ματς).')
P('  «πιο κοντα» = ποιος (μοντελο προ-τζαμπολ ή κλεισιμο) ηταν πιο κοντα στο πραγματικο. «προς αγορα» = το πραγματικο βγηκε απο την πλευρα της αγορας.')
P(f'  ελεγχοι αντιγραφων: EL περσινο = (w_team/v1_carry)·carry·περσι → μεγιστο σφαλμα {EL_CHK:.1e} · BCL αποδοσεις νικητη Novibet/2 βιβλια: {len(BZ_NOVI)}/{len(BZ_BOTH)} ομαδες')

def pick_head(R):
    x = R['x']; r = x['r']; g = x['g']
    res = f"{x['res']} {x['ret']:+.2f} (τελικο {g['hs']}-{g['as_']})" if x['played'] else 'ΕΚΚΡΕΜΕΙ'
    return (f"[{R['C']}] {R['date'][5:]} αγ{R['rnd']} {g['home'][:24]} – {g['away'][:24]} · {R['lab']} @{float(r['odds']):.3f} · edge {100 * R['edge']:.0f}% · {res}")
def show(R):
    P(''); P(pick_head(R))
    unit = 'γηπ. διαφορα' if R['kind'] == 1 else 'συνολο'
    P(f"   {unit}: μοντελο στο pick {f1(R['m_pick'], 1, R['kind'] == 1)} · προ-τζαμπολ (git) {f1(R['m_pre'], 1, R['kind'] == 1)} · αναπαρ. {f1(R['model'], 1, R['kind'] == 1)}"
      f" | αγορα ανοιγμα {f1(R['mo'], 1, R['kind'] == 1)} (γραμμη {R['ol']}) · κλεισιμο {f1(R['mc'], 1, R['kind'] == 1)} (γραμμη {R['cl']})"
      f" | πραγματικο {f1(R['act'], 0, R['kind'] == 1) if R['act'] is not None else '—'}"
      f"{' · πιο κοντα: ' + R['closer'] if R.get('closer') else ''}")
    cp = '  '.join(f'{k} {v:+.1f}' for k, v in R['comps'].items())
    if R['kind'] == 1:
        P(f"   συνιστωσες: {cp}  ·  εδρα {R['home']:+.1f}")
    else:
        P(f"   συνιστωσες: {cp}")
    inf = R['info']
    if R['C'] == 'EL' and R['kind'] == 1 and inf:
        P(f"   θεασεις: ΜΟΝΟ ειδικοι (πληρες βαρος + εδρα) {inf['exp_only']:+.1f} [θεση BasketNews {inf['rk'][0]}/{inf['rk'][1]}, rating {inf['rt'][0]}/{inf['rt'][1]}] · "
          f"ΜΟΝΟ περσινο τελος {inf['last_only']:+.1f} [net {inf['prevnet'][0]:+.1f}/{inf['prevnet'][1]:+.1f}] · φιλικα r {inf['pre_r'][0]:+.1f}/{inf['pre_r'][1]:+.1f} · "
          f"ματς φετος {inf['ng'][0]}/{inf['ng'][1]}")
        zz = inf['z26']; z5 = inf['z25']
        P(f"   αποδοσεις νικητη Bwin 26-27 z {f1(zz[0], 2)}/{f1(zz[1], 2)} (Δz γηπ−φιλ {f1((zz[0] or 0) - (zz[1] or 0), 2)}) · μεταβολη vs Novibet 25-26: "
          f"{f1(zz[0] - z5[0], 2) if zz[0] is not None and z5[0] is not None else '—'}/{f1(zz[1] - z5[1], 2) if zz[1] is not None and z5[1] is not None else '—'}"
          f" · ειδικοι-μονο πιο κοντα στο κλεισιμο απο το μοντελο: {'ΝΑΙ' if R['mc'] is not None and abs(inf['exp_only'] - R['mc']) < abs(R['model'] - R['mc']) else 'ΟΧΙ'}")
        if R['m_pick'] is not None and R['m_pre'] is not None:
            P(f"   (pick − προ-τζαμπολ {R['m_pick'] - R['m_pre']:+.1f} · απουσιες στο pick {R['comps'].get('απουσιες', 0):+.2f})")
    if R['C'] == 'EC' and R['kind'] == 1 and inf:
        P(f"   θεασεις: ΜΟΝΟ ειδικοι (4·z + εδρα) {inf['exp_only']:+.1f} [z {f1(inf['z'][0], 2)}/{f1(inf['z'][1], 2)}] · περσινο EC net {f1(inf['prevnet'][0])}/{f1(inf['prevnet'][1])} "
          f"(— = νεα) · φιλικα r {f1(inf['pre'][0])}/{f1(inf['pre'][1])} · εγχωρια Δ {inf['dom'][0]:+.1f}/{inf['dom'][1]:+.1f} ({inf['dmap'][0]}/{inf['dmap'][1]}) · ματς EC {inf['ng'][0]}/{inf['ng'][1]}"
          f" · ειδικοι-μονο πιο κοντα στο κλεισιμο: {'ΝΑΙ' if R['mc'] is not None and abs(inf['exp_only'] - R['mc']) < abs(R['model'] - R['mc']) else 'ΟΧΙ'}")
    if R['C'] == 'BCL' and R['kind'] == 1 and inf:
        gm = inf['git']
        P(f"   bcl_state {inf['built']} ({'αποδοσεις ΜΕΣΑ στη Μ2' if inf['inside'] else 'αποδοσεις ΕΚΤΟΣ (13/10)'}) · Μ1 {f1(inf['p1'])} (git {f1(gm[1])}) · Μ2 {f1(inf['p2'])} (git {f1(gm[2])}) · "
          f"Μ2 χωρις αποδοσεις {inf['m2_noor']:+.1f} · βαρος Μ1 {inf['w1']:.2f} · ορος εκτος {inf['ort']:+.1f} · τελικο git {f1(gm[0])}")
        c0, c1 = inf['cnt']
        fl = []
        for nm, cc, dc, lo_, mp, la, z_, m1n in ((R['x']['g']['home'], c0, inf['domcur'][0], inf['lowinfo'][0], inf['m1prev'][0], inf['last'][0], inf['z'][0], inf['m1prior_net'][0]),
                                                  (R['x']['g']['away'], c1, inf['domcur'][1], inf['lowinfo'][1], inf['m1prev'][1], inf['last'][1], inf['z'][1], inf['m1prior_net'][1])):
            tags = []
            if dc == 0: tags.append('ΧΩΡΙΣ εγχωριο στα δεδομενα')
            elif cc.get('DOM', 0) == 0: tags.append('0 εγχωρια ως τοτε')
            if sum(cc.get(k, 0) for k in ('DOM', 'BCL', 'EURO')) < 3: tags.append('ΛΙΓΑ επισημα ματς')
            if lo_: tags.append('lowinfo')
            if la is not None and abs(la - BCL_M2MEAN) >= 8: tags.append('ΜΑΚΡΙΑ απο μεσο BCL στο περσινο Μ2')
            if m1n is not None and abs(m1n) >= 10: tags.append('ΜΕΓΑΛΟ περσινο Μ1')
            fl.append(f"{nm[:20]}: εγχ {cc.get('DOM', 0)} · BCL {cc.get('BCL', 0)} · Ευρ {cc.get('EURO', 0)} · φιλ {cc.get('PRE', 0)} · περσι Μ2 {f1(la)} · "
                      f"περσι Μ1 net {f1(m1n)}{'' if mp else ' (οχι BCL περσι)'} · z {f1(z_, 2)}{(' · ' + ', '.join(tags)) if tags else ''}")
        P(f'   (περσι Μ2 = 1.3 × rating κοινης κλιμακας τελους 2025-26· μεσος ορος ομαδων BCL φετος {BCL_M2MEAN:+.1f})')
        P('   ' + ' | '.join(fl))
    if R['kind'] == 1 and inf.get('views'):
        P('   «καθαρες θεασεις» (πληρες βαρος + εδρα): ' + ' · '.join(f'μονο {k} {v:+.1f}' for k, v in inf['views'].items()) + f" · αγορα κλεισ. {f1(R['mc'])} · μοντελο {f1(R['model'])}")
    if R['kind'] == 2 and inf.get('ref'):
        ref = inf['ref']
        P(f"   αγωνιστικη/ημερα: n {ref['n']} · μεση (μοντελο − κλεισιμο) {ref['bias']:+.1f} · μεσο κλεισιμο {ref['close']:.1f} · μεσες συνιστωσες: "
          + '  '.join(f'{k} {v:.1f}' if k == 'επιπεδο' else f'{k} {v:+.1f}' for k, v in ref['cp'].items()))
    if R['gap'] is not None:
        at = '  '.join(f'{k} {v:+.1f}' for k, v in R['attr'].items()) if R['kind'] == 2 else ''
        P(f"   ΔΙΑΦΩΝΙΑ (αναπαρ. − κλεισιμο) {R['gap']:+.1f} → ΚΥΡΙΑ ΠΗΓΗ: «{R['src']}» ({f1(R['src_v'])})" + (f"  [αποδοση: {at}]" if at else '')
          + (f" · προς αγορα: {'ΝΑΙ' if R['mkt_way'] else 'ΟΧΙ'}" if 'mkt_way' in R else ''))
    if R.get('gap_o') is not None:
        P(f"   vs ΑΝΟΙΓΜΑ: διαφωνια {R['gap_o']:+.1f} → πηγη «{R['src_o']}» ({f1(R['src_o_v'])})")

for C in COMPS:
    rr = [R for R in RES if R['C'] == C]
    P(''); P('#' * 120); P(f'### A. {C} — picks edge ≥20% (μετα 15-20% αναφορα) · {len(rr)} picks'); P('#' * 120)
    for band, lo, hi in (('≥20%', .2, 9), ('15-20%', .15, .2)):
        b = [R for R in rr if lo <= R['edge'] < hi]
        P(''); P(f'---------------- {C} edge {band}: {len(b)} ----------------')
        for R in b: show(R)

# ---- ΣΥΝΟΨΗ ανα pick ----
P(''); P('#' * 120); P('### A. ΣΥΝΟΨΗ ανα pick (ταξινομηση: διοργανωση, edge)'); P('#' * 120)
P(f'{"δ":3s} {"ημ/νια":5s} {"ματς":40s} {"pick":28s} {"edge":>4s} {"αποτ":>5s} {"μοντ":>6s} {"ανοιγ":>6s} {"κλεισ":>6s} {"πραγμ":>6s} {"διαφ":>5s}  {"κυρια πηγη (κλεισ.)":28s} {"κοντα":7s} πηγη vs ανοιγμα')
for R in sorted(RES, key=lambda R: (R['C'], -R['edge'])):
    g = R['x']['g']; x = R['x']
    P(f"{R['C']:3s} {R['date'][5:]:5s} {(g['home'][:19] + '–' + g['away'][:19]):40s} {R['lab'][:28]:28s} {100 * R['edge']:3.0f}% "
      f"{(x['res'] + f'{x["ret"]:+.2f}') if x['played'] else 'εκκρ.':>5s} {f1(R['m_pre'], 1, R['kind'] == 1):>6s} {f1(R['mo'], 1, R['kind'] == 1):>6s} {f1(R['mc'], 1, R['kind'] == 1):>6s} "
      f"{(f1(R['act'], 0, R['kind'] == 1) if R['act'] is not None else '—'):>6s} {f1(R['gap']):>5s}  {R['src'][:28]:28s} {R.get('closer', '—'):7s} {R['src_o'][:28]}{' · λιγα ματς' if R['few'] else ''}")

# ---- ΣΥΓΚΕΝΤΡΩΤΙΚΑ ----
CAT = {'περσινη χρονια (M2)': 'περσινη χρονια', 'BCL φετος (M2)': 'ματς φετος', 'M1 φετινα BCL': 'ματς φετος', 'αποδοσεις νικητη': 'ειδικοι / αποδοσεις',
       'ειδικοι': 'ειδικοι / αποδοσεις', 'υποβαρος ειδικων': 'υποβαρος ειδικων / αποδοσεων', 'υποβαρος αποδοσεων': 'υποβαρος ειδικων / αποδοσεων'}
for R in RES: R['cat'] = CAT.get(R['src'], R['src']); R['cat_o'] = CAT.get(R['src_o'], R['src_o'])
def agg(rs, label):
    pl = [R for R in rs if R['x']['played']]
    if not rs: return
    c = collections.Counter(R['x']['res'] for R in pl); ret = [R['x']['ret'] for R in pl]
    roi = f"{100 * sum(ret) / len(ret):+6.1f}%" if ret else '   —  '
    se = f"±{100 * stt.pstdev(ret) / math.sqrt(len(ret)):4.1f}" if len(ret) > 1 else '     '
    gp = [abs(R['gap']) for R in rs if R['gap'] is not None]
    cl = [R for R in pl if R.get('closer')]
    mw = [R for R in pl if 'mv_model' in R]
    P(f"  {label:34s} n {len(rs):>2} (παιγμ {len(pl):>2}) · {c['W']}-{c['L']}-{c['P']:<2} · ROI {roi} {se} · μεση |διαφωνια| {np.mean(gp) if gp else float('nan'):4.1f} · "
      f"πιο κοντα αγορα {sum(R['closer'] == 'αγορα' for R in cl)}/{len(cl)} · πραγμ.−κλεισ. προς πλευρα μοντελου {np.mean([R['mv_model'] for R in mw]) if mw else float('nan'):+5.1f} π.")
P(''); P('#' * 120); P('### A. ΣΥΓΚΕΝΤΡΩΤΙΚΑ ανα ΚΥΡΙΑ ΠΗΓΗ'); P('#' * 120)
P('  (ROI στην τιμη του pick, ± τυπικο σφαλμα· «πιο κοντα αγορα» = |πραγμ − κλεισ| < |πραγμ − μοντελο προ-τζαμπολ|· «πραγμ.−κλεισ. προς πλευρα μοντελου» = μεση')
P('   αποκλιση του πραγματικου απο το κλεισιμο, με + οταν πηγε προς την πλευρα του μοντελου — κανονικα ~0 αν η αγορα ειναι σωστη)')
for band, lo, hi in (('edge ≥20%', .2, 9), ('edge 15-20%', .15, .2), ('edge ≥15% ολα', .15, 9)):
    P(''); P(f'  === {band} ===')
    b = [R for R in RES if lo <= R['edge'] < hi]
    agg(b, 'ΟΛΑ')
    for src in sorted({R['cat'] for R in b}, key=lambda s: -sum(R['cat'] == s for R in b)):
        agg([R for R in b if R['cat'] == src], src)
    P('  -- ιδιο, πηγη ως προς το ΑΝΟΙΓΜΑ --')
    for src in sorted({R['cat_o'] for R in b}, key=lambda s: -sum(R['cat_o'] == s for R in b)):
        agg([R for R in b if R['cat_o'] == src], src)
    P('  -- ανα διοργανωση × πηγη (κλεισιμο, αναλυτικες ετικετες) --')
    for C in COMPS:
        bc = [R for R in b if R['C'] == C]
        if not bc: continue
        agg(bc, f'{C} ΟΛΑ')
        for src in sorted({R['src'] for R in bc}, key=lambda s: -sum(R['src'] == s for R in bc)):
            agg([R for R in bc if R['src'] == src], f'{C} · {src}')
    P('  -- χαντικαπ / συνολα --')
    agg([R for R in b if R['kind'] == 1], 'χαντικαπ'); agg([R for R in b if R['kind'] == 2], 'συνολα')
    bb = [R for R in b if R['C'] == 'BCL' and R['kind'] == 1]
    if bb:
        P('  -- BCL χαντικαπ: «λιγα ματς» (μια ομαδα <3 επισημα ματς ή χωρις εγχωριο) --')
        agg([R for R in bb if R['few']], 'BCL με «λιγα ματς»'); agg([R for R in bb if not R['few']], 'BCL χωρις')
# ποσο απο τη διαφωνια εξηγει καθε συνιστωσα (μεσος ορος, χαντικαπ, προσημο προς τη διαφωνια)
P(''); P('  ΜΕΣΗ ΣΥΝΕΙΣΦΟΡΑ ΚΑΘΕ ΣΥΝΙΣΤΩΣΑΣ ΠΡΟΣ ΤΗΝ ΚΑΤΕΥΘΥΝΣΗ ΤΗΣ ΔΙΑΦΩΝΙΑΣ (χαντικαπ, edge ≥15%, ποντοι· + = σπρωχνει μακρια απο την αγορα):')
for C in COMPS:
    b = [R for R in RES if R['C'] == C and R['kind'] == 1 and R['gap'] is not None]
    if not b: continue
    keys = list(b[0]['comps'].keys())
    P(f"    {C} (n {len(b)}, μεση |διαφωνια| {np.mean([abs(R['gap']) for R in b]):.1f}): " +
      ' · '.join(f"{k} {np.mean([R['comps'].get(k, 0) * (1 if R['gap'] >= 0 else -1) for R in b]):+.1f}" for k in keys)
      + f" · εδρα {np.mean([R['home'] * (1 if R['gap'] >= 0 else -1) for R in b]):+.1f}")

# =============================== B. BCL ΔΙΑΓΝΩΣΤΙΚΑ ===============================
prog('B: BCL διαγνωστικα')
P(''); P('#' * 120); P('### B. BCL — ΑΚΡΙΒΕΙΑ ΦΕΤΟΣ (ολα τα παιγμενα ματς)'); P('#' * 120)
P('ΠΩΣ ΜΕΤΡΙΕΤΑΙ Η «ΠΟΙΟΤΗΤΑ ΠΡΟΒΛΕΨΗΣ»: για καθε παιγμενο ματς παιρνουμε την προβλεψη διαφορας γηπεδουχου ΠΡΙΝ το τζαμπολ και τη συγκρινουμε με')
P('  την πραγματικη διαφορα. Λαθος = πραγματικο − προβλεψη. RMSE = ριζα του μεσου τετραγωνου των λαθων (τιμωρει περισσοτερο τα μεγαλα λαθη)· MAE = μεσο')
P('  απολυτο λαθος· μεροληψια = μεσο λαθος. Το ιδιο μετρο εφαρμοζεται στη δικαιη γραμμη της αγορας (ανοιγμα/κλεισιμο, απο τις αποδοσεις Pinnacle).')
P('  Η γραμμη κλεισιματος ειναι το σημειο αναφορας: μοντελο με RMSE μεγαλυτερο απο του κλεισιματος προβλεπει χειροτερα απο την αγορα (στο ιδιο δειγμα).')
P('  Στο μπασκετ η τυχαιοτητα ενος ματς ειναι ~12 ποντοι (σ), αρα με 20-30 ματς η διαφορα RMSE ±1 ειναι μεσα στο θορυβο.')
P('  BACKTEST ΑΝΑΦΟΡΑ (bcl_engine_test / bcl_market_check, BCL 2021-26): RMSE μοντελο 12.56 · ανοιγμα 11.89 · κλεισιμο 11.82 (μοντελο +0.74 πισω)·')
P('  αγων 1-3: μοντελο 13.25 vs ανοιγμα 12.45.')
D = DATA['BCL']; BROWS_B = []
for k, g in D['games'].items():
    if g.get('hs') is None or g.get('as_') is None: continue
    pre_t, pg = D['pre'][k]; mk = D['MK'][k]
    t_at = pre_t or ts(g['utc'])
    try: rr_ = bcl_hcap(g['hcode'], g['acode'], t_at)
    except Exception as e: prog(f'B σφαλμα {k}: {e}'); rr_ = None
    if rr_ is None: continue
    model, comps, home, info = rr_
    m_bcl, m_com, mg = pg.get('m_bcl'), pg.get('m_common'), pg.get('margin')
    w1 = 0.25 if m_bcl is not None else 0.0
    if info['inside']:
        m2no = (m_com - info['adj_in']) if m_com is not None else None; ort = 0.0
    else:
        base = (0.25 * m_bcl + 0.75 * m_com) if m_bcl is not None else m_com
        ort = mg - base; m2no = m_com
    bl_no = ((w1 * m_bcl if m_bcl is not None else 0.0) + (1 - w1) * m2no) if m2no is not None else None
    hc, ac = info['cnt']
    BROWS_B.append(dict(k=k, rnd=g['round'], date=g['utc'][:10], a=g['hs'] - g['as_'], at=g['hs'] + g['as_'], m1=m_bcl, m2=m_com, bl=mg, blno=bl_no,
                        o=mk['om'], c=mk['cm'], mt=pg.get('total') if pg.get('total_src', 'μοντελο') == 'μοντελο' else None, ot=mk['ot'], ct=mk['ct'], recon=model, inside=info['inside'],
                        dom_both=(hc.get('DOM', 0) > 0 and ac.get('DOM', 0) > 0), dom_data_both=(info['domcur'][0] > 0 and info['domcur'][1] > 0),
                        orterm=ort if not info['inside'] else w1 * 0 + (1 - w1) * info['adj_in'], home=g['home'], away=g['away']))
B_ = BROWS_B
P(f'  παιγμενα ματς με προβλεψη: {len(B_)} · με κλεισιμο: {sum(r["c"] is not None for r in B_)} · με Μ1: {sum(r["m1"] is not None for r in B_)} · '
  f'αποδοσεις μεσα στη Μ2 (προ 13/10): {sum(r["inside"] for r in B_)} · αναπαρ. vs git μιξη: μεση |Δ| {np.mean([abs(r["recon"] - r["bl"]) for r in B_]):.2f} '
  f'(εκδοχες χωρις git ορο εκτος· η αναπαρ. χρησιμοποιει τον bcl_state της στιγμης)')
def errline(rows, key, lab):
    v = [r for r in rows if r.get(key) is not None]
    if not v: return f'{lab:26s} —'
    e = [r['a'] - r[key] for r in v]
    return f"{lab:26s} n {len(v):>2} · RMSE {math.sqrt(np.mean(np.square(e))):5.2f} · MAE {np.mean(np.abs(e)):5.2f} · μεροληψια {np.mean(e):+5.2f}"
SETS = [('m1', 'Μ1 μονο BCL'), ('m2', 'Μ2 μονο κοινη κλιμακα'), ('bl', 'μιξη live (με αποδοσεις)'), ('blno', 'μιξη χωρις αποδοσεις'), ('o', 'αγορα ανοιγμα'), ('c', 'αγορα κλεισιμο')]
base = [r for r in B_ if r['c'] is not None and r['o'] is not None]
P(''); P(f'  ΙΔΙΟ ΔΕΙΓΜΑ (ματς με ανοιγμα & κλεισιμο, n {len(base)}):')
for key, lab in SETS: P('    ' + errline(base, key, lab))
P('    ζευγαρωτη συγκριση με το κλεισιμο: ΔMSE = μεσο (λαθος² εκδοχης − λαθος² κλεισιματος) ± τυπικο σφαλμα → ΔRMSE')
for key, lab in SETS[:-1]:
    v = [r for r in base if r.get(key) is not None]
    dd = np.array([(r['a'] - r[key]) ** 2 - (r['a'] - r['c']) ** 2 for r in v])
    P(f"      {lab:26s} n {len(v):>2} · ΔMSE {dd.mean():+7.1f} ± {dd.std(ddof=1) / math.sqrt(len(dd)):5.1f} · ΔRMSE {math.sqrt(np.mean([(r['a'] - r[key]) ** 2 for r in v])) - math.sqrt(np.mean([(r['a'] - r['c']) ** 2 for r in v])):+.2f}")
m1s = [r for r in base if r['m1'] is not None]
P(f'  ΜΟΝΟ ματς οπου υπαρχει Μ1 (και οι δυο ομαδες BCL περσι ή με ματς BCL φετος), n {len(m1s)}:')
for key, lab in SETS: P('    ' + errline(m1s, key, lab))
P('  ΑΝΑ ΑΓΩΝΙΣΤΙΚΗ:')
for rd in sorted({r['rnd'] for r in base}):
    s = [r for r in base if r['rnd'] == rd]
    P(f'   αγων {rd} (n {len(s)}):')
    for key, lab in SETS: P('    ' + errline(s, key, lab))
P('  ΑΝΑ ΕΓΧΩΡΙΑ ΔΕΔΟΜΕΝΑ (εγχωρια ματς πριν τη στιγμη της προβλεψης):')
for lab_, f_ in (('ΚΑΙ οι δυο ομαδες με εγχωρια ματς', lambda r: r['dom_both']), ('τουλαχιστον μια ΧΩΡΙΣ', lambda r: not r['dom_both'])):
    s = [r for r in base if f_(r)]
    P(f'   {lab_} (n {len(s)}):')
    for key, lab in SETS: P('    ' + errline(s, key, lab))
P('  (ομαδες χωρις κανενα εγχωριο ματς φετος στα δεδομενα, οπου εμφανιζονται: ' +
  ', '.join(sorted({nm for r in base for nm, t in ((r['home'], 0), (r['away'], 1)) if DOMCUR[DATA['BCL']['games'][r['k']]['hcode' if t == 0 else 'acode']] == 0})) + ')')
P('  ΜΙΑ-ΜΙΑ (προ-τζαμπολ: Μ1 / Μ2 / μιξη / χωρις αποδοσεις / ανοιγμα / κλεισιμο / πραγματικο):')
for r in sorted(base, key=lambda r: r['date']):
    P(f"    {r['date'][5:]} {r['home'][:20]:20s} – {r['away'][:20]:20s} Μ1 {f1(r['m1']):>6s} Μ2 {f1(r['m2']):>6s} μιξη {f1(r['bl']):>6s} χ.απ {f1(r['blno']):>6s} "
      f"ανοιγ {f1(r['o']):>6s} κλεισ {f1(r['c']):>6s} πραγμ {r['a']:+4d}{'' if r['dom_both'] else '  [χωρις εγχωρια]'}")
# συνολα
P(''); P('  ΣΥΝΟΛΑ ανα ημερα (μοντελο προ-τζαμπολ / ανοιγμα / κλεισιμο / πραγματικο · RMSE μοντελου & κλεισιματος):')
P('  ΣΗΜΕΙΩΣΗ: στις 6/10 το μοντελο ειχε το παλιο επιπεδο (προκριματικα μεσα, ~173.8 μεσος)· απο 7/10 προκριματικα με δικο τους επιπεδο (~165).')
tb = [r for r in B_ if r['mt'] is not None and r['ct'] is not None]
for d in sorted({r['date'] for r in tb}) + ['ΟΛΑ']:
    s = tb if d == 'ΟΛΑ' else [r for r in tb if r['date'] == d]
    so = [r for r in s if r['ot'] is not None]
    rm = lambda k, ss: math.sqrt(np.mean([(r['at'] - r[k]) ** 2 for r in ss]))
    P(f"    {d:10s} n {len(s):>2} · μεσο: μοντελο {np.mean([r['mt'] for r in s]):6.1f} · ανοιγμα {np.mean([r['ot'] for r in so]) if so else float('nan'):6.1f} · "
      f"κλεισιμο {np.mean([r['ct'] for r in s]):6.1f} · πραγματικο {np.mean([r['at'] for r in s]):6.1f} · RMSE μοντελο {rm('mt', s):5.2f} / ανοιγμα {rm('ot', so) if so else float('nan'):5.2f} / κλεισιμο {rm('ct', s):5.2f} · "
      f"over κλεισιματος {sum(r['at'] > r['ct'] for r in s)}/{len(s)}")

ch = sorted(f for f, m in {f: os.path.getmtime(f) for f in os.listdir('.') if os.path.isfile(f)}.items() if f != OUTF and (f not in SNAP0 or SNAP0[f] != m))
P(''); P(f'ελεγχος: αρχεια του repo που αλλαξαν κατα την εκτελεση: {ch or "κανενα"} · χρονος {time.time() - T0:.0f}s')
builtins.open = _real_open
_real_open(OUTF, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
prog(f'γραφτηκε {OUTF} ({len(out)} γραμμες)')
