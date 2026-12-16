# -*- coding: utf-8 -*-
"""el_abs_type_shadow.py — ΣΚΙΑ ΣΥΝΟΛΩΝ «ΠΟΙΟΣ ΛΕΙΠΕΙ» (16/12/2026, Στελιος «μπορουμε ναι βαλτες, δεν χανουμε κατι»).
ΜΟΝΟ ΚΑΤΑΓΡΑΦΗ — δεν αλλαζει picks, Telegram, dashboard. Απο el_abs_type_test.py (E2021-26, περιγραφικα, ΟΧΙ προ-δηλωμενα):
  «2Α»  = η ΙΔΙΑ ομαδα εχει 2+ ΝΕΕΣ απουσιες τυπου Α → 50 ματς, τελικο−κλεισιμο −3.90 (t −1.8), Under κλεισ +31%
  «Α28» = ΜΙΑ νεα απουσια τυπου Α με usage ≥28% (και οχι «2Α») → 71 ματς, κλεισιμο−μοντελο −1.76, τελικο−μοντελο −2.61, over picks −10%
ΤΥΠΟΣ Α = ≥20′ μ.ο. (10 τελευταια) ΚΑΙ (usage ≥22% Ή ασιστ% ≥25%) · ΝΕΑ = k 1-3 συνεχομενα ματς απουσιας (ιδιος ορισμος με el_absence).
usage/ασιστ%: τελευταια 25 ματς παικτη (περσινη ουρα el_usage_prev.json + φετινα el_usage_box.json), ≥150′.
ΑΡΧΕΙΑ: el_usage_box.json (φετινα box ανα ματς — το γεμιζει el_defense.update) · el_usage_prev.json (σταθερο, περσινη ουρα 25 ματς)
  · el_abs_type_shadow.jsonl (πρωτη εμφανιση σηματος ανα ματς) · el_abs_type_shadow_adj.json (τελευταια γραμμη πριν το τζαμπολ ανα ματς).
ΚΡΙΣΗ: τελος κανονικης περιοδου — τελικο − κλεισιμο και Under στο κλεισιμο, χωριστα «2Α» / «Α28»."""
import os, json
ROOT = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(ROOT, n)
USG_A, AST_A, MIN_A, USG_HI, MIN_PROF, NLAST = 22.0, 25.0, 20.0, 28.0, 150.0, 25
_C = {}

def box_entry(b, hcode, acode):
    """επισημο Boxscore (live.euroleague.net) → {code: {'p': {pid: [λεπτα, FGA, FTA, λαθη, ασιστ, ευστοχα]}, 't': [FGA, FTA, λαθη, ευστοχα, λεπτα]}}"""
    def mmss(s):
        try:
            a, c = str(s).split(':'); return int(a) + int(c) / 60
        except Exception: return 0.0
    out = {}
    for t in b.get('Stats', []):
        ps = t.get('PlayersStats') or []
        code = (ps[0].get('Team') or '').strip() if ps else ''
        if code not in (hcode, acode): continue
        P = {}
        for x in ps:
            mn = mmss(x.get('Minutes'))
            if mn > 0:
                P[x['Player_ID'].strip()] = [round(mn, 2), x['FieldGoalsAttempted2'] + x['FieldGoalsAttempted3'], x['FreeThrowsAttempted'], x['Turnovers'],
                                             x['Assistances'], x['FieldGoalsMade2'] + x['FieldGoalsMade3']]
        tm = sum(v[0] for v in P.values())
        out[code] = {'p': P, 't': [sum(v[1] for v in P.values()), sum(v[2] for v in P.values()), sum(v[3] for v in P.values()), sum(v[5] for v in P.values()), round(tm, 2)]}
    return out if len(out) == 2 else None

def add_game(key, utc, b, hcode, acode):
    """καλειται απο el_defense.update για καθε νεο ματς (try/except εκει)"""
    e = box_entry(b, hcode, acode)
    if not e: return False
    fn = F('el_usage_box.json')
    D = json.load(open(fn, encoding='utf-8')) if os.path.exists(fn) else {}
    D[key] = dict(utc=utc, **e)
    json.dump(D, open(fn, 'w', encoding='utf-8'), separators=(',', ':'))
    _C.clear(); return True

def _hist():
    """pid → λιστα [λεπτα, FGA, FTA, λαθη, ασιστ, ευστοχα, plays ομαδας ανα λεπτο-παικτη, ευστοχα ομαδας ανα λεπτο-παικτη] με σειρα χρονου, + utc"""
    if 'H' in _C: return _C['H']
    H = {}
    try:
        for pid, rows in json.load(open(F('el_usage_prev.json'), encoding='utf-8'))['players'].items(): H[pid] = [('0', r) for r in rows]
    except Exception: pass
    try: D = json.load(open(F('el_usage_box.json'), encoding='utf-8'))
    except Exception: D = {}
    for key, g in sorted(D.items(), key=lambda kv: kv[1]['utc']):
        for code in g:
            if code == 'utc': continue
            t = g[code]['t']; tmin = t[4] or 200.0
            tp = (t[0] + 0.44 * t[1] + t[2]) / (tmin / 5); tf = t[3] / (tmin / 5)
            for pid, v in g[code]['p'].items(): H.setdefault(pid, []).append((g['utc'], v + [tp, tf]))
    _C['H'] = H; return H

def profile(pid, before_utc):
    rows = [r for u, r in _hist().get(pid, []) if u < before_utc][-NLAST:]
    m = sum(r[0] for r in rows)
    if m < MIN_PROF: return None
    pl = sum(r[1] + 0.44 * r[2] + r[3] for r in rows); tp = sum(r[0] * r[6] for r in rows)
    fg = sum(r[5] for r in rows); tf = sum(r[0] * r[7] for r in rows); a = sum(r[4] for r in rows)
    return dict(usg=round(100 * pl / tp, 1) if tp > 0 else 0.0, ast=round(100 * a / (tf - fg), 1) if tf - fg > 0 else 0.0)

def classify(B, season, code, out_names, before_utc):
    """ιδιος ορισμος απουσιας με el_absence.team_cost → [dict(name, k, typ, usg, ast, avg)] μονο για ΤΑΚΤΙΚΟΥΣ OUT"""
    import el_absence as EA
    tg = [x for x in EA._team_games(B, season, code) if x[0] < before_utc]
    if not tg: return []
    roster = {}
    for _, _, nm in tg: roster.update(nm)
    last10 = tg[-10:]; res = []
    for name in out_names:
        pid = EA._match(name, roster)
        if not pid: continue
        ms = [mn[pid] for _, mn, _ in last10 if mn.get(pid, 0) > 0]
        if len(ms) < 3: continue
        avg = sum(ms) / len(ms)
        if avg < 10: continue
        k = 1
        for _, mn, _ in reversed(tg):
            if mn.get(pid, 0) > 0: break
            k += 1
        if k > 10: continue
        pr = profile(pid, before_utc)
        typ = 'Α' if (pr and avg >= MIN_A and (pr['usg'] >= USG_A or pr['ast'] >= AST_A)) else 'other'
        res.append(dict(name=name, pid=pid, k=k, typ=typ, usg=pr['usg'] if pr else None, ast=pr['ast'] if pr else None, avg=round(avg, 1)))
    return res

def flag(det_h, det_a):
    """→ ('2Α' | 'Α28' | None, ομαδα)"""
    for side, d in (('home', det_h), ('away', det_a)):
        if sum(1 for x in d if x['typ'] == 'Α' and x['k'] <= 3) >= 2: return '2Α', side
    newA = [(side, x) for side, d in (('home', det_h), ('away', det_a)) for x in d if x['typ'] == 'Α' and x['k'] <= 3]
    if len(newA) == 1 and (newA[0][1]['usg'] or 0) >= USG_HI: return 'Α28', newA[0][0]
    return None, None

def log(g, ab, T, ov, un, model_total, now, ko):
    """el_picks: καταγραφη (πρωτη εμφανιση ανα ματς) + τελευταια γραμμη πριν το τζαμπολ"""
    fl = ab.get('abs_type_flag')
    if not fl: return
    code = str(g['code']); tnow = now.isoformat(timespec='seconds')
    fa = F('el_abs_type_shadow_adj.json')
    A = json.load(open(fa, encoding='utf-8')) if os.path.exists(fa) else {}
    first = code not in A
    rec = dict(t=tnow, code=g['code'], round=g['round'], home=g['home'], away=g['away'], ko=ko.isoformat(timespec='minutes'), flag=fl,
               team=ab.get('abs_type_team'), players=ab.get('abs_type_players'), line=T, over=ov, under=un, model_total=round(model_total, 1),
               hrs_to_ko=round((ko - now).total_seconds() / 3600, 1))
    if first:
        open(F('el_abs_type_shadow.jsonl'), 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
        A[code] = dict(rec, first_line=T, first_t=tnow)
    else:
        A[code].update(t=tnow, line=T, over=ov, under=un, model_total=rec['model_total'], hrs_to_ko=rec['hrs_to_ko'], flag=fl, team=rec['team'], players=rec['players'])
    json.dump(A, open(fa, 'w', encoding='utf-8'), ensure_ascii=False)
