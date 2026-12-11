# -*- coding: utf-8 -*-
"""
league_fixtures_fetch.py — 10/12/2026 (Στελιος): ΠΡΟΓΡΑΜΜΑ πρωταθληματων (FotMob) για το Match Preview του dashboard.

CORE7 + οι 32 ευρω-λιγκες του euro_refresh (ιδια ids, φετινη σεζον 2627 / ημερολογιακες 2026).
Ενα αιτημα ανα λιγκα (leagues?id=..&season=..)· ημερολογιακες: + και η επομενη χρονια (2027) → league_fixtures.json:
    {"_updated": "...", "EPL": [{"mid","utc","hid","hname","aid","aname","finished","score"}, ...], ...}
Κραταει ματς απο −30 ως +120 μερες. ΜΟΝΟ για το dashboard (ξεκουραση / επομενο ματς) — δεν το διαβαζει
κανενα μοντελο. Αν μια λιγκα αποτυχει, κρατιεται η προηγουμενη εκδοχη της· αν αποτυχουν ολες, το αρχειο δεν αλλαζει.
    python league_fixtures_fetch.py
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import fotmob_compat  # noqa: F401  (FotMob api → σελιδα οταν ζηταει κλειδι)
from euro_refresh import FM_SPLIT, FM_CAL, SEA_SPLIT, SEA_CAL, get, fm_season_param

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

OUT = 'league_fixtures.json'
CORE7 = {'EPL': 47, 'LaLiga': 87, 'SerieA': 55, 'Bundesliga': 54, 'Ligue1': 53, 'Eredivisie': 57, 'PrimeiraLiga': 61}
BACK, AHEAD = 30, 120


def rows(d, lo, hi):
    arr = (d.get('fixtures', {}).get('allMatches') or d.get('matches', {}).get('allMatches') or [])
    out = []
    for m in arr:
        st = m.get('status', {}) or {}
        if st.get('cancelled'):
            continue
        utc = st.get('utcTime') or ''
        if not (lo <= utc[:10] <= hi):
            continue
        try:
            out.append(dict(mid=str(m['id']), utc=utc, hid=int(m['home']['id']), hname=m['home']['name'],
                            aid=int(m['away']['id']), aname=m['away']['name'], finished=bool(st.get('finished')),
                            score=st.get('scoreStr', '') if st.get('finished') else ''))
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda r: (r['utc'], r['mid']))
    return out


def main():
    now = datetime.now(timezone.utc)
    lo, hi = (now - timedelta(days=BACK)).strftime('%Y-%m-%d'), (now + timedelta(days=AHEAD)).strftime('%Y-%m-%d')
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            old = {}
    jobs = [(lg, lid, SEA_SPLIT) for lg, lid in CORE7.items()] + \
           [(lg, lid, SEA_SPLIT) for lg, lid in sorted(FM_SPLIT.items())] + \
           [(lg, lid, SEA_CAL) for lg, lid in sorted(FM_CAL.items())]
    new, ok, bad = {}, 0, []
    for lg, lid, sea in jobs:
        try:
            d = json.loads(get(f'https://www.fotmob.com/api/data/leagues?id={lid}&season={fm_season_param(sea)}'))
            R = rows(d, lo, hi)
            if len(sea) == 4 and sea.startswith('20'):   # ημερολογιακη: + η ΕΠΟΜΕΝΗ σεζον μολις βγει το προγραμμα της (Ιαν-Μαρ)
                try:
                    time.sleep(0.4)
                    d2 = json.loads(get(f'https://www.fotmob.com/api/data/leagues?id={lid}&season={int(sea) + 1}', tries=1))
                    have = {r['mid'] for r in R}
                    R = sorted(R + [r for r in rows(d2, lo, hi) if r['mid'] not in have], key=lambda r: (r['utc'], r['mid']))
                except Exception:
                    pass
            new[lg] = R
            ok += 1
            nf = [r for r in R if not r['finished']]
            print(f'[{lg:26s} {sea}] ματς {len(R):3d} · επομενο {nf[0]["utc"][:10] if nf else "-"}', flush=True)
        except Exception as e:
            bad.append(lg)
            if lg in old:
                new[lg] = old[lg]
            print(f'[{lg:26s} {sea}] ΣΦΑΛΜΑ {type(e).__name__} {str(e)[:60]} (κραταω το παλιο)', flush=True)
        time.sleep(0.4)
    if not ok:
        print('καμια λιγκα ΟΚ — το αρχειο δεν αλλαζει')
        return
    new['_updated'] = now.strftime('%Y-%m-%dT%H:%MZ')
    tmp = OUT + '.tmp'
    json.dump(new, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, OUT)
    print(f'ΟΚ {ok}/{len(jobs)} λιγκες · αποτυχιες: {bad or "-"} · {sum(len(v) for k, v in new.items() if k != "_updated")} ματς')


if __name__ == '__main__':
    main()
