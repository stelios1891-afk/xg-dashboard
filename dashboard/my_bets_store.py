# -*- coding: utf-8 -*-
"""my_bets_store.py — τα ΠΡΑΓΜΑΤΙΚΑ στοιχηματα του Στελιου (3/12/2026, «💼 Τα στοιχήματά μου»).
Πηγη: εξαγωγη «orders» του broker (orders.csv / .xls). 1 γραμμη = 1 κομματι (fill) μιας εντολης· η εντολη (Order Id) = 1 στοιχημα.
Αποθηκευση: ΙΔΙΩΤΙΚΟ repo stelios1891-afk/xg-bets, αρχειο orders.csv (ΟΧΙ στο δημοσιο xg-dashboard).
Token: Streamlit secrets GH_TOKEN ή μεταβλητη GH_TOKEN ή (laptop) git credential.
Κανονες αναγνωσης (εγκριση Στελιου 3/12):
  failed  = δεν ταιριαξε, δεν μπηκαν λεφτα → πεταγεται
  void    = επιστροφη· ΔΕΝ μετραει στο ποσο
  done    = ανοιχτο (δεν κριθηκε ακομα)
  settled = κριθηκε → κερδος = Reconciled P&L
Live/προ-αγωνα = στηλη In Running (ιδια σε ολα τα κομματια της εντολης)."""
import io, os, base64, subprocess
import pandas as pd
import requests

REPO = os.environ.get('MY_BETS_REPO', 'stelios1891-afk/xg-bets')
PATH = 'orders.csv'
API = f'https://api.github.com/repos/{REPO}/contents/{PATH}'
COLS = ['Order Id', 'Order Placed', 'Order Placer', 'Bet ID', 'Competition', 'Game Date', 'Sport', 'Home', 'Away', 'Bet Type',
        'Bet Status', 'Bookie', 'Username', 'User Currency', 'Stake (User Currency)', 'Price', 'Order Stake', 'Order Price',
        'Reconciled P&L (User Currency)', 'In Running', 'Selection', 'Market', 'Country', 'Exchange Role', 'Event Name']
LAST_ERR = ''


def _token():
    try:
        import streamlit as st
        t = st.secrets.get('GH_TOKEN')
        if t:
            return t
    except Exception:
        pass
    if os.environ.get('GH_TOKEN'):
        return os.environ['GH_TOKEN']
    try:
        out = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n', capture_output=True,
                             text=True, timeout=20).stdout
        for l in out.splitlines():
            if l.startswith('password='):
                return l[9:]
    except Exception:
        pass
    return None


def _h(raw=False):
    return {'Authorization': f'Bearer {_token()}',
            'Accept': 'application/vnd.github.raw' if raw else 'application/vnd.github+json'}


def read_export(path):
    """Αρχειο του broker (csv / xls / xlsx) → DataFrame με τις στηλες COLS (ολα κειμενο)."""
    p = str(path).lower()
    if p.endswith(('.xls', '.xlsx')):
        d = pd.read_excel(path, dtype=str)
    else:
        d = pd.read_csv(path, dtype=str, encoding='utf-8-sig')
    miss = [c for c in COLS if c not in d.columns]
    if miss:
        raise ValueError(f'Δεν ειναι αρχειο «orders» του broker — λειπουν στηλες: {miss[:6]}')
    return d[COLS].fillna('')


def load():
    """→ (DataFrame ολων των αποθηκευμενων κομματιων, sha) · αδειο αν δεν υπαρχει ακομα. Σφαλμα → exception."""
    global LAST_ERR
    r = requests.get(API, headers=_h(), params={'ref': 'main'}, timeout=30)
    if r.status_code == 404:
        # 404 και οταν το κλειδι ΔΕΝ βλεπει το ιδιωτικο repo → ξεχωρισε «δεν υπαρχει αρχειο» απο «δεν εχω προσβαση»
        rr = requests.get(f'https://api.github.com/repos/{REPO}', headers=_h(), timeout=15)
        if rr.status_code != 200:
            LAST_ERR = f'το κλειδί δεν βλέπει το ιδιωτικό repo {REPO} (HTTP {rr.status_code})'
            raise PermissionError(LAST_ERR)
        return pd.DataFrame(columns=COLS), None
    if r.status_code != 200:
        LAST_ERR = f'GitHub HTTP {r.status_code}: {r.text[:160]}'
        r.raise_for_status()
    sha = r.json().get('sha')
    raw = requests.get(API, headers=_h(raw=True), params={'ref': 'main'}, timeout=60)
    raw.raise_for_status()
    return pd.read_csv(io.BytesIO(raw.content), dtype=str).fillna(''), sha


def merge(old, new):
    """Νεο αρχειο + αποθηκευμενα· κλειδι = Bet ID, το ΝΕΟ υπερισχυει (π.χ. done → settled). failed πεταγονται."""
    new = new[new['Bet Status'] != 'failed']
    old = old[old['Bet Status'] != 'failed']
    oldk, newk = set(old['Bet ID']), set(new['Bet ID'])
    added = newk - oldk
    changed = {b for b in newk & oldk
               if old.loc[old['Bet ID'] == b].iloc[0].to_dict() != new.loc[new['Bet ID'] == b].iloc[0].to_dict()}
    out = pd.concat([old[~old['Bet ID'].isin(newk)], new], ignore_index=True)
    out = out.sort_values(['Order Placed', 'Bet ID'], ascending=False, kind='stable').reset_index(drop=True)
    return out, added, changed


def save(df, sha, msg):
    body = {'message': msg, 'branch': 'main',
            'content': base64.b64encode(df[COLS].to_csv(index=False).encode('utf-8')).decode()}
    if sha:
        body['sha'] = sha
    r = requests.put(API, headers=_h(), json=body, timeout=60)
    r.raise_for_status()
    return r.json()['content']['sha']


def orders(fills):
    """Κομματια → 1 γραμμη ανα εντολη (στοιχημα). Ποσο/αποδοση μονο απο κομματια που ΔΕΝ ακυρωθηκαν."""
    f = fills[fills['Bet Status'].isin(['settled', 'done', 'void'])].copy()
    f['stake'] = pd.to_numeric(f['Stake (User Currency)'], errors='coerce').fillna(0.0)
    f['price'] = pd.to_numeric(f['Price'], errors='coerce')
    f['pl'] = pd.to_numeric(f['Reconciled P&L (User Currency)'], errors='coerce').fillna(0.0)
    live = f['Bet Status'] != 'void'
    f['st_eff'] = f['stake'].where(live, 0.0)
    f['w'] = f['st_eff'] * f['price']
    f['open'] = f['Bet Status'] == 'done'
    g = f.groupby('Order Id', sort=False)
    o = g.agg(placed=('Order Placed', 'first'), comp=('Competition', 'first'), sport=('Sport', 'first'),
              home=('Home', 'first'), away=('Away', 'first'), game_date=('Game Date', 'first'),
              market=('Market', 'first'), ir=('In Running', 'first'),
              stake=('st_eff', 'sum'), w=('w', 'sum'), pl=('pl', 'sum'), n=('Bet ID', 'size'),
              n_open=('open', 'sum'), books=('Bookie', lambda s: ', '.join(sorted(set(s)))))
    # περιγραφη: απο κομματι που δεν ειναι «AGAINST …» (αν υπαρχει)
    desc = f.assign(ag=f['Bet Type'].str.startswith('AGAINST')).sort_values('ag').groupby('Order Id')['Bet Type'].first()
    o['bet'] = desc
    o['price'] = (o['w'] / o['stake']).where(o['stake'] > 0)
    o['state'] = 'settled'
    o.loc[o['n_open'] > 0, 'state'] = 'open'
    o.loc[o['stake'] <= 0, 'state'] = 'void'
    o['live'] = o['ir'].eq('Yes')
    o['placed'] = pd.to_datetime(o['placed'], utc=True, format='mixed')
    o['placed_gr'] = o['placed'].dt.tz_convert('Europe/Athens')
    o['result'] = 'push'
    o.loc[o['pl'] > 0.005, 'result'] = 'win'
    o.loc[o['pl'] < -0.005, 'result'] = 'loss'
    return o.drop(columns=['w', 'ir', 'n_open']).reset_index()
