"""match_data.py — 📋 Match Data (11/12/2026, Στελιος): δεικτες ομαδας απεναντι σε ΤΥΠΟ αντιπαλου vs απεναντι σε ολους.

Εμπνευση: Football Form Labs «Match Data / Key Indicators», με δυο αλλαγες (αποφαση Στελιου):
  * ΤΥΠΟΣ ΑΝΤΙΠΑΛΟΥ = θεση στη ΔΥΝΑΜΗ ΤΟΥ ΜΟΝΤΕΛΟΥ τη μερα του ματς (τροπος Γ), οχι θεση βαθμολογιας εκεινη τη στιγμη
    (στις πρωτες αγωνιστικες η βαθμολογια ειναι τυχαια — «Sunderland 5η στη 2η»).
    Δυναμη = ελαχιστα τετραγωνα πανω στις ΠΡΟ-ΑΓΩΝΑ προβλεψεις xG του μοντελου των τελευταιων 35 ημερων:
    xG γηπ − xG φιλ = εδρα + r_γηπ − r_φιλ, Σr = 0 → καταταξη: Top 6 (Π) / μεση (Μ) / κατω 6 (Κ).
  * ΠΟΣΟΣΤΑ + δειγμα αντι για καταταξη 1ος/18ος· χωρις κορνερ/καρτες/ημιχρονα.
Πηγες: match_data_hist.csv (2022/23-2025/26, στατικο — match_data_hist_build.py, τοπικα)
       φετος: data_{λιγκα}_2627.json + match_projections_archive.json (προβλεψεις) + dom_odds_hist.jsonl (Pinnacle).
"""
import os, json, html, datetime
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTC = datetime.timezone.utc
LEAGUES = ['EPL', 'LaLiga', 'SerieA', 'Bundesliga', 'Ligue1', 'Eredivisie', 'PrimeiraLiga']
CUR = '2627'
WIN = 35
COLS = ['lg', 'sea', 'mid', 'date', 'h', 'a', 'hn', 'an', 'hs', 'as_', 'xh', 'xa', 'first', 'oh', 'od', 'oa', 'ov', 'un', 'th', 'ta', 'rh', 'ra', 'hm', 'am']
TIER_LBL = {'Π': 'Top 6', 'ΠΜ': 'Πανω μισο', 'Μ': 'Μεσαιες (εξω απο Top 6 / κατω 6)', 'ΚΜ': 'Κατω μισο', 'Κ': 'Κατω 6',
            '±2': '± 2 θεσεις γυρω απο τον σημερινο', '±3': '± 3 θεσεις γυρω απο τον σημερινο', '±4': '± 4 θεσεις γυρω απο τον σημερινο',
            'ΝΕΟ': 'Νεοφωτιστοι', 'ΟΛ': 'Ολοι (χωρις φιλτρο)'}
OPP_OPTS = ['Π', 'ΠΜ', 'Μ', 'ΚΜ', 'Κ', '±2', '±3', '±4', 'ΝΕΟ']
GAMES_LBL = {'all': 'Ολα τα ματς', 'l10': 'Τελευταια 10', 'l20': 'Τελευταια 20', 'mgr': 'Με τον τωρινο προπονητη'}
MD_LBL = {'all': 'Ολες οι αγωνιστικες', 'e': 'Αγωνιστικες 1-14', 'l': 'Αγωνιστικες 15+'}
TIER_SHORT = {'Π': 'Top 6', 'Μ': 'μεσαιες', 'Κ': 'κατω 6'}
PERIODS = {'cur': ['2627'], '2': ['2526', '2627'], 'all': ['2223', '2324', '2425', '2526', '2627']}
PERIOD_LBL = {'cur': 'Φετος (2026/27)', '2': 'Περσι + φετος', 'all': 'Απο 2022/23'}


# ---------------- ματς απο τα data_*.json ----------------
def _date(s):
    return datetime.datetime.strptime(s, '%a, %b %d, %Y, %H:%M UTC').strftime('%Y-%m-%d')


def games_from_json(path):
    try:
        with open(path, encoding='utf-8') as fh:
            D = json.load(fh)
    except Exception:
        return []
    out = []
    for m in (D.values() if isinstance(D, dict) else D):
        if m.get('hs') is None or m.get('as') is None:
            continue
        h, a = int(m['home']['id']), int(m['away']['id'])
        xg = {h: 0.0, a: 0.0}; gm = []
        for s in m.get('shots') or []:
            tid = s.get('tid')
            if tid in xg and s.get('sit') != 'Penalty':
                xg[tid] += float(s.get('xg') or 0)
            if s.get('goal') and tid in xg:
                gm.append((int(s.get('min') or 0), tid))
        first = None                       # ποιος εβαλε πρωτος: μονο οταν τα γκολ των σουτ = σκορ (αυτογκολ λειπουν απο τα σουτ)
        if m['hs'] + m['as'] == 0:
            first = 0
        elif len(gm) == m['hs'] + m['as']:
            first = min(gm)[1]
        out.append(dict(mid=str(m.get('mid') or ''), date=_date(m['date']), h=h, a=a, hn=m['home']['name'], an=m['away']['name'], hs=int(m['hs']), as_=int(m['as']),
                        xh=round(xg[h], 3), xa=round(xg[a], 3), first=first, oh=None, od=None, oa=None, ov=None, un=None))
    return out


# ---------------- δυναμη μοντελου ----------------
def ratings(PP, t):
    """PP: DataFrame (date Timestamp, hid, aid, xg_h, xg_a) μιας λιγκας-σεζον. Δυναμη στη μερα t απο τις προβλεψεις [t−35, t]."""
    S = PP[(PP.date <= t) & (PP.date >= t - pd.Timedelta(days=WIN))]
    if len(S) < 8:
        S = PP[PP.date <= t].tail(40)
    if len(S) < 8:
        return {}
    teams = sorted(set(S.hid) | set(S.aid)); ix = {x: i for i, x in enumerate(teams)}
    X = np.zeros((len(S) + 1, len(teams) + 1)); y = np.zeros(len(S) + 1)
    for j, r in enumerate(S.itertuples()):
        X[j, ix[r.hid]] = 1; X[j, ix[r.aid]] = -1; X[j, -1] = 1; y[j] = r.xg_h - r.xg_a
    X[-1, :-1] = 1
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    return {x: float(b[ix[x]]) for x in teams}


def rank_of(R, team):
    if team not in R:
        return None, None
    order = sorted(R, key=lambda x: -R[x]); k = order.index(team) + 1; n = len(order)
    return ('Π' if k <= 6 else ('Κ' if k > n - 6 else 'Μ')), k


def add_tiers(G, PP):
    cache = {}
    for g in G:
        t = pd.Timestamp(g['date'])
        if t not in cache:
            cache[t] = ratings(PP, t)
        R = cache[t]
        g['th'], g['rh'] = rank_of(R, g['h'])
        g['ta'], g['ra'] = rank_of(R, g['a'])
    return G


def _archive():
    try:
        with open(os.path.join(ROOT, 'match_projections_archive.json'), encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def _arch_odds(A):
    """Τιμες απο το αρχειο προβλεψεων (παγωμενες πριν τη σεντρα): 1Χ2 + over/under 2.5 απο τις εναλλακτικες γραμμες."""
    out = {}
    for v in A.values():
        if not v.get('utc'):
            continue
        mk = v.get('_mk') or {}
        r = dict(h=mk.get('h') or v.get('mkt_hw_odds'), d=mk.get('d') or v.get('mkt_d_odds'), a=mk.get('a') or v.get('mkt_aw_odds'))
        for ln in mk.get('ou') or []:
            if len(ln) >= 3 and ln[0] == 2.5:
                r.update(ov=ln[1], un=ln[2])
        if mk.get('tl') == 2.5 and 'ov' not in r:
            r.update(ov=mk.get('to'), un=mk.get('tu'))
        out[(f"{v['home_id']}_{v['away_id']}", v['utc'][:10])] = r
    return out


def preds_cur(A=None):
    """Φετινες προ-αγωνα προβλεψεις (match_projections_archive.json)."""
    A = _archive() if A is None else A
    rows = [dict(league=v['league'], date=v['utc'][:10], hid=int(v['home_id']), aid=int(v['away_id']),
                 xg_h=float(v['home_xg']), xg_a=float(v['away_xg'])) for v in A.values() if v.get('home_xg') is not None and v.get('utc')]
    P = pd.DataFrame(rows, columns=['league', 'date', 'hid', 'aid', 'xg_h', 'xg_a'])
    P['date'] = pd.to_datetime(P.date)
    return P.sort_values('date')


def _dom_odds():
    """Τελευταια τιμη Pinnacle πριν τη σεντρα, ανα (γηπ_φιλ, ημερα)."""
    out = {}
    try:
        with open(os.path.join(ROOT, 'dom_odds_hist.jsonl'), encoding='utf-8') as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                k, ko = r.get('k'), str(r.get('ko') or '')
                if k and r.get('h') and str(r.get('t', '')) <= ko[:16]:
                    out[(k, ko[:10])] = r
    except Exception:
        pass
    return out


def load_all():
    """Ολα τα ματς (παλια + φετινα) με τυπο αντιπαλου. Επιστρεφει (DataFrame, προβλεψεις φετος)."""
    try:
        H = pd.read_csv(os.path.join(ROOT, 'match_data_hist.csv'), dtype={'sea': str})
    except Exception:
        H = pd.DataFrame(columns=COLS)
    try:
        with open(os.path.join(ROOT, 'managers_2627.json'), encoding='utf-8') as fh:
            MG = json.load(fh)
    except Exception:
        MG = {}
    A = _archive(); P = preds_cur(A); O = _dom_odds(); AO = _arch_odds(A); cur = []
    for lg in LEAGUES:
        G = games_from_json(os.path.join(ROOT, f'data_{lg}_{CUR}.json'))
        for g in G:
            key = (f"{g['h']}_{g['a']}", g['date'])
            r, q = O.get(key) or {}, AO.get(key) or {}
            if r.get('h'):                                # 1Χ2: τελευταια τιμη Pinnacle πριν τη σεντρα, αλλιως η παγωμενη του αρχειου
                g.update(oh=r.get('h'), od=r.get('d'), oa=r.get('a'))
            elif q.get('h') and q.get('d') and q.get('a'):
                g.update(oh=q['h'], od=q['d'], oa=q['a'])
            if r.get('tl') == 2.5:                       # over 2.5: κυρια γραμμη 2.5, αλλιως η εναλλακτικη 2.5 του αρχειου
                g.update(ov=r.get('to'), un=r.get('tu'))
            elif q.get('ov') and q.get('un'):
                g.update(ov=q['ov'], un=q['un'])
            mg = MG.get(g['mid']) or {}
            g.update(lg=lg, sea=CUR, hm=(mg.get('h') or [None])[0], am=(mg.get('a') or [None])[0])
        add_tiers(G, P[P.league == lg])
        cur += G
    D = pd.concat([H, pd.DataFrame(cur, columns=COLS)], ignore_index=True)
    for c in ('h', 'a', 'hs', 'as_'):
        D[c] = D[c].astype(int)
    for c in ('xh', 'xa', 'first', 'oh', 'od', 'oa', 'ov', 'un', 'rh', 'ra', 'hm', 'am'):
        D[c] = pd.to_numeric(D[c], errors='coerce')
    D = D.sort_values(['lg', 'sea', 'date']).reset_index(drop=True)
    # αριθμος ματς καθε ομαδας μεσα στη σεζον (≈ αγωνιστικη) · ομαδες ανα σεζον · νεοφωτιστοι (δεν ηταν στη λιγκα την προηγουμενη σεζον)
    L = pd.concat([D[['lg', 'sea', 'date', 'h']].rename(columns={'h': 't'}).assign(i=D.index, s='h'),
                   D[['lg', 'sea', 'date', 'a']].rename(columns={'a': 't'}).assign(i=D.index, s='a')]).sort_values(['date', 'i'])
    L['no'] = L.groupby(['lg', 'sea', 't']).cumcount() + 1
    D['gh'] = L[L.s == 'h'].set_index('i').no.reindex(D.index).values
    D['ga_'] = L[L.s == 'a'].set_index('i').no.reindex(D.index).values
    teams = L.groupby(['lg', 'sea']).t.apply(set).to_dict()
    prev = {'2223': '2122', '2324': '2223', '2425': '2324', '2526': '2425', '2627': '2526'}
    for lg in LEAGUES:
        if (lg, '2122') not in teams:
            try:
                with open(os.path.join(ROOT, f'data_{lg}_2122.json'), encoding='utf-8') as fh:
                    J = json.load(fh)
                teams[(lg, '2122')] = {int(m[x]['id']) for m in (J.values() if isinstance(J, dict) else J) for x in ('home', 'away')}
            except Exception:
                pass
    newc = {k: (v - teams[(k[0], prev[k[1]])]) if (k[0], prev.get(k[1])) in teams else set() for k, v in teams.items()}
    D['nt'] = [len(teams.get((l, s_), ())) for l, s_ in zip(D.lg, D.sea)]
    D['ph'] = [h in newc.get((l, s_), ()) for l, s_, h in zip(D.lg, D.sea, D.h)]
    D['pa'] = [a in newc.get((l, s_), ()) for l, s_, a in zip(D.lg, D.sea, D.a)]
    return D, P


def opp_mask(Y, choice, opp_rank_now=None):
    """Φιλτρο τυπου αντιπαλου πανω σε team_view/league view (στηλες ot, ork, opn, oprom)."""
    if choice in ('Π', 'Μ', 'Κ'):
        return Y.ot == choice
    if choice == 'ΠΜ':
        return Y.ork <= Y.opn / 2
    if choice == 'ΚΜ':
        return Y.ork > Y.opn / 2
    if choice and choice.startswith('±'):
        if not opp_rank_now:
            return Y.ork != Y.ork
        d = int(choice[1:])
        return (Y.ork >= opp_rank_now - d) & (Y.ork <= opp_rank_now + d)
    if choice == 'ΝΕΟ':
        return Y.oprom.astype(bool)
    return pd.Series(True, index=Y.index)


def opp_label(choice, opp_rank_now=None):
    if choice and choice.startswith('±') and opp_rank_now:
        d = int(choice[1:])
        return f'{max(1, opp_rank_now - d)}η-{opp_rank_now + d}η'
    return {'Π': 'Top 6', 'ΠΜ': 'πανω μισο', 'Μ': 'μεσαιες', 'ΚΜ': 'κατω μισο', 'Κ': 'κατω 6', 'ΝΕΟ': 'νεοφωτιστους'}.get(choice, choice)


def md_mask(Y, md):
    if md == 'e':
        return Y.gno <= 14
    if md == 'l':
        return Y.gno >= 15
    return pd.Series(True, index=Y.index)


def ratings_now(P, lg, t):
    """Δυναμη τη μερα του ματς (προβλεψεις ως τοτε, μαζι με τις ηδη παγωμενες για τα επομενα ματς της ιδιας μερας)."""
    return ratings(P[P.league == lg], pd.Timestamp(t.date()))


# ---------------- δεικτες ----------------
def _fair(*o):
    p = [1 / x for x in o]; s = sum(p)
    return [x / s for x in p]


def team_view(D, lg, team, venue, seas):
    """Ματς της ομαδας απο τη δικη της πλευρα (gf/ga/xf/xa/τυπος αντιπαλου/αγορα)."""
    S = D[(D.lg == lg) & D.sea.isin(seas)]
    out = []
    for side in (('home',) if venue == 'home' else ('away',) if venue == 'away' else ('home', 'away')):
        X = S[S.h == team] if side == 'home' else S[S.a == team]
        if not len(X):
            continue
        h = side == 'home'
        Y = pd.DataFrame(dict(date=X.date, sea=X.sea, home=h, opp=X.an if h else X.hn,
                              gf=X.hs if h else X.as_, ga=X.as_ if h else X.hs, xf=X.xh if h else X.xa, xa=X.xa if h else X.xh,
                              ot=X.ta if h else X.th, ork=X.ra if h else X.rh, opn=X.nt, oprom=X.pa if h else X.ph,
                              gno=X.gh if h else X.ga_, mgr=X.hm if h else X.am, first=X['first'],
                              ow=X.oh if h else X.oa, oh=X.oh, od=X.od, oa=X.oa, ov=X.ov, un=X.un))
        Y['sf'] = Y['first'].map(lambda f: np.nan if pd.isna(f) else float(f == team))
        Y['pw'] = [(_fair(a, b, c)[0 if h else 2] if pd.notna(a) and pd.notna(b) and pd.notna(c) else np.nan)
                   for a, b, c in zip(Y.oh, Y.od, Y.oa)]
        out.append(Y)
    if not out:
        return pd.DataFrame(columns=['date', 'sea', 'home', 'opp', 'gf', 'ga', 'xf', 'xa', 'ot', 'ork', 'opn', 'oprom', 'gno', 'mgr',
                                     'sf', 'ow', 'pw', 'ov', 'un', 'po'])
    Y = pd.concat(out).sort_values('date')
    Y['po'] = [(_fair(a, b)[0] if pd.notna(a) and pd.notna(b) else np.nan) for a, b in zip(Y.ov, Y.un)]
    return Y


def stats(S):
    n = len(S)
    if not n:
        return None
    w = (S.gf > S.ga); o25 = (S.gf + S.ga >= 3); xk = S.xf.notna()
    out = dict(n=n, W=int(w.sum()), D=int((S.gf == S.ga).sum()), L=int((S.gf < S.ga).sum()),
               win=w.mean(), o25=o25.mean(), btts=((S.gf > 0) & (S.ga > 0)).mean(), cs=(S.ga == 0).mean(), fts=(S.gf == 0).mean(),
               sf=S.sf.mean() if S.sf.notna().any() else None, nsf=int(S.sf.notna().sum()),
               xgf=S.xf[xk].mean() if xk.any() else None, xga=S.xa[xk].mean() if xk.any() else None,
               xgd=(S.xf - S.xa)[xk].mean() if xk.any() else None, gf=S.gf.mean(), ga=S.ga.mean())
    k = S.pw.notna() & S.ow.notna()
    out.update(nmk=int(k.sum()), mwin=S.pw[k].mean() if k.any() else None,
               roi_win=float(np.where(w[k], S.ow[k] - 1, -1).mean()) if k.any() else None)
    k2 = S.po.notna()
    out.update(nmo=int(k2.sum()), mo25=S.po[k2].mean() if k2.any() else None,
               roi_o25=float(np.where(o25[k2], S.ov[k2] - 1, -1).mean()) if k2.any() else None)
    return out


def league_avg(D, lg, venue, choice, seas, opp_rank_now=None, md='all'):
    """Μεσος ορος λιγκας: ομαδες στην ιδια εδρα απεναντι σε αντιπαλο του ιδιου τυπου (ιδιες αγωνιστικες)."""
    S = D[(D.lg == lg) & D.sea.isin(seas)]
    parts = []
    if venue in ('home', 'all'):
        parts.append(pd.DataFrame(dict(gf=S.hs, ga=S.as_, ot=S.ta, ork=S.ra, opn=S.nt, oprom=S.pa, gno=S.gh, xf=S.xh, xa=S.xa)))
    if venue in ('away', 'all'):
        parts.append(pd.DataFrame(dict(gf=S.as_, ga=S.hs, ot=S.th, ork=S.rh, opn=S.nt, oprom=S.ph, gno=S.ga_, xf=S.xa, xa=S.xh)))
    X = pd.concat(parts)
    X = X[opp_mask(X, choice, opp_rank_now) & md_mask(X, md)]
    if not len(X):
        return None
    return dict(n=len(X), win=(X.gf > X.ga).mean(), o25=(X.gf + X.ga >= 3).mean(), btts=((X.gf > 0) & (X.ga > 0)).mean(),
                cs=(X.ga == 0).mean(), fts=(X.gf == 0).mean(), xgf=X.xf.mean(), xga=X.xa.mean(), xgd=(X.xf - X.xa).mean())


# ---------------- HTML ----------------
CSS = """<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0f1e;font-family:'DM Sans','Segoe UI',sans-serif;color:#e8edf8;padding:2px}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
.card{background:#0f1830;border:1px solid #1e2d47;border-radius:12px;padding:10px 12px}
.hd{font-size:12px;font-weight:700;letter-spacing:.5px;color:#7ea2ff;text-transform:uppercase;margin-bottom:4px;display:flex;align-items:center;gap:8px}
.hd img{width:20px;height:20px;object-fit:contain}
.sub{font-size:11.5px;color:#8fa3c8;margin-bottom:6px;line-height:1.45}
table{border-collapse:collapse;width:100%;font-size:12.5px;table-layout:fixed}
td{padding:4px 4px;border-bottom:1px solid #16213a;white-space:normal;line-height:1.3;vertical-align:middle;word-break:break-word}
td.n{white-space:nowrap}
td.n{font-family:'JetBrains Mono',monospace;text-align:right}
tr.h td{font-size:10.5px;color:#6f82a8;border-bottom:1px solid #2a3a5c;white-space:normal;line-height:1.25;vertical-align:bottom}
tr.s td{color:#8fa3c8;font-size:11.5px}
tr.s td:first-child{padding-left:12px}
.mut{color:#6f82a8}.up{color:#34d17a}.dn{color:#f04f5a}
.pill{display:inline-block;text-align:center;border-radius:4px;font-size:11px;font-weight:700;padding:1px 5px}
.W{background:#123d2a;color:#34d17a}.D{background:#252f45;color:#b7c3dc}.L{background:#3d1820;color:#f04f5a}
.tg{display:inline-block;border-radius:4px;font-size:10.5px;padding:0 5px;background:#1a2540;color:#b7c3dc}
</style><link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">"""
TLOGO = 'https://images.fotmob.com/image_resources/logo/teamlogo/{}.png'


def esc(s):
    return html.escape(str(s if s is not None else ''))


def _pc(v):
    return '—' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{round(v * 100):.0f}%'


def _f2(v):
    return '—' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v:.2f}'


def _roi(v):
    return '—' if v is None or (isinstance(v, float) and np.isnan(v)) else f'{v * 100:+.0f}%'


def _dl(a, b, pct, good_up):
    if a is None or b is None or (isinstance(a, float) and np.isnan(a)) or (isinstance(b, float) and np.isnan(b)):
        return ''
    d = a - b
    txt = (f'{d * 100:+.0f}' if pct else f'{d:+.2f}')
    if abs(d) < (0.03 if pct else 0.10):
        return f'<span class="mut">{txt}</span>'
    return f'<span class="{"up" if (d > 0) == good_up else "dn"}">{txt}</span>'


def card_html(name, tid, venue_lbl, tl, opp_name, opp_rank, T, A, L, games, n_teams, filt_lbl=''):
    o = [f'<div class="card"><div class="hd"><img src="{TLOGO.format(tid)}">{esc(name)}</div>',
         f'<div class="sub">{esc(venue_lbl)}{(" · " + esc(filt_lbl)) if filt_lbl else ""} · αντιπαλος σε αυτο το ματς: <b style="color:#e8edf8">{esc(opp_name)}</b>'
         + (f' ({opp_rank}η απο {n_teams} στη δυναμη του μοντελου)' if opp_rank else '')
         + f'<br>Συγκρινουμε τα ματς της με αντιπαλους «{esc(tl)}» (οπως τους εβλεπε το μοντελο τη μερα του ματς) με ολα τα ματς της (ιδια φιλτρα).</div>']
    if not A:
        o.append('<div class="sub">Κανενα ματς με αυτα τα φιλτρα.</div></div>')
        return ''.join(o)
    E = T or {}
    g = lambda d, k: d.get(k) if d else None
    rows = [
        ('Νικη - Ισοπαλια - Ηττα', f"{E['W']}-{E['D']}-{E['L']}" if T else '—', f"{A['W']}-{A['D']}-{A['L']}", '', '', False),
        ('Νικη', _pc(g(T, 'win')), _pc(A['win']), _dl(g(T, 'win'), A['win'], 1, True), _pc(g(L, 'win')), False),
        ('η αγορα περιμενε νικη', _pc(g(T, 'mwin')), _pc(A['mwin']), '', '', True),
        ('ROI αν επαιζες νικη', _roi(g(T, 'roi_win')), _roi(A['roi_win']), '', '', True),
        ('Over 2.5', _pc(g(T, 'o25')), _pc(A['o25']), _dl(g(T, 'o25'), A['o25'], 1, True), _pc(g(L, 'o25')), False),
        ('η αγορα περιμενε over', _pc(g(T, 'mo25')), _pc(A['mo25']), '', '', True),
        ('ROI αν επαιζες over', _roi(g(T, 'roi_o25')), _roi(A['roi_o25']), '', '', True),
        ('Σκοραρουν και οι δυο (BTTS)', _pc(g(T, 'btts')), _pc(A['btts']), _dl(g(T, 'btts'), A['btts'], 1, True), _pc(g(L, 'btts')), False),
        ('Δεν δεχτηκε γκολ (CS)', _pc(g(T, 'cs')), _pc(A['cs']), _dl(g(T, 'cs'), A['cs'], 1, True), _pc(g(L, 'cs')), False),
        ('Δεν σκοραρε (FTS)', _pc(g(T, 'fts')), _pc(A['fts']), _dl(g(T, 'fts'), A['fts'], 1, False), _pc(g(L, 'fts')), False),
        ('Εβαλε πρωτη γκολ', _pc(g(T, 'sf')), _pc(A['sf']), _dl(g(T, 'sf'), A['sf'], 1, True), '', False),
        ('xG υπερ ανα ματς', _f2(g(T, 'xgf')), _f2(A['xgf']), _dl(g(T, 'xgf'), A['xgf'], 0, True), _f2(g(L, 'xgf')), False),
        ('xG κατα ανα ματς', _f2(g(T, 'xga')), _f2(A['xga']), _dl(g(T, 'xga'), A['xga'], 0, False), _f2(g(L, 'xga')), False),
        ('Διαφορα xG (xGD) ανα ματς', _f2(g(T, 'xgd')), _f2(A['xgd']), _dl(g(T, 'xgd'), A['xgd'], 0, True), _f2(g(L, 'xgd')), False),
        ('Γκολ υπερ – κατα ανα ματς', (_f2(T['gf']) + ' – ' + _f2(T['ga'])) if T else '—', _f2(A['gf']) + ' – ' + _f2(A['ga']), '', '', False)]
    o.append('<table><colgroup><col style="width:36%"><col style="width:17%"><col style="width:16%"><col style="width:12%"><col style="width:19%"></colgroup>'
             f'<tr class="h"><td></td><td class="n">με {tl}<br>({T["n"] if T else 0} ματς)</td><td class="n">με ολους<br>({A["n"]} ματς)</td>'
             f'<td class="n">διαφορα</td><td class="n">λιγκα: ιδια εδρα,<br>με {tl}' + (f' ({L["n"]})' if L else '') + '</td></tr>')
    for lab, a, b, c, d, sub in rows:
        o.append(f'<tr class="{"s" if sub else ""}"><td>{esc(lab)}</td><td class="n"><b>{a}</b></td><td class="n">{b}</td><td class="n">{c}</td><td class="n mut">{d}</td></tr>')
    o.append('</table>')
    nm = f"αγορα 1Χ2 σε {g(T, 'nmk') or 0}/{T['n'] if T else 0} και {A['nmk']}/{A['n']} ματς · over 2.5 σε {g(T, 'nmo') or 0} και {A['nmo']}"
    o.append(f'<div class="sub" style="margin-top:4px">Τιμες: {nm} (φετος μετραει over μονο οταν η κυρια γραμμη ηταν 2.5).'
             + (f" Πρωτο γκολ: {g(T, 'nsf') or 0} και {A['nsf']} ματς (λειπουν οσα ειχαν αυτογκολ)." if A['nsf'] < A['n'] else '') + '</div>')
    o.append(f'<div class="hd" style="margin-top:10px">Τα ματς με {tl} (νεοτερα πρωτα)</div>')
    if not len(games):
        o.append('<div class="sub">Κανενα.</div>')
    else:
        o.append('<table><colgroup><col style="width:17%"><col style="width:9%"><col style="width:38%"><col style="width:9%"><col style="width:12%"><col style="width:15%"></colgroup>'
                 '<tr class="h"><td>ημ/νια</td><td>εδρα</td><td>αντιπαλος (θεση τοτε)</td><td class="n">σκορ</td><td class="n">xG</td><td class="n">αγορα νικη</td></tr>')
        for r in games.sort_values('date', ascending=False).itertuples():
            res = 'W' if r.gf > r.ga else ('D' if r.gf == r.ga else 'L')
            xg = f'{r.xf:.1f}-{r.xa:.1f}' if pd.notna(r.xf) else '—'
            dd = datetime.date.fromisoformat(r.date).strftime('%d/%m/%y')
            o.append(f'<tr><td class="mut">{dd}</td><td class="mut">{"εντ" if r.home else "εκτ"}</td>'
                     f'<td>{esc(r.opp)} <span class="mut">({int(r.ork) if pd.notna(r.ork) else "?"}η)</span></td>'
                     f'<td class="n"><span class="pill {res}">{int(r.gf)}-{int(r.ga)}</span></td><td class="n mut">{xg}</td>'
                     f'<td class="n mut">{_pc(r.pw) if pd.notna(r.pw) else "—"}</td></tr>')
        o.append('</table>')
    o.append('</div>')
    return ''.join(o)


def page_html(left, right):
    return CSS + f'<div class="grid">{left}{right}</div>'


def height(ga, gb):
    return 760 + 30 * max(len(ga), len(gb), 1)


def ranking_html(R, names, hid, aid):
    order = sorted(R, key=lambda x: -R[x]); n = len(order)
    o = [CSS, '<div class="card"><table><colgroup><col style="width:10%"><col style="width:50%"><col style="width:20%"><col style="width:20%"></colgroup>'
         '<tr class="h"><td>θεση</td><td>ομαδα</td><td class="n">δυναμη</td><td class="n">τυπος</td></tr>']
    for k, t in enumerate(order, 1):
        tr = 'Π' if k <= 6 else ('Κ' if k > n - 6 else 'Μ')
        b = ' style="background:#16223f"' if t in (hid, aid) else ''
        o.append(f'<tr{b}><td class="mut">{k}</td><td>{esc(names.get(t, t))}</td><td class="n">{R[t]:+.2f}</td><td class="n"><span class="tg">{TIER_SHORT[tr]}</span></td></tr>')
    o.append('</table></div>')
    return ''.join(o), 60 + 27 * n
