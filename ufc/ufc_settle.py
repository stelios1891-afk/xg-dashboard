"""Βαθμολόγηση της πρόβας UFC: αποτέλεσμα (Greco) και CLV (τελευταία τιμή Pinnacle πριν την έναρξη) για κάθε γραμμή του ημερολογίου.

1 μονάδα ανά bet. Ισοπαλία / no contest = επιστροφή (0). CLV = απόδοση που πήραμε / απόδοση κλεισίματος − 1 (με γκανιότα).
Ακύρωση (9/12): αν ο Greco έχει αποτελέσματα της βραδιάς αλλά όχι αυτόν τον αγώνα -> «ακυρώθηκε», επιστροφή (Pinto-Spivac 5/12).
Τεστ 21 μέρος 2 (9/12): «Χ κερδίζει με κριτές» από ufc/live/ufc_dec_log.csv — είσοδος 1η τιμή μετά το pick, κλείσιμο τελευταία πριν την έναρξη,
διάμεση βιβλίων· μετράνε picks γραμμένα από 9/12/2026, κρίση στα 150 (ROI > 0 ΚΑΙ CLV > 0).
Χρήση: python ufc_settle.py [--recap]   (θέλει UFC_DATA)
  --recap  στέλνει στο info bot τον απολογισμό κάθε βραδιάς που κρίθηκε και δεν έχει σταλεί ακόμα (ufc/live/ufc_settle_state.json)
"""
import io
import json
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

sys.stdout.reconfigure(encoding="utf-8")
from t2_age_repl import DATA  # noqa: E402
from ufc_build import key  # noqa: E402
from ufc_live import LEDGER, LIVE, MODE, pin_rows  # noqa: E402
import notify  # noqa: E402

STATE = LIVE / "ufc_settle_state.json"
DECLOG = LIVE / "ufc_dec_log.csv"
DEC_FROM, DEC_N = "2026-12-09", 150
GRECO = "https://raw.githubusercontent.com/Greco1899/scrape_ufc_stats/main/"


def results():
    g = lambda f: pd.read_csv(io.StringIO(requests.get(GRECO + f, timeout=60).text))
    E, R = g("ufc_event_details.csv"), g("ufc_fight_results.csv")
    E["EVENT"], R["EVENT"] = E.EVENT.str.strip(), R.EVENT.str.strip()
    E["DATE"] = pd.to_datetime(E.DATE.str.strip(), errors="coerce")
    R = R.merge(E[["EVENT", "DATE"]].drop_duplicates("EVENT"), on="EVENT", how="left")
    out, days = {}, set(R.DATE.dropna().dt.date)
    for r in R.itertuples():
        a, b = [x.strip() for x in str(r.BOUT).split(" vs. ")] if " vs. " in str(r.BOUT) else (None, None)
        if a is None:
            continue
        o = str(r.OUTCOME).strip()
        win = a if o == "W/L" else b if o == "L/W" else None
        out[(frozenset((key(a), key(b))), r.DATE.date() if pd.notna(r.DATE) else None)] = (win, o, str(r.METHOD).strip(), r.ROUND)
    return out, days


def main():
    L = pd.read_csv(LEDGER)
    DL = pd.read_csv(DECLOG) if DECLOG.exists() else pd.DataFrame(columns=["ts", "mid", "διάμεση", "καλύτερη"])
    P = pin_rows()
    res, days = results()
    rows = []
    for r in L.itertuples():
        st = pd.Timestamp(r.έναρξη)
        h = P[P.mid == r.mid]
        h = h.sort_values("t")  # pin_rows κρατά ήδη μόνο τιμές πριν την ώρα έναρξης του ίδιου του αγώνα (όχι της βραδιάς)
        live = len(h) and h.st.iloc[-1] > pd.Timestamp.now(tz="UTC")
        cl = None
        if len(h):
            last = h.iloc[-1]
            cl = last.d1 if r.πλευρά == "f1" else last.d2  # f1 = f_home του mid στο ημερολόγιο
        found = None
        for dd in (0, -1, 1):
            k = (frozenset((key(r.pick), key(r.αντίπαλος))), (st + pd.Timedelta(days=dd)).date())
            if k in res:
                found = res[k]
                break
        if found is None and any((st + pd.Timedelta(days=dd)).date() in days for dd in (0, -1)):
            x, out = 0.0, "ακυρώθηκε (επιστροφή)"
        elif found is None:
            x, out = None, "εκκρεμεί"
        elif found[0] is None:
            x, out = 0.0, f"επιστροφή ({found[1]})"
        else:
            won = key(found[0]) == key(r.pick)
            x, out = (r.απόδοση - 1 if won else -1.0), ("W" if won else "L") + f" {found[2]} γ{found[3]}"
        # «με κριτές» (τεστ 21 μέρος 2)
        dl = DL[(DL.mid == r.mid) & (pd.to_datetime(DL.ts, utc=True) < st)].sort_values("ts")
        d_in = d_cl = d_x = None
        if len(dl) and str(r.γράφτηκε) >= DEC_FROM:
            d_in, d_cl = float(dl.διάμεση.iloc[0]), float(dl.διάμεση.iloc[-1])
            if x is not None:
                d_x = 0.0 if x == 0 else (d_in - 1 if (x > 0 and str(found[2]).startswith("Decision")) else -1.0)
        rows.append(dict(βραδιά=str((st - pd.Timedelta(hours=8)).date()), pick=r.pick, αντίπαλος=r.αντίπαλος, πήραμε=r.απόδοση,
                         κλείσιμο=(round(cl, 3) if cl else None), τιμή="τρέχουσα" if live else "κλείσιμο", CLV=round(100 * (r.απόδοση / cl - 1), 1) if cl else None,
                         αποτέλεσμα=out, μονάδες=None if x is None else round(x, 2),
                         κριτές_πήραμε=d_in, κριτές_κλείσιμο=d_cl, κριτές_CLV=round(100 * (d_in / d_cl - 1), 1) if d_in else None,
                         κριτές_μονάδες=None if d_x is None else round(d_x, 2)))
    T = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    print(T.to_string(index=False))
    done = T[T.μονάδες.notna()]
    print("\nανά βραδιά (κριμένα):")
    print(done.groupby("βραδιά").agg(bets=("μονάδες", "size"), μονάδες=("μονάδες", "sum"), CLV=("CLV", "mean")).round(2).to_string())
    print(f"\nσύνολο: {len(done)} bets · {done.μονάδες.sum():+.2f} μονάδες ({100 * done.μονάδες.mean():+.1f}%) · CLV μέσο {done.CLV.mean():+.1f}%")
    dd = T[T.κριτές_μονάδες.notna()]
    print(f"\n«με κριτές» (τεστ 21 μέρος 2, από {DEC_FROM}): {len(dd)}/{DEC_N} κριμένα · {dd.κριτές_μονάδες.sum():+.2f} μονάδες"
          + (f" ({100 * dd.κριτές_μονάδες.mean():+.1f}%) · CLV μέσο {dd.κριτές_CLV.mean():+.1f}%" if len(dd) else ""))
    if "--recap" in sys.argv:
        recap(T)


def recap(T):
    """Info bot: απολογισμός κάθε βραδιάς που κρίθηκε ΟΛΗ και δεν έχει σταλεί (κατάσταση: ufc/live/ufc_settle_state.json)."""
    st = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"sent": []}
    done_all = T[T.μονάδες.notna()]
    for ev, g in T.groupby("βραδιά"):
        if ev in st["sent"] or g.μονάδες.isna().any():
            continue
        lines = [f"🥊 UFC — απολογισμός βραδιάς {pd.Timestamp(ev):%d/%m} · {MODE}"]
        for r in g.itertuples():
            lines.append(f"{'✅' if r.μονάδες > 0 else '❌' if r.μονάδες < 0 else '↩️'} {r.pick} vs {r.αντίπαλος} @{r.πήραμε:.3f} · {r.αποτέλεσμα} · "
                         f"{r.μονάδες:+.2f}μ" + (f" · CLV {r.CLV:+.1f}%" if pd.notna(r.CLV) else ""))
            if pd.notna(r.κριτές_μονάδες):
                lines.append(f"     «με κριτές» @{r.κριτές_πήραμε:.2f} → {r.κριτές_μονάδες:+.2f}μ" + (f" · CLV {r.κριτές_CLV:+.1f}%" if pd.notna(r.κριτές_CLV) else ""))
        lines.append(f"βραδιά: {len(g)} bets · {g.μονάδες.sum():+.2f} μονάδες · CLV μέσο {g.CLV.mean():+.1f}%")
        upto = done_all[done_all.βραδιά <= ev]
        lines.append(f"σύνολο πρόβας ως εδώ: {len(upto)} bets · {upto.μονάδες.sum():+.2f}μ ({100 * upto.μονάδες.mean():+.1f}%) · CLV {upto.CLV.mean():+.1f}%")
        dd = T[(T.βραδιά <= ev) & T.κριτές_μονάδες.notna()]
        if len(dd):
            lines.append(f"«με κριτές» (τεστ, όχι bet): {len(dd)}/{DEC_N} · {dd.κριτές_μονάδες.sum():+.2f}μ · CLV {dd.κριτές_CLV.mean():+.1f}%")
        msg = "\n".join(lines)
        if notify.send(msg, channel="info"):
            st["sent"].append(ev)
            STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            print(msg)


if __name__ == "__main__":
    main()
