# -*- coding: utf-8 -*-
"""my_bets_import.py — περναει νεο αρχειο «orders» του broker στο ιδιωτικο repo xg-bets (skill «my-bets», 3/12/2026).
Χρηση: python my_bets_import.py "C:/Users/steli/Downloads/orders.csv" [--dry]
Βγαζει: ποσα κομματια/στοιχηματα ειναι νεα, ποσα αλλαξαν (π.χ. ανοιχτο → κριθηκε), και συνοψη ανα κατηγορια."""
import os, sys
_here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(_here, 'dashboard'), _here]   # repo: dashboard/my_bets_store.py · skill φακελος: διπλα
import my_bets_store as S


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    if not args:
        sys.exit('Δωσε το αρχειο: python my_bets_import.py <orders.csv>')
    new = S.read_export(args[0])
    old, sha = S.load()
    merged, added, changed = S.merge(old, new)
    oo, on = S.orders(old) if len(old) else None, S.orders(merged)
    new_orders = set(on['Order Id']) - (set(oo['Order Id']) if oo is not None else set())
    print(f'Αρχειο: {len(new)} γραμμες ({(new["Bet Status"] == "failed").sum()} failed αγνοηθηκαν)')
    print(f'Νεα κομματια: {len(added)} · αλλαγμενα (π.χ. ανοιχτο→κριθηκε): {len(changed)} · νεα στοιχηματα: {len(new_orders)}')
    print(f'Συνολο αποθηκευμενων: {len(merged)} κομματια = {len(on)} στοιχηματα · '
          f'πρωτο {on["placed_gr"].min():%d/%m/%Y %H:%M} · τελευταιο {on["placed_gr"].max():%d/%m/%Y %H:%M} (ωρα Ελλαδας)')
    s = on[on['state'] == 'settled']
    print(f'Κριμενα: {len(s)} · ποσο {s.stake.sum():,.0f}€ · κερδος {s.pl.sum():+,.0f}€ · ROI {100 * s.pl.sum() / s.stake.sum():+.2f}%'
          f' · ανοιχτα: {(on["state"] == "open").sum()}')
    if dry:
        print('--dry: ΔΕΝ αποθηκευτηκε')
        return
    if not added and not changed:
        print('Τιποτα νεο — δεν αλλαξε κατι στο αποθετηριο')
        return
    S.save(merged, sha, f'import: +{len(added)} κομματια, {len(changed)} αλλαγες ({len(new_orders)} νεα στοιχηματα)')
    print('✓ Αποθηκευτηκε στο ιδιωτικο repo xg-bets')


if __name__ == '__main__':
    main()
