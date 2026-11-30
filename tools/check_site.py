#!/usr/bin/env python3
"""The gates every build must pass. Run from the repo root (python3 build.py runs it last).

  entities    no HTML entity split by a tag (&#<span ...>x27</span>;, #44) and none escaped twice (&amp;#x27;,
              &amp;quot;), on any page outside museum/: both show as code to a reader
  locked      every entry of content/locked-phrases.json (Ron's seven buyer opening lines and the designer wording,
              W12; the privacy page's Formspree disclosure) is byte for byte in every source and built page it lists
  room-word   W2: no "room" or "rooms" in an h1 to h3, lead, intro line or eyebrow of an indexable English page, but
              in a search term (waiting, conference, dining, living, hotel, guest, meeting, consultation room); Art
              Radar post pages and Stav's post titles are never policed; ROOM_BASELINE lists what main carried on
              2026-11-29
  banned      none of content/banned-phrases.json's known-false claims (the fee line "I do not publish rates",
              hotel collections in Tel Aviv, buy, lease or commission) on an indexable page, its head, meta and
              JSON-LD included, in llms.txt, answers.md or the growth part of llms-full.txt; Stav's post text is
              not scanned
  bridge      B6: every Art Radar bridge (content/radar.json posts.<slug>.bridge) targets an indexable page in the
              sitemap that is not under /projects/, and its lines link no site page but that target
  dashes      no em or en dash in the chrome, the templates, the data files or the docs, and none on
              any page, museum/ included, outside href, src and srcset values (every page goes through
              site_chrome.undash_html; Ron's SEO brief, 2026-09-29, P0.2; the same test as qa_theodora.py)
  phones      no phone number anywhere but the business line (201) 351-8367 (tel:+12013518367,
              +1-201-351-8367), and never 551-246-6416 in any form (AGENTS.md content rule 6, 2026-09-29)
  nap         every page but the redirect stubs, museum/ included, has the click to call link
              tel:+12013518367; no street address anywhere (never Demott, never 41 Franklin)
  twins       one language per address (Ron, 2026-11-28 night, W9 reversed; lang_split.py): every generated page under
              radar/ (since 2026-11-29 the only pages with a Hebrew address) has its Hebrew twin at <address>he/ and
              the twin its English page; the English page carries no Hebrew
              twin and the Hebrew page no English one, and the English page's English twins equal the Hebrew page's
              Hebrew twins in number (a post's Hebrew address writes its h1, date and byline as single language
              elements, so it carries three fewer); site_chrome.write() also refuses a page whose bilingual render
              has unequal twins before it splits it
  english     English only, except Art Radar (Ron, 2026-11-29; lang_split.has_hebrew): no he/index.html outside
              radar/, and no built page outside radar/ (museum/ aside) carries a Hebrew letter anywhere in its raw
              bytes, a language switch, an hreflang link or a Hebrew og:locale:alternate
  anchors     index.html carries every id other pages link to
  links       every internal href and src on every page resolves to a file (or an id on index.html)
  jsonld      every ld+json block parses
  faq         the visible FAQ equals the FAQPage schema, word for word, on the homepage and on
              every buyer variant, in English; on every Hebrew (Art Radar) page each FAQPage question and answer is
              Hebrew text the page shows
  noindex     the homepage, the generated pages (/contact/ among them since 2026-09-29) and the buyer
              variants (since 2026-09-28, Ron) are indexable; /2/, the old stubs and 404.html are not;
              /designers/, merged into /for-designers/, is a redirect without noindex (Ron's SEO brief, P1.5)
  museum      no page outside museum/ links the museum (/museum/..., #museum or museum.stavtheodor.com: Ron's
              SEO brief, 2026-09-29, P1.6). Since 2026-11-28 the museum has its own host, museum.stavtheodor.com,
              built into _museum/ by museum/tools/build_museum_site.py: every page there is canonical (and
              og:url) to its own museum.stavtheodor.com URL, carries no /museum/ path and no stavtheodor.com/museum
              URL, links only files that exist in _museum/ (or stavtheodor.com, absolute), names "Created by
              THEODORA Art Advisory" with a link to https://stavtheodor.com/ (the timeline, the collection and
              every artist page), and is in _museum/sitemap.xml unless it is the noindex gallery, which no page
              links; CNAME, robots.txt (its Sitemap line on the museum host) and .nojekyll are there; nothing
              private (a local path, ron-brain) is in the folder; the main sitemap index names no museum
              sitemap; every artist meta description ends on a full stop, with no ellipsis, in 160 characters
  posts       index.html carries no post article (posts live in content/posts.html)
  removed     nothing references the assets removed on 2026-09-26, and they are gone; no image in
              the tree is one of the AI-marked photos removed on 2026-09-28 (matched by content hash,
              so a renamed copy is caught too; the site copies and the video project's masters)
  lang        an English address: <html lang="en" ... data-lang-pin="en">, <body class="lang-en">, at least 90% of
              the words a reader sees are Latin, and no Hebrew letter in its visible text or in an alt, title,
              aria-label, placeholder or meta content, the language switch's own label aside (Stav's own English
              text in a post body may quote a Hebrew title: HEBREW_IN_STAV_EN); a Hebrew address: <html lang="he" ...
              data-lang-pin="he">, <body class="lang-he">, canonical to itself, at least 80% Hebrew words; an Art
              Radar pair carries exactly the three hreflang links (en and x-default to the English address, he to the Hebrew one); every
              internal link on a Hebrew page to a page that has a twin goes to the twin (tools/check_render.js is the
              same test in a real browser)
  schema      what Google's Rich Results Test checks, reproduced locally: FAQPage questions with
              answers, BreadcrumbList positions and absolute items, BlogPosting headline/date/author,
              Service name/provider/areaServed, the entity graph (Person and ProfessionalService with
              address, https sameAs, the business telephone, no geo and no streetAddress), exactly one
              JSON-LD block per page with exactly one full ProfessionalService and every other mention of
              THEODORA or Stav by @id only, no Tel Aviv or Israel in any areaServed, no old sameAs URL,
              no underscore keys leaking, every on-site URL resolving (2026-09-29)
  sitemap     sitemap.xml is an index over child sitemaps; every indexable page is listed in exactly
              one child, every loc resolves to a file, and no noindex page is listed
  variants    the buyer pages (content/variants/<id>.json, rendered by build-home.py at /<path>/):
              every one is built, indexable with a self canonical (2026-09-28) and in exactly one
              sitemap; the homepage's #industries section links each exactly once (and /for-designers/,
              the designers tile, and nothing else); since 2026-09-29 every footer and related pages link
              them too (Ron's SEO brief, P1.5); llms.txt and answers.md name every one; no noindex page is
              left over that is not a stub;
              the pages themselves go through twins, links, jsonld, schema, faq, noindex and lang
  hebrew      the Hebrew QA gate (2026-09-29), over every built page but museum/ and the Art Radar posts
              (content/posts.html is Stav's; the post articles and timeline entries are stripped on the
              homepage and the /radar/ archive too): (i) every data-l="he" or lang="he" element is right to
              left (dir="rtl" on it or an ancestor); (ii) every image whose source has alt_he (a page's
              hero_image, a variant's rooms[], content/spaces.json, the before image) carries it as
              data-alt-he on a Hebrew address (since 2026-11-29 no source is required to carry alt_he); (iii) no Latin letters inside Hebrew text but the latin_whitelist of
              content/glossary-he.json, URLs and emails; (iv) none of the glossary's banned variants
              (regular expressions) in Hebrew text; (v) no em or en dash in Hebrew text

Exit 1 on any failure.
"""
import glob
import html as H
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser


# ---- the content gates of 2026-11-29, as pure functions: text and data in, failure lines out. Nothing above the
# marker below reads the tree, so tools/test_gate_checks.py runs this file up to it and tests them on fixtures.
ENTITY_SPLIT = re.compile(r'&#?<|&<span')  # &#<span lang="en">x27</span>; (#44, build-post-pages.py mark_latin)
ENTITY_TWICE = re.compile(r'&amp;(?:#x?[0-9a-fA-F]+|quot|apos|amp|lt|gt|nbsp);')  # shows as &#x27; or &quot; on the page


def entity_faults(page):
    """An entity split by a tag, or escaped twice: either shows as code to a reader. Scripts are left out."""
    text = re.sub(r'<script.*?</script>', '', page, flags=re.S)
    out = []
    for rx, what in ((ENTITY_SPLIT, 'split entity'), (ENTITY_TWICE, 'entity escaped twice')):
        m = rx.search(text)
        if m:
            out.append(f'{what} near {text[max(0, m.start() - 30):m.end() + 30]!r}')
    return out


LOCKED_KEYS = ('id', 'text', 'where', 'lang', 'source')


def locked_faults(entries, read):
    """content/locked-phrases.json: each text, byte for byte, in every place it lists. read(place) is the file's text
    or None. A built page also passes with the text HTML-escaped, a JSON source with it JSON-escaped."""
    out = []
    for e in entries if isinstance(entries, list) else [entries]:
        if not isinstance(e, dict) or any(not e.get(k) for k in LOCKED_KEYS) or not isinstance(e['where'], list):
            out.append(f'an entry without {", ".join(LOCKED_KEYS)}: {str(e)[:80]}')
            continue
        forms = {e['text'], H.escape(e['text']), H.escape(e['text'], quote=False), json.dumps(e['text'], ensure_ascii=False)[1:-1]}
        for place in e['where']:
            s = read(place)
            if s is None:
                out.append(f'{e["id"]}: {place} does not exist')
            elif not any(f in s for f in forms):
                out.append(f'{e["id"]} ({e["lang"]}) is gone from {place}: {e["text"][:70]!r}')
    return out


# W2 (site rules): "space", not "room", in headings and lead lines. The rule's own exception is a search term with
# room in it: its five (waiting, conference, dining, living, hotel room), plus three literal room names the pages
# target the same way (guest, meeting, consultation room). Showroom and boardroom are other words.
ROOM = re.compile(r'\brooms?\b', re.I)
ROOM_TERMS = re.compile(r'\b(?:waiting|conference|dining|living|hotel|guest|meeting|consultation)[ -]rooms?\b'
                        r'|\bwaiting or consultation rooms?\b', re.I)
ROOM_PLACES = re.compile(r'<(h[1-3])\b[^>]*>(.*?)</\1>'
                         r'|<p\b[^>]*\bclass="[^"]*\b(lead|intro-line|ah-lead|walk-intro|eyebrow)\b[^"]*"[^>]*>(.*?)</p>', re.S)


def plain(fragment):
    return ' '.join(H.unescape(re.sub(r'<[^>]+>', '', fragment)).split())


def room_faults(page, exempt=frozenset()):
    """[(element, sentence)]: each sentence of an h1 to h3, lead, intro line or eyebrow of an English page that says room
    or rooms outside the search terms above. exempt: texts never policed (Stav's post titles, which Art Radar cards
    show as h3)."""
    page = re.sub(r'<script.*?</script>', '', page, flags=re.S)
    out = []
    for m in ROOM_PLACES.finditer(page):
        text = plain(m.group(2) if m.group(1) else m.group(4))
        if text in exempt:
            continue
        for sentence in re.split(r'(?<=[.!?:])\s+', text):
            if ROOM.search(ROOM_TERMS.sub('', sentence)):
                out.append((m.group(1) or m.group(3), sentence))
    return out


BANNED_KEYS = ('id', 'pattern', 'scope', 'source')


def banned_faults(text, rules, lang):
    """content/banned-phrases.json: claims proved false on the live site. lang 'en', 'he' or None (a file in both)."""
    out = []
    for r in rules if isinstance(rules, list) else [rules]:
        if not isinstance(r, dict) or any(not r.get(k) for k in BANNED_KEYS) or r['scope'] not in ('EN', 'HE', 'both'):
            out.append(f'a rule without {", ".join(BANNED_KEYS)} (scope EN, HE or both): {str(r)[:80]}')
            continue
        if lang and r['scope'] != 'both' and r['scope'].lower() != lang:
            continue
        m = re.search(r['pattern'], text, re.I)
        if m:
            out.append(f'{r["id"]}: {m.group(0)!r} near {" ".join(text[max(0, m.start() - 50):m.end() + 30].split())!r}')
    return out


def bridge_faults(posts, indexed, href, own_paths):
    """B6: a post's bridge (content/radar.json posts.<slug>.bridge) goes to an indexable page in the sitemap that is
    not a project page, and a bridge line links no site page but that target (links to posts and images stay legal;
    the Hebrew line links the English address too, and the build points it at the twin). href: site_chrome.INTERNAL_HREF,
    own_paths: site_chrome.POST_OWN_PATHS, indexed: the sitemap's indexable paths, '/x/'."""
    out = []
    for slug, meta in sorted(posts.items()):
        b = meta.get('bridge') if isinstance(meta, dict) else None
        if not b:
            continue
        t = b.get('target') or ''
        if re.match(r'^/projects/', t):
            out.append(f'{slug}: target {t} is a project page (B6: an indexed guide or advisory page)')
        if t not in indexed:
            out.append(f'{slug}: target {t} is not an indexable page in the sitemap')
        for k in ('line_en', 'line_he'):
            for h in href.findall(b.get(k) or ''):
                if not h.startswith(own_paths) and h != t:
                    out.append(f'{slug}: {k} links {h}, not its target {t}')
    return out
# ---- end of the pure gate functions (tools/test_gate_checks.py runs this file up to this line)


ROOT =os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import site_chrome as sc  # noqa: E402  (the business line, the dash sanitizer's own leftover test)
import lang_split as LS  # noqa: E402  (one language per address, 2026-11-28: the twin paths and links)
SKIP_DIRS = {'.git', 'museum', '_museum', '__pycache__', 'node_modules', '.perf'}  # .perf: gitignored Lighthouse reports (tools/perf.sh); _museum: the museum host's publish folder (2026-11-28)
GATE_FILES = ('tools/check_site.py', 'tools/check_pages.py', 'qa_theodora.py')  # they carry the patterns they hunt
DASH = re.compile('[\\u2013\\u2014]')
PHONE = re.compile(r'\b\d{3}[ .-]\d{3}[ .-]\d{4}\b|\+1[ (]?\d{3}|\(\d{3}\) ?\d{3}[ .-]\d{4}|\b0\d{2}[ -]?\d{7}\b|\+972|551\D{0,3}246\D{0,3}6416')
BUSINESS_LINE = (sc.PHONE, sc.PHONE_TEL, sc.PHONE_SCHEMA)  # the one number allowed (Ron's SEO brief, 2026-09-29)
STREET = re.compile(r'demott|41 franklin', re.I)  # never a street address on the site (the brief's hard rule)
OLD_SAME_AS = ('facebook.com/stavtheodor/', 'stav-theodor-5542a476')
SITE = 'https://stavtheodor.com'
GENERATED_DIRS = ('radar', 'advisory', 'projects', 'for-designers', 'for-brokers', 'for-advisors', 'guide', 'art-curator-new-jersey', 'art-curator-new-york', 'contact', 'about',
                  'art-consultant-tenafly-nj', 'art-advisor-bergen-county',  # the town and county pages (Batch 3, 2026-09-29)
                  'art-advisor-westchester-ny',  # the Westchester area page (answers wave, 2026-09-30)
                  'privacy')  # the privacy page, linked from every footer (2026-11-19)
MERGED_DIRS = ('designers', 'our-team', 'our-team-1')  # forwarded to a real page (build-home.py MERGED_PATHS): a redirect stub without noindex (2026-09-29)
STUB_DIRS = ('2', 'questions', 'services', 'portfolio', 'blog', 'press', 'work-1') + MERGED_DIRS  # redirect stubs written by build-home.py, never indexable pages
MERGED_FILES = (os.path.join('advisory', 'is-an-art-advisor-worth-it-for-one-piece', 'index.html'),
                os.path.join('work-1', 'luxury-home-in-hertzliya-pituch', 'index.html'),
                os.path.join('work-1', 'st-regis-amman-jordan', 'index.html'))  # nested merged stubs, no noindex (build-home.py MERGED_PATHS, answers wave C-3, 2026-09-30)
STUB_FILES = (os.path.join('radar', 'what-to-see-july-2026', 'index.html'),) + MERGED_FILES  # nested redirect stubs (build-home.py OLD_PATHS, 2026-09-30)


def stub_path(path):
    return path.split(os.sep)[0] in STUB_DIRS or path in STUB_FILES
HOME_ANCHORS = ('about', 'what-i-do', 'portfolio', 'film', 'projects', 'advisory', 'radar', 'posts', 'faq', 'contact')
MUSEUM_LINK = re.compile(r'href="(?:https://stavtheodor\.com)?/museum/|href="#museum"|href="https?://museum\.stavtheodor\.com')  # never from a main page (P1.6, 2026-09-29)
REMOVED = ('images/portfolio/', 'theodora-film-2026-09.mp4')
# The first 16 hex digits of the SHA-256 of every Gemini-marked (or Gemini-processed) photo removed on 2026-09-28:
# the nine project photos and three homepage copies, and the masters they were cut from. None may come back, under any name.
BANNED_IMAGES = {
    '3f4cc55eb3845d10', 'c9fd6d649602759f', 'f5e14bd0de8efe4a', 'e117edd3a4973767', '95afc52c90fca405', '6e68c2dbc6d8738b',
    '8dfb8935fa61135a', 'dfa0d6c9e46035c1', '90ec74ddff1f3de2', '8514f7097561228d', 'c976f3f6ce8144bd', '6e2497d4663bb830',
    '718c475ac20d8e15', 'd2725a41bbd80339', 'dea7bfad1d6585e2', '9f87b708d526a6cf', '4f06600f6a0706f9', '3631076c645d4096',
    '21db47b8abf26e62', 'b78ea3fe28ec1622', 'f6070dab13b23b81',
    # 2026-10-06: the uncropped portfolio extracts behind the five photos cropped clean of the mark (Closter dining,
    # living and office, Ramat Gan living, the Bauhaus entry). The cropped files are allowed; these never are.
    '0a6cd1dccf611cc0', '2f1b55a0da2b1158', '7d2e7c937a09c142', '2743bd38ab88b3ce', 'b88df10922807695',
}
AGENT_FILES = ('llms.txt', 'answers.md')  # every buyer page is named in these (2026-09-28)
# The homepage's #industries tiles that are not buyer variants: the designers tile links /for-designers/ since
# /designers/ was merged into it (Ron's SEO brief, 2026-09-29, P1.5; build-home.py INDUSTRY_PAGES).
INDUSTRY_NON_VARIANTS = ('for-designers/',)
fails = []


def fail(gate, msg):
    fails.append(f'{gate}: {msg}')


# The buyer variants (content/variants/<id>.json): {their page: their URL}. Indexable and in sitemap-pages.xml
# since 2026-09-28 (Ron); linked only from the homepage's #industries section.
VARIANTS = {}
for _f in sorted(glob.glob(os.path.join('content', 'variants', '*.json'))):
    try:
        _path = json.load(open(_f, encoding='utf-8'))['path'].strip('/')
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        fail('variants', f'{_f} has no readable path ({e}): run python3 tools/check_variants.py')
        continue
    VARIANTS[os.path.normpath(os.path.join(_path, 'index.html'))] = f'{SITE}/{_path}/'


def walk(exts):
    for dirpath, dirnames, filenames in os.walk('.'):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            if f.endswith(exts):
                yield os.path.normpath(os.path.join(dirpath, f))


def read(path):
    return open(path, encoding='utf-8', errors='replace').read()


class VisibleText(HTMLParser):
    """The text a reader sees with the switch on English: an emulation of the stylesheet's
    body.lang-en rules (data-l="he", lang="he", .post-title-he and the English switch
    button are hidden), with scripts, styles and the <head> left out."""
    VOID = {'img', 'br', 'hr', 'meta', 'link', 'input', 'source', 'wbr', 'area', 'base', 'col', 'embed', 'param', 'track'}
    SKIP = {'script', 'style', 'noscript', 'template', 'head', 'title'}

    def __init__(self, view='en'):
        super().__init__(convert_charrefs=True)
        self.stack, self.hidden, self.skipped, self.parts = [], 0, 0, []
        self.view = view

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        a = dict(attrs)
        classes = (a.get('class') or '').split()
        if self.view == 'he':  # the Hebrew view (a Hebrew address, 2026-11-18): the mirror of the rules below
            hide = (a.get('data-l') == 'en' or (a.get('lang') == 'en' and tag != 'html') or 'post-title-en' in classes
                    or 'post-body-en' in classes or a.get('data-lang') == 'he')
        else:
            hide = (a.get('data-l') == 'he' or (a.get('lang') == 'he' and tag != 'html') or 'post-title-he' in classes
                    or (tag == 'button' and a.get('data-lang') == 'en'))
        skip = tag in self.SKIP
        self.stack.append((tag, hide, skip))
        self.hidden += hide
        self.skipped += skip

    def handle_endtag(self, tag):
        if tag in self.VOID or not any(t == tag for t, _, _ in self.stack):
            return  # a self-closing <img /> or a stray end tag must not pop an open block
        while self.stack:
            t, hide, skip = self.stack.pop()
            self.hidden -= hide
            self.skipped -= skip
            if t == tag:
                break

    def handle_data(self, data):
        if not self.hidden and not self.skipped:
            self.parts.append(data)


LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’\-]*")
HEBREW_WORD = re.compile(r'[֐-׿][֐-׿\'"׳״\-]*')


def visible_language(text, view='en'):
    """(latin words, hebrew words) in what the English reader sees (view='he': the Hebrew reader)."""
    v = VisibleText(view)
    v.feed(text)
    seen = ' '.join(v.parts)
    return len(LATIN_WORD.findall(seen)), len(HEBREW_WORD.findall(seen))


def on_site_file(url):
    """The file a stavtheodor.com URL serves, or None for an off-site URL."""
    if not url.startswith(SITE + '/'):
        return None
    rel = url[len(SITE) + 1:].split('#')[0].split('?')[0]
    if rel == '' or rel.endswith('/'):
        rel += 'index.html'
    return rel


def check_schema(path, block, n):
    """The Rich Results Test, the part of it that runs without Google: required fields per type,
    sequential breadcrumbs, absolute URLs that resolve, no editor keys on the page."""
    def bad(msg):
        fail('schema', f'{path} block {n}: {msg}')

    def types(d):
        t = d.get('@type') if isinstance(d, dict) else None
        return t if isinstance(t, list) else [t] if t else []

    def walk(node, trail=''):
        if isinstance(node, dict):
            for k, v in node.items():
                if k.startswith('_'):
                    bad(f'editor key {trail}{k} leaked onto the page')
                if k in ('url', 'item', 'image', 'logo', 'mainEntityOfPage', 'sameAs') and isinstance(v, str) and v.startswith('http'):
                    rel = on_site_file(v)
                    if rel and not os.path.exists(rel):
                        bad(f'{trail}{k} {v} does not resolve')
                    if not v.startswith('https://'):
                        bad(f'{trail}{k} {v} is not https')
                walk(v, f'{trail}{k}.')
        elif isinstance(node, list):
            for v in node:
                walk(v, trail)

    walk(block)
    nodes = block.get('@graph', [block]) if isinstance(block, dict) else []
    for d in nodes:
        t = types(d)
        if 'FAQPage' in t:
            qs = d.get('mainEntity') or []
            if not qs:
                bad('FAQPage without questions')
            for q in qs:
                if 'Question' not in types(q) or not q.get('name') or not (q.get('acceptedAnswer') or {}).get('text'):
                    bad('FAQPage question without a name or an answer text')
        if 'BreadcrumbList' in t:
            items = d.get('itemListElement') or []
            if not items:
                bad('BreadcrumbList without items')
            for i, it in enumerate(items, 1):
                if it.get('position') != i or not it.get('name') or not str(it.get('item', '')).startswith('https://'):
                    bad(f'BreadcrumbList item {i} needs position {i}, a name and an absolute item URL')
        if 'BlogPosting' in t:
            for k in ('headline', 'datePublished', 'author', 'url', 'mainEntityOfPage'):
                if not d.get(k):
                    bad(f'BlogPosting without {k}')
        if 'Service' in t:
            for k in ('name', 'provider', 'areaServed', 'serviceType'):
                if not d.get(k):
                    bad(f'Service without {k}')
        if 'Person' in t and d.get('@id'):
            for k in ('name', 'url', 'jobTitle', 'sameAs'):
                if not d.get(k):
                    bad(f'Person without {k}')
        if 'ProfessionalService' in t and d.get('@id'):
            for k in ('name', 'url', 'address', 'sameAs', 'areaServed', 'email'):
                if not d.get(k):
                    bad(f'ProfessionalService without {k}')
            if d.get('telephone') != sc.PHONE_SCHEMA:
                bad(f'ProfessionalService telephone is not {sc.PHONE_SCHEMA}')
    graph_rules(bad, block)


def graph_rules(bad, block):
    """Ron's SEO brief of 2026-09-29, P0.4: one full ProfessionalService per graph, THEODORA and Stav referenced
    elsewhere by @id only, no geo and no streetAddress on either, no Tel Aviv or Israel in any areaServed, no
    old sameAs URL. Used for every page, museum pages included."""
    fulls = []

    def visit(node):
        if isinstance(node, dict):
            types = node.get('@type') if isinstance(node.get('@type'), list) else [node.get('@type')]
            if any(x in ('ProfessionalService', 'LocalBusiness', 'Organization') for x in types) and (
                    node.get('@id') == sc.ORG_ID or node.get('name') == 'THEODORA'):
                fulls.append(node)
            if any(x in ('Person',) for x in types) and node.get('@id') != sc.STAV_ID and str(node.get('name', '')).startswith('Stav Theodor'):
                bad('a second copy of Stav (reference {"@id": "%s"} instead)' % sc.STAV_ID)
            if node.get('@id') in (sc.ORG_ID, sc.STAV_ID) or node.get('name') == 'THEODORA' or str(node.get('name', '')).startswith('Stav Theodor'):
                if 'geo' in node or 'streetAddress' in json.dumps(node.get('address', {})):
                    bad(f'geo or streetAddress on {node.get("@id") or node.get("name")} (never a street address)')
            if 'areaServed' in node and re.search(r'tel aviv|israel|"IL"', json.dumps(node['areaServed'], ensure_ascii=False), re.I):
                bad('Tel Aviv or Israel in an areaServed (it stays in the copy, never in the schema)')
            for u in node.get('sameAs') or [] if isinstance(node.get('sameAs'), list) else []:
                if any(o in u for o in OLD_SAME_AS):
                    bad(f'old sameAs URL {u}')
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(block)
    if len(fulls) != 1:
        bad(f'{len(fulls)} definitions of THEODORA (want exactly one full node, {sc.ORG_ID}; reference it by @id elsewhere)')


def chrome_only(text, path):
    """What the build wrote itself: scripts, post articles and timeline entries stripped."""
    text = re.sub(r'<script.*?</script>', '', text, flags=re.S)
    if path.endswith('.html'):
        text = re.sub(r'<article class="post.*?</article>', '', text, flags=re.S)
        text = re.sub(r'<a class="entry reveal".*?</a>', '', text, flags=re.S)
        text = re.sub(r'<!-- POST TEMPLATE.*?-->', '', text, flags=re.S)
    return text


# ---- Art Radar: a post page is the post's own text; a topic hub (content/radar.json, "hub": true, 2026-11-18) is a
# page like any other and gets every gate
RADAR_HUBS = {os.path.join('radar', t['slug'], 'index.html') for t in sc.read_radar_meta()['topics'] if t.get('hub')}


# One language per address (Ron, 2026-11-28 night): every page has a Hebrew twin at <address>he/ (the Art Radar test of
# 2026-11-18, content/radar.json he_pages, was the first ten). The 10 he_pages URLs stay exactly as they were.
HE_PAGES = list(sc.read_radar_meta().get('he_pages', []))
# Stav's own English post text that quotes a Hebrew title (her words are never rewritten): the only Hebrew an English
# page may show outside the language switch.
HEBREW_IN_STAV_EN = ('תרגלתי סטודיו',)
HEB = re.compile(r'[\u0590-\u05ff]')
TEXT_ATTRS = re.compile(r'\s(alt|title|aria-label|placeholder|content|data-alt-he|data-msg-he)="([^"]*)"')
HREFLANG = re.compile(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">')


def hreflang_ok(s, en_url):
    """Exactly the pair's three links: en and x-default to the English address, he to the Hebrew one."""
    want = {('en', en_url), ('he', en_url + 'he/'), ('x-default', en_url)}
    got = HREFLANG.findall(s)
    return len(got) == 3 and set(got) == want and s.count('hreflang=') == 3 + s.count('<a data-lang=')


def radar_post_page(path):
    if LS.is_he_path(path):  # a Hebrew twin is what its English page is (2026-11-28)
        path = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(path)), 'index.html'))
    return (path.startswith('radar' + os.sep) and path != os.path.join('radar', 'index.html')
            and path not in RADAR_HUBS)


# ---- entities: an HTML entity split by a tag (&#<span...>x27</span>;) shows as code on the page (2026-11-18), and so
# does one escaped twice (&amp;#x27;, &amp;quot;; 2026-11-29)
for path in walk(('.html',)):
    if path.split(os.sep)[0] in ('templates', 'content'):
        continue
    for msg in entity_faults(read(path)):
        fail('entities', f'{path}: {msg}')


# ---- dashes and phones, over every text file the site ships or builds from
for path in walk(('.html', '.txt', '.md', '.json', '.py', '.css', '.js', '.xml')):
    if path in GATE_FILES:
        continue
    s = read(path)
    body = chrome_only(s, path)
    if path == 'AGENTS.md':  # rule 3.2 spells the two characters it bans; the Work Log is other sessions' history
        body = body.split('## 7. Work Log')[0].replace('No em dashes (\u2014) and no en dashes (\u2013)', '')
    if radar_post_page(path):
        body = re.sub(r'<head>.*?</head>', '', body, flags=re.S)  # title and meta carry the post's own headline
    if path.endswith('.html') and path.split(os.sep)[0] not in ('templates', 'content'):
        left = sc.dash_leftovers(s)  # a page: everything outside href, src and srcset, scripts and JSON-LD included
        if left:
            fail('dashes', f'{path}: {len(left)} dash(es), first {left[0]!r}')
    else:
        m = DASH.search(body)
        if m:
            fail('dashes', f'{path}: {body[max(0, m.start() - 40):m.end() + 20]!r}')
    bare = s
    for allowed in BUSINESS_LINE:
        bare = bare.replace(allowed, '')
    m = PHONE.search(bare)
    if m:
        fail('phones', f'{path}: {m.group(0)!r} (only the business line {sc.PHONE} may appear)')
    if STREET.search(s) and path not in ('AGENTS.md', 'content/BRIEF.md'):
        fail('nap', f'{path}: a street address ({STREET.search(s).group(0)!r})')

# ---- pages
pages = ['index.html', '404.html'] + [p for p in walk(('.html',)) if p.split(os.sep)[0] in GENERATED_DIRS + STUB_DIRS]
for path in VARIANTS:
    if os.path.exists(path):
        pages.append(path)
        if os.path.exists(LS.he_path(path)):
            pages.append(LS.he_path(path))
    else:
        fail('variants', f'{path} is missing: run python3 build.py')
pages = sorted(set(pages))
home = read('index.html')

for path in pages:
    s = read(path)
    is_stub = stub_path(path) or path in ('404.html',)
    must_noindex = is_stub and path.split(os.sep)[0] not in MERGED_DIRS and path not in MERGED_FILES  # the buyer variants are indexable since 2026-09-28
    he_page = LS.is_he_path(path)
    en_path = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(path)), 'index.html')) if he_page else path
    en_url = LS.url_of(en_path)
    if not is_stub and path != '404.html':
        en, he = s.count('data-l="en"'), s.count('data-l="he"')
        if he_page:
            if en or not he:
                fail('twins', f'{path}: a Hebrew address carries {en} English twins and {he} Hebrew ones')
            if not os.path.exists(en_path):
                fail('twins', f'{path}: no English page at {en_path}')
            else:
                want = read(en_path).count('data-l="en"') - (3 if radar_post_page(path) else 0)
                if he != want:
                    fail('twins', f'{path}: {he} Hebrew twins, its English page {en_path} has {want} English ones')
        else:
            if he or not en:
                fail('twins', f'{path}: an English address carries {en} English twins and {he} Hebrew ones')
            if LS.has_hebrew(path) and not os.path.exists(LS.he_path(path)):
                fail('twins', f'{path}: no Hebrew twin at {LS.he_path(path)}')
    ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    if not is_stub:
        if len(ld_blocks) != 1:
            fail('schema', f'{path}: {len(ld_blocks)} JSON-LD blocks (want exactly one graph)')
        if f'href="{sc.PHONE_TEL}"' not in s:
            fail('nap', f'{path}: no click to call link href="{sc.PHONE_TEL}"')
    for i, block in enumerate(ld_blocks):
        try:
            parsed = json.loads(block)
        except Exception as e:
            fail('jsonld', f'{path} block {i + 1}: {e}')
            continue
        if not is_stub:
            check_schema(path, parsed, i + 1)
    has_noindex = 'name="robots" content="noindex"' in s
    if must_noindex and not has_noindex:
        fail('noindex', f'{path} should be noindex')
    if not must_noindex and has_noindex:
        fail('noindex', f'{path} must be indexable')
    if not is_stub and path != '404.html' and he_page:
        if not re.search(r'<html lang="he" data-default-lang="he" data-lang-pin="he"', s):
            fail('lang', f'{path}: <html lang="he" ... data-lang-pin="he"> missing (a Hebrew address opens in Hebrew)')
        if not re.search(r'<body class="lang-he"', s):
            fail('lang', f'{path}: <body class="lang-he"> missing')
        if not hreflang_ok(s, en_url):
            fail('lang', f'{path}: hreflang must be exactly en, he and x-default for {en_url}')
        if f'rel="canonical" href="{en_url}he/"' not in s:
            fail('lang', f'{path}: canonical is not itself')
        if 'post-body-en' in s:
            fail('lang', f'{path}: a Hebrew address carries the Hebrew body only')
        latin, hebrew = visible_language(s, view='he')
        share = hebrew / max(1, latin + hebrew)
        if share < 0.8:
            fail('lang', f'{path}: only {share:.0%} of visible words are Hebrew ({hebrew} Hebrew, {latin} Latin)')
        body = s.split('<body', 1)[-1]
        for tag in re.findall(r'<a\b[^>]*>', body):
            href = re.search(r'\shref="([^"]*)"', tag)
            if href and 'data-lang="' not in tag and 'hreflang="' not in tag and LS.twin_href(href.group(1)):
                fail('lang', f'{path}: links {href.group(1)}, which has a Hebrew twin at {LS.twin_href(href.group(1))}')
    elif not is_stub and path != '404.html':
        if not re.search(r'<html lang="en" data-default-lang="en" data-lang-pin="en"', s):
            fail('lang', f'{path}: <html lang="en" ... data-lang-pin="en"> missing')
        if not re.search(r'<body class="lang-en"', s):
            fail('lang', f'{path}: <body class="lang-en"> missing (English must be the default without JS)')
        if LS.has_hebrew(path) and not hreflang_ok(s, en_url):  # outside radar/: none at all (the english gate)
            fail('lang', f'{path}: hreflang must be exactly en, he and x-default for {en_url}')
        latin, hebrew = visible_language(s)
        share = latin / max(1, latin + hebrew)
        if share < 0.9:
            fail('lang', f'{path}: only {share:.0%} of visible words are Latin ({latin} Latin, {hebrew} Hebrew)')
        v = VisibleText('en')
        v.feed(re.sub(r'<div class="lang-switch".*?</div>', '', s, flags=re.S))
        seen = ' '.join(v.parts) + ' ' + ' '.join(val for k, val in TEXT_ATTRS.findall(re.sub(r'<script.*?</script>', '', s, flags=re.S))
                                                   if not (k == 'aria-label' and val == LS.SWITCH_LABEL['en']))
        for q in HEBREW_IN_STAV_EN:
            seen = seen.replace(q, '')
        if HEB.search(seen):
            m = HEB.search(seen)
            fail('lang', f'{path}: Hebrew on an English address near {seen[max(0, m.start() - 30):m.end() + 30]!r}')
    if MUSEUM_LINK.search(s):
        fail('museum', f'{path} links the museum ({MUSEUM_LINK.search(s).group(0)!r}); no main page does since 2026-09-29 (P1.6)')
    for m_link in re.finditer(r'\b(href|src)="([^"]+)"', s):
        attr, target = m_link.group(1), m_link.group(2)
        if target.startswith(('http://', 'https://', 'mailto:', 'data:', 'tel:', '//')):
            if target.startswith('https://stavtheodor.com/'):
                target = target[len('https://stavtheodor.com'):]
            else:
                continue
        if target.startswith('#'):
            frag, rel_target = target[1:], None
        elif '#' in target:
            rel_target, frag = target.split('#', 1)
        else:
            rel_target, frag = target, None
        if rel_target is not None and rel_target != '':
            fs = rel_target.lstrip('/') if rel_target.startswith('/') else os.path.normpath(os.path.join(os.path.dirname(path), rel_target))
            fs = fs.split('?')[0]
            if fs == '' or os.path.isdir(fs):
                fs = os.path.join(fs, 'index.html') if fs else 'index.html'
            if not os.path.exists(fs):
                fail('links', f'{path} -> {target}')
                continue
            if frag and fs.endswith('.html') and f'id="{frag}"' not in read(fs):
                fail('links', f'{path} -> {target} (no id="{frag}" on {fs})')
        elif frag and f'id="{frag}"' not in s:
            fail('links', f'{path} -> {target} (no id="{frag}" on the page)')

# ---- english: English only, except Art Radar (Ron, 2026-11-29)
for path in walk(('.html',)):
    if path.split(os.sep)[0] in ('templates', 'content') or LS.has_hebrew(path):
        continue
    s = read(path)
    if LS.is_he_path(path):
        fail('english', f'{path}: a Hebrew address outside radar/ (git rm -r {os.path.dirname(path)})')
    if HEB.search(s):
        m = HEB.search(s)
        fail('english', f'{path}: a Hebrew letter near {s[max(0, m.start() - 40):m.end() + 20]!r}')
    if '<div class="lang-switch"' in s or 'hreflang=' in s or 'og:locale:alternate" content="he_IL"' in s:
        fail('english', f'{path}: a language switch, an hreflang link or a Hebrew og:locale:alternate outside radar/')

# ---- the homepage
for a in HOME_ANCHORS:
    if f'id="{a}"' not in home:
        fail('anchors', f'index.html has no id="{a}"')
if '<article class="post' in home:
    fail('posts', 'index.html contains an Art Radar article; posts live in content/posts.html')


def faq_mirror(path, lang='en'):
    """The visible questions on a homepage-shaped page (index.html, a buyer variant, and since 2026-11-28 their Hebrew
    twins) equal its FAQPage schema."""
    s = read(path)
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    faq = [n for b in blocks for n in (json.loads(b).get('@graph') or [json.loads(b)]) if n.get('@type') == 'FAQPage']
    if len(faq) != 1:
        fail('faq', f'{len(faq)} FAQPage nodes on {path} (want one)')
        return
    schema = [(q['name'], q['acceptedAnswer']['text']) for q in faq[0]['mainEntity']]
    visible = [(H.unescape(q).strip(), H.unescape(a).strip()) for q, a in re.findall(
        r'<details class="qa"[^>]*>\s*<summary><h3 class="serif"><span data-l="' + lang + r'"[^>]*>(.*?)</span>.*?<p class="body"><span data-l="' + lang + r'"[^>]*>(.*?)</span>', s, re.S)]
    if schema != visible:
        fail('faq', f'{path}: visible FAQ differs from the FAQPage schema ({len(schema)} schema, {len(visible)} visible)')


for path in ['index.html'] + sorted(p for p in VARIANTS if os.path.exists(p)):
    faq_mirror(path)
    if os.path.exists(LS.he_path(path)):
        faq_mirror(LS.he_path(path), 'he')

# every other Hebrew page: its FAQPage questions and answers are Hebrew text the page shows (2026-11-28)
for path in pages:
    if not LS.is_he_path(path) or stub_path(path):
        continue
    s = read(path)
    shown = ' '.join(H.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<script.*?</script>', '', s.split('<body', 1)[-1], flags=re.S))).split())
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        for n in json.loads(b).get('@graph') or []:
            if n.get('@type') != 'FAQPage':
                continue
            if n.get('inLanguage') != 'he':
                fail('faq', f'{path}: FAQPage inLanguage is {n.get("inLanguage")!r}, not "he"')
            for q in n.get('mainEntity') or []:
                for t in (q.get('name', ''), (q.get('acceptedAnswer') or {}).get('text', '')):
                    flat = ' '.join(H.unescape(re.sub(r'<[^>]+>', '', t)).split())
                    if not HEB.search(flat) or flat not in shown:
                        fail('faq', f'{path}: FAQPage text is not the visible Hebrew: {flat[:60]!r}')

# ---- the homepage's industries section links every buyer variant once, and nothing links them elsewhere (above)
_home = read('index.html') if os.path.exists('index.html') else ''
_ind = re.search(r'<section\b[^>]*\bid="industries"[^>]*>.*?</section>', _home, re.S)
if VARIANTS and not _ind:
    fail('variants', 'index.html has no #industries section linking the buyer variants')
elif _ind:
    _links = re.findall(r'<a\b[^>]*\bhref="/([^"#?]*)"', _ind.group(0))
    for _p in VARIANTS:
        _want = os.path.dirname(_p).replace(os.sep, '/') + '/'
        if _links.count(_want) != 1:
            fail('variants', f'index.html #industries links /{_want} {_links.count(_want)} times, expected once')
    for _p in INDUSTRY_NON_VARIANTS:
        if _links.count(_p) != 1:
            fail('variants', f'index.html #industries links /{_p} {_links.count(_p)} times, expected once')
    for _l in _links:
        if os.path.normpath(os.path.join(_l, 'index.html')) not in VARIANTS and _l not in INDUSTRY_NON_VARIANTS:
            fail('variants', f'index.html #industries links /{_l}, which is not a buyer variant')

# ---- the buyer variants are named nowhere an agent or a crawler reads a map of the site
for f in AGENT_FILES:
    if not os.path.exists(f):
        continue
    s = read(f)
    for url in VARIANTS.values():
        if url not in s:
            fail('variants', f'{f} does not name the buyer page {url}')

# ---- the sitemaps: an index, every indexable page once, every loc a file, nothing noindex
sitemap_index = read('sitemap.xml') if os.path.exists('sitemap.xml') else ''
if '<sitemapindex' not in sitemap_index:
    fail('sitemap', 'sitemap.xml is not a sitemap index (tools/build_sitemap.py writes it)')
listed = {}
for child_url in re.findall(r'<loc>([^<]+)</loc>', sitemap_index):
    child = on_site_file(child_url)
    if not child or not os.path.exists(child):
        fail('sitemap', f'child sitemap {child_url} is missing')
        continue
    for loc in re.findall(r'<loc>([^<]+)</loc>', read(child)):
        listed.setdefault(loc, []).append(child)
_all_locs = [loc for child_url in re.findall(r'<loc>([^<]+)</loc>', sitemap_index)
             for loc in (re.findall(r'<loc>([^<]+)</loc>', read(on_site_file(child_url))) if on_site_file(child_url) and os.path.exists(on_site_file(child_url)) else [])]
for _url in VARIANTS.values():
    if _all_locs.count(_url) != 1:
        fail('variants', f'the buyer page {_url} is listed {_all_locs.count(_url)} times across the sitemaps, expected once')
for loc, where in listed.items():
    if len(where) > 1:
        fail('sitemap', f'{loc} is listed in {len(where)} sitemaps')
    rel = on_site_file(loc)
    if not rel or not os.path.exists(rel):
        fail('sitemap', f'{loc} does not resolve to a file')
    elif 'name="robots" content="noindex"' in read(rel):
        fail('sitemap', f'{loc} is noindex and must not be listed')
for path in walk(('.html',)):
    if path == '404.html' or stub_path(path):
        continue
    s = read(path)
    if 'data-subject="' in s and path not in VARIANTS and not (LS.is_he_path(path) and LS.norm(os.path.join(os.path.dirname(os.path.dirname(path)), 'index.html')) in {LS.norm(v) for v in VARIANTS}):
        fail('variants', f'{path} is a buyer variant page but not a current variant: stale variant folder? git rm -r {os.path.dirname(path) or path}')
        continue
    if 'name="robots" content="noindex"' in s:
        fail('variants', f'{path} is noindex but not a stub: a stale buyer page folder? git rm -r {os.path.dirname(path) or path}')
        continue
    if not path.endswith('index.html'):
        continue  # only directory index pages are site URLs
    url = SITE + '/' + path[:-len('index.html')].replace(os.sep, '/')
    if url not in listed:
        fail('sitemap', f'{path} is indexable but in no sitemap')

# ---- bridge (B6, 2026-11-29; #87 bridged a post to a project page): every Art Radar bridge goes to an indexable page in
# the sitemap that is not a project page, and its lines link that target and no other site page
INDEXED = {loc[len(SITE):] for loc in listed if on_site_file(loc) and os.path.exists(on_site_file(loc))
           and 'name="robots" content="noindex"' not in read(on_site_file(loc))}
for msg in bridge_faults(sc.read_radar_meta().get('posts', {}), INDEXED, sc.INTERNAL_HREF, sc.POST_OWN_PATHS):
    fail('bridge', f'content/radar.json {msg}')


def json_file(path, gate):
    try:
        return json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError) as e:
        fail(gate, f'{path} cannot be read ({e})')
        return []


# ---- locked (W12 and the privacy page, 2026-11-29): Ron's agreed lines and the form disclosure stay byte for byte in
# every place content/locked-phrases.json lists (tools/check_lane.py keeps that file out of the auto-ship lane)
for msg in locked_faults(json_file(os.path.join('content', 'locked-phrases.json'), 'locked'),
                         lambda p: read(p) if os.path.isfile(p) else None):
    fail('locked', msg)

# ---- room-word (W2, 2026-11-29; live defects #54, #95, #106): no "room" in the headings, leads, intro lines and eyebrows
# of an indexable English page, Art Radar posts and Stav's post titles left alone. ROOM_BASELINE holds what main
# carried when the gate was added (page, text): a copy fix takes the line out of here in the same PR.
ROOM_BASELINE = {
    ('advisory/art-advisor-vs-consultant-vs-decorator/index.html', "a gallery's advisory represents its artists, a decorator designs the room, an installer hangs what you own, and an independent art advisor represents you, the buyer, from choosing the work to hanging it."),
    ('advisory/help-choosing-art-for-my-home-nyc/index.html', 'I read the rooms and the light, bring you a short, edited selection from any gallery, auction or artist, negotiate on your side, and manage framing and installation.'),
    ('art-curator-new-york/index.html', "I trained as an art curator, and as an art consultant I read the rooms, the light and the building, work inside your designer's plan rather than around it, and find, negotiate and install the art, from a first conversation to the day it is hung."),
    ('guide/hotel-artwork/index.html', 'How to decorate a room like a hotel?'),
    ('guide/how-to-choose-art-for-your-home/index.html', 'How do you pick wall art for a room?'),
    ('guide/how-to-choose-art-for-your-home/index.html', 'Should art match the room?'),
    ('hotels/index.html', 'The arrival piece guests remember, and one collection from the lobby to the room.'),
    ('hotels/index.html', 'How a hotel collection is built, from the arrival piece to the room'),
    ('investment-firms/index.html', 'The rooms where decisions are made'),
    ('restaurants/index.html', 'If you are opening, redesigning or adding a private room, start here.'),
    ('restaurants/index.html', 'Can we start with one room, like the private dining room?'),
    ('wealth-managers/index.html', 'What kind of art suits a room where clients talk about their money?'),
}
STAV_TITLES = frozenset(plain(p.get('title_en', '')) for p in sc.read_posts()[1])
for path in pages:
    if LS.is_he_path(path) or stub_path(path) or path == '404.html' or radar_post_page(path):
        continue
    for kind, text in room_faults(chrome_only(read(path), path), STAV_TITLES):
        if (path.replace(os.sep, '/'), text) not in ROOM_BASELINE:
            fail('room-word', f'{path}: {kind} says room (W2, write space): {text[:160]!r}')

# ---- banned (2026-11-29; live defects #33, #51, #53): known-false claims, content/banned-phrases.json, on no
# indexable page (head, meta and JSON-LD included), in llms.txt, answers.md or the growth part of llms-full.txt.
# Stav's own words are not scanned: the post pages, the post articles and cards, a topic hub's quotes from her posts.
BANNED = json_file(os.path.join('content', 'banned-phrases.json'), 'banned')


def banned_text(s, path):
    s = re.sub(r'<script(?![^>]*application/ld\+json)[^>]*>.*?</script>', '', s, flags=re.S)
    s = re.sub(r'<article class="post.*?</article>|<a class="entry reveal".*?</a>', '', s, flags=re.S)
    if path in RADAR_HUBS or (LS.is_he_path(path) and os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(path)), 'index.html')) in RADAR_HUBS):
        s = re.sub(r'<blockquote>.*?</blockquote>', '', s, flags=re.S)  # a hub's quotes are Stav's words
    return H.unescape(s) + '\n' + H.unescape(re.sub(r'<[^>]+>', ' ', s))


for path in pages:
    if stub_path(path) or path == '404.html' or radar_post_page(path):
        continue
    for msg in banned_faults(banned_text(read(path), path), BANNED, 'he' if LS.is_he_path(path) else 'en'):
        fail('banned', f'{path}: {msg}')
for f in ('llms.txt', 'answers.md', 'llms-full.txt'):
    if os.path.exists(f):
        for msg in banned_faults(read(f).split('\n## Art Radar posts\n')[0], BANNED, None):
            fail('banned', f'{f}: {msg}')

# ---- removed assets: no reference anywhere, no file left
for path in walk(('.html', '.txt', '.md', '.py', '.json', '.css', '.js', '.xml')):
    if path in GATE_FILES or path == 'AGENTS.md':
        continue
    s = read(path)
    for r in REMOVED:
        if r in s:
            fail('removed', f'{path} references {r}')
for r in REMOVED:
    if os.path.exists(r.rstrip('/')) or os.path.exists(os.path.join('videos', r)):
        fail('removed', f'{r} still exists in the tree')

import hashlib
for path in walk(('.jpg', '.jpeg', '.png', '.webp')):
    if hashlib.sha256(open(path, 'rb').read()).hexdigest()[:16] in BANNED_IMAGES:
        fail('removed', f'{path} is one of the AI-marked photos removed on 2026-09-28 (AGENTS.md Work Log): delete it')

# ---- museum/ (skipped by walk() above: its data files quote Wikipedia): every page is dash free, has the
# click to call link and one JSON-LD graph that follows the same rules (2026-09-29). The 3D gallery app is
# noindex and in no sitemap; it only needs the link.
for path in sorted(glob.glob(os.path.join('museum', '**', '*.html'), recursive=True)):
    if path.startswith(os.path.join('museum', 'tools')) or path.startswith(os.path.join('museum', 'vendor')):
        continue
    s = read(path)
    left = sc.dash_leftovers(s)
    if left:
        fail('dashes', f'{path}: {len(left)} dash(es), first {left[0]!r}')
    bare = s
    for allowed in BUSINESS_LINE:
        bare = bare.replace(allowed, '')
    m = PHONE.search(bare)
    if m:
        fail('phones', f'{path}: {m.group(0)!r}')
    if STREET.search(s):
        fail('nap', f'{path}: a street address')
    if f'href="{sc.PHONE_TEL}"' not in s:
        fail('nap', f'{path}: no click to call link href="{sc.PHONE_TEL}"')
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    if path == os.path.join('museum', 'gallery', 'index.html'):
        continue
    if len(blocks) != 1:
        fail('schema', f'{path}: {len(blocks)} JSON-LD blocks (want exactly one graph)')
    for i, block in enumerate(blocks):
        try:
            graph_rules(lambda msg, p=path, n=i + 1: fail('schema', f'{p} block {n}: {msg}'), json.loads(block))
        except ValueError as e:
            fail('jsonld', f'{path} block {i + 1}: {e}')

# ---- museum.stavtheodor.com (2026-11-28): the publish folder of the museum's own host, _museum/
# (museum/tools/build_museum_site.py), pushed to Ronkimhi/theodora-museum by .github/workflows/pages.yml.
MUSEUM_OUT = '_museum'
MUSEUM_HOST = 'https://museum.stavtheodor.com'
MUSEUM_CREDIT = '<a href="https://stavtheodor.com/">Created by THEODORA Art Advisory</a>'
OLD_MUSEUM_PATH = re.compile(r'(?<=["\'`(])/museum/|stavtheodor\.com/museum')
PRIVATE_TEXT = re.compile(r'/Users/|ron-brain|the-system-v8|B-brain|M-memory')
if os.path.exists('sitemap-museum.xml'):  # tools/merge_main.py takes main's copy of a conflicted sitemap: never bring it back
    fail('museum', 'sitemap-museum.xml is back; the museum sitemap is _museum/sitemap.xml on its own host since 2026-11-28 (git rm it)')
for m in re.findall(r'<loc>([^<]+)</loc>', sitemap_index):
    if 'museum' in m:
        fail('museum', f'sitemap.xml still names a museum sitemap ({m}); the museum has its own host since 2026-11-28')


def museum_file(url):
    """The _museum/ file a museum.stavtheodor.com URL or root relative path serves, or None."""
    from urllib.parse import urlsplit, unquote
    u = urlsplit(url)
    if u.scheme and u.netloc != 'museum.stavtheodor.com':
        return None
    path = unquote(u.path or '/')
    rel = os.path.join(MUSEUM_OUT, path.lstrip('/'))
    return os.path.join(rel, 'index.html') if path.endswith('/') else rel


if not os.path.isdir(MUSEUM_OUT):
    fail('museum', f'{MUSEUM_OUT}/ is missing: python3 build.py writes it (museum/tools/build_museum_site.py)')
else:
    for f, want in (('CNAME', 'museum.stavtheodor.com\n'), ('.nojekyll', None), ('robots.txt', None), ('sitemap.xml', None)):
        p = os.path.join(MUSEUM_OUT, f)
        if not os.path.exists(p):
            fail('museum', f'{p} is missing')
        elif want is not None and read(p) != want:
            fail('museum', f'{p} must read {want!r}')
    robots = read(os.path.join(MUSEUM_OUT, 'robots.txt')) if os.path.exists(os.path.join(MUSEUM_OUT, 'robots.txt')) else ''
    if f'Sitemap: {MUSEUM_HOST}/sitemap.xml' not in robots or 'Sitemap: https://stavtheodor.com' in robots:
        fail('museum', f'{MUSEUM_OUT}/robots.txt must name {MUSEUM_HOST}/sitemap.xml and no other sitemap')
    m_listed = re.findall(r'<loc>([^<]+)</loc>', read(os.path.join(MUSEUM_OUT, 'sitemap.xml'))) if os.path.exists(os.path.join(MUSEUM_OUT, 'sitemap.xml')) else []
    for loc in m_listed:
        rel = museum_file(loc)
        if not loc.startswith(MUSEUM_HOST + '/') or not rel or not os.path.exists(rel):
            fail('museum', f'{MUSEUM_OUT}/sitemap.xml: {loc} is not a museum.stavtheodor.com page that exists')
        if m_listed.count(loc) > 1:
            fail('museum', f'{MUSEUM_OUT}/sitemap.xml lists {loc} {m_listed.count(loc)} times')
    m_pages = 0
    for dirpath, dirnames, filenames in os.walk(MUSEUM_OUT):
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, MUSEUM_OUT).replace(os.sep, '/')
            if not fn.endswith(('.html', '.js', '.css', '.xml', '.txt', '.md', '.json')):
                continue
            s = read(path)
            if PRIVATE_TEXT.search(s):
                fail('museum', f'{path}: private text {PRIVATE_TEXT.search(s).group(0)!r} (the museum repo is public)')
            if rel.startswith('vendor/') or rel.startswith('data/'):
                continue
            if OLD_MUSEUM_PATH.search(s):
                fail('museum', f'{path}: an old /museum/ address ({OLD_MUSEUM_PATH.search(s).group(0)!r}); the museum lives at the root of {MUSEUM_HOST}')
            if not fn.endswith('.html'):
                continue
            m_pages += 1
            url = MUSEUM_HOST + '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
            left = sc.dash_leftovers(s)
            if left:
                fail('dashes', f'{path}: {len(left)} dash(es), first {left[0]!r}')
            if f'href="{sc.PHONE_TEL}"' not in s:
                fail('nap', f'{path}: no click to call link href="{sc.PHONE_TEL}"')
            for attr, ref in re.findall(r'\b(href|src)="([^"#]+)', s):
                if ref.startswith(('http://', 'https://', 'mailto:', 'tel:', 'data:', 'javascript:', '//')) and not ref.startswith(MUSEUM_HOST):
                    continue
                target = museum_file(ref.split('?')[0])
                if not target or not os.path.exists(target):
                    fail('museum', f'{path}: {attr}="{ref}" does not resolve to a file in {MUSEUM_OUT}/')
            if 'href="/gallery/' in s:
                fail('museum', f'{path} links the gallery app (href="/gallery/..."); it is a button (the gallery is noindex)')
            noindex = 'name="robots" content="noindex"' in s
            if rel == 'gallery/index.html':
                if not noindex:
                    fail('museum', f'{path}: the gallery app must stay noindex')
                continue
            if noindex:
                fail('museum', f'{path} is noindex')
            for tag, rx in (('canonical', r'<link rel="canonical" href="([^"]+)"'), ('og:url', r'<meta property="og:url" content="([^"]+)"')):
                found = re.findall(rx, s)
                if found != [url]:
                    fail('museum', f'{path}: {tag} {found} (want [{url!r}])')
            if url not in m_listed:
                fail('museum', f'{path} is indexable but not in {MUSEUM_OUT}/sitemap.xml')
            if MUSEUM_CREDIT not in s:
                fail('museum', f'{path}: no "Created by THEODORA Art Advisory" link to https://stavtheodor.com/')
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
            if len(blocks) != 1:
                fail('schema', f'{path}: {len(blocks)} JSON-LD blocks (want exactly one graph)')
            for i, block in enumerate(blocks):
                try:
                    graph_rules(lambda msg, p=path, n=i + 1: fail('schema', f'{p} block {n}: {msg}'), json.loads(block))
                except ValueError as e:
                    fail('jsonld', f'{path} block {i + 1}: {e}')
            if rel.startswith('artists/') and rel.count('/') == 2:
                d = re.findall(r'<meta name="description" content="([^"]*)"', s)
                if len(d) != 1 or not d[0].endswith('.') or '…' in d[0] or '...' in d[0] or len(d[0]) > 160:
                    fail('museum', f'{path}: the meta description must be one full sentence ending in a full stop, at most 160 characters: {d}')
    if m_pages < 140:
        fail('museum', f'{MUSEUM_OUT}/ has only {m_pages} pages; the museum build did not run in full')

# ---- hebrew: the Hebrew QA gate (2026-09-29). Scope: every built page outside museum/ and the post pages.
GLOSSARY = json.load(open(os.path.join('content', 'glossary-he.json'), encoding='utf-8'))
LATIN_OK = sorted(GLOSSARY['latin_whitelist'], key=len, reverse=True)
BANNED_HE = [(t['en'], re.compile(b)) for t in GLOSSARY['terms'] for b in t.get('banned', [])]
URLISH = re.compile(r'https?://\S+|www\.\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|stavtheodor\.com(?:/[\w\-/#]*)?')


class HebrewText(HTMLParser):
    """Hebrew elements (data-l="he", or lang="he" below <html>) and their direction, their text, and every
    image outside a language block (an image inside one, a body image, has that language's alt already).
    Scripts and styles are skipped."""
    VOID = VisibleText.VOID

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.he_text, self.no_rtl, self.imgs = [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'img':
            if not any(t[4] for t in self.stack):
                self.imgs.append(a)
            if a.get('data-alt-he') is not None:
                self.he_text.append(('alt', a['data-alt-he']))
            return
        if tag in self.VOID:
            return
        he = a.get('data-l') == 'he' or (a.get('lang') == 'he' and tag != 'html')
        rtl = a.get('dir') == 'rtl' or (a.get('dir') is None and bool(self.stack) and self.stack[-1][2])
        en = a.get('data-l') == 'en' or (a.get('lang') == 'en' and tag != 'html')
        in_he = he or (bool(self.stack) and self.stack[-1][1] and not en)
        if he and not rtl:
            self.no_rtl.append(f'<{tag} {" ".join(k + "=" + repr(v) for k, v in attrs)[:80]}>')
        self.stack.append((tag, in_he, rtl, tag in ('script', 'style'), he or en))

    def handle_endtag(self, tag):
        if tag in self.VOID or not any(t[0] == tag for t in self.stack):
            return
        while self.stack:
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data):
        if self.stack and self.stack[-1][1] and not any(t[3] for t in self.stack) and data.strip():
            self.he_text.append(('text', data))


def alt_sources():
    """{image src: its alt_he} from the sources (none outside Art Radar since 2026-11-29: the sources are English only)."""
    want = {}
    for f in sorted(glob.glob(os.path.join('content', 'pages', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        hi = d.get('hero_image') or {}
        if hi.get('src') and hi.get('alt_he'):
            want[hi['src']] = hi['alt_he']
    for f in sorted(glob.glob(os.path.join('content', 'variants', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        for r in d.get('rooms') or []:
            if r.get('a') and r.get('alt_he'):
                want['/images/home2/' + r['a']] = r['alt_he']
    sp = json.load(open(sc.SPACES_FILE, encoding='utf-8'))
    for k, v in sp['spaces'].items():
        if v.get('alt_he'):
            want[sc.space_src(k, 'after')] = v['alt_he']
            want[f'/images/spaces/{k}_after-1000.webp'] = v['alt_he']
        want[sc.space_src(k, 'before')] = sc.ba_before_alt(k)[1]
    return want


ALT_HE = alt_sources()
for path in pages:
    if stub_path(path) or radar_post_page(path):
        continue
    p = HebrewText()
    p.feed(chrome_only(read(path), path))
    for el in p.no_rtl[:3]:
        fail('hebrew', f'{path}: Hebrew element without dir="rtl" {el}')
    for a in p.imgs:
        want = ALT_HE.get(a.get('src', ''))
        if a.get('alt') == '' and 'data-alt-he' not in a:
            continue  # a decorative image (alt="", a guide card's thumbnail, 2026-09-29): no alt in either language
        if want is not None and LS.is_he_path(path) and a.get('alt') != want:  # one language per address (2026-11-28)
            fail('hebrew', f'{path}: <img src={a.get("src")!r}> does not carry its alt_he as its alt')
    for kind, t in p.he_text:
        if DASH.search(t):
            fail('hebrew', f'{path}: dash in Hebrew {kind} {t.strip()[:60]!r}')
        for en, rx in BANNED_HE:
            m = rx.search(t)
            if m:
                fail('hebrew', f'{path}: banned variant {m.group(0)!r} (glossary: {en}) in {t.strip()[:60]!r}')
        rest = URLISH.sub('', t)
        for w in LATIN_OK:
            rest = rest.replace(w, '')
        m = re.search(r'[A-Za-z]+', rest)
        if m:
            fail('hebrew', f'{path}: Latin {m.group(0)!r} inside Hebrew {kind} {t.strip()[:60]!r}')

# ---- cache keys are stamped at deploy (2026-11-29): every local .css or .js URL in a committed page or source carries
# ?v=STAMP, which tools/build_pages_artifact.py replaces with the file's hash in the published copy. A hand-bumped key
# is the line every open PR used to collide on, so any other value fails.
KEY = re.compile(r'(?<![\w.:/-])(/[\w./-]+\.(?:css|m?js))\?v=([\w.-]+)')
try:
    _tracked = subprocess.run(['git', 'ls-files', '-z'], capture_output=True, check=True).stdout.decode().split('\0')
except (OSError, subprocess.CalledProcessError):
    _tracked = []
for _f in _tracked:
    if not _f.endswith(('.html', '.htm', '.py', '.js', '.mjs', '.css')) or _f.startswith('tools/test_') or not os.path.isfile(_f):
        continue
    for _m in KEY.finditer(read(_f)):
        if _m.group(2) != 'STAMP':
            fail('keys', f'{_f}: {_m.group(0)} is a hand-set cache key; write {_m.group(1)}?v=STAMP (stamped at deploy)')

gates = ['entities', 'locked', 'room-word', 'banned', 'bridge', 'dashes', 'phones', 'nap', 'twins', 'english', 'anchors', 'links', 'jsonld', 'schema', 'faq', 'noindex', 'museum', 'posts', 'removed', 'lang', 'sitemap', 'variants', 'hebrew', 'keys']
if fails:
    print('\n'.join(sorted(set(fails))))
    print(f'\ncheck_site: {len(set(fails))} failure(s) across', ', '.join(sorted({f.split(":")[0] for f in fails})))
    sys.exit(1)
print('check_site: OK (' + ', '.join(gates) + f') over {len(pages)} pages')
