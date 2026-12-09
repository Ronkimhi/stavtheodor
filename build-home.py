#!/usr/bin/env python3
"""Build the homepage, index.html, from templates/home.html and the site's data.

  templates/home.html   the approved design (the v3 register, 2026-09-26) with slots
  content/posts.html    the six newest posts that may fill a card (site_chrome.card_ok) fill the Art Radar timeline
  content/pages/*.json  the six lead projects and the advisory rows
  content/faq.json      the seven questions: visible FAQ and FAQPage schema, the same text
  content/entity.json   the Person + ProfessionalService + WebSite graph
  site_chrome.py        nav, footer, switch, mailto fallback, GA, the <head>

Also writes the /2/ redirect stubs (the second homepage lived there while it was being
approved; every /2/ address now forwards to its real page), and the buyer variants
(2026-09-27): each content/variants/<id>.json renders this same page at /<path>/ with its
own copy in the sixteen regions the template marks <!--variant:NAME-->...<!--/variant:NAME-->,
its own value strip (a variant-only section under the intro block, 2026-09-28: the template's
marker is empty, so the homepage gets nothing there), its own questions, closing line and mail subject. Since 2026-09-28 variants
are indexable (self canonical, in sitemap-pages.xml, Service and BreadcrumbList schema), and until then they were noindex, in no sitemap and
linked from nowhere (content/VARIANT-SPEC.md); the homepage keeps the text between the markers.
A variant may also put its own rooms in the opening ("rooms", entry i in slot i): the page then
sets window.THEODORA_ROOMS for js/home-opening.js, preloads its first pair, and carries each
replaced slot's static figure and #cap caption (the room_fig_N, room_cap_N and rooms_js regions);
"head.og_image" gives it its own link preview.

Since 2026-12-09 the buyer variants (the six business pages) no longer render through this page: each one renders in
the C1 layout Ron approved, render_business() into templates/business.html (content/VARIANT-SPEC.md), and the regions,
rooms and blocks below serve the homepage alone.

Never hand-edit index.html or a variant folder: run python3 build.py (or this script) after
editing any of the files above. The build refuses to run if a post was pasted into index.html.
"""
import collections
import json
import os
import re
import sys
import html as H

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_chrome as sc
from site_chrome import SITE, T

TEMPLATE = sc.rel('templates', 'home.html')
VARIANTS_DIR = sc.rel('content', 'variants')
# Title, description and share card (Ron's SEO brief, 2026-09-29, P1.4: the homepage carries "art advisor New Jersey",
# /art-curator-new-jersey/ "art consultant New Jersey"). The visible opening, the h1 kicker included, stays as it is
# (Ron, 2026-09-29: the opening line is for conversion, not SEO).
TITLE = 'Art Advisor in New Jersey & NYC · THEODORA, Tenafly'
DESCRIPTION = 'Stav Theodor, art advisor and consultant in Tenafly, NJ. Art for homes, designers, offices and hotels in Bergen County, New Jersey and NYC. (201) 351-8367.'
OG_TITLE = 'THEODORA · Art advisor in New Jersey and NYC'
OG_DESC = DESCRIPTION
OG_IMAGE = SITE + '/og-home.jpg'
OG_IMAGE_ALT = 'Stav Theodor, art curator, beside the THEODORA mark'


# The 2400 px textures (2026-10-06): js/home-opening.js loads a room's <name>-2400.webp twins only where HI_MQ matches
# (a fine pointer and a canvas wider than about 2000 device px). The query is read from that file, so the preload
# links below and the script always pick the same size and the first pair is fetched once.
HI_MQ = re.search(r"var HI_MQ = '([^']+)';", open(sc.rel('js', 'home-opening.js'), encoding='utf-8').read())
if not HI_MQ:
    raise SystemExit('js/home-opening.js: no HI_MQ (the 2400 px texture query) found')
HI_MQ = HI_MQ.group(1)


def hi_name(name):
    return re.sub(r'\.webp$', '-2400.webp', name)


def has_hi(before, after):
    """Both images of a room have their 2400 px twin in images/home2/ (tools/check_variants.py checks their size)."""
    return all(os.path.isfile(sc.rel('images', 'home2', hi_name(n))) for n in (before, after))


def preload(before, after, phone=False):
    """The opening's first texture pair, fetched with high priority (speed pass, 2026-09-26): the
    homepage's p3, or a variant's first room. The paths are under /images/home2/, as in PAIRS. A room
    with 2400 px twins gets two pairs of links with opposite media queries (HI_MQ), so each screen
    preloads only the size js/home-opening.js will draw. The before image is fetched with high priority and the after
    image with low (2026-11-26): the entrance starts painting once the before image is in, and the after image is
    first drawn at the wall stroke, about four seconds later, so the before image gets the bandwidth first.
    phone (a page with the phone opening, wave 3, 2026-11-26): the after link also leaves out the phone (PHONE_MQ),
    where the stage's inline script requests the after photo only once the before photo is in, so the before photo
    is the only image in flight there; every other screen keeps the link it had (the media query only adds the
    phone exclusion, Media Queries 4 grammar as HI_MQ itself)."""
    link = lambda n, pr, media='': (f'<link rel="preload" as="image" href="/images/home2/{n}" type="image/webp"'
                                    f'{media} fetchpriority="{pr}">\n')
    no_phone = f'not ({PHONE_MQ})'
    if not has_hi(before, after):
        return link(before, 'high') + link(after, 'low', f' media="{H.escape(no_phone, quote=True)}"' if phone else '')
    big, small = f' media="{H.escape(HI_MQ, quote=True)}"', f' media="{H.escape("not (" + HI_MQ + ")", quote=True)}"'
    small_after = f' media="{H.escape(f"(not ({HI_MQ})) and ({no_phone})", quote=True)}"' if phone else small
    return (link(before, 'high', small) + link(after, 'low', small_after)
            + link(hi_name(before), 'high', big) + link(hi_name(after), 'low', big))

# The opening's scripts (2026-11-26; since 2026-11-28, speed, Track 3, started after the first paint). GSAP, ScrollTrigger,
# SplitText, js/home-opening.js, Lenis and js/home-scroll.js are added by the loader at the end of templates/home.html once
# the page has loaded and the browser is idle, or at the visitor's first tap, wheel, key or scroll. They are no longer
# preloaded from <head>: the first room's before photo (the first paint's picture) is the only thing the first paint
# waits for. The loader must still name each of the four opening scripts exactly once.
OPENING_JS = ('/js/vendor/gsap.min.js', '/js/vendor/ScrollTrigger.min.js', '/js/vendor/SplitText.min.js', '/js/home-opening.js')
_LOADER = re.findall(r"'(/js/[^']+)'", open(TEMPLATE, encoding='utf-8').read().split('var JS = [', 1)[-1].split('];', 1)[0])
SCRIPT_SRCS = []
for _js in OPENING_JS:
    _src = [t for t in _LOADER if t.split('?', 1)[0] == _js]
    if len(_src) != 1:
        raise SystemExit(f'templates/home.html: expected the script loader (var JS = [...]) to name {_js} once, found {len(_src)}')
    SCRIPT_SRCS.append(_src[0])

# Speculation rules, the homepage only (2026-11-26): a same-origin page link is prefetched (the document only, never
# prerendered, so none of its scripts run and no analytics hit is sent) once the visitor hovers it for a moment or
# starts to press it (eagerness moderate), so the next page opens at once. Left out: the homepage itself and its
# #anchors, plus the same exclusions as the shared rule (site_chrome.SPECULATION_RULES, since 2026-11-27): any address
# with a query string, /contact/ (the form's page), anything with a file extension (images, the film, PDFs, llms.txt),
# /cdn-cgi/, links with a download attribute, and every mailto, tel or external link, which "/*" never matches.
# Browsers without speculation rules ignore the tag.
SPECULATION_RULES = ('<script type="speculationrules">'
                     '{"prefetch":[{"source":"document","eagerness":"moderate","where":{"and":['
                     '{"href_matches":"/*"},{"not":{"href_matches":"/"}},{"not":{"href_matches":"/*\\\\?(.+)"}},'
                     '{"not":{"href_matches":"/contact/*"}},{"not":{"href_matches":"/*.:ext"}},'
                     '{"not":{"href_matches":"/cdn-cgi/*"}},{"not":{"selector_matches":"[download]"}}]}}]}'
                     '</script>\n')

# "Who I work with" on the homepage (Ron, 2026-09-28): one tile per buyer page, in this order, each linking to it.
# The tile's line is the page's main message, its intro.line (Ron's locked messaging; until 2026-09-28 the first
# sentence of the intro statement, which carried the message before it moved into the big line),
# and its image images/home2/industries/<id>.webp, made from the page's first room by tools/make_industry_thumbs.py.
INDUSTRIES = [
    ('for-designers', 'Interior designers', 'מעצבי פנים'),
    ('law-firms', 'Law firms', 'משרדי עורכי דין'),
    ('investment-firms', 'Investment firms', 'חברות השקעה'),
    ('wealth-managers', 'Wealth managers', 'מנהלי הון'),
    ('hotels', 'Boutique hotels', 'מלונות בוטיק'),
    ('restaurants', 'Restaurants', 'מסעדות'),
    ('medical-practices', 'Clinics', 'מרפאות'),
]
INDUSTRY_THUMB = (900, 600)  # the tile files (tools/make_industry_thumbs.py), shown at the grid's width
# A tile for a page that is not a buyer variant: /designers/ was merged into /for-designers/ (Ron's SEO brief, 2026-09-29,
# P1.5), so the designers tile links the partner page and keeps the line and the image it had as a variant.
INDUSTRY_PAGES = {
    'for-designers': {'line_en': 'The last wall is the one clients remember.', 'line_he': 'הקיר האחרון הוא זה שהלקוחות זוכרים.',
                      'img': 'images/home2/industries/designers.webp'},
}

# The six lead projects: each shows a photograph of its own (2026-09-28: Closter and Ramat Gan left this row when
# their Gemini-marked photos were removed; since 2026-10-06 both have clean photographs again and may come back here).
PROJECT_ORDER = [
    'caesarea-garden-villa', 'caesarea-sea-view-villa-triptych', 'herzliya-pituach-sea-view-apartment',
    'hod-hasharon-private-villa', 'tel-aviv-home-of-roni-daloomi', 'caesarea-private-estate',
]
ADVISORY_HUBS = {
    '/advisory/': ('Art advisory, answered plainly: what it costs, how it works, where I work', 'ייעוץ אמנות בשפה פשוטה: כמה זה עולה, איך זה עובד, ואיפה אני עובדת'),
    '/projects/': ('Projects: homes in Manhattan, New Jersey, Tel Aviv and Caesarea, hotels, one exhibition in Geneva', "פרויקטים: בתים במנהטן, בניו ג'רזי, בתל אביב ובקיסריה, מלונות, ותערוכה אחת בז'נבה"),
}
# The homepage's Advisory rows ("start here") in order: the New Jersey page, the Tenafly and Bergen County pages (Ron's SEO
# brief, 2026-09-29, P1.5 item 4), the New York page and the Westchester page (answers wave, 2026-09-30), the two hubs with the
# guides index between them (2026-10-01), the
# partner pages and the guide. A variant may list
# its own (advisory_rows): content/pages paths and the hubs.
HOME_ROWS = ['art-curator-new-jersey', 'art-consultant-tenafly-nj', 'art-advisor-bergen-county', 'art-curator-new-york', 'art-advisor-westchester-ny', '/advisory/', '/guide/', '/projects/',
             'for-designers', 'for-brokers', 'for-advisors', 'guide/ten-questions-before-you-buy-your-first-serious-artwork']

# The sixteen regions templates/home.html marks for the buyer variants, and the variant field each one reads
# (services_N reads services[N-1].desc_en and desc_he; the others read <object>.<field>_en and _he).
REGIONS = {
    'hero_l1': ('hero', 'l1'), 'hero_l2': ('hero', 'l2'),
    'intro_h1': ('intro', 'h1'), 'intro_line': ('intro', 'line'), 'intro_eyebrow': ('intro', 'eyebrow'),
    'intro_statement': ('intro', 'statement'),
    'services_1': ('services', 0), 'services_2': ('services', 1), 'services_3': ('services', 2), 'services_4': ('services', 3),
    'what_i_do_eyebrow': ('what_i_do', 'eyebrow'), 'what_i_do_h2': ('what_i_do', 'h2'),
    'what_i_do_p1': ('what_i_do', 'p1'), 'what_i_do_p2': ('what_i_do', 'p2'),
    'advisory_h2': ('advisory', 'h2'), 'advisory_sub': ('advisory', 'sub'),
}
OPTIONAL = {'intro_eyebrow', 'what_i_do_eyebrow', 'advisory_h2', 'advisory_sub'}  # absent: the homepage text stays
HTML_REGIONS = {'what_i_do_p1', 'what_i_do_p2'}  # a, em and strong allowed (tools/check_variants.py); the rest is escaped
# Variant-only blocks: the template's marker is empty, so the homepage renders nothing in its place and a
# variant renders the whole block. value_strip: the three columns right after #intro (2026-09-28).
BLOCKS = {'value_strip', 'guide', 'guides'}  # value_strip, then (2026-09-28) the long section after #what-i-do, which opens with the direct "who" answer
# guides (Fable's design, 2026-09-29): the variant's guide cards (#guides, after #guide and before #about), from its
# optional `guides` field. Optional blocks render nothing when the variant has no such field.
OPTIONAL_BLOCKS = {'guides'}
# Homepage-only sections: the homepage keeps the bytes between the markers, every variant drops them.
# film: the 67 second film, aimed at designers and collectors, is off the buyer pages (Ron, 2026-09-28).
DROPS = {'film', 'industries', 'radar'}  # radar: Art Radar stays on the homepage only (Ron, 2026-09-28); the Museum section is gone (P1.6, 2026-09-29)
# industries: the homepage's links to the seven buyer pages (2026-09-28), never on a buyer page itself.
# Homepage-only slots (wave 1, inbound, 2026-10-24): like DROPS, the homepage keeps the bytes between the markers and
# every variant drops them, and fill_regions() then proves the homepage's bytes are absent from the variant page.
# hero_write: the Write to Stav button on the first screen, under the two opening lines (to /contact/, data-write).
# home_above_contact: directly above the #contact card (after #faq, flush against its closing tag): the whom I represent
# block (#represent). Each marker sits flush against the tag before it, so a variant, which drops the whole region, keeps
# its bytes. The reviews (#reviews, the REVIEWS slot, sc.reviews_block()) left the slot on 2026-11-28: they follow it on
# the homepage and on every buyer page, before the buyer page's inline form (INLINE_FORM), byte for byte the homepage's
# (SHARED_SECTIONS).
HOME_ONLY = {'home_above_contact'}
# hero_write on the buyer pages (Ron, 2026-11-26: "yes, add the Write to Stav button too"): a buyer page carries the
# homepage's own bytes for the first screen's Write to Stav link, with one attribute added (PHONE_ONLY_ATTR), and
# css/theme.css shows it only under html.open2 (the phone opening), so the band under the room is filled on a phone as on
# the homepage and every other screen keeps the buyer page exactly as it was. page_problems() fails a buyer page without it.
PHONE_ONLY_ATTR = ' data-phone-only'
HERO_WRITE_TAG = '<a class="arrow hero-write"'
PAGE_REGIONS_PHONE = {'hero_write'}
# phone_open (wave 3, 2026-11-26): on every page with the opening, the buyer pages included, each with its own first room
# (PH_DATA and PH_STAGE, rendered by ph_data() and ph_stage() from the same rooms as window.THEODORA_ROOMS; stage_problems()
# reads both back from the built page and stops the build if they disagree).
PAGE_REGIONS = {'phone_open'}
# The phone test and the stage's photos must agree (2026-11-26): the inline boot in the phone_open region tests PHONE_MQ,
# and both <source> elements in #ph-stage carry that same string as their media, so the stage fetches its two photos on
# exactly the screens that show it (the same URLs as the opening's own preload links, so nothing is fetched twice).
_PH = open(TEMPLATE, encoding='utf-8').read()
_PH_MQ = re.findall(r"var PHONE_MQ = '([^']+)';", _PH)
# The stage itself is rendered by ph_stage() with PHONE_MQ as both media (wave 3), and stage_problems() checks the page.
if len(_PH_MQ) != 1 or '{{PH_STAGE}}' not in _PH or '{{PH_DATA}}' not in _PH:
    raise SystemExit(f'templates/home.html: one PHONE_MQ ({_PH_MQ}), one {{{{PH_DATA}}}} and one {{{{PH_STAGE}}}} in the phone_open region')
PHONE_MQ = _PH_MQ[0]
# The headline upper left (2026-12-08; Ron: "Build it, ship it. Do the same to all the other pages with the same
# transition"). Per page: where the stage opening runs (html.open2, body.gl), on a screen at least w px wide and at least
# as wide as the shape ar (and, with h, at least h px tall), the boot script in the phone_open region sets html.hl-top: the
# two opening lines move to the upper left, the scrim runs down from the wordmark's corner, and line 2, the scrim and the
# Write link hold on scroll (css/theme.css and js/home-opening-phone.js, keyed on hl-top). The numbers come from the art
# check (each page's artwork against the lines and the shade at every tested size); a page that is not listed, and any
# future page, keeps the opening exactly as it was. Key: 'home' for the homepage, else the variant's id.
# h 600: a landscape phone (844 by 390) passes the art check, but there the pinned line sits 9 px under the nav bar.
HL_TOP = {
    'home': {'w': 840, 'ar': '8/5', 'h': 600},
}  # investment-firms left with the opening (the business pages are C1 since 2026-12-09, render_business)


def hl_mq(page_id):
    """The media query for html.hl-top on this page, or '' (off)."""
    s = HL_TOP.get(page_id)
    if not s:
        return ''
    if set(s) - {'w', 'ar', 'h'} or not isinstance(s.get('w'), int) or s['w'] < 768 or not re.fullmatch(r'[1-9]\d*/[1-9]\d*', s.get('ar', '')) \
            or ('h' in s and not isinstance(s['h'], int)):
        raise SystemExit(f'build-home.py HL_TOP[{page_id!r}]: w (an int, at least 768), ar ("w/h") and an optional h (an int), got {s}')
    return f"(min-width: {s['w']}px) and (min-aspect-ratio: {s['ar']})" + (f" and (min-height: {s['h']}px)" if 'h' in s else '')
# The buyer variants that carry the contact card as a section of its own, after #faq and above the footer's closing block
# (sc.inline_form_section(), 2026-11-02). The homepage has its card in the footer, so the slot is empty there and on every
# other variant. The content pages that carry it are in build-site-pages.py (INLINE_FORM_PAGES).
INLINE_FORM_VARIANTS = {'hotels'}
MARK = re.compile(r'<!--variant:([a-z0-9_]+)-->(.*?)<!--/variant:\1-->', re.S)
ANCHORS = ('about', 'what-i-do', 'portfolio', 'film', 'projects', 'advisory', 'radar', 'posts', 'faq', 'contact')
SHARED_SECTIONS = ('about', 'projects', 'reviews')  # byte for byte the homepage's on every variant (reviews since 2026-11-28)
VARIANT_ABSENT = ('film', 'industries', 'radar', 'posts')  # on the homepage, never on a variant (DROPS)
VARIANT_PATH = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)?$')

# The opening's rooms (2026-09-27). PAIRS in js/home-opening.js lists them in slot order (p3, p4, p5, p1): slot 0 is
# the first fold. templates/home.html marks each slot's static figure (room_fig_N) and the content of its #cap caption
# (room_cap_N), and an empty region before the deferred scripts (rooms_js). A variant's "rooms" (entry i replaces
# slot i) fill them; the homepage, and a variant without rooms, keep the bytes between the markers.
HOME_ROOMS = re.findall(r"cap: '(\w+)',[^\n]*?land: \{ b: '([^']+)', a: '([^']+)'",
                        open(sc.rel('js', 'home-opening.js'), encoding='utf-8').read())  # [(cap key, before, after)]
if not HOME_ROOMS:
    raise SystemExit('js/home-opening.js: no rooms read from PAIRS (did its format change?)')
ROOM_REGIONS = {f'room_{kind}_{i}' for kind in ('fig', 'cap') for i in range(len(HOME_ROOMS))} | {'rooms_js'}
ROOM_KEYS = ('b', 'a', 'w', 'h', 'rect', 'fx', 'fy', 'from')  # what js/home-opening.js takes from a room, plus seed
# PAIRS whole (wave 3, 2026-11-26): every room's cap key, seed and land fields, read from js/home-opening.js itself, so the
# phone stage below and the WebGL opening draw from one source (each PAIRS line is a JS object literal, read as JSON).
_PAIRS = re.search(r'\n  var PAIRS = \[\n(.*?)\n  \];', open(sc.rel('js', 'home-opening.js'), encoding='utf-8').read(), re.S)
HOME_PAIRS = [json.loads(re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', ln.strip().rstrip(',')).replace("'", '"'))
              for ln in (_PAIRS.group(1).split('\n') if _PAIRS else []) if ln.strip()]
if [(p['cap'], p['land']['b'], p['land']['a']) for p in HOME_PAIRS] != HOME_ROOMS:
    raise SystemExit('js/home-opening.js: PAIRS could not be read whole (did its format change?)')


def load_pages():
    pages = {}
    for f in sorted(os.listdir(sc.rel('content', 'pages'))):
        if f.endswith('.json'):
            d = json.load(open(sc.rel('content', 'pages', f), encoding='utf-8'))
            pages[d['path'].strip('/')] = d
    return pages


def load_variants(home_faq):
    """content/variants/<id>.json in file-name order, [] without the folder. A FAQ item
    {"home": "<q_en>"} is the homepage question with that English text (content/faq.json)."""
    if not os.path.isdir(VARIANTS_DIR):
        return []
    by_question = {q['q_en']: q for q in home_faq}
    variants = []
    for f in sorted(os.listdir(VARIANTS_DIR)):
        if not f.endswith('.json'):
            continue
        v = json.load(open(os.path.join(VARIANTS_DIR, f), encoding='utf-8'))
        where = f'content/variants/{f}'
        if v.get('id') != f[:-len('.json')] or not VARIANT_PATH.match(v.get('path') or ''):
            raise SystemExit(f'{where}: bad id or path (run python3 tools/check_variants.py {where})')
        rooms = v.get('rooms')
        if v.get('rooms_rest', 'drop') not in ('drop', 'home') or ('rooms_rest' in v and not rooms):
            raise SystemExit(f'{where}: rooms_rest is "drop" or "home", and only beside rooms (run python3 tools/check_variants.py {where})')
        if rooms is not None and not (isinstance(rooms, list) and 1 <= len(rooms) <= len(HOME_ROOMS) and all(
                isinstance(r, dict) and set(ROOM_KEYS + ('cap_en', 'alt_en')) <= set(r) for r in rooms)):
            raise SystemExit(f'{where}: bad rooms (run python3 tools/check_variants.py {where})')
        faq = []
        for item in v.get('faq') or []:
            if 'home' in item:
                if item['home'] not in by_question:
                    raise SystemExit(f'{where}: the FAQ reference {item["home"]!r} is no longer a question in content/faq.json')
                faq.append(by_question[item['home']])
            else:
                faq.append(item)
        v['faq'] = faq
        variants.append(v)
    return variants


def guides_row(pages):
    """The /guide/ row's line (2026-10-01): the number of built guides, counted, never typed."""
    n = sum(1 for d in pages.values() if d.get('section') == 'guide' and os.path.exists(sc.rel(d['path'].strip('/'), 'index.html')))
    return f'{n} practical guides to choosing and placing art', f'{n} מדריכים מעשיים לבחירת אמנות ולמיקומה'


def advisory_rows(pages, paths):
    """The Advisory rows: a content/pages path is a row with that page's title; /advisory/ and
    /projects/ are the two hubs with their own line, and /guide/ the guides index with its count."""
    rows = ''
    for path in paths:
        hub = '/' + path.strip('/') + '/'
        if hub == sc.GUIDES_INDEX:
            en, he = guides_row(pages)
            rows += f'<a class="row" href="{hub}"><h3 class="serif">{T(en, he)}</h3><span class="ln"></span></a>'
            continue
        if hub in ADVISORY_HUBS:
            en, he = ADVISORY_HUBS[hub]
            rows += f'<a class="row" href="{hub}"><h3 class="serif">{T(en, he)}</h3><span class="ln"></span></a>'
            continue
        d = pages[path.strip('/')]
        rows += f'<a class="row" href="/{path.strip("/")}/"><h3 class="serif">{T(H.escape(d["title_en"]), H.escape(d.get("title_he", "")))}</h3><span class="ln"></span></a>'
    return rows


def industries(variants):
    """The homepage's industries section: one keyboard-focusable tile per buyer page (and the designers tile, which
    links /for-designers/, INDUSTRY_PAGES), linking to it. The tile image is decorative: the name and the line say it."""
    by_id = {v['id']: v for v in variants}
    missing = [i for i, _, _ in INDUSTRIES if i not in by_id and i not in INDUSTRY_PAGES] + [i for i in by_id if i not in {x for x, _, _ in INDUSTRIES}]
    if missing:
        raise SystemExit(f'build-home.py INDUSTRIES and content/variants/ disagree: {missing}')
    w, h = INDUSTRY_THUMB
    tiles = ''
    for vid, en, he in INDUSTRIES:
        if vid in INDUSTRY_PAGES:
            page = INDUSTRY_PAGES[vid]
            href, img, line_en, line_he = f'/{vid}/', page['img'], page['line_en'], page.get('line_he', '')
        else:
            v = by_id[vid]
            href, img, line_en, line_he = f'/{v["path"]}/', f'images/home2/industries/{vid}.webp', v['intro']['line_en'], v['intro'].get('line_he', '')
        if not os.path.exists(sc.rel(img)):
            raise SystemExit(f'{img} is missing: run python3 tools/make_industry_thumbs.py')
        line = T(H.escape(line_en), H.escape(line_he))
        tiles += (f'<a class="ind reveal" href="{href}"><span class="ph"><img src="/{img}" alt="" aria-hidden="true" width="{w}" height="{h}" loading="lazy" decoding="async"></span>'
                  f'<h3 class="serif">{T(H.escape(en), H.escape(he))}</h3><p>{line}</p></a>')
    return ('\n\n<section class="section wrap" id="industries">\n'
            f'  <div class="head reveal"><div class="lead"><p class="eyebrow">{T("Who I work with", "עם מי אני עובדת")}</p>'
            f'<h2 class="serif">{T("Art for every kind of space", "אמנות לכל סוג של חלל")}</h2></div></div>\n'
            f'  <div class="ind-grid">{tiles}</div>\n</section>')


def region_copy(v, name):
    """A variant's (en, he) for one marked region, or None when an optional field is absent."""
    obj, key = REGIONS[name]
    if obj == 'services':
        d, key = v['services'][key], 'desc'
    else:
        d = v.get(obj) or {}
    if not d.get(key + '_en'):
        if name in OPTIONAL:
            return None
        raise SystemExit(f"content/variants/{v['id']}.json: {obj}.{key}_en is missing")
    return d[key + '_en'], d.get(key + '_he', '')


def num(x):
    """A room's value as the page writes it: numbers at four decimals (0.0001 of a room is under a pixel)."""
    if isinstance(x, list):
        return [num(y) for y in x]
    return round(x, 4) if isinstance(x, float) else x


def pct(x):
    return f'{round(x * 100, 2):g}%'


def room_region(name, inner, rooms, drop=False):
    """A room region: the homepage's bytes, unless the variant replaces that slot's room. rooms_js then
    sets window.THEODORA_ROOMS (each room with its slot), room_cap_N is the room's caption, and
    room_fig_N the homepage's static figure with the room's focal point, after image, alt and caption.
    With drop (rooms_rest "drop", the default beside rooms), the slots past the variant's last room are
    dropped instead of showing the homepage's: no figure, an empty caption, and
    window.THEODORA_ROOMS_ONLY tells js/home-opening.js to end the opening after the last room."""
    if name == 'rooms_js':
        if not rooms:
            return inner
        data = [{'slot': i, **{k: num(r[k]) for k in ROOM_KEYS + ('seed',) if k in r},
                 **({'hi': 1} if has_hi(r['b'], r['a']) else {})} for i, r in enumerate(rooms)]
        only = ' window.THEODORA_ROOMS_ONLY = true;' if drop else ''
        return inner + '\n<script>window.THEODORA_ROOMS = ' + json.dumps(data, separators=(',', ':')).replace('</', '<\\/') + ';' + only + '</script>'
    slot = int(name.rsplit('_', 1)[1])
    if slot >= len(rooms):
        return '' if (rooms and drop) else inner
    r = rooms[slot]
    cap = T(H.escape(r['cap_en']), H.escape(r.get('cap_he', '')))
    if name.startswith('room_cap_'):
        return cap
    for pattern, new in ((r'style="--fx:[^;"]*;--fy:[^;"]*"', f'style="--fx:{pct(r["fx"])};--fy:{pct(r["fy"])}"'),
                         (r'<img src="[^"]*" alt="[^"]*"', f'<img src="/images/home2/{H.escape(r["a"], quote=True)}" {sc.img_alt(r["alt_en"], r.get("alt_he", ""))}'),
                         (r'<figcaption>.*?</figcaption>', f'<figcaption>{cap}</figcaption>')):
        inner, n = re.subn(pattern, lambda _m: new, inner, count=1, flags=re.S)
        if n != 1:
            raise SystemExit(f'templates/home.html: the static figure in {name} no longer matches {pattern}')
    return inner


def opening_rooms(rooms, only):
    """The rooms js/home-opening.js draws on a page, in slot order: PAIRS, each slot a variant replaces taking that room's
    land fields and, when it has one, its seed (THEODORA_ROOMS), cut after the variant's last room with rooms_rest "drop"
    (THEODORA_ROOMS_ONLY). The same merge as the script's; rooms are as the page writes them (num())."""
    out = [dict({k: p['land'][k] for k in ROOM_KEYS}, seed=p['seed'], cap=p['cap']) for p in HOME_PAIRS]
    for i, r in enumerate(rooms or []):
        out[r.get('slot', i)].update({k: r[k] for k in ROOM_KEYS})
        if isinstance(r.get('seed'), (int, float)) and not isinstance(r.get('seed'), bool):
            out[r.get('slot', i)]['seed'] = r['seed']
    if only and rooms:
        del out[len(rooms):]
    return out


def page_rooms(v):
    rooms = (v or {}).get('rooms') or []
    data = [{'slot': i, **{k: num(r[k]) for k in ROOM_KEYS + ('seed',) if k in r}} for i, r in enumerate(rooms)]
    return opening_rooms(data, bool(rooms) and (v or {}).get('rooms_rest', 'drop') == 'drop')


def ph_pos(room):
    """The stage's object-position for the room's photo in the phone's 3:2 room box, the same crop as coverUV in the shaders
    (the focal point centred, clamped to the photo): a 3:2 photo is never cropped, and keeps its own fx and fy."""
    ia, box = room['w'] / room['h'], 1.5
    fx, fy = room['fx'], room['fy']
    if abs(ia - box) > 1e-6:
        if ia > box:
            ur = box / ia
            fx = min(max(fx - ur / 2, 0), 1 - ur) / (1 - ur)
        else:
            vr = ia / box
            fy = min(max(fy - vr / 2, 0), 1 - vr) / (1 - vr)
    return pct(fx), pct(fy)


def ph_stage(room):
    """#ph-stage for the page's first room (wave 3: every page with the opening, the buyer pages included). Both <source>
    media are PHONE_MQ, so the photos load only where the stage is shown; the after photo's source carries data-srcset
    (the inline script after the stage sets it once the before photo is in)."""
    mq = H.escape(PHONE_MQ, quote=True)
    b, a = (H.escape('/images/home2/' + room[k], quote=True) for k in ('b', 'a'))
    fx, fy = ph_pos(room)
    wh = f'width="{room["w"]}" height="{room["h"]}"'
    return (f'<div class="ph-stage" id="ph-stage" aria-hidden="true"><div class="ph-room" style="--fx:{fx};--fy:{fy}">\n'
            f'  <picture><source media="{mq}" srcset="{b}" type="image/webp"><img class="ph-b" {wh} alt="" fetchpriority="high" decoding="async" elementtiming="ph-before" data-src="{b}"></picture>\n'
            f'  <picture><source media="{mq}" data-srcset="{a}" type="image/webp"><img class="ph-a" {wh} alt="" fetchpriority="low" decoding="async" data-src="{a}"></picture>\n'
            '</div><div class="ph-scrim"></div></div>')


def ph_data(v):
    """THEODORA_PHONE.room and .next for js/home-opening-phone.js: the page's slot 0 (the stroke's room, seed and caption key)
    and slot 1 (the next room, loaded as loadNext does), or null for a page with one room."""
    rooms = page_rooms(v)
    nxt = {k: rooms[1][k] for k in ('b', 'a')} if len(rooms) > 1 else None
    # hi (2026-11-28): HI_MQ, and whether the first and the next room have 2400 px twins (has_hi, as THEODORA_ROOMS and the
    # preload links decide it), so the stage shows the file the preload fetched and js/home-opening.js draws
    hi_room = has_hi(rooms[0]['b'], rooms[0]['a'])
    hi_next = bool(nxt) and has_hi(nxt['b'], nxt['a'])
    data = {'room': rooms[0], 'next': nxt, 'hi': HI_MQ if (hi_room or hi_next) else '', 'hiRoom': hi_room, 'hiNext': hi_next}
    # hl (2026-12-08): the page's HL_TOP media query, or '' where the headline stays where it was
    data['hl'] = hl_mq(v['id'] if v else 'home')
    return json.dumps(data, separators=(',', ':')).replace('</', '<\\/')


def stage_problems(out, name):
    """One source of truth (wave 3): the phone stage of a built page must name exactly the room its WebGL opening starts
    with. Read back from the page itself: THEODORA_PHONE's room and next, the #ph-stage markup, and window.THEODORA_ROOMS
    merged into PAIRS as js/home-opening.js merges them."""
    problems = []
    m = re.search(r'var PH = (\{.*?\}); /\* ph_data \*/', out)
    if not m:
        return [f'{name}: no phone stage data (var PH ... /* ph_data */)']
    ph = json.loads(m.group(1))
    tr = re.search(r'<script>window\.THEODORA_ROOMS = (\[.*?\]);( window\.THEODORA_ROOMS_ONLY = true;)?</script>', out)
    want = opening_rooms(json.loads(tr.group(1)) if tr else [], bool(tr and tr.group(2)))
    if ph['room'] != want[0]:
        problems.append(f'{name}: the phone stage room {ph["room"]} is not the WebGL slot 0 room {want[0]}')
    if ph['next'] != ({k: want[1][k] for k in ('b', 'a')} if len(want) > 1 else None):
        problems.append(f'{name}: the phone stage next room {ph["next"]} is not the WebGL slot 1 room')
    st = re.search(r'<div class="ph-stage" id="ph-stage".*?<div class="ph-scrim"></div></div>', out, re.S)
    if not st or st.group(0) != ph_stage(ph['room']):
        problems.append(f'{name}: #ph-stage does not show the phone stage room {ph["room"]["b"]}')
    elif out.count('id="ph-stage"') != 1:
        problems.append(f'{name}: more than one #ph-stage')
    for src in re.findall(r'<source media="([^"]+)" (?:data-)?srcset=', st.group(0) if st else ''):
        if H.unescape(src) != PHONE_MQ:
            problems.append(f'{name}: a #ph-stage <source> media is not PHONE_MQ')
    return problems


def guide(v):
    """The variant's long section (600 to 900 English words), after #what-i-do, in the growth pages' reading column.
    Its first paragraph is the direct answer to "who does this" (guide.who), never near the opening: the page opens
    on Ron's agreed main message and nothing precedes or competes with it (Ron, 2026-09-28)."""
    g = v['guide']
    who = lambda lang: f'<p>{H.escape(g.get("who_" + lang, ""))}</p>'
    return ('\n\n<section class="section wrap" id="guide">\n'
            f'  <div class="head reveal"><div class="lead"><p class="eyebrow">{T(H.escape(g["eyebrow_en"]), H.escape(g.get("eyebrow_he", "")))}</p>'
            f'<h2 class="serif">{T(H.escape(g["h2_en"]), H.escape(g.get("h2_he", "")))}</h2></div></div>\n'
            f'  <div class="prose" data-l="he" dir="rtl">{who("he")}{g.get("body_he", "")}</div>\n'
            f'  <div class="prose" data-l="en">{who("en")}{g["body_en"]}</div>\n</section>')


def guides(v, pages):
    """The variant's guides strip (#guides): its `guides` (1 to 6 guide paths, tools/check_variants.py) as cards, the
    heading guides_heading_en/_he (else "The answers in more detail"), an optional sub, and the "All guides" arrow to the guides index
    (/guide/) when a guide has a card. Only built guides are shown; none built, no section."""
    built = lambda g: os.path.exists(sc.rel(g['path'].strip('/'), 'index.html'))
    h2 = (v.get('guides_heading_en') or 'The answers in more detail', v.get('guides_heading_he') or 'התשובות, בפירוט')
    sub = (v['guides_sub_en'], v.get('guides_sub_he', '')) if v.get('guides_sub_en') else None
    arrow = any(built(g) for g in sc.hub_guides(pages.values()))
    return sc.guides_section(sc.pick_guides(v['guides'], pages, built), (H.escape(h2[0]), H.escape(h2[1])),
                             (H.escape(sub[0]), H.escape(sub[1])) if sub else None, arrow=arrow)


BLOCK_RENDER = {'value_strip': lambda v, pages: value_strip(v), 'guide': lambda v, pages: guide(v), 'guides': guides}


def value_strip(v):
    """A variant's value strip: three columns, each a label and one line, in both languages."""
    items = ''.join(
        f'<div class="vs-item reveal"><h3 class="serif">{T(H.escape(i["label_en"]), H.escape(i.get("label_he", "")))}</h3>'
        f'<p class="body">{T(H.escape(i["line_en"]), H.escape(i.get("line_he", "")))}</p></div>'
        for i in v['value_strip'])
    return f'\n\n<section class="value-strip wrap" id="value">{items}</section>'


# Three more variant-only blocks (Ron's plan, 2026-10-10, added beside the rest, nothing above them changed): the comparison
# table (compare: aspect, the usual way, with a curator), the who-handles-what table (handoff: step, what happens, who
# handles it, order) and the proof (proof: named projects, each linking its project page). Each is an optional field of
# the variant and renders as its own section after the long section (#guide) and before the guides strip (#guides), in
# the template's empty markers, so the homepage and a variant without the field render exactly as before. The tables use
# the guides' table markup (figure.tbl inside .prose.guide, css/theme.css 5.6), one table per language, at most
# TABLE_MAX_COLS columns; tools/check_variants.py (check q) checks the fields before this runs.
TABLE_COLS = {'compare': ('aspect', 'usual', 'curator'), 'handoff': ('step', 'what', 'who', 'order')}
TABLE_MAX_COLS = 4
BLOCKS |= {'compare', 'handoff', 'proof'}
OPTIONAL_BLOCKS |= {'compare', 'handoff', 'proof'}


def block_eyebrow(b):
    return f'<p class="eyebrow">{T(H.escape(b["eyebrow_en"]), H.escape(b.get("eyebrow_he", "")))}</p>' if b.get('eyebrow_en') else ''


def table_html(b, cols, lang):
    """One language's table: the header row from b['cols'], then b['rows'], each row's first cell its row header."""
    cell = lambda r, c: H.escape(r.get(f'{c}_{lang}', ''))
    head = ''.join(f'<th scope="col">{cell(b["cols"], c)}</th>' for c in cols)
    rows = ''.join('<tr>' + ''.join(f'<th scope="row">{cell(r, c)}</th>' if i == 0 else f'<td>{cell(r, c)}</td>' for i, c in enumerate(cols))
                   + '</tr>' for r in b['rows'])
    return f'<figure class="tbl"><div class="tbl-x"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div></figure>'


def table_block(v, name):
    """compare or handoff: an optional eyebrow, the h2 (the buyer's question), an optional opening line, then the table,
    then (compare only, 2026-11-28) an optional note on how the table was compared (note_en, note_he), in each language's
    reading column (the Hebrew first, as in the long section)."""
    b, cols = v[name], TABLE_COLS[name]
    ok = (len(cols) <= TABLE_MAX_COLS and isinstance(b, dict) and isinstance(b.get('cols'), dict) and isinstance(b.get('rows'), list)
          and b['rows'] and all(isinstance(r, dict) and all(isinstance(r.get(f'{c}_{lang}'), str) and r[f'{c}_{lang}']
                                                            for c in cols for lang in ('en',)) for r in [b['cols']] + b['rows']))
    if not ok:
        raise SystemExit(f"content/variants/{v['id']}.json: bad {name} (run python3 tools/check_variants.py content/variants/{v['id']}.json)")
    intro = lambda lang: f'<p>{H.escape(b.get("intro_" + lang, ""))}</p>' if b.get('intro_en') else ''
    note = lambda lang: f'<p class="tbl-note">{H.escape(b.get("note_" + lang, ""))}</p>' if b.get('note_en') else ''
    return (f'\n\n<section class="section wrap" id="{name}">\n'
            f'  <div class="head reveal"><div class="lead">{block_eyebrow(b)}<h2 class="serif">{T(H.escape(b["h2_en"]), H.escape(b.get("h2_he", "")))}</h2></div></div>\n'
            f'  <div class="prose guide" data-l="he" dir="rtl">{intro("he")}{table_html(b, cols, "he")}{note("he")}</div>\n'
            f'  <div class="prose guide" data-l="en">{intro("en")}{table_html(b, cols, "en")}{note("en")}</div>\n</section>')


def page_photo_alt(page, src):
    """(alt_en, alt_he) of a photograph a content/pages page already shows: its hero_image, or an img in its body
    (English only since 2026-11-29, so alt_he is ""). None when the page does not show it, so the proof never borrows
    or re-captions a photo."""
    hi = page.get('hero_image') or {}
    if hi.get('src') == src:
        return hi.get('alt_en', ''), hi.get('alt_he', '')
    tag = next((t for t in re.findall(r'<img\b[^>]*>', page.get('body_en') or '') if f'src="{src}"' in t), None)
    m = tag and re.search(r'\salt="([^"]*)"', tag)
    return (H.unescape(m.group(1)), '') if m else None


def proof(v, pages):
    """The variant's proof (#proof): an optional eyebrow, the h2, one line, then one card per item (the project named as
    text, its one line, and optionally a photograph its project page already shows, with that page's alt twins), each
    linking the project page (href, a /projects/<slug>/ page that is built)."""
    b, cards = v['proof'], ''
    for it in b['items']:
        page = pages.get(it['href'].strip('/'))
        if page is None or not it['href'].startswith('/projects/') or not os.path.exists(sc.rel(it['href'].strip('/'), 'index.html')):
            raise SystemExit(f"content/variants/{v['id']}.json: proof link {it['href']} is not a built project page")
        ph = ''
        if it.get('img'):
            alt = page_photo_alt(page, it['img'])
            if alt is None:
                raise SystemExit(f"content/variants/{v['id']}.json: {it['img']} is not a photograph on {it['href']}")
            d = sc.raster_dims(it['img'])
            dims = f' width="{d[0]}" height="{d[1]}"' if d else ''
            ph = f'<div class="ph"><img src="{H.escape(it["img"], quote=True)}" {sc.img_alt(*alt)}{dims} loading="lazy" decoding="async"></div>'
        cards += (f'\n    <a class="card reveal" href="{H.escape(it["href"], quote=True)}">{ph}'
                  f'<h3 class="serif">{T(H.escape(it["name_en"]), H.escape(it.get("name_he", "")))}</h3>'
                  f'<p class="muted">{T(H.escape(it["line_en"]), H.escape(it.get("line_he", "")))}</p></a>')
    line = f'<p class="muted" style="font-size: 17px; max-width: 760px;">{T(H.escape(b["line_en"]), H.escape(b.get("line_he", "")))}</p>'
    return ('\n\n<section class="section wrap" id="proof">\n'
            f'  <div class="head reveal"><div class="lead">{block_eyebrow(b)}<h2 class="serif">{T(H.escape(b["h2_en"]), H.escape(b.get("h2_he", "")))}</h2>{line}</div></div>\n'
            f'  <div class="grid3">{cards}\n  </div>\n</section>')


BLOCK_RENDER.update({'compare': lambda v, pages: table_block(v, 'compare'), 'handoff': lambda v, pages: table_block(v, 'handoff'),
                     'proof': proof})


def fill_regions(body, v, pages=None):
    """The marked regions: the template's own text for the homepage (the markers go, the bytes
    between them stay), the variant's copy otherwise. Every region must appear exactly once, and
    room_fig_N and room_cap_N must hold slot N of PAIRS in js/home-opening.js. A variant-only block
    (BLOCKS) is empty in the template and rendered whole for a variant."""
    seen = collections.Counter()
    leaked = []  # (name, bytes) of every non-empty homepage-only slot, checked against the variant page below
    rooms = (v or {}).get('rooms') or []
    drop = bool(rooms) and (v or {}).get('rooms_rest', 'drop') == 'drop'
    inside = {m.group(1): m.group(2) for m in MARK.finditer(body)}
    for i, (key, _, after) in enumerate(HOME_ROOMS):
        if f'data-cap="{key}"><!--variant:room_cap_{i}-->' not in body or f'src="/images/home2/{after}"' not in inside.get(f'room_fig_{i}', ''):
            raise SystemExit(f'templates/home.html: room_fig_{i} and room_cap_{i} must hold slot {i} of PAIRS in js/home-opening.js ({key}, {after})')

    def fill(m):
        name, inner = m.group(1), m.group(2)
        seen[name] += 1
        if name in ROOM_REGIONS:
            return room_region(name, inner, rooms, drop)
        if name in DROPS:
            return inner if v is None else ''
        if name in PAGE_REGIONS_PHONE:
            if v is None:
                return inner
            if inner.count(HERO_WRITE_TAG) != 1:
                raise SystemExit(f'templates/home.html: {name} must hold one {HERO_WRITE_TAG}')
            return inner.replace(HERO_WRITE_TAG, HERO_WRITE_TAG + PHONE_ONLY_ATTR)
        if name in HOME_ONLY:
            if v is not None and inner.strip():
                leaked.append((name, inner.strip()))
            return inner if v is None else ''
        if name in BLOCKS:
            assert inner == '', f'the {name} marker in the template must be empty (the homepage has no {name})'
            if v is None:
                return ''
            if not v.get(name):
                if name in OPTIONAL_BLOCKS:
                    return ''
                raise SystemExit(f"content/variants/{v['id']}.json: {name} is missing")
            return BLOCK_RENDER[name](v, pages or {})
        pair = region_copy(v, name) if v is not None and name in REGIONS else None
        if pair is None:
            return inner
        en, he = pair
        return T(en, he) if name in HTML_REGIONS else T(H.escape(en), H.escape(he))

    body = MARK.sub(fill, body)
    assert set(seen) == set(REGIONS) | ROOM_REGIONS | BLOCKS | DROPS | HOME_ONLY | PAGE_REGIONS | PAGE_REGIONS_PHONE and all(n == 1 for n in seen.values()), f'variant regions in the template: {dict(seen)}'
    assert '<!--variant:' not in body and '<!--/variant:' not in body, 'a variant marker was left in the page'
    for name, inner in leaked:
        assert inner not in body, f"content/variants/{v['id']}.json: the homepage-only {name} slot leaked into the variant page"
    return body


def sized_cols(body):
    """The four service column photos (#services, templates/home.html) get their files' own width and height
    (consultant v2, B.3). css/theme.css sets .col img to width and height 100% with object-fit cover, so nothing looks
    different; the attributes only give the browser the box before the bytes arrive."""
    m = re.search(r'<section class="cols" id="services"[^>]*>.*?</section>', body, re.S)
    assert m, 'no #services section in the template'
    def one(t):
        tag = t.group(0)
        src = re.search(r'\ssrc="(/[^"]+)"', tag)
        return tag if not src or ' width=' in tag else tag.replace(' src="', sc.dims_attr(src.group(1)) + ' src="', 1)
    return body[:m.start()] + re.sub(r'<img\b[^>]*>', one, m.group(0)) + body[m.end():]


def render_home(pages, posts, faq, v=None, variants=()):
    """The homepage, or with v (a loaded variant) the same page with the variant's copy at /<path>/."""
    tmpl = open(TEMPLATE, encoding='utf-8').read()
    # a variant may bring its own project cards (consultant v2, E.1: its projects list, content/pages paths, checked by
    # tools/check_variants.py); the section's heading and markup stay the homepage's
    projects = [pages[s.strip('/')] for s in v['projects']] if v and v.get('projects') else [pages['projects/' + s] for s in PROJECT_ORDER]
    subject = v['mail_subject'] if v else ''
    questions = v['faq'] if v else faq
    fills = {
        'NAV': sc.nav(home=True, own={'#industries': '/#industries'} if v else None, sub=(v['nav_sub_en'], v.get('nav_sub_he', '')) if v else None),  # a variant has no #industries: the homepage's
        'INDUSTRIES': '' if v else industries(variants),
        'PROJECT_CARDS': ''.join(sc.project_card(p, dims=True) for p in projects),  # each photo's own width and height (2026-11-28)
        'ADVISORY_ROWS': advisory_rows(pages, (v.get('advisory_rows') if v else None) or HOME_ROWS),
        # only posts that may fill a card (2026-11-19); each thumbnail with its file's own width and height, as on every
        # other timeline (consultant v2, B.3)
        'TIMELINE': sc.timeline([q for q in posts if sc.card_ok(q)][:6], with_months=False, dims=True),
        'POST_COUNT': str(len(posts)),
        'FAQ': sc.faq_details(questions, first_open=True),
        'INLINE_FORM': sc.inline_form_section(f"/{v['path']}/", mail=sc.mail_href(subject)) if v and v['id'] in INLINE_FORM_VARIANTS else '',
        'FOOTER': sc.footer(home=True, cta=(v['cta_en'], v.get('cta_he', '')) if v else None, subject=subject, form=v is None),
        'MAIL_UI': sc.mail_ui(subject) + '\n' + sc.write_tail(),  # the fallback panel, WRITE_JS and form_js()
        'LANG_JS': sc.LANG_JS,
        'PAGE_JS': sc.PAGE_JS + (('\n' + sc.WM_SUB_JS) if v else ''),  # form_js() comes with write_tail(), once per page
        # the reviews (2026-10-24): since 2026-11-28 on every buyer page too, after the homepage-only home_above_contact
        # slot; filled the same for every page, so SHARED_SECTIONS compares the full bytes
        'REVIEWS': sc.reviews_block(),
        'PH_DATA': ph_data(v),
        'PH_STAGE': ph_stage(page_rooms(v)[0]),
    }
    body = tmpl
    for k, val in fills.items():
        n = body.count('{{' + k + '}}')
        assert n == 1, f'slot {k} appears {n} times in the template'
        body = body.replace('{{' + k + '}}', val)
    assert '{{' not in body, 'unfilled slot'
    body = sized_cols(body)
    body = fill_regions(body, v, pages)
    meta = v['head'] if v else {'title': TITLE, 'description': DESCRIPTION, 'og_title': OG_TITLE, 'og_description': OG_DESC}
    url = f"{SITE}/{v['path']}/" if v else SITE + '/'  # a variant is its own canonical, indexable since 2026-09-28
    # a variant may bring its own preview image (head.og_image, 1200 by 630) and its own first room
    og_image, og_alt = (SITE + meta['og_image'], meta['og_image_alt']) if meta.get('og_image') else (OG_IMAGE, OG_IMAGE_ALT)
    rooms = page_rooms(v)  # slot 0 is the first pair either way: the variant's own first room, or the homepage's p3
    head = sc.head(meta['title'], meta['description'], url, og_title=meta['og_title'], og_desc=meta['og_description'],
                   og_image=og_image, og_card_dims=True, og_image_alt=og_alt, lang='en', ld=[sc.faq_schema(questions)] + (variant_schema(v, url, meta) if v else []),
                   noindex=False, extra=preload(rooms[0]['b'], rooms[0]['a'], phone=True) + ('' if v else SPECULATION_RULES))
    return sc.undash_html(head + body)  # the shared dash sanitizer (site_chrome), before the checks in page_problems


def variant_schema(v, url, meta):
    """A variant's Service (provider: the entity's #org, content/entity.json) and its BreadcrumbList:
    Home, then the page (2026-11-28; until then THEODORA, Who I work with at /#industries, the page)."""
    sv = v['service']
    area = [{'@type': 'City', 'name': 'New York'} if a == 'New York City' else {'@type': 'State', 'name': 'New Jersey'} if a == 'New Jersey'
            else {'@type': 'City', 'name': a} for a in sv['area_served']]
    service = {'@context': 'https://schema.org', '@type': 'Service', '@id': url + '#service', 'name': v['intro']['h1_en'],
               'serviceType': sv['service_type'], 'description': meta['description'], 'url': url,
               'provider': {'@id': SITE + '/#org'},  # by reference: the one full ProfessionalService is the site-wide node
               'audience': {'@type': 'BusinessAudience', 'audienceType': sv['audience']}, 'areaServed': area}
    name = dict((i, en) for i, en, _ in INDUSTRIES).get(v['id'], v['intro']['h1_en'])
    # Two steps since 2026-11-28: Home, then the page. The middle step was the homepage's #industries section, and a
    # breadcrumb item is a page, never a fragment.
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': name, 'item': url}]}
    return [service, crumbs]


# ---------------------------------------------------------------- the business pages, C1 (2026-12-09)
# Ron approved the C1 layout for the six business pages on 2026-12-09 (site-rules B5, the business LP v2 row): hero,
# opener with the operations strip, a three-space walk, before and after, seven steps, the usual way against a curator
# as a table, five questions, guides, and the close with Stav's portrait in black and white. Each
# content/variants/<id>.json now renders through render_business() into templates/business.html (the section order),
# styled by css/business.css on top of the shared theme; the homepage keeps templates/home.html and render_home(),
# byte for byte. The copy comes only from the JSON (content/VARIANT-SPEC.md); the shared nav, footer base, FAQ details,
# schema, mail fallback, the hotels inline form and the scripts come from site_chrome, as on every page.
BUSINESS_TEMPLATE = sc.rel('templates', 'business.html')
BUSINESS_CSS = '/css/business.css?v=STAMP'
BUSINESS_PORTRAIT = ('/images/stav-portrait.jpg', 508, 430, 'Stav Theodor, art curator and advisor, founder of THEODORA')
BUSINESS_FAQ_H2 = 'What people ask before they write.'
BUSINESS_BA_HINT = 'Drag to see the space before and after.'
BUSINESS_WRITE = 'Write to Stav'
# The before and after range (the only script C1 adds; the nav bar after the first scroll is PAGE_JS's, as everywhere)
BUSINESS_JS = '''<script>
(function () {
  var ba = document.getElementById('ba');
  if (!ba) { return; }
  var range = ba.querySelector('.c-ba-range');
  var update = function () {
    var v = Number(range.value);
    ba.style.setProperty('--p', v + '%');
    range.setAttribute('aria-valuetext', v + ' percent after');
  };
  range.addEventListener('input', update);
  update();
})();
</script>'''
# The blocks every business page carries, each a section id the built page shows exactly once
BUSINESS_SECTIONS = ('top', 'opener', 'walk', 'before-after', 'steps', 'compare', 'faq', 'guides', 'stav')


def rich(s):
    """A field that may carry a site link (<a href="/...">, tools/check_variants.py h): the text escaped, the link kept."""
    return sc.faq_answer_html(s)


def en(s):
    return T(H.escape(s), '')


def en_rich(s):
    return T(rich(s), '')


def guide_label(page):
    """A guide card's text: the linked page's own title up to its colon (or ', and'), as the approved copy writes it."""
    return re.split(r':|, and ', page['title_en'], maxsplit=1)[0].strip()


def business_hero(v):
    r = v['rooms'][0]
    return f'''<section class="c-hero" id="top" aria-labelledby="h1">
  <figure class="c-hero-fig" style="--fx:{pct(r['fx'])}">
    <img src="/images/home2/{H.escape(r['a'], quote=True)}" width="{r['w']}" height="{r['h']}" {sc.img_alt(r['alt_en'])} fetchpriority="high" decoding="async">
    <figcaption class="c-hero-cap">{en(r['cap_en'])}</figcaption>
  </figure>
  <div class="c-hero-copy">
    <p class="c-kicker">{en(v['intro']['eyebrow_en'])}</p>
    <p class="c-hero-lines serif"><span id="l1">{en(v['hero']['l1_en'])}</span> <span id="l2">{en(v['hero']['l2_en'])}</span></p>
    <h1 class="c-h1" id="h1">{en(v['intro']['h1_en'])}</h1>
    <a class="c-btn" href="{sc.WRITE_PATH}" data-write data-loc="hero">{en(BUSINESS_WRITE)}</a>
  </div>
</section>'''


def business_opener(v):
    o = v['opener']
    ops = ''.join(f'\n    <li><strong>{en(i["label_en"])}</strong> <span>{en_rich(i["line_en"])}</span></li>' for i in o['ops'])
    return f'''
<section class="c-open c-wrap" id="opener" aria-labelledby="open-h">
  <div class="c-open-grid">
    <h2 class="c-open-line serif" id="open-h">{en(v['intro']['line_en'])}</h2>
    <p class="c-open-answer">{en(o['answer_en'])}</p>
  </div>
  <ul class="c-ops">{ops}
  </ul>
</section>'''


def business_walk(v):
    w = v['walk']
    panels = ''
    for p in w['panels']:
        r = v['rooms'][p['room']]
        lines = ''.join(f'\n        <li>{en(x)}</li>' for x in p['lines_en'])
        panels += f'''
    <li class="c-panel">
      <figure>
        <div class="c-frame"><img src="/images/home2/{H.escape(r['a'], quote=True)}" width="{r['w']}" height="{r['h']}" style="--fx:{pct(r['fx'])}" {sc.img_alt(r['alt_en'])} loading="lazy" decoding="async"></div>
        <figcaption>{en(p['cap_en'])}</figcaption>
      </figure>
      <h3 class="c-h3 serif">{en(p['h3_en'])}</h3>
      <ul class="c-lines">{lines}
      </ul>
    </li>'''
    after = f'\n  <p class="c-after">{en_rich(w["after_en"])}</p>' if w.get('after_en') else ''
    return f'''
<section class="c-walk c-wrap" id="walk" aria-labelledby="walk-h">
  <div class="c-head">
    <p class="c-kicker">{en(w['eyebrow_en'])}</p>
    <h2 class="c-h2 serif" id="walk-h">{en(w['h2_en'])}</h2>
    <p class="c-lead">{en_rich(w['lead_en'])}</p>
  </div>
  <ol class="c-panels">{panels}
  </ol>{after}
</section>'''


def business_before_after(v):
    b = v['before_after']
    key = b['space']
    s = sc.spaces()[key]
    sizes = '(min-width: 1680px) 1320px, (min-width: 1240px) 1040px, 92vw'
    img = lambda side, alt, cls='': (f'<img{cls} src="{sc.space_src(key, side)}" srcset="{sc.space_srcset(key, side)}" sizes="{sizes}" '
                                     f'width="{s["w"]}" height="{s["h"]}" {sc.img_alt(alt)} loading="lazy" decoding="async">')
    return f'''
<section class="c-ba-sec c-wrap" id="before-after" aria-label="Before and after">
  <figure class="c-ba" id="ba" style="--p:50%;--fx:{pct(s['fx'])}">
    <div class="c-ba-stage">
      {img('before', sc.ba_before_alt(key)[0], ' class="c-ba-before"')}
      <div class="c-ba-after">
        {img('after', s['alt_en'])}
      </div>
      <input class="c-ba-range" type="range" min="0" max="100" value="50" step="1" aria-label="{BUSINESS_BA_HINT}" aria-valuetext="50 percent after">
      <div class="c-ba-handle" aria-hidden="true"><span class="c-ba-grip"></span></div>
    </div>
    <figcaption class="c-ba-cap">{en(b['cap_en'])} {T(BUSINESS_BA_HINT, '', cls='c-ba-hint')}</figcaption>
  </figure>
</section>'''


def business_steps(v):
    st = v['steps']
    items = ''.join(f'\n    <li><h3>{en(i["h3_en"])}</h3> <p>{en(i["p_en"])}</p></li>' for i in st['items'])
    return f'''
<section class="c-steps c-wrap" id="steps" aria-labelledby="steps-h">
  <div class="c-steps-head">
    <p class="c-kicker">{en(st['eyebrow_en'])}</p>
    <h2 class="c-h2 serif" id="steps-h">{en(st['h2_en'])}</h2>
    <p class="c-lead">{en_rich(st['lead_en'])}</p>
  </div>
  <ol class="c-steplist">{items}
  </ol>
</section>'''


def business_compare(v):
    c = v['compare']
    cols = [c['cols'][k + '_en'] for k in TABLE_COLS['compare']]
    head = ''.join(f'<th scope="col">{en(x)}</th>' for x in cols)
    rows = ''.join(
        f'\n        <tr><th scope="row">{en(r["aspect_en"])}</th>'
        f'<td data-label="{H.escape(cols[1], quote=True)}">{en(r["usual_en"])}</td>'
        f'<td data-label="{H.escape(cols[2], quote=True)}">{en(r["curator_en"])}</td></tr>' for r in c['rows'])
    return f'''
<section class="c-compare c-wrap" id="compare" aria-labelledby="compare-h">
  <div class="c-steps-head">
    <p class="c-kicker">{en(c['eyebrow_en'])}</p>
    <h2 class="c-h2 serif" id="compare-h">{en(c['h2_en'])}</h2>
    <p class="c-lead">{en(c['intro_en'])}</p>
  </div>
  <div>
    <table class="c-table">
      <colgroup><col class="c-col-aspect"><col><col></colgroup>
      <thead><tr>{head}</tr></thead>
      <tbody>{rows}
      </tbody>
    </table>
  </div>
</section>'''


def business_proof(v):
    """Hotels: the hospitality work as quiet text, each name linking its project page (no photos, 2026-12-09)."""
    p = v.get('proof')
    if not p:
        return ''
    items = ''.join(f'\n    <li><a href="{H.escape(i["href"], quote=True)}">{en(i["name_en"])}</a>. {en(i["line_en"])}</li>' for i in p['items'])
    return f'''

<section class="c-proof c-wrap" id="proof" aria-labelledby="proof-h">
  <div class="c-head">
    <p class="c-kicker">{en(p['eyebrow_en'])}</p>
    <h2 class="c-h2 serif" id="proof-h">{en(p['h2_en'])}</h2>
    <p class="c-lead">{en(p['line_en'])}</p>
  </div>
  <ul class="c-proof-list">{items}
  </ul>
</section>'''


def business_faq(v):
    """The five questions: the shared details.qa markup with the full answer in the HTML, the first open, the FAQPage
    schema from the same list (sc.faq_schema), so tools/check_site.py faq compares them word for word."""
    return f'''
<section class="c-faq c-wrap" id="faq" aria-labelledby="faq-h">
  <div class="c-faq-grid">
  <h2 class="c-h2 serif" id="faq-h">{en(BUSINESS_FAQ_H2)}</h2>
  <div class="qas">{sc.faq_details(v['faq'], first_open=True)}
  </div>
  </div>
</section>'''


def business_guides(v, pages):
    cards = []
    for g in v['guides']:
        page = pages.get(g.strip('/'))
        if page is None or not os.path.exists(sc.rel(g.strip('/'), 'index.html')):
            raise SystemExit(f"content/variants/{v['id']}.json: guide {g} is not a built page (run python3 tools/check_variants.py)")
        cards.append(f'\n    <a href="/{g.strip("/")}/">{en(guide_label(page))}</a>')
    n3 = ' n3' if len(cards) == 3 else ''
    return f'''
<section class="c-guides c-wrap" id="guides" aria-labelledby="guides-h">
  <div class="c-guides-head">
    <div><p class="c-kicker">{en('Guides')}</p><h2 class="c-h2 serif" id="guides-h">{en(v['guides_heading_en'])}</h2></div>
    <a class="arrow" href="{sc.GUIDES_INDEX}"><span class="ln"></span>{en(sc.GUIDES_ALL[0])}</a>
  </div>
  <div class="c-guide-list{n3}">{''.join(cards)}
  </div>
</section>'''


def business_close(v):
    c = v['close']
    src, w, h, alt = BUSINESS_PORTRAIT
    return f'''
<section class="c-close c-wrap" id="stav" aria-labelledby="close-h">
  <div class="c-close-grid">
    <figure class="c-portrait">
      <img src="{src}" width="{w}" height="{h}" {sc.img_alt(alt)} loading="lazy" decoding="async">
    </figure>
    <div class="c-close-ask">
      <p class="c-who">{en_rich(c['bio_en'])}</p>
      <h2 class="c-close-line serif" id="close-h">{en(v['cta_en'])}</h2>
      <p class="c-close-body">{en_rich(c['body_en'])}</p>
      <p class="c-work">{en_rich(v['work_line_en'])}</p>
      <a class="c-btn c-btn-lg" href="{sc.WRITE_PATH}" data-write data-loc="cta">{en(BUSINESS_WRITE)}</a>
    </div>
  </div>
</section>'''


def render_business(pages, v):
    """A business page (C1): the JSON's copy in templates/business.html, the shared head, nav, footer base and scripts."""
    subject = v['mail_subject']
    url = f"{SITE}/{v['path']}/"
    fills = {
        'NAV': sc.nav(home=False, own={'#faq': '#faq'}, sub=(v['nav_sub_en'], '')),
        'HERO': business_hero(v),
        'OPENER': business_opener(v),
        'WALK': business_walk(v),
        'BEFORE_AFTER': business_before_after(v),
        'STEPS': business_steps(v),
        'COMPARE': business_compare(v),
        'PROOF': business_proof(v),
        'FAQ': business_faq(v),
        'GUIDES': business_guides(v, pages),
        'INLINE_FORM': sc.inline_form_section(f"/{v['path']}/", mail=sc.mail_href(subject)) if v['id'] in INLINE_FORM_VARIANTS else '',
        'CLOSE': business_close(v),
        # the footer's base only (quiet, as /contact/ and /about/ carry it): the page's own close is its closing block
        'FOOTER': sc.footer(quiet=True, subject=subject),
        'MAIL_UI': sc.mail_ui(subject),
        'SCRIPTS': '\n'.join((sc.write_tail(), sc.LANG_JS, sc.PAGE_JS, sc.WM_SUB_H1_JS, BUSINESS_JS, sc.SPECULATION_RULES)),
    }
    body = open(BUSINESS_TEMPLATE, encoding='utf-8').read()
    for k, val in fills.items():
        n = body.count('{{' + k + '}}')
        assert n == 1, f'slot {k} appears {n} times in templates/business.html'
        body = body.replace('{{' + k + '}}', val)
    assert '{{' not in body, 'unfilled slot in templates/business.html'
    meta = v['head']
    og_image, og_alt = (SITE + meta['og_image'], meta['og_image_alt']) if meta.get('og_image') else (OG_IMAGE, OG_IMAGE_ALT)
    r0 = v['rooms'][0]
    extra = (f'<link rel="preload" as="image" href="/images/home2/{H.escape(r0["a"], quote=True)}" type="image/webp" fetchpriority="high">\n'
             f'<link rel="stylesheet" href="{BUSINESS_CSS}">\n')
    head = sc.head(meta['title'], meta['description'], url, og_title=meta['og_title'], og_desc=meta['og_description'],
                   og_image=og_image, og_card_dims=True, og_image_alt=og_alt, lang='en',
                   ld=[sc.faq_schema(v['faq'])] + variant_schema(v, url, meta), noindex=False, extra=extra)
    return sc.undash_html(head + sc.body_open('en') + body)


def business_problems(out, name):
    """What stops a business page from being written: a dash, a C1 block missing or repeated, a homepage-only section,
    not exactly one h1, a robots tag, no self canonical, no mail fallback with its subject."""
    problems = []
    if sc.dash_leftovers(out):
        problems.append(f'em or en dash in {name}: {sc.dash_leftovers(out)[:2]!r}')
    for sid in BUSINESS_SECTIONS:
        n = out.count(f'id="{sid}"')
        if n != 1:
            problems.append(f'{name}: the #{sid} block appears {n} times, expected once')
    for sid in VARIANT_ABSENT + ('ph-stage', 'gl', 'hero'):
        if f'id="{sid}"' in out:
            problems.append(f'{name} carries #{sid}, a homepage-only section')
    if len(re.findall(r'<h1\b', out)) != 1:
        problems.append(f'{name}: not exactly one h1')
    if 'name="robots"' in out:
        problems.append(f'{name} carries a robots meta tag; buyer pages are indexable (Ron, 2026-09-28)')
    if f'<link rel="canonical" href="{SITE}/' not in out:
        problems.append(f'{name} has no self canonical')
    if 'data-subject="' not in out:
        problems.append(f'{name}: no mail fallback panel with its subject (data-subject)')
    return problems


def section(page, sid):
    m = re.search(r'<section\b[^>]*\bid="' + sid + r'"[^>]*>.*?</section>', page, re.S)
    return m.group(0) if m else None


def page_problems(out, name, home=None, own_cards=False):
    """What stops a page from being written. With home (the rendered homepage), out is a variant:
    it must also be indexable (since 2026-09-28) and carry the shared sections exactly as the homepage does."""
    problems = stage_problems(out, name)
    if sc.dash_leftovers(out):
        problems.append(f'em or en dash in {name}: {sc.dash_leftovers(out)[:2]!r}')
    # no twin count: the homepage and the buyer pages are English only since 2026-11-29 (their sources carry no Hebrew)
    for anchor in ANCHORS:
        if f'id="{anchor}"' not in out and not (home is not None and anchor in VARIANT_ABSENT):
            problems.append(f'anchor #{anchor} missing')
    if home is None and HERO_WRITE_TAG + PHONE_ONLY_ATTR in out:
        problems.append(f'{name}: the homepage shows its Write to Stav link on every screen, never with{PHONE_ONLY_ATTR}')
    if home is not None:
        for sid in VARIANT_ABSENT:
            if f'id="{sid}"' in out or f'href="#{sid}"' in out:
                problems.append(f'{name} still carries #{sid} or a link to it (a homepage-only section)')
        hw = re.search(r'<!--variant:hero_write-->(.*?)<!--/variant:hero_write-->', open(TEMPLATE, encoding='utf-8').read(), re.S)
        mine = hw.group(1).replace(HERO_WRITE_TAG, HERO_WRITE_TAG + PHONE_ONLY_ATTR) if hw else None
        if not mine or out.count(sc.undash_html(mine)) != 1 or out.count(HERO_WRITE_TAG) != 1:
            problems.append(f"{name} must carry the homepage's first-screen Write to Stav link once, phone only (data-phone-only)")
        if 'name="robots"' in out:
            problems.append(f'{name} carries a robots meta tag; buyer variants are indexable (Ron, 2026-09-28)')
        if f'<link rel="canonical" href="{SITE}/' not in out:
            problems.append(f'{name} has no self canonical')
        for sid in SHARED_SECTIONS:
            mine, theirs = section(out, sid), section(home, sid)
            if sid == 'projects' and own_cards and mine and theirs:  # its own cards: everything but the grid's cards
                mine, theirs = (re.sub(r'<div class="grid3">.*</div>', '', x, flags=re.S) for x in (mine, theirs))
            if mine is None or mine != theirs:
                problems.append(f'section #{sid} differs from the homepage')
    return problems


OLD_PATHS = {  # Squarespace-era addresses that still rank or sit in old links: one consistent stub each
    'questions': (SITE + '/#faq', 'Questions people ask before they write | THEODORA'),
    # Dead addresses still requested (Ron, 2026-09-30): the old Squarespace /services, /portfolio and /blog, and a
    # retired Art Radar slug. Each forwards to its nearest live page, noindex, in no sitemap.
    'services': (SITE + '/advisory/', 'Art advisory, answered plainly · THEODORA'),
    'portfolio': (SITE + '/projects/', 'Projects · THEODORA'),
    'blog': (SITE + '/radar/', 'Art Radar, every post · THEODORA'),
    'radar/what-to-see-july-2026': (SITE + '/radar/', 'Art Radar, every post · THEODORA'),
    # Old Wix addresses on Google's 404 list (Nov 1 2026 report, R5): noindex, each to its nearest live page. There are
    # four Tel Aviv projects and nothing says which one the old page was, so it goes to the projects hub.
    'press': (SITE + '/about/', 'About THEODORA | Art Advisor Stav Theodor, Tenafly NJ'),
    'work-1/tel-aviv-apartment': (SITE + '/projects/', 'Projects · THEODORA'),
}  # /contact/ left this list on 2026-09-29, and /about/ the same day: both are real pages now (build-site-pages.py)
# Pages merged into another (Ron's SEO brief, 2026-09-29, P1.5): the same stub without noindex, so the instant refresh
# reads as a permanent redirect. GitHub Pages sends no server 301; move this to a real 301 if the hosting ever allows one.
# The old Squarespace team pages /our-team/ and /our-team-1/ forward to the real /about/ page since 2026-09-29 (they went
# to /#about before), the same way: canonical /about/, instant refresh, a visible link, no noindex, in no sitemap.
MERGED_PATHS = {
    'designers': (SITE + '/for-designers/', 'Art Consultant for Interior Designers · THEODORA'),
    'our-team': (SITE + '/about/', 'About THEODORA | Art Advisor Stav Theodor, Tenafly NJ'),
    'our-team-1': (SITE + '/about/', 'About THEODORA | Art Advisor Stav Theodor, Tenafly NJ'),
    # Merged into the cost page as its H2 "Is an art advisor worth it for one or two pieces?" (answers wave, C-3,
    # Ron 2026-09-30); its content/pages JSON is gone, so this stub is the only file build.py writes at that address.
    'advisory/is-an-art-advisor-worth-it-for-one-piece': (SITE + '/advisory/what-does-an-art-advisor-cost/#is-an-art-advisor-worth-it-for-one-or-two-pieces',
                                                          'What Does an Art Advisor Cost? Usually Less · THEODORA'),
    # Old Wix project addresses on Google's 404 list (Nov 1 2026 report, R5) whose project has its own page now: canonical
    # and instant refresh, no noindex, so old signals consolidate. The brief lists one Herzliya Pituach project.
    'work-1/luxury-home-in-hertzliya-pituch': (SITE + '/projects/herzliya-pituach-sea-view-apartment/', 'Herzliya Pituach, Sea View Apartment · THEODORA'),
    'work-1/st-regis-amman-jordan': (SITE + '/projects/hotels-and-hospitality-collections/', 'Hotels and Hospitality Collections · THEODORA'),
}


def write_redirects(pages):
    """/2/ was the second homepage while it was being approved, and the old Squarespace paths
    still get visitors. Every address forwards: canonical, meta refresh, location.replace, noindex."""
    targets = {'2/index.html': SITE + '/', '2/projects/index.html': SITE + '/projects/', '2/radar/index.html': SITE + '/radar/'}
    for path in pages:
        if path.startswith('projects/'):
            targets[f'2/{path}/index.html'] = f'{SITE}/{path}/'
    for rel_path, target in targets.items():
        sc.write(rel_path, sc.redirect_stub(target))
    for d, (target, title) in OLD_PATHS.items():
        sc.write(f'{d}/index.html', sc.redirect_stub(target, title))
    for d, (target, title) in MERGED_PATHS.items():
        sc.write(f'{d}/index.html', sc.redirect_stub(target, title, noindex=False))
    return sorted(targets) + sorted(f'{d}/index.html' for d in list(OLD_PATHS) + list(MERGED_PATHS))


def write_variants(pages, posts, faq, home):
    """Every variant at <path>/index.html, or none: all are rendered and checked before the first is
    written. A variant never overwrites a file that is not a variant page (one without data-subject)."""
    ready = []
    for v in load_variants(faq):
        rel_path = f"{v['path']}/index.html"
        out = render_business(pages, v)  # the C1 layout since 2026-12-09 (render_business above)
        problems = business_problems(out, rel_path)
        full = sc.rel(rel_path)
        if os.path.exists(full) and 'data-subject="' not in open(full, encoding='utf-8').read():
            problems.append(f'{rel_path} exists and is not a variant page')
        if problems:
            raise SystemExit(f'{rel_path} NOT written, and no variant was: ' + '; '.join(problems))
        ready.append((rel_path, out))
    for rel_path, out in ready:
        sc.write(rel_path, out)
    return [rel_path for rel_path, _ in ready]


def main():
    sc.guard_index()
    pages = load_pages()
    _, posts = sc.read_posts()
    faq = sc.load_faq()
    unknown = set(HL_TOP) - {'home'} - {v['id'] for v in load_variants(faq)}
    if unknown:
        raise SystemExit(f'build-home.py HL_TOP names no page: {sorted(unknown)}')
    out = render_home(pages, posts, faq, variants=load_variants(faq))
    problems = page_problems(out, 'index.html')
    if problems:
        raise SystemExit('index.html NOT written: ' + '; '.join(problems))
    sc.write('index.html', out)
    stubs = write_redirects(pages)
    print(f'wrote index.html ({len(posts)} posts, timeline shows {min(6, len(posts))}, {len(faq)} questions) and {len(stubs)} redirect stubs (/2/, the old Squarespace paths, /designers/)')
    written = write_variants(pages, posts, faq, out)
    print(f'wrote {len(written)} buyer variant(s) from content/variants/' + (': ' + ', '.join('/' + p[:-len('index.html')] for p in written) if written else ''))


if __name__ == '__main__':
    main()
