#!/usr/bin/env python3
"""The wiring gate: is a new or changed page wired into the site the way content/PAGE-SPEC.md and the search card
ask (sitemap, llms.txt, its hub, schema, a unique title and description, one h1, an answer block, links in, and one
primary keyword of its own)? Run from anywhere:

    python3 tools/check_wiring.py [--base <git ref>] [--all] [--write-baseline] [--github-summary]

Selection. By default the indexable pages (English and Hebrew) that are new or changed between the merge base of
--base (default: $GATE_BASE_SHA, else origin/main) and the working tree, untracked files included:
  content/pages/<x>.json and content/variants/<x>.json select the page at their "path" and its Hebrew twin;
  content/posts.html selects every post whose article block changed (and its twin);
  a built <dir>/index.html selects itself, unless its only difference is a ?v= cache key (the theme.css line);
  a global input (GLOBAL_INPUTS: llms.txt, llms-full.txt, the sitemaps, content/keyword-map.json, site_chrome.py,
  this gate and its baseline) selects every page, because it can unwire a page whose own file did not change.
--all checks every indexable page. --write-baseline (with --all) writes tools/wiring-baseline.json. --github-summary
appends the failure and suggestion lines to $GITHUB_STEP_SUMMARY when that is set (a GitHub Actions step).

Rules (ids in RULES). Each page type has the rules in APPLIES; a rule that its author cannot satisfy for that type is a
type exemption, listed in EXEMPT_WHY, never baseline debt:
  sitemap        listed exactly once across sitemap-pages.xml and sitemap-radar.xml (the children of sitemap.xml)
  llms           its English address is a URL in llms.txt (a Hebrew twin is checked by its English parent)
  llms-full      a "URL: " line in llms-full.txt (tools/build_llms_full.py: content/pages sections and Art Radar posts)
  hub            linked from its hub (HUBS_BY_KIND; a Hebrew twin from the Hebrew hub); a guide also sits in exactly
                 one site_chrome.GUIDE_BUCKETS entry
  jsonld         at least one ld+json block, and every block parses
  title-unique   its <title> is shared by no other indexable page of the same language
  desc-unique    its meta description is shared by no other indexable page of the same language
  h1             exactly one <h1> in the built HTML
  answer         the answer block: <p class="lead"> in the page's <header> (articles, guides, hubs, contact),
                 <section class="plead"> (projects), or the first <p> of #guide .prose (buyer pages: guide.who),
                 or, since 2026-12-09, the C1 business pages' p.c-open-answer in #opener
  links-in       at least MIN_LINKS_IN distinct other indexable pages of the same language link to it editorially: from
                 the body without <script>, <style>, <nav> (the menu, the Guides panel, breadcrumbs), <header>, <footer>,
                 <dialog> (the Write to Stav pop-up), the author box, the reviews block, any <section> that is byte for
                 byte the same on CHROME_REPEAT or more pages, and the generated listing and rotation blocks
                 (GENERATED_BLOCKS: card grids, timelines, Next project, CTAs); hubs are never a source. An Art Radar
                 post keeps the loose count (listings and rotations included): AGENTS.md rule 19 ships Stav's posts on gate
  keyword        its English URL has a row in content/keyword-map.json (exported from the private map)
  keyword-unique no other URL in content/keyword-map.json has the same primary (case and spaces folded)

Output: one line per failure, "check_wiring: FAIL <url>: <rule>: <detail>", and for a links-in failure the five best
pages to link from. A (url, rule) pair in tools/wiring-baseline.json is printed as baseline and does not fail; a
page not in the baseline has no exemptions. Exit 1 on any failure outside the baseline, else
"check_wiring: OK (N pages checked, M baseline exceptions)".
Standard library only; reads site_chrome.GUIDE_BUCKETS (the build's own guide categories) and nothing else of the
build. check_site.py is not imported (it runs every gate at import), so the small helpers below repeat its logic.
"""
import argparse
import hashlib
import html as H
import json
import os
import re
import subprocess
import sys
import time

SITE = 'https://stavtheodor.com'
DEFAULT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = 'tools/wiring-baseline.json'
KEYWORD_MAP = 'content/keyword-map.json'
RULES = ('sitemap', 'llms', 'llms-full', 'hub', 'jsonld', 'title-unique', 'desc-unique', 'h1', 'answer', 'links-in',
         'keyword', 'keyword-unique')
MIN_LINKS_IN = 3
CHROME_REPEAT = 3
SKIP_DIRS = {'.git', 'museum', '_museum', '__pycache__', 'node_modules', '.perf', 'templates', 'content', 'tools',
             'images', 'videos', 'fonts', 'css', 'js'}
GLOBAL_INPUTS = ('llms.txt', 'llms-full.txt', 'sitemap.xml', 'sitemap-pages.xml', 'sitemap-radar.xml', KEYWORD_MAP,
                 'site_chrome.py', 'lang_split.py', 'tools/check_wiring.py', BASELINE)
SITEMAP_CHILDREN = ('sitemap-pages.xml', 'sitemap-radar.xml')
HUB_PATHS = ('advisory/index.html', 'projects/index.html', 'guide/index.html', 'radar/index.html')
LLMS_FULL_SECTIONS = ('local', 'area', 'advisory', 'partners', 'guide', 'projects')  # tools/build_llms_full.py ORDER

# Which hub lists a page of each kind (build-site-pages.py main(): /advisory/ carries the local, area and advisory
# pages; /projects/ the projects; /guide/ every guide by GUIDE_BUCKETS; build-post-pages.py: /radar/ every post;
# check_site variants: the homepage's #industries carries every buyer page).
HUBS_BY_KIND = {'guide': 'guide/index.html', 'advisory': 'advisory/index.html', 'local': 'advisory/index.html',
                'area': 'advisory/index.html', 'projects': 'projects/index.html', 'radar-post': 'radar/index.html',
                'buyer': 'index.html#industries'}
ALL = set(RULES)
APPLIES = {
    'home': ALL - {'hub', 'llms-full'},
    'hub': ALL - {'hub', 'llms-full'},
    'radar-hub': ALL - {'hub', 'llms-full', 'keyword', 'keyword-unique'},
    'radar-post': ALL - {'answer', 'keyword', 'keyword-unique'},
    'guide': ALL, 'advisory': ALL, 'local': ALL, 'area': ALL,
    'projects': ALL - {'keyword', 'keyword-unique'},
    'partners': ALL - {'hub'},
    'buyer': ALL - {'llms-full'},
    'other': ALL - {'hub', 'llms-full'},
}
EXEMPT_WHY = {
    'hub': 'home, hubs, Art Radar topic hubs, partner pages and about/contact/privacy have no hub that lists them',
    'llms-full': 'tools/build_llms_full.py covers only content/pages sections and Art Radar posts',
    'answer': 'an Art Radar post is Stav\'s own text, with no lead slot (AGENTS.md rule 19 ships her posts on gate)',
    'keyword': 'the map has one group row for projects and for Art Radar posts and hubs, no per-page row',
}


# ---------------------------------------------------------------- small HTML helpers

def read(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def strip_el(s, tag, cls=None):
    """s without every <tag ...>...</tag> (nesting of the same tag counted); cls: only elements whose class has it."""
    open_re = re.compile(r'<%s\b([^>]*)>' % tag, re.I)
    tok_re = re.compile(r'<(/?)%s\b[^>]*>' % tag, re.I)
    out, i = [], 0
    while True:
        m = open_re.search(s, i)
        while m and cls and cls not in (re.search(r'class="([^"]*)"', m.group(1)) or [None, ''])[1].split():
            m = open_re.search(s, m.end())
        if not m:
            out.append(s[i:])
            return ''.join(out)
        out.append(s[i:m.start()])
        depth, j = 0, m.start()
        for t in tok_re.finditer(s, m.start()):
            depth += -1 if t.group(1) else 1
            j = t.end()
            if depth == 0:
                break
        else:
            j = len(s)
        i = j


def top_sections(s):
    """The outermost <section>...</section> blocks of s, in order."""
    out = []
    tok = re.compile(r'<(/?)section\b[^>]*>', re.I)
    depth, start = 0, None
    for t in tok.finditer(s):
        if not t.group(1):
            if depth == 0:
                start = t.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                out.append(s[start:t.end()])
    return out


def body_of(s):
    i = s.find('<body')
    return s[i:] if i >= 0 else s


def content_region(s):
    """What a page links from on its own: the body minus the chrome (see links-in above), before the repeat filter."""
    b = body_of(s)
    for tag in ('script', 'style', 'template', 'noscript', 'nav', 'header', 'footer', 'dialog'):
        b = strip_el(b, tag)
    b = strip_el(b, 'aside', 'author-box')
    b = strip_el(b, 'div', 'reviews')
    return b


HREF = re.compile(r'<a\b[^>]*?\bhref="([^"]*)"', re.I)


def site_path(href):
    """'/x/y/' or 'https://stavtheodor.com/x/y/' -> 'x/y/index.html'; None for anything off site or not a page."""
    href = H.unescape(href)
    if href.startswith(SITE):
        href = href[len(SITE):] or '/'
    if not href.startswith('/') or href.startswith('//'):
        return None
    p = href.split('#')[0].split('?')[0]
    if not p.endswith('/'):
        return None
    return (p.strip('/') + '/index.html').lstrip('/') if p != '/' else 'index.html'


def is_he(path):
    return path == 'he/index.html' or path.endswith('/he/index.html')


def en_of(path):
    if path == 'he/index.html':
        return 'index.html'
    return path[:-len('he/index.html')] + 'index.html' if is_he(path) else path


def he_of(path):
    return 'he/index.html' if path == 'index.html' else path[:-len('index.html')] + 'he/index.html'


def url_of(path):
    d = os.path.dirname(path)
    return SITE + '/' + (d + '/' if d else '')


def norm_kw(s):
    return ' '.join(s.casefold().split())


# ---------------------------------------------------------------- the site model

class Site:
    def __init__(self, root, buckets=None):
        self.root = root
        self.buckets = buckets if buckets is not None else load_buckets(root)
        self.pages = {}  # path -> html
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith('.'))
            if 'index.html' in filenames:
                rel = os.path.relpath(os.path.join(dirpath, 'index.html'), root).replace(os.sep, '/')
                s = read(os.path.join(dirpath, 'index.html'))
                if '<html' not in s or 'http-equiv="refresh"' in s or re.search(r'name="robots" content="noindex', s):
                    continue
                self.pages[rel] = s
        self.kinds = self._kinds()

    def f(self, rel):
        return os.path.join(self.root, rel)

    def text(self, rel, default=''):
        return read(self.f(rel)) if os.path.exists(self.f(rel)) else default

    def _kinds(self):
        self.section_of, self.title_of_src = {}, {}
        pages_dir = self.f('content/pages')
        for name in sorted(os.listdir(pages_dir)) if os.path.isdir(pages_dir) else []:
            if name.endswith('.json'):
                try:
                    d = json.loads(read(os.path.join(pages_dir, name)))
                    self.section_of[d['path'].strip('/') + '/index.html'] = d.get('section', 'other')
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
        var_dir = self.f('content/variants')
        for name in sorted(os.listdir(var_dir)) if os.path.isdir(var_dir) else []:
            if name.endswith('.json'):
                try:
                    self.section_of[json.loads(read(os.path.join(var_dir, name)))['path'].strip('/') + '/index.html'] = 'buyer'
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
        self.post_slugs = set(re.findall(r'<article class="post[^"]*" id="([a-z0-9\-]+)">', self.text('content/posts.html')))
        try:
            radar = json.loads(self.text('content/radar.json', '{}'))
            self.radar_hubs = {t['slug'] for t in radar.get('topics', []) if t.get('hub')}
        except ValueError:
            self.radar_hubs = set()
        kinds = {}
        for p in self.pages:
            e = en_of(p)
            parts = e.split('/')
            if e == 'index.html':
                k = 'home'
            elif e in HUB_PATHS:
                k = 'hub'
            elif e in self.section_of:
                k = self.section_of[e]
            elif parts[0] == 'radar' and len(parts) == 3 and parts[1] in self.post_slugs:
                k = 'radar-post'
            elif parts[0] == 'radar' and len(parts) == 3 and parts[1] in self.radar_hubs:
                k = 'radar-hub'
            else:
                k = 'other'
            kinds[p] = k if k in APPLIES else 'other'
        return kinds

    # ---- shared lookups, computed once
    def sitemap_counts(self):
        locs = []
        for c in SITEMAP_CHILDREN:
            locs += re.findall(r'<loc>([^<]+)</loc>', self.text(c))
        counts = {}
        for loc in locs:
            counts[loc.strip()] = counts.get(loc.strip(), 0) + 1
        return counts

    def llms_urls(self):
        return {u.rstrip('.,;:') for u in re.findall(r'https://stavtheodor\.com/[^\s)\]>"]*', self.text('llms.txt'))}

    def llms_full_urls(self):
        return set(re.findall(r'^URL: (\S+)\s*$', self.text('llms-full.txt'), re.M))

    def keyword_map(self):
        try:
            d = json.loads(self.text(KEYWORD_MAP, '{}'))
        except ValueError:
            d = {}
        return {k: v for k, v in d.items() if not k.startswith('_') and isinstance(v, str)}

    def links(self, strict=True):
        """{target path: {source path}} over content regions, same language only, chrome sections removed.
        strict (the links-in rule for every page but an Art Radar post): editorial links only, see editorial()."""
        if not hasattr(self, '_links'):
            self._build_links()
        return self._links[strict]

    def _build_links(self):
        regions = {p: content_region(s) for p, s in self.pages.items()}
        seen = {}
        for p, r in regions.items():
            for sec in set(top_sections(r)):
                if HREF.search(sec):
                    h = (is_he(p), hashlib.sha1(sec.encode('utf-8')).hexdigest())
                    seen[h] = seen.get(h, 0) + 1
        self.chrome_sections = sum(1 for n in seen.values() if n >= CHROME_REPEAT)
        self._links, self.out_links = {False: {}, True: {}}, {False: {}, True: {}}
        for p, r in regions.items():
            for sec in set(top_sections(r)):
                if seen.get((is_he(p), hashlib.sha1(sec.encode('utf-8')).hexdigest()), 0) >= CHROME_REPEAT:
                    r = r.replace(sec, ' ')
            for strict in (False, True):
                if strict and self.kinds[p] in LISTING_KINDS:
                    continue  # a hub is a generated listing: never an editorial source (the hub rule covers it)
                region = editorial(r, en_of(p)) if strict else r
                targets = set()
                for href in HREF.findall(region):
                    t = site_path(href)
                    if t and t != p and t in self.pages and is_he(t) == is_he(p):
                        targets.add(t)
                self.out_links[strict][p] = targets
                for t in targets:
                    self._links[strict].setdefault(t, set()).add(p)


# The links-in rule counts editorial links only (coordinator, 2026-11-29): hubs are never a source (LISTING_KINDS), and
# these generated listing, rotation and call-to-action blocks are dropped from every page: the project card grids
# (More projects, the homepage and buyer #projects), a project's Next project link, Art Radar timelines (the From Art Radar strip, the archive, the
# homepage timeline), the homepage Advisory rows and #industries tiles, the about links rows, /about/'s Who I work
# with grid and its all-pages link list, the Write to Stav and thank-you blocks. A guide card grid (.gcards) counts
# only inside a guide's Read next (section.guide-next, from its related field) or a page's #guides strip (its guides
# field), where the page's own JSON chose the cards. Art Radar posts keep the loose count (AGENTS.md rule 19).
LISTING_KINDS = ('hub', 'radar-hub')
GENERATED_BLOCKS = ('timeline', 'grid3', 'rows', 'ind-grid', 'who-grid', 'about-links', 'cta-posts', 'ty-links',
                    'lead-write', 'cta', 'acts', 'next')
PAGE_LISTINGS = {'about/index.html': ('readnext',)}
EDITORIAL_CARDS = re.compile(r'<section\b[^>]*(?:class="[^"]*\bguide-next\b[^"]*"|id="guides")[^>]*>', re.I)


def editorial(region, en_path):
    keep = []

    def park(sec):
        keep.append(sec)
        return f'\x00{len(keep) - 1}\x00'
    for sec in top_sections(region):
        if EDITORIAL_CARDS.match(sec):
            region = region.replace(sec, park(sec), 1)
    for cls in GENERATED_BLOCKS + PAGE_LISTINGS.get(en_path, ()) + ('gcards',):
        region = strip_el(region, 'div', cls)
    for i, sec in enumerate(keep):
        for cls in GENERATED_BLOCKS:
            sec = strip_el(sec, 'div', cls)
        region = region.replace(f'\x00{i}\x00', sec)
    return region


def load_buckets(root):
    """site_chrome.GUIDE_BUCKETS of the tree at root: [(key, slugs)]. [] when the tree has no site_chrome.py."""
    if not os.path.exists(os.path.join(root, 'site_chrome.py')):
        return []
    sys.path.insert(0, root)
    try:
        import site_chrome as sc
        return [(k, tuple(ss)) for k, _, _, ss in sc.GUIDE_BUCKETS]
    finally:
        sys.path.remove(root)


def title_of(s):
    m = re.search(r'<title>(.*?)</title>', s, re.S)
    return ' '.join(H.unescape(m.group(1)).split()) if m else ''


def desc_of(s):
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    return ' '.join(H.unescape(m.group(1)).split()) if m else ''


def has_answer(s, kind):
    for head in re.findall(r'<header\b[^>]*>.*?</header>', s, re.S):
        if re.search(r'<p class="lead"[^>]*>\s*\S', head):
            return True
    if re.search(r'<section class="plead"[^>]*>\s*<p\b[^>]*>\s*\S', s):
        return True
    if kind == 'buyer' and re.search(r'<section\b[^>]*\bid="guide"[^>]*>.*?<div class="prose"[^>]*>\s*<p\b[^>]*>\s*\S', s, re.S):
        return True
    # a C1 business page (build-home.py render_business, 2026-12-09): the opener's answer paragraph, right after the hero
    if kind == 'buyer' and re.search(r'<section\b[^>]*\bid="opener"[^>]*>.*?<p class="c-open-answer"[^>]*>\s*\S', s, re.S):
        return True
    return False


def hub_links(site, page, kind):
    """(ok, detail) for the hub rule."""
    hub = HUBS_BY_KIND[kind]
    he = is_he(page)
    want = '/' + os.path.dirname(page) + '/' if page != 'index.html' else '/'
    if hub.startswith('index.html#'):
        hub_file, sid = ('he/index.html' if he else 'index.html'), hub.split('#')[1]
        s = site.pages.get(hub_file, '')
        m = re.search(r'<section\b[^>]*\bid="%s"[^>]*>.*?</section>' % sid, s, re.S)
        region, where = (m.group(0) if m else ''), f'/{os.path.dirname(hub_file) + "/" if he else ""}#{sid}'
    else:
        hub_file = he_of(hub) if he else hub
        region = body_of(site.pages.get(hub_file, ''))
        region = strip_el(strip_el(region, 'nav'), 'footer')
        where = '/' + os.path.dirname(hub_file) + '/'
    hrefs = {site_path(h) for h in HREF.findall(region)}
    problems = []
    if page not in hrefs:
        problems.append(f'not linked from its hub {where} (want href="{want}")')
    if kind == 'guide':
        slug = en_of(page).split('/')[-2]
        n = sum(1 for _, ss in site.buckets for s in ss if s == slug)
        if n != 1:
            problems.append(f'guide {slug} sits in {n} GUIDE_BUCKETS entries, want exactly one (site_chrome.py)')
    return (not problems), '; '.join(problems)


WORD = re.compile(r'[a-z֐-׿]{3,}')
STOP = {'the', 'and', 'for', 'with', 'your', 'how', 'what', 'theodora', 'art', 'from', 'that', 'this', 'are', 'who',
        'you', 'when', 'one', 'into', 'about', 'new'}


def words_of(text):
    return {w for w in WORD.findall(text.casefold()) if w not in STOP}


def group_of(site, page):
    kind = site.kinds[page]
    if kind == 'guide':
        slug = en_of(page).split('/')[-2]
        for key, ss in site.buckets:
            if slug in ss:
                return 'guide:' + key
    return kind


def suggestions(site, page, kmap, n=5):
    """The best same-language pages to link from: shared section or guide bucket first, then words shared between this
    page's primary and title and theirs; pages that already link here are left out."""
    links = site.links(strict=site.kinds[page] != 'radar-post')
    have = links.get(page, set())
    mine = words_of(title_of(site.pages[page]) + ' ' + kmap.get('/' + os.path.dirname(en_of(page)) + '/' if en_of(page) != 'index.html' else '/', ''))
    g = group_of(site, page)
    scored = []
    for q in site.pages:
        if q == page or q in have or is_he(q) != is_he(page):
            continue
        theirs = words_of(title_of(site.pages[q]))
        score = (3 if group_of(site, q) == g else 1 if site.kinds[q] == site.kinds[page] else 0) + len(mine & theirs)
        if score:
            scored.append((-score, q))
    return [url_of(q) for _, q in sorted(scored)[:n]]


# ---------------------------------------------------------------- the check

def check(site, selected):
    """[(page path, rule, detail)] for every selected page, every rule that applies to its kind."""
    out = []
    smap = site.sitemap_counts()
    llms, full = site.llms_urls(), site.llms_full_urls()
    kmap = site.keyword_map()
    kw_owners = {}
    for u, k in kmap.items():
        kw_owners.setdefault(norm_kw(k), []).append(u)
    titles, descs = {}, {}
    for p, s in site.pages.items():
        titles.setdefault((is_he(p), title_of(s)), []).append(p)
        descs.setdefault((is_he(p), desc_of(s)), []).append(p)
    need = any('links-in' in APPLIES[site.kinds[p]] for p in selected)
    strict_links, loose_links = (site.links(True), site.links(False)) if need else ({}, {})
    for p in sorted(selected):
        s, kind = site.pages[p], site.kinds[p]
        rules = APPLIES[kind]
        url, en = url_of(p), en_of(p)
        en_url, en_key = url_of(en), ('/' + os.path.dirname(en) + '/' if en != 'index.html' else '/')

        def bad(rule, detail):
            if rule in rules:
                out.append((p, rule, detail))
        if smap.get(url, 0) != 1:
            bad('sitemap', f'listed {smap.get(url, 0)} times across {", ".join(SITEMAP_CHILDREN)} (want once)')
        if en_url not in llms:
            bad('llms', f'{en_url} is not a URL in llms.txt' + (' (checked for the English parent)' if is_he(p) else ''))
        llms_full_wanted = kind == 'radar-post' or kind in LLMS_FULL_SECTIONS
        if llms_full_wanted and en_url not in full:
            bad('llms-full', f'no "URL: {en_url}" line in llms-full.txt (run python3 build.py)')
        if 'hub' in rules and kind in HUBS_BY_KIND:
            ok, detail = hub_links(site, p, kind)
            if not ok:
                bad('hub', detail)
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
        if not blocks:
            bad('jsonld', 'no ld+json block')
        for i, b in enumerate(blocks, 1):
            try:
                json.loads(b)
            except ValueError as e:
                bad('jsonld', f'block {i} does not parse ({e})')
        t, d = title_of(s), desc_of(s)
        others = [q for q in titles.get((is_he(p), t), []) if q != p]
        if not t or others:
            bad('title-unique', 'no <title>' if not t else f'"{t}" is also the title of {", ".join(url_of(q) for q in others[:3])}')
        others = [q for q in descs.get((is_he(p), d), []) if q != p]
        if not d or others:
            bad('desc-unique', 'no meta description' if not d else f'the meta description is also on {", ".join(url_of(q) for q in others[:3])}')
        n_h1 = len(re.findall(r'<h1\b', s))
        if n_h1 != 1:
            bad('h1', f'{n_h1} <h1> elements (want exactly one)')
        if 'answer' in rules and not has_answer(s, kind):
            bad('answer', 'no answer block (<p class="lead"> in the <header>, <section class="plead">, or #guide .prose first <p>)')
        if 'links-in' in rules:
            srcs = (loose_links if kind == 'radar-post' else strict_links).get(p, set())
            if len(srcs) < MIN_LINKS_IN:
                got = ', '.join(sorted(url_of(q) for q in srcs)) or 'none'
                bad('links-in', f'{len(srcs)} {"content" if kind == "radar-post" else "editorial"} links in from other pages (want {MIN_LINKS_IN}; from: {got})')
        if en_key not in kmap:
            bad('keyword', f'{en_key} has no row in {KEYWORD_MAP}: add its row in the same PR that makes the page live '
                           f'(the private map holds planned pages; re-export with export_keyword_map.py, which keeps live URLs only)')
        else:
            twins = [u for u in kw_owners.get(norm_kw(kmap[en_key]), []) if u != en_key]
            if twins:
                bad('keyword-unique', f'primary "{kmap[en_key]}" is also the primary of {", ".join(twins)}')
    return out


# ---------------------------------------------------------------- selection

def git(root, *args, check=True):
    r = subprocess.run(['git', '-C', root] + list(args), capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f'check_wiring: git {" ".join(args)} failed: {r.stderr.strip()}')
    return r.stdout


def neutral(s):
    return re.sub(r'\?v=[\w.-]+', '?v=', s)


def changed_selection(site, base):
    """The indexable pages a diff from the merge base of base to the working tree touches (see the docstring)."""
    root = site.root
    mb = git(root, 'merge-base', base, 'HEAD').strip()
    files = set(git(root, 'diff', '--name-only', mb, '--').split()) | set(
        git(root, 'ls-files', '--others', '--exclude-standard').split())
    if files & set(GLOBAL_INPUTS):
        return set(site.pages), mb, sorted(files & set(GLOBAL_INPUTS))
    sel = set()

    def add(en):
        for p in (en, he_of(en)):
            if p in site.pages:
                sel.add(p)
    for f in files:
        if re.fullmatch(r'content/(pages|variants)/[^/]+\.json', f) and os.path.exists(site.f(f)):
            try:
                add(json.loads(read(site.f(f)))['path'].strip('/') + '/index.html')
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
        elif f == 'content/posts.html':
            old = git(root, 'show', f'{mb}:content/posts.html', check=False)
            new = site.text(f)

            def arts(src):
                return dict(re.findall(r'<article class="post[^"]*" id="([a-z0-9\-]+)">(.*?)</article>', src, re.S))
            a, b = arts(old), arts(new)
            for slug in b:
                if a.get(slug) != b[slug]:
                    add(f'radar/{slug}/index.html')
        elif f.endswith('index.html') and f in site.pages:
            old = git(root, 'show', f'{mb}:{f}', check=False)
            if not old or neutral(old) != neutral(site.pages[f]):
                sel.add(f)
    return sel, mb, []


# ---------------------------------------------------------------- main

def main(argv=None, root=DEFAULT_ROOT, buckets=None, out=print):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default=os.environ.get('GATE_BASE_SHA') or 'origin/main')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--write-baseline', action='store_true')
    ap.add_argument('--root', default=root)
    ap.add_argument('--github-summary', action='store_true',
                    help='also append the failures and suggestions to $GITHUB_STEP_SUMMARY when it is set')
    a = ap.parse_args(argv)
    t0 = time.time()
    site = Site(a.root, buckets)
    if a.write_baseline and not a.all:
        raise SystemExit('check_wiring: --write-baseline needs --all')
    if a.all:
        selected, why = set(site.pages), 'all pages'
    else:
        selected, mb, glob_hit = changed_selection(site, a.base)
        why = f'changed since {mb[:12]}' + (f' (global input changed: {", ".join(glob_hit)}: every page)' if glob_hit else '')
    fails = check(site, selected)
    if a.write_baseline:
        bl = {}
        for p, rule, _ in fails:
            bl.setdefault(url_of(p), [])
            if rule not in bl[url_of(p)]:
                bl[url_of(p)].append(rule)
        doc = {u: sorted(r, key=RULES.index) for u, r in sorted(bl.items())}
        os.makedirs(os.path.join(a.root, os.path.dirname(BASELINE)), exist_ok=True)
        with open(os.path.join(a.root, BASELINE), 'w', encoding='utf-8') as f:
            f.write(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
        per = {r: sum(1 for rs in doc.values() if r in rs) for r in RULES}
        out(f'check_wiring: wrote {BASELINE}: {len(doc)} pages, ' + ', '.join(f'{r} {n}' for r, n in per.items() if n))
        return 0
    try:
        baseline = json.loads(read(os.path.join(a.root, BASELINE)))
    except (OSError, ValueError):
        baseline = {}
    kmap = site.keyword_map()
    real, excused = [], 0
    for p, rule, detail in fails:
        if rule in baseline.get(url_of(p), []):
            excused += 1
            out(f'check_wiring: baseline {url_of(p)}: {rule}')
        else:
            real.append((p, rule, detail))
    report = []
    for p, rule, detail in real:
        report.append(f'check_wiring: FAIL {url_of(p)}: {rule}: {detail}')
        if rule == 'links-in':
            report += [f'check_wiring:   link from {u}' for u in suggestions(site, p, kmap)]
    for line in report:
        out(line)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if a.github_summary and summary:
        with open(summary, 'a', encoding='utf-8') as f:
            f.write('### check_wiring\n\n' + (('```\n' + '\n'.join(report) + '\n```\n') if report else
                    f'OK ({len(selected)} pages checked, {excused} baseline exceptions)\n'))
    if real:
        out(f'check_wiring: {len(real)} failure(s) on {len({p for p, _, _ in real})} page(s), {len(selected)} pages checked '
            f'({why}), {excused} baseline exceptions, {time.time() - t0:.1f}s')
        return 1
    out(f'check_wiring: selection {why}; {time.time() - t0:.1f}s')
    out(f'check_wiring: OK ({len(selected)} pages checked, {excused} baseline exceptions)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
