# -*- coding: utf-8 -*-
"""review/b_elo_test/run_m8_dump_src.py — 1/12/2026 (chat ελεγκτη, Στελιος «τρεξτο»).
Τρεχει το euro_m8_dump.py (καθαρος πινακας 5/11: φετινα ευρωπαικα Μ8, κοκκινες emps, 90′) με ΜΙΑ αλλαγη: η πηγη των 9 λιγκων του Ben.
  python review/b_elo_test/run_m8_dump_src.py <μιξη 0.6|0.8> <ben|elo> <tag>
   ben = οπως το τεστ 5/11 (G = load_griffis())   ·   elo = οπως το live απο 19/10 (G = {} → γκολ + Elo)
Δεν αλλαζει κανενα αρχειο του repo: το euro_inseason_eu_test.py διαβαζεται με την αλλαγη «στον αερα» (assert οτι η γραμμη υπαρχει ΜΙΑ φορα),
και τα αρχεια εξοδου του euro_m8_dump γραφονται με το <tag> (euro_m8_dump_<μιξη>_<tag>.pkl, euro_adj_methods_emps<μιξη>_<tag>_out.txt).
Τρεχει απο τη ριζα του repo."""
import sys, os, builtins, io
sys.path.insert(0, os.getcwd())      # ριζα του repo (εκει τρεχει)
BL, SRC, TAG = sys.argv[1], sys.argv[2], sys.argv[3]
assert SRC in ('ben', 'elo')
_open = builtins.open
LINE = "G = load_griffis()\n"
OUT = {f'euro_m8_dump_{float(BL)}.pkl': f'euro_m8_dump_{float(BL)}_{TAG}.pkl',
       f'euro_adj_methods_emps{float(BL)}_out.txt': f'euro_adj_methods_emps{float(BL)}_{TAG}_out.txt'}


def patched(file, mode='r', *a, **k):
    name = os.path.basename(str(file))
    if name == 'euro_inseason_eu_test.py' and 'r' in mode and 'b' not in mode and SRC == 'elo':
        s = _open(file, mode, *a, **k).read()
        assert s.count(LINE) == 1, 'euro_inseason_eu_test: η γραμμη πηγης δεν βρεθηκε μια φορα'
        return io.StringIO(s.replace(LINE, "G = {}\n", 1))
    if name in OUT and ('w' in mode):
        return _open(os.path.join(os.path.dirname(str(file)), OUT[name]), mode, *a, **k)
    return _open(file, mode, *a, **k)


builtins.open = patched
sys.argv = ['euro_m8_dump.py', BL]
exec(compile(_open('euro_m8_dump.py', encoding='utf-8').read(), 'euro_m8_dump.py', 'exec'), {'__name__': '__main__'})
