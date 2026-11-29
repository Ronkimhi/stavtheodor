"""English only, except Art Radar (Ron, 2026-11-29; it narrows the 2026-11-28 "one language per address" split).

The one rule: a page has a Hebrew address only when its English path is under radar/ (has_hebrew(), below; every
other module reads it from here). Every generated page is still rendered once, bilingual, by its builder (the T()
twins, the data-l pairs in templates/home.html and site_chrome.py, the guides' body_en and body_he, the posts' two
body blocks). site_chrome.write() then hands it here:

  /<path>/      English only: every Hebrew twin dropped (data-l="he", .post-body[lang="he"], .post-title-he), no
                Hebrew alt or message attribute left, <html lang="en" data-lang-pin="en">. Outside radar/ that is the
                only address: no language switch, no hreflang link, no og:locale:alternate.
  /<path>/he/   under radar/ only (the archive, the topic hubs, every post): Hebrew only, the mirror (data-l="en",
                .post-body-en, .post-title-en), <html lang="he" data-lang-pin="he">, <body class="lang-he">, its own
                canonical, a Hebrew title and description taken from text already published on the page, every
                internal link to another Art Radar page pointing at that page's Hebrew address (a link to any other
                page goes to its one English address), and the JSON-LD carried over with its own @ids, inLanguage
                "he" and the visible Hebrew in place of the English (the FAQPage equals the visible Hebrew questions)

An Art Radar pair carries hreflang en, he and x-default (to the English address); each is canonical to itself. The
language switch is a link to the twin address, styled as before. Stav's words are moved, never changed: the filter
only removes the other language's elements. Out of scope: museum/, 404.html, the redirect stubs and the machine files
(llms*.txt, answers.md, the sitemaps, which tools/build_sitemap.py writes).

The surviving twin keeps its data-l attribute: the stylesheet's type rules, js/home-opening.js and the homepage's
caption script select on it.
"""
import html as H
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://stavtheodor.com'
ENTITY_IDS = (SITE + '/#org', SITE + '/#stav', SITE + '/#site')  # content/entity.json: site-wide, never per page
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
TOKENS = re.compile(r'(<script\b[^>]*>.*?</script\s*>|<style\b.*?</style\s*>|<!--.*?-->|<[^>]+>)', re.S | re.I)
TAGNAME = re.compile(r'</?([a-zA-Z][a-zA-Z0-9-]*)')
NOT_PAGES = ('/museum/', '/images/', '/videos/', '/fonts/', '/css/', '/js/', '/cdn-cgi/')
SWITCH = re.compile(r'<div class="lang-switch"[^>]*>.*?</div>', re.S)
SWITCH_LINES = re.compile(r'\n[ \t]*<div class="lang-switch"[^>]*>.*?</div>', re.S)  # the switch with its own lines
HREFLANG_LINE = re.compile(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\n')
LOCALE_ALT_LINE = re.compile(r'<meta property="og:locale:alternate" content="he_IL">\n')
HEBREW_ROOT = 'radar/'  # the one part of the site with Hebrew addresses (2026-11-29)
SWITCH_LABEL = {'en': 'Choose language', 'he': 'בחירת שפה'}
CREATIVE = ('WebPage', 'AboutPage', 'ContactPage', 'CollectionPage', 'FAQPage', 'Article', 'BlogPosting', 'HowTo',
            'ItemList', 'WebSite')
TEXT_KEYS = ('name', 'headline', 'description', 'text', 'alternativeHeadline', 'caption', 'abstract')
URL_KEYS = ('url', 'item', '@id', 'mainEntityOfPage')
# A Hebrew page's first paint is set in Frank Ruhl Libre (css/theme.css --he), so it preloads the Hebrew file in place of
# the two Latin faces every English page preloads (site_chrome.FONTS); consultant v2, A1.6.
LATIN_PRELOADS = re.compile(r'<link rel="preload" as="font" type="font/woff2" href="/fonts/dm-serif-display-latin\.woff2" crossorigin>\n'
                            r'<link rel="preload" as="font" type="font/woff2" href="/fonts/plus-jakarta-sans-latin\.woff2" crossorigin>')
HE_PRELOAD = '<link rel="preload" as="font" type="font/woff2" href="/fonts/frank-ruhl-libre-hebrew.woff2" crossorigin>'


def _attr(tag, name):
    m = re.search(r'\s' + name + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def norm(path):
    return path.replace(os.sep, '/')


def has_hebrew(path):
    """The one rule (Ron, 2026-11-29): a page has a Hebrew address only when its English path is under radar/. Takes
    a file path (radar/x/index.html, radar/x/he/index.html), a site-relative link (/radar/x/) or a full URL."""
    p = norm(path)
    if p.startswith(SITE + '/'):
        p = p[len(SITE):]
    return p.lstrip('/').startswith(HEBREW_ROOT)


def is_he_path(path):
    p = norm(path)
    return p == 'he/index.html' or p.endswith('/he/index.html')


def he_path(path):
    """index.html -> he/index.html; a/b/index.html -> a/b/he/index.html (the OS separator kept)."""
    d = os.path.dirname(path)
    return os.path.join(d, 'he', 'index.html') if d else os.path.join('he', 'index.html')


def url_of(path):
    """The address a generated index.html is served at."""
    d = norm(os.path.dirname(path))
    return SITE + '/' + (d + '/' if d else '')


def splittable(path, text):
    """A page this module splits: a directory index outside museum/, a full page, not a redirect stub."""
    p = norm(path)
    return (p.endswith('index.html') and not p.startswith('museum/') and '<html' in text
            and 'http-equiv="refresh"' not in text)


_STUB = {}


def _is_stub(rel):
    if rel not in _STUB:
        full = os.path.join(ROOT, rel)
        _STUB[rel] = os.path.isfile(full) and 'http-equiv="refresh"' in open(full, encoding='utf-8').read()
    return _STUB[rel]


def twin_href(href):
    """The Hebrew twin of a site-relative page link ("/x/", "/x/#a", "/", "/#faq"), or None when the target has no
    twin: a file, a museum page, a redirect stub, or a link that is already Hebrew."""
    if not href.startswith('/') or href.startswith('//'):
        return None
    path, hs, frag = href.partition('#')
    path, qs, query = path.partition('?')
    if not path.endswith('/') or path.startswith(NOT_PAGES) or path == '/he/' or path.endswith('/he/'):
        return None
    if not has_hebrew(path):  # English only outside Art Radar (2026-11-29)
        return None
    if _is_stub(path.lstrip('/') + 'index.html'):
        return None
    return path + 'he/' + qs + query + hs + frag


def twin_abs(url):
    if url in ENTITY_IDS or not url.startswith(SITE + '/'):
        return url
    t = twin_href(url[len(SITE):])
    return SITE + t if t else url


# ---------------------------------------------------------------- the filter
def _drops(tag, keep):
    """Whether a start tag opens an element of the other language (the stylesheet's hide rules, css/theme.css)."""
    dl = _attr(tag, 'data-l')
    if dl in ('en', 'he'):
        return dl != keep
    cls = (_attr(tag, 'class') or '').split()
    if keep == 'en':
        return 'post-title-he' in cls or ('post-body' in cls and _attr(tag, 'lang') == 'he')
    return 'post-title-en' in cls or 'post-body-en' in cls


def only(text, keep, where=''):
    """The page with the other language's elements removed, everything else byte for byte."""
    out, depth, opened = [], 0, None
    for i, part in enumerate(TOKENS.split(text)):
        if not depth:
            if i % 2 and part.startswith('<') and not part.startswith(('</', '<!')) and part[:7].lower() != '<script' \
                    and part[:6].lower() != '<style' and _drops(part, keep):
                name = TAGNAME.match(part).group(1).lower()
                if name in VOID or part.endswith('/>'):
                    continue
                depth, opened = 1, name
                continue
            out.append(part)
            continue
        if not i % 2 or part.startswith('<!') or part[:7].lower() == '<script' or part[:6].lower() == '<style':
            continue
        name = TAGNAME.match(part).group(1).lower()
        if part.startswith('</'):
            depth -= 1
            if not depth and name != opened:
                raise SystemExit(f'lang_split {where}: a {opened} twin closes with </{name}>; fix the markup')
        elif name not in VOID and not part.endswith('/>'):
            depth += 1
    if depth:
        raise SystemExit(f'lang_split {where}: a {opened} twin is never closed')
    return ''.join(out)


def _flat(s):
    return ' '.join(H.unescape(s or '').split())


def _text(s):
    return _flat(re.sub(r'<[^>]+>', '', s or ''))


def twin_pairs(text):
    """{English: Hebrew} for every twin pair on the bilingual page (a data-l="en" element and the data-l="he" element
    right after it), by the inner HTML (unescaped) and by the text alone, for the JSON-LD (an Answer.text carries
    either form)."""
    parts = TOKENS.split(text)
    spans, stack = {}, []  # start token index -> (lang, end token index)
    for i in range(1, len(parts), 2):
        p = parts[i]
        if p.startswith('<!') or p[:7].lower() == '<script' or p[:6].lower() == '<style':
            continue
        name = TAGNAME.match(p).group(1).lower()
        if p.startswith('</'):
            while stack:
                n, s, lang = stack.pop()
                if n == name:
                    if lang:
                        spans[s] = (lang, i)
                    break
        elif name not in VOID and not p.endswith('/>'):
            stack.append((name, i, _attr(p, 'data-l') if _attr(p, 'data-l') in ('en', 'he') else None))
    ends = {e: s for s, (lang, e) in spans.items() if lang == 'en'}
    pairs = {}
    for s, (lang, e) in spans.items():
        if lang != 'he':
            continue
        k = s - 1
        while k > 0 and ((k % 2 == 0 and not parts[k].strip()) or parts[k].startswith('<!--')):
            k -= 1
        if k in ends:
            en_s = ends[k]
            en_inner, he_inner = ''.join(parts[en_s + 1:k]), ''.join(parts[s + 1:e])
            pairs.setdefault(('html', _flat(en_inner)), he_inner)
            pairs.setdefault(('text', _text(en_inner)), _text(he_inner))
    return pairs


# ---------------------------------------------------------------- the head
def hreflang(en_url):
    he = en_url + 'he/'
    return (f'<link rel="alternate" hreflang="en" href="{en_url}">\n<link rel="alternate" hreflang="he" href="{he}">\n'
            f'<link rel="alternate" hreflang="x-default" href="{en_url}">\n')


def _set_meta(page, prop, value, attr='property'):
    rx = re.compile(r'(<meta ' + attr + r'="' + re.escape(prop) + r'" content=")[^"]*(">)')
    return rx.sub(lambda m: m.group(1) + H.escape(value, quote=True) + m.group(2), page, count=1)


# A sentence ends at . ! ? (a run of them, then any closing quote) followed by a space or the end of the text; a mark
# inside brackets ("(on June 6 and 7!)") is not an end.
# A "." inside a number (4.5, 181.2), a domain or a Hebrew abbreviation is not followed by a space, so it never ends one.
# Not an end either: a single capital initial ("J. Smith") or a short Latin abbreviation ("St. Regis", "c. 1950").
SENT_END = re.compile(r'[.!?]+[\'"״”’]*(?=\s|$)')
NOT_END = re.compile(r'(?:^|\s)(?:[A-Z]|St|Mr|Mrs|Ms|Dr|Jr|Sr|vs|c|ca|e\.g|i\.e|No)\.$')


def sentences(s):
    """The text cut into whole sentences, each with its own end mark; a last piece with no end mark is dropped
    (a description never ends mid-sentence)."""
    s, out, start = _flat(s), [], 0
    for m in SENT_END.finditer(s):
        piece = s[start:m.end()]
        if m.group(0)[0] == '.' and NOT_END.search(s[start:m.end()].rstrip('\'"״”’')):
            continue
        out.append(piece.strip())
        start = m.end()
    return [p for p in out if p]


def clip(s, n=155, floor=70):
    """A description from s: the opening whole sentences that fit in n characters. Never a cut word, never an
    ellipsis. When the opening sentences that fit make less than floor characters, they are still returned (a short
    full sentence beats a cut one); when even the first sentence is longer than n, it is returned whole. Text with no
    sentence end at all comes back as it is when it fits, else empty (the caller then looks elsewhere)."""
    flat = _flat(s)
    sents = sentences(flat)
    if not sents:
        return flat if len(flat) <= n else ''
    out = ''
    for sent in sents:
        nxt = (out + ' ' + sent).strip()
        if len(nxt) > n:
            break
        out = nxt
    return out or sents[0]


def fits(desc, n=155, floor=70):
    return floor <= len(desc) <= n


def derived_meta(he_page):
    """A Hebrew title and description from text the page already shows: its h1, then the first paragraph after it
    with at least 60 characters of Hebrew text, cut to whole sentences (clip). When that paragraph gives no
    description of 70 to 155 characters, the next such paragraph that does is used; if none does, the first one's."""
    body = he_page.split('<body', 1)[-1]
    h1 = re.search(r'<h1\b[^>]*>(.*?)</h1>', body, re.S)
    title = _text(re.sub(r'<span class="(?:kicker|h1-kick)[^"]*"[^>]*>.*?</span>', '', h1.group(1), flags=re.S)) if h1 else ''
    rest = body[h1.end():] if h1 else body
    desc = ''
    for m in re.finditer(r'<p\b[^>]*>(.*?)</p>', rest, re.S):
        t = _text(m.group(1))
        if len(re.findall(r'[֐-׿]', t)) >= 60:
            d = clip(t)
            if fits(d):
                desc = d
                break
            desc = desc or d
    return (title + ' · THEODORA') if title else 'THEODORA', desc


def _switch(en_url, keep):
    en_rel, he_rel = en_url[len(SITE):], en_url[len(SITE):] + 'he/'
    return (f'<div class="lang-switch" role="group" aria-label="{SWITCH_LABEL[keep]}">\n'
            f'      <a data-lang="he" hreflang="he" href="{he_rel}">HE</a>\n'
            f'      <a data-lang="en" hreflang="en" href="{en_rel}">EN</a>\n    </div>')


def _strip_attr(page, name):
    return re.sub(r'\s' + name + r'="[^"]*"', '', page)


def english(text, en_url, where=''):
    page = only(text, 'en', where)
    page = page.replace('data-default-lang="en">', 'data-default-lang="en" data-lang-pin="en">', 1)
    page = _strip_attr(_strip_attr(page, 'data-alt-he'), 'data-msg-he')
    page = _strip_attr(page, 'data-th-he')  # the planner table's Hebrew cell labels (css/lighting.css reads data-th-en here)
    if not has_hebrew(en_url):  # its one address (2026-11-29): no switch, no hreflang, no Hebrew locale
        page = SWITCH_LINES.sub('', page, count=1)
        page = LOCALE_ALT_LINE.sub('', HREFLANG_LINE.sub('', page))
        return _ld(page, lambda block: _en_ld(block))
    page = SWITCH.sub(lambda m: _switch(en_url, 'en'), page, count=1)
    if 'hreflang="x-default"' not in page:
        page = page.replace('<link rel="canonical"', hreflang(en_url) + '<link rel="canonical"', 1)
    return _ld(page, lambda block: _en_ld(block))


def _en_ld(block):
    """The English address's graph: a page node's ["he", "en"] becomes "en" (the page carries English only); the
    site-wide nodes stay as they are (the WebSite is in both languages)."""
    def walk(n):
        if isinstance(n, dict) and n.get('@id') in ENTITY_IDS:
            return
        if isinstance(n, dict):
            for k, v in list(n.items()):
                if k == 'inLanguage' and isinstance(v, list) and 'en' in v:
                    n[k] = 'en'
                else:
                    walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(block)
    return block


def _ld(page, fn):
    def one(m):
        before = json.loads(m.group(2))
        after = fn(json.loads(m.group(2)))
        if after == before:
            return m.group(0)
        return m.group(1) + json.dumps(after, ensure_ascii=False, indent=2) + m.group(3)
    return re.sub(r'(<script type="application/ld\+json">\n?)(.*?)(\n?</script>)', one, page, flags=re.S)


def _rewrite_links(page):
    """Every internal page link on a Hebrew page goes to that page's Hebrew twin (the language switch and the
    hreflang links excepted: they name a language on purpose)."""
    def one(m):
        tag = m.group(0)
        if 'data-lang="' in tag or 'hreflang="' in tag:
            return tag
        return re.sub(r'(\shref=")([^"]*)(")', lambda h: h.group(1) + (twin_href(h.group(2)) or h.group(2)) + h.group(3), tag, count=1)
    head, sep, body = page.partition('<body')
    return head + sep + re.sub(r'<a\b[^>]*>', one, body)


def hebrew(text, en_url, where='', meta=None, pairs=None, own_head=False):
    """The Hebrew twin. own_head: the builder already wrote a Hebrew head (an Art Radar post's Hebrew address), so the
    title, description, canonical and JSON-LD are kept as they are."""
    if not has_hebrew(en_url):
        raise SystemExit(f'lang_split {where}: no Hebrew address outside radar/ (2026-11-29)')
    pairs = twin_pairs(text) if pairs is None else pairs
    page = only(text, 'he', where)
    he_url = en_url + 'he/'
    page = re.sub(r'<html lang="en" data-default-lang="en"(?: data-lang-pin="en")?>',
                  '<html lang="he" data-default-lang="he" data-lang-pin="he">', page, count=1)
    if 'data-lang-pin="he"' not in page:
        page = page.replace('data-default-lang="he">', 'data-default-lang="he" data-lang-pin="he">', 1)
    page = page.replace('<body class="lang-en"', '<body class="lang-he"', 1)
    page = LATIN_PRELOADS.sub(HE_PRELOAD, page, count=1)
    # an image's Hebrew alt becomes its alt; the English message an inquiry link carries for the form goes
    page = re.sub(r'(<img\b[^>]*?)\salt="[^"]*"([^>]*?)\sdata-alt-he="([^"]*)"', r'\1 alt="\3"\2', page)
    page = _strip_attr(_strip_attr(page, 'data-alt-he'), 'data-msg-en')
    page = _strip_attr(page, 'data-th-en')  # the planner table's English cell labels (css/lighting.css reads data-th-he here)
    page = SWITCH.sub(lambda m: _switch(en_url, 'he'), page, count=1)
    page = _rewrite_links(page)
    if 'hreflang="x-default"' not in page:
        page = page.replace('<link rel="canonical"', hreflang(en_url) + '<link rel="canonical"', 1)
    if own_head:
        return page
    en_title = H.unescape(re.search(r'<title>(.*?)</title>', text, re.S).group(1))
    en_desc = H.unescape((re.search(r'<meta name="description" content="([^"]*)"', text) or re.match('()', '')).group(1))
    # meta: (title, description) the builder already has (the Art Radar archive's own Hebrew title and description,
    # build-post-pages.py); each one missing is taken from the page, as before
    title, desc = meta or (None, None)
    if not title or not desc:
        d_title, d_desc = derived_meta(page)
        title, desc = title or d_title, desc or d_desc
    page = re.sub(r'<title>.*?</title>', lambda m: f'<title>{H.escape(title)}</title>', page, count=1, flags=re.S)
    page = _set_meta(page, 'description', desc, attr='name')
    page = _set_meta(page, 'og:title', title)
    page = _set_meta(page, 'og:description', desc)
    page = _set_meta(page, 'twitter:title', title, attr='name')
    page = _set_meta(page, 'twitter:description', desc, attr='name')
    page = _set_meta(page, 'og:url', he_url)
    page = _set_meta(page, 'og:locale', 'he_IL')
    page = _set_meta(page, 'og:locale:alternate', 'en_US')
    page = page.replace(f'<link rel="canonical" href="{en_url}">', f'<link rel="canonical" href="{he_url}">', 1)
    swap = {_flat(en_title): title, _flat(en_desc): desc}
    return _ld(page, lambda block: he_ld(block, pairs, swap))


def _he_string(s, pairs, swap):
    f = _flat(s)
    if f in swap:
        return swap[f]
    if '<' in s and ('html', f) in pairs:  # an Answer.text that carries its <a href> keeps it, pointed at the twin
        return _rewrite_links('<body>' + H.unescape(pairs[('html', f)]))[len('<body>'):]
    if ('text', _text(s)) in pairs:
        return pairs[('text', _text(s))]
    return s


def he_ld(block, pairs, swap):
    """The graph of a Hebrew twin: the site-wide nodes as they are; every other node with the twin's own @id and URLs,
    inLanguage "he", and each English string the page shows as a twin replaced by its Hebrew twin."""
    def walk(n, top=False):
        if isinstance(n, dict):
            types = n.get('@type') if isinstance(n.get('@type'), list) else [n.get('@type')]
            for k, v in list(n.items()):
                if isinstance(v, str):
                    if k in URL_KEYS:
                        n[k] = twin_abs(v)
                    elif k == 'inLanguage':
                        n[k] = 'he'
                    elif k in TEXT_KEYS:
                        n[k] = _he_string(v, pairs, swap)
                elif k == 'inLanguage':
                    n[k] = 'he'
                else:
                    walk(v)
            if top and 'inLanguage' not in n and any(t in CREATIVE for t in types):
                n['inLanguage'] = 'he'
        elif isinstance(n, list):
            for v in n:
                walk(v)
    nodes = block.get('@graph') if isinstance(block, dict) and '@graph' in block else [block]
    for node in nodes:
        if isinstance(node, dict) and node.get('@id') in ENTITY_IDS:
            continue
        walk(node, top=True)
    return block
