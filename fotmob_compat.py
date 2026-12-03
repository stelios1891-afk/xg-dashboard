# -*- coding: utf-8 -*-
"""fotmob_compat.py — FotMob χωρις το κλειδι «x-mas» (1/12/2026, Στελιος: «φτιαξ' τα»).
Απο 1/12 το api του FotMob (www.fotmob.com/api/data/...) απανταει 401 «x-mas-rejected: missing» σε οποιον δεν στελνει
το κρυφο υπογεγραμμενο κλειδι. Η ΙΔΙΑ πληροφορια ερχεται μεσα στην κανονικη σελιδα (script __NEXT_DATA__ → props.pageProps):
  leagues?id=X&season=S      → /leagues/X/fixtures/x?season=S      (pageProps = ιδια δομη: fixtures, table, details, …)
  matchDetails?matchId=X     → /match/X                            (pageProps = general, header, content, …)
  teams?id=X                 → /teams/X/overview/x                 (pageProps.fallback['team-X'])
  playerData?id=X            → /players/X/x                        (pageProps.data ή fallback['player:X'])
Με το `import fotmob_compat` (μια φορα, οπουδηποτε στη διεργασια) το urllib.request.urlopen και το requests ΜΟΝΑ τους:
πρωτα ρωτανε το api κανονικα· αν το FotMob αρνηθει (401/403) φερνουν τη σελιδα και επιστρεφουν το JSON της σαν να ηταν
η απαντηση του api. Κανενα αλλο script δεν χρειαζεται αλλαγη. Οτιδηποτε αλλο (αλλα sites) δεν αγγιζεται."""
import io, re, json, time, urllib.request, urllib.parse, urllib.error

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
_API = re.compile(r'^https?://(?:www\.)?fotmob\.com/api/data/(leagues|matchDetails|teams|playerData)\?(.*)$')
_ORIG_URLOPEN = getattr(urllib.request.urlopen, '_fotmob_orig', urllib.request.urlopen)
_STATS = {'api_ok': 0, 'page': 0}


def page_path(url):
    """api URL → διαδρομη σελιδας (None αν δεν ειναι api του FotMob που ξερουμε)."""
    m = _API.match(url or '')
    if not m:
        return None
    kind, q = m.group(1), urllib.parse.parse_qs(m.group(2))
    one = lambda k: (q.get(k) or [''])[0]
    if kind == 'leagues':
        s = one('season')
        return f"/leagues/{one('id')}/fixtures/x" + (f"?season={urllib.parse.quote(s, safe='')}" if s else '')
    if kind == 'matchDetails':
        return f"/match/{one('matchId')}"
    if kind == 'teams':
        return f"/teams/{one('id')}/overview/x"
    return f"/players/{one('id')}/x"


def match_fresh(mid, tries=2):
    """3/12/2026 (Στελιος: «ναι, μονο στις ενδεκαδες»): ΦΡΕΣΚΙΑ σελιδα ματς. Η σελιδα /match/X σερβιρεται απο αποθηκευμενο αντιγραφο
    (CloudFront, max-age=3600) → το απλο αιτημα μπορει να ειναι ως 60′ παλιο (2/12: επισημη ενδεκαδα Barcelona-Atletico 36′ αργοτερα).
    Με μια παραμετρο που αλλαζει καθε φορα το αντιγραφο παρακαμπτεται. ΜΟΝΟ για το παραθυρο ενδεκαδων (lineup_window)."""
    return page_json(f'https://www.fotmob.com/api/data/matchDetails?matchId={mid}', tries=tries, fresh=True)


def page_json(url, tries=3, fresh=False):
    """Το JSON που θα εδινε το api, απο τη σελιδα. fresh=True → παρακαμψη του αποθηκευμενου αντιγραφου (βλ. match_fresh)."""
    path = page_path(url)
    if fresh:
        path += ('&' if '?' in path else '?') + f'_={int(time.time() * 1000)}'
    kind = _API.match(url).group(1)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request('https://www.fotmob.com' + path, headers={'User-Agent': UA, 'Accept': 'text/html'})
            html = _ORIG_URLOPEN(req, timeout=40).read().decode('utf-8', 'replace')
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
            if not m:
                raise RuntimeError('FotMob σελιδα χωρις __NEXT_DATA__')
            pp = json.loads(m.group(1))['props']['pageProps']
            if kind == 'teams':
                fb = pp.get('fallback') or {}
                pp = next((v for k, v in fb.items() if k.startswith('team-')), pp)
            elif kind == 'playerData':
                fb = pp.get('fallback') or {}
                pp = pp.get('data') or next((v for k, v in fb.items() if k.startswith('player:')), pp)
            _STATS['page'] += 1
            return pp
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


class _Resp(io.BytesIO):
    """Ελαχιστη «απαντηση» για οσους διαβαζουν urlopen(...).read() / with ... as r."""
    def __init__(self, data, url):
        super().__init__(data)
        self.status = self.code = 200
        self.url = url
        self.headers = {'Content-Type': 'application/json'}

    def getcode(self):
        return 200

    def geturl(self):
        return self.url

    def info(self):
        return self.headers


def _urlopen(url, *a, **kw):
    u = url.full_url if isinstance(url, urllib.request.Request) else str(url)
    if not _API.match(u):
        return _ORIG_URLOPEN(url, *a, **kw)
    try:
        r = _ORIG_URLOPEN(url, *a, **kw)
        _STATS['api_ok'] += 1
        return r
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise
    return _Resp(json.dumps(page_json(u), ensure_ascii=False).encode('utf-8'), u)


_urlopen._fotmob_orig = _ORIG_URLOPEN
urllib.request.urlopen = _urlopen

try:
    import requests
    _ORIG_REQ = getattr(requests.Session.request, '_fotmob_orig', requests.Session.request)

    def _request(self, method, url, *a, **kw):
        r = _ORIG_REQ(self, method, url, *a, **kw)
        if method.upper() == 'GET' and r.status_code in (401, 403) and _API.match(str(url)):
            data = json.dumps(page_json(str(url)), ensure_ascii=False).encode('utf-8')
            r.status_code, r._content, r.encoding = 200, data, 'utf-8'
            r.headers['Content-Type'] = 'application/json'
        elif _API.match(str(url)) and r.status_code == 200:
            _STATS['api_ok'] += 1
        return r

    _request._fotmob_orig = _ORIG_REQ
    requests.Session.request = _request
except Exception:
    pass
