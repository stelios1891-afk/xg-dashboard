# -*- coding: utf-8 -*-
"""euro_parallel_log.py — ΠΑΡΑΛΛΗΛΟ ΤΡΕΞΙΜΟ ευρωπαικων 2026-27 (9/12/2026, εγκριση Στελιου). ΜΟΝΟ ΚΑΤΑΓΡΑΦΗ.
Δεν αλλαζει picks / Telegram / ημερολογιο / dashboard. Τρεχει στον scanner μετα το euro_shadow_scan (μη κρισιμο).

Για καθε ευρωπαικο ματς ΠΡΙΝ τη σεντρα (ως 200ω μπροστα, με γραμμη αγορας) γραφει μια γραμμη στο euro_parallel.jsonl με:
  · ωρα καταγραφης t (δεν αλλαζει ποτε — το αρχειο ΜΟΝΟ μεγαλωνει, καμια συμπληρωση εκ των υστερων)
  · ταυτοτητα προδιαγραφης (spec_id) και, ανα μηχανη, ταυτοτητα χτισιματος λιστας (list_build) + ωρα χτισιματος προβλεψεων (gen)
  · τιμες αγορας εκεινης της στιγμης
  · προβλεψη καθε μηχανης: live · new · new_sl · new_ins · new_k116 (παραλλαγη απο 9/12/2026) · new_xgP (παραλλαγη απο 10/12/2026) · new_jan (απο το χτισιμο λιστας 1/1/2027) — ή ok=false + ΑΙΤΙΑ οταν μια μηχανη δεν εχει προβλεψη
  · τα picks καθε μηχανης με τους ΙΔΙΟΥΣ κανονες & κατωφλια: τρεχει ΑΥΤΟΥΣΙΟΣ ο κωδικας του euro_shadow_scan.main() πανω στις προβλεψεις της
    (σε προσωρινο φακελο), και η εισοδος στο «ημερολογιο» της μηχανης με τον ΙΔΙΟ κανονα του euro_picks_ledger.entries() (πρωτη εμφανιση ≤72ω / ≤168ω UCL)
Τιμη κλεισιματος & αποτελεσμα ΔΕΝ γραφονται εδω: τα διαβαζει το euro_parallel_eval.py απο τα αρχεια του scanner (euro_odds_hist.jsonl, europe_fixtures_2627.json).
Νεα γραμμη για ενα ματς μονο οταν αλλαξε κατι (αγορα / προβλεψη / picks) ή μπηκε νεα εισοδος.
ΑΠΟΚΛΙΣΗ (ιδια και για τις 4 μηχανες): το φρενο φρεσκαδας (euro_fresh_guard) και η ενδειξη κουρασης δεν τρεχουν εδω (θα εστελναν μηνυματα / θα εγραφαν σε live αρχεια).
"""
import os, sys, io, json, shutil, tempfile, contextlib, datetime as dt
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
P = lambda f: os.path.join(ROOT, f)
OUT_F, ST_F = P('euro_parallel.jsonl'), P('euro_parallel_state.json')
ENGINES = ['live', 'new', 'new_sl', 'new_ins', 'new_k116', 'new_xgP', 'new_jan']      # new_k116: νεα παραλλαγη 9/12/2026 (βραδυ) — ιδια με new αλλα κ 1.16
PROJ = {'live': ('euro_projections.json', 'euro_projections_uel80.json')}
PROJ.update({e: (f'euro_parallel_proj_{e}.json', f'euro_parallel_proj_{e}_uel80.json') for e in ENGINES[1:]})
STALE_H = 6.0          # προβλεψεις παραλληλης μηχανης παλιοτερες απο της live κατα >6ω = η αλυσιδα της δεν ετρεξε → «χωρις προβλεψη» (αιτια: μπαγιατικη)
HORIZON_H = 200        # οπως euro_shadow_scan.PICK_HORIZON_H
UTC = dt.timezone.utc


def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)
    except Exception:
        return None


def load_engines():
    """{μηχανη: dict(ok, reason, gen, list_build, main{mid: m}, p80 path)}"""
    out = {}
    for e in ENGINES:
        f, f80 = PROJ[e]
        try:
            d = json.load(open(P(f), encoding='utf-8'))
        except Exception as ex:
            out[e] = dict(ok=False, reason=f'λειπει/δεν διαβαζεται το {f} ({type(ex).__name__})'); continue
        par = d.get('parallel') or {}
        if e != 'live' and par.get('engine') != e:
            out[e] = dict(ok=False, reason=f'το {f} δεν εχει ταυτοτητα μηχανης {e}'); continue
        out[e] = dict(ok=True, gen=d.get('generated'), list_build=(par.get('list_build') if e != 'live' else 'league_offsets.json'),
                      spec=(par.get('spec_id') if e != 'live' else 'live'), kappa=d.get('ucl_fav_scale'),
                      main={str(m['mid']): m for m in d.get('matches', [])}, f=P(f), f80=(P(f80) if os.path.exists(P(f80)) else None))
    g0 = _dt((out.get('live') or {}).get('gen'))
    for e in ENGINES[1:]:
        if out[e].get('ok') and g0 is not None:
            g = _dt(out[e]['gen'])
            if g is None or (g0 - g).total_seconds() > STALE_H * 3600:
                out[e] = dict(ok=False, reason=f"μπαγιατικες προβλεψεις ({out[e]['gen']} εναντι live {out['live']['gen']})")
    return out


def run_rules(eng, led_rows, odds_f):
    """Τρεχει ΑΥΤΟΥΣΙΟ το euro_shadow_scan.main() πανω στις προβλεψεις της μηχανης, μεσα σε προσωρινο φακελο → λιστα picks."""
    import euro_shadow_scan as ESS
    tmp = tempfile.mkdtemp(prefix='europar_')
    try:
        shutil.copy(eng['f'], os.path.join(tmp, 'euro_projections.json'))
        if eng.get('f80'):
            shutil.copy(eng['f80'], os.path.join(tmp, 'euro_projections_uel80.json'))
        shutil.copy(odds_f, os.path.join(tmp, 'euro_odds_latest.json'))
        with open(os.path.join(tmp, 'euro_picks_ledger.jsonl'), 'w', encoding='utf-8') as fh:     # για τον κανονα «τελευταιο 2ωρο» (πρωτη εμφανιση)
            for k, rule in led_rows.items():
                fh.write(json.dumps(dict(key=k, rule=rule), ensure_ascii=False) + chr(10))
        names = ('ROOT', 'PROJ_F', 'PROJ80_F', 'ODDS_F', 'OUT_F', 'ST_F')
        saved = {n: getattr(ESS, n) for n in names}
        blocked = {n: sys.modules.get(n, '__absent__') for n in ('euro_fresh_guard', 'fatigue_flags')}
        try:
            ESS.ROOT = tmp
            ESS.PROJ_F = os.path.join(tmp, 'euro_projections.json'); ESS.PROJ80_F = os.path.join(tmp, 'euro_projections_uel80.json')
            ESS.ODDS_F = os.path.join(tmp, 'euro_odds_latest.json'); ESS.OUT_F = os.path.join(tmp, 'euro_shadow.jsonl'); ESS.ST_F = os.path.join(tmp, 'euro_shadow_state.json')
            for n in blocked:
                sys.modules[n] = None          # import → ImportError → τα try/except του main() τα προσπερνουν (κανενα μηνυμα, κανενα live αρχειο)
            with contextlib.redirect_stdout(io.StringIO()):
                ESS.main()
        finally:
            for n, v in saved.items():
                setattr(ESS, n, v)
            for n, v in blocked.items():
                if v == '__absent__': sys.modules.pop(n, None)
                else: sys.modules[n] = v
        picks_ = json.load(open(os.path.join(tmp, 'euro_value_latest.json'), encoding='utf-8')).get('picks', [])
        for p in picks_:
            p.pop('eu_ok', None); p.pop('eu_missing', None)
        return picks_
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def load_state():
    try:
        st = json.load(open(ST_F, encoding='utf-8'))
    except Exception:
        st = dict(sig={}, led={e: {} for e in ENGINES}, shadow_tot={e: [] for e in ENGINES}, ko={})
        if os.path.exists(OUT_F):                      # χαθηκε το state → ξαναχτισιμο απο το ιδιο το αρχειο καταγραφης (ποτε διπλη εισοδος)
            for ln in open(OUT_F, encoding='utf-8'):
                try: r = json.loads(ln)
                except Exception: continue
                st['ko'][r['mid']] = r['ko']
                for e, rows in (r.get('entries') or {}).items():
                    for x in rows:
                        st['led'].setdefault(e, {})[x['key']] = x.get('rule')
                        if x.get('mkt') in ('OVER', 'UNDER') and x.get('no_play'):
                            st['shadow_tot'].setdefault(e, []).append(x['key'])
    for e in ENGINES:
        st['led'].setdefault(e, {}); st['shadow_tot'].setdefault(e, [])
    return st


def main():
    try:
        if not json.load(open(P('euro_parallel_switch.json'), encoding='utf-8')).get('enabled', False):
            print('euro parallel: ΚΛΕΙΣΤΟ (euro_parallel_switch.json) — τιποτα'); return
    except Exception as ex:
        print(f'euro parallel: δεν διαβαζεται ο διακοπτης ({type(ex).__name__}) — τιποτα'); return
    import euro_picks_ledger as EPL
    now = dt.datetime.now(UTC)
    try:
        _sp = json.load(open(P('euro_parallel_spec.json'), encoding='utf-8')); spec_id = _sp['spec_id']; UNT = set(_sp.get('untested_leagues') or [])
    except Exception:
        spec_id = None; UNT = set()
    odds_f = P('euro_odds_latest.json')
    try:
        O = json.load(open(odds_f, encoding='utf-8')).get('odds', {})
    except Exception as ex:
        print(f'euro parallel: χωρις αποδοσεις ({type(ex).__name__}) — τιποτα'); return
    ENG = load_engines()
    st = load_state()
    picks_by, entries_by = {}, {}
    for e in ENGINES:
        if not ENG[e].get('ok'):
            continue
        try:
            pk = run_rules(ENG[e], st['led'][e], odds_f)
        except Exception as ex:
            ENG[e] = dict(ok=False, reason=f'σφαλμα κανονων ({type(ex).__name__}: {str(ex)[:80]})'); continue
        have = EPL.Keys(st['led'][e].keys()); have.shadow_tot = set(st['shadow_tot'][e])
        new = EPL.entries(pk, now, have)
        for x in new:
            st['led'][e][x['key']] = x.get('rule')
        st['shadow_tot'][e] = sorted(have.shadow_tot)
        for p in pk:
            picks_by.setdefault(str(p['mid']), {}).setdefault(e, []).append(
                dict(key=EPL._key(p), role=p.get('role'), side=p.get('side'), line=p.get('line'), odds=p.get('odds'), edge=p.get('edge'),
                     rule=p.get('rule'), no_play=bool(p.get('no_play'))))
        for x in new:
            entries_by.setdefault(str(x['mid']), {}).setdefault(e, []).append(x)
    mids = {}
    for e in ENGINES:
        for mid, m in (ENG[e].get('main') or {}).items():
            mids.setdefault(mid, m)
    n_new = n_ent = 0
    with open(OUT_F, 'a', encoding='utf-8') as out:
        for mid, m0 in sorted(mids.items(), key=lambda kv: str(kv[1].get('utc'))):
            ko = _dt(m0.get('utc')); mk = O.get(mid)
            if ko is None or ko <= now or (ko - now).total_seconds() > HORIZON_H * 3600 or not mk or mk.get('line') is None:
                continue
            rec = dict(t=now.isoformat(timespec='minutes'), spec_id=spec_id, mid=mid, comp=m0.get('comp'), rnd=m0.get('round'), ko=m0.get('utc'),
                       home=m0.get('home'), away=m0.get('away'), hid=m0.get('hid'), aid=m0.get('aid'), hb=round((ko - now).total_seconds() / 3600, 1),
                       mkt={k: mk.get(k) for k in ('line', 'oh', 'oa', 'tl', 'to', 'tu', 'when')}, eng={}, picks={}, entries={})
            sig = [mk.get(k) for k in ('line', 'oh', 'oa', 'tl', 'to', 'tu')]
            _lgs = {(ENG[e].get('main') or {}).get(mid, {}).get(k) for e in ENGINES for k in ('lg_h', 'lg_a')} & UNT
            if _lgs:
                rec['untested_lg'] = sorted(_lgs)      # ομαδα απο λιγκα με τιμη λιστας που ΔΕΝ εχει ελεγχθει σε backtest
            for e in ENGINES:
                E = ENG[e]
                if not E.get('ok'):
                    rec['eng'][e] = dict(ok=False, reason=E.get('reason')); sig.append((e, 'x')); continue
                m = E['main'].get(mid)
                if m is None:
                    rec['eng'][e] = dict(ok=False, reason='το ματς δεν υπαρχει στις προβλεψεις της μηχανης', gen=E['gen'], list_build=E['list_build']); sig.append((e, 'x')); continue
                if not m.get('covered'):
                    rec['eng'][e] = dict(ok=False, reason=m.get('note') or 'χωρις δυναμη ομαδας', gen=E['gen'], list_build=E['list_build']); sig.append((e, 'x')); continue
                rec['eng'][e] = dict(ok=True, spec=E['spec'], list_build=E['list_build'], gen=E['gen'], kappa=E.get('kappa'),
                                     xgh=m.get('xgh'), xga=m.get('xga'), xgh_ou=m.get('xgh_ou'), xga_ou=m.get('xga_ou'),
                                     p1=m.get('p1'), px=m.get('px'), p2=m.get('p2'), src_h=m.get('src_h'), src_a=m.get('src_a'), lg_h=m.get('lg_h'), lg_a=m.get('lg_a'))
                pk = picks_by.get(mid, {}).get(e, [])
                rec['picks'][e] = pk
                if entries_by.get(mid, {}).get(e):
                    rec['entries'][e] = entries_by[mid][e]
                sig.append((e, m.get('xgh'), m.get('xga'), m.get('xgh_ou'), m.get('xga_ou'), E['list_build'], sorted(p['key'] for p in pk)))
            sig = json.dumps(sig, ensure_ascii=False, sort_keys=True)
            if st['sig'].get(mid) == sig and not rec['entries']:
                continue
            st['sig'][mid] = sig; st['ko'][mid] = m0.get('utc')
            out.write(json.dumps(rec, ensure_ascii=False) + chr(10)); n_new += 1; n_ent += sum(len(v) for v in rec['entries'].values())
    cut = now - dt.timedelta(days=4)                    # καθαρισμα state για ματς που εχουν παιχτει (το αρχειο καταγραφης δεν αγγιζεται)
    old = {mid for mid, k in st['ko'].items() if (_dt(k) or now) < cut}
    for mid in old:
        st['ko'].pop(mid, None); st['sig'].pop(mid, None)
        for e in ENGINES:
            for k in [k for k in st['led'][e] if k.split('|')[0] == mid]:
                st['led'][e].pop(k, None)
            st['shadow_tot'][e] = [k for k in st['shadow_tot'][e] if k.split('|')[0] != mid]
    json.dump(st, open(ST_F + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False); os.replace(ST_F + '.tmp', ST_F)
    bad = [f"{e}: {ENG[e].get('reason')}" for e in ENGINES if not ENG[e].get('ok')]
    print(f'euro parallel: {n_new} νεες γραμμες · {n_ent} νεες εισοδοι' + (' · ΧΩΡΙΣ ΠΡΟΒΛΕΨΗ → ' + ' | '.join(bad) if bad else ''))


if __name__ == '__main__':
    main()
