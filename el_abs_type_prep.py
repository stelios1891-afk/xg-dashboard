# -*- coding: utf-8 -*-
"""Βοηθητικο του el_abs_type_test: ιστορικες γραμμες συνολων Crown (Nowgoal) E2021-E2025 ανα ματς (ανοιγμα/κλεισιμο: γραμμη, δικαιη, αποδοσεις)
+ μοντελο συνολου live (v2 + Κ2), απο el_line_timing. Εξοδος el_abs_type_lines.pkl"""
import sys, io, contextlib, pickle
class _B(io.StringIO):
    def reconfigure(self, **k): pass
ns = {}
with contextlib.redirect_stdout(_B()):
    exec(open('el_line_timing.py', encoding='utf-8').read().split("lp = np.array(lastpre)")[0], ns)
sys.stdout.reconfigure(encoding='utf-8')
D, REC, TPRED = ns['D'], ns['REC'][23], ns['TPRED']
rows = []
for pos, r in REC.items():
    o, c = r['open'], r[0]
    rows.append(dict(key=D.key.values[pos], season=D.season.values[pos], t=str(D.t.values[pos]), home=D.home.values[pos], away=D.away.values[pos],
                     hcode=D.hcode.values[pos] if 'hcode' in D else None, acode=D.acode.values[pos] if 'acode' in D else None,
                     hs=int(D.hs.values[pos]), as_=int(D.as_.values[pos]), model=float(TPRED[pos]),
                     oL=o[2], oF=o[1], oO=o[3], oU=o[4], cL=c[2], cF=c[1], cO=c[3], cU=c[4]))
print(list(D.columns)); print(len(rows), rows[0])
pickle.dump(rows, open('el_abs_type_lines.pkl', 'wb'))
