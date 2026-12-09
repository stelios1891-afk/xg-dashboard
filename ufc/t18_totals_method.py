"""UFC τεστ 18: δική της μηχανή συνόλων, χωριστά KO και υποταγές, χρόνος τελειώματος. Over/Under 2.5 και 1.5, αγώνες 3 γύρων.

Ορισμένα από πριν (Στέλιος 6/11):
  Δείγμα: και οι δύο με ≥3 αγώνες UFC, εκπαίδευση και κρίση. Κρίση στις τιμές κλεισίματος 7 αμερικανικών βιβλίων 2021-26.
  Στοιχεία μαχητή μόνο από πριν: ποσοστό νικών/ηττών με KO και με υποταγή, τέλος στον 1ο γύρο, μέση διάρκεια (συρρίκνωση προς τη μέση <2017).
  Ομάδες: KO (ρίχνει × τρώει του αντιπάλου), υποταγές (το ίδιο + προσπάθειες), χρόνος, ρυθμός (χτυπήματα, καταρρίψεις), κατηγορία, ηλικία,
  διαφορά δυνάμεων (|logit| νικητή + φαβορί τελειώνει × αουτσάιντερ τελειώνεται).
  Μίξη: α + β·logit(αγορά) + γ·logit(μηχανή), LOSO 2021-26, walk-forward δίπλα.
  ΠΕΡΝΑ: log-loss από την αγορά t ≤ −2 ΚΑΙ ROI ≥5 πόντων θετικό με περιθώριο 4.7% ΚΑΙ ≥4/6 χρονιές θετικές. Η χειρότερη τιμή δείχνει την αντοχή.
  Μηχανισμός: bootstrap βραδιάς ≥90% ΚΑΙ placebo ≥95% ΚΑΙ επιλογή μόνο με παρελθόν ≥3/5 χρονιές. Reality Check έναντι αγοράς.
Θέλει UFC_DATA και T18_CACHE.
"""
import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import pickle
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

import t3_mechanisms as t3
from t2_age_repl import DATA
from t17_totals_engine import LLf, YEARS, bets, data, engine, mix, props, roi, tstat

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 70)
lg, sig = t3.lg, t3.sig
GROUPS = {"KO": ["X_ko_cross", "X_ko_w", "X_ko_l", "S_kd15"], "υποταγές": ["X_sub_cross", "X_sub_w", "X_sub_l", "S_sub15"], "χρόνος": ["X_time", "X_r1", "S_dec_r"],
          "ρυθμός": ["S_slpm", "S_sapm", "S_td15"], "κατηγορία": ["S_lbs", "S_women"], "ηλικία": ["S_age_max"], "διαφορά δυνάμεων": ["S_gap", "X_fav_fin"]}
NAMES = list(GROUPS)
ALL = [c for g in GROUPS.values() for c in g]
FULL = (1 << len(NAMES)) - 1
N_PL, N_BOOT, WORKERS, VIG, MIN_N = 40, 1000, 4, .047, 3
CACHE = os.environ.get("T18_CACHE", "t18_cache.pkl")
cols_of = lambda m: [c for i, n in enumerate(NAMES) if m >> i & 1 for c in GROUPS[n]]
label = lambda m: " + ".join(n for i, n in enumerate(NAMES) if m >> i & 1)
size = lambda m: bin(m).count("1")
_G = {}


def method_features():
    F = pd.read_csv(DATA / "ufc_fights.csv")
    F["d"] = pd.to_datetime(F.date)
    rows = []
    for me in ("f1", "f2"):
        won, lost = F.f1_result == ("W" if me == "f1" else "L"), F.f1_result == ("L" if me == "f1" else "W")
        ko, sb = F.method_grp == "KO", F.method_grp == "SUB"
        rows.append(pd.DataFrame({"fid": F.index, "d": F.d, "fighter": F[me], "ko_w": (won & ko).astype(float), "ko_l": (lost & ko).astype(float), "sub_w": (won & sb).astype(float), "sub_l": (lost & sb).astype(float),
                                  "r1": ((ko | sb) & (F.end_round == 1)).astype(float), "t": F.fight_time_s.astype(float)}))
    L = pd.concat(rows).sort_values(["d", "fid"], kind="stable").reset_index(drop=True)
    g = L.groupby("fighter", sort=False)
    n, K = g.cumcount(), 3.0
    early = L.d < "2017"
    feats = {}
    for c in ("ko_w", "ko_l", "sub_w", "sub_l", "r1"):
        feats[c] = (g[c].cumsum() - L[c] + L.loc[early, c].mean() * K) / (n + K)
    tv = L.t.fillna(0.0)
    tn = L.t.notna().astype(float)
    feats["time"] = (tv.groupby(L.fighter).cumsum() - tv + L.loc[early, "t"].mean() * K) / (tn.groupby(L.fighter).cumsum() - tn + K)
    for c, v in feats.items():
        L["m_" + c] = v
    E = F[["fight_url"]].copy()
    cols = ["m_" + c for c in feats]
    for me in ("f1", "f2"):
        sub = L.merge(F[[me]].rename(columns={me: "fighter"}).reset_index().rename(columns={"index": "fid"}), on=["fid", "fighter"])
        E = E.join(sub.drop_duplicates("fid").set_index("fid")[cols].add_prefix(me + "_"))
    return E


def build():
    o = data().merge(method_features(), on="fight_url")
    o = o[(o.f1_n_prev >= MIN_N) & (o.f2_n_prev >= MIN_N)].reset_index(drop=True)
    a, b = "f1_m_", "f2_m_"
    for c in ("ko", "sub"):
        o[f"X_{c}_w"] = o[f"{a}{c}_w"] + o[f"{b}{c}_w"]
        o[f"X_{c}_l"] = o[f"{a}{c}_l"] + o[f"{b}{c}_l"]
        o[f"X_{c}_cross"] = o[f"{a}{c}_w"] * o[f"{b}{c}_l"] + o[f"{b}{c}_w"] * o[f"{a}{c}_l"]
    o["X_time"], o["X_r1"] = o[a + "time"] + o[b + "time"], o[a + "r1"] + o[b + "r1"]
    fav1 = (o.f1_p_close >= .5).values
    fw = lambda s: o[f"{s}_m_ko_w"] + o[f"{s}_m_sub_w"]
    fl = lambda s: o[f"{s}_m_ko_l"] + o[f"{s}_m_sub_l"]
    o["X_fav_fin"] = np.where(fav1, fw("f1") * fl("f2"), fw("f2") * fl("f1"))
    return o


def init(path):
    _G.update(pickle.load(open(path + ".input", "rb")))


def job(key):
    mk, kind = key[0], key[1]
    G = _G[mk]
    D, z, y, idx = G["D"], G["z"], G["y"], G["idx"]
    if kind == "c":
        qe = engine(D, cols_of(key[2]), z, y)
    else:
        g = GROUPS[key[2]]
        rng = np.random.default_rng(100 * NAMES.index(key[2]) + key[3] + (0 if mk == "O25" else 5000))
        D2 = D.copy()
        for Y in np.unique(y):
            i = np.where(y == Y)[0]
            D2.iloc[i, [D2.columns.get_loc(c) for c in g]] = D.iloc[rng.permutation(i)][g].values
        qe = engine(D2, ALL, z, y)
    return key, qe[idx].astype(np.float32)


def main():
    o = build()
    P = props()
    print("ΕΛΕΓΧΟΣ στοιχείων, γνωστοί μαχητές (ποσοστό νικών με KO / υποταγή, τελευταίος αγώνας 2024+):")
    for f in ("Islam Makhachev", "Alex Pereira", "Sean Strickland"):
        r = o[(o.f1 == f) | (o.f2 == f)].sort_values("date")
        if len(r):
            r = r.iloc[-1]
            s = "f1" if r.f1 == f else "f2"
            print(f"  {f} {r.date}: αγώνες πριν {r[s + '_n_prev']:.0f} · KO νίκες {r[s + '_m_ko_w']:.2f} · υποταγή νίκες {r[s + '_m_sub_w']:.2f} · ήττες KO {r[s + '_m_ko_l']:.2f} · μέση διάρκεια {r[s + '_m_time'] / 60:.1f}′")
    inp = {}
    for mk in P:
        j = o[["matchup_id", "y"]].reset_index().merge(P[mk], on="matchup_id")
        j = j[j.y >= 2021].drop_duplicates("index")
        inp[mk] = dict(D=o[ALL], z=o[f"out_{mk}"].values, y=o.y.values, idx=j["index"].values, pm=j.p.clip(.02, .98).values, yy=j.y.values)
    pickle.dump(inp, open(CACHE + ".input", "wb"))
    R = pickle.load(open(CACHE, "rb")) if os.path.exists(CACHE) else {}
    todo = [(mk, "c", m) for mk in P for m in range(1, FULL + 1)] + [(mk, "p", n, i) for mk in P for n in NAMES for i in range(N_PL)]
    todo = [k for k in todo if k not in R]
    print(f"αγώνες 3 γύρων 2008+, και οι δύο ≥{MIN_N}: {len(o)} · υπόλοιπες μηχανές {len(todo)}", flush=True)
    if todo:
        with ProcessPoolExecutor(WORKERS, initializer=init, initargs=(CACHE,)) as ex:
            fs = [ex.submit(job, k) for k in todo]
            for n, f in enumerate(as_completed(fs), 1):
                k, q = f.result()
                R[k] = q
                if n % 100 == 0 or n == len(todo):
                    pickle.dump(R, open(CACHE, "wb"))
                    print(f"  {n}/{len(todo)}", flush=True)

    K = list(range(1, FULL + 1))
    for mk in P:
        G = inp[mk]
        j = o[["matchup_id", "date", "y"]].iloc[G["idx"]].reset_index(drop=True).merge(P[mk], on="matchup_id", how="left")
        z, yy, pm = G["z"][G["idx"]], G["yy"], G["pm"]
        dyV, dnV = 1 / (pm * (1 + VIG)), 1 / ((1 - pm) * (1 + VIG))
        Qe = {m: np.asarray(R[(mk, "c", m)], float) for m in K}
        print(f"\n\n================ {mk}: {len(z)} αγώνες 2021-26 · Over έγινε {z.mean():.3f} · αγορά {pm.mean():.3f} ================")
        L0 = LLf(pm, z)
        Ql = {m: mix(pm, Qe[m], z, yy) for m in K}
        Qw = {m: mix(pm, Qe[m], z, yy, False) for m in K}
        LL = np.array([LLf(Ql[m], z) for m in K])
        s0 = LL.mean(1)
        print(f"αγορά log-loss {L0.mean():.4f} · τυφλό Over: 4.7% {roi(np.where(z == 1, dyV - 1, -1.0), yy)} · διάμεση {roi(np.where(z == 1, j.dy.values - 1, -1.0), yy)}")
        rows = []
        for m in K:
            rows.append(dict(φόρμουλα=label(m), μηχ=size(m), μηχανή=LLf(Qe[m], z).mean(), LL=s0[m - 1], διαφ=(LL[m - 1] - L0).mean(), t=tstat(LL[m - 1] - L0), **roi(bets(Ql[m], pm, dyV, dnV, z), yy),
                             ROI_χειρ=roi(bets(Ql[m], pm, j.dy_w.values, j.dn_w.values, z), yy).get("ROI")))
        T = pd.DataFrame(rows).sort_values("LL")
        T.to_csv(DATA / f"t18_combos_{mk}.csv", index=False)
        print("\n--- μίξη LOSO, ROI ≥5 πόντων με περιθώριο 4.7%, 12 πρώτες με log-loss ---")
        print(T.head(12).round(4).to_string(index=False))
        print(f"πληρούν το κριτήριο (t ≤ −2, ROI 4.7% > 0, ≥4/6): {((T.t <= -2) & (T.ROI > 0) & (T.χρ.fillna('0').str[0].astype(int) >= 4)).sum()} από {len(T)} · t ≤ −2 μόνο: {(T.t <= -2).sum()}")

        for nm, m in (("ΠΛΗΡΗΣ", FULL), ("ΠΡΩΤΗ", K[int(s0.argmin())])):
            print(f"\n--- {nm}: {label(m)} ---")
            print(f"  μηχανή μόνη log-loss {LLf(Qe[m], z).mean():.4f} · βάρη (σταθερό, αγορά, μηχανή): {np.round(t3.fit(np.c_[np.ones(len(z)), lg(pm), lg(np.clip(Qe[m], 1e-4, 1 - 1e-4))], z)[0], 3)}")
            for thr in (.03, .05, .08):
                print(f"  κατώφλι {int(thr * 100)}: 4.7% {roi(bets(Ql[m], pm, dyV, dnV, z, thr), yy)} · χειρότερη {roi(bets(Ql[m], pm, j.dy_w.values, j.dn_w.values, z, thr), yy)}")
            w5 = yy >= 2022
            print(f"  walk-forward 2022-26: LL {LLf(Qw[m][w5], z[w5]).mean():.4f} vs αγορά {L0[w5].mean():.4f} t {tstat(LLf(Qw[m][w5], z[w5]) - L0[w5]):+.2f} · 4.7% {roi(bets(Qw[m][w5], pm[w5], dyV[w5], dnV[w5], z[w5]), yy[w5])}")

        ev, _ = pd.factorize(j.date)
        E = ev.max() + 1
        nE = np.bincount(ev, minlength=E).astype(float)
        aL = np.array([np.bincount(ev, a, minlength=E) for a in LL])
        a0 = np.bincount(ev, L0, minlength=E)
        Wt = np.random.default_rng(18).multinomial(E, np.ones(E) / E, N_BOOT).astype(float)
        den = Wt @ nE
        bL = (Wt @ aL.T) / den[:, None]
        b0 = (Wt @ a0) / den
        d = L0.mean() - s0
        V, Vb = d.max(), ((b0[:, None] - bL) - d).max(1)
        print(f"\nReality Check: καλύτερη έναντι αγοράς {V:+.5f} · p {(Vb >= V).mean():.3f} · η πρώτη πρώτη στο {(bL.argmin(1) == s0.argmin()).mean():.1%} · η πλήρης νικά την αγορά στο {(bL[:, FULL - 1] < b0).mean():.1%}")

        sel = {}
        for Y in YEARS[1:]:
            h = yy < Y
            if Y == YEARS[1]:
                sc = [LLf(sig(Zm @ t3.fit(Zm, z[h])[0]), z[h]).mean() for Zm in (np.c_[np.ones(h.sum()), lg(pm[h]), lg(np.clip(Qe[m][h], 1e-4, 1 - 1e-4))] for m in K)]
            else:
                sc = [LLf(mix(pm[h], Qe[m][h], z[h], yy[h]), z[h]).mean() for m in K]
            sel[Y] = K[int(np.nanargmin(sc))]
            print(f"  επιλογή {Y}: {label(sel[Y])}")
        qs = np.full(len(z), np.nan)
        for Y, m in sel.items():
            qs[yy == Y] = Qw[m][yy == Y]
        w5 = yy >= 2022
        print(f"  επιλογή με παρελθόν 2022-26: LL {LLf(qs[w5], z[w5]).mean():.4f} vs αγορά {L0[w5].mean():.4f} t {tstat(LLf(qs[w5], z[w5]) - L0[w5]):+.2f} · 4.7% {roi(bets(qs[w5], pm[w5], dyV[w5], dnV[w5], z[w5]), yy[w5])}")

        print("\n--- μηχανισμοί ---")
        rows = []
        for g, n in enumerate(NAMES):
            pr = [(m - 1, (m ^ (1 << g)) - 1) for m in K if m >> g & 1 and m ^ (1 << g)]
            A, B = [a for a, _ in pr], [b for _, b in pr]
            bs = (bL[:, A] - bL[:, B]).mean(1)
            wo = FULL ^ (1 << g)
            real = s0[wo - 1] - s0[FULL - 1]
            pl = np.array([s0[wo - 1] - LLf(mix(pm, np.asarray(R[(mk, "p", n, i)], float), z, yy), z).mean() for i in range(N_PL)])
            yrs = sum(sel[Y] >> g & 1 for Y in sel)
            rows.append(dict(μηχανισμός=n, δ_LL=round((s0[A] - s0[B]).mean(), 5), Π_βελτ=(bs < 0).mean(), αληθινό=round(real, 5), placebo95=round(np.quantile(pl, .95), 5), πάνω_από_placebo=(pl < real).mean(), χρονιές=yrs,
                             ΠΕΡΝΑ=bool((bs < 0).mean() >= .9 and (pl < real).mean() >= .95 and yrs >= 3)))
        print(pd.DataFrame(rows).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
