# -*- coding: utf-8 -*-
"""core7_totals_shadow.py — 29/10/2026 (Στελιος: «ξεκιναμε απο την 15η αγωνιστικη — η καταγραφη απο την αγωνιστικη που μπαινει η αγκυρα»).
ΚΑΤΑΓΡΑΦΗ (paper, κανενα pick/Telegram) των ΣΥΝΟΛΩΝ ΕΓΧΩΡΙΩΝ ΜΕ ΑΓΚΥΡΑ, ΝΩΡΙΣ — ο κανονας των τεστ core7_totals_anchor_md1_test / core7_totals_honest_split
(τιμιος χρονος, ≥5 μερες: 15η+ Crown +9.6% / Bet365 +13.1% 4/4, CLV +0.16 γκολ).
  ΑΓΚΥΡΑ: καθε ομαδα μαθαινει διορθωση συνολου απο το ΚΛΕΙΣΙΜΟ Pinnacle των ματς της απο την 7η αγωνιστικη (λ 0.5: o_γηπ, o_φιλ += 0.25·e,
    e = συνολο αγορας − (μοντελο + o_γηπ + o_φιλ))· ισχυει για το pick μονο οτι εχει ηδη παιχτει τη στιγμη του pick.
  ΠΟΤΕ ΓΡΑΦΕΤΑΙ: αγωνιστικη ≥8 (η πρωτη με αγκυρα) · σεντρα ≥120ω μπροστα · και οι ΔΥΟ ομαδες εχουν ηδη παιξει το προηγουμενο ματς πρωταθληματος
    («τιμιος χρονος») · edge ≥10% στην κυρια γραμμη Pinnacle (over ή under), αποδοση 1.70-2.10 · ΜΙΑ εγγραφη ανα ματς, η ΠΡΩΤΗ φορα που πληρει.
  ΜΕΤΑ: κλεισιμο Pinnacle (τελευταια τιμη πριν τη σεντρα), CLV (γραμμη σε γκολ, + = υπερ μας· τιμη % οταν η γραμμη ιδια), αποτελεσμα, μοναδες.
  Αγωνιστικες 8-14 = καταγραφη· απο την 15η ο Στελιος αποφασιζει για χρηματα (κριτηρια: CLV υπερ μας, οχι αρνητικο φετος, ορια ≥500 στο top-5).
Εγγραφες που βρεθηκαν αναδρομικα (τιμη παλιοτερη απο 1ω τη στιγμη της καταγραφης) σημειωνονται backfill.
Πηγες: match_projections_archive.json (live μηχανη, παγωμενη προ-αγωνα) · odds_history.jsonl (Pinnacle: ou, lim). Εξοδος: core7_totals_shadow.json."""
import os, sys, json, bisect, datetime as dt, collections
import numpy as np
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import picks

LOG_F = os.path.join(ROOT, 'core7_totals_shadow.json')
LEARN_GW, MIN_GW, LAM, MIN_H, EDGE, OMIN, OMAX = 7, 8, 0.5, 120, 0.10, 1.70, 2.10
TOP5 = {'EPL', 'LaLiga', 'SerieA', 'Bundesliga', 'Ligue1'}
UTC = dt.timezone.utc
# ---- LIVE απο 21/12/2026 (αποφαση 14/12· Στελιος: «προτεινω να τα ανοιξουμε» → βημα-βημα: παραλλαγη 80/20 · απο τη 15η · ΕΝΑ μηνυμα οταν η Pinnacle εχει ανεβασει το οριο) ----
# Ιδιος κανονας με την καταγραφη (αγκυρα, edge ≥10%, 1.70-2.10, ≥120ω), πανω στο αρχειο b80, με 4 επιπλεον ελεγχους:
#   αγωνιστικη ≥15 · οριο συνολων Pinnacle ≥ LIVE_LIM[λιγκα] (τα επιπεδα μετα το βημα της Κυριακης, 14/12) · η προβλεψη περιεχει ηδη το
#   προηγουμενο ματς ΚΑΙ των δυο ομαδων (warm_cur) · η τιμη ειναι η ΤΡΕΧΟΥΣΑ (dom_odds_latest ≤ LIVE_MAX_AGE_MIN λεπτα και ιδια με το ιστορικο).
# Τεστ 13/12 (core7_totals_early_mech, 2223-2526, μεσος Crown/Bet365, εισοδος μετα το βημα): 31 picks/σεζον, +16.8% (±8), +20.7μ, 4/4.
LIVE_F = os.path.join(ROOT, 'core7_totals_picks.json')
LIVE_ARCH = 'match_projections_archive_b80.json'
LIVE_MIN_GW = 15
LIVE_LIM = {'EPL': 2000, 'LaLiga': 2000, 'SerieA': 2000, 'Bundesliga': 1000, 'Ligue1': 1000, 'Eredivisie': 450, 'PrimeiraLiga': 450}
LIVE_MAX_AGE_MIN = 120
ENG_F = os.path.join(ROOT, 'core7_totals_engine.json')     # 14/12: συνολο 80/20 + αγκυρα ανα επερχομενο ματς → dashboard (στηλη ΓΚΟΛ των projections)
K_WARM = 8.0          # = dashboard/build_data.K_WARM (το warm_cur της προβλεψης = μεσος n/(n+K) των δυο ομαδων)
IDX = np.add.outer(np.arange(13), np.arange(13)); KS = np.arange(25)


def utc(s):
    d = dt.datetime.fromisoformat(str(s).replace('Z', '').replace(' ', 'T')[:19])
    return d.replace(tzinfo=UTC)


def tdist(h, a):
    M = picks.score_matrix_dom(max(h, .05), max(a, .05))
    return np.bincount(IDX.ravel(), weights=np.asarray(M).ravel(), minlength=25)


def _parts(L):
    return [L] if (L * 4) % 2 == 0 else [L - .25, L + .25]


def edge(d, L, over, o):
    e = 0.0
    for x in _parts(L):
        pw = d[(KS > x + .01) if over else (KS < x - .01)].sum(); pp = d[np.abs(KS - x) < .01].sum()
        e += (pw * (o - 1) * (1 - picks.MARGIN) - (1 - pw - pp)) / len(_parts(L))
    return float(e)


def t_mkt(L, o, u, s):
    q = (1 / o) / (1 / o + 1 / u); lo, hi = 0.8, 7.0
    for _ in range(30):
        T = (lo + hi) / 2; d = tdist((T + s) / 2, (T - s) / 2)
        po = sum(d[KS > x + .01].sum() for x in _parts(L)); pu = sum(d[KS < x - .01].sum() for x in _parts(L))
        lo, hi = (T, hi) if po / max(po + pu, 1e-9) < q else (lo, T)
    return (lo + hi) / 2


def settle(tg, L, o, over):
    r = 0.0
    for x in _parts(L):
        win = tg > x + .01 if over else tg < x - .01; lose = tg < x - .01 if over else tg > x + .01
        r += ((o - 1) if win else (-1.0 if lose else 0.0)) / len(_parts(L))
    return round(r, 3)


def run(now=None, verbose=False, arch='match_projections_archive.json', log_f=LOG_F, live=None, eng_f=None):
    """live=None → καταγραφη (οπως παντα). live=dict(dom={'hid_aid': εγγραφη dom_odds_latest}) → LIVE picks (βλ. σταθερες LIVE_*)."""
    now = now or dt.datetime.now(UTC)
    A = json.load(open(os.path.join(ROOT, arch), encoding='utf-8'))
    OH = collections.defaultdict(list)
    for l in open(os.path.join(ROOT, 'odds_history.jsonl'), encoding='utf-8'):
        try:
            r = json.loads(l)
        except Exception:
            continue
        if not r.get('ou') or not r.get('ko') or r.get('inplay'):
            continue
        OH[(str(r.get('hid')), str(r.get('aid')))].append((utc(r['t']), [float(x) for x in r['ou'][:3]], (r.get('lim') or {}).get('totals'), utc(r['ko'])))
    for k in OH:
        OH[k].sort(key=lambda x: x[0])
    M = []
    for fid, m in A.items():
        try:
            ko = utc(m.get('utc'))
        except Exception:
            continue
        if m.get('home_adj_xg') is None or m.get('away_adj_xg') is None:
            continue
        hx, ax = float(m['home_adj_xg']), float(m['away_adj_xg'])
        M.append(dict(fid=str(fid), lg=m.get('league'), gw=int(m.get('gw') or 0), home=m.get('home'), away=m.get('away'),
                      hid=str(m.get('home_id')), aid=str(m.get('away_id')), ko=ko, T=hx + ax, s=hx - ax, score=m.get('score'), warm=m.get('warm_cur'),
                      seq=[x[:3] for x in OH.get((str(m.get('home_id')), str(m.get('away_id'))), [])
                           if abs((x[3] - ko).total_seconds()) <= 3 * 86400]))     # ±3 μερες: ματς που μετατεθηκαν (π.χ. Παρι–Λιον 25→26/10)
    M.sort(key=lambda r: r['ko'])
    # ---- ΑΓΚΥΡΑ: διαδοχικα, απο τα κλεισιματα των παιγμενων (αγωνιστικη ≥7). Χρονος ισχυος = σεντρα + 2ω ----
    OFF = collections.defaultdict(float); UPD = collections.defaultdict(list)
    TEAM_KO = collections.defaultdict(list); TEAM_M = collections.defaultdict(list)
    for r in M:
        TEAM_KO[(r['lg'], r['hid'])].append(r['ko']); TEAM_KO[(r['lg'], r['aid'])].append(r['ko'])
        TEAM_M[(r['lg'], r['hid'])].append((r['ko'], bool(r['score']))); TEAM_M[(r['lg'], r['aid'])].append((r['ko'], bool(r['score'])))
        if not r['score'] or r['gw'] < LEARN_GW:
            continue
        pre = [x for x in r['seq'] if x[0] < r['ko']]
        if not pre:
            continue
        L, o, u = pre[-1][1]
        kh, ka = (r['lg'], r['hid']), (r['lg'], r['aid'])
        e = t_mkt(L, o, u, r['s']) - (r['T'] + OFF[kh] + OFF[ka])
        for k in (kh, ka):
            OFF[k] += LAM * e / 2; UPD[k].append((r['ko'] + dt.timedelta(hours=2), LAM * e / 2))
    def off_at(k, t):
        return sum(d for tt, d in UPD.get(k, []) if tt <= t)
    def prev_done(k, ko, t):
        L_ = [x for x in TEAM_KO.get(k, []) if x < ko - dt.timedelta(hours=6)]
        return (not L_) or (max(L_) + dt.timedelta(hours=2) <= t)
    def fresh(r, t):
        """LIVE: η προβλεψη εχει μεσα ΟΛΑ τα παιγμενα ματς των δυο ομαδων; Παιγμενο = εχει σκορ, ή αρχισε τις τελευταιες 36ω (σκορ δεν ηρθε ακομα·
        παλιοτερο χωρις σκορ = αναβολη). Το warm_cur της προβλεψης = μεσος n/(n+K) → αν η μηχανη δεν εχει περασει το τελευταιο ματς, βγαινει μικροτερο."""
        if r['warm'] is None:
            return False
        w = []
        for k in ((r['lg'], r['hid']), (r['lg'], r['aid'])):
            n = sum(1 for ko_, sc in TEAM_M.get(k, []) if ko_ < r['ko'] and (sc or t - dt.timedelta(hours=36) < ko_ <= t))
            w.append(n / (n + K_WARM))
        return float(r['warm']) >= sum(w) / 2 - 0.004
    def live_cands(r):
        """LIVE: μονο η ΤΡΕΧΟΥΣΑ τιμη — τελευταια εγγραφη ιστορικου, επιβεβαιωμενη απο προσφατο dom_odds_latest (ιδια γραμμη/τιμες) — και οριο ≥ κατωφλι."""
        if not r['seq'] or r['ko'] <= now:
            return []
        t0, (L, o, u), lim = r['seq'][-1]
        d = live['dom'].get(f"{r['hid']}_{r['aid']}")
        try:
            ok = (not live.get('confirm', True)) or (d is not None and (now - utc(d['when'])).total_seconds() <= LIVE_MAX_AGE_MIN * 60 and abs(float(d['tl']) - L) < .01
                  and abs(float(d['to']) - o) <= .02 and abs(float(d['tu']) - u) <= .02 and abs((utc(d['ko']) - r['ko']).total_seconds()) < 3600)
        except Exception:
            ok = False
        if not ok or lim is None or lim < LIVE_LIM.get(r['lg'], 10 ** 9):
            return []
        return [(now, (L, o, u), lim)]
    if eng_f:
        # 14/12 (Στελιος: «να περασουμε και στα projections τις τιμες των συνολων με την αγκυρα»): για καθε επερχομενο ματς απο την αγωνιστικη
        # που υπαρχει αγκυρα (MIN_GW) το συνολο/υπεροχη της μηχανης και οι διορθωσεις των δυο ομαδων ΤΩΡΑ. Χωρις ωρα μεσα → ιδιο περιεχομενο = κανενα commit.
        eng = {}
        for r in M:
            if r['ko'] > now and r['gw'] >= MIN_GW and f"{r['hid']}_{r['aid']}" not in eng:
                eng[f"{r['hid']}_{r['aid']}"] = dict(lg=r['lg'], gw=r['gw'], ko=r['ko'].isoformat()[:16], T=round(r['T'], 3), s=round(r['s'], 3),
                                                     oh=round(off_at((r['lg'], r['hid']), now), 3), oa=round(off_at((r['lg'], r['aid']), now), 3))
        json.dump(eng, open(eng_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    try:
        log = json.load(open(log_f, encoding='utf-8'))
    except Exception:
        log = {}
    n_new = 0
    for r in M:
        if r['gw'] < (LIVE_MIN_GW if live else MIN_GW) or r['fid'] in log:
            continue
        kh, ka = (r['lg'], r['hid']), (r['lg'], r['aid'])
        if live:
            cands = live_cands(r)
            if verbose and r['ko'] > now and r['seq'] and (r['ko'] - now).total_seconds() / 3600 >= MIN_H:      # διαγνωστικο: γιατι (δεν) βγηκε
                L, o, u = r['seq'][-1][1]; Tp = r['T'] + off_at(kh, now) + off_at(ka, now); d = tdist((Tp + r['s']) / 2, (Tp - r['s']) / 2)
                print(f"   live; {r['lg']:12s} αγ.{r['gw']:2d} {r['home'][:16]:16s}-{r['away'][:16]:16s} {(r['ko'] - now).total_seconds() / 86400:4.1f}μ · οριο {r['seq'][-1][2]} "
                      f"(θελει {LIVE_LIM.get(r['lg'])}) · τρεχουσα τιμη {'ναι' if cands else 'οχι'} · φρεσκια προβλεψη {'ναι' if fresh(r, now) else 'οχι'} · "
                      f"{L:g} @{o:.3f}/{u:.3f} · μοντελο {Tp:.2f} · edge over {100 * edge(d, L, True, o):+.1f}% under {100 * edge(d, L, False, u):+.1f}%")
        else:
            cands = [x for x in r['seq'] if x[0] <= now] + ([(now, r['seq'][-1][1], r['seq'][-1][2])] if r['seq'] and r['ko'] > now else [])
        for t, (L, o, u), lim in cands:
            if (r['ko'] - t).total_seconds() / 3600 < MIN_H or not (prev_done(kh, r['ko'], t) and prev_done(ka, r['ko'], t)):
                continue
            if live and not fresh(r, t):
                continue
            oh, oa = off_at(kh, t), off_at(ka, t); Tp = r['T'] + oh + oa
            d = tdist((Tp + r['s']) / 2, (Tp - r['s']) / 2)
            best = max((edge(d, L, True, o), 'over', o), (edge(d, L, False, u), 'under', u))
            if best[0] >= EDGE and OMIN <= best[2] <= OMAX:
                log[r['fid']] = dict(seen=t.isoformat()[:16], backfill=bool(t < now - dt.timedelta(hours=1)), lg=r['lg'], gw=r['gw'],
                                     grp='top-5' if r['lg'] in TOP5 else 'PT/NL', home=r['home'], away=r['away'], ko=r['ko'].isoformat()[:16],
                                     hours_before=round((r['ko'] - t).total_seconds() / 3600, 1), side=best[1], line=L, odds=round(best[2], 3),
                                     edge=round(best[0], 4), lim=lim, T_model=round(r['T'], 3), T_anchor=round(Tp, 3),
                                     anchor=[round(oh, 3), round(oa, 3)], T_market=round(t_mkt(L, o, u, r['s']), 3),
                                     paper=not live, window='8-14' if r['gw'] <= 14 else '15+')
                if live:
                    log[r['fid']].update(fid=r['fid'], s_model=round(r['s'], 3), tg_sent=False, hid=r['hid'], aid=r['aid'])
                n_new += 1
                break
    # ---- κλεισιμο / αποτελεσμα ----
    byfid = {r['fid']: r for r in M}
    for fid, e in log.items():
        r = byfid.get(fid)
        if not r:
            continue
        if live and 's_model' in e and r['ko'] > now and r['seq']:
            # 28/12/2026 (Στελιος: «τα πικ συνολων πρεπει να εμφανιζονται σαν κανονικα πικς οπως και τα χαντικαπ»): η ΤΩΡΙΝΗ γραμμη/τιμη
            # του pick → καρτα στο Value Picks (dashboard/fb_value.totals_cards). Χωρις ωρα μεσα → αλλαζει μονο οταν αλλαξει η αγορα.
            e.setdefault('hid', r['hid']); e.setdefault('aid', r['aid'])
            e['min_odds'] = round(float(min_odds(e)), 3)
            e['now'] = now_status(e, r['seq'][-1][1], r['seq'][-1][2])
        pre = [x for x in r['seq'] if x[0] < r['ko']]
        if pre and r['ko'] <= now:
            Lc, oc, uc = pre[-1][1]; pc = oc if e['side'] == 'over' else uc
            mv = (Lc - e['line']) if e['side'] == 'over' else (e['line'] - Lc)
            e.update(close_line=Lc, close_odds=pc, close_t=pre[-1][0].isoformat()[:16], clv_line=round(mv, 2),
                     clv_price=round(e['odds'] / pc - 1, 4) if abs(Lc - e['line']) < .01 else None, close_lim=pre[-1][2],
                     close_ou=[Lc, oc, uc])       # 28/12: και οι δυο τιμες κλεισιματος → Pick History (CLV και οταν η γραμμη εκλεισε αλλου)
        if not r['score'] and r['ko'] < now - dt.timedelta(days=3) and 'tg' not in e:
            e['void'] = True                                          # αναβολη / χωρις σκορ → ακυρο (δεν μετραει)
        if r['score'] and 'tg' not in e and abs((r['ko'] - utc(e['ko'])).total_seconds()) > 3 * 86400:
            e['void'] = True                                          # 10/11: αναβληθηκε και παιχτηκε >3 μερες μετα (π.χ. Ραγιο–Αθλετικ 10/10) → μενει ακυρο
            continue
        if r['score'] and 'tg' not in e:
            e.pop('void', None)
            try:
                a, b = [int(x) for x in str(r['score']).replace(' ', '').split('-')]
                e.update(score=f'{a}-{b}', tg=a + b, pnl=settle(a + b, e['line'], e['odds'], e['side'] == 'over'))
                if e.get('close_line') is not None:
                    e['pnl_close'] = settle(a + b, e['close_line'], e['close_odds'], e['side'] == 'over')
            except Exception:
                pass
    json.dump(log, open(log_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'{os.path.basename(log_f)[:-5]}: νεες {n_new} · συνολο {len(log)} · αγκυρα απο {sum(len(v) for v in UPD.values()) // 2} ματς')
    if verbose:
        for e in sorted(log.values(), key=lambda e: e['ko']):
            print(f"  {e['ko']} αγ.{e['gw']:2d} {e['lg']:12s} {e['home'][:18]:18s}-{e['away'][:18]:18s} {e['side']:5s} {e['line']} @{e['odds']} edge {100 * e['edge']:4.1f}% "
                  f"· {e['hours_before'] / 24:.1f}μ πριν · οριο {e['lim']} │ κλεισ {e.get('close_line')} @{e.get('close_odds')} CLV {e.get('clv_line')} "
                  f"│ {e.get('score', '—')} → {e.get('pnl', '—')}{'  (αναδρομικο)' if e['backfill'] else ''}")
    return log


def min_odds(e, L=None):
    """η χαμηλοτερη αποδοση στην ΙΔΙΑ γραμμη (ή στη γραμμη L) οπου το edge μενει ≥10% (το edge ειναι γραμμικο στην αποδοση)· ποτε κατω απο OMIN."""
    Tp, s, over = e['T_anchor'], e['s_model'], e['side'] == 'over'
    L = e['line'] if L is None else L
    d = tdist((Tp + s) / 2, (Tp - s) / 2); pw = lose = 0.0
    for x in _parts(L):
        w = d[(KS > x + .01) if over else (KS < x - .01)].sum(); pp = d[np.abs(KS - x) < .01].sum()
        pw += w / len(_parts(L)); lose += (1 - w - pp) / len(_parts(L))
    return max(OMIN, 1 + (EDGE + lose) / (pw * (1 - picks.MARGIN)))


def now_status(e, cur, lim=None):
    """28/12/2026: το pick συνολων e στην ΤΩΡΙΝΗ κυρια γραμμη Pinnacle cur = (γραμμη, over, under), με το μοντελο της στιγμης του pick
    (T_anchor, s_model — το ιδιο που δινει το «παιζεται ως @» του μηνυματος). → dict(line, odds, edge, need, fair, ok, lim)·
    ok = ιδιος κανονας με το pick (edge ≥10%, αποδοση 1.70-2.10) · need = η χαμηλοτερη αποδοση για 10% στην τωρινη γραμμη · fair = τιμη χωρις edge."""
    L, o, u = [float(x) for x in cur[:3]]
    over = e['side'] == 'over'; p = o if over else u
    Tp, s = e['T_anchor'], e['s_model']
    d = tdist((Tp + s) / 2, (Tp - s) / 2)
    ed = edge(d, L, over, p); pw = pp = 0.0
    for x in _parts(L):
        pw += float(d[(KS > x + .01) if over else (KS < x - .01)].sum()) / len(_parts(L)); pp += float(d[np.abs(KS - x) < .01].sum()) / len(_parts(L))
    return dict(line=L, odds=round(p, 3), edge=round(float(ed), 4), need=round(float(min_odds(e, L)), 3),
                fair=(round((1 - pp) / pw, 3) if pw > 0 else None), ok=bool(ed >= EDGE and OMIN <= p <= OMAX),
                lim=(None if lim is None else float(lim)))


DAYS_GR = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']


def live_msg(e):
    try:
        from zoneinfo import ZoneInfo
        k = utc(e['ko']).astimezone(ZoneInfo('Europe/Athens'))
    except Exception:
        k = utc(e['ko']) + dt.timedelta(hours=2)
    side = 'OVER' if e['side'] == 'over' else 'UNDER'
    return (f"[{e['lg']}] ΣΥΝΟΛΑ 5 ΗΜΕΡΩΝ: {e['home']}-{e['away']} ({DAYS_GR[k.weekday()]} {k:%d/%m %H:%M})\n"
            f"{side} {e['line']:g} @{e['odds']:.2f} Pinnacle · edge {100 * e['edge']:.0f}% · οριο {int(e['lim'])}\n"
            f"παιζεται ως @{min_odds(e):.2f} στο {e['line']:g} · μοντελο {e['T_anchor']:.2f} γκολ, αγορα {e['T_market']:.2f}")


def live_run(now=None, log_f=LIVE_F, send=True, verbose=False, confirm=True):
    """LIVE picks συνολων (παραλλαγη 80/20, 15η+, μετα το βημα οριου). Γραφει core7_totals_picks.json· ΕΝΑ μηνυμα ανα ματς στο picks bot."""
    now = now or dt.datetime.now(UTC)
    try:
        dom = json.load(open(os.path.join(ROOT, 'dom_odds_latest.json'), encoding='utf-8')).get('odds', {})
    except Exception:
        dom = {}
    log = run(now=now, verbose=verbose, arch=LIVE_ARCH, log_f=log_f, live=dict(dom=dom, confirm=confirm))      # confirm=False ΜΟΝΟ για αναδρομικες δοκιμες
    todo = [e for e in log.values() if e.get('tg_sent') is False and utc(e['ko']) > now]
    if todo and send:
        import notify
        if notify.send('\n\n'.join(live_msg(e) for e in sorted(todo, key=lambda e: e['ko']))):
            for e in todo:
                e['tg_sent'] = True
            json.dump(log, open(log_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return log, todo


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run(verbose='-v' in sys.argv)
    # 10/11 (Στελιος «βαλτη σε παραλληλη καταγραφη»): ΙΔΙΟΣ κανονας με μειγμα xG/γκολ ραμπα 100→80 (core7_totals_b80.py χτιζει το αρχειο)
    if os.path.exists(os.path.join(ROOT, 'match_projections_archive_b80.json')):
        try:
            run(verbose='-v' in sys.argv, arch='match_projections_archive_b80.json', log_f=os.path.join(ROOT, 'core7_totals_shadow_b80.json'), eng_f=ENG_F)
        except Exception as ex:
            print(f'b80 καταγραφη: {type(ex).__name__}: {ex}')
        try:
            live_run(verbose='-v' in sys.argv)        # 14/12: LIVE picks συνολων (μονο με το αρχειο b80)
        except Exception as ex:
            print(f'live συνολα: {type(ex).__name__}: {ex}')
