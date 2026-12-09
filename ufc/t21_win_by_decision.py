"""UFC τεστ 21 (9/12, ορισμός εγκρίθηκε από Στέλιο «Ναι, τρέξε το»): «Χ κερδίζει με κριτές» για τα picks νικητή — Μέρος 1, έλεγχος αντοχής.

Ορισμός (πριν το τρέξιμο):
  Picks: ΦΟΡΜΟΥΛΑ ΠΡΟΒΑΣ — μηχανή 6 μηχανισμών (walk-forward, όπως τ19), μίξη με ΣΤΑΘΕΡΑ βάρη κλεισίματος 0.995·logit(αγορά) + 0.362·logit(μηχανή),
         κατώφλι 5 πόντοι, χωρίς πρωτοεμφανιζόμενους. 2021-26 (όσο υπάρχουν props).
  Τιμές: κλείσιμο 7 αμερικανικών βιβλίων, «Χ wins by decision» (διάμεση & καλύτερη) και «Χ wins inside distance» (για το μερίδιο της αγοράς).
  Εκδοχή Α: αγορά = μέση αμερικανικών βιβλίων (f1_p_close). Εκδοχή Β: αγορά = Pinnacle κλείσιμο (FightOdds), ROI νικητή σε τιμή Pinnacle.
  Αγορά «νίκη με κριτές» για τον μαχητή = P(νίκη, χωρίς γκανιότα) × μερίδιο κριτών [ (1/με κριτές) / (1/με κριτές + 1/πριν λήξη) ].
  Ομάδα ελέγχου: ΟΛΕΣ οι πλευρές χωρίς pick (χωρίς πρωτοεμφ.), ζυγισμένες στην κατανομή τιμών των picks (ζώνες 5 πόντων).
  ΠΕΡΝΑ αν ΚΑΙ ΤΑ 4: (1) έξτρα νίκες με κριτές t ≥ 2 · (2) ROI «με κριτές» διάμεση > ROI νικητή, ίδιοι αγώνες · (3) ≥4/6 χρονιές θετικές («με κριτές»)
                     · (4) έξτρα νίκες με κριτές picks > ομάδα ελέγχου.
"""
import html
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from t16_setup import SIX, load, lg, sig  # noqa: E402
from t2_age_repl import DATA  # noqa: E402
from t6_rounds_style import BOOKS, dec_  # noqa: E402
from t11_level_select import engine_wf  # noqa: E402
from t19_pinnacle import pinnacle  # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
WA, WE, THR = 0.995, 0.362, 0.05


def fighter_props(b, pt, suffix):
    x = b[b.prop_type == pt].copy()
    neg = x.label.str.startswith("Not ")
    x["who"] = np.where(neg, x.label.str[4:].str.replace(r" (by decision|inside distance)$", "", regex=True), x.label.str.replace(suffix + "$", "", regex=True))
    x["neg"], x["dec"] = neg, dec_(x.odds)
    g = x[~x.neg].groupby(["matchup_id", "who", "book"]).dec.last()
    return g.groupby(["matchup_id", "who"]).agg(["median", "max"])


def find(T, mid, me, opp):
    try:
        c = T.loc[mid]
    except KeyError:
        return None
    me, opp = str(me), str(opp)
    last, olast = me.split()[-1], opp.split()[-1]
    for cand in ([w for w in c.index if w in (me, last)],
                 [w for w in c.index if (me.endswith(w) or w.endswith(last)) and not (opp.endswith(w) or w.endswith(olast))]):
        if len(cand) == 1:
            return c.loc[cand[0]]
    return None


def main():
    o, D, w = load("ufc_features_causal.csv")
    y = o.y.values
    qe = np.clip(engine_wf(D, SIX, w, y), 1e-4, 1 - 1e-4)
    deb = (o.f1_n_prev.values == 0) | (o.f2_n_prev.values == 0)
    P = pinnacle(o)
    pinC = (1 / P[:, 2]) / (1 / P[:, 2] + 1 / P[:, 3])
    F = pd.read_csv(DATA / "ufc_fights_odds.csv", usecols=["fight_url", "matchup_id", "method_grp"])
    o = o.drop(columns=[c for c in ("matchup_id", "method_grp") if c in o.columns]).merge(F, on="fight_url", how="left")
    b = pd.read_csv(DATA / "bfo_book_odds.csv", low_memory=False)
    b = b[b.book.isin(BOOKS) & b.prop_type.notna()].copy()
    b["label"] = b.label.map(html.unescape)
    Wd, Wi = fighter_props(b, 11, " wins by decision"), fighter_props(b, 10, " wins inside distance")

    rows = []
    for i in np.where((y >= 2021) & ~deb & o.f1_result.isin(["W", "L"]).values & o.matchup_id.notna().values)[0]:
        r = o.iloc[i]
        for side in (1, 2):
            me, opp = (r.f1, r.f2) if side == 1 else (r.f2, r.f1)
            d, k = find(Wd, r.matchup_id, me, opp), find(Wi, r.matchup_id, me, opp)
            if d is None or k is None:
                continue
            won = r.f1_result == ("W" if side == 1 else "L")
            rows.append(dict(i=i, y=r.y, side=side, me=me, opp=opp, date=r.date, won=won, won_dec=won and r.method_grp == "DEC",
                             pA=r.f1_p_close if side == 1 else 1 - r.f1_p_close, mlA=r.f1_close_dec if side == 1 else r.f2_close_dec,
                             pB=pinC[i] if side == 1 else 1 - pinC[i], mlB=P[i, 2] if side == 1 else P[i, 3],
                             qe=qe[i] if side == 1 else 1 - qe[i], wd=d["median"], wd_b=d["max"], wi=k["median"]))
    S = pd.DataFrame(rows)
    S["share"] = (1 / S.wd) / (1 / S.wd + 1 / S.wi)
    print(f"Πλευρές 2021-26 με τιμές «με κριτές» & «πριν λήξη» (χωρίς πρωτοεμφ.): {len(S)} από {len(set(S.i))} αγώνες")
    print("Έλεγχος 3 τυχαίων γραμμών:")
    print(S.sample(3, random_state=1)[["date", "me", "opp", "won", "won_dec", "pA", "wd", "wi", "share"]].to_string(index=False))

    for ver, pc, mlc in (("Α · αγορά = μέση αμερικανικών βιβλίων", "pA", "mlA"), ("Β · αγορά = Pinnacle κλείσιμο", "pB", "mlB")):
        s = S[S[pc].notna() & S[mlc].notna()].copy()
        pm = s[pc].clip(.01, .99)
        s["q"] = sig(WA * lg(pm) + WE * lg(s.qe))
        s["pick"] = s.q - pm >= THR
        s["mkt_dec"] = pm * s.share
        s["ex"] = s.won_dec.astype(float) - s.mkt_dec
        s["band"] = (pm * 20).astype(int)
        k = s[s.pick]
        n = len(k)
        if os.environ.get("T21_DUMP"):
            k.assign(ver=ver[0]).to_csv(os.environ["T21_DUMP"] + ver[0] + ".csv", index=False)
        t = k.ex.mean() / (k.ex.std() / np.sqrt(n))
        roi = lambda win, dd: np.where(win, dd - 1, -1.0)
        rd, rdb, rm = roi(k.won_dec, k.wd), roi(k.won_dec, k.wd_b), roi(k.won, k[mlc])
        # ομάδα ελέγχου ζυγισμένη στις ζώνες τιμής των picks
        c = s[~s.pick]
        cb = c.groupby("band").ex.mean()
        wts = k.band.value_counts()
        ctrl = sum(cb.get(bd, np.nan) * nn for bd, nn in wts.items() if bd in cb.index) / wts[wts.index.isin(cb.index)].sum()
        cdiff = k.ex.values - k.band.map(cb).values
        cdiff = cdiff[np.isfinite(cdiff)]
        tc = cdiff.mean() / (cdiff.std() / np.sqrt(len(cdiff)))
        by = pd.DataFrame({"y": k.y.values, "dec": rd, "ml": rm}).groupby("y").sum()
        pos = (by.dec > 0).sum()
        print(f"\n=== Εκδοχή {ver} ===")
        print(f"  picks: {n} · κερδίζουν {100 * k.won.mean():.1f}% (αγορά {100 * pm[s.pick].mean():.1f}%) · με κριτές {100 * k.won_dec.mean():.1f}% (αγορά {100 * k.mkt_dec.mean():.1f}%)")
        print(f"  (1) έξτρα νίκες με κριτές: {100 * k.ex.mean():+.1f} πόντοι (t {t:+.2f})  → {'✔' if t >= 2 else '✗'}")
        print(f"  (2) ROI «με κριτές» διάμεση {100 * rd.mean():+.1f}% (SE {100 * rd.std() / np.sqrt(n):.1f}, μον {rd.sum():+.1f}) · καλύτερη {100 * rdb.mean():+.1f}% · "
              f"νικητής {100 * rm.mean():+.1f}% (SE {100 * rm.std() / np.sqrt(n):.1f}, μον {rm.sum():+.1f})  → {'✔' if rd.mean() > rm.mean() else '✗'}")
        print(f"  (3) χρονιές θετικές «με κριτές» (διάμεση): {pos}/{len(by)}  → {'✔' if pos >= 4 else '✗'}")
        print("      " + " · ".join(f"{yy}: κριτές {r_.dec:+.1f} / νικητής {r_.ml:+.1f}" for yy, r_ in by.iterrows()))
        print(f"  (4) ομάδα ελέγχου (όλες οι άλλες πλευρές, ίδιες ζώνες τιμής, n {len(c)}): έξτρα νίκες με κριτές {100 * ctrl:+.1f} πόντοι · "
              f"picks − έλεγχος {100 * cdiff.mean():+.1f} (t {tc:+.2f})  → {'✔' if cdiff.mean() > 0 else '✗'}")
        rc = roi(c.won_dec, c.wd)
        print(f"      (πληροφοριακά: ομάδα ελέγχου ROI «με κριτές» διάμεση {100 * rc.mean():+.1f}%, n {len(c)})")
        ok = (t >= 2) and (rd.mean() > rm.mean()) and (pos >= 4) and (cdiff.mean() > 0)
        print(f"  ΣΥΝΟΛΟ: {'ΠΕΡΝΑ (και τα 4)' if ok else 'ΔΕΝ ΠΕΡΝΑ'}")


if __name__ == "__main__":
    main()
