# -*- coding: utf-8 -*-
"""ufc_limits_timeline.py — 9/12/2026 (Στελιος: «με το api της pinnacle να καταγραφουμε την αυξηση οριων και το ανοιγμα,
οπως σε ποδοσφαιρο και μπασκετ»). Ιδια λογικη με euro_limits_timeline.py.

Πηγη: ufc_pin_log.jsonl (ριζα repo, καταγραφη Pinnacle καθε ~5′ απο 3/11· γραμμη σε ΚΑΘΕ αλλαγη τιμης Η οριου).
Για καθε βραδια (ημερομηνια ωρα Ελλαδας του 1ου αγωνα):
  • ΑΝΟΙΓΜΑ: ποτε εμφανιστηκε ο νικητης καθε αγωνα (μερα/ωρα Ελλαδας, μερες πριν), οριο στο ανοιγμα.
    Αγωνες που ηταν ηδη ανοιχτοι στο 1ο τρεξιμο (3/11, "pre_existing") ΔΕΝ μετρανε ως ανοιγμα.
  • ΟΡΙΑ: διαμεσο οριο (maxRiskStake $) που ισχυε Χ ωρες πριν την εναρξη καθε αγωνα, νικητης και συνολο γυρων (κυρια γραμμη).
python ufc/ufc_limits_timeline.py  [--log path]   → τυπωνει + γραφει ufc/live/ufc_limits_timeline.txt
"""
import json, os, sys, collections, statistics, datetime as dt
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = sys.argv[sys.argv.index('--log') + 1] if '--log' in sys.argv else os.path.join(HERE, '..', 'ufc_pin_log.jsonl')
OUT = os.path.join(HERE, 'live', 'ufc_limits_timeline.txt')
HS = (240, 168, 120, 96, 72, 48, 24, 12, 6, 3, 1, 0)
DAYS = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']


def T(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def gr(d):  # ωρα Ελλαδας (UTC+3 ως 25/10, μετα +2)
    return d + dt.timedelta(hours=3 if (d.month, d.day) < (10, 25) and d.month >= 4 else 2)


rows = [json.loads(l) for l in open(LOG, encoding='utf-8')]
NOW = dt.datetime.now(dt.timezone.utc)
ml = collections.defaultdict(list); tot = collections.defaultdict(list); first = {}; names = {}; start = {}
for r in rows:
    if r.get('special') or r.get('period') not in (0, None) or not r.get('start'):
        continue
    mid = r['mid']; start[mid] = T(r['start']); names[mid] = f"{r.get('f_home')} – {r.get('f_away')}"
    if r['type'] == 'moneyline' and r['key'] == 's;0;m':
        ml[mid].append(r)
        if mid not in first:
            first[mid] = r
    elif r['type'] == 'total':
        tot[mid].append(r)


def lim_at(rs, cut):
    prev = [r for r in rs if T(r['ts']) <= cut]
    return prev[-1].get('limit') if prev else None


def main_total(rs):  # κυρια γραμμη = αυτη με τις περισσοτερες εγγραφες
    c = collections.Counter(r['key'] for r in rs)
    k = c.most_common(1)[0][0] if c else None
    return [r for r in rs if r['key'] == k]


# βραδια = ημερα Ελλαδας του 1ου αγωνα· αγωνες με <14ω αποσταση στην ιδια βραδια
mids = sorted(ml, key=lambda m: start[m])
events = []
for m in mids:
    if events and (start[m] - start[events[-1][-1]]).total_seconds() < 14 * 3600:
        events[-1].append(m)
    else:
        events.append([m])

out = []
P = lambda s='': out.append(s)
for ev in events:
    s0 = gr(start[ev[0]])
    P('=' * 100)
    P(f'Βραδια {DAYS[s0.weekday()]} {s0:%d/%m} · αγωνες {len(ev)} · 1ος αγωνας {s0:%H:%M} ωρα Ελλαδας')
    # ανοιγματα
    op = []
    for m in ev:
        f = first[m]
        if f.get('first') is True:
            t = T(f['ts']); op.append((t, m, f.get('limit'), (start[m] - t).total_seconds() / 86400))
    pre = sum(1 for m in ev if first[m].get('first') == 'pre_existing')
    if op:
        op.sort()
        grp = collections.Counter(gr(t).strftime('%d/%m %H') for t, *_ in op)
        P(f'  ΑΝΟΙΓΜΑ νικητη: {len(op)} αγωνες με γνωστο ανοιγμα' + (f' (+{pre} ηδη ανοιχτοι στην 1η καταγραφη)' if pre else ''))
        for h, n in sorted(grp.items(), key=lambda x: dt.datetime.strptime(x[0], '%d/%m %H')):
            d = dt.datetime.strptime(h, '%d/%m %H').replace(year=s0.year)
            ex = [o for o in op if gr(o[0]).strftime('%d/%m %H') == h]
            P(f'     {DAYS[d.weekday()]} {h}:xx  {n:>2} αγωνες · {statistics.median(o[3] for o in ex):.1f} μερες πριν · '
              f'οριο στο ανοιγμα {sorted(set(o[2] for o in ex))}$')
    elif pre:
        P(f'  ΑΝΟΙΓΜΑ: αγνωστο (και οι {pre} ηταν ηδη ανοιχτοι στην 1η καταγραφη 3/11)')
    # σκαλες οριου νικητη: ποτε (ωρες μετα το ανοιγμα / ωρες πριν την εναρξη) εφτασε πρωτη φορα καθε επιπεδο
    for lvl in (2000, 5000, 10000):
        aft, bef = [], []
        for m in ev:
            hit = next((r for r in ml[m] if (r.get('limit') or 0) >= lvl), None)
            if hit:
                bef.append((start[m] - T(hit['ts'])).total_seconds() / 3600)
                if first[m].get('first') is True:
                    aft.append((T(hit['ts']) - T(first[m]['ts'])).total_seconds() / 3600)
        if bef:
            P(f'  νικητης ≥{lvl:>5}$: {len(bef):>2}/{len(ev)} αγωνες · πρωτη φορα {statistics.median(bef):.0f}ω πριν την εναρξη (διαμεσος)'
              + (f' · {statistics.median(aft):.0f}ω μετα το ανοιγμα' if aft else ''))
    P(f"   ωρες πριν   │" + ''.join(f'{h:>7}ω' if h else '  εναρξη' for h in HS))
    for lab, D, pick in (('νικητης $', ml, lambda rs: rs), ('γυροι O/U $', tot, main_total)):
        cells = []
        for h in HS:
            v = []
            for m in ev:
                cut = start[m] - dt.timedelta(hours=h)
                if cut > NOW:
                    continue
                x = lim_at(pick(D.get(m, [])), cut)
                if x is not None:
                    v.append(x)
            cells.append(f'{int(statistics.median(v)):>8}' if v else '       —')
        P(f'   {lab:<12}│' + ''.join(cells))
P()
P('Οριο = maxRiskStake Pinnacle σε $ (μεγιστο ρισκο ανα πονταρισμα), διαμεσος των αγωνων της βραδιας που ηταν ανοιχτοι εκεινη τη στιγμη.')
P('Γυροι = κυρια γραμμη συνολου (συνηθως 2.5 σε αγωνα 3 γυρων). Καταγραφη ανα ~5′ → ακριβεια ±5′.')
txt = '\n'.join(out)
print(txt)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'w', encoding='utf-8').write(txt + '\n')
