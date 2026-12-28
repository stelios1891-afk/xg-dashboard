# -*- coding: utf-8 -*-
"""ledger_view.py — Pick History / CLV tab: καθε pick του scanner με τιμη εισοδου,
κλεισιμο, CLV, τελικο σκορ, τελικα xG και «xG-value» (ποσο καλο ηταν το bet με βαση
το πως πραγματικα παιχτηκε το ματς, οχι μονο το σκορ)."""
import os, json, datetime
import html as _h
import gr_time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TLOGO = 'https://images.fotmob.com/image_resources/logo/teamlogo/{}.png'
UTC = datetime.timezone.utc


def _jsonl(path):
    out = []
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def _xg_index(current_season):
    """(hid, aid, date) -> (xg_h, xg_a) απο το teamgame_inputs.csv (μοντελο-xG ανα ματς)."""
    import pandas as pd
    idx = {}
    try:
        TG = pd.read_csv(os.path.join(ROOT, 'teamgame_inputs.csv'))
    except FileNotFoundError:
        return idx
    TG = TG[(TG.season.astype(str) == str(current_season)) & (TG.is_home == 1)]
    TGa = pd.read_csv(os.path.join(ROOT, 'teamgame_inputs.csv'))
    TGa = TGa[(TGa.season.astype(str) == str(current_season)) & (TGa.is_home == 0)]
    axg = dict(zip(TGa.mid.astype(str), TGa.xg_model))
    for r in TG.itertuples():
        xa = axg.get(str(r.mid))
        if xa is None:
            continue
        idx[(int(r.team), int(r.opp), str(r.date)[:10])] = (float(r.xg_model), float(xa))
    return idx


def prepare(current_season):
    """Ολα τα picks (settled + pending) εμπλουτισμενα με τελικα xG & xG-fair odds."""
    import picks as engine
    import clv_ledger
    settled = [b for b in _jsonl(os.path.join(ROOT, 'clv_ledger.jsonl')) if clv_ledger.counts(b)]   # 26/9: μονο εισοδοι ≤72ω
    done = {clv_ledger._bet_key(b) for b in settled}
    pending = [b for b in _jsonl(os.path.join(ROOT, 'clv_bets.jsonl'))
               if clv_ledger.counts(b) and clv_ledger._bet_key(b) not in done]
    xgi = _xg_index(current_season)
    for r in settled:
        ko = str(r.get('ko') or '')[:10]
        xg = None
        for off in (0, 1, -1):
            if ko:
                d = (datetime.date.fromisoformat(ko) + datetime.timedelta(days=off)).isoformat() \
                    if off else ko
                xg = xgi.get((r.get('hid'), r.get('aid'), d))
                if xg:
                    break
        r['xg_h'], r['xg_a'] = (round(xg[0], 2), round(xg[1], 2)) if xg else (None, None)
        r['xg_fair'] = r['xg_value'] = None
        if xg:
            try:
                dist = engine.gd_dist_dom(max(xg[0], 0.05), max(xg[1], 0.05))   # 28/9: εγχωρια = Dixon-Coles
                pw, pp = engine.p_cover(dist, r['side'], r['hcap'])
                if pw > 0:
                    fair = (1 - pp) / pw
                    r['xg_fair'] = round(fair, 2)
                    r['xg_value'] = round(r['odds'] / fair - 1, 4)
            except Exception:
                pass
    settled, pending = _first_alert(settled), _first_alert(pending)
    for fn in (_intl_rows, _euro_rows, _el_rows, lambda: _el_rows('BCL'), lambda: _el_rows('NBA'), lambda: _c7tot_rows(xgi)):     # 1/10: + EuroCup · 28/12: + συνολα εγχωριων
        try:
            s_i, p_i = fn()
            settled += s_i; pending += p_i
        except Exception:
            pass
    settled.sort(key=lambda r: str(r.get('ko') or ''), reverse=True)
    pending.sort(key=lambda r: str(r.get('ko') or ''))
    return settled, pending


def _first_alert(rows):
    """26/9/2026 (Στελιος): ΕΝΑ pick ανα ματς & πλευρα. Ο scanner γραφει νεα εγγραφη καθε φορα που αλλαζει η γραμμη
    (π.χ. Union +3 → +3.25 → +3.5 → +3.75 = 4 εγγραφες), ενω στην πραξη παιζεται μια φορα — στο ΠΡΩΤΟ alert.
    Κραταμε το πρωτο (τιμη/γραμμη τη στιγμη που ηρθε το alert)· οι μεταγενεστερες γραμμες φαινονται ως σημειωση (later).
    Το αρχειο (clv_ledger/clv_bets) μενει ακεραιο."""
    g = {}
    for r in rows:
        g.setdefault((r.get('lg'), r.get('home'), r.get('away'), str(r.get('ko'))[:16], r.get('side')), []).append(r)
    out = []
    for v in g.values():
        v.sort(key=lambda r: str(r.get('seen') or ''))
        r = dict(v[0]); r['later'] = [(x['hcap'], x['odds']) for x in v[1:]]
        out.append(r)
    return out


def _intl_xg():
    """(hid, aid, ημερα) -> (xG γηπ., xG φιλοξ.) απο το intl_matches.csv (FotMob)."""
    import csv
    idx = {}
    try:
        for m in csv.DictReader(open(os.path.join(ROOT, 'intl_matches.csv'), encoding='utf-8')):
            if m.get('has_xg') == 'True' and m.get('xg_h') and m.get('xg_a'):
                idx[(int(m['hid']), int(m['aid']), m['date'][:10])] = (float(m['xg_h']), float(m['xg_a']))
    except Exception:
        pass
    return idx


def _intl_xg_value(r, xg):
    """xG fair / xG value ενος εθνικου pick απο τα ΤΕΛΙΚΑ xG (ιδια λογικη με τα εγχωρια· over: Poisson με συνολο xG)."""
    import picks as engine, intl_pricing as ip
    r['xg_h'], r['xg_a'] = round(xg[0], 2), round(xg[1], 2)
    if r['mkt'] == 'OVER':
        fair = ip.over_fair(max(xg[0] + xg[1], 0.1), r['hcap'])
    elif r['mkt'] == 'UNDER':                         # 10/10: under UCL
        fair = ip.under_fair(max(xg[0] + xg[1], 0.1), r['hcap'])
    else:
        dist = engine.gd_dist(max(xg[0], 0.05), max(xg[1], 0.05))
        pw, pp = engine.p_cover(dist, r['side'], r['hcap'])
        fair = (1 - pp) / pw if pw > 0 else None
    if fair:
        r['xg_fair'] = round(fair, 2); r['xg_value'] = round(r['odds'] / fair - 1, 4)


# ---------- ΕΘΝΙΚΕΣ (26/9/2026, Στελιος): τα picks ΣΥΝΑΙΝΕΣΗΣ στο ιδιο ιστορικο ----------
# Τιμη = πρωτη εμφανιση (intl_picks_ledger.jsonl, Odds API) · κλεισιμο = τελευταια καταγραφη πριν τη σεντρα (intl_closing.jsonl).
# Ιδια γραμμη → CLV = τιμη/κλεισιμο − 1 (οπως τα εγχωρια). Αλλη γραμμη → ≈εκτιμηση: το κλεισιμο μεταφρασμενο στη γραμμη μας
# (AH: υπεροχη που δικαιολογει το κλεισιμο με συνολο απο το κλεισιμο O/U· over: συνολο T απο το κλεισιμο O/U), με την ιδια γκανιοτα.
def _ou_T(line, over, under):
    """συνολο γκολ T (Poisson) που δικαιολογει το κλεισιμο O/U (χωρις γκανιοτα)."""
    import intl_pricing as ip
    pi = (1 / over) / (1 / over + 1 / under)
    lo, hi = 0.3, 7.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if 1 / ip.over_fair(mid, line) < pi:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _intl_close(r, c):
    """συμπληρωνει close_line / close_odds / clv_pct ή clv_est_pct σε ενα εθνικο pick."""
    import intl_pricing as ip
    r['close_odds'] = r['clv'] = None
    if not c:
        return
    if r['mkt'] in ('OVER', 'UNDER'):                 # 10/10: + under (ευρωπαϊκα UCL)
        if not (c.get('ou_line') is not None and c.get('over') and c.get('under')):
            return
        un = r['mkt'] == 'UNDER'; fair = ip.under_fair if un else ip.over_fair
        r['close_line'] = float(c['ou_line']); r['close_odds'] = float(c['under'] if un else c['over'])
        if abs(r['close_line'] - r['hcap']) < 0.01:
            r['clv'] = round(r['odds'] - r['close_odds'], 3); r['clv_pct'] = round(r['odds'] / r['close_odds'] - 1, 4)
        else:
            T = _ou_T(r['close_line'], c['over'], c['under'])
            eq = r['close_odds'] * fair(T, r['hcap']) / fair(T, r['close_line'])
            r['close_eq'] = round(eq, 3); r['clv_est_pct'] = round(r['odds'] / eq - 1, 4)
        return
    if not (c.get('line') is not None and c.get('oh') and c.get('oa')):
        return
    cl = float(c['line'])
    r['close_line'] = cl if r['side'] == 1 else -cl
    co, co_opp = (float(c['oh']), float(c['oa'])) if r['side'] == 1 else (float(c['oa']), float(c['oh']))
    r['close_odds'] = co
    if abs(r['close_line'] - r['hcap']) < 0.01:
        r['clv'] = round(r['odds'] - co, 3); r['clv_pct'] = round(r['odds'] / co - 1, 4)
        return
    import clv_ledger
    T = _ou_T(float(c['ou_line']), c['over'], c['under']) if (c.get('ou_line') is not None and c.get('over') and c.get('under')) else 2.5
    eq = clv_ledger._equiv_close_odds(T / 2, T / 2, r['side'], r['hcap'], r['close_line'], co, co_opp, dom=False)   # εθνικες: gd_dist
    if eq:
        r['close_eq'] = round(eq, 3); r['clv_est_pct'] = round(r['odds'] / eq - 1, 4)


# ---------- ΕΥΡΩΠΑΪΚΑ (26/9/2026, Στελιος): euro_picks_ledger.jsonl — ιδιος κανονας εισοδου ≤72ω, κλεισιμο/σκορ/xG στο ιδιο το αρχειο ----------
def _c7tot_rows(xgi=None):
    """28/12/2026 (Στελιος: «τα πικ συνολων πρεπει να εμφανιζονται σαν κανονικα πικς οπως και τα χαντικαπ»): τα LIVE picks συνολων 5 ημερων
    των εγχωριων (core7_totals_picks.json — core7_totals_shadow.live_run) στο ιδιο ιστορικο. Ενα pick ανα ματς = η στιγμη του μηνυματος·
    κλεισιμο / σκορ / αποτελεσμα τα γραφει ο scanner στο ιδιο αρχειο· xG value = Poisson με το συνολο των ΤΕΛΙΚΩΝ xG (οπως τα αλλα συνολα)."""
    try:
        with open(os.path.join(ROOT, 'core7_totals_picks.json'), encoding='utf-8') as fh:
            d = json.load(fh)
    except Exception:
        return [], []
    settled, pending = [], []
    for p in (d or {}).values():
        try:
            if p.get('paper') or p.get('void'):
                continue
            over = p['side'] == 'over'
            hid, aid = [int(x) if str(x).isdigit() else x for x in (p.get('hid'), p.get('aid'))]
            r = dict(lg=p['lg'], home=p['home'], away=p['away'], hid=hid, aid=aid, ko=p['ko'], c7tot=True, mkt='OVER' if over else 'UNDER', side=0,
                     hcap=float(p['line']), odds=float(p['odds']), edge=p.get('edge'), seen=p.get('seen'), md=p.get('gw'), window=p.get('window'),
                     hours_before=p.get('hours_before'), role='total', bet_label=f"{'Over' if over else 'Under'} {float(p['line']):g}",
                     score=(p.get('score') or '').replace('-', ' - ') or None, pnl=p.get('pnl'), xg_h=None, xg_a=None, xg_fair=None, xg_value=None)
            if p.get('pnl') is None:
                pending.append(r); continue
            r['close_odds'] = r['clv'] = None
            c = p.get('close_ou')
            try:
                if c:
                    _intl_close(r, dict(ou_line=c[0], over=c[1], under=c[2]))
                elif p.get('close_line') is not None and p.get('close_odds'):
                    r['close_line'] = float(p['close_line']); r['close_odds'] = float(p['close_odds'])
                    if abs(r['close_line'] - r['hcap']) < 0.01:
                        r['clv'] = round(r['odds'] - r['close_odds'], 3); r['clv_pct'] = round(r['odds'] / r['close_odds'] - 1, 4)
            except Exception:
                r['close_odds'] = None; r['clv'] = None
            if p.get('pnl_close') is not None:
                r['pnl_close'] = p['pnl_close']
            xg = None
            for off in (0, 1, -1):
                try:
                    dd = (datetime.date.fromisoformat(str(p['ko'])[:10]) + datetime.timedelta(days=off)).isoformat()
                    xg = (xgi or {}).get((hid, aid, dd))
                except Exception:
                    xg = None
                if xg:
                    break
            if xg:
                try:
                    _intl_xg_value(r, xg)
                except Exception:
                    pass
            settled.append(r)
        except Exception:
            continue
    return settled, pending


EURO_LG = {'ChampionsLeague': 'UCL', 'EuropaLeague': 'UEL', 'ConferenceLeague': 'UECL'}


def _euro_rows():
    settled, pending = [], []
    for p in _jsonl(os.path.join(ROOT, 'euro_picks_ledger.jsonl')):
        ou = p.get('mkt') in ('OVER', 'UNDER')
        r = dict(lg=EURO_LG.get(p.get('comp'), p.get('comp')), home=p['home'], away=p['away'], hid=p.get('hid'), aid=p.get('aid'),
                 ko=p['ko'], euro=True, mkt=p.get('mkt'), side=(0 if ou else (1 if p.get('side') == 1 else -1)), hcap=float(p['line']),
                 odds=float(p['odds']), edge=p.get('edge'), seen=p.get('seen'), no_play=bool(p.get('no_play')), rule=p.get('rule'), role=p.get('role'),
                 bet_label=(f"{'Under' if p.get('mkt') == 'UNDER' else 'Over'} {float(p['line']):g}" if ou else None),
                 score=(p.get('score') or '').replace('-', ' - ') or None, pnl=p.get('pnl'),
                 xg_h=None, xg_a=None, xg_fair=None, xg_value=None)
        if p.get('pnl') is None:
            pending.append(r); continue
        c = p.get('close') or {}
        try:
            _intl_close(r, dict(line=c.get('line'), oh=c.get('oh'), oa=c.get('oa'), ou_line=c.get('tl'), over=c.get('to'), under=c.get('tu')))
        except Exception:
            r['close_odds'] = None; r['clv'] = None
        if p.get('xg_h') is not None and p.get('xg_a') is not None:
            try:
                _intl_xg_value(r, (p['xg_h'], p['xg_a']))
            except Exception:
                pass
        settled.append(r)
    return settled, pending


# ---------- ΕΥΡΩΛΙΓΚΑ (28/9/2026, Στελιος): el_clv_bets.jsonl με τους ΙΔΙΟΥΣ κανονες ----------
# Ενα pick ανα ματς & πλευρα (χαντικαπ: γηπ/φιλ · συνολο: over/under) = η ΠΡΩΤΗ εγγραφη ≤72ω πριν το τζαμπολ·
# οι μεταγενεστερες γραμμες (π.χ. +8.5 → +9.5) μονο ως σημειωση «μετα», ΟΧΙ ξεχωριστα bets.
# Αποτελεσμα = el_projections.json · κλεισιμο = τελευταια τιμη Pinnacle πριν το τζαμπολ (el_odds_hist + el_closing_backfill).
# Αλλη γραμμη στο κλεισιμο → ≈CLV: το κλεισιμο μεταφρασμενο στη γραμμη μας (κανονικη κατανομη, σ του μοντελου), ιδια γκανιοτα.
def _el_rows(comp='EL'):
    """comp='EC' (1/10/2026): EuroCup — ιδια λογικη με ec_clv_bets.jsonl / ec_projections.json / ec_odds_hist.jsonl."""
    pre, lg_ = {'EL': ('el', 'Euroleague'), 'EC': ('ec', 'EuroCup'), 'BCL': ('bcl', 'BCL'), 'NBA': ('nba', 'NBA')}[comp]
    import el_report as er
    proj = json.load(open(os.path.join(ROOT, f'{pre}_projections.json'), encoding='utf-8'))
    games = {g['code']: g for g in proj.get('games', [])}
    sm, stt = float(proj.get('sigma_margin', 11.5)), float(proj.get('sigma_total', 16.7))
    close = {}
    for c in _jsonl(os.path.join(ROOT, f'{pre}_odds_hist.jsonl')) + _jsonl(os.path.join(ROOT, f'{pre}_closing_backfill.jsonl')):
        if c.get('line') is None or c['t'] + ':00' >= c['commence'][:19]:
            continue
        if c['code'] not in close or c['t'] > close[c['code']]['t']:
            close[c['code']] = c
    grp = {}
    for b in _jsonl(os.path.join(ROOT, f'{pre}_clv_bets.jsonl')):
        d = (b.get('bet') or '').split(' ')[0] if b['mkt'] == 'total' else b['side']
        grp.setdefault((b['code'], b['mkt'], d), []).append(b)
    settled, pending = [], []
    for v in grp.values():
        v.sort(key=lambda b: b['seen'])
        def hb(b):
            ko = datetime.datetime.fromisoformat(b['when']).replace(tzinfo=UTC)
            return (ko - datetime.datetime.fromisoformat(b['seen'])).total_seconds() / 3600
        ok = [b for b in v if hb(b) <= 72]
        b = ok[0] if ok else v[-1]
        g = games.get(b['code'], {})
        tot = b['mkt'] == 'total'
        r = dict(lg=lg_, home=b['home'], away=b['away'], hid=None, aid=None, hlogo=g.get('hcrest'), alogo=g.get('acrest'),
                 ko=b['when'], bk=True, mkt=b['mkt'], side=(0 if tot else b['side']), hcap=float(b['hcap']), odds=float(b['odds']),
                 edge=b.get('edge'), seen=b['seen'], bet_label=(b.get('bet') if tot else None),
                 paper_note=(f"καταγραφη (τελευταιο 2ωρο · {b.get('late_kind') or ''})" if b.get('paper') == 'late2h' else
                             (f"καταγραφη (αουτσαιντερ 2-6ω πριν · {b.get('late_kind') or ''})" if b.get('paper') == 'late6dog' else   # 17/10
                             ("καταγραφη (σταδιακη κοντρα ≤6ω)" if b.get('paper') == 'gradual' else
                             (f"καταγραφη (κοντρα {b.get('move_open') or 0:+.1f} π. απο το ανοιγμα · {b.get('late_kind') or ''})" if b.get('paper') == 'move15' else
                              ('καταγραφη (λιγα δεδομενα: ομαδα χωρις ιστορικο, ως το 4ο ματς)' if b.get('paper') == 'lowinfo' else
                              ('καταγραφη (αργο χαντικαπ: οχι pick στην πρωτη γραμμη)' if b.get('paper') == 'late1st' else          # 27/10 BCL
                              (f"καταγραφη (συνολο μετα απο κινηση {abs(b.get('move_open') or 0):.1f} π. κοντρα)" if b.get('paper') == 'move2' else None))))))),
                 bk_paper=(b.get('paper') is True),
                 later=[(x['hcap'], x['odds']) for x in v if x['seen'] > b['seen']],
                 score=None, pnl=None, xg_h=None, xg_a=None, xg_fair=None, xg_value=None, close_odds=None, clv=None)
        if not (g.get('played') and g.get('hs') is not None):
            pending.append(r); continue
        m, t = g['hs'] - g['as_'], g['hs'] + g['as_']
        res = ((m if b['side'] == 1 else -m) + b['hcap']) if not tot else ((t - b['hcap']) if b['bet'].startswith('Over') else (b['hcap'] - t))
        r['pnl'] = (b['odds'] - 1) if res > 0 else (0.0 if res == 0 else -1.0)
        r['score'] = f"{g['hs']} - {g['as_']}"
        c = close.get(b['code'])
        try:
            if c and not tot:
                cl = c['line'] if b['side'] == 1 else -c['line']; co = c['oh'] if b['side'] == 1 else c['oa']
                r['close_line'], r['close_odds'] = cl, co
                if abs(cl - b['hcap']) < 0.01:
                    r['clv'] = round(b['odds'] - co, 3); r['clv_pct'] = round(b['odds'] / co - 1, 4)
                else:
                    mu = er.implied_mu(c['line'], c['oh'], c['oa'], sm)
                    def fair(L):
                        Lh = L if b['side'] == 1 else -L
                        pw, pp = er.cover(mu, Lh, sm); p = pw if b['side'] == 1 else 1 - pw - pp
                        return (1 - pp) / p
                    eq = co * fair(b['hcap']) / fair(cl); r['close_eq'] = round(eq, 3); r['clv_est_pct'] = round(b['odds'] / eq - 1, 4)
            elif c and tot and c.get('tl') is not None:
                over = b['bet'].startswith('Over'); co = c['to'] if over else c['tu']
                r['close_line'], r['close_odds'] = c['tl'], co
                if abs(c['tl'] - b['hcap']) < 0.01:
                    r['clv'] = round(b['odds'] - co, 3); r['clv_pct'] = round(b['odds'] / co - 1, 4)
                else:
                    mu = er.implied_mu(-c['tl'], c['to'], c['tu'], stt)
                    def fair(T):
                        po, pp = er.cover(mu, -T, stt); p = po if over else 1 - po - pp
                        return (1 - pp) / p
                    eq = co * fair(b['hcap']) / fair(c['tl']); r['close_eq'] = round(eq, 3); r['clv_est_pct'] = round(b['odds'] / eq - 1, 4)
        except Exception:
            r['close_odds'] = None; r['clv'] = None
        settled.append(r)
    return settled, pending


def _intl_rows():
    rows = [r for r in _jsonl(os.path.join(ROOT, 'intl_picks_ledger.jsonl')) if r.get('stream') == 'ΣΥΝΑΙΝΕΣΗ' and not r.get('removed')]   # removed: βγηκε απο τον Στελιο (26/9, over παλιου T)
    closing = {}
    for c in _jsonl(os.path.join(ROOT, 'intl_closing.jsonl')):
        closing[(int(c['hid']), int(c['aid']), str(c['ko'])[:10])] = c
    xgi = _intl_xg()
    settled, pending = [], []
    for p in rows:
        ko = str(p.get('ko') or '').replace(' ', 'T')
        ou = p.get('mkt') == 'OVER'
        r = dict(lg=p.get('comp'), home=p['home'], away=p['away'], hid=p.get('hid'), aid=p.get('aid'), ko=ko, intl=True,
                 mkt=p.get('mkt'), side=(0 if ou else (1 if p.get('side') == 1 else -1)), hcap=float(p['line']),
                 odds=float(p['odds']), edge=p.get('edge'), book=p.get('book'), seen=p.get('first_seen'),
                 bet_label=(f"Over {float(p['line']):g}" if ou else None), score=(p.get('result') or '').replace('-', ' - ') or None,
                 pnl=p.get('pnl'), xg_h=None, xg_a=None, xg_fair=None, xg_value=None)
        if p.get('pnl') is None:
            pending.append(r); continue
        try:
            _intl_close(r, closing.get((int(p['hid']), int(p['aid']), ko[:10])))
        except Exception:
            r['close_odds'] = None; r['clv'] = None
        xg = xgi.get((int(p['hid']), int(p['aid']), ko[:10]))
        if xg:
            try:
                _intl_xg_value(r, xg)
            except Exception:
                pass
        settled.append(r)
    return settled, pending


def summary(settled):
    pnl = [r['pnl'] for r in settled if r.get('pnl') is not None]
    # CLV: ακριβες οπου η γραμμη εμεινε ιδια, αλλιως η ≈εκτιμηση (μεταφραση στη γραμμη μας)
    clv = [r['clv_pct'] if r.get('clv_pct') is not None else r.get('clv_est_pct')
           for r in settled]
    clv = [v for v in clv if v is not None]
    xv = [r['xg_value'] for r in settled if r.get('xg_value') is not None]
    beat = sum(1 for r in settled
               if ((r.get('clv_pct') if r.get('clv_pct') is not None else r.get('clv_est_pct')) or 0) > 0)
    return dict(n=len(settled), units=sum(pnl), roi=(sum(pnl) / len(pnl) if pnl else 0),
                clv=(sum(clv) / len(clv) if clv else None), nclv=len(clv), beat=beat,
                xgv=(sum(xv) / len(xv) if xv else None), nxg=len(xv))


CSS = """
<style>
*{box-sizing:border-box;margin:0;padding:0;}
body{background:#0a0f1e;font-family:'DM Sans','Segoe UI',sans-serif;color:#e8edf8;padding:2px;}
table{width:100%;border-collapse:collapse;font-size:12px;}
th{font-size:9.5px;color:#6b7fa3;text-transform:uppercase;letter-spacing:.7px;text-align:center;
   padding:7px 6px;border-bottom:1px solid #1e2d47;position:sticky;top:0;background:#0a0f1e;}
td{padding:8px 6px;border-bottom:1px solid #121b30;text-align:center;white-space:nowrap;
   font-family:'JetBrains Mono',monospace;font-size:11.5px;color:#c7d3ea;}
td.l{text-align:left;font-family:'DM Sans',sans-serif;font-size:12.5px;}
td img{width:17px;height:17px;object-fit:contain;vertical-align:-4px;margin-right:6px;}
.pick{font-weight:700;color:#e8edf8;}
.dim{color:#5a6b8c;font-size:10px;}
.pos{color:#34d17a;font-weight:700;}
.neg{color:#e05563;font-weight:700;}
.mut{color:#6b7fa3;}
.win{background:#10251b;color:#34d17a;border:1px solid #1e4a33;border-radius:6px;padding:2px 8px;font-weight:700;}
.loss{background:#2a1418;color:#e05563;border:1px solid #4a1e26;border-radius:6px;padding:2px 8px;font-weight:700;}
.push{background:#1a2233;color:#8fa3c8;border:1px solid #26324e;border-radius:6px;padding:2px 8px;}
.half{opacity:.85;}
.pend td{opacity:.55;}
tr.day td{background:#111a2e;color:#f3c74b;font-family:'DM Sans',sans-serif;font-size:11px;font-weight:700;text-align:left;
          letter-spacing:.5px;padding:6px 8px;border-bottom:1px solid #1e2d47;}
</style>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
"""


def _res_chip(pnl, odds):
    if pnl is None:
        return '<span class="mut">—</span>'
    if pnl == 0:
        return '<span class="push">PUSH</span>'
    if pnl > 0:
        return f'<span class="win{" half" if pnl < odds - 1.01 else ""}">WIN {pnl:+.2f}</span>'
    return f'<span class="loss{" half" if pnl > -0.99 else ""}">LOSS {pnl:+.2f}</span>'


def _pct(v, flip=False):
    if v is None:
        return '<span class="mut">—</span>'
    cls = 'pos' if (v > 0) != flip else ('neg' if v != 0 else 'mut')
    return f'<span class="{cls}">{v * 100:+.1f}%</span>'


def _logo(r, home=True):
    """σημα ομαδας: FotMob (ποδοσφαιρο) ή URL απο το ιδιο το pick (Ευρωλιγκα: hlogo/alogo)."""
    u = r.get('hlogo' if home else 'alogo')
    if u:
        return f'<img src="{_h.escape(u)}">'
    tid = r.get('hid') if home else r.get('aid')
    return f'<img src="{TLOGO.format(tid)}">' if tid is not None else ''


def _later(r):
    if not r.get('later'):
        return ''
    return ('<div class="dim">μετα: ' + ' → '.join(f'{"+" if h >= 0 and not r.get("bet_label") else ""}{h:g} @{o:.2f}' for h, o in r['later']) + '</div>')


def _pick_cell(r):
    tick = '<span title="Το έπαιξα (Value Picks)">✅</span> ' if r.get('_played') else ''   # 5/11 (Στελιος): οσα πατησα «το έπαιξα»
    if r.get('bet_label'):
        return f'{tick}{"🏀" if r.get("bk") else "⚽"} {_h.escape(r["bet_label"])}' + _later(r)
    team = r['home'] if r['side'] == 1 else r['away']
    return f'{tick}{_logo(r, r["side"] == 1)}{_h.escape(team)} {"+" if r["hcap"] >= 0 else ""}{r["hcap"]:g}' + _later(r)


def _ath(ko):
    """10/10/2026 (Στελιος «η ωρα στο Pick History σε ωρα Ελλαδος»): τα αρχεια ειναι UTC → ωρα Ελλαδας (θερινη/χειμερινη σωστα)."""
    try:
        d = datetime.datetime.fromisoformat(str(ko).replace(' ', 'T').replace('Z', '+00:00')[:25])
        d = d.replace(tzinfo=UTC) if d.tzinfo is None else d
        try:
            from zoneinfo import ZoneInfo
            return d.astimezone(ZoneInfo('Europe/Athens'))
        except Exception:
            last_sun = max(datetime.date(d.year, 10, x) for x in range(25, 32) if datetime.date(d.year, 10, x).weekday() == 6)
            return d + datetime.timedelta(hours=3 if datetime.date(d.year, 3, 25) <= d.date() < last_sun else 2)
    except Exception:
        return None


def _ko_txt(r):
    a = _ath(r.get('ko'))
    ko = str(r.get('ko') or '')
    return f'{a:%Y-%m-%d %H:%M}' if a else f'{ko[:10]} {ko[11:16]}'


def _when(r):
    """ποτε μπηκε το pick (ωρες πριν τη σεντρα) + σημα «καταγραφη» για τα paper (αγωνιστικη <15, δεν παιζονται)."""
    try:
        ko = datetime.datetime.fromisoformat(str(r['ko'])[:16]).replace(tzinfo=UTC)
        se = datetime.datetime.fromisoformat(str(r['seen']).replace(' ', 'T')[:16]).replace(tzinfo=UTC)
        hb = (ko - se).total_seconds() / 3600
        t = f' · alert {hb / 24:.1f} μερ. πριν' if hb >= 48 else f' · alert {hb:.0f}ω πριν'
    except Exception:
        t = ''
    if r.get('no_play'):
        return t + ' · 👁 σκια (UEL, δεν παιζεται)'
    if r.get('paper_note'):
        return t + ' · 📝 ' + r['paper_note']
    return t + (' · 📝 καταγραφη (αγων. &lt;15)' if r.get('paper') else '')


def table_html(settled, pending):
    H = [CSS, '<table><tr>',
         '<th style="text-align:left">Ματς</th><th>Pick</th><th>Τιμη</th><th>Κλεισιμο</th>',
         '<th>CLV</th><th>Σκορ</th><th>Τελικα xG</th><th>xG fair</th><th>xG value</th><th>Αποτελεσμα</th></tr>']
    # 26/9 (Στελιος): ολα κατα ημερομηνια, το πιο μελλοντικο ΠΑΝΩ, με επικεφαλιδα ανα μερα
    _day = [None]

    def _hdr(r):
        a = _ath(r.get('ko'))
        d = f'{a:%Y-%m-%d}' if a else str(r.get('ko') or '')[:10]
        if d and d != _day[0]:
            _day[0] = d
            try:
                dd = datetime.date.fromisoformat(d)
                lab = f"{['Δευτερα', 'Τριτη', 'Τεταρτη', 'Πεμπτη', 'Παρασκευη', 'Σαββατο', 'Κυριακη'][dd.weekday()]} {dd.day}/{dd.month}/{dd.year}"
            except Exception:
                lab = d
            H.append(f'<tr class="day"><td colspan="10">{lab}</td></tr>')
    pending = sorted(pending, key=lambda r: str(r.get('ko') or ''), reverse=True)
    settled = sorted(settled, key=lambda r: str(r.get('ko') or ''), reverse=True)
    for r in pending:
        _hdr(r)
        ko = str(r.get('ko') or '')
        H.append(
            f'<tr class="pend"><td class="l">{_logo(r)}'
            f'{_h.escape(r["home"])} – {_h.escape(r["away"])}'
            f'<div class="dim">{"🌐 " if r.get("intl") else ("🇪🇺 " if r.get("euro") else ("🏀 " if r.get("bk") else ""))}{r["lg"]} · {_ko_txt(r)}{_when(r)} · ΕΚΚΡΕΜΕΙ</div></td>'
            f'<td class="pick">{_pick_cell(r)}</td>'
            f'<td>{r["odds"]:.2f}</td><td colspan="7" class="mut">παιζεται…</td></tr>')
    for r in settled:
        _hdr(r)
        ko = str(r.get('ko') or '')
        if r.get('clv') is not None:
            closes = f'{r["close_odds"]:.2f}'
            clv = _pct(r.get('clv_pct'))
        elif r.get('close_odds') is not None:
            closes = (f'{r["close_odds"]:.2f}<div class="dim">γραμμη {"+" if r["close_line"] >= 0 else ""}'
                      f'{r["close_line"]:g}</div>')
            if r.get('clv_est_pct') is not None:
                clv = '≈' + _pct(r['clv_est_pct'])     # εκτιμηση: κλεισιμο μεταφρασμενο στη γραμμη μας
            else:
                clv = '<span class="mut">αλλη γραμμη</span>'
        else:
            closes = '<span class="mut">—</span>'; clv = '<span class="mut">—</span>'
        xg = (f'{r["xg_h"]:.2f} – {r["xg_a"]:.2f}' if r.get('xg_h') is not None
              else '<span class="mut">—</span>')
        H.append(
            f'<tr><td class="l">{_logo(r)}'
            f'{_h.escape(r["home"])} – {_h.escape(r["away"])}'
            f'<div class="dim">{"🌐 " if r.get("intl") else ("🇪🇺 " if r.get("euro") else ("🏀 " if r.get("bk") else ""))}{r["lg"]} · {_ko_txt(r)}{_when(r)}</div></td>'
            f'<td class="pick">{_pick_cell(r)}</td>'
            f'<td>{r["odds"]:.2f}</td><td>{closes}</td><td>{clv}</td>'
            f'<td>{_h.escape(str(r.get("score") or "—"))}</td><td>{xg}</td>'
            f'<td>{("%.2f" % r["xg_fair"]) if r.get("xg_fair") else "—"}</td>'
            f'<td>{_pct(r.get("xg_value"))}</td>'
            f'<td>{_res_chip(r.get("pnl"), r.get("odds", 2))}</td></tr>')
    H.append('</table>')
    return ''.join(H)


def cum_fig(settled):
    """Σωρευτικες μοναδες + σωρευτικο CLV, με τη σειρα των ματς."""
    import plotly.graph_objects as go
    rows = [r for r in settled if r.get('pnl') is not None]
    rows.sort(key=lambda r: str(r.get('ko') or ''))
    if not rows:
        return None
    x = list(range(1, len(rows) + 1))
    cum = []; s = 0.0
    for r in rows:
        s += r['pnl']; cum.append(round(s, 2))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=cum, mode='lines+markers', name='Μοναδες',
                             line=dict(color='#34d17a', width=2), marker=dict(size=5)))
    def _c(r):
        v = r.get('clv_pct')
        return v if v is not None else r.get('clv_est_pct')
    cl = [r for r in rows if _c(r) is not None]
    if cl:
        s = 0.0; cc = []
        for r in rows:
            s += (_c(r) or 0) * 100; cc.append(round(s, 1))
        fig.add_trace(go.Scatter(x=x, y=cc, mode='lines', name='Σωρ. CLV %',
                                 line=dict(color='#7ea2ff', width=1.5, dash='dot'), yaxis='y2'))
    fig.update_layout(paper_bgcolor='#0a0f1e', plot_bgcolor='#0a0f1e', height=300,
                      margin=dict(l=10, r=10, t=10, b=10),
                      font=dict(color='#8fa3c8', family='DM Sans', size=11),
                      xaxis=dict(gridcolor='#121b30', title='bet #'),
                      yaxis=dict(gridcolor='#121b30', title='μοναδες', zerolinecolor='#26324e'),
                      yaxis2=dict(overlaying='y', side='right', showgrid=False, title='CLV %'),
                      legend=dict(orientation='h', y=1.12, bgcolor='rgba(0,0,0,0)'))
    return fig


# ================== 13/10/2026 (Στελιος «βελτιωση Pick History: φιλτρα, συνολα που ακολουθουν τα φιλτρα, αγορα…») ==================
VP2LG = {'ChampionsLeague': 'UCL', 'EuropaLeague': 'UEL', 'ConferenceLeague': 'UECL'}     # Value Picks → ledger
EDGE_BANDS = [(0, .06, '<6%'), (.06, .10, '6-10%'), (.10, .15, '10-15%'), (.15, .20, '15-20%'), (.20, 9, '20%+')]
HRS_BANDS = [(0, 2, '<2ω'), (2, 6, '2-6ω'), (6, 12, '6-12ω'), (12, 24, '12-24ω'), (24, 72, '24-72ω'), (72, 99999, '>72ω')]


def _dt(s):
    try:
        d = datetime.datetime.fromisoformat(str(s).replace(' ', 'T').replace('Z', '+00:00')[:25])
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    except Exception:
        return None


def _dir(r):
    lab = str(r.get('bet_label') or '')
    if lab.startswith('Over') or r.get('mkt') == 'OVER':
        return 'Over'
    if lab.startswith('Under') or r.get('mkt') == 'UNDER':
        return 'Under'
    return str(r.get('side'))


def played_index(played):
    """played_picks.json {κλειδι Value Picks: ms} → σετ (λιγκα, γηπ, φιλ, κατευθυνση, μερα)."""
    out = set()
    for k in (played or {}):
        a = str(k).split('|')
        if len(a) < 6:
            continue
        out.add((VP2LG.get(a[0], a[0]), a[1], a[2], a[4], a[5][:10]))
    return out


def enrich(rows, played=None):
    """Προσθετει σε καθε pick: _mkt (αγορα), _side (πλευρα), _status/_why (κανονικο/καταγραφη/σκια), _rule, _eband, _hrs/_hband,
    _month, _date, _played, _pnl_close (αποτελεσμα αν το ΙΔΙΟ pick παιζοταν στην τιμη κλεισιματος)."""
    P = played_index(played)
    for r in rows:
        tot = (r.get('mkt') in ('total', 'OVER', 'UNDER')) or str(r.get('bet_label') or '').startswith(('Over', 'Under'))
        h = float(r.get('hcap') or 0)
        r['_mkt'] = 'Σύνολα' if tot else ('DNB' if (r.get('euro') and abs(h) < 1e-9) else 'Χάντικαπ')
        r['_side'] = _dir(r) if tot else ('Φαβορί' if h < 0 else ('Αουτσάιντερ' if h > 0 else 'Χωρίς γραμμή (0)'))
        st_, why = 'Κανονικό', ''
        if r.get('bk'):
            if r.get('paper_note'):
                st_, why = 'Καταγραφή', r['paper_note']
            elif r.get('lg') == 'NBA' and r.get('bk_paper'):     # 20/10: μονο οσα ΠΡΑΓΜΑΤΙ μπηκαν ως καταγραφη (πριν το live 19/10)
                st_, why = 'Καταγραφή', 'NBA σε καταγραφή'
        elif r.get('euro'):
            if r.get('rule') == 'late2h':                         # 13/10: UCL χαντικαπ που πρωτοβγηκε <2ω πριν
                st_, why = 'Καταγραφή', 'τελευταίο 2ωρο (ενδεκάδες)'
            elif r.get('no_play'):
                st_, why = 'Σκιά', 'σκιά (δεν παίζεται)'
        elif not r.get('intl'):                                   # εγχωρια ποδοσφαιρα
            if r.get('rule') == 'fav714':
                if r.get('side') != 1:
                    st_, why = 'Καταγραφή', 'κοντό φαβορί 7-14 εκτός'
            elif r.get('paper'):
                st_, why = 'Καταγραφή', f"αγωνιστική {r.get('md')} (<15)"
        r['_status'], r['_why'] = st_, why
        if r.get('bk'):
            rule = f"{r['lg']} · {r['_mkt'].lower()} · {r['_side'].lower()}"
        elif r.get('euro'):
            rule = ('UEL φαβορί εντός' if r.get('rule') == 'uel_home_fav' else
                    f"{r['lg']} · χάντικαπ τελ. 2ωρο (καταγραφή)" if r.get('rule') == 'late2h' else f"{r['lg']} · {r['_side'].lower()}")
        elif r.get('intl'):
            rule = f"Εθνικές · {r['_mkt'].lower()}"
        else:
            w = r.get('window') or ''
            if r.get('c7tot'):                                   # 28/12: LIVE συνολα 5 ημερων εγχωριων
                rule = 'Σύνολα 5 ημερών 15+'
            elif r.get('rule') == 'fav714':
                rule = 'Κοντά φαβορί 7-14 ' + ('εντός' if r.get('side') == 1 else 'εκτός')
            elif w == '15+':
                rule = 'Φαβορί 15+' if r.get('role') == 'fav' else 'Dogs 15+'
            else:
                rule = (f"Dogs {w or '?'} (καταγραφή)" if (r.get('role') or 'dog') == 'dog' else f"Φαβορί {w} (καταγραφή)")
        r['_rule'] = rule
        e = r.get('edge')
        r['_eband'] = next((lab for lo, hi, lab in EDGE_BANDS if e is not None and lo <= float(e) < hi), '—')
        hb = r.get('hours_before')
        if hb is None:
            a, b = _dt(r.get('seen')), _dt(r.get('ko'))
            hb = (b - a).total_seconds() / 3600 if (a and b) else None
        r['_hrs'] = hb
        r['_hband'] = next((lab for lo, hi, lab in HRS_BANDS if hb is not None and lo <= hb < hi), '—')
        _ko = r.get('ko') or ''                       # 21/10: μερα/μηνας σε ωρα Ελλαδας (NBA 02:30 = σωστη μερα)
        r['_date'] = gr_time.date_str(_ko) if _ko else ''
        r['_month'] = r['_date'][:7]
        r['_played'] = (r.get('lg'), r.get('home'), r.get('away'), _dir(r), str(_ko)[:10]) in P   # κλειδι «το επαιξα» = UTC μερα (ιδιο με Value Picks)
        pc = None
        if r.get('pnl') is not None:
            if r.get('pnl_close') is not None:
                pc = r['pnl_close']
            else:
                oc = r.get('close_eq')
                if oc is None and r.get('close_odds') is not None and r.get('close_line') is not None \
                        and abs(float(r['close_line']) - h) < 1e-9:
                    oc = r['close_odds']
                if oc:
                    o = float(r.get('odds') or 0)
                    pc = r['pnl'] * (float(oc) - 1) / (o - 1) if (r['pnl'] > 0 and o > 1) else r['pnl']
        r['_pnl_close'] = pc
    return rows


def summary2(settled):
    """Συνολα για ΤΑ ΦΙΛΤΡΑΡΙΣΜΕΝΑ picks + ROI του ιδιου pick στην τιμη κλεισιματος."""
    s = summary(settled)
    pc = [r['_pnl_close'] for r in settled if r.get('_pnl_close') is not None]
    s['roi_close'] = (sum(pc) / len(pc)) if pc else None
    s['n_close'] = len(pc)
    s['wins'] = sum(1 for r in settled if (r.get('pnl') or 0) > 0)
    return s


def breakdown(settled, key):
    """Πινακας ανα ομαδα: picks, νικες, μοναδες, ROI, ROI στο κλεισιμο, CLV, νικες vs κλεισιμο."""
    g = {}
    for r in settled:
        g.setdefault(r.get(key) or '—', []).append(r)
    rows = []
    for k, v in g.items():
        s = summary2(v)
        rows.append({'ομάδα': k, 'picks': s['n'], 'νίκες': s['wins'], 'μονάδες': round(s['units'], 2), 'ROI %': round(s['roi'] * 100, 1),
                     'ROI στο κλείσιμο %': (round(s['roi_close'] * 100, 1) if s['roi_close'] is not None else None),
                     'CLV %': (round(s['clv'] * 100, 1) if s['clv'] is not None else None),
                     'νίκες vs κλείσιμο': (f"{s['beat']}/{s['nclv']}" if s['nclv'] else '—')})
    rows.sort(key=lambda x: -x['picks'])
    return rows


def export_rows(rows):
    """Για CSV/Excel: απλες στηλες."""
    out = []
    for r in rows:
        clv = r.get('clv_pct') if r.get('clv_pct') is not None else r.get('clv_est_pct')
        out.append({'ημερομηνία': r.get('_date'), 'πρωτάθλημα': r.get('lg'), 'γηπεδούχος': r.get('home'), 'φιλοξενούμενος': r.get('away'),
                    'αγορά': r.get('_mkt'), 'πλευρά': r.get('_side'), 'γραμμή': r.get('hcap'), 'απόδοση': r.get('odds'), 'edge': r.get('edge'),
                    'κανόνας': r.get('_rule'), 'κατάσταση': r.get('_status'), 'λόγος': r.get('_why'),
                    'ώρες πριν': (round(r['_hrs'], 1) if r.get('_hrs') is not None else None), 'το έπαιξα': r.get('_played'),
                    'σκορ': r.get('score'), 'μονάδες': r.get('pnl'),
                    'μονάδες στο κλείσιμο': (round(r['_pnl_close'], 3) if r.get('_pnl_close') is not None else None),
                    'απόδοση κλεισίματος': r.get('close_odds'), 'γραμμή κλεισίματος': r.get('close_line'), 'CLV': clv, 'xG value': r.get('xg_value')})
    return out
