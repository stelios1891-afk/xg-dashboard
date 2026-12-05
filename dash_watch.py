# -*- coding: utf-8 -*-
"""dash_watch.py — ειδοποιηση info bot οταν το online dashboard (Streamlit) σταματησει (5/12/2026, Στελιος:
«δεν θελω να το ανακαλυπτω οταν το ανοιγω»).
Πηγη: το δελτιο υγειας dash_health.jsonl (κλαδι dash-health) — το γραφει το ιδιο το app καθε 15′ (dashboard/self_update.py).
Αν η τελευταια γραμμη του Cloud (root /mount/...) ειναι παλιοτερη απο 60′ → ΕΝΑ μηνυμα «σταματησε»· οταν ξαναγραψει → «ξαναλειτουργει».
Επισης: αν η αυτοματη ενημερωση γραφει ΣΦΑΛΜΑ για >60′ → μηνυμα.
Κατασταση: dash_watch_state.json (commit απο το scanner_tick.sh). Τρεχει μεσα στον scanner (καθε ~5′)."""
import json, os, subprocess, datetime as dt

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(ROOT, 'dash_watch_state.json')
STALE_MIN = 60


def _last_cloud():
    try:
        subprocess.run(['git', 'fetch', '-q', '--depth=1', 'origin', '+refs/heads/dash-health:refs/remotes/origin/dash-health'],
                       cwd=ROOT, check=True, capture_output=True, timeout=60)
        txt = subprocess.run(['git', 'show', 'refs/remotes/origin/dash-health:dash_health.jsonl'], cwd=ROOT,
                             check=True, capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
    except Exception as e:
        print('dash_watch: δεν διαβαστηκε το δελτιο:', e)
        return None
    for line in reversed(txt.strip().splitlines()):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if str(r.get('root', '')).startswith('/mount/'):
            return r
    return None


def _gr(t):
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('Europe/Athens')).strftime('%d/%m %H:%M')
    except Exception:
        return t.strftime('%d/%m %H:%M UTC')


def main():
    r = _last_cloud()
    if not r:
        return
    now = dt.datetime.now(dt.timezone.utc)
    t = dt.datetime.fromisoformat(r['t'])
    age = (now - t).total_seconds() / 60
    try:
        st = json.load(open(STATE, encoding='utf-8'))
    except Exception:
        st = {}
    down = age > STALE_MIN
    err = bool(r.get('err')) or str(r.get('state', '')).startswith('ΣΦΑΛΜΑ')
    msg = None
    if down and not st.get('down'):
        msg = (f'⚠️ Το online dashboard σταματησε — τελευταιο σημαδι ζωης {_gr(t)} (πριν {age / 60:.1f} ωρες).\n'
               'Λυση: share.streamlit.io → ⋮ στην εφαρμογη → Reboot app. Τα picks/Telegram δεν επηρεαζονται.')
    elif not down and st.get('down'):
        msg = f'✅ Το online dashboard ξαναλειτουργει (σημαδι ζωης {_gr(t)}).'
    elif not down and err and not st.get('err'):
        msg = f'⚠️ Dashboard: η αυτοματη ενημερωση δεδομενων βγαζει σφαλμα: {str(r.get("err"))[:200]}'
    if msg:
        try:
            import notify
            notify.send(msg, channel='info')
        except Exception as e:
            print('dash_watch: αποτυχια αποστολης', e)
        print(msg)
    new = {'down': down, 'err': err and not down, 'last': r['t'], 'checked': now.isoformat(timespec='seconds')}
    if {k: new[k] for k in ('down', 'err')} != {k: st.get(k) for k in ('down', 'err')}:
        json.dump(new, open(STATE, 'w', encoding='utf-8'))


if __name__ == '__main__':
    main()
