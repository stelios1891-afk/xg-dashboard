# -*- coding: utf-8 -*-
"""my_bets_compare.py — My Bets vs picks του μοντελου (Pick History) (3/12/2026, Στελιος).
Καθε εντολη (στοιχημα) → μια ετικετα:
  «Pick μοντέλου» = ιδιο ματς, ιδια αγορα, ΙΔΙΑ πλευρα — ΟΠΟΙΑΔΗΠΟΤΕ γραμμη (pick +5.5, εγω +5 → παραμενει κοινο· κραταμε τη διαφορα)
  «Κόντρα στο pick» = ιδιο ματς & αγορα, αντιθετη πλευρα
  «Δική μου επιλογή» = δεν υπηρχε pick σε αυτο το ματς/αγορα
Live στοιχηματα = παντα «δική μου» (τα picks ειναι pregame).
Ματς = ιδια μερα (±1) + κοινη λεξη στο ονομα γηπεδουχου ΚΑΙ φιλοξενουμενου (ονοματα broker ≠ ονοματα μοντελου).
Αγορα: χαντικαπ (ah ↔ hcap/AH/DNB) · συνολα (ahou/ou ↔ total/OVER/UNDER). Αλλες αγορες (1Χ2, σκορ…) = παντα «δική μου».
Πλευρα/γραμμη απο την περιγραφη του broker («Utah Jazz +10.5 (Asian)», «AGAINST Under 2.5 goals» = Over, «-1/1.5» = -1.25)."""
import re, unicodedata
import pandas as pd

STOP = {'the', 'club', 'city', 'united', 'basket', 'basketball', 'real', 'sporting', 'athletic', 'olympique', 'calcio', 'team',
        'bc', 'fc', 'sk', 'kk', 'cf', 'ac', 'sc', 'afc', 'cd', 'bk', 'de', 'del', 'la', 'le', 'los', 'san'} - {'sporting', 'real'}


def _tok(t):
    t = unicodedata.normalize('NFKD', str(t or '')).encode('ascii', 'ignore').decode().lower()
    t = re.sub(r'\(.*?\)', ' ', t)
    return {w for w in re.findall(r'[a-z]{3,}', t) if w not in STOP}


def _same(a, b):
    """Ιδια ομαδα; κοινη λεξη ή προθεμα (Inter/Internazionale, Heart/Hearts) ή αρχικα (PSG = Paris Saint-Germain)."""
    A, B = _tok(a), _tok(b)
    if A & B:
        return True
    if any(len(x) >= 4 and len(y) >= 4 and (x.startswith(y) or y.startswith(x)) for x in A for y in B):
        return True
    def ini(t):
        w = re.findall(r'[A-Za-z]+', unicodedata.normalize('NFKD', str(t or '')).encode('ascii', 'ignore').decode())
        return ''.join(x[0] for x in w).lower()
    sa, sb = re.sub(r'[^a-z]', '', str(a or '').lower()), re.sub(r'[^a-z]', '', str(b or '').lower())
    return (2 <= len(sa) <= 4 and sa == ini(b)) or (2 <= len(sb) <= 4 and sb == ini(a))


def _num(s):
    """'2/2.5' → 2.25 · '-1/1.5' → -1.25 · '+10.5' → 10.5"""
    s = s.strip()
    sign = -1 if s.startswith('-') else 1
    parts = [abs(float(x)) for x in s.lstrip('+-').split('/')]
    return sign * sum(parts) / len(parts)


RX_TOT = re.compile(r'^(AGAINST )?(Over|Under) ([\d.]+(?:/[\d.]+)?)')
RX_AH = re.compile(r'^(AGAINST )?(.+?) ([+-]?[\d.]+(?:/[\d.]+)?) \(Asian')


def parse_fill(desc, home, away):
    """→ (αγορα 'ah'/'ou', πλευρα 'home'/'away'/'over'/'under', γραμμη για ΤΗ ΔΙΚΗ ΜΟΥ πλευρα) ή None."""
    d = str(desc or '')
    if 'to score' in d:                      # συνολα ομαδας → οχι συγκρισιμο με picks
        return None
    m = RX_TOT.match(d)
    if m:
        side = m.group(2).lower()
        if m.group(1):
            side = 'over' if side == 'under' else 'under'
        return 'ou', side, _num(m.group(3))
    m = RX_AH.match(d)
    if m:
        team, line = m.group(2), _num(m.group(3))
        if team == home or (_same(team, home) and not _same(team, away)):
            side = 'home'
        elif team == away or _same(team, away):
            side = 'away'
        else:
            return None
        if m.group(1):
            side, line = ('away' if side == 'home' else 'home'), -line
        return 'ah', side, line
    return None


def order_bets(fills, orders):
    """Για καθε εντολη: αγορα/πλευρα/γραμμη (απο το κομματι με το μεγαλυτερο ποσο που διαβαζεται)."""
    f = fills[fills['Bet Status'].isin(['settled', 'done'])].copy()
    f['stake'] = pd.to_numeric(f['Stake (User Currency)'], errors='coerce').fillna(0)
    f = f.sort_values('stake', ascending=False)
    out = {}
    for oid, g in f.groupby('Order Id', sort=False):
        for _, r in g.iterrows():
            p = parse_fill(r['Bet Type'], r['Home'], r['Away'])
            if p:
                out[oid] = p
                break
    o = orders.copy()
    o['m_mkt'] = o['Order Id'].map(lambda k: out.get(k, (None, None, None))[0])
    o['m_side'] = o['Order Id'].map(lambda k: out.get(k, (None, None, None))[1])
    o['m_line'] = o['Order Id'].map(lambda k: out.get(k, (None, None, None))[2])
    return o


def pick_key(r):
    """pick → (αγορα, πλευρα, γραμμη πλευρας, κλεισιμο στη γραμμη του pick, CLV pick)."""
    lab = str(r.get('bet_label') or '')
    tot = r.get('mkt') in ('total', 'OVER', 'UNDER') or lab.startswith(('Over', 'Under'))
    h = float(r.get('hcap') or 0)
    if tot:
        side = 'over' if (lab.startswith('Over') or r.get('mkt') == 'OVER') else 'under'
        mkt = 'ou'
    else:
        side = 'home' if r.get('side') == 1 else 'away'
        mkt = 'ah'
    clv = r.get('clv') if r.get('clv') is not None else r.get('clv_est_pct')
    close = None
    try:
        if clv is not None and r.get('odds'):
            close = float(r['odds']) / (1 + float(clv))
    except Exception:
        close = None
    return mkt, side, h, close, (float(clv) if clv is not None else None)


def better_line(mkt, side, mine, pick):
    """+ = η δικη μου γραμμη ΚΑΛΥΤΕΡΗ για μενα απο του pick (χαντικαπ: μεγαλυτερη · over: μικροτερη · under: μεγαλυτερη)."""
    if mine is None or pick is None:
        return None
    if mkt == 'ah' or side == 'under':
        return round(mine - pick, 3)
    return round(pick - mine, 3)


def match(orders, picks):
    """orders (απο order_bets) + λιστα picks (ledger_view, μετα το enrich) → orders με στηλες συγκρισης."""
    P = []
    for r in picks:
        try:
            d = pd.Timestamp(str(r.get('ko'))[:10])
        except Exception:
            continue
        mkt, side, line, close, clv = pick_key(r)
        P.append(dict(r=r, d=d, mkt=mkt, side=side, line=line, close=close, clv=clv))
    rows = []
    for _, b in orders.iterrows():
        res = dict(group='Δική μου επιλογή', pick=None)
        if b['m_mkt'] and not b['live']:     # live = παντα δικη μου (τα picks ειναι pregame· η live γραμμη μετραει απο το τρεχον σκορ)
            try:
                gd = pd.Timestamp(str(b['game_date'])[:10])
            except Exception:
                gd = None
            # ιδιο ματς: και οι δυο ομαδες (±1 μερα) Η μια ομαδα την ιδια ακριβως μερα (ονοματα πολυ διαφορετικα, π.χ. PSG)
            bk = b['sport'] == 'basket'
            cand = [p for p in P if gd is not None and p['mkt'] == b['m_mkt'] and bool(p['r'].get('bk')) == bk and abs((p['d'] - gd).days) <= 1
                    and ((hs := _same(p['r'].get('home'), b['home'])) + (as_ := _same(p['r'].get('away'), b['away']))) >= 1
                    and (hs and as_ or p['d'] == gd)]
            same = [p for p in cand if p['side'] == b['m_side']]
            if same:
                p = min(same, key=lambda p: abs((b['m_line'] or 0) - p['line']))
                res = dict(group='Pick μοντέλου', pick=p)
            elif cand:
                res = dict(group='Κόντρα στο pick', pick=cand[0])
        rows.append(res)
    o = orders.copy().reset_index(drop=True)
    o['group'] = [x['group'] for x in rows]
    pk = [x['pick'] for x in rows]
    o['p_line'] = [p['line'] if p else None for p in pk]
    o['p_odds'] = [float(p['r'].get('odds')) if p and p['r'].get('odds') else None for p in pk]
    o['p_close'] = [p['close'] if p else None for p in pk]
    o['p_clv'] = [p['clv'] if p else None for p in pk]
    o['p_pnl'] = [p['r'].get('pnl') if p else None for p in pk]
    o['p_status'] = [p['r'].get('_status') if p else None for p in pk]
    o['p_lg'] = [p['r'].get('lg') if p else None for p in pk]
    o['p_label'] = [_pick_text(p['r']) if p else None for p in pk]
    o['p_id'] = [id(p['r']) if p else None for p in pk]
    o['p_seen'] = [_ts(p['r'].get('seen')) if p else None for p in pk]
    same = o['group'] == 'Pick μοντέλου'
    o['line_diff'] = [better_line(m, s, a, b) if g else None
                      for m, s, a, b, g in zip(o['m_mkt'], o['m_side'], o['m_line'], o['p_line'], same)]
    sl = same & o['line_diff'].fillna(99).abs().lt(1e-6)
    o['price_diff_pct'] = ((o['price'] / o['p_odds'] - 1) * 100).where(sl)          # ιδια γραμμη: η τιμη μου vs η τιμη του alert
    o['my_clv_pct'] = ((o['price'] / o['p_close'] - 1) * 100).where(sl)            # ιδια γραμμη: η τιμη μου vs κλεισιμο
    o['mins_after'] = [((pl - ps).total_seconds() / 60 if (ps is not None and g) else None)
                       for pl, ps, g in zip(o['placed'], o['p_seen'], same)]
    return o


def _ts(s):
    try:
        t = pd.Timestamp(str(s))
        return t.tz_localize('UTC') if t.tzinfo is None else t.tz_convert('UTC')
    except Exception:
        return None


def _pick_text(r):
    if r.get('bet_label'):
        return str(r['bet_label'])
    team = r.get('home') if r.get('side') == 1 else r.get('away')
    h = float(r.get('hcap') or 0)
    return f'{team} {"+" if h >= 0 else ""}{h:g}'


def missed(picks, matched_ids, d0, d1):
    """Κανονικα (παιζομενα) picks που κριθηκαν, με σεντρα μεσα στην περιοδο, και ΔΕΝ τα επαιξα (σε καμια γραμμη)."""
    out = []
    for r in picks:
        if r.get('_status') != 'Κανονικό' or r.get('pnl') is None or id(r) in matched_ids:
            continue
        try:
            d = pd.Timestamp(str(r.get('ko'))[:10]).date()
        except Exception:
            continue
        if d0 <= d <= d1:
            try:
                import ledger_view
                kt = ledger_view._ath(r.get('ko')).strftime('%d/%m %H:%M')
            except Exception:
                kt = str(r.get('ko'))[:16].replace('T', ' ')
            out.append(dict(lg=r.get('lg'), ko=kt, match=f"{r.get('home')} – {r.get('away')}",
                            pick=_pick_text(r), odds=r.get('odds'), pnl=float(r['pnl']), bk=bool(r.get('bk'))))
    return pd.DataFrame(out)
