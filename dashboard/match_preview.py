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


def load_games(season=SEASON):
    """{team_id: [game]} απο ολα τα πρωταθληματα + Ευρωπη. game: t, comp, comp_lbl, kind ('Π'/'Ε'), home, opp, opp_id,
    gf, ga, xgf, xga (None αν το ματς δεν εχει σουτ), gmf/gma (λεπτα γκολ)."""
    G = defaultdict(list)
    names = {}
    for f in data_files(season):
        lg = os.path.basename(f)[5:-(len(season) + 6)]
        euro = lg == 'Europe'
        if not euro and lg.startswith(SKIP):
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
            comp = m.get('comp') if euro else lg
            lbl = EURO_LBL.get(comp, comp) if euro else LG_LBL.get(lg, lg[:10])
            for tid, opp, gf, ga, home in ((h, a, m['hs'], m['as'], True), (a, h, m['as'], m['hs'], False)):
                G[tid].append(dict(t=t, comp=comp, comp_lbl=lbl, kind='Ε' if euro else 'Π', home=home,
                                   opp=names[opp], opp_id=opp, gf=int(gf), ga=int(ga),
                                   xgf=round(xg[tid], 2) if has_xg else None, xga=round(xg[opp], 2) if has_xg else None,
                                   gmf=gm[tid] if has_xg else None, gma=gm[opp] if has_xg else None))
    for tid in G:
        G[tid].sort(key=lambda g: g['t'])
    return dict(G), names


def filt(games, before, venue='all', kind='all', last=None):
    g = [x for x in games if x['t'] < before - datetime.timedelta(hours=2)]
    if venue == 'home':
        g = [x for x in g if x['home']]
    elif venue == 'away':
        g = [x for x in g if not x['home']]
    if kind in ('Π', 'Ε'):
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
        for x in gx:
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
ATYPE = {'predicted': 'προβλεπομενη ενδεκαδα', 'lastStarting11': 'πριν βγει ενδεκαδα', 'unavailable': 'λιστα απουσιων',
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


def team_html(name, tid, g, S, ab_entry, ab_list, label):
    o = [f'<div class="card"><div class="hd"><img src="{TLOGO.format(tid)}">{esc(name)}</div><div class="sub">{esc(label)}</div>']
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
            o.append(f'<div class="sub" style="margin-top:4px">xG σε {S["nx"]} απο {S["n"]} ματς (τα υπολοιπα χωρις σουτ στην πηγη).</div>')
        mf, ma = max(S['tf'] + [1]), max(S['ta'] + [1])
        o.append('<div class="hd" style="margin-top:10px">Γκολ ανα 15λεπτο</div><div class="tm"><div></div>'
                 + ''.join(f'<div class="mut">{b}</div>' for b in BUCKETS)
                 + '<div class="mut">υπερ</div>' + ''.join(f'<div style="{_heat(v, mf, "52,209,122")}">{v}</div>' for v in S['tf'])
                 + '<div class="mut">κατα</div>' + ''.join(f'<div style="{_heat(v, ma, "240,79,90")}">{v}</div>' for v in S['ta'])
                 + '</div>')
    else:
        o.append('<div class="sub">Δεν υπαρχει xG (η πηγη δινει μονο σκορ γι αυτη τη λιγκα).</div>')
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
                 f'<td>{esc(x["opp"])}</td><td class="n"><span class="pill {_res(x)}" style="width:auto;padding:1px 5px">{x["gf"]}-{x["ga"]}</span></td>'
                 f'<td class="n mut">{xg}</td></tr>')
    o.append('</table></div>')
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
