"""UFC τεστ 19: η φόρμουλα της πρόβας με ΤΙΜΕΣ PINNACLE (FightOdds: άνοιγμα / κλείσιμο, 2019-26).

Μηχανισμός = ακριβώς της ροής ufc_live.py: 6 μηχανισμοί, όλη η καριέρα, χωρίς πρωτοεμφανιζόμενους, κατώφλι 5 πόντοι,
μίξη αγορά+μηχανή. Μηχανή walk-forward (κάθε χρονιά εκπαιδευμένη μόνο σε προηγούμενες).
Δύο εκδοχές βαρών μίξης (και οι δύο walk-forward):
  Α «βάρη πρόβας»: βάρη από τις ασφαλείς τιμές (όπως σήμερα στη ροή), εφαρμοσμένα στις τιμές Pinnacle.
  Β «βάρη Pinnacle»: βάρη φτιαγμένα στις τιμές Pinnacle των προηγούμενων χρονιών (πρώτη χρονιά δοκιμής 2020).
Ίδιοι αγώνες με ασφαλείς τιμές δίπλα, για σύγκριση.
CLV = απόδοση ανοίγματος Pinnacle / απόδοση κλεισίματος Pinnacle − 1 (με γκανιότα).
Βγαίνουν τιμές με γκανιότα > 8% (πιθανές τιμές μέσα στον αγώνα).
Θέλει UFC_DATA.
"""
import difflib
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
from t16_setup import SIX, load, bets, line, lg, sig, tstat  # noqa: E402
import t3_mechanisms as t3  # noqa: E402
from t2_age_repl import DATA  # noqa: E402
from t11_level_select import Ls, engine_wf  # noqa: E402
from ufc_build import key  # noqa: E402

MAXVIG = .08


def dec(s):
    x = int(str(s).replace("+", ""))
    return 1 + x / 100 if x > 0 else 1 + 100 / abs(x)


def pinnacle(o):
    J = json.load(open(DATA / "fightodds_raw.json", encoding="utf-8"))["f"]
    by = {}
    for k, v in J.items():
        m = re.match(r"/fights/(.+)-vs-(.+)-\d+/odds$", k)
        if not (m and v and v[0] and v[1] and all(v[1])):
            continue
        a, b = m.group(1).replace("-", " "), m.group(2).replace("-", " ")
        by.setdefault(frozenset((key(a), key(b))), []).append((pd.Timestamp(v[0]), key(a), [dec(x) for x in v[1]]))
    out = np.full((len(o), 4), np.nan)  # f1 άνοιγμα, f2 άνοιγμα, f1 κλείσιμο, f2 κλείσιμο
    miss, fuzzy, used = 0, [], set()
    rest = [(d, a, b, v) for p, L in by.items() for d, a, v in L for b in [next(iter(p - {a}), a)]]
    sim = lambda s, t: difflib.SequenceMatcher(None, s, t).ratio()
    for i, r in enumerate(o[["date", "f1", "f2"]].itertuples(index=False)):
        k1, k2, dt = key(r.f1), key(r.f2), pd.Timestamp(r.date)
        c = [x for x in by.get(frozenset((k1, k2)), []) if abs((x[0] - dt).days) <= 2]
        if len(c) > 1:
            miss += 1
            continue
        if c:
            _, a, v = c[0]
            same = a == k1
        else:  # ίδια βραδιά, παρόμοια ονόματα (π.χ. Mike/Michael Chiesa)
            s = []
            for j, (d, a, b, v) in enumerate(rest):
                if j in used or abs((d - dt).days) > 2:
                    continue
                st, sw = (sim(k1, a) + sim(k2, b)) / 2, (sim(k1, b) + sim(k2, a)) / 2
                s.append((max(st, sw), st >= sw, j, a, b, v))
            if not s or max(s)[0] < .75:
                continue
            sc, same, j, a, b, v = max(s)
            used.add(j)
            fuzzy.append((sc, r.date, r.f1, r.f2, a, b))
        f1 = v[0:4] if same else v[4:8]
        f2 = v[4:8] if same else v[0:4]
        out[i] = f1[0], f2[0], f1[2], f2[2]
    fz = sorted(fuzzy)
    print(f"παρόμοια ονόματα: {len(fz)}· τα 8 πιο αμφίβολα:")
    for x in fz[:8]:
        print("   ", f"{x[0]:.2f}", x[1], x[2], "v", x[3], "  ←→  ", x[4], "v", x[5])
    vo = 1 / out[:, 0] + 1 / out[:, 1] - 1
    vc = 1 / out[:, 2] + 1 / out[:, 3] - 1
    bad_o, bad_c = vo > MAXVIG, vc > MAXVIG
    out[bad_o, 0:2] = np.nan
    out[bad_c, 2:4] = np.nan
    print(f"Pinnacle: ταίριαξαν {np.isfinite(out[:, 0]).sum() + bad_o.sum()} αγώνες· διπλά ταιριάσματα {miss}· βγήκαν για γκανιότα >8%: άνοιγμα {bad_o.sum()}, κλείσιμο {bad_c.sum()}")
    return out


def mix_with(p_train, p_apply, qe, w, y, ok_train, y0):
    """Walk-forward: βάρη από τις χρονιές < Y (μόνο γραμμές ok_train), εφαρμογή στις p_apply της χρονιάς Y."""
    E = lg(np.clip(qe, 1e-4, 1 - 1e-4))
    q = np.full(len(y), np.nan)
    for Y in range(y0, 2027):
        tr = (y >= 2012) & (y < Y) & ok_train
        b = t3.fit(np.c_[lg(p_train[tr]), E[tr]], w[tr])[0]
        q[y == Y] = sig(np.c_[lg(np.clip(p_apply[y == Y], 1e-6, 1 - 1e-6)), E[y == Y]] @ b)
    return q


def clv(x, on, d_bet1, d_bet2, d_cl1, d_cl2, side1):
    r = np.where(side1, d_bet1 / d_cl1, d_bet2 / d_cl2) - 1
    return r[on & np.isfinite(r)]


def main():
    o, D, w = load("ufc_features_causal.csv")
    y = o.y.values
    P = pinnacle(o)
    deb = (o.f1_n_prev.values == 0) | (o.f2_n_prev.values == 0)
    hasO, hasC = np.isfinite(P[:, 0]), np.isfinite(P[:, 2])
    pinO = (1 / P[:, 0]) / (1 / P[:, 0] + 1 / P[:, 1])
    pinC = (1 / P[:, 2]) / (1 / P[:, 2] + 1 / P[:, 3])
    safeO, safeC = o.f1_p_open.values, o.f1_p_close.values
    every = np.ones(len(y), bool)

    print("\n=== Δείγμα (αγώνες με τιμή Pinnacle, ανά έτος) ===")
    print(pd.DataFrame({"έτος": y, "άνοιγμα": hasO, "κλείσιμο": hasC, "χωρίς πρωτοεμφ.": hasO & hasC & ~deb})[y >= 2019].groupby("έτος").sum().T.to_string())

    qe = engine_wf(D, SIX, w, y)
    both = hasO & hasC

    print("\n=== 1. Ακρίβεια (log-loss, μικρότερο = καλύτερο), αγώνες 2019-26 με και τις δύο τιμές Pinnacle ===")
    m = both & (y >= 2019)
    for nm, p in (("Pinnacle άνοιγμα", pinO), ("Pinnacle κλείσιμο", pinC), ("ασφαλές άνοιγμα (μέση βιβλίων)", safeO), ("ασφαλές κλείσιμο", safeC), ("μηχανή μόνη", qe)):
        print(f"  {nm:32s} {Ls(p[m], w[m]).mean():.4f}   (n {m.sum()})")

    print("\n=== 2. Βάρη μίξης (αγορά, μηχανή), όλα τα 2019-26 μαζί, χωρίς πρωτοεμφανιζόμενους ===")
    E = lg(np.clip(qe, 1e-4, 1 - 1e-4))
    for nm, p, h in (("Pinnacle άνοιγμα", pinO, hasO), ("Pinnacle κλείσιμο", pinC, hasC), ("ασφαλές άνοιγμα (ίδιοι αγώνες)", safeO, hasO), ("ασφαλές κλείσιμο (ίδιοι αγώνες)", safeC, hasC)):
        tr = h & (y >= 2019) & ~deb
        b, se = t3.fit(np.c_[lg(p[tr]), E[tr]], w[tr])
        print(f"  {nm:32s} αγορά {b[0]:.3f} (t {b[0] / se[0]:.1f}) · μηχανή {b[1]:.3f} (t {b[1] / se[1]:.1f}) · n {tr.sum()}")
    print("  (ροή σήμερα: νωρίς 1.028 / 0.476 · κλείσιμο 0.995 / 0.362, από ασφαλείς τιμές 2012-26 μαζί με πρωτοεμφ.)")

    Q = {
        ("Α βάρη πρόβας", "άνοιγμα"): mix_with(safeO, pinO, qe, w, y, every, 2019),
        ("Α βάρη πρόβας", "κλείσιμο"): mix_with(safeC, pinC, qe, w, y, every, 2019),
        ("Β βάρη Pinnacle", "άνοιγμα"): mix_with(pinO, pinO, qe, w, y, hasO, 2020),
        ("Β βάρη Pinnacle", "κλείσιμο"): mix_with(pinC, pinC, qe, w, y, hasC, 2020),
    }
    S = {"άνοιγμα": (pinO, P[:, 0], P[:, 1], hasO), "κλείσιμο": (pinC, P[:, 2], P[:, 3], hasC)}

    print("\n=== 3. Αποτέλεσμα στις τιμές Pinnacle, κατώφλι 5 πόντοι, χωρίς πρωτοεμφανιζόμενους (1 μονάδα/bet) ===")
    rows = []
    for (v, k), q in Q.items():
        p, d1, d2, h = S[k]
        for per, mm in (("2019-26", y >= 2019), ("2020-26", y >= 2020), ("2022-26", y >= 2022)):
            g = h & ~deb & mm & np.isfinite(q)
            x, on = bets(q, p, d1, d2, w, g)
            row = dict(βάρη=v, τιμή=k, περίοδος=per, **line(x, on, y, g))
            if k == "άνοιγμα":
                c = clv(x, on & hasC, d1, d2, P[:, 2], P[:, 3], q - p >= .05)
                row.update(CLV_μέσο=100 * c.mean(), CLV_θετικό=f"{100 * (c > 0).mean():.0f}%")
            rows.append(row)
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    print("\n=== 3β. Ίδιοι αγώνες με ΑΣΦΑΛΕΙΣ τιμές (όπως τα παλιά τεστ), για σύγκριση, 2019-26 ===")
    from t11_level_select import mix_wf
    rows = []
    for k, ps, d1, d2, h in (("άνοιγμα", safeO, o.f1_open_dec.values, o.f2_open_dec.values, hasO), ("κλείσιμο", safeC, o.f1_close_dec.values, o.f2_close_dec.values, hasC)):
        q = mix_wf(ps, qe, w, y)
        g = h & ~deb & (y >= 2019)
        x, on = bets(q, ps, d1, d2, w, g)
        rows.append(dict(τιμή=k, **line(x, on, y, g)))
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    print("\n=== 4. Κατώφλι (βάρη πρόβας Α, 2019-26, χωρίς πρωτοεμφ.) ===")
    rows = []
    for k in S:
        p, d1, d2, h = S[k]
        q = Q[("Α βάρη πρόβας", k)]
        g = h & ~deb & (y >= 2019)
        for thr in (.03, .04, .05, .06, .07, .08, .10, .12):
            x, on = bets(q, p, d1, d2, w, g, thr)
            rows.append(dict(τιμή=k, κατώφλι=int(thr * 100), **line(x, on, y, g)))
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    print("\n=== 5. Ανά έτος (βάρη πρόβας Α, κατώφλι 5, χωρίς πρωτοεμφ.) ===")
    rows = []
    for k in S:
        p, d1, d2, h = S[k]
        q = Q[("Α βάρη πρόβας", k)]
        g = h & ~deb & (y >= 2019)
        x, on = bets(q, p, d1, d2, w, g)
        for Y in range(2019, 2027):
            rows.append(dict(τιμή=k, έτος=Y, **line(x, on, y, g & (y == Y))))
    print(pd.DataFrame(rows).round(2).to_string(index=False))

    print("\n=== 6. Φαβορί / αουτσάιντερ (βάρη πρόβας Α, κατώφλι 5, 2019-26) ===")
    rows = []
    for k in S:
        p, d1, d2, h = S[k]
        q = Q[("Α βάρη πρόβας", k)]
        g = h & ~deb & (y >= 2019)
        x, on = bets(q, p, d1, d2, w, g)
        side1 = q - p >= .05
        pb = np.where(side1, p, 1 - p)
        for nm, mm in (("φαβορί (αγορά ≥50%)", pb >= .5), ("αουτσάιντερ", pb < .5)):
            rows.append(dict(τιμή=k, ομάδα=nm, **line(x, on & mm, y, g)))
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
