"""match_preview.py — 🔎 Match Preview (10/12/2026, Στελιος): δυο ομαδες διπλα-διπλα πριν απο ενα ματς.

Ανα ομαδα, με δικα της φιλτρα (εδρα / διοργανωση / διαστημα):
  φορμα (λιστα αποτελεσματων), goal stats, xG stats, γκολ ανα 15λεπτο, απουσιες.
Πηγες (ολα υπαρχουν ηδη στο repo):
  data_{λιγκα}_{σεζον}.json (ολα τα πρωταθληματα) + data_Europe_{σεζον}.json — σκορ 90′, σουτ με xG
  match_projections_archive.json (εγχωρια CORE7: προβλεψη + αγορα) · euro_projections.json + euro_odds_latest.json (Ευρωπη)
  absence_log.jsonl (FotMob, ο scanner καθε 3ω / 15′ κοντα στη σεντρα)
Μετρανε ΜΟΝΟ ματς πριν τη σεντρα του επιλεγμενου ματς (ετσι και ενα παιγμενο ματς δειχνει την εικονα «πριν»).
"""
import os, json, glob, html, datetime
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTC = datetime.timezone.utc
SEASON = '2627'
SKIP = ('Europe', 'NationsLeague', 'AFCONQ', 'EURO', 'WC', 'Copa', 'Gold', 'Asian', 'AFCON', 'Friend')
EURO_LBL = {'ChampionsLeague': 'UCL', 'EuropaLeague': 'UEL', 'ConferenceLeague': 'UECL'}
LG_LBL = {'EPL': 'PL', 'LaLiga': 'LL', 'SerieA': 'SA', 'Bundesliga': 'BL', 'Ligue1': 'L1',
          'Eredivisie': 'ERE', 'PrimeiraLiga': 'POR'}
LG_LBL2 = {   # 10/12: συντομοι κωδικοι για τα υπολοιπα πρωταθληματα (χωρα)
    'AlbaniaKategoriaSuperiore': 'ALB', 'ArmeniaPremierLeague': 'ARM', 'AustrianBundesliga': 'AUT',
    'AzerbaijanPremierLeague': 'AZE', 'Belgium': 'BEL', 'BosniaPremierLeague': 'BIH', 'BulgariaFirstLeague': 'BUL',
    'CroatiaHNL': 'CRO', 'CyprusFirstDivision': 'CYP', 'CzechFirstLeague': 'CZE', 'DanishSuperLiga': 'DEN',
    'Ekstraklasa': 'POL', 'GreeceSL': 'GRE', 'HungaryNBI': 'HUN', 'IsraelLigatHaAl': 'ISR', 'PrimeiraLiga2': 'POR2',
    'RomaniaLigaI': 'ROU', 'ScottishPrem': 'SCO', 'SerbiaSuperLiga': 'SRB', 'SlovakiaNikeLiga': 'SVK',
    'SloveniaPrvaLiga': 'SVN', 'SwissSuperleague': 'SUI', 'TurkishSuperLig': 'TUR', 'UkrainePremierLeague': 'UKR',
    'Allsvenskan': 'SWE', 'Eliteserien': 'NOR', 'FinlandVeikkausliiga': 'FIN', 'GeorgiaErovnuliLiga': 'GEO',
    'KazakhstanPremierLeague': 'KAZ', 'LatviaVirsliga': 'LVA', 'LithuaniaALyga': 'LTU', 'NorwayOBOS': 'NOR2',
    'Bundesliga2': 'BL2'}


def lg_lbl(lg):
    return LG_LBL.get(lg) or LG_LBL2.get(lg) or (lg or '')[:10]
TLOGO = 'https://images.fotmob.com/image_resources/logo/teamlogo/{}.png'
BUCKETS = ['1-15', '16-30', '31-45', '46-60', '61-75', '76-90']


def _dt(s):
    if not s:
        return None
    try:
        return datetime.datetime.strptime(s, '%a, %b %d, %Y, %H:%M UTC').replace(tzinfo=UTC)
    except ValueError:
        pass
    try:
        d = datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    except ValueError:
        return None


def _vals(d):
    return d.values() if isinstance(d, dict) else d


def data_files(season=SEASON):
    return sorted(glob.glob(os.path.join(ROOT, f'data_*_{season}.json')))


CAL_SEASON = {'2627': '2026'}            # 10/12: πρωταθληματα ημερολογιακης σεζον (Νορβηγια, Σουηδια, Φινλανδια, Καζακσταν...)
CAL_SKIP = ('Brazil', 'MLS', 'Friendlies', 'WorldCup')   # οχι ευρωπαικες ομαδες / εθνικες


def _griffis(seasons):
    """xG Opta (Ben Griffis, euro-refresh καθε μερα) για λιγκες που το FotMob δινει μονο σκορ.
    → {(λιγκα, γηπ. ονομα FotMob, φιλοξ. ονομα FotMob): [(ημερομηνια, npxg_h, npxg_a)]}"""
    out = defaultdict(list)
    try:
        import csv
        with open(os.path.join(ROOT, 'griffis_name_map.json'), encoding='utf-8') as fh:
            NM = json.load(fh)
        with open(os.path.join(ROOT, 'griffis_matches.csv'), encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                if str(r.get('season')) not in seasons:
                    continue
                lg = r['league']
                h = (NM.get(f"{lg}|{r['home']}") or {}).get('fotmob')
                a = (NM.get(f"{lg}|{r['away']}") or {}).get('fotmob')
                try:
                    xh, xa = float(r['npxg_h']), float(r['npxg_a'])
                    d = datetime.date.fromisoformat(r['date'][:10])
                except (TypeError, ValueError):
                    continue
                if h and a:
                    out[(lg, h, a)].append((d, xh, xa))
    except Exception:
        pass
    return out


def load_games(season=SEASON):
    """{team_id: [game]} απο ολα τα πρωταθληματα + Ευρωπη. game: t, comp, comp_lbl, kind ('Π'/'Ε'), home, opp, opp_id,
    gf, ga, xgf, xga (None αν δεν υπαρχει xG), xsrc ('FotMob'/'Opta'), gmf/gma (λεπτα γκολ, μονο με σουτ FotMob).
    10/12: + πρωταθληματα ημερολογιακης σεζον (data_*_2026) και xG Opta (Griffis) οπου το FotMob δινει μονο σκορ."""
    G = defaultdict(list)
    names = {}
    cal = CAL_SEASON.get(season)
    files = [(f, season) for f in data_files(season)] + ([(f, cal) for f in data_files(cal)] if cal else [])
    GR = _griffis({season, cal} if cal else {season})
    for f, sea in files:
        lg = os.path.basename(f)[5:-(len(sea) + 6)]
        euro = lg == 'Europe'
        if not euro and (lg.startswith(SKIP) or (sea != season and lg.startswith(CAL_SKIP))):
            continue
        try:
            with open(f, encoding='utf-8') as fh:
                D = json.load(fh)
        except Exception:
            continue
        for m in _vals(D):
            if m.get('hs') is None or m.get('as') is None:
                continue
            t = _dt(m.get('date'))
            if t is None:
                continue
            h, a = m['home']['id'], m['away']['id']
            names[h], names[a] = m['home']['name'], m['away']['name']
            shots = m.get('shots') or []
            xg = {h: 0.0, a: 0.0}
            gm = {h: [], a: []}
            for s in shots:
                tid = s.get('tid')
                if tid not in xg:
                    continue
                if s.get('sit') != 'Penalty':
                    xg[tid] += float(s.get('xg') or 0)
                if s.get('goal'):
                    gm[tid].append(int(s.get('min') or 0))
            has_xg = bool(shots)
            xsrc = 'FotMob' if has_xg else None
            if not has_xg and not euro:
                for d, xh_, xa_ in GR.get((lg, m['home']['name'], m['away']['name']), []):
                    if abs((d - t.date()).days) <= 1:
                        xg = {h: xh_, a: xa_}; xsrc = 'Opta'
                        break
            comp = m.get('comp') if euro else lg
            lbl = EURO_LBL.get(comp, comp) if euro else lg_lbl(lg)
            for tid, opp, gf, ga, home in ((h, a, m['hs'], m['as'], True), (a, h, m['as'], m['hs'], False)):
                G[tid].append(dict(t=t, comp=comp, comp_lbl=lbl, kind='Ε' if euro else 'Π', home=home,
                                   opp=names[opp], opp_id=opp, gf=int(gf), ga=int(ga),
                                   xgf=round(xg[tid], 2) if xsrc else None, xga=round(xg[opp], 2) if xsrc else None, xsrc=xsrc,
                                   gmf=gm[tid] if has_xg else None, gma=gm[opp] if has_xg else None))
    # 10/12: εγχωρια κυπελλα / λιγκ καπ / σουπερ καπ (cups_fixtures.json, FotMob) — ΜΟΝΟ σκορ (τελικο, μπορει με παραταση), χωρις xG
    for m in cup_rows(season):
        if not m['finished']:
            continue
        sc = _cup_score(m.get('score'))
        if sc is None or m.get('reason') == 'AW':          # AW = κριθηκε στα χαρτια, οχι πραγματικο σκορ
            continue
        h, a = m['hid'], m['aid']
        names.setdefault(h, m['hname']); names.setdefault(a, m['aname'])
        for tid, opp, oname, gf, ga, home in ((h, a, m['aname'], sc[0], sc[1], True), (a, h, m['hname'], sc[1], sc[0], False)):
            G[tid].append(dict(t=m['t'], comp=m['cup'], comp_lbl=m['lbl'], kind='Κ', home=home, opp=oname, opp_id=opp,
                               gf=gf, ga=ga, xgf=None, xga=None, xsrc=None, gmf=None, gma=None,
                               end=m.get('reason') or '', out=(m.get('elim') == tid) if m.get('elim') else None))
    for tid in G:
        G[tid].sort(key=lambda g: g['t'])
    return dict(G), names


CUP_SEASONS = {'2627': ('2627', '2026')}
CUP_LBL = {'FACup': 'FA Cup', 'EFLCup': 'EFL Cup', 'CopaDelRey': 'Copa', 'CoppaItalia': 'Coppa', 'DFBPokal': 'Pokal',
           'KNVBBeker': 'Beker'}
SUPER = ('Super', 'Shield', 'Trophee')


def _cup_lbl(cup):
    if cup in CUP_LBL:
        return CUP_LBL[cup]
    if any(s in cup for s in SUPER):
        return 'Σουπερ Καπ'
    if 'LeagueCup' in cup or cup == 'TacaDaLiga':
        return 'Λιγκ Καπ'
    return 'Κυπελλο'


def _cup_note(x):
    """11/12: κυπελλο — παραταση / πεναλτι / προκριση-αποκλεισμος διπλα στον αντιπαλο."""
    if x.get('kind') != 'Κ':
        return ''
    t = {'AET': 'παρ.', 'Pen': 'πεν.'}.get(x.get('end'), '')
    o = {True: 'αποκλ.', False: 'προκρ.'}.get(x.get('out'), '')
    t = ' · '.join(v for v in (t, o) if v)
    return f' <span class="mut" style="font-size:11px">({t})</span>' if t else ''


def _cup_score(s):
    try:
        a, b = str(s).split('-')[:2]
        return int(a.strip()), int(b.strip())
    except (ValueError, AttributeError):
        return None


def cup_rows(season=SEASON):
    """Ματς κυπελλων της φετινης σεζον (κλειδια Χωρα_Κυπελλο_2627 ή _2026) απο το cups_fixtures.json."""
    seas = CUP_SEASONS.get(season, (season,))
    out = []
    for k, L in _jload('cups_fixtures.json', {}).items():
        country, _, rest = k.partition('_')
        cup, _, sea = rest.rpartition('_')
        if sea not in seas:
            continue
        lbl = _cup_lbl(cup)
        for m in L:
            t = _dt(m.get('utc'))
            if t is None or not m.get('hid') or not m.get('aid'):
                continue
            out.append(dict(t=t, cup=f'{country}_{cup}', lbl=lbl, hid=int(m['hid']), aid=int(m['aid']),
                            hname=m.get('hname'), aname=m.get('aname'), score=m.get('score'), finished=bool(m.get('finished')),
                            reason=m.get('reason', ''), elim=m.get('elim')))
    return out


def filt(games, before, venue='all', kind='all', last=None):
    g = [x for x in games if x['t'] < before - datetime.timedelta(hours=2)]
    if venue == 'home':
        g = [x for x in g if x['home']]
    elif venue == 'away':
        g = [x for x in g if not x['home']]
    if kind == 'all':                       # προεπιλογη: πρωταθλημα + Ευρωπη (κυπελλα μονο με δικη τους επιλογη)
        g = [x for x in g if x['kind'] != 'Κ']
    elif kind in ('Π', 'Ε', 'Κ'):
        g = [x for x in g if x['kind'] == kind]
    if last:
        g = g[-last:]
    return g


def summary(g):
    n = len(g)
    if not n:
        return None
    gx = [x for x in g if x['xgf'] is not None]
    tot = [x['gf'] + x['ga'] for x in g]
    pc = lambda c: 100.0 * sum(1 for x in g if c(x)) / n
    out = dict(n=n, w=sum(x['gf'] > x['ga'] for x in g), d=sum(x['gf'] == x['ga'] for x in g),
               l=sum(x['gf'] < x['ga'] for x in g),
               gf=sum(x['gf'] for x in g) / n, ga=sum(x['ga'] for x in g) / n, tot=sum(tot) / n,
               o15=pc(lambda x: x['gf'] + x['ga'] >= 2), o25=pc(lambda x: x['gf'] + x['ga'] >= 3),
               o35=pc(lambda x: x['gf'] + x['ga'] >= 4), btts=pc(lambda x: x['gf'] > 0 and x['ga'] > 0),
               cs=pc(lambda x: x['ga'] == 0), fts=pc(lambda x: x['gf'] == 0), nx=len(gx))
    if gx:
        k = len(gx)
        out.update(xgf=sum(x['xgf'] for x in gx) / k, xga=sum(x['xga'] for x in gx) / k,
                   gf_x=sum(x['gf'] for x in gx) / k, ga_x=sum(x['ga'] for x in gx) / k)
        out['xgd'] = out['xgf'] - out['xga']
        tf, ta = [0] * 6, [0] * 6
        out['nopta'] = sum(1 for x in gx if x.get('xsrc') == 'Opta')
        out['ntime'] = sum(1 for x in g if x['gmf'] is not None)
        for x in [y for y in g if y['gmf'] is not None]:
            for mn in x['gmf']:
                tf[min(max(mn - 1, 0) // 15, 5)] += 1
            for mn in x['gma']:
                ta[min(max(mn - 1, 0) // 15, 5)] += 1
        out['tf'], out['ta'] = tf, ta
    return out


# ---------------- ματς για επιλογη ----------------
def fixtures(now=None, back_days=3, ahead_days=9):
    """Εγχωρια CORE7 (archive) + Ευρωπη (euro_projections) απο −back_days ως +ahead_days."""
    now = now or datetime.datetime.now(UTC)
    lo, hi = now - datetime.timedelta(days=back_days), now + datetime.timedelta(days=ahead_days)
    out = []
    try:
        with open(os.path.join(ROOT, 'match_projections_archive.json'), encoding='utf-8') as fh:
            A = json.load(fh)
    except Exception:
        A = {}
    for k, m in A.items():
        t = _dt(m.get('utc'))
        if not t or not (lo <= t <= hi):
            continue
        mk = m.get('_mk') or {}
        out.append(dict(key=f'd{k}', t=t, comp=m.get('league'), comp_lbl=LG_LBL.get(m.get('league'), m.get('league')),
                        home=m['home'], away=m['away'], hid=int(m['home_id']), aid=int(m['away_id']), dom=True,
                        xh=m.get('home_adj_xg'), xa=m.get('away_adj_xg'), score=m.get('score'),
                        line=mk.get('line'), oh=mk.get('oh'), oa=mk.get('oa'), tl=mk.get('tl'), to=mk.get('to'), tu=mk.get('tu'),
                        h=mk.get('h') or m.get('mkt_hw_odds'), d=mk.get('d') or m.get('mkt_d_odds'), a=mk.get('a') or m.get('mkt_aw_odds')))
    try:
        with open(os.path.join(ROOT, 'euro_projections.json'), encoding='utf-8') as fh:
            E = json.load(fh)
    except Exception:
        E = {}
    try:
        with open(os.path.join(ROOT, 'euro_odds_latest.json'), encoding='utf-8') as fh:
            EO = json.load(fh).get('odds', {})
    except Exception:
        EO = {}
    for m in E.get('matches', []):
        t = _dt(m.get('utc'))
        if not t or not (lo <= t <= hi):
            continue
        o = EO.get(str(m.get('mid'))) or {}
        out.append(dict(key=f'e{m.get("mid")}', t=t, comp=m.get('comp'), comp_lbl=EURO_LBL.get(m.get('comp'), m.get('comp')),
                        home=m['home'], away=m['away'], hid=int(m['hid']), aid=int(m['aid']), dom=False,
                        xh=m.get('xgh'), xa=m.get('xga'), score=m.get('score') or None, draw_scale=E.get('eu_draw_scale', 0.85),
                        line=o.get('line'), oh=o.get('oh'), oa=o.get('oa'), tl=o.get('tl'), to=o.get('to'), tu=o.get('tu'),
                        h=o.get('h'), d=o.get('d'), a=o.get('a')))
    out.sort(key=lambda f: f['t'])
    return out


def absences(team, ko, mid=None):
    """Τελευταια λιστα απουσιων της ομαδας ως τη σεντρα (absence_log.jsonl). → (εγγραφη, λιστα) ή (None, [])."""
    best = None
    try:
        with open(os.path.join(ROOT, 'absence_log.jsonl'), encoding='utf-8') as fh:
            for ln in fh:
                if team not in ln:
                    continue
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if team not in (e.get('home'), e.get('away')):
                    continue
                ek = _dt(e.get('ko'))
                if ek is None or ek > ko + datetime.timedelta(hours=3):
                    continue
                same = mid is not None and str(e.get('mid')) == str(mid)
                rank = (same, e.get('ko', ''), e.get('t', ''))
                if best is None or rank >= best[0]:
                    best = (rank, e)
    except Exception:
        return None, []
    if not best:
        return None, []
    e = best[1]
    return e, e.get('h_out' if e.get('home') == team else 'a_out') or []


# ---------------- HTML ----------------
CSS = """<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0f1e;font-family:'DM Sans','Segoe UI',sans-serif;color:#e8edf8;padding:2px}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}
.card{background:#0f1830;border:1px solid #1e2d47;border-radius:12px;padding:10px 12px}
.hd{font-size:11px;font-weight:700;letter-spacing:.6px;color:#7ea2ff;text-transform:uppercase;margin-bottom:6px;display:flex;align-items:center;gap:8px}
.hd img{width:18px;height:18px;object-fit:contain}
.sub{font-size:11.5px;color:#8fa3c8;margin-bottom:6px}
table{border-collapse:collapse;width:100%;font-size:12.5px}
td{padding:4px 4px;border-bottom:1px solid #16213a;white-space:nowrap}
td.n{font-family:'JetBrains Mono',monospace;text-align:right}
.mut{color:#6f82a8}
.pill{display:inline-block;width:19px;text-align:center;border-radius:4px;font-size:11px;font-weight:700;margin:0 2px 2px 0;padding:1px 0}
.W{background:#123d2a;color:#34d17a}.D{background:#252f45;color:#b7c3dc}.L{background:#3d1820;color:#f04f5a}
.st{display:flex;justify-content:space-between;font-size:12.5px;padding:3px 0;border-bottom:1px solid #16213a}
.st b{font-family:'JetBrains Mono',monospace}
.tm{display:grid;grid-template-columns:44px repeat(6,1fr);gap:3px;font-size:11px;text-align:center}
.tm div{padding:3px 0;border-radius:4px}
.ab{font-size:12.5px;padding:3px 0;border-bottom:1px solid #16213a}
</style><link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">"""

GR_DAYS = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']
REASON = {'injury': 'τραυματισμος', 'suspension': 'τιμωρια', 'international': 'εθνικη', 'other': 'αλλο'}
ATYPE = {'predicted': 'προβλεπομενη ενδεκαδα', 'standard': 'λιστα απουσιων', 'lastStarting11': 'πριν βγει ενδεκαδα', 'unavailable': 'λιστα απουσιων',
         'official': 'επισημη ενδεκαδα', 'lineup': 'επισημη ενδεκαδα'}


def _gr(t):
    try:
        from zoneinfo import ZoneInfo
        t = t.astimezone(ZoneInfo('Europe/Athens'))
    except Exception:
        t = t + datetime.timedelta(hours=2)
    return t


def esc(s):
    return html.escape(str(s))


def _res(x):
    return 'W' if x['gf'] > x['ga'] else ('D' if x['gf'] == x['ga'] else 'L')


def _heat(v, mx, col):
    a = 0 if not mx else min(v / mx, 1.0)
    return f'background:rgba({col},{0.12 + 0.6 * a:.2f})'


def team_html(name, tid, g, S, ab_entry, ab_list, label, sched=None):
    o = [f'<div class="card"><div class="hd"><img src="{TLOGO.format(tid)}">{esc(name)}</div>'
         + (sched_html(sched) + '<div style="height:10px"></div>' if sched else '') + f'<div class="sub">{esc(label)}</div>']
    if not S:
        o.append('<div class="sub">Κανενα ματς με αυτα τα φιλτρα.</div></div>')
        return ''.join(o)
    gr_lbl = {'W': 'Ν', 'D': 'Ι', 'L': 'Η'}
    o.append(f'<div class="sub">{S["n"]} ματς · Ν-Ι-Η <b style="color:#e8edf8">{S["w"]}-{S["d"]}-{S["l"]}</b></div><div>')
    o.append(''.join(f'<span class="pill {_res(x)}" title="{esc(x["opp"])} {x["gf"]}-{x["ga"]}">{gr_lbl[_res(x)]}</span>' for x in g))
    o.append('<span class="mut" style="font-size:11px"> (αριστερα το παλαιοτερο, δεξια το πιο προσφατο)</span></div>')
    # goal stats + xG
    st = [('Γκολ υπερ – κατα', f'{S["gf"]:.2f} – {S["ga"]:.2f}'), ('Συνολο γκολ ανα ματς', f'{S["tot"]:.2f}'),
          ('Over 1.5 / 2.5 / 3.5', f'{S["o15"]:.0f}% / {S["o25"]:.0f}% / {S["o35"]:.0f}%'),
          ('Σκοραρουν και οι δυο (BTTS)', f'{S["btts"]:.0f}%'), ('Δεν δεχτηκε γκολ (CS)', f'{S["cs"]:.0f}%'),
          ('Δεν σκοραρε (FTS)', f'{S["fts"]:.0f}%')]
    o.append('<div class="hd" style="margin-top:10px">Goal stats (ανα ματς)</div>' +
             ''.join(f'<div class="st"><span>{a}</span><b>{b}</b></div>' for a, b in st))
    o.append('<div class="hd" style="margin-top:10px">xG stats (ανα ματς, χωρις πεναλτι)</div>')
    if S.get('nx'):
        dgf, dga = round(S['gf_x'] - S['xgf'], 2) + 0.0, round(S['ga_x'] - S['xga'], 2) + 0.0
        cf = '#34d17a' if dgf >= 0 else '#f04f5a'
        ca = '#f04f5a' if dga >= 0 else '#34d17a'
        xs = [('xG υπερ – κατα', f'{S["xgf"]:.2f} – {S["xga"]:.2f}'), ('Διαφορα xG (xGD)', f'{round(S["xgd"], 2) + 0.0:+.2f}'),
              ('Γκολ υπερ μειον xG υπερ', f'<span style="color:{cf}">{dgf:+.2f}</span>'),
              ('Γκολ κατα μειον xG κατα', f'<span style="color:{ca}">{dga:+.2f}</span>')]
        o.append(''.join(f'<div class="st"><span>{a}</span><b>{b}</b></div>' for a, b in xs))
        if S['nx'] < S['n']:
            o.append(f'<div class="sub" style="margin-top:4px">xG σε {S["nx"]} απο {S["n"]} ματς (τα υπολοιπα: κυπελλα ή λιγκες με μονο σκορ).</div>')
        if S.get('nopta'):
            o.append(f'<div class="sub" style="margin-top:4px">Σε {S["nopta"]} ματς το xG ειναι Opta (Ben Griffis) — το FotMob δεν δινει xG σε αυτη τη λιγκα· '
                     'ελαφρως διαφορετικη κλιμακα απο το FotMob.</div>')
    else:
        o.append('<div class="sub">' + ('Τα κυπελλα δεν εχουν xG (μονο σκορ).' if all(x.get('kind') == 'Κ' for x in g)
                                         else 'Δεν υπαρχει xG (η πηγη δινει μονο σκορ γι αυτη τη λιγκα).') + '</div>')
    if S.get('ntime'):
        mf, ma = max(S['tf'] + [1]), max(S['ta'] + [1])
        o.append('<div class="hd" style="margin-top:10px">Γκολ ανα 15λεπτο'
                 + (f' <span class="mut" style="text-transform:none;font-weight:400">({S["ntime"]} απο {S["n"]} ματς — τα αλλα χωρις λεπτα γκολ)</span>' if S['ntime'] < S['n'] else '')
                 + '</div><div class="tm"><div></div>'
                 + ''.join(f'<div class="mut">{b}</div>' for b in BUCKETS)
                 + '<div class="mut">υπερ</div>' + ''.join(f'<div style="{_heat(v, mf, "52,209,122")}">{v}</div>' for v in S['tf'])
                 + '<div class="mut">κατα</div>' + ''.join(f'<div style="{_heat(v, ma, "240,79,90")}">{v}</div>' for v in S['ta'])
                 + '</div>')
    # απουσιες
    o.append('<div class="hd" style="margin-top:10px">Απουσιες</div>')
    if ab_entry is None:
        o.append('<div class="sub">Καμια λιστα στο αρχειο απουσιων.</div>')
    else:
        when = _gr(_dt(ab_entry['ko']))
        o.append(f'<div class="sub">Λιστα για {esc(ab_entry["home"])} – {esc(ab_entry["away"])} ({GR_DAYS[when.weekday()]} {when:%d/%m}) · '
                 f'{esc(ATYPE.get(ab_entry.get("type"), ab_entry.get("type", "")))} · ενημερωση {esc(gr_stamp(ab_entry.get("t")))}</div>')
        if not ab_list:
            o.append('<div class="ab mut">Καμια απουσια.</div>')
        for p in ab_list:
            nm, why, ret = (p + [None, None, None])[1:4]
            o.append(f'<div class="ab">{esc(nm)} <span class="mut">· {esc(REASON.get(why, why or ""))}'
                     f'{" · " + esc(ret) if ret else ""}</span></div>')
    # λιστα ματς
    o.append('<div class="hd" style="margin-top:10px">Ματς (νεοτερα πρωτα)</div><table>')
    for x in reversed(g):
        t = _gr(x['t'])
        xg = f'{x["xgf"]:.2f} – {x["xga"]:.2f}' if x['xgf'] is not None else '—'
        o.append(f'<tr><td class="mut">{t:%d/%m}</td><td class="mut">{esc(x["comp_lbl"])}</td><td class="mut">{"εντ" if x["home"] else "εκτ"}</td>'
                 f'<td>{esc(x["opp"])}{_cup_note(x)}</td><td class="n"><span class="pill {_res(x)}" style="width:auto;padding:1px 5px">{x["gf"]}-{x["ga"]}</span></td>'
                 f'<td class="n mut">{xg}</td></tr>')
    o.append('</table>')
    if any(x['kind'] == 'Κ' for x in g):
        o.append('<div class="sub" style="margin-top:4px">Κυπελλο: σκορ οπως το δινει η FotMob · «παρ.» = μετα απο παραταση (το σκορ μετραει και την παραταση) · «πεν.» = κριθηκε στα πεναλτι (το σκορ ειναι πριν τα πεναλτι) · «αποκλ./προκρ.» = αποκλεισμος/προκριση · χωρις xG.</div>')
    o.append('</div>')
    return ''.join(o)


def gr_stamp(v):
    t = _dt(v)
    if t is None:
        return v or ''
    t = _gr(t)
    return f'{GR_DAYS[t.weekday()]} {t:%d/%m %H:%M}'


def page_html(left, right):
    return CSS + f'<div class="grid">{left}{right}</div>'


def height(gl, gr):
    return 900 + 27 * max(len(gl), len(gr))


# ================= 10/12 β' φαση: προγραμμα/ταξιδι · μεταξυ τους · αγορα + picks =================
H2H_SEASONS = ('2122', '2223', '2324', '2425', '2526')
H2H_LEAGUES = ('EPL', 'LaLiga', 'SerieA', 'Bundesliga', 'Ligue1', 'Eredivisie', 'PrimeiraLiga', 'Europe')
SEA_LBL = {'2122': '21/22', '2223': '22/23', '2324': '23/24', '2425': '24/25', '2526': '25/26', '2627': '26/27'}


def _jload(name, d):
    try:
        with open(os.path.join(ROOT, name), encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return d


def upcoming_all():
    """Επερχομενα (και προσφατα) ματς για «επομενο ματς»: εγχωρια CORE7 (archive) + Ευρωπη + κυπελλα + ολα τα πρωταθληματα."""
    U = []
    for m in _jload('match_projections_archive.json', {}).values():
        t = _dt(m.get('utc'))
        if t and m.get('home_id') and m.get('away_id'):
            U.append(dict(t=t, hid=int(m['home_id']), aid=int(m['away_id']), home=m['home'], away=m['away'],
                          lbl=LG_LBL.get(m.get('league'), m.get('league'))))
    for k, L in _jload('europe_fixtures_2627.json', {}).items():
        comp = k.rsplit('_', 1)[0]
        for m in L:
            t = _dt(m.get('utc'))
            if t and m.get('hid') and m.get('aid'):
                U.append(dict(t=t, hid=int(m['hid']), aid=int(m['aid']), home=m.get('hname'), away=m.get('aname'),
                              lbl=EURO_LBL.get(comp, comp)))
    for m in cup_rows():                    # 10/12: + εγχωρια κυπελλα (προγραμμα, και των ομαδων εκτος CORE7)
        U.append(dict(t=m['t'], hid=m['hid'], aid=m['aid'], home=m['hname'], away=m['aname'], lbl=m['lbl'],
                      score=m.get('score') or None))
    # 10/12: + προγραμμα ΟΛΩΝ των πρωταθληματων (league_fixtures.json, FotMob: CORE7 + 32 ευρω-λιγκες) — dom=True
    seen = {(u['hid'], u['aid'], u['t'].date()) for u in U}
    for lg, L in _jload('league_fixtures.json', {}).items():
        if lg.startswith('_') or not isinstance(L, list):
            continue
        for m in L:
            t = _dt(m.get('utc'))
            if t is None or (m['hid'], m['aid'], t.date()) in seen:
                continue
            U.append(dict(t=t, hid=int(m['hid']), aid=int(m['aid']), home=m.get('hname'), away=m.get('aname'),
                          lbl=lg_lbl(lg), score=m.get('score') or None, dom=True))
    for u in U:
        if u['lbl'] in LG_LBL.values():
            u['dom'] = True
    U.sort(key=lambda x: x['t'])
    return U


def schedule(tid, ko, venue_id, games, U):
    """Ξεκουραση / ταξιδι / φορτος 14 ημερων / επομενο ματς. Χλμ = αποσταση γηπεδων (venues.json)."""
    try:
        import fatigue_flags as FF
        L, km = FF._locs(), FF._km
    except Exception:
        L, km = {}, (lambda p, q: 0.0)
    prev = [g for g in games if g['t'] < ko - datetime.timedelta(hours=2)]
    out = {}
    last_t = prev[-1]['t'] if prev else None
    # 10/12: ματς ΠΡΟΓΡΑΜΜΑΤΙΣΜΕΝΑ αναμεσα στο τελευταιο παιγμενο και αυτο (εγχωρια CORE7 + Ευρωπη + κυπελλα)
    mid = [u for u in U if tid in (u['hid'], u['aid']) and u['t'] < ko - datetime.timedelta(hours=2)
           and (last_t is None or u['t'] > last_t + datetime.timedelta(hours=2))]
    if mid:
        u = mid[-1]
        sc = _cup_score(u.get('score'))     # τελειωσε αλλα δεν εχει περασει ακομα στα data_* → σκορ απο το προγραμμα
        if sc and u['hid'] != tid:
            sc = (sc[1], sc[0])
        p = dict(t=u['t'], comp_lbl=u['lbl'], home=u['hid'] == tid, opp=u['away'] if u['hid'] == tid else u['home'],
                 opp_id=u['aid'] if u['hid'] == tid else u['hid'], gf=sc[0] if sc else None, ga=sc[1] if sc else None, sched=True)
    else:
        p = prev[-1] if prev else None
    out['n_sched_between'] = len(mid)
    if p:
        out['prev'] = p
        out['rest'] = (ko - p['t']).total_seconds() / 86400
        pv = tid if p['home'] else p['opp_id']
        out['km_last'] = km(L.get(pv), L.get(venue_id)) if L.get(pv) and L.get(venue_id) else None
    out['dom_known'] = (any(g['kind'] == 'Π' and g['comp'] in LG_LBL for g in games)   # εγχωριο προγραμμα γνωστο
                        or any(u.get('dom') and tid in (u['hid'], u['aid']) for u in U))
    out['gap_days'] = (ko - datetime.datetime.now(UTC)).total_seconds() / 86400
    # 10/12: φορτος 14 ημερων / χλμ / συνεχομενα εκτος = παιγμενα + ΠΡΟΓΡΑΜΜΑΤΙΣΜΕΝΑ ενδιαμεσα (αλλιως μελλοντικο ματς → 0)
    prev = prev + [dict(t=u['t'], home=u['hid'] == tid, opp_id=u['aid'] if u['hid'] == tid else u['hid']) for u in mid]
    prev.sort(key=lambda g: g['t'])
    w = [g for g in prev if g['t'] >= ko - datetime.timedelta(days=14)]
    out['n14'] = len(w)
    out['away14'] = sum(1 for g in w if not g['home'])
    chain = [tid] + [(tid if g['home'] else g['opp_id']) for g in w] + [venue_id]
    if all(L.get(c) for c in chain):
        out['km14'] = sum(km(L[a], L[b]) for a, b in zip(chain, chain[1:]))
    streak = 0
    for g in reversed(prev):
        if g['home']:
            break
        streak += 1
    out['away_streak'] = streak + (1 if venue_id != tid else 0) if venue_id != tid else 0
    nxt = [u for u in U if u['t'] > ko + datetime.timedelta(hours=2) and tid in (u['hid'], u['aid'])]
    if nxt:
        n = nxt[0]
        out['next'] = dict(t=n['t'], lbl=n['lbl'], home=n['hid'] == tid, opp=n['away'] if n['hid'] == tid else n['home'],
                           days=(n['t'] - ko).total_seconds() / 86400)
    return out


def h2h_index():
    """{(min_id, max_id): [ματς]} απο τις 5 προηγουμενες σεζον (CORE7 + Ευρωπη). Η φετινη μπαινει απο το load_games."""
    I = defaultdict(list)
    for sea in H2H_SEASONS:
        for lg in H2H_LEAGUES:
            D = _jload(f'data_{lg}_{sea}.json', {})
            for m in _vals(D):
                if m.get('hs') is None or m.get('as') is None:
                    continue
                t = _dt(m.get('date'))
                if t is None:
                    continue
                h, a = m['home']['id'], m['away']['id']
                xg = {h: 0.0, a: 0.0}
                for s in m.get('shots') or []:
                    if s.get('tid') in xg and s.get('sit') != 'Penalty':
                        xg[s['tid']] += float(s.get('xg') or 0)
                comp = m.get('comp') if lg == 'Europe' else lg
                I[(min(h, a), max(h, a))].append(dict(t=t, sea=sea, lbl=EURO_LBL.get(comp, LG_LBL.get(comp, comp)), hid=h,
                                                      home=m['home']['name'], away=m['away']['name'], hs=m['hs'], as_=m['as'],
                                                      xh=round(xg[h], 2) if m.get('shots') else None,
                                                      xa=round(xg[a], 2) if m.get('shots') else None))
    return dict(I)


def h2h(hid, aid, ko, idx, games):
    L = list(idx.get((min(hid, aid), max(hid, aid)), []))
    for g in games.get(hid, []):
        if g['opp_id'] == aid:
            h_, a_ = (hid, aid) if g['home'] else (aid, hid)
            L.append(dict(t=g['t'], sea='2627', lbl=g['comp_lbl'], hid=h_,
                          home=None, away=None, hs=g['gf'] if g['home'] else g['ga'], as_=g['ga'] if g['home'] else g['gf'],
                          xh=(g['xgf'] if g['home'] else g['xga']), xa=(g['xga'] if g['home'] else g['xgf'])))
    L = [x for x in L if x['t'] < ko - datetime.timedelta(hours=2)]
    L.sort(key=lambda x: x['t'], reverse=True)
    return L


def market(f):
    """Πρωτη και τελευταια τιμη Pinnacle (dom_odds_hist / euro_odds_hist) για το ματς."""
    if f['dom']:
        fn, tag = 'dom_odds_hist.jsonl', f'"k": "{f["hid"]}_{f["aid"]}"'
    else:
        fn, tag = 'euro_odds_hist.jsonl', f'"mid": "{f["key"][1:]}"'
    day = f['t'].date()
    S = []
    try:
        with open(os.path.join(ROOT, fn), encoding='utf-8') as fh:
            for ln in fh:
                if tag not in ln:
                    continue
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                k = _dt(r.get('ko'))
                if k is None or abs((k.date() - day).days) > 1:
                    continue
                S.append(r)
    except Exception:
        return []
    S.sort(key=lambda r: r.get('t', ''))
    return S


def picks_for(f):
    """Picks / καταγραφες του scanner για το ματς (εγχωρια: clv_bets + value_picks_latest · Ευρωπη: euro_picks_ledger)."""
    out = []
    day = f['t'].strftime('%Y-%m-%d')
    if f['dom']:
        seen = set()
        try:
            for ln in open(os.path.join(ROOT, 'clv_bets.jsonl'), encoding='utf-8'):
                if f'"hid": {f["hid"]}' not in ln:
                    continue
                b = json.loads(ln)
                if b.get('hid') == f['hid'] and b.get('aid') == f['aid'] and str(b.get('ko', ''))[:10] == day:
                    k = (b.get('side'), b.get('hcap'), b.get('role'))
                    seen.add(k)
                    out.append(dict(seen=b.get('seen'), what=_pick_txt(f, b.get('side'), b.get('hcap'), b.get('role')),
                                    odds=b.get('odds'), edge=b.get('edge'),
                                    note='καταγραφη (δεν παιζεται)' if b.get('paper') else 'κανονικο pick'))
        except Exception:
            pass
        for p in _jload('value_picks_latest.json', {}).get('picks', []):
            if p.get('home_id') == f['hid'] and p.get('away_id') == f['aid'] and str(p.get('when', ''))[:10] == day:
                if (p.get('side'), p.get('hcap'), p.get('role')) in seen:
                    continue
                out.append(dict(seen=None, what=_pick_txt(f, p.get('side'), p.get('hcap'), p.get('role')),
                                odds=p.get('odds'), edge=p.get('edge'), note='ενεργο τωρα (ακομα εκτος 72ω)'))
    else:
        try:
            for ln in open(os.path.join(ROOT, 'euro_picks_ledger.jsonl'), encoding='utf-8'):
                if f'"mid": "{f["key"][1:]}"' not in ln:
                    continue
                b = json.loads(ln)
                mk = b.get('mkt', '')
                if mk in ('OVER', 'UNDER'):
                    what = f"{'Over' if mk == 'OVER' else 'Under'} {b.get('line')}"
                else:
                    what = _pick_txt(f, b.get('side'), b.get('line'), b.get('role'))
                out.append(dict(seen=b.get('seen'), what=what, odds=b.get('odds'), edge=b.get('edge'),
                                note='καταγραφη (δεν παιζεται)' if b.get('no_play') else 'κανονικο pick'))
        except Exception:
            pass
    return out


def _pick_txt(f, side, hcap, role):
    team = f['home'] if side == 1 else f['away']
    try:
        return f"{team} {float(hcap):+.2f}" + (' (φαβορι)' if role == 'fav' else '')
    except (TypeError, ValueError):
        return f"{team} {hcap}"


def match_html(f, mk, pk, hh):
    o = [CSS, '<div class="grid">']
    # αγορα
    o.append('<div class="card"><div class="hd">Κινηση αγορας (Pinnacle)</div>')
    if not mk:
        o.append('<div class="sub">Δεν υπαρχουν ακομα καταγεγραμμενες τιμες.</div>')
    else:
        a, b = mk[0], mk[-1]
        def row(lbl, k1, fmt):
            v1, v2 = a.get(k1), b.get(k1)
            if v1 is None and v2 is None:
                return ''
            return f'<tr><td>{lbl}</td><td class="n mut">{fmt(v1)}</td><td class="n">{fmt(v2)}</td></tr>'
        ln = lambda v: '—' if v is None else f'{float(v):+.2f}'
        od = lambda v: '—' if v is None else f'{float(v):.2f}'
        tl = lambda v: '—' if v is None else f'{float(v):.2f}'
        o.append(f'<div class="sub">{len(mk)} καταγραφες τιμης · πρωτη {esc(gr_stamp(a.get("t")))} · τελευταια {esc(gr_stamp(b.get("t")))}</div>'
                 '<table><tr><td></td><td class="n mut">πρωτη</td><td class="n">τελευταια</td></tr>'
                 + row('Χαντικαπ γηπεδουχου', 'line', ln) + row(f'· αποδοση {esc(f["home"])}', 'oh', od)
                 + row(f'· αποδοση {esc(f["away"])}', 'oa', od) + row('Συνολο γκολ', 'tl', tl) + row('· over', 'to', od)
                 + row('· under', 'tu', od) + row('1 (νικη γηπεδουχου)', 'h', od) + row('Χ', 'd', od) + row('2 (νικη φιλοξενουμενου)', 'a', od)
                 + '</table>')
    o.append('<div class="hd" style="margin-top:10px">Picks / καταγραφες του scanner</div>')
    if not pk:
        o.append('<div class="sub">Κανενα pick γι αυτο το ματς.</div>')
    for p in pk:
        e = f' · edge {float(p["edge"]) * 100:+.1f}%' if p.get('edge') is not None else ''
        s = f' · {esc(gr_stamp(p["seen"]))}' if p.get('seen') else ''
        o.append(f'<div class="ab">{esc(p["what"])} @ {esc(p.get("odds"))}{e} <span class="mut">· {esc(p["note"])}{s}</span></div>')
    o.append('</div>')
    # μεταξυ τους
    o.append('<div class="card"><div class="hd">Μεταξυ τους (απο 2021/22)</div>')
    if not hh:
        o.append('<div class="sub">Δεν εχουν παιξει μεταξυ τους στα αρχεια μας (7 λιγκες + Ευρωπη απο 2021/22).</div>')
    else:
        wh = sum(1 for x in hh if (x['hs'] > x['as_']) == (x['hid'] == f['hid']) and x['hs'] != x['as_'])
        dr = sum(1 for x in hh if x['hs'] == x['as_'])
        o.append(f'<div class="sub">{len(hh)} ματς · {esc(f["home"])} {wh} νικες · {dr} ισοπαλιες · {esc(f["away"])} {len(hh) - wh - dr} νικες</div><table>')
        for x in hh:
            hn = f['home'] if x['hid'] == f['hid'] else f['away']
            an = f['away'] if x['hid'] == f['hid'] else f['home']
            xg = f'{x["xh"]:.2f} – {x["xa"]:.2f}' if x.get('xh') is not None else '—'
            o.append(f'<tr><td class="mut">{_gr(x["t"]):%d/%m/%y}</td><td class="mut">{esc(x["lbl"])}</td>'
                     f'<td>{esc(hn)} – {esc(an)}</td><td class="n">{x["hs"]}-{x["as_"]}</td><td class="n mut">{xg}</td></tr>')
        o.append('</table><div class="sub" style="margin-top:4px">σκορ 90′ · xG χωρις πεναλτι (γηπεδουχος – φιλοξενουμενος)</div>')
    o.append('</div></div>')
    return ''.join(o)


def match_height(mk, pk, hh):
    left = 60 + (40 + 26 * 10 if mk else 28) + 34 + 26 * max(1, len(pk))
    right = 50 + (60 + 26 * len(hh) if hh else 30)
    return max(left, right) + 16


def sched_html(s):
    o = ['<div class="hd" style="margin-top:10px">Προγραμμα και ταξιδι</div>']
    if s.get('prev'):
        p = s['prev']
        km = f' · {s["km_last"]:,.0f} χλμ ως το γηπεδο του ματς'.replace(',', '.') if s.get('km_last') else ''
        sc = (f'{p["gf"]}-{p["ga"]}' if p.get('gf') is not None else
              ('(δεν εχει παιχτει ακομα)' if p['t'] > datetime.datetime.now(UTC) else '(το σκορ δεν εχει περασει ακομα στα δεδομενα)'))
        o.append(f'<div class="st"><span>Ξεκουραση</span><b>{s["rest"]:.1f} μερες</b></div>'
                 f'<div class="sub" style="margin:2px 0 4px">Προηγουμενο: {_gr(p["t"]):%d/%m} {esc(p["comp_lbl"])} '
                 f'{"εντος" if p["home"] else "εκτος"} με {esc(p["opp"])} {sc}{km}</div>')
    if not s.get('dom_known') and s.get('gap_days', 0) > 1.5:
        o.append('<div class="sub" style="color:#f5a623">⚠ Δεν εχουμε το εγχωριο προγραμμα αυτης της ομαδας — μπορει να παιξει '
                 'και ενδιαμεσα, οποτε η ξεκουραση μπορει να ειναι μικροτερη.</div>')
    o.append(f'<div class="st"><span>Ματς τις τελευταιες 14 μερες</span><b>{s.get("n14", 0)} ({s.get("away14", 0)} εκτος)</b></div>')
    if s.get('km14') is not None:
        o.append(f'<div class="st"><span>Χιλιομετρα 14 ημερων (μαζι με αυτο)</span><b>{s["km14"]:,.0f}</b></div>'.replace(',', '.'))
    if s.get('away_streak', 0) >= 2:
        o.append(f'<div class="st"><span>Συνεχομενα εκτος (μαζι με αυτο)</span><b style="color:#f5a623">{s["away_streak"]}ο</b></div>')
    if s.get('next'):
        n = s['next']
        o.append(f'<div class="st"><span>Επομενο ματς</span><b>σε {n["days"]:.1f} μερες</b></div>'
                 f'<div class="sub" style="margin-top:2px">{_gr(n["t"]):%d/%m} {esc(n["lbl"])} {"εντος" if n["home"] else "εκτος"} με {esc(n["opp"])}</div>')
    else:
        o.append('<div class="sub" style="margin-top:2px">Επομενο ματς: αγνωστο (δεν υπαρχει ακομα στο προγραμμα της FotMob).</div>')
    return ''.join(o)
