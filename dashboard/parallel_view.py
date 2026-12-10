"""parallel_view.py — καρτελα «Παραλληλο τρεξιμο» (10/12/2026, εγκριση Στελιου).
ΜΟΝΟ ΑΝΑΓΝΩΣΗ του euro_parallel.jsonl (γραφεται απο τον scanner πριν τη σεντρα). Δεν αλλαζει καμια αλλη καρτελα ουτε αρχειο.
Ανα ματς: προβλεψη καθε μηχανης, picks ανα μηχανη (πρωτη εισοδος), τιμη κλεισιματος οταν υπαρχει.
Σημανση: κοινο / μονο live / μονο νεα · «μπαγιατικο» · ατεσταριστη λιγκα.
Ο κανονας φρεσκαδας ειναι ο ιδιος με το παγωμενο euro_parallel_eval.py (ολες οι μηχανες προβλεψη· ιδιο τρεξιμο ≤3ω ή ≤36ω πριν τη σεντρα)."""
import os, json, datetime as dt

import gr_time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_F = os.path.join(_ROOT, 'euro_parallel.jsonl')
HIST_F = os.path.join(_ROOT, 'euro_odds_hist.jsonl')
FIX_F = os.path.join(_ROOT, 'europe_fixtures_2627.json')
UTC = dt.timezone.utc
ENGINES = ['live', 'new', 'new_k116', 'new_xgP', 'new_jan', 'new_sl', 'new_ins']
LAB = {'live': 'live', 'new': 'νεα (P1)', 'new_k116': 'νεα κ1.16', 'new_xgP': 'νεα κ1.16 + xG', 'new_jan': 'νεα κ1.16 Ιαν.', 'new_sl': 'νεα ÷s_L', 'new_ins': 'νεα Δευτερας'}
COMP = {'ChampionsLeague': 'UCL', 'EuropaLeague': 'UEL', 'ConferenceLeague': 'UECL'}
SAME_RUN_H, FRESH_H = 3.0, 36.0


def _dt(v):
    try:
        return gr_time._parse(v)
    except Exception:
        return None


def _jsonl(f):
    out = []
    if os.path.exists(f):
        with open(f, encoding='utf-8') as fh:
            for ln in fh:
                if ln.strip():
                    try:
                        out.append(json.loads(ln))
                    except Exception:
                        pass
    return out


def _rule(x):
    c = COMP.get(x.get('comp'), x.get('comp') or ''); rule = x.get('rule'); role = x.get('role') or ''
    name = {'fav': 'φαβορι', 'dog': 'αουτσαιντερ', 'dnb': 'DNB', 'over': 'over', 'under': 'under'}.get(role, role)
    if rule == 'uel_home_fav':
        name = 'φαβορι εντος'
    return ('ΣΚΙΑ ' if x.get('no_play') else '') + f'{c} {name}'


def _sel(x, home, away):
    if x.get('mkt') in ('OVER', 'UNDER'):
        return ('Over ' if x['mkt'] == 'OVER' else 'Under ') + f"{float(x['line']):g}"
    return f"{home if x.get('side') == 1 else away} {float(x['line']):+g}"


def _close(x, c):
    """τιμη κλεισιματος + CLV % (απλη μεθοδος, ιδια συναρτηση με το Pick History)."""
    try:
        import ledger_view
        ou = x.get('mkt') in ('OVER', 'UNDER')
        r = dict(mkt=x.get('mkt'), side=(0 if ou else (1 if x.get('side') == 1 else -1)), hcap=float(x['line']), odds=float(x['odds']))
        ledger_view._intl_close(r, dict(line=c.get('line'), oh=c.get('oh'), oa=c.get('oa'), ou_line=c.get('tl'), over=c.get('to'), under=c.get('tu')))
        clv = r.get('clv_pct') if r.get('clv_pct') is not None else r.get('clv_est_pct')
        return r.get('close_line'), r.get('close_odds'), clv
    except Exception:
        return None, None, None


_FC = {}


def _fair_line(l, oh, oa, T=2.9):
    """δικαιη γραμμη χαντικαπ (υπεροχη γηπεδουχου σε γκολ) που δικαιολογει γραμμη + τιμες χωρις γκανιοτα — ιδια με το fair() του euro_clean_rules.py"""
    import picks
    k = (l, oh, oa)
    if k in _FC:
        return _FC[k]
    q = (1 / oh) / (1 / oh + 1 / oa); lo, hi = -5., 5.
    parts = [l] if (l * 4) % 2 == 0 else [l - .25, l + .25]
    for _ in range(30):
        sup = (lo + hi) / 2; d = picks.gd_dist(max((T + sup) / 2, .05), max((T - sup) / 2, .05))
        c = [picks.p_cover(d, 1, L) for L in parts]; pe = sum(a for a, _ in c) / max(sum(1 - b for _, b in c), 1e-9)
        lo, hi = (sup, hi) if pe < q else (lo, sup)
    _FC[k] = (lo + hi) / 2
    return _FC[k]


def _clv_line(x, m0, c):
    """CLV γραμμης σε ΕΚΑΤΟΣΤΑ ΓΚΟΛ: ποσο κινηθηκε η δικαιη γραμμη προς το pick απο την εισοδο (m0 = αγορα τη στιγμη της εισοδου) ως το κλεισιμο (c).
    Χαντικαπ: δικαιη υπεροχη (οπως στο backtest). Συνολα: δικαιο συνολο γκολ."""
    try:
        if x.get('mkt') in ('OVER', 'UNDER'):
            import ledger_view
            t0 = ledger_view._ou_T(float(m0['tl']), float(m0['to']), float(m0['tu'])); t1 = ledger_view._ou_T(float(c['tl']), float(c['to']), float(c['tu']))
            return 100 * (t1 - t0) * (1 if x['mkt'] == 'OVER' else -1)
        f0 = _fair_line(float(m0['line']), float(m0['oh']), float(m0['oa'])); f1 = _fair_line(float(c['line']), float(c['oh']), float(c['oa']))
        return 100 * (f1 - f0) * (1 if x.get('side') == 1 else -1)
    except Exception:
        return None


def _pnl(x, sc):
    try:
        import picks, intl_pricing
        hs, as_ = sc; o = float(x['odds']); ln = float(x['line'])
        if x.get('mkt') == 'OVER':
            return intl_pricing.settle_over(hs + as_, ln, o)
        if x.get('mkt') == 'UNDER':
            return intl_pricing.settle_under(hs + as_, ln, o)
        return picks.settle(hs - as_, 1 if x.get('side') == 1 else -1, ln, o)
    except Exception:
        return None


def build():
    """→ dict(weeks=[...], by_week={label: dict(matches=[...], picks=[...], summary={...})}) · None αν δεν υπαρχει αρχειο."""
    rows = _jsonl(LOG_F)
    if not rows:
        return None
    mids, ent, seen = {}, {e: {} for e in ENGINES}, set()
    for r in rows:
        if _dt(r.get('ko')) is None:
            continue
        mids[r['mid']] = r                                  # τελευταια καταγραφη πριν τη σεντρα
        for e in ENGINES:
            if e in (r.get('eng') or {}):
                seen.add(e)
            for x in (r.get('entries') or {}).get(e, []):
                ent[e].setdefault(x['key'], dict(x, _mkt=r.get('mkt') or {}))   # πρωτη εισοδος ανα κλειδι + η αγορα εκεινης της στιγμης
    engs = [e for e in ENGINES if e in seen]
    last = {}
    for h in _jsonl(HIST_F):
        m = str(h.get('mid'))
        if m in mids:
            t, ko = _dt(h.get('t')), _dt(mids[m]['ko'])
            if t is not None and t < ko:
                last[m] = h
    score = {}
    try:
        with open(FIX_F, encoding='utf-8') as fh:
            for ms_ in json.load(fh).values():
                for m in ms_:
                    if m.get('finished') and m.get('score'):
                        try:
                            a, b = str(m['score']).replace(' ', '').split('-'); score[str(m['mid'])] = (int(a), int(b))
                        except Exception:
                            pass
    except Exception:
        pass
    now = dt.datetime.now(UTC); by = {}
    for m, r in sorted(mids.items(), key=lambda kv: kv[1]['ko']):
        ko = _dt(r['ko']); g = {e: (r.get('eng') or {}).get(e) or {} for e in engs}
        missing = [LAB[e] for e in engs if not g[e].get('ok')]
        stale = ''
        if missing:
            stale = 'χωρις προβλεψη: ' + ', '.join(missing)
        else:
            ts = [_dt(g[e].get('gen')) for e in engs]
            if any(t is None for t in ts):
                stale = 'χωρις ωρα υπολογισμου'
            elif not ((max(ts) - min(ts)).total_seconds() <= SAME_RUN_H * 3600 or all((ko - t).total_seconds() <= FRESH_H * 3600 for t in ts)):
                stale = 'προβλεψεις παλιοτερες απο 36ω'
        unt = ', '.join(r.get('untested_lg') or [])
        d = gr_time.athens(ko); mon = (d - dt.timedelta(days=d.weekday())).date(); sun = mon + dt.timedelta(days=6)
        wk = f'{mon.day}/{mon.month} – {sun.day}/{sun.month}/{sun.year}'
        W = by.setdefault(wk, dict(key=mon.isoformat(), matches=[], picks=[]))
        c = last.get(m) or {}; sc = score.get(m); played = ko < now
        row = {'Σεντρα': gr_time.stamp(ko), 'Διοργ.': COMP.get(r.get('comp'), r.get('comp')), 'Ματς': f"{r['home']} – {r['away']}",
               'Σκορ': f'{sc[0]}-{sc[1]}' if sc else ('—' if played else '')}
        for e in engs:
            row[LAB[e]] = f"{g[e]['xgh']:.2f} – {g[e]['xga']:.2f}" if g[e].get('ok') and g[e].get('xgh') is not None else '✗'
        row['Κλεισιμο χαντικαπ'] = f"{float(c['line']):+g} @ {c.get('oh')} / {c.get('oa')}" if played and c.get('line') is not None else ''
        row['Κλεισιμο συνολο'] = f"{float(c['tl']):g} @ {c.get('to')} / {c.get('tu')}" if played and c.get('tl') is not None else ''
        row['Σημανση'] = ' · '.join(x for x in ((f'⏳ ΜΠΑΓΙΑΤΙΚΟ ({stale})' if stale else ''), (f'🧪 ατεσταριστη λιγκα ({unt})' if unt else '')) if x)
        W['matches'].append(row)
        keys = []
        for e in engs:
            for k, x in ent[e].items():
                if str(x.get('mid')) == str(m) and k not in keys:
                    keys.append(k)
        for k in keys:
            have = {e: ent[e][k] for e in engs if k in ent[e]}
            x0 = have.get('live') or next(iter(have.values())); others = [e for e in engs if e != 'live']
            if 'live' in have and all(e in have for e in others):
                cat = '🟢 κοινο (ολες)'
            elif 'live' in have and len(have) == 1:
                cat = '🔵 μονο live'
            elif 'live' not in have:
                cat = '🟠 μονο νεα: ' + ', '.join(LAB[e] for e in have)
            else:
                cat = '🟢 κοινο live + ' + ', '.join(LAB[e] for e in have if e != 'live')
            cl, co, clv = _close(x0, c) if played and c else (None, None, None)
            pn = _pnl(x0, sc) if sc else None
            cg = _clv_line(x0, x0.get('_mkt') or {}, c) if played and c else None
            pr = {'Σεντρα': gr_time.stamp(ko), 'Ματς': f"{r['home']} – {r['away']}", 'Κανονας': _rule(x0), 'Επιλογη': _sel(x0, r['home'], r['away']), 'Κατηγορια': cat}
            for e in engs:
                pr[LAB[e]] = (f"{float(have[e]['odds']):.2f}" + (f" ({100 * have[e]['edge']:+.0f}%)" if have[e].get('edge') is not None else '')) if e in have else '—'
            pr['Κλεισιμο'] = (f'{float(cl):+g} @ {co}' if x0.get('mkt') not in ('OVER', 'UNDER') else f'{float(cl):g} @ {co}') if co else ''
            pr['CLV τιμης (%)'] = f'{100 * clv:+.1f}' if clv is not None else ''
            pr['CLV γραμμης (εκατοστα γκολ)'] = f'{cg:+.1f}' if cg is not None else ''
            pr['Μοναδες'] = f'{pn:+.2f}' if pn is not None else ''
            pr['Σημανση'] = ' · '.join(x for x in (('⏳ ΜΠΑΓΙΑΤΙΚΟ' if stale else ''), ('🧪 ατεσταριστη λιγκα' if unt else '')) if x)
            pr['_shadow'] = bool(x0.get('no_play')); pr['_have'] = list(have)
            W['picks'].append(pr)
    for W in by.values():
        W['summary'] = dict(matches=len(W['matches']), stale=sum(1 for x in W['matches'] if 'ΜΠΑΓΙΑΤΙΚΟ' in x['Σημανση']), untested=sum(1 for x in W['matches'] if 'ατεσταριστη' in x['Σημανση']),
                            picks={LAB[e]: sum(1 for p in W['picks'] if e in p['_have'] and not p['_shadow']) for e in engs},
                            shadows={LAB[e]: sum(1 for p in W['picks'] if e in p['_have'] and p['_shadow']) for e in engs})
    weeks = sorted(by, key=lambda w: by[w]['key'], reverse=True)
    return dict(weeks=weeks, by_week=by, engines=[LAB[e] for e in engs], last_t=rows[-1].get('t'), n_rows=len(rows))


def render(league=None):
    import streamlit as st
    import pandas as pd
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">🔀 ΠΑΡΑΛΛΗΛΟ ΤΡΕΞΙΜΟ</div>'
                '<div class="co">ΕΥΡΩΠΑΪΚΑ 2026/27 · LIVE ΜΗΧΑΝΗ ΕΝΑΝΤΙ ΝΕΩΝ ΠΑΡΑΛΛΑΓΩΝ · ΜΟΝΟ ΚΑΤΑΓΡΑΦΗ</div></div></div>', unsafe_allow_html=True)
    try:
        key = (os.path.getmtime(LOG_F), os.path.getsize(LOG_F))
    except OSError:
        key = None
    D = _cached(key) if key else None
    if not D:
        st.info('Δεν υπαρχει ακομα καταγραφη (euro_parallel.jsonl).')
        return
    st.caption(f"Μονο καταγραφη — τα picks που παιζονται ειναι ΜΟΝΟ της live. Τελευταια καταγραφη: **{gr_time.stamp(D['last_t'])}** · "
               'Η αποφαση για τη νεα μηχανη θα παρθει στο τελος της σεζον, με κριτηριο την τιμη εναντι κλεισιματος.')
    wk = st.selectbox('Εβδομαδα αγωνων', D['weeks'], index=0, key='par_week')
    W = D['by_week'][wk]; S = W['summary']
    st.markdown(f"**{S['matches']} ματς** · μπαγιατικα: {S['stale']} · με ατεσταριστη λιγκα: {S['untested']}")
    st.markdown('**Κανονικα picks ανα μηχανη:** ' + ' · '.join(f'{k} {v}' for k, v in S['picks'].items())
                + '  \n**Σκιες (δεν παιζονται):** ' + ' · '.join(f'{k} {v}' for k, v in S['shadows'].items()))
    show_sh = st.checkbox('Δειξε και τις σκιες', value=False, key='par_shadow')
    P = [{k: v for k, v in p.items() if not k.startswith('_')} for p in W['picks'] if show_sh or not p['_shadow']]
    st.markdown('#### Picks')
    st.caption('Σε καθε μηχανη: τιμη εισοδου και (edge). «—» = η μηχανη δεν εβγαλε το pick. Κλεισιμο, CLV και μοναδες: '
               'υπολογιζονται με την εισοδο της live· αν η live δεν το εχει, με την πρωτη μηχανη που το εχει. Γεμιζουν μετα το ματς.')
    st.caption('**CLV τιμης (%)** = τιμη εισοδου / τιμη κλεισιματος − 1 (οπως στο Pick History). **CLV γραμμης (εκατοστα γκολ)** = ποσο κινηθηκε η δικαιη γραμμη της αγορας '
               'προς το pick απο την εισοδο ως το κλεισιμο (+5 = 0.05 γκολ υπερ μας· στα συνολα μετριεται το δικαιο συνολο γκολ). Και στα δυο το + ειναι καλο.')
    if P:
        st.dataframe(pd.DataFrame(P), hide_index=True, use_container_width=True)
    else:
        st.write('Κανενα pick αυτη την εβδομαδα.')
    st.markdown('#### Ματς και προβλεψεις')
    st.caption('Σε καθε μηχανη: αναμενομενα γκολ γηπεδουχου – φιλοξενουμενου. ✗ = η μηχανη δεν ειχε προβλεψη στην τελευταια καταγραφη πριν τη σεντρα. '
               'Κλεισιμο: γραμμη γηπεδουχου @ τιμη γηπεδουχου / φιλοξενουμενου · συνολο @ over / under.')
    st.dataframe(pd.DataFrame(W['matches']), hide_index=True, use_container_width=True)
    st.markdown('#### Πως διαβαζεται')
    for ln in ('🟢 κοινο = το pick το βγαζουν live και νεες · 🔵 μονο live = η νεα μηχανη το κοβει · 🟠 μονο νεα = η live δεν το βγαζει.',
               '⏳ ΜΠΑΓΙΑΤΙΚΟ = καποια μηχανη δεν ειχε φρεσκια προβλεψη (ιδιο τρεξιμο ή μεσα σε 36 ωρες πριν τη σεντρα)· το ματς δεν μετραει στην αξιολογηση για καμια μηχανη.',
               '🧪 ατεσταριστη λιγκα = ομαδα απο Τσεχια, Ρουμανια, Σερβια, Ισραηλ ή Φινλανδια· η τιμη της λιγκας στη νεα λιστα δεν εχει ελεγχθει σε backtest.',
               'Μηχανες: live = η σημερινη · νεα (P1) = νεα λιστα + κ κανονα · νεα κ1.16 = νεα λιστα + κ οπως η live · νεα ÷s_L · νεα Δευτερας = λιστα που ξαναχτιζεται καθε Δευτερα.'):
        st.markdown(f'- {ln}')


def _cached(key):
    import streamlit as st
    @st.cache_data(max_entries=2, ttl=600, show_spinner=False)
    def _b(k):
        return build()
    return _b(key)
