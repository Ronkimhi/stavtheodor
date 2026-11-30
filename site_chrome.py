#!/usr/bin/env python3
"""The chrome every generated page of stavtheodor.com shares.

One nav, one footer, one language switch, one mailto fallback panel, one GA tag, one
<head> builder, and the readers for the site's data files:

  content/posts.html   every Art Radar post (JSON-LD + <article> pairs, newest first)
  content/faq.json     the seven homepage questions (visible FAQ and FAQPage schema come from it)
  content/entity.json  the site-wide nodes (ProfessionalService, Person, WebSite) every page's graph opens with
  content/spaces.json  the before/after space pairs (images/spaces/), for before_after()

The generators import this module: build-home.py (index.html, the buyer variants of it from
content/variants/, whose footer and mail panel carry a mail subject, the /2/ redirect stubs),
build-post-pages.py (radar/<slug>/, radar/, sitemap.xml) and build-site-pages.py
(advisory, projects, partners, guide). The theme itself is css/theme.css.

Rules honored everywhere: every visible string has an English and a Hebrew twin behind
the global switch (localStorage radarLang); every page opens in English unless the
visitor chose Hebrew (site owner's decision, 2026-09-26), so <body class="lang-en"> is in
the markup and no hreflang tags are emitted; the mailto fallback ships on every page; the
business line (201) 351-8367 and no other number; one JSON-LD graph per page (page_graph);
no em or en dashes anywhere (write() runs the dash sanitizer on every page, 2026-09-29).
"""
import html as H
import json
import os
import re
import unicodedata
from urllib.parse import quote

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://stavtheodor.com'
GA_ID = 'G-4300MN0Q97'
EMAIL = 'stav@stavtheodor.com'
WHATSAPP = 'https://chat.whatsapp.com/CapF9HczSoL4szwUKKtkq5'
INSTAGRAM = 'https://www.instagram.com/theodorafineart/'
# The business line (Ron's SEO brief, 2026-09-29, which replaces the 2026-07-02 rule of no phone at all):
# shown as (201) 351-8367, dialed as tel:+12013518367, in schema as +1-201-351-8367. It is the only number
# the site may carry; tools/check_site.py fails the build on any other (AGENTS.md content rule 6).
PHONE = '(201) 351-8367'
PHONE_TEL = 'tel:+12013518367'
PHONE_SCHEMA = '+1-201-351-8367'
YELP = 'https://www.yelp.com/biz/the-odora-tenafly'
# The contact form's endpoint (Ron's SEO brief, 2026-09-29, P1.1): the one build constant for it. The backend is Formspree
# (Ron's form, target stav@stavtheodor.com; set 2026-09-29, replacing the short lived Google Apps Script plan). Set, so the
# form, its progressive enhancement script and the GA4 generate_lead event appear on /contact/ and in the homepage's
# #contact, and in the inline cards on the money pages (the Write to Stav pop-up of 2026-10-06 is gone since 2026-11-27:
# every Write to Stav goes to /contact/); empty it and no form, no form script and no placeholder reaches any page.
FORM_ENDPOINT = 'https://formspree.io/f/xjyklwyb'
# Signup form switch: Art Radar by email (2026-11-18), radar_subscribe(). While False (or FORM_ENDPOINT is empty) no page
# carries the form or its script.
RADAR_SUBSCRIBE = False
ORG_ID = SITE + '/#org'
STAV_ID = SITE + '/#stav'
POSTS_FILE = os.path.join(ROOT, 'content', 'posts.html')
FAQ_FILE = os.path.join(ROOT, 'content', 'faq.json')
ENTITY_FILE = os.path.join(ROOT, 'content', 'entity.json')
SPACES_FILE = os.path.join(ROOT, 'content', 'spaces.json')
# ?v= changes with every edit to css/theme.css, so a returning visitor's cached copy (max-age 600 on GitHub Pages) never
# pairs an old stylesheet with new markup: bump it with the scripts that depend on it (before-after.js, 2026-11-26) and with
# the phone opening's block (2026-11-26, a distinct value from main's 20261126, which names the stylesheet without that block).
# 20261126u (ship-speed-2026-11-26): the phone opening's block, first-load's lift and iPad portrait rules (jobs 4 and 8,
# which named their stylesheets 20261126s and 20261126t) and main's one-ask header rules (#65) in one file, a value no
# side has used.
# 20261127p (ipad-scroll-cue-2026-11-27): the scroll cue on every touch iPad held upright, 768 to 1024 px wide, stands
# clear of the caption (Iris gate 3c, F2), on top of main's 20261127a.
# 20261127q (ipad-headline-2026-11-27): on touch iPads held upright 821 to 1024 px wide the opening lines sit 32 px
# under the room (Iris, F1 for 821 to 1024), on top of 20261127p.
# 20261127r (same branch): the same rule without the cue move (Iris FIX), the resting cue stays as in 20261127p.
# 20261127s (contact-page-one-commit-2026-11-27): main's 20261127r with the pop-up's rules removed and the contact
# form's scroll margin added, a value no side has used.
# 20261127he (fix/he-phead-and-thanks-card): the Hebrew /contact/ header sits at the right edge, over the card.
# 20261127hf (same branch): the thank-you card's two lines wrap without a lone last word.
# 20261128jc (radar-jcc-nj-tenafly): the For your space line wraps without a lone last word, a value no side has used.
# 20261127hl (fix/he-layout-prose-and-header): Hebrew advisory, partner, town and privacy pages hold their header and
# column on the right gutter, and the Hebrew phone bar under 350px gets its spacing back.
# 20261128hm (same branch): in Hebrew those pages and the Radar artist index mirror English whole, every section below the
# column on the right gutter too.
# 20261128hn (same branch, merged with main's 20261128jc): both changes in one file, a value no side has used.
# 20261128fa (theo/form-adjacent-fixes): the .form-note rules are gone (nothing renders that class since PR #91).
# 20261128fb (same branch, merged with main's 20261128hr): both changes in one file, a value no side has used.
# 20261128fc (same branch): the Latin name inside the Hebrew nav, phone menu and footer (span.lat) sets at 0.875em.
# 20261128rp (fix/hebrew-radar-post-mirror): Hebrew Radar posts mirror whole, the Hebrew homepage Radar intro reads right
# to left, Hebrew guide questions balance, tablet card thumbnails keep a 3:2 frame, a value no side has used.
# 20261128rq (fix/hebrew-radar-post-mirror, merged with main's 20261128fc): both changes in one file, a value no side has used.
# 20261128ba (batch/b4-css-chrome): Hebrew timelines mirror at every width, Hebrew project pages mirror whole, the Hebrew
# /about/ closing, homepage FAQ and Radar post captions sit right, English guide questions wrap pretty, and the phone
# footer drops its dangling dot, on top of main's 20261128rq, a value no side has used.
# 20261128lw (batch/r2b-css): homepage, buyer page FAQ questions and project page More projects card titles balance,
# English and Hebrew, so none ends on one lone word, on top of main's 20261128ba, a value no side has used.
# 20261128t2 (theo/t2-words-links): the guide date line, the author box and the comparison notes, on top of main's
# 20261128lw, a value no side has used.
# 20261128t3 (theo/t3-speed): the opening's body.entering and body.ph-hold rules are gone, and #ph-stage covers a landscape
# window (the first paint is the before photo on every screen with the WebGL opening), on top of main's 20261128ba.
# 20261128cn (theo/consultant-night): the combined build of tracks 1, 2, 3, 5 and 6 (t2's and t3's rules together), a value
# no side has used. 20261128if: Iris's PR #120 fixes (Guides panel grid, the comparison note, caption wrap), a new value.
# 20261129hw (theo/fix-hero-write-desktop): the buyer pages' data-phone-only Write link is hidden off the phone test too.
# 20261129tb (theo/consultant-v2-tools): the phone table edge also covers a plain .prose (advisory tables).
# 20261129ct (theo/consultant-v2 with #125 folded in): both CSS changes together, a new value.
THEME_CSS = '/css/theme.css?v=20261129ct'


def rel(*parts):
    return os.path.join(ROOT, *parts)


# ---------------------------------------------------------------- guards
def guard_index():
    """index.html is generated by build-home.py. A post pasted into it by hand would be
    wiped by the next build, so every build refuses to run while one is there."""
    p = rel('index.html')
    if os.path.exists(p) and '<article class="post' in open(p, encoding='utf-8').read():
        raise SystemExit(
            'STOP: index.html contains an Art Radar <article class="post ...">.\n'
            'Posts live in content/posts.html (see ADD-BLOG-POST-GUIDE.md). index.html is generated.\n'
            'Move the post block (its JSON-LD <script> + <article>) to the top of content/posts.html,\n'
            'restore index.html (git checkout index.html), then run python3 build.py again. Nothing was written.'
        )


# ---------------------------------------------------------------- small helpers
def strip_tags(s):
    return H.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s or ''))).strip()


def first_sentence(s):
    s = strip_tags(s)
    m = re.match(r'(.+?[.!?])(\s|$)', s)
    return (m.group(1) if m else s).strip()


def T(en, he, tag='span', cls=''):
    """An English and a Hebrew twin. The site's switch shows one of them. Each carries its own lang (and the Hebrew
    its dir), so a crawler or a screen reader reads each in its own language (2026-09-29; tag_twins() in write()
    adds the same to every twin that does not come from here). With no Hebrew (English only outside Art Radar,
    2026-11-29: the page sources carry none) it is the English element alone, the bytes lang_split.english() keeps."""
    c = f' class="{cls}"' if cls else ''
    if not he:
        return f'<{tag}{c} data-l="en" lang="en">{en}</{tag}>'
    return f'<{tag}{c} data-l="en" lang="en">{en}</{tag}><{tag}{c} data-l="he" lang="he" dir="rtl">{he}</{tag}>'


def img_alt(en, he=''):
    """An image's alt: English in the markup (English opens first), and the Hebrew twin as data-alt-he,
    which LANG_JS swaps in while Hebrew is on and back when it is off (2026-09-29, Hebrew QA)."""
    a = f'alt="{H.escape(en or "", quote=True)}"'
    return a + (f' data-alt-he="{H.escape(he, quote=True)}"' if he else '')


# ---------------------------------------------------------------- head pieces
FAVICONS = '''<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">'''

# The fonts are self-hosted in /fonts/ and declared at the top of css/theme.css (2026-09-26); only the
# two faces the first paint needs are preloaded. No third-party font request, no preconnect.
FONTS = '''<link rel="preload" as="font" type="font/woff2" href="/fonts/dm-serif-display-latin.woff2" crossorigin>
<link rel="preload" as="font" type="font/woff2" href="/fonts/plus-jakarta-sans-latin.woff2" crossorigin>'''

# Google's standard tag, the same snippet the museum pages carry (museum/tools/build_artist_pages.py).
# gtag.js loads async from <head>, so fast bounces are counted (2026-09-28, the site owner's request;
# replaces the 2026-09-26 load-event deferral). Automated browsers (navigator.webdriver: Playwright, Puppeteer,
# Selenium, the agents' audits) load gtag.js but send no hit (2026-09-30, Ron: headless runs were filling GA4
# with zero-engagement, Unassigned sessions). Real browsers are untouched: same tag, same single config call.
GA_SNIPPET = f'''<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  if (!navigator.webdriver) {{
    gtag('js', new Date());
    gtag('config', '{GA_ID}');
  }}
</script>'''

# Microsoft Clarity (heatmaps, scroll depth), project CLARITY_ID, the standard snippet (2026-11-19, Ron's
# analytics setup). Emitted right after GA_SNIPPET in head() and in the museum pages
# (museum/tools/build_artist_pages.py imports it; museum/index.html carries a hand copy). clarity.js loads
# async; automated browsers (navigator.webdriver) never load it, the same guard as the GA hit above.
# Clarity's terms ask for a privacy disclosure: /privacy/ (build-site-pages.py render_privacy()), linked from every footer.
CLARITY_ID = 'zgafbftl66'
CLARITY_SNIPPET = f'''<!-- Microsoft Clarity -->
<script>
  if (!navigator.webdriver) {{
    (function(c,l,a,r,i,t,y){{
      c[a]=c[a]||function(){{(c[a].q=c[a].q||[]).push(arguments)}};
      t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;
      y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
    }})(window, document, "clarity", "script", "{CLARITY_ID}");
  }}
</script>'''

_entity_cache = None


def strip_private(node):
    """Keys that start with an underscore are editor notes (for example a `_todo` key in
    content/entity.json) and never reach a page."""
    if isinstance(node, dict):
        return {k: strip_private(v) for k, v in node.items() if not k.startswith('_')}
    if isinstance(node, list):
        return [strip_private(v) for v in node]
    return node


def entity_nodes():
    """The site-wide nodes (ProfessionalService #org, Person #stav, WebSite #site), from content/entity.json,
    a fresh copy each call."""
    global _entity_cache
    if _entity_cache is None:
        _entity_cache = json.dumps(strip_private(json.load(open(ENTITY_FILE, encoding='utf-8')))['@graph'], ensure_ascii=False)
    return json.loads(_entity_cache)


# Find THEODORA on (Ron's plan, 2026-10-10): the six profiles /about/ lists, in this order, as (English label, Hebrew
# label, a piece of the profile's address). The addresses are never typed here: profiles() reads them from the sameAs of
# the ProfessionalService in content/entity.json, and the build stops if one of them is not there. Business listings,
# Instagram and, since 2026-11-28 (Ron widened the profiles rule that night), the LinkedIn company page, which the footer
# also shows beside Instagram (footer()); YouTube stays in the sameAs (schema) but is not listed here.
PROFILES = [
    ('Google Maps', 'גוגל מפות', 'google.com/maps?cid='),  # the Google Business Profile (its maps cid link)
    ('Houzz', 'Houzz', 'houzz.com/'),
    ('Yelp', 'Yelp', 'yelp.com/biz/'),
    ('CODAworx', 'CODAworx', 'codaworx.com/'),
    ('Instagram', 'אינסטגרם', 'instagram.com/'),
    ('LinkedIn', 'LinkedIn', 'linkedin.com/company/'),  # the company page only, never the person's profile
]


def profiles():
    """[(url, English label, Hebrew label)] for the five PROFILES, each url from content/entity.json's #org sameAs."""
    org = next((n for n in entity_nodes() if n.get('@id') == ORG_ID), {})
    same = [u for u in org.get('sameAs') or [] if isinstance(u, str)]
    found, missing = [], []
    for en, he, part in PROFILES:
        url = next((u for u in same if part in u), None)
        if url:
            found.append((url, en, he))
        else:
            missing.append(en)
    if missing:
        raise SystemExit(f'content/entity.json: the #org sameAs has no {", ".join(missing)} profile; /about/ lists every one '
                         f'(site_chrome.PROFILES). Add the profile URL to sameAs, or remove it from PROFILES.')
    return found


# Keys whose value names an agent. A copy of THEODORA or of Stav there becomes a bare @id reference, so each page
# defines the business and the person once (Ron's SEO brief, 2026-09-29, P0.4 rule 2).
REF_KEYS = ('provider', 'publisher', 'author', 'creator', 'founder', 'worksFor', 'brand', 'seller', 'organizer')


def _ref(v):
    if isinstance(v, list):
        return [_ref(x) for x in v]
    if not isinstance(v, dict):
        return v
    vid, name = v.get('@id'), str(v.get('name', ''))
    if vid == ORG_ID or (not vid and name == 'THEODORA'):
        return {'@id': ORG_ID}
    if vid == STAV_ID and v.get('url') and v.get('sameAs'):
        return v  # a guide's byline author: same @id (still one Stav in the graph) with the about page and Instagram
    if vid == STAV_ID or (not vid and name.startswith('Stav Theodor')):
        return {'@id': STAV_ID}
    return v


def _tidy(node):
    """A page node for the one graph: no nested @context, THEODORA and Stav by @id only."""
    if isinstance(node, dict):
        return {k: _tidy(_ref(v) if k in REF_KEYS else v) for k, v in node.items() if k != '@context'}
    if isinstance(node, list):
        return [_tidy(v) for v in node]
    return node


def page_graph(ld=()):
    """Exactly one JSON-LD graph per page: the site-wide nodes first, then the page's own nodes
    (BreadcrumbList, Service, FAQPage, BlogPosting, CollectionPage...). A block is a dict, a JSON string
    (an Art Radar post's own block from content/posts.html) or a dict with an @graph."""
    nodes = entity_nodes()
    for b in ld:
        d = json.loads(b) if isinstance(b, str) else b
        items = d['@graph'] if isinstance(d, dict) and '@graph' in d else d if isinstance(d, list) else [d]
        nodes += [_tidy(n) for n in items]
    ids = [n['@id'] for n in nodes if isinstance(n, dict) and n.get('@id')]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SystemExit(f'page graph: {dup} defined twice; reference the site-wide node by @id instead')
    return {'@context': 'https://schema.org', '@graph': nodes}


def load_faq():
    faq = json.load(open(FAQ_FILE, encoding='utf-8'))
    for q in faq:
        for k in ('q_en', 'a_en'):  # English only since 2026-11-29: content/faq.json carries no Hebrew
            assert q.get(k), f'faq.json: item missing {k}'
    return faq


def faq_schema(faq):
    return {
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        'mainEntity': [{'@type': 'Question', 'name': q['q_en'],
                        'acceptedAnswer': {'@type': 'Answer', 'text': q['a_en']}} for q in faq],
    }


# The one tag a FAQ answer may carry (tools/check_variants.py h): a site path only. Never "//host", "/\\host", an
# entity, a backslash or a space in the href, so nothing can point off the site; anything else is escaped as text.
FAQ_LINK = re.compile(r'(<a href="/(?![/\\])[^"<>\\&\s]*">|</a>)')


def faq_answer_html(s):
    """A FAQ answer as HTML: the text escaped, a site-relative <a href="/..."> and the </a> that closes it kept as
    written (a </a> with no kept link open, and a link never closed, are escaped too). An answer without a link
    comes out exactly as H.escape(s) did before (2026-11-27). Self test: tools/test_check_variants.py."""
    out, opened = [], None  # opened: where in out the kept link that is still open sits
    for i, part in enumerate(FAQ_LINK.split(s)):
        if i % 2 and part != '</a>' and opened is None:
            opened = len(out)
            out.append(part)
        elif i % 2 and part == '</a>' and opened is not None:
            out.append(part)
            opened = None
        else:
            out.append(H.escape(part))
    if opened is not None:
        out[opened] = H.escape(out[opened])
    return ''.join(out)


def faq_details(faq, first_open=True):
    """The visible questions, the same text as the FAQPage schema, word for word: a link in an answer is in both,
    as <a href="/..."> (schema.org Answer.text may carry it; tools/check_site.py faq compares them)."""
    return ''.join(f'''
      <details class="qa"{' open' if (i == 0 and first_open) else ''}>
        <summary><h3 class="serif">{T(H.escape(q["q_en"]), H.escape(q.get("q_he", "")))}</h3><span class="plus" aria-hidden="true"></span></summary>
        <p class="body">{T(faq_answer_html(q["a_en"]), faq_answer_html(q.get("a_he", "")))}</p>
      </details>''' for i, q in enumerate(faq))


def ld_script(block):
    text = block if isinstance(block, str) else json.dumps(block, ensure_ascii=False, indent=2)
    return f'<script type="application/ld+json">\n{text}\n</script>'


def head(title, desc, url, og_image=None, og_type='website', lang='en', ld=(), noindex=False,
         og_title=None, og_desc=None, og_card_dims=False, og_image_alt=None, extra='', pin=None, locale='en_US'):
    """Everything from <!DOCTYPE> to </head>. Canonical, Open Graph, Twitter, favicons,
    fonts, the theme, one JSON-LD graph (the site-wide nodes, then the page's ld blocks) and GA. No hreflang:
    both languages live at the same URL and English is the default, so the tags would
    only point every language at itself (dropped 2026-09-26). One exception (2026-11-18): an Art Radar post's Hebrew
    address (content/radar.json he_pages) passes lang="he", pin="he" (data-lang-pin: LANG_BOOT shows that language
    whatever is stored), locale="he_IL" and its hreflang links in extra; its main address passes the same links."""
    og_image = og_image or SITE + '/og-image.jpg'
    og_title = og_title or title
    og_desc = og_desc or desc
    dims = ''
    if og_card_dims:
        dims = '\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">'
    if og_image_alt:
        dims += f'\n<meta property="og:image:alt" content="{H.escape(og_image_alt, quote=True)}">'
    tw_alt = f'\n<meta name="twitter:image:alt" content="{H.escape(og_image_alt, quote=True)}">' if og_image_alt else ''
    robots = '\n<meta name="robots" content="noindex">' if noindex else ''
    ld_html = ('<!-- Structured data: one graph, the site-wide nodes first (content/entity.json), then this page\'s -->\n'
               + ld_script(page_graph(ld)))
    return f'''<!DOCTYPE html>
<html lang="{lang}" data-default-lang="{lang}"{f' data-lang-pin="{pin}"' if pin else ''}>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{H.escape(title)}</title>{robots}
<meta name="description" content="{H.escape(desc, quote=True)}">
<meta property="og:title" content="{H.escape(og_title, quote=True)}">
<meta property="og:description" content="{H.escape(og_desc, quote=True)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og_image}">{dims}
<meta property="og:site_name" content="THEODORA">
<meta property="og:locale" content="{locale}">
<meta property="og:locale:alternate" content="{'en_US' if locale == 'he_IL' else 'he_IL'}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{H.escape(og_title, quote=True)}">
<meta name="twitter:description" content="{H.escape(og_desc, quote=True)}">
<meta name="twitter:image" content="{og_image}">{tw_alt}
<link rel="canonical" href="{url}">
{FAVICONS}
{FONTS}
<link rel="stylesheet" href="{THEME_CSS}">
{extra}{ld_html}

{GA_SNIPPET}
{CLARITY_SNIPPET}
</head>
'''


# ---------------------------------------------------------------- body pieces
LANG_BOOT = '''<script>
/* Resolve the language before anything paints. English is the default on every page
   (it is already on <body> and <html> in the markup, so crawlers and no-JS readers get
   English without this script). A choice the visitor made on any page, stored as
   radarLang, wins everywhere. No browser-language guessing. */
(function () {
  document.documentElement.classList.add('js');
  var lang = 'en';
  try { var s = localStorage.getItem('radarLang'); if (s === 'he' || s === 'en') { lang = s; } } catch (e) {}
  /* A page pinned to a language (data-lang-pin, an Art Radar post's Hebrew address, 2026-11-18) shows it whatever is
     stored; with nothing stored yet it stores it, so the rest of the visit follows. A stored choice is left alone. */
  var pin = document.documentElement.getAttribute('data-lang-pin');
  if (pin === 'he' || pin === 'en') {
    try { if (!localStorage.getItem('radarLang')) { localStorage.setItem('radarLang', pin); } } catch (e) {}
    lang = pin;
  }
  document.body.classList.toggle('lang-en', lang === 'en');
  document.body.classList.toggle('lang-he', lang === 'he');
  document.documentElement.lang = lang;
})();
</script>'''

# Ron's SEO brief, 2026-09-29: For business (P1.5) replaces the Museum item (P1.6: no main page links the museum; its
# pages stay live and indexed), and Contact went to the real /contact/ page (P1.1). For business points at the
# homepage's "Who I work with" section until the commercial hub /corporate-art-consulting/ ships (P2.1).
NAV_ITEMS = [
    ('#about', 'About', 'אודות'),
    ('/projects/', 'Projects', 'פרויקטים'),
    ('#advisory', 'Advisory', 'ייעוץ'),
    ('/guide/', 'Guides', 'מדריכים'),  # the guides index, a real page on every page, the homepage included (2026-10-01)
    ('#industries', 'For business', 'לעסקים'),
    ('/radar/', 'Art Radar', '<span class="lat" lang="en">Art Radar</span>'),
    ('#faq', 'Questions', 'שאלות'),
]
# Ron, 2026-11-26: the header's one ask is Write to Stav (the .nav-write item in nav() and nav_write_bar(), to /contact/ since 2026-11-27), so Contact left
# the menu, desktop and phone. The footer base keeps its Contact link to /contact/.
# Who I work with (Ron's SEO brief, 2026-09-29, P1.5): the seven pages for one kind of client each, in every footer and
# on the projects hub. Interior designers is /for-designers/ since /designers/ was merged into it (it redirects there).
WHO_I_WORK_WITH = [
    ('/for-designers/', 'Interior designers', 'מעצבי פנים'),
    ('/law-firms/', 'Law firms', 'משרדי עורכי דין'),
    ('/investment-firms/', 'Investment firms', 'חברות השקעה'),
    ('/wealth-managers/', 'Wealth managers', 'מנהלי הון'),
    ('/medical-practices/', 'Medical practices', 'מרפאות'),
    ('/restaurants/', 'Restaurants', 'מסעדות'),
    ('/hotels/', 'Boutique hotels', 'מלונות בוטיק'),
]
# The two other partner pages, in the footer's Who I work with column right after /for-designers/ (site audit, 2026-11-15;
# anchors set by the SEO Lead, Hebrew twins by the Curator). Footer only: /about/ and the projects hub keep the seven.
FOOTER_PARTNERS = [
    ('/for-brokers/', 'Brokers and developers', 'מתווכים ויזמים'),
    ('/for-advisors/', 'Family offices', 'פמילי אופיס'),
]
# Section links that have a page of their own: on the homepage they stay in-page, on every
# other page they go to that page instead of scrolling the homepage (2026-09-26).
SUBPAGE_FOR = {'#advisory': '/advisory/', '#about': '/about/'}  # /about/: a real page since 2026-09-29


def _link(href, home):
    """Section links stay in-page on the homepage. Elsewhere they go to their own page when
    one exists (Advisory), otherwise to the homepage section, except Contact: every page's
    footer carries id="contact"."""
    if href.startswith('#') and not home and href != '#contact':
        return SUBPAGE_FOR.get(href, '/' + href)
    return href


def nav_call():
    """Click to call at the right of the nav, before the language switch (2026-09-29). On a narrow screen the
    number gives way to the label Call (css/theme.css, .nav-call); the aria-label always reads the number."""
    return (f'<a class="nav-call" href="{PHONE_TEL}" data-loc="header" aria-label="Call THEODORA at {PHONE}">'
            f'<span class="num">{PHONE}</span><span class="short">{T("Call", "התקשרו")}</span></a>')


# The header's Write to Stav (site audit, 2026-11-15): the full label, and the compact one ("Write")
# where the bar is short of room. The compact label is aria-hidden; the full one stays the accessible name (visually
# hidden there), the same split nav_call() makes between the number and Call.
WRITE_FULL = ('Write to Stav', 'כתבו לסתיו')
# Where every Write to Stav control goes (Ron, 2026-11-27: "Rather than a pop-up, let's create a Contact Us page."):
# the /contact/ page with the form, the same address in both languages (the language is the visitor's stored choice).
WRITE_PATH = '/contact/'
WRITE_SHORT = ('Write', 'כתבו')


def nav_write_bar():
    """Write to Stav in the phone header bar, beside Call (css/theme.css .nav-write-bar shows it only where the bar has
    room). Goes to /contact/ like every data-write control (WRITE_PATH); write_open's link_location is nav, as for the menu item."""
    return (f'<a class="nav-write-bar" href="{WRITE_PATH}" data-write data-loc="nav"><span class="vh">{T(*WRITE_FULL)}</span>'
            f'<span class="wshort" aria-hidden="true">{T(*WRITE_SHORT)}</span></a>')


def phone_link(loc='cta'):
    """The number as a contact line under an email link or a Write to Stav button."""
    return f'<a class="arrow tel" href="{PHONE_TEL}" data-loc="{loc}"><span class="ln"></span><bdi dir="ltr">{PHONE}</bdi></a>'


def lang_control(lang, label, links):
    if links and links.get(lang):
        return f'<a data-lang="{lang}" hreflang="{lang}" href="{links[lang]}">{label}</a>'
    return f'<button type="button" data-lang="{lang}" aria-pressed="false">{label}</button>'


def nav(home=False, own=None, sub=None, lang_links=None):
    """own: section links a homepage-shaped page sends to their own page because it lacks the section
    (a buyer variant has no #museum: {'#museum': '/museum/'}, 2026-09-28).
    sub: an (en, he) pair, the small orientation line under the wordmark ("for hotels"), buyer variants only
    (Ron, 2026-09-29). It sits inside the wordmark so it lines up with it and stacks above the WebGL canvas;
    WM_SUB_JS shows it between the first fold and the black intro block.
    lang_links: {'he': url} or {'en': url} (2026-11-18, the Art Radar posts with a Hebrew address): that language's
    control is a real link to the other address, styled as the button; its click stores the language and follows it.
    Every other page passes nothing and its switch is unchanged."""
    own = own or {}
    links = ''.join(guides_dd(h) if h == GUIDES_INDEX else f'<a href="{own.get(h) or _link(h, home)}">{T(en, he)}</a>'
                    for h, en, he in NAV_ITEMS)
    # Write to Stav in the header (site audit, 2026-11-15): the last item of the bar from 901px, the first of the opened
    # phone menu (css/theme.css .nav-write, order -1). It goes to /contact/ (WRITE_PATH, Ron 2026-11-27) and WRITE_JS sends
    # write_open with link_location "nav" on the way.
    links += (f'<a class="nav-write" href="{WRITE_PATH}" data-write data-loc="nav"><span class="wfull">{T(*WRITE_FULL)}</span>'
              f'<span class="wshort" aria-hidden="true">{T(*WRITE_SHORT)}</span></a>')
    wm_sub = f'<span class="wm-sub" aria-hidden="true">{T(H.escape(sub[0]), H.escape(sub[1]))}</span>' if sub else ''
    return f'''<nav class="nav" aria-label="Main">
  <a class="wordmark" href="{'#hero' if home else '/'}">THEODORA{wm_sub}</a>
  <div class="right">
    <div class="links" id="links">{links}</div>
    {nav_call()}{nav_write_bar()}
    <div class="lang-switch" role="group" aria-label="Choose language / בחירת שפה">
      {lang_control('he', 'HE', lang_links)}
      {lang_control('en', 'EN', lang_links)}
    </div>
    <button type="button" class="menu-btn" id="menu-btn" aria-controls="links" aria-expanded="false">{T('Menu', 'תפריט')}</button>
  </div>
</nav>'''


def mail_href(subject=''):
    """The mailto link, with the subject line a buyer variant pre-fills (percent-encoded)."""
    return f'mailto:{EMAIL}' + (f'?subject={quote(subject, safe="")}' if subject else '')


FOOTER_CTA = ('Tell me about the space: the walls, the light, the timeline. I’ll tell you what I see.',
              'ספרו לי על החלל: הקירות, האור, לוח הזמנים. אספר לכם מה אני רואה.')


def nap(mail=None):
    """Name, place and phone, the same on every page (Ron's SEO brief, 2026-09-29): no street address, no map.
    mail: the mailto href (a buyer variant's carries its subject)."""
    mail = mail or mail_href()
    return f'''<address class="nap">
  <span data-l="en">THEODORA · Stav Theodor, art advisor and consultant</span><span data-l="he" lang="he" dir="rtl">THEODORA · סתיו תאודור, יועצת אמנות</span><br>
  <span data-l="en">Tenafly, New Jersey 07670 · Serving Tenafly, Bergen County, New Jersey, New York City and California, with projects in Tel Aviv, and online with clients anywhere</span><span data-l="he" lang="he" dir="rtl">טנפליי, ניו ג'רזי 07670 · משרתת את טנפליי, מחוז ברגן, ניו ג'רזי, ניו יורק וקליפורניה, עם פרויקטים בתל אביב, ועובדת אונליין עם לקוחות בכל מקום</span><br>
  <a href="{PHONE_TEL}" data-loc="footer">{PHONE}</a> · <a href="{mail}" data-loc="footer">{EMAIL}</a>
</address>'''


# What happens after a message (2026-09-29): three short steps. Since 2026-10-06 (mockup A, Ron) they show only in the
# no-form block (FORM_ENDPOINT empty); beside the form the three check lines (CONTACT_LINES) say the same thing.
# Only what the site already says: Stav replies by email with what she sees, and the work starts with a first
# conversation (no response time: none is in content/BRIEF.md).
NEXT_STEPS = [
    ('You tell me about the space: the walls, the light, the timeline.', 'אתם מספרים לי על החלל: הקירות, האור, לוח הזמנים.'),
    ('I reply by email and tell you what I see.', 'אני עונה במייל ומספרת לכם מה אני רואה.'),
    ('If it fits, a first conversation, by phone or in the space itself.', 'אם זה מתאים, שיחה ראשונה, בטלפון או בחלל עצמו.'),
]

# The contact card (mockup A, approved by Ron 2026-10-06): the headline and the three check lines beside the form.
CONTACT_HEAD = ('Tell me about your space.', 'ספרו לי על החלל שלכם.')
CONTACT_LINES = [
    ('I read every message myself and reply by email,&nbsp;personally.', 'אני קוראת כל הודעה בעצמי ועונה במייל, אישית.'),
    ('If it fits, a first conversation by phone or in the space itself.', 'אם זה מתאים, שיחה ראשונה בטלפון או בחלל עצמו.'),
    ('I stay with you until the art is on the wall.', 'אני מלווה אתכם עד שהאמנות תלויה על הקיר.'),
]
# The check beside each line: a circle and a tick, stroked in taupe by css/theme.css (.act-lines svg).
TICK = ('<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="9.5"/><path d="M8 12.5l2.6 2.6L16 9.6"/></svg>')


# Google review quotes (Ron, 2026-10-23; the private site rules F8, AGENTS.md content rule 15): each quote an exact span of
# the review on THEODORA's Google Business Profile, unedited, with the reviewer's first name and the month; the Hebrew a
# faithful translation, labelled as translated. Only reviewers Ron confirms are real clients. No stars, no rating or count,
# no Review or AggregateRating schema. The link goes to the profile, its url read from content/entity.json (profiles()).
# (English quote, Hebrew translation, English attribution, Hebrew attribution), in the Curator's order (wave 1 deck, B).
REVIEWS_H2 = ("In my clients' words", 'במילים של הלקוחות שלי')
REVIEWS_LINK = ('Read all reviews on Google', 'לכל הביקורות בגוגל')
REVIEWS = [
    ('I really appreciated how thoughtful and personal the entire experience was. Stav understood my taste and found a piece that feels like it was made for my space',
     'מאוד הערכתי עד כמה כל החוויה הייתה מלאת מחשבה ואישית. סתיו הבינה את הטעם שלי ומצאה יצירה שמרגישה כאילו נוצרה בשביל החלל שלי',
     'Rotem, October 2026', 'רותם, אוקטובר 2026 (תורגם מאנגלית)'),
    ('She has a wonderful eye for design and an incredible ability to understand the space, my personal taste, and my budget. She helped me find the perfect piece of art, and it has become a true statement piece that receives endless compliments.',
     'יש לה עין נפלאה לעיצוב ויכולת מדהימה להבין את החלל, את הטעם האישי שלי ואת התקציב שלי. היא עזרה לי למצוא את יצירת האמנות המושלמת, והיא הפכה ליצירת אמירה של ממש שזוכה למחמאות בלי סוף.',
     'Hadas, private home, October 2026', 'הדס, בית פרטי, אוקטובר 2026 (תורגם מאנגלית)'),
    ('Working with Stav to select artwork for our office spaces was a positive experience. She took the time to understand our vision, considered our budget, and helped us choose pieces that complemented the spaces and created the atmosphere we were looking for.',
     'העבודה עם סתיו על בחירת יצירות אמנות לחללי המשרד שלנו הייתה חוויה חיובית. היא הקדישה זמן כדי להבין את החזון שלנו, התחשבה בתקציב שלנו, ועזרה לנו לבחור יצירות שהשלימו את החללים ויצרו את האווירה שחיפשנו.',
     'Alina, office client, October 2026', 'אלינה, לקוחה עסקית, אוקטובר 2026 (תורגם מאנגלית)'),
    ('She was patient, knowledgeable, and incredibly attentive to every detail. I can’t recommend her enough!',
     'היא הייתה סבלנית, בקיאה וקשובה להפליא לכל פרט. אי אפשר להמליץ עליה מספיק!',
     'Gonny, October 2026', 'גוני, אוקטובר 2026 (תורגם מאנגלית)'),
]


# The author box (Curator copy, 2026-11-28): at the end of every guide (build-site-pages.py) and on every Art Radar post
# page, after the article and outside Stav's post text (build-post-pages.py). No heading; one paragraph and the link to /about/.
AUTHOR_BOX = ("I am Stav Theodor, an art curator, art advisor and art consultant with more than 15 years in the art world, since 2010; I founded THEODORA in 2020, and I am based in Tenafly, New Jersey. I hold an M.A. in art history from Ben-Gurion University and a diploma in curatorial and museum studies from Tel Aviv University, and I build art collections for private homes, workspaces and luxury hospitality.",
              "אני סתיו תאודור, אוצרת אמנות ויועצת אמנות עם יותר מ-15 שנה בעולם האמנות, מאז 2010; ייסדתי את THEODORA ב-2020, והבסיס שלי בטנפליי, ניו ג'רזי. יש לי תואר שני בתולדות האמנות מאוניברסיטת בן גוריון ותעודה בלימודי אוצרות ומוזיאולוגיה מאוניברסיטת תל אביב, ואני בונה אוספי אמנות לבתים פרטיים, לחללי עבודה ולאירוח יוקרתי.")
AUTHOR_LINK = ('More about me', 'עוד עליי')


def author_box():
    return f'''
<section class="section wrap tight">
  <aside class="author-box reveal">
    <p>{T(*AUTHOR_BOX)}</p>
    <a class="arrow" href="/about/"><span class="ln"></span>{T(*AUTHOR_LINK)}</a>
  </aside>
</section>'''


# Dates as the site writes them (the Art Radar post dates): "November 28, 2026" and "28 בנובמבר 2026".
MONTHS_EN = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
MONTHS_HE = ('ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר')


def date_twins(iso):
    """('November 28, 2026', '28 בנובמבר 2026') for '2026-11-28'."""
    y, m, d = (int(x) for x in iso.split('-'))
    return f'{MONTHS_EN[m - 1]} {d}, {y}', f'{d} ב{MONTHS_HE[m - 1]} {y}'


def reviews_block():
    """The reviews (2026-10-24): on the homepage above the #contact card (a homepage-only slot, build-home.py HOME_ONLY)
    and on /contact/ under the card (build-site-pages.py CONTACT_AFTER_CARD). No quotation marks are added: the
    blockquote carries them, and each quote keeps its own punctuation."""
    gbp = H.escape(next(u for u, en, he in profiles() if en == 'Google Maps'), quote=True)
    items = ''.join(f'<figure class="review"><blockquote><p>{T(q_en, q_he)}</p></blockquote><figcaption>{T(w_en, w_he)}</figcaption></figure>'
                    for q_en, q_he, w_en, w_he in REVIEWS)
    return f'''<div class="reviews reveal">
    <h2 class="serif">{T(*REVIEWS_H2)}</h2>
    <div class="review-list">{items}</div>
    <a class="arrow" href="{gbp}" target="_blank" rel="noopener"><span class="ln"></span>{T(*REVIEWS_LINK)}</a>
  </div>'''


def contact_act(path='/', h='h3', mail=None, loc='cta', eyebrow=True, form_first=False, head=None, lines=None):
    """The contact block. With the form (FORM_ENDPOINT set) it is one card (mockup A, Ron 2026-10-06): on one side the
    Contact eyebrow (eyebrow=False drops it where the page header already says Contact), the headline, three check
    lines, and Or reach me directly (the address with the mail fallback panel, the phone); the form on the other side,
    over a soft taupe glow in the corner. The homepage's #contact (footer(form=True)) and /contact/ share it, so both
    change from here. Without FORM_ENDPOINT it is the three ways and the What happens next steps, in two columns.
    h: the thank-you card's heading level (contact_form). form_first (the /contact/ page, 2026-11-15): the markup runs
    headline, form, then Or reach me directly, so a phone, the keyboard and a screen reader all meet the form first;
    css/theme.css (.act-form-first) puts the card back in its two columns from 861px, where it looks as before.
    head, lines (2026-11-27): an (en, he) heading and a list of (en, he) check lines; only /contact/ passes them, every
    other card keeps CONTACT_HEAD and CONTACT_LINES."""
    head = head or CONTACT_HEAD
    mail = mail or mail_href()
    form = contact_form(path, h=h)
    if not form:
        steps = ''.join(f'<li><span class="n" aria-hidden="true">{i}</span>{T(en, he)}</li>' for i, (en, he) in enumerate(NEXT_STEPS, 1))
        return f'''<div class="act no-form">
    <div class="act-ways">
      <p class="eyebrow">{T('Three ways to reach me', 'שלוש דרכים ליצור קשר')}</p>
      <a class="arrow way" href="{WRITE_PATH}" data-write data-loc="{loc}"><span class="ln"></span>{T('Write to Stav', 'כתבו לסתיו')}</a>
      <a class="arrow way addr" href="{mail}" data-loc="{loc}"><span class="ln"></span>{EMAIL}</a>
      {phone_link(loc).replace('class="arrow tel"', 'class="arrow way tel"')}
    </div>
    <div class="act-steps">
      <p class="eyebrow">{T('What happens next', 'מה קורה אחר כך')}</p>
      <ol>{steps}</ol>
    </div>
  </div>'''
    lines = ''.join(f'<li>{TICK}<span>{T(en, he)}</span></li>' for en, he in (lines or CONTACT_LINES))
    brow = f'\n        <p class="eyebrow">{T("Contact", "יצירת קשר")}</p>' if eyebrow else ''
    if form_first:
        return f'''<div class="act act-card act-form-first">
    <div class="act-glow" aria-hidden="true"></div>
      <div class="act-intro">{brow}
        <h2 class="serif act-head">{T(*head)}</h2>
        <ul class="act-lines">{lines}</ul>
      </div>
    <div class="act-form">
    {form}
    </div>
      <div class="act-ways">
        <p class="eyebrow">{T('Or reach me directly', 'או פנו אליי ישירות')}</p>
        <a class="way addr" href="{mail}" data-loc="{loc}"><bdi dir="ltr">{EMAIL}</bdi></a>
        <a class="way tel" href="{PHONE_TEL}" data-loc="{loc}"><bdi dir="ltr">{PHONE}</bdi></a>
      </div>
  </div>'''
    return f'''<div class="act act-card">
    <div class="act-glow" aria-hidden="true"></div>
    <div class="act-left">
      <div class="act-intro">{brow}
        <h2 class="serif act-head">{T(*head)}</h2>
        <ul class="act-lines">{lines}</ul>
      </div>
      <div class="act-ways">
        <p class="eyebrow">{T('Or reach me directly', 'או פנו אליי ישירות')}</p>
        <a class="way addr" href="{mail}" data-loc="{loc}"><bdi dir="ltr">{EMAIL}</bdi></a>
        <a class="way tel" href="{PHONE_TEL}" data-loc="{loc}"><bdi dir="ltr">{PHONE}</bdi></a>
      </div>
    </div>
    <div class="act-form">
    {form}
    </div>
  </div>'''


def inline_form_section(path, mail=None):
    """The contact card as its own section on a money page (2026-11-02), directly above the page's closing block: the same
    contact_act() the homepage's #contact and /contact/ carry, its existing heading and no new copy, '' while FORM_ENDPOINT
    is empty. form_js() binds it like any other form: its _subject names the page, and generate_lead reads form_loc
    inline (every form is inline since the pop-up went, 2026-11-27). path: the page's own path."""
    if not FORM_ENDPOINT:
        return ''
    return f'''
<section class="section wrap tight">
  {contact_act(path, h='h3', mail=mail, loc='inline-form')}
</section>'''


def footer(home=False, cta=None, subject='', form=False, quiet=False):
    """cta: a plain-text (en, he) pair that replaces the closing line (a buyer variant's);
    subject: the mail subject both mailto links carry; form: the homepage's #contact, the closing act (2026-09-29): since
    2026-10-06 the contact card alone, contact_act() with the form (only once FORM_ENDPOINT is set); quiet: no closing block at all, only the
    base (the /contact/ page, which is that block). The defaults are every page's footer: the line and the three ways.
    The link columns (Ron's SEO brief, 2026-09-29, P1.5 and P1.6): the site's main pages (the Tenafly and Bergen County
    pages first since Batch 3, P1.2 and P1.3), then Who I work with, the
    seven pages for one kind of client each; no link to the museum (its pages stay live and indexed).
    Since 2026-09-29 the base sits under the closing block on every page: the wordmark and the name, place and phone
    block, then the two link columns, then the copyright line."""
    L = lambda h: _link(h, home)
    cta_en, cta_he = (H.escape(cta[0]), H.escape(cta[1])) if cta else FOOTER_CTA
    href = mail_href(subject)
    who = ''.join(f'<a href="{u}">{T(en, he)}</a>' for u, en, he in WHO_I_WORK_WITH[:1] + FOOTER_PARTNERS + WHO_I_WORK_WITH[1:])
    linkedin = H.escape(next(u for u, en, he in profiles() if en == 'LinkedIn'), quote=True)  # from content/entity.json sameAs
    if quiet:
        top = ''
    elif form and FORM_ENDPOINT:
        # Since 2026-10-06 (mockup A) the card carries its own eyebrow and headline, so the closing line is not repeated.
        top = f'''
  <div class="foot-act">
    {contact_act('/', mail=href)}
  </div>'''
    else:
        top = f'''
  <div class="foot-cta">
    <p class="eyebrow">{T('Three ways to reach me', 'שלוש דרכים ליצור איתי קשר')}</p>
    <h2 class="serif">{T(cta_en, cta_he)}</h2>
    <div class="foot-ways">
      <a class="arrow" href="{WRITE_PATH}" data-write data-loc="footer"><span class="ln"></span>{T('Write to Stav', 'כתבו לסתיו')}</a>
      <a class="arrow addr" href="{href}"><span class="ln"></span>{EMAIL}</a>
      {phone_link('cta')}
    </div>
  </div>'''
    return f'''<footer class="foot{' quiet' if quiet else ''}" id="contact">{top}
  <div class="foot-base">
    <div class="foot-brand">
      <div class="wordmark">THEODORA</div>
      {nap(href)}
    </div>
    <div class="cols2">
      <div>
        <p class="eyebrow">{T('Where I work', 'איפה אני עובדת')}</p><a href="/art-consultant-tenafly-nj/">{T('Art consultant in Tenafly', 'יועצת אמנות בטנפליי')}</a><a href="/art-advisor-bergen-county/">{T('Art advisor in Bergen County', 'יועצת אמנות במחוז ברגן')}</a><a href="/art-curator-new-jersey/">{T('Art consultant in New Jersey', "יועצת אמנות בניו ג'רזי")}</a><a href="/art-curator-new-york/">{T('Art advisor in New York City', 'יועצת אמנות בניו יורק')}</a><a href="/art-advisor-westchester-ny/">{T('Art advisor in Westchester', "יועצת אמנות בווסטצ'סטר")}</a>
      </div>
      <div>
        <p class="eyebrow">{T('Explore', 'באתר')}</p><a href="/advisory/">{T('Art advisory', 'ייעוץ אמנות')}</a><a href="{GUIDES_INDEX}">{T('Guides', 'מדריכים')}</a><a href="/projects/">{T('Projects', 'פרויקטים')}</a><a href="/radar/">{T('Art Radar', '<span class="lat" lang="en">Art Radar</span>')}</a><a href="{L('#faq')}">{T('Questions', 'שאלות')}</a><a href="/about/">{T('About', 'אודות')}</a><a href="/contact/">{T('Contact', 'יצירת קשר')}</a><a href="{WHATSAPP}" target="_blank" rel="noopener">{T('Art Radar on WhatsApp', '<span class="lat" lang="en">Art Radar</span> בוואטסאפ')}</a><a href="{INSTAGRAM}" target="_blank" rel="noopener">{T('Instagram', 'אינסטגרם')}</a><a href="{linkedin}" target="_blank" rel="noopener">{T('LinkedIn', 'LinkedIn')}</a>
      </div>
      <div class="who">
        <p class="eyebrow">{T('Who I work with', 'עם מי אני עובדת')}</p>{who}
      </div>
    </div>
    <p class="eyebrow copy">{T('Tenafly, New Jersey · © 2026 THEODORA', "טנפליי, ניו ג'רזי · © 2026 THEODORA")}<span class="copy-sep" aria-hidden="true"> · </span><a class="copy-privacy" href="/privacy/">{T('Privacy', 'פרטיות')}</a></p>
  </div>
</footer>'''


def contact_form(path='/', h='h3'):
    """The contact form (Ron's SEO brief, 2026-09-29, P1.1), or '' while FORM_ENDPOINT is empty. Formspree takes a plain
    HTML POST: without JavaScript the form posts and Formspree shows its own thank-you page; form_js() sends it with
    fetch instead. _subject names the mail Formspree sends to Stav, _gotcha is Formspree's
    honeypot, page carries the page's path (path, written here so it survives without JavaScript; form_js() refreshes it). I am a
    (client_type; client_type_for(path) is checked, Homeowner unless CLIENT_TYPE_FOR names the page, since 2026-11-28)
    and The project (project_scope, optional, none checked) are chip groups since 2026-10-06 (mockup A): real radio
    inputs, visually hidden but focusable, each label showing its twins; the submitted value stays English. The form asks for no photos or files, and no note under Send asks for one by email (the
    site owner, 2026-11-28: no photo ask on the form).
    The thank-you card (2026-09-29) and the error line are in the markup, hidden, both languages as twins: the box
    (.contact-box, aria-live) stacks the form and the card in one grid cell, so the card replaces the form in place and
    the page does not move. h: the card's heading level (h3 under the footer's h2, h2 on /contact/ under its h1).
    Added 2026-10-10 (Ron's plan), after the message and before Send, every field above unchanged: How did you find me?
    (found_via, radio chips, optional, none checked, FOUND_VIA; each AI assistant its own chip, marked data-ai) and What
    did you ask it? (ai_query, a text field, hidden and disabled in the markup; form_js() shows and enables it only while
    an AI chip is checked, so its text is never posted otherwise). Formspree records every field whose name does not
    start with an underscore (the underscore names, _subject and _gotcha here, are its own settings), so found_via and
    ai_query reach Stav's mail like name and message.
    Added 2026-11-01 (Nov 1 report, T1), every field above unchanged: When (timeline, radio chips, optional, none
    checked, TIMELINES) directly after The project, and Who referred you? (referred_by, a text field, hidden and disabled
    in the markup) after What did you ask it?; form_js() shows and enables it only while A friend or client or A designer
    or architect (REFERRAL_VIA) is checked under How did you find me?, so its text is never posted otherwise.
    Added 2026-11-18 (Ron), every field above unchanged: Phone (phone, type tel, optional) after Email, a half-width
    field like Your name and Email on the row below them; Formspree records it in Stav's mail like name and email.
    It is the visitor's own number, collected only; generate_lead never carries it.
    Added 2026-11-18 (Art Radar inquiry link): artist and source_post, hidden and disabled in the markup, so an ordinary
    inquiry never posts them; form_js() enables and fills them only when the form was opened from an Art Radar inquiry link
    (data-ask) on an Art Radar post or hub, and clears and disables them again for any other opening and after a send.
    Added 2026-11-28, every field above unchanged: The budget (budget, radio chips, optional, none checked, BUDGETS), the
    last field before Send, after How did you find me? and its two conditional fields. No figure in any chip."""
    if not FORM_ENDPOINT:
        return ''
    L = lambda en, he: T(en, he)
    def chips(name, items, checked=None, flag=()):
        return ''.join(f'<label class="chip"><input type="radio" name="{name}" value="{H.escape(en, quote=True)}"'
                       f'{" checked" if en == checked else ""}{" data-ai" if en in flag else ""}><span class="chip-face">{T(H.escape(en), he)}</span></label>'
                       for en, he in items)
    mail = mail_href()
    email = f'<bdi class="ty-addr">{EMAIL}</bdi>'
    # The check is drawn by CSS (stroke-dashoffset); the dash lengths are the circle's and the tick's own lengths.
    check = ('<svg class="ty-check" viewBox="0 0 52 52" width="44" height="44" aria-hidden="true" focusable="false">'
             '<circle cx="26" cy="26" r="24"/><path d="M15 27l7 7 15-16"/></svg>')
    # Each language's name slot: filled by form_js() with the first word of the name field; the comma hides with it.
    name = '<span class="ty-named" hidden>, <bdi class="ty-name"></bdi></span>'
    # On /contact/ only, I am a follows the page the inquiry is from (2026-11-28): once the page has loaded, after form_js()
    # has set theodoraFrom, the choice CLIENT_TYPE_FOR names for it becomes the checked default (defaultChecked too, so a
    # reset after a send comes back to it); a page it does not name, and a direct visit, keep Homeowner. It runs once and
    # never overrides a choice the visitor made. Every other form page gets its default in the markup.
    type_js = (TYPE_JS.replace('TYPEFOR', json.dumps(CLIENT_TYPE_FOR, sort_keys=True, ensure_ascii=False))
               if path == '/contact/' else '')
    return f'''<div class="contact-box" aria-live="polite">
    <form class="contact-form" action="{H.escape(FORM_ENDPOINT, quote=True)}" method="POST" data-loc="form">
      <input type="hidden" name="_subject" value="New inquiry from stavtheodor.com">
      <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" style="position:absolute;left:-9999px" aria-hidden="true">
      <fieldset class="chip-set"><legend>{L('I am a', 'מי אתם')}</legend><div class="chips">{chips('client_type', CLIENT_TYPES, client_type_for(path))}</div></fieldset>
      <fieldset class="chip-set"><legend>{L('The project', 'הפרויקט')}</legend><div class="chips">{chips('project_scope', PROJECT_SCOPES)}</div></fieldset>
      <fieldset class="chip-set"><legend>{L('When', 'מתי')}</legend><div class="chips">{chips('timeline', TIMELINES)}</div></fieldset>
      <label class="half">{L('Your name', 'השם שלכם')} <input type="text" name="name" autocomplete="name" required></label>
      <label class="half">{L('Email', 'אימייל')} <input type="email" name="email" autocomplete="email" required></label>
      <label class="half">{L('Phone', 'טלפון')} <input type="tel" name="phone" autocomplete="tel" inputmode="tel"></label>
      <label>{L('Your message', 'ההודעה שלכם')} <textarea name="message" rows="2" required></textarea></label>
      <fieldset class="chip-set"><legend>{L('How did you find me?', 'איך מצאתם אותי?')}</legend><div class="chips">{chips('found_via', [(en, he) for en, he, _ in FOUND_VIA], flag={en for en, _, ai in FOUND_VIA if ai})}</div></fieldset>
      <label class="ai-ask" hidden>{L('What did you ask it?', 'מה שאלתם אותו?')} <input type="text" name="ai_query" autocomplete="off" disabled></label>
      <label class="ref-ask" hidden>{L('Who referred you?', 'מי הפנה אתכם?')} <input type="text" name="referred_by" autocomplete="off" disabled></label>
      <fieldset class="chip-set"><legend>{L('The budget', 'התקציב')}</legend><div class="chips">{chips('budget', BUDGETS)}</div></fieldset>
      <input type="hidden" name="artist" value="" disabled>
      <input type="hidden" name="source_post" value="" disabled>
      <input type="hidden" name="page" value="{H.escape(path, quote=True)}">
      <input type="hidden" name="landing_page" value="">
      <input type="hidden" name="referrer" value="">
      <input type="hidden" name="source" value="">
      <button type="submit">{L('Send', 'שליחה')}</button>
      <p class="form-error" hidden><span data-l="en">Your message did not go through. Please write to <a href="{mail}" dir="ltr">{EMAIL}</a> or call <a href="{PHONE_TEL}" data-loc="form" dir="ltr">{PHONE}</a>.</span><span data-l="he" dir="rtl">ההודעה לא נשלחה. כתבו ל-<a href="{mail}" dir="ltr">{EMAIL}</a> או התקשרו ל-<a href="{PHONE_TEL}" data-loc="form" dir="ltr">{PHONE}</a>.</span></p>
    </form>
    <div class="form-thanks" hidden>
      {check}
      <{h} class="serif ty-head" tabindex="-1"><span data-l="en">Thank you{name}.</span><span data-l="he" dir="rtl">תודה{name}.</span></{h}>
      <p class="ty-next"><span data-l="en">I will read your message myself and reply from {email}.</span><span data-l="he" dir="rtl">אקרא את ההודעה שלכם בעצמי ואענה מהכתובת {email}.</span></p>
      <p class="ty-spam"><span data-l="en">No reply from me? Check your spam folder or <a class="ty-link" href="{mail}">write to me directly</a>.</span><span data-l="he" dir="rtl">לא קיבלתם ממני תשובה? בדקו את תיקיית הספאם או <a class="ty-link" href="{mail}">כתבו לי ישירות</a>.</span></p>
      <div class="ty-wait">
        <p class="eyebrow">{L('While you wait', 'בינתיים')}</p>
        <div class="ty-links">
          <a class="arrow" href="/projects/"><span class="ln"></span>{L('See the projects', 'לפרויקטים')}</a>
          <a class="arrow" href="/radar/"><span class="ln"></span>{L('Read Art Radar', 'ל-Art Radar')}</a>
          <a class="arrow" href="{WHATSAPP}" target="_blank" rel="noopener"><span class="ln"></span>{L('Art Radar on WhatsApp', 'Art Radar בוואטסאפ')}</a>
        </div>
      </div>
    </div>{type_js}
    </div>'''


# contact_form()'s I am a default on /contact/ (2026-11-28); TYPEFOR becomes CLIENT_TYPE_FOR as JSON.
TYPE_JS = '''
    <script>
    document.addEventListener('DOMContentLoaded', function () {
      var want = window.theodoraFrom && TYPEFOR[window.theodoraFrom.replace(new RegExp('he/$'), '')];  /* a Hebrew twin: its English page's choice */
      if (!want) { return; }
      document.querySelectorAll('form.contact-form').forEach(function (f) {
        if (f.querySelector('input[name=client_type]:checked:not([checked])')) { return; }
        f.querySelectorAll('input[name=client_type]').forEach(function (c) {
          c.defaultChecked = c.value === want;
          c.checked = c.value === want;
        });
      });
    });
    </script>'''


SUBSCRIBE_JS = '''<script>
(function () {
  /* Art Radar by email (2026-11-18): the signup form posts with fetch and Accept: application/json, as the contact
     form does. lang says which language was on screen. On success the thanks line takes the form's place and GA4
     gets radar_subscribe with where the form sits and the page path, never the address; on any other answer the
     error line shows. Without JavaScript the plain POST works and Formspree shows its own page. */
  document.querySelectorAll('form.radar-sub').forEach(function (f) {
    var box = f.closest('.radar-sub-box');
    var err = box.querySelector('.sub-error'), done = box.querySelector('.sub-thanks');
    f.querySelector('[name=page]').value = location.pathname;
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      if (f.classList.contains('sending')) { return; }
      f.classList.add('sending');
      err.hidden = true;
      f.querySelector('[name=lang]').value = document.body.classList.contains('lang-he') ? 'he' : 'en';
      fetch(f.action, { method: 'POST', body: new FormData(f), headers: { Accept: 'application/json' } })
        .then(function (r) {
          if (!r.ok) { throw new Error(r.status); }
          f.hidden = true;
          done.hidden = false;
          if (window.gtag) { gtag('event', 'radar_subscribe', { link_location: f.getAttribute('data-loc') || 'page', page_path: location.pathname }); }
        })
        .catch(function () { f.classList.remove('sending'); err.hidden = false; });
    });
  });
})();
</script>'''


def radar_subscribe(loc, path, whatsapp=False):
    """Art Radar by email (2026-11-18): one email field and Subscribe, posted to the Formspree endpoint with its own
    _subject and form_type, so the mail Stav gets says it is a signup. Its own class (form.radar-sub), so form_js()
    never binds it and generate_lead never fires for it. '' while RADAR_SUBSCRIBE is False or FORM_ENDPOINT is empty.
    loc: where it sits (radar-post, radar-archive, radar-hub). whatsapp: a quiet link to the group after it."""
    if not (RADAR_SUBSCRIBE and FORM_ENDPOINT):
        return ''
    mail = mail_href()
    wa = (f'<div class="readnext"><a href="{WHATSAPP}" target="_blank" rel="noopener">'
          f'{T("Or join the WhatsApp group", "או הצטרפו לקבוצת הוואטסאפ")}</a></div>') if whatsapp else ''
    return f'''
  <div class="radar-sub-box reveal" aria-live="polite">
    <p class="eyebrow">{T('Art Radar by email', 'Art Radar במייל')}</p>
    {T('I send one email a month with the new posts.', 'פעם בחודש אני שולחת מייל אחד עם הפוסטים החדשים.', tag='p', cls='sub-line')}
    <form class="radar-sub" action="{H.escape(FORM_ENDPOINT, quote=True)}" method="POST" data-loc="{loc}">
      <input type="hidden" name="_subject" value="Art Radar by email: new subscriber">
      <input type="hidden" name="form_type" value="art-radar-monthly">
      <input type="hidden" name="page" value="{H.escape(path, quote=True)}">
      <input type="hidden" name="lang" value="en">
      <input type="text" name="_gotcha" tabindex="-1" autocomplete="off" style="position:absolute;left:-9999px" aria-hidden="true">
      <label>{T('Email', 'אימייל')} <input type="email" name="email" autocomplete="email" dir="ltr" required></label>
      <button type="submit">{T('Subscribe', 'הרשמה')}</button>
      {T('You will get Art Radar from me by email, once a month. To stop, reply to any of the emails.', 'תקבלו ממני את Art Radar במייל, פעם בחודש. כדי להפסיק, השיבו לאחד המיילים.', tag='p', cls='sub-consent')}
      <p class="sub-error" hidden><span data-l="en">Your signup did not go through. Please write to me at <a href="{mail}" dir="ltr">{EMAIL}</a>.</span><span data-l="he" dir="rtl">ההרשמה לא הצליחה. כתבו לי בכתובת <a href="{mail}" dir="ltr">{EMAIL}</a>.</span></p>
    </form>
    <div class="sub-thanks" hidden>{T('Thank you. You are on the list.', 'תודה. נרשמתם.', tag='p')}</div>
    {wa}
  </div>
  {SUBSCRIBE_JS}'''


# The form's "I am a" choices (value and English label, Hebrew label), in Ron's order.
CLIENT_TYPES = [
    ('Homeowner', 'בעלי בית'),
    ('Interior designer or architect', 'מעצבי פנים או אדריכלים'),
    ('Business or hospitality', 'עסק או אירוח'),
    ('Other', 'אחר'),
]
# Which "I am a" choice is checked by default, by the page the visitor came from (Ron, 2026-11-28: "Fix default now").
# contact_form() checks it in the markup for the page the form sits on; on /contact/ its small script checks the one for
# the page whose Write to Stav was clicked (form_js()'s theodoraFrom). Every other page, and a direct visit, keeps Homeowner.
# /for-advisors/ and /for-brokers/ stay on Homeowner: no existing choice names them.
CLIENT_TYPE_DEFAULT = 'Homeowner'
CLIENT_TYPE_FOR = {
    '/hotels/': 'Business or hospitality',
    '/restaurants/': 'Business or hospitality',
    '/law-firms/': 'Business or hospitality',
    '/medical-practices/': 'Business or hospitality',
    '/wealth-managers/': 'Business or hospitality',
    '/investment-firms/': 'Business or hospitality',
    '/for-designers/': 'Interior designer or architect',
}
assert set(CLIENT_TYPE_FOR.values()) <= {en for en, _ in CLIENT_TYPES}, 'CLIENT_TYPE_FOR names a choice CLIENT_TYPES lacks'


def client_type_for(path):
    """The "I am a" choice checked by default on the form for path (CLIENT_TYPE_FOR, else Homeowner)."""
    return CLIENT_TYPE_FOR.get(path, CLIENT_TYPE_DEFAULT)


# The form's "The project" choices (mockup A, Ron 2026-10-06), optional: none is checked.
PROJECT_SCOPES = [
    ('One wall', 'קיר אחד'),
    ('A few rooms', 'כמה חדרים'),
    ('Whole home', 'הבית כולו'),
    ('Office or venue', 'משרד או מקום אירוח'),
]
# The form's "How did you find me?" choices (found_via, Ron's plan 2026-10-10), optional: none is checked. (value and English
# label, Hebrew label, an AI assistant): each AI assistant is its own chip, and choosing one asks What did you ask it?
FOUND_VIA = [
    ('ChatGPT', 'ChatGPT', True),
    ('Google AI or Gemini', 'Google AI או Gemini', True),
    ('Perplexity', 'Perplexity', True),
    ('Claude', 'Claude', True),
    ('Copilot', 'Copilot', True),
    ('Google search', 'חיפוש בגוגל', False),
    ('Instagram', 'אינסטגרם', False),
    ('A designer or architect', 'מעצב או אדריכל', False),
    ('A friend or client', 'המלצה של חבר או לקוח', False),
    ('Other', 'אחר', False),
]
# The form's "When" choices (timeline, Nov 1 report T1, 2026-11-01), optional: none is checked. Value and English label, Hebrew label.
TIMELINES = [
    ('This month', 'החודש'),
    ('In 1 to 3 months', 'בעוד חודש עד שלושה'),
    ('In 3 to 6 months', 'בעוד שלושה עד שישה חודשים'),
    ('No date yet', 'עדיין אין תאריך'),
]
# The form's "The budget" choices (budget, 2026-11-28, Curator copy), optional: none is checked. Value and English label,
# Hebrew label. No figure, range or currency in any of them.
BUDGETS = [
    ('I have a number in mind', 'יש לי סכום בראש'),
    ('Flexible, for the right work', 'יש גמישות, ליצירה הנכונה'),
    ('I would like help planning it', 'אשמח לעזרה בתכנון'),
]
# The How did you find me? values (FOUND_VIA) that ask Who referred you? (referred_by, 2026-11-01). The chips themselves
# are unchanged: form_js() matches these values.
REFERRAL_VIA = ('A friend or client', 'A designer or architect')


# Where the visit began (2026-11-15), split out of form_js() on 2026-11-28 (speed, Track 3): every page records the visit's
# first page, so this runs everywhere; the full form handler runs only on a page that holds a contact form. write() swaps
# form_js() for VISIT_JS on every other page (VISIT_BODY is the first part of form_js(), byte for byte, so the two agree).
# The utm_source values the visit recorder keeps (consultant v2, E.2): an AI assistant, a search engine, the newsletter
# or the Google Business Profile. Anything else is dropped, so no free text from a URL ever reaches the form.
SOURCE_ALLOW = ('chatgpt.com', 'perplexity', 'perplexity.ai', 'claude.ai', 'gemini', 'copilot', 'bing', 'google',
                'newsletter', 'gbp')
VISIT_BODY = '''/* Where the visit began (2026-11-15): the first page's path and, when it was reached from another site, that site's
   host and path (no query string, no fragment). Kept in sessionStorage for this tab's visit only. Since 2026-11-29
   (consultant v2, E.2) also the first page's utm_source, kept only when it is one of SOURCE_ALLOW, else empty. */
var theodoraVisit = (function () {
  var v = { landing: '', referrer: '', source: '' };
  try {
    var s = window.sessionStorage, k = 'theodoraVisit', seen = s.getItem(k);
    if (seen) { return JSON.parse(seen); }
    v.landing = location.pathname;
    var u = (new URLSearchParams(location.search).get('utm_source') || '').toLowerCase();
    if ([''' + ', '.join(f"'{x}'" for x in SOURCE_ALLOW) + '''].indexOf(u) >= 0) { v.source = u; }
    if (document.referrer) {
      var r = new URL(document.referrer);
      if (r.host && r.host !== location.host) { v.referrer = r.host + r.pathname; }
    }
    s.setItem(k, JSON.stringify(v));
  } catch (e) { v.landing = v.landing || location.pathname; }
  return v;
})();
'''
VISIT_JS = '<script>\n' + VISIT_BODY + '</script>'
CONTACT_FORM_TAG = '<form class="contact-form"'


def form_js_where_needed(text):
    """The full form handler only on a page with a contact form (2026-11-28, Track 3): any other page keeps only the
    visit recorder (VISIT_JS). WRITE_JS, which carries data-write and data-loc, is untouched on every page."""
    full = form_js()
    if full and CONTACT_FORM_TAG not in text and full in text:
        text = text.replace(full, VISIT_JS)
    return text


def form_js():
    """The form's progressive enhancement (inline, no library), or '' while FORM_ENDPOINT is empty. It posts FormData
    with fetch and Accept: application/json, a normal CORS request Formspree answers with JSON. On r.ok it fills the
    first word of the name into the thank-you card, fades the form out and the card in, in the same place (the box keeps
    its height, so nothing below moves), moves focus to the card's heading (and, only when the heading is out of view, glides
    it into view, through the homepage's Lenis when present) and sends GA4 generate_lead with the form id
    and the page path only (never the name, email, phone or message). On any other answer or a network error the form
    stays and its error line shows the email and the phone. The chips (radio inputs, 2026-10-06) carry both languages
    as twins, so nothing here follows the language switch any more; f.reset() puts I am a back on its default (the
    checked one in the markup, or on /contact/ the one TYPE_JS in contact_form() sets).
    Since 2026-10-10 syncAsk() shows and enables What did you ask it? (ai_query) only while an AI chip of How did you
    find me? is checked, and hides and disables it again after a reset, so a hidden answer is never posted.
    Since 2026-10-24 setSubject() sets the hidden _subject to "New inquiry from stavtheodor.com: " and the page path,
    at init and again after a send (the markup's static value stays the fallback without JavaScript).
    Since 2026-11-01 syncRef() does the same for Who referred you? (referred_by): shown and enabled only while a
    REFERRAL_VIA chip of How did you find me? is checked, hidden and disabled again after a reset and on pageshow.
    Since 2026-11-15 (site audit) two hidden fields say where the visit began: landing_page, the path of the
    first page of this visit in this tab (sessionStorage, path only), and referrer, the host and path of
    document.referrer when that first page was reached from another site (never its query string or fragment; empty
    otherwise). Both are read on the visit's first page and kept for the visit. Since 2026-11-29 (consultant v2, E.2) a
    third, source: the first page's utm_source when it is one of SOURCE_ALLOW, else empty; nothing else is stored, and
    generate_lead's parameters are unchanged."""
    if not FORM_ENDPOINT:
        return ''
    refs = ', '.join(f"'{v}'" for v in REFERRAL_VIA)
    return '<script>\n' + VISIT_BODY + '''/* The page the inquiry is from (2026-11-27, as the pop-up named it): on /contact/, the page whose Write to Stav was
   clicked (WRITE_JS leaves it in sessionStorage, tw_from, taken once here), else a same-site referrer that is not
   /contact/ itself; a direct visit, and every other page, keeps its own path. */
var theodoraFrom = (function () {
  var here = location.pathname;
  if (here !== '/contact/' && here !== '/contact/he/') { return here; }  /* /contact/ or its Hebrew twin (2026-11-28) */
  try {
    var ss = window.sessionStorage, held = ss.getItem('tw_from');
    ss.removeItem('tw_from');
    if (held) {
      var h = JSON.parse(held);
      if (h && typeof h.path === 'string' && h.path.charAt(0) === '/' && h.path !== here && Date.now() - (h.t || 0) < 1800000) { return h.path; }
    }
  } catch (e) {}
  try {
    if (document.referrer) {
      var r = new URL(document.referrer);
      if (r.host === location.host && r.pathname !== here) { return r.pathname; }
    }
  } catch (e) {}
  return here;
})();
document.querySelectorAll('form.contact-form').forEach(function (f) {
  var box = f.closest('.contact-box');
  function setVisit() {
    var lp = f.querySelector('[name=landing_page]'), rf = f.querySelector('[name=referrer]'), so = f.querySelector('[name=source]');
    if (lp) { lp.value = theodoraVisit.landing || ''; }
    if (rf) { rf.value = theodoraVisit.referrer || ''; }
    if (so) { so.value = theodoraVisit.source || ''; }
  }
  setVisit();
  var card = box && box.querySelector('.form-thanks');
  var err = f.querySelector('.form-error');
  var btn = f.querySelector('button[type=submit]');
  f.querySelector('[name=page]').value = theodoraFrom;
  /* The mail Stav gets names the page the inquiry came from (2026-10-24); the markup keeps the plain subject. */
  var subj = f.querySelector('[name=_subject]');
  function setSubject() { if (subj) { subj.value = 'New inquiry from stavtheodor.com: ' + theodoraFrom; } }
  setSubject();
  /* The Art Radar inquiry link (2026-11-18): setAsk gets {artist, post, slug, msg} for an Art Radar inquiry link (data-ask,
     handed over from the click through sessionStorage, below) and null otherwise. With a
     context, artist and source_post are enabled and filled, the subject names the artist and the post, and the
     message is prefilled only while the box is empty or still holds the last prefill. Without one, both are emptied
     and disabled again and an untouched prefill is removed, so an ordinary opening never carries an artist. */
  var artistIn = f.querySelector('[name=artist]'), postIn = f.querySelector('[name=source_post]');
  var msgIn = f.querySelector('[name=message]');
  var askCtx = null, lastFill = '';
  function setAsk(d) {
    askCtx = d || null;
    if (artistIn) { artistIn.value = d ? (d.artist || '') : ''; artistIn.disabled = !(d && d.artist); }
    if (postIn) { postIn.value = d ? (d.post || '') : ''; postIn.disabled = !d; }
    if (msgIn && (msgIn.value === '' || msgIn.value === lastFill)) { msgIn.value = d ? (d.msg || '') : ''; lastFill = msgIn.value; }
    if (d) { if (subj) { subj.value = 'Art Radar inquiry: ' + (d.artist || 'a post') + ' (' + d.post + ')'; } }
    else { setSubject(); }
  }
  /* Since 2026-11-27 the inquiry link goes to /contact/: WRITE_JS leaves its context in sessionStorage (theodoraAsk) on
     the click, and the /contact/ form takes it once, here, then drops it. */
  if (location.pathname === '/contact/' || location.pathname === '/contact/he/') {
    try {
      var ss = window.sessionStorage, held = ss.getItem('theodoraAsk');
      ss.removeItem('theodoraAsk');
      if (held) {
        var hd = JSON.parse(held), he = document.body.classList.contains('lang-he');
        /* a Hebrew Art Radar post's link carries only its Hebrew message, and /contact/ is English only (2026-11-29) */
        setAsk({ artist: hd.artist || '', post: hd.post || '', slug: hd.slug || '', msg: (he ? hd.msg_he : hd.msg_en) || hd.msg_he || hd.msg_en || '' });
      }
    } catch (e) {}
  }
  /* How did you find me? (2026-10-10): What did you ask it? shows, and is sent, only while an AI chip (data-ai) is
     checked; hidden, it is disabled, so its text never reaches Formspree. Synced on every choice, after a reset (once
     the reset has cleared the fields) and on pageshow (a page restored from the back button keeps its old choice). */
  var ask = f.querySelector('.ai-ask');
  var asked = ask && ask.querySelector('[name=ai_query]');
  function syncAsk() {
    if (!asked) { return; }
    var on = !!f.querySelector('input[name=found_via][data-ai]:checked');
    ask.hidden = !on;
    asked.disabled = !on;
  }
  f.addEventListener('change', function (e) { if (e.target && e.target.name === 'found_via') { syncAsk(); } });
  f.addEventListener('reset', function () { setTimeout(syncAsk, 0); });
  window.addEventListener('pageshow', syncAsk);
  syncAsk();
  /* Who referred you? (2026-11-01): the same pattern, shown and sent only while A friend or client or A designer or
     architect is checked under How did you find me?; hidden, it is disabled, so its text never reaches Formspree. */
  var ref = f.querySelector('.ref-ask');
  var referred = ref && ref.querySelector('[name=referred_by]');
  var refVia = [REFS];
  function syncRef() {
    if (!referred) { return; }
    var c = f.querySelector('input[name=found_via]:checked');
    var on = !!c && refVia.indexOf(c.value) !== -1;
    ref.hidden = !on;
    referred.disabled = !on;
  }
  f.addEventListener('change', function (e) { if (e.target && e.target.name === 'found_via') { syncRef(); } });
  f.addEventListener('reset', function () { setTimeout(syncRef, 0); });
  window.addEventListener('pageshow', syncRef);
  syncRef();
  function thanks(first) {
    card.querySelectorAll('.ty-name').forEach(function (s) { s.textContent = first; });
    card.querySelectorAll('.ty-named').forEach(function (s) { s.hidden = !first; });
    card.hidden = false;
    void card.offsetWidth;
    box.classList.add('sent');
    f.setAttribute('aria-hidden', 'true');
    var head = card.querySelector('.ty-head');
    try { head.focus({ preventScroll: true }); } catch (e) { head.focus(); }
    var r = card.getBoundingClientRect();
    if (r.top < 80 || r.top > (window.innerHeight || 0) - 120) {
      var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      var lenis = window.__theodoraLenis;
      if (lenis) { lenis.scrollTo(card, { offset: -120, immediate: still }); }
      else { card.scrollIntoView({ block: 'start', behavior: still ? 'auto' : 'smooth' }); }
    }
  }
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    if (f.classList.contains('sending')) { return; }
    f.classList.add('sending');
    btn.setAttribute('aria-disabled', 'true');
    err.hidden = true;
    var first = (f.querySelector('[name=name]').value || '').trim().split(/\\s+/)[0] || '';
    if (first) { first = first.charAt(0).toUpperCase() + first.slice(1); }
    fetch(f.action, { method: 'POST', body: new FormData(f), headers: { Accept: 'application/json' } })
      .then(function (r) {
        if (!r.ok) { throw new Error(r.status); }
        var lead = { form_id: 'contact', form_loc: 'inline', page_path: location.pathname };
        if (askCtx) { lead.lead_context = 'radar_ask'; lead.post_slug = askCtx.slug || ''; }
        f.reset();
        lastFill = '';
        setAsk(null);
        f.querySelector('[name=page]').value = theodoraFrom;
        setSubject();
        setVisit();
        if (card) { thanks(first); }
        if (window.gtag) { gtag('event', 'generate_lead', lead); }
      })
      .catch(function () {
        f.classList.remove('sending');
        btn.removeAttribute('aria-disabled');
        err.hidden = false;
      });
  });
});
</script>'''.replace('[REFS]', '[' + refs + ']')


# A buyer variant's mail subject survives the fallback panel. LANG_JS (inlined in index.html, left
# untouched) rebuilds the panel's three links from the bare address every time it opens the panel,
# so this puts the subject back each time the panel gains the class "open". Only pages with a
# subject carry it (2026-09-27).
SUBJECT_JS = '''<script>
(function () {
  var panel = document.getElementById('mail-fallback');
  var subject = panel ? panel.getAttribute('data-subject') : '';
  if (!subject || !window.MutationObserver) { return; }
  var su = encodeURIComponent(subject);
  new MutationObserver(function () {
    if (!panel.classList.contains('open')) { return; }
    var addrEl = document.getElementById('mail-fallback-addr');
    var addr = (addrEl.textContent || '').trim();
    var to = encodeURIComponent(addr);
    addrEl.setAttribute('href', 'mailto:' + addr + '?subject=' + su);
    document.getElementById('mail-fallback-gmail').setAttribute('href', 'https://mail.google.com/mail/?view=cm&fs=1&to=' + to + '&su=' + su);
    document.getElementById('mail-fallback-outlook').setAttribute('href', 'https://outlook.live.com/mail/0/deeplink/compose?to=' + to + '&subject=' + su);
  }).observe(panel, { attributes: true, attributeFilter: ['class'] });
})();
</script>'''


def mail_ui(subject=''):
    """The mailto fallback panel (AGENTS.md content rule 8). With a subject (a buyer variant) the
    panel carries it as data-subject, its three links carry it, and SUBJECT_JS follows the panel.
    Without one it is the panel every page ships (MAIL_UI)."""
    q = quote(subject, safe='')
    data = f' data-subject="{H.escape(subject, quote=True)}"' if subject else ''
    addr_q = f'?subject={q}' if subject else ''
    gmail_q = f'&amp;su={q}' if subject else ''
    outlook_q = f'&amp;subject={q}' if subject else ''
    return f'''<div class="mail-fallback" id="mail-fallback" role="dialog" aria-modal="true" aria-labelledby="mail-fallback-title"{data}>
  <div class="card">
    <h3 id="mail-fallback-title" class="serif"><span data-l="en">Write to Stav</span><span data-l="he" dir="rtl">כתבו לסתיו</span></h3>
    <p><span data-l="en">This browser has no email app set up, so nothing opened. Copy the address, or open it in your webmail.</span><span data-l="he" dir="rtl">בדפדפן הזה לא מוגדרת תוכנת דואר, ולכן לא נפתח כלום. העתיקו את הכתובת, או פתחו אותה בדואר האינטרנטי שלכם.</span></p>
    <a class="addr" id="mail-fallback-addr" href="mailto:{EMAIL}{addr_q}">{EMAIL}</a>
    <div class="row">
      <button type="button" id="mail-fallback-copy"><span data-l="en">Copy</span><span data-l="he" dir="rtl">העתקה</span></button>
      <a class="solid" id="mail-fallback-gmail" href="https://mail.google.com/mail/?view=cm&amp;fs=1&amp;to={EMAIL}{gmail_q}" target="_blank" rel="noopener">Gmail</a>
      <a id="mail-fallback-outlook" href="https://outlook.live.com/mail/0/deeplink/compose?to={EMAIL}{outlook_q}" target="_blank" rel="noopener">Outlook</a>
    </div>
    <button type="button" class="close"><span data-l="en">Close</span><span data-l="he" dir="rtl">סגירה</span></button>
  </div>
</div>''' + ('\n' + SUBJECT_JS if subject else '')


MAIL_UI = mail_ui()


# Write to Stav goes to /contact/ (Ron, 2026-11-27: "Rather than a pop-up, let's create a Contact Us page."; the pop-up of
# 2026-10-06 is gone). Every data-write link is a plain link to WRITE_PATH; this script only records the click on the way:
# GA4 write_open with where the link sits (data-loc, else page) and the page path, sent as a beacon so it survives the page
# change, and that path in sessionStorage (tw_from) so the /contact/ form names the page the inquiry came from. It never
# stops the click. An Art Radar inquiry link (data-ask) also sends radar_inquiry and leaves its context
# (artist, post, slug, the prefilled message in both languages) in sessionStorage for the /contact/ form (form_js());
# any other Write to Stav click clears that, so an old inquiry never rides along.
WRITE_JS = '''<script>
(function () {
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('[data-write]') : null;
    if (!a) { return; }
    var ask = a.hasAttribute('data-ask');
    /* a modified click (a new tab or window) leaves this tab's state alone; write_open still records it */
    var plain = !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0);
    if (plain) { try {
      /* the page this Write to Stav sits on, for the /contact/ form's page field and subject (form_js(), tw_from) */
      if (location.pathname !== '/contact/' && location.pathname !== '/contact/he/') {
        window.sessionStorage.setItem('tw_from', JSON.stringify({ path: location.pathname, t: Date.now() }));
      }
      if (ask) {
        window.sessionStorage.setItem('theodoraAsk', JSON.stringify({ artist: a.getAttribute('data-artist') || '',
          post: a.getAttribute('data-post') || '', slug: a.getAttribute('data-post-slug') || '',
          msg_en: a.getAttribute('data-msg-en') || '', msg_he: a.getAttribute('data-msg-he') || '' }));
      } else { window.sessionStorage.removeItem('theodoraAsk'); }
    } catch (err) {} }
    if (typeof window.gtag !== 'function') { return; }
    var loc = a.getAttribute('data-loc') || 'page';
    window.gtag('event', 'write_open', { link_location: loc, page_path: location.pathname, transport_type: 'beacon' });
    if (ask) {
      window.gtag('event', 'radar_inquiry', { post_slug: a.getAttribute('data-post-slug') || '', link_location: loc, page_path: location.pathname, transport_type: 'beacon' });
    }
  }, true);
})();
</script>'''

# On /contact/ itself (2026-11-27) a Write to Stav click (the header's, the phone menu's) does not reload the page: it closes
# the phone menu and moves to the form, focusing its first field. Only build-site-pages.py's /contact/ carries it; WRITE_JS
# still records the click.
CONTACT_WRITE_JS = '''<script>
(function () {
  var f = document.querySelector('form.contact-form');
  if (!f) { return; }
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('[data-write]') : null;
    if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.pathname !== location.pathname) { return; }
    e.preventDefault();
    var mb = document.getElementById('menu-btn');
    if (document.body.classList.contains('menu-open')) { document.body.classList.remove('menu-open'); if (mb) { mb.setAttribute('aria-expanded', 'false'); } }
    var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var box = f.closest('.contact-box');
    var sent = box && box.classList.contains('sent');
    /* the form's top (its first question) lands under the fixed header: css/theme.css form.contact-form scroll-margin-top */
    (sent ? box : f).scrollIntoView({ block: sent ? 'center' : 'start', behavior: still ? 'auto' : 'smooth' });
    var first = sent ? box.querySelector('.ty-head') : f.querySelector('input:checked, input[name=name]');
    if (first) { try { first.focus({ preventScroll: true }); } catch (err) { first.focus(); } }
  });
})();
</script>'''

LANG_JS = '''<script>
(function () {
  var KEY = 'radarLang';

  function apply(lang) {
    document.body.classList.toggle('lang-en', lang === 'en');
    document.body.classList.toggle('lang-he', lang === 'he');
    document.documentElement.lang = lang;
    /* An image with a Hebrew alt (data-alt-he, site_chrome.img_alt) reads it while Hebrew is on;
       the English alt the markup carries is kept in data-alt-en and comes back with English. */
    document.querySelectorAll('img[data-alt-he]').forEach(function (im) {
      if (!im.hasAttribute('data-alt-en')) { im.setAttribute('data-alt-en', im.getAttribute('alt') || ''); }
      im.setAttribute('alt', im.getAttribute(lang === 'he' ? 'data-alt-he' : 'data-alt-en'));
    });
    document.querySelectorAll('.lang-switch [data-lang]').forEach(function (b) {
      var on = b.getAttribute('data-lang') === lang;
      b.classList.toggle('active', on);
      if (b.tagName === 'BUTTON') { b.setAttribute('aria-pressed', on ? 'true' : 'false'); }  /* not valid on a link */
    });
  }

  apply(document.body.classList.contains('lang-he') ? 'he' : 'en');

  /* the switch, plus a language link outside it (a Hebrew address's byline links the full English translation,
     2026-11-20): a click stores the language, and a link then follows its href */
  document.querySelectorAll('.lang-switch [data-lang], a[data-lang]').forEach(function (b) {
    b.addEventListener('click', function () {
      var lang = b.getAttribute('data-lang');
      try { localStorage.setItem(KEY, lang); } catch (e) {}
      if (b.tagName === 'A') { return; }  /* a link to the other address (2026-11-18): store the choice and follow it */
      apply(lang);
    });
  });

  /* A mailto: link does nothing at all in a browser with no mail handler registered,
     which is why the Write to Stav button felt dead. Keep the mailto (it is correct
     and works on phones and with a real mail client), and if the click was swallowed,
     offer the address, a copy button and webmail compose links instead. */
  var panel = document.getElementById('mail-fallback');
  if (!panel) { return; }
  var addrEl = document.getElementById('mail-fallback-addr');
  var gmail = document.getElementById('mail-fallback-gmail');
  var outlook = document.getElementById('mail-fallback-outlook');
  var copyBtn = document.getElementById('mail-fallback-copy');

  function closePanel() { panel.classList.remove('open'); }

  function openPanel(addr) {
    addrEl.textContent = addr;
    addrEl.setAttribute('href', 'mailto:' + addr);
    gmail.setAttribute('href', 'https://mail.google.com/mail/?view=cm&fs=1&to=' + encodeURIComponent(addr));
    outlook.setAttribute('href', 'https://outlook.live.com/mail/0/deeplink/compose?to=' + encodeURIComponent(addr));
    panel.classList.add('open');
  }

  panel.addEventListener('click', function (e) {
    if (e.target === panel || e.target.classList.contains('close') || (e.target.parentNode && e.target.parentNode.classList && e.target.parentNode.classList.contains('close'))) {
      closePanel();
    }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { closePanel(); }
  });
  copyBtn.addEventListener('click', function () {
    var addr = addrEl.textContent;
    var done = function () {
      var spans = copyBtn.querySelectorAll('span');
      var was = [];
      spans.forEach(function (s, i) { was[i] = s.textContent; });
      spans.forEach(function (s) { s.textContent = s.getAttribute('data-l') === 'he' ? '\\u05d4\\u05d5\\u05e2\\u05ea\\u05e7' : 'Copied'; });  /* Hebrew as escapes: an English page carries no Hebrew letter (2026-11-28) */
      setTimeout(function () { spans.forEach(function (s, i) { s.textContent = was[i]; }); }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(addr).then(done, function () {});
    } else {
      var t = document.createElement('textarea');
      t.value = addr; document.body.appendChild(t); t.select();
      try { document.execCommand('copy'); done(); } catch (e) {}
      document.body.removeChild(t);
    }
  });

  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href^="mailto:"]') : null;
    if (!a || a === addrEl) { return; }
    var addr = a.getAttribute('href').slice(7).split('?')[0];
    var handled = false;
    function mark() { handled = true; }
    window.addEventListener('blur', mark);
    document.addEventListener('visibilitychange', mark);
    setTimeout(function () {
      window.removeEventListener('blur', mark);
      document.removeEventListener('visibilitychange', mark);
      if (handled) { return; }
      openPanel(addr);
    }, 1000);
  });
})();
</script>'''

PAGE_JS = '''<script>
(function () {
  /* The frosted header (css/theme.css .nav.is-scrolled): transparent at the top of the page,
     the bar fades in once the page has scrolled past 24px. Checked at once, on load and on pageshow too, so a
     reload mid-page, a restored scroll position or an anchor link gets the bar without waiting for a scroll. */
  var nav = document.querySelector('.nav');
  if (nav) {
    var navQueued = false;
    var navUpdate = function () {
      navQueued = false;
      var y = window.pageYOffset || document.documentElement.scrollTop || 0;
      nav.classList.toggle('is-scrolled', y > 24);
    };
    var navQueue = function () { if (!navQueued) { navQueued = true; requestAnimationFrame(navUpdate); } };
    navUpdate();
    window.addEventListener('scroll', navQueue, { passive: true });
    window.addEventListener('load', navUpdate);
    window.addEventListener('pageshow', navUpdate);
    window.addEventListener('hashchange', navQueue);
  }
  var btn = document.getElementById('menu-btn');
  if (btn) {
    btn.addEventListener('click', function () {
      var open = document.body.classList.toggle('menu-open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.querySelectorAll('#links a').forEach(function (a) { a.addEventListener('click', function () { document.body.classList.remove('menu-open'); btn.setAttribute('aria-expanded', 'false'); }); });
  }
  /* The Guides item (site_chrome.guides_dd): from 901px up the panel opens on hover (with a short grace period, so
     the pointer can travel from the link to the panel), on keyboard focus of the link and on the toggle; Escape,
     a click outside or focus leaving it closes it. In the phone menu the toggle shows the six category names. */
  var dd = document.getElementById('nav-guides');
  if (dd) {
    var ddTop = dd.querySelector('.dd-top'), ddBtn = dd.querySelector('.dd-btn');
    var wide = window.matchMedia('(min-width: 901px)'), canHover = window.matchMedia('(hover: hover)');
    var ddTimer = null, ddPinned = false, ddHold = false;
    var ddSet = function (open) {
      clearTimeout(ddTimer);
      if (!open) { ddPinned = false; }
      dd.classList.toggle('open', open);
      ddBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (nav) { nav.classList.toggle('dd-open', open && wide.matches); }
    };
    var ddIsOpen = function () { return dd.classList.contains('open'); };
    dd.addEventListener('mouseenter', function () {
      if (wide.matches && canHover.matches) { clearTimeout(ddTimer); if (!ddIsOpen()) { ddSet(true); } }
    });
    dd.addEventListener('mouseleave', function () {
      if (wide.matches && canHover.matches && !ddPinned) { clearTimeout(ddTimer); ddTimer = setTimeout(function () { ddSet(false); }, 240); }
    });
    ddTop.addEventListener('focus', function () { if (wide.matches && !ddHold) { ddSet(true); } });
    ddBtn.addEventListener('click', function () {
      if (ddIsOpen() && !ddPinned && wide.matches && canHover.matches) { ddPinned = true; return; }
      var open = !ddIsOpen();
      ddSet(open);
      ddPinned = open;
    });
    dd.addEventListener('focusout', function (e) {
      if (!e.relatedTarget || !dd.contains(e.relatedTarget)) { ddHold = false; if (wide.matches) { ddSet(false); } }
    });
    dd.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && ddIsOpen()) {
        e.stopPropagation();
        ddSet(false);
        ddHold = true;
        if (dd.contains(document.activeElement)) { ddTop.focus(); }
      } else if (e.key === 'ArrowDown' && wide.matches && (e.target === ddTop || e.target === ddBtn)) {
        e.preventDefault();
        ddSet(true);
        var first = dd.querySelector('.dd-panel a');
        if (first) { first.focus(); }
      }
    });
    document.addEventListener('click', function (e) { if (ddIsOpen() && !dd.contains(e.target)) { ddSet(false); } });
    var ddReset = function () { ddSet(false); };
    if (wide.addEventListener) { wide.addEventListener('change', ddReset); } else if (wide.addListener) { wide.addListener(ddReset); }
  }
  var cols = document.querySelectorAll('.cols .col');
  cols.forEach(function (c) {
    c.addEventListener('mouseenter', function () { cols.forEach(function (o) { o.classList.toggle('open', o === c); }); });
    c.addEventListener('focusin', function () { cols.forEach(function (o) { o.classList.toggle('open', o === c); }); });
  });

  /* Scroll reveal. The observer is the primary path; the sweep below is the guarantee
     that nothing in view is ever left at opacity 0, whatever happens to the observer. */
  var pending = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
  var observerRan = false;
  function show(el) { el.classList.add('in'); }
  function inView(el) {
    var r = el.getBoundingClientRect();
    var vh = window.innerHeight || document.documentElement.clientHeight;
    return r.top < vh * 0.96 && r.bottom > 0;
  }
  function sweep() {
    pending = pending.filter(function (el) {
      if (el.classList.contains('in')) { return false; }
      if (inView(el)) { show(el); return false; }
      return true;
    });
    if (!pending.length) {
      window.removeEventListener('scroll', sweep);
      window.removeEventListener('resize', sweep);
    }
  }
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      observerRan = true;
      entries.forEach(function (en) { if (en.isIntersecting) { show(en.target); io.unobserve(en.target); } });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    pending.forEach(function (el) { io.observe(el); });
  } else {
    pending.forEach(show);
    pending = [];
  }
  setTimeout(sweep, 900);
  window.addEventListener('load', function () { setTimeout(sweep, 300); });
  setTimeout(function () {
    if (observerRan) { return; }
    sweep();
    window.addEventListener('scroll', sweep, { passive: true });
    window.addEventListener('resize', sweep);
  }, 1800);
})();
</script>'''


# A GA4 event for every tap on a tel: link (Ron's SEO brief, 2026-09-29, P0.3): click_phone with where the link
# sits (its data-loc: header, footer, cta) and the page path. It only calls the gtag() the standard snippet in
# <head> defines; the GA tag itself is untouched. The museum pages carry the same script (museum/tools/build_artist_pages.py).
# Since 2026-10-24 (wave 1, inbound) the same script sends click_email for every click on a mailto: link, the same
# shape: where the link sits (data-loc, else page) and the page path, never the address itself.
CALL_JS = '''<script>
document.addEventListener('click', function (e) {
  var a = e.target && e.target.closest ? e.target.closest('a[href^="tel:"]') : null;
  if (!a || typeof window.gtag !== 'function') { return; }
  window.gtag('event', 'click_phone', { link_location: a.getAttribute('data-loc') || 'page', page_path: location.pathname });
});
document.addEventListener('click', function (e) {
  var a = e.target && e.target.closest ? e.target.closest('a[href^="mailto:"]') : null;
  if (!a || typeof window.gtag !== 'function') { return; }
  window.gtag('event', 'click_email', { link_location: a.getAttribute('data-loc') || 'page', page_path: location.pathname });
});
</script>'''
PAGE_JS = PAGE_JS + '\n' + CALL_JS

# The buyer pages' line under the wordmark (nav(sub=...), Ron, 2026-09-29): hidden on the first fold, shown from
# the second room of the opening on, gone once the black intro block (#intro) enters the viewport. Scroll position
# only, so the static fallback (no WebGL, reduced motion) behaves the same. Absent element: nothing runs.
WM_SUB_JS = '''<script>
(function () {
  var sub = document.querySelector('.nav .wm-sub'), intro = document.getElementById('intro');
  if (!sub || !intro) { return; }
  var queued = false;
  function update() {
    queued = false;
    var vh = window.innerHeight;
    sub.classList.toggle('on', window.scrollY > vh * 0.6 && intro.getBoundingClientRect().top > vh * 0.85);
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(update); } }
  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', queue);
  window.addEventListener('load', update);
  update();
})();
</script>'''

# The same line on a growth page with a text hero (nav(sub=...) from the page JSON's nav_sub_en and nav_sub_he;
# /for-designers/, Ron, 2026-09-29): hidden on the first fold, shown once the page's h1 has scrolled fully out of
# view, and kept for the rest of the page (there is no black intro block here to hide it at).
WM_SUB_H1_JS = '''<script>
(function () {
  var sub = document.querySelector('.nav .wm-sub'), h1 = document.querySelector('.phead h1') || document.querySelector('h1');
  if (!sub || !h1) { return; }
  var queued = false;
  function update() {
    queued = false;
    sub.classList.toggle('on', h1.getBoundingClientRect().bottom < 0);
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(update); } }
  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', queue);
  window.addEventListener('load', update);
  update();
})();
</script>'''


def body_open(lang='en'):
    """English is set in the markup itself; LANG_BOOT only switches to a stored choice. lang="he" only on an Art Radar
    post's Hebrew address (2026-11-18)."""
    return f'<body class="lang-{lang}">\n\n' + LANG_BOOT + '\n\n'


def main(body):
    """The page's own content between the nav and the footer as the main landmark (site audit, 2026-11-15: Lighthouse
    found none on 18 of 21 pages). A plain <main>, display block, no class: the layout does not change."""
    return '\n<main>' + body + '</main>\n'


# Speculation rules on every page that ends with tail() (2026-11-26, hubs speed; the homepage has had its own since the
# same day, build-home.py SPECULATION_RULES): a same-origin page link is PREFETCHED (the document only, never
# prerendered, so none of its scripts run and no analytics hit is sent) once the visitor hovers it for a moment or
# starts to press it (eagerness moderate), so the next page opens at once. Left out: any address with a query string
# ("/*\\?(.+)": a non-empty search; "/*\\?*" would also match an empty one, so every link, measured in Chromium),
# /contact/ (the form's page), anything with a file extension (images, the film, PDFs, llms.txt), /cdn-cgi/, links
# with a download attribute, and every mailto, tel or external link, which "/*" never matches. Browsers without
# speculation rules ignore the tag; nothing on the page changes.
SPECULATION_RULES = ('<script type="speculationrules">'
                     '{"prefetch":[{"source":"document","eagerness":"moderate","where":{"and":['
                     '{"href_matches":"/*"},{"not":{"href_matches":"/*\\\\?(.+)"}},{"not":{"href_matches":"/contact/*"}},'
                     '{"not":{"href_matches":"/*.:ext"}},{"not":{"href_matches":"/cdn-cgi/*"}},'
                     '{"not":{"selector_matches":"[download]"}}]}}]}'
                     '</script>')


def write_tail():
    """WRITE_JS and form_js() (which binds every contact form on the page and records where the visit began, so it runs on
    every page, form or not), once per page: tail() and build-home.py carry it."""
    return WRITE_JS + ('\n' + form_js() if FORM_ENDPOINT else '')


def tail(home=False, scripts='', quiet=False):
    """scripts: extra script tags a page needs (BA_SCRIPT on the pages with a before/after figure); quiet: the footer
    without its closing block (/contact/, whose body is that block)."""
    extra = '\n' + scripts if scripts else ''
    return ('\n' + footer(home, quiet=quiet) + '\n\n' + MAIL_UI + '\n' + write_tail() + '\n' + LANG_JS + '\n' + PAGE_JS + extra
            + '\n' + SPECULATION_RULES + '\n\n</body>\n</html>\n')


def redirect_stub(target, title='THEODORA', noindex=True):
    """A page that moved: canonical and meta refresh to its new address, a location.replace
    for browsers (no history entry, fragments included), noindex. Used for the retired /2/
    tree and the old Squarespace path /questions/.
    noindex=False: a page merged into another (/designers/ into /for-designers/, Ron's SEO brief of 2026-09-29, P1.5;
    the old team pages /our-team/ and /our-team-1/ into /about/, 2026-09-29),
    where the instant refresh should read as a permanent redirect and pass the old page's signals on."""
    robots = '\n<meta name="robots" content="noindex">' if noindex else ''
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{H.escape(title)}</title>
<link rel="canonical" href="{target}">
<meta http-equiv="refresh" content="0; url={target}">{robots}
<script>location.replace({json.dumps(target)});</script>
</head>
<body>
<p>This page has moved. Continue to <a href="{target}">{target}</a>.</p>
</body>
</html>
'''


# ---------------------------------------------------------------- posts
PAIR_RE = re.compile(
    r'<script type="application/ld\+json">\s*(.*?)\s*</script>\s*'
    r'<article class="(post[^"]*)" id="([a-z0-9\-]+)">(.*?)</article>',
    re.S,
)


def read_posts(path=POSTS_FILE):
    """content/posts.html as text, and one dict per post, newest first (file order)."""
    src = open(path, encoding='utf-8', newline='').read()
    pairs = PAIR_RE.findall(src)
    if not pairs:
        raise SystemExit('No posts found in content/posts.html: check the JSON-LD <script> + <article class="post" id="slug"> structure.')
    posts = []
    for json_text, article_class, slug, inner in pairs:
        data = json.loads(json_text)

        def grab(rx):
            mm = re.search(rx, inner, flags=re.S)
            return strip_tags(mm.group(1)) if mm else ''
        date_en = grab(r'<div class="post-date" data-l="en">(.*?)</div>')
        date_he = grab(r'<div class="post-date" data-l="he"[^>]*>(.*?)</div>')
        title_en = title_he = ''
        for attrs, t in re.findall(r'<h2 class="post-title[^"]*"([^>]*)>(.*?)</h2>', inner, flags=re.S):
            tag = attrs + ' '
            if 'post-title-he' in tag or 'data-l="he"' in tag or 'dir="rtl"' in tag:
                title_he = title_he or strip_tags(t)
            else:
                title_en = title_en or strip_tags(t)
        m_en = re.search(r'<h2 class="post-title post-title-en"[^>]*>(.*?)</h2>', inner, flags=re.S)
        m_he = re.search(r'<h2 class="post-title post-title-he"[^>]*>(.*?)</h2>', inner, flags=re.S)
        if m_en:
            title_en = strip_tags(m_en.group(1))
        if m_he:
            title_he = strip_tags(m_he.group(1))
        en_body = re.search(r'<div class="post-body post-body-en"[^>]*>(.*?)$', inner, flags=re.S)
        he_body = re.search(r'<div class="post-body" lang="he"[^>]*>(.*?)<div class="post-body post-body-en"', inner, flags=re.S)
        p_en = re.search(r'<p[^>]*>(.*?)</p>', en_body.group(1), flags=re.S) if en_body else None
        p_he = re.search(r'<p[^>]*>(.*?)</p>', he_body.group(1), flags=re.S) if he_body else None
        he_paras = re.findall(r'<p(?:\s[^>]*)?>(.*?)</p>', he_body.group(1), flags=re.S) if he_body else []
        en_paras = re.findall(r'<p(?:\s[^>]*)?>(.*?)</p>', en_body.group(1), flags=re.S) if en_body else []
        img = re.search(r'<img[^>]+src="([^"]+)"', inner)
        img_src = img.group(1) if img else ''
        img_tag = re.search(r'<img[^>]*>', inner)
        img_alt_m = re.search(r'\balt="([^"]*)"', img_tag.group(0)) if img_tag else None
        img_alt_en = H.unescape(img_alt_m.group(1)) if img_alt_m else ''
        if img_src and not img_src.startswith('/'):
            img_src = '/' + img_src
        assert date_en and date_he and title_en and title_he, f'post {slug}: date or title twin missing'
        posts.append(dict(
            slug=slug, article_class=article_class, json_text=json_text, article_inner=inner,
            headline=data['headline'], description=data['description'],
            datePublished=data['datePublished'], dateModified=data.get('dateModified', data['datePublished']),
            date_en=date_en, date_he=date_he, title_en=title_en, title_he=title_he,
            teaser_en=first_sentence(p_en.group(1)) if p_en else '',
            teaser_he=first_sentence(p_he.group(1)) if p_he else '',
            he_paras=he_paras, en_paras=en_paras,
            img=img_src, img_alt=img_alt_en, img_social=social_img(img_src),
            og_image=(SITE + social_img(img_src)) if img_src else (SITE + '/og-image.jpg'),
        ))
    for p in posts:
        p['teaser_en'], p['teaser_he'] = card_teasers(p)
    return src, posts


# The card teaser rule (2026-11-19, Iris on PR #56): a card's line under the title is the first sentence of the post's
# first paragraph, unless that line is thin: under TEASER_MIN characters once emoji are stripped, a greeting, or the
# credit line ("From a post by ..."). Then English shows the post's search snippet (posts.<slug>.meta_description in
# content/radar.json when set, else the JSON-LD description the page already uses as its meta), and Hebrew the first
# sentence of the first Hebrew paragraph that passes. Both are Stav's own words or the post's existing snippet; her post
# text is never changed, only which of her lines the card quotes. Every card on the site, the homepage included.
# A line that names Stav's full name (Kimhi, קמחי) also fails (Theo on site rule W8, 2026-11-19): the next passing
# line is used, in English the snippet and then the first sentence of each English paragraph in turn.
TEASER_MIN = 40
GREETING_EN = re.compile(r'^(?:hi|hello|hey|welcome)\b|^from a post by\b', re.I)
GREETING_HE = re.compile(r'^(?:היי|הי|שלום)(?![֐-׿])|^מתוך פוסט')
FULL_NAME = re.compile(r'kimhi|קמחי', re.I)


def strip_emoji(s):
    """s without emoji, variation selectors or joiners, trimmed."""
    return ''.join(c for c in s if unicodedata.category(c) != 'So' and c not in '️︎‍').strip()


def teaser_ok(s, lang):
    """Does s pass the card teaser rule above, in 'en' or 'he'?"""
    t = strip_emoji(s)
    return (len(t) >= TEASER_MIN and not (GREETING_EN if lang == 'en' else GREETING_HE).match(t)
            and not FULL_NAME.search(t))


def card_teasers(p):
    """(English, Hebrew) card teaser for a post under the rule above."""
    en, he = p['teaser_en'], p['teaser_he']
    if not teaser_ok(en, 'en'):
        snippet = read_radar_meta()['posts'].get(p['slug'], {}).get('meta_description') or p['description']
        en = next((c for c in [snippet] + [first_sentence(x) for x in p['en_paras']] if teaser_ok(c, 'en')), snippet)
    if not teaser_ok(he, 'he'):
        he = next((c for c in (first_sentence(x) for x in p['he_paras']) if teaser_ok(c, 'he')), he)
    return en, he


def card_ok(post):
    """May a post fill a card slot outside /radar/ (2026-11-19)? Only with a card image of its own, and not when
    content/radar.json sets posts.<slug>.card to false (a flyer, not an artwork). /radar/ itself lists every post."""
    return bool(post['img']) and read_radar_meta()['posts'].get(post['slug'], {}).get('card', True) is not False


RADAR_FILE = os.path.join(ROOT, 'content', 'radar.json')
_radar_meta = None


def read_radar_meta():
    """content/radar.json, the Art Radar sidecar (2026-11-18): topics (each a list of post slugs), no_topic (posts that
    belong to none), posts.<slug> (optional seo_title, the <title> before " · THEODORA") and hubs. Read once per build
    by build-post-pages.py and build-site-pages.py."""
    global _radar_meta
    if _radar_meta is None:
        d = json.load(open(RADAR_FILE, encoding='utf-8'))
        for k, v in (('topics', []), ('no_topic', []), ('posts', {}), ('hubs', {})):
            d.setdefault(k, v)
        _radar_meta = d
    return _radar_meta


def post_topics(slug):
    """The topics (dicts from content/radar.json) a post belongs to, in file order."""
    return [t for t in read_radar_meta()['topics'] if slug in t['posts']]


def post_body(inner, lang):
    """The inner HTML of a post's English ('en') or Hebrew ('he') body block, or ''."""
    rx = (r'<div class="post-body post-body-en"[^>]*>(.*)$' if lang == 'en'
          else r'<div class="post-body" lang="he"[^>]*>(.*?)<div class="post-body post-body-en"')
    m = re.search(rx, inner, flags=re.S)
    return m.group(1) if m else ''


INTERNAL_HREF = re.compile(r'<a\b[^>]*\bhref="(/[^"#?]*)')
POST_OWN_PATHS = ('/radar/', '/images/', '/videos/')


def bridge_target(post):
    """The site page a post points readers to: posts.<slug>.bridge.target in content/radar.json when the key is there
    (None when it is null), else the first internal link in the English body that is not to /radar/, /images/ or
    /videos/ (the closing lines added on 2026-11-01), else None."""
    meta = read_radar_meta()['posts'].get(post['slug'], {})
    if 'bridge' in meta:
        return (meta['bridge'] or {}).get('target')
    for href in INTERNAL_HREF.findall(post_body(post['article_inner'], 'en')):
        if not href.startswith(POST_OWN_PATHS):
            return href
    return None


def month_labels(post):
    m = re.match(r'([A-Za-z]+) \d+, (\d{4})', post['date_en'])
    en = f'{m.group(1)} {m.group(2)}' if m else post['date_en']
    mh = re.match(r'\d+ ב(.+)$', post['date_he'])
    he = mh.group(1) if mh else post['date_he']
    return en, he


def keep_maqaf_words(s):
    """A card title's Hebrew, with every word that holds a maqaf (U+05BE, the Hebrew hyphen) wrapped in a
    <span class="nw"> that the stylesheet keeps on one line (2026-11-28): a browser may break a line after a maqaf, which
    split a name across two lines once the titles were balanced. Markup only, at render time: the title's characters stay
    exactly as written, nothing is added, and content/ is not touched."""
    return re.sub(r'\S*־\S*', lambda m: f'<span class="nw">{m.group(0)}</span>', s)


def keep_hyphen_words(s):
    """The English twin of keep_maqaf_words (2026-11-28): a card title's English, with every hyphenated word (letters,
    a hyphen, letters, as in Jean-Michel) wrapped in the same <span class="nw">, so a narrow screen never breaks the name
    after its hyphen. Markup only, at render time: the title's characters stay exactly as written, nothing is added
    (no non-breaking hyphen), and content/ is not touched."""
    return re.sub(r'[A-Za-z]+(?:-[A-Za-z]+)+', lambda m: f'<span class="nw">{m.group(0)}</span>', s)


def timeline(posts, with_months, dims=False, alts=False, he_slugs=()):
    """The posts as timeline entries (the homepage, /radar/, and the More list on a post). dims=True (the guide
    pages' From Art Radar block, 2026-09-30 SEO fixes; since 2026-11-26 every caller but the homepage: /radar/, the
    topic hub, the More list on a post and every article page's From Art Radar) gives each thumbnail its file's
    width and height. alts=True
    (the From Art Radar block on /guide/ and /advisory/ pages, Ron 2026-09-30) gives each thumbnail the alt text of
    the post's own image in content/posts.html instead of alt=""."""
    out = []
    last = None
    for p in posts:
        mon = month_labels(p)
        if with_months and mon != last:
            out.append(f'<div class="month"><p class="eyebrow">{T(mon[0], mon[1])}</p></div>')
            last = mon
        d = file_dims(p['img']) if (dims and p['img']) else None
        wh = f' width="{d[0]}" height="{d[1]}"' if d else ''
        alt = img_alt(p.get('img_alt', '')) if alts else 'alt=""'
        # a post with no image of its own gets no thumbnail box at all (2026-11-19): an empty box reads as a failed image
        th = f'<div class="th"><img src="{p["img"]}" {alt}{wh} loading="lazy"></div>' if p['img'] else ''
        teaser = f'<p class="teaser">{T(H.escape(p["teaser_en"]), H.escape(p["teaser_he"]))}</p>' if p['teaser_en'] else ''
        out.append(f'''
      <a class="entry reveal" href="/radar/{p['slug']}/{'he/' if p['slug'] in he_slugs else ''}">
        <div class="date">{T(p['date_en'], p['date_he'])}</div>
        <div><h3 class="serif">{T(keep_hyphen_words(H.escape(p['title_en'])), keep_maqaf_words(H.escape(p['title_he'])))}</h3>{teaser}</div>
        {th}
      </a>''')
    return ''.join(out)


def focus_style(hero):
    """The optional `focus` of a project's hero_image ("95% 50%", an object-position, 2026-10-06): the point of the
    photo the full-bleed hero and the card keep in frame when a tall phone screen crops a wide photo. Absent, centered."""
    f = (hero or {}).get('focus')
    if not f:
        return ''
    if not re.fullmatch(r'(?:100|\d{1,2})% (?:100|\d{1,2})%', f):
        raise SystemExit(f'hero_image focus {f!r}: want "X% Y%"')
    return f' style="object-position: {f}"'


def project_card(p, dims=True):
    """One project card, the same markup on the homepage, the hubs and the project pages.
    A project with no clean photograph of its own (2026-09-28: the Gemini-marked photos were removed)
    gets a quiet typographic panel with its place name, never a photo borrowed from another project.
    The card's line is dek_en/dek_he when the page has one (2026-10-06, so the card can match its photo), else the
    lead's first sentence. dims (the hubs and the project pages, 2026-11-26; the homepage too since 2026-11-28): the
    photo's own width and height. The card's CSS (.card .ph img, 100% by 100%, object-fit cover) sizes the photo, so
    the attributes only reserve its shape and the layout does not change."""
    hero = p.get('hero_image')
    if hero:
        wh = dims_attr(hero['src']) if dims else ''
        # a proposal render (the two Closter pages, rule 10 amendment of 2026-11-28) carries the Proposal chip on its card,
        # as the before/after cards do (ba_card in build-site-pages.py), so it never reads as a project photograph
        chip = f'<span class="ba-chip">{T("Proposal", "הצעה")}</span>' if hero.get('proposal') else ''
        ph = f'<div class="ph"><img src="{hero["src"]}" {img_alt(hero.get("alt_en", ""), hero.get("alt_he", ""))}{wh}{focus_style(hero)} loading="lazy">{chip}</div>'
    else:
        # 2026-11-29 (Iris, PR #120): the panel shows tile_en/tile_he when the page has them (the two Closter pages, whose
        # titles already open with the place: the tile carries the title's other half), else the place name.
        tile_en, tile_he = p.get('tile_en') or p['place_en'], p.get('tile_he') or p.get('place_he', '')
        ph = f'<div class="ph type" aria-hidden="true">{T(H.escape(tile_en), H.escape(tile_he), cls="serif")}</div>'
    return f'''
      <a class="card reveal" href="/{p['path'].strip('/')}/">
        {ph}
        <h3 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h3>
        <p class="muted">{T(H.escape(p.get('dek_en') or first_sentence(p['lead_en'])), H.escape(p.get('dek_he') or first_sentence(p.get('lead_he', ''))))}</p>
      </a>'''


# ---------------------------------------------------------------- before and after
# The proposal spaces (2026-09-28): AI-rendered spaces with real catalog artworks composited onto the wall,
# pixel-aligned pairs in images/spaces/<key>_{before,after}.webp (1800 px, plus a 1000 px twin) described in
# content/spaces.json. Every one is labeled a proposal. With JavaScript, js/before-after.js brushes the after over
# the before by itself once a quarter of the figure is on screen (about 2.2 seconds, once; no pin and no scroll
# length since 2026-11-26), then adds a handle for comparing by hand (made by the script, so the page's text and lastmod do not change; css/theme.css, .ba); with reduced motion the
# after shows at once with the handle. Without JavaScript the same markup is a still pair, side by side on a wide
# screen and stacked on a phone.
BA_SCRIPT = '<script src="/js/before-after.js?v=20261126" defer></script>'
BA_LABEL = ('Proposal · how THEODORA would dress this space', 'הצעה · כך THEODORA הייתה מלבישה את החלל הזה')
BA_BEFORE_ALT = ('The same space before the proposal, its wall still bare.', 'אותו חלל לפני ההצעה, הקיר עדיין ריק.')  # fallback only: ba_before_alt()
BA_SIZES = '(max-width: 767px) 100vw, min(1100px, 92vw)'
_spaces = None


def spaces():
    global _spaces
    if _spaces is None:
        _spaces = json.load(open(SPACES_FILE, encoding='utf-8'))['spaces']
    return _spaces


def ba_before_alt(key):
    """The before image's alt twin (en, he): the pair's own before_alt_en and before_alt_he in content/spaces.json
    (2026-10-06: each before says what space it is and one detail of it), else the shared BA_BEFORE_ALT."""
    s = spaces()[key]
    if s.get('before_alt_en'):  # English only since 2026-11-29: the Hebrew twin is optional
        return s['before_alt_en'], s.get('before_alt_he', '')
    return BA_BEFORE_ALT


def space_src(key, side):
    return f'/images/spaces/{key}_{side}.webp'


def space_hi(key):
    """Both images of the pair have a 2400 px twin, images/spaces/<key>_<side>-2400.webp (2026-10-06): only then does
    the srcset offer 2400w, so the before and the after always come from the same size."""
    return all(os.path.isfile(rel('images', 'spaces', f'{key}_{s}-2400.webp')) for s in ('before', 'after'))


def space_srcset(key, side):
    hi = f', /images/spaces/{key}_{side}-2400.webp 2400w' if space_hi(key) else ''
    return f'/images/spaces/{key}_{side}-1000.webp 1000w, /images/spaces/{key}_{side}.webp 1800w{hi}'


def space_og(key):
    return f'/images/spaces/{key}_og.jpg'


def ba_preload(key):
    """The first pair's before, fetched early: it is the hero the reader sees first."""
    return (f'<link rel="preload" as="image" href="{space_src(key, "before")}" imagesrcset="{space_srcset(key, "before")}" '
            f'imagesizes="{BA_SIZES}" type="image/webp" fetchpriority="high">\n')


def before_after(key, first=False):
    """One before/after figure. first: the page's hero (the before loads eagerly, high priority)."""
    s = spaces()[key]
    w, h = s['w'], s['h']
    eager = 'loading="eager" fetchpriority="high"' if first else 'loading="lazy"'
    # the hero's after photo sits above the fold under the wipe: fetched at once but behind the before photo (2026-11-28)
    after_load = 'loading="eager" fetchpriority="low"' if first else 'loading="lazy"'
    # data-art: the artwork's left and right edges and the focal point, as fractions of the image width, and the
    # image size: the brush crosses only the wall around the artwork, the one place the two images differ
    art = f"{s['art_x'][0]} {s['art_x'][1]} {s['fx']} {w} {h}"
    # ai_en/ai_he (2026-10-10): a pair whose images were made or edited end to end by AI (the restaurant guide) says
    # so after its caption, on top of the proposal label every pair carries
    cap_en = s['cap_en'] + (' ' + s['ai_en'] if s.get('ai_en') else '')
    cap_he = s.get('cap_he', '') + (' ' + s['ai_he'] if s.get('ai_he') else '')
    return f'''<figure class="ba" data-art="{art}" style="--fx:{s['fx'] * 100:.1f}%;--fy:{s['fy'] * 100:.1f}%;--ar:{w}/{h}">
    <div class="ba-pin">
      <div class="ba-stage">
        <div class="ba-pane ba-before">
          <img src="{space_src(key, 'before')}" srcset="{space_srcset(key, 'before')}" sizes="{BA_SIZES}" width="{w}" height="{h}" {img_alt(*ba_before_alt(key))} {eager} decoding="async">
          <span class="ba-chip">{T('Before', 'לפני')}</span>
        </div>
        <div class="ba-pane ba-after">
          <div class="ba-wipe"><img src="{space_src(key, 'after')}" srcset="{space_srcset(key, 'after')}" sizes="{BA_SIZES}" width="{w}" height="{h}" {img_alt(s['alt_en'], s.get('alt_he', ''))} {after_load} decoding="async"></div>
          <span class="ba-chip">{T('After', 'אחרי')}</span>
        </div>
      </div>
      <figcaption><span class="ba-label">{T(*BA_LABEL)}</span> {T(H.escape(cap_en), H.escape(cap_he))}</figcaption>
    </div>
  </figure>'''


# ---------------------------------------------------------------- the guides (Fable's design spec, 2026-09-29)
# One card component, three placements: a buyer variant's #guides strip (build-home.py, the variant's `guides`), a
# content page's #guides strip (build-site-pages.py, the page's `guides`) and the /advisory/ hub's guides group, plus
# Read next on a guide. Styles: css/theme.css Part 5 (.gcards, .gcard). A card takes the guide's title, its dek
# (dek_en/dek_he, else the lead's first sentence) and its hero diagram (hero_image, an SVG) as the thumbnail. A guide
# whose hero is a before/after proposal (the ten questions guide) shows the after image instead, marked Proposal
# (content rule 10), in a photo plate (.th.ph-photo).
GUIDE_PATH = re.compile(r'^guide/[a-z0-9]+(?:-[a-z0-9]+)*$')
GUIDES_MAX = 6
GUIDES_ALL = ('All guides', 'כל המדריכים')
GUIDES_INDEX = '/guide/'  # the guides index (build-site-pages.py, GUIDE_INDEX, 2026-10-01): every "All guides" arrow goes there

# The six guide categories (2026-10-01): one list decides which category a guide is in and its place there, for the
# nav's Guides panel, the phone menu and the groups on /guide/ (build-site-pages.py). Each entry: the anchor on
# /guide/ (/guide/#<key>), the name twin, the panel column (1 to 3, top to bottom inside it) and the guide slugs in
# display order. A new guide goes into exactly one tuple: the build stops on a guide in none, in two, or a slug with
# no guide page. A guide shows as its crumb_en/crumb_he (its short name), else its title.
GUIDE_BUCKETS = [
    ('home', ('For the home', 'לבית'), 1,
     ('how-to-choose-art-for-your-home', 'living-room-art', 'dining-room-art', 'art-above-bed', 'art-above-couch',
      'entryway-art', 'gallery-wall-ideas', 'large-wall-art-ideas', 'art-for-a-small-apartment', 'art-for-home-staging')),
    ('offices', ('Offices and practices', 'משרדים ומרפאות'), 2,
     ('office-wall-art', 'buy-lease-or-commission-office-art', 'law-office-art', 'financial-advisor-office-art',
      'medical-office-wall-art', 'dental-office-decor')),
    ('hospitality', ('Hospitality', 'מלונות ומסעדות'), 3,
     ('hotel-artwork', 'restaurant-wall-decor')),
    ('designers', ('For designers and builders', 'למעצבים ולקבלנים'), 3,
     ('art-sourcing-for-interior-designers', 'planning-art-in-construction-drawings')),
    ('advisory', ('How advisory works', 'איך עובד ייעוץ אמנות'), 2,
     ('art-advisor-vs-art-consultant', 'ten-questions-before-you-buy-your-first-serious-artwork')),
    ('hanging', ('Hanging, lighting and care', 'תלייה, תאורה וטיפול'), 3,
     ('how-to-hang-pictures', 'art-lighting', 'how-to-light-art')),
]
GUIDES_PANEL_LINE = ('Guides to choosing and placing art', 'מדריכים לבחירת אמנות ולמיקומה')  # the /guide/ h1
_guide_pages = None


def guide_pages():
    """{slug: page JSON} for every content/pages guide (section guide), read once."""
    global _guide_pages
    if _guide_pages is None:
        _guide_pages = {}
        folder = rel('content', 'pages')
        for name in sorted(os.listdir(folder)):
            if name.endswith('.json'):
                with open(os.path.join(folder, name), encoding='utf-8') as f:
                    d = json.load(f)
                if isinstance(d, dict) and d.get('section') == 'guide' and isinstance(d.get('path'), str):
                    _guide_pages[d['path'].strip('/').split('/')[-1]] = d
    return _guide_pages


def guide_buckets_check(slugs):
    """Stop the build unless every guide slug sits in exactly one GUIDE_BUCKETS entry and every listed slug is a guide."""
    named = [s for _, _, _, ss in GUIDE_BUCKETS for s in ss]
    twice = sorted({s for s in named if named.count(s) > 1})
    unknown = [s for s in named if s not in slugs]
    missing = sorted(s for s in slugs if s not in named)
    if twice or unknown or missing:
        raise SystemExit(f'GUIDE_BUCKETS (site_chrome.py) out of step with content/pages: in two categories {twice}, '
                         f'not a guide page {unknown}, in no category {missing}')


def guide_menu():
    """[(key, (name_en, name_he), column, [(href, short_en, short_he)])] for the nav's Guides panel and phone menu."""
    gp = guide_pages()
    guide_buckets_check(set(gp))
    return [(k, names, col, [('/' + gp[s]['path'].strip('/') + '/', gp[s].get('crumb_en') or gp[s]['title_en'],
                              gp[s].get('crumb_he') or gp[s].get('title_he', '')) for s in ss])
            for k, names, col, ss in GUIDE_BUCKETS]


def guides_dd(href):
    """The nav's Guides item (2026-10-01): the link to /guide/, a small toggle, the desktop panel (the six categories in
    one three by two grid, each its name only, linked to its group on /guide/, since 2026-11-28 without the list of its guides,
    and All guides at the foot) and the phone menu's list of the six category names, each to its group on /guide/. PAGE_JS opens it on hover, on focus of the link and on the toggle,
    and Escape closes it; css/theme.css shows the panel from 901px up and the list in the phone menu."""
    # Since 2026-11-28 (Iris, PR #120) the six groups sit straight in one 3 by 2 grid, in GUIDE_BUCKETS order (the
    # phone menu's order), so the panel reads as two even rows instead of three uneven columns; the column field is unused.
    panel = subs = ''
    for key, names, col, guides in guide_menu():  # guide_menu() still checks every guide sits in one category
        panel += f'<div class="dd-group"><a class="dd-h" href="{GUIDES_INDEX}#{key}">{T(*names)}</a></div>'
        subs += f'<a href="{GUIDES_INDEX}#{key}">{T(*names)}</a>'
    return (f'<div class="nav-dd" id="nav-guides"><a class="dd-top" href="{href}">{T("Guides", "מדריכים")}</a>'
            f'<button type="button" class="dd-btn" aria-expanded="false" aria-controls="guides-panel guides-sub">'
            f'<span class="vh">{T("Guide categories", "קטגוריות המדריכים")}</span></button>'
            f'<div class="dd-panel" id="guides-panel"><div class="dd-inner">'
            f'<p class="dd-line serif">{T(*GUIDES_PANEL_LINE)}</p><div class="dd-cols">{panel}</div>'
            f'<div class="dd-foot"><a class="arrow" href="{GUIDES_INDEX}"><span class="ln"></span>{T(*GUIDES_ALL)}</a></div>'
            f'</div></div><div class="dd-sub" id="guides-sub">{subs}</div></div>')


def svg_dims(src):
    """(width, height) from an SVG file's own root attributes, or None (not an SVG, missing, or no size)."""
    path = rel(src.lstrip('/'))
    if not src.lower().endswith('.svg') or not os.path.exists(path):
        return None
    m = re.search(r'<svg\b[^>]*>', open(path, encoding='utf-8').read(8000))
    w = m and re.search(r'\swidth="(\d+(?:\.\d+)?)"', m.group(0))
    h = m and re.search(r'\sheight="(\d+(?:\.\d+)?)"', m.group(0))
    return (round(float(w.group(1))), round(float(h.group(1)))) if w and h else None


def raster_dims(src):
    """(width, height) of a JPEG or PNG in the repo, read from its header (no Pillow), or None."""
    path = rel(src.lstrip('/'))
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as fh:
        data = fh.read(256 * 1024)
    if data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) >= 24:
        return int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')
    if data[:2] != b'\xff\xd8':
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
            i += 1 if marker == 0xFF else 2
            continue
        seg = int.from_bytes(data[i + 2:i + 4], 'big')
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return int.from_bytes(data[i + 7:i + 9], 'big'), int.from_bytes(data[i + 5:i + 7], 'big')
        i += 2 + seg
    return None


def webp_dims(src):
    """(width, height) of a WebP in the repo, read from its RIFF header (VP8, VP8L or VP8X; no Pillow), or None."""
    path = rel(src.lstrip('/'))
    if not src.lower().endswith('.webp') or not os.path.exists(path):
        return None
    with open(path, 'rb') as fh:
        d = fh.read(40)
    if d[:4] != b'RIFF' or d[8:12] != b'WEBP':
        return None
    kind = d[12:16]
    if kind == b'VP8X':
        return 1 + int.from_bytes(d[24:27], 'little'), 1 + int.from_bytes(d[27:30], 'little')
    if kind == b'VP8L' and d[20] == 0x2F:
        b = int.from_bytes(d[21:25], 'little')
        return 1 + (b & 0x3FFF), 1 + ((b >> 14) & 0x3FFF)
    if kind == b'VP8 ' and d[23:26] == b'\x9d\x01\x2a':
        return int.from_bytes(d[26:28], 'little') & 0x3FFF, int.from_bytes(d[28:30], 'little') & 0x3FFF
    return None


def social_img(src):
    """The link-preview and schema image for a post photo (2026-11-28, Track 3): the Art Radar photos are served as WebP
    since then, and their original JPEG or PNG stays in place under the same name, so og:image, twitter:image and the
    JSON-LD image keep naming that original (WhatsApp and other previews read it everywhere). Any other src is returned
    as it is."""
    if not src or not src.lower().endswith('.webp'):
        return src
    stem = src[:-5]
    for ext in ('.jpg', '.jpeg', '.png'):
        if os.path.isfile(rel((stem + ext).lstrip('/'))):
            return stem + ext
    return src


def file_dims(src):
    """(width, height) of an image file in the repo (JPEG, PNG, WebP or SVG), read from its header, or None."""
    return raster_dims(src) or webp_dims(src) or svg_dims(src)


def need_dims(src):
    """file_dims(src), and the build stops when the size cannot be read (2026-11-26, hubs speed: every hero and card
    image carries its file's own width and height, so the box is reserved before the bytes arrive)."""
    d = file_dims(src)
    if not d:
        raise SystemExit(f'{src}: cannot read the image size (missing file or unknown format)')
    return d


def dims_attr(src):
    w, h = need_dims(src)
    return f' width="{w}" height="{h}"'


def img_preload(src, srcset=None, sizes=None):
    """The page's first image, fetched from <head> at high priority (2026-11-26, hubs speed): the same URL, and with
    a srcset the same candidates and sizes as the <img>, so the browser picks the same file and fetches it once."""
    ss = f' imagesrcset="{H.escape(srcset, quote=True)}" imagesizes="{H.escape(sizes, quote=True)}"' if srcset else ''
    return f'<link rel="preload" as="image" href="{H.escape(src, quote=True)}"{ss} fetchpriority="high">\n'


def image_dims(img):
    """A hero_image's width and height: its own w and h, else the SVG's (read once at build time), else None."""
    if img.get('w') and img.get('h'):
        return img['w'], img['h']
    return svg_dims(img['src'])


def guide_cardable(g):
    return bool(g.get('hero_image') or g.get('before_after'))


def guide_card(g, described=False):
    """One guide as a card: one <a>, a thumbnail, the title and one line. The thumbnail is decorative (alt="", the
    title says what it is) unless described=True (the cards on /guide/ and /advisory/ pages, Ron 2026-09-30): then it
    carries the guide's hero alt twin, or the after image's twin from content/spaces.json."""
    hi = g.get('hero_image')
    if hi:
        d = image_dims(hi)
        dims = f' width="{d[0]}" height="{d[1]}"' if d else ''
        alt = img_alt(hi.get('alt_en', ''), hi.get('alt_he', '')) if described else 'alt=""'
        th = f'<span class="th"><img src="{hi["src"]}" {alt}{dims} loading="lazy" decoding="async"></span>'
    elif g.get('before_after'):
        k = g['before_after']
        s = spaces()[k]
        alt = img_alt(s.get('alt_en', ''), s.get('alt_he', '')) if described else 'alt=""'
        th = (f'<span class="th ph-photo"><img src="/images/spaces/{k}_after-1000.webp" {alt} width="1000" height="{round(1000 * s["h"] / s["w"])}" '
              f'loading="lazy" decoding="async"><span class="ba-chip">{T("Proposal", "הצעה")}</span></span>')
    else:
        raise SystemExit(f'{g["path"]}: a guide card needs the guide\'s hero_image (its diagram) or a before_after')
    dek_en = g.get('dek_en') or first_sentence(g['lead_en'])
    dek_he = g.get('dek_he') or first_sentence(g.get('lead_he', ''))
    return f'''
    <a class="gcard reveal" href="/{g['path'].strip('/')}/">
      {th}
      <h3 class="serif">{T(H.escape(g['title_en']), H.escape(g.get('title_he', '')))}</h3>
      <p>{T(H.escape(dek_en), H.escape(dek_he))}</p>
    </a>'''


def gcards(guides, described=False):
    """The card grid: two columns of two for exactly four cards, three columns otherwise."""
    return f'<div class="gcards{" n4" if len(guides) == 4 else ""}">{"".join(guide_card(g, described) for g in guides)}\n  </div>'


def guides_section(guides, h2, sub=None, arrow=False, tight=False, described=False):
    """A #guides strip: eyebrow Guides, the h2, an optional one line sub, the "All guides" arrow to the guides index
    (/guide/, since 2026-10-01), then the cards. '' without a guide."""
    if not guides:
        return ''
    sub_html = f'<p class="muted" style="font-size: 17px; max-width: 760px;">{T(*sub)}</p>' if sub else ''
    arrow_html = f'\n    <a class="arrow" href="{GUIDES_INDEX}"><span class="ln"></span>{T(*GUIDES_ALL)}</a>' if arrow else ''
    return f'''

<section class="section wrap{' tight' if tight else ''}" id="guides">
  <div class="head reveal">
    <div class="lead"><p class="eyebrow">{T('Guides', 'מדריכים')}</p><h2 class="serif">{T(*h2)}</h2>{sub_html}</div>{arrow_html}
  </div>
  {gcards(guides, described)}
</section>'''


def pick_guides(paths, pages, built):
    """The guide pages a `guides` field names, in its order: pages {path: page}; a path that is not a guide page, or
    whose page is not built (built(page) is False), is skipped, like the Read next links skip unbuilt pages."""
    out = []
    for x in paths or []:
        g = pages.get(x.strip('/'))
        if g and g.get('section') == 'guide' and guide_cardable(g) and built(g):
            out.append(g)
    return out[:GUIDES_MAX]


def hub_guides(pages):
    """The guides the /advisory/ hub shows in its guides group: every guide with a hero diagram (hero_image). A guide
    whose hero is a before/after (the ten questions guide) stays among the advisory cards (design spec, section 4)."""
    return [p for p in pages if p.get('section') == 'guide' and p.get('hero_image')]


# ---------------------------------------------------------------- the dash sanitizer
# No em dash (U+2014) and no en dash (U+2013) in anything a page says: visible text, titles, meta content, alt and
# aria-label text, JSON-LD strings, and the entity spellings of both (Ron's SEO brief, 2026-09-29, P0.2). One step
# every generator runs: write() below (build-site-pages.py, build-post-pages.py, build-home.py) and
# museum/tools/build_artist_pages.py. href, src and srcset values are never touched. The rules, in order:
#   1. a number range ("1571-1610" written with a dash, "27 BCE-130 CE", "19th-16th", "April 10-May 11") reads "to"
#   2. a spaced dash used as a break becomes a comma
#   3. an unspaced en dash joining two words (Wikipedia's "Greek-English Lexicon") becomes a hyphen
#   4. any other dash becomes a comma; doubled commas and commas before a stop are cleaned up
# Where a replacement reads badly, fix the source (the Art Radar posts in content/posts.html are fixed by hand).
DASH_ENTITY = re.compile(r'&(?:(m)dash|ndash|#(8212)|#8211|#x(2014)|#x2013);', re.I)
DASH_ANY = re.compile(r'[\u2013\u2014]|&(?:mdash|ndash|#8212|#8211|#x2014|#x2013);', re.I)
_MONTHS = ('January|February|March|April|May|June|July|August|September|October|November|December|'
           'Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec')
_RANGE = re.compile(r'(\d(?:st|nd|rd|th|s)?(?:\s?(?:BCE|BC|CE|AD)\b)?)\s*[\u2013\u2014]\s*(?=\d|c\.\s?\d|(?:' + _MONTHS + r')\b)')
_BREAK = re.compile(r'\s+[\u2013\u2014]\s+')
_JOIN = re.compile(r'(?<=[^\W\d_])\u2013(?=[^\W\d_])')
_REST = re.compile(r'\s*[\u2013\u2014]\s*')
COPY_ATTRS = re.compile(r'(\s(?:title|content|alt|data-alt-he|aria-label|placeholder|label)=")([^"]*)(")')
_TOKENS = re.compile(r'(<script\b[^>]*>.*?</script\s*>|<style\b.*?</style\s*>|<!--.*?-->|<[^>]+>)', re.S | re.I)
_JSON_STR = re.compile(r'"(?:[^"\\]|\\.)*"')
_URLISH = re.compile(r'^(?:https?:|mailto:|tel:|/|#)')


def undash(s, trailing=False):
    """One piece of copy without em or en dashes. trailing: a JSON-LD string may end on a dash (a cut
    description); drop it there instead of leaving a comma."""
    if not s or not DASH_ANY.search(s):
        return s
    s = DASH_ENTITY.sub(lambda m: '\u2014' if (m.group(1) or m.group(2) or m.group(3)) else '\u2013', s)
    if trailing:
        s = re.sub(r'\s*[\u2013\u2014]\s*$', '', s)
    s = _RANGE.sub(r'\1 to ', s)
    s = _BREAK.sub(', ', s)
    s = _JOIN.sub('-', s)
    s = _REST.sub(', ', s)
    s = re.sub(r',(\s*,)+', ',', s)
    s = re.sub(r',\s*([.;:!?)\]])', r'\1', s)
    s = re.sub(r'([(\[])\s*,\s*', r'\1', s)
    return s


def _undash_json(block):
    """The JSON-LD inside a <script type="application/ld+json">: every string value that is not a URL, the
    formatting kept byte for byte around it."""
    def one(m):
        lit = m.group(0)
        if not DASH_ANY.search(lit) and '\\u201' not in lit:
            return lit
        val = json.loads(lit)
        if _URLISH.match(val):
            return lit
        new = undash(val, trailing=True)
        return lit if new == val else json.dumps(new, ensure_ascii=False)
    return _JSON_STR.sub(one, block)


def undash_html(page):
    """A whole page through the sanitizer: text nodes, copy attributes and JSON-LD; other scripts, styles,
    comments, href, src and srcset stay as they are."""
    out = []
    for i, part in enumerate(_TOKENS.split(page)):
        if i % 2 == 0:
            out.append(undash(part))
        elif part[:7].lower() == '<script':
            if 'application/ld+json' in part[:60]:
                head_end = part.index('>') + 1
                tail_start = part.lower().rindex('</script')
                part = part[:head_end] + _undash_json(part[head_end:tail_start]) + part[tail_start:]
            out.append(part)
        elif part[:6].lower() == '<style' or part.startswith('<!--'):
            out.append(part)
        else:
            out.append(COPY_ATTRS.sub(lambda m: m.group(1) + undash(m.group(2)) + m.group(3), part))
    return ''.join(out)


def dash_leftovers(page):
    """What the QA script (qa_theodora.py) would still count: every dash outside href, src and srcset values."""
    scrub = re.sub(r'(href|src|srcset)="[^"]*"', '', page)
    return [scrub[max(0, m.start() - 50):m.end() + 30] for m in DASH_ANY.finditer(scrub)]


_TWIN_TAG = re.compile(r'<[a-zA-Z][^<>]*\sdata-l="(en|he)"[^<>]*>')
_H1 = re.compile(r'(<h1\b[^>]*>)(.*?)(</h1>)', re.S)
_HE_AFTER_CLOSE = re.compile(r'(</[a-zA-Z0-9]+>)(<!--[^>]*-->)?(<[a-zA-Z][^<>]*\sdata-l="he")')


def _tag_twin(m):
    tag, lang = m.group(0), m.group(1)
    end = -2 if tag.endswith('/>') else -1
    add = ''
    if not re.search(r'\slang="', tag):
        add += f' lang="{lang}"'
    if lang == 'he' and not re.search(r'\sdir="', tag):
        add += ' dir="rtl"'
    return tag[:end] + add + tag[end:] if add else tag


def tag_twins(page):
    """Every language twin says what language it is in (2026-09-29): an element with data-l="he" carries lang="he" and,
    unless it sets its own direction, dir="rtl"; one with data-l="en" carries lang="en". The switch and the stylesheet
    key on data-l and <body class="lang-...">, never on lang, so nothing a reader sees moves. Inside an h1 the Hebrew twin
    starts after a space, so the heading's raw text reads "English Hebrew" rather than running the two together (the
    space collapses at the edge of the line, so the visible h1 is unchanged). Scripts, styles and comments are left
    as they are."""
    out = []
    for i, part in enumerate(_TOKENS.split(page)):
        if i % 2 and part.startswith('<') and not part.startswith('<!--') and part[:7].lower() != '<script' and part[:6].lower() != '<style':
            part = _TWIN_TAG.sub(_tag_twin, part)
        out.append(part)
    page = ''.join(out)
    return _H1.sub(lambda m: m.group(1) + _h1_space(m.group(2)) + m.group(3), page)


def _h1_space(inner):
    """The space before an h1's Hebrew twin; an h1 with an English twin and no Hebrew one (English only outside Art
    Radar, 2026-11-29) keeps the same space after its English twin, so the page reads as it did."""
    if 'data-l="en"' in inner and 'data-l="he"' not in inner and inner.endswith('>'):
        return inner + ' '
    return _HE_AFTER_CLOSE.sub(r'\1\2 \3', inner)


# A heavy photo held back until the page has loaded (2026-11-26, hubs speed). Chromium fetches a loading="lazy" image
# as soon as it is within about 1250 to 3000 px of the screen, so the one file over HEAVY_IMG_BYTES (the 2.3 MB
# Giacometti PNG, on its post at 950 px under a desktop fold and on twelve pages as a thumbnail) downloaded during the
# first view of every page that carries it. defer_heavy() wraps such an <img> in a <picture> with no box of its own
# (display: contents) whose one <source>, for media (scripting: enabled), is a transparent SVG of the photo's own
# shape: with JavaScript the box is reserved and nothing is fetched; HEAVY_JS removes the <source> once the page has
# loaded (or when the photo comes within half a screen of the view, or after 6 s at the latest), and the <img> then
# loads its own src under its own loading="lazy", the same file at the same size. Without JavaScript, and in a browser
# that does not know the scripting media feature, the <source> never matches and the <img> loads as before. The <img>
# itself is unchanged, so its src, alt, crawlers and the sitemap see the same image.
HEAVY_IMG_BYTES = 1_000_000
HEAVY_JS = '''<script>
(function () {
  var ps = [].slice.call(document.querySelectorAll('picture.defer'));
  if (!ps.length) { return; }
  var io = null;
  function go(p) { var s = p.querySelector('source'); if (s) { p.removeChild(s); } }
  function all() { ps.forEach(go); ps = []; if (io) { io.disconnect(); } }
  if ('IntersectionObserver' in window) {
    io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { go(e.target.parentNode); io.unobserve(e.target); } });
    }, { rootMargin: '0px 0px 50% 0px' });
    ps.forEach(function (p) { var im = p.querySelector('img'); if (im) { io.observe(im); } });
  }
  function later() { setTimeout(all, 0); }
  if (document.readyState === 'complete') { later(); } else { window.addEventListener('load', later); }
  setTimeout(all, 6000);
})();
</script>'''


def defer_heavy(text):
    """Every loading="lazy" <img> whose file is at least HEAVY_IMG_BYTES goes into the picture.defer wrapper above,
    and HEAVY_JS goes in once, before </body>. Pages without such an image come back unchanged."""
    def one(m):
        tag = m.group(0)
        src = re.search(r'\ssrc="(/[^"]+)"', tag)
        if 'loading="lazy"' not in tag or not src:
            return tag
        path = rel(src.group(1).lstrip('/'))
        if not os.path.isfile(path) or os.path.getsize(path) < HEAVY_IMG_BYTES:
            return tag
        if not re.search(r'\swidth="\d+"', tag):
            raise SystemExit(f'{src.group(1)}: a deferred heavy image needs its width and height')
        w, h = need_dims(src.group(1))
        ph = f"data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%20{w}%20{h}%27/%3E"
        return f'<picture class="defer" style="display:contents"><source media="(scripting: enabled)" srcset="{ph}">{tag}</picture>'
    out = re.sub(r'<img\b[^>]*>', one, text)
    if out == text:
        return text
    if out.count('</body>') != 1:
        raise SystemExit('defer_heavy: expected one </body>')
    return out.replace('</body>', HEAVY_JS + '\n</body>')


def write(path, text, defer=False, twin=True, he_meta=None):
    """Every generated page goes out through here: CRLF normalized, dashes sanitized, and the build stops
    if a dash is still left (hard rule, Ron's SEO brief of 2026-09-29); every language twin tagged with its
    language (tag_twins, 2026-09-29). defer (the content pages, the posts and the Art Radar archive and hub, not the
    homepage or the buyer pages): heavy lazy photos are held back until the page has loaded (defer_heavy). The full form
    handler stays only on a page with a contact form (form_js_where_needed, Track 3), before the split, so both addresses
    of /contact/ keep it.
    One language per address (Ron, 2026-11-28 night, W9 reversed; lang_split.py): a page in scope is written twice,
    English only at its address and Hebrew only at <address>he/ (twin=False: the builder writes the Hebrew address
    itself, as build-post-pages.py does for a post; he_meta: its (title, description), else taken from the page).
    English only, except Art Radar (Ron, 2026-11-29; lang_split.has_hebrew): a page outside radar/ is written once,
    English only, with no language switch and no hreflang, and no Hebrew address is ever written outside radar/."""
    text = tag_twins(undash_html(form_js_where_needed(text.replace('\r\n', '\n'))))
    import lang_split as LS  # noqa: E402  (here, not at the top: lang_split never imports this module)
    rp = os.path.relpath(path, ROOT) if os.path.isabs(path) else path
    if LS.is_he_path(rp):
        if not LS.has_hebrew(rp):
            raise SystemExit(f'{path} NOT written: no Hebrew address outside radar/ (2026-11-29)')
        outs = [(path, LS.hebrew(text, LS.url_of(rp)[:-len('he/')], rp, own_head=True))]
    elif LS.splittable(rp, text) and not LS.has_hebrew(rp):
        outs = [(path, LS.english(text, LS.url_of(rp), rp))]  # its one address: the twin count only matters where Hebrew is written
    elif LS.splittable(rp, text):
        en, he = text.count('data-l="en"'), text.count('data-l="he"')
        if en != he:  # every visible string in both languages before the split (W9; the twins gate checks the pair)
            raise SystemExit(f'{path} NOT written: {en} English and {he} Hebrew twins')
        outs = [(path, LS.english(text, LS.url_of(rp), rp))]
        if twin:
            outs.append((LS.he_path(rp), LS.hebrew(text, LS.url_of(rp), rp, meta=he_meta)))
    else:
        outs = [(path, text)]
    first = None
    for out_path, page in outs:
        if defer:
            page = defer_heavy(page)
        left = dash_leftovers(page)
        if left:
            raise SystemExit(f'{out_path} NOT written: {len(left)} em or en dash(es) the sanitizer could not place, '
                             f'fix the source: {left[:3]!r}')
        full = rel(out_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, 'w', encoding='utf-8', newline='\n').write(page)
        first = first or full
    return first
