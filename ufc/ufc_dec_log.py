"""Τεστ 21 ΜΕΡΟΣ 2 (9/12, Στέλιος «Ναι, στήστην»): καταγραφή τιμών «Χ wins by decision» για κάθε pick της πρόβας.

Πηγή: σελίδα βραδιάς BestFightOdds (robots Allow), αμερικανικά βιβλία. Κάθε τρέξιμο της ροής (~ωριαία) για τα picks που δεν έχουν ξεκινήσει:
γράφει γραμμή στο ufc/live/ufc_dec_log.csv ΜΟΝΟ αν άλλαξαν οι τιμές. Είσοδος = 1η τιμή μετά το pick, κλείσιμο = τελευταία πριν την έναρξη.
Κρίση (ορισμένη πριν): picks που γράφτηκαν από 9/12/2026 και μετά, στα 150· ROI «με κριτές» (διάμεση βιβλίων) > 0 ΚΑΙ CLV > 0. Χωρίς χρήματα.
"""
import json
import re
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
import bfo_fetch as bfo  # noqa: E402
from ufc_live import LEDGER, LIVE  # noqa: E402

LOG = LIVE / "ufc_dec_log.csv"
DATES = LIVE / "bfo_event_dates.json"
COLS = ["ts", "mid", "pick", "αντίπαλος", "έναρξη", "βιβλία", "διάμεση", "καλύτερη", "τιμές"]
US = {"FanDuel", "BetRivers", "Unibet", "BetWay", "DraftKings", "BetMGM", "Caesars"}


def dec_(a):
    return 1 + a / 100 if a > 0 else 1 + 100 / abs(a)


def event_pages(days):
    """{ημερομηνία: [(slug, html)]} για τις ζητούμενες ημερομηνίες (cache slug→ημερομηνία, οι ημερομηνίες δεν αλλάζουν)."""
    known = json.loads(DATES.read_text(encoding="utf-8")) if DATES.exists() else {}
    out = {}
    for p in bfo.event_list()[:15]:  # νεότερα πρώτα
        if p in known and known[p] not in days:
            continue
        h = bfo.get(p, refresh=True)
        if not h:
            continue
        ev, _, bs = bfo.parse_event(p, h)
        known[p] = ev["date"]
        if ev["date"] in days:
            out.setdefault(ev["date"], []).append(bs)
    DATES.write_text(json.dumps(known, ensure_ascii=False, indent=0), encoding="utf-8")
    return out


def prices(books, me, opp):
    last, olast = me.split()[-1], opp.split()[-1]
    got = {}
    for x in books:
        if str(x["prop_type"]) != "11" or x["book"] not in US:
            continue
        m = re.match(r"^(.+) wins by decision$", x["label"])
        if not m:
            continue
        w = m.group(1)
        if w in (me, last) or ((me.endswith(w) or w.endswith(last)) and not (opp.endswith(w) or w.endswith(olast))):
            got[x["book"]] = round(dec_(x["odds"]), 3)
    return got


def main():
    now = datetime.now(timezone.utc)
    L = pd.read_csv(LEDGER)
    L["st"] = pd.to_datetime(L.έναρξη, utc=True)
    L = L[(L.st > now) & (L.γράφτηκε >= "2026-12-09")]
    if not len(L):
        print("«με κριτές»: κανένα ανοιχτό pick")
        return
    want = {(st - pd.Timedelta(hours=8) + pd.Timedelta(days=d)).date().isoformat() for st in L.st for d in (-1, 0, 1)}
    pages = event_pages(want)
    old = pd.read_csv(LOG) if LOG.exists() else pd.DataFrame(columns=COLS)
    new = []
    for r in L.itertuples():
        day = (r.st - pd.Timedelta(hours=8)).date()
        books = [x for d in (-1, 0, 1) for bs in pages.get((day + pd.Timedelta(days=d)).isoformat(), []) for x in bs]
        got = prices(books, r.pick, r.αντίπαλος)
        if not got:
            print(f"«με κριτές»: {r.pick} — δεν υπάρχει τιμή ακόμα")
            continue
        js = json.dumps(dict(sorted(got.items())), ensure_ascii=False)
        prev = old[old.mid == r.mid]
        if len(prev) and prev.τιμές.iloc[-1] == js:
            continue
        v = np.array(list(got.values()))
        new.append(dict(ts=now.strftime("%Y-%m-%dT%H:%MZ"), mid=r.mid, pick=r.pick, αντίπαλος=r.αντίπαλος, έναρξη=r.έναρξη,
                        βιβλία=len(v), διάμεση=round(float(np.median(v)), 3), καλύτερη=float(v.max()), τιμές=js))
        print(f"«με κριτές»: {r.pick} διάμεση {np.median(v):.2f} · καλύτερη {v.max():.2f} ({len(v)} βιβλία)")
    if new:
        pd.concat([old, pd.DataFrame(new)], ignore_index=True)[COLS].to_csv(LOG, index=False)
    print(f"«με κριτές»: νέες γραμμές {len(new)}")


if __name__ == "__main__":
    main()
