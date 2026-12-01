# -*- coding: utf-8 -*-
"""review/euro_fidelity/euro_honest_late_quarters.py — 1/12/2026 (chat ελεγκτη, Στελιος «τρεξτα ολα»).
ΤΡΙΑ ΤΕΣΤ πανω στη μηχανη του καθαρου πινακα 5/11 (euro_clean_rules.py: ο κωδικας του εκτελειται αυτουσιος ως τους ορισμους, με τα
ΑΠΟΘΗΚΕΥΜΕΝΑ αρχεια της 5/11 — κοκκινες emps, 90′, Μ8 0.5 στο χαντικαπ, γ −0.47, κ UCL 1.16, ισοπαλιες ×0.85, συνολα πεναλτι 0.76 & ×1.22,
MARGIN 3%, τιμη 1.70-2.10, Crown & SBOBET = μισο pick το καθενα, pick = ΠΡΩΤΗ ΦΟΡΑ με edge ≥ κατωφλι, ROI στην τιμη εισοδου).

Α. ΤΙΜΙΟΣ ΧΡΟΝΟΣ ΣΕ ΟΛΕΣ ΤΙΣ ΩΡΕΣ. Στο 5/11 το μοντελο «γυρναει πισω» μονο για εισοδο ≥96ω (UCL: −7 μερες >120ω, −4 μερες 96-120ω)· για
   ≤72ω — και σε ΟΛΟΥΣ τους κανονες εκτος UCL — οι δυναμεις ειναι οπως τη ΜΕΡΑ του ματς, αρα «ξερουν» ματς πρωταθληματος που παιχτηκαν μετα
   την εισοδο. Εδω: 60-72ω → δυναμεις 3 μερες πριν · 36-48ω → 2 μερες πριν · 18-24ω → 1 μερα πριν · ≤12ω → μερα ματς (οπως πριν).
   Οι δυναμεις «Ν μερες πριν» = λογος (euro_variant_build rbsh<N> / rb, χτισμενα 1/12) πανω στις προβλεψεις της 5/11 — ιδια μεθοδος με το
   5/11 για τις 4 και 7 μερες. Συγκριση ανα κανονα: «5/11» (αναπαραγωγη — πρεπει να βγει ο καθαρος πινακας) vs «τιμιος παντου».
Β. ΚΑΝΟΝΑΣ «UCL ΧΑΝΤΙΚΑΠ ΠΟΥ ΠΡΩΤΟΒΓΑΙΝΕΙ <2ω = ΚΑΤΑΓΡΑΦΗ» με τα ΣΗΜΕΡΙΝΑ κατωφλια (φαβορι ≥4%, αουτσαιντερ ≥10%, DNB ≥4%· το τεστ της 13/10
   ειχε φαβ ≥10 / dog ≥4). «Αργο» = καμια εμφανιση στα σημεια 168…2ω και πρωτη στα 1.5ω / 1ω / 0.5ω. Το κλεισιμο (0ω) ΔΕΝ μετραει ως
   σημειο εισοδου (πιανει τιμες ως 15′ μετα τη σεντρα). Συγκριση με οσα πρωτοβγηκαν ≥2ω.
Γ. ΤΕΤΑΡΤΑ ΜΕ ΤΟΝ ΙΔΙΟ ΤΡΟΠΟ. Live: φαβορι/DNB σωστα τεταρτα (cover_q), αουτσαιντερ παλιος τροπος (p_cover: +x.25/+x.75 σαν +x.5).
   Καθε κανονας χαντικαπ με τους ΔΥΟ τροπους (το παλιο τεστ quarters_all_markets 30/9 ηταν με την παλια μηχανη).
ΚΡΙΤΗΡΙΑ (οπως 5/11, μονο για αναφορα — τα τεστ ειναι περιγραφικα): UCL νεα μορφη ROI>0 και οι 2 σεζον θετικες· αλλοι ROI>0, ≥3/4 σεζον, 2 βιβλια.
Τρεχει απο τη ριζα του repo:  python review/euro_fidelity/euro_honest_late_quarters.py > review/euro_fidelity/euro_honest_late_quarters_out.txt
"""
import sys, os, pickle
sys.path.insert(0, os.getcwd())
import numpy as np, pandas as pd

SRC = open('euro_clean_rules.py', encoding='utf-8').read()
CUT = '# ---------- ΧΑΝΤΙΚΑΠ LIVE'
assert SRC.count(CUT) == 1
g = {'__name__': 'cr'}
_out = sys.stdout
try:
    exec(compile(SRC[:SRC.index(CUT)], 'euro_clean_rules.py', 'exec'), g)
finally:
    sys.stdout = _out
sys.stdout.reconfigure(encoding='utf-8')
P6, P8, GD, TOT90, MIDS, SEA, COMP, FM, FMH, FMA = (g[k] for k in ('P6', 'P8', 'GD', 'TOT90', 'MIDS', 'SEA', 'COMP', 'FM', 'FMH', 'FMA'))
snap, snap_ou, sdist, cover_q, edge, fair, mtot, settle_t, picks, ES = (g[k] for k in ('snap', 'snap_ou', 'sdist', 'cover_q', 'edge', 'fair', 'mtot', 'settle_t', 'picks', 'ES'))
R4, R7, H_UCL, H_UEL, H_72, NEW, SEAS, OH_N, OA_N, xg_value = (g[k] for k in ('R4', 'R7', 'H_UCL', 'H_UEL', 'H_72', 'NEW', 'SEAS', 'OH_N', 'OA_N', 'xg_value'))


def ratio_new(d):
    a = pickle.load(open(f'euro_blend_dump_rbsh{d}.pkl', 'rb')); b = pickle.load(open('euro_blend_dump_rb.pkl', 'rb'))
    ia = {str(m): k for k, m in enumerate(a['MIDS'])}; ib = {str(m): k for k, m in enumerate(b['MIDS'])}
    rh = np.array([a['LH'][ia[m]] / b['LH'][ib[m]] if m in ia and m in ib and b['LH'][ib[m]] > 0 else 1.0 for m in MIDS])
    ra = np.array([a['LA'][ia[m]] / b['LA'][ib[m]] if m in ia and m in ib and b['LA'][ib[m]] > 0 else 1.0 for m in MIDS])
    return rh, ra


R1, R2, R3 = ratio_new(1), ratio_new(2), ratio_new(3)
ONE = (np.ones(len(MIDS)), np.ones(len(MIDS)))


def rat(h, mode, ucl):
    """ποια «παλια» εκδοχη δυναμεων ισχυει στο σημειο h. mode: '511' (οπως ο καθαρος πινακας) · 'full' (τιμιος παντου)"""
    if mode == '511':
        if not ucl: return ONE
        return R7 if h > 120 else (R4 if h >= 96 else ONE)
    if h > 120: return R7
    if h >= 96: return R4
    if h >= 60: return R3
    if h >= 36: return R2
    if h >= 18: return R1
    return ONE


def ah(LL, mask, kind, hs, mode, ucl, pricing='live', sidefn=None, thr=.04, hi=None):
    out = []
    for i in np.where(mask)[0]:
        mid = MIDS[i]
        for bk in ('Crown', 'SBOBET'):
            cl = snap(mid, bk, 0)
            for side in ((1, -1) if sidefn is None else (sidefn(i),)):
                for h in hs:
                    s = snap(mid, bk, h)
                    if not s: continue
                    L, oh, oa = s; ln = L if side == 1 else -L; o = oh if side == 1 else oa
                    if not (1.70 <= o <= 2.10): continue
                    if kind == 'fav' and ln > -0.5: continue
                    if kind == 'dog' and ln < 0.5: continue
                    if kind == 'dnb' and abs(ln) > .01: continue
                    r = rat(h, mode, ucl); D = sdist(LL[0][i] * r[0][i], LL[1][i] * r[1][i])
                    old = (pricing == 'old') or (pricing == 'live' and kind == 'dog')
                    pw, pp = picks.p_cover(D, side, ln) if old else cover_q(D, side, ln)
                    e = edge(pw, pp, o)
                    if e >= thr:
                        out.append(dict(i=i, bk=bk, side=side, sea=SEA[i], h=h, e=e, pnl=picks.settle(float(GD[i]), side, ln, o), q=bool((ln * 4) % 2),
                                        clv=side * (fair(cl[0], cl[1], cl[2]) - fair(L, oh, oa)) if cl else np.nan))
                        break
    return pd.DataFrame(out, columns=['i', 'bk', 'side', 'sea', 'h', 'e', 'pnl', 'q', 'clv'])


def ou(mask, over, hs, mode, ucl, thr, stale=True):
    out = []; sg = 1 if over else -1
    for i in np.where(mask)[0]:
        mid = MIDS[i]
        for bk in ('Crown', 'SBOBET'):
            cl = snap_ou(mid, bk, 0, stale)
            for h in hs:
                s = snap_ou(mid, bk, h, stale)
                if not s: continue
                L, oo, un = s; o = oo if over else un
                if not (1.70 <= o <= 2.10): continue
                r = rat(h, mode, ucl)
                po, pu = ES.p_over(ES.tot_dist(OH_N[i] * r[0][i], OA_N[i] * r[1][i], .85), L); pw, pp = (po, pu) if over else (pu, po)
                e = pw * (o - 1) * (1 - picks.MARGIN) - pp
                if e >= thr:
                    out.append(dict(i=i, bk=bk, side=sg, sea=SEA[i], h=h, e=e, pnl=settle_t(TOT90[i], L, o, over), q=False,
                                    clv=sg * (mtot(cl[0], cl[1], cl[2]) - mtot(L, oo, un)) if cl else np.nan))
                    break
    return pd.DataFrame(out, columns=['i', 'bk', 'side', 'sea', 'h', 'e', 'pnl', 'q', 'clv'])


def tval(v):
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    return v.mean() / (v.std() / np.sqrt(len(v))) if len(v) > 3 and v.std() > 0 else np.nan


def line(z, seas=SEAS):
    if not len(z): return '   0 picks'
    se = 100 * z.groupby('i').pnl.mean().std() / np.sqrt(max(z.i.nunique(), 1)) if z.i.nunique() > 1 else float('nan')
    per = ' '.join(f"{s[2:]}:{100 * z[z.sea == s].pnl.mean():+.0f}%({len(z[z.sea == s]) / 2:.0f})" for s in seas if (z.sea == s).any())
    return (f"{len(z) / 2:6.1f} picks · ROI {100 * z.pnl.mean():+6.1f}% · {z.pnl.sum() / 2:+6.1f} μοναδες · ±{se:4.1f} │ {per} │ "
            f"C {100 * z[z.bk == 'Crown'].pnl.mean():+.0f}% S {100 * z[z.bk == 'SBOBET'].pnl.mean():+.0f}% │ CLV {z.clv.mean():+.3f} (t {tval(z.clv):+.1f})")


def crit(z, new_only):
    if not len(z): return '—'
    ps = z.groupby('sea').pnl.mean(); bb = z.groupby('bk').pnl.mean()
    a = z.pnl.mean() > 0
    b = (bool((ps > 0).all()) and len(ps) == 2) if new_only else int((ps > 0).sum()) >= 3
    c = new_only or (bool((bb > 0).all()) and len(bb) == 2)
    return f"ROI>0 {'✓' if a else '✗'} · σεζον {'✓' if b else '✗'} ({int((ps > 0).sum())}/{len(ps)}) · 2 βιβλια {('✓' if c else '✗') if not new_only else '—'} → {'ΠΕΡΝΑ' if a and b and c else 'ΚΟΒΕΤΑΙ'}"


UCLA = (COMP == 'ChampionsLeague') & FM; UELA = (COMP == 'EuropaLeague') & FM; ECA = (COMP == 'ConferenceLeague') & FM
UCLB = (COMP == 'ChampionsLeague') & (FMH != FMA); ECB = (COMP == 'ConferenceLeague') & (FMH != FMA)
side_b = lambda i: (1 if FMA[i] else -1)
INS6, INS8 = P6['INS'], P8['INS']
newf = lambda z: z[z.sea.isin(NEW)]
# (ονομα, συναρτηση(mode, pricing) → DataFrame, μονο νεα μορφη;, χαντικαπ;)
RULES = [
    ('UCL φαβορι ≥4%', lambda m, p='live': ah(INS6, UCLA, 'fav', H_UCL, m, True, p, thr=.04), True, True),
    ('UCL αουτσαιντερ ≥10%', lambda m, p='live': ah(INS6, UCLA, 'dog', H_UCL, m, True, p, thr=.10), True, True),
    ('UCL DNB ≥4%', lambda m, p='live': ah(INS6, UCLA, 'dnb', H_UCL, m, True, p, thr=.04), True, True),
    ('UEL φαβορι εντος ≥4% (80% xG, 12-36ω)', lambda m, p='live': ah(INS8, UELA, 'fav', H_UEL, m, False, p, sidefn=lambda i: 1, thr=.04), False, True),
    ('UECL Α φαβορι ≥4%', lambda m, p='live': ah(INS6, ECA, 'fav', H_72, m, False, p, thr=.04), False, True),
    ('UECL Α αουτσαιντερ ≥10%', lambda m, p='live': ah(INS6, ECA, 'dog', H_72, m, False, p, thr=.10), False, True),
    ('UECL Β αουτσαιντερ χωρις FotMob ≥10%', lambda m, p='live': ah(INS6, ECB, 'dog', H_72, m, False, p, sidefn=side_b, thr=.10), False, True),
    ('UCL over Α ≥4%', lambda m, p=None: ou(UCLA, True, H_UCL, m, True, .04, False), True, False),
    ('UCL over Β ≥4%', lambda m, p=None: ou(UCLB, True, H_UCL, m, True, .04, False), True, False),
    ('UECL Α over ≥−2%', lambda m, p=None: ou(ECA, True, H_72, m, False, -.02), False, False),
    ('UECL Β under ≥14%', lambda m, p=None: ou(ECB, False, H_72, m, False, .14), False, False),
]

print('Μηχανη καθαρου πινακα 5/11 · Crown & SBOBET (μισο pick το καθενα) · ROI στην τιμη εισοδου · ± = τυπικο σφαλμα ROI · CLV σε γκολ (+ = η αγορα ηρθε προς εμας)')
print('\n' + '#' * 150 + '\nΑ. ΤΙΜΙΟΣ ΧΡΟΝΟΣ ΣΕ ΟΛΕΣ ΤΙΣ ΩΡΕΣ  («5/11» = μοντελο γυρναει πισω μονο ≥96ω και μονο στο UCL · «τιμιος παντου» = και 3/2/1 μερες πριν για 72-18ω, σε ολους τους κανονες)')
BASE = {}
for name, fn, new_only, hcap in RULES:
    z5, zf = fn('511'), fn('full'); BASE[name] = z5
    pool = newf if new_only else (lambda z: z)
    print(f"\n{name}  [{'νεα μορφη 2024-26' if new_only else '4 σεζον 2022-26'}]")
    print(f"   5/11           {line(pool(z5))}\n                  {crit(pool(z5), new_only)}")
    print(f"   τιμιος παντου  {line(pool(zf))}\n                  {crit(pool(zf), new_only)}")
    k5 = {(r.i, r.bk, r.side) for r in pool(z5).itertuples()}; kf = {(r.i, r.bk, r.side) for r in pool(zf).itertuples()}
    f_ = pool(zf); lost = pool(z5)[[(r.i, r.bk, r.side) not in kf for r in pool(z5).itertuples()]]; new = f_[[(r.i, r.bk, r.side) not in k5 for r in f_.itertuples()]]
    print(f"   ιδια picks {len(k5 & kf) / 2:.1f} · χανονται {len(lost) / 2:.1f} (ROI {100 * lost.pnl.mean() if len(lost) else float('nan'):+.0f}%) · νεα {len(new) / 2:.1f} (ROI {100 * new.pnl.mean() if len(new) else float('nan'):+.0f}%)")
    bh = lambda z: ' · '.join(f"{lab} {len(x) / 2:.0f}p {100 * x.pnl.mean():+.0f}%" for lab, x in (('≥96ω', z[z.h >= 96]), ('60-72ω', z[(z.h >= 60) & (z.h < 96)]), ('36-48ω', z[(z.h >= 36) & (z.h < 60)]), ('18-24ω', z[(z.h >= 18) & (z.h < 36)]), ('≤12ω', z[z.h < 18])) if len(x))
    print(f"   ανα ωρα εισοδου — 5/11: {bh(pool(z5))}\n                    τιμιος: {bh(pool(zf))}")

print('\n' + '#' * 150 + '\nΒ. UCL ΧΑΝΤΙΚΑΠ ΠΟΥ ΠΡΩΤΟΒΓΑΙΝΕΙ <2ω (σημερινα κατωφλια, τιμιος παντου) — «αργο» = καμια εμφανιση 168…2ω, πρωτη στα 1.5ω/1ω/0.5ω')
H_LATE = tuple(H_UCL) + (1.5, 1, 0.5)
for name, kind, thr in (('φαβορι ≥4%', 'fav', .04), ('αουτσαιντερ ≥10%', 'dog', .10), ('DNB ≥4%', 'dnb', .04)):
    z = ah(INS6, UCLA, kind, H_LATE, 'full', True, 'live', thr=thr)
    for lab, pool in (('νεα μορφη 2024-26', newf), ('4 σεζον 2022-26', lambda q: q)):
        zz = pool(z); late = zz[zz.h < 2]; early = zz[zz.h >= 2]
        print(f"\nUCL {name}  [{lab}]\n   πρωτοβγηκε ≥2ω  {line(early)}\n   πρωτοβγηκε <2ω  {line(late)}")
allz = pd.concat([ah(INS6, UCLA, k, H_LATE, 'full', True, 'live', thr=t) for k, t in (('fav', .04), ('dog', .10))])
for lab, pool in (('νεα μορφη 2024-26', newf), ('4 σεζον 2022-26', lambda q: q)):
    zz = pool(allz)
    print(f"\nUCL φαβορι + αουτσαιντερ μαζι (ο κανονας live καλυπτει αυτα τα δυο)  [{lab}]\n   ≥2ω  {line(zz[zz.h >= 2])}\n   <2ω  {line(zz[zz.h < 2])}")

print('\n' + '#' * 150 + '\nΓ. ΤΕΤΑΡΤΑ: «παλιος» = +x.25/+x.75 σαν +x.5 (p_cover) · «σωστος» = μισο-μισο (cover_q). Live: φαβορι/DNB σωστος, αουτσαιντερ παλιος. (χρονος οπως 5/11)')
for name, fn, new_only, hcap in RULES:
    if not hcap or 'DNB' in name: continue
    pool = newf if new_only else (lambda z: z)
    zo, zc = pool(fn('511', 'old')), pool(fn('511', 'correct'))
    live = 'παλιος' if 'αουτσαιντερ' in name else 'σωστος'
    print(f"\n{name}  [{'νεα μορφη 2024-26' if new_only else '4 σεζον 2022-26'}]  (live: {live})")
    print(f"   παλιος τροπος  {line(zo)}\n                  {crit(zo, new_only)}")
    print(f"   σωστος τροπος  {line(zc)}\n                  {crit(zc, new_only)}")
    ko = {(r.i, r.bk, r.side) for r in zo.itertuples()}; kc = {(r.i, r.bk, r.side) for r in zc.itertuples()}
    only_o = zo[[(r.i, r.bk, r.side) not in kc for r in zo.itertuples()]]; only_c = zc[[(r.i, r.bk, r.side) not in ko for r in zc.itertuples()]]
    print(f"   μονο με τον παλιο: {len(only_o) / 2:.1f} picks ROI {100 * only_o.pnl.mean() if len(only_o) else float('nan'):+.0f}% ({only_o.pnl.sum() / 2:+.1f}μ) · μονο με τον σωστο: {len(only_c) / 2:.1f} picks ROI {100 * only_c.pnl.mean() if len(only_c) else float('nan'):+.0f}% ({only_c.pnl.sum() / 2:+.1f}μ)")
    print(f"   picks σε γραμμη τεταρτου (x.25/x.75) — παλιος: {zo.q.sum() / 2:.1f} ROI {100 * zo[zo.q].pnl.mean() if zo.q.any() else float('nan'):+.0f}% · σωστος: {zc.q.sum() / 2:.1f} ROI {100 * zc[zc.q].pnl.mean() if zc.q.any() else float('nan'):+.0f}%")
