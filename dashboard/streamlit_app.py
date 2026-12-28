"""
streamlit_app.py — LIVE dashboard προβλεψεων (ιδιωτικο, Streamlit Community Cloud).

Layout (εμπνευσμενο απο TeamsLab):
  - ΠΑΝΩ: μπαρα με league logos (κλικ = επιλογη πρωταθληματος).
  - ΑΡΙΣΤΕΡΑ: μενου σελιδων (Match Projections ενεργο· τα υπολοιπα placeholders).
  - ΚΕΝΤΡΟ: το περιεχομενο της σελιδας.

Τρεξε τοπικα:  streamlit run dashboard/streamlit_app.py
"""
import os, sys, json, datetime
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _reload_changed_modules():
    """25/9/2026: το Streamlit Cloud κραταει στη μνημη τα modules του project (value_view κλπ) και μετα απο push
    ξανατρεχει μονο αυτο το αρχειο → νεος κωδικας εδω + παλιος εκει = σφαλματα (KeyError stake_final στα picks εθνικων).
    Ξαναφορτωνει καθε δικο μας module που αλλαξε στον δισκο (και μια φορα ολα, την πρωτη φορα μετα το deploy)."""
    import importlib
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name, mod in list(sys.modules.items()):
        f = getattr(mod, '__file__', None)
        if name == '__main__' or not f or not os.path.abspath(f).startswith(root):
            continue
        try:
            mt = os.path.getmtime(f)
        except OSError:
            continue
        if getattr(mod, '_loaded_mtime', None) != mt:
            try:
                importlib.reload(mod)
            except Exception:
                pass
            mod._loaded_mtime = mt


_reload_changed_modules()
import build_data
import gr_time  # 21/10: ΜΙΑ ωρα Ελλαδας για ολες τις σελιδες
import cards
import goal_stats
import goal_view
import trendline
import trend_view
import scatter_view
import xgstats
import xgstats_view
import value_view
import results_view
import proj_archive
import self_update   # 3/11/2026: το app τραβαει μονο του τα νεα commits του dashboard-live (το Streamlit Cloud κολλαει)
self_update.start()

st.set_page_config(page_title="xG Model — Live", page_icon="⚽", layout="wide",
                   initial_sidebar_state="expanded")

# Κουμπι ανακοινωμενων 11αδων: ΠΑΡΚΑΡΙΣΜΕΝΟ (αποφαση Στελιου) μεχρι το πειραμα
# χρονομετρησης (ποσο γρηγορα ανεβαινουν στο FotMob vs Twitter). ΜΗΝ ανοιξει χωρις εντολη.
SHOW_OFFICIAL_XI_BTN = True          # 21/10/2026: ξανανοιξε — η επισημη 11αδα μπαινει στη νεα φορμουλα (σεναρια)

LEAGUE_LABELS = {'EPL': 'Premier League', 'LaLiga': 'La Liga', 'SerieA': 'Serie A',
                 'Bundesliga': 'Bundesliga', 'Ligue1': 'Ligue 1', 'Eredivisie': 'Eredivisie',
                 'PrimeiraLiga': 'Primeira Liga'}
LEAGUE_COUNTRY = {'EPL': 'ENGLAND', 'LaLiga': 'SPAIN', 'SerieA': 'ITALY', 'Bundesliga': 'GERMANY',
                  'Ligue1': 'FRANCE', 'Eredivisie': 'NETHERLANDS', 'PrimeiraLiga': 'PORTUGAL'}
LEAGUE_LOGO = 'https://images.fotmob.com/image_resources/logo/leaguelogo/dark/{}.png'  # dark-mode variant (ανοιχτοχρωμο σε σκουρο φοντο)

# (id, label, icon)· ενεργα: projections, goals
PAGES = [('guide', 'Model Guide', '📖'),           # 22/9/2026: πως δουλευει καθε μοντελο + συμπερασματα backtests
         ('summary', 'Summary', '📊'), ('trend', 'Trendline', '📈'), ('pi', 'Pi Rating', '🔵'),
         ('team', 'Team Rating', '🛡️'), ('scatter', 'Scatter Plots', '✳️'),
         ('ave', 'Actual vs Expected', '🎯'), ('value', 'Value Picks', '💰'),
         ('results', 'Results', '🏁'),
         ('ledger', 'Pick History', '📒'), ('mybets', 'My Bets', '💼'),   # 3/12/2026: πραγματικα παιγμενα (ιδιωτικο repo xg-bets)
         ('moves', 'Market Watch', '📡'),
         ('lineup', 'Lineup Lab', '🧪'), ('europe', 'Europe', '🌍'),
         ('parallel', 'Parallel Run', '🔀'),   # 10/12/2026: παραλληλο τρεξιμο ευρωπαικων (μονο αναγνωση euro_parallel.jsonl)
         ('euroleague', 'Euroleague', '🏀'),   # 25/9/2026: Ευρωλιγκα — μοντελο (χαντικαπ v1 + συνολο v2) vs αγορα (TOA)
        # 21/10/2026: EuroCup ΣΤΑΜΑΤΗΣΕ (Στελιος «βγαλε το EuroCup απο dashboard, live, telegram τα παντα») — ('eurocup', 'EuroCup', '🏀'),         # 1/10/2026: EuroCup — μοντελο ec1 vs Pinnacle (ιδια σελιδα με την Ευρωλιγκα)
         ('bcl', 'Champions League (FIBA)', '🏀'),   # 6/10/2026: Basketball Champions League — μοντελο bcl1 vs Pinnacle
         ('nba', 'NBA', '🏀'),                 # 6/10/2026: NBA — μοντελο nba1 vs Pinnacle (χαντικαπ LIVE απο 19/10)
         ('nba_players', 'NBA Players', '🩹'),   # 20/10/2026: βαση παικτων + «τι γινεται αν λειψει» (dashboard/nba_players_view.py)
         ('intl', 'International', '🌐'),      # 25/9/2026: εθνικες (NL + AFCONQ), 3 εκδοχες μοντελου vs αγορα — ΣΚΙΑ
         ('projections', 'Match Projections', '🗓️'),
         ('preview', 'Match Preview', '🔎'),   # 10/12/2026: δυο ομαδες διπλα-διπλα (φορμα/γκολ/xG/απουσιες), εγχωρια & Ευρωπη
         ('matchdata', 'Match Data', '📋'),    # 11/12/2026: τυπου Form Labs — δεικτες απεναντι σε τυπο αντιπαλου (δυναμη μοντελου τη μερα του ματς)
         ('goals', 'Goal Stats', '⚽'), ('xgstats', 'XG Stats', '📶'),
         ('season', 'Season Projections', '🏆'), ('perf', 'Model Performance', '📐')]
PAGE_LABEL = {p[0]: p[1] for p in PAGES}
ACTIVE_PAGES = {'preview', 'matchdata', 'projections', 'goals', 'trend', 'scatter', 'xgstats', 'value', 'ledger', 'moves', 'lineup', 'results', 'europe', 'guide', 'season', 'intl', 'euroleague', 'bcl', 'nba', 'nba_players', 'mybets', 'parallel'}

def _mt(*names):
    """21/10: κλειδι cache = ωρα αλλαγης αρχειων (glob) → νεα δεδομενα φαινονται αμεσως, οχι μετα απο 6 ωρες."""
    import glob
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return tuple(round(os.path.getmtime(f)) for n in names for f in sorted(glob.glob(os.path.join(root, n))))

@st.cache_data(max_entries=2, ttl=6 * 3600, show_spinner="Υπολογισμος προβλεψεων...")
def load_matches(data_key=None):
    # v2 (10/10): αλλαγη κωδικα = νεα cache (το παλιο αποθηκευμενο δεν ειχε mkt_key → οι τιμες αγορας εμεναν παλιες)
    # v3 (9/12): νεο πεδιο md (αγωνιστικη) για το edge της μηχανης των picks στις καρτες
    return build_data.build_matches()

st.markdown("""
<style>
.stApp{background:#0a0f1e;}
#MainMenu,footer{visibility:hidden;}
header[data-testid="stHeader"]{background:transparent;}
header [data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"]{visibility:hidden;}
.block-container{padding-top:1rem;max-width:1250px;}
section[data-testid="stSidebar"]{background:#0d1426;border-right:1px solid #1a2540;
  display:block !important;visibility:visible !important;transform:none !important;
  min-width:280px !important;margin-left:0 !important;}
[data-testid="stSidebarCollapseButton"],[data-testid="stSidebarCollapsedControl"]{display:none !important;}
h1,h2,h3{color:#e8edf8;font-family:'DM Sans',sans-serif;}
/* league logos bar */
.lgbar{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;padding:6px 0 14px;
       border-bottom:1px solid #1a2540;margin-bottom:16px;}
.lgbtn{width:52px;height:44px;display:flex;align-items:center;justify-content:center;border-radius:11px;
       border:1px solid transparent;background:#0f1830;transition:all .15s;}
.lgbtn:hover{border-color:#2d4470;background:#16203a;}
.lgbtn.active{border-color:#4b7cf3;background:#182444;box-shadow:0 0 0 1px #4b7cf3;}
.lgbtn img{width:28px;height:28px;object-fit:contain;}
/* sidebar menu */
.brand{font-family:'Bebas Neue',sans-serif;font-size:23px;letter-spacing:2px;color:#4b7cf3;padding:2px 0 2px;}
.brand span{color:#e8edf8;opacity:.75;}
.brand-sub{font-size:9px;color:#5a6b8c;letter-spacing:2px;margin-bottom:14px;}
.menu{display:flex;flex-direction:column;gap:3px;}
.menu a{display:flex;align-items:center;gap:10px;padding:8px 12px;border-radius:9px;text-decoration:none;
        color:#8fa3c8;font-size:13.5px;font-family:'DM Sans',sans-serif;transition:all .12s;}
.menu a:hover{background:#16203a;color:#cdd8ee;}
.menu a.on{background:#1c2a42;color:#e8edf8;font-weight:600;}
.menu a.soon{opacity:.5;}
.menu a .mi{width:18px;text-align:center;}
.menu a .tag{margin-left:auto;font-size:8px;color:#5a6b8c;border:1px solid #26324e;border-radius:4px;padding:1px 4px;}
.lg-title{display:flex;align-items:center;gap:13px;}
.lg-title img{width:40px;height:40px;object-fit:contain;}
.lg-title .nm{font-family:'Bebas Neue',sans-serif;font-size:30px;letter-spacing:1.5px;color:#e8edf8;line-height:1;}
.lg-title .co{font-size:10px;color:#6b7fa3;letter-spacing:2px;}
</style>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@400;600;700&display=swap" rel="stylesheet">
""", unsafe_allow_html=True)

matches, stats = load_matches(_mt('data_*_2627.json', 'teamgame_inputs.csv'))

# 10/10/2026 (Στελιος «οι τιμες στα projections δεν ανανεωνονται»): οι τιμες αγορας ερχονταν ΜΕΣΑ στο load_matches (cache 6 ωρες) →
# η σελιδα εδειχνε τιμες εως 6 ωρες πισω. Τωρα ξαναδιαβαζονται χωριστα καθε φορα που αλλαζει το market_1x2_latest.json (scanner).
@st.cache_data(max_entries=3, ttl=600)
def _fresh_market(mtime):
    return build_data._market_1x2()
try:
    _mk = _fresh_market(os.path.getmtime(build_data.MARKET_1X2_F))
    for _m in matches:
        _mo = _mk.get(_m.get('mkt_key') or '') or _mk.get(f"{_m.get('home_id')}_{_m.get('away_id')}")
        if _mo:
            _m['mkt_hw_odds'], _m['mkt_d_odds'], _m['mkt_aw_odds'] = _mo.get('h'), _mo.get('d'), _mo.get('a')
except Exception:
    pass
proj = [m for m in matches if m.get('projectable')]
avail_lgs = [lg for lg in build_data.LEAGUE_FOTMOB if any(m['league'] == lg for m in proj)]

qp = st.query_params
league = qp.get('league') or (avail_lgs[0] if avail_lgs else 'EPL')
if league not in avail_lgs:
    league = avail_lgs[0] if avail_lgs else 'EPL'
page = qp.get('page') or 'projections'
# ---------- SIDEBAR: brand + page menu ----------
with st.sidebar:
    st.markdown('<div class="brand">xG<span>MODEL</span></div>'
                '<div class="brand-sub">LIVE PROJECTIONS</div>', unsafe_allow_html=True)
    items = ''
    for pid, label, icon in PAGES:
        cls = 'on' if pid == page else ('soon' if pid not in ACTIVE_PAGES else '')
        tag = '' if pid in ACTIVE_PAGES else '<span class="tag">soon</span>'
        items += f'<a class="{cls}" href="?league={league}&page={pid}" target="_self"><span class="mi">{icon}</span>{label}{tag}</a>'
    st.markdown(f'<div class="menu">{items}</div>', unsafe_allow_html=True)

# ---------- TOP: league logos ----------
bar = '<div class="lgbar">'
for lg in avail_lgs:
    fid = build_data.LEAGUE_FOTMOB[lg]
    cls = 'active' if lg == league else ''
    bar += (f'<a class="lgbtn {cls}" href="?league={lg}&page={page}" target="_self" title="{LEAGUE_LABELS.get(lg, lg)}">'
            f'<img src="{LEAGUE_LOGO.format(fid)}" onerror="this.style.opacity=0"></a>')
bar += '</div>'
st.markdown(bar, unsafe_allow_html=True)

# ---------- MAIN CONTENT ----------
@st.cache_data(ttl=3600)
def _proj_archive():
    return proj_archive.load()

def render_projections(league):
    upcoming = [m for m in proj if m['league'] == league]
    # 29/9/2026 (Στελιος): και οι ΠΑΛΙΕΣ αγωνιστικες — παγωμενες προβλεψεις (οσα ηξερε το μοντελο πριν το ματς)
    live_fids = {str(m.get('fid')) for m in upcoming}
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    past = [m for m in _proj_archive().values()
            if m.get('league') == league and m.get('projectable') and str(m.get('fid')) not in live_fids
            and str(m.get('utc'))[:16] <= now_iso]
    lg_matches = upcoming + past
    gws = sorted({m['gw'] for m in lg_matches})
    dflt = proj_archive.default_gw(upcoming, gws)
    fid = build_data.LEAGUE_FOTMOB[league]
    c1, c2 = st.columns([3, 1])
    with c1:
        st.markdown(
            f'<div class="lg-title"><img src="{LEAGUE_LOGO.format(fid)}">'
            f'<div><div class="nm">{LEAGUE_LABELS.get(league, league)}</div>'
            f'<div class="co">{LEAGUE_COUNTRY.get(league, "")}</div></div></div>', unsafe_allow_html=True)
    with c2:
        gw = st.selectbox("Αγωνιστικη", gws, index=gws.index(dflt) if dflt in gws else 0,
                          format_func=lambda x: f"GW {x}", key=f"gw_{league}")
    sel = sorted([m for m in lg_matches if m['gw'] == gw], key=lambda m: m['utc'])
    ws = [m['warm_cur'] for m in sel if 'warm_cur' in m]
    if ws:
        cur = sum(ws) / len(ws) * 100
        st.caption(f"⚖ Warm-start (K=8): **{cur:.0f}% φετινη 26/27** · **{100-cur:.0f}% περσινη 25/26** "
                   "— το βαρος της φετινης ανεβαινει οσο παιζονται ματς (n/(n+8)).")
    _until_note(league, '2627')
    dom_odds = {}
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'dom_odds_latest.json'), encoding='utf-8') as fh:
            dom_odds = json.load(fh).get('odds', {})
    except Exception:
        pass
    st.components.v1.html(cards.cards_block(sel, dom_odds),
                          height=min(sum(162 if m.get('src') else 132 for m in sel) + 40, 6000), scrolling=True)

def _lg_header(league, sub):
    fid = build_data.LEAGUE_FOTMOB[league]
    st.markdown(
        f'<div class="lg-title"><img src="{LEAGUE_LOGO.format(fid)}">'
        f'<div><div class="nm">{LEAGUE_LABELS.get(league, league)}</div>'
        f'<div class="co">{sub}</div></div></div>', unsafe_allow_html=True)

SEASON_OPTS = ['2627', '2526']            # 19/9 Στελιος: dropdown σεζον στα stats tabs
SEASON_LABEL = {'2627': '2026/27', '2526': '2025/26'}

def _season_pick(key):
    return st.selectbox("Σεζον", SEASON_OPTS, format_func=lambda s_: SEASON_LABEL[s_], key=key)

@st.cache_data(max_entries=40, ttl=6 * 3600)
def _data_until(league, season, key=None):
    """21/10: ημερομηνια (Ελλαδας) του τελευταιου παιγμενου ματς στο data_{lg}_{season}.json."""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), f'data_{league}_{season}.json'), encoding='utf-8') as fh:
            d = json.load(fh)
        ds = [datetime.datetime.strptime(m['date'], '%a, %b %d, %Y, %H:%M UTC').replace(tzinfo=datetime.timezone.utc)
              for m in (d.values() if isinstance(d, dict) else d) if m.get('hs') is not None and m.get('date')]
        return gr_time.stamp(max(ds)) if ds else ''
    except Exception:
        return ''

def _until_note(league, season):
    u = _data_until(league, season, _mt(f'data_{league}_{season}.json'))
    if u:
        st.caption(f"📅 Δεδομενα εως: **{u}** (τελευταιο παιγμενο ματς)")

@st.cache_data(max_entries=80, ttl=6 * 3600)
def _goal_rows(league, filt, season, key=None):
    return goal_stats.team_stats(league, season, filt=filt)

@st.cache_data(max_entries=80, ttl=6 * 3600)
def _goal_timing(league, filt, season, key=None):
    return goal_stats.team_timing(league, season, filt=filt)

def _comp_pick(league, key):
    """10/12/2026 (Στελιος): επιλογη πρωταθλημα / 3 ευρωπαικες διοργανωσεις (XG Stats, Goal Stats)."""
    return st.selectbox("Διοργανωση", [league] + list(xgstats.EURO_COMPS), key=key,
                        format_func=lambda c: xgstats.EURO_COMPS[c][0] + ' (μονο ευρωπαικα ματς)' if c in xgstats.EURO_COMPS
                        else LEAGUE_LABELS.get(c, c) + ' (πρωταθλημα)')

def _euro_header(comp, sub):
    nm, fid = xgstats.EURO_COMPS[comp]
    st.markdown(f'<div class="lg-title"><img src="{LEAGUE_LOGO.format(fid)}"><div><div class="nm">{nm}</div>'
                f'<div class="co">{sub}</div></div></div>', unsafe_allow_html=True)

def render_goals(league):
    c0, c1, c2 = st.columns([2, 3, 1])
    with c0:
        comp = _comp_pick(league, f"gs_comp_{league}")
    with c2:
        seas = _season_pick(f"gs_sea_{league}")
    euro = comp in xgstats.EURO_COMPS
    with c1:
        if euro:
            _euro_header(comp, f"MATCH GOALS STATS · σεζον {SEASON_LABEL[seas]} · μονο ευρωπαικα ματς (league phase + νοκ-αουτ)")
        else:
            _lg_header(league, f"MATCH GOALS STATS · σεζον {SEASON_LABEL[seas]}")
    src = 'Europe' if euro else league
    gkey = f'Europe:{comp}' if euro else league
    st.caption(f"Υπολογισμενο απο ολα τα αποτελεσματα {SEASON_LABEL[seas]} ως σημερα"
               + (" — λιγες αγωνιστικες ακομα, δειγμα μικρο." if seas == '2627' else ".")
               + (" Μονο κανονικος χρονος 90′: στα νοκ-αουτ η παραταση και τα πεναλτι ΔΕΝ μετρανε (σκορ, γκολ, timing)." if euro else ""))
    _until_note(src, seas)
    league = gkey                      # απο εδω και κατω: _goal_rows/_goal_timing με το κλειδι της διοργανωσης
    n = len(_goal_rows(league, 'total', seas, _mt(f'data_{src}_{seas}.json')))
    if n == 0:
        st.info('Δεν υπαρχουν ακομα παιγμενα ματς γι αυτη τη διοργανωση/σεζον.')
        return
    h = n * 40 + 130
    tabs = st.tabs(["Total", "Home", "Away", "Last 8", "Timing (15′)"])
    for tab, filt in zip(tabs[:4], ['total', 'home', 'away', 'last8']):
        with tab:
            st.components.v1.html(goal_view.table_html(_goal_rows(league, filt, seas, _mt(f'data_{src}_{seas}.json')), filt), height=h, scrolling=True)
    with tabs[4]:
        st.caption("Κατανομη γκολ ανα 15λεπτο — ΥΠΕΡ (αριστερα) & ΚΑΤΑ (δεξια). Χρωμα = ενταση.")
        sub = st.tabs(["Συνολο", "Εντος", "Εκτος"])
        for stab, filt in zip(sub, ['total', 'home', 'away']):
            with stab:
                st.components.v1.html(goal_view.timing_html(_goal_timing(league, filt, seas, _mt(f'data_{src}_{seas}.json'))), height=h, scrolling=True)

@st.cache_data(max_entries=40, ttl=6 * 3600)
def _trend_teams(league, season, key=None):
    return trendline.team_matches(league, season)

def render_trend(league):
    c1t, c2t = st.columns([4, 1])
    with c2t:
        seas = _season_pick(f"tr_sea_{league}")
    with c1t:
        _lg_header(league, "ROLLING TRENDLINE · σεζον " + SEASON_LABEL[seas])
    st.caption("Rolling average xGF/xGA με linear trend · raw npxG (non-penalty, ασυμπιεστο).")
    _until_note(league, seas)
    data = _trend_teams(league, seas, _mt(f'data_{league}_{seas}.json', 'teamgame_inputs.csv'))
    names = sorted(data.keys())
    c1, c2, c3 = st.columns([2, 2, 1.2])
    with c1:
        team = st.selectbox("Ομαδα", names, key=f"tr_team_{league}")
    with c2:
        others = ['— Καμια —'] + [n for n in names if n != team]
        cmp = st.selectbox("Συγκριση με", others, key=f"tr_cmp_{league}")
    with c3:
        window = st.radio("Rolling window", [5, 10], index=1, horizontal=True, key=f"tr_w_{league}")
    avail = len(data[team]['xgf'])
    w_eff = min(window, max(avail - 1, 2))       # λιγα ματς (αρχη σεζον): μικροτερο παραθυρο
    if w_eff < window:
        st.caption(f"⚠ {avail} ματς διαθεσιμα — το rolling window περιοριστηκε σε {w_eff}.")
    s1 = trendline.series(data[team], w_eff)
    s2 = trendline.series(data[cmp], w_eff) if cmp != '— Καμια —' else None
    st.markdown(trend_view.cards_html(team, s1, cmp, s2, w_eff), unsafe_allow_html=True)
    st.plotly_chart(trend_view.make_fig(s1, team, s2, cmp, w_eff),
                    use_container_width=True, config={'displayModeBar': False})

def render_scatter(league):
    c1s, c2s = st.columns([4, 1])
    with c2s:
        seas = _season_pick(f"sc_sea_{league}")
    with c1s:
        _lg_header(league, "SCATTER · npxG For vs Against · σεζον " + SEASON_LABEL[seas])
    st.caption("Μεσο npxG υπερ (x) vs κατα (y). **Πανω-δεξια = καλυτερο** (πολλα υπερ, λιγα κατα).")
    _until_note(league, seas)
    data = _trend_teams(league, seas, _mt(f'data_{league}_{seas}.json', 'teamgame_inputs.csv'))
    maxg = scatter_view.max_games(data)
    c1, _ = st.columns([2, 3])
    with c1:
        if maxg >= 2:
            lo, hi = st.slider("Αγωνιστικες (απο — εως)", 1, maxg, (1, maxg), key=f"sc_gw_{league}_{seas}")
        else:
            lo, hi = 1, maxg
    st.caption(f"Αγωνιστικες {lo}–{hi}" + ("  ·  full season" if (lo, hi) == (1, maxg) else ""))
    st.plotly_chart(scatter_view.scatter_fig(data, lo, hi),
                    use_container_width=True, config={'displayModeBar': False})

@st.cache_data(max_entries=40, ttl=6 * 3600)
def _xgstats(league, season, key=None):
    return xgstats.compute(league, season)

@st.cache_data(max_entries=12, ttl=6 * 3600)
def _xgstats_euro(comp, season, key=None):
    return xgstats.compute_euro(comp, season)

def render_xgstats(league):
    # 10/12/2026 (Στελιος): + οι 3 ευρωπαικες διοργανωσεις — ιδιοι πινακες ΜΟΝΟ με τα ευρωπαικα ματς τους
    c0x, c1x, c2x = st.columns([2, 3, 1])
    with c0x:
        comp = _comp_pick(league, f"xg_comp_{league}")
    with c2x:
        seas = _season_pick(f"xg_sea_{league}")
    euro = comp in xgstats.EURO_COMPS
    with c1x:
        if euro:
            _euro_header(comp, f"XG STATS · σεζον {SEASON_LABEL[seas]} · μονο ευρωπαικα ματς (league phase + νοκ-αουτ) · all averages per game")
        else:
            _lg_header(league, "XG STATS · σεζον " + SEASON_LABEL[seas] + " · all averages per game")
    if euro:
        _until_note('Europe', seas)
        data = _xgstats_euro(comp, seas, _mt(f'data_Europe_{seas}.json'))
        st.caption("xG = χωρις πεναλτι (οπως στα πρωταθληματα) · μονο κανονικος χρονος 90′ (στα νοκ-αουτ η παραταση ΔΕΝ μετραει, ουτε σε xG ουτε σε γκολ).")
        if not data['total']:
            st.info('Δεν υπαρχουν ακομα παιγμενα ματς γι αυτη τη διοργανωση/σεζον.')
            return
    else:
        _until_note(league, seas)
        data = _xgstats(league, seas, _mt('teamgame_inputs.csv'))
    VLABEL = [('total', 'Overall'), ('home', 'Home'), ('away', 'Away')]
    view = st.tabs(["xG Rankings", "xGD Table"])
    with view[0]:
        subs = st.tabs([l for _, l in VLABEL])
        for stab, (venue, _) in zip(subs, VLABEL):
            with stab:
                rows = data[venue]
                st.components.v1.html(xgstats_view.rankings_html(rows),
                                      height=min(len(rows) * 37 + 60, 1300), scrolling=True)
    with view[1]:
        subs = st.tabs([l for _, l in VLABEL])
        for stab, (venue, _) in zip(subs, VLABEL):
            with stab:
                rows = data[venue]
                c1, c2 = st.columns([5, 6])
                with c1:
                    st.components.v1.html(xgstats_view.xgd_table_html(rows),
                                          height=min(len(rows) * 36 + 70, 1300), scrolling=True)
                with c2:
                    st.plotly_chart(xgstats_view.xgd_bar_fig(rows), use_container_width=True,
                                    config={'displayModeBar': False})

@st.cache_data(max_entries=2, ttl=6 * 3600, show_spinner="Φορτωνω τα ματς ολων των ομαδων...")
def _mp_games(key=None):
    import match_preview as mp
    return mp.load_games()

@st.cache_data(max_entries=1, ttl=24 * 3600, show_spinner="Φορτωνω τα παλια ματς (μεταξυ τους)...")
def _mp_h2h(key=None):
    import match_preview as mp
    return mp.h2h_index()

@st.cache_data(max_entries=2, ttl=3600)
def _mp_upcoming(key=None, hour=None):
    import match_preview as mp
    return mp.upcoming_all()

@st.cache_data(max_entries=20, ttl=600)
def _mp_market(fkey, f_t, dom, hid, aid, key=None):
    import match_preview as mp
    f = dict(key=fkey, t=f_t, dom=dom, hid=hid, aid=aid)
    return mp.market(f)

@st.cache_data(max_entries=2, ttl=3600)
def _mp_fixtures(key=None, hour=None):
    import match_preview as mp
    return mp.fixtures()

def render_preview(league):
    """🔎 Match Preview (10/12/2026, Στελιος): ενα ματς, οι δυο ομαδες διπλα-διπλα με δικα τους φιλτρα."""
    import match_preview as mp
    import lines_common as lc
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">🔎 MATCH PREVIEW</div>'
                '<div class="co">ΕΓΧΩΡΙΑ CORE7 + UCL · UEL · UECL — ΦΟΡΜΑ · GOAL STATS · xG STATS · ΑΠΟΥΣΙΕΣ</div></div></div>',
                unsafe_allow_html=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    F = _mp_fixtures(_mt('match_projections_archive.json', 'euro_projections.json', 'euro_odds_latest.json'), now.strftime('%Y%m%d%H'))
    if not F:
        st.info('Δεν βρεθηκαν ματς (−3 ως +9 μερες).')
        return
    G, _names = _mp_games(_mt('data_*_2627.json', 'data_*_2026.json', 'griffis_matches.csv', 'cups_fixtures.json'))
    keys = [f['key'] for f in F]
    up = [f for f in F if f['t'] >= now - datetime.timedelta(hours=2)]
    dflt = next((f for f in up if f['comp'] == league), up[0] if up else F[-1])
    byk = {f['key']: f for f in F}
    lab = lambda k: (f"{gr_time.stamp(byk[k]['t'].strftime('%Y-%m-%dT%H:%MZ'))} · {byk[k]['comp_lbl']} · "
                     f"{byk[k]['home']} – {byk[k]['away']}" + (f"  ({byk[k]['score']})" if byk[k].get('score') else ''))
    k = st.selectbox("Ματς (απο 3 μερες πριν ως 9 μερες μπροστα)", keys, index=keys.index(dflt['key']), format_func=lab, key='mp_match')
    f = byk[k]
    # ---- κεφαλιδα: μοντελο + αγορα ----
    parts = []
    try:
        xh, xa = float(f['xh']), float(f['xa'])
        dist = lc.match_dist(xh, xa, 1.0 if f['dom'] else float(f.get('draw_scale') or 0.85))
        ml, mt = lc.model_ah_line(dist), lc.model_ou_line(lc.tot_dist(xh, xa, f['dom']))
        parts.append(f"**Μοντελο:** xG {xh:.2f} – {xa:.2f} · χαντικαπ γηπεδουχου {ml:+.2f} · συνολο {mt:.2f}")
    except (TypeError, ValueError):
        parts.append("**Μοντελο:** δεν υπαρχει προβλεψη")
    mk = []
    if f.get('line') is not None:
        mk.append(f"χαντικαπ γηπεδουχου {float(f['line']):+.2f} @ {f.get('oh')} / {f.get('oa')}")
    if f.get('tl') is not None:
        mk.append(f"συνολο {float(f['tl']):.2f} over {f.get('to')} / under {f.get('tu')}")
    if f.get('h'):
        mk.append(f"1Χ2 {f.get('h')} / {f.get('d')} / {f.get('a')}")
    parts.append("**Αγορα (Pinnacle, τελευταια τιμη):** " + (' · '.join(mk) if mk else 'δεν υπαρχει ακομα'))
    if f.get('score'):
        parts.append(f"**Τελικο:** {f['score']} — τα στατιστικα κατω μετρανε ΜΟΝΟ τα ματς πριν απο αυτο.")
    st.markdown('  \n'.join(parts))
    st.caption("Ολα τα ματς της σεζον 2026/27 (πρωταθλημα + Ευρωπη, μονο 90′) ΠΡΙΝ τη σεντρα· τα κυπελλα (μονο σκορ, χωρις xG) μετρανε στο προγραμμα/ξεκουραση και μπαινουν στα στατιστικα μονο με «Κυπελλο» ή «Ολες»· για πρωταθληματα ημερολογιακης σεζον (Νορβηγια, Σουηδια, Φινλανδια κ.α.) η σεζον 2026. Καθε ομαδα εχει τα δικα της φιλτρα. "
               "xG χωρις πεναλτι. Γκολ ανα 15λεπτο: γκολ στις καθυστερησεις μετρανε στο 31-45 / 76-90.")
    U = _mp_upcoming(_mt('match_projections_archive.json', 'europe_fixtures_2627.json', 'cups_fixtures.json', 'league_fixtures.json'), now.strftime('%Y%m%d%H'))
    mk = _mp_market(k, f['t'], f['dom'], f['hid'], f['aid'], _mt('dom_odds_hist.jsonl', 'euro_odds_hist.jsonl'))
    hh = mp.h2h(f['hid'], f['aid'], f['t'], _mp_h2h(_mt(*[f'data_{l}_{s_}.json' for l in mp.H2H_LEAGUES for s_ in mp.H2H_SEASONS])), G)
    pk = mp.picks_for(f)
    st.components.v1.html(mp.match_html(f, mk, pk, hh), height=mp.match_height(mk, pk, hh), scrolling=True)
    VEN = {'all': 'Ολα', 'home': 'Εντος', 'away': 'Εκτος'}
    KIND = {'all': 'Πρωταθλ. + Ευρωπη', 'Π': 'Πρωταθλημα', 'Ε': 'Ευρωπη', 'Κ': 'Κυπελλο', 'any': 'Ολες (και κυπελλο)'}
    RNG = {0: 'Ολη η σεζον', 5: 'Τελευταια 5', 8: 'Τελευταια 8', 10: 'Τελευταια 10'}
    cols = st.columns(2)
    out = []
    for col, side, tid, name, dv in ((cols[0], 'h', f['hid'], f['home'], 'home'), (cols[1], 'a', f['aid'], f['away'], 'away')):
        with col:
            st.markdown(f"**{name}**")
            a1, a2, a3 = st.columns(3)
            v = a1.selectbox("Εδρα", list(VEN), index=list(VEN).index(dv), format_func=VEN.get, key=f'mp_v_{side}_{k}')
            kd = a2.selectbox("Διοργανωση", list(KIND), format_func=KIND.get, key=f'mp_k_{side}_{k}')
            r = a3.selectbox("Διαστημα", list(RNG), format_func=RNG.get, key=f'mp_r_{side}_{k}')
        g = mp.filt(G.get(tid, []), f['t'], v, kd, r or None)
        lbl = f"{VEN[v]} · {KIND[kd]} · {RNG[r]}"
        ab_e, ab_l = mp.absences(name, f['t'], k[1:])
        sc = mp.schedule(tid, f['t'], f['hid'], G.get(tid, []), U)
        out.append((g, mp.team_html(name, tid, g, mp.summary(g), ab_e, ab_l, lbl, sc), len(ab_l)))
    st.components.v1.html(mp.page_html(out[0][1], out[1][1]),
                          height=mp.height(out[0][0], out[1][0]) + 24 * max(out[0][2], out[1][2]) + 230, scrolling=True)

_LATEST_F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'value_picks_latest.json')

def _intl_picks():
    """Κανονικα picks εθνικων (25/9/2026, αποφαση Στελιου): συναινεση ≥2 απο 3 μοντελα (handicap + over), ματς ≤72ω πριν τη σεντρα.
    Η πρωτη εμφανιση / σημειωση «μπηκε λιγο πριν» απο το intl_picks_ledger.jsonl (scanner)."""
    import datetime as _dt
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(root, 'intl_projections_dashboard.json'), encoding='utf-8') as fh:
            d = json.load(fh)
    except Exception:
        return [], None
    led = {}
    try:
        with open(os.path.join(root, 'intl_picks_ledger.jsonl'), encoding='utf-8') as fh:
            for ln in fh:
                if ln.strip():
                    r = json.loads(ln); led[r['key']] = r
    except Exception:
        pass
    try:      # 1/10: φρενο φρεσκαδας (intl_freshness) — picks που κρατηθηκαν επειδη λειπουν αποτελεσματα/ratings
        with open(os.path.join(root, 'intl_guard_state.json'), encoding='utf-8') as fh:
            _g = json.load(fh)
        held = set(_g.get('blocked') or []); held_note = _g.get('note') or ''
    except Exception:
        held, held_note = set(), ''
    now = _dt.datetime.now(_dt.timezone.utc); out = []
    for c in d.get('comps', []):
        for m in c.get('matches', []):
            try:
                ko = _dt.datetime.fromisoformat(m['utc']).replace(tzinfo=_dt.timezone.utc)
            except Exception:
                continue
            hrs = (ko - now).total_seconds() / 3600
            if hrs <= 0 or hrs > 72:
                continue
            for x in m.get('consensus') or []:
                key = f"{c['comp']}|{m['home']}|{m['away']}|{m['utc']}|ΣΥΝΑΙΝΕΣΗ|{x['mkt']}|{x['side']}"
                L = led.get(key, {})
                q = dict(lg=c['comp'], home=m['home'], away=m['away'], home_id=m.get('hid'), away_id=m.get('aid'),
                         side=0 if x['mkt'] == 'OVER' else (1 if x['side'] == 1 else -1), hcap=x['line'], odds=x['odds'],
                         edge=x['edge'], proj_odds=round(x['odds'] / (1 + x['edge']), 2), when=m['utc'].replace(' ', 'T'), intl=True,
                         models=x.get('models'), late=L.get('late', ''))
                if key in held:
                    q['stale'] = held_note or 'λειπουν αποτελεσματα/ratings'
                if x['mkt'] == 'OVER':
                    q['bet'] = f"Over {x['line']:g}"
                try:
                    import calc_data
                    q['calc'] = calc_data.intl_calc(m, x)       # 28/9: κομπιουτερακι (3 μοντελα)
                except Exception:
                    pass
                out.append(q)
    return out, d.get('generated')


def _euro_picks():
    """Ευρωπαϊκα value picks (beta, απο euro_shadow_scan) σε μορφη καρτας value_view,
    ωστε να μπαινουν στην ιδια λιστα με τα εγχωρια σε χρονολογικη σειρα."""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               'euro_value_latest.json'), encoding='utf-8') as fh:
            ev_res = json.load(fh)
    except Exception:
        return [], None
    out = []
    for p in ev_res.get('picks', []):
        q = dict(lg=p['comp'], home=p['home'], away=p['away'],
                 home_id=p.get('hid'), away_id=p.get('aid'),
                 side=p['side'], hcap=p['line'], odds=p['odds'], edge=p['edge'],
                 proj_odds=p.get('proj_odds'), when=str(p.get('ko') or '').replace('Z', '')[:16],
                 eu=True, tag75=bool(p.get('tag75')),
                 # 13/10: UCL χαντικαπ τελευταιου 2ωρου (rule late2h) = «📝 καταγραφη · τελευταιο 2ωρο», οχι «ΣΚΙΑ»
                 no_play=bool(p.get('no_play')) and p.get('rule') != 'late2h',
                 paper_late=(p.get('rule') == 'late2h'), mkt_note=(p.get('note') if p.get('rule') == 'late2h' else None),
                 rule=p.get('rule'), eu_note=p.get('note'),       # 9/10: rule uel_home_fav(_wait) = UEL φαβορι εντος
                 fatigue=p.get('fatigue'),                         # 16/10: σερι εκτος φιλοξενουμενου (μονο ενδειξη)
                 lim=p.get('lim'), lim_mkt=('totals' if p.get('role') in ('over', 'under') else 'spreads'))   # 11/10: οριο Pinnacle στην καρτα
        if p.get('role') in ('over', 'under'):
            q['bet'] = p['team']          # π.χ. "Over 3.00" / "Under 3.25" (10/10: under UCL)
        try:
            import calc_data
            q['calc'] = calc_data.euro_calc(p)        # 10/10: κομπιουτερακι και στα ευρωπαϊκα (ιδιοι τυποι με τον scanner)
        except Exception:
            pass
        out.append(q)
    return out, ev_res.get('scanned_at')

def _el_picks():
    """Value picks Ευρωλιγκας (25/9/2026): el_picks.py στον scanner · edge ≥8% χαντικαπ/συνολο · Pinnacle.
    1/10: + οσα βγηκαν και «χαθηκαν» (⚠ δεν ισχυει πια) ως το τζαμπολ · κομπιουτερακι με επιλογη γραμμης (bk_value.py)."""
    try:
        import bk_value
        return bk_value.rows('el', 'Euroleague')
    except Exception:
        return [], None


def _ec_picks():
    """Value picks EuroCup (1/10/2026): ec_picks.py στον scanner · ΜΟΝΟ χαντικαπ, edge ≥8% · Pinnacle (ιδια λογικη με Ευρωλιγκα)."""
    try:
        import bk_value
        return bk_value.rows('ec', 'EuroCup')
    except Exception:
        return [], None


def _bcl_picks():
    """Value picks Basketball Champions League (6/10/2026): bcl_picks.py στον scanner · ΜΟΝΟ χαντικαπ · Pinnacle 197844."""
    try:
        import bk_value
        return bk_value.rows('bcl', 'BCL')
    except Exception:
        return [], None

def _nba_picks():
    """Value picks NBA (6/10/2026): nba_picks.py στον scanner · χαντικαπ & συνολα (ΚΑΤΑΓΡΑΦΗ) · Pinnacle 487."""
    try:
        import bk_value
        return bk_value.rows('nba', 'NBA')
    except Exception:
        return [], None


def render_value(league):
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#34d17a">💰 VALUE PICKS</div>'
                '<div class="co">LIVE · THE ODDS API · PINNACLE/MATCHBOOK AH</div></div></div>', unsafe_allow_html=True)
    st.caption("Μοντελο +handicap value bets · edge ≥10% · odds 1.70–2.10 · staking ⅛ Kelly + cap 20% · "
               "auto-scan (Task Scheduler) → Telegram για νεα/αλλαγες · το dashboard δειχνει το τελευταιο scan.")
    _age_note('scanner', _newest(('el_value_latest.json', 'scanned_at'), ('bcl_value_latest.json', 'scanned_at'),
                                 ('nba_value_latest.json', 'scanned_at'), ('euro_odds_latest.json', 'scanned_at'), ('value_picks_latest.json', 'scanned_at')),
              90, "ο scanner (GitHub Actions) μαλλον σταματησε")
    res = {}
    if os.path.exists(_LATEST_F):
        with open(_LATEST_F, encoding='utf-8') as fh:
            res = json.load(fh)
    picks = res.get('picks', [])
    eu_picks, eu_scan = _euro_picks()
    in_picks, in_scan = _intl_picks()
    el_picks, el_scan = _el_picks()
    ec_picks, ec_scan = [], None             # 21/10: EuroCup ΣΤΑΜΑΤΗΣΕ (ηταν _ec_picks())
    bcl_picks, bcl_scan = _bcl_picks()       # 6/10: Basketball Champions League
    nba_picks, nba_scan = _nba_picks()       # 6/10: NBA (χαντικαπ live απο 19/10)
    # ΦΙΛΤΡΟ ΣΕΝΤΡΑΣ στην εμφανιση (12/9/2026): ματς που εχει αρχισει δεν δειχνεται ΠΟΤΕ
    # ως pick, ακομα κι αν το αρχειο του scan ειναι παλιοτερο απο τη σεντρα.
    import datetime as _dt
    _now = _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M')
    def _upcoming(p):
        w = str(p.get('when') or '')[:16]
        return (not w) or (w > _now)   # UTC ISO συγκριση ως string
    picks = [p for p in picks if _upcoming(p) and p.get('rule') != 'fav714']   # 25/10: κοντα φαβορι 7-14 αφαιρεθηκαν (Στελιος)
    try:
        import calc_data                                        # 28/9: κομπιουτερακι στα εγχωρια
        for p in picks:
            p['calc'] = calc_data.dom_calc(p)
    except Exception:
        pass
    eu_picks = [p for p in eu_picks if _upcoming(p)]
    in_picks = [p for p in in_picks if _upcoming(p)]
    el_picks = [p for p in el_picks if _upcoming(p)]
    ec_picks = [p for p in ec_picks if _upcoming(p)]
    bcl_picks = [p for p in bcl_picks if _upcoming(p)]
    nba_picks = [p for p in nba_picks if _upcoming(p)]
    # 1/10 (Στελιος): ποδοσφαιρο — picks που βγηκαν και «χαθηκαν» μενουν ως τη σεντρα (⚠ δεν ισχυει πια + 🧮 με γραμμες)
    gone_fb = []
    try:
        import fb_value
        gone_fb = fb_value.core7_gone(picks) + fb_value.euro_gone(eu_picks) + fb_value.intl_gone(in_picks)
    except Exception:
        gone_fb = []
    # 28/12/2026 (Στελιος: «τα πικ συνολων πρεπει να εμφανιζονται σαν κανονικα πικς οπως και τα χαντικαπ»): LIVE σύνολα 5 ημερών εγχωρίων
    try:
        import fb_value
        tot_picks = [p for p in fb_value.totals_cards(res.get('scale', 1.0)) if _upcoming(p)]
    except Exception:
        tot_picks = []
    picks = picks + [p for p in tot_picks if not p.get('gone')]
    gone_fb = gone_fb + [p for p in tot_picks if p.get('gone')]
    eu_picks = eu_picks + in_picks + el_picks + ec_picks + bcl_picks + nba_picks      # 25/9: εθνικες (συναινεση) στην ιδια λιστα, ιδιο stake με τα ευρωπαϊκα
    if not res:
        st.info("Δεν υπαρχει ακομα scan. Τρεξε `python scan_value.py` (η το Task Scheduler) για να γεμισει.")
        if not eu_picks:
            return
    elif os.environ.get('TOA_KEY'):   # τοπικα μονο· στο cloud σκαναρει το GitHub Actions
        top = st.columns([3, 1])
        top[0].caption(f"🕒 Τελευταιο scan: **{gr_time.stamp(res.get('scanned_at')) or '—'}**  ·  ratings σεζον {res.get('ratings_season', '')}")
        if top[1].button("🔄 Scan τωρα"):
            try:
                import scan_value
                scan_value.scan(notify_tg=False)
                st.rerun()
            except Exception as e:
                st.error(f"Σφαλμα scan: {e}")
    elif res:
        st.caption(f"🕒 Τελευταιο scan: **{gr_time.stamp(res.get('scanned_at')) or '—'}**  ·  ratings σεζον {res.get('ratings_season', '')} "
                   "· auto-scan καθε 30' (GitHub Actions)")
    if not picks and not eu_picks and not gone_fb:
        st.info("Καμια value pick στο τελευταιο scan (αναμενομενο προεποχικα / χαμηλη ρευστοτητα Betfair).")
        return
    if picks:
        gr, sc, cap = res.get('gross', 0), res.get('scale', 1), res.get('cap', 0.2)
        m1, m2, m3 = st.columns(3)
        m1.metric("Picks", len(picks) + len(eu_picks))
        m2.metric("Συνολικη εκθεση", f"{min(gr, cap)*100:.0f}%", help="⅛ Kelly στα εγχωρια, μετα το cap 20% · τα ευρωπαϊκα (EU beta) μενουν εκτος, stake ~¼ μοναδας")
        m3.metric("Καλυτερο edge", f"{max(p['edge'] for p in picks)*100:.0f}%")
        if res.get('n_new') or res.get('n_changed'):
            st.caption(f"τελευταιο scan: {res.get('n_new', 0)} νεα · {res.get('n_changed', 0)} με αλλαγη odds")
        if sc < 1.0:
            st.caption(f"⚙ Συνολικη εκθεση {gr*100:.0f}% > cap {cap*100:.0f}% → μειωση ολων ×{sc:.2f}.")
    # ---- φιλτρο ανα πρωταθλημα (default: ολα μαζι) ----
    combined = picks + eu_picks + gone_fb
    order = list(build_data.LEAGUE_FOTMOB) + ['ChampionsLeague', 'EuropaLeague', 'ConferenceLeague', 'Euroleague', 'EuroCup', 'NL A', 'NL B', 'NL C', 'NL D', 'AFCONQ']
    lgs_present = sorted({p['lg'] for p in combined}, key=lambda x: order.index(x) if x in order else 99)
    sel_lg = st.selectbox("Πρωταθλημα", ['Όλα'] + lgs_present,
                          format_func=lambda x: 'Όλα τα πρωταθληματα' if x == 'Όλα' else value_view.LEAGUE_LABELS.get(x, x),
                          key='vp_league')
    shown = combined if sel_lg == 'Όλα' else [p for p in combined if p['lg'] == sel_lg]
    _h_vp = min(len(shown) * 150 + 140, 4000)
    # 12/10/2026 (Στελιος «το "το έπαιξα" σε ολες τις συσκευες»): με GH_TOKEN στα secrets → component που στελνει το πατημα στον server
    # (played_store → played_picks.json στο repo)· χωρις token → οπως πριν (μνημη του browser).
    import played_store, time as _time
    _vp_msg = st.empty()                       # 13/10: μηνυματα ΠΑΝΩ απο τη λιστα (πριν εβγαιναν κατω απο ολα τα picks)
    if played_store.enabled() and not st.session_state.get('vp_sync_off'):
        _vp_comp = st.components.v1.declare_component('vp_cards', path=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vp_component'))
        if 'vp_played' not in st.session_state or _time.time() - st.session_state.get('vp_played_t', 0) > 60:
            _d = played_store.load()
            if _d is not None:
                st.session_state.vp_played = _d; st.session_state.vp_played_t = _time.time()
            elif played_store.LAST_ERR:
                _vp_msg.error('⚠ «το έπαιξα»: δεν διαβάζεται το GitHub — ' + played_store.LAST_ERR)
        # 13/10: το πατημα επεξεργαζεται ΠΡΙΝ ξανασχεδιαστει η λιστα (η τιμη του component υπαρχει ηδη στο session_state) —
        # αλλιως η λιστα εβγαινε πρωτα με την παλια κατασταση και το «το έπαιξα» ξεπρασινιζε (ηθελε 2 πατηματα)
        _ev = st.session_state.get('vp_cards')
        if isinstance(_ev, dict) and _ev.get('n') and _ev.get('n') != st.session_state.get('vp_last_n'):
            st.session_state.vp_last_n = _ev['n']
            _new = played_store.toggle(_ev.get('k'), bool(_ev.get('on')))
            if _new is not None:
                st.session_state.vp_played = _new; st.session_state.vp_played_t = _time.time()
            else:
                st.session_state.vp_sync_off = True; st.session_state.vp_sync_err = played_store.LAST_ERR or 'άγνωστο σφάλμα'
                st.rerun()
        _vp_comp(html=value_view.picks_html(shown), played=st.session_state.get('vp_played', {}), sync=True, height=_h_vp,
                 key='vp_cards', default=None)
    else:
        if st.session_state.get('vp_sync_off'):
            _vp_msg.error('⚠ Το «το έπαιξα» ΔΕΝ αποθηκεύεται στο GitHub (κοινό για όλες τις συσκευές). Απάντηση GitHub: '
                          + st.session_state.get('vp_sync_err', '') + ' — συνήθως φταίει το κλειδί GH_TOKEN (πρόσβαση στο repo xg-dashboard με '
                          'Contents: Read and write). Προσωρινά: αποθήκευση μόνο σε αυτή τη συσκευή.')
        st.components.v1.html(value_view.picks_html(shown), height=_h_vp, scrolling=True)
    st.caption('🧮 = κομπιουτερακι: βαλε την τιμη (και γραμμη) που βρισκεις τωρα → edge ανα μοντελο με το ΤΡΕΧΟΝ μοντελο και την ελαχιστη τιμη που κραταει το pick (εθνικες: συναινεση = ≥2 απο τα 3 μοντελα πανω απο το οριο).')
    if eu_picks:
        st.caption('🌍 **EU beta** = ευρωπαϊκα picks (UCL/UEL/UECL) · μονο ματς με πληρες FotMob xG · '
                   'κατωφλια φαβορι ≥4% / outsider ≥10% / over ≥4% · 🎯 = γραμμη −0.75 (το τυφλο ευρημα '
                   'Crown+Pinnacle) · overs = συνθεση πληρους πεναλτι (W2) · εκτος Kelly, stake ερευνητικο '
                   '· 👁 ΣΚΙΑ = UEL: δειχνεται, ΔΕΝ παιζεται (κλειστο 11/9) '
                   f'~¼ μοναδας · euro scan: {eu_scan or "—"}')
    if el_picks:
        st.caption('🏀 **Euroleague** = μοντελο v3 (χαντικαπ: v1 + ειδικοι αρχης σεζον · συνολο: v2 + παρατασεις) · '
                   'pick οταν edge ≥8% στην τιμη Pinnacle (χαντικαπ ή over/under) · stake ερευνητικο ~¼ μοναδας · '
                   f'EL scan: {el_scan or "—"}')
    if ec_picks:
        st.caption('🏀 **EuroCup** = μοντελο ec1 (αφετηρια: 0.2 × περσι + ειδικοι Eurohoops/Taking The Charge/αποδοσεις νικητη + φιλικα · '
                   'φετινα εγχωρια απο τον 1ο αγωνα) · ΜΟΝΟ χαντικαπ, edge ≥8% στην τιμη Pinnacle · stake ερευνητικο ~¼ μοναδας · '
                   f'EC scan: {ec_scan or "—"}')
    if in_picks:
        st.caption('🌐 **ΕΘΝ.** = εθνικες (Nations League) · κανονικο pick οταν συμφωνουν **≥2 απο τα 3 μοντελα** (Μ1 H+αξια / Μ2 Αγκυρα / Μ3 Αγκυρα+αξια) '
                   'σε handicap ή over (over μονο σε κοντινα ματς / νοκ-αουτ) · edge = το μικροτερο απο τα μοντελα που συμφωνουν · '
                   'μπαινει με την πρωτη εμφανιση μεσα στις 72 ωρες· αν εμφανιστει στις 2 τελευταιες ωρες φαινεται η σημειωση · stake ~¼ μοναδας · '
                   f'υπολογισμος {gr_time.stamp(in_scan) or "—"}')

def _bk_warn(proj):
    """1/12/2026: ο scanner μπασκετ πιανει γραμμες μονο 48ω πριν το τζαμπολ → χωρις ματς μεσα σε 48ω η «παλια» αγορα
    ειναι φυσιολογικη (οχι ⚠). Με ματς μεσα σε 48ω: ⚠ απο τα 90′."""
    now = datetime.datetime.now(datetime.timezone.utc)
    for g in (proj or {}).get('games', []):
        try:
            t = datetime.datetime.fromisoformat(str(g.get('utc')).replace('Z', '+00:00'))
        except Exception:
            continue
        if not g.get('played') and now - datetime.timedelta(hours=3) < t < now + datetime.timedelta(hours=48):
            return 90
    return 10 ** 9


def _age_note(label, ts, warn_min, hint=''):
    """21/10/2026 (Στελιος, ομαδα Β): «🕒 label: Τετ 21/10 13:32 (πριν 12′)» σε καθε σελιδα· ⚠ κιτρινο αν ειναι παλιο."""
    if not ts:
        return
    try:
        mins = (datetime.datetime.now(datetime.timezone.utc) - gr_time.athens(ts)).total_seconds() / 60
    except Exception:
        return
    ago = f"{max(mins, 0):.0f}′" if mins < 90 else (f"{mins / 60:.1f} ωρες" if mins < 48 * 60 else f"{mins / 1440:.0f} μερες")
    txt = f"🕒 {label}: **{gr_time.stamp(ts)}** (πριν {ago})"
    if mins > warn_min:
        st.warning(txt + " — ⚠ παλια δεδομενα" + (f" · {hint}" if hint else '') + f" · {self_update.note()}")
    else:
        st.caption(txt + (f" · 🔄 {self_update.note()}" if self_update.active() else ''))


def _newest(*pairs):
    """Πιο προσφατη χρονοσφραγιδα απο (αρχειο, πεδιο) — json: το πεδιο στη ριζα· jsonl: η τελευταια γραμμη."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    best = None
    for f, k in pairs:
        try:
            fp = os.path.join(root, f)
            if f.endswith('.jsonl'):
                with open(fp, 'rb') as fh:
                    fh.seek(max(0, os.path.getsize(fp) - 8000))
                    v = json.loads(fh.read().decode('utf-8', 'ignore').strip().splitlines()[-1]).get(k)
            else:
                with open(fp, encoding='utf-8') as fh:
                    v = json.load(fh).get(k)
            if v and (best is None or gr_time.athens(v) > gr_time.athens(best)):
                best = v
        except Exception:
            pass
    return best


def _stamp(*files):
    """26/9/2026: κλειδι cache = ωρα τελευταιας αλλαγης των αρχειων (και του κωδικα) → νεα picks/κωδικας φαινονται ΑΜΕΣΩΣ, οχι μετα απο 15′."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = []
    for f in files:
        try:
            out.append(os.path.getmtime(os.path.join(root, f)))
        except OSError:
            out.append(0)
    return tuple(out)


@st.cache_data(max_entries=2, ttl=15 * 60)
def _ledger_data(stamp_key=None):
    import ledger_view
    return ledger_view.prepare(build_data.CURRENT_SEASON)

def _ledger_all():
    """Pick History (settled, pending) — κοινο για Pick History και My Bets (3/12)."""
    return _ledger_data(_stamp('clv_ledger.jsonl', 'clv_bets.jsonl', 'core7_totals_picks.json', 'intl_picks_ledger.jsonl', 'intl_closing.jsonl',
                                               'euro_picks_ledger.jsonl', 'el_clv_bets.jsonl', 'el_projections.json', 'el_odds_hist.jsonl', 'ec_clv_bets.jsonl', 'ec_projections.json', 'ec_odds_hist.jsonl', 'bcl_clv_bets.jsonl', 'bcl_projections.json', 'bcl_odds_hist.jsonl', 'nba_clv_bets.jsonl', 'nba_projections.json', 'nba_odds_hist.jsonl',
                                               'dashboard/ledger_view.py'))


def render_ledger(league):
    import ledger_view
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#f3c74b">📒 PICK HISTORY</div>'
                '<div class="co">ΟΛΑ ΤΑ PICKS ΤΟΥ SCANNER · CLV vs ΚΛΕΙΣΙΜΟ · ΚΡΙΣΗ ΜΕ ΤΕΛΙΚΑ xG</div></div></div>',
                unsafe_allow_html=True)
    st.caption("Τιμη = Pinnacle/Matchbook τη στιγμη του alert · Κλεισιμο = τελευταια καταγραφη πριν τη σεντρα · "
               "CLV+ = νικησαμε το κλεισιμο · **xG value** = ποσο καλυτερη ηταν η τιμη μας απο τη «δικαιη» "
               "με βαση τα ΤΕΛΙΚΑ xG του ματς (κριση της διαδικασιας, οχι του σκορ). "
               "**🌐 Εθνικες**: τα picks ΣΥΝΑΙΝΕΣΗΣ (τιμη πρωτης εμφανισης, Odds API) — κλεισιμο απο την τελευταια καταγραφη πριν τη σεντρα· "
               "≈ = η γραμμη εκλεισε αλλου και το κλεισιμο μεταφραστηκε στη δικη μας γραμμη. "
               "**🇪🇺 Ευρωπαϊκα** (UCL/UEL/UECL) με τον ιδιο κανονα· το UEL ειναι σκια (δεν παιζεται). "
               "**🏀 Ευρωλιγκα**: picks του μοντελου v4 (Pinnacle) — χωρις xG· αλλες γραμμες του ιδιου pick (π.χ. +8.5 → +9.5) φαινονται μονο ως «μετα». "
               "Σε ολα: ενα pick ανα ματς & πλευρα, η πρωτη φορα που ηταν ενεργο ≤72ω πριν τη σεντρα.")
    _age_note('τελευταιο νεο pick', _newest(('clv_bets.jsonl', 'seen'), ('euro_picks_ledger.jsonl', 'seen'), ('intl_picks_ledger.jsonl', 'seen')), 10 ** 9)
    try:
        settled, pending = _ledger_all()
    except Exception as e:
        st.error(f"Σφαλμα φορτωσης: {e}")
        return
    if not settled and not pending:
        st.info("Δεν υπαρχουν ακομα καταγεγραμμενα picks — γεμιζει αυτοματα με τα alerts του scanner (απο 29/8/2026).")
        return
    import ledger_view as lv
    import copy, datetime as _dt
    # 13/10/2026 (Στελιος): ΦΙΛΤΡΑ + τα συνολα ακολουθουν τα φιλτρα + «το έπαιξα» + πινακας ανα ομαδα + CSV
    settled, pending = copy.deepcopy(settled), copy.deepcopy(pending)
    _pl = st.session_state.get('vp_played')
    import time as _time
    if _pl is None or _time.time() - st.session_state.get('vp_played_t', 0) > 60:   # 5/11: και οσα πατηθηκαν απο αλλη συσκευη
        _old = _pl
        try:
            import played_store
            _pl = played_store.load() if played_store.enabled() else {}
        except Exception:
            _pl = None
        if _pl is None:            # σφαλμα GitHub → κραταω οσα ειχα
            _pl = _old
        else:
            st.session_state.vp_played_t = _time.time()
        st.session_state.vp_played = _pl or {}
    lv.enrich(settled, _pl); lv.enrich(pending, _pl)
    allr = settled + pending
    _uniq = lambda k: sorted({r.get(k) for r in allr if r.get(k)})
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        f_lg = c1.multiselect("Πρωτάθλημα", _uniq('lg'), key='led_lg2', placeholder='Όλα')
        f_mk = c2.multiselect("Αγορά", _uniq('_mkt'), key='led_mk', placeholder='Όλες')
        f_sd = c3.multiselect("Πλευρά", _uniq('_side'), key='led_sd', placeholder='Όλες')
        c4, c5, c6 = st.columns(3)
        f_st = c4.radio("Κατάσταση", ['Μόνο κανονικά', 'Μόνο καταγραφές/σκιές', 'Όλα'], key='led_st', horizontal=False,
                        help="Κανονικά = όσα παίζονται (Telegram / ✅ ΠΑΙΖΕΤΑΙ). Καταγραφές = αγωνιστική <15, τελευταίο 2ωρο, κανόνας κόντρα ≥1.5, σκιές UEL, NBA κ.λπ.")
        f_ru = c5.multiselect("Κανόνας", _uniq('_rule'), key='led_ru', placeholder='Όλοι')
        f_pe = c6.selectbox("Περίοδος", ['Όλη η σεζόν', 'Τελευταίες 7 μέρες', 'Τελευταίες 30 μέρες', 'Από–έως'], key='led_pe')
        d_from = d_to = None
        if f_pe == 'Από–έως':
            dd = c6.date_input("Από – έως", value=(gr_time.today() - _dt.timedelta(days=30), gr_time.today()), key='led_dr')
            if isinstance(dd, (list, tuple)) and len(dd) == 2:
                d_from, d_to = dd
        c7, c8, c9 = st.columns(3)
        f_eb = c7.multiselect("Ζώνη edge", [b[2] for b in lv.EDGE_BANDS], key='led_eb', placeholder='Όλες')
        f_hb = c8.multiselect("Ώρα εισόδου (πριν το ματς)", [b[2] for b in lv.HRS_BANDS], key='led_hb', placeholder='Όλες')
        f_me = c9.checkbox("Μόνο όσα έπαιξα (✅ το έπαιξα)", key='led_me')
    today = gr_time.today()   # 21/10: σημερα = ημερα Ελλαδας
    def _keep(r):
        if f_lg and r.get('lg') not in f_lg: return False
        if f_mk and r.get('_mkt') not in f_mk: return False
        if f_sd and r.get('_side') not in f_sd: return False
        if f_ru and r.get('_rule') not in f_ru: return False
        if f_eb and r.get('_eband') not in f_eb: return False
        if f_hb and r.get('_hband') not in f_hb: return False
        if f_me and not r.get('_played'): return False
        if f_st == 'Μόνο κανονικά' and r.get('_status') != 'Κανονικό': return False
        if f_st == 'Μόνο καταγραφές/σκιές' and r.get('_status') == 'Κανονικό': return False
        try:
            d = _dt.date.fromisoformat(r.get('_date') or '')
        except Exception:
            d = None
        if f_pe == 'Τελευταίες 7 μέρες' and (d is None or d < today - _dt.timedelta(days=7)): return False
        if f_pe == 'Τελευταίες 30 μέρες' and (d is None or d < today - _dt.timedelta(days=30)): return False
        if f_pe == 'Από–έως' and d_from and (d is None or d < d_from or d > d_to): return False
        return True
    settled = [r for r in settled if _keep(r)]
    pending = [r for r in pending if _keep(r)]
    s = lv.summary2(settled)
    m = st.columns(6)
    m[0].metric("Settled picks", s['n'], help=f"+{len(pending)} εκκρεμη (με τα ιδια φιλτρα)")
    m[1].metric("Μοναδες", f"{s['units']:+.2f}", f"{s['roi']*100:+.1f}% ROI" if s['n'] else None)
    m[2].metric("ROI στο κλεισιμο", f"{s['roi_close']*100:+.1f}%" if s['roi_close'] is not None else "—",
                help="Τα ΙΔΙΑ picks αν τα επαιζες στην τιμη κλεισιματος αντι για την τιμη του alert")
    m[3].metric("Μεσο CLV", f"{s['clv']*100:+.1f}%" if s['clv'] is not None else "—",
                help="+ = παιρνουμε καλυτερη τιμη απο το κλεισιμο (ιδια γραμμη)")
    m[4].metric("Νικες vs κλεισιμο", f"{s['beat']}/{s['nclv']}" if s['nclv'] else "—")
    m[5].metric("Μεσο xG value", f"{s['xgv']*100:+.1f}%" if s['xgv'] is not None else "—",
                help="+ = οι τιμες μας ηταν καλυτερες απο το «δικαιο» των τελικων xG (μονο ποδοσφαιρο)")
    fig = lv.cum_fig(settled)
    if fig is not None and len(settled) >= 3:
        st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})
    if settled:
        _dims = {'Πρωτάθλημα': 'lg', 'Αγορά': '_mkt', 'Πλευρά': '_side', 'Κανόνας': '_rule', 'Ζώνη edge': '_eband',
                 'Ώρα εισόδου': '_hband', 'Μήνας': '_month', 'Κατάσταση': '_status'}
        bc1, bc2 = st.columns([1, 3])
        _dim = bc1.selectbox("Ανάλυση ανά", list(_dims), key='led_dim')
        bc2.caption("Κάθε γραμμή = ομάδα picks με τα παραπάνω φίλτρα. «ROI στο κλείσιμο» = τα ίδια picks στην τιμή κλεισίματος.")
        import pandas as _pd
        st.dataframe(_pd.DataFrame(lv.breakdown(settled, _dims[_dim])), hide_index=True, use_container_width=True)
    _ex = lv.export_rows(settled + pending)
    if _ex:
        import pandas as _pd
        st.download_button("⬇ Λήψη (CSV για Excel)", _pd.DataFrame(_ex).to_csv(index=False).encode('utf-8-sig'),
                           file_name=f"pick_history_{today.isoformat()}.csv", mime='text/csv', key='led_csv')
    st.components.v1.html(lv.table_html(settled, pending),
                          height=min((len(settled) + len(pending)) * 52 + 60, 5000), scrolling=True)

@st.cache_data(max_entries=2, ttl=15 * 60)
def _moves_hist(stamp_key=None):
    import moves_view
    return moves_view.load_history()

@st.cache_data(max_entries=2, ttl=6 * 3600, show_spinner="Φορτωνω τις παλιες τιμες...")
def _tm_all(key=None):
    import team_market as tm
    return tm.load_all()

def _team_market_section(league):
    """📜 Ιστορικο τιμων ομαδας: τα προηγουμενα ματς μιας ομαδας με πρωτη τιμη → κλεισιμο (χαντικαπ, νικη, συνολο)."""
    import team_market as tm
    with st.expander("📜 Ιστορικο τιμων ομαδας — προηγουμενα ματς, πρωτη τιμη → κλεισιμο", expanded=False):
        D = _tm_all(_mt('market_hist.csv', 'odds_history.jsonl', 'data_*_2627.json'))
        c1, c2, c3, c4 = st.columns([1.2, 1.6, 1.2, 1])
        lgs = tm.LEAGUES
        lg = c1.selectbox("Πρωταθλημα", lgs, index=lgs.index(league) if league in lgs else 0,
                          format_func=lambda x: LEAGUE_LABELS.get(x, x), key='tm_lg')
        ids, nm = tm.teams(D, lg)
        if not ids:
            st.info('Δεν υπαρχουν τιμες για αυτο το πρωταθλημα.')
            return
        tid = c2.selectbox("Ομαδα", ids, format_func=lambda t: nm.get(t, t), key=f'tm_team_{lg}')
        per = c3.selectbox("Διαστημα", list(tm.PERIODS), index=2, format_func=tm.PERIOD_LBL.get, key='tm_per')
        ven = c4.selectbox("Εδρα", ['all', 'home', 'away'], format_func={'all': 'Ολα', 'home': 'Εντος', 'away': 'Εκτος'}.get, key='tm_ven')
        T = tm.team_rows(D, lg, tid, tm.PERIODS[per], ven)
        st.caption("Χαντικαπ και πιθανοτητα νικης απο τη μερια της ομαδας (αρνητικο χαντικαπ = φαβορι). "
                   "**Πρωτη τιμη:** φετος η πρωτη καταγραφη του scanner (Pinnacle, απο 28/8/2026)· παλιες σεζον η πρωιμη τιμη του football-data (~1-3 μερες πριν, Pinnacle). "
                   "**Κλεισιμο:** φετος η τελευταια καταγραφη πριν τη σεντρα· παλιες σεζον το κλεισιμο Pinnacle. "
                   "Πρασινο = η αγορα κινηθηκε ΥΠΕΡ της ομαδας (πιο αρνητικο χαντικαπ / μεγαλυτερη πιθανοτητα νικης), κοκκινο = ΚΑΤΑ. "
                   "Στο συνολο: παλιες σεζον μονο γραμμη 2.5· φετος η κυρια γραμμη. Μονο πρωταθλημα CORE7.")
        st.components.v1.html(tm.cards_html(nm.get(tid), tm.summary(T)), height=150, scrolling=True)
        if len(T):
            st.plotly_chart(tm.trend_fig(T, nm.get(tid)), use_container_width=True, config={'displayModeBar': False})
            st.components.v1.html(tm.table_html(T), height=min(tm.table_height(T), 900), scrolling=True)

def render_moves(league):
    import moves_view as mv
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">📡 MARKET WATCH</div>'
                '<div class="co">ΚΙΝΗΣΕΙΣ ΑΓΟΡΑΣ · PINNACLE/MATCHBOOK · ΕΠΕΡΧΟΜΕΝΑ ΜΑΤΣ</div></div></div>',
                unsafe_allow_html=True)
    st.caption("Απο τις καταγραφες του scanner (καθε 30′ σε μερα αγωνων, 2h τις τελευταιες 3 μερες, 1×/μερα νωριτερα). "
               "↓ = η αποδοση επεσε (πηρε χρημα). Το βαθος ιστοριας μεγαλωνει μερα με τη μερα — η συλλογη ξεκινησε 28/8/2026. "
               "**Εθνικες (NL A-D)** εμφανιζονται οσο υπαρχει διεθνες παραθυρο — Odds API: Pinnacle, αλλιως Bovada (γκανιοτα «σαν Pinnacle»), 1Χ2 Betfair οπου λειπει. "
               "**Ευρωπαϊκα (Champions / Europa / Conference League)** απο 10/10 — Pinnacle, απο τον ευρωπαϊκο scanner. "
               "**NBA** απο 22/10 — Pinnacle (νικητης, χαντικαπ, συνολο ποντων), καθε κυκλο του scanner.")
    H = _moves_hist(_stamp('odds_history.jsonl', 'intl_odds_hist.jsonl', 'euro_odds_hist.jsonl', 'euro_projections.json', 'nba_odds_hist.jsonl', 'nba_projections.json', 'dashboard/moves_view.py'))
    # 5/11 (Στελιος: Thun 2.3 ενω ηταν 2.00): με ματς μεσα σε 24 ωρες η ⚠ βγαινει απο τα 90′, αλλιως απο τις 6 ωρες
    _now = datetime.datetime.now(datetime.timezone.utc)
    _warn = 90 if any(ko - _now < datetime.timedelta(hours=24) for _, _, ko in mv.upcoming(H)) else 6 * 60
    _age_note('τελευταια καταγραφη τιμων', _newest(('odds_history.jsonl', 't'), ('euro_odds_hist.jsonl', 't'), ('nba_odds_hist.jsonl', 't')), _warn,
              "χωρις ματς τις επομενες μερες ειναι φυσιολογικο· αλλιως ο scanner μαλλον σταματησε")
    if not H:
        st.info("Δεν υπαρχουν καταγραφες ακομα.")
        return
    # ---- 1. Biggest Movers (ολες οι λιγκες, επομενες μερες) ----
    st.markdown("#### 🔥 Biggest Movers — τελευταιες 48 ωρες")
    rows = mv.movers_rows(H, hours=48, top=12)
    if rows:
        st.components.v1.html(mv.movers_html(rows), height=min(len(rows) * 52 + 50, 900), scrolling=True)
    else:
        st.caption("Καμια αξιολογη κινηση ακομα (χρειαζονται ≥2 καταγραφες ανα ματς).")
    # ---- 1β. Αλλαγες ΑΣΙΑΤΙΚΗΣ γραμμης (ολη η ιστορια, οχι μονο 48h) ----
    lc = mv.line_change_rows(H)
    if lc:
        st.markdown("#### 🔀 Αλλαγες γραμμης (ασιατικο) — απο την πρωτη καταγραφη")
        st.caption("Σκαλια της γραμμης του γηπεδουχου, με το ποτε εγινε το τελευταιο. "
                   "Πορτοκαλι = συνολικη μετατοπιση ≥ μισο γκολ.")
        st.components.v1.html(mv.line_change_html(lc), height=min(len(lc) * 48 + 50, 620), scrolling=True)
    # ---- 2. Ανα πρωταθλημα ----
    st.markdown("#### Ολα τα επερχομενα ανα πρωταθλημα")
    _up = {d['meta']['lg'] for _, d, _ in mv.upcoming(H)}
    _EU_ORD = {'Champions League': 80, 'Europa League': 81, 'Conference League': 82, 'NBA': 85}
    lgs = sorted({d['meta']['lg'] for d in H.values() if d['meta'].get('lg') and (not (d['meta'].get('intl') or d['meta'].get('euro') or d['meta'].get('nba')) or d['meta']['lg'] in _up)},
                 key=lambda x: (list(build_data.LEAGUE_FOTMOB).index(x) if x in build_data.LEAGUE_FOTMOB else
                                _EU_ORD.get(x, 90 if str(x).startswith('NL') else 99), str(x)))
    # 26/9: προεπιλογη = λιγκα που εχει επερχομενα ματς με κινηση (στη διακοπη π.χ. οι εθνικες), αλλιως το διαγραμμα «εξαφανιζοταν»
    _chart_lgs = {d['meta']['lg'] for _, d, _ in mv.upcoming(H) if len(d['snaps']) >= 2}
    _def = league if (league in lgs and league in _chart_lgs) else next((x for x in lgs if x in _chart_lgs), league)
    sel_lg = st.selectbox("Πρωταθλημα", lgs,
                          index=lgs.index(_def) if _def in lgs else 0, key='mw_lg')
    st.components.v1.html(mv.league_html(H, sel_lg), height=560, scrolling=True)
    # ---- 2β. Ιστορικο τιμων ομαδας (12/12/2026, Στελιος): προηγουμενα ματς με πρωτη τιμη → κλεισιμο ----
    _team_market_section(league)
    # ---- 3. Διαγραμμα ματς ----
    ups = [(k, d, ko) for k, d, ko in mv.upcoming(H) if d['meta']['lg'] == sel_lg and len(d['snaps']) >= 2]
    if not ups:
        st.markdown("#### Διαγραμμα κινησης")
        st.caption(f"Κανενα επερχομενο ματς του {sel_lg} με ≥2 καταγραφες τιμων ακομα (8 μερες μπροστα) — "
                   f"διαλεξε αλλο πρωταθλημα" + (f": {', '.join(sorted(_chart_lgs))}." if _chart_lgs else "."))
        return
    st.markdown("#### Διαγραμμα κινησης")
    names = {k: f"{d['meta']['home']} – {d['meta']['away']} ({mv._kofmt(ko)})" for k, d, ko in ups}
    sel_m = st.selectbox("Ματς", [k for k, _, _ in ups], format_func=lambda k: names[k], key='mw_match')
    D = {k: d for k, d, _ in ups}[sel_m]
    st.components.v1.html(mv.outcome_cards_html(D), height=130)
    c1, c2 = st.columns([2, 2])
    with c1:
        mode = st.radio("Προβολη", ['ΑΠΟΔΟΣΕΙΣ', '% ΜΕΤΑΒΟΛΗ', 'IMPLIED %'], horizontal=True, key='mw_mode')
    with c2:
        rng = st.radio("Παραθυρο", ['6H', '12H', '24H', '48H', 'ΟΛΑ'], index=4, horizontal=True, key='mw_rng')
    hrs = {'6H': 6, '12H': 12, '24H': 24, '48H': 48, 'ΟΛΑ': None}[rng]
    _ou = mv.has_ou(D)                       # 10/10: συνολα γκολ (ευρωπαϊκα)
    _nba = bool(D['meta'].get('nba'))           # 22/10: NBA — νικητης χωρις ισοπαλια, συνολο ποντων
    tabs = st.tabs(["Νικητης" if _nba else "1Χ2", "Χαντικαπ" if _nba else "Ασιατικο χαντικαπ"] + ([f"{mv.ou_label(D)} (συνολα)"] if _ou else []) + ["Ιστορικο αλλαγων"])
    with tabs[0]:
        st.plotly_chart(mv.match_fig(D, '1x2', mode, hrs), use_container_width=True, config={'displayModeBar': False})
    with tabs[1]:
        st.components.v1.html(mv.ah_cards_html(D), height=175)
        st.plotly_chart(mv.match_fig(D, 'ah', mode, hrs), use_container_width=True, config={'displayModeBar': False})
    if _ou:
        with tabs[2]:
            st.components.v1.html(mv.ou_cards_html(D), height=175)
            st.plotly_chart(mv.match_fig(D, 'ou', mode, hrs), use_container_width=True, config={'displayModeBar': False})
    with tabs[-1]:
        st.components.v1.html(mv.history_html(D), height=min(len(D['snaps']) * 38 + 90, 700), scrolling=True)

@st.cache_data(ttl=6 * 3600)
def _lab():
    import lineup_view
    return lineup_view.load_lab()

@st.cache_data(ttl=6 * 3600)
def _formula():
    import lineup_view
    return lineup_view.load_formula()

@st.cache_data(ttl=300)
def _official(fid):
    import lineup_view
    return lineup_view.fetch_official_xi(fid)

import streamlit.components.v1 as _components
_lineup_pitch = _components.declare_component(
    "lineup_pitch", path=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pitch_component'))

def render_lineup(league):
    import lineup_view as lv
    import build_data as bd
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#b17af3">🧪 LINEUP LAB</div>'
                '<div class="co">PROJECTED LINEUPS → ΔΙΟΡΘΩΜΕΝΑ PROJECTIONS · ΠΡΙΝ ΤΟ ΔΕΙ Η ΑΓΟΡΑ</div></div></div>',
                unsafe_allow_html=True)
    st.caption("Διαλεξε ματς → η σελιδα ξεκινα απο τη ΣΥΝΗΘΙΣΜΕΝΗ 11αδα · φορτωσε την ΠΡΟΒΛΕΠΟΜΕΝΗ (ειδικοι) ή την ΕΠΙΣΗΜΗ, ή πειραξε μονος σου. "
               "ΝΕΑ ΦΟΡΜΟΥΛΑ (21/10, ερευνα 9.5k ματς, LOSO 4/4): χαντικαπ = αξια + εμπιστοσυνη προπονητη (ποσα λεπτα παιζει οταν ειναι διαθεσιμος) · "
               "συνολα = εμπιστοσυνη επιθεσης/αμυνας + xGI. Οι αλλαγες μπαινουν κατευθειαν στις τιμες (πινακας σεναριων).")
    try:
        lab = _lab()
    except Exception as e:
        st.error(f"Δεν φορτωθηκε η βαση παικτων: {e}")
        return
    try:
        F = _formula()
    except Exception:
        F = None
    fx = [m for m in proj if m['league'] == league and m.get('projectable')]
    if not fx:
        st.info("Δεν υπαρχουν επερχομενα ματς με projection εδω.")
        return
    names = {i: f"{m['home']} – {m['away']} (GW{m['gw']} · {gr_time.stamp(m['utc'])})" for i, m in enumerate(fx)}
    sel = st.selectbox("Ματς", list(names), format_func=lambda i: names[i], key=f'll_m_{league}')
    m = fx[sel]
    th = lv.team_of(lab, m['home_id']); ta = lv.team_of(lab, m['away_id'])
    if not th or not ta or th.get('base') is None or ta.get('base') is None:
        st.warning("Λειπει η βαση παικτων για καποια απο τις ομαδες.")
        return
    base_key = f"{m['home_id']}_{m['away_id']}"
    saved = lv.load_scenarios().get(base_key) or {}
    sv_h, sv_a = saved.get('home'), saved.get('away')
    keep = st.session_state.pop(f'll_keep_{base_key}', {})
    prj = lv.load_projected(m['home_id'], m['away_id'], m.get('utc'))
    if F and F['teams'].get(str(m['home_id'])) and F['teams'].get(str(m['away_id'])):
        # ---- 21/10/2026 ΝΕΟ LAYOUT: λιστα + ετικετα «ΒΛΕΠΕΙΣ ΤΩΡΑ» + κουμπια ενος κλικ (Στελιος «περνα το νεο layout») ----
        U_h = [int(p) for p in F['teams'][str(m['home_id'])]['usual']]; U_a = [int(p) for p in F['teams'][str(m['away_id'])]['usual']]
        try:
            _ko = datetime.datetime.fromisoformat(str(m['utc']).replace('Z', '+00:00'))
            if _ko.tzinfo is None: _ko = _ko.replace(tzinfo=datetime.timezone.utc)
            _kom = (_ko - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 60
        except Exception:
            _kom = 9999
        off = _official(m['fid']) if (m.get('fid') and -120 <= _kom <= 150) else None
        if off and not (off.get('home') and off.get('away')): off = None
        kx, ks = f'll_xi_{base_key}', f'll_src_{base_key}'
        def _set(kind, h, a_, title, detail):
            st.session_state[kx] = {'home': [int(i) for i in h], 'away': [int(i) for i in a_]}
            st.session_state[ks] = dict(kind=kind, title=title, detail=detail, base=title, n=0)
        def _usual_args():
            return ('usual', U_h, U_a, 'ΣΥΝΗΘΙΣΜΕΝΗ 11αδα',
                    'οι 11 με τα περισσοτερα λεπτα στα 10 τελευταια ματς πρωταθληματος (= το μοντελο χωρις διορθωση)')
        def _pred_args():
            return ('pred', prj['home'], prj['away'], 'ΠΡΟΒΛΕΠΟΜΕΝΗ των ειδικων',
                    f"{prj.get('src') or 'predicted11'} · ενημερωση {lv.gr_time(prj.get('ts'))} ωρα Ελλαδας")
        def _off_args():
            return ('off', off['home'], off['away'], 'ΕΠΙΣΗΜΗ 11αδα', 'ανακοινωθηκε (FotMob) — αυτη θα παιξει')
        def _mine_args():
            return ('mine', sv_h['xi'] if sv_h else U_h, sv_a['xi'] if sv_a else U_a, 'ΤΟ ΔΙΚΟ ΣΟΥ σεναριο',
                    f"αποθηκευμενο {lv.gr_time((sv_h or sv_a or {}).get('saved'))}")
        if kx not in st.session_state:          # αρχη: ΕΠΙΣΗΜΗ αν βγηκε · αλλιως το δικο σου (αν υπαρχει) · αλλιως η συνηθισμενη
            if off: _set(*_off_args())
            elif sv_h or sv_a: _set(*_mine_args())
            else: _set(*_usual_args())
        bc = st.columns(4)
        if bc[0].button('📊 Συνηθισμενη', key=f'llb_u_{base_key}', use_container_width=True):
            _set(*_usual_args()); st.rerun()
        if bc[1].button('🔮 Προβλεπομενη', key=f'llb_p_{base_key}', use_container_width=True,
                        disabled=not (prj and prj.get('home') and prj.get('away')),
                        help='Οι προβλεπομενες 11αδες των ειδικων (predicted11 / ligainsider / fantasy-coach) — κατεβαινουν καθε πρωι'):
            _set(*_pred_args()); st.rerun()
        if bc[2].button('⚡ Επισημη', key=f'llb_o_{base_key}', use_container_width=True, disabled=off is None,
                        help='Βγαινει ~60′ πριν τη σεντρα (FotMob)'):
            _set(*_off_args()); st.rerun()
        if bc[3].button('💾 Το δικο μου', key=f'llb_m_{base_key}', use_container_width=True, disabled=not (sv_h or sv_a)):
            _set(*_mine_args()); st.rerun()
        av = ['📊 συνηθισμενη: παντα']
        av.append(f"🔮 προβλεπομενη: {lv.gr_time(prj.get('ts'))}" if prj and prj.get('home')
                  else '🔮 προβλεπομενη: δεν υπαρχει ακομα (EPL/LaLiga/SerieA/Ligue1, καθε πρωι)')
        av.append('⚡ επισημη: ΒΓΗΚΕ' if off else f"⚡ επισημη: οχι ακομα (βγαινει ~60′ πριν τη σεντρα, {lv.gr_time(m['utc'])})")
        st.caption(' · '.join(av) + (f" · [FotMob](https://www.fotmob.com/match/{m['fid']})" if m.get('fid') else ''))
        cur = st.session_state[kx]; src = st.session_state[ks]
        SQh = lv.squad(F, th, m['home_id'], (off or {}).get('names')); SQa = lv.squad(F, ta, m['away_id'], (off or {}).get('names'))
        if src.get('n'):
            st.markdown(lv.banner_html('edit', f"{src['base']} + {src['n']} δικ{'ες σου αλλαγες' if src['n'] > 1 else 'η σου αλλαγη'}",
                                       'πατα «💾 Αποθηκευσε» για να την κρατησεις'), unsafe_allow_html=True)
        else:
            st.markdown(lv.banner_html(src['kind'], src['title'], src['detail']), unsafe_allow_html=True)
        sel_h, sel_a = cur['home'], cur['away']
        dh_ = lv.f_delta(F, m['home_id'], sel_h); da_ = lv.f_delta(F, m['away_id'], sel_a)
        cc = st.columns(2)
        for col, side, nm, SQ, U, d_ in ((cc[0], 'home', m['home'], SQh, U_h, dh_), (cc[1], 'away', m['away'], SQa, U_a, da_)):
            with col:
                st.markdown(lv.xi_list_html(nm, cur[side], SQ, U, d_), unsafe_allow_html=True)
                _ord = lambda p, SQ=SQ: ((SQ.get(p) or {}).get('pos', 2), -((SQ.get(p) or {}).get('trust') or 0))
                ins = sorted([str(i) for i in cur[side]], key=_ord)
                def _plab(p, SQ=SQ):
                    q = SQ.get(p) or dict(nm=p, pos=2)
                    return f"{lv.POS_TXT.get(q['pos'], '')} · {q['nm']}" + (f" · {100 * q['trust']:.0f}%" if q.get('trust') else '')
                s1, s2 = st.columns(2)
                o_ = s1.selectbox('Βγαινει', ins, format_func=_plab, key=f'llo_{side}_{base_key}_{abs(hash(tuple(ins))) % 10 ** 8}')
                _po = (SQ.get(o_) or {}).get('pos', 2)                      # πρωτα οι παικτες της ΙΔΙΑΣ θεσης
                outs = sorted([p for p in SQ if p not in ins], key=lambda p, SQ=SQ: (SQ[p]['pos'] != _po,) + _ord(p))
                i_ = s2.selectbox('Μπαινει', outs, format_func=_plab, key=f'lli_{side}_{base_key}_{o_}_{abs(hash(tuple(ins))) % 10 ** 8}')
                if st.button('🔁 Κανε την αλλαγη', key=f'llsw_{side}_{base_key}', use_container_width=True) and o_ in ins and i_ and i_ not in ins:
                    cur[side] = [int(i_) if str(x) == o_ else int(x) for x in cur[side]]
                    st.session_state[kx] = cur; src['n'] = src.get('n', 0) + 1; st.session_state[ks] = src
                    st.rerun()
        sc_ = st.columns([1, 1, 3])
        if sc_[0].button('💾 Αποθηκευσε', key=f'llsave_{base_key}', use_container_width=True,
                         help='Κραταει αυτη την 11αδα ως «Το δικο μου» (14 μερες)'):
            lv.save_side(base_key, 'home', sel_h, 'λιστα'); lv.save_side(base_key, 'away', sel_a, 'λιστα')
            st.session_state[ks] = dict(kind='mine', title='ΤΟ ΔΙΚΟ ΣΟΥ σεναριο', detail='μολις αποθηκευτηκε', base='ΤΟ ΔΙΚΟ ΣΟΥ σεναριο', n=0)
            st.toast('Αποθηκευτηκε ως «Το δικο μου».'); st.rerun()
        if (sv_h or sv_a) and sc_[1].button('🗑 Σβησε το δικο μου', key=f'lldel_{base_key}', use_container_width=True):
            lv.delete_side(base_key, 'home'); lv.delete_side(base_key, 'away'); st.toast('Σβηστηκε.'); st.rerun()
        sc_[2].caption('● βασικος της συνηθισμενης · ▲ αλλαγη (δεν ειναι στη συνηθισμενη) · ✖ λειπει · εμπιστ. = ποσα λεπτα του δινει ο '
                       'προπονητης οταν ειναι διαθεσιμος · Δ = γκολ υπεροχης που κερδιζει (+) ή χανει (−) η ομαδα με αυτη την 11αδα.')
    else:
        flist = list(lv.FORMATIONS)
        fc = st.columns(2)
        with fc[0]:
            f_h = st.selectbox(f"Συστημα — {m['home']}", flist,
                               index=flist.index(sv_h['f']) if sv_h and sv_h.get('f') in flist else 0,
                               key=f"llf_h_{m['home_id']}")
        with fc[1]:
            f_a = st.selectbox(f"Συστημα — {m['away']}", flist,
                               index=flist.index(sv_a['f']) if sv_a and sv_a.get('f') in flist else 0,
                               key=f"llf_a_{m['away_id']}")
        if 'home' in keep:
            xi_h = keep['home']
        elif sv_h and sv_h.get('f') == f_h:
            xi_h = sv_h['xi']
        elif F and lv.FORMATIONS[f_h] is None and (F['teams'].get(str(m['home_id'])) or {}).get('usual'):
            xi_h = lv.fill_xi(th, [int(p) for p in F['teams'][str(m['home_id'])]['usual']])[0]      # 21/10: αρχη = η ΣΥΝΗΘΙΣΜΕΝΗ 11αδα
        else:
            xi_h = lv.default_xi(th, lv.FORMATIONS[f_h])
        if 'away' in keep:
            xi_a = keep['away']
        elif sv_a and sv_a.get('f') == f_a:
            xi_a = sv_a['xi']
        elif F and lv.FORMATIONS[f_a] is None and (F['teams'].get(str(m['away_id'])) or {}).get('usual'):
            xi_a = lv.fill_xi(ta, [int(p) for p in F['teams'][str(m['away_id'])]['usual']])[0]
        else:
            xi_a = lv.default_xi(ta, lv.FORMATIONS[f_a])
        nonce = st.session_state.get(f'll_nonce_{base_key}', 0)
        mkey = f"{base_key}_{f_h}_{f_a}_{nonce}"
        prj = lv.load_projected(m['home_id'], m['away_id'], m.get('utc'))
        pc = st.columns([2.4, 4.6])
        if pc[0].button('📋 Load projected XI', key=f'll_prj_{base_key}', disabled=prj is None,
                        help='Οι προβλεπομενες 11αδες δημοσιογραφων (predicted11) — κατεβαινουν αυτοματα καθε πρωι'):
            xh, okh = lv.fill_xi(th, prj.get('home') or [])
            xa, oka = lv.fill_xi(ta, prj.get('away') or [])
            lv.save_side(base_key, 'home', xh, f_h)
            lv.save_side(base_key, 'away', xa, f_a)
            st.session_state[f'll_nonce_{base_key}'] = nonce + 1
            st.toast(f'Projected 11αδες: ταιριασαν {okh}/11 + {oka}/11'
                     + ('' if okh == 11 and oka == 11 else ' (οι υπολοιποι απο την αναμενομενη)'))
            st.rerun()
        if prj is None:
            pc[1].caption('projected: δεν υπαρχει αποθηκευμενη προβλεψη γι αυτο το ματς '
                          '(καλυπτονται LaLiga + EPL + SerieA + Ligue1 · ανανεωση καθε πρωι ~08:00, Παρασκευη ανα 2ωρο)')
        else:
            pc[1].caption(f"projected snapshot: {gr_time.stamp(prj.get('ts'))} · πηγη {prj.get('src') or 'predicted11'} "
                          f"· πατωντας το αντικαθισταται τυχον αποθηκευμενο σεναριο")
        if SHOW_OFFICIAL_XI_BTN and m.get('fid'):
            oc = st.columns([2.4, 4.6])
            if oc[0].button('⚡ Φορτωσε ΑΝΑΚΟΙΝΩΜΕΝΕΣ ενδεκαδες', key=f'll_off_{base_key}',
                            help='Τραβαει τις επισημες 11αδες (βγαινουν ~60-75 λεπτα πριν τη σεντρα)'):
                off = lv.fetch_official_xi(m['fid'])
                if off:
                    known_h = {p['id'] for p in th['players']}; known_a = {p['id'] for p in ta['players']}
                    if 'home' in off:
                        lv.save_side(base_key, 'home', off['home'], f_h)
                    if 'away' in off:
                        lv.save_side(base_key, 'away', off['away'], f_a)
                    miss = len([i for i in off.get('home', []) if i not in known_h]) + \
                           len([i for i in off.get('away', []) if i not in known_a])
                    st.session_state[f'll_nonce_{base_key}'] = nonce + 1
                    msg = 'Φορτωθηκαν οι επισημες ενδεκαδες' + ('' if len(off) == 2 else ' (μονο της μιας ομαδας)')
                    if miss:
                        msg += f' · {miss} παικτες εκτος βασης (αγνοουνται στο Δ)'
                    st.toast(msg)
                    st.rerun()
                else:
                    st.toast('Δεν εχουν ανακοινωθει ακομα — βγαινουν ~60-75 λεπτα πριν τη σεντρα.')
            oc[1].caption(f"οπτικος ελεγχος: [το ματς στο FotMob](https://www.fotmob.com/match/{m['fid']})")
        st.caption("🖐 Σερνεις παικτη απο τον παγκο πανω σε παικτη του γηπεδου για να τον αντικαταστησει. "
                   "Αλλαγη συστηματος ξαναστηνει την προτεινομενη 11αδα (χανονται οι χειροκινητες αλλαγες). "
                   "Γηπεδουχος αριστερα · φιλοξενουμενη δεξια · στηλες GK → DEF → MID → ATT. ● = χωρις ιστορικο.")
        val = _lineup_pitch(matchKey=mkey,
                            home=dict(name=m['home'], players=th['players'], xi=xi_h),
                            away=dict(name=m['away'], players=ta['players'], xi=xi_a),
                            default={'home': xi_h, 'away': xi_a}, key=f'pitch_{mkey}')
        sel_h = (val or {}).get('home') or xi_h
        sel_a = (val or {}).get('away') or xi_a
        bc = st.columns([0.7, 0.7, 2.3, 2.3, 0.7, 0.7])
        if bc[0].button('Save', key=f'll_sv_h_{base_key}', help=f"Αποθηκευση 11αδας — {m['home']}"):
            lv.save_side(base_key, 'home', sel_h, f_h)
            st.toast(f"Σεναριο {m['home']} αποθηκευτηκε.")
        if bc[1].button('Reset', key=f'll_rs_h_{base_key}', help=f"Επαναφορα αρχικης — {m['home']}"):
            lv.delete_side(base_key, 'home')
            st.session_state[f'll_keep_{base_key}'] = {'away': sel_a}
            st.session_state[f'll_nonce_{base_key}'] = nonce + 1
            st.rerun()
        if sv_h:
            bc[2].caption(f"💾 {m['home']}: {sv_h.get('saved','')}")
        if sv_a:
            bc[3].caption(f"💾 {m['away']}: {sv_a.get('saved','')}")
        if bc[4].button('Save ', key=f'll_sv_a_{base_key}', help=f"Αποθηκευση 11αδας — {m['away']}"):
            lv.save_side(base_key, 'away', sel_a, f_a)
            st.toast(f"Σεναριο {m['away']} αποθηκευτηκε.")
        if bc[5].button('Reset ', key=f'll_rs_a_{base_key}', help=f"Επαναφορα αρχικης — {m['away']}"):
            lv.delete_side(base_key, 'away')
            st.session_state[f'll_keep_{base_key}'] = {'home': sel_h}
            st.session_state[f'll_nonce_{base_key}'] = nonce + 1
            st.rerun()
    xh0, xa0 = m['home_adj_xg'], m['away_adj_xg']
    mk = lv.latest_market(m['home_id'], m['away_id'])
    if F and F['teams'].get(str(m['home_id'])) and F['teams'].get(str(m['away_id'])):
        # 21/10/2026: ΝΕΑ ΦΟΡΜΟΥΛΑ — Δ vs τη συνηθισμενη, διορθωση υπεροχης & συνολου
        dh = lv.f_delta(F, m['home_id'], sel_h); da = lv.f_delta(F, m['away_id'], sel_a)
        gd_u, tot_u = lv.f_adjust(F, dh, da)
        xh, xa = lv.f_apply(xh0, xa0, gd_u, tot_u)
        st.markdown('#### Τι αλλαζει στις τιμες')
        line = float(mk['line']) if mk and mk.get('line') is not None else None
        oh = float(mk['oh']) if mk and mk.get('oh') else None; oa = float(mk['oa']) if mk and mk.get('oa') else None
        ou = mk.get('ou') if mk else None
        rows = []
        def _row(lab_, note, ih, ia):
            d1 = lv.f_delta(F, m['home_id'], ih) if ih else None; d2 = lv.f_delta(F, m['away_id'], ia) if ia else None
            g_, t_ = lv.f_adjust(F, d1, d2) if (d1 and d2) else (0.0, 0.0)
            x1, x2 = lv.f_apply(xh0, xa0, g_, t_)
            rows.append((lab_, note, g_, t_, (d1 or {}).get('n'), (d2 or {}).get('n'), x1, x2, lv.scen_edges(x1, x2, line, oh, oa, ou)))
        _row('Συνηθισμενη 11αδα', 'το μοντελο οπως ειναι', F['teams'][str(m['home_id'])]['usual'], F['teams'][str(m['away_id'])]['usual'])
        if prj and prj.get('home') and prj.get('away'):
            _row('Προβλεπομενη (ειδικοι)', f"{prj.get('src') or 'predicted11'} · {lv.gr_time(prj.get('ts'))}", prj['home'], prj['away'])
        try:
            _ko = datetime.datetime.fromisoformat(str(m['utc']).replace('Z', '+00:00'))
            if _ko.tzinfo is None: _ko = _ko.replace(tzinfo=datetime.timezone.utc)
            ko_m = (_ko - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 60
        except Exception:
            ko_m = 9999
        if m.get('fid') and -120 <= ko_m <= 150:
            off_ = _official(m['fid'])
            if off_ and off_.get('home') and off_.get('away'):
                _row('ΕΠΙΣΗΜΗ 11αδα', 'FotMob (ανακοινωνεται ~60′ πριν)', off_['home'], off_['away'])
        _src = st.session_state.get(f'll_src_{base_key}') or {}
        _row('Αυτη που βλεπεις πανω', (_src.get('base') or 'οπως ειναι τωρα') + (f" + {_src['n']} αλλαγες" if _src.get('n') else ''), sel_h, sel_a)
        st.components.v1.html(lv.scenarios_html(m['home'], m['away'], rows, line, oh, oa, ou, lv.gr_time((mk or {}).get('t')) + ' ωρα Ελλαδας'),
                              height=150 + 66 * len(rows), scrolling=True)
    else:
        d_h = (lv.xi_strength(th, sel_h) or th['base']) - th['base']
        d_a = (lv.xi_strength(ta, sel_a) or ta['base']) - ta['base']
        xh, xa = lv.adjust_xg(xh0, xa0, d_h, d_a, lab.get('slope_gd', 0.9))
        st.markdown(lv.strength_bar_html(m['home'], d_h, m['away'], d_a), unsafe_allow_html=True)
    if m.get('promoted'):
        st.caption("⚠ Ματς με νεοφωτιστη: εδω η αβεβαιοτητα ειναι στην ΟΜΑΔΑ, οχι στην 11αδα — "
                   "το Δ προβλεπει λιγοτερα (μετρημενο).")
    p0 = bd.one_x_two(xh0, xa0); p1 = bd.one_x_two(xh, xa)
    mkt_1x2 = None
    if mk and mk.get('h2h'):
        mkt_1x2 = tuple(mk['h2h'])
    elif m.get('mkt_hw_odds'):
        mkt_1x2 = (m.get('mkt_hw_odds'), m.get('mkt_d_odds'), m.get('mkt_aw_odds'))
    st.components.v1.html(lv.results_table_html(m['home'], m['away'], xh0, xa0, xh, xa, p0, p1, mkt_1x2),
                          height=250)
    if mk and mk.get('line') is not None:
        line = float(mk['line'])
        f0h = lv.ah_fair(xh0, xa0, 1, line); f1h = lv.ah_fair(xh, xa, 1, line)
        f0a = lv.ah_fair(xh0, xa0, -1, -line); f1a = lv.ah_fair(xh, xa, -1, -line)
        if f0h and f1h and f0a and f1a:
            st.components.v1.html(
                lv.ah_table_html(m['home'], m['away'], line,
                                 float(mk['oh']) if mk.get('oh') else None,
                                 float(mk['oa']) if mk.get('oa') else None,
                                 f0h, f1h, f0a, f1a, str(mk.get('t', ''))[:16]),
                height=240)
    else:
        st.caption("Δεν υπαρχει ακομα καταγεγραμμενη αγορα για αυτο το ματς (θα φανει μολις το πιασει ο scanner).")



def render_europe(league):
    import europe_view as ev
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">🌍 EUROPE</div>'
                '<div class="co">UCL · UEL · UECL — LEAGUE PHASE 2026/27 · V4 CROSS-LEAGUE ENGINE</div></div></div>',
                unsafe_allow_html=True)
    data = ev.load()
    if not data:
        st.info('Δεν υπαρχουν ακομα projections — τρεξε τοπικα `python euro_live_projections.py` και κανε push.')
        return
    _age_note('υπολογισμος', data.get('generated'), 36 * 60, 'το euro-refresh (06:00 UTC) μαλλον δεν ετρεξε')
    st.caption(f"Εγχωρια ratings (warm-start K=8) + διορθωση δυναμικοτητας λιγκας (player-bridges → ClubElo) + "
               f"HFA Ευρωπης. Πηγη rating ανα ομαδα στο badge: xG πληρες (FotMob) / xG Opta (Ben Griffis) / "
               f"γκολ+Elo / μονο γκολ. Υπολογισμος: **{gr_time.stamp(data.get('generated'))}** "
               "— στατικο snapshot, ανανεωνεται με το επομενο push.")
    st.caption("⚠ Ενημερωτικο: στο backtest 2223-2526 το μοντελο ειναι ~0.05 γκολ ΠΙΣΩ απο την αγορα στην ακρη, "
               "και στις ομαδες χωρις πληρες xG υπερεκτιμα συστηματικα (+0.3 γκολ) — τα cards με κοκκινα/κιτρινα "
               "badges θελουν αλατι.")
    comps = ['ChampionsLeague', 'EuropaLeague', 'ConferenceLeague']
    tabs = st.tabs([ev.COMP_LABEL[c] for c in comps])
    for tab, comp in zip(tabs, comps):
        with tab:
            cm = [m for m in data['matches'] if m.get('comp') == comp]
            if not cm:
                st.info('Δεν βρεθηκαν ματς.')
                continue
            rounds = sorted({str(m.get('round') or '?') for m in cm}, key=lambda r: (len(r), r))
            # προεπιλογη: πρωτη αγωνιστικη με ματς που δεν εχουν τελειωσει
            open_r = next((r for r in rounds
                           if any(not m.get('finished') for m in cm if str(m.get('round')) == r)), rounds[0])
            rr = st.selectbox('Αγωνιστικη', rounds, index=rounds.index(open_r),
                              format_func=lambda x: f'Αγωνιστικη {x}', key=f'eu_r_{comp}')
            sel = sorted([m for m in cm if str(m.get('round')) == rr], key=lambda m: str(m.get('utc')))
            ncov = sum(1 for m in sel if m.get('covered'))
            if ncov < len(sel):
                st.caption(f'{len(sel) - ncov} ματς χωρις projection (ακαλυπτη ομαδα).')
            st.components.v1.html(ev.cards_block(sel, ev.load_odds()),
                                  height=min(len(sel) * 165 + 40, 6000), scrolling=True)


@st.cache_data(max_entries=8, ttl=15 * 60)
def _el_data(mtimes, comp='EL'):
    """🏀 Ευρωλιγκα / EuroCup: ολα τα αρχεια της σελιδας (κλειδι cache = mtimes -> νεο commit = νεα δεδομενα)."""
    import euroleague_view as elv
    return elv.load_all(comp)


def render_eurocup(league):
    """🏀 EuroCup (1/10/2026): ιδια σελιδα με την Ευρωλιγκα — μοντελο ec1 vs Pinnacle."""
    import euroleague_view as elv
    data = _el_data(elv.files_mtime('EC'), 'EC')
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#f5a623">🏀 EUROCUP</div>'
                '<div class="co">EUROCUP 2026/27 · 4 ΟΜΙΛΟΙ × 8 · ΜΟΝΤΕΛΟ ec1 · ΠΡΟΒΛΕΨΕΙΣ vs ΑΓΟΡΑ (PINNACLE)</div></div></div>',
                unsafe_allow_html=True)
    if not data:
        st.info('Δεν υπαρχουν ακομα προβλεψεις — τρεχει καθε πρωι (ec_refresh.py στο euro-refresh).')
        return
    proj = data['proj']; scan = data.get('scanned_at')
    st.caption(f"Ιδια μηχανη με την Ευρωλιγκα (κατοχες × ποντοι/κατοχη). Αφετηρια: 20% περσινο EuroCup + ειδικοι (Eurohoops, Taking The Charge, "
               f"αποδοσεις νικητη) + φιλικα · φετινα εγχωρια απο τον 1ο αγωνα. Picks ΜΟΝΟ χαντικαπ (τα συνολα δεν εχουν τεσταριστει). "
               f"Υπολογισμος: **{gr_time.stamp(proj.get('generated'))}**"
               + (f" · αγορα: **{gr_time.stamp(scan)}**" if scan else ' · αγορα: ο scanner πιανει γραμμες Pinnacle 48h πριν το τζαμπολ'))
    _age_note('αγορα (scanner)', scan, _bk_warn(proj), "ο scanner (GitHub Actions) μαλλον σταματησε")
    vis = dict(proj, games=elv.visible_games(proj))
    keys = elv.rounds(vis)
    if not keys:
        st.info('Δεν βρεθηκαν ματς.'); return
    dflt = elv.default_round(vis, keys)
    key = st.selectbox('Αγωνιστικη', keys, index=keys.index(dflt), format_func=lambda k: f'Αγωνιστικη {k[1]}', key='ec_round')
    games = elv.round_games(vis, key)
    grp = sorted({g.get('group') for g in games if g.get('group')})
    if grp:
        sel = st.radio('Ομιλος', ['Ολοι'] + grp, horizontal=True, key='ec_group')
        if sel != 'Ολοι': games = [g for g in games if g.get('group') == sel]
    st.components.v1.html(elv.cards_block(games, data), height=elv.block_height(games), scrolling=True)
    with st.expander('Ratings ομαδων'):
        st.components.v1.html(elv.ratings_html(proj), height=elv.ratings_height(proj), scrolling=False)
        st.caption('Net = επιθεση − αμυνα σε ποντους/100 κατοχες vs μεσο ορο · ×0.72 ≈ ποντοι διαφορας ανα ματς.')


def render_bcl(league):
    """🏀 Basketball Champions League (6/10/2026): ιδια σελιδα με Ευρωλιγκα/EuroCup — μοντελο bcl1 vs Pinnacle."""
    import euroleague_view as elv
    data = _el_data(elv.files_mtime('BCL'), 'BCL')
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#f5a623">🏀 BASKETBALL CHAMPIONS LEAGUE</div>'
                '<div class="co">FIBA BCL 2026/27 · ΜΟΝΤΕΛΟ bcl1 · ΠΡΟΒΛΕΨΕΙΣ vs ΑΓΟΡΑ (PINNACLE)</div></div></div>',
                unsafe_allow_html=True)
    if not data:
        st.info('Δεν υπαρχουν ακομα προβλεψεις — ο scanner τις γραφει οταν ανοιξει η Pinnacle (48ω πριν το τζαμπολ).')
        return
    proj = data['proj']; scan = data.get('scanned_at')
    st.caption("Χαντικαπ: 25% μονο ματς BCL + 75% «κοινη κλιμακα» (rating απο ΟΛΑ τα ματς: εγχωρια ×1.5, Ευρωπη, BCL, φιλικα ×0.5) · "
               "αφετηρια: 1.3 × περσινο + αποδοσεις νικητη (Novibet). **Συνολο:** κοινη κλιμακα συνολων (επιπεδο διοργανωσης + ταση ομαδων απο ολα τα ματς, "
               "διορθωση τυχης 3P/FT, φιλικα ×1, περσινο 20%). Picks χαντικαπ ΚΑΙ συνολων: μοντελο ≥8%. "
               f"Υπολογισμος: **{gr_time.stamp(proj.get('generated'))}**"
               + (f" · αγορα: **{gr_time.stamp(scan)}**" if scan else ''))
    _age_note('αγορα (scanner)', scan, _bk_warn(proj), "ο scanner (GitHub Actions) μαλλον σταματησε")
    vis = dict(proj, games=list(proj.get('games', [])))
    keys = elv.rounds(vis)
    if not keys:
        st.info('Δεν βρεθηκαν ματς.'); return
    dflt = elv.default_round(vis, keys)
    key = st.selectbox('Αγωνιστικη', keys, index=keys.index(dflt), format_func=lambda k: f'Αγωνιστικη {k[1]}', key='bcl_round')
    games = elv.round_games(vis, key)
    st.components.v1.html(elv.cards_block(games, data), height=elv.block_height(games), scrolling=True)
    with st.expander('Ratings ομαδων'):
        st.components.v1.html(elv.ratings_html(proj), height=elv.ratings_height(proj), scrolling=False)
        st.caption('Net = κοινη κλιμακα σε ΠΟΝΤΟΥΣ ανα ματς vs μεσο ορο των ομαδων της σελιδας · O/D = μοντελο μονο-BCL (ποντοι/100 κατοχες), 0 = χωρις ματς BCL.')


def render_nba(league):
    """🏀 NBA (6/10/2026): ιδια σελιδα με Ευρωλιγκα/EuroCup/BCL — μοντελο nba1 vs Pinnacle."""
    import euroleague_view as elv
    data = _el_data(elv.files_mtime('NBA'), 'NBA')
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#f5a623">🏀 NBA</div>'
                '<div class="co">NBA 2026/27 · ΜΟΝΤΕΛΟ nba1 · ΠΡΟΒΛΕΨΕΙΣ vs ΑΓΟΡΑ (PINNACLE) · PICKS ΧΑΝΤΙΚΑΠ (LIVE)</div></div></div>',
                unsafe_allow_html=True)
    if not data:
        st.info('Δεν υπαρχουν ακομα προβλεψεις — ο scanner τις γραφει 48ω πριν το τζαμπολ (η σεζον ξεκινα 20/10).')
        return
    proj = data['proj']; scan = data.get('scanned_at')
    st.caption("Ratings επιθεσης/αμυνας/ρυθμου ανα ομαδα (box score, τυχη, φθορα 60 μερες) · αφετηρια: 80% περσινο + αλλαγη ροστερ + αποδοσεις νικων/τιτλου & rankings + φιλικα · "
               "back-to-back 3 π. · απουσιες (ESPN Out, παικτες ρολου) μεσα στην προβλεψη · συνολα: δικη μηχανη + διορθωση επιπεδου (τελευταια 150 ματς). "
               "Picks (μονο χαντικαπ): edge ≥8%, μονο αν υπηρχαν στην πρωτη γραμμη, οχι απο τον 71ο αγωνα. "
               f"Υπολογισμος: **{gr_time.stamp(proj.get('generated'))}**"
               + (f" · αγορα: **{gr_time.stamp(scan)}**" if scan else ''))
    _age_note('αγορα (scanner)', scan, _bk_warn(proj), "ο scanner (GitHub Actions) μαλλον σταματησε")
    # 22/10/2026 (Στελιος «βαλτο ανα ημερα ή οσα τελειωσαν να φευγουν»): ομαδοποιηση ανα ΒΡΑΔΙΑ αγωνων (ημερομηνια ΗΠΑ) αντι για εβδομαδα·
    # προεπιλογη μονο βραδιες με ματς που δεν εχουν παιχτει — οι παιγμενες με το κουτακι.
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo('America/New_York')
    import datetime as _dt
    def _night(g): return _dt.datetime.fromisoformat(str(g['utc']).replace('Z', '+00:00')).astimezone(_ET).date()
    allg = list(proj.get('games', []))
    if not allg:
        st.info('Δεν βρεθηκαν ματς.'); return
    show_old = st.checkbox('Δειξε και βραδιες που εχουν τελειωσει', value=False, key='nba_old')
    nights = sorted({_night(g) for g in allg if show_old or not g.get('played')})
    if not nights:
        st.info('Δεν υπαρχουν επερχομενα ματς — τσεκαρε το κουτακι για τα παιγμενα.'); return
    _gd = ['Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ', 'Κυρ']
    def _lab(d):
        gs = [g for g in allg if _night(g) == d]; npl = sum(1 for g in gs if g.get('played'))
        st_ = 'τελειωσαν' if npl == len(gs) else (f'{npl}/{len(gs)} παιχτηκαν' if npl else f'{len(gs)} ματς')
        return f'{_gd[d.weekday()]} {d:%d/%m} (βραδια ΗΠΑ) · {st_}'
    dflt = next((d for d in nights if any(not g.get('played') for g in allg if _night(g) == d)), nights[-1])
    night = st.selectbox('Βραδια αγωνων', nights, index=nights.index(dflt), format_func=_lab, key='nba_night')
    games = sorted([g for g in allg if _night(g) == night], key=lambda g: (str(g['utc']), str(g.get('code'))))
    st.components.v1.html(elv.cards_block(games, data), height=elv.block_height(games), scrolling=True)
    with st.expander('Ratings ομαδων'):
        st.components.v1.html(elv.ratings_html(proj), height=elv.ratings_height(proj), scrolling=False)
        st.caption('Net = επιθεση − αμυνα (ποντοι/100 κατοχες) · Ρυθμος = κατοχες ±.')


def render_euroleague(league):
    """🏀 Euroleague (25/9/2026): ιδιο στησιμο με Europe / Match Projections — 1-2 μοντελου διπλα στην αγορα,
    «Match odds» = σκαλες handicap & συνολου. Επερχομενα ματς + η 1η αγωνιστικη (για συγκριση εκδοσεων)."""
    import euroleague_view as elv
    data = _el_data(elv.files_mtime())
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#f5a623">🏀 EUROLEAGUE</div>'
                '<div class="co">ΕΥΡΩΛΙΓΚΑ 2026/27 · ΜΟΝΤΕΛΟ v2 (χάντικαπ v1 · σύνολο v2) · ΠΡΟΒΛΕΨΕΙΣ vs ΑΓΟΡΑ</div></div></div>',
                unsafe_allow_html=True)
    if not data:
        st.info('Δεν υπαρχουν ακομα προβλεψεις — τρεξε τοπικα `python el_refresh.py` και κανε push.')
        return
    proj = data['proj']
    scan = data.get('scanned_at')
    st.caption(f"Ratings επιθεσης/αμυνας/ρυθμου ανα ομαδα (box scores, διορθωση αντιπαλου, εδρα) → κατοχες × ποντοι/κατοχη. "
               f"Υπολογισμος: **{gr_time.stamp(proj.get('generated'))}**"
               + (f" · αγορα (scanner): **{gr_time.stamp(scan)}**" if scan
                  else ' · αγορα: ο scanner πιανει γραμμες 48h πριν το τζαμπολ')
               + ". Η 1η αγωνιστικη μενει ορατη με την προβλεψη που θα εβγαζε το τρεχον μοντελο.")
    _age_note('αγορα (scanner)', scan, _bk_warn(proj), "ο scanner (GitHub Actions) μαλλον σταματησε")
    vis = dict(proj, games=elv.visible_games(proj))
    keys = elv.rounds(vis)
    if not keys:
        st.info('Δεν βρεθηκαν ματς.')
        return
    dflt = elv.default_round(vis, keys)
    key = st.selectbox('Αγωνιστικη', keys, index=keys.index(dflt),
                       format_func=lambda k: f'Αγωνιστικη {k[1]}', key='el_round')
    games = elv.round_games(vis, key)
    st.components.v1.html(elv.cards_block(games, data), height=elv.block_height(games), scrolling=True)
    with st.expander('Ratings ομαδων & σημειωσεις μοντελου'):
        st.components.v1.html(elv.ratings_html(proj), height=elv.ratings_height(proj), scrolling=False)
        st.caption('Net = επιθεση − αμυνα σε ποντους/100 κατοχες vs μεσο ορο · O = ποντοι που βαζει πανω απο τον μεσο · '
                   'D = ποντοι που δεχεται πανω απο τον μεσο (αρνητικο = καλη αμυνα) · Ρυθμος = κατοχες ανα ματς ±.')
        for line in elv.NOTES:
            st.markdown(f'- {line}')


@st.cache_data(ttl=1800)
def _season_matches(league):
    return results_view.season_matches(league)

@st.cache_data(ttl=24 * 3600)
def _match_detail(fid):
    return results_view.match_detail(fid)

def render_results(league):
    _lg_header(league, 'ΑΠΟΤΕΛΕΣΜΑΤΑ · ΤΕΛΙΚΟ ΣΚΟΡ + ΠΡΑΓΜΑΤΙΚΟ XG ΑΝΑ ΛΕΠΤΟ')
    try:
        allm = _season_matches(league)
    except Exception as e:
        st.error(f'Δεν φορτωσαν τα ματς: {e}')
        return
    fin_gws = sorted({m['gw'] for m in allm if m['finished']})
    if not fin_gws:
        st.info('Δεν εχουν ολοκληρωθει ματς ακομα φετος.')
        return
    all_gws = sorted({m['gw'] for m in allm if m['gw']})
    qp_gw = st.query_params.get('rgw')
    default_gw = int(qp_gw) if qp_gw and qp_gw.isdigit() and int(qp_gw) in all_gws else fin_gws[-1]
    sel = st.query_params.get('rfid')
    selm = next((m for m in allm if m['fid'] == sel), None) if sel else None
    if not selm:
        # ---- προβολη ΛΙΣΤΑΣ (χωρις λεπτομερειες) ----
        c1, c2 = st.columns([1, 3])
        with c1:
            gw = st.selectbox('Αγωνιστικη', all_gws, index=all_gws.index(default_gw),
                              format_func=lambda x: f'GW {x}', key=f'res_gw_{league}')
        gm = [m for m in allm if m['gw'] == gw]
        st.markdown(results_view.round_list_html(gm, league, gw, None), unsafe_allow_html=True)
        st.caption('👆 Κλικ σε τελειωμενο ματς για λεπτομερειες + xG chart.')
        return
    # ---- προβολη ΜΑΤΣ (μονο στατιστικα + πισω) ----
    back_gw = selm['gw'] or default_gw
    st.markdown(f'<a href="?league={league}&page=results&rgw={back_gw}" target="_self" '
                'style="display:inline-block;color:#8fa3c8;text-decoration:none;font-size:13px;'
                'background:#111827;border:1px solid #1e2d47;border-radius:9px;padding:6px 14px;">'
                f'‹ Πισω στα αποτελεσματα (GW {back_gw})</a>', unsafe_allow_html=True)
    st.caption(f"GW {selm['gw']} · {gr_time.stamp(selm['utc'])}")
    try:
        det = _match_detail(sel)
    except Exception as e:
        st.error(f'Δεν φορτωσε το ματς: {e}')
        return
    if not det or not det['shots']:
        st.caption('Δεν υπαρχει shotmap για αυτο το ματς.')
        return
    sh_, sa_ = results_view.team_stats(det, 'home'), results_view.team_stats(det, 'away')
    st.markdown(f"### <span style='color:{results_view.HOME_C}'>{det['home']['name']}</span> "
                f"{det['home']['score']} – {det['away']['score']} "
                f"<span style='color:{results_view.AWAY_C}'>{det['away']['name']}</span>",
                unsafe_allow_html=True)
    mc = st.columns(5)
    for col, lbl, vh, va in ((mc[0], 'xG', f"{sh_['xg']:.2f}", f"{sa_['xg']:.2f}"),
                             (mc[1], 'xGOT', f"{sh_['xgot']:.2f}", f"{sa_['xgot']:.2f}"),
                             (mc[2], 'Σουτ', sh_['shots'], sa_['shots']),
                             (mc[3], 'Στοχο', sh_['ontarget'], sa_['ontarget']),
                             (mc[4], 'Μεγ.φασεις', sh_['big'], sa_['big'])):
        col.markdown(f"<div style='text-align:center;color:#6b7fa3;font-size:10px;text-transform:uppercase'>{lbl}</div>"
                     f"<div style='text-align:center;font-family:monospace;font-size:15px'>"
                     f"<span style='color:{results_view.HOME_C}'>{vh}</span> · "
                     f"<span style='color:{results_view.AWAY_C}'>{va}</span></div>", unsafe_allow_html=True)
    if sh_['pens'] or sa_['pens']:
        st.caption(f"Πεναλτι: {det['home']['name']} {sh_['pens']} · {det['away']['name']} {sa_['pens']} "
                   '(στο xG μετρανε με την πραγματικη τους αξια ~0.79 — ΟΧΙ τη διορθωση 0.25 του μοντελου).')
    st.plotly_chart(results_view.xg_fig(det), use_container_width=True,
                    config={'displayModeBar': False})
    st.components.v1.html(results_view.chances_html(det), height=270, scrolling=False)

def render_guide(league):
    import model_guide
    model_guide.render()


def render_season(league):
    import season_view as sv
    _lg_header(league, 'SEASON PROJECTIONS · MONTE CARLO ΤΕΛΟΥΣ ΣΕΖΟΝ 2026/27')
    data = sv.load()
    if not data or league not in data.get('leagues', {}):
        st.info('Δεν υπαρχουν ακομα προβολες σεζον — τρεξε `python season_sim_2627.py` και κανε push.')
        return
    L = data['leagues'][league]
    extra = ''
    if data.get('p1'):
        extra = (f" Επιπλεον (24/9, επικυρωμενο 5σ): **διορθωση αντιπαλου ανα ματς (P1)** στα φετινα xG αντι SoS, και "
                 f"**στρωμα αξιας ροστερ** c={data.get('c_value')} (V_full {data.get('vfull_asof', '')}, "
                 f"{L.get('n_with_vfull', '?')}/{L.get('n_teams', '?')} ομαδες με αξια).")
    st.caption(f"**{data.get('n_runs', 0):,} προσομοιωσεις** της υπολοιπης σεζον με τα ratings του dashboard "
               f"(warm-start K=8) → Poisson σκορ (draw boost {data.get('draw_boost')}) → κριτηρια ισοβαθμιας λιγκας. "
               f"Μεθοδος **{data.get('method')}**: αβεβαιοτητα ratings (s0={data.get('s0')}) + ελαφρυ regression προς τον μεσο "
               f"(ρ={data.get('rho')}) — η μεθοδος που περασε την επικυρωση 5 σεζον.{extra} "
               f"Παιγμενα {L.get('played_matches')} · υπολοιπα {L.get('remaining')} · υπολογισμος **{gr_time.stamp(data.get('generated'))}**.")
    _age_note('υπολογισμος', data.get('generated'), 36 * 60, 'το season_sim μαλλον δεν ετρεξε')
    st.components.v1.html(sv.table_html(league, L), height=min(len(L['teams']) * 33 + 90, 900), scrolling=True)
    st.caption('Rating: Total = xG υπερ − xG κατα ανα ματς vs μεσο λιγκας · Att/Def = αναμενομενα xG υπερ/κατα ανα ματς. '
               'Pts = μεσος τελικων βαθμων, 80% = 10ο–90ο εκατοστημοριο. Γραμμες: μπλε = UCL, κιτρινη = Ευρωπη, κοκκινη = υποβιβασμος.')
    st.markdown('#### Κατανομη τελικης θεσης')
    st.plotly_chart(sv.heatmap_fig(league, L), use_container_width=True, config={'displayModeBar': False})
    st.caption('⚖ Ιστορικη βαθμονομηση (2223-2526, 7 λιγκες, ολα τα cutoffs): οταν το μοντελο λεει 9% UCL βγαινει 8%, '
               '39% → 40%, 80% → 86%, 98% → 99%· υποβιβασμος 9% → 7%, 40% → 37%, 80% → 87%. '
               'Νωρις στη σεζον (4η-7η αγων.) το 80% ευρος βαθμων ειναι στενο (πιανει ~65-75%). '
               'Λεπτομερειες: season_sim_validate_out.txt.')


def render_intl(league):
    """🌐 Εθνικες (25/9/2026): NL A-D + AFCONQ σε match cards (Μοντελο 1/2/3 καθετα + αγορα). ΣΚΙΑ — αγνοει το league."""
    import intl_view as iv
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">🌐 INTERNATIONAL</div>'
                '<div class="co">ΕΘΝΙΚΕΣ · NATIONS LEAGUE 2026/27 + AFCON 2027 ΠΡΟΚΡΙΜΑΤΙΚΑ · ΣΚΙΑ (ΧΑΡΤΙΝΟ)</div></div></div>',
                unsafe_allow_html=True)
    data = iv.load()
    if not data:
        st.info('Δεν υπαρχουν ακομα προβολες εθνικων — τρεξε τοπικα `python intl_dashboard_build.py` και κανε push.')
        return
    _age_note('υπολογισμος', data.get('generated'), 36 * 60, 'το intl-refresh μαλλον δεν ετρεξε')
    st.caption(f"Καρτες οπως στα Europe / Match Projections: καθετα **Μοντελο 1 = H + αξια** / **Μοντελο 2 = Αγκυρα** / **Μοντελο 3 = Αγκυρα + αξια** και απο κατω η ιδια αγορα "
               f"(Odds API Pinnacle/Matchbook απο τον scanner· αλλιως Nowgoal Crown/SBOBET). "
               f"Υπολογισμος **{gr_time.stamp(data.get('generated'))}**"
               + (f" · TOA scan **{gr_time.stamp(data.get('toa_scanned'))}** ({data.get('toa_matches')} ματς)" if data.get('toa_scanned') else ' · TOA: καμια γραμμη ακομα (παυση scanner / εκτος παραθυρου)')
               + (f" · snapshot Nowgoal **{gr_time.stamp(data.get('ng_snapshot'))}**" if data.get('ng_snapshot') else '')
               + (f" (AFCONQ {gr_time.stamp(data.get('ng_snapshot_afconq'))})" if data.get('ng_snapshot_afconq') else '')
               + " · **Δεν παιζεται live — χαρτινο ledger.**")
    comps = [c for c in iv.COMPS if iv.comp_matches(data, c)]
    if not comps:
        st.info('Δεν βρεθηκαν ματς.')
        return
    tabs = st.tabs([iv.COMP_LABEL.get(c, c) for c in comps])
    for tab, comp in zip(tabs, comps):
        with tab:
            ms = iv.comp_matches(data, comp)
            st.components.v1.html(iv.cards_block(comp, ms), height=iv.table_height(ms), scrolling=True)
    st.markdown('#### Πως διαβαζεται')
    for line in iv.HOWTO:
        st.markdown(f'- {line}')


@st.cache_data(max_entries=2, ttl=6 * 3600, show_spinner="Υπολογιζω τη δυναμη του μοντελου σε καθε ματς...")
def _md_all(key=None):
    import match_data as md
    return md.load_all()

def render_match_data(league):
    """📋 Match Data (11/12/2026, Στελιος): τυπου Form Labs — καθε ομαδα απεναντι σε αντιπαλους του τυπου του σημερινου αντιπαλου
    (Top 6 / μεσαιες / κατω 6 στη ΔΥΝΑΜΗ ΤΟΥ ΜΟΝΤΕΛΟΥ τη μερα του καθε ματς) vs απεναντι σε ολους."""
    import match_data as md
    st.markdown('<div class="lg-title"><div><div class="nm" style="color:#7ea2ff">📋 MATCH DATA</div>'
                '<div class="co">ΕΓΧΩΡΙΑ CORE7 — ΑΠΕΝΑΝΤΙ ΣΕ ΤΥΠΟ ΑΝΤΙΠΑΛΟΥ vs ΑΠΕΝΑΝΤΙ ΣΕ ΟΛΟΥΣ</div></div></div>',
                unsafe_allow_html=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    F = [f for f in _mp_fixtures(_mt('match_projections_archive.json', 'euro_projections.json', 'euro_odds_latest.json'), now.strftime('%Y%m%d%H'))
         if f['dom'] and f['comp'] in md.LEAGUES]
    if not F:
        st.info('Δεν βρεθηκαν ματς CORE7 (−3 ως +9 μερες).')
        return
    D, P = _md_all(_mt('match_data_hist.csv', 'data_*_2627.json', 'match_projections_archive.json', 'dom_odds_hist.jsonl'))
    up = [f for f in F if f['t'] >= now - datetime.timedelta(hours=2)]
    dflt = next((f for f in up if f['comp'] == league), up[0] if up else F[-1])
    keys = [f['key'] for f in F]; byk = {f['key']: f for f in F}
    lab = lambda k: (f"{gr_time.stamp(byk[k]['t'].strftime('%Y-%m-%dT%H:%MZ'))} · {byk[k]['comp_lbl']} · "
                     f"{byk[k]['home']} – {byk[k]['away']}" + (f"  ({byk[k]['score']})" if byk[k].get('score') else ''))
    c1, c2 = st.columns([3, 1])
    k = c1.selectbox("Ματς (απο 3 μερες πριν ως 9 μερες μπροστα)", keys, index=keys.index(dflt['key']), format_func=lab, key='md_match')
    per = c2.selectbox("Διαστημα", list(md.PERIODS), index=1, format_func=md.PERIOD_LBL.get, key='md_per')
    f = byk[k]; lg = f['comp']; seas = md.PERIODS[per]
    day = f['t'].date().isoformat()
    Dp = D[D.date < day]                              # μονο ματς ΠΡΙΝ απο αυτο (και ενα παιγμενο δειχνει την εικονα «πριν»)
    R = md.ratings_now(P, lg, f['t'])
    names = dict(zip(D.h, D.hn)); names.update(zip(D.a, D.an)); names.update({f['hid']: f['home'], f['aid']: f['away']})
    th, rh = md.rank_of(R, f['hid']); ta, ra = md.rank_of(R, f['aid'])
    # αγορα τωρα (μονο πληροφορια — ιδια μορφη με τις στηλες «η αγορα περιμενε»)
    mk = []
    try:
        ph, pd_, pa = md._fair(float(f['h']), float(f['d']), float(f['a']))
        mk.append(f"νικη {f['home']} {ph * 100:.0f}% · ισοπαλια {pd_ * 100:.0f}% · νικη {f['away']} {pa * 100:.0f}%")
    except (TypeError, ValueError, KeyError):
        pass
    try:
        if float(f['tl']) == 2.5:
            mk.append(f"over 2.5 {md._fair(float(f['to']), float(f['tu']))[0] * 100:.0f}%")
    except (TypeError, ValueError, KeyError):
        pass
    st.markdown(f"**Δυναμη μοντελου σημερα:** {f['home']} {rh or '?'}η · {f['away']} {ra or '?'}η (απο {len(R)})  \n"
                + "**Αγορα τωρα (Pinnacle χωρις γκανιοτα):** " + (' · '.join(mk) if mk else 'δεν υπαρχει ακομα'))
    st.caption("Τυπος αντιπαλου = θεση του αντιπαλου στη ΔΥΝΑΜΗ ΤΟΥ ΜΟΝΤΕΛΟΥ τη μερα εκεινου του ματς (Top 6 / μεσαιες / κατω 6), οχι η βαθμολογια — "
               "η δυναμη βγαινει απο τις προ-αγωνα προβλεψεις xG του μοντελου των προηγουμενων 5 εβδομαδων, αρα στην αρχη της σεζον στηριζεται στην περσινη εικονα. "
               "Μονο πρωταθλημα, 90′, ματς ΠΡΙΝ απο αυτο. xG χωρις πεναλτι. Αγορα = πιθανοτητα απο τιμες Pinnacle χωρις γκανιοτα "
               "(παλιες σεζον: κλεισιμο· φετος: τελευταια τιμη πριν τη σεντρα). ROI = κερδος ανα 1 μοναδα αν επαιζες καθε φορα στην τιμη αυτη.")
    VEN = {'all': 'Εντος + εκτος', 'home': 'Μονο εντος', 'away': 'Μονο εκτος'}
    cols = st.columns(2); out = []
    for col, side, tid, name, dv, opp_t, opp_r, opp_n in ((cols[0], 'h', f['hid'], f['home'], 'home', ta, ra, f['away']),
                                                          (cols[1], 'a', f['aid'], f['away'], 'away', th, rh, f['home'])):
        with col:
            a1, a2 = st.columns(2)
            v = a1.selectbox(f"Εδρα ({name})", list(VEN), index=list(VEN).index(dv), format_func=VEN.get, key=f'md_v_{side}_{k}')
            opts = md.OPP_OPTS
            tr = a2.selectbox(f"Τυπος αντιπαλου ({name})", opts, index=opts.index(opp_t or 'Μ'),
                              format_func=lambda x, _r=opp_r, _t=opp_t: (md.TIER_LBL[x] if not x.startswith('±') or not _r else
                                                     f"{md.TIER_LBL[x]} ({md.opp_label(x, _r)})") + (' ← ο σημερινος' if x == _t else ''),
                              key=f'md_t_{side}_{k}')
            b1, b2 = st.columns(2)
            gm = b1.selectbox(f"Ματς ({name})", list(md.GAMES_LBL), format_func=md.GAMES_LBL.get, key=f'md_g_{side}_{k}')
            mdr = b2.selectbox(f"Αγωνιστικες ({name})", list(md.MD_LBL), format_func=md.MD_LBL.get, key=f'md_m_{side}_{k}')
        Y = md.team_view(Dp, lg, tid, v, seas)
        Y = Y[md.md_mask(Y, mdr)]
        flbl = []
        if gm == 'mgr':
            last = md.team_view(Dp, lg, tid, 'all', md.PERIODS['all'])
            cur_m = last.mgr.dropna().iloc[-1] if last.mgr.notna().any() else None
            if cur_m is not None:
                Y = Y[Y.mgr == cur_m]
                since = last[last.mgr == cur_m].date.min()
                flbl.append(f"με τον τωρινο προπονητη (απο {datetime.date.fromisoformat(since):%d/%m/%y} στη λιγκα)")
        T = Y[md.opp_mask(Y, tr, opp_r)]
        if gm in ('l10', 'l20'):
            nn = 10 if gm == 'l10' else 20
            T, Y = T.tail(nn), Y.tail(2 * nn)
            flbl.append(f"τελευταια {nn} ματς με αυτον τον τυπο · συγκριση με τα τελευταια {2 * nn} συνολικα")
        if mdr != 'all':
            flbl.append(md.MD_LBL[mdr].lower())
        L = md.league_avg(Dp, lg, v, tr, seas, opp_r, mdr)
        tl = md.opp_label(tr, opp_r)
        out.append((T, md.card_html(name, tid, VEN[v], tl, opp_n, opp_r, md.stats(T), md.stats(Y), L, T, len(R), ' · '.join(flbl))))
    st.components.v1.html(md.page_html(out[0][1], out[1][1]), height=md.height(out[0][0], out[1][0]), scrolling=True)
    with st.expander(f"Δυναμη μοντελου σημερα — {LEAGUE_LABELS.get(lg, lg)}"):
        h_, hh = md.ranking_html(R, names, f['hid'], f['aid'])
        st.components.v1.html(h_, height=hh, scrolling=False)


RENDER = {'preview': render_preview, 'matchdata': render_match_data, 'projections': render_projections, 'goals': render_goals, 'trend': render_trend,
          'scatter': render_scatter, 'xgstats': render_xgstats, 'value': render_value,
          'ledger': render_ledger, 'moves': render_moves, 'lineup': render_lineup, 'results': render_results,
          'europe': render_europe, 'guide': render_guide, 'season': render_season, 'intl': render_intl,
          'euroleague': render_euroleague, 'bcl': render_bcl, 'nba': render_nba,
          'nba_players': lambda lg: __import__('nba_players_view').render(lg),
          'parallel': lambda lg: __import__('parallel_view').render(lg),
          'mybets': lambda lg: __import__('my_bets_view').render(lg, picks_loader=_ledger_all)}
# 21/10/2026 (Στελιος, ομαδα Β-3): Value Picks + μπασκετ ξαναδιαβαζουν τα δεδομενα μονα τους καθε 5′ (fragment: τρεχει ΜΟΝΟ η σελιδα,
# οχι ολο το app). Αν δεν αλλαξε τιποτα, το HTML ειναι ιδιο → τιποτα δεν ξαναζωγραφιζεται (φιλτρα / ανοιχτο 🧮 μενουν).
AUTO_REFRESH = {'value', 'euroleague', 'bcl', 'nba', 'moves'}   # 5/11: + Market Watch
if page in RENDER:
    if page in AUTO_REFRESH:
        st.fragment(run_every=300)(RENDER[page])(league)
    else:
        RENDER[page](league)
else:
    st.markdown(f"### {PAGE_LABEL.get(page, page)}")
    st.info("🚧 Υπο κατασκευη — θα το φτιαξουμε στη συνεχεια.")

st.caption(f"Ratings warm-start: σεζον {build_data.RATINGS_SEASON_DEFAULT} · ανανεωση δεδομενων καθε 6h · "
           "fair odds απο το μοντελο (οχι αγορας).")
