#!/usr/bin/env python3
"""Self test for tools/check_frozen.py, tools/check_lane.py, tools/ship_check.py, the page fingerprint of
tools/build_sitemap.py (what moves a sitemap lastmod) and its never backwards rule (later()), the conflict rules of tools/merge_main.py, the body components
tools/check_pages.py allows per section (tables on advisory pages, 2026-11-29) and the content gates of tools/check_site.py
(entities, locked, room-word, banned, bridge: a broken fixture fails, a clean one passes). Needs git, touches nothing here:
it builds a small repo in a temp folder and opens each case as a branch on it, and checks the page cases from a temp folder.

    python3 tools/test_gate_checks.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
from ship_check import decide

GA = ('<script async src="https://www.googletagmanager.com/gtag/js?id=G-4300MN0Q97"></script>'
      "<script>window.dataLayer=[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-4300MN0Q97');</script>")
PAGE = '<html><head><title>Old</title>' + GA + '</head><body><script>gtag("event","write_open")</script><p>Words</p></body></html>\n'
STUB = '<html><head><meta http-equiv="refresh" content="0; url=/about/"><meta name="robots" content="noindex"><script>location.replace("/about/");</script></head></html>\n'
VARIANT = {'id': 'hotels', 'path': 'hotels', 'intro': {'line_en': 'Agreed line.', 'line_he': 'Agreed he.', 'statement_en': 'Support.'}}
BASE = {
    'index.html': PAGE,
    'hotels/index.html': PAGE,
    'guide/frozen-one/index.html': PAGE,
    'about-old/index.html': STUB,
    'content/FROZEN.json': '[]\n',
    'content/pages/frozen-one.json': json.dumps({'path': 'guide/frozen-one', 'title_en': 'T'}),
    'content/variants/hotels.json': json.dumps(VARIANT),
    'tools/sitemap-lastmod.json': '{}\n',
    'tools/x.py': 'x = 1\n',
    'museum/tools/y.py': 'y = 1\n',
    'CNAME': 'stavtheodor.com\n',
    'readme.md': 'Mentions noindex and G-4300MN0Q97.\n',
    'content/locked-phrases.json': '[]\n',
    'content/banned-phrases.json': '[]\n',
    'content/keyword-map.json': json.dumps({'_source': 'export', '/a/': 'art advisor', '/b/': 'art consultant'}),
}
KEYWORDS = json.loads(BASE['content/keyword-map.json'])
FREEZE = {'content/FROZEN.json': '["/guide/frozen-one/", "/"]\n'}


def variant(**intro):
    return json.dumps({**VARIANT, 'intro': {**VARIANT['intro'], **intro}})


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def git(cwd, *args):
    r = run('git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', *args, cwd=cwd)
    if r.returncode:
        raise RuntimeError(f'git {args}: {r.stderr}')
    return r.stdout.strip()


def write(repo, files):
    for path, text in files.items():
        full = os.path.join(repo, path)
        if text is None:
            os.remove(full)
        else:
            os.makedirs(os.path.dirname(full) or repo, exist_ok=True)
            with open(full, 'w', encoding='utf-8') as f:
                f.write(text)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '--allow-empty', '-m', 'change')
    return git(repo, 'rev-parse', 'HEAD')


class Repo:
    def __init__(self, folder, files):
        self.path = folder
        self.n = 0
        git(folder, 'init', '-q', '-b', 'main')
        self.base = write(folder, files)

    def check(self, script, files, labels=('auto-ship',)):
        """Opens files as a PR on the base, runs the script, returns (exit code, output)."""
        self.n += 1
        git(self.path, 'checkout', '-q', '-b', f'case-{self.n}', self.base)
        head = write(self.path, files)
        event = os.path.join(self.path, '.git', f'event-{self.n}.json')
        with open(event, 'w', encoding='utf-8') as f:
            json.dump({'pull_request': {'labels': [{'name': x} for x in labels],
                                        'base': {'sha': self.base, 'ref': 'main'}, 'head': {'sha': head}}}, f)
        r = run(sys.executable, os.path.join(TOOLS, script), '--event', event, cwd=self.path)
        git(self.path, 'checkout', '-q', 'main')
        return r.returncode, r.stdout + r.stderr


# (name, files changed, labels, should it pass, text the output must carry)
LABEL_ONLY = ('auto-ship',)
LANE = [
    ('title edit next to the tag', {'hotels/index.html': PAGE.replace('Old', 'New')}, LABEL_ONLY, True, 'inside the lane'),
    ('the frozen lastmod seed', {'tools/sitemap-lastmod.json': '{"a": 1}\n'}, LABEL_ONLY, False, 'outside the lane'),
    ('new page with the site tag', {'new-page/index.html': PAGE}, LABEL_ONLY, True, 'inside the lane'),
    ('event tweak in another script', {'hotels/index.html': PAGE.replace('write_open', 'write_close')}, LABEL_ONLY, True, 'inside the lane'),
    ('docs that mention the tag', {'readme.md': 'noindex G-4300MN0Q97 http-equiv refresh\n'}, LABEL_ONLY, True, 'inside the lane'),
    ('variant, a field beside the line', {'content/variants/hotels.json': variant(statement_en='New support.')}, LABEL_ONLY, True, 'inside the lane'),
    ('no label: anything goes', {'.github/workflows/a.yml': 'x: 1\n', 'CNAME': 'other.com\n'}, ('other',), True, 'no auto-ship label'),
    ('workflow', {'.github/workflows/a.yml': 'x: 1\n'}, LABEL_ONLY, False, 'outside the lane'),
    ('tools', {'tools/x.py': 'x = 2\n'}, LABEL_ONLY, False, 'tools/x.py: outside the lane'),
    ('museum tools', {'museum/tools/y.py': 'y = 2\n'}, LABEL_ONLY, False, 'outside the lane'),
    ('CNAME', {'CNAME': 'other.com\n'}, LABEL_ONLY, False, 'CNAME: outside the lane'),
    ('lifting a freeze', {'content/FROZEN.json': '["a"]\n'}, LABEL_ONLY, False, 'outside the lane'),
    ('GA id', {'hotels/index.html': PAGE.replace('G-4300MN0Q97', 'G-AAAAAAAAAA')}, LABEL_ONLY, False, 'Google Analytics tag'),
    ('GA removed', {'hotels/index.html': PAGE.replace(GA, '')}, LABEL_ONLY, False, 'Google Analytics tag'),
    ('new page, another id', {'new-page/index.html': PAGE.replace('G-4300MN0Q97', 'G-AAAAAAAAAA')}, LABEL_ONLY, False, 'another analytics id'),
    ('noindex added', {'hotels/index.html': PAGE.replace('<title>', '<meta name="robots" content="noindex"><title>')}, LABEL_ONLY, False, 'noindex'),
    ('noindex removed', {'about-old/index.html': STUB.replace('<meta name="robots" content="noindex">', '')}, LABEL_ONLY, False, 'noindex'),
    ('new page with noindex', {'new-page/index.html': PAGE.replace('<title>', '<meta content="noindex" name="robots"><title>')}, LABEL_ONLY, False, 'noindex'),
    ('redirect target', {'about-old/index.html': STUB.replace('/about/', '/contact/')}, LABEL_ONLY, False, 'a redirect'),
    ('new redirect', {'moved/index.html': '<meta http-equiv="refresh" content="0; url=/x/">'}, LABEL_ONLY, False, 'a redirect'),
    ('page deleted', {'hotels/index.html': None}, LABEL_ONLY, False, 'deletes a page'),
    ('opening line', {'content/variants/hotels.json': variant(line_en='A search line.')}, LABEL_ONLY, False, 'W12'),
    ('opening line, Hebrew', {'content/variants/hotels.json': variant(line_he='Other.')}, LABEL_ONLY, False, 'W12'),
    ('new buyer page', {'content/variants/new.json': json.dumps(VARIANT)}, LABEL_ONLY, False, 'W12'),
    ('locked phrases list', {'content/locked-phrases.json': '[{"id": "x"}]\n'}, LABEL_ONLY, False, 'locked-phrases.json: outside the lane'),
    ('banned phrases list', {'content/banned-phrases.json': '[{"id": "x"}]\n'}, LABEL_ONLY, False, 'banned-phrases.json: outside the lane'),
    ('keyword map gains a key', {'content/keyword-map.json': json.dumps({**KEYWORDS, '/c/': 'art curator'})}, LABEL_ONLY, True, 'inside the lane'),
    ('keyword map changes a value', {'content/keyword-map.json': json.dumps({**KEYWORDS, '/a/': 'art consultant'})}, LABEL_ONLY, False, "changes the key '/a/'"),
    ('keyword map loses a key', {'content/keyword-map.json': json.dumps({k: v for k, v in KEYWORDS.items() if k != '/b/'})}, LABEL_ONLY, False, "removes the key '/b/'"),
    ('keyword map deleted', {'content/keyword-map.json': None}, LABEL_ONLY, False, 'deletes the keyword map'),
    ('keyword map broken', {'content/keyword-map.json': '{"a": '}, LABEL_ONLY, False, 'deletes the keyword map or leaves it unreadable'),
    ('keyword map, no label', {'content/keyword-map.json': '{}'}, ('other',), True, 'no auto-ship label'),
]
FROZEN = [
    ('other page', {'hotels/index.html': PAGE.replace('Old', 'New')}, True, 'none changed'),
    ('frozen built page', {'guide/frozen-one/index.html': PAGE.replace('Old', 'New')}, False, 'frozen page /guide/frozen-one'),
    ('frozen source', {'content/pages/frozen-one.json': json.dumps({'path': 'guide/frozen-one', 'title_en': 'New'})}, False, 'frozen page /guide/frozen-one'),
    ('homepage', {'index.html': PAGE.replace('Old', 'New')}, False, 'frozen page /'),
    ('lift the freeze and edit in one PR', {'content/FROZEN.json': '[]\n', 'guide/frozen-one/index.html': PAGE.replace('Old', 'New')}, False, 'frozen page /guide/frozen-one'),
    ('list broken', {'content/FROZEN.json': '{"a": 1}\n'}, False, 'not a list of strings'),
]
SHA = 'a' * 40
REPO = 'owner/site'
GREEN = {'check_runs': [{'conclusion': 'success'}]}
OLD_MAIN = {'commit': {'committer': {'date': '2026-11-02T10:00:00Z'}}}
GATE_AT = '2026-11-02T11:00:00Z'


def runs(*conclusions):
    """Gate check runs on one commit, oldest first, one minute apart, listed newest first as the API may return them."""
    return {'check_runs': [{'id': 100 + i, 'started_at': f'2026-11-02T10:{50 + i}:00Z', 'conclusion': c,
                            'status': 'completed' if c else 'in_progress'} for i, c in enumerate(conclusions)][::-1]}


def pr(**over):
    base = {'number': 7, 'state': 'open', 'draft': False, 'labels': [{'name': 'auto-ship'}],
            'head': {'sha': SHA, 'repo': {'full_name': REPO}}, 'base': {'ref': 'main'}}
    return {**base, **over}


SHIP = [
    ('clean', [pr()], GREEN, OLD_MAIN, 'ship'),
    ('draft', [pr(draft=True)], GREEN, OLD_MAIN, 'skip'),
    ('draft field missing', [{k: v for k, v in pr().items() if k != 'draft'}], GREEN, OLD_MAIN, 'skip'),
    ('no label', [pr(labels=[{'name': 'other'}])], GREEN, OLD_MAIN, 'skip'),
    ('fork', [pr(head={'sha': SHA, 'repo': {'full_name': 'someone/site'}})], GREEN, OLD_MAIN, 'skip'),
    ('fork deleted', [pr(head={'sha': SHA, 'repo': None})], GREEN, OLD_MAIN, 'skip'),
    ('closed', [pr(state='closed')], GREEN, OLD_MAIN, 'skip'),
    ('head moved', [pr(head={'sha': 'b' * 40, 'repo': {'full_name': REPO}})], GREEN, OLD_MAIN, 'skip'),
    ('other base', [pr(base={'ref': 'release'})], GREEN, OLD_MAIN, 'skip'),
    ('two PRs on one head', [pr(), pr(number=8)], GREEN, OLD_MAIN, 'skip'),
    ('no PR', [], GREEN, OLD_MAIN, 'skip'),
    ('gate red', [pr()], {'check_runs': [{'conclusion': 'failure'}]}, OLD_MAIN, 'skip'),
    ('gate running', [pr()], {'check_runs': [{'conclusion': None}]}, OLD_MAIN, 'skip'),
    ('gate missing', [pr()], {'check_runs': []}, OLD_MAIN, 'skip'),
    ('main moved', [pr()], GREEN, {'commit': {'committer': {'date': '2026-11-02T12:00:00Z'}}}, 'stale'),
    ('cancelled duplicate, newer run green', [pr()], runs('cancelled', 'success'), OLD_MAIN, 'ship'),
    ('older run green, newest red', [pr()], runs('success', 'failure'), OLD_MAIN, 'skip'),
    ('only cancelled runs', [pr()], runs('cancelled', 'cancelled'), OLD_MAIN, 'skip'),
    ('older run green, newest cancelled', [pr()], runs('success', 'cancelled'), OLD_MAIN, 'skip'),
    ('older run green, newest running', [pr()], runs('success', None), OLD_MAIN, 'skip'),
    ('older run red, newest green (a rerun)', [pr()], runs('failure', 'success'), OLD_MAIN, 'ship'),
    ('older run green, newer run queued', [pr()], {'check_runs': [{'id': 9, 'started_at': None, 'status': 'queued', 'conclusion': None},
                                                                  {'id': 8, 'started_at': '2026-11-02T10:58:00Z', 'conclusion': 'success'}]}, OLD_MAIN, 'skip'),
    ('same start, the higher id decides', [pr()], {'check_runs': [{'id': 9, 'started_at': '2026-11-02T10:58:00Z', 'conclusion': 'success'},
                                                                   {'id': 8, 'started_at': '2026-11-02T10:58:00Z', 'conclusion': 'cancelled'}]}, OLD_MAIN, 'ship'),
]


# (name, page before, page after, same fingerprint): only a change a reader or a crawler gets may move a lastmod
WRAP_P = '<html><body><nav>Menu</nav><p>Art advisor in Tenafly, New Jersey, for New York.</p>%s</body></html>'
MAIN_P = ('<html><head><title>T</title><script type="application/ld+json">%s</script></head>'
          '<body><nav>Menu</nav><main><p>Art advisor in %s.</p></main><footer>F</footer></body></html>')
FINGERPRINT = [
    ('a no-wrap span around words is markup only', WRAP_P % '',
     WRAP_P.replace('New Jersey', '<span class="nw">New Jersey</span>') % '', True),
    ('an em around words is markup only', WRAP_P % '', WRAP_P.replace('Tenafly', '<em>Tenafly</em>') % '', True),
    ('a class change is markup only', WRAP_P % '', WRAP_P.replace('<p>', '<p class="lead">') % '', True),
    ('the nav and a cache buster are chrome', WRAP_P % '<img src="/a.webp?v=1" alt="A">',
     WRAP_P.replace('Menu', 'Other') % '<img src="/a.webp?v=2" alt="A">', True),
    ('a word changed', WRAP_P % '', WRAP_P.replace('Tenafly', 'Closter') % '', False),
    ('a word added inside a span', WRAP_P.replace('New Jersey', '<span class="nw">New Jersey</span>') % '',
     WRAP_P.replace('New Jersey', '<span class="nw">New Jersey state</span>') % '', False),
    ('a link added around words', WRAP_P % '', WRAP_P.replace('Tenafly', '<a href="/tenafly/">Tenafly</a>') % '', False),
    ('a link target changed', WRAP_P % '<a href="/a/">Read</a>', WRAP_P % '<a href="/b/">Read</a>', False),
    ('alt text changed', WRAP_P % '<img src="/a.webp" alt="A">', WRAP_P % '<img src="/a.webp" alt="B">', False),
    ('a paragraph break still counts as a space', '<p>one</p><p>two</p>', '<p>onetwo</p>', False),
    ('a space lost between inline tags', '<p>one <span>two</span></p>', '<p>one<span>two</span></p>', False),
    ('the head and its JSON-LD sit outside main', MAIN_P % ('{"a": 1}', 'Tenafly'), MAIN_P % ('{"a": 2}', 'Tenafly'), True),
    ('a word inside main changed', MAIN_P % ('{"a": 1}', 'Tenafly'), MAIN_P % ('{"a": 1}', 'Closter'), False),
]


def fingerprint_cases():
    """[(name, ok)] for FINGERPRINT. build_sitemap moves into the repo root on import, so the folder is put back."""
    here = os.getcwd()
    try:
        from build_sitemap import fingerprint
    finally:
        os.chdir(here)
    return [(name, (fingerprint(a) == fingerprint(b)) == same) for name, a, b, same in FINGERPRINT]


# (name, history date, seed date, the lastmod that must win): a lastmod never goes backwards (2026-11-29)
LATER = [
    ('history earlier than the seed keeps the seed date', '2026-11-28T10:00:00-05:00', '2026-11-29T19:29:36-05:00',
     '2026-11-29T19:29:36-05:00'),
    ('history later than the seed takes the history date', '2026-11-30T09:00:00-05:00', '2026-11-29T19:29:36-05:00',
     '2026-11-30T09:00:00-05:00'),
    ('a date only seed later than the history date stays date only', '2026-11-27T23:00:00-05:00', '2026-11-28',
     '2026-11-28'),
    ('history later the same day beats a date only seed', '2026-11-28T08:00:00-05:00', '2026-11-28',
     '2026-11-28T08:00:00-05:00'),
    ('offsets are compared as times, not as text', '2026-11-01T01:30:00-05:00', '2026-11-01T01:45:00-04:00',
     '2026-11-01T01:30:00-05:00'),
    ('a URL the seed never knew takes the history date', '2026-11-28T10:00:00-05:00', None,
     '2026-11-28T10:00:00-05:00'),
]


def later_cases():
    """[(name, ok)] for LATER: build_sitemap.later(), the rule for a URL whose seed fingerprint no longer matches."""
    here = os.getcwd()
    try:
        from build_sitemap import later
    finally:
        os.chdir(here)
    return [(name, later(h, seed) == want) for name, h, seed, want in LATER]


E = lambda fp, lm: {'fp': fp, 'lastmod': lm}  # noqa: E731
BASE_STORE = {'/a/': E('a0', '2026-11-01T10:00:00-05:00'), '/b/': E('b0', '2026-11-01T10:00:00-05:00'),
              '/c/': E('c0', '2026-11-01T10:00:00-05:00')}
LOG_HEAD = '# Rules\n\n1. Pull first.\n\n## 7. Work Log (append-only, newest first, one line per change)\n'
LOG_BASE = LOG_HEAD + '- 2026-11-27 (ET) | old line.\n'


def merge_cases():
    """[(name, ok)] for tools/merge_main.py: the store merge and the Work Log merge."""
    from merge_main import merge_store, merge_work_log
    ours = {**BASE_STORE, '/a/': E('a1', '2026-11-28T09:00:00-05:00'), '/c/': E('c1', '2026-11-28T09:00:00-05:00')}
    theirs = {**BASE_STORE, '/b/': E('b2', '2026-11-28T08:00:00-05:00'), '/c/': E('c2', '2026-11-28T11:00:00-05:00'),
              '/d/': E('d2', '2026-11-28T08:00:00-05:00')}
    del theirs['/a/']
    got = merge_store(BASE_STORE, ours, theirs)
    out = [('store: a URL only ours changed keeps ours, even when theirs dropped it', got.get('/a/') == ours['/a/']),
           ('store: a URL only theirs changed takes theirs', got.get('/b/') == theirs['/b/']),
           ('store: a URL both changed takes the later lastmod', got.get('/c/') == theirs['/c/']),
           ('store: a URL only theirs added is kept', got.get('/d/') == theirs['/d/']),
           ('store: a URL theirs dropped and ours left alone is dropped',
            '/b/' not in merge_store(BASE_STORE, BASE_STORE, {k: v for k, v in BASE_STORE.items() if k != '/b/'}))]
    mine = LOG_HEAD + '- 2026-11-28 (ET) | mine.\n- 2026-11-27 (ET) | old line.\n'
    main_ = LOG_HEAD + '- 2026-11-28 (ET) | main.\n- 2026-11-27 (ET) | old line.\n'
    text, ok = merge_work_log(mine, LOG_BASE, main_)
    out.append(('work log: both new lines kept, ours on top',
                ok and text == LOG_HEAD + '- 2026-11-28 (ET) | mine.\n- 2026-11-28 (ET) | main.\n- 2026-11-27 (ET) | old line.\n'))
    _, ok = merge_work_log(LOG_BASE.replace('Pull first.', 'Pull first, always.'), LOG_BASE,
                           LOG_BASE.replace('Pull first.', 'Pull first, then read.'))
    out.append(('work log: a conflict outside the log is left for a person', not ok))
    _, ok = merge_work_log(LOG_BASE.replace('old line.', 'old line, fixed.'), LOG_BASE,
                           LOG_BASE.replace('old line.', 'old line, amended.'))
    out.append(('work log: an existing line edited on both sides is left for a person', not ok))
    return out


FILLER = '<p>' + 'word ' * 600 + '</p>'
CAP = '<figcaption><span class="fig-n">Table 1</span><span>How they compare</span></figcaption>'
GRID = '<thead><tr><th>Aspect</th><th>Usual</th></tr></thead><tbody><tr><th>One</th><td>two three</td></tr></tbody>'
TABLE = f'<figure class="tbl">{CAP}<div class="tbl-x"><table>{GRID}</table></div></figure>'  # 5 cell words
TABLE_CAPTION = f'<figure class="tbl">{CAP}<div class="tbl-x"><table><caption>A caption of six words here</caption>{GRID}</table></div></figure>'
MARKET = {'read': '2026-12-04', 'sources': [{'name': n, 'url': f'https://{n}.example/'} for n in ('a', 'b', 'c')]}
MARKET_BODY = ('<p>' + 'word ' * 950 + '</p><p>Prints ran from $250 to $2,500 at the fair.</p><p>Sources: '
               + ', '.join(f'<a href="https://{n}.example/">{n}</a>' for n in ('a', 'b', 'c')) + '.</p>')
# (name, section, body, want exit 0, text the output must hold, text it must not hold[, extra page keys])
PAGES = [
    ('an advisory page may carry a comparison table', 'advisory', FILLER + TABLE_CAPTION, True, 'OK (605 en words', 'disallowed'),
    ('an advisory table counts its cells, not its captions, like a guide', 'advisory', FILLER + TABLE, True, 'OK (605 en words', ''),
    ('a guide counts the same table the same way', 'guide', FILLER + TABLE, False, 'body_en 605 words', 'disallowed'),
    ('an advisory page still has no aside or guide note', 'advisory', FILLER + '<aside class="cnote"><p>Note.</p></aside>', False,
     "disallowed tags: ['aside']", ''),
    ('an advisory page still has no guide classes beyond the table', 'advisory', FILLER + TABLE.replace('"tbl"', '"tbl dia"'), False,
     "class not allowed on an advisory page: ['dia']", ''),
    ('an advisory class needs double quotes', 'advisory', FILLER + TABLE.replace('class="tbl-x"', "class='tbl-x'"), False,
     'write class attributes in double quotes', ''),
    ('a project page still has no table', 'projects', '<p>' + 'word ' * 300 + '</p>' + TABLE, False, 'disallowed tags', ''),
    ('a project page still has no class', 'projects', '<p class="tbl">' + 'word ' * 300 + '</p>', False, 'has style/class/script', ''),
    # a market price guide (site rule M2, 2026-11-28 night): sourced market prices in dollars, never a fee
    ('a guide with no market_data still fails a dollar figure', 'guide', MARKET_BODY, False, "a fee or $ figure ('$2'", ''),
    ('a guide with market_data may state sourced market prices', 'guide', MARKET_BODY, True, 'OK (', '', {'market_data': MARKET}),
    ('a market guide still fails a dollar figure in a fee sentence', 'guide', MARKET_BODY + '<p>Advisors charge a fee of $500.</p>',
     False, "a fee or $ figure ('$5'", '', {'market_data': MARKET}),
    ('market_data needs its sources linked from the body', 'guide', MARKET_BODY.replace('href="https://c.example/"', 'href="/x/"'),
     False, 'not linked from body_en', '', {'market_data': MARKET}),
    ('market_data is for guide pages only', 'advisory', FILLER + '<p>Prints ran from $250.</p>', False, 'market_data: a guide page only',
     '', {'market_data': MARKET}),
]


def page_cases():
    """[(name, ok, output)] for tools/check_pages.py: tables on advisory pages (2026-11-29), each case a page JSON in a temp
    folder, checked from the repo root."""
    out = []
    with tempfile.TemporaryDirectory() as d:
        for i, case in enumerate(PAGES):
            name, section, body, passes, want, avoid = case[:6]
            f = os.path.join(d, f'p{i}.json')
            page = {'path': f'{section}/t', 'section': section, 'title_en': 'T', 'meta_description': 'M',
                    'lead_en': 'L', 'body_en': body, 'related': ['a', 'b']}
            page.update(case[6] if len(case) > 6 else {})
            with open(f, 'w', encoding='utf-8') as fh:
                json.dump(page, fh, ensure_ascii=False)
            r = run(sys.executable, os.path.join(TOOLS, 'check_pages.py'), f, cwd=os.path.dirname(TOOLS))
            text = r.stdout + r.stderr
            out.append((name, (r.returncode == 0) == passes and want in text and not (avoid and avoid in text), text))
    return out


def site_gates():
    """The pure gate functions of tools/check_site.py: the file up to its marker, run without the scans below it."""
    path = os.path.join(TOOLS, 'check_site.py')
    src = open(path, encoding='utf-8').read()
    marker = '# ---- end of the pure gate functions'
    if marker not in src:
        raise SystemExit(f'{path}: the marker {marker!r} is gone, so the content gates cannot be tested')
    ns = {'__name__': 'check_site_gates'}
    exec(compile(src.split(marker)[0], path, 'exec'), ns)
    return ns


ROOT_DIR = os.path.dirname(TOOLS)
LINE = 'Strong law firms need a strong entrance.'
LOCK = [{'id': 'law-en', 'text': LINE, 'where': ['src.json', 'page.html'], 'lang': 'en', 'source': 'Ron, 2026-09-28'}]
HREF = re.compile(r'<a\b[^>]*\bhref="(/[^"#?]*)')  # site_chrome.INTERNAL_HREF
OWN = ('/radar/', '/images/', '/videos/')  # site_chrome.POST_OWN_PATHS
INDEXED = {'/art-consultant-tenafly-nj/', '/advisory/a/', '/projects/closter/'}


def bridge(target, line=True, href=None):
    b = {'target': target}
    if line:
        h = href or target
        b.update(line_en=f'See <a href="{h}">my page</a>.', line_he=f'<a href="{h}">עמוד</a>.')
    return {'post': {'bridge': b}}


def content_gate_cases():
    """[(gate, name, ok)]: each new gate of tools/check_site.py on a broken fixture (it must fail) and a clean one."""
    g = site_gates()
    rules = json.load(open(os.path.join(ROOT_DIR, 'content', 'banned-phrases.json'), encoding='utf-8'))
    locked = json.load(open(os.path.join(ROOT_DIR, 'content', 'locked-phrases.json'), encoding='utf-8'))
    ent, lock, room, ban, brd = g['entity_faults'], g['locked_faults'], g['room_faults'], g['banned_faults'], g['bridge_faults']
    files = {'src.json': json.dumps({'line_en': LINE}), 'page.html': f'<p class="serif intro-line"><span>{LINE}</span></p>'}

    def reader(over):
        return lambda place: {**files, **over}.get(place)
    out = [
        ('entities', 'the #44 shape, a tag inside the entity', bool(ent('<p>קולאז&#<span lang="en" dir="ltr">x27</span>;י</p>'))),
        ('entities', 'an entity escaped twice shows as &#x27;', bool(ent('<p>Stav&amp;#x27;s</p>'))),
        ('entities', 'a quote escaped twice', bool(ent('<p alt="&amp;quot;Big&amp;quot;">x</p>'))),
        ('entities', 'clean entities and a plain ampersand pass', not ent('<p>Stav&#x27;s Q&amp;A &amp; more</p><script>a="&#<"</script>')),
        ('locked', 'present in every place', not lock(LOCK, reader({}))),
        ('locked', 'one word changed in the source', bool(lock(LOCK, reader({'src.json': files['src.json'].replace('strong entrance', 'bold entrance')})))),
        ('locked', 'gone from the built page', bool(lock(LOCK, reader({'page.html': '<p>Other.</p>'})))),
        ('locked', 'a listed place that does not exist', bool(lock(LOCK, lambda place: None))),
        ('locked', 'an HTML-escaped copy on a page passes', not lock([{**LOCK[0], 'text': "Stav's line", 'where': ['p.html']}],
                                                                    lambda place: '<p>Stav&#x27;s line</p>')),
        ('locked', 'an entry without a source', bool(lock([{k: v for k, v in LOCK[0].items() if k != 'source'}], reader({})))),
        ('locked', 'content/locked-phrases.json is well formed', not lock(locked, lambda place: '\n'.join(e['text'] for e in locked))),
        ('room-word', 'the #95 heading, Room by room', bool(room('<h2 class="serif"><span data-l="en">Room by room, in detail</span></h2>'))),
        ('room-word', 'a lead that says the room', bool(room('<p class="lead"><span>Ten questions about the wall and the life of the room.</span></p>'))),
        ('room-word', 'an eyebrow', bool(room('<p class="eyebrow">Room by room</p>'))),
        ('room-word', 'search terms with room, showroom and body copy pass',
         not room('<h1>Dining room art</h1><h3>What art works in a waiting room?</h3><h2>A showroom</h2><p class="body">The room.</p>')),
        ('room-word', "Stav's post title on a card passes", not room('<h3>Three rooms in Chelsea</h3>', frozenset({'Three rooms in Chelsea'}))),
        ('banned', 'the #33 fee line', bool(ban('Each project is quoted on scope; I do not publish rates.', rules, 'en'))),
        ('banned', 'the #33 fee line in Hebrew', bool(ban('אני לא מפרסמת תעריפים.', rules, 'he'))),
        ('banned', 'the #51 claim, hotel collections in Tel Aviv', bool(ban('I build hotel collections in Tel Aviv.', rules, 'en'))),
        ('banned', 'the #51 claim in a title', bool(ban('<title>Boutique Hotel Art Consultant · NY, NJ, Tel Aviv</title>', rules, 'en'))),
        ('banned', 'the #53 claim, buy, lease, or commission', bool(ban('Companies buy, lease, or commission art.', rules, 'en'))),
        ('banned', 'true lines about Tel Aviv, leasing and the guide URL pass',
         not ban('Homes in Manhattan, New Jersey, Tel Aviv and Caesarea, hotels from Chengdu to Amman. I do not lease or rent art. '
                 '<a href="/guide/buy-lease-or-commission-office-art/">Buying vs commissioning office art, and how leasing compares</a>',
                 rules, 'en')),
        ('banned', 'a Hebrew rule does not read an English page', not ban('לקנות, לשכור או להזמין', rules, 'en')),
        ('banned', 'a rule without a scope', bool(ban('x', [{'id': 'x', 'pattern': 'x', 'source': 's'}], 'en'))),
        ('bridge', 'the #87 bridge to a project page', bool(brd(bridge('/projects/closter/'), INDEXED, HREF, OWN))),
        ('bridge', 'a target outside the sitemap', bool(brd(bridge('/advisory/gone/'), INDEXED, HREF, OWN))),
        ('bridge', 'a line linking another page', bool(brd(bridge('/advisory/a/', href='/advisory/b/'), INDEXED, HREF, OWN))),
        ('bridge', 'the Tenafly town page, a target alone and a link to a post pass',
         not brd({**bridge('/art-consultant-tenafly-nj/'), 'p2': {'bridge': {'target': '/advisory/a/'}},
                  'p3': {'bridge': {'target': '/advisory/a/', 'line_en': '<a href="/radar/x/">post</a> and <a href="/advisory/a/">page</a>',
                                    'line_he': '<a href="/advisory/a/">עמוד</a>'}}}, INDEXED, HREF, OWN)),
    ]
    return out


def main():
    bad = 0

    def report(ok, group, name, detail=''):
        nonlocal bad
        if not ok:
            bad += 1
            print(f'FAIL {group}: {name}\n{detail}')

    with tempfile.TemporaryDirectory() as d:
        os.mkdir(os.path.join(d, 'lane'))
        lane = Repo(os.path.join(d, 'lane'), BASE)
        for name, files, labels, passes, text in LANE:
            code, out = lane.check('check_lane.py', files, labels)
            report((code == 0) == passes and text in out, 'check_lane', name, out)
        os.mkdir(os.path.join(d, 'frozen'))
        frozen = Repo(os.path.join(d, 'frozen'), {**BASE, **FREEZE})
        for name, files, passes, text in FROZEN:
            code, out = frozen.check('check_frozen.py', files)
            report((code == 0) == passes and text in out, 'check_frozen', name, out)
        code, out = lane.check('check_frozen.py', {'hotels/index.html': PAGE.replace('Old', 'New')})
        report(code == 0 and 'nothing is frozen' in out, 'check_frozen', 'empty list', out)
        r = run(sys.executable, os.path.join(TOOLS, 'check_lane.py'), '--event', os.path.join(d, 'missing.json'), cwd=lane.path)
        report(r.returncode == 2, 'check_lane', 'no event fails closed', r.stdout + r.stderr)
    for name, pulls, checks, main_commit, want in SHIP:
        got = decide(REPO, SHA, pulls, checks, main_commit, GATE_AT)
        report(got[0] == want, 'ship_check', name, repr(got))
    for name, ok in fingerprint_cases():
        report(ok, 'build_sitemap fingerprint', name)
    for name, ok in later_cases():
        report(ok, 'build_sitemap later', name)
    merges = merge_cases()
    for name, ok in merges:
        report(ok, 'merge_main', name)
    pages = page_cases()
    for name, ok, text in pages:
        report(ok, 'check_pages', name, text)
    gates = content_gate_cases()
    for gate, name, ok in gates:
        report(ok, f'check_site {gate}', name)
    total = len(LANE) + len(FROZEN) + len(SHIP) + len(FINGERPRINT) + len(LATER) + len(merges) + len(pages) + len(gates) + 2
    print(f'test_gate_checks: {"OK" if not bad else "FAILED"}, {total - bad} of {total} cases')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
