"""UFC τεστ 20 (9/12): γιατί η καλή βάση στον ΝΙΚΗΤΗ δεν γίνεται κέρδος στους ΓΥΡΟΥΣ; Γέφυρα νικητή → γύροι.

Ερωτήματα (ορισμένα πριν το τρέξιμο):
  Ε1 Δομή: πόση πληροφορία για τη διάρκεια έχει καν το «ποιος κερδίζει»; (αγορά νικητή → ΝΑΙ κριτές, μέσα στις ίδιες τιμές)
  Ε2 Γέφυρα «ανισότητας»: όταν η μίξη μας λέει αγώνα ΠΙΟ άνισο από την αγορά (|logit q| − |logit p| > 0), τελειώνει πιο συχνά
      απ' όσο λέει η αγορά γύρων; Προσθήκη Δgap πάνω στην τιμή «κριτές»/O2.5, t-τιμή + log-loss εκτός δείγματος (ανά έτος).
  Ε3 Κατευθυντικά props: η ίδια φόρμουλα picks (μίξη − αγορά ≥ 5 πόντοι, χωρίς πρωτοεμφ.) παιγμένη στο «Χ κερδίζει με κριτές»,
      «Χ κερδίζει πριν τη λήξη», αντί για νικητή. Ίδιοι αγώνες, τιμές κλεισίματος αμερικανικών βιβλίων (διάμεση & καλύτερη).
  Ε4 Γκανιότα ανά αγορά (διάμεση βιβλίων): νικητής vs κριτές vs O2.5 vs «Χ με κριτές».
Δεδομένα: ufc_fights_odds + μηχανή 6 μηχανισμών walk-forward + μίξη walk-forward με το ασφαλές κλείσιμο· props BFO 2021-26.
"""
import html
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from t16_setup import SIX, load, lg, sig  # noqa: E402
import t3_mechanisms as t3  # noqa: E402
from t2_age_repl import DATA  # noqa: E402
from t6_rounds_style import BOOKS, dec_  # noqa: E402
from t11_level_select import engine_wf, mix_wf  # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
LL = lambda q, z: -(z * np.log(np.clip(q, 1e-6, 1 - 1e-6)) + (1 - z) * np.log(1 - np.clip(q, 1e-6, 1 - 1e-6)))
tst = lambda d: d.mean() / (d.std() / np.sqrt(len(d)))


def two_way(b, pt, yes, no):
    x = b[b.prop_type == pt]
    j = pd.concat([x[x.label == yes].groupby(["matchup_id", "book"]).odds.last().rename("y"),
                   x[x.label == no].groupby(["matchup_id", "book"]).odds.last().rename("n")], axis=1).dropna()
    j["dy"], j["dn"] = dec_(j.y), dec_(j.n)
    j["p"] = (1 / j.dy) / (1 / j.dy + 1 / j.dn)
    j["ov"] = 1 / j.dy + 1 / j.dn - 1
    return j.groupby("matchup_id").agg(p=("p", "median"), ov=("ov", "median"), dy=("dy", "median"), dn=("dn", "median"),
                                       dy_b=("dy", "max"), dn_b=("dn", "max")).reset_index()


def fighter_props(b, pt, suffix, last):
    """«<επώνυμο> wins by decision» / «Not <επώνυμο> by decision»: ναι/όχι ανά μαχητή (επώνυμο του BFO)."""
    x = b[b.prop_type == pt].copy()
    neg = x.label.str.startswith("Not ")
    x["who"] = np.where(neg, x.label.str[4:].str.replace(r" (by decision|inside distance)$", "", regex=True),
                        x.label.str.replace(suffix + "$", "", regex=True))
    x["neg"] = neg
    x["dec"] = dec_(x.odds)
    g = x.groupby(["matchup_id", "who", "neg", "book"]).dec.last().unstack("neg").dropna()
    g.columns = ["yes", "no"]
    g["ov"] = 1 / g.yes + 1 / g.no - 1
    return g.groupby(["matchup_id", "who"]).agg(yes=("yes", "median"), yes_b=("yes", "max"), ov=("ov", "median")).reset_index()


def main():
    o, D, w = load("ufc_features_causal.csv")
    y = o.y.values
    qe = engine_wf(D, SIX, w, y)
    p = o.f1_p_close.values
    q = mix_wf(p, qe, w, y)
    deb = (o.f1_n_prev.values == 0) | (o.f2_n_prev.values == 0)
    F = pd.read_csv(DATA / "ufc_fights_odds.csv", usecols=["fight_url", "matchup_id", "method_grp", "fight_time_s", "sched_rounds"])
    o = o.drop(columns=[c for c in ("matchup_id", "method_grp", "fight_time_s", "sched_rounds") if c in o.columns]).merge(F, on="fight_url", how="left")
    o["q"], o["p"], o["w"], o["deb"] = q, p, w, deb
    o["dec"] = (o.method_grp == "DEC").astype(float)
    o["o25"] = ((o.fight_time_s > 750) | (o.method_grp == "DEC")).astype(float)
    o["gap_m"] = np.abs(lg(np.clip(p, .01, .99)))
    o["dgap"] = np.abs(lg(np.clip(q, .01, .99))) - o.gap_m

    b = pd.read_csv(DATA / "bfo_book_odds.csv", low_memory=False)
    b = b[b.book.isin(BOOKS) & b.prop_type.notna()].copy()
    b["label"] = b.label.map(html.unescape)
    DEC = two_way(b, 1, "Fight goes to decision", "Fight doesn't go to decision").add_prefix("D_").rename(columns={"D_matchup_id": "matchup_id"})
    O25 = two_way(b, 33, "Over 2½ rounds", "Under 2½ rounds").add_prefix("O_").rename(columns={"O_matchup_id": "matchup_id"})
    x = o[(o.y >= 2021) & o.matchup_id.notna() & np.isfinite(o.q)].merge(DEC, on="matchup_id", how="left").merge(O25, on="matchup_id", how="left")
    x = x[x.f1_result.isin(["W", "L"])].reset_index(drop=True)
    print(f"Αγώνες 2021-26 με μίξη & αποτέλεσμα W/L: {len(x)} · με τιμή «κριτές» {x.D_p.notna().sum()} · με O2.5 (3 γύρων) {(x.O_p.notna() & (x.sched_rounds == 3)).sum()}")

    # ---------------- Ε4 γκανιότα
    print("\n=== Ε4. Γκανιότα (διάμεση βιβλίων, κλείσιμο) ===")
    ml = (1 / x.f1_close_dec + 1 / x.f2_close_dec - 1)
    print(f"  νικητής (μέση βιβλίων)     {100 * ml.median():.1f}%")
    print(f"  «πάει στους κριτές» ναι/όχι  {100 * x.D_ov.median():.1f}%")
    print(f"  O/U 2.5 γύροι              {100 * x.O_ov.median():.1f}%")
    print("  (Pinnacle νικητής: ~4.0% από FightOdds)")

    # ---------------- Ε1 δομή
    print("\n=== Ε1. Πόσο εξαρτάται η διάρκεια από το «πόσο άνισος» είναι ο αγώνας (αγορά νικητή) ===")
    m = x.D_p.notna()
    for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.0)):
        fav = np.maximum(x.p, 1 - x.p)
        k = m & (fav >= lo) & (fav < hi)
        print(f"  φαβορί {int(lo * 100)}-{int(hi * 100)}%: n {k.sum():4d} · αγορά «κριτές» {100 * x.D_p[k].mean():.1f}% · πραγματικό {100 * x.dec[k].mean():.1f}%")
    X = np.c_[np.ones(m.sum()), x.gap_m[m]]
    bb, se = t3.fit(X[:, 1:], x.dec[m].values)
    print(f"  κλίση: P(κριτές) σε logit ανά +1 |logit νικητή|: {bb[0]:.3f} (t {bb[0] / se[0]:.1f})")
    print("  → ακόμα κι αν ξέραμε τέλεια το «πόσο άνισο», μετακινεί το «κριτές» λίγο· το «ΠΟΙΟΣ» κερδίζει δεν το μετακινεί καθόλου (συμμετρικό).")

    # ---------------- Ε2 γέφυρα ανισότητας
    print("\n=== Ε2. Γέφυρα: Δgap = |logit μίξης| − |logit αγοράς| πάνω στην αγορά γύρων ===")
    for nm, pc, z, k in (("κριτές", "D_p", "dec", m), ("O2.5 (3 γύρων)", "O_p", "o25", x.O_p.notna() & (x.sched_rounds == 3))):
        k = k & ~x.deb
        P_ = np.clip(x[pc][k].values, .02, .98)
        Z, G, Y = x[z][k].values, x.dgap[k].values, x.y[k].values
        bb, se = t3.fit(np.c_[lg(P_), G], Z)
        # εκτός δείγματος: εκπαίδευση άλλων ετών
        d = []
        for yy in sorted(set(Y)):
            tr, te = Y != yy, Y == yy
            b0 = t3.fit(np.c_[lg(P_[tr])], Z[tr])[0]
            b1 = t3.fit(np.c_[lg(P_[tr]), G[tr]], Z[tr])[0]
            q0 = sig(np.c_[np.ones(te.sum()), lg(P_[te])] @ b0) if len(b0) == 2 else sig(lg(P_[te]) * b0[0])
            q1 = sig(np.c_[np.ones(te.sum()), lg(P_[te]), G[te]] @ b1) if len(b1) == 3 else sig(np.c_[lg(P_[te]), G[te]] @ b1)
            d.append(LL(q1, Z[te]) - LL(q0, Z[te]))
        d = np.concatenate(d)
        print(f"  {nm:15s} n {k.sum()} · συντ. Δgap {bb[-1]:+.3f} (t {bb[-1] / se[-1]:+.1f}) · log-loss εκτός δείγματος διαφορά {d.mean():+.5f} (t {tst(d):+.1f}, αρνητικό = βοηθά)")
        for lo, hi in ((-9, -.3), (-.3, -.1), (-.1, .1), (.1, .3), (.3, 9)):
            kk = (G >= lo) & (G < hi)
            if kk.sum() >= 30:
                print(f"      Δgap {lo:+.1f}..{hi:+.1f}: n {kk.sum():4d} · αγορά ΝΑΙ {100 * P_[kk].mean():.1f}% · πραγματικό {100 * Z[kk].mean():.1f}% · διαφορά {100 * (Z[kk] - P_[kk]).mean():+.1f}")

    # ---------------- Ε3 κατευθυντικά props
    print("\n=== Ε3. Ίδια picks νικητή (μίξη − αγορά ≥ 5 πόντοι, χωρίς πρωτοεμφ.), παιγμένα αλλού ===")
    Wd = fighter_props(b, 11, " wins by decision", True)
    Wi = fighter_props(b, 10, " wins inside distance", True)
    pick1 = (x.q - x.p >= .05) & ~x.deb
    pick2 = (x.p - x.q >= .05) & ~x.deb
    rows = []
    for side, k in ((1, pick1), (2, pick2)):
        s = x[k].copy()
        s["bname"] = s["f1"] if side == 1 else s["f2"]   # ΟΝΟΜΑ UFC (η σειρά του BFO είναι ανάποδη στους μισούς)
        s["oname"] = s["f2"] if side == 1 else s["f1"]
        s["won"] = (s.f1_result == ("W" if side == 1 else "L"))
        s["ml"] = s.f1_close_dec if side == 1 else s.f2_close_dec
        s["side"] = side
        rows.append(s)
    S = pd.concat(rows, ignore_index=True)

    def attach(S, T, tag):
        T = T.copy()
        out = []
        for i, r in S.iterrows():
            c = T[T.matchup_id == r.matchup_id]
            if not len(c) or pd.isna(r.bname):
                out.append((np.nan, np.nan, np.nan)); continue
            full, last = str(r.bname), str(r.bname).split()[-1]
            olast = str(r.oname).split()[-1]
            hit = c[c.who.isin([full, last])]
            if len(hit) != 1:
                hit = c[c.who.map(lambda s: (full.endswith(s) or s.endswith(last)) and not (str(r.oname).endswith(s) or s.endswith(olast)))]
            out.append(tuple(hit[["yes", "yes_b", "ov"]].iloc[0]) if len(hit) == 1 else (np.nan, np.nan, np.nan))
        S[[tag, tag + "_b", tag + "_ov"]] = pd.DataFrame(out, index=S.index)
        return S

    S = attach(S, Wd, "wd")
    S = attach(S, Wi, "wi")
    S["won_dec"] = S.won & (S.method_grp == "DEC")
    S["won_fin"] = S.won & (S.method_grp != "DEC")
    k = S.wd.notna() & S.wi.notna()
    T = S[k]
    if os.environ.get("T20_DUMP"):
        T.to_csv(os.environ["T20_DUMP"], index=False)
    print(f"  picks 2021-26 με τιμές και στα δύο props: {k.sum()} (από {len(S)})")
    print(f"  ΕΛΕΓΧΟΣ συνέπειας: 1/νικητής {100 * (1 / T.ml).mean():.1f}% vs 1/«με κριτές» + 1/«πριν λήξη» {100 * (1 / T.wd + 1 / T.wi).mean():.1f}% (πρέπει ≈, λίγο πάνω λόγω γκανιότας)")

    def r_(win, dec):
        v = np.where(win, dec - 1, -1.0)
        return f"ROI {100 * v.mean():+5.1f}% (SE {100 * v.std() / np.sqrt(len(v)):.1f}) · μον {v.sum():+6.1f}"
    print(f"  νικητής (μέση βιβλίων κλεισ.)        {r_(T.won.values, T.ml.values)}")
    print(f"  «κερδίζει με κριτές»  διάμεση         {r_(T.won_dec.values, T.wd.values)}")
    print(f"  «κερδίζει με κριτές»  καλύτερη        {r_(T.won_dec.values, T.wd_b.values)}")
    print(f"  «κερδίζει πριν λήξη»  διάμεση         {r_(T.won_fin.values, T.wi.values)}")
    print(f"  «κερδίζει πριν λήξη»  καλύτερη        {r_(T.won_fin.values, T.wi_b.values)}")
    print(f"  γκανιότα ναι/όχι: «με κριτές» {100 * T.wd_ov.median():.1f}% · «πριν λήξη» {100 * T.wi_ov.median():.1f}%")
    # πώς κερδίζουν τα picks μας vs τι περιμένει η αγορά
    imp_d, imp_i = 1 / T.wd, 1 / T.wi
    sc = (imp_d + imp_i)
    print(f"  τα picks μας κερδίζουν: {100 * T.won.mean():.1f}% (αγορά νικητή {100 * (1 / T.ml).mean():.1f}%)")
    print(f"     με κριτές {100 * T.won_dec.mean():.1f}% vs αγορά {100 * (imp_d / sc * (1 / T.ml)).mean():.1f}% (κανονικοποιημένη) · "
          f"πριν λήξη {100 * T.won_fin.mean():.1f}% vs {100 * (imp_i / sc * (1 / T.ml)).mean():.1f}%")
    for yy, g in T.groupby("y"):
        v1 = np.where(g.won, g.ml - 1, -1.0); v2 = np.where(g.won_dec, g.wd_b - 1, -1.0); v3 = np.where(g.won_fin, g.wi_b - 1, -1.0)
        print(f"     {yy}: n {len(g):3d} · νικητής {v1.sum():+5.1f} · με κριτές(καλ.) {v2.sum():+5.1f} · πριν λήξη(καλ.) {v3.sum():+5.1f}")


if __name__ == "__main__":
    main()
