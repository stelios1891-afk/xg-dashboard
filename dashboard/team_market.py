"""team_market.py — 📡 Market Watch «Ιστορικο τιμων ομαδας» (12/12/2026, Στελιος).

Για μια ομαδα: τα προηγουμενα ματς της με πρωτη τιμη → τιμη κλεισιματος (χαντικαπ, νικη, συνολο), προς τα πού κινηθηκε η αγορα
και τι εγινε τελικα απεναντι στη γραμμη κλεισιματος.
Πηγες: market_hist.csv (CORE7 2022/23-2025/26, football-data: πρωιμη τιμη ~1-3 μερες πριν + κλεισιμο, Pinnacle· market_hist_build.py)
       odds_history.jsonl (φετος, scanner: πρωτη καταγραφη → τελευταια πριν τη σεντρα, Pinnacle) + data_{λιγκα}_2627.json (σκορ).
"""
import os, json, html, datetime
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAGUES = ['EPL', 'LaLiga', 'SerieA', 'Bundesliga', 'Ligue1', 'Eredivisie', 'PrimeiraLiga']
CUR = '2627'
COLS = ['lg', 'sea', 'date', 'h', 'a', 'hn', 'an', 'hs', 'as_',
        'o_h', 'o_d', 'o_a', 'c_h', 'c_d', 'c_a', 'o_l', 'o_lh', 'o_la', 'c_l', 'c_lh', 'c_la', 'o_t', 'o_to', 'o_tu', 'c_t', 'c_to', 'c_tu']
PERIODS = {'cur': ['2627'], 'prev': ['2526'], '2': ['2526', '2627'], 'all': ['2223', '2324', '2425', '2526', '2627']}
PERIOD_LBL = {'cur': 'Φετος (2026/27)', 'prev': 'Περσι (2025/26)', '2': 'Περσι + φετος', 'all': 'Απο 2022/23'}
SEA_LBL = {'2223': '22/23', '2324': '23/24', '2425': '24/25', '2526': '25/26', '2627': '26/27'}


def _score_index():
    import match_data as md
    out = {}
    for lg in LEAGUES:
        for g in md.games_from_json(os.path.join(ROOT, f'data_{lg}_{CUR}.json')):
            out[(g['h'], g['a'], g['date'])] = g
    return out


def current_season():
    """Φετος: πρωτη και τελευταια (πριν τη σεντρα, οχι in-play) καταγραφη ανα ματς απο το odds_history.jsonl."""
    first, last = {}, {}
    try:
        with open(os.path.join(ROOT, 'odds_history.jsonl'), encoding='utf-8') as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                ko = str(r.get('ko') or '')[:16]
                if r.get('inplay') or not ko or str(r.get('t', ''))[:16] >= ko or r.get('lg') not in LEAGUES:
                    continue
                k = (r['lg'], int(r['hid']), int(r['aid']), ko[:10])
                first.setdefault(k, r)
                last[k] = r
    except Exception:
        return pd.DataFrame(columns=COLS)
    S = _score_index(); out = []
    for k, c in last.items():
        lg, h, a, day = k
        g = S.get((h, a, day))
        if not g:
            continue
        o = first[k]
        h2o, h2c = o.get('h2h') or [None] * 3, c.get('h2h') or [None] * 3
        ouo, ouc = o.get('ou') or [None] * 3, c.get('ou') or [None] * 3
        out.append(dict(lg=lg, sea=CUR, date=day, h=h, a=a, hn=g['hn'], an=g['an'], hs=g['hs'], as_=g['as_'],
                        o_h=h2o[0], o_d=h2o[1], o_a=h2o[2], c_h=h2c[0], c_d=h2c[1], c_a=h2c[2],
                        o_l=o.get('line'), o_lh=o.get('oh'), o_la=o.get('oa'), c_l=c.get('line'), c_lh=c.get('oh'), c_la=c.get('oa'),
                        o_t=ouo[0], o_to=ouo[1], o_tu=ouo[2], c_t=ouc[0], c_to=ouc[1], c_tu=ouc[2],
                        o_when=str(o.get('t', ''))[:16], c_when=str(c.get('t', ''))[:16]))
    return pd.DataFrame(out)


def load_all():
    try:
        H = pd.read_csv(os.path.join(ROOT, 'market_hist.csv'), dtype={'sea': str})
    except Exception:
        H = pd.DataFrame(columns=COLS)
    D = pd.concat([H, current_season()], ignore_index=True)
    for c in COLS[9:]:
        D[c] = pd.to_numeric(D[c], errors='coerce')
    for c in ('h', 'a', 'hs', 'as_'):
        D[c] = D[c].astype(int)
    return D.sort_values('date').reset_index(drop=True)


def teams(D, lg):
    X = D[D.lg == lg]
    last = {}
    for r in X.itertuples():
        last[r.h] = (r.hn, r.date); last[r.a] = (r.an, r.date)
    cur = set(X[X.sea == CUR].h) | set(X[X.sea == CUR].a)
    return sorted(last, key=lambda t: (t not in cur, last[t][0])), {t: v[0] for t, v in last.items()}


def _fair(*o):
    if any(x is None or not np.isfinite(x) or x <= 1 for x in o):
        return None
    p = [1 / x for x in o]; s = sum(p)
    return [x / s for x in p]


def _ah(margin, line, odds):
    """Αποτελεσμα ασιατικου (τεταρτα = μισο-μισο): (κατηγορια, κερδος ανα 1 μοναδα)."""
    if line is None or not np.isfinite(line):
        return None, np.nan
    parts = [line - 0.25, line + 0.25] if abs((line * 4) % 2 - 1) < 1e-9 else [line]
    pr = 0.0; res = []
    for L in parts:
        r = margin + L
        if r > 1e-9:
            pr += (odds - 1) / len(parts) if odds and np.isfinite(odds) else np.nan; res.append(1)
        elif r < -1e-9:
            pr -= 1 / len(parts); res.append(-1)
        else:
            res.append(0)
    s = sum(res) / len(res)
    cat = {1: 'Κ', 0.5: '½Κ', 0: 'Ε', -0.5: '½Χ', -1: 'Χ'}[s]
    return cat, pr


def team_rows(D, lg, team, seas, venue='all'):
    X = D[(D.lg == lg) & D.sea.isin(seas) & ((D.h == team) | (D.a == team))]
    rows = []
    for r in X.itertuples():
        h = r.h == team
        if venue == 'home' and not h or venue == 'away' and h:
            continue
        gf, ga = (r.hs, r.as_) if h else (r.as_, r.hs)
        sg = 1 if h else -1
        ol = sg * r.o_l + 0.0 if pd.notna(r.o_l) else np.nan
        cl = sg * r.c_l + 0.0 if pd.notna(r.c_l) else np.nan
        oo = r.o_lh if h else r.o_la
        co = r.c_lh if h else r.c_la
        fo, fc = _fair(r.o_h, r.o_d, r.o_a), _fair(r.c_h, r.c_d, r.c_a)
        pwo = (fo[0] if h else fo[2]) if fo else np.nan
        pwc = (fc[0] if h else fc[2]) if fc else np.nan
        cat, pr = _ah(gf - ga, cl, co)
        tot = gf + ga
        ou = None
        if pd.notna(r.c_t):
            d = tot - r.c_t
            ou = ('over' if d > 0.3 else 'under' if d < -0.3 else '½ over' if d > 0.1 else '½ under' if d < -0.1 else 'επιστρ.')
        rows.append(dict(date=r.date, sea=r.sea, home=h, opp=r.an if h else r.hn, gf=gf, ga=ga,
                         ol=ol, cl=cl, oo=oo, co=co, ow=(r.c_h if h else r.c_a), pwo=pwo, pwc=pwc,
                         ot=r.o_t, ct=r.c_t, cto=r.c_to, ctu=r.c_tu, ah=cat, ahp=pr, ou=ou, tot=tot))
    return pd.DataFrame(rows)


def summary(T):
    if not len(T):
        return None
    mv = (T.pwc - T.pwo).dropna()
    ld = (T.cl - T.ol).dropna()
    ah = T.ah.dropna()
    ouk = T.ou.dropna()
    return dict(n=len(T), n_mv=len(mv), up=int((mv > 0.01).sum()), down=int((mv < -0.01).sum()), flat=int((mv.abs() <= 0.01).sum()),
                mv_avg=mv.mean() if len(mv) else None, ld_avg=ld.mean() if len(ld) else None,
                n_ah=len(ah), ahW=int(ah.isin(['Κ']).sum()), ahHW=int((ah == '½Κ').sum()), ahP=int((ah == 'Ε').sum()),
                ahHL=int((ah == '½Χ').sum()), ahL=int((ah == 'Χ').sum()), ah_roi=T.ahp.dropna().mean() if T.ahp.notna().any() else None,
                n_ou=len(ouk), over=int(ouk.str.contains('over').sum()), under=int(ouk.str.contains('under').sum()),
                cl_avg=T.cl.mean() if T.cl.notna().any() else None, pwc_avg=T.pwc.mean() if T.pwc.notna().any() else None,
                win=(T.gf > T.ga).mean())


# ---------------- HTML ----------------
CSS = """<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0f1e;font-family:'DM Sans','Segoe UI',sans-serif;color:#e8edf8;padding:2px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin-bottom:10px}
.c{background:#0f1830;border:1px solid #1e2d47;border-radius:10px;padding:8px 10px}
.c .l{font-size:11px;color:#8fa3c8}.c .v{font-size:19px;font-weight:700;font-family:'JetBrains Mono',monospace;margin-top:2px}
.c .s{font-size:11px;color:#6f82a8;margin-top:2px;line-height:1.35}
table{border-collapse:collapse;width:100%;font-size:12.5px}
td{padding:4px 5px;border-bottom:1px solid #16213a;white-space:nowrap}
td.n{font-family:'JetBrains Mono',monospace;text-align:right}
tr.h td{font-size:10.5px;color:#6f82a8;border-bottom:1px solid #2a3a5c;white-space:normal;line-height:1.25;vertical-align:bottom}
.mut{color:#6f82a8}.up{color:#34d17a}.dn{color:#f04f5a}
.pill{display:inline-block;text-align:center;border-radius:4px;font-size:11px;font-weight:700;padding:1px 5px;min-width:26px}
.W{background:#123d2a;color:#34d17a}.D{background:#252f45;color:#b7c3dc}.L{background:#3d1820;color:#f04f5a}
</style><link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">"""


def esc(s):
    return html.escape(str(s if s is not None else ''))


def _ln(v):
    return '—' if v is None or not np.isfinite(v) else (f'{v:+.2f}' if v else '0')


def _o(v):
    return '' if v is None or not np.isfinite(v) else f'{v:.2f}'


def _pc(v):
    return '—' if v is None or not np.isfinite(v) else f'{v * 100:.0f}%'


def cards_html(name, S):
    if not S:
        return CSS + '<div class="c">Κανενα ματς με τιμες για αυτα τα φιλτρα.</div>'
    mv = S['mv_avg']
    c = [('Ματς με τιμες', f"{S['n']}", 'σε ολα: σκορ + κλεισιμο'),
         ('Η αγορα κινηθηκε', f"<span class='up'>{S['up']}</span> / <span class='dn'>{S['down']}</span>",
          f"υπερ / κατα της ομαδας (πιθανοτητα νικης ±1 μοναδα+) · {S['flat']} σταθερα · μεσος ορος {(mv or 0) * 100:+.1f} μοναδες"),
         ('Χαντικαπ κλεισιματος', f"{S['ahW']}-{S['ahHW']}-{S['ahP']}-{S['ahHL']}-{S['ahL']}",
          f"καλυψε-μισο-επιστροφη-μισο-εχασε · ROI στην τιμη κλεισιματος {('%+.0f%%' % (S['ah_roi'] * 100)) if S['ah_roi'] is not None else '—'}"),
         ('Συνολο κλεισιματος', f"{S['over']} / {S['under']}", f"ματς πανω / κατω απο τη γραμμη κλεισιματος (απο {S['n_ou']})")]
    return CSS + '<div class="cards">' + ''.join(
        f"<div class='c'><div class='l'>{a}</div><div class='v'>{b}</div><div class='s'>{d}</div></div>" for a, b, d in c) + '</div>'


def table_html(T):
    o = [CSS, '<table><tr class="h"><td>ημ/νια</td><td>σεζον</td><td>εδρα</td><td>αντιπαλος</td><td class="n">σκορ</td>'
              '<td class="n">χαντικαπ ομαδας<br>πρωτη → κλεισιμο</td><td class="n">αποδοση<br>κλεισιματος</td><td class="n">κινηση<br>χαντικαπ</td>'
              '<td class="n">πιθ. νικης<br>πρωτη → κλεισιμο</td><td class="n">αποτελεσμα<br>χαντικαπ</td>'
              '<td class="n">συνολο<br>πρωτη → κλεισιμο</td><td class="n">συνολο<br>γκολ</td></tr>']
    for r in T.sort_values('date', ascending=False).itertuples():
        res = 'W' if r.gf > r.ga else ('D' if r.gf == r.ga else 'L')
        d = (r.cl - r.ol) if (r.cl is not None and r.ol is not None and np.isfinite(r.cl) and np.isfinite(r.ol)) else None
        mvl = '' if d is None else ('<span class="mut">=</span>' if abs(d) < 1e-9 else
                                    f'<span class="{"up" if d < 0 else "dn"}">{d:+.2f}</span>')
        pm = (r.pwc - r.pwo) if (r.pwc is not None and r.pwo is not None and np.isfinite(r.pwc) and np.isfinite(r.pwo)) else None
        pmt = '' if pm is None else f' <span class="{"up" if pm > 0.01 else ("dn" if pm < -0.01 else "mut")}">({pm * 100:+.0f})</span>'
        ahc = {'Κ': 'W', '½Κ': 'W', 'Ε': 'D', '½Χ': 'L', 'Χ': 'L'}.get(r.ah, 'D')
        ah_t = {'Κ': 'καλυψε', '½Κ': '½ καλυψε', 'Ε': 'επιστρ.', '½Χ': '½ εχασε', 'Χ': 'εχασε'}.get(r.ah, '—')
        tt = f"{_o(r.ot) or '—'} → {_o(r.ct) or '—'}"
        ou = r.ou if isinstance(r.ou, str) else ''
        ouc = 'W' if 'over' in ou else ('L' if 'under' in ou else 'D')
        dd = datetime.date.fromisoformat(r.date).strftime('%d/%m/%y')
        o.append(f'<tr><td class="mut">{dd}</td><td class="mut">{SEA_LBL.get(r.sea, r.sea)}</td><td class="mut">{"εντ" if r.home else "εκτ"}</td>'
                 f'<td>{esc(r.opp)}</td><td class="n"><span class="pill {res}">{r.gf}-{r.ga}</span></td>'
                 f'<td class="n">{_ln(r.ol)} → <b>{_ln(r.cl)}</b></td><td class="n mut">{_o(r.co)}</td><td class="n">{mvl}</td>'
                 f'<td class="n">{_pc(r.pwo)} → <b>{_pc(r.pwc)}</b>{pmt}</td>'
                 f'<td class="n"><span class="pill {ahc}">{ah_t}</span></td>'
                 f'<td class="n">{tt}</td><td class="n"><span class="pill {ouc}">{r.tot}{" " + ou if ou else ""}</span></td></tr>')
    o.append('</table>')
    return ''.join(o)


def table_height(T):
    return 70 + 31 * len(T)


def trend_fig(T, name):
    """Χαντικαπ της ομαδας (πρωτη τιμη και κλεισιμο) ανα ματς: πώς τη βαθμολογει η αγορα με τον καιρο."""
    import plotly.graph_objects as go
    X = T.sort_values('date')
    fig = go.Figure()
    for hm, sym, nm in ((True, 'circle', 'εντος'), (False, 'diamond', 'εκτος')):
        Y = X[X.home == hm]
        fig.add_trace(go.Scatter(x=Y.date, y=Y.cl, mode='markers', name=f'κλεισιμο ({nm})', marker=dict(symbol=sym, size=8, color='#7ea2ff'),
                                 text=[f'{o} {gf}-{ga}' for o, gf, ga in zip(Y.opp, Y.gf, Y.ga)],
                                 hovertemplate='%{x}<br>%{text}<br>χαντικαπ κλεισιματος %{y:+.2f}<extra></extra>'))
    fig.add_trace(go.Scatter(x=X.date, y=X.ol, mode='markers', name='πρωτη τιμη', marker=dict(symbol='circle-open', size=7, color='#8fa3c8'),
                             hovertemplate='%{x}<br>χαντικαπ πρωτης τιμης %{y:+.2f}<extra></extra>'))
    roll = X.cl.rolling(6, min_periods=3).mean()
    fig.add_trace(go.Scatter(x=X.date, y=roll, mode='lines', name='μεσος ορος 6 ματς (κλεισιμο)', line=dict(color='#f5a524', width=2)))
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor='#0a0f1e', plot_bgcolor='#0a0f1e',
                      font=dict(color='#b7c3dc', size=11), legend=dict(orientation='h', y=1.12),
                      yaxis=dict(title='χαντικαπ ομαδας (πιο αρνητικο = πιο φαβορι)', autorange='reversed', gridcolor='#16213a', zeroline=True, zerolinecolor='#2a3a5c'),
                      xaxis=dict(gridcolor='#16213a'))
    return fig
