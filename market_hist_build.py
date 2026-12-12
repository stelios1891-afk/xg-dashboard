# Market Watch «Ιστορικο τιμων ομαδας» (12/12/2026, Στελιος): ΣΤΑΤΙΚΟ αρχειο παλιων σεζον CORE7 (2022/23-2025/26).
# Ανα ματς: σκορ + πρωιμη τιμη (football-data, ~1-3 μερες πριν) και τιμη κλεισιματος — Pinnacle (αλλιως μεσος ορος):
# 1Χ2, ασιατικο χαντικαπ γηπεδουχου, over/under 2.5. Ταυτοτητες ομαδων FotMob (ιδιες με τα data_*.json).
# Τρεχει ΜΟΝΟ τοπικα (θελει hist/ του κυριου φακελου). Η φετινη σεζον διαβαζεται ζωντανα απο το odds_history.jsonl.
import os, sys
import pandas as pd
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = sys.argv[1] if len(sys.argv) > 1 else HERE
sys.path.insert(0, os.path.join(HERE, 'dashboard'))
sys.path.insert(0, ROOT)
import match_data as md
import picks
LEAGUES = ['EPL', 'LaLiga', 'SerieA', 'Bundesliga', 'Ligue1', 'Eredivisie', 'PrimeiraLiga']
SEAS = ['2223', '2324', '2425', '2526']
ALIAS = {'Wolverhampton Wanderers': 'Wolves', 'Borussia Mönchengladbach': "M'gladbach", 'Hamburger SV': 'Hamburg',
         'Espanyol': 'Espanol', 'Atletico Madrid': 'Ath Madrid', 'Real Madrid': 'Real Madrid',
         'Paris Saint-Germain': 'Paris SG', 'Paris FC': 'Paris FC'}   # ιδια με match_data_hist_build.py

COLS = ['lg', 'sea', 'date', 'h', 'a', 'hn', 'an', 'hs', 'as_',
        'o_h', 'o_d', 'o_a', 'c_h', 'c_d', 'c_a', 'o_l', 'o_lh', 'o_la', 'c_l', 'c_lh', 'c_la', 'o_t', 'o_to', 'o_tu', 'c_t', 'c_to', 'c_tu']
out = []
for lg in LEAGUES:
    for sea in SEAS:
        o = pd.read_csv(os.path.join(ROOT, 'hist', f'{lg}_{sea}.csv'), encoding='latin-1')
        res_ = picks.make_resolver({n: picks.norm(n) for n in set(o.HomeTeam.dropna()) | set(o.AwayTeam.dropna())})
        fd = set(o.HomeTeam.dropna())
        rs = lambda x: ALIAS[x] if x in ALIAS and ALIAS[x] in fd else res_(x)
        nm = 0
        for g in md.games_from_json(os.path.join(HERE, f'data_{lg}_{sea}.json')):
            q = o[(o.HomeTeam == rs(g['hn'])) & (o.AwayTeam == rs(g['an']))]
            if not len(q):
                continue
            r = q.iloc[0]
            v = lambda *cs: next((float(r[c]) for c in cs if c in r and pd.notna(r[c])), None)
            out.append(dict(lg=lg, sea=sea, date=g['date'], h=g['h'], a=g['a'], hn=g['hn'], an=g['an'], hs=g['hs'], as_=g['as_'],
                            o_h=v('PSH', 'AvgH'), o_d=v('PSD', 'AvgD'), o_a=v('PSA', 'AvgA'),
                            c_h=v('PSCH', 'AvgCH'), c_d=v('PSCD', 'AvgCD'), c_a=v('PSCA', 'AvgCA'),
                            o_l=v('AHh'), o_lh=v('PAHH', 'AvgAHH'), o_la=v('PAHA', 'AvgAHA'),
                            c_l=v('AHCh'), c_lh=v('PCAHH', 'AvgCAHH'), c_la=v('PCAHA', 'AvgCAHA'),
                            o_t=2.5, o_to=v('P>2.5', 'Avg>2.5'), o_tu=v('P<2.5', 'Avg<2.5'),
                            c_t=2.5, c_to=v('PC>2.5', 'AvgC>2.5'), c_tu=v('PC<2.5', 'AvgC<2.5')))
            nm += 1
        print(lg, sea, 'ματς με τιμες', nm)
D = pd.DataFrame(out)[COLS]
D.to_csv(os.path.join(HERE, 'market_hist.csv'), index=False)
print('γραφτηκε market_hist.csv', len(D))
