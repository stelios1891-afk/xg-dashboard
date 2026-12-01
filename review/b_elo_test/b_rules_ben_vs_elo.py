# -*- coding: utf-8 -*-
"""review/b_elo_test/b_rules_ben_vs_elo.py — 1/12/2026 (chat ελεγκτη, Στελιος «τρεξτο»).

ΕΡΩΤΗΜΑ: οι 3 κανονες «κατηγοριας Β» (ομαδα χωρις FotMob) περνανε τα κριτηρια του καθαρου πινακα 5/11 αν οι 9 λιγκες του Ben τρεξουν με
ΓΚΟΛ + ELO (οπως το live απο 19/10) αντι για τα xG του Ben (οπως ολα τα τεστ);

ΜΗΧΑΝΗ: ακριβως το euro_clean_rules.py (5/11) — ο κωδικας του εκτελειται ΑΥΤΟΥΣΙΟΣ ως τους ορισμους, αλλαζουν ΜΟΝΟ τα ονοματα των αρχειων
προβλεψεων που διαβαζει (δυο «σκελη», χτισμενα ΣΗΜΕΡΑ με τον ιδιο κωδικα και τα ιδια δεδομενα):
   rb = πηγη Ben  (euro_variant_build rb / rbp PEN=0.76 / rbsh4 / rbsh7  +  run_m8_dump_src 0.6 ben rb)
   re = γκολ+Elo  (… BEN=elo: re / rep / resh4 / resh7                   +  run_m8_dump_src 0.6 elo re)
Κοκκινες emps, αποτελεσματα 90′, K=8, περσινα ευρωπαικα W=2, μιξη 60/40, γ −0.47, ισοπαλιες ×0.85, Μ8 0.5 (χαντικαπ), συνολα πεναλτι 0.76,
UCL κ 1.16 & ×1.22 οταν μια ομαδα χωρις FotMob. Τιμες Crown & SBOBET (καθε βιβλιο = μισο pick), 1.70-2.10, πρωτη φορα με edge ≥ κατωφλι.
ΚΑΝΟΝΕΣ: UECL Β αουτσαιντερ χωρις FotMob ≥10% (72ω-κλεισιμο, 2022-26) · UECL Β under ≥14% (72ω-κλεισιμο, 2022-26) ·
         UCL over Β ≥4% (168-2ω, τιμιος χρονος −4/−7 μερες, νεα μορφη 2024-26 + 4 σεζον).
ΚΡΙΤΗΡΙΑ (ιδια με 5/11): UECL: ROI>0 · ≥3/4 σεζον θετικες · 2 βιβλια θετικα · CLV οχι αρνητικο (t<−1.5) [+ αξια xG>0 στο χαντικαπ] ·
         UCL over Β: ROI>0 στη νεα μορφη ΚΑΙ οι 2 σεζον θετικες · CLV.
ΕΠΙΠΛΕΟΝ: χωρισμα των picks αναλογα με το αν η ομαδα χωρις FotMob ειχε πηγη Ben (αυτα αλλαζουν) ή μονο γκολ (δεν αλλαζουν)· ιδια/χαμενα/νεα picks.
Τρεχει απο τη ριζα του repo:  python review/b_elo_test/b_rules_ben_vs_elo.py > review/b_elo_test/b_rules_ben_vs_elo_out.txt
"""
import sys, os, io, contextlib
sys.path.insert(0, os.getcwd())      # ριζα του repo (εκει τρεχει)
import numpy as np, pandas as pd

SRC = open('euro_clean_rules.py', encoding='utf-8').read()
CUT = '# ---------- ΧΑΝΤΙΚΑΠ LIVE'
assert SRC.count(CUT) == 1
SRC = SRC[:SRC.index(CUT)]
REPL = [("NEW_W2 = pairW2('euro_v6w2_preds_c90p.pkl')", "NEW_W2 = pairW2('euro_v6w2_preds_{T}p.pkl')"),
        ("open('euro_m8_dump_0.6.pkl', 'rb')", "open('euro_m8_dump_0.6_{T}.pkl', 'rb')"),
        ("open('euro_blend_dump_c90.pkl', 'rb')", "open('euro_blend_dump_{T}.pkl', 'rb')"),
        ("R4, R7 = ratio('c90sh4'), ratio('c90sh7')", "R4, R7 = ratio('{T}sh4'), ratio('{T}sh7')")]


def load(tag):
    s = SRC
    for a, b in REPL:
        assert s.count(a) == 1, a
        s = s.replace(a, b.replace('{T}', tag))
    g = {'__name__': 'cr_' + tag}
    buf = io.StringIO()
    out = sys.stdout
    try:
        exec(compile(s, 'euro_clean_rules.py', 'exec'), g)       # το ιδιο το script ξαναστηνει το sys.stdout
    finally:
        sys.stdout = out
    return g


def picks_of(g):
    """οι 3 κανονες Β με τις ΙΔΙΕΣ κλησεις του euro_clean_rules (γραμμες rule(...))."""
    P6, GD, TOT90 = g['P6'], g['GD'], g['TOT90']
    seq_ah, seq_ou, at = g['seq_ah'], g['seq_ou'], g['at']
    COMP, FMH, FMA = g['COMP'], g['FMH'], g['FMA']
    UCLB = (COMP == 'ChampionsLeague') & (FMH != FMA); ECB = (COMP == 'ConferenceLeague') & (FMH != FMA)
    side_b = lambda i: (1 if FMA[i] else -1)
    OH_N, OA_N = g['OH_N'], g['OA_N']
    packs = {'UECL Β αουτσαιντερ χωρις FotMob': (seq_ah(P6['INS'], GD, ECB, 'dog', g['H_72'], sidefn=side_b), .10, (.06, .08, .10, .12, .14, .16), False, True),
             'UECL Β under': (seq_ou(OH_N, OA_N, TOT90, ECB, False, g['H_72']), .14, (.10, .12, .14, .16, .18), False, False),
             'UCL over Β (μια ομαδα χωρις FotMob)': (seq_ou(OH_N, OA_N, TOT90, UCLB, True, g['H_UCL'], True, False), .04, (.02, .04, .06, .08, .10), True, False)}
    return packs


def tval(v):
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    return v.mean() / (v.std() / np.sqrt(len(v))) if len(v) > 3 and v.std() > 0 else np.nan


def line(z, seas):
    if not len(z):
        return '   0 picks'
    se = 100 * z.groupby('i').pnl.mean().std() / np.sqrt(max(z.i.nunique(), 1))
    per = ' '.join(f"{s[2:]}:{100 * z[z.sea == s].pnl.mean():+.0f}%({len(z[z.sea == s]) / 2:.0f})" for s in seas if (z.sea == s).any())
    bk = ' '.join(f"{b[0]} {100 * z[z.bk == b].pnl.mean():+.1f}%" for b in ('Crown', 'SBOBET') if (z.bk == b).any())
    return (f"{len(z) / 2:5.1f} picks · ROI εισοδου {100 * z.pnl.mean():+6.1f}% · {z.pnl.sum() / 2:+6.1f} μοναδες · ±{se:4.1f} (τυπικο σφαλμα ROI) │ ανα σεζον {per} │ "
            f"{bk} │ CLV {z.clv.mean():+.3f} γκολ (t {tval(z.clv):+.1f})" + (f" │ αξια xG {100 * z.xv.mean():+.1f}%" if z.xv.notna().any() else ''))


def crit(z, new_only, handicap):
    ps = z.groupby('sea').pnl.mean(); bb = z.groupby('bk').pnl.mean()
    a = len(z) > 0 and z.pnl.mean() > 0
    b = (bool((ps > 0).all()) and len(ps) == 2) if new_only else int((ps > 0).sum()) >= 3
    c = new_only or (bool((bb > 0).all()) and len(bb) == 2)
    tv = tval(z.clv); d = not (np.isfinite(tv) and z.clv.mean() < 0 and tv < -1.5)
    e = (not handicap) or z.xv.mean() > 0
    f = lambda x: '✓' if x else '✗'
    return (f"ROI>0 {f(a)} · σεζον {f(b)} ({int((ps > 0).sum())}/{len(ps)}) · 2 βιβλια {f(c) if not new_only else '—'} · CLV {f(d)} · αξια xG {f(e) if handicap else '—'}"
            f" → {'ΠΕΡΝΑ' if (a and b and c and d and e) else 'ΚΟΒΕΤΑΙ'}")


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    G = {t: load(t) for t in ('rb', 're')}
    gb, ge = G['rb'], G['re']
    assert gb['MIDS'] == ge['MIDS']
    MIDS = gb['MIDS']; SEAS = gb['SEAS']; NEW = gb['NEW']
    SH, SA, FMH = gb['SH'], gb['SA'], gb['FMH']
    # πηγη της ομαδας ΧΩΡΙΣ FotMob (ετικετες του euro_v6_preds, χτισμενες με Ben): 'griffis' = ειχε xG του Ben, αλλιως μονο γκολ
    nonfm_src = np.where(FMH, SA, SH)
    print('ΤΕΣΤ: κανονες κατηγοριας Β με πηγη 9 λιγκων = Ben (οπως τα τεστ) vs γκολ+Elo (οπως το live απο 19/10)')
    print('Μηχανη/κανονες/κριτηρια = euro_clean_rules 5/11 · και τα δυο σκελη χτισμενα σημερα με τον ιδιο κωδικα και δεδομενα · μονη διαφορα η πηγη.')
    print('Τιμες Crown & SBOBET (καθε βιβλιο μισο pick) · ROI/μοναδες στην τιμη εισοδου · CLV = κινηση δικαιης γραμμης ως το κλεισιμο (+ = προς εμας).')
    print(f"Ματς δειγματος {len(MIDS)} · ετικετες πηγης ομαδων χωρις FotMob: {dict(pd.Series(nonfm_src[~(gb['FM'].astype(bool))]).value_counts())}")
    PB, PE = picks_of(gb), picks_of(ge)
    for name in PB:
        pack_b, thr, grid, new_only, hcap = PB[name]; pack_e = PE[name][0]
        zb, ze = gb['at'](pack_b, thr), ge['at'](pack_e, thr)
        pools = [('νεα μορφη 2024-26', lambda z: z[z.sea.isin(NEW)]), ('4 σεζον 2022-26', lambda z: z)] if new_only else [('4 σεζον 2022-26', lambda z: z)]
        print('\n' + '=' * 150 + f"\n{name} · κατωφλι edge ≥{int(round(thr * 100))}%")
        for lab, pool in pools:
            b_, e_ = pool(zb), pool(ze)
            judge = (lab.startswith('νεα') or not new_only)
            print(f'  [{lab}]')
            print(f'   Ben      {line(b_, SEAS)}')
            if judge: print(f'            κριτηρια: {crit(b_, new_only, hcap)}')
            print(f'   γκολ+Elo {line(e_, SEAS)}')
            if judge: print(f'            κριτηρια: {crit(e_, new_only, hcap)}')
            # ποια picks αλλαζουν
            kb = {(r.i, r.bk): r for r in b_.itertuples()}; ke = {(r.i, r.bk): r for r in e_.itertuples()}
            same = [k for k in kb if k in ke]; lost = [k for k in kb if k not in ke]; new = [k for k in ke if k not in kb]
            f = lambda keys, d: (f"{len(keys) / 2:5.1f} picks" + (f" · ROI {100 * np.mean([d[k].pnl for k in keys]):+6.1f}% · {sum(d[k].pnl for k in keys) / 2:+5.1f} μοναδες" if keys else ''))
            print(f"   ιδια και στα δυο: {f(same, ke)} (με τιμη/στιγμη εισοδου του γκολ+Elo· με του Ben: {100 * np.mean([kb[k].pnl for k in same]) if same else float('nan'):+.1f}%)")
            print(f"   ΧΑΝΟΝΤΑΙ με γκολ+Elo (ηταν picks με Ben): {f(lost, kb)}")
            print(f"   ΝΕΑ με γκολ+Elo (δεν ηταν picks με Ben):  {f(new, ke)}")
            # χωρισμα αναλογα με την πηγη της ομαδας χωρις FotMob
            for arm, z in (('Ben     ', b_), ('γκολ+Elo', e_)):
                isb = z.i.map(lambda i: nonfm_src[i] == 'griffis')
                print(f"   {arm} · ομαδα χωρις FotMob ΑΠΟ ΛΙΓΚΑ BEN:  {line(z[isb], SEAS)}")
                print(f"   {arm} · ομαδα χωρις FotMob ΜΟΝΟ ΓΚΟΛ (ιδια πηγη και στα δυο): {line(z[~isb], SEAS)}")
        print('   γειτονικα κατωφλια (γκολ+Elo' + (', νεα μορφη' if new_only else '') + '): ' + ' · '.join(
            (lambda z: f"≥{int(round(T * 100))}% {len(z) / 2:.0f}p {100 * z.pnl.mean():+.1f}% {z.pnl.sum() / 2:+.1f}μ")(pools[0][1](ge['at'](pack_e, T))) for T in grid))
        print('   γειτονικα κατωφλια (Ben' + (', νεα μορφη' if new_only else '') + '):      ' + ' · '.join(
            (lambda z: f"≥{int(round(T * 100))}% {len(z) / 2:.0f}p {100 * z.pnl.mean():+.1f}% {z.pnl.sum() / 2:+.1f}μ")(pools[0][1](gb['at'](pack_b, T))) for T in grid))


if __name__ == '__main__':
    main()
