"""UFC τεστ 22 (9/12, Στέλιος «ωραια τρεξτο»): ΝΕΟΙ μηχανισμοί για σύνολα γύρων, πάνω στη μηχανή του τεστ 18.

Ίδιο πλαίσιο με τ18: αγώνες 3 γύρων, και οι δύο ≥3 αγώνες UFC, κρίση στις τιμές κλεισίματος 7 αμερικανικών βιβλίων 2021-26 (διάμεση, χωρίς γκανιότα),
O2.5 και O1.5. Μηχανή = ridge logistic ανά χρονιά με όλες τις προηγούμενες (t17.engine). Μίξη α + β·logit(αγορά) + γ·logit(μηχανή), LOSO 2021-26.
Όλες οι μεταβλητές ΜΟΝΟ από πριν τον αγώνα (σωρευτικά της καριέρας ως τον προηγούμενο αγώνα, συρρίκνωση προς τη μέση).

ΝΕΟΙ ΜΗΧΑΝΙΣΜΟΙ (ορισμός πριν το τρέξιμο):
  1 σαγόνι:   χτυπήματα στο κεφάλι που έχει ΔΕΧΤΕΙ σε όλη την καριέρα (log, άθροισμα 2 μαχητών) · KO/TKO ήττες τελευταίων 730 ημερών (άθροισμα)
              · νοκ ντάουν που έχει δεχτεί ανά 100 σημαντικά χτυπήματα που δέχτηκε (συρρ. K=100 χτυπήματα), άθροισμα
  2 δύναμη:   νοκ ντάουν που ρίχνει ανά 100 σημαντικά που βρίσκουν (συρρ. K=100) · ποσοστό κεφαλιού στα σημαντικά που βρίσκουν · ακρίβεια από απόσταση
              · ΔΙΑΣΤΑΥΡΩΣΗ δύναμη(Α)×σαγόνι-νοκντάουν(Β) + δύναμη(Β)×σαγόνι(Α)
  3 τύπος πάλης: χτυπήματα στο έδαφος ανά λεπτό ελέγχου (συρρ. K=5′) · προσπάθειες υποταγής ανά λεπτό ελέγχου (συρρ. K=5′) · μερίδιο χρόνου ελέγχου
  4 αντοχή 3ου γύρου: σημαντικά 3ου γύρου / σημαντικά 1ου γύρου στους παλιούς αγώνες που έφτασαν 3ο γύρο (συρρ. K=40 χτυπήματα), άθροισμα
  5 κλουβί Apex: Λας Βέγκας από 30/5/2020 και (Fight Night ή πριν 1/7/2021)
  6 υψόμετρο: Πόλη του Μεξικού, Σολτ Λέικ Σίτι, Ντένβερ, Αλμπουκέρκη
  7 διαιτητής: ποσοστό KO/TKO και ποσοστό τελειωμάτων στους ΠΡΟΗΓΟΥΜΕΝΟΥΣ αγώνες του (συρρ. K=30 αγώνες)
  8 αντικαταστάτης/ζύγισμα: αντικαταστάτης ≤14 μέρες (Wikipedia, τ7) · απέτυχε το ζύγισμα (οποιοσδήποτε)
ΦΟΡΜΟΥΛΕΣ: βάση τ18 (πλήρης) · βάση + κάθε νέος μηχανισμός · βάση + όλοι οι νέοι.
ΠΕΡΝΑ (φόρμουλα): log-loss μίξης vs αγορά t ≤ −2 ΚΑΙ ROI ≥5 πόντων θετικό με γκανιότα Pinnacle 3.9% ΚΑΙ ≥4/6 χρονιές θετικές (4.7% δίπλα για σύγκριση με τ18).
ΠΕΡΝΑ (μηχανισμός): βελτίωση log-loss έναντι βάσης σε bootstrap βραδιάς ≥90% ΚΑΙ πάνω από placebo (ανακάτεμα μέσα στη χρονιά, 20) ≥95% ΚΑΙ ≥4/6 χρονιές.
Θέλει UFC_DATA. Cache: T22_CACHE.
"""
import os

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import pickle
import re
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

import t3_mechanisms as t3
from t2_age_repl import DATA
from t17_totals_engine import LLf, engine, mix, props, roi, bets, tstat
from t18_totals_method import ALL as BASE, build
from t7_wiki import flag

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
lg, sig = t3.lg, t3.sig
NEW = {"σαγόνι": ["S_head_abs", "S_kol_recent", "S_kd_abs_r"],
       "δύναμη": ["S_kd_r", "S_head_share", "S_dist_acc", "X_power_chin"],
       "τύπος πάλης": ["S_gnp", "S_subpc", "S_ctrl_share"],
       "αντοχή 3ου": ["S_fade"],
       "κλουβί Apex": ["C_apex"],
       "υψόμετρο": ["C_alt"],
       "διαιτητής": ["R_ko", "R_fin"],
       "αντικ./ζύγισμα": ["C_short", "C_miss"]}
NAMES = list(NEW)
ALLNEW = [c for g in NEW.values() for c in g]
VIGS = (.039, .047)
N_PL, N_BOOT, WORKERS = 20, 1000, 4
CACHE = os.environ.get("T22_CACHE", "t22_cache.pkl")
_G = {}


def of(s):
    m = re.match(r"(\d+) of (\d+)", str(s))
    return (int(m.group(1)), int(m.group(2))) if m else (np.nan, np.nan)


def round_fade():
    """σημαντικά 1ου και 3ου γύρου ανά (αγώνας, μαχητής), για αγώνες που έφτασαν 3ο γύρο."""
    R = pd.read_csv(DATA / "raw" / "ufc_fight_stats.csv")
    R["EVENT"], R["FIGHTER"], R["BOUT"] = R.EVENT.str.strip(), R.FIGHTER.str.strip(), R.BOUT.str.strip()
    R["rn"] = pd.to_numeric(R.ROUND.str.extract(r"(\d+)")[0], errors="coerce")
    R["sig"] = R["SIG.STR."].map(lambda s: of(s)[0])
    P = R[R.rn.isin([1, 3])].pivot_table(index=["EVENT", "BOUT", "FIGHTER"], columns="rn", values="sig", aggfunc="sum").dropna().reset_index()
    P.columns = ["EVENT", "BOUT", "FIGHTER", "r1", "r3"]
    return P


def fighter_long(F):
    """Μία γραμμή ανά (αγώνας, μαχητής) με ό,τι έκανε και ό,τι δέχτηκε."""
    rows = []
    for me, op in (("f1", "f2"), ("f2", "f1")):
        lost_ko = (F.method_grp == "KO") & (F.f1_result == ("L" if me == "f1" else "W"))
        rows.append(pd.DataFrame({
            "fid": F.index, "d": F.d, "fighter": F[me], "event": F.event.str.strip(), "opp": F[op],
            "head_abs": F[f"{op}_head"], "sig_abs": F[f"{op}_sig"], "kd_abs": F[f"{op}_kd"], "ko_l": lost_ko.astype(float),
            "kd": F[f"{me}_kd"], "sig": F[f"{me}_sig"], "head": F[f"{me}_head"], "dist": F[f"{me}_dist"], "dist_att": F[f"{me}_dist_att"],
            "ground": F[f"{me}_ground"], "subatt": F[f"{me}_subatt"], "ctrl": F[f"{me}_ctrl_s"] / 60.0, "t": F.fight_time_s / 60.0}))
    return pd.concat(rows).sort_values(["d", "fid"], kind="stable").reset_index(drop=True)


def new_features(o):
    F = pd.read_csv(DATA / "ufc_fights_odds.csv")
    F["d"] = pd.to_datetime(F.date)
    L = fighter_long(F)
    num = ["head_abs", "sig_abs", "kd_abs", "kd", "sig", "head", "dist", "dist_att", "ground", "subatt", "ctrl", "t"]
    L[num] = L[num].astype(float)
    g = L.groupby("fighter", sort=False)
    C = {c: g[c].transform(lambda s: s.fillna(0).cumsum().shift(1).fillna(0)) for c in num}
    tot = lambda c: C[c]
    mean_ = lambda a, b: (L[a].sum() / L[b].sum())
    sh = lambda a, b, K: (tot(a) + mean_(a, b) * K) / (tot(b) + K)
    f = pd.DataFrame({"fid": L.fid, "fighter": L.fighter})
    f["head_abs"] = np.log1p(tot("head_abs"))
    f["kd_abs_r"] = sh("kd_abs", "sig_abs", 100.0)
    f["kd_r"] = sh("kd", "sig", 100.0)
    f["head_share"] = sh("head", "sig", 100.0)
    f["dist_acc"] = sh("dist", "dist_att", 100.0)
    f["gnp"] = sh("ground", "ctrl", 5.0)
    f["subpc"] = sh("subatt", "ctrl", 5.0)
    f["ctrl_share"] = sh("ctrl", "t", 15.0)
    # KO ήττες τελευταίων 730 ημερών (πριν τον αγώνα)
    kol = np.zeros(len(L))
    for _, idx in L.groupby("fighter", sort=False).indices.items():
        dd, kk = L.d.values[idx], L.ko_l.values[idx]
        for j in range(len(idx)):
            m = (dd[:j] >= dd[j] - np.timedelta64(730, "D"))
            kol[idx[j]] = kk[:j][m].sum()
    f["kol_recent"] = kol
    # αντοχή 3ου γύρου
    P = round_fade()
    F["BOUT"] = F.f1 + " vs. " + F.f2
    key = {(e, b): i for i, e, b in zip(F.index, F.event.str.strip(), F.BOUT)}
    key.update({(e, f"{b} vs. {a}"): i for i, e, a, b in zip(F.index, F.event.str.strip(), F.f1, F.f2)})
    P["fid"] = [key.get((e, b)) for e, b in zip(P.EVENT, P.BOUT)]
    P = P.dropna(subset=["fid"])
    P["fid"] = P.fid.astype(int)
    L2 = L[["fid", "fighter"]].merge(P[["fid", "FIGHTER", "r1", "r3"]].rename(columns={"FIGHTER": "fighter"}), on=["fid", "fighter"], how="left")
    L2[["r1", "r3"]] = L2[["r1", "r3"]].fillna(0.0)
    g2 = L2.groupby("fighter", sort=False)
    c1 = g2.r1.transform(lambda s: s.cumsum().shift(1).fillna(0))
    c3 = g2.r3.transform(lambda s: s.cumsum().shift(1).fillna(0))
    ratio = L2.r3.sum() / L2.r1.sum()
    f["fade"] = 1 - (c3 + ratio * 40) / (c1 + 40)
    print(f"αντοχή 3ου: αγώνες με στατιστικά ανά γύρο ταίριαξαν {P.fid.nunique()} · μέσος λόγος 3ος/1ος {ratio:.3f}")
    f = f.drop_duplicates(["fid", "fighter"])

    o = o.copy()
    fi = F[["fight_url"]].reset_index().rename(columns={"index": "fid"})
    o = o.merge(fi, on="fight_url", how="left")
    cols = ["head_abs", "kd_abs_r", "kd_r", "head_share", "dist_acc", "gnp", "subpc", "ctrl_share", "kol_recent", "fade"]
    for me in ("f1", "f2"):
        o = o.merge(f.rename(columns={"fighter": me}).rename(columns={c: f"{me}_n_{c}" for c in cols}), on=["fid", me], how="left")
    for c in cols:
        o["S_" + {"kol_recent": "kol_recent"}.get(c, c)] = o[f"f1_n_{c}"] + o[f"f2_n_{c}"]
    o["X_power_chin"] = o.f1_n_kd_r * o.f2_n_kd_abs_r + o.f2_n_kd_r * o.f1_n_kd_abs_r

    loc, ev, d = o.location.fillna(""), o.event.fillna(""), pd.to_datetime(o.date)
    o["C_apex"] = (loc.str.contains("Las Vegas") & (d >= "2020-05-30") & (ev.str.contains("Fight Night") | (d < "2021-07-01"))).astype(float)
    o["C_alt"] = loc.str.contains("Mexico City|Salt Lake City|Denver|Albuquerque").astype(float)
    # διαιτητής: μόνο προηγούμενοι αγώνες του (όλοι, όχι μόνο 3 γύρων)
    Fr = F.sort_values(["d"], kind="stable")
    Fr["ko"], Fr["fin"] = (Fr.method_grp == "KO").astype(float), Fr.method_grp.isin(["KO", "SUB"]).astype(float)
    gr = Fr.groupby(Fr.referee.fillna("?"), sort=False)
    mko, mfin, K = Fr.ko.mean(), Fr.fin.mean(), 30.0
    n_ = gr.cumcount()
    Fr["R_ko"] = (gr.ko.cumsum() - Fr.ko + mko * K) / (n_ + K)
    Fr["R_fin"] = (gr.fin.cumsum() - Fr.fin + mfin * K) / (n_ + K)
    o = o.merge(Fr[["fight_url", "R_ko", "R_fin"]], on="fight_url", how="left")
    s, nd = flag(o, pd.read_csv(DATA / "wiki_replacements.csv"))
    o["C_short"] = ((s != 0) & (nd <= 14)).astype(float)
    sw, _ = flag(o, pd.read_csv(DATA / "wiki_weightmiss.csv"))
    o["C_miss"] = (sw != 0).astype(float)
    return o


def init(path):
    _G.update(pickle.load(open(path + ".input", "rb")))


def job(key):
    mk, kind, name = key[0], key[1], key[2]
    G = _G[mk]
    D, z, y, idx = G["D"], G["z"], G["y"], G["idx"]
    if kind == "f":
        cols = BASE + (ALLNEW if name == "ΟΛΟΙ" else [] if name == "βάση" else NEW[name])
        qe = engine(D, cols, z, y)
    else:
        g = NEW[name]
        rng = np.random.default_rng(1000 * NAMES.index(name) + key[3] + (0 if mk == "O25" else 50000))
        D2 = D.copy()
        for Y in np.unique(y):
            i = np.where(y == Y)[0]
            D2.iloc[i, [D2.columns.get_loc(c) for c in g]] = D.iloc[rng.permutation(i)][g].values
        qe = engine(D2, BASE + g, z, y)
    return key, qe[idx].astype(np.float32)


def main():
    o = new_features(build())
    print(f"αγώνες 3 γύρων, και οι δύο ≥3: {len(o)} · Apex {int(o.C_apex.sum())} · υψόμετρο {int(o.C_alt.sum())} · αντικ.≤14 {int(o.C_short.sum())} · ζύγισμα {int(o.C_miss.sum())}")
    print("ΕΛΕΓΧΟΣ μεταβλητών (τελευταίος αγώνας):")
    for fn in ("Derrick Lewis", "Tony Ferguson", "Jim Miller", "Islam Makhachev", "Max Holloway"):
        r = o[(o.f1 == fn) | (o.f2 == fn)].sort_values("date")
        if len(r):
            r = r.iloc[-1]; s = "f1" if r.f1 == fn else "f2"
            print(f"  {fn} {r.date}: κεφάλι δεχτεί (log) {r[s + '_n_head_abs']:.2f} · KO ήττες 2 ετών {r[s + '_n_kol_recent']:.0f} · ΝΝ δεχτεί/100 {100 * r[s + '_n_kd_abs_r']:.2f}"
                  f" · ΝΝ ρίχνει/100 {100 * r[s + '_n_kd_r']:.2f} · έδαφος/λεπτό ελέγχου {r[s + '_n_gnp']:.2f} · έλεγχος {100 * r[s + '_n_ctrl_share']:.0f}% · πτώση 3ου {100 * r[s + '_n_fade']:.0f}%")
    print("  διαιτητές (τελευταία τιμή):", o.sort_values("date").drop_duplicates("referee", keep="last").set_index("referee").loc[
        [x for x in ("Herb Dean", "Marc Goddard", "Jason Herzog", "Mark Smith") if x in set(o.referee)], ["R_ko", "R_fin"]].round(3).to_dict("index"))
    cols = BASE + ALLNEW
    D = o[cols].astype(float)
    P = props()
    inp = {}
    for mk in P:
        j = o[["matchup_id", "y"]].reset_index().merge(P[mk], on="matchup_id")
        j = j[j.y >= 2021].drop_duplicates("index")
        inp[mk] = dict(D=D, z=o[f"out_{mk}"].values, y=o.y.values, idx=j["index"].values, pm=j.p.clip(.02, .98).values, yy=j.y.values, ev=o.date.values[j["index"].values],
                       dyw=j.dy_w.values, dnw=j.dn_w.values)
    pickle.dump(inp, open(CACHE + ".input", "wb"))
    R = pickle.load(open(CACHE, "rb")) if os.path.exists(CACHE) else {}
    FORM = ["βάση"] + NAMES + ["ΟΛΟΙ"]
    todo = [(mk, "f", n) for mk in P for n in FORM] + [(mk, "p", n, i) for mk in P for n in NAMES for i in range(N_PL)]
    todo = [k for k in todo if k not in R]
    print(f"μηχανές να τρέξουν {len(todo)}", flush=True)
    if todo:
        with ProcessPoolExecutor(WORKERS, initializer=init, initargs=(CACHE,)) as ex:
            fs = [ex.submit(job, k) for k in todo]
            for n, fu in enumerate(as_completed(fs), 1):
                k, q = fu.result()
                R[k] = q
                if n % 20 == 0 or n == len(todo):
                    pickle.dump(R, open(CACHE, "wb"))
                    print(f"  {n}/{len(todo)}", flush=True)

    for mk in P:
        G = inp[mk]
        z, yy, pm = G["z"][G["idx"]], G["yy"], G["pm"]
        L0 = LLf(pm, z)
        print(f"\n\n================ {mk}: {len(z)} αγώνες 2021-26 · Over έγινε {z.mean():.3f} · αγορά {pm.mean():.3f} · log-loss αγοράς {L0.mean():.4f} ================")
        Q = {n: mix(pm, np.asarray(R[(mk, "f", n)], float), z, yy) for n in FORM}
        LL = {n: LLf(Q[n], z) for n in FORM}
        rows = []
        for n in FORM:
            r = dict(φόρμουλα=n, μηχανή_μόνη=LLf(np.asarray(R[(mk, "f", n)], float), z).mean(), LL=LL[n].mean(), vs_αγορά=(LL[n] - L0).mean(), t=tstat(LL[n] - L0))
            for v in VIGS:
                dy, dn = 1 / (pm * (1 + v)), 1 / ((1 - pm) * (1 + v))
                rr = roi(bets(Q[n], pm, dy, dn, z), yy)
                r.update({f"n": rr.get("n"), f"ROI_{v * 100:.1f}%": rr.get("ROI"), f"SE": rr.get("SE"), f"χρ_{v * 100:.1f}": rr.get("χρ")})
            r["ROI_χειρ_βιβλίο"] = roi(bets(Q[n], pm, G["dyw"], G["dnw"], z), yy).get("ROI")
            r["ΠΕΡΝΑ"] = bool(r["t"] <= -2 and (r["ROI_3.9%"] or -1) > 0 and int(str(r["χρ_3.9"])[0]) >= 4)
            rows.append(r)
        print(pd.DataFrame(rows).round(4).to_string(index=False))

        print("\n--- μηχανισμοί (βάση + μηχανισμός έναντι βάσης) ---")
        ev, _ = pd.factorize(G["ev"])
        E = ev.max() + 1
        nE = np.bincount(ev, minlength=E).astype(float)
        Wt = np.random.default_rng(22).multinomial(E, np.ones(E) / E, N_BOOT).astype(float)
        b0 = (Wt @ np.bincount(ev, LL["βάση"], minlength=E)) / (Wt @ nE)
        rows = []
        for n in NAMES:
            d = LL[n] - LL["βάση"]
            bn = (Wt @ np.bincount(ev, LL[n], minlength=E)) / (Wt @ nE)
            pl = np.array([LLf(mix(pm, np.asarray(R[(mk, "p", n, i)], float), z, yy), z).mean() for i in range(N_PL)])
            yrs = sum(d[yy == Y].mean() < 0 for Y in np.unique(yy))
            ok = (bn < b0).mean() >= .9 and (pl > LL[n].mean()).mean() >= .95 and yrs >= 4
            rows.append(dict(μηχανισμός=n, δ_LL=round(d.mean(), 5), t=round(tstat(d), 2), Π_βελτ=round((bn < b0).mean(), 3), placebo_διάμεσο=round(np.median(pl) - LL["βάση"].mean(), 5),
                             πάνω_από_placebo=(pl > LL[n].mean()).mean(), χρονιές=f"{yrs}/{len(np.unique(yy))}", ΠΕΡΝΑ=ok))
        print(pd.DataFrame(rows).to_string(index=False))
        dA = LL["ΟΛΟΙ"] - LL["βάση"]
        print(f"ΟΛΟΙ οι νέοι έναντι βάσης: δ_LL {dA.mean():+.5f} (t {tstat(dA):+.2f})")


if __name__ == "__main__":
    main()
