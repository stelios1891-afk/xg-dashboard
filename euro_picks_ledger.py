"""
euro_picks_ledger.py — ΗΜΕΡΟΛΟΓΙΟ ευρωπαϊκων picks (UCL/UEL/UECL) για το Pick History (26/9/2026, εντολη Στελιου).

Ιδιος κανονας με τα εγχωρια και τις εθνικες:
  • ΕΙΣΟΔΟΣ = η πρωτη σαρωση μεσα σε 72ω πριν τη σεντρα οπου το pick ειναι ενεργο (τιμη/γραμμη εκεινης της στιγμης)·
    ενα pick ανα ματς & πλευρα (AH γηπ./φιλοξ., over/under — ενα pick συνολων ανα ματς, 10/10· 1/12: η σκια UCL dog 4-10% εχει δικο της κλειδι |band). Ενα pick που ηρθε νωριτερα μπαινει οταν «περασει» στις 72ω.
  • ΚΛΕΙΣΙΜΟ = τελευταια καταγραφη του euro_odds_hist.jsonl πριν τη σεντρα (Odds API, ιδιο feed με τα picks).
  • ΑΠΟΤΕΛΕΣΜΑ + xG = FotMob matchDetails (σκορ, αθροισμα xG σουτ ανα ομαδα).
  • UEL = ΣΚΙΑ (no_play) — γραφεται, δεν παιζεται. ΕΞΑΙΡΕΣΗ 9/10/2026: UEL φαβορι εντος (rule='uel_home_fav', κλειδι mid|1|uel_hf) = ΚΑΝΟΝΙΚΟ.
Τρεχει στον scanner (scanner_tick.sh) μετα το euro_shadow_scan.py. Αρχειο: euro_picks_ledger.jsonl.

Χρηση:  python euro_picks_ledger.py              (καταγραφη + εκκαθαριση)
        python euro_picks_ledger.py --backfill   (μια φορα: αναδρομικα απο το git ιστορικο του euro_value_latest.json)
"""
import os, sys, json, subprocess, datetime as dt
import fotmob_compat  # 1/12/2026: FotMob api → σελιδα οταν ζηταει κλειδι x-mas (401)
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
LED_F = os.path.join(ROOT, 'euro_picks_ledger.jsonl')
LATEST_F = os.path.join(ROOT, 'euro_value_latest.json')
HIST_F = os.path.join(ROOT, 'euro_odds_hist.jsonl')
UTC = dt.timezone.utc
ENTRY_H = 72
# 16/10/2026 (Στελιος «την Πεμπτη, αφου παιχτουν οι 2 μερες του Champions, να ανοιγουν κανονικα τα picks»): Champions League φαβορι /
# αουτσαιντερ / DNB / over (Α & Β) γραφονται & στελνονται απο τις 168ω πριν (οι γραμμες βγαινουν ~Πεμπτη). UNDER μενουν ≤72ω.
# ucl_early_honest (+_totals, _B) & ucl_friday_cohort: με ΤΙΜΙΟ μοντελο (−4/−7 μερες) τα νωρις ειναι ισα ή καλυτερα (νεα μορφη, ιδια picks
# Παρασκευης → κλεισιμο: φαβ +17.6→+14.2%, over Α +13.3→+10.9%, over Β +19.4→+16.4%, dogs +15.9→+13.2%)· under νωρις ≈0 (+1.6%).
ENTRY_H_UCL_EARLY = 168
UCL_EARLY_ROLES = ('fav', 'dog', 'dnb', 'over')
BAND_RULE = 'ucl_dog_band_shadow'


def entry_h(p):
    return ENTRY_H_UCL_EARLY if p.get('comp') == 'ChampionsLeague' and p.get('role') in UCL_EARLY_ROLES else ENTRY_H


def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)
    except Exception:
        return None


def _jsonl(f):
    out = []
    if os.path.exists(f):
        for ln in open(f, encoding='utf-8'):
            if ln.strip():
                try:
                    out.append(json.loads(ln))
                except Exception:
                    pass
    return out


def _key(p):
    if p.get('rule') == 'uel_home_fav':        # 9/10/2026: χωριστο ρευμα — το κανονικο UEL φαβορι εντος δεν μπλοκαρεται απο τη σκια
        return f"{p['mid']}|1|uel_hf"
    if p.get('role') in ('over', 'under'):        # 10/10: over / under = χωριστα κλειδια, αλλα ΕΝΑ pick συνολων ανα ματς (βλ. entries)
        return f"{p['mid']}|{p['role']}"
    # 1/12/2026 (Στελιος «ναι περνα το»): η ΣΚΙΑ αουτσαιντερ UCL ζωνης 4-10% εχει ΔΙΚΟ ΤΗΣ κλειδι → δεν κλειδωνει πια το κανονικο pick.
    # Αν το ιδιο αουτσαιντερ περασει αργοτερα το 10% (≤168ω, οχι πρωτη φορα <2ω → late2h), γραφεται & στελνεται ΤΟΤΕ, στην τιμη εκεινης
    # της στιγμης. Ετσι οριζουν το pick τα ucl_dog_loso / ucl_newformat_all («πρωτη φορα με edge ≥ κατωφλι»: νεα μορφη 59 picks +12.4μ
    # vs 40 picks +7.3μ οταν μετρα μονο το edge της πρωτης εμφανισης). Φετος κλειδωθηκαν ετσι 3 ματς (Lille, Fenerbahce, AEK).
    if p.get('rule') == BAND_RULE:
        return f"{p['mid']}|{p['side']}|band"
    return f"{p['mid']}|{p['side']}"


class Keys(set):
    """κλειδια του ημερολογιου + shadow_tot: ποια κλειδια συνολων (mid|over, mid|under) ειναι ΣΚΙΕΣ (no_play)."""
    shadow_tot = frozenset()


def _have():
    """κλειδια που υπαρχουν ηδη στο ημερολογιο. Παλιες σκιες ζωνης 4-10% (κλειδι mid|side, πριν την 1/12) → μεταφερονται ΜΙΑ φορα στο
    νεο κλειδι mid|side|band (ξαναγραφεται το αρχειο), ωστε να μην κλειδωνουν το κανονικο pick και να μη βγει διπλο κλειδι."""
    rows = _jsonl(LED_F); moved = 0
    for r in rows:
        if r.get('rule') == BAND_RULE and not str(r.get('key', '')).endswith('|band'):
            r['key'] = f"{r['mid']}|{r['side']}|band"; moved += 1
    if moved:
        with open(LED_F + '.tmp', 'w', encoding='utf-8') as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + chr(10))
        os.replace(LED_F + '.tmp', LED_F)
        print(f'euro ledger: {moved} σκιες ζωνης 4-10% → κλειδι |band')
    have = Keys(r['key'] for r in rows)
    have.shadow_tot = {r['key'] for r in rows if r.get('mkt') in ('OVER', 'UNDER') and r.get('no_play')}
    return have


def entries(picks, t, have):
    """picks (euro_value_latest) της σαρωσης τη στιγμη t → νεες εισοδοι ≤72ω (μια ανα ματς & πλευρα)."""
    out = []
    for p in picks:
        ko = _dt(p.get('ko'))
        if ko is None:
            continue
        hb = (ko - t).total_seconds() / 3600
        if p.get('eu_ok') is False:   # 16/10 UCL · 1/12 ολες οι διοργανωσεις (euro_fresh_guard): ομαδα με ματς που δεν εχει περασει στις δυναμεις → αναμονη
            continue
        if p.get('rule') == 'uel_home_fav_wait':   # 9/10: UEL φαβορι εντος εκτος παραθυρου 12-36ω = μονο ενδειξη, δεν γραφεται
            continue
        k = _key(p)
        _np = bool(p.get('no_play')) or (p.get('comp') == 'EuropaLeague' and p.get('rule') != 'uel_home_fav')
        if p.get('role') in ('over', 'under'):
            _opp = f"{p['mid']}|{'under' if p['role'] == 'over' else 'over'}"
            # 10/10: ηδη pick στην αντιθετη πλευρα του συνολου → δεν γραφεται/στελνεται. 1/12/2026 (Στελιος «οκ περνα το»): μια ΣΚΙΑ
            # (no_play, π.χ. ucl_under_shadow απο 19/10) στην αντιθετη πλευρα ΔΕΝ κλειδωνει πια το ΚΑΝΟΝΙΚΟ pick (0 περιπτωσεις σε 33 σκιες ως 1/12).
            if _opp in have and not (not _np and _opp in getattr(have, 'shadow_tot', ())):
                continue
        if p.get('rule') == BAND_RULE and f"{p['mid']}|{p['side']}" in have:
            continue                                   # 1/12: ηδη κανονικο pick (≥10%) σε αυτη την πλευρα → το edge ξαναπεσε, δεν γραφεται σκια
        if 0 < hb <= entry_h(p) and k not in have:
            have.add(k)
            if _np and p.get('role') in ('over', 'under') and hasattr(have, 'shadow_tot'):
                have.shadow_tot.add(k)
            up = bool(p.get('comp') == 'ChampionsLeague' and p.get('role') == 'dog' and not p.get('rule') and f"{k}|band" in have)
            out.append(dict(key=k, seen=t.isoformat(timespec='minutes'), hours_before=round(hb, 1), mid=str(p['mid']), comp=p['comp'],
                            rnd=p.get('rnd'), ko=ko.strftime('%Y-%m-%dT%H:%M'), home=p['home'], away=p['away'], hid=p.get('hid'),
                            aid=p.get('aid'), mkt={'over': 'OVER', 'under': 'UNDER'}.get(p.get('role'), 'AH'), role=p.get('role'), side=p['side'],
                            line=p['line'], odds=p['odds'], edge=p['edge'], band=p.get('band'), rule=p.get('rule'),
                            lim=p.get('lim'),   # 10/10: ορια Pinnacle τη στιγμη της εισοδου
                            **({'up_from_band': True} if up else {}),   # 1/12: ξεκινησε σκια 4-10%, περασε το 10% τωρα
                            **({'fatigue': p['fatigue']} if p.get('fatigue') else {}),   # 16/10: σερι εκτος φιλοξ. (fatigue_flags — μονο ενδειξη)
                            # UEL κλειστο 11/9 (σκια) — ΕΞΑΙΡΕΣΗ 9/10/2026: UEL φαβορι εντος (rule uel_home_fav) = κανονικο
                            no_play=(bool(p.get('no_play')) if p.get('rule') == 'uel_home_fav'
                                     else bool(p.get('no_play')) or p['comp'] == 'EuropaLeague')))
    return out


# 10/10/2026 (Στελιος): TELEGRAM για τα ΚΑΝΟΝΙΚΑ ευρωπαικα picks — ΜΟΝΟ Champions League (φαβορι/αουτσαιντερ) και
# UEL φαβορι εντος (rule uel_home_fav). ΟΧΙ Conference League («να το δουλεψουμε πρωτα»), ΟΧΙ σκιες.
# 10/10 (βραδυ, «περνα 4% για over και 10% για under»): + ΣΥΝΟΛΑ Champions League (over ≥4%, under ≥10%) — ΟΧΙ UEL/UECL συνολα.
# 10/10 («περνα μονο τα dnb»): + DNB Champions League (γραμμη 0, ≥4%). Ενα μηνυμα ανα pick, τη στιγμη που γραφεται στο ημερολογιο (πρωτη εμφανιση ≤72ω· UEL στο παραθυρο 12-36ω).
# 12/10/2026 (Στελιος «θελω να ερχονται στο telegram και να μετρανε σαν κανονικα picks»): + CONFERENCE LEAGUE — κατηγορια Α:
# φαβορι ≥4%, αουτσαιντερ ≥10%, over ≥−2% (οι σκιες/no_play ΟΧΙ). Τα UECL ηταν ηδη κανονικα στο ημερολογιο, τωρα και Telegram.
TG_COMPS = {'ChampionsLeague', 'ConferenceLeague'}
COMP_LAB = {'ChampionsLeague': 'Champions League', 'EuropaLeague': 'Europa League', 'ConferenceLeague': 'Conference League'}
_DAYS = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']


def tg_ok(r):
    if r.get('no_play'):
        return False
    if r.get('mkt') in ('OVER', 'UNDER'):
        return r.get('comp') in TG_COMPS
    if r.get('mkt') != 'AH' or r.get('role') not in ('fav', 'dog', 'dnb'):     # 10/10: + DNB UCL
        return False
    return r.get('rule') == 'uel_home_fav' or r.get('comp') in TG_COMPS


def _athens(ko):
    try:
        from zoneinfo import ZoneInfo
        return ko.astimezone(ZoneInfo('Europe/Athens'))
    except Exception:                               # χωρις tzdata: θερινη ως την τελευταια Κυριακη Οκτωβριου
        last_sun = max(dt.date(ko.year, 10, d) for d in range(25, 32) if dt.date(ko.year, 10, d).weekday() == 6)
        dst = dt.date(ko.year, 3, 25) <= ko.date() < last_sun
        return ko + dt.timedelta(hours=3 if dst else 2)


# 13/10/2026 (Στελιος «αν προκυπτουν μπετς το τελευταιο 2ωρο να ερχεται στο αλερτ και αυτο το αποτελεσμα … να μου το θυμιζει»):
# ΣΗΜΕΙΩΣΗ μονο (το pick μενει κανονικο). ucl_last2h_test: Champions League, πρωτη εμφανιση <2ω πριν τη σεντρα —
# χαντικαπ −13% (21 picks 2022-26) / −28% (14, νεα μορφη, 0/2 σεζον)· συνολα θετικα (over +17% 13 · under +35% 6). Μικρο δειγμα.
# 13/10 (αργοτερα, «περνα το 1»): τα ΧΑΝΤΙΚΑΠ UCL του τελευταιου 2ωρου εγιναν ΚΑΤΑΓΡΑΦΗ (euro_shadow_scan rule late2h, no_play) → δεν
# στελνονται· η σημειωση μενει μονο για τα ΣΥΝΟΛΑ (κανονικα).
LATE2H_NOTE = {'TOT': '⏱ βγήκε στο τελευταίο 2ωρο · ιστορικά τα σύνολα UCL εδώ θετικά (over +17%, under +35%) · μικρό δείγμα'}


def _late2h(r):
    try:
        return r.get('comp') == 'ChampionsLeague' and float(r.get('hours_before')) < 2
    except (TypeError, ValueError):
        return False


def _early_note(r):
    try:
        hb = float(r.get('hours_before'))
    except (TypeError, ValueError):
        return ''
    return (chr(10) + f'🕐 νωρίς pick ({hb / 24:.1f} μέρες πριν) · όρια ακόμα χαμηλά') if hb > ENTRY_H else ''


# 4/12/2026 (Στελιος «ναι προσθεσε μια σημειωση σε τετοια πικς και το λογο»): ΣΗΜΕΙΩΣΗ μονο, το pick μενει κανονικο και δεν κοβεται τιποτα.
# Το επιπεδο λιγκας (league_offsets) βγαινει απο γεφυρες παικτων· τα αποτελεσματα 2022-26 δειχνουν οτι υποτιμα Δανια/Νορβηγια/Πολωνια
# (υπολοιπο γκολ t +3.4 / +3.5 / +2.0) και ισως υπερτιμα την Ελλαδα (t −1.6). review/euro_audit/league_cells_out.txt (7 κανονες χαντικαπ):
# picks ΚΟΝΤΡΑ σε ομαδα Δανιας/Νορβηγιας/Πολωνιας 63 picks +2.4% (φετος 17 picks −0.6%) εναντι +19.0% (366 picks) στα ματς χωρις τετοια ομαδα·
# picks ΥΠΕΡ ελληνικης ομαδας 18.5 picks −2.3 μοναδες. Διορθωση επιπεδου / φιλτρο ΔΕΝ περασαν το κριτηριο → μονο ενδειξη στο μηνυμα.
LG_UNDER = {'DanishSuperLiga': 'Δανίας', 'Eliteserien': 'Νορβηγίας', 'Ekstraklasa': 'Πολωνίας'}
LG_OVER = {'GreeceSL': 'ελληνική'}
_PROJ_LG = None


def _lg_of(mid):
    """(λιγκα γηπεδουχου, λιγκα φιλοξενουμενου) του ματς απο το euro_projections.json· (None, None) αν δεν βρεθει."""
    global _PROJ_LG
    if _PROJ_LG is None:
        try:
            d = json.load(open(os.path.join(ROOT, 'euro_projections.json'), encoding='utf-8'))
            _PROJ_LG = {str(m.get('mid')): (m.get('lg_h'), m.get('lg_a')) for m in d.get('matches', [])}
        except Exception:
            _PROJ_LG = {}
    return _PROJ_LG.get(str(mid), (None, None))


def lg_flag(r):
    """σημανση επιπεδου λιγκας για pick ΧΑΝΤΙΚΑΠ: λιστα απο ('vs_under', λιγκα αντιπαλου) / ('on_over', λιγκα δικης μας ομαδας)."""
    if r.get('mkt') != 'AH':
        return []
    lh, la = _lg_of(r.get('mid'))
    own, opp = (lh, la) if r.get('side') == 1 else (la, lh)
    out = []
    if opp in LG_UNDER:
        out.append(['vs_under', opp])
    if own in LG_OVER:
        out.append(['on_over', own])
    return out


def _lg_note(r):
    NL = chr(10); s = ''
    for kind, lg in (r.get('lg_flag') or []):
        if kind == 'vs_under' and lg in LG_UNDER:
            s += NL + (f'⚠ επίπεδο λίγκας: το μοντέλο υποτιμά τις ομάδες {LG_UNDER[lg]} · picks κόντρα σε ομάδες '
                       'Δανίας/Νορβηγίας/Πολωνίας 2022-26: +2% (63 picks) έναντι +19% στα υπόλοιπα')
        elif kind == 'on_over' and lg in LG_OVER:
            s += NL + (f'⚠ επίπεδο λίγκας: το μοντέλο ίσως υπερτιμά την {LG_OVER[lg]} λίγκα · picks υπέρ ελληνικών ομάδων '
                       '2022-26: −2.3 μονάδες (18.5 picks) · μικρό δείγμα')
    return s


def tg_msg(rows):
    NL = chr(10)
    out = [f"🌍 {len(rows)} ΝΕΑ ευρωπαϊκά picks"]
    for r in sorted(rows, key=lambda x: x['ko']):
        lk = _athens(_dt(r['ko']))
        if r.get('mkt') in ('OVER', 'UNDER'):        # 10/10: συνολα UCL
            lim = (r.get('lim') or {}).get('totals')
            out.append(NL + f"📅 {_DAYS[lk.weekday()]} {lk.strftime('%d/%m %H:%M')} · {COMP_LAB.get(r['comp'], r['comp'])}" + NL +
                       f"{r['home']} - {r['away']}, {'Over' if r['mkt'] == 'OVER' else 'Under'} {r['line']:g} @{r['odds']:.2f}" + NL +
                       f"edge {r['edge'] * 100:.0f}% · γκολ" + (f" · όριο Pinnacle {lim:,.0f}".replace(',', '.') if lim else '')
                       + (NL + LATE2H_NOTE['TOT'] if _late2h(r) else '')
                       + (NL + 'Conference Β · ομάδα χωρίς FotMob' + NL + '⏰ παίξε το αργότερο ως ' +
                          (lambda d: f"{_DAYS[d.weekday()]} {d.strftime('%d/%m %H:%M')}")(_athens(_dt(r['ko']) - dt.timedelta(hours=12))) + ' (12ω πριν)'
                          if r.get('rule') == 'uecl_b_under' else '')
                       + (NL + r['fatigue'] if r.get('fatigue') else '')   # 13/10 · 14/10 προθεσμια · 16/10 σερι εκτος
                       + _early_note(r))
            continue
        team = r['home'] if r['side'] == 1 else r['away']
        tag = ((NL + '⭐ UEL φαβορί εντός · μικρό stake') if r.get('rule') == 'uel_home_fav' else
               (NL + 'Conference Β · αουτσάιντερ χωρίς FotMob') if r.get('rule') == 'uecl_b_dog' else '')   # 13/10
        out.append(NL + f"📅 {_DAYS[lk.weekday()]} {lk.strftime('%d/%m %H:%M')} · {COMP_LAB.get(r['comp'], r['comp'])}" + NL +
                   (f"{r['home']} - {r['away']}, {team} DNB (0) @{r['odds']:.2f}" if r.get('role') == 'dnb' else
                    f"{r['home']} - {r['away']}, {team} {'+' if r['line'] >= 0 else ''}{r['line']:g} @{r['odds']:.2f}") + NL +
                   f"edge {r['edge'] * 100:.0f}% · {'DNB' if r.get('role') == 'dnb' else ('φαβορί' if r['role'] == 'fav' else 'αουτσάιντερ')}"
                   + (f" · όριο Pinnacle {r['lim']['spreads']:,.0f}".replace(',', '.') if (r.get('lim') or {}).get('spreads') else '') + tag
                   + (NL + '⬆ ξεκίνησε στη ζώνη 4-10% · πέρασε το 10% τώρα' if r.get('up_from_band') else '')   # 1/12
                   + (NL + r['fatigue'] if r.get('fatigue') else '')   # 16/10: σερι εκτος (μονο ενδειξη)
                   + _lg_note(r)   # 4/12: επιπεδο λιγκας (μονο ενδειξη)
                   + _early_note(r))
    return NL.join(out)


def record(now=None):
    try:
        d = json.load(open(LATEST_F, encoding='utf-8'))
    except Exception:
        return 0
    now = now or dt.datetime.now(UTC)
    have = _have()
    new = entries(d.get('picks', []), now, have)
    for r in new:                                   # 4/12: σημανση επιπεδου λιγκας (μενει και στο ημερολογιο)
        try:
            f = lg_flag(r)
            if f:
                r['lg_flag'] = f
        except Exception:
            pass
    send = [r for r in new if tg_ok(r)]
    if send and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
        try:
            import notify
            if notify.send(tg_msg(send)):
                stamp = now.isoformat(timespec='minutes')
                for r in send:
                    r['tg'] = stamp
        except Exception as e:
            print(f'Telegram σφαλμα (μη κρισιμο): {type(e).__name__}: {e}')
    if new:
        with open(LED_F, 'a', encoding='utf-8') as fh:
            for r in new:
                fh.write(json.dumps(r, ensure_ascii=False) + chr(10))
    return len(new)


def _closing(mid, ko):
    last = None
    for r in _jsonl(HIST_F):
        if str(r.get('mid')) == mid:
            t = _dt(r.get('t'))
            if t is not None and t < ko:
                last = r
    if not last:
        return None
    return {k: last.get(k) for k in ('t', 'line', 'oh', 'oa', 'tl', 'to', 'tu')}


def _result(mid):
    """FotMob: (γκολ γηπ., γκολ φιλοξ., xG γηπ., xG φιλοξ.) αν τελειωσε, αλλιως None."""
    import intl_fetch
    d = json.loads(intl_fetch.get(f'https://www.fotmob.com/api/data/matchDetails?matchId={mid}'))
    st = (d.get('header') or {}).get('status') or {}
    if not st.get('finished') or st.get('cancelled'):
        return None
    teams = (d.get('header') or {}).get('teams') or []
    hs, as_ = teams[0].get('score'), teams[1].get('score')
    # 19/10/2026: τα στοιχηματα κλεινουν στο 90′ — σε παραταση/πεναλτι σκορ απο το γεγονος «FT», xG μονο κανονικος χρονος
    ft = next((e for e in (((d.get('content') or {}).get('matchFacts') or {}).get('events') or {}).get('events', []) or []
               if e.get('type') == 'Half' and e.get('halfStrShort') == 'FT'), None)
    if ft is not None and ft.get('homeScore') is not None:
        hs, as_ = ft['homeScore'], ft['awayScore']
    hid = d['general']['homeTeam']['id']
    xh = xa = 0.0; has = False
    for s in ((d.get('content') or {}).get('shotmap') or {}).get('shots', []) or []:
        if s.get('isOwnGoal') or s.get('expectedGoals') is None or (s.get('period') or 'SecondHalf') not in ('FirstHalf', 'SecondHalf'):
            continue
        has = True
        if s.get('teamId') == hid:
            xh += s['expectedGoals']
        else:
            xa += s['expectedGoals']
    return int(hs), int(as_), (round(xh, 2) if has else None), (round(xa, 2) if has else None)


def settle(now=None):
    import picks, intl_pricing
    now = now or dt.datetime.now(UTC)
    rows = _jsonl(LED_F)
    changed = 0; cache = {}
    for r in rows:
        if r.get('pnl') is not None:
            continue
        ko = _dt(r['ko'])
        if ko is None or now < ko + dt.timedelta(hours=2, minutes=30):
            continue
        if r['mid'] not in cache:
            try:
                cache[r['mid']] = _result(r['mid'])
            except Exception as e:
                print(f'  FotMob {r["mid"]}: {type(e).__name__}'); cache[r['mid']] = None
        res = cache[r['mid']]
        if res is None:
            continue
        hs, as_, xh, xa = res
        r['score'] = f'{hs}-{as_}'; r['xg_h'], r['xg_a'] = xh, xa
        r['pnl'] = round(intl_pricing.settle_over(hs + as_, r['line'], r['odds']) if r['mkt'] == 'OVER'
                         else intl_pricing.settle_under(hs + as_, r['line'], r['odds']) if r['mkt'] == 'UNDER'
                         else picks.settle(hs - as_, 1 if r['side'] == 1 else -1, r['line'], r['odds']), 4)
        r['close'] = _closing(r['mid'], ko)
        changed += 1
    if changed:
        with open(LED_F + '.tmp', 'w', encoding='utf-8') as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + '\n')
        os.replace(LED_F + '.tmp', LED_F)
    return changed


def backfill(since='2026-09-01'):
    log = subprocess.run(['git', 'log', '--reverse', f'--since={since}', '--format=%H %cI', '--', 'euro_value_latest.json'],
                         capture_output=True, text=True, cwd=ROOT).stdout.split('\n')
    have = _have()
    out = []; n = 0
    for ln in log:
        if not ln.strip():
            continue
        h, t = ln.split()
        try:
            d = json.loads(subprocess.run(['git', 'show', f'{h}:euro_value_latest.json'], capture_output=True, cwd=ROOT).stdout.decode('utf-8'))
        except Exception:
            continue
        n += 1
        out += entries(d.get('picks', []), dt.datetime.fromisoformat(t).astimezone(UTC), have)
    with open(LED_F, 'a', encoding='utf-8') as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(f'backfill: {n} σαρωσεις · {len(out)} εισοδοι ≤72ω')


if __name__ == '__main__':
    if '--backfill' in sys.argv:
        backfill()
    n_new = record()
    n_set = settle()
    rows = _jsonl(LED_F); st = [r for r in rows if r.get('pnl') is not None and not r.get('no_play')]
    print(f'euro ledger: +{n_new} νεες εισοδοι · {n_set} εκκαθαριστηκαν · συνολο {len(rows)}'
          + (f' · παιζομενα {len(st)} {sum(r["pnl"] for r in st):+.2f}μ' if st else ''))
