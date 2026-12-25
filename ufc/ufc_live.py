"""UFC ροή picks: τι παίζει η φόρμουλα στις βραδιές που δεν έχουν κριθεί ακόμα (από 9/12 τρέχει ωριαία στο GitHub, ufc-live.yml).

Φόρμουλα (Στέλιος 6/11, προσωρινή ως τα τεστ Pinnacle): 6 μηχανισμοί, όλη η καριέρα, κατώφλι 5 πόντοι, όχι αγώνες με πρωτοεμφανιζόμενο.
Βάρη μίξης από τις ασφαλείς τιμές: «νωρίς» ως 6 ώρες πριν τον αγώνα, «κλείσιμο» μετά (το όριο των 6 ωρών είναι υπόθεση, όχι τεστ).
Τιμές: ufc_pin_log.jsonl (καταγραφή Pinnacle στο GitHub). Στοιχεία μαχητών: ο ίδιος κώδικας με τα τεστ, με τους αγώνες που έρχονται
προστιθέμενους σε αντίγραφο του ufc_fights, άρα μετρούν μόνο όσα έγιναν πριν. Τοποθεσίες: ufc/live_events.csv· όποια βραδιά λείπει
συμπληρώνεται αυτόματα από το ESPN (9/12).
Έξοδος ufc/live/: ufc_live_board.csv (όλοι οι αγώνες που δεν έχουν κριθεί, τελευταία τιμή) · ufc_live_ledger.csv (1η φορά που βγήκε pick, ποτέ δεν ξαναγράφεται).

Χρήση: python ufc/ufc_live.py [--notify] [--refresh] [--check] [--verify] [--test-pick]
  --notify   στέλνει τα νέα picks στο Telegram picks bot (ετικέτα UFC_MODE, default «ΠΡΟΒΑ»)
  --refresh  ΠΡΩΤΑ γράφει τα picks, μετά ΑΝ ο Greco έχει νέα βραδιά: νέα αποτελέσματα + νέοι μαχητές Sherdog, με ελέγχους
             (βάρη ±.03, κανένας μαχητής Sherdog/αγώνας λιγότερος, --check 0)· αν αποτύχει ένας, επαναφέρει τα παλιά αρχεία (exit 2)
  --check    συγκρίνει τα στοιχεία αυτής της ροής με των τεστ σε παλιά βραδιά και σταματά
  --test-pick  δοκιμαστικό μήνυμα στο picks bot (παλιό pick, ετικέτα ΔΟΚΙΜΗ) και σταματά
  --verify   τυπώνει JSON {βάρη, μαχητές Sherdog, αγώνες, διαφορά --check} (για τους ελέγχους του --refresh)
"""
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))  # notify.py
from t16_setup import SIX, load  # noqa: E402  (ορίζει ασφαλείς τιμές)
import t3_mechanisms as t3  # noqa: E402
from t2_age_repl import DATA  # noqa: E402
from t8_sherdog import nat_norm  # noqa: E402
from t10_own_engine import ridge  # noqa: E402
from t11_level_select import cv_fit, engine_wf, level_features  # noqa: E402
from ufc_build import key  # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 40)
lg, sig = t3.lg, t3.sig
LOG_URL = "https://raw.githubusercontent.com/stelios1891-afk/xg-dashboard/main/ufc_pin_log.jsonl"
THR, CLOSE_H = .05, 6
LIVE = Path(os.environ.get("UFC_LIVE_DIR", HERE / "live"))
BOARD, LEDGER = LIVE / "ufc_live_board.csv", LIVE / "ufc_live_ledger.csv"
EVENTS = HERE / "live_events.csv"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard"
GRECO_EVENTS = "https://raw.githubusercontent.com/Greco1899/scrape_ufc_stats/main/ufc_event_details.csv"
MODE = os.environ.get("UFC_MODE", "ΠΡΟΒΑ (χωρίς χρήματα)")
dec = lambda a: 1 + a / 100 if a > 0 else 1 + 100 / abs(a)


def get_retry(url, timeout, tries=4):
    """Λήψη με έως 4 προσπάθειες (αναμονή 5, 15, 30″) — 26/12: μία μόνο αποτυχία του GitHub έριχνε όλη τη ροή."""
    for i in range(tries):
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if i == tries - 1:
                raise
            print(f"λήψη απέτυχε ({type(e).__name__}: {str(e)[:120]}), προσπάθεια {i + 2}/{tries}", file=sys.stderr)
            time.sleep((5, 15, 30)[min(i, 2)])


def pin_rows():
    r = get_retry(LOG_URL, 30)
    R = pd.DataFrame([json.loads(x) for x in r.text.splitlines() if x.strip()])
    R = R[(R.type == "moneyline") & (R.key == "s;0;m") & R.f_home.notna() & R.home.notna() & R.away.notna()].copy()
    if "special" in R:
        R = R[R.special.isna()]
    R["t"], R["st"] = pd.to_datetime(R.ts, utc=True), pd.to_datetime(R.start, utc=True)
    R["d1"], R["d2"] = R.home.map(dec), R.away.map(dec)
    R["p"] = (1 / R.d1) / (1 / R.d1 + 1 / R.d2)
    return clean_rows(R.sort_values("t"))


def same_fight(p, q):
    """Δύο ζεύγη ονομάτων = ίδιος αγώνας αν έχουν κοινό τον ένα μαχητή και ο άλλος έχει ίδιο επώνυμο ή πολύ κοντινό όνομα
    (το Pinnacle αλλάζει καμιά φορά τη γραφή: Christopher / Chris Ewert, 12/12)."""
    c = set(p) & set(q)
    if len(c) != 1:
        return False
    a, b = (set(p) - c).pop(), (set(q) - c).pop()
    return a.split()[-1:] == b.split()[-1:] or difflib.SequenceMatcher(None, a, b).ratio() >= .8


def clean_rows(R):
    """Μόνο τιμές πριν από την έναρξη, και ένας αγώνας = ένα mid (το Pinnacle ανοίγει καμιά φορά τον ίδιο αγώνα με δεύτερο mid ή αλλάζει γραφή ονόματος)."""
    R = R[R.t < R.st].copy()
    ids, alias = {}, {}
    for i, r in zip(R.index, R.itertuples()):
        pair = tuple(sorted((key(r.f_home), key(r.f_away))))
        pair = alias.get(pair, pair)
        if pair not in ids:
            for p0, (_, _, _, s0) in ids.items():
                if abs(r.st - s0) <= pd.Timedelta(hours=12) and same_fight(pair, p0):
                    alias[pair] = pair = p0
                    break
        mid, home, away, st = ids.get(pair, (None,) * 4)
        if mid is None or abs(r.st - st) > pd.Timedelta(days=10):
            mid, home, away = r.mid, r.f_home, r.f_away
        ids[pair] = (mid, home, away, r.st)
        if r.mid != mid:
            if key(r.f_home) == key(away) or key(r.f_away) == key(home):
                R.loc[i, ["d1", "d2", "p"]] = [r.d2, r.d1, 1 - r.p]
            R.loc[i, ["mid", "f_home", "f_away"]] = [mid, home, away]
    return R


def espn_location(d):
    """Πόλη και χώρα της βραδιάς από το ESPN (ίδια μέρα, αλλιώς ±1)· None αν δεν βρεθεί."""
    uk = {"England": "UK", "Scotland": "UK", "Wales": "UK", "Northern Ireland": "UK", "United Kingdom": "UK", "United States": "USA"}
    for dd in (0, 1, -1):
        ds = (pd.Timestamp(d) + timedelta(days=dd)).strftime("%Y%m%d")
        try:
            ev = requests.get(ESPN, params={"dates": ds}, timeout=20).json().get("events", [])
        except Exception:
            continue
        for e in ev:
            a = ((e.get("competitions") or [{}])[0].get("venue") or {}).get("address") or {}
            if a.get("city") and a.get("country"):
                return ", ".join([a["city"]] + ([a["state"]] if a.get("state") else []) + [uk.get(a["country"], a["country"])])
    return None


def event_locations(dates):
    """Τοποθεσίες από το live_events.csv· όσες λείπουν συμπληρώνονται από το ESPN και γράφονται στο αρχείο."""
    ev = pd.read_csv(EVENTS)
    locs = {d: l for d, l in zip(ev.date, ev.location)}
    near = lambda d: next((locs[k] for k in (d, str((pd.Timestamp(d) + timedelta(days=1)).date()), str((pd.Timestamp(d) - timedelta(days=1)).date())) if k in locs), None)
    add = []
    for d in sorted(set(dates)):
        if near(d) is None:
            loc = espn_location(d)
            if loc:
                locs[d] = loc
                add.append(dict(date=d, location=loc))
                print(f"τοποθεσία {d}: {loc} (ESPN)")
    if add:
        pd.concat([ev, pd.DataFrame(add)]).sort_values("date").to_csv(EVENTS, index=False)
    return near


def match_names(names, fi, F):
    """Όνομα Pinnacle -> όνομα ufcstats. Ακριβές κλειδί, αλλιώς ίδιες λέξεις, αλλιώς πολύ κοντινό (σημειώνεται).
    Πρώτα το όνομα των αγώνων: 23 μαχητές γράφονται αλλιώς στον πίνακα μαχητών (Waldo Cortes-Acosta / Waldo Cortes Acosta) και θα έβγαιναν πρωτοεμφανιζόμενοι."""
    by = {k: f for k, f in zip(fi.name_key, fi.fighter)}
    by.update({key(f): f for f in pd.unique(F[["f1", "f2"]].values.ravel())})
    tok = {" ".join(sorted(k.split())): f for k, f in by.items()}
    out = {}
    for n in names:
        k = key(n)
        if k in by:
            out[n] = (by[k], "")
        elif " ".join(sorted(k.split())) in tok:
            out[n] = (tok[" ".join(sorted(k.split()))], "")
        else:
            c = difflib.get_close_matches(k, by, 1, .88)
            out[n] = (by[c[0]], "κοντινό όνομα") if c else (n, "άγνωστο όνομα")
    return out


def features_with(F, up):
    """Ο ίδιος κώδικας των τεστ, σε αντίγραφο με τους αγώνες που έρχονται (χωρίς στατιστικά)."""
    W = Path(tempfile.mkdtemp(prefix="ufc_live_"))
    try:
        (W / "raw").mkdir()
        shutil.copy(DATA / "raw" / "ufc_fight_stats.csv", W / "raw")
        shutil.copy(DATA / "ufc_fighters.csv", W)
        pd.concat([F, up], ignore_index=True).to_csv(W / "ufc_fights.csv", index=False)
        env = {**os.environ, "UFC_DATA": str(W), "PYTHONIOENCODING": "utf8"}
        subprocess.run([sys.executable, "-W", "ignore", str(HERE / "ufc_features.py"), "--causal"], check=True, env=env, stdout=subprocess.DEVNULL)
        return pd.read_csv(W / "ufc_features_causal.csv")
    finally:
        shutil.rmtree(W, ignore_errors=True)


def diff_table(x):
    """Διαφορές f1−f2 της φόρμουλας, όπως στο t10_own_engine.build (χωρίς τα στοιχεία που δεν χρησιμοποιεί)."""
    fi = pd.read_csv(DATA / "ufc_fighters.csv")
    dob = pd.to_datetime(fi[~fi.dup_name].set_index("fighter").dob)
    dobk = pd.to_datetime(fi[~fi.dup_name].set_index("name_key").dob)
    born = lambda c: x[c].map(dob).fillna(x[c].map(key).map(dobk))  # ίδιος μαχητής με άλλη γραφή στον πίνακα μαχητών
    d = pd.to_datetime(x.date)
    A = pd.read_csv(DATA / "sherdog_fighters.csv").drop_duplicates("fighter").set_index("fighter")
    nat = A.nationality.map(nat_norm)
    cty = x.location.fillna("").str.split(",").str[-1].str.strip().replace({"United Kingdom": "UK"})
    n1, n2 = x.f1.map(nat), x.f2.map(nat)
    known = (n1.notna() & n2.notna()).values
    us = (cty == "USA").values
    h = ((n1 == cty).values.astype(float) - (n2 == cty).values.astype(float)) * known
    D = pd.DataFrame(index=x.index)
    D["age"] = (d - born("f1")).dt.days / 365.25 - (d - born("f2")).dt.days / 365.25
    for s in ("f1", "f2"):
        x[f"{s}_lnexp"] = np.log1p(x[f"{s}_n_prev"])
        x[f"{s}_lnlay"] = np.log1p(x[f"{s}_layoff_d"].fillna(365))
    for c in SIX:
        if c in ("age", "home_nus", "home_us") or c.startswith(("big_", "opp_", "dwcs", "d_")):
            continue
        D[c] = x[f"f1_{c}"] - x[f"f2_{c}"]
    D["home_nus"], D["home_us"] = h * ~us, h * us
    return level_features(x, D), known


def check(o, D):
    """Στην τελευταία κριμένη βραδιά με τιμές, τα στοιχεία αυτής της ροής πρέπει να είναι ίδια με των τεστ. Επιστρέφει τη μεγαλύτερη διαφορά."""
    last = o[o.date == o.date.max()]
    x = last[["fight_url", "date", "f1", "f2", "location"]].merge(pd.read_csv(DATA / "ufc_features_causal.csv").drop(columns=["date", "event", "f1", "f2"]), on="fight_url").reset_index(drop=True)
    E, _ = diff_table(x)
    a, b = D.loc[last.index, SIX].values, E[SIX].values
    gap = np.nanmax(np.abs(a - b), axis=0)
    print(f"έλεγχος σε {len(last)} αγώνες της {o.date.max()}: μεγαλύτερη διαφορά ανά στοιχείο {np.nanmax(gap):.2e}" + (" ✓" if np.nanmax(gap) < 1e-6 else " ✗"))
    if np.nanmax(gap) >= 1e-6:
        print(pd.Series(gap, index=SIX)[gap >= 1e-6])
    return float(np.nanmax(gap))


def weights(o, D, w, y):
    """Βάρη μίξης με προβλέψεις μηχανής που δεν έχουν δει τον αγώνα (όπως στα τεστ)."""
    qe = np.clip(engine_wf(D, SIX, w, y), 1e-4, 1 - 1e-4)
    tr = y >= 2012
    return {k: t3.fit(np.c_[lg(o[f"f1_p_{p}"].values), lg(qe)][tr], w[tr])[0] for k, p in (("νωρίς", "open"), ("κλείσιμο", "close"))}


def main():
    if "--test-pick" in sys.argv:
        return test_pick()
    o, D, w = load("ufc_features_causal.csv")
    y = o.y.values
    if "--check" in sys.argv:
        return check(o, D)
    B = weights(o, D, w, y)
    if "--verify" in sys.argv:
        gap = check(o, D)
        return print("VERIFY " + json.dumps(dict(w={k: [round(float(b[0]), 4), round(float(b[1]), 4)] for k, b in B.items()}, gap=gap,
                                                   sherdog=int(pd.read_csv(DATA / "sherdog_fighters.csv").fighter.nunique()),
                                                   fights=len(pd.read_csv(DATA / "ufc_fights.csv")))))
    print("βάρη (αγορά, μηχανή): " + " · ".join(f"{k} {b[0]:.3f}, {b[1]:.3f}" for k, b in B.items()))
    sd = D[SIX].std().replace(0, 1)
    X = (D[SIX] / sd).fillna(0.0).values
    beta = ridge(X, w, cv_fit(X, w, y))

    F = pd.read_csv(DATA / "ufc_fights.csv")
    R = pin_rows()
    R["evd"] = (R.st - pd.Timedelta(hours=10)).dt.strftime("%Y-%m-%d")
    R = R[R.evd > F.date.max()]
    if R.empty:
        print("καμία βραδιά που να μην έχει κριθεί στην καταγραφή")
        return refresh(B) if "--refresh" in sys.argv else None
    fi = pd.read_csv(DATA / "ufc_fighters.csv")
    M = match_names(pd.unique(R[["f_home", "f_away"]].values.ravel()), fi, F)
    near = event_locations(R.evd)
    lastrow = R.groupby("mid").tail(1).reset_index(drop=True)
    up = pd.DataFrame({"fight_url": "live:" + lastrow.mid.astype(str), "event": "live", "date": lastrow.evd, "location": lastrow.evd.map(near),
                       "f1": lastrow.f_home.map(lambda n: M[n][0]), "f2": lastrow.f_away.map(lambda n: M[n][0])})
    x = features_with(F, up)
    x = x[x.fight_url.str.startswith("live:")].merge(up[["fight_url", "location"]], on="fight_url").reset_index(drop=True)
    E, known = diff_table(x)
    q = sig((E[SIX] / sd).fillna(0.0).values @ beta)

    now = datetime.now(timezone.utc)
    board, new = [], []
    old = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=["mid", "πλευρά"])
    seen = set(zip(old.mid, old["πλευρά"]))
    for i, u in enumerate(x.itertuples()):
        mid = int(u.fight_url.split(":")[1])
        h = R[R.mid == mid]
        deb = bool(u.f1_n_prev == 0 or u.f2_n_prev == 0)
        flags = [t for t in (M[h.f_home.iloc[-1]][1], M[h.f_away.iloc[-1]][1]) if t]
        if deb:
            flags.append("πρωτοεμφανιζόμενος")
        if not known[i]:
            flags.append("λείπει εθνικότητα")
        if not isinstance(u.location, str):
            flags.append("λείπει τοποθεσία")
        if not np.isfinite(E.age.iloc[i]):
            flags.append("λείπει ηλικία")
        # ο αγώνας κόβεται αν ο μαχητής δεν αναγνωρίστηκε με βεβαιότητα ή είναι πρωτοεμφανιζόμενος· τα κενά στοιχεία μετρούν ως 0 όπως στα τεστ
        out = deb or any(t.endswith("όνομα") for t in flags)
        mix = []
        for r in h.itertuples():
            b = B["κλείσιμο"] if (r.st - r.t) <= pd.Timedelta(hours=CLOSE_H) else B["νωρίς"]
            m = sig(b[0] * lg(r.p) + b[1] * lg(np.clip(q[i], 1e-4, 1 - 1e-4)))
            mix.append(m)
            if not out and abs(m - r.p) >= THR:
                side = "f1" if m > r.p else "f2"
                if (mid, side) not in seen:
                    seen.add((mid, side))
                    new.append(dict(mid=mid, πλευρά=side, γράφτηκε=now.strftime("%Y-%m-%dT%H:%MZ"), ώρα_τιμής=r.ts, έναρξη=r.start, pick=u.f1 if side == "f1" else u.f2, αντίπαλος=u.f2 if side == "f1" else u.f1,
                                    απόδοση=round(r.d1 if side == "f1" else r.d2, 3), όριο=r.limit, αγορά=round(r.p if side == "f1" else 1 - r.p, 4), μίξη=round(m if side == "f1" else 1 - m, 4),
                                    μηχανή=round(q[i] if side == "f1" else 1 - q[i], 4), ώρες_πριν=round((r.st - r.t).total_seconds() / 3600, 1)))
        L, m = h.iloc[-1], mix[-1]
        board.append(dict(βραδιά=u.date, έναρξη=L.start[:16], f1=u.f1, f2=u.f2, απ1=round(L.d1, 3), απ2=round(L.d2, 3), όριο=L.limit, αγορά_f1=round(L.p, 3), μηχανή_f1=round(q[i], 3), μίξη_f1=round(m, 3), διαφορά=round(m - L.p, 3),
                          pick=("" if out or abs(m - L.p) < THR else u.f1 if m > L.p else u.f2), σημειώσεις=" · ".join(flags), n1=int(u.f1_n_prev), n2=int(u.f2_n_prev), τιμές=len(h)))
    T = pd.DataFrame(board).sort_values(["βραδιά", "έναρξη"])
    LIVE.mkdir(parents=True, exist_ok=True)
    T.to_csv(BOARD, index=False)
    print(T.drop(columns=["απ1", "απ2", "έναρξη"]).to_string(index=False))
    if new:
        pd.concat([old, pd.DataFrame(new)], ignore_index=True).to_csv(LEDGER, index=False)
    print(f"\nαγώνες {len(T)} · pick τώρα {(T.pick != '').sum()} · νέες εγγραφές στο ημερολόγιο {len(new)} · πρωτοεμφανιζόμενοι/κομμένοι {T['σημειώσεις'].str.contains('πρωτοεμφ|όνομα').sum()}")

    if new and "--notify" in sys.argv:
        notify_picks(pd.DataFrame(new), T, x, now)
    if "--refresh" in sys.argv:
        refresh(B)


def athens(ts):
    try:
        from zoneinfo import ZoneInfo
        return pd.Timestamp(ts).tz_convert(ZoneInfo("Europe/Athens"))
    except Exception:
        return pd.Timestamp(ts) + pd.Timedelta(hours=2)


def notify_picks(N, T, x, now, mode=MODE):
    """Ένα μήνυμα στο picks bot με όλα τα νέα picks αυτού του τρεξίματος (ώρες Ελλάδας)."""
    import notify
    lines = [f"🥊 UFC — {mode}", f"νέα picks: {len(N)}", ""]
    for r in N.itertuples():
        st, pt = athens(r.έναρξη), athens(r.ώρα_τιμής)
        cur = T[((T.f1 == r.pick) & (T.f2 == r.αντίπαλος)) | ((T.f2 == r.pick) & (T.f1 == r.αντίπαλος))]
        late = (now - pd.Timestamp(r.ώρα_τιμής).to_pydatetime()).total_seconds() / 3600
        lines += [f"✅ {r.pick}  vs {r.αντίπαλος}",
                  f"   βραδιά {pd.Timestamp(r.έναρξη) - pd.Timedelta(hours=10):%d/%m} · έναρξη ~{st:%d/%m %H:%M} ώρα Ελλάδας (Pinnacle)",
                  f"   απόδοση Pinnacle {r.απόδοση:.3f} · όριο " + (f"{r.όριο:,.0f}$" if pd.notna(r.όριο) else "—") + f" · τιμή της {pt:%d/%m %H:%M}",
                  f"   πιθανότητα: αγορά {100 * r.αγορά:.1f}% · μηχανή {100 * r.μηχανή:.1f}% · μίξη {100 * r.μίξη:.1f}% (διαφορά {100 * (r.μίξη - r.αγορά):+.1f} πόντοι)"]
        if len(cur):
            c = cur.iloc[0]
            od = c.απ1 if c.f1 == r.pick else c.απ2
            lines.append(f"   τώρα: {od:.3f} · " + ("pick ακόμα ✔" if c.pick == r.pick else "ΔΕΝ είναι πια pick στην τωρινή τιμή"))
        if late > 3:
            lines.append(f"   ⚠️ γράφτηκε εκ των υστέρων (η τιμή είναι {late:.0f} ώρες πριν)")
        lines.append("")
    lines.append("1 μονάδα ανά pick · ισοπαλία = επιστροφή")
    for i in range(3):
        if notify.send("\n".join(lines), channel="picks"):
            return
        if i < 2:
            time.sleep(10)
    # το pick είναι ήδη στο ημερολόγιο και δεν θα ξανασταλεί: η ροή βγαίνει αποτυχημένη ώστε να έρθει ειδοποίηση στο info bot
    raise RuntimeError("δεν στάλθηκε στο Telegram νέο pick: " + ", ".join(N["pick"]))


def test_pick():
    """--test-pick: στέλνει στο picks bot το τελευταίο παλιό pick του ημερολογίου ως ΔΟΚΙΜΗ (ίδιος κώδικας με τα αληθινά). Δεν γράφει τίποτα."""
    N = pd.read_csv(LEDGER).tail(1)
    notify_picks(N, pd.DataFrame(columns=["f1", "f2"]), None, datetime.now(timezone.utc),
                 mode="ΔΟΚΙΜΗ ΑΠΟΣΤΟΛΗΣ — ΔΕΝ ΕΙΝΑΙ PICK (παλιός αγώνας)")
    print("δοκιμαστικό μήνυμα στάλθηκε")


def greco_latest():
    import io
    E = pd.read_csv(io.StringIO(get_retry(GRECO_EVENTS, 60).text))
    return pd.to_datetime(E.DATE.str.strip(), errors="coerce").max()


def verify():
    out = subprocess.run([sys.executable, "-W", "ignore", str(HERE / "ufc_live.py"), "--verify"], capture_output=True, text=True, encoding="utf8",
                         env={**os.environ, "PYTHONIOENCODING": "utf8"})
    line = [l for l in out.stdout.splitlines() if l.startswith("VERIFY ")]
    if not line:
        raise RuntimeError("έλεγχος δεν έτρεξε: " + out.stderr[-800:])
    return json.loads(line[-1][7:])


KEEP = ["raw", "ufc_fighters.csv", "ufc_fights.csv", "ufc_fights_odds.csv", "ufc_features_causal.csv", "ufc_unmatched_bfo.csv",
        "sherdog_fighters.csv", "sherdog_fights.csv", "sherdog_missing.csv", "sherdog_missing_new.csv"]


def refresh(B):
    """Νέα αποτελέσματα (Greco) + νέοι μαχητές Sherdog, μόνο αν υπάρχει νέα βραδιά. Αν αποτύχει ένας έλεγχος, επαναφέρει τα παλιά αρχεία."""
    import notify
    last = pd.read_csv(DATA / "ufc_fights.csv").date.max()
    g = greco_latest()
    if not (g > pd.Timestamp(last)):
        return print(f"ανανέωση: ο Greco δεν έχει νέα βραδιά (τελευταία {g.date()}, εμείς ως {last})")
    before = verify()
    bak = Path(tempfile.mkdtemp(prefix="ufc_bak_"))
    for f in KEEP:
        p = DATA / f
        if p.is_dir():
            shutil.copytree(p, bak / f)
        elif p.exists():
            shutil.copy(p, bak / f)
    env = {**os.environ, "PYTHONIOENCODING": "utf8"}
    why = []
    try:
        for a in (["ufc_build.py", "--download"], ["ufc_features.py", "--causal"], ["sherdog_fetch.py", "--new-only"], ["sherdog_retry.py", "--new"]):
            subprocess.run([sys.executable, "-W", "ignore", str(HERE / a[0]), *a[1:]], check=True, env=env)
        after = verify()
        for k in before["w"]:
            d = max(abs(a - b) for a, b in zip(before["w"][k], after["w"][k]))
            if d > .03:
                why.append(f"βάρη {k}: {before['w'][k]} → {after['w'][k]}")
        if after["sherdog"] < before["sherdog"]:
            why.append(f"μαχητές Sherdog {before['sherdog']} → {after['sherdog']}")
        if after["fights"] <= before["fights"]:
            why.append(f"αγώνες {before['fights']} → {after['fights']} (καμία νέα βραδιά)")
        if not after["gap"] < 1e-6:
            why.append(f"--check διαφορά {after['gap']:.2e}")
    except Exception as e:
        why.append(f"σφάλμα: {e}")
    if why:
        for f in KEEP:
            p = DATA / f
            if (bak / f).is_dir():
                shutil.rmtree(p, ignore_errors=True)
                shutil.copytree(bak / f, p)
            elif (bak / f).exists():
                shutil.copy(bak / f, p)
        msg = "⚠️ UFC ανανέωση δεδομένων ΑΠΕΤΥΧΕ, κρατήθηκαν τα παλιά:\n" + "\n".join(why)
        print(msg)
        notify.send(msg, channel="info")
        sys.exit(2)
    newlast = pd.read_csv(DATA / "ufc_fights.csv").date.max()
    msg = (f"UFC δεδομένα ως {newlast} ✔ · αγώνες +{after['fights'] - before['fights']} · μαχητές Sherdog {after['sherdog']} (+{after['sherdog'] - before['sherdog']})"
           f" · βάρη νωρίς {after['w']['νωρίς'][0]:.3f}/{after['w']['νωρίς'][1]:.3f}, κλείσιμο {after['w']['κλείσιμο'][0]:.3f}/{after['w']['κλείσιμο'][1]:.3f}")
    print(msg)
    (DATA / "REFRESHED").write_text(newlast)
    if "--notify" in sys.argv:
        notify.send(msg, channel="info")


if __name__ == "__main__":
    main()
