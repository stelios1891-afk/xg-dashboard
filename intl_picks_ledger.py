"""
intl_picks_ledger.py — LEDGER ΚΑΝΟΝΙΚΩΝ PICKS ΕΘΝΙΚΩΝ (25/9/2026, αποφαση Στελιου). Τρεχει σε καθε τικ του scanner (μετα το intl_dashboard_build).

Ροες:
  ΣΥΝΑΙΝΕΣΗ = το κανονικο pick (≥2 απο 3 μοντελα, handicap + over) — αυτο που παιζεται.
  Μ1 / Μ2 / Μ3 = καθε μοντελο χωριστα (χαρτινα, για να συνεχισει η συγκριση των μοντελων σε πραγματικα ματς).
Καταγραφη: ΠΡΩΤΗ εμφανιση μεσα στις 72 ωρες πριν τη σεντρα (ωρα, γραμμη, τιμη, βιβλιο, edge). Picks που πρωτοεμφανιζονται στις
  2 τελευταιες ωρες μπαινουν κανονικα, με σημειωση («μπηκε <1 ωρα πριν» / «~1-2 ωρες πριν»).
Εκκαθαριση: μετα τη σεντρα + 2.5 ωρες, με αποτελεσμα FotMob (NL A-D, AFCONQ)· AH με picks.settle, over με intl_pricing.settle_over.
Αρχειο: intl_picks_ledger.jsonl (μια γραμμη ανα pick· ξαναγραφεται ολοκληρο μονο οταν αλλαζει κατι).
Telegram (25/9, εντολη Στελιου): ΜΟΝΟ η ΣΥΝΑΙΝΕΣΗ (τα Μ1/Μ2/Μ3 ειναι χαρτινα) — μηνυμα για καθε νεο pick πριν τη σεντρα
  (σημαια tg στην εγγραφη = σταλθηκε) και συνοψη εκκαθαρισης (σημαια tg_res). Χωρις TELEGRAM_TOKEN (τοπικα) δεν στελνει
  και ΔΕΝ βαζει σημαια, ωστε να σταλει απο τον scanner.
"""
import os, sys, json, gzip, time, datetime as dt, urllib.request
import fotmob_compat  # 1/12/2026: FotMob api → σελιδα οταν ζηταει κλειδι x-mas (401)
sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import picks, intl_pricing, intl_consensus as ic

ROOT = os.path.dirname(os.path.abspath(__file__))
DASH_F = os.path.join(ROOT, 'intl_projections_dashboard.json')
LEDGER_F = os.path.join(ROOT, 'intl_picks_ledger.jsonl')
WINDOW_H = 72
SETTLE_AFTER_H = 2.5
FOTMOB = {'NL A': 9806, 'NL B': 9807, 'NL C': 9808, 'NL D': 9809, 'AFCONQ': 10608}
SEASON = '2026%2F2027'
HDR = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36',
       'Accept': '*/*', 'Referer': 'https://www.fotmob.com/'}


def load_ledger():
    rows = []
    if os.path.exists(LEDGER_F):
        for ln in open(LEDGER_F, encoding='utf-8'):
            if ln.strip():
                rows.append(json.loads(ln))
    return rows


def pick_key(comp, m, stream, p):
    return f"{comp}|{m['home']}|{m['away']}|{m['utc']}|{stream}|{p['mkt']}|{p['side']}"


def variant_of(p):
    """25/9: σημαια για τα picks των δυο αλλαγων (παρακολουθηση σε πραγματικα ματς): Σχεδιο Β = dog +x.25 με τον παλιο τροπο · βαθυ φαβορι = ≤ −2 με σωστη υπεροχη."""
    if p.get('mkt') != 'AH':
        return ''
    L = float(p['line'])
    if L > 0 and abs(L % 1 - 0.25) < 1e-9:
        return 'Σχ.Β (+x.25 παλιος τροπος)'
    if L > 0 and abs(L % 1 - 0.75) < 1e-9:                 # 30/9: και τα +x.75 των dogs με τον παλιο τροπο
        return 'Σχ.Β (+x.75 παλιος τροπος)'
    if L <= -2 + 1e-9:
        return 'βαθυ φαβορι (σωστη υπεροχη)'
    return ''


def new_entries(dash, known, now, removed=None):
    """Καθαρη λογικη (testable): νεες εγγραφες για picks που εμφανιζονται τωρα μεσα στο παραθυρο και δεν εχουν καταγραφει.
    28/9/2026 (Στελιος): pick ΣΥΝΑΙΝΕΣΗΣ που ειχε αφαιρεθει (removed) και ΞΑΝΑΒΓΑΙΝΕΙ → ΝΕΑ εγγραφη (key + '|re1', τιμη/ωρα τωρα),
    ωστε να φαινεται στο Pick History και να σταλει Telegram (π.χ. over παλιου T που ξαναβγαινει με το νεο T)."""
    out = []
    for c in dash.get('comps', []):
        comp = c['comp']
        for m in c['matches']:
            try:
                ko = dt.datetime.fromisoformat(m['utc']).replace(tzinfo=dt.timezone.utc)
            except Exception:
                continue
            hours = (ko - now).total_seconds() / 3600
            if hours <= 0 or hours > WINDOW_H:
                continue
            _cs = ic.consensus(m['picks'])           # 11/11: over NL B/C/D → ροη ΚΑΤΑΓΡΑΦΗ (χωρις Telegram/Pick History)
            streams = [('ΣΥΝΑΙΝΕΣΗ', ic.playable(_cs, comp)), ('ΚΑΤΑΓΡΑΦΗ', ic.log_only(_cs, comp))] + list(ic.model_picks(m['picks']).items())
            for stream, ps in streams:
                for p in ps:
                    k = pick_key(comp, m, stream, p); reentry = None
                    if k in known:
                        if stream == 'ΣΥΝΑΙΝΕΣΗ' and removed and k in removed and (k + '|re1') not in known:
                            reentry, k = k, k + '|re1'
                        else:
                            continue
                    known.add(k)
                    out.append(dict(key=k, stream=stream, comp=comp, home=m['home'], away=m['away'], hid=m.get('hid'), aid=m.get('aid'),
                                    ko=m['utc'], first_seen=now.strftime('%Y-%m-%d %H:%M'), hours_before=round(hours, 1),
                                    mkt=p['mkt'], role=p['role'], side=p['side'], line=p['line'], odds=p['odds'], book=p['book'],
                                    edge=p['edge'], models=p.get('models', stream), label=ic.label(p, m['home'], m['away']),
                                    late=ic.late_note(hours), market_ts=(m.get('market') or {}).get('ts'), variant=variant_of(p),
                                    **({'reentry_of': reentry} if reentry else {})))
    return out


def settle_row(r, hs, as_):
    gd = hs - as_
    if r['mkt'] == 'OVER':
        return intl_pricing.settle_over(hs + as_, r['line'], r['odds'])
    return picks.settle(gd, 1 if r['side'] == 1 else -1, r['line'], r['odds'])


def fetch_results(comps):
    """{(comp, home, away): (hs, as)} τελειωμενα ματς FotMob της σεζον 2026/27 (μονο οσα comps χρειαζονται)."""
    res = {}
    for comp in comps:
        lid = FOTMOB.get(comp)
        if not lid:
            continue
        try:
            raw = urllib.request.urlopen(urllib.request.Request(f'https://www.fotmob.com/api/data/leagues?id={lid}&season={SEASON}', headers=HDR),
                                         timeout=25).read()
            raw = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
            for mm in json.loads(raw).get('fixtures', {}).get('allMatches', []):
                st = mm.get('status', {})
                if st.get('finished') and not st.get('cancelled') and st.get('scoreStr'):
                    h, a = [int(x) for x in st['scoreStr'].replace(' ', '').split('-')[:2]]
                    # 19/10/2026: παραταση/πεναλτι → σκορ 90′ (γεγονος «FT» του matchDetails) — εκει κλεινουν τα στοιχηματα
                    if ((st.get('reason') or {}).get('short') or '').upper() in ('AET', 'PEN', 'AP') and mm.get('id'):
                        try:
                            import intl_fetch
                            md = json.loads(intl_fetch.get(f"https://www.fotmob.com/api/data/matchDetails?matchId={mm['id']}"))
                            ev = (((md.get('content') or {}).get('matchFacts') or {}).get('events') or {}).get('events', []) or []
                            ft = next((e for e in ev if e.get('type') == 'Half' and e.get('halfStrShort') == 'FT'), None)
                            if ft is not None and ft.get('homeScore') is not None:
                                h, a = int(ft['homeScore']), int(ft['awayScore'])
                        except Exception as e:
                            print(f'  90′ σκορ {mm.get("id")}: σφαλμα {str(e)[:60]}', flush=True)
                    res[(comp, mm['home']['name'], mm['away']['name'])] = (h, a)
        except Exception as e:
            print(f'  αποτελεσματα {comp}: σφαλμα {str(e)[:60]}', flush=True)
        time.sleep(0.3)
    return res


_DAYS = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']


def _gr(utc):
    """UTC 'YYYY-MM-DD HH:MM' -> ωρα Ελλαδας (ο runner του Actions ειναι σε UTC)."""
    t = dt.datetime.fromisoformat(utc).replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('Europe/Athens'))
    except Exception:
        return t + dt.timedelta(hours=3)


def tg_new_msg(rs):
    """Κειμενο Telegram για νεα picks συναινεσης (καθαρη συναρτηση, testable)."""
    out = [f"🌐 ΕΘΝΙΚΕΣ · {len(rs)} {'ΝΕΟ pick' if len(rs) == 1 else 'ΝΕΑ picks'} (συναινεση ≥2/3 μοντελων)"]
    cur = None
    for r in sorted(rs, key=lambda x: (x['ko'], x['home'], x['mkt'])):
        t = _gr(r['ko']); d = f"{_DAYS[t.weekday()]} {t.strftime('%d/%m')}"
        if d != cur:
            out.append(('\n' if cur is None else '') + f"📅 {d}"); cur = d
        out.append(f"{r['comp']} {t.strftime('%H:%M')} · {r['home']} - {r['away']}")
        out.append(f"{r['label']} ({r['book']}) · edge {r['edge'] * 100:.0f}% · {r['models']} · ~¼ μον." + (f" · {r['variant']}" if r.get('variant') else ''))
        if r.get('late'):
            out.append(f"⏱ {r['late']}")
        out.append('')
    return '\n'.join(out).rstrip()


def tg_settle_msg(rs, all_cons):
    """Κειμενο Telegram για εκκαθαρισμενα picks συναινεσης + συνολο ως τωρα."""
    out = [f"🏁 ΕΘΝΙΚΕΣ · εκκαθαριση {len(rs)} pick" + ('' if len(rs) == 1 else 's')]
    for r in sorted(rs, key=lambda x: (x['ko'], x['home'])):
        pn = r['pnl']; ic_ = '✅' if pn > 0.001 else ('❌' if pn < -0.001 else '➖')
        out.append(f"{ic_} {r['home']} - {r['away']} {r['result']} · {r['label']} → {pn:+.2f}μ")
    st = [r for r in all_cons if r.get('pnl') is not None]
    if st:
        tot = sum(r['pnl'] for r in st)
        out.append(f"\nΣυνολο συναινεσης: {len(st)} picks · {tot:+.2f}μ · ROI {tot / len(st) * 100:+.1f}%")
    return '\n'.join(out)


def telegram(rows, now):
    """Στελνει ο,τι δεν εχει σταλει. Επιστρεφει True αν αλλαξε καποια σημαια."""
    if not (os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID')):
        return False
    import notify
    cons = [r for r in rows if r['stream'] == 'ΣΥΝΑΙΝΕΣΗ' and not r.get('removed')]   # removed = αφαιρεθηκε απο τον Στελιο (26/9)
    stamp = now.strftime('%Y-%m-%d %H:%M'); changed = False
    new = [r for r in cons if not r.get('tg') and r.get('result') is None and
           dt.datetime.fromisoformat(r['ko']).replace(tzinfo=dt.timezone.utc) > now]
    if new and notify.send(tg_new_msg(new)):
        for r in new:
            r['tg'] = stamp
        changed = True
    done = [r for r in cons if r.get('pnl') is not None and not r.get('tg_res')]
    if done and notify.send(tg_settle_msg(done, cons), silent=True, channel='info'):
        for r in done:
            r['tg_res'] = stamp
        changed = True
    return changed


def track_status(rows, dash, now, known_before):
    """26/9/2026 (Στελιος): για καθε ανοιχτο pick συναινεσης — ειναι ακομα pick; Αν επεσε -> active=False + σιωπηλο Telegram
    (με την τιμη που χρειαζεται)· αν ξαναβγει (ιδια αγορα/πλευρα, οποιαδηποτε γραμμη) -> active=True + Telegram «ΞΑΝΑ PICK».
    Το ημερολογιο (τιμη πρωτης εμφανισης) ΔΕΝ αλλαζει. Επιστρεφει (αλλαξε_κατι, μηνυματα_επεσε, μηνυματα_ξανα)."""
    import intl_pick_status as ps
    M = {}
    for c in dash.get('comps', []):
        for m in c['matches']:
            M[(c['comp'], m['home'], m['away'], m['utc'])] = m
    changed, drops, backs = False, [], []
    stamp = now.strftime('%Y-%m-%d %H:%M')
    for r in rows:
        if r['stream'] != 'ΣΥΝΑΙΝΕΣΗ' or r.get('removed') or r.get('result') is not None or r['key'] not in known_before:
            continue
        try:
            if dt.datetime.fromisoformat(r['ko']).replace(tzinfo=dt.timezone.utc) <= now:
                continue
        except Exception:
            continue
        m = M.get((r['comp'], r['home'], r['away'], r['ko']))
        st = ps.status(r, m) if m else None
        if st is None:
            continue                     # χωρις αγορα αυτη τη στιγμη — δεν αλλαζει τιποτα
        prev = r.get('active', True)
        last = max([x for x in (r.get('dropped_at'), r.get('back_at')) if x] or [''])
        quiet = bool(last) and (now - dt.datetime.fromisoformat(last).replace(tzinfo=dt.timezone.utc)).total_seconds() < 30 * 60   # οχι «πινγκ-πονγκ» <30′
        r['now_line'], r['now_odds'], r['now_need'] = st['cur_line'], st['cur_odds'], st.get('need')
        if prev and not st['active']:
            r['active'] = False; r['dropped_at'] = stamp; changed = True
            if not quiet: drops.append(f"⚠ {r['comp']} · {r['home']} – {r['away']}\nμπηκε: {r['label']}\n"
                                       f"{ps.describe(r, st, r['home'], r['away'])}")
        elif not prev and st['active']:
            r['active'] = True; r['back_at'] = stamp; changed = True
            _pl = False
            try:
                from played import is_played      # 27/10/2026 (Στελιος): «ΞΑΝΑ PICK» οχι για οσα εχει παιξει (✅ στο dashboard)
                _pl = is_played(r['home'], r['away'], 'Over' if r.get('mkt') == 'OVER' else (1 if r.get('side') == 1 else -1), str(r['ko']).replace(' ', 'T'))
            except Exception:
                pass
            if not quiet and not _pl: backs.append(f"🔁 ΞΑΝΑ PICK · {r['comp']} · {r['home']} – {r['away']}\n{ps.describe(r, st, r['home'], r['away'])}"
                                       f" · {st.get('models') or ''}\n(αρχικα: {r['label']}, {r['first_seen']} UTC)")
    return changed, drops, backs


def main():
    now = dt.datetime.now(dt.timezone.utc)
    try:
        dash = json.load(open(DASH_F, encoding='utf-8'))
    except Exception:
        print('χωρις intl_projections_dashboard.json — τιποτα'); return
    rows = load_ledger(); known = {r['key'] for r in rows}; known_before = set(known)
    removed = {r['key'] for r in rows if r.get('removed') and r.get('stream') == 'ΣΥΝΑΙΝΕΣΗ'}
    add = new_entries(dash, known, now, removed)
    # 1/10/2026 (Στελιος): ΦΡΕΝΟ — κανενα νεο pick αν τα αποτελεσματα/ratings των ομαδων του δεν ειναι ενημερωμενα (intl_freshness)
    import intl_freshness as fr
    prev_g = fr.load_state(); warned = set(prev_g.get('warned', []))
    if add:
        g = fr.check(now); keep, held = [], []
        for r in add:
            why = fr.blocked(r, g)
            (held if why else keep).append((r, why))
        add = [r for r, _ in keep]
        bkeys = [r['key'] for r, _ in held]
        new_warn = [(r, why) for r, why in held if r['stream'] == 'ΣΥΝΑΙΝΕΣΗ' and r['key'] not in warned]
        for r, why in held:
            print(f"  ⏸ ΦΡΕΝΟ: {r['comp']} {r['home']} – {r['away']} · {r['label']} → {why}")
        if new_warn and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
            import notify
            NL = chr(10)
            notify.send('⏸ ΕΘΝΙΚΕΣ · pick ΚΡΑΤΗΘΗΚΕ (δεν βγαινει μεχρι να ανανεωθουν αποτελεσματα/ratings)' + NL + NL +
                        (NL + NL).join(f"{r['comp']} · {r['home']} – {r['away']}{NL}{r['label']}{NL}{why}" for r, why in new_warn), channel='info')
        warned |= {r['key'] for r, _ in new_warn}
        fr.save_state(dict(g, warned=sorted(warned)), bkeys)
    else:
        fr.save_state(dict({k: prev_g.get(k) for k in ('ok_ratings', 'missing_matches', 'fotmob_ok', 'note', 'checked')},
                           stale_teams={}, warned=sorted(warned)), [])
    changed = bool(add)
    rows += add
    # εκκαθαριση
    due = [r for r in rows if r.get('result') is None and
           (now - dt.datetime.fromisoformat(r['ko']).replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600 >= SETTLE_AFTER_H]
    if due:
        res = fetch_results(sorted({r['comp'] for r in due}))
        for r in due:
            sc = res.get((r['comp'], r['home'], r['away']))
            if sc:
                r['result'] = f'{sc[0]}-{sc[1]}'; r['pnl'] = round(settle_row(r, *sc), 4); changed = True
    changed = telegram(rows, now) or changed
    # 26/9: παρακολουθηση καταστασης (επεσε / ξανα pick) + Telegram
    ch2, drops, backs = track_status(rows, dash, now, known_before)
    changed = changed or ch2
    if (drops or backs) and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
        import notify
        if backs:
            notify.send('\n\n'.join(backs))
        if drops:
            notify.send('🌐 ΕΘΝΙΚΕΣ · pick που δεν ισχυει πια (αλλαξε η τιμη/γραμμη ή το μοντελο)\n\n' + '\n\n'.join(drops), silent=True)
    for t in backs + drops:
        print(t)
    if changed:
        with open(LEDGER_F, 'w', encoding='utf-8') as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + '\n')
    cons = [r for r in rows if r['stream'] == 'ΣΥΝΑΙΝΕΣΗ' and not r.get('removed')]; st_ = [r for r in cons if r.get('pnl') is not None]
    print(f'intl ledger: +{len(add)} νεες ({sum(1 for r in add if r["stream"] == "ΣΥΝΑΙΝΕΣΗ")} συναινεσης) · εκκαθαρισμενα συναινεσης {len(st_)}'
          + (f' · ROI {sum(r["pnl"] for r in st_) / len(st_) * 100:+.1f}%' if st_ else '') + f' · συνολο εγγραφων {len(rows)}')


if __name__ == '__main__':
    main()
