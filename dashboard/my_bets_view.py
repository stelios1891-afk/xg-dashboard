# -*- coding: utf-8 -*-
"""my_bets_view.py — σελιδα «💼 Τα στοιχήματά μου» (3/12/2026, Στελιος).
Τα ΠΡΑΓΜΑΤΙΚΑ παιγμενα στοιχηματα (εξαγωγη orders του broker, ιδιωτικο repo xg-bets) — ΟΧΙ τα picks του μοντελου (Pick History).
1 στοιχημα = 1 εντολη (Order Id) με ολα τα κομματια της ενωμενα. Ποσο/μεση αποδοση χωρις τα ακυρωμενα (void) κομματια.
Live / προ-αγωνα = στηλη In Running του broker. Ωρες = ωρα Ελλαδας."""
import time
import pandas as pd
import streamlit as st
import my_bets_store as S

SPORT = {'fb': 'Ποδόσφαιρο', 'fb_ht': 'Ποδόσφαιρο (ημίχρονο)', 'basket': 'Μπάσκετ', 'af': 'Αμερ. ποδόσφαιρο',
         'tennis': 'Τένις', 'ih': 'Χόκεϊ', 'baseball': 'Μπέιζμπολ'}
MARKET = {'ah': 'Χάντικαπ', 'ahou': 'Σύνολα (ασιατικά)', 'ou': 'Σύνολα', '1x2': '1Χ2', 'cs': 'Ακριβές σκορ',
          'taou': 'Σύνολα ομάδας', 'score': 'Γκολ-Γκολ', 'props': 'Παίκτες', 'wtn': 'Νίκη χωρίς παθητικό',
          'moscore': 'Νίκη & Γκολ-Γκολ', 'dc': 'Διπλή ευκαιρία'}


@st.cache_data(ttl=300, show_spinner='Φόρτωση στοιχημάτων...')
def _load(_bucket):
    fills, _ = S.load()
    return fills


def _summary(o, by):
    s = o[o['state'] == 'settled']
    if s.empty:
        return pd.DataFrame()
    g = s.groupby(by, sort=False).agg(n=('stake', 'size'), stake=('stake', 'sum'), pl=('pl', 'sum'),
                                      wins=('result', lambda x: (x == 'win').sum()),
                                      avg_price=('price', 'mean'))
    g['roi'] = 100 * g['pl'] / g['stake']
    g['hit'] = 100 * g['wins'] / g['n']
    g = g.sort_values('stake', ascending=False).reset_index()
    return g


def _fmt_table(g, first):
    if g.empty:
        return g
    t = pd.DataFrame({first: g[first] if first in g.columns else g.iloc[:, 0],
                      'Στοιχήματα': g['n'], 'Ποσό (€)': g['stake'].round(0), 'Κέρδος (€)': g['pl'].round(0),
                      'ROI %': g['roi'].round(1), 'Κερδισμένα %': g['hit'].round(0), 'Μέση απόδοση': g['avg_price'].round(2)})
    return t


def _style(t):
    def col(v):
        try:
            return 'color:#34d17a' if v > 0 else ('color:#ff6b6b' if v < 0 else '')
        except Exception:
            return ''
    return t.style.map(col, subset=[c for c in ('Κέρδος (€)', 'ROI %') if c in t.columns]).format(
        {'Ποσό (€)': '{:,.0f}', 'Κέρδος (€)': '{:+,.0f}', 'ROI %': '{:+.1f}', 'Κερδισμένα %': '{:.0f}',
         'Μέση απόδοση': '{:.2f}'}, na_rep='—')


def _cum_fig(o):
    import plotly.graph_objects as go
    s = o[o['state'] == 'settled'].sort_values('placed')
    fig = go.Figure()
    for name, part, color in (('Όλα', s, '#e8eefc'), ('Pregame', s[~s['live']], '#7ea2ff'), ('Live', s[s['live']], '#f5a524')):
        if part.empty:
            continue
        fig.add_trace(go.Scatter(x=part['placed_gr'], y=part['pl'].cumsum().round(0), mode='lines', name=name,
                                 line=dict(color=color, width=2 if name == 'Όλα' else 1.5)))
    fig.update_layout(paper_bgcolor='#0a0f1e', plot_bgcolor='#0a0f1e', height=320, margin=dict(l=10, r=10, t=10, b=10),
                      font=dict(color='#8fa3c8', family='DM Sans', size=11),
                      xaxis=dict(gridcolor='#121b30', title='ημερομηνία που παίχτηκε (ώρα Ελλάδας)'),
                      yaxis=dict(gridcolor='#121b30', title='σωρευτικό κέρδος (€)', zerolinecolor='#26324e'),
                      legend=dict(orientation='h', y=1.12, bgcolor='rgba(0,0,0,0)'))
    return fig


def _bets_table(o):
    t = pd.DataFrame({
        'Παίχτηκε (ώρα Ελλάδας)': o['placed_gr'].dt.strftime('%d/%m %H:%M'),
        'Κατηγορία': o['live'].map({True: 'Live', False: 'Pregame'}),
        'Διοργάνωση': o['comp'],
        'Ματς': o['home'] + ' – ' + o['away'],
        'Στοίχημα': o['bet'],
        'Ποσό (€)': o['stake'].round(2),
        'Μέση απόδοση': o['price'].round(3),
        'Κέρδος (€)': o['pl'].round(2),
        'Κομμάτια': o['n'],
        'Εταιρείες': o['books'],
    })
    return t


def render(league=None):
    st.markdown('### 💼 Τα στοιχήματά μου')
    st.caption('Τα **πραγματικά** στοιχήματα που έπαιξες (εξαγωγή «orders» του broker) — όχι τα picks του μοντέλου (αυτά είναι στο 📒 Pick History). '
               '1 στοίχημα = 1 εντολή, με όλα τα κομμάτια της ενωμένα. Ποσό και μέση απόδοση χωρίς τα κομμάτια που ακυρώθηκαν. '
               'Τα δεδομένα μένουν σε ιδιωτικό αρχείο (δεν φαίνονται δημόσια).')
    try:
        fills = _load(int(time.time() // 300))
    except Exception as e:
        st.error(f'Δεν διαβάστηκε το ιδιωτικό αρχείο στοιχημάτων ({S.LAST_ERR or type(e).__name__}). '
                 'Συνήθως φταίει ότι το κλειδί GH_TOKEN δεν έχει πρόσβαση στο repo xg-bets.')
        return
    if fills.empty:
        st.info('Δεν έχουν περαστεί ακόμα στοιχήματα.')
        return
    o = S.orders(fills)
    o = o[o['sport'] != 'af']          # 3/12 Στελιος: χωρις αμερικανικο ποδοσφαιρο
    fills = fills[fills['Sport'] != 'af']
    o['sport_gr'] = o['sport'].map(SPORT).fillna(o['sport'])
    o['market_gr'] = o['market'].map(MARKET).fillna(o['market'])
    o['cat'] = o['live'].map({True: 'Live', False: 'Pregame'})
    o['month'] = o['placed_gr'].dt.strftime('%Y-%m')

    # ---- φιλτρα
    c1, c2, c3 = st.columns(3)
    cat = c1.radio('Κατηγορία', ['Όλα', 'Pregame', 'Live'], horizontal=True, key='mb_cat')
    sports = ['Όλα'] + [s for s in o['sport_gr'].value_counts().index]
    sp = c2.selectbox('Άθλημα', sports, key='mb_sport')
    d0, d1 = o['placed_gr'].min().date(), o['placed_gr'].max().date()
    rng = c3.date_input('Περίοδος (ημερομηνία που παίχτηκε)', (d0, d1), min_value=d0, max_value=d1, key='mb_rng')
    f = o
    if cat != 'Όλα':
        f = f[f['cat'] == cat]
    if sp != 'Όλα':
        f = f[f['sport_gr'] == sp]
    if isinstance(rng, (tuple, list)) and len(rng) == 2:
        f = f[(f['placed_gr'].dt.date >= rng[0]) & (f['placed_gr'].dt.date <= rng[1])]

    s = f[f['state'] == 'settled']
    stake, pl = s['stake'].sum(), s['pl'].sum()
    m = st.columns(5)
    m[0].metric('Κριμένα στοιχήματα', f'{len(s)}')
    m[1].metric('Ποσό που παίχτηκε', f'{stake:,.0f} €')
    m[2].metric('Κέρδος', f'{pl:+,.0f} €')
    m[3].metric('ROI (κέρδος / ποσό)', f'{100 * pl / stake:+.2f} %' if stake else '—')
    m[4].metric('Ανοιχτά (δεν κρίθηκαν)', f'{(f["state"] == "open").sum()}')
    st.caption(f'Πρώτο στοίχημα {o["placed_gr"].min():%d/%m/%Y %H:%M} · τελευταίο {o["placed_gr"].max():%d/%m/%Y %H:%M} (ώρα Ελλάδας) · '
               'ανανέωση: στείλε νέο orders.csv και πες «τρέξε το skill».')

    if not s.empty:
        st.markdown('#### Πορεία κέρδους')
        st.plotly_chart(_cum_fig(f), width='stretch')

    st.markdown('#### Live vs pregame ανά άθλημα')
    g = _summary(f, ['sport_gr', 'cat'])
    if not g.empty:
        g['Άθλημα · κατηγορία'] = g['sport_gr'] + ' · ' + g['cat']
        st.dataframe(_style(_fmt_table(g, 'Άθλημα · κατηγορία')), hide_index=True, width='stretch')

    tabs = st.tabs(['Διοργάνωση', 'Αγορά', 'Μήνας', 'Εταιρεία (κομμάτια)'])
    with tabs[0]:
        g = _summary(f, ['comp'])
        if not g.empty:
            g['Διοργάνωση'] = g['comp']
            st.dataframe(_style(_fmt_table(g, 'Διοργάνωση')), hide_index=True, width='stretch')
    with tabs[1]:
        g = _summary(f, ['sport_gr', 'market_gr'])
        if not g.empty:
            g['Άθλημα · αγορά'] = g['sport_gr'] + ' · ' + g['market_gr']
            st.dataframe(_style(_fmt_table(g, 'Άθλημα · αγορά')), hide_index=True, width='stretch')
    with tabs[2]:
        g = _summary(f, ['month'])
        if not g.empty:
            g = g.sort_values('month', ascending=False)
            g['Μήνας'] = g['month']
            st.dataframe(_style(_fmt_table(g, 'Μήνας')), hide_index=True, width='stretch')
    with tabs[3]:
        st.caption('Ανά εταιρεία όπου ταίριαξαν τα κομμάτια (ένα στοίχημα μπορεί να μοιράζεται σε πολλές).')
        k = fills[fills['Bet Status'] == 'settled'].copy()
        k = k[k['Order Id'].isin(f['Order Id'])]
        k['stake'] = pd.to_numeric(k['Stake (User Currency)'], errors='coerce')
        k['pl'] = pd.to_numeric(k['Reconciled P&L (User Currency)'], errors='coerce')
        b = k.groupby('Bookie').agg(n=('stake', 'size'), stake=('stake', 'sum'), pl=('pl', 'sum')).sort_values('stake', ascending=False)
        b['roi'] = 100 * b['pl'] / b['stake']
        bt = pd.DataFrame({'Εταιρεία': b.index, 'Κομμάτια': b['n'].values, 'Ποσό (€)': b['stake'].round(0).values,
                           'Κέρδος (€)': b['pl'].round(0).values, 'ROI %': b['roi'].round(1).values})
        st.dataframe(_style(bt), hide_index=True, width='stretch')

    op = f[f['state'] == 'open'].sort_values('placed', ascending=False)
    if not op.empty:
        st.markdown(f'#### Ανοιχτά στοιχήματα ({len(op)})')
        st.dataframe(_bets_table(op).drop(columns=['Κέρδος (€)']), hide_index=True, width='stretch')

    st.markdown('#### Όλα τα στοιχήματα (πιο πρόσφατα πρώτα)')
    allb = f[f['state'] == 'settled'].sort_values('placed', ascending=False)
    t = _bets_table(allb)
    st.dataframe(t.style.map(lambda v: 'color:#34d17a' if v > 0 else ('color:#ff6b6b' if v < 0 else ''), subset=['Κέρδος (€)'])
                 .format({'Ποσό (€)': '{:,.2f}', 'Μέση απόδοση': '{:.3f}', 'Κέρδος (€)': '{:+,.2f}'}),
                 hide_index=True, width='stretch', height=480)
