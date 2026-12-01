# -*- coding: utf-8 -*-
"""core7_fixtures.py — ΠΡΟΓΡΑΜΜΑ CORE7 σε αρχειο (1/12/2026, Στελιος «δεν βλεπω τις επομενες αγωνιστικες στο projections»).
Το FotMob απανταει 401 στο Streamlit Cloud/laptop, οχι στο GitHub Actions. Εδω (scanner_tick) κατεβαινουν τα επερχομενα ματς
των 7 λιγκων το πολυ καθε 3 ωρες → core7_fixtures.json (το γραφει το build_data.fetch_upcoming) → το dashboard το διαβαζει
οταν το FotMob του αρνειται. Σφαλμα εδω δεν πειραζει τιποτα αλλο."""
import os, sys, json, time, datetime as dt
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'dashboard')]
import build_data

EVERY_H = 3


def main():
    now = dt.datetime.now(dt.timezone.utc)
    try:
        D = json.load(open(build_data.FIX_FILE, encoding='utf-8'))
    except Exception:
        D = {}
    for lg in build_data.LEAGUE_FOTMOB:
        try:
            age = (now - dt.datetime.fromisoformat(D[lg]['fetched_at'])).total_seconds() / 3600
        except Exception:
            age = 99
        if age < EVERY_H and '--force' not in sys.argv:
            continue
        try:
            rows = build_data._fetch_upcoming_live(lg)
            build_data._fix_file_save(lg, rows)
            n = len(rows)
        except Exception as e:
            print(f'core7_fixtures {lg}: σφαλμα {type(e).__name__} {str(e)[:60]}')
            continue
        time.sleep(0.3)
        print(f'core7_fixtures {lg}: {n} επερχομενα')


if __name__ == '__main__':
    main()
