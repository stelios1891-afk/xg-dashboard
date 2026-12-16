# -*- coding: utf-8 -*-
"""
shot_weight.py — 16/12/2026 (Στελιος: «περασε τον σωστο Caley στο live»): Ο ΜΟΝΟΣ τυπος συμπιεσης μεγαλων ευκαιριων σε ολες τις μηχανες λιγκων & Ευρωπης.

Πηγη: Michael Caley, Expecting Goals, 18/6/2026, «Explaining Adjusted xG: Chance Compression» + το γραφημα του («The Step-Wise Weighting of Adjusted xG»).
Οι συντελεστες ειναι ΚΛΙΜΑΚΙΑ, οπως ο φορος: ο καθενας πιανει ΜΟΝΟ το κομματι του xG που πεφτει μεσα στη ζωνη του.
    κομματι 0 - 0.2 → 1.00 · 0.2 - 0.4 → 0.45 · 0.4 - 0.5 → 0.25 · 0.5 - 0.7 → 0.15 · πανω απο 0.7 → 0.05
Παραδειγματα (αξια πριν την επαναφορα στο συνολο της λιγκας): 0.10→0.10 · 0.20→0.20 · 0.30→0.245 · 0.40→0.29 · 0.50→0.315 · 0.60→0.33 · 0.70→0.345 · 0.92→0.356 · 1.00→0.36
ΛΑΘΟΣ ως 16/12/2026: καθε αρχειο ειχε δικο του αντιγραφο που εβαζε τον συντελεστη σε ΟΛΟ το σουτ (0.60→0.09, 0.92→0.046).
Τεστ 15 & 15β: players/_audit/comp_test15/RESULTS15B.md. Πεναλτι εκτος (0.25 σταθερο). Η μηχανη εθνικων εχει δικο της τυπο (intl_rating.CAP).
"""
STEPS = ((0.0, 0.2, 1.00), (0.2, 0.4, 0.45), (0.4, 0.5, 0.25), (0.5, 0.7, 0.15), (0.7, float('inf'), 0.05))


def value(xg):
    """ποσο μετραει το σουτ (xG μετα τη συμπιεση)."""
    return sum((min(xg, hi) - lo) * k for lo, hi, k in STEPS if xg > lo)


def weight(xg):
    """value(xg) / xg — οι builders κανουν xg * weight(xg)."""
    return value(xg) / xg if xg > 0 else 1.0


NOSTOP = (45, 90, 105, 120)     # στα λεπτα αυτα το FotMob μαζευει ΟΛΕΣ τις καθυστερησεις: χωρις το προσθετο λεπτο (πεδιο ov) δεν ξερουμε ποια σουτ ειναι μαζι


def phase_weights(shots):
    """Βαρος ανα σουτ (ιδια σειρα με τη λιστα): xg * βαρος = οσο μετραει. 16/12/2026 (Στελιος «ανεβασε … και τα ριμπαουντ»):
    τα σουτ της ΙΔΙΑΣ ΦΑΣΗΣ (ιδια ομαδα, ιδιο λεπτο) ενωνονται ΠΡΙΝ τη συμπιεση — σε μια φαση μπαινει το πολυ ενα γκολ:
        πιθανοτητα φασης = 1 - (1-xG1)(1-xG2)...  →  value(φασης), μοιρασμενο στα σουτ της.
    Παραδειγμα: 0.30 και ριμπαουντ 0.40 → 0.58 (οχι 0.70) → μετραει value(0.58) = 0.327.
    Το πληθος των σουτ ΔΕΝ αλλαζει. Πεναλτι και σουτ χωρις xG δεν μπαινουν σε φαση. Στο 45/90 χωρις πεδιο ov δεν ενωνουμε.
    Τεστ: players/_audit/comp_test15/RESULTS15B.md (6 + ενωση) · ορισμος: players/_audit/phase_check/RESULTS_PHASE.md."""
    out = []; P = {}
    for j, s in enumerate(shots or []):
        x = s.get('xg'); out.append(weight(x) if x is not None else 1.0)
        if not x or s.get('sit') == 'Penalty': continue
        mn, ov = s.get('min'), s.get('ov')
        if mn is None or (ov is None and mn in NOSTOP): continue
        P.setdefault((s.get('tid'), mn, ov or 0), []).append(j)
    for js in P.values():
        if len(js) < 2: continue
        tot = sum(shots[j]['xg'] for j in js); q = 1.0
        for j in js: q *= 1 - shots[j]['xg']
        for j in js: out[j] = value(1 - q) / tot
    return out
