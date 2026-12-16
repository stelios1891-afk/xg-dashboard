# -*- coding: utf-8 -*-
"""red_backfill.py (16/12/2026) — περναει τον ορισμο αποβολης (red_events.py) στα υπαρχοντα αρχεια data_{διοργανωση}_{σεζον}.json ΟΛΩΝ των μοντελων ποδοσφαιρου.
Αλλαζει ΜΟΝΟ τα reds (και reds_et = παραταση, που δεν μετραει). Ματς χωρις γεγονοτα μενουν οπως ειναι και αναφερονται. Ξανατρεχει με ασφαλεια (ιδιο αποτελεσμα).
Χρηση: python red_backfill.py --src ΦΑΚΕΛΟΣ_ΜΕ_players [γεγονοτα.jsonl ...] [--missing λιστα.jsonl]   (γραφει στα data_*.json του τρεχοντος φακελου)
  πηγες γεγονοτων: {src}/players/fotmob_matchfull/*.jsonl.gz + βασικοι απο {src}/players/fotmob_lineups (CORE7) και οσα .jsonl δοθουν (μορφη step1b_events.py)
  --missing: γραφει ποια ματς με σκορ δεν εχουν γεγονοτα (για συμπληρωματικο κατεβασμα) και ΔΕΝ αλλαζει τιποτα."""
import sys, os, json, gzip, glob, collections
import red_events
sys.stdout.reconfigure(encoding='utf-8')
A = sys.argv[1:]; opt = lambda k: A[A.index(k) + 1] if k in A else None
SRC, MISS = opt('--src') or '.', opt('--missing')
EV = {}
for fp in [a for a in A if a.endswith('.jsonl') and a != MISS]:
    for l in open(fp, encoding='utf-8'):
        try: r = json.loads(l); EV[str(r['mid'])] = r
        except Exception: pass
for fp in glob.glob(os.path.join(SRC, 'players', 'fotmob_matchfull', '*.jsonl.gz')):
    start = {}; f2 = os.path.join(SRC, 'players', 'fotmob_lineups', os.path.basename(fp)[:-3])
    if os.path.exists(f2):
        for l in open(f2, encoding='utf-8'):
            try: r = json.loads(l)
            except Exception: continue
            start[str(r.get('mid'))] = [p for sd in ('h', 'a') for row in ((r.get(sd) or {}).get('st') or []) for p in (row if isinstance(row, list) else [row])]
    for l in gzip.open(fp, 'rt', encoding='utf-8'):
        try: r = json.loads(l)
        except Exception: continue
        if str(r['mid']) not in EV: EV[str(r['mid'])] = dict(r, st=start.get(str(r['mid']), []))
print('ματς με γεγονοτα:', len(EV))
tot = collections.Counter(); per = collections.defaultdict(collections.Counter); miss = []
for fp in sorted(glob.glob('data_*.json')):
    try: d = json.load(open(fp, encoding='utf-8'))
    except Exception as e: print('  δεν διαβαζεται:', fp, e); continue
    if not isinstance(d, dict): continue
    raw = open(fp, encoding='utf-8').read(4000); c = collections.Counter(); changed = False
    for mid, m in d.items():
        if not isinstance(m, dict) or m.get('hs') is None or m.get('as') is None or 'reds' not in m: continue
        c['ματς'] += 1; old = sorted((bool(r.get('home')), int(r.get('min') or 0)) for r in m.get('reds') or []); c['πριν'] += len(old)
        f = EV.get(str(m.get('mid') or mid)) or EV.get(str(mid))
        if f is None: c['χωρις'] += 1; c['μετα'] += len(old); miss.append(dict(mid=str(m.get('mid') or mid), f=fp)); continue
        reds, off = red_events.from_events(f)
        et = [r for r in reds if r['min'] > 90] if m.get('reg90') else []          # παραταση: δεν μετραει (euro_regulation.py)
        reds = [r for r in reds if r not in et]
        if m.get('reds') != reds: changed = True; m['reds'] = reds
        if m.get('reg90') and m.get('reds_et') != et: changed = True; m['reds_et'] = et
        if 'red_state' in m: m.pop('red_state'); changed = True
        c['μετα'] += len(reds); c['R'] += sum(r['kind'] == 'R' for r in reds); c['Y2'] += sum(r['kind'] == 'Y2' for r in reds); c['εκτος'] += len(off); c['παραταση'] += len(et)
        c['αλλαξαν'] += old != sorted((r['home'], r['min']) for r in reds)
    if changed and not MISS:
        json.dump(d, open(fp + '.tmp', 'w', encoding='utf-8'), ensure_ascii=('\\u' in raw)); os.replace(fp + '.tmp', fp); c['αρχεια'] += 1
    tot.update(c); per['_'.join(fp[5:-5].split('_')[:-1])].update(c)
if MISS:
    with open(MISS, 'w', encoding='utf-8') as fh: fh.writelines(json.dumps(r) + '\n' for r in miss)
    print('χωρις γεγονοτα:', len(miss), '→', MISS); sys.exit()
K = ['ματς', 'χωρις', 'πριν', 'μετα', 'R', 'Y2', 'εκτος', 'παραταση', 'αλλαξαν', 'αρχεια']
print(f"{'':26s}" + ' '.join(f'{k:>8s}' for k in K))
for lg in sorted(per): print(f'{lg:26s}' + ' '.join(f'{per[lg][k]:8d}' for k in K))
print(f"{'ΣΥΝΟΛΟ':26s}" + ' '.join(f'{tot[k]:8d}' for k in K))
