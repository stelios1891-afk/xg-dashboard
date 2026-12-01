# -*- coding: utf-8 -*-
"""
scanner_watchdog.py — ΦΥΛΑΚΑΣ ΤΟΥ SCANNER (1/12/2026, Στελιος «οκ» στο chat ελεγκτη).

Ο scanner γραφει στο repo («picks/market update») καθε ~6′ (μετρηση 3 εβδομαδων: διαμεσος 5.8′, 99% κατω απο 12′· κενα >30′ μονο 4 φορες,
ολα πραγματικα κολληματα: 41′, 64′, 85′, 329′). Αν κολλησει, τιποτα μεσα του δεν μπορει να ειδοποιησει — γι' αυτο ο φυλακας τρεχει σε
ΞΕΧΩΡΙΣΤΟ workflow (scanner-watchdog.yml, δικο του ρολοι):
  • τελευταια εγγραφη του scanner παλιοτερη απο 30′ → μηνυμα στο picks bot (μπορει να χανονται picks) + ξαναξεκιναει την αλυσιδα του
    scanner (workflow_dispatch chain=yes), εκτος αν περιμενει ηδη run στην ουρα
  • υπενθυμιση καθε 2 ωρες οσο μενει κολλημενος · μηνυμα οταν ξαναδουλεψει
Κατασταση: scanner_watchdog_state.json (actions cache, οχι στο repo).

1/12/2026 (ιδια μερα): το ρολοι του GitHub σε αυτο το repo πυροδοτει τις προγραμματισμενες δουλειες ελαχιστα (ο scanner «καθε 15′» ξεκιναει
απο το ρολοι ~3-4 φορες τη μερα· γι' αυτο ζει με αλυσιδα). Ο φυλακας με σκετο ρολοι δεν ετρεξε ουτε μια φορα σε 1 ωρα. ΑΡΑ:
  • --loop: ο φυλακας ζει ~55′, ελεγχει καθε 5′ και στο τελος ζηταει τον επομενο κρικο του (δικη του αλυσιδα, οπως ο scanner)
  • --ensure: το καλει ο scanner σε καθε περασμα — αν δεν τρεχει / δεν περιμενει κανενας φυλακας, τον ξεκιναει
Ετσι ο ενας ξαναξεκιναει τον αλλον· χανονται και οι δυο μονο αν σπασουν ταυτοχρονα (ή πεσει ολο το GitHub).
"""
import os, sys, json, datetime as dt, urllib.request

STALE_MIN = 30
REMIND_MIN = 120
STATE_F = 'scanner_watchdog_state.json'
SCAN_WF = 'scanner.yml'
SELF_WF = 'scanner-watchdog.yml'
LOOP_MIN, TICK_SEC = 55, 300
ALIVE = ('in_progress', 'queued', 'waiting', 'pending', 'requested')
MARK = 'picks/market update'
UTC = dt.timezone.utc


def _api(path, method='GET', data=None):
    tok = os.environ.get('GH_DISPATCH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    repo = os.environ.get('GH_REPO') or os.environ.get('GITHUB_REPOSITORY')
    if not tok or not repo:
        return None
    req = urllib.request.Request(f'https://api.github.com/repos/{repo}/{path}', method=method,
                                 data=(json.dumps(data).encode() if data is not None else None),
                                 headers={'Authorization': f'Bearer {tok}', 'Accept': 'application/vnd.github+json'})
    r = urllib.request.urlopen(req, timeout=20).read()
    return json.loads(r) if r else {}


def _T(s):
    return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(UTC)


def last_scanner_commit(commits):
    """commits (GitHub API, νεοτερα πρωτα) → ωρα της τελευταιας εγγραφης του scanner ή None."""
    for c in commits or []:
        msg = ((c.get('commit') or {}).get('message') or '')
        if msg.startswith(MARK):
            return _T(c['commit']['committer']['date'])
    return None


def decide(now, last, state):
    """→ (ενεργεια, νεα κατασταση). ενεργεια: None | 'alert' | 'remind' | 'recovered'."""
    st = dict(state or {})
    age = None if last is None else (now - last).total_seconds() / 60
    if age is not None and age <= STALE_MIN:
        if st.get('down_since'):
            st2 = {}
            return 'recovered', st2
        return None, st
    if not st.get('down_since'):
        st['down_since'] = now.isoformat(timespec='minutes'); st['last_alert'] = st['down_since']
        return 'alert', st
    if (now - _T(st['last_alert'])).total_seconds() / 60 >= REMIND_MIN:
        st['last_alert'] = now.isoformat(timespec='minutes')
        return 'remind', st
    return None, st


def _gr(t):
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo('Europe/Athens')).strftime('%d/%m %H:%M')
    except Exception:
        return (t + dt.timedelta(hours=2)).strftime('%d/%m %H:%M')


def need_start(runs, me=None):
    """runs του φυλακα (GitHub API) → True αν δεν τρεχει / δεν περιμενει κανενας (εκτος απο το run `me`)."""
    return not any(r.get('status') in ALIVE and r.get('id') != me for r in (runs or []))


def ensure():
    """το καλει ο scanner: αν δεν υπαρχει ζωντανος φυλακας → τον ξεκιναει (αλυσιδα)."""
    R = _api(f'actions/workflows/{SELF_WF}/runs?per_page=10')
    if R is None:
        print('watchdog ensure: χωρις token/repo (τοπικα) — τιποτα'); return
    if need_start(R.get('workflow_runs', [])):
        _api(f'actions/workflows/{SELF_WF}/dispatches', method='POST', data={'ref': 'main', 'inputs': {'chain': 'yes'}})
        print('watchdog ensure: δεν ετρεχε φυλακας → ΖΗΤΗΘΗΚΕ')
    else:
        print('watchdog ensure: ο φυλακας τρεχει ✓')


def loop():
    """~55′: ελεγχος καθε 5′· στο τελος ζηταει τον επομενο κρικο (αν δεν περιμενει ηδη αλλος)."""
    import time
    end = time.time() + LOOP_MIN * 60
    while True:
        try:
            main()
        except Exception as e:
            print(f'watchdog: ελεγχος απετυχε {type(e).__name__}: {e}')
        if time.time() + TICK_SEC > end:
            break
        time.sleep(TICK_SEC)
    try:
        me = int(os.environ.get('GITHUB_RUN_ID', '0')) or None
        R = (_api(f'actions/workflows/{SELF_WF}/runs?per_page=10') or {}).get('workflow_runs', [])
        if need_start(R, me):
            _api(f'actions/workflows/{SELF_WF}/dispatches', method='POST', data={'ref': 'main', 'inputs': {'chain': 'yes'}})
            print('watchdog: επομενος κρικος ζητηθηκε')
        else:
            print('watchdog: περιμενει ηδη επομενος κρικος')
    except Exception as e:
        print(f'watchdog: αιτημα επομενου κρικου απετυχε {type(e).__name__} (ο scanner θα τον ξαναξεκινησει)')


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    now = dt.datetime.now(UTC)
    C = _api('commits?sha=main&per_page=60')
    if C is None:
        print('watchdog: χωρις token/repo (τοπικα) — τιποτα'); return
    last = last_scanner_commit(C)
    try:
        state = json.load(open(STATE_F, encoding='utf-8'))
    except Exception:
        state = {}
    act, state = decide(now, last, state)
    age = None if last is None else int((now - last).total_seconds() / 60)
    print(f'watchdog: τελευταια εγγραφη scanner {last} ({age}′ πριν) → {act}')
    msg = None
    if act in ('alert', 'remind'):
        kicked = ''
        try:
            R = (_api(f'actions/workflows/{SCAN_WF}/runs?per_page=10') or {}).get('workflow_runs', [])
            queued = [r for r in R if r['status'] in ('queued', 'waiting', 'pending', 'requested')]
            running = [r for r in R if r['status'] == 'in_progress']
            if queued:
                kicked = 'Υπάρχει ήδη run του scanner στην ουρά.'
            else:
                _api(f'actions/workflows/{SCAN_WF}/dispatches', method='POST', data={'ref': 'main', 'inputs': {'chain': 'yes'}})
                kicked = '🔄 Ζήτησα επανεκκίνηση του scanner' + (' (ένα run φαίνεται ακόμα «σε εξέλιξη» — μπορεί να έχει κολλήσει).' if running else '.')
        except Exception as e:
            kicked = f'Η επανεκκίνηση απέτυχε ({type(e).__name__}).'
        repo = os.environ.get('GH_REPO') or os.environ.get('GITHUB_REPOSITORY')
        head = '🚨 Ο SCANNER ΣΤΑΜΑΤΗΣΕ' if act == 'alert' else '🚨 Ο scanner είναι ΑΚΟΜΑ σταματημένος'
        msg = (f"{head}" + chr(10) + f"Τελευταία εγγραφή: {_gr(last) if last else '—'} ώρα Ελλάδας ({age if age is not None else '?'}′ πριν)."
               + chr(10) + 'Όσο είναι σταματημένος δεν βγαίνουν picks ούτε ειδοποιήσεις.' + chr(10) + kicked
               + (chr(10) + f'https://github.com/{repo}/actions/workflows/{SCAN_WF}' if repo else ''))
    elif act == 'recovered':
        msg = f"✅ Ο scanner ξαναδουλεύει (τελευταία εγγραφή {_gr(last)} ώρα Ελλάδας)."
    if msg:
        try:
            import notify
            notify.send(msg, channel='picks')
        except Exception as e:
            print(f'watchdog: Telegram σφαλμα {type(e).__name__}: {e}')
    json.dump(state, open(STATE_F, 'w', encoding='utf-8'))


if __name__ == '__main__':
    if '--ensure' in sys.argv:
        try:
            ensure()
        except Exception as _e:
            print(f'watchdog ensure: {type(_e).__name__}: {_e}')
    elif '--loop' in sys.argv:
        loop()
    else:
        main()
