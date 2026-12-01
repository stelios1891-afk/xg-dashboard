"""fotmob_ci_probe.py — 1/12/2026: δοκιμη FotMob (api → σελιδα, fotmob_compat) απο το GitHub Actions με αληθινα αιτηματα."""
import sys, json, traceback
sys.path[:0] = ['.', 'dashboard']
import fotmob_compat


def t(name, fn):
    try:
        print(f'✓ {name}: {fn()}')
    except Exception as e:
        print(f'✗ {name}: {type(e).__name__} {str(e)[:150]}')


import build_data, intl_fetch, lineup_window
t('UCL λιγκα (build_data._fotmob)', lambda: len(build_data._fotmob('https://www.fotmob.com/api/data/leagues?id=42&season=2026%2F2027')['fixtures']['allMatches']))
t('EPL βαθμολογια (table)', lambda: str(build_data._fotmob('https://www.fotmob.com/api/data/leagues?id=47')['table'])[:60])
t('matchDetails (intl_fetch.get)', lambda: list(json.loads(intl_fetch.get('https://www.fotmob.com/api/data/matchDetails?matchId=5795525')))[:6])
t('ενδεκαδες (lineup_window.fotmob)', lambda: {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in lineup_window.fotmob(5795525).items()})
import requests
t('requests: teams', lambda: list(requests.get('https://www.fotmob.com/api/data/teams?id=8456', timeout=40).json())[:8])
t('requests: playerData', lambda: list(requests.get('https://www.fotmob.com/api/data/playerData?id=961995', timeout=40).json())[:8])
import coach_flags
t('coach_flags module', lambda: 'ok')
import results_view
t('Αποτελεσματα: season_matches EPL', lambda: len(results_view.season_matches('EPL')))
t('Αποτελεσματα: match_detail', lambda: (lambda d: (len(d.get('shots', [])) if d else None))(results_view.match_detail('5795525')))
print(fotmob_compat._STATS)
