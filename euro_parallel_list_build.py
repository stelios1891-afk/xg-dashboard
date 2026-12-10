# -*- coding: utf-8 -*-
"""euro_parallel_list_build.py — ΠΑΡΑΛΛΗΛΟ ΤΡΕΞΙΜΟ ευρωπαικων (9/12/2026, εγκριση Στελιου): χτισιμο της ΝΕΑΣ λιστας επιπεδου λιγκων.
ΔΕΝ αγγιζει τη live μηχανη (league_offsets.json μενει ως εχει). Προδιαγραφη παγωμενη στο euro_parallel_spec.json.

Μεθοδος (ιδια με review/euro_audit γυροι 43-47, ανεξαρτητο ξαναχτισιμο διαφορα 0.0000):
  · μοναδα = παικτης × λιγκα × σεζον με ≥3 συμμετοχες· βαθμος FotMob διορθωμενος για ρολο: βαθμος − BC × (λεπτα ανα συμμετοχη − 90)
  · ευρωπαικες μοναδες (UCL/UEL/UECL ανα σεζον) απο βαθμους ανα ματς· λεπτα = εκτιμηση απο βασικος/αλλαγη
  · γεφυρα = ιδιος παικτης σε δυο διαφορετικες λιγκες με αποσταση ≤1.5 σεζον· βαρος = min(συμμετοχες)· αφαιρειται η μεση αλλαγη οσων μενουν
  · λυση ελαχιστων τετραγωνων, Αγγλια = 0· κομβοι με συνολικο βαρος < 150 εκτος

Χρηση:
  python euro_parallel_list_build.py july          → euro_parallel_list_july.json   (μονο σεζον που τελειωσαν πριν την 1/7/2026· τομη 2026.0)
  python euro_parallel_list_build.py weekly        → euro_parallel_list_weekly.json (ξαναχτισιμο καθε Δευτερα, στοιχεια ως την Κυριακη: + φετινες λιστες βαθμων)
  python euro_parallel_list_build.py january       → euro_parallel_list_january.json (ΜΙΑ φορα, απο 1/1/2027: + ημερολογιακες σεζον που τελειωσαν το 2026· τομη 2026.5· παγωμενη)
                                                    --test = δοκιμη τωρα χωρις να γραψει τιποτα
  python euro_parallel_list_build.py check 2025.0  → τυπωνει τη λιστα για αλλη τομη (ελεγχος)
"""
import os, sys, json, gzip, time, datetime as dt, urllib.request
import numpy as np, pandas as pd
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
ROOT = os.path.dirname(os.path.abspath(__file__))
P = lambda f: os.path.join(ROOT, f)
SPEC = json.load(open(P('euro_parallel_spec.json'), encoding='utf-8'))
BC, M_ST, M_SUB, WMIN = SPEC['role_bc'], SPEC['m_st'], SPEC['m_sub'], SPEC['min_node_weight']
LEAGUES = SPEC['list_leagues']                 # οι 23 λιγκες που εχει και η live λιστα
CUR_KEYS = tuple(SPEC['current_season_keys'])   # ('2026/2027', '2026')
BASE_F, CUR_F = P('euro_parallel_ratings.json'), P('euro_parallel_ratings_cur.json')
JULY_F, WEEK_F, HIST_F = P('euro_parallel_list_july.json'), P('euro_parallel_list_weekly.json'), P('euro_parallel_list_hist.jsonl')
JAN_F = P('euro_parallel_list_january.json')


def endy(sn):
    return float(sn.split('/')[1]) if '/' in sn else int(sn) + 0.5


def solve_list(RAW, cut, eu_cut=None):
    """RAW {λιγκα|σεζον: [[pid, tid, βαθμος, ματς, λεπτα, ονομα], ...]} → ({κομβος: επιπεδο}, πληροφοριες). cut = τελευταια σεζον που μετραει."""
    U = {}
    for key, L in RAW.items():
        lg, sn = key.split('|'); end = endy(sn)
        for pid, tid, rt, n, mn, nm in L:
            if rt and n and n >= 3 and mn and (pid, lg, end) not in U:
                U[(pid, lg, end)] = (float(rt) - BC * (float(mn) / n - 90.0), int(n))
    dom = pd.DataFrame([(p, l, e, r, n) for (p, l, e), (r, n) in U.items() if e <= cut], columns=['pid', 'lg', 'end', 'r', 'n'])
    PMJ = json.load(open(P('player_matches.json'), encoding='utf-8')); acc = {}
    for comp, ms_ in json.load(open(P('europe_fixtures.json'), encoding='utf-8')).items():
        end = 2000.0 + int(comp[-2:])
        if end > (cut if eu_cut is None else eu_cut): continue
        for m_ in ms_:
            v = PMJ.get(str(m_['mid']))
            if not v: continue
            for sk in ('h', 'a'):
                for p in (v.get(sk, {}).get('p') or []):
                    if p[1] is not None:
                        a = acc.setdefault((p[0], 'EU_' + comp, end), [0.0, 0, 0]); a[0] += float(p[1]); a[1] += int(p[4]); a[2] += 1
    eu = pd.DataFrame([(p, l, e, s / n - BC * ((k * M_ST + (n - k) * M_SUB) / n - 90.0), n) for (p, l, e), (s, k, n) in acc.items() if n >= 3],
                      columns=['pid', 'lg', 'end', 'r', 'n'])
    S2 = dom.merge(dom, on=['pid', 'lg'], suffixes=('0', '1')); S2 = S2[(S2.end1 - S2.end0 - 1.0).abs() < 1e-6]
    w = np.minimum(S2.n0, S2.n1); rtm = float((w * (S2.r1 - S2.r0)).sum() / w.sum())
    UU = pd.concat([dom, eu], ignore_index=True).reset_index().rename(columns={'index': 'u'})
    Pp = UU.merge(UU, on='pid', suffixes=('0', '1'))
    Pp = Pp[(Pp.lg0 != Pp.lg1) & ((Pp.end1 > Pp.end0) | ((Pp.end1 == Pp.end0) & (Pp.u0 < Pp.u1))) & (Pp.end1 - Pp.end0 <= 1.5)].copy()
    Pp['y'] = Pp.r1 - Pp.r0 - rtm * (Pp.end1 > Pp.end0); Pp['w'] = np.minimum(Pp.n0, Pp.n1).astype(float)
    tw = Pp.groupby('lg0').w.sum().add(Pp.groupby('lg1').w.sum(), fill_value=0); keep = sorted(tw.index[tw >= WMIN])
    Pp = Pp[Pp.lg0.isin(keep) & Pp.lg1.isin(keep)]; ix = {l: i for i, l in enumerate(keep)}
    K = len(keep); M = np.zeros((K, K)); v = np.zeros(K); i0, i1 = Pp.lg0.map(ix).values, Pp.lg1.map(ix).values
    np.add.at(M, (i1, i1), Pp.w.values); np.add.at(M, (i0, i0), Pp.w.values); np.add.at(M, (i1, i0), -Pp.w.values); np.add.at(M, (i0, i1), -Pp.w.values)
    np.add.at(v, i1, Pp.w.values * Pp.y.values); np.add.at(v, i0, -Pp.w.values * Pp.y.values); M[ix['EPL'], ix['EPL']] += 1e6
    sol = dict(zip(keep, (float(x) for x in np.linalg.solve(M, v))))
    return sol, dict(n_dom=int(len(dom)), n_eu=int(len(eu)), n_pairs=int(len(Pp)), rtm=round(rtm, 5))


def fetch_current():
    """Φετινες λιστες βαθμων (δημοσια αρχεια στατιστικων FotMob, δωρεαν) για ολες τις λιγκες της βασης. Επιστρεφει (νεα εγγραφες, αποτυχιες)."""
    sys.path.insert(0, ROOT)
    import fotmob_compat, intl_fetch   # noqa: F401
    def gz(u):
        for _ in range(3):
            try:
                b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
                return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
            except urllib.error.HTTPError as e:
                if e.code in (403, 404): return None
                time.sleep(1.5)
            except Exception:
                time.sleep(1.5)
        return None
    out, fail = {}, []
    for lg, lid in SPEC['fotmob_league_ids'].items():
        try:
            d = json.loads(intl_fetch.get(f'https://www.fotmob.com/api/data/leagues?id={lid}'))
            links = (d.get('stats') or {}).get('seasonStatLinks') or []
        except Exception as e:
            fail.append(lg); print(f'  {lg}: ΣΦΑΛΜΑ {type(e).__name__}'); continue
        for L in links:
            if L['Name'] not in CUR_KEYS: continue
            x = gz('https://data.fotmob.com/' + L['RelativePath'].rsplit('/', 1)[0] + '/rating.json')
            if x and x.get('TopLists'):
                out[f"{lg}|{L['Name']}"] = [[p['ParticiantId'], p['TeamId'], p['StatValue'], p['MatchesPlayed'], p['MinutesPlayed'], p['ParticipantName']]
                                           for p in x['TopLists'][0]['StatList']]
            else:
                fail.append(f"{lg}|{L['Name']}")
    return out, fail


def base_raw():
    R = json.load(open(BASE_F, encoding='utf-8'))
    return {k: v for k, v in R.items() if k.split('|')[1] not in CUR_KEYS}      # η βαση = μονο τελειωμενες σεζον


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    now = dt.datetime.now(dt.timezone.utc)
    if mode == 'check':
        sol, info = solve_list(base_raw(), float(sys.argv[2]))
        print(json.dumps(dict(info=info, list={k: round(sol[k], 4) for k in LEAGUES if k in sol}, miss=[k for k in LEAGUES if k not in sol]), ensure_ascii=False, indent=1)); return
    if mode == 'july':
        sol, info = solve_list(base_raw(), 2026.0)
        miss = [k for k in LEAGUES if k not in sol]
        if miss: raise SystemExit(f'λιγκες χωρις αρκετες γεφυρες: {miss} — η προδιαγραφη δεν οριζει τιμη')
        out = dict(build_id='july-2026-07-01', spec_id=SPEC['spec_id'], cut=2026.0, built=now.strftime('%Y-%m-%dT%H:%MZ'), **info, list={k: round(sol[k], 5) for k in LEAGUES})
        json.dump(out, open(JULY_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(f"{out['build_id']}: {info}"); return
    if mode == 'weekly':
        monday = (now - dt.timedelta(days=now.weekday())).strftime('%Y-%m-%d'); bid = f'weekly-{monday}'
        try: prev = json.load(open(WEEK_F, encoding='utf-8'))
        except Exception: prev = None
        if prev and prev.get('build_id') == bid and '--force' not in sys.argv:
            print(f'{bid}: υπαρχει ηδη (παγωμενη για την εβδομαδα)'); return
        july = json.load(open(JULY_F, encoding='utf-8'))
        try: cur = json.load(open(CUR_F, encoding='utf-8'))
        except Exception: cur = {}
        new, fail = fetch_current()
        n_exp = sum(1 for k, v in json.load(open(BASE_F, encoding='utf-8')).items() if k.split('|')[1] in CUR_KEYS and v)   # ποσες φετινες λιστες υπηρχαν στο παγωμα (36· οι μικρες λιγκες δεν εχουν βαθμους)
        if len(new) < 0.8 * n_exp:
            raise SystemExit(f'{bid}: ηρθαν μονο {len(new)} φετινες λιστες απο {n_exp} που περιμενουμε (χωρις λιστα: {fail[:8]}) — ΔΕΝ χτιζεται, μενει η προηγουμενη')
        cur.update(new)
        json.dump(cur, open(CUR_F, 'w', encoding='utf-8'), ensure_ascii=False)
        RAW = base_raw(); RAW.update({k: v for k, v in cur.items() if k.split('|')[1] in CUR_KEYS})
        sol, info = solve_list(RAW, 9999.0, eu_cut=2026.0)     # ευρωπαικες μοναδες: μονο ως 2025-26 (δεν υπαρχουν βαθμοι ανα ματς για τα φετινα ευρωπαικα)
        lst = {k: round(sol.get(k, july['list'][k]), 5) for k in LEAGUES}
        out = dict(build_id=bid, spec_id=SPEC['spec_id'], built=now.strftime('%Y-%m-%dT%H:%MZ'), fetched_keys=len(new), fetch_fail=fail,
                   fallback_july=[k for k in LEAGUES if k not in sol], **info, list=lst)
        json.dump(out, open(WEEK_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        with open(HIST_F, 'a', encoding='utf-8') as fh: fh.write(json.dumps(out, ensure_ascii=False) + chr(10))
        print(f'{bid}: {info} · φετινες λιστες {len(new)}/{n_exp} (χωρις λιστα βαθμων: {len(fail)}) · μεγιστη αλλαγη απο Ιουλιο {max(abs(lst[k] - july["list"][k]) for k in LEAGUES):.3f}'); return
    if mode == 'january':
        # 10/12/2026 (οκ Στελιου): λιστα 1ης Ιανουαριου για την παραλλαγη new_jan. ΜΙΑ φορα, παγωμενη. Δεν αγγιζει τη λιστα Ιουλιου ουτε της εβδομαδας.
        test = '--test' in sys.argv
        if os.path.exists(JAN_F) and not test:
            print('january: υπαρχει ηδη (παγωμενη)'); return
        if now < dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc) and not test:
            print('january: πριν την 1/1/2027 — δεν χτιζεται ακομα'); return
        july = json.load(open(JULY_F, encoding='utf-8')); CAL = CUR_KEYS[1]      # '2026' = ημερολογιακη σεζον
        base_all = json.load(open(BASE_F, encoding='utf-8'))
        need = sorted({k.split('|')[0] for k, v in base_all.items() if k.split('|')[1] == CAL and v})      # λιγκες με λιστα βαθμων ημερολογιακης σεζον στο παγωμα
        new, fail = fetch_current(); cal = {k: v for k, v in new.items() if k.split('|')[1] == CAL}
        miss_l = [lg for lg in need if f'{lg}|{CAL}' not in cal]
        if [lg for lg in miss_l if lg in LEAGUES] or len(miss_l) > 1:
            raise SystemExit(f'january: λειπουν λιστες βαθμων {CAL} για {miss_l} — ΔΕΝ χτιζεται (ξαναδοκιμη στο επομενο τρεξιμο)')
        RAW = base_raw(); RAW.update(cal)
        sol, info = solve_list(RAW, 2026.5, eu_cut=2026.0)     # εγχωριες σεζον ως το τελος του 2026 (οχι οι μισες 2026-27)· ευρωπαικες μοναδες ως 2025-26
        miss = [k for k in LEAGUES if k not in sol]
        if miss: raise SystemExit(f'january: λιγκες χωρις αρκετες γεφυρες: {miss} — ΔΕΝ χτιζεται')
        lst = {k: round(sol[k], 5) for k in LEAGUES}
        out = dict(build_id='january-2027-01-01', spec_id=SPEC['spec_id'], cut=2026.5, built=now.strftime('%Y-%m-%dT%H:%MZ'), calendar_keys=sorted(cal), calendar_missing=miss_l, **info, list=lst)
        chg = sorted(((lst[k] - july['list'][k], k) for k in LEAGUES), key=lambda t: -abs(t[0]))
        print(f"{'ΔΟΚΙΜΗ (δεν γραφεται) ' if test else ''}{out['build_id']}: {info} · ημερολογιακες λιστες {len(cal)}/{len(need)} · μεγιστη αλλαγη απο Ιουλιο {abs(chg[0][0]):.3f} · " + ' · '.join(f'{k} {d:+.3f}' for d, k in chg[:6]))
        if not test: json.dump(out, open(JAN_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return
    raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
