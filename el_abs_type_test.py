# -*- coding: utf-8 -*-
"""el_abs_type_test.py — EUROLEAGUE ΣΥΝΟΛΑ: «ΠΟΙΟΣ ΛΕΙΠΕΙ» — αντιδρα ΛΙΓΟΤΕΡΟ απο οσο πρεπει η αγορα σε απουσια δημιουργου/κυριου σκορερ;
(16/12/2026, Στελιος: «η αναλυση να γινει με την υποθεση του ποιος ειναι αυτος που λειπει» — Φουρνιε/Μοντερο/Βεζενκοφ ≠ Παπανικολαου/Γουορντ).
ΔΙΑΦΟΡΑ απο τα παλια τεστ (el_absence_totals 9/10, el_pace_onoff 25/10): εκεινα συγκριναν με το ΜΟΝΤΕΛΟ, ολες οι απουσιες μαζι. Εδω: συγκριση με
  τη ΓΡΑΜΜΗ ΚΛΕΙΣΙΜΑΤΟΣ (αν η αγορα υπο-αντιδρα), απουσιες ανα ΤΥΠΟ παικτη, ΠΡΩΤΑ ματς απουσιας χωριστα.
ΔΕΙΓΜΑ: Ευρωλιγκα, κανονικη περιοδος. Γραμμες: E2021-E2025 Crown (Nowgoal) · E2026 (φετος) Pinnacle (el_pin_hist). Χωρις γραμμες: E2017-E2020
  (μονο ποντοι/κατοχες, περιγραφικα).
ΠΡΟΦΙΛ ΠΑΙΚΤΗ (μονο ματς ΠΡΙΝ απο το ματς, τελευταια 25 ματς Ευρωλιγκας/EuroCup, ≥150′· αλλιως «αγνωστος»):
  usage% = 100·(FGA + 0.44·FTA + λαθη)_παικτη / [(λεπτα παικτη / (λεπτα ομαδας/5)) · (FGA + 0.44·FTA + λαθη)_ομαδας]
  ασιστ% = 100·ασιστ / [(λεπτα παικτη / (λεπτα ομαδας/5)) · ευστοχα ομαδας − ευστοχα παικτη] · ύψος (el_player_bio).
ΑΠΟΥΣΙΑ (ιδιος ορισμος με το live): ταχτικος = επαιξε ≥3 απο τα 10 τελευταια ματς της ομαδας και ≥10′ μεσο ορο σε αυτα· δεν επαιξε σημερα.
  k = ποσα συνεχομενα ματς της ομαδας λειπει (1 = πρωτο). «ΝΕΑ» = k 1-3 · «ΜΑΚΡΙΑ» = k 4-10 · >10 αγνοειται.
ΤΥΠΟΙ (ΠΡΙΝ το τρεξιμο): Α «δημιουργος/κυριος σκορερ» = ≥20′ μ.ο. ΚΑΙ (usage ≥22% Ή ασιστ% ≥25%) ·
  Γ «ψηλος» = οχι Α, υψος ≥205 εκ. · Β «ρολος» = οι υπολοιποι (και «αγνωστος»).
ΚΑΤΗΓΟΡΙΑ ΜΑΤΣ (και οι 2 ομαδες): «Α-νεα» = τουλαχιστον μια ΝΕΑ απουσια τυπου Α · «ΒΓ-νεα» = νεες μονο Β/Γ · «καμια νεα» = καμια νεα απουσια.
ΜΕΤΡΗΣΗ: τελικο − ΔΙΚΑΙΗ γραμμη κλεισιματος (ποντοι) · τελικο − ανοιγμα · κινηση ανοιγμα→κλεισιμο · κατοχες ματς · Under στην τιμη κλεισιματος.
ΚΡΙΤΗΡΙΑ (ορισμενα ΠΡΙΝ, E2021-E2026 = 6 σεζον):
  Κ1 Α-νεα: μεσος (τελικο − κλεισιμο) < 0 με t ≤ −2 ΚΑΙ αρνητικος σε ≥4/6 σεζον.
  Κ2 ο τυπος μετραει: Α-νεα πιο αρνητικο απο ΒΓ-νεα σε ≥4/6 σεζον.
  Κ3 στοιχηματιζεται: Under στην ΤΙΜΗ ΚΛΕΙΣΙΜΑΤΟΣ στα Α-νεα ROI > 0 ΚΑΙ θετικο σε ≥4/6 σεζον (στο κλεισιμο η ειδηση ειναι σιγουρα γνωστη).
  Περνα μονο αν Κ1 & Κ2 & Κ3. Φετος (E2026) περιεχει τα ματς του Ολυμπιακου που γεννησαν την ιδεα → δειχνεται και χωρις αυτα.
Εξοδος: el_abs_type_out.txt"""
import sys, json, pickle, collections, math, glob
import numpy as np, pandas as pd
from statistics import NormalDist
sys.stdout.reconfigure(encoding='utf-8')
out = []
def P(s=''): print(s, flush=True); out.append(str(s))
N = NormalDist(); ST = 16.7
BIO = json.load(open('el_player_bio.json', encoding='utf-8'))
def hgt(pid):
    b = BIO.get(pid); h = b.get('h') if b else None
    return h if h else None
# ---------------- ματς με box παικτων ----------------
# p = [id, ονομα, βασικος, λεπτα, ποντοι, 2π εο, 2π επ, 3π εο, 3π επ, βολ εο, βολ επ, επ.ριμπ, αμ.ριμπ, ασιστ, κλεψ, λαθη, κοψ, φαουλ, PIR, +/-]
GAMES = []   # dict(key, season, comp, utc, phase, hcode, acode, hs, as_, team: {code: {pid: (min, fga, fta, tov, ast, fgm)}}, tstat: {code: (...)})
PL = json.load(open('el_players.json', encoding='utf-8'))
for k, g in PL.items():
    if 'ph' not in g or 'pa' not in g or g.get('hs') is None: continue
    tm, ts = {}, {}
    for side, tc, ss in (('ph', 'hcode', 'h'), ('pa', 'acode', 'a')):
        tm[g[tc]] = {p[0].strip(): (p[3] or 0.0, (p[6] or 0) + (p[8] or 0), p[10] or 0, p[15] or 0, p[13] or 0, (p[5] or 0) + (p[7] or 0)) for p in g[side] if (p[3] or 0) > 0}
        t = g[ss]; ts[g[tc]] = (t['fga2'] + t['fga3'], t['fta'], t['tov'], t['fgm2'] + t['fgm3'], t['orb'])
    GAMES.append(dict(key=k, season=g['season'], comp=g['comp'], utc=g['utc'], phase=g['phase'], hcode=g['hcode'], acode=g['acode'], hs=g['hs'], as_=g['as_'], team=tm, tstat=ts, tmin=g.get('min') or 200.0))
def mmss(s):
    try:
        a, b = str(s).split(':'); return int(a) + int(b) / 60
    except Exception: return 0.0
BOX = json.load(open('el_box.json', encoding='utf-8'))
for k, g in BOX.items():
    if not k.startswith('E2026') or g.get('hs') is None: continue
    try: st = json.load(open(f'el_pbp/{k}.json', encoding='utf-8'))['box']['Stats']
    except Exception: continue
    tm, ts = {}, {}
    for t in st:
        ps = t['PlayersStats']; code = (ps[0]['Team'] or '').strip() if ps else None
        if code not in (g['hcode'], g['acode']): continue
        tm[code] = {}
        for x in ps:
            mn = mmss(x.get('Minutes'))
            if mn <= 0: continue
            tm[code][x['Player_ID'].strip()] = (mn, x['FieldGoalsAttempted2'] + x['FieldGoalsAttempted3'], x['FreeThrowsAttempted'], x['Turnovers'], x['Assistances'], x['FieldGoalsMade2'] + x['FieldGoalsMade3'])
    if len(tm) < 2: continue
    for code, ss in ((g['hcode'], 'h'), (g['acode'], 'a')):
        t = g[ss]; ts[code] = (t['fga2'] + t['fga3'], t['fta'], t['tov'], t['fgm2'] + t['fgm3'], t['orb'])
    GAMES.append(dict(key=k, season='E2026', comp='E', utc=g['utc'], phase=g['phase'], hcode=g['hcode'], acode=g['acode'], hs=g['hs'], as_=g['as_'], team=tm, tstat=ts, tmin=g.get('min') or 200.0))
GAMES.sort(key=lambda g: g['utc'])
P(f"ματς με box παικτων: {len(GAMES)} · " + ' '.join(f'{s}:{n}' for s, n in sorted(collections.Counter(g['season'] for g in GAMES if g['comp'] == 'E').items())))
# ---------------- προφιλ παικτη (κυλιομενα, μονο παρελθον) ----------------
HIST = collections.defaultdict(lambda: collections.deque(maxlen=25))   # pid -> (min, fga, fta, tov, ast, fgm, team_plays_per_min, team_fgm_per_min)
def profile(pid):
    H = HIST.get(pid)
    if not H: return None
    m = sum(x[0] for x in H)
    if m < 150: return None
    pl = sum(x[1] + 0.44 * x[2] + x[3] for x in H); tp = sum(x[0] * x[6] for x in H)          # ομαδικα plays οσο «αναλογουν» στα λεπτα του (×5 μεσα)
    fg = sum(x[5] for x in H); tf = sum(x[0] * x[7] for x in H); a = sum(x[4] for x in H)
    return dict(usg=100 * pl / tp if tp > 0 else 0, ast=100 * a / (tf - fg) if tf - fg > 0 else 0)
TEAMLOG = collections.defaultdict(list)   # (season, team) -> list of {pid: min}
ROWS = []
for g in GAMES:
    ab = {}
    for code in (g['hcode'], g['acode']):
        lg = TEAMLOG[(g['season'], code)]; last = lg[-10:]; cur = g['team'].get(code, {})
        res = []
        if len(last) >= 3:
            cnt = collections.defaultdict(list)
            for d in last:
                for pid, mn in d.items(): cnt[pid].append(mn)
            for pid, ms in cnt.items():
                if len(ms) < 3 or np.mean(ms) < 10 or pid in cur: continue
                k = 0
                for d in reversed(lg):
                    if pid in d: break
                    k += 1
                k += 1
                if k > 10: continue
                pr = profile(pid); mavg = float(np.mean(ms)); h = hgt(pid)
                if pr and mavg >= 20 and (pr['usg'] >= 22 or pr['ast'] >= 25): typ = 'Α'
                elif h and h >= 205: typ = 'Γ'
                else: typ = 'Β'
                res.append(dict(pid=pid, k=k, typ=typ, mavg=mavg, usg=pr['usg'] if pr else None, ast=pr['ast'] if pr else None, h=h))
        ab[code] = res
    if g['comp'] == 'E' and g['phase'] == 'RS':
        poss = sum(g['tstat'][c][0] - g['tstat'][c][4] + g['tstat'][c][2] + 0.44 * g['tstat'][c][1] for c in g['tstat']) / 2 * 200 / g['tmin']
        ROWS.append(dict(key=g['key'], season=g['season'], utc=g['utc'], hcode=g['hcode'], acode=g['acode'], tot=g['hs'] + g['as_'], poss=poss, ab=ab))
    # ενημερωση ιστορικου
    for code in (g['hcode'], g['acode']):
        cur = g['team'].get(code, {}); TEAMLOG[(g['season'], code)].append({pid: v[0] for pid, v in cur.items()})
        tsum = g['tstat'].get(code); tmin = g['tmin']
        if not tsum: continue
        tppm = (tsum[0] + 0.44 * tsum[1] + tsum[2]) / tmin * 5 / 5    # plays ομαδας ανα λεπτο-ομαδας (λεπτα ομαδας = 5×λεπτα ματς)
        tppm = (tsum[0] + 0.44 * tsum[1] + tsum[2]) / (tmin / 5); tfpm = tsum[3] / (tmin / 5)
        for pid, v in cur.items(): HIST[pid].append((v[0], v[1], v[2], v[3], v[4], v[5], tppm, tfpm))
R = pd.DataFrame(ROWS)
# ---------------- γραμμες ----------------
L = {r['key']: r for r in pickle.load(open('el_abs_type_lines.pkl', 'rb'))}
def fair(Lx, oo, ou):
    p = (1 / oo) / (1 / oo + 1 / ou); return Lx + ST * N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))
pin = collections.defaultdict(list)
for ln in open('el_pin_hist.jsonl', encoding='utf-8'):
    r = json.loads(ln); t = r.get('tot') or {}
    if t.get('line') is None or not t.get('oo') or not t.get('ou'): continue
    if r['t'][:16] > r['start'][:16].replace('Z', ''): continue
    pin[r['code']].append((r['t'], t['line'], t['oo'], t['ou']))
for code, v in pin.items():
    v.sort(); o, c = v[0], v[-1]
    L[f'E2026_{code}'] = dict(oL=o[1], oO=o[2], oU=o[3], oF=fair(o[1], o[2], o[3]), cL=c[1], cO=c[2], cU=c[3], cF=fair(c[1], c[2], c[3]))
for col in ('oL', 'oF', 'oU', 'cL', 'cF', 'cU'): R[col] = [L.get(k, {}).get(col, np.nan) for k in R.key]
R['dc'] = R.tot - R.cF; R['do'] = R.tot - R.oF; R['mv'] = R.cF - R.oF
R['u_close'] = np.where(R.tot < R.cL, R.cU - 1, np.where(R.tot == R.cL, 0.0, -1.0))
R['u_open'] = np.where(R.tot < R.oL, R.oU - 1, np.where(R.tot == R.oL, 0.0, -1.0))
def cat(ab):
    new = [a for v in ab.values() for a in v if a['k'] <= 3]
    if any(a['typ'] == 'Α' for a in new): return 'Α-νεα'
    if new: return 'ΒΓ-νεα'
    lon = [a for v in ab.values() for a in v if 4 <= a['k'] <= 10]
    return 'Α-μακρια' if any(a['typ'] == 'Α' for a in lon) else 'καμια νεα'
R['cat'] = [cat(a) for a in R.ab]
R['oly'] = (R.season == 'E2026') & ((R.hcode == 'OLY') | (R.acode == 'OLY'))
# ---------------- ελεγχος: Ολυμπιακος φετος ----------------
P('\nΕΛΕΓΧΟΣ ΟΡΙΣΜΟΥ — Ολυμπιακος φετος (νεες/μακριες απουσιες ΟΣΦ, τυπος, usage%, ασιστ%):')
for r in R[R.oly].itertuples():
    a = [f"{x['pid']} k{x['k']} {x['typ']} usg {x['usg'] or 0:.0f} ast {x['ast'] or 0:.0f}" for x in r.ab.get('OLY', [])]
    P(f"  {r.key} {r.hcode}-{r.acode} τελ {r.tot} κλεισ {r.cL} · κατηγορια {r.cat} · " + ('; '.join(a) or '—'))
NAMES = {}
for g in PL.values():
    for side in ('ph', 'pa'):
        for p in g.get(side, []): NAMES[p[0].strip()] = p[1]
# ---------------- αποτελεσματα ----------------
SE = ['E2021', 'E2022', 'E2023', 'E2024', 'E2025', 'E2026']
def tstat(x): return x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if len(x) > 2 else float('nan')
def line(X, lab):
    X = X.dropna(subset=['cF'])
    per = {s: X[X.season == s] for s in SE}
    P(f"  {lab:28s}: {len(X):4d} ματς · τελικο−κλεισ {X.dc.mean():+5.2f} (t {tstat(X.dc):+.1f}) · τελικο−ανοιγ {X.do.mean():+5.2f} · κινηση {X.mv.mean():+5.2f} · "
      f"κατοχες {X.poss.mean():5.1f} · Under κλεισ {100 * X.u_close.mean():+5.1f}% ({X.u_close.sum():+.1f}μ) · Under ανοιγ {100 * X.u_open.mean():+5.1f}%")
    P(f"  {'':28s}  ανα σεζον τελικο−κλεισ: " + ' · '.join(f"{s[3:]}: {per[s].dc.mean():+.1f} ({len(per[s])})" for s in SE if len(per[s])))
    return {s: per[s] for s in SE}
P('\n=== ΚΑΤΗΓΟΡΙΕΣ ΜΑΤΣ (E2021-E2026, ματς με γραμμη) ===')
cats = {}
for c in ('Α-νεα', 'ΒΓ-νεα', 'Α-μακρια', 'καμια νεα'): cats[c] = line(R[R.cat == c], c)
line(R[(R.cat == 'Α-νεα') & ~R.oly], 'Α-νεα ΧΩΡΙΣ ΟΣΦ φετος')
P('\n--- λεπτομερεια Α-νεα: k=1 μονο · Α στον γηπεδουχο/φιλοξενουμενο · 2+ Α απουσιες ---')
def has(ab, f): return any(f(a) for v in ab.values() for a in v)
line(R[R.ab.apply(lambda ab: has(ab, lambda a: a['typ'] == 'Α' and a['k'] == 1))], 'Α με k=1')
line(R[R.ab.apply(lambda ab: sum(1 for v in ab.values() for a in v if a['typ'] == 'Α' and a['k'] <= 3) >= 2)], '2+ Α νεες')
line(R[R.ab.apply(lambda ab: has(ab, lambda a: a['typ'] == 'Β' and a['k'] <= 3)) & (R.cat == 'ΒΓ-νεα')], 'μονο Β/Γ: με Β')
# ---------------- κριτηρια ----------------
A = R[(R.cat == 'Α-νεα')].dropna(subset=['cF']); BG = R[(R.cat == 'ΒΓ-νεα')].dropna(subset=['cF'])
k1n = sum(A[A.season == s].dc.mean() < 0 for s in SE); k1 = tstat(A.dc) <= -2 and k1n >= 4
k2n = sum(A[A.season == s].dc.mean() < BG[BG.season == s].dc.mean() for s in SE); k2 = k2n >= 4
k3n = sum(A[A.season == s].u_close.sum() > 0 for s in SE); k3 = A.u_close.mean() > 0 and k3n >= 4
P(f"\nΚΡΙΤΗΡΙΑ: Κ1 Α-νεα {A.dc.mean():+.2f} π. t {tstat(A.dc):+.1f}, αρνητικο {k1n}/6 {'✓' if k1 else '✗'} · "
  f"Κ2 Α < ΒΓ σε {k2n}/6 {'✓' if k2 else '✗'} · Κ3 Under κλεισ ROI {100 * A.u_close.mean():+.1f}%, θετικο {k3n}/6 {'✓' if k3 else '✗'}  →  "
  f"{'ΠΕΡΝΑΕΙ' if (k1 and k2 and k3) else 'ΔΕΝ ΠΕΡΝΑΕΙ'}")
# ---------------- χωρις γραμμες (ανεξαρτητες σεζον) ----------------
P('\n=== E2017-E2020 (χωρις γραμμες): κατοχες & ποντοι vs μεσος ιδιας σεζον ===')
for s in ('E2017', 'E2018', 'E2019', 'E2020'):
    X = R[R.season == s]; m_t, m_p = X.tot.mean(), X.poss.mean()
    P(f"  {s}: " + ' · '.join(f"{c} {X[X.cat == c].tot.mean() - m_t:+.1f}π/{X[X.cat == c].poss.mean() - m_p:+.1f}κατ ({(X.cat == c).sum()})" for c in ('Α-νεα', 'ΒΓ-νεα', 'καμια νεα')))
P('\nΠοσο συχνα: ' + ' · '.join(f"{c} {100 * (R.cat == c).mean():.0f}%" for c in ('Α-νεα', 'ΒΓ-νεα', 'Α-μακρια', 'καμια νεα')))
open('el_abs_type_out.txt', 'w', encoding='utf-8').write('\n'.join(out))
