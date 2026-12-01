# -*- coding: utf-8 -*-
"""
euro_fresh_guard.py — ΦΡΕΝΟ ΦΡΕΣΚΑΔΑΣ ΕΥΡΩΠΑΪΚΩΝ ΑΝΑ ΟΜΑΔΑ (1/12/2026, Στελιος «οκ» στο chat ελεγκτη).

Αιτια: ο παλιος ελεγχος (euro_freshness_check) ετρεχε ΜΕΣΑ στο euro-refresh (αν κολλουσε η ανανεωση δεν ετρεχε ουτε ο ελεγχος), εστελνε
μονο ειδοποιηση (τα picks εβγαιναν κανονικα) και το φρενο eu_ok κοιταζε μονο τα ευρωπαικα ματς του Champions League.

ΚΑΝΟΝΑΣ (ιδια λογικη με intl_freshness / φρενο NBA): ενα ΝΕΟ ευρωπαικο pick (UCL / UEL / UECL) ΔΕΝ γραφεται και ΔΕΝ στελνεται οσο μια απο
τις δυο ομαδες εχει παιξει ματς που οι δυναμεις της δεν το εχουν δει:
  (α) ΠΡΩΤΑΘΛΗΜΑ: FotMob (προγραμμα λιγκας) → ματς της ομαδας που εχει ξεκινησει (σε εξελιξη ή τελειωμενο, οχι ακυρωμενο/αναβληθεν/στα
      χαρτια). «Λειπει» αν η σεντρα του ειναι ΜΕΤΑ το τελευταιο ματς της ομαδας που ειχε το αρχειο δεδομενων οταν χτιστηκαν οι προβολες
      (πεδια dl_h / dl_a του euro_projections.json) ή αν οι προβολες χτιστηκαν πριν τελειωσει (σεντρα + 2ω > generated).
  (β) ΕΥΡΩΠΗ: καθε προηγουμενο ματς της ιδιας διοργανωσης που εχει ξεκινησει πρεπει να εχει μετρησει στο rating (eu_in_h / eu_in_a) —
      ο παλιος ελεγχος eu_ok του Champions League, τωρα και για UEL / UECL.
Τρεχει στον scanner (euro_shadow_scan) σε ΚΑΘΕ περασμα, μονο για picks που δεν εχουν ηδη γραφτει στο ημερολογιο και ειναι μεσα στο
παραθυρο εισοδου. Ξεμπλοκαρει μονο του μολις ανανεωθουν οι δυναμεις (το pick βγαινει στο επομενο περασμα, στην τιμη εκεινης της στιγμης).

ΕΙΔΟΠΟΙΗΣΕΙΣ (picks bot — Στελιος 1/12: «επειγοντα» γιατι μπορει να χαθει pick):
  • κρατηθηκε pick (ποιο, ποιο ματς λειπει, ποσες ωρες ως τη σεντρα) · υπενθυμιση στη 1 ωρα και μετα ανα 3 ωρες
  • ξεμπλοκαρισε / το pick δεν ισχυει πια μετα την ανανεωση / εμεινε κρατημενο ως τη σεντρα
ΑΥΤΟΜΑΤΗ ΔΙΟΡΘΩΣΗ: ζηταει αμεσως ανανεωση (data-refresh αν λειπει ματς CORE7 απο το αρχειο, αλλιως euro-refresh), το πολυ μια ανα 45′.
ΥΓΕΙΑ ΑΝΑΝΕΩΣΗΣ (info bot): 2 συνεχομενες αποτυχιες data-refresh / euro-refresh · προβολες παλιοτερες απο 30 ωρες.
Κατασταση: euro_fresh_state.json (στο repo, για να μην ξαναστελνει τα ιδια).
"""
import os, sys, json, glob, datetime as dt
import fotmob_compat  # 1/12/2026: FotMob api → σελιδα οταν ζηταει κλειδι x-mas (401)

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE_F = os.path.join(ROOT, 'euro_fresh_state.json')
CACHE_F = os.path.join(ROOT, 'euro_fresh_cache.json')          # προγραμμα λιγκων FotMob (οχι στο repo)
UTC = dt.timezone.utc
CACHE_MIN = 15            # ποσο συχνα ξαναρωταμε το FotMob για την ιδια λιγκα
CACHE_STALE_H = 3         # αν το FotMob δεν απαντα: παλιο αντιγραφο ως 3 ωρες δεκτο (κρινουμε με την ωρα σεντρας)
BUILD_LAG_H = 2.0         # προβολες που χτιστηκαν πριν απο «σεντρα + 2ω» δεν εχουν μεσα το ματς
REFRESH_AFTER_H = 2.25    # ζηταμε ανανεωση μονο οταν το ματς που λειπει εχει τελειωσει (σεντρα + 2ω15′)
DISPATCH_GAP_MIN = 45
REMIND_MIN = (60, 180)    # 1η υπενθυμιση στα 60′, μετα ανα 180′
PROJ_OLD_H = 30
CORE7 = {'EPL': 47, 'LaLiga': 87, 'SerieA': 55, 'Bundesliga': 54, 'Ligue1': 53, 'Eredivisie': 57, 'PrimeiraLiga': 61}
COMP_LAB = {'ChampionsLeague': 'Champions League', 'EuropaLeague': 'Europa League', 'ConferenceLeague': 'Conference League'}


def _T(x):
    try:
        d = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
        return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)
    except Exception:
        return None


def _int(x):
    """ids ομαδων του FotMob ερχονται ως ΚΕΙΜΕΝΟ ('8472')· στις προβολες ειναι αριθμοι → παντα σε αριθμο (1/12: αλλιως δεν ταιριαζε καμια ομαδα)."""
    try:
        return int(x)
    except (TypeError, ValueError):
        return x


def data_date(s):
    """ημερομηνια των data_*.json («Sun, Nov 29, 2026, 16:30 UTC») → datetime UTC ή None."""
    try:
        return dt.datetime.strptime(str(s).strip(), '%a, %b %d, %Y, %H:%M UTC').replace(tzinfo=UTC)
    except Exception:
        return _T(s)


def league_ids():
    ids = dict(CORE7); cal = set(); sea = ('2627', '2026')
    try:
        import euro_refresh as ER
        ids.update(ER.FM_SPLIT); ids.update(ER.FM_CAL); cal = set(ER.FM_CAL); sea = (ER.SEA_SPLIT, ER.SEA_CAL)
    except Exception as e:
        print(f'  φρενο φρεσκαδας: euro_refresh import απετυχε ({type(e).__name__}) — μονο CORE7')
    return ids, cal, sea


def _fm_season(s):
    return f'20{s[:2]}%2F20{s[2:]}' if len(s) == 4 and int(s[:2]) < 30 and not s.startswith('20') else s


def _cur_files(lg):
    """αρχεια δεδομενων της ΤΡΕΧΟΥΣΑΣ σεζον της λιγκας (2627 χειμωνιατικες / 2026 ημερολογιακες). Τα ονοματα των παλιων σεζον δεν ειναι
    συνεπη (π.χ. Eliteserien_2526 = σεζον 2025), γι' αυτο ΟΧΙ «τα 2 τελευταια αλφαβητικα»· αν δεν βρεθει κανενα → ολα."""
    _, _, sea = league_ids()
    cur = [p for p in (os.path.join(ROOT, f'data_{lg}_{s}.json') for s in sea) if os.path.exists(p)]
    return cur or sorted(glob.glob(os.path.join(ROOT, f'data_{lg}_*.json')))


def last_in_file(lg, tid, _memo={}):
    """τελευταια σεντρα (ISO) ματς της ομαδας tid στα data_{lg}_*.json — το καλει το euro_live_projections οταν χτιζει (πεδια dl_h/dl_a)."""
    if lg not in _memo:
        best = {}
        for p in _cur_files(lg):
            try:
                d = json.load(open(p, encoding='utf-8'))
            except Exception:
                continue
            for v in d.values():
                t = data_date(v.get('date'))
                if t is None:
                    continue
                for sd in ('home', 'away'):
                    i = (v.get(sd) or {}).get('id')
                    if i is not None and (i not in best or t > best[i]):
                        best[i] = t
        _memo[lg] = best
    t = _memo[lg].get(tid)
    return t.strftime('%Y-%m-%dT%H:%MZ') if t else None


def _load(f, default):
    try:
        return json.load(open(f, encoding='utf-8'))
    except Exception:
        return default


def fixtures(lg, now, ids=None, cache=None, fetch=None):
    """[(mid, σεντρα, hid, aid, home, away, started, finished, off)] της λιγκας απο το FotMob, με αντιγραφο CACHE_MIN λεπτων.
    Επιστρεφει (λιστα, ηλικια_λεπτα) ή (None, None) αν δεν υπαρχει ουτε παλιο αντιγραφο ≤ CACHE_STALE_H."""
    ids_, cal, sea = league_ids() if ids is None else ids
    cache = _load(CACHE_F, {}) if cache is None else cache
    c = cache.get(lg); age = None
    if c:
        t0 = _T(c.get('t')); age = (now - t0).total_seconds() / 60 if t0 else None
    if c and age is not None and 0 <= age < CACHE_MIN:
        return c['rows'], age
    if lg in ids_:
        try:
            if fetch is None:
                import intl_fetch
                fetch = intl_fetch.get
            s = sea[1] if lg in cal else sea[0]
            d = json.loads(fetch(f'https://www.fotmob.com/api/data/leagues?id={ids_[lg]}&season={_fm_season(s)}'))
            arr = d.get('fixtures', {}).get('allMatches') or d.get('matches', {}).get('allMatches') or []
            rows = []
            for x in arr:
                st = x.get('status') or {}
                t = _T(st.get('utcTime'))
                if t is None:
                    continue
                rows.append([str(x.get('id')), t.strftime('%Y-%m-%dT%H:%MZ'), _int((x.get('home') or {}).get('id')), _int((x.get('away') or {}).get('id')),
                             (x.get('home') or {}).get('name'), (x.get('away') or {}).get('name'),
                             bool(st.get('started')), bool(st.get('finished')),
                             bool(st.get('cancelled') or st.get('awarded') or st.get('postponed'))])
            if rows:
                cache[lg] = dict(t=now.strftime('%Y-%m-%dT%H:%MZ'), rows=rows)
                try:
                    json.dump(cache, open(CACHE_F, 'w', encoding='utf-8'), ensure_ascii=False)
                except Exception:
                    pass
                return rows, 0.0
        except Exception as e:
            print(f'  φρενο φρεσκαδας: FotMob {lg} {type(e).__name__}')
    if c and age is not None and age <= CACHE_STALE_H * 60:
        return c['rows'], age
    return None, None


def team_domestic(m, side, now, generated, fx):
    """λογος που η ομαδα (side 'h'/'a') ειναι «μπαγιατικη» στο πρωταθλημα, ή None. fx = (rows, age) της λιγκας της."""
    tid = _int(m.get('hid' if side == 'h' else 'aid')); nm = m.get('home' if side == 'h' else 'away')
    rows, age = fx
    if rows is None:
        return dict(team=nm, why='FotMob δεν απαντά — δεν μπορώ να ελέγξω το πρωτάθλημα', ko=None, mid=None, lg=m.get(f'lg_{side}'))
    dl = _T(m.get(f'dl_{side}'))
    bad = None
    for mid, t, hid, aid, hn, an, started, finished, off in rows:
        if tid not in (_int(hid), _int(aid)) or off:
            continue
        ko = _T(t)
        if ko is None or ko > now:
            continue
        # φρεσκο προγραμμα (≤15′): πρεπει να εχει ξεκινησει πραγματικα (αλλιως αναβληθηκε)· παλιο αντιγραφο (FotMob κατω): κρινουμε με την ωρα
        if not (started or finished) and (age is None or age < CACHE_MIN):
            continue
        miss = (dl is not None and ko > dl + dt.timedelta(minutes=1)) or (generated is not None and ko + dt.timedelta(hours=BUILD_LAG_H) > generated)
        if dl is None and generated is None:
            miss = False
        if miss and (bad is None or ko > bad['ko']):
            bad = dict(team=nm, ko=ko, mid=mid, lg=m.get(f'lg_{side}'), live=bool(not finished and (now - ko).total_seconds() < BUILD_LAG_H * 3600),
                       why=f'{hn} - {an} ({ko:%d/%m %H:%M} UTC)')
    return bad


def team_europe(m, side, now, matches):
    """παλιος ελεγχος eu_ok, για καθε διοργανωση: ολα τα προηγουμενα (covered) ματς της ιδιας διοργανωσης που ξεκινησαν → στο rating."""
    tid = m.get('hid' if side == 'h' else 'aid'); nm = m.get('home' if side == 'h' else 'away'); got = m.get('eu_in_h' if side == 'h' else 'eu_in_a')
    prev = [x for x in matches if x.get('comp') == m.get('comp') and tid in (x.get('hid'), x.get('aid')) and x.get('mid') != m.get('mid')
            and x.get('covered') and _T(x.get('utc')) is not None and _T(x['utc']) < now]
    if got is None or int(got) < len(prev):
        last = max(prev, key=lambda x: _T(x['utc'])) if prev else None
        ko = _T(last['utc']) if last else None
        return dict(team=nm, ko=ko, mid=(str(last['mid']) if last else None), lg='Europe', live=bool(ko and (now - ko).total_seconds() < BUILD_LAG_H * 3600),
                    why=f"ευρωπαϊκά στο rating {got}/{len(prev)}" + (f" · {last['home']} - {last['away']} ({ko:%d/%m %H:%M} UTC)" if last else ''))
    return None


def evaluate(picks, proj, now, in_ledger=(), entry_h=None, key_of=None, fx_of=None):
    """→ {mid: [λογοι]} για τα ματς με ΝΕΟ pick (οχι ηδη στο ημερολογιο, μεσα στο παραθυρο εισοδου) που εχουν μπαγιατικη ομαδα,
    και {mid: σημειωση} για ομαδες που δεν ελεγχονται (χωρις λιγκα στο FotMob)."""
    matches = proj.get('matches', []); by = {str(m.get('mid')): m for m in matches}
    generated = _T(proj.get('generated'))
    ids = league_ids(); cache = _load(CACHE_F, {})
    need = {}
    for p in picks:
        ko = _T(p.get('ko'))
        if ko is None or ko <= now:
            continue
        if key_of is not None and key_of(p) in in_ledger:
            continue
        if entry_h is not None and (ko - now).total_seconds() / 3600 > entry_h(p):
            continue
        if str(p.get('mid')) in by:
            need[str(p['mid'])] = by[str(p['mid'])]
    bad, unchecked, memo = {}, {}, {}
    for mid, m in need.items():
        reasons = []
        for side in ('h', 'a'):
            lg = m.get(f'lg_{side}')
            if not lg or lg not in ids[0]:
                unchecked.setdefault(mid, []).append(m.get('home' if side == 'h' else 'away'))
            else:
                if lg not in memo:
                    memo[lg] = fx_of(lg) if fx_of is not None else fixtures(lg, now, ids=ids, cache=cache)
                r = team_domestic(m, side, now, generated, memo[lg])
                if r:
                    reasons.append(r)
            r = team_europe(m, side, now, matches)
            if r:
                reasons.append(r)
        if reasons:
            bad[mid] = reasons
    return bad, {k: 'δεν ελέγχεται το πρωτάθλημα: ' + ', '.join(v) for k, v in unchecked.items()}


def reason_text(reasons):
    return ' · '.join(f"{r['team']}: {('παίζει τώρα / μόλις τελείωσε · ' if r.get('live') else '')}{r['why']}" for r in reasons)


# ---------------------------------------------------------------------------------------------- ειδοποιησεις / αυτοματη ανανεωση
def _pick_line(p):
    team = p.get('home') if p.get('side') == 1 else p.get('away')
    if p.get('role') in ('over', 'under'):
        what = f"{'Over' if p['role'] == 'over' else 'Under'} {p.get('line'):g}"
    elif p.get('role') == 'dnb':
        what = f'{team} DNB (0)'
    else:
        what = f"{team} {'+' if (p.get('line') or 0) >= 0 else ''}{p.get('line'):g}"
    return f"{p.get('home')} - {p.get('away')}, {what} @{p.get('odds'):.2f} · edge {p.get('edge', 0) * 100:.0f}%"


def _send(text, channel):
    if not (os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID')):
        print('  (Telegram οχι ρυθμισμενο) ' + text.replace(chr(10), ' | ')[:300]); return False
    try:
        import notify
        return bool(notify.send(text, channel=channel))
    except Exception as e:
        print(f'  Telegram σφαλμα (φρενο φρεσκαδας): {type(e).__name__}: {e}'); return False


def _dispatch(wf, now, st):
    """ζηταει το workflow αν περασαν ≥45′ απο το τελευταιο αιτημα και δεν τρεχει ηδη. → 'ζητηθηκε' / 'τρεχει ηδη' / None"""
    last = _T((st.get('dispatch') or {}).get(wf))
    try:
        import euro_refresh_due as D
        R = D._runs(wf)
        if R is None:
            return None                                    # τοπικα: χωρις token
        if any(r['status'] != 'completed' for r in R):
            return 'τρέχει ήδη'
        if last is not None and (now - last).total_seconds() / 60 < DISPATCH_GAP_MIN:
            return None
        D._api(f'actions/workflows/{wf}/dispatches', method='POST', data={'ref': 'main'})
        st.setdefault('dispatch', {})[wf] = now.strftime('%Y-%m-%dT%H:%MZ')
        print(f'  φρενο φρεσκαδας: ΖΗΤΗΘΗΚΕ {wf}')
        return 'ζητήθηκε'
    except Exception as e:
        print(f'  φρενο φρεσκαδας: dispatch {wf} απετυχε {type(e).__name__}: {e}')
        return None


def _in_data_file(lg, mid):
    for p in _cur_files(lg):
        try:
            if str(mid) in json.load(open(p, encoding='utf-8')):
                return True
        except Exception:
            pass
    return False


def process(picks, bad, now, key_of, send=_send, dispatch=_dispatch):
    """κρατημενα picks → μηνυματα (νεο / υπενθυμιση / ξεμπλοκαρισμα) + αιτημα ανανεωσης. Γραφει euro_fresh_state.json."""
    st = _load(STATE_F, {}); held = st.setdefault('held', {})
    cur = {}
    for p in picks:
        if str(p.get('mid')) in bad and not p.get('no_play'):       # σκιες: κρατιουνται κι αυτες αλλα χωρις μηνυμα
            cur[key_of(p)] = p
    stamp = now.strftime('%Y-%m-%dT%H:%MZ')
    # --- αιτημα ανανεωσης (μονο οταν το ματς που λειπει εχει τελειωσει)
    asked = []
    done = [r for rs in bad.values() for r in rs if r.get('ko') is not None and (now - r['ko']).total_seconds() / 3600 >= REFRESH_AFTER_H]
    if done and any(str(p.get('mid')) in bad for p in picks):
        need_data = any(r['lg'] in CORE7 and r.get('mid') and not _in_data_file(r['lg'], r['mid']) for r in done)
        wf = 'data-refresh.yml' if need_data else 'euro-refresh.yml'
        res = dispatch(wf, now, st)
        if res:
            asked.append(f"{'ανανέωση μεγάλων λιγκών' if need_data else 'ευρωπαϊκή ανανέωση'}: {res}")
    new, remind = [], []
    for k, p in cur.items():
        h = held.get(k)
        if h is None:
            held[k] = dict(first=stamp, last=stamp, n=1, line=_pick_line(p), ko=str(p.get('ko')), comp=p.get('comp'))
            new.append((k, p))
        else:
            gap = (now - (_T(h.get('last')) or now)).total_seconds() / 60
            if gap >= (REMIND_MIN[0] if h.get('n', 1) == 1 else REMIND_MIN[1]):
                h['last'] = stamp; h['n'] = h.get('n', 1) + 1; remind.append((k, p))
    NL = chr(10)

    def block(k, p):
        ko = _T(p.get('ko')); hb = (ko - now).total_seconds() / 3600 if ko else None
        return (f"{COMP_LAB.get(p.get('comp'), p.get('comp'))} · {_pick_line(p)}" + NL + f"λείπει → {reason_text(bad[str(p['mid'])])}"
                + (NL + f"σέντρα σε {hb:.0f} ώρες" if hb is not None else ''))
    if new:
        send(f"⏸ ΚΡΑΤΗΘΗΚΕ {len(new)} ευρωπαϊκό pick — οι δυνάμεις δεν έχουν το τελευταίο ματς" + NL * 2 + (NL * 2).join(block(k, p) for k, p in new)
             + NL * 2 + ('🔄 ' + ' · '.join(asked) if asked else '🔄 θα ζητηθεί ανανέωση μόλις τελειώσει το ματς / στο επόμενο πέρασμα')
             + NL + 'Θα σταλεί κανονικά μόλις ανανεωθούν οι δυνάμεις.', 'picks')
    if remind:
        send(f"⏸ ΑΚΟΜΑ ΚΡΑΤΗΜΕΝΟ ({len(remind)}) — η ανανέωση δεν έχει περάσει" + NL * 2 + (NL * 2).join(
            block(k, p) + NL + f"κρατημένο από {held[k]['first'][11:16]} UTC" for k, p in remind) + (NL * 2 + '🔄 ' + ' · '.join(asked) if asked else ''), 'picks')
    # --- οσα ηταν κρατημενα και δεν ειναι πια
    live_keys = {key_of(p) for p in picks}
    out = []
    for k in [k for k in held if k not in cur]:
        h = held.pop(k); ko = _T(h.get('ko'))
        if ko is not None and ko <= now:
            out.append(f"❌ έμεινε κρατημένο ως τη σέντρα: {h.get('line')}")
        elif k in live_keys:
            out.append(f"✅ ξεμπλόκαρε (ανανεώθηκαν οι δυνάμεις): {h.get('line')} — έρχεται ως κανονικό pick με τη σημερινή τιμή")
        else:
            out.append(f"ℹ ανανεώθηκαν οι δυνάμεις — το pick δεν ισχύει πια: {h.get('line')}")
    if out:
        send('Φρένο φρεσκάδας ευρωπαϊκών' + NL + NL.join(out), 'picks')
    st['checked'] = stamp; st['n_held'] = len(cur)
    json.dump(st, open(STATE_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return dict(new=len(new), remind=len(remind), released=len(out), asked=asked)


def refresh_health(proj, now, send=_send):
    """info bot: 2 συνεχομενες αποτυχιες ανανεωσης · προβολες παλιοτερες απο PROJ_OLD_H ωρες (μια φορα ανα 6 ωρες)."""
    st = _load(STATE_F, {}); hs = st.setdefault('health', {}); msgs = []
    g = _T(proj.get('generated'))
    if g is not None and (now - g).total_seconds() / 3600 > PROJ_OLD_H:
        la = _T(hs.get('proj_old'))
        if la is None or (now - la).total_seconds() / 3600 >= 6:
            hs['proj_old'] = now.strftime('%Y-%m-%dT%H:%MZ')
            msgs.append(f"⚠ Οι ευρωπαϊκές προβολές είναι {(now - g).total_seconds() / 3600:.0f} ωρών (τελευταίο χτίσιμο {g:%d/%m %H:%M} UTC) — η ανανέωση δεν περνάει")
    try:
        import euro_refresh_due as D
        repo = os.environ.get('GH_REPO') or os.environ.get('GITHUB_REPOSITORY')
        for wf, lab in (('data-refresh.yml', 'ανανέωση μεγάλων λιγκών (data-refresh)'), ('euro-refresh.yml', 'ευρωπαϊκή ανανέωση (euro-refresh)')):
            R = D._runs(wf)
            if not R:
                continue
            comp = [r for r in sorted(R, key=lambda r: r['created'], reverse=True) if r['status'] == 'completed' and r['conclusion'] != 'skipped'][:2]
            if len(comp) == 2 and all(r['conclusion'] not in ('success', 'cancelled') for r in comp) and hs.get(wf) != comp[0]['id']:
                hs[wf] = comp[0]['id']
                msgs.append(f"⚠ {lab}: 2 συνεχόμενες αποτυχίες (τελευταία {comp[0]['created']:%d/%m %H:%M} UTC)"
                            + (f" · https://github.com/{repo}/actions/runs/{comp[0]['id']}" if repo else ''))
    except Exception as e:
        print(f'  υγεια ανανεωσης: {type(e).__name__}: {e}')
    if msgs:
        send(chr(10).join(msgs), 'info')
        json.dump(st, open(STATE_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return msgs


def apply(picks_out, proj, now):
    """καλειται απο το euro_shadow_scan: σημαδευει τα picks (eu_ok / eu_missing / note), στελνει μηνυματα, ζηταει ανανεωση."""
    import euro_picks_ledger as L
    have = set()
    for r in L._jsonl(L.LED_F):
        have.add(r.get('key'))
    bad, unchecked = evaluate(picks_out, proj, now, in_ledger=have, entry_h=L.entry_h, key_of=L._key)
    for p in picks_out:
        mid = str(p.get('mid'))
        p['eu_ok'] = mid not in bad
        if mid in bad:
            p['eu_missing'] = reason_text(bad[mid])
            p['note'] = '⏸ περιμένει ανανέωση δυνάμεων — ' + p['eu_missing'] + (' · ' + p['note'] if p.get('note') else '')
        elif mid in unchecked:
            p['fresh_unchecked'] = unchecked[mid]
    if bad:
        print(f'⚠ ΦΡΕΣΚΑΔΑ: {len(bad)} ματς με μπαγιατικη ομαδα → picks ΔΕΝ γραφονται: '
              + '; '.join(f'{k}: {reason_text(v)}' for k, v in list(bad.items())[:5]))
    res = process(picks_out, bad, now, L._key)
    refresh_health(proj, now)
    return bad, res


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    P = _load(os.path.join(ROOT, 'euro_projections.json'), {})
    V = _load(os.path.join(ROOT, 'euro_value_latest.json'), {})
    n = dt.datetime.now(UTC)
    b, u = evaluate(V.get('picks', []), P, n)
    print(f"picks {len(V.get('picks', []))} · ματς με μπαγιατικη ομαδα {len(b)} · χωρις ελεγχο {len(u)}")
    for k, v in b.items():
        print(' ', k, reason_text(v))
    for k, v in u.items():
        print('  (χωρις ελεγχο)', k, v)
