# -*- coding: utf-8 -*-
"""my_bets_view.py — σελιδα «💼 Τα στοιχήματά μου» (3/12/2026, Στελιος).
Τα ΠΡΑΓΜΑΤΙΚΑ παιγμενα στοιχηματα (εξαγωγη orders του broker, ιδιωτικο repo xg-bets) — ΟΧΙ τα picks του μοντελου (Pick History).
1 στοιχημα = 1 εντολη (Order Id) με ολα τα κομματια της ενωμενα. Ποσο/μεση αποδοση χωρις τα ακυρωμενα (void) κομματια.
Live / προ-αγωνα = στηλη In Running του broker. Ωρες = ωρα Ελλαδας."""
import time
import pandas as pd
import streamlit as st
import my_bets_store as S
import my_bets_compare as C

SPORT = {'fb': 'Ποδόσφαιρο', 'fb_ht': 'Ποδόσφαιρο (ημίχρονο)', 'basket': 'Μπάσκετ', 'af': 'Αμερ. ποδόσφαιρο',
         'tennis': 'Τένις', 'ih': 'Χόκεϊ', 'baseball': 'Μπέιζμπολ'}
MARKET = {'ah': 'Χάντικαπ', 'ahou': 'Σύνολα (ασιατικά)', 'ou': 'Σύνολα', '1x2': '1Χ2', 'cs': 'Ακριβές σκορ',
          'taou': 'Σύνολα ομάδας', 'score': 'Γκολ-Γκολ', 'props': 'Παίκτες', 'wtn': 'Νίκη χωρίς παθητικό',
          'moscore': 'Νίκη & Γκολ-Γκολ', 'dc': 'Διπλή ευκαιρία'}


@st.cache_data(max_entries=2, ttl=300, show_spinner='Φόρτωση στοιχημάτων...')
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
    if o.get('group') is not None and o['group'].notna().any():
        t.insert(5, 'Μοντέλο', [g if g != 'Pick μοντέλου' else f'Pick: {pl}' for g, pl in zip(o['group'], o['p_label'])])
    return t


def render(league=None, picks_loader=None):
    st.markdown('### 💼 My Bets')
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
    picks, cmp_err = _picks(picks_loader)
    if picks is not None:
        try:
            o = C.match(C.order_bets(fills, o), picks)
        except Exception as e:
            picks, cmp_err = None, f'{type(e).__name__}: {e}'
    if picks is None:
        o['group'] = None
    else:
        global _all_ids
        _all_ids = set(o.loc[o['group'] == 'Pick μοντέλου', 'p_id'].dropna())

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

    _compare_section(f, picks, cmp_err, cat, sp, rng)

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


# ======================= ΣΥΓΚΡΙΣΗ ΜΕ ΤΟ ΜΟΝΤΕΛΟ (3/12/2026, Στελιος) =======================
GROUPS = ['Pick μοντέλου', 'Δική μου επιλογή', 'Κόντρα στο pick']


def _picks(loader):
    if loader is None:
        return None, 'χωρίς πρόσβαση στο Pick History'
    try:
        import copy, ledger_view as lv
        settled, pending = loader()
        P = copy.deepcopy(list(settled) + list(pending))
        try:   # 3/12: EuroCup (μοντελο ec1, LIVE 1-21/10) βγηκε απο το Pick History, αλλα τα picks του μετρανε στη συγκριση
            es, ep = lv._el_rows('EC')
            P += copy.deepcopy(list(es) + list(ep))
        except Exception:
            pass
        lv.enrich(P, {})
        return P, ''
    except Exception as e:
        return None, f'{type(e).__name__}: {e}'


def _pct(v, d=1, sign=True):
    return '—' if v is None or pd.isna(v) else (f'{v:+.{d}f}%' if sign else f'{v:.{d}f}%')


def _compare_section(f, picks, err, cat, sp, rng):
    st.markdown('---')
    st.markdown('### 🤖 Σύγκριση με το μοντέλο')
    if picks is None:
        st.warning(f'Δεν φορτώθηκαν τα picks του μοντέλου ({err}).')
        return
    st.caption('Κάθε στοίχημά σου παίρνει μία ετικέτα: **Pick μοντέλου** = ίδιο ματς, ίδια αγορά (χάντικαπ/σύνολα), ίδια πλευρά με pick του '
               '📒 Pick History — **σε οποιαδήποτε γραμμή** (π.χ. pick +5.5, εσύ +5 → μετράει κοινό, και φαίνεται η διαφορά γραμμής) · '
               '**Κόντρα στο pick** = ίδιο ματς & αγορά, αντίθετη πλευρά · **Δική μου επιλογή** = δεν υπήρχε pick. '
               'Τα live είναι πάντα «δική μου» (τα picks είναι pregame).')
    s = f[f['state'] == 'settled']
    # ---- 1. ανα ομαδα
    rows = []
    for g in GROUPS:
        x = s[s['group'] == g]
        if len(x):
            rows.append({'Ομάδα': g, 'Στοιχήματα': len(x), 'Ποσό (€)': x['stake'].sum(), 'Κέρδος (€)': x['pl'].sum(),
                         'ROI %': 100 * x['pl'].sum() / x['stake'].sum() if x['stake'].sum() else None,
                         'Κερδισμένα %': 100 * (x['result'] == 'win').mean(), 'Μέση απόδοση': x['price'].mean()})
    if rows:
        st.markdown('#### 1. Κοινά vs δικά σου')
        st.dataframe(_style(pd.DataFrame(rows)), hide_index=True, width='stretch')

    # ---- 2. κοινα: τιμη, γραμμη, χρονος, CLV, αποδοση
    c = s[s['group'] == 'Pick μοντέλου']
    if len(c):
        st.markdown('#### 2. Στα κοινά: πώς τα πιάνεις')
        ld = c['line_diff']
        same = ld.abs().lt(1e-6)
        m = st.columns(4)
        m[0].metric('Γραμμή ίδια / καλύτερη / χειρότερη', f'{same.sum()} / {(ld > 1e-6).sum()} / {(ld < -1e-6).sum()}',
                    help='Σε σχέση με τη γραμμή του pick. Καλύτερη = π.χ. pick +5, εσύ +5.5 · over: μικρότερη γραμμή · under: μεγαλύτερη.')
        m[1].metric('Η τιμή σου vs τιμή alert (ίδια γραμμή)', _pct(c['price_diff_pct'].mean(), 2),
                    help='Μέση διαφορά της δικής σου μέσης απόδοσης (broker) από την τιμή του pick τη στιγμή του alert, μόνο όπου η γραμμή είναι ίδια. + = έπαιξες καλύτερη τιμή.')
        m[2].metric('CLV σου (ίδια γραμμή)', _pct(c['my_clv_pct'].mean(), 2),
                    help=f"Η τιμή σου vs το κλείσιμο (ίδιο κλείσιμο με το Pick History) · {c['my_clv_pct'].notna().sum()} στοιχήματα με γνωστό κλείσιμο. "
                         f"Το CLV του ίδιου του pick στα ίδια: {_pct(100 * c.loc[c['my_clv_pct'].notna(), 'p_clv'].mean(), 2)}.")
        mins = c['mins_after'].dropna()
        m[3].metric('Πότε μπήκες μετά το alert (διάμεσος)', f'{mins.median():.0f}′' if len(mins) else '—',
                    help='Λεπτά από τη στιγμή που βγήκε το pick μέχρι την εντολή σου (μισά στοιχήματα πιο γρήγορα, μισά πιο αργά).')
        k = c[c['p_pnl'].notna()].copy()
        k['p_pnl'] = k['p_pnl'].astype(float)
        if len(k):
            my_roi = 100 * k['pl'].sum() / k['stake'].sum()
            mod_u = 100 * k['p_pnl'].mean()
            mod_w = 100 * (k['p_pnl'] * k['stake']).sum() / k['stake'].sum()
            m = st.columns(3)
            m[0].metric('ROI σου στα κοινά (€)', _pct(my_roi, 2), help='Με τις δικές σου τιμές, γραμμές και ποσά.')
            m[1].metric('ROI μοντέλου στα ίδια (1 μονάδα το καθένα)', _pct(mod_u, 2),
                        help='Τα ίδια picks όπως τα κατέγραψε το Pick History: τιμή & γραμμή του alert, 1 μονάδα το καθένα.')
            m[2].metric('ROI μοντέλου με τα δικά σου ποσά', _pct(mod_w, 2),
                        help='Τιμή & γραμμή του alert, αλλά με το ποσό που έβαλες εσύ σε κάθε ένα → η διαφορά από το «ROI σου» = τι κέρδισες/έχασες από τιμή, γραμμή και χρόνο.')
            st.caption(f'Σύγκριση σε {len(k)} κοινά στοιχήματα που κρίθηκαν και στα δύο. '
                       f'Διαφορά € (σου − μοντέλο με τα ποσά σου): {k["pl"].sum() - (k["p_pnl"] * k["stake"]).sum():+,.0f} €.')
        g = c.assign(lg=c['p_lg']).groupby('lg')
        t = pd.DataFrame({'Διοργάνωση': list(g.groups)})
        t['Στοιχήματα'] = g.size().values
        t['Κέρδος (€)'] = g['pl'].sum().round(0).values
        t['ROI %'] = (100 * g['pl'].sum() / g['stake'].sum()).round(1).values
        t['Τιμή vs alert %'] = g['price_diff_pct'].mean().round(2).values
        t['Γραμμή χειρότερη'] = g['line_diff'].apply(lambda x: int((x < -1e-6).sum())).values
        t['CLV σου %'] = g['my_clv_pct'].mean().round(2).values
        with st.expander('Ανά διοργάνωση (κοινά)'):
            st.dataframe(_style(t.sort_values('Στοιχήματα', ascending=False)), hide_index=True, width='stretch')

    # ---- 3. picks που δεν επαιξα
    st.markdown('#### 3. Picks του μοντέλου που ΔΕΝ έπαιξες')
    if cat == 'Live':
        st.caption('Τα picks είναι pregame — διάλεξε «Όλα» ή «Pregame» για να τα δεις.')
    else:
        d0, d1 = (rng[0], rng[1]) if isinstance(rng, (tuple, list)) and len(rng) == 2 else (f['placed_gr'].min().date(), f['placed_gr'].max().date())
        played_ids = set(f.loc[f['group'] == 'Pick μοντέλου', 'p_id'].dropna())
        # ολα τα δικα μου (οχι μονο τα φιλτραρισμενα) μετρανε ως «παιγμενα»
        mi = C.missed(picks, played_ids | _all_ids, d0, d1)
        if sp == 'Μπάσκετ':
            mi = mi[mi['bk']] if len(mi) else mi
        elif sp.startswith('Ποδόσφαιρο'):
            mi = mi[~mi['bk']] if len(mi) else mi
        if mi.empty:
            st.caption('Κανένα — έπαιξες όλα τα κανονικά picks της περιόδου.')
        else:
            med = c['stake'].median() if len(c) else None
            m = st.columns(3)
            m[0].metric('Picks που δεν έπαιξες (κανονικά, κριμένα)', f'{len(mi)}')
            m[1].metric('Αποτέλεσμά τους (μονάδες)', f'{mi["pnl"].sum():+.2f} μ',
                        help='Με την τιμή του alert, 1 μονάδα το καθένα — όπως στο Pick History.')
            m[2].metric('≈ σε € με το τυπικό σου ποσό', f'{mi["pnl"].sum() * med:+,.0f} €' if med else '—',
                        help=f'Μονάδες × το διάμεσο ποσό σου στα κοινά ({med:,.0f} €). + = θα κέρδιζες, − = γλίτωσες.' if med else None)
            g = mi.groupby('lg').agg(n=('pnl', 'size'), u=('pnl', 'sum')).reset_index().sort_values('n', ascending=False)
            st.dataframe(pd.DataFrame({'Διοργάνωση': g['lg'], 'Picks': g['n'], 'Μονάδες': g['u'].round(2),
                                       'ROI %': (100 * g['u'] / g['n']).round(1)}),
                         hide_index=True, width='stretch')
            with st.expander('Λίστα'):
                st.dataframe(pd.DataFrame({'Σέντρα (ώρα Ελλάδας)': mi['ko'], 'Διοργάνωση': mi['lg'], 'Ματς': mi['match'],
                                           'Pick': mi['pick'], 'Τιμή alert': mi['odds'], 'Αποτέλεσμα (μ)': mi['pnl'].round(2)}),
                             hide_index=True, width='stretch')


_all_ids = set()
