"""fb_value.py — Value Picks ΠΟΔΟΣΦΑΙΡΟ: picks που ΒΓΗΚΑΝ και μετα «χαθηκαν» (επεσε η αποδοση / αλλαξε η γραμμη) ΜΕΝΟΥΝ στη λιστα
ως τη σεντρα με «⚠ δεν ισχυει πια» + τωρινη γραμμη/τιμη (1/10/2026, Στελιος: «να παραμενουν, να μπορεις να αλλαξεις line & αποδοση»).
  • CORE7 (εγχωρια): clv_bets.jsonl (οχι paper) vs value_picks_latest · τωρα = τελευταια Pinnacle στο odds_history.jsonl ·
    κομπιουτερακι = calc_data.dom_calc (ιδιος τυπος με scanner, γραμμες ±0.25/±0.5 γυρω απο την ΤΩΡΙΝΗ γραμμη).
  • Ευρωπαϊκα: euro_picks_ledger.jsonl vs euro_value_latest · τωρα = euro_odds_latest · κομπιουτερακι = calc_data.euro_calc (15/10)
    με το ΤΡΕΧΟΝ ζευγος xG του ματς (euro_projections: xgh/xga χαντικαπ, xgh_ou/xga_ou συνολα, UEL φαβ εντος = 80% xG) στην ΤΩΡΙΝΗ γραμμη.
  • Εθνικες: intl_picks_ledger.jsonl (ΣΥΝΑΙΝΕΣΗ, οχι removed) vs τωρινη συναινεση · τωρα = αγορα του ματς · κομπιουτερακι = calc_data.intl_calc.
Ιδιο κλειδι «ιδια αγορα & πλευρα»: αν ειναι ακομα pick σε αλλη γραμμη → ΔΕΝ θεωρειται χαμενο."""
import os, json, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _jsonl(name):
    out = []
    try:
        with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
            for ln in fh:
                if ln.strip():
                    try: out.append(json.loads(ln))
                    except Exception: pass
    except FileNotFoundError:
        pass
    return out


def _load(name, d):
    try:
        with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return d


def _ko(s):
    s = str(s).replace(' ', 'T').replace('Z', '')[:16]
    return dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc)


def _now_tag(lab, od, a_b, thr):
    """(περιγραφη, τιμη, [a, b]) → dict για την ετικετα «τωρα» (edge = a·τιμη + b· χρειαζεται = (thr − b)/a)."""
    if od is None or a_b is None:
        return dict(lab=lab, odds=od, edge=None, need=None) if lab else None
    a, b = a_b
    return dict(lab=lab, odds=od, edge=a * od + b, need=((thr - b) / a) if a > 0 else None)


def core7_gone(active):
    """active: τα τωρινα εγχωρια picks (καρτες). → καρτες «⚠ δεν ισχυει πια»."""
    import calc_data
    now = dt.datetime.now(dt.timezone.utc)
    act = {(p['lg'], p['home'], p['away'], p['side']) for p in active}
    first = {}
    for b in _jsonl('clv_bets.jsonl'):
        if b.get('paper') or b.get('rule') == 'fav714':   # 25/10: κοντα φαβορι 7-14 αφαιρεθηκαν
            continue
        try: ko = _ko(b['ko'])
        except Exception: continue
        if ko <= now: continue
        k = (b['lg'], b['home'], b['away'], b['side'])
        if k not in first or b['seen'] < first[k]['seen']: first[k] = b
    if not first:
        return []
    last = {}
    for r in _jsonl('odds_history.jsonl'):
        if r.get('pin') and not r.get('inplay'):
            k = (r.get('lg'), r.get('home'), r.get('away'))
            if k not in last or r['t'] > last[k]['t']: last[k] = r
    out = []
    for k, b in first.items():
        if k in act:
            continue
        side = int(b['side']); r = last.get(k[:3]) or {}
        pin = r.get('pin')
        cen = (pin[0] if side == 1 else -pin[0]) if pin else float(b['hcap'])
        price = (pin[1] if side == 1 else pin[2]) if pin else float(b['odds'])
        role = 'fav' if float(b['hcap']) <= -0.5 else None
        q = dict(lg=b['lg'], home=b['home'], away=b['away'], home_id=b.get('hid'), away_id=b.get('aid'), side=side, hcap=float(b['hcap']),
                 odds=float(b['odds']), edge=float(b.get('edge') or 0), proj_odds=None, when=str(b['ko'])[:16], gone=True, role=role,
                 mxh=b.get('mxh'), mxa=b.get('mxa'), stake_final=0.0)
        try:
            c = calc_data.dom_calc(dict(mxh=b.get('mxh'), mxa=b.get('mxa'), side=side, hcap=cen, role=role, odds=price))
        except Exception:
            c = None
        q['calc'] = c
        team = b['home'] if side == 1 else b['away']
        lab = f"{team} {'+' if cen >= 0 else ''}{cen:g}" if pin else None
        q['gone_now'] = _now_tag(lab, price if pin else None, c['lines'][c['def']]['c'][0] if c else None, 0.10)
        out.append(q)
    return out


def _euro_xg():
    """{mid: ματς} απο euro_projections + {mid: (xgh, xga)} 80% xG (UEL φαβορι εντος) — ιδιες πηγες με τον euro_shadow_scan."""
    P = {str(m['mid']): m for m in _load('euro_projections.json', {}).get('matches', []) if m.get('covered')}
    L80 = {str(x['mid']): (x['xgh'], x['xga']) for x in _load('euro_projections_uel80.json', {}).get('matches', [])
           if x.get('covered') and x.get('xgh') is not None}
    return P, L80


def euro_gone(active):
    now = dt.datetime.now(dt.timezone.utc)
    try:
        P, L80 = _euro_xg()
    except Exception:
        P, L80 = {}, {}
    act = {(p['lg'], p['home'], p['away'], 0 if str(p.get('bet') or '').startswith(('Over', 'Under')) else p['side']) for p in active}
    odds = _load('euro_odds_latest.json', {}).get('odds', {})
    out = []
    for b in _jsonl('euro_picks_ledger.jsonl'):
        try: ko = _ko(b['ko'])
        except Exception: continue
        if ko <= now or b.get('no_play'):
            continue
        over = b.get('mkt') in ('OVER', 'UNDER')     # 10/10: + under UCL (συνολο)
        un = b.get('mkt') == 'UNDER'
        side = 0 if over else int(b['side'])
        if (b['comp'], b['home'], b['away'], side) in act:
            continue
        r = odds.get(str(b.get('mid'))) or {}
        if over:
            lab = f"{'Under' if un else 'Over'} {r['tl']:g}" if r.get('tl') is not None else None; od = r.get('tu' if un else 'to')
        else:
            L = r.get('line')
            lab = (f"{b['home'] if side == 1 else b['away']} {'+' if (L if side == 1 else -L) >= 0 else ''}{(L if side == 1 else -L):g}"
                   if L is not None else None)
            od = r.get('oh') if side == 1 else r.get('oa')
        q = dict(lg=b['comp'], home=b['home'], away=b['away'], home_id=b.get('hid'), away_id=b.get('aid'), side=side,
                 hcap=float(b['line']), odds=float(b['odds']), edge=float(b.get('edge') or 0), proj_odds=None,
                 when=str(b['ko'])[:16], eu=True, gone=True, gone_now=_now_tag(lab, od, None, 0.0))
        if over:
            q['bet'] = f"{'Under' if un else 'Over'} {float(b['line']):g}"
        # 15/10/2026 (Στελιος «στο conference δεν μπορω να χρησιμοποιησω το κομπιουτερακι»): 🧮 και στα ευρωπαϊκα που «χαθηκαν» —
        # ΤΡΕΧΟΝ μοντελο, γραμμες γυρω απο την ΤΩΡΙΝΗ γραμμη της αγορας (αν δεν υπαρχει: η γραμμη του pick)
        m = P.get(str(b.get('mid')))
        c = None
        if m:
            try:
                import calc_data
                if over:
                    xh, xa = m.get('xgh_ou'), m.get('xga_ou')
                    cen = r.get('tl') if r.get('tl') is not None else float(b['line'])
                elif str(b.get('rule') or '').startswith('uel_home_fav') and str(b.get('mid')) in L80:
                    xh, xa = L80[str(b.get('mid'))]
                    cen = (r['line'] if side == 1 else -r['line']) if r.get('line') is not None else float(b['line'])
                else:
                    xh, xa = m.get('xgh'), m.get('xga')
                    cen = (r['line'] if side == 1 else -r['line']) if r.get('line') is not None else float(b['line'])
                c = calc_data.euro_calc(dict(role=b.get('role'), comp=b['comp'], xgh=xh, xga=xa, side=side, line=float(cen),
                                             odds=(od if od else float(b['odds']))))
            except Exception:
                c = None
        if c:
            q['calc'] = c
            q['gone_now'] = _now_tag(lab, od, c['lines'][c['def']]['c'][0], c['thr'])
        out.append(q)
    return out


def intl_gone(active):
    import calc_data
    now = dt.datetime.now(dt.timezone.utc)
    act = {(p['lg'], p['home'], p['away'], p['side']) for p in active}
    d = _load('intl_projections_dashboard.json', {})
    M = {(c['comp'], m['home'], m['away'], m['utc']): m for c in d.get('comps', []) for m in c.get('matches', [])}
    first = {}
    for r in _jsonl('intl_picks_ledger.jsonl'):
        if r.get('stream') != 'ΣΥΝΑΙΝΕΣΗ' or r.get('removed'):
            continue
        try: ko = _ko(r['ko'])
        except Exception: continue
        if ko <= now or (ko - now).total_seconds() > 72 * 3600:
            continue
        side = 0 if r['mkt'] == 'OVER' else (1 if r['side'] == 1 else -1)
        k = (r['comp'], r['home'], r['away'], side)
        if k not in first or str(r.get('first_seen')) < str(first[k].get('first_seen')): first[k] = r
    out = []
    for k, r in first.items():
        if k in act:
            continue
        m = M.get((r['comp'], r['home'], r['away'], r['ko']))
        if not m:
            continue
        mk = (m.get('market') or {}); pm = mk.get(mk.get('source') or 'pinnacle') or mk.get('pinnacle') or {}
        side = k[3]; over = side == 0
        if over:
            cen = pm.get('ou_line'); od = pm.get('over')
        else:
            L = pm.get('ah_line'); cen = (L if side == 1 else -L) if L is not None else None
            od = pm.get('oh') if side == 1 else pm.get('oa')
        x = dict(mkt=r['mkt'], side=r['side'], line=cen if cen is not None else r['line'], odds=od or r['odds'])
        try:
            c = calc_data.intl_calc(m, x)
        except Exception:
            c = None
        q = dict(lg=r['comp'], home=r['home'], away=r['away'], home_id=r.get('hid'), away_id=r.get('aid'), side=side, hcap=float(r['line']),
                 odds=float(r['odds']), edge=float(r.get('edge') or 0), proj_odds=None, when=str(r['ko']).replace(' ', 'T'), intl=True,
                 models=r.get('models'), gone=True, calc=c)
        if over:
            q['bet'] = f"Over {float(r['line']):g}"
        if cen is not None and od:
            lab = f"Over {cen:g}" if over else f"{r['home'] if side == 1 else r['away']} {'+' if cen >= 0 else ''}{cen:g}"
            q['gone_now'] = dict(lab=lab, odds=od, edge=None, need=None)
        out.append(q)
    return out


def totals_cards(scale=1.0, picks=None):
    """28/12/2026 (Στελιος: «τα πικ συνολων πρεπει να εμφανιζονται σαν κανονικα πικς οπως και τα χαντικαπ»): τα LIVE picks συνολων 5 ημερων
    (core7_totals_picks.json, core7_totals_shadow.live_run) → καρτες Value Picks, ως τη σεντρα.
      · ισχυει ακομα (now.ok: edge ≥10% & 1.70-2.10 στην ΤΩΡΙΝΗ γραμμη, με το μοντελο της στιγμης του pick) → κανονικη καρτα με τωρινη γραμμη/τιμη/edge
      · δεν ισχυει → «⚠ δεν ισχυει πια» με το pick οπως σταλθηκε + τωρινη γραμμη/τιμη/edge και την τιμη που χρειαζεται
      · χωρις «now» ακομα (ο scanner δεν εχει περασει) → το pick οπως σταλθηκε.
    Ποντ. = ⅛ Kelly × η ιδια μειωση (scale) με τα χαντικαπ του τελευταιου scan (ΔΕΝ μπαινει στο αθροισμα της εκθεσης των χαντικαπ)."""
    d = _load('core7_totals_picks.json', {}) if picks is None else picks
    now = dt.datetime.now(dt.timezone.utc); out = []
    for e in (d or {}).values():
        try:
            if e.get('paper') or e.get('void') or e.get('tg') is not None or _ko(e['ko']) <= now:
                continue
            W = 'Over' if e['side'] == 'over' else 'Under'
            n = e.get('now') or {}
            try:
                sd = dt.datetime.fromisoformat(str(e['seen'])[:16]).replace(tzinfo=dt.timezone.utc)
                try:
                    from zoneinfo import ZoneInfo
                    sd = sd.astimezone(ZoneInfo('Europe/Athens'))
                except Exception:
                    sd = sd + dt.timedelta(hours=2)
                sent_d = f'{sd:%d/%m}'
            except Exception:
                sent_d = ''
            sent = f"{W} {e['line']:g} @{e['odds']:.2f}"
            q = dict(lg=e['lg'], home=e['home'], away=e['away'], home_id=e.get('hid'), away_id=e.get('aid'), when=str(e['ko'])[:16],
                     side=0, mkt='total', tot=True, md=e.get('gw'), role='total',
                     tot_note=(f"σύνολα · στάλθηκε {sent_d} {sent}" + (f" · παίζεται ως @{e['min_odds']:.2f}" if e.get('min_odds') else '')),
                     tot_tip=f"Μοντέλο {e.get('T_anchor', 0):.2f} γκολ (με άγκυρα) · αγορά {e.get('T_market', 0):.2f} τη στιγμή του pick · όριο Pinnacle {int(e.get('lim') or 0)}")
            if n and not n.get('ok'):
                q.update(hcap=e['line'], odds=e['odds'], edge=e['edge'], bet=f"{W} {e['line']:g}", proj_odds=None, stake_final=0.0, gone=True,
                         gone_now=dict(lab=f"{W} {n['line']:g}", odds=n.get('odds'), edge=n.get('edge'), need=n.get('need')))
            else:
                L, o, ed = (n['line'], n['odds'], n['edge']) if n else (e['line'], e['odds'], e['edge'])
                q.update(hcap=L, odds=o, edge=ed, bet=f"{W} {L:g}", proj_odds=n.get('fair'),
                         stake_final=(0.125 * ed / (o - 1) * float(scale or 1.0)) if o > 1 else 0.0)
            out.append(q)
        except Exception:
            continue
    return out
