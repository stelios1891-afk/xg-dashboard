"""lines_common.py — Κοινη μηχανη για τα Match Odds panes (σκαλες AH/O-U, fair+γκανιοτα).

Χρησιμοποιειται απο τα ΕΓΧΩΡΙΑ cards (cards.py)· το europe_view.py εχει προς το παρον
δικο του αντιγραφο (ιδια μαθηματικα + ευρωπαικο draw scale) — cleanup αργοτερα.
Standalone: εξαρταται μονο απο picks (gd_dist_dom/score_matrix_dom για τα εγχωρια απο 28/9· gd_dist/DRAW_BOOST για Ευρωπη).
"""
import math

import picks

_LT_CELL = 'display:inline-block;text-align:center;font-family:monospace;font-size:10px;'


def match_dist(xgh, xga, draw_scale=1.0):
    """Κατανομη goal difference· draw_scale 1.0 = ΕΓΧΩΡΙΑ (κανονικο Dixon-Coles, 28/9/2026)· αλλιως gd_dist × scale (Ευρωπη)."""
    if draw_scale == 1.0:
        return picks.gd_dist_dom(max(xgh, 0.05), max(xga, 0.05))
    dist = picks.gd_dist(max(xgh, 0.05), max(xga, 0.05))
    px = dist.get(0, 0.0)
    if px <= 0 or px >= 1:
        return dist
    k = (1.0 - draw_scale * px) / (1.0 - px)
    return {g: (p * draw_scale if g == 0 else p * k) for g, p in dist.items()}


def _mat(xgh, xga, dom=True):
    """Πινακας σκορ: ΕΓΧΩΡΙΑ = κανονικο Dixon-Coles (28/9/2026)· dom=False = Poisson × DRAW_BOOST διαγωνιου (Ευρωπη)."""
    lh, la = max(xgh, 0.05), max(xga, 0.05)
    if dom:
        return picks.score_matrix_dom(lh, la)
    F = [math.factorial(i) for i in range(13)]
    ph = [math.exp(-lh) * lh ** i / F[i] for i in range(13)]
    pa = [math.exp(-la) * la ** j / F[j] for j in range(13)]
    return [[ph[i] * pa[j] * (picks.DRAW_BOOST if i == j else 1.0) for j in range(13)] for i in range(13)]


def tot_dist(xgh, xga, dom=True):
    """Κατανομη ΣΥΝΟΛΟΥ γκολ (ιδιος πυρηνας με την κατανομη διαφορας)."""
    Pm = _mat(xgh, xga, dom)
    tot = {}
    s = 0.0
    for i in range(13):
        for j in range(13):
            p = Pm[i][j]
            tot[i + j] = tot.get(i + j, 0.0) + p
            s += p
    return {t: p / s for t, p in tot.items()}


def cover_q(dist, side, line):
    """Quarter-aware cover (x.25/x.75 σπασμενα σε 2 μισες γραμμες — ΟΧΙ το picks.p_cover)."""
    parts = [line] if (line * 4) % 2 == 0 else [line - 0.25, line + 0.25]
    pw = pp = 0.0
    for L in parts:
        for k, p in dist.items():
            m = (k if side == 1 else -k) + L
            if m > 0.01:
                pw += p / len(parts)
            elif abs(m) <= 0.01:
                pp += p / len(parts)
    return pw, pp


def fair_pair(dist, line):
    out = []
    for side, ln in ((1, line), (-1, -line)):
        pw, pp = cover_q(dist, side, ln)
        if pw <= 0:
            return None
        out.append(1.0 + (1.0 - pw - pp) / pw)
    return out


def ah_probs(dist, line):
    """((pw, pp) γηπεδουχου, (pw, pp) φιλοξενουμενου) στη γραμμη του γηπεδουχου — σωστα τεταρτα (cover_q)."""
    return cover_q(dist, 1, line), cover_q(dist, -1, -line)


def ou_probs(tot, line):
    """((p over, push), (p under, push)) — σωστα τεταρτα."""
    po, pu = p_over(tot, line)
    push = max(1.0 - po - pu, 0.0)
    return (po, push), (pu, push)


def p_over(tot, line):
    parts = [line] if (line * 4) % 2 == 0 else [line - 0.25, line + 0.25]
    po = pu = 0.0
    for L in parts:
        for t, p in tot.items():
            if t > L + 0.01:
                po += p / len(parts)
            elif t < L - 0.01:
                pu += p / len(parts)
    return po, pu


def fair_ou(tot, line):
    po, pu = p_over(tot, line)
    if po <= 0 or pu <= 0:
        return None
    push = max(1.0 - po - pu, 0.0)
    return (1.0 + (1.0 - po - push) / po, 1.0 + (1.0 - pu - push) / pu)


def btts_probs(xgh, xga, dom=True):
    """P(σκοραρουν και οι δυο) / P(οχι) — ιδιος πυρηνας με tot_dist (εγχωρια: Dixon-Coles· dom=False: Poisson × draw boost)."""
    Pm = _mat(xgh, xga, dom)
    s = yes = 0.0
    for i in range(13):
        for j in range(13):
            p = Pm[i][j]
            s += p
            if i >= 1 and j >= 1:
                yes += p
    py = yes / s
    return py, 1.0 - py


def btts_html(xgh, xga, mk, s_fallback=1.025, dom=True):
    """Μια γραμμη BTTS Ναι/Οχι: μοντελο (με γκανιοτα αγορας) vs αγορα (17/9 Στελιος). dom=False για Ευρωπη (28/9)."""
    py, pn = btts_probs(xgh, xga, dom)
    by, bn = mk.get('by'), mk.get('bn')
    S = overround((by, bn)) if by and bn else None
    fp = vig((1.0 / py, 1.0 / pn), S or s_fallback) if 0 < py < 1 else None
    fp_s = f'{fp[0]:.2f}/{fp[1]:.2f}' if fp else '—'
    mo_s = f'{by:.2f}/{bn:.2f}' if by and bn else '—'
    head = (f'<div style="display:flex;gap:7px">'
            f'<span style="{_LT_CELL}width:42px;font-size:8px;color:#5a6b8c">ΝΑΙ/ΟΧΙ</span>'
            f'<span style="{_LT_CELL}width:76px;font-size:8px;color:#5a6b8c">ΜΟΝΤ</span>'
            f'<span style="{_LT_CELL}width:76px;font-size:8px;color:#5a6b8c">ΑΓΟΡ</span></div>')
    row = (f'<div style="display:flex;gap:7px;align-items:baseline">'
           f'<span style="{_LT_CELL}width:42px;color:#e8edf8;font-weight:700">G/G</span>'
           f'<span style="{_LT_CELL}width:76px;color:#7ea2ff">{fp_s}</span>'
           f'<span style="{_LT_CELL}width:76px;color:#8fa3c8">{mo_s}</span></div>')
    return (f'<div style="display:flex;flex-direction:column;gap:4px">'
            f'<div style="font-size:9px;color:#6b7fa3;letter-spacing:1.5px;text-align:center">BTTS</div>'
            f'{head}{row}</div>')


def model_ah_line(dist):
    best, bd = 0.0, 9e9
    for q in range(-16, 17):
        ln = q / 4.0
        pw, pp = cover_q(dist, 1, ln)
        pl = 1.0 - pw - pp
        if pw > 0 and abs(pw - pl) < bd:
            bd, best = abs(pw - pl), ln
    return best


def model_ou_line(tot):
    best, bd = 2.5, 9e9
    for q in range(4, 25):
        ln = q / 4.0
        po, pu = p_over(tot, ln)
        if po > 0 and pu > 0 and abs(po - pu) < bd:
            bd, best = abs(po - pu), ln
    return best


def overround(pair):
    try:
        return 1.0 / pair[0] + 1.0 / pair[1]
    except (TypeError, ZeroDivisionError, IndexError):
        return None


def vig(fair, S):
    """Φορεσε γκανιοτα S στο fair ζευγος (ισομερης): Σ(1/o') = S."""
    if not fair or not S:
        return fair
    return [o / S for o in fair]


def pick_rows(ladder, center, extra, span=1.01, cap=7):
    lines = [r[0] for r in ladder]
    keep = [ln for ln in lines if center is None or abs(ln - center) <= span]
    if len(keep) > cap:
        keep = sorted(keep, key=lambda x: abs(x - (center or 0)))[:cap]
    if extra is not None and extra not in keep:
        keep.append(extra)
    have = {r[0]: (r[1], r[2]) for r in ladder}
    return [(ln, have.get(ln)) for ln in sorted(keep)]


def edge_cell(e, mark=False):
    """19/10/2026 (Στελιος «βαλε τα edges διπλα στις τιμες, οπως στο μπασκετ»): ≥10% πρασινο εντονο, >0 ανοιχτο, ≤0 γκρι.
    mark=True (9/12): μικρο «α» = στο νουμερο εχει μπει η αγκυρα αγορας."""
    if e is None:
        return '<span style="color:#5a6b8c">—</span>'
    c = '#35d07f' if e >= 0.10 else ('#b8c4dc' if e > 0 else '#5a6b8c')
    w = '700' if e >= 0.10 else '400'
    a = '<sup style="color:#f5b731;font-size:7px;font-weight:700">α</sup>' if mark else ''
    return f'<span style="color:{c};font-weight:{w}">{e * 100:+.0f}%</span>{a}'


_ANC = {'mt': -1}


def _anchor_mod():
    """core7_anchor με φρεσκες διορθωσεις: το module τις κρατα στη μνημη· εδω ξαναδιαβαζονται οταν αλλαξει το αρχειο (1×/μερα)."""
    import os
    import core7_anchor
    try:
        mt = os.path.getmtime(core7_anchor.OUT_F)
    except OSError:
        mt = None
    if mt != _ANC['mt']:
        core7_anchor._OFF = None
        _ANC['mt'] = mt
    return core7_anchor


def engine_edges(eng, xgh, xga, ln, mo):
    """9/12/2026 (Στελιος «ναι αλλαξε το»): edge χαντικαπ ΟΠΩΣ Η ΜΗΧΑΝΗ ΤΩΝ PICKS (toa_live), οχι του σκετου μοντελου.
    eng = dict(lg, hid, aid, md) · ln = γραμμη γηπεδουχου · mo = (τιμη γηπ, τιμη φιλοξ) → (edge γηπ, edge φιλοξ, αγκυρα γηπ, αγκυρα φιλοξ) ή None.
      αουτσαιντερ (παιρνει ≥ +0.5): picks.evaluate_bet — p_cover (τεταρτα οπως τα picks) + core7_anchor.apply (απο 15η, μονο +0.5/+0.75)
      φαβορι (δινει ≥ 0.5):         picks.evaluate_fav — σωστα τεταρτα + core7_anchor.apply_fav (απο 15η, ολες οι γραμμες, βαρος 0.7)
      γραμμες 0 / ±0.25:            δεν υπαρχει κανονας picks → σκετο μοντελο, σωστα τεταρτα (οπως πριν)."""
    if not eng or not mo or eng.get('md') is None:
        return None
    try:
        ca = _anchor_mod()
        lg, H, A, md = eng['lg'], eng['hid'], eng['aid'], int(eng['md'])
        out, marks = [], []
        for side, ud, o in ((1, ln, mo[0]), (-1, -ln, mo[1])):
            xh, xa, info = xgh, xga, None
            if ud >= picks.MIN_LINE:
                xh, xa, info = ca.apply(lg, H, A, xgh, xga, ln, md)
                pw, pp = picks.p_cover(picks.gd_dist_dom(max(xh, 0.05), max(xa, 0.05)), side, ud)
            else:
                if ud <= -picks.MIN_LINE:
                    xh, xa, info = ca.apply_fav(lg, H, A, xgh, xga, md)
                pw, pp = cover_q(picks.gd_dist_dom(max(xh, 0.05), max(xa, 0.05)), side, ud)
            out.append(pw * (o - 1.0) * (1.0 - picks.MARGIN) - (1.0 - pw - pp))
            marks.append(bool(info and abs(info.get('shift') or 0.0) >= 0.005))
        return out[0], out[1], marks[0], marks[1]
    except Exception:
        return None


_TOT = {'mt': None, 'd': {}}


def totals_engine(eng):
    """14/12/2026 (Στελιος: «να περασουμε και στα projections τις τιμες των συνολων με την αγκυρα»): κατανομη συνολου γκολ ΟΠΩΣ Η ΜΗΧΑΝΗ ΤΩΝ
    ΠΡΩΙΜΩΝ ΣΥΝΟΛΩΝ (core7_totals_shadow: μειγμα xG/γκολ 80/20 + αγκυρα αγορας ανα ομαδα, απο την 8η αγωνιστικη) για επερχομενο εγχωριο ματς.
    eng = dict(lg, hid, aid, md) → (κατανομη, εχει_αγκυρα) ή None (πριν την 8η / χωρις εγγραφη → μενει το ζευγος του dashboard οπως πριν).
    Τεστ 14/12 (15η+, 2223-2526, 5+ μερες): ΧΩΡΙΣ αγκυρα −4.7% (201 επιλογες/σεζον, 0/4 σε ακριβεια) · ΜΕ αγκυρα +16.1% (42/σεζον, 4/4)."""
    if not eng:
        return None
    try:
        import os, json
        import core7_totals_shadow as cts
        try:
            mt = os.path.getmtime(cts.ENG_F)
        except OSError:
            mt = None
        if mt != _TOT['mt']:
            _TOT['mt'] = mt
            try:
                with open(cts.ENG_F, encoding='utf-8') as fh:
                    _TOT['d'] = json.load(fh)
            except Exception:
                _TOT['d'] = {}
        r = _TOT['d'].get(f"{eng['hid']}_{eng['aid']}")
        if not r:
            return None
        T = r['T'] + r['oh'] + r['oa']
        return tot_dist(max((T + r['s']) / 2, 0.05), max((T - r['s']) / 2, 0.05)), abs(r['oh'] + r['oa']) >= 0.005
    except Exception:
        return None


def side_edges(probs, mo):
    """probs = ((pw, pp) πλευρα 1, (pw, pp) πλευρα 2) · mo = τιμες αγορας → (edge1, edge2), ιδιος τυπος με τον scanner."""
    if not probs or not mo:
        return None, None
    try:
        # ιδιος τυπος με τον scanner (euro_shadow_scan.edge_of): κερδη × (1 − MARGIN) — ιδια νουμερα με το Value Picks
        return tuple(pw * (o - 1.0) * (1.0 - picks.MARGIN) - (1.0 - pw - pp) for (pw, pp), o in zip(probs, mo))
    except (TypeError, ValueError):
        return None, None


def ladder_html(title, rows, fair_fn, main_ln, model_ln, signed, s_fallback=None, probs_fn=None, edge_fn=None):
    """edge_fn(ln, mo) → (e1, e2, αγκυρα1, αγκυρα2) ή None (9/12: edge της μηχανης των picks)· None → edge σκετου μοντελου (probs_fn)."""
    body = ''
    for ln, mo in rows:
        fp = vig(fair_fn(ln), overround(mo) or s_fallback or 1.025)
        tag = '●' if main_ln is not None and abs(ln - main_ln) < 0.01 else \
              ('◆' if abs(ln - model_ln) < 0.01 else '')
        tagc = '#f5b731' if tag == '●' else '#7ea2ff'
        lnc = tagc if tag else '#e8edf8'
        ln_s = f'{ln:+.2f}' if signed else f'{ln:.2f}'
        fp_s = f'{fp[0]:.2f}/{fp[1]:.2f}' if fp else '—'
        mo_s = f'{mo[0]:.2f}/{mo[1]:.2f}' if mo else '—'
        e1, e2 = side_edges(probs_fn(ln), mo) if probs_fn else (None, None)
        a1 = a2 = False
        ee = edge_fn(ln, mo) if edge_fn else None
        if ee:
            e1, e2, a1, a2 = ee
        body += (f'<div style="display:flex;gap:7px;align-items:baseline">'
                 f'<span style="{_LT_CELL}width:10px;color:{tagc};font-size:8px">{tag}</span>'
                 f'<span style="{_LT_CELL}width:42px;color:{lnc};font-weight:700">{ln_s}</span>'
                 f'<span style="{_LT_CELL}width:76px;color:#7ea2ff">{fp_s}</span>'
                 f'<span style="{_LT_CELL}width:76px;color:#8fa3c8">{mo_s}</span>'
                 + (f'<span style="{_LT_CELL}width:84px">{edge_cell(e1, a1)} / {edge_cell(e2, a2)}</span>' if probs_fn else '') + '</div>')
    head = (f'<div style="display:flex;gap:7px">'
            f'<span style="{_LT_CELL}width:10px"></span>'
            f'<span style="{_LT_CELL}width:42px;font-size:8px;color:#5a6b8c">ΓΡΑΜΜΗ</span>'
            f'<span style="{_LT_CELL}width:76px;font-size:8px;color:#5a6b8c">ΜΟΝΤ</span>'
            f'<span style="{_LT_CELL}width:76px;font-size:8px;color:#5a6b8c">ΑΓΟΡ</span>'
            + (f'<span style="{_LT_CELL}width:84px;font-size:8px;color:#5a6b8c">EDGE</span>' if probs_fn else '') + '</div>')
    return (f'<div style="display:flex;flex-direction:column;gap:4px">'
            f'<div style="font-size:9px;color:#6b7fa3;letter-spacing:1.5px;text-align:center">{title}</div>'
            f'{head}{body}</div>')


def odds_pane(xgh, xga, mk, draw_scale=1.0, ou_pair=None, eng=None):
    """Το κουτι Match Odds: σκαλες AH & O/U, μοντελο (με γκανιοτα αγορας) vs αγορα.
    ou_pair: προαιρετικο (xgh, xga) ΜΟΝΟ για τα γκολ — π.χ. συνθεση αποσυμπιεσης
    φαβορι εγχωρια (10/9: το μονο 4/4 στο Brier) η W2 ευρωπαικα. Το 1Χ2/ΑΗ ανεγγιχτο.
    eng (9/12): dict(lg, hid, aid, md) επερχομενου εγχωριου ματς → η στηλη EDGE του ασιατικου = μηχανη των picks (engine_edges)."""
    mk = mk or {}
    dist = match_dist(xgh, xga, draw_scale)
    tot = tot_dist(*ou_pair) if ou_pair else tot_dist(xgh, xga)
    te = totals_engine(eng) if draw_scale == 1.0 else None       # 14/12: εγχωρια επερχομενα απο την 8η → πινακας ΓΚΟΛ = μηχανη συνολων (80/20 + αγκυρα)
    if te:
        tot = te[0]
    ml_ah = model_ah_line(dist)
    ml_ou = model_ou_line(tot)
    ah_lad = mk.get('ah') or ([[mk['line'], mk['oh'], mk['oa']]] if mk.get('line') is not None else [])
    ou_lad = mk.get('ou') or ([[mk['tl'], mk['to'], mk['tu']]] if mk.get('tl') is not None else [])
    main_ah = mk.get('line'); main_ou = mk.get('tl')
    rows_ah = pick_rows(ah_lad, main_ah if main_ah is not None else ml_ah, ml_ah)
    rows_ou = pick_rows(ou_lad, main_ou if main_ou is not None else ml_ou, ml_ou)
    s_ah = overround((mk.get('oh'), mk.get('oa'))) if mk.get('oh') else None
    s_ou = overround((mk.get('to'), mk.get('tu'))) if mk.get('to') else None
    use_eng = bool(eng and eng.get('md') is not None and draw_scale == 1.0)
    t1 = ladder_html('ΑΣΙΑΤΙΚΟ (γηπ/φιλοξ)', rows_ah, lambda ln: fair_pair(dist, ln),
                     main_ah, ml_ah, True, s_ah, probs_fn=lambda ln: ah_probs(dist, ln),
                     edge_fn=(lambda ln, mo: engine_edges(eng, xgh, xga, ln, mo)) if use_eng else None)
    t2 = ladder_html('ΓΚΟΛ (over/under)', rows_ou, lambda ln: fair_ou(tot, ln),
                     main_ou, ml_ou, False, s_ou, probs_fn=lambda ln: ou_probs(tot, ln),
                     edge_fn=(lambda ln, mo: side_edges(ou_probs(tot, ln), mo) + (te[1], te[1])) if te else None)
    # BTTS (17/9): ιδιο ζευγος xg με τα γκολ (αποσυμπιεση οπου ισχυει), αγορα by/bn
    t3 = btts_html(*(ou_pair or (xgh, xga)), mk)
    ou_note = '' if te else (' &nbsp;·&nbsp; γκολ: συνθεση αποσυμπιεσης (φαβορι)' if ou_pair else '')
    leg = ('<div style="font-size:8px;color:#5a6b8c;text-align:center;padding-top:5px">'
           '<span style="color:#f5b731">●</span> κυρια γραμμη αγορας &nbsp; '
           '<span style="color:#7ea2ff">◆</span> γραμμη μοντελου (ισορροπια) &nbsp;·&nbsp; '
           f'μοντ = τιμη μοντελου ΜΕ τη γκανιοτα της αγορας (αμεσα συγκρισιμη) · edge = μοντελο vs τιμη αγορας (γηπ/φιλ · over/under){ou_note}</div>')
    if use_eng:
        leg += ('<div style="font-size:8px;color:#5a6b8c;text-align:center;padding-top:3px">'
                'edge ασιατικου = οπως το μετρα η μηχανη των picks (pick: edge απο +10% ΚΑΙ τιμη 1.70–2.10, γραμμη απο ±0.5) — μπορει να διαφερει απο τη στηλη ΜΟΝΤ, που ειναι το σκετο μοντελο &nbsp;·&nbsp; '
                '<span style="color:#f5b731;font-weight:700">α</span> = με αγκυρα αγορας (απο τη 15η αγωνιστικη: αουτσαιντερ +0.5/+0.75, φαβορι ολες οι γραμμες)</div>')
    if te:
        leg += ('<div style="font-size:8px;color:#5a6b8c;text-align:center;padding-top:3px">'
                'γκολ = μηχανη πρωιμων συνολων: μειγμα xG/γκολ 80/20 + αγκυρα αγορας ανα ομαδα (απο την 8η αγωνιστικη) · '
                'pick μονο απο τη 15η, 5+ μερες πριν, με ανεβασμενο οριο Pinnacle, edge απο +10% στην κυρια γραμμη · '
                '<span style="color:#f5b731;font-weight:700">α</span> = με αγκυρα · BTTS: οπως πριν</div>')
    return (f'<div style="display:flex;gap:34px;justify-content:center;flex-wrap:wrap;'
            f'padding:9px 0 4px">{t1}{t2}{t3}</div>{leg}')


TABS_CSS = """
<style>
.tabs2{display:flex;border-top:1px solid #1e2d47;}
.tbtn{flex:1;background:none;border:none;cursor:pointer;padding:5px;font-size:9px;color:#6b7fa3;
      letter-spacing:1px;text-transform:uppercase;font-family:'DM Sans',sans-serif;transition:all .12s;}
.tbtn:hover{color:#cdd8ee;background:#131c31;}
.tbtn.on{color:#e8edf8;background:#16203a;font-weight:600;}
.tbtn+.tbtn{border-left:1px solid #1e2d47;}
.pane{border-top:1px solid #16203a;}
</style>
<script>
function tg(mid, which, btn){
  var other = (which === 'od') ? 'su' : 'od';
  var me = document.getElementById(which + '_' + mid);
  var ot = document.getElementById(other + '_' + mid);
  var open = me.hidden;
  me.hidden = !open;
  if (ot) ot.hidden = true;
  var row = btn.parentElement;
  Array.prototype.forEach.call(row.children, function(b){ b.classList.remove('on'); });
  if (open) btn.classList.add('on');
}
</script>
"""
