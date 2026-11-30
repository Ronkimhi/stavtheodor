#!/usr/bin/env python3
"""sitemap.xml for stavtheodor.com: a sitemap index over three child sitemaps (2026-09-26).

  sitemap-pages.xml    the homepage, the hubs (/advisory/, /projects/, /guide/), every advisory, project, partner, guide and
                       local landing page (content/pages/*.json), /contact/ and /about/ (since 2026-09-29), and the
                       buyer pages (content/variants/*.json, indexable since 2026-09-28); each guide URL also lists its
                       proposal photos as image:image entries (2026-10-10)
  sitemap-radar.xml    the Art Radar archive, its topic hubs (content/radar.json) and every post (content/posts.html),
                       each post with its images as image:image entries (2026-11-18), each followed by its
                       Hebrew address, dated and imaged like the post (2026-11-29)
  Since 2026-11-28 (one language per address) every page that has a Hebrew twin at <address>he/ is followed by that
  twin in the same child sitemap, and both entries carry xhtml:link alternates for en, he and x-default (the English
  address). Since 2026-11-29 (English only, except Art Radar) only an Art Radar page has a twin
  (lang_split.has_hebrew), so sitemap-pages.xml lists English addresses only, with no alternates. A post's twin is
  dated by the post's dateModified and lists the post's images, the archive's twin by the newest post, any other
  twin by the fingerprint of its own <main>
  _museum/sitemap.xml  the Museum's static pages on its own host since 2026-11-28 (museum.stavtheodor.com: the
                       timeline, /artists/ and one page per artist, from the publish folder
                       museum/tools/build_museum_site.py writes); it left this index with the move (it was
                       sitemap-museum.xml), and its store keys are the full museum URLs

lastmod moves only when the page a reader gets actually changes (since 2026-10-01). Each page and museum URL is
dated by a fingerprint of its built index.html. Since 2026-11-29 (conflict free shipping) the three sitemaps are
built at deploy and never committed, and tools/sitemap-lastmod.json is a FROZEN seed: this script reads it and
never writes it. The date of a URL, in order: its page JSON's date_modified; the seed's date while the seed's
fingerprint still matches the page; else the date of the commit that introduced the page's current fingerprint
(History, deterministic on a full clone, written in America/New_York like the seed), but never earlier than the
seed's date for that URL (later(): a lastmod never goes backwards, so a page whose content commit predates the seed,
a museum page dated by its museum/ source or a branch commit merged after the seed was frozen, keeps at least the
date the live sitemap already shows); the wall clock only for a change that is not committed yet. With SITEMAP_DEPLOY=1 (pages.yml) a shallow clone or a wall clock date fails the
build, so a deploy always publishes dates that git can reproduce. The fingerprint is the
page's content only: its text in both languages, the href, src, alt, content and title values, and its JSON-LD,
with the shared nav, footer and Write to Stav pop-up (its <dialog>), every other script, every style block, HTML comments and ?v= cache busters left
out, so a change to the site chrome, a code comment or a stylesheet version moves no lastmod. Since 2026-11-28 the
text is read as rendered: an inline tag (span, a, em, strong and the like) is removed without a space, so wrapping
words in one (a no-wrap span) moves no lastmod, and the attribute values are hashed apart from the text. A stored
fp of the earlier kind (legacy_fingerprint) still counts as unchanged, so the switch moved no date. Since 2026-11-28
(night) the fingerprint reads only the page's <main> (a page without one, the museum's, its body without the <head>),
so a change to the head (the site wide JSON-LD graph, the title, the meta) or to the header and footer restamps no
page; a stored fp of the whole page kind is carried over the same way (carried()). A page JSON with date_modified
is dated by it, not by its fingerprint. A URL missing from
the file (a lost file, a merge conflict resolved by deleting its lines) is dated by the newest commit that changed
its fingerprint, so the file can always be rebuilt from git. A post keeps its own dateModified and the /radar/
archive the newest of them. Run by python3 build.py after the pages are written; run it alone from the repo root
after editing content. Rebuilding an unchanged tree changes nothing.
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import site_chrome as sc  # noqa: E402
import lang_split as LS  # noqa: E402  (has_hebrew: which pages have a Hebrew address, 2026-11-29)
from site_chrome import SITE  # noqa: E402

os.chdir(ROOT)
STORE = 'tools/sitemap-lastmod.json'
MUSEUM_OUT = '_museum'  # the museum's publish folder (museum/tools/build_museum_site.py)
MUSEUM_SITE = 'https://museum.stavtheodor.com'
ZONE = ZoneInfo('America/New_York')  # the seed's offsets (-05:00, -04:00 in summer), whatever the machine's zone
DEPLOY = os.environ.get('SITEMAP_DEPLOY') == '1'  # set by .github/workflows/pages.yml and gate.yml
CLOCK = []  # URLs dated by the wall clock this run (a change not committed yet)

COMMENT = re.compile(r'<!--.*?-->', re.S)
SCRIPT = re.compile(r'<script\b([^>]*)>(.*?)</script>', re.S | re.I)
STYLE = re.compile(r'<style\b.*?</style>', re.S | re.I)
CHROME = re.compile(r'<(nav|footer|dialog)\b.*?</\1>', re.S | re.I)  # dialog: the Write to Stav pop-up (2026-10-06)
TAG = re.compile(r'<[^>]*>')
TAG_NAME = re.compile(r'</?\s*([a-zA-Z][a-zA-Z0-9]*)')
ATTR = re.compile(r'\b(href|src|alt|content|title)\s*=\s*"([^"]*)"', re.I)
BUSTER = re.compile(r'\?v=[\w.-]+')
# Tags that sit inside a line of text without breaking it (2026-11-28): they leave the words exactly as a reader
# sees them, so wrapping words in one (a no-wrap span, a link, an em) changes no fingerprint. Every other tag (a
# paragraph, a heading, a list item, br, img) breaks the text, so it still counts as a space.
INLINE = {'a', 'abbr', 'b', 'bdi', 'bdo', 'cite', 'code', 'data', 'dfn', 'em', 'i', 'kbd', 'mark', 'q', 's', 'samp',
          'small', 'span', 'strong', 'sub', 'sup', 'time', 'u', 'var', 'wbr'}


def _content(html):
    """The page without the chrome and the build noise: HTML comments, every script but JSON-LD, styles, nav,
    footer and dialog."""
    html = COMMENT.sub(' ', html)
    html = SCRIPT.sub(lambda m: ' ' + m.group(2) + ' ' if 'ld+json' in m.group(1) else ' ', html)
    html = STYLE.sub(' ', html)
    return CHROME.sub(' ', html)


MAIN = re.compile(r'<main\b[^>]*>(.*)</main>', re.S | re.I)
HEAD = re.compile(r'<head\b.*?</head>', re.S | re.I)


def _main_only(html):
    """What a page says inside its <main> (since 2026-11-28): the shared head (the site wide JSON-LD graph, the
    title and meta), the nav and the footer are left out, so a change to any of them restamps no page. A page built
    without a <main> (the museum pages) keeps its body, without the <head>."""
    m = MAIN.search(html)
    return m.group(1) if m else HEAD.sub(' ', html)


def _hash(html):
    """The text with inline tags removed cleanly (so it reads as rendered) and, apart from it, the href, src, alt,
    content and title values in page order."""
    html = _content(html)
    values = []

    def tag(m):
        values.extend(v for _, v in ATTR.findall(m.group(0)))
        name = TAG_NAME.match(m.group(0))
        return '' if name and name.group(1).lower() in INLINE else ' '
    text = ' '.join(BUSTER.sub('', TAG.sub(tag, html)).split())
    attrs = ' '.join(' '.join(BUSTER.sub('', v).split()) for v in values)
    return hashlib.sha256((text + '\n' + attrs).encode('utf-8')).hexdigest()[:16]


def fingerprint(html):
    """A short hash of what a reader gets from the page's main content (inside <main>), without the chrome and the
    build noise."""
    return _hash(_main_only(html))


def whole_page_fingerprint(html):
    """The fingerprint from 2026-11-28 until the main only one the same night: the whole page, the head's JSON-LD,
    title and meta included. Read only to carry a stored date over: see carried()."""
    return _hash(html)


def legacy_fingerprint(html):
    """The fingerprint before 2026-11-28, where every tag counted as a space. Read only to carry a stored date over
    to the new fingerprint: a page whose stored fp is its legacy fingerprint has not changed, so it keeps its
    lastmod. Once every stored fp is the new kind this matches nothing and can go."""
    html = TAG.sub(lambda m: ' ' + ' '.join(v for _, v in ATTR.findall(m.group(0))) + ' ', _content(html))
    text = ' '.join(BUSTER.sub('', html).split())
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


def carried(old, path, fp):
    """True when a stored entry of an earlier fingerprint kind (whole page, or legacy) still describes this page: the
    committed copy (HEAD) matches the stored fp under that kind and has the same main content as the page now. So
    the switch to the main only fingerprint moves no date, even in the same build that changes the head."""
    try:
        blob = subprocess.run(['git', 'show', f'HEAD:{path}'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.CalledProcessError):
        return False
    return old.get('fp') in (whole_page_fingerprint(blob), legacy_fingerprint(blob)) and fingerprint(blob) == fp


def now(url=None):
    CLOCK.append(url or '?')
    return datetime.now(ZONE).replace(microsecond=0).isoformat()


def eastern(epoch):
    return datetime.fromtimestamp(int(epoch), ZONE).isoformat()


def _when(lastmod):
    """A lastmod as an aware datetime: a date only value is the start of that day in America/New_York."""
    t = datetime.fromisoformat(lastmod)
    return t if t.tzinfo else t.replace(tzinfo=ZONE)


def later(history_lm, seed_lm):
    """The lastmod of a URL the seed knows but no longer describes: the history date, unless the seed's date is later
    (2026-11-29). A lastmod never goes backwards: the seed equals what the live sitemap shows, and a commit date can
    predate it (a museum page is dated by its museum/ source, a branch commit can be merged after the seed was
    frozen). The winner is returned as written, so a date only seed value stays date only."""
    if not seed_lm:
        return history_lm
    try:
        return seed_lm if _when(seed_lm) > _when(history_lm) else history_lm
    except ValueError:
        return history_lm


def load_store():
    try:
        return json.load(open(STORE, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


class History:
    """Dates a page from git when the seed no longer describes it: the commit that introduced its current
    fingerprint (the oldest of the newest run of commits whose copy has that fingerprint), in America/New_York."""

    def __init__(self):
        self.cat = None

    def blob(self, sha, path):
        if self.cat is None:
            self.cat = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.cat.stdin.write(f'{sha}:{path}\n'.encode())
        self.cat.stdin.flush()
        header = self.cat.stdout.readline().decode().split()
        if len(header) < 3 or header[1] == 'missing':
            return None
        data = self.cat.stdout.read(int(header[2]))
        self.cat.stdout.read(1)
        return data.decode('utf-8', 'replace')

    def date(self, path, fp, url=None):
        dirty = subprocess.run(['git', 'status', '--porcelain', '--', path], capture_output=True, text=True).stdout.strip()
        if dirty:
            return now(url)  # the file differs from HEAD: no commit carries this content yet
        try:
            log = subprocess.run(['git', 'log', '--format=%H %ct', '--', path], capture_output=True, text=True,
                                 check=True).stdout.split('\n')
        except (OSError, subprocess.CalledProcessError):
            return now(url)
        since = None
        for line in filter(None, log):
            sha, epoch = line.split(' ', 1)
            old = self.blob(sha, path)
            if old is None or fingerprint(old) != fp:
                break
            since = eastern(epoch)
        return since or now(url)  # no commit carries this content yet: it is new in the working tree


def source_of(path):
    """The committed file a built page is dated by in History: the page itself, or for the museum's publish folder
    (_museum/, gitignored) its tracked source in museum/."""
    return 'museum/' + path[len(MUSEUM_OUT) + 1:] if path.startswith(MUSEUM_OUT + '/') else path


def main():
    if DEPLOY and subprocess.run(['git', 'rev-parse', '--is-shallow-repository'], capture_output=True,
                                 text=True).stdout.strip() != 'false':
        sys.exit('build_sitemap: SITEMAP_DEPLOY=1 needs the full history (actions/checkout fetch-depth: 0); '
                 'a shallow clone cannot date the pages')
    store, history = load_store(), History()
    # Art Radar English URL: (the date its source sets, its image entries), for its Hebrew twin (2026-11-29): a post's
    # dateModified, the newest post for /radar/. A URL not here dates its twin by its own fingerprint.
    source = {}

    def dated(url, path, date_modified=None, images=None):
        """(sitemap entry, lastmod) for a URL served from a built file. A page JSON's own date_modified, when it has
        one, is the lastmod (2026-11-28); every other page is dated by its fingerprint. A main site URL is stored by
        its path, a museum URL (its own host since 2026-11-28) by the full URL. images: the image:image entries,
        by default a guide's proposal photos."""
        key = url[len(SITE):] if url.startswith(SITE + '/') else url
        html = open(path, encoding='utf-8', errors='replace').read()
        fp = fingerprint(html)
        old = store.get(key)
        if date_modified:
            lm = date_modified
        elif old and (old.get('fp') == fp or old.get('fp') in (legacy_fingerprint(html), whole_page_fingerprint(html))
                    or carried(old, path, fp)):
            lm = old['lastmod']  # unchanged, or stored under an earlier fingerprint and unchanged since
        else:  # the seed no longer describes the page (or never knew it): the commit that made it what it is
            src = source_of(path)
            sfp = fp if src == path else fingerprint(open(src, encoding='utf-8', errors='replace').read())
            lm = later(history.date(src, sfp, url), (old or {}).get('lastmod'))
        if images is None:
            images = page_images(path) if key.startswith('/guide/') else ()
        return entry(url, lm, images), lm

    def paired(entries):
        """Each English address followed by its Hebrew twin when one is built; only an Art Radar page has one (2026-11-29).
        The twin is dated from its own content the same way its English page is: the post's dateModified, the newest
        post for /radar/, else the fingerprint of its own <main>; never the English entry's lastmod. A post's twin
        carries the post's images, as its English entry does."""
        out = []
        for e, lm in entries:
            out.append((e, lm))
            url = re.search(r'<loc>([^<]+)</loc>', e).group(1)
            tw = twin_file(url) if not url.endswith('/he/') else None
            if tw:
                date_modified, images = source.get(url, (None, None))
                out.append(dated(url + 'he/', tw, date_modified, images))
        return out

    # ---- pages: the homepage, the hubs, every content/pages entry that was rendered, /contact/, /about/, buyer pages
    page_entries = [dated(SITE + '/', 'index.html')]
    for hub in ('advisory', 'projects', 'guide'):
        if os.path.exists(os.path.join(hub, 'index.html')):
            page_entries.append(dated(f'{SITE}/{hub}/', f'{hub}/index.html'))
    for f in sorted(glob.glob('content/pages/*.json')):
        pj = json.load(open(f, encoding='utf-8'))
        rel = pj['path'].strip('/')
        if os.path.exists(os.path.join(rel, 'index.html')):
            page_entries.append(dated(f'{SITE}/{rel}/', f'{rel}/index.html', pj.get('date_modified')))
    for rel in ('contact', 'about', 'privacy'):  # real pages since 2026-09-29 (/privacy/ since 2026-11-19), written by build-site-pages.py
        if os.path.exists(os.path.join(rel, 'index.html')):
            page_entries.append(dated(f'{SITE}/{rel}/', f'{rel}/index.html'))
    for f in sorted(glob.glob('content/variants/*.json')):  # rendered by build-home.py at /<path>/
        rel = json.load(open(f, encoding='utf-8'))['path'].strip('/')
        if os.path.exists(os.path.join(rel, 'index.html')):
            page_entries.append(dated(f'{SITE}/{rel}/', f'{rel}/index.html'))
    page_entries = paired(page_entries)
    pages_lm = write_sitemap('sitemap-pages.xml', page_entries)

    # ---- radar: the archive, then every post by its own dateModified
    _, posts = sc.read_posts()
    posts = sorted(posts, key=lambda x: x['datePublished'], reverse=True)
    latest = max(p['dateModified'] for p in posts)
    radar_entries = [(entry(f'{SITE}/radar/', latest), latest)]
    source[f'{SITE}/radar/'] = (latest, ())
    for t in sc.read_radar_meta()['topics']:  # a topic hub (content/radar.json, 2026-11-18) is dated like a page
        hub = f"radar/{t['slug']}/index.html"
        if t.get('hub') and os.path.exists(hub):
            radar_entries.append(dated(f"{SITE}/radar/{t['slug']}/", hub))
    for p in posts:
        url, images = f"{SITE}/radar/{p['slug']}/", post_images(p)
        radar_entries.append((entry(url, p['dateModified'], images), p['dateModified']))
        source[url] = (p['dateModified'], images)
    # the Hebrew addresses (2026-11-18 for he_pages, every post since 2026-11-28): a post's twin is dated by the post's
    # dateModified and lists the post's images (2026-11-29), the archive's twin by the newest post
    radar_entries = paired(radar_entries)
    radar_lm = write_sitemap('sitemap-radar.xml', radar_entries)

    # ---- museum: its static, crawlable pages on museum.stavtheodor.com (2026-11-28), from the publish folder
    museum_entries = []
    out = MUSEUM_OUT
    for rel, url in [(f'{out}/index.html', f'{MUSEUM_SITE}/'), (f'{out}/artists/index.html', f'{MUSEUM_SITE}/artists/')]:
        if os.path.exists(rel):
            museum_entries.append(dated(url, rel))
    for mp in sorted(glob.glob(f'{out}/artists/*/index.html')):
        mp = mp.replace('\\', '/')
        museum_entries.append(dated(f"{MUSEUM_SITE}/artists/{mp.split('/')[2]}/", mp))
    if os.path.isdir(out):
        write_sitemap(f'{out}/sitemap.xml', museum_entries)
    if DEPLOY and CLOCK:
        sys.exit('build_sitemap: SITEMAP_DEPLOY=1 and these URLs have no committed date: '
                 + ', '.join(sorted(set(CLOCK))[:20])
                 + '. The committed pages do not match the source: run python3 build.py and commit the result.')

    # ---- the index
    def child(name, lm):
        l = f'\n    <lastmod>{lm}</lastmod>' if lm else ''
        return f'  <sitemap>\n    <loc>{SITE}/{name}</loc>{l}\n  </sitemap>'
    index = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
             + '\n'.join([child('sitemap-pages.xml', pages_lm), child('sitemap-radar.xml', radar_lm)])
             + '\n</sitemapindex>\n')
    sc.write('sitemap.xml', index)
    print(f'sitemap.xml: index over sitemap-pages.xml ({len(page_entries)} URLs), sitemap-radar.xml ({len(radar_entries)}); '
          f'{MUSEUM_OUT}/sitemap.xml ({len(museum_entries)}, {MUSEUM_SITE})')


GUIDE_PHOTO = re.compile(r'<img\b[^>]*?\bsrc="(/images/(?:spaces|guides)/[^"]+?)(?:-1000)?\.webp"')


def page_images(path):
    """A guide's proposal photos for the image sitemap (2026-10-10): the after of its before/after pair and every
    photo in its body, each once, at its full 1800 px size; the bare before and the diagrams are left out."""
    html = open(path, encoding='utf-8', errors='replace').read()
    out = []
    for src in GUIDE_PHOTO.findall(html):
        if src.endswith('_before') or src in out or not os.path.exists(src.lstrip('/') + '.webp'):
            continue
        out.append(src)
    return [SITE + s + '.webp' for s in out]


POST_IMG = re.compile(r'<img\b[^>]*?\bsrc="/?(images/[^"]+)"')


def post_images(p):
    """An Art Radar post's photos for the image sitemap (2026-11-18): every image in the post, each once (the Hebrew
    and English bodies repeat them), in the order Stav placed them, only files that exist."""
    out = []
    for src in POST_IMG.findall(p['article_inner']):
        if src not in out and os.path.exists(src):
            out.append(src)
    return [f'{SITE}/{s}' for s in out]


def twin_file(url):
    """The built Hebrew twin of an English address (2026-11-28), or None (always outside radar/, 2026-11-29)."""
    rel = url[len(SITE) + 1:]
    if not LS.has_hebrew(rel):
        return None
    f = os.path.join(rel, 'he', 'index.html') if rel else os.path.join('he', 'index.html')
    return f if os.path.exists(f) else None


def entry(url, lastmod, images=()):
    lm = f'\n    <lastmod>{lastmod}</lastmod>' if lastmod else ''
    im = ''.join(f'\n    <image:image>\n      <image:loc>{i}</image:loc>\n    </image:image>' for i in images)
    en = url[:-len('he/')] if url.endswith('/he/') else url
    alt = ''
    if twin_file(en):  # the pair's alternates, the same on both entries (hreflang en, he, x-default to English)
        alt = ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{l}" href="{h}"/>'
                      for l, h in (('en', en), ('he', en + 'he/'), ('x-default', en)))
    return f'  <url>\n    <loc>{url}</loc>{lm}{alt}{im}\n  </url>'


def write_sitemap(name, entries):
    ns = ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"' if '<image:image>' in ''.join(e for e, _ in entries) else ''
    if '<xhtml:link' in ''.join(e for e, _ in entries):
        ns += ' xmlns:xhtml="http://www.w3.org/1999/xhtml"'
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{ns}>\n'
            + '\n'.join(e for e, _ in entries) + '\n</urlset>\n')
    sc.write(name, text)
    dates = [d for _, d in entries if d]
    return max(dates) if dates else None


if __name__ == '__main__':
    main()
