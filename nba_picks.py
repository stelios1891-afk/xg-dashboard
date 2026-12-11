# -*- coding: utf-8 -*-
"""nba_picks.py — VALUE PICKS NBA (6/10/2026, Στελιος «φτιαξε τη μηχανη»). Αντιγραφο του nba_picks (ιδιο ημερολογιο/κατασταση/μηνυματα) με αρχεια nba_*.
ΚΑΝΟΝΕΣ (nba_more_tests, καθαρο τεστ 2021-26): edge ≥8% · ΜΟΝΟ αν ηταν pick ΚΑΙ στην πρωτη γραμμη που ειδαμε (τα «αργα» picks: συνολα −15.8% 0/5)
· χαντικαπ ΟΧΙ απο τον 76ο αγωνα (21/10: ηταν 71· t27 LOSO) και στους 71-75 οχι pick υπερ ομαδας χωρις κινητρο κοντρα σε ομαδα με κινητρο. 19/10/2026: ΧΑΝΤΙΚΑΠ LIVE (Telegram) · ΣΥΝΟΛΑ ΚΡΥΦΑ: υπολογιζονται και γραφονται ΜΟΝΟ
στο nba_totals_log.jsonl για αναλυση — οχι ημερολογιο, οχι dashboard, οχι Telegram.
19/10/2026 (Στελιος «περνα το live»): οι απουσιες (ESPN Out) μπαινουν πλεον ΣΤΗΝ ΠΡΟΒΛΕΨΗ (nba_absence.py, nba_odds_scan) → το παλιο φιλτρο
«χωρις pick αν η πλευρα μας εχει νεα απουσια ≥30′» ΑΦΑΙΡΕΘΗΚΕ (το τεστ του ηταν look-ahead· η ESPN δινει μονο Out/Day-To-Day, οχι Doubtful).
ΣΚΙΩΔΗΣ «κοντρα στις ομαδες των πλει-οφ» (20/10, μονο καταγραφη → nba_shadow_po.jsonl): ομαδα με ≥8 νικες πλει-οφ περσι, αγων ≤15 → η αλλη πλευρα στην πρωτη γραμμη.
ΣΚΙΩΔΗΣ κανονας συνολων (μονο καταγραφη → nba_shadow_def.jsonl): ≤45′ πριν το τζαμπολ, ξαφνικες απουσιες με υπολοιπο ≥3 → «Over» στη γραμμη της στιγμης.
STEAM (19/10, ΔΟΚΙΜΑΣΤΙΚΟ live ¼ μοναδας + καταγραφη → nba_steam_log.jsonl): δικαιη τιμη χαντικαπ Pinnacle κινηθηκε ≥3 π. σε 60′ → πλευρα
της κινησης + φωτογραφια απουσιων · Telegram «🧪 STEAM» · ΕΚΤΟΣ ημερολογιου χαντικαπ (nba_clv_bets).
Κανονας και σ: απο nba_engine_test (βλ. HC_MIN και sigma_margin στο nba_projections.json)."""
import os, sys, json, datetime as dt
sys.stdout.reconfigure(encoding='utf-8')
from el_picks import cover
ROOT = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(ROOT, n)
HC_MIN, ODDS_DELTA = 0.08, 0.05
HC_MIN_JF = 0.12                    # 21/10/2026 (Στελιος «περνα το 1, κρατα 8% για ολη τη σεζον»): ΙΑΝ-ΦΕΒ κατωφλι χαντικαπ 12% (t30 Τ9: LOSO Α +25.5μ 4/5,
                                    #   Β +16.3μ 5/5· Ιαν-Φεβ +0.6 → +6.1% στο ανοιγμα· ζωνη 8-10% αρνητικη, Φεβ −20%)· οι αλλοι μηνες 8%
def hc_min(g):
    """κατωφλι χαντικαπ για το ματς: 12% Ιανουαριο-Φεβρουαριο (ημερομηνια ΗΠΑ), αλλιως 8%"""
    try:
        u = str((g or {}).get('utc') or (g or {}).get('when') or '')
        mon = (dt.datetime.fromisoformat(u.replace('Z', '+00:00')[:19]) - dt.timedelta(hours=5)).month if u else 0
    except Exception: mon = 0
    return HC_MIN_JF if mon in (1, 2) else HC_MIN
PAPER_HCAP = False  # 19/10: ΧΑΝΤΙΚΑΠ LIVE (Στελιος «τα χαντικαπς τα θελουμε live») — ανοιγμα +7.1% Οκτ-Δεκ (B2B+απουσιες), αγων 1-10 το δυνατοτερο
PAPER_TOT = False   # 25/10/2026 (Στελιος «να περνανε κανονικα τα πικς για τα ματς των 27/10»): ΣΥΝΟΛΑ LIVE με τη νεα μηχανη (t91) — ηταν ΚΑΤΑΓΡΑΦΗ απο 19/10
TOT_LIVE_FROM = '2026-10-26T22:00'  # ματς με τζαμπολ απο εδω (UTC) = απο 27/10 ωρα Ελλαδας· τα προηγουμενα μενουν μονο στο κρυφο TOT_LOG
TOT_LOG = 'nba_totals_log.jsonl'    # 19/10 (Στελιος «τα συνολα τα κραταμε, τα αναλυουμε, χωρις να εμφανιζονται»): ΚΡΥΦΟ αρχειο, εκτος ημερολογιου/οθονης/Telegram
def _is_tot_msg(t):                 # μηνυματα κατασταστασης (bk_pick_status.track) που αφορουν συνολα → οχι Telegram
    ls = t.split('\n'); return len(ls) > 1 and ls[1].replace('μπηκε: ', '').startswith(('Over ', 'Under '))
LATE_GP = 75                        # 21/10/2026 (Στελιος «περνα τα πικς μεχρι και τον 75ο»): t27 Τ1 LOSO οριου → 76 (+28/+31/+36μ vs 71)· αγωνας = μικροτερος των 2 ομαδων (+1)
MOTIV_FROM = 71                     # 21/10/2026 (Στελιος «κοψε τα μπετς υπερ ομαδων χωρις κινητρο»): αγωνες 71-75 → οχι pick ΥΠΕΡ ομαδας χωρις κινητρο
MOTIV_LOG = 'nba_motiv_skip.jsonl'  #   (κλειδωμενη / μαθ. εκτος play-in / 5 χειροτερες / πρακτικα εκτος) ΚΟΝΤΡΑ σε ομαδα με κινητρο (μαχη θεσης 1-6 ή play-in)· t24c/t27 Τ4
EAST = set('ATL BOS BRK CHO CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS'.split())
NOMOT, MOT = ('ΚΛΕΙΔΩΜΕΝΗ', 'ΑΔΙΑΦΟΡΗ', 'TANKING', 'ΠΡΑΚΤΙΚΑ ΕΚΤΟΣ'), ('ΜΑΧΗ ΘΕΣΗΣ 1-6', 'ΜΑΧΗ PLAY-IN')

STALE_LOG = 'nba_stale_skip.jsonl'  # 29/10/2026 (Στελιος «περνα και τα 2»): picks που ΚΟΠΗΚΑΝ γιατι μια ομαδα ειχε ματς που δεν ειχε περασει στις δυναμεις
STALE_WIN_H = 48                    #   (Πελικανς–Κινγκς Over 237.5: βγηκε 04:56 με +11%, μετα την ανανεωση −12%· 13/62 picks ως 29/10, CLV +1.2% vs +7.2%)
def started_days(proj, now):
    """{ομαδα: {ημερες ΗΠΑ}} — ματς κανονικης περιοδου που ΞΕΚΙΝΗΣΑΝ τις τελευταιες 48ω (προγραμμα Pinnacle + ESPN)."""
    from nba_espn import us_date
    started = {}
    for g in proj.get('games', []):
        try: ko = dt.datetime.fromisoformat(str(g['utc']).replace('Z', '+00:00'))
        except Exception: continue
        if now - dt.timedelta(hours=STALE_WIN_H) <= ko <= now:
            d = us_date(str(g['utc']))
            for t in (g.get('hcode'), g.get('acode')):
                if t: started.setdefault(t, set()).add(d)
    for g in _load(F('nba_espn_games.json'), {}).values():
        if g.get('stype') != 2: continue
        try: ko = dt.datetime.fromisoformat(str(g['utc']).replace('Z', '+00:00'))
        except Exception: continue
        if now - dt.timedelta(hours=STALE_WIN_H) <= ko <= now:
            for t in (g.get('home'), g.get('away')):
                if t: started.setdefault(t, set()).add(g['date'])
    return started

def stale_of(g, started, last):
    """{ομαδα: [ημερες]} του ματς g με ματς που ξεκινησε ΜΕΤΑ την τελευταια μερα των δυναμεων που εφτιαξαν ΑΥΤΗ την προβλεψη
    (rl_h/rl_a απο το nba_odds_scan· αν λειπουν → nba_state.json)."""
    out = {}
    for t, rl in ((g.get('hcode'), g.get('rl_h')), (g.get('acode'), g.get('rl_a'))):
        if not t: continue
        rl = str(rl if rl is not None else last.get(t, ''))
        d = sorted(x for x in started.get(t, ()) if x > rl)
        if d: out[t] = d
    return out

def stale_filter(picks, proj, now):
    """→ (picks χωρις τα ματς με «παλιες» δυναμεις, κωδικοι αυτων των ματς)· καθε κομμενο pick γραφεται ΜΙΑ φορα στο STALE_LOG."""
    started = started_days(proj, now)
    if not started: return picks, set()
    last = _load(F('nba_state.json'), {}).get('last', {})
    G_ = {str(g['code']): g for g in proj.get('games', [])}
    SG = {c: stale_of(g, started, last) for c, g in G_.items() if not g.get('played')}
    SG = {c: v for c, v in SG.items() if v}
    codes = set(SG)
    keep = [p for p in picks if str(p['code']) not in codes]; cut = [p for p in picks if str(p['code']) in codes]
    if cut:
        done = set()
        if os.path.exists(F(STALE_LOG)):
            for ln in open(F(STALE_LOG), encoding='utf-8'):
                try: r_ = json.loads(ln); done.add(r_['k'])
                except Exception: pass
        with open(F(STALE_LOG), 'a', encoding='utf-8') as fh:
            for p in cut:
                k = f"{p['code']}|{p['mkt']}|{p.get('bet') or p.get('side')}"
                if k in done: continue
                done.add(k); g = G_[str(p['code'])]
                fh.write(json.dumps(dict(k=k, t=now.isoformat(timespec='minutes'), code=p['code'], home=p['home'], away=p['away'], when=p['when'], mkt=p['mkt'],
                                         side=p.get('side'), bet=p.get('bet'), hcap=p['hcap'], odds=p['odds'], edge=p['edge'],
                                         model=(g.get('total') if p['mkt'] == 'total' else g.get('margin')),
                                         stale=SG[str(p['code'])]), ensure_ascii=False) + '\n')
    for c in sorted(codes):
        g = G_[c]; print(f"NBA: {g.get('home', c)} – {g.get('away', '')}: ΧΩΡΙΣ picks ως την ανανεωση δυναμεων (" + ', '.join(f"{t} ματς {'/'.join(d)}" for t, d in SG[c].items()) + ')')
    return keep, codes

def gnum(g):
    """αριθμος αγωνα οπως στα τεστ: μικροτερος των δυο ομαδων + 1"""
    return min(int(g.get('gp_h') or 0), int(g.get('gp_a') or 0)) + 1

def motiv_groups():
    """{ομαδα: γκρουπ κινητρου} απο τη βαθμολογια της κανονικης περιοδου ΤΩΡΑ (ιδιοι κανονες με t24/t27).
    TANKING = 5 χειροτερες λιγκας · ΑΔΙΑΦΟΡΗ = μαθ. εκτος 10ης · ΚΛΕΙΔΩΜΕΝΗ = ουτε πανω ουτε κατω · ΜΑΧΗ ΘΕΣΗΣ = 1-6 · ΜΑΧΗ PLAY-IN = 7-12 ·
    ΠΡΑΚΤΙΚΑ ΕΚΤΟΣ = θεση ≥11, ≥60 ματς, ≥5 νικες πισω απο τη 10η (οχι ακομα μαθ. εκτος). Μονο για ομαδες με ≥50 ματς."""
    import collections
    GM = _load(F('nba_espn_games.json'), {})
    W, Lc = collections.Counter(), collections.Counter()
    for g in GM.values():
        if g.get('stype') != 2 or g.get('hs') is None or g.get('as_') is None: continue
        hw = g['hs'] > g['as_']
        W[g['home'] if hw else g['away']] += 1; Lc[g['away'] if hw else g['home']] += 1
    teams = set(W) | set(Lc)
    if len(teams) < 30: return {}
    pct = {t: (W[t] + .5) / (W[t] + Lc[t] + 1) for t in teams}
    worst5 = set(sorted(teams, key=lambda t: pct[t])[:5]); out = {}
    for conf in (EAST, teams - EAST):
        ct = sorted([t for t in teams if t in conf], key=lambda t: -pct[t])
        if len(ct) < 15: continue
        Wn = [W[t] for t in ct]; Rn = [82 - W[t] - Lc[t] for t in ct]
        for r, t in enumerate(ct):
            gp = W[t] + Lc[t]; w, R = W[t], 82 - gp
            if gp < 50: continue
            up_ok = r > 0 and w + R >= Wn[r - 1]; down_ok = r < len(ct) - 1 and Wn[r + 1] + Rn[r + 1] >= w
            if t in worst5: g = 'TANKING'
            elif w + R < Wn[9]: g = 'ΑΔΙΑΦΟΡΗ'
            elif not up_ok and not down_ok: g = 'ΚΛΕΙΔΩΜΕΝΗ'
            elif r < 6: g = 'ΜΑΧΗ ΘΕΣΗΣ 1-6'
            elif r < 12: g = 'ΜΑΧΗ PLAY-IN'
            else: g = 'αλλη'
            if g in ('ΜΑΧΗ PLAY-IN', 'αλλη') and r >= 10 and gp >= 60 and Wn[9] - w >= 5: g = 'ΠΡΑΚΤΙΚΑ ΕΚΤΟΣ'
            out[t] = g
    return out

def motiv_skip(g, side, MG, now):
    """True → κοβεται (pick υπερ ομαδας χωρις κινητρο κοντρα σε ομαδα με κινητρο)· καταγραφη μια φορα ανα ματς/πλευρα στο MOTIV_LOG."""
    us, them = (g['hcode'], g['acode']) if side == 1 else (g['acode'], g['hcode'])
    gu, gt = MG.get(us), MG.get(them)
    if gu not in NOMOT or gt not in MOT: return False
    fn = F(MOTIV_LOG); key = f"{g['code']}|{side}"
    try: done = {json.loads(l).get('key') for l in open(fn, encoding='utf-8')} if os.path.exists(fn) else set()
    except Exception: done = set()
    if key not in done:
        with open(fn, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(dict(key=key, seen=now.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'], side=side,
                                     team=us, team_grp=gu, opp=them, opp_grp=gt, gnum=gnum(g)), ensure_ascii=False) + chr(10))
    print(f'NBA κινητρο: κοπηκε pick υπερ {us} ({gu}) κοντρα σε {them} ({gt}) · αγωνας {gnum(g)}')
    return True
MOVE_INJ = 1.5                      # 20/10: κινηση (δικαιη γραμμη, ποντοι) απο το ανοιγμα → στο νεο pick και η λιστα απουσιων
SHADOW_MIN = 45                     # 19/10: σκιωδης κανονας συνολων — λεπτα πριν το τζαμπολ
TOT_MIN, TOT_W = 0.08, 1.0          # NBA συνολα: μοντελο (με Φ3) μονο του, edge ≥8% — nba_fix_test: Οκτ-Δεκ +3.2% (3/5), ολη +1.9% (3/5), Κ2 ≈0
TOT_MIN_LATE, TOT_W_LATE = 0.08, 1.0
TOT_EARLY_GNO = 5
# ec_totals_bias_test / ec_totals_thr_test (Crown ανοιγμα U2020-25, αγων 7+): μιξη ≥6% −1.1% (125) · μοντελο μονο ≥6% +10.3% (339, 4/6)·
#   LOSO κατωφλιου ≤6% σε 6/6 · ζωνη 6-8% +27% (40), CLV +0.62, bootstrap P .96. ΠΡΟΣΟΧΗ: βαθμονομηση φτωχη (edge 15%+ → +2.2%).

def tot_rule(game):
    """(βαρος μοντελου, κατωφλι edge) για τα συνολα του ματς."""
    return (TOT_W, TOT_MIN) if int((game or {}).get('gno') or 0) <= TOT_EARLY_GNO else (TOT_W_LATE, TOT_MIN_LATE)

def tot_mix(game, pin, st):
    """Αναμενομενο συνολο για τα picks (αγων 1-6: μιξη 50/50 με την αγορα · 7+: μοντελο μονο του)· None αν λειπουν τιμες."""
    if not game or game.get('total') is None or game.get('total_src') != 'μοντελο' or pin.get('tl') is None or not pin.get('to') or not pin.get('tu'): return None
    from statistics import NormalDist
    T, ov, un = float(pin['tl']), float(pin['to']), float(pin['tu'])
    po = (1 / ov) / (1 / ov + 1 / un); mk = T + st * NormalDist().inv_cdf(min(max(po, 1e-4), 1 - 1e-4))
    return mk + tot_rule(game)[0] * (float(game['total']) - mk), mk

def _load(p, d):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return d

def shadow_def(g, pin, ko, now):
    """19/10: ΣΚΙΩΔΗΣ κανονας (news_rule.py): αμυντικος που λειπει ξαφνικα → η αγορα υποτιμα το συνολο. ΜΟΝΟ καταγραφη, μια φορα ανα ματς."""
    try:
        from nba_absence import SH_THR
        if not (0 < (ko - now).total_seconds() <= SHADOW_MIN * 60) or float(g.get('abs_shadow') or 0) < SH_THR: return
        if pin.get('tl') is None or not pin.get('to'): return
        fn = F('nba_shadow_def.jsonl'); done = set()
        if os.path.exists(fn):
            for ln in open(fn, encoding='utf-8'):
                try: done.add(str(json.loads(ln)['code']))
                except Exception: pass
        if str(g['code']) in done: return
        rec = dict(seen=now.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'], when=ko.strftime('%Y-%m-%dT%H:%M'),
                   bet=f"Over {float(pin['tl']):g}", line=float(pin['tl']), odds=float(pin['to']), shadow=g.get('abs_shadow'),
                   fresh=[p[0] for p in (g.get('abs_h') or []) + (g.get('abs_a') or []) if p[2]], model_total=g.get('total'), paper=True)
        with open(fn, 'a', encoding='utf-8') as fh: fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(f"ΣΚΙΩΔΕΣ (αμυνα λειπει): {g['home']} - {g['away']} · Over {float(pin['tl']):g} @{float(pin['to']):.2f} · υπολοιπο {g.get('abs_shadow')}")
    except Exception as e:
        print('σκιωδης κανονας σφαλμα —', e)

PHI_LOG = 'nba_totals_phi_shadow.jsonl'  # 5/11/2026 (Στελιος «βαλτο και να το ξαναδουμε στο τελος της χρονιας»): ΣΚΙΑ Φ3 — ΜΟΝΟ καταγραφη (οχι Telegram/ημερολογιο)
def shadow_phi(g, pin, f0, ko, now, proj, st):
    """Συνολα με τη διορθωση «σημερινες δυναμεις» (res_t_alt) αντι για τη live (res_t), ιδιος κανονας picks. Μια εγγραφη kind='first' ανα ματς (1η γραμμη, και οι 2 εκδοχες)
    και μια kind='pick' την πρωτη φορα ανα ματς/πλευρα που περνα η σκια. Κριση τελος σεζον (τεστ 5/11: διπλομετρημα ~1π, +136.7 vs +117.5μ)."""
    try:
        ra, rl = proj.get('res_t_alt'), proj.get('res_t')
        if ra is None or rl is None or g.get('total') is None or f0.get('tl') is None or pin.get('tl') is None: return
        d_ = float(ra) - float(rl); alt = dict(g, total=float(g['total']) + d_)
        p0 = dict(tl=f0['tl'], to=f0.get('to'), tu=f0.get('tu')); tmA, tmA0, tmL0 = tot_mix(alt, pin, st), tot_mix(alt, p0, st), tot_mix(g, p0, st)
        if not (tmA and tmA0 and tmL0): return
        thr = tot_rule(g)[1]; T, oo, ou, T0, oo0, ou0 = float(pin['tl']), float(pin['to']), float(pin['tu']), float(f0['tl']), float(f0['to']), float(f0['tu'])
        def eds(mu, T_, oo_, ou_):
            po, pq = cover(mu, -T_, st); return {'Over': po * oo_ + pq - 1, 'Under': (1 - po - pq) * ou_ + pq - 1}
        eA, eA0, eL0 = eds(tmA[0], T, oo, ou), eds(tmA0[0], T0, oo0, ou0), eds(tmL0[0], T0, oo0, ou0)
        fn = F(PHI_LOG); done = set()
        if os.path.exists(fn):
            for ln in open(fn, encoding='utf-8'):
                try: r_ = json.loads(ln); done.add(f"{r_['code']}|{r_['kind']}|{r_.get('side')}")
                except Exception: pass
        base = dict(seen=now.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'], when=ko.strftime('%Y-%m-%dT%H:%M'), gno=g.get('gno'),
                    res_t=round(float(rl), 2), res_t_alt=round(float(ra), 2), model_total=round(float(g['total']), 1), model_total_alt=round(float(alt['total']), 1), paper=True)
        rows = []
        if f"{g['code']}|first|None" not in done:
            rows.append(dict(base, kind='first', side=None, line=T0, oo=oo0, ou=ou0, edge_live={k: round(v, 4) for k, v in eL0.items()}, edge_alt={k: round(v, 4) for k, v in eA0.items()}))
        for nm, od in (('Over', oo), ('Under', ou)):
            if eA[nm] >= thr and eA0[nm] >= thr and f"{g['code']}|pick|{nm}" not in done:
                rows.append(dict(base, kind='pick', side=nm, line=T, odds=od, edge_alt=round(eA[nm], 4), hrs=round((ko - now).total_seconds() / 3600, 1)))
        if rows:
            with open(fn, 'a', encoding='utf-8') as fh:
                for r_ in rows: fh.write(json.dumps(r_, ensure_ascii=False) + chr(10))
    except Exception as e:
        print('σκια Φ3 σφαλμα —', e)

M2D_LOG = 'nba_totals_m2d_log.jsonl'  # 21/10/2026 (Στελιος «τρεξτο οκ»): ΣΚΙΩΔΗΣ μηχανη συνολων Μ2δ — ΜΟΝΟ καταγραφη (οχι Telegram/ημερολογιο)
M2D_ON = False                        # 25/10/2026 (Στελιος «σταματα τη, δεν μου λεει κατι»· t95: Οκτ-Δεκ ~0, συνολο < νεα μηχανη) — η καταγραφη Μ2δ ΣΤΑΜΑΤΗΣΕ· το m2 υπολογιζεται ακομα μονο για τις 2 σκιες πανω της
def shadow_m2d(g, pin, ko, now):
    """Μ2δ (nba_tests/t36-t39, nba_totals_m2d.json): δικαιο συνολο Pinnacle + 0.30·(μοντελο − αγορα) − 0.32·LO + 0.68·LD + αμφιβολοι + περιοδος (Οκτ-Δεκ/Μαρ-Απρ/Απρ)
    + γραμμη + αγων ≤10. Pick αν edge ≥6% (σ 18). Γραφεται η ΠΡΩΤΗ φορα ανα ματς/πλευρα (+ ολα τα πεδια για αξιολογηση)."""
    try:
        if pin.get('tl') is None or not pin.get('to') or not pin.get('tu') or g.get('total') is None: return
        J = _load(F('nba_totals_m2d.json'), {}); C = J.get('coef') or {}
        if not C: return
        from statistics import NormalDist
        T, oo, ou = float(pin['tl']), float(pin['to']), float(pin['tu']); sg = float(J.get('sigma', 18.0))
        po = (1 / oo) / (1 / oo + 1 / ou); fair = T + sg * NormalDist().inv_cdf(min(max(po, 1e-4), 1 - 1e-4))
        mon = (ko - dt.timedelta(hours=5)).month
        x = dict(mu_minus_mkt=float(g['total']) - fair, LO=float(g.get('abs_lo') or 0), LD=float(g.get('abs_ld') or 0),
                 LOp_minus_LO=float(g.get('abs_lop') or 0) - float(g.get('abs_lo') or 0), LDp_minus_LD=float(g.get('abs_ldp') or 0) - float(g.get('abs_ld') or 0),
                 oct_dec=float(mon in (10, 11, 12)), mar_apr=float(mon in (3, 4)), line_minus_225=T - 225, gn_le_10=float(gnum(g) <= 10), apr=float(mon == 4))
        m2 = fair + C.get('σταθερα', 0.0) + sum(C.get(k, 0.0) * v for k, v in x.items())
        po2, pq = cover(m2, -T, sg); pu2 = 1 - po2 - pq
        fn = F(M2D_LOG); done = set()
        if os.path.exists(fn):
            for ln in open(fn, encoding='utf-8'):
                try: r_ = json.loads(ln); done.add(f"{r_['code']}|{r_['side']}")
                except Exception: pass
        for nm, p_, od in (('Over', po2, oo), ('Under', pu2, ou)):
            e = p_ * od + pq - 1
            if not M2D_ON or e < float(J.get('thr', 0.06)) or f"{g['code']}|{nm}" in done: continue
            rec = dict(seen=now.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'], when=ko.strftime('%Y-%m-%dT%H:%M'),
                       side=nm, line=T, odds=od, edge=round(e, 4), m2d=round(m2, 1), fair=round(fair, 1), model_total=round(float(g['total']), 1),
                       hrs=round((ko - now).total_seconds() / 3600, 1), x={k: round(v, 3) for k, v in x.items()}, inj_src=g.get('inj_src'), paper=True)
            with open(fn, 'a', encoding='utf-8') as fh: fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
            print(f"ΣΚΙΑ Μ2δ (συνολα): {g['home']} - {g['away']} · {nm} {T:g} @{od:.2f} · edge {e * 100:.0f}% · Μ2δ {m2:.1f} vs αγορα {fair:.1f}")
        shadow_m2d_extra(g, T, oo, ou, sg, fair, m2, float(J.get('thr', 0.06)), ko, now)
    except Exception as e:
        print('σκια Μ2δ σφαλμα —', e)

M2D_X_LOG = 'nba_totals_shadow2_log.jsonl'   # 21/10/2026 (Στελιος «υψομετρο ντενβερ γιουτα περνα το σε σκια και τους διαιτητες σε σκια»)
def shadow_m2d_extra(g, T, oo, ou, sg, fair, m2, thr, ko, now):
    """2 ΣΚΙΕΣ πανω στη Μ2δ (nba_totals_extra_shadow.json, t47): ΥΨΟΜΕΤΡΟ = Μ2δ + β·[εντος DEN/UTA] (t41: πραγμ − αγορα +3.3±0.95, 405 ματς)·
    ΔΙΑΙΤΗΤΕΣ = Μ2δ + γ·δεικτης τριαδας (t42, official.nba.com ~9πμ ET τη μερα του ματς → nba_refs_live). Πρωτη φορα ανα ματς/πλευρα/σκια."""
    try:
        J = _load(F('nba_totals_extra_shadow.json'), {})
        if not J: return
        V = []
        if g.get('hcode') in (J.get('alt_teams') or []): V.append(('υψομετρο', m2 + float(J.get('alt_coef', 0)), None, None))
        try:
            import nba_refs_live
            cv, names = nba_refs_live.crew(g['home'], g['away'], now)
            if cv is not None: V.append(('διαιτητες', m2 + float(J.get('ref_coef', 0)) * cv, cv, names))
        except Exception as e:
            print('διαιτητες NBA σφαλμα —', e)
        if not V: return
        fn = F(M2D_X_LOG); done = set()
        if os.path.exists(fn):
            for ln in open(fn, encoding='utf-8'):
                try: r_ = json.loads(ln); done.add(f"{r_['code']}|{r_['side']}|{r_['variant']}")
                except Exception: pass
        pb, pqb = cover(m2, -T, sg)
        for var, mv, cv, names in V:
            po, pq = cover(mv, -T, sg); pu = 1 - po - pq
            for nm, p_, od, pbase in (('Over', po, oo, pb), ('Under', pu, ou, 1 - pb - pqb)):
                e = p_ * od + pq - 1
                if e < thr or f"{g['code']}|{nm}|{var}" in done: continue
                rec = dict(seen=now.isoformat(timespec='minutes'), variant=var, code=g['code'], home=g['home'], away=g['away'], when=ko.strftime('%Y-%m-%dT%H:%M'),
                           side=nm, line=T, odds=od, edge=round(e, 4), edge_m2d=round(pbase * od + pqb - 1, 4), pred=round(mv, 1), m2d=round(m2, 1), fair=round(fair, 1),
                           crew=cv, refs=names, hrs=round((ko - now).total_seconds() / 3600, 1), paper=True)
                with open(fn, 'a', encoding='utf-8') as fh: fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
                print(f"ΣΚΙΑ Μ2δ+{var}: {g['home']} - {g['away']} · {nm} {T:g} @{od:.2f} · edge {e * 100:.0f}% (Μ2δ μονη {(pbase * od + pqb - 1) * 100:.0f}%)")
    except Exception as e:
        print('σκια Μ2δ+ σφαλμα —', e)

STEAM_X, STEAM_W = 3.0, 3600           # 19/10 (Στελιος «ναι»): ΣΚΙΩΔΗΣ καταγραφη κινησεων ≥3 π. σε 60′ (steam_why.py: ≥3 π. +5.9% στο +5′,
STEAM_LOG, STEAM_STATE = 'nba_steam_log.jsonl', 'nba_steam_state.json'   # ανεξηγητες απο απουσιες +27% n77 post-hoc)
STEAM_LIVE, STEAM_STAKE = True, 0.25     # 19/10 (Στελιος «βαλτο λαιβ και σαν καταγραφη»): ΔΟΚΙΜΑΣΤΙΚΟ live, ¼ μοναδας, Telegram «🧪 STEAM» — εκτος ημερολογιου χαντικαπ
STEAM_NEW = []
def steam_watch(g, pin, o, ko, now, sm, ST):
    """Δικαιη τιμη Pinnacle (αναμενομενη διαφορα γηπ) ανα scan στο ST· αν κινηθηκε ≥STEAM_X απο την τιμη που ισχυε 60′ πριν → μια
    εγγραφη ανα ματς στο STEAM_LOG, με «φωτογραφια» απουσιων (διορθωση μας τωρα vs 60′ πριν + πληρης λιστα ESPN) για να ξεχωριζουμε
    κινησεις-ειδησεις απο κινησεις-χρημα χωρις εκ των υστερων γνωση."""
    try:
        from statistics import NormalDist
        L, oh, oa = float(pin['line']), float(pin['oh']), float(pin['oa'])
        ph = (1 / oh) / (1 / oh + 1 / oa); fair = -L + sm * NormalDist().inv_cdf(min(max(ph, 1e-4), 1 - 1e-4))
        ts = dt.datetime.fromisoformat(str(o.get('when') or now.isoformat(timespec='minutes'))).replace(tzinfo=dt.timezone.utc)
        H = ST.setdefault(str(g['code']), dict(h=[], done=False))
        if H['h'] and H['h'][-1][0] >= ts.isoformat(timespec='minutes'): return       # ιδιο scan Pinnacle — τιποτα νεο
        dm = float(g.get('abs_dm') or 0)
        H['h'].append([ts.isoformat(timespec='minutes'), round(fair, 3), round(dm, 3), L, oh, oa])
        H['h'] = [x for x in H['h'] if dt.datetime.fromisoformat(x[0]).replace(tzinfo=dt.timezone.utc) >= ts - dt.timedelta(seconds=3 * STEAM_W)]
        if H['done']: return
        ref = [x for x in H['h'] if dt.datetime.fromisoformat(x[0]).replace(tzinfo=dt.timezone.utc) <= ts - dt.timedelta(seconds=STEAM_W)]
        if not ref: return
        ref = ref[-1]; dF = fair - ref[1]
        if abs(dF) < STEAM_X: return
        sd = 1 if dF > 0 else -1; H['done'] = True
        inj = _load(F('nba_injuries.json'), {}); IT = {v.get('code'): v.get('players', []) for v in inj.get('teams', {}).values()}
        team, hc, od = (g['home'], L, oh) if sd == 1 else (g['away'], -L, oa)
        rec = dict(seen=now.isoformat(timespec='minutes'), scan_t=ts.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'],
                   when=ko.strftime('%Y-%m-%dT%H:%M'), hrs_before=round((ko - ts).total_seconds() / 3600, 2),
                   ref_t=ref[0], ref_age_min=round((ts - dt.datetime.fromisoformat(ref[0]).replace(tzinfo=dt.timezone.utc)).total_seconds() / 60),
                   move=round(dF, 2), side=sd, bet=f'{team} {hc:+g}', line=hc, odds=od, fair=round(fair, 2), fair_ref=ref[1], line_ref=ref[3],
                   abs_dm=round(dm, 2), abs_dm_ref=ref[2], news=round(sd * (dm - ref[2]), 2),      # news>0: η αλλαγη στις απουσιες ΕΞΗΓΕΙ την κινηση
                   abs_h=g.get('abs_h'), abs_a=g.get('abs_a'), inj_h=IT.get(g.get('hcode')), inj_a=IT.get(g.get('acode')), inj_fetched=inj.get('fetched'),
                   model_margin=g.get('margin'), paper=not STEAM_LIVE, stake=STEAM_STAKE if STEAM_LIVE else 0)
        with open(F(STEAM_LOG), 'a', encoding='utf-8') as fh: fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
        STEAM_NEW.append(rec)
        print(f"ΣΚΙΩΔΕΣ STEAM: {g['home']} - {g['away']} · κινηση {dF:+.1f} π. σε {rec['ref_age_min']}′ → {rec['bet']} @{od:.2f} · ειδηση {rec['news']:+.1f}")
    except Exception as e:
        print('steam watch σφαλμα —', e)

PO_WINS_MIN, PO_GW, PO_LOG = 8, 15, 'nba_shadow_po.jsonl'   # 20/10: ΣΚΙΩΔΗΣ «κοντρα στις ομαδες των πλει-οφ» (μονο καταγραφη)
# (endseason_test 20/10: ομαδες με ≥8 νικες πλει-οφ περσι, αγων ≤15: καλυψαν 42.5% στο ανοιγμα, ποντος κοντρα +10.7% (308, 4/5)· post-hoc)
def _po_wins(season):
    try:
        import pandas as pd
        L = pd.read_csv(F('nba_gamelogs.csv'), usecols=['table', 'season_end', 'team', 'team_game_score', 'opp_team_game_score'], low_memory=False)
        L = L[(L.table == 'team_game_log_post') & (L.season_end == season - 1)]
        return {t: int(v) for t, v in (pd.to_numeric(L.team_game_score) > pd.to_numeric(L.opp_team_game_score)).groupby(L.team).sum().items()}
    except Exception as e:
        print('πλει-οφ νικες σφαλμα —', e); return {}
def shadow_po(g, f0, pin, ko, now, POW, done):
    """Μια εγγραφη ανα (ματς, ομαδα πλει-οφ): ποντος ΚΟΝΤΡΑ στην ομαδα στην ΠΡΩΤΗ γραμμη (ιδιο με το τεστ: ανοιγμα)."""
    try:
        for side, t, gp in ((1, g['hcode'], g.get('gp_h')), (-1, g['acode'], g.get('gp_a'))):
            if POW.get(t, 0) < PO_WINS_MIN or int(gp or 0) + 1 > PO_GW or f"{g['code']}|{t}" in done: continue
            L0 = float(f0['line']); bet_side = -side
            rec = dict(seen=now.isoformat(timespec='minutes'), code=g['code'], home=g['home'], away=g['away'], when=ko.strftime('%Y-%m-%dT%H:%M'),
                       po_team=t, po_wins=POW[t], gno=int(gp or 0) + 1, side=bet_side, bet=f"{g['away'] if bet_side == -1 else g['home']} {(-L0 if bet_side == -1 else L0):+g}",
                       line=(-L0 if bet_side == -1 else L0), odds=float(f0['oa'] if bet_side == -1 else f0['oh']), line_now=float(pin['line']),
                       model_margin=g.get('margin'), paper=True)
            with open(F(PO_LOG), 'a', encoding='utf-8') as fh: fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
            done.add(f"{g['code']}|{t}")
            print(f"ΣΚΙΩΔΕΣ (κοντρα σε ομαδα πλει-οφ {t} {POW[t]} νικες): {rec['bet']} @{rec['odds']:.2f}")
    except Exception as e:
        print('σκιωδης πλει-οφ σφαλμα —', e)

def compute():
    proj = _load(F('nba_projections.json'), {}); odds = _load(F('nba_odds_latest.json'), {}).get('odds', {})
    sm, st = float(proj.get('sigma_margin', 11.5)), float(proj.get('sigma_total', 16.7))
    games = {str(g['code']): g for g in proj.get('games', [])}
    now = dt.datetime.now(dt.timezone.utc); picks = []
    global FIRST
    FIRST = _load(F('nba_first_lines.json'), {})
    ST = {k: v for k, v in _load(F(STEAM_STATE), {}).items() if k in odds}
    POW = _po_wins(int(proj.get('season') or 0)); PO_DONE = set()
    if os.path.exists(F(PO_LOG)):
        for ln in open(F(PO_LOG), encoding='utf-8'):
            try: r_ = json.loads(ln); PO_DONE.add(f"{r_['code']}|{r_['po_team']}")
            except Exception: pass
    MG = None                                   # γκρουπ κινητρου (υπολογιζονται μονο αν χρειαστουν: αγωνας ≥71)
    for code, o in odds.items():
        g = games.get(str(code)); pin = o.get('pin') or {}
        if not g or g.get('played'): continue
        ko = dt.datetime.fromisoformat(o['commence'].replace('Z', '+00:00'))
        if ko <= now: continue
        if pin.get('line') is None or not pin.get('oh') or not pin.get('oa'): continue
        base = dict(lg='NBA', paper=PAPER_HCAP, home=g['home'], away=g['away'], hcode=g['hcode'], acode=g['acode'], code=g['code'], round=g['round'], group=g.get('group'),
                    when=ko.strftime('%Y-%m-%dT%H:%M'), nba=True, model=proj.get('model', '')[:60])
        L, oh, oa = float(pin['line']), float(pin['oh']), float(pin['oa']); m = float(g['margin'])
        f0 = FIRST.setdefault(str(code), dict(line=L, oh=oh, oa=oa, tl=pin.get('tl'), to=pin.get('to'), tu=pin.get('tu'), seen=now.isoformat(timespec='minutes')))
        shadow_def(g, pin, ko, now)
        shadow_m2d(g, pin, ko, now)
        shadow_phi(g, pin, f0, ko, now, proj, st)
        steam_watch(g, pin, o, ko, now, sm, ST)
        shadow_po(g, f0, pin, ko, now, POW, PO_DONE)
        pw, pp = cover(m, L, sm); pl = 1 - pw - pp
        pw0, pp0 = cover(m, float(f0['line']), sm); pl0 = 1 - pw0 - pp0
        for side, p_, od, hc in ((1, pw, oh, L), (-1, pl, oa, -L)):
            e = p_ * od + pp - 1
            e0 = (pw0 * f0['oh'] + pp0 - 1) if side == 1 else (pl0 * f0['oa'] + pp0 - 1)
            if e >= hc_min(g) and e0 >= hc_min(g) and gnum(g) <= LATE_GP:
                if gnum(g) >= MOTIV_FROM:
                    if MG is None: MG = motiv_groups()
                    if motiv_skip(g, side, MG, now): continue
                pk = dict(base, mkt='hcap', side=side, hcap=hc, odds=od, edge=round(e, 4),
                          proj_odds=round((p_ + (1 - p_ - pp)) / p_, 2) if p_ > 0 else None, model_line=round(-m, 1), mkt_line=L,
                          first=dict(line=f0['line'], oh=f0['oh'], oa=f0['oa'], seen=f0.get('seen')))
                try:                                   # 20/10 (Στελιος): κινηση αγορας απο το ανοιγμα (μονο ενδειξη)
                    import nba_board; pk['move_note'], pk['move_pts'] = nba_board.move_note(pk, f0, pin, sm)
                except Exception as e_:
                    print('κινηση αγορας σφαλμα —', e_)
                try:                                   # 24/10 (Στελιος): ποινη back-to-back / αλλαγης ωρας (αν υπαρχει)
                    import nba_board; fn_, fp_ = nba_board.fatigue_note(g, side)
                    if fn_: pk['fat_note'], pk['fat_pts'] = fn_, fp_
                except Exception as e_:
                    print('κουραση σφαλμα —', e_)
                picks.append(pk)
        # ---- συνολο (6/10): μοντελο μονο του ≥8% ----
        tm = tot_mix(g, pin, st)
        tm0 = tot_mix(g, dict(tl=f0.get('tl'), to=f0.get('to'), tu=f0.get('tu')), st) if f0.get('tl') is not None else None
        if tm and tm0:
            mu, mk = tm; T = float(pin['tl']); T0 = float(f0['tl'])
            po0, pq0 = cover(tm0[0], -T0, st); pu0 = 1 - po0 - pq0
            ok0 = {'Over': po0 * float(f0['to']) + pq0 - 1 >= tot_rule(g)[1], 'Under': pu0 * float(f0['tu']) + pq0 - 1 >= tot_rule(g)[1]}
            po, pq = cover(mu, -T, st); pu = 1 - po - pq
            for nm, p_, od in (('Over', po, float(pin['to'])), ('Under', pu, float(pin['tu']))):
                e = p_ * od + pq - 1
                if e >= tot_rule(g)[1] and ok0[nm]:
                    picks.append(dict(base, mkt='total', paper=PAPER_TOT, side=0, hcap=T, bet=f'{nm} {T:g}', odds=od, edge=round(e, 4),
                                      proj_odds=round((p_ + (1 - p_ - pq)) / p_, 2) if p_ > 0 else None, model_total=round(float(g['total']), 1),
                                      mix_total=round(mu, 1), mkt_total=round(mk, 1), mkt_line=T, gno=g.get('gno')))
    json.dump(FIRST, open(F('nba_first_lines.json'), 'w', encoding='utf-8'))
    json.dump(ST, open(F(STEAM_STATE), 'w', encoding='utf-8'), ensure_ascii=False)
    return picks

def migrate():
    """19/10 (Στελιος): ΜΙΑ ΦΟΡΑ (idempotent) — τα χαντικαπ του ημερολογιου ΕΚΤΟΣ καταγραφης (live) · τα συνολα ΕΞΩ απο το ημερολογιο → TOT_LOG.
    Γινεται απο τον scanner (οχι χειροκινητα), ωστε να μη συγκρουεται με τα δικα του commits.
    25/10: τα LIVE συνολα (ματς απο TOT_LIVE_FROM) ΜΕΝΟΥΝ στο ημερολογιο — και επιστρεφουν οσα μετακινηθηκαν κατα λαθος (WAS@CHO, HOU, MIA)."""
    fn = F('nba_clv_bets.jsonl')
    if not os.path.exists(fn): return
    keep, moved, changed = [], [], False
    for ln in open(fn, encoding='utf-8'):
        if not ln.strip(): continue
        try: b = json.loads(ln)
        except Exception: keep.append(ln.rstrip('\n')); continue
        if b.get('mkt') == 'total' and (PAPER_TOT or b.get('when', '') < TOT_LIVE_FROM): moved.append(b); changed = True; continue
        if b.get('mkt') == 'hcap' and b.get('paper'): b['paper'] = False; changed = True
        keep.append(json.dumps(b, ensure_ascii=False))
    tl = F(TOT_LOG)
    if not PAPER_TOT and os.path.exists(tl):            # επιστροφη: live συνολα που ειχαν μετακινηθει στο κρυφο αρχειο
        have = {(json.loads(k).get('code'), json.loads(k).get('bet')) for k in keep if k.strip().startswith('{')}
        tkeep, back = [], []
        for ln in open(tl, encoding='utf-8'):
            if not ln.strip(): continue
            try: r = json.loads(ln)
            except Exception: tkeep.append(ln.rstrip('\n')); continue
            if r.get('migrated') and r.get('paper') is False and r.get('when', '') >= TOT_LIVE_FROM:
                if (r.get('code'), r.get('bet')) not in have:
                    back.append(json.dumps({k: v for k, v in r.items() if k != 'migrated'}, ensure_ascii=False))
                continue
            tkeep.append(ln.rstrip('\n'))
        if len(tkeep) < sum(1 for ln in open(tl, encoding='utf-8') if ln.strip()):
            keep += back; changed = True
            open(tl, 'w', encoding='utf-8').write('\n'.join(tkeep) + ('\n' if tkeep else ''))
            print(f'NBA ημερολογιο: {len(back)} live συνολα επεστρεψαν απο {TOT_LOG}')
    if not changed: return
    if moved:
        with open(F(TOT_LOG), 'a', encoding='utf-8') as fh:
            for b in moved: fh.write(json.dumps(dict(b, migrated=True), ensure_ascii=False) + '\n')
    open(fn, 'w', encoding='utf-8').write('\n'.join(keep) + ('\n' if keep else ''))
    print(f'NBA ημερολογιο: {len(moved)} συνολα → {TOT_LOG} (κρυφα) · χαντικαπ εκτος καταγραφης')

def log_totals(tots, now):
    """Συνολα: ΜΟΝΟ στο κρυφο TOT_LOG (πρωτη εμφανιση καθε ματς & πλευρας), για αναλυση."""
    fn = F(TOT_LOG); done = set()
    if os.path.exists(fn):
        for ln in open(fn, encoding='utf-8'):
            try: b = json.loads(ln); done.add(f"{b['code']}|{str(b.get('bet', '')).split()[0]}")
            except Exception: pass
    new = [p for p in tots if f"{p['code']}|{p['bet'].split()[0]}" not in done]
    if new:
        with open(fn, 'a', encoding='utf-8') as fh:
            for p in new:
                fh.write(json.dumps(dict(seen=now, **{k: p.get(k) for k in ('lg', 'code', 'home', 'away', 'when', 'bet', 'hcap', 'odds', 'edge',
                                                                           'model_total', 'mkt_total', 'gno')}, paper=True), ensure_ascii=False) + '\n')
    return len(new)

def key(p):                                   # 7/10: ΕΝΑ pick ανα ματς & πλευρα (η γραμμη εκτος κλειδιου)
    import bk_pick_status as _b; return _b.side_key('NBA', p)
def line(p, prev=None):
    t = dt.datetime.fromisoformat(p['when']).replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo; t = t.astimezone(ZoneInfo('Europe/Athens'))
    except Exception:
        t = t + dt.timedelta(hours=3)
    tm = f"{['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ'][t.weekday()]} {t:%d/%m %H:%M}"
    if p['mkt'] == 'total':
        bet = p['bet']; why = f"μοντελο {p['model_total']:.1f} · αγορα {p['mkt_total']:.1f}" + (f" · μιξη {p['mix_total']:.1f}" if abs(p['mix_total'] - p['model_total']) > .05 else '')
    else:
        team = p['home'] if p['side'] == 1 else p['away']
        bet = f"{team} {'+' if p['hcap'] >= 0 else ''}{p['hcap']:g}"; why = f"μοντελο {p['model_line']:+.1f} · αγορα {p['mkt_line']:+.1f}"
    ch = f" (ηταν {prev:.2f})" if prev else ''
    return (f"🏀 NBA · {tm}\n{p['home']} - {p['away']}\n"
            f"{bet} @{p['odds']:.2f}{ch} · edge {p['edge']*100:.0f}% · fair {p['proj_odds']:.2f}\n({why})"
            + (f"\n📈 {p['move_note']}" if p.get('move_note') and prev is None else '')      # 20/10: κινηση αγορας απο το ανοιγμα
            + (f"\n{p['fat_note']}" if p.get('fat_note') and prev is None else ''))           # 24/10: back-to-back / αλλαγη ωρας

def inj_block(p, P=None):
    """20/10 (Στελιος): pick σε ματς με κινηση ≥1.5 π. απο το ανοιγμα → και η λιστα απουσιων των 2 ομαδων (εξηγει την κινηση;)."""
    if p.get('mkt') != 'hcap' or p.get('move_pts') is None or abs(p['move_pts']) < MOVE_INJ: return ''
    try:
        import nba_board
        return '\n🩹 Λιστα ESPN (κοστος αν λειψει · ✓ = ηδη στην προβλεψη):\n' + nba_board.inj_text(p['hcode'], p['acode'], p['home'], p['away'], P)
    except Exception as e:
        print('λιστα απουσιων σφαλμα —', e); return ''

def steam_line(r):
    t = dt.datetime.fromisoformat(r['when']).replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo; t = t.astimezone(ZoneInfo('Europe/Athens'))
    except Exception:
        t = t + dt.timedelta(hours=3)
    tm = f"{['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ'][t.weekday()]} {t:%d/%m %H:%M}"
    why = (f"εξηγειται απο απουσιες (+{r['news']:.1f} π.)" if r['news'] >= 0.5 else
           'ΑΝΤΙΘΕΤΑ απο τις απουσιες' if r['news'] <= -0.5 else 'χωρις νεα απουσια (καθαρο χρημα)')
    return (f"🧪 STEAM NBA (δοκιμαστικο · {STEAM_STAKE:g} μοναδας) · {tm}\n{r['home']} - {r['away']}\n"
            f"{r['bet']} @{r['odds']:.2f} · ηταν {r['side'] * r['line_ref']:+g} πριν {r['ref_age_min']}′\n"
            f"(κινηση {abs(r['move']):.1f} π. · {r['hrs_before']:.1f}ω πριν · {why})")

def main(notify_tg=True):
    migrate()
    picks = compute()
    picks, STALE = stale_filter(picks, _load(F('nba_projections.json'), {}), dt.datetime.now(dt.timezone.utc))   # 29/10: οχι picks με παλιες δυναμεις
    if STEAM_NEW:
        for r in STEAM_NEW: print(steam_line(r).replace('\n', ' | '))
        if notify_tg and STEAM_LIVE:
            try:
                import notify; notify.send((chr(10) * 2).join(steam_line(r) for r in STEAM_NEW))
            except Exception as e:
                print('Telegram σφαλμα (steam):', e)
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes')
    tots = [p for p in picks if p['mkt'] == 'total']; picks = [p for p in picks if p['mkt'] != 'total']   # 19/10: συνολα ΚΡΥΦΑ
    n_tot_new = log_totals(tots, now)                   # ολα τα συνολα και στο κρυφο αρχειο (συνεχεια καταγραφης)
    if not PAPER_TOT:                                   # 25/10: συνολα ΚΑΝΟΝΙΚΑ (ημερολογιο, Value Picks, Telegram) για ματς απο TOT_LIVE_FROM
        picks += [dict(p, paper=False) for p in tots if p['when'] >= TOT_LIVE_FROM]
    state = _load(F('nba_value_state.json'), {})
    import bk_pick_status as _b; _b.migrate_keys(state, 'NBA')
    new, changed, cur = [], [], set()
    for p in picks:
        k = key(p); cur.add(k); prev = state.get(k)
        if prev is None:
            new.append(p); state[k] = dict(odds=p['odds'], edge=p['edge'], when=p['when'], first_seen=now, hcap=p['hcap'])
        elif not _b.same_line(prev, p):                 # 7/10: ιδια πλευρα, αλλη γραμμη → ΙΔΙΟ pick, σιωπηλα (οχι νεο/ημερολογιο/Telegram)
            state[k].update(hcap=p['hcap'], odds=p['odds'], edge=p['edge'])
        elif abs(p['odds'] - prev.get('odds', p['odds'])) >= ODDS_DELTA:
            changed.append((p, prev.get('odds'))); state[k].update(odds=p['odds'], edge=p['edge'])
    for p in picks:
        st0 = state.get(key(p), {})
        try:
            p['hrs_birth'] = round((dt.datetime.fromisoformat(p['when']).replace(tzinfo=dt.timezone.utc)
                                    - dt.datetime.fromisoformat(st0.get('first_seen', now))).total_seconds() / 3600, 1)
        except Exception:
            p['hrs_birth'] = None
    today = now[:10]
    # 1/10/2026: pick που ΔΕΝ ισχυει πια → μηνυμα· ξαναγινεται → «ΞΑΝΑ PICK» (bk_pick_status, ιδιο με Ευρωλιγκα/εθνικες)
    import bk_pick_status as bps
    proj_ = _load(F('nba_projections.json'), {}); sm_, st_ = float(proj_.get('sigma_margin', 11.5)), float(proj_.get('sigma_total', 16.7))
    odds_ = _load(F('nba_odds_latest.json'), {}).get('odds', {})
    games_ = {str(g['code']): g for g in proj_.get('games', [])}
    for c_, g_ in list(games_.items()):                  # συνολα: ο ελεγχος «ισχυει ακομα;» με την ιδια μιξη 50/50
        tm_ = tot_mix(g_, (odds_.get(c_) or {}).get('pin') or {}, st_)
        if tm_: games_[c_] = dict(g_, total=tm_[0])
    drops, backs = bps.track(state, picks, F('nba_clv_bets.jsonl'), games_, odds_,
                             lambda m: sm_ if m == 'hcap' else st_, lambda m, g=None: hc_min(g) if m == 'hcap' else tot_rule(g)[1], cover, 'NBA', now,
                             skip_codes=STALE)
    state = {k: v for k, v in state.items() if k in cur or (v.get('when') or '9999')[:10] >= today}
    if new:
        with open(F('nba_clv_bets.jsonl'), 'a', encoding='utf-8') as fh:
            for p in new:
                fh.write(json.dumps(dict(seen=now, **{k: p[k] for k in ('lg', 'code', 'round', 'home', 'away', 'mkt', 'side', 'hcap', 'odds', 'edge', 'when')},
                                         bet=p.get('bet'), paper=p.get('paper', True), model_line=p.get('model_line'), model_total=p.get('model_total'), mix_total=p.get('mix_total'),
                                         mkt_total=p.get('mkt_total'), mkt_line=p.get('mkt_line'), model=p.get('model')), ensure_ascii=False) + '\n')
    json.dump(state, open(F('nba_value_state.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(dict(scanned_at=now, hc_min=HC_MIN, tot_min=TOT_MIN, tot_w=TOT_W, n_new=len(new), n_changed=len(changed), picks=picks),
              open(F('nba_value_latest.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    new_l = [p for p in new if not p.get('paper', True)]; chg_l = [(p, pr) for p, pr in changed if not p.get('paper', True)]   # 19/10: μονο τα live (χαντικαπ· απο 25/10 και συνολα)
    if notify_tg and new_l:  # 11/12/2026 (Στελιος «κοψτα τελειως»): οχι πια Telegram «ΑΛΛΑΞΑΝ odds» — μενουν νεα / ΔΕΝ ισχυει πια / ΞΑΝΑ PICK
        msg = []
        if new_l:
            try:
                import nba_board; P_ = nba_board.players()
            except Exception:
                P_ = None
            msg += [f'🏀 {len(new_l)} ΝΕΑ value picks NBA', ''] + [line(p) + inj_block(p, P_) + '\n' for p in sorted(new_l, key=lambda x: x['when'])]
        try:
            import notify; notify.send('\n'.join(msg))
        except Exception as e:
            print('Telegram σφαλμα:', e)
    for t in backs + drops: print(t.replace(chr(10), ' | '))
    backs = [t for t in backs if not (PAPER_TOT and _is_tot_msg(t))]; drops = [t for t in drops if not (PAPER_TOT and _is_tot_msg(t))]
    if notify_tg and (backs or drops):
        try:
            import notify
            if backs: notify.send((chr(10) * 2).join(backs))
            if drops: notify.send('🏀 NBA · pick που ΔΕΝ ισχυει πια (αλλαξε γραμμη/τιμη)' + chr(10) * 2 + (chr(10) * 2).join(drops), silent=True)
        except Exception as e:
            print('Telegram σφαλμα (κατασταση):', e)
    print(f'[NBA picks] {len(picks)} live (χαντικαπ + συνολα απο {TOT_LIVE_FROM[:10]}) · {len(new)} νεα · {len(changed)} αλλαγες · συνολα (κρυφα): {len(tots)} ({n_tot_new} νεα στο {TOT_LOG})')
    for p in picks: print('  ' + line(p).replace('\n', ' | '))
    return picks

if __name__ == '__main__':
    main(notify_tg='--no-tg' not in sys.argv)
