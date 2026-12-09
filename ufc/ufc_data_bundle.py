"""Πακέτο δεδομένων UFC για το GitHub (9/12): ό,τι χρειάζεται η ωριαία ροή και η ανανέωση, χωρίς caches και τεστ.

python ufc/ufc_data_bundle.py pack   <φάκελος δεδομένων> <αρχείο.tar.gz>
python ufc/ufc_data_bundle.py unpack <αρχείο.tar.gz> <φάκελος δεδομένων>
Το πακέτο ζει στο κλαδί ufc-data (ένα commit, ξαναγράφεται σε κάθε ανανέωση -> δεν μεγαλώνει το ιστορικό).
"""
import sys
import tarfile
from pathlib import Path

FILES = ["ufc_fighters.csv", "ufc_fights.csv", "ufc_fights_odds.csv", "ufc_features_causal.csv", "ufc_unmatched_bfo.csv",
         "bfo_events.csv", "bfo_fights.csv", "bfo_fighter_odds.csv", "bfo_spark.csv", "t1_rating_preds.csv",
         "sherdog_fighters.csv", "sherdog_fights.csv", "sherdog_missing.csv"]


def pack(src, out):
    src = Path(src)
    with tarfile.open(out, "w:gz") as t:
        for f in FILES:
            if (src / f).exists():
                t.add(src / f, arcname=f)
        for f in sorted((src / "raw").glob("*.csv")):
            t.add(f, arcname=f"raw/{f.name}")
    print(f"πακέτο {out}: {Path(out).stat().st_size / 1e6:.1f} MB")


def unpack(arc, dst):
    Path(dst).mkdir(parents=True, exist_ok=True)
    with tarfile.open(arc) as t:
        names = t.getnames()
        if any(n.startswith(("/", "..")) or ".." in Path(n).parts for n in names):
            raise SystemExit("ύποπτη διαδρομή στο πακέτο")
        t.extractall(dst)
    print(f"αποσυμπιέστηκαν {len(names)} αρχεία στο {dst}")


if __name__ == "__main__":
    {"pack": pack, "unpack": unpack}[sys.argv[1]](sys.argv[2], sys.argv[3])
