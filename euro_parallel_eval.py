# -*- coding: utf-8 -*-
"""euro_parallel_eval.py — ΑΞΙΟΛΟΓΗΣΗ του παραλληλου τρεξιματος ευρωπαικων 2026-27.
ΠΑΓΩΜΕΝΟ 9/12/2026 (εγκριση Στελιου), ΠΡΙΝ καταγραφει το πρωτο ματς. Αλλαγη = νεο αρχειο με ημερομηνια, οχι διορθωση αυτου.

ΚΡΙΤΗΡΙΟ (δηλωμενο πριν): ΤΙΜΗ ΕΝΑΝΤΙ ΚΛΕΙΣΙΜΑΤΟΣ, ανα μηχανη και ανα κανονα. Αποφαση στο τελος της σεζον.
  · pick μηχανης = η ΕΙΣΟΔΟΣ που εγραψε το euro_parallel_log.py (πρωτη εμφανιση ≤72ω / ≤168ω UCL, μια ανα ματς & πλευρα — κανονας euro_picks_ledger)
  · κλεισιμο = τελευταια καταγραφη του euro_odds_hist.jsonl πριν τη σεντρα (ιδιο με το Pick History)
  · CLV % = απλη μεθοδος του Pick History (dashboard/ledger_view._intl_close): τιμη μας / τιμη κλεισιματος της ιδιας πλευρας − 1, με το περιθωριο·
    αν η γραμμη εκλεισε αλλου, το κλεισιμο μεταφραζεται στη δικη μας γραμμη (≈)
  · ΦΡΕΣΚΑΔΑ (9/12/2026, πριν το πρωτο ματς): ενα ματς μετραει ΜΟΝΟ αν στην τελευταια καταγραφη πριν τη σεντρα ΟΛΕΣ οι μηχανες εχουν προβλεψη ΚΑΙ
    ειτε ολες ειναι απο το ιδιο τρεξιμο (ωρες υπολογισμου σε αποσταση ≤3ω μεταξυ τους) ειτε καθεμια υπολογιστηκε μεσα στις 36ω πριν τη σεντρα.
    Αλλιως το ματς ΒΓΑΙΝΕΙ ΓΙΑ ΟΛΕΣ τις μηχανες και μετριεται χωριστα ως «μπαγιατικο».
  · ματς με ομαδα απο τις 5 λιγκες με ατεσταριστη τιμη λιστας (untested_lg) φαινονται και χωριστα
  · δευτερευοντα (ΔΕΝ αποφασιζουν): μοναδες κερδους στο 90′ (σκορ απο europe_fixtures_2627.json), ποσα picks κοινα με τη live
Τιποτα δεν γραφεται πισω στο αρχειο καταγραφης.

Χρηση:  python euro_parallel_eval.py            (ολα)
        python euro_parallel_eval.py 2026-12-10 (μονο ματς με σεντρα απο αυτη τη μερα και μετα)
"""
import os, sys, json, math, datetime as dt
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'dashboard'))
P = lambda f: os.path.join(ROOT, f)
ENGINES = ['live', 'new', 'new_sl', 'new_ins', 'new_k116', 'new_xgP', 'new_jan']
LAB = {'live': 'live (σημερινη)', 'new': 'νεα λιστα + κ κανονα', 'new_sl': 'νεα + ÷ s_L', 'new_ins': 'νεα + ενημερωση καθε Δευτερα', 'new_xgP': 'νεα κ1.16 + διορθωση xG (απο 10/12)', 'new_jan': 'νεα κ1.16 + λιστα Ιανουαριου (απο 1/1)', 'new_k116': 'νεα λιστα + κ 1.16 (απο 9/12)'}
COMP = {'ChampionsLeague': 'UCL', 'EuropaLeague': 'UEL', 'ConferenceLeague': 'UECL'}
UTC = dt.timezone.utc
SAME_RUN_H, FRESH_H = 3.0, 36.0
LATE = ('new_xgP', 'new_jan')      # παραλλαγες που προστεθηκαν μετα την εναρξη: η φρεσκαδα κρινεται στις αρχικες μηχανες· η καθυστερημενη συγκρινεται με τη live μονο στα ματς που εχει προβλεψη
CORE = [e for e in ENGINES if e not in LATE]


def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)
    except Exception:
        return None


def _jsonl(f):
    out = []
    if os.path.exists(f):
        for ln in open(f, encoding='utf-8'):
            if ln.strip():
                try: out.append(json.loads(ln))
                except Exception: pass
    return out


def rule_label(x):
    c = COMP.get(x.get('comp'), x.get('comp')); role = x.get('role'); rule = x.get('rule')
    if rule == 'uel_home_fav': return 'UEL φαβορι εντος'
    if rule == 'uecl_b_dog': return 'UECL Β αουτσαιντερ χωρις FotMob'
    if rule == 'uecl_b_under': return 'UECL Β under'
    if x.get('no_play'): return f'ΣΚΙΑ {c} {role}' + (f' ({rule})' if rule else '')
    return f'{c} {role}'


def ms(v):
    if not v: return '   —   '
    m = sum(v) / len(v)
    if len(v) < 2: return f'{100 * m:+5.1f}%      '
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)); return f'{100 * m:+5.1f}% ±{100 * sd / math.sqrt(len(v)):4.1f}'


def main():
    import picks, intl_pricing, ledger_view
    since = _dt(sys.argv[1]) if len(sys.argv) > 1 else None
    rows = _jsonl(P('euro_parallel.jsonl'))
    if not rows:
        print('κενο αρχειο καταγραφης'); return
    # ---- αλυσιδα: ματς, γραμμες, μηχανες χωρις προβλεψη
    mids = {}; noeng = {e: {} for e in ENGINES}; okeng = {e: set() for e in ENGINES}; specs = set(); builds = {e: set() for e in ENGINES}
    ent = {e: {} for e in ENGINES}
    for r in rows:
        ko = _dt(r.get('ko'))
        if ko is None or (since and ko < since): continue
        mids[r['mid']] = r; specs.add(r.get('spec_id'))
        for e in ENGINES:
            g = (r.get('eng') or {}).get(e) or {}
            if g.get('ok'): okeng[e].add(r['mid']); builds[e].add(g.get('list_build'))
            else: noeng[e].setdefault(r['mid'], g.get('reason'))
            for x in (r.get('entries') or {}).get(e, []):
                ent[e].setdefault(x['key'], dict(x, t=r['t']))          # πρωτη εισοδος ανα κλειδι
    now = dt.datetime.now(UTC)
    played = {m for m, r in mids.items() if _dt(r['ko']) < now}
    # ---- φρεσκαδα: κρινεται στην ΤΕΛΕΥΤΑΙΑ καταγραφη πριν τη σεντρα (mids[m] = τελευταια γραμμη του ματς)
    stale = {}
    for m, r in mids.items():
        ko = _dt(r['ko']); g = [(r.get('eng') or {}).get(e) or {} for e in CORE]
        if not all(x.get('ok') for x in g):
            stale[m] = 'μηχανη χωρις προβλεψη: ' + ', '.join(e for e, x in zip(CORE, g) if not x.get('ok')); continue
        ts = [_dt(x.get('gen')) for x in g]
        if any(t is None for t in ts): stale[m] = 'χωρις ωρα υπολογισμου'; continue
        same = (max(ts) - min(ts)).total_seconds() <= SAME_RUN_H * 3600; fresh = all((ko - t).total_seconds() <= FRESH_H * 3600 for t in ts)
        if not (same or fresh): stale[m] = 'προβλεψεις απο διαφορετικο τρεξιμο και παλιοτερες απο 36ω'
    unt = {m for m, r in mids.items() if r.get('untested_lg')}
    print('=' * 150); print(f'ΠΑΡΑΛΛΗΛΟ ΤΡΕΞΙΜΟ ΕΥΡΩΠΑΪΚΩΝ — αξιολογηση (προδιαγραφη {", ".join(sorted(str(s) for s in specs))})' + (f' · ματς απο {sys.argv[1]}' if since else '')); print('=' * 150)
    print(f'ματς που καταγραφηκαν πριν τη σεντρα: {len(mids)} ({len(played)} εχουν παιχτει) · γραμμες καταγραφης: {len(rows)}')
    _why = {}
    for m in stale:
        if m in played: _why[stale[m]] = _why.get(stale[m], 0) + 1
    print(f'ΦΡΕΣΚΑΔΑ: απο τα {len(played)} παιγμενα ματς ΜΕΤΡΑΝΕ {len([m for m in played if m not in stale])} · «ΜΠΑΓΙΑΤΙΚΑ» (εκτος για ολες τις μηχανες) {len([m for m in played if m in stale])}' + (' → ' + ' · '.join(f'{k}: {v}' for k, v in sorted(_why.items(), key=lambda kv: -kv[1])) if _why else '')
          + f' · ματς με ομαδα απο ατεσταριστη λιγκα: {len(unt & played)}')
    for e in ENGINES:
        only_bad = [m for m in noeng[e] if m not in okeng[e]]
        why = {}
        for m in only_bad: why[noeng[e][m]] = why.get(noeng[e][m], 0) + 1
        print(f'   {LAB[e]:30s} προβλεψη σε {len(okeng[e]):3d} ματς · ΠΟΤΕ προβλεψη σε {len(only_bad):3d}' + (' (' + ' · '.join(f'{k}: {v}' for k, v in sorted(why.items(), key=lambda kv: -kv[1])[:3]) + ')' if why else '')
              + f' · χτισιματα λιστας: {", ".join(sorted(str(b) for b in builds[e])) or "—"}')
    # ---- κλεισιμο & αποτελεσμα
    last = {}
    for h in _jsonl(P('euro_odds_hist.jsonl')):
        m = str(h.get('mid'))
        if m in mids:
            t = _dt(h.get('t')); ko = _dt(mids[m]['ko'])
            if t is not None and ko is not None and t < ko: last[m] = h
    score = {}
    try:
        for key, ms_ in json.load(open(P('europe_fixtures_2627.json'), encoding='utf-8')).items():
            for m in ms_:
                if m.get('finished') and m.get('score'):
                    try:
                        a, b = str(m['score']).replace(' ', '').split('-'); score[str(m['mid'])] = (int(a), int(b))
                    except Exception: pass
    except Exception: pass
    # ---- ανα μηχανη & κανονα (T = ματς που μετρανε · TS = μπαγιατικα, χωριστα)
    T = {}; TS = {}
    for e in ENGINES:
        for k, x in ent[e].items():
            mid = str(x['mid'])
            if mid not in played: continue
            ou = x.get('mkt') in ('OVER', 'UNDER')
            r = dict(mkt=x.get('mkt'), side=(0 if ou else (1 if x.get('side') == 1 else -1)), hcap=float(x['line']), odds=float(x['odds']))
            c = last.get(mid) or {}
            try: ledger_view._intl_close(r, dict(line=c.get('line'), oh=c.get('oh'), oa=c.get('oa'), ou_line=c.get('tl'), over=c.get('to'), under=c.get('tu')))
            except Exception: pass
            clv = r.get('clv_pct') if r.get('clv_pct') is not None else r.get('clv_est_pct')
            pnl = None
            if mid in score:
                hs, as_ = score[mid]
                pnl = (intl_pricing.settle_over(hs + as_, r['hcap'], r['odds']) if x.get('mkt') == 'OVER' else intl_pricing.settle_under(hs + as_, r['hcap'], r['odds']) if x.get('mkt') == 'UNDER'
                       else picks.settle(hs - as_, r['side'], r['hcap'], r['odds']))
            (TS if mid in stale else T).setdefault(e, []).append(dict(key=k, mid=mid, tot=ou, lab=rule_label(x), shadow=bool(x.get('no_play')), clv=clv, pnl=pnl, edge=x.get('edge'), hb=x.get('hours_before'), unt=mid in unt))
    print('\nΤΙΜΗ ΕΝΑΝΤΙ ΚΛΕΙΣΙΜΑΤΟΣ (CLV % απλη μεθοδος, μεσος ±τυπικο σφαλμα · + = πηραμε καλυτερη τιμη απο το κλεισιμο) — μονο ματς που εχουν παιχτει')
    print(f'   {"μηχανη":30s} │ ΚΑΝΟΝΙΚΑ picks: n · CLV %        · νικες vs κλεισιμο · μοναδες 90′ │ ΣΚΙΕΣ: n · CLV %        │ κοινα με live (κανονικα)')
    liveK = {t['key'] for t in T.get('live', []) if not t['shadow']}
    for e in ENGINES:
        R = T.get(e, []); A = [t for t in R if not t['shadow']]; S = [t for t in R if t['shadow']]
        ca = [t['clv'] for t in A if t['clv'] is not None]; cs = [t['clv'] for t in S if t['clv'] is not None]; pn = [t['pnl'] for t in A if t['pnl'] is not None]
        common = len({t['key'] for t in A} & liveK)
        print(f'   {LAB[e]:30s} │ {len(A):4d} · {ms(ca)} · {sum(1 for v in ca if v > 0):3d}/{len(ca):<3d}           · {sum(pn):+6.2f} ({len(pn)}) │ {len(S):4d} · {ms(cs)} │ {common}/{len(A)}')
    print('\nΑΝΑ ΚΑΝΟΝΑ (n · CLV %)')
    labs = sorted({t['lab'] for e in ENGINES for t in T.get(e, [])}, key=lambda s: (s.startswith('ΣΚΙΑ'), s))
    print(f'   {"κανονας":44s} │ ' + ' │ '.join(f'{LAB[e][:24]:24s}' for e in ENGINES))
    for lb in labs:
        cells = []
        for e in ENGINES:
            v = [t for t in T.get(e, []) if t['lab'] == lb]; c = [t['clv'] for t in v if t['clv'] is not None]
            cells.append(f'{len(v):3d} · {ms(c)}'.ljust(24))
        print(f'   {lb:44s} │ ' + ' │ '.join(cells))
    # ---- (προσθηκη 10/12/2026) ΚΑΝΟΝΕΣ ΣΥΝΟΛΩΝ χωριστα: n · CLV % · μοναδες 90′ ανα κανονα και μηχανη (κανονικα picks, ματς που μετρανε)
    tl = sorted({t['lab'] for e in ENGINES for t in T.get(e, []) if t.get('tot') and not t['shadow']})
    print('\nΚΑΝΟΝΕΣ ΣΥΝΟΛΩΝ (over/under) — n · CLV % ±τυπικο σφαλμα · μοναδες 90′ (ποσα με αποτελεσμα)')
    if not tl: print('   κανενα pick συνολων ακομα')
    for lb in tl + (['ΟΛΑ ΤΑ ΣΥΝΟΛΑ'] if len(tl) > 1 else []):
        print(f'   {lb}')
        for e in ENGINES:
            v = [t for t in T.get(e, []) if t.get('tot') and not t['shadow'] and (lb == 'ΟΛΑ ΤΑ ΣΥΝΟΛΑ' or t['lab'] == lb)]
            c = [t['clv'] for t in v if t['clv'] is not None]; pp = [t['pnl'] for t in v if t['pnl'] is not None]
            print(f'      {LAB[e]:38s} {len(v):3d} · {ms(c)} · {sum(pp):+6.2f} ({len(pp)})')
    # ---- picks που ΔΙΑΦΕΡΟΥΝ απο τη live (εκει κρινεται η αλλαγη)
    # (προσθηκη 9/12/2026 βραδυ, πριν το πρωτο ματς: χωριστη μετρηση κοινα / μονο live / μονο παραλλαγη, για ΚΑΘΕ παραλλαγη εναντι της live)
    print('\nΚΑΘΕ ΠΑΡΑΛΛΑΓΗ ΕΝΑΝΤΙ ΤΗΣ LIVE (κανονικα picks, ματς που μετρανε): n · CLV % · μοναδες 90′ (ποσα με αποτελεσμα)')
    def _grp(v):
        c = [t['clv'] for t in v if t['clv'] is not None]; pp = [t['pnl'] for t in v if t['pnl'] is not None]; return f'{len(v):3d} · {ms(c)} · {sum(pp):+6.2f} ({len(pp)})'
    for e in ENGINES[1:]:
        A = {t['key']: t for t in T.get(e, []) if not t['shadow']}; L = {t['key']: t for t in T.get('live', []) if not t['shadow'] and (e not in LATE or str(t['mid']) in okeng[e])}
        print(f'   {LAB[e]:30s} │ ΚΟΙΝΑ (τιμη παραλλαγης) {_grp([A[k] for k in A if k in L])} │ ΚΟΙΝΑ (τιμη live) {_grp([L[k] for k in L if k in A])} │ ΜΟΝΟ ΠΑΡΑΛΛΑΓΗ {_grp([A[k] for k in A if k not in L])} │ ΜΟΝΟ LIVE {_grp([L[k] for k in L if k not in A])}')
    print('\nΧΩΡΙΣΤΑ (δεν μπαινουν στα παραπανω / υποσυνολο): κανονικα picks n · CLV %')
    for e in ENGINES:
        a = [t for t in TS.get(e, []) if not t['shadow']]; u = [t for t in T.get(e, []) if not t['shadow'] and t['unt']]
        print(f'   {LAB[e]:30s} │ ΜΠΑΓΙΑΤΙΚΑ ματς (εκτος): {len(a):3d} · {ms([t["clv"] for t in a if t["clv"] is not None])} │ ματς με ατεσταριστη λιγκα (μεσα στα παραπανω): {len(u):3d} · {ms([t["clv"] for t in u if t["clv"] is not None])}')
    print('ΤΕΛΟΣ')


if __name__ == '__main__':
    main()
