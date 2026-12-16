# -*- coding: utf-8 -*-
"""red_events.py (15/12/2026, αποφαση Στελιου μετα το τεστ 14) — ΕΝΑΣ ορισμος αποβολης για ολους τους fetchers.

ΑΠΟΒΟΛΗ = απευθειας κοκκινη (FotMob card 'Red') ή ΔΕΥΤΕΡΗ ΚΙΤΡΙΝΗ (card 'YellowRed') σε παικτη που ΒΡΙΣΚΕΤΑΙ ΣΤΟ ΓΗΠΕΔΟ.
Δεν μετρανε: καρτες σε παγκο, προπονητη/στελεχος, παικτη που εχει ηδη αλλαχτει ή δεν εχει μπει ακομα.
(Ως τις 15/12 οι fetchers εψαχναν 'RedYellow' — ονομα που το FotMob δεν χρησιμοποιει — και εχαναν ολες τις δευτερες κιτρινες.)

ΣΚΟΡ ΣΤΗΝ ΑΠΟΒΟΛΗ (πεδιο st σε καθε αποβολη) = κατασταση της ομαδας που αποβληθηκε ('ahead' / 'level' / 'behind'), απο ΟΛΑ τα γκολ ως εκεινη τη στιγμη
(και πεναλτι, και αυτογκολ). Το red_modes.team_adj διαβαζει το st της ΠΡΩΤΗΣ αποβολης. Ο τυπος και οι σταθερες της διορθωσης ΔΕΝ αλλαζουν εδω.
Ιδιος κανονας «στο γηπεδο» με το players/_audit/red_test14/t14_data.py."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
_FIX = None


def manual_fixes():
    """χειροκινητες διορθωσεις (ματς οπου το FotMob εχει λαθος): {mid: [{min, ov, home, kind}]}· κλειδια που αρχιζουν με '_' αγνοουνται."""
    global _FIX
    if _FIX is None:
        fp = os.path.join(HERE, 'red_manual_fixes.json')
        _FIX = {str(k): v for k, v in (json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else {}).items() if not str(k).startswith('_')}
    return _FIX


def _tk(t, o):
    return (int(t or 0), int(o or 0))


def _int(v):
    try: return int(v)
    except Exception: return None


def dismissals(mid, cards, subs, goals, played, starters):
    """cards [(λεπτο, καθυστερηση, 'h'|'a', παικτης, ειδος)] · subs [(λεπτο, καθυστερηση, πλευρα, ΜΠΑΙΝΕΙ, ΒΓΑΙΝΕΙ)] · goals [(λεπτο, καθυστερηση, πλευρα)]
    played = ταυτοτητες παικτων με λεπτα συμμετοχης · starters = βασικοι (αν λειπουν ΚΑΙ τα δυο, η καρτα μετραει εκτος αν ο παικτης ειχε ηδη αλλαχτει).
    Επιστρεφει (reds, off): reds = [{'home', 'min', 'ov', 'kind', 'st'}] ταξινομημενες· off = καρτες εκτος γηπεδου με αιτια."""
    played = {_int(p) for p in played or [] if _int(p) is not None}; starters = {_int(p) for p in starters or [] if _int(p) is not None}
    s_in, s_out = {}, {}
    for s in subs or []:
        t, o, sd, p_in, p_out = s[:5]
        if p_in is not None: s_in[_int(p_in)] = _tk(t, o)
        if p_out is not None: s_out[_int(p_out)] = _tk(t, o)

    def on_pitch(pid, when):
        if pid is None: return 'χωρις παικτη (παγκος/προπονητης)'
        if pid == 0: return ''                                                  # αγνωστη ταυτοτητα σε παλια ματς → μετραει
        if (played or starters) and pid not in played and pid not in starters and pid not in s_in: return 'δεν επαιξε (παγκος)'
        if pid in s_out and s_out[pid] < when: return 'ειχε ηδη αντικατασταθει'
        if pid in s_in and s_in[pid] > when: return 'δεν ειχε μπει ακομα'
        return ''
    reds, off = [], []
    for c in cards or []:
        t, o, sd, pid, kind = c[:5]
        if kind not in ('Red', 'YellowRed'): continue
        why = on_pitch(_int(pid), _tk(t, o))
        rec = dict(home=(sd == 'h'), min=int(t or 0), ov=int(o or 0), kind=('R' if kind == 'Red' else 'Y2'))
        (off if why else reds).append(dict(rec, why=why) if why else rec)
    if str(mid) in manual_fixes():
        reds = [dict(home=bool(d['home']), min=int(d['min']), ov=int(d.get('ov') or 0), kind=('R' if d.get('kind') in ('R', 'κοκκινη') else 'Y2')) for d in manual_fixes()[str(mid)]]
    reds.sort(key=lambda r: (r['min'], r['ov']))
    for r in reds:
        key = (r['min'], r['ov'])
        own = sum(1 for g in goals or [] if _tk(g[0], g[1]) <= key and (g[2] == 'h') == r['home'])
        opp = sum(1 for g in goals or [] if _tk(g[0], g[1]) <= key and (g[2] == 'h') != r['home'])
        r['st'] = 'ahead' if own > opp else ('level' if own == opp else 'behind')
    return reds, off


def _ids(x):
    out = []
    for p in x or []:
        if isinstance(p, list): out += _ids(p)
        elif isinstance(p, dict) and _int(p.get('id')) is not None: out.append(_int(p['id']))
    return out


def from_details(d, mid=None):
    """Απο την απαντηση του FotMob για ενα ματς (matchDetails ή pageProps). Επιστρεφει (reds, off)."""
    c = d.get('content') or {}
    cards, subs, goals = [], [], []
    for e in (((c.get('matchFacts') or {}).get('events') or {}).get('events') or []):
        t = e.get('type'); sd = 'h' if e.get('isHome') else 'a'
        if t == 'Substitution':
            sw = e.get('swap') or [{}, {}]
            subs.append((e.get('time'), e.get('overloadTime'), sd, _int((sw[0] or {}).get('id')), _int((sw[1] or {}).get('id')) if len(sw) > 1 else None))
        elif t == 'Card': cards.append((e.get('time'), e.get('overloadTime'), sd, (e.get('player') or {}).get('id'), e.get('card')))
        elif t == 'Goal': goals.append((e.get('time'), e.get('overloadTime'), sd))
    played = [pid for pid, p in (c.get('playerStats') or {}).items()
              if any(((v or {}).get('stat') or {}).get('value') for blk in p.get('stats') or [] for k, v in (blk.get('stats') or {}).items() if k == 'Minutes played')]
    lu = c.get('lineup') or {}; starters = _ids((lu.get('homeTeam') or {}).get('starters')) + _ids((lu.get('awayTeam') or {}).get('starters'))
    if not starters and isinstance(lu.get('lineup'), list):
        for tm in lu['lineup']: starters += _ids((tm or {}).get('players'))
    if mid is None: mid = (d.get('general') or {}).get('matchId')
    return dismissals(mid, cards, subs, goals, played, starters)


def from_events(r):
    """Απο εγγραφη του step1b_events.py / fotmob_matchfull (cards, subs, goals, played|ps, st)."""
    played = r.get('played') if r.get('played') is not None else list((r.get('ps') or {}).keys())
    st = r.get('st') or {}; starters = (st.get('h') or []) + (st.get('a') or []) if isinstance(st, dict) else st
    return dismissals(r.get('mid'), [c[:5] for c in r.get('cards') or []], [s[:5] for s in r.get('subs') or []], [(g[0], g[1], g[2]) for g in r.get('goals') or []], played, starters)
