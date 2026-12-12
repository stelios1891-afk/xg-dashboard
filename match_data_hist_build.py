# Match Data tab (11/12/2026, Στελιος, «τροπος Γ»): ΣΤΑΤΙΚΟ αρχειο παλιων σεζον CORE7 (2022/23-2025/26) για το tab 📋 Match Data.
# Για καθε ματς: σκορ, xG χωρις πεναλτι, ποιος εβαλε πρωτος, τιμες κλεισιματος (Pinnacle, αλλιως μεσος ορος) και
# ΤΥΠΟΣ ΑΝΤΙΠΑΛΟΥ = θεση ομαδας στη δυναμη του ΜΟΝΤΕΛΟΥ εκεινη τη μερα (οχι βαθμολογια).
# Τρεχει ΜΟΝΟ τοπικα (χρειαζεται core7_mech_preds_cur_0.75_6_13~emps.csv + hist/ στον κυριο φακελο) — η φετινη σεζον
# υπολογιζεται ζωντανα στο dashboard (dashboard/match_data.py) απο το match_projections_archive.json.
import json, os, sys
import numpy as np, pandas as pd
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
         'Paris Saint-Germain': 'Paris SG', 'Paris FC': 'Paris FC'}   # οσα δεν βρισκει ο resolver των picks

P = pd.read_csv(os.path.join(ROOT, 'core7_mech_preds_cur_0.75_6_13~emps.csv'), dtype={'season': str})
P = P.rename(columns={'home': 'hid', 'away': 'aid'})[['league', 'season', 'date', 'hid', 'aid', 'xg_h', 'xg_a']]
P['date'] = pd.to_datetime(P.date)

MG = json.load(open(os.path.join(ROOT, 'managers_all.json'), encoding='utf-8'))   # προπονητης ανα ματς (FotMob)
out = []
for lg in LEAGUES:
    for sea in SEAS:
        o = pd.read_csv(os.path.join(ROOT, 'hist', f'{lg}_{sea}.csv'), encoding='latin-1')
        res_ = picks.make_resolver({n: picks.norm(n) for n in set(o.HomeTeam.dropna()) | set(o.AwayTeam.dropna())})
        PP = P[(P.league == lg) & (P.season == sea)]
        G = md.games_from_json(os.path.join(HERE, f'data_{lg}_{sea}.json'))
        nm = 0
        fd = set(o.HomeTeam.dropna())
        rs = lambda x: ALIAS[x] if x in ALIAS and ALIAS[x] in fd else res_(x)
        for g in G:
            q = o[(o.HomeTeam == rs(g['hn'])) & (o.AwayTeam == rs(g['an']))]
            if len(q):
                r = q.iloc[0]
                v = lambda a, b: float(r[a]) if a in r and pd.notna(r[a]) else (float(r[b]) if b in r and pd.notna(r[b]) else None)
                g.update(oh=v('PSCH', 'AvgCH'), od=v('PSCD', 'AvgCD'), oa=v('PSCA', 'AvgCA'), ov=v('PC>2.5', 'AvgC>2.5'), un=v('PC<2.5', 'AvgC<2.5'))
                nm += g['oh'] is not None
        md.add_tiers(G, PP)
        for g in G:
            mg = MG.get(g['mid']) or {}
            g.update(lg=lg, sea=sea, hm=(mg.get('h') or [None])[0], am=(mg.get('a') or [None])[0])
        out += G
        print(lg, sea, 'ματς', len(G), 'με προπονητη', sum(g['hm'] is not None for g in G), 'με τιμες', nm, 'με τυπο', sum(g['th'] is not None for g in G))
D = pd.DataFrame(out)[md.COLS]
D.to_csv(os.path.join(HERE, 'match_data_hist.csv'), index=False)
print('γραφτηκε match_data_hist.csv', len(D))
