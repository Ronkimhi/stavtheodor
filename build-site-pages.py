#!/usr/bin/env python3
"""
Renders content/pages/*.json into standalone bilingual pages at /<path>/index.html
(advisory, projects, partners, guide, the two local landing pages and the town and county pages), plus the hub pages
/advisory/ and /projects/,
in the site's one theme (css/theme.css) with the shared chrome (site_chrome.py).
Every page must first pass tools/check_pages.py; a failure stops the build before anything is written.
Then runs build-post-pages.py (radar/<slug>/ and the archive). The sitemaps are
written afterwards by tools/build_sitemap.py.
Idempotent. Run from the repo root, or just run python3 build.py.
"""
import glob, json, os, re, sys, html as H, subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_chrome as sc
import lighting  # the art lighting planner (content/lighting/, 2026-11-29): a page JSON's planner key
from site_chrome import SITE, T

KICKER_HE = {
    "Art advisory": "ייעוץ אמנות", "Project": "פרויקט", "Working together": "עבודה משותפת",
    "Guide": "מדריך", "For partners": "לשותפים", "THEODORA": "THEODORA",
    'Private residence': 'בית פרטי',
    'Private residence, Tel Aviv': 'בית פרטי, תל אביב',
    'Bauhaus residence, Tel Aviv': 'בית באוהאוס, תל אביב',
    'Private residence, Closter, New Jersey': "בית פרטי, קלוסטר, ניו ג'רזי",
    'Hospitality': 'אירוח',
    'Private villa, Hod Hasharon': 'וילה פרטית, הוד השרון',
    'Renovated Bauhaus home, Tel Aviv': 'בית באוהאוס משופץ, תל אביב',
    'Exhibition': 'תערוכה',
    'Private residence, Manhattan': 'בית פרטי, מנהטן',
    'Sea view villa, Caesarea': 'וילה עם נוף לים, קיסריה',
}
SECTION_KICKER = {"advisory": "Art advisory", "projects": "Project", "partners": "Working together", "guide": "Guide", "local": "Art curator"}
SECTION_KICKER_HE = {"advisory": "ייעוץ אמנות", "projects": "פרויקט", "partners": "עבודה משותפת", "guide": "מדריך", "local": "אוצרת אמנות"}
# Breadcrumb parents. The two local landing pages (/art-curator-new-jersey/, /art-curator-new-york/,
# section "local", added 2026-09-26) sit under /advisory/ in the breadcrumb and open the advisory hub.
# The guides sat under /advisory/ from 2026-09-29 (Fable's guide design). Since 2026-10-01 they have their own index,
# /guide/ (GUIDE_INDEX below): the visible trail reads Home, Guides, the guide, and the BreadcrumbList the same names.
CRUMB_NAME = {"advisory": "Advisory", "local": "Advisory", "projects": "Projects", "partners": "Working together", "guide": "Guides"}
CRUMB_DIR = {"advisory": "advisory", "local": "advisory", "projects": "projects", "guide": "guide"}
GUIDE_CRUMB_HUB = ("Guides", "מדריכים")  # the middle step of a guide's trail, visible (guide_crumbs) and in its BreadcrumbList
# The service area in every Service block (Ron's SEO brief, 2026-09-29): the entity's own areaServed. Tel Aviv
# stays in the copy and on the project pages but never in an areaServed.
DEFAULT_AREA = [{"@type": "City", "name": "Tenafly, New Jersey"}, {"@type": "AdministrativeArea", "name": "Bergen County, New Jersey"},
                {"@type": "State", "name": "New Jersey"}, {"@type": "City", "name": "New York City"},
                {"@type": "State", "name": "California"}, {"@type": "AdministrativeArea", "name": "Westchester County, New York"}]
# The town and county pages (section "area": /art-consultant-tenafly-nj/ and /art-advisor-bergen-county/, Ron's SEO brief,
# 2026-09-29, P1.2 and P1.3; /art-advisor-westchester-ny/ since the answers wave, 2026-09-30). Their JSON carries its
# own schema and path: `breadcrumb` (the visible trail and the
# BreadcrumbList, [name, path] per step, the page itself last), `service` (the Service node: name,
# serviceType, areaServed, audience, description) and `og_title`; `cta_sub_en`/`cta_sub_he` add a line under the CTA,
# which also links /contact/. The FAQPage carries an @id, and its answers are the visible text, tags stripped.
CTA_EN = "Tell me about the space: the walls, the light, the timeline. I will tell you what I see."
CTA_HE = "ספרו לי על החלל: הקירות, האור, לוח הזמנים. אספר לכם מה אני רואה."
MAIL = f"mailto:{sc.EMAIL}"


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def lazy_images(body):
    """The reading column's figures sit below the fold: lazy and async unless the JSON says otherwise
    (2026-09-26, speed pass). The hero image above the text stays eager."""
    return re.sub(r'<img(?![^>]*\bloading=)([^>]*?)\s*/?>', r'<img\1 loading="lazy" decoding="async">', body or '')


def sized_images(body):
    """Every image in a project page's reading column gets its file's own width and height (consultant v2, B.2): the
    prose CSS sets width 100% and height auto, so the photo looks the same, and its box is reserved before the bytes
    arrive, so nothing below it moves while it loads (the layout shift on the project pages). An img that already has
    a width keeps it."""
    def one(m):
        tag = m.group(0)
        src = re.search(r'\ssrc="(/[^"]+)"', tag)
        if not src or re.search(r'\swidth=', tag):
            return tag
        return re.sub(r'\s*/?>$', sc.dims_attr(src.group(1)) + '>', tag)
    return re.sub(r'<img\b[^>]*>', one, body or '')


def snippet(s, n=165):
    """Short Hebrew card blurb. The JSON carries no Hebrew meta_description, so the
    Hebrew lead is trimmed at a sentence or word boundary instead."""
    t = strip_tags(s)
    if len(t) <= n:
        return t
    cut = t[:n]
    for sep in (". ", "? ", "! "):
        i = cut.rfind(sep)
        if i > n * 0.5:
            return cut[:i + 1]
    i = cut.rfind(" ")
    return (cut[:i] if i > 0 else cut).rstrip(",;:") + "..."


def load_pages():
    pages = []
    for f in sorted(glob.glob("content/pages/*.json")):
        p = json.load(open(f, encoding="utf-8"))
        p["_file"] = f
        p["slug"] = p["path"].strip("/").split("/")[-1]
        pages.append(p)
    return pages


def kickers(p):
    kicker = p.get("kicker", SECTION_KICKER.get(p["section"], "THEODORA"))
    kicker_he = p.get("kicker_he", KICKER_HE.get(kicker, SECTION_KICKER_HE.get(p["section"], "THEODORA")))
    return kicker, kicker_he


def ld_area(p, url):
    """A town or county page: its Service, its BreadcrumbList and its FAQPage, as the brief writes them."""
    sv = p["service"]
    service = {"@type": "Service", "@id": url + "#service", "name": sv["name"], "serviceType": sv["serviceType"], "url": url,
               "provider": {"@id": SITE + "/#org"}, "areaServed": sv["areaServed"]}
    if sv.get("audience"):
        service["audience"] = sv["audience"]
    service["description"] = sv["description"]
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": en, "item": SITE + step[-1]} for i, (en, *step) in enumerate(p["breadcrumb"])]}
    ld = [service, crumbs]
    if p.get("faq"):
        ld.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q["q_en"], "acceptedAnswer": {"@type": "Answer", "text": strip_tags(q["a_en"])}} for q in p["faq"]]})
    return ld


def crumbs_html(p):
    """The visible breadcrumb of a town or county page, in place of the eyebrow: every step but the last is a link."""
    steps = []
    for i, (en, path) in enumerate(p["breadcrumb"]):  # [name, path] per step: English only since 2026-11-29
        label = T(H.escape(en), "")
        steps.append(f'<a href="{path}">{label}</a>' if i < len(p["breadcrumb"]) - 1 else f'<span aria-current="page">{label}</span>')
    sep = ' <span class="sep" aria-hidden="true">/</span> '
    return f'<nav class="eyebrow crumbs" aria-label="Breadcrumb">{sep.join(steps)}</nav>'


def jpeg_dims(path):
    """(width, height) of a baseline or progressive JPEG on disk, read from its SOF marker; None if unreadable."""
    try:
        data = open(path, "rb").read()
    except OSError:
        return None
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF:
        m, n = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if m in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + n
    return None


def guide_image_ld(p, url, og):
    """A guide's Article images (2026-10-10, SEO and AIO pass on the guide photos): the link preview as an ImageObject
    with its real size, and for a guide that opens on a before/after proposal the after image too, which is also the
    page's primaryImageOfPage (mainEntityOfPage becomes the WebPage node it belongs to). Every url is a file in the repo
    (check_site's schema gate resolves it)."""
    imgs = []
    d = jpeg_dims(og[len(SITE) + 1:]) if og.startswith(SITE + "/") and og.endswith(".jpg") else None
    if d:
        imgs.append({"@type": "ImageObject", "url": og, "width": d[0], "height": d[1]})
    ba = p.get("before_after")
    if not ba:
        return {"image": imgs or og}
    s = sc.spaces()[ba]
    after = {"@type": "ImageObject", "url": SITE + sc.space_src(ba, "after"), "width": s["w"], "height": s["h"],
             "caption": s["alt_en"]}
    if imgs:
        imgs[0]["caption"] = s["alt_en"]
    return {"image": [after] + imgs,
            "mainEntityOfPage": {"@type": "WebPage", "@id": url, "url": url, "primaryImageOfPage": after}}


def ld_blocks(p, url, og):
    if p["section"] == "area":
        return ld_area(p, url)
    date = p.get("date", "2026-09-04")
    main = {
        "@context": "https://schema.org",
        "@type": p.get("schema_type", "WebPage"),
        "name": p["title_en"], "headline": p["title_en"],
        "description": p["meta_description"],
        "url": url, "mainEntityOfPage": url,
        "inLanguage": ["en", "he"],
        "datePublished": date, "dateModified": p.get("date_modified", date),
        "image": og,
        # Stav and THEODORA are defined once per page, in the site-wide nodes (content/entity.json); here by @id only
        "author": {"@id": SITE + "/#stav"},
        "publisher": {"@id": SITE + "/#org"},
    }
    if p.get("schema_type") == "Service":
        # provider is the entity itself (content/entity.json, @id #org, on every page), by reference only
        main.update({"provider": {"@id": SITE + "/#org"},
                     "areaServed": p.get("area_served") or DEFAULT_AREA, "serviceType": p.get("service_type", "Art advisory")})
    if p["section"] == "guide":  # the byline's author: the site-wide Person by @id only (its url is /about/, content/entity.json)
        main.update(guide_image_ld(p, url, og))
    main.update(p.get("schema_extra", {}))
    lead = [main]
    if p["section"] == "local" and main["@type"] == "Service":
        # The two state pages (/art-curator-new-jersey/, /art-curator-new-york/, 2026-11-28): the Service keeps only
        # Service properties; the page's own facts (headline, dates, author, publisher, language) sit on a WebPage
        # whose mainEntity is the Service, by @id.
        page_keys = ("headline", "datePublished", "dateModified", "author", "publisher", "inLanguage")
        service = {k: v for k, v in main.items() if k not in page_keys and k != "mainEntityOfPage"}
        service["@id"] = url + "#service"
        webpage = {"@context": "https://schema.org", "@type": "WebPage", "@id": url, "url": url, "name": main["name"],
                   **{k: main[k] for k in page_keys if k in main}, "isPartOf": {"@id": SITE + "/#site"},
                   "mainEntity": {"@id": url + "#service"}}
        lead = [service, webpage]
    # A guide's BreadcrumbList uses the names of its visible trail (guide_crumbs(): Home, Guides, crumb_en or the
    # title; 2026-09-30 SEO fixes); the other sections keep THEODORA, the hub name and the title.
    guide = p["section"] == "guide"
    crumbs = [{"@type": "ListItem", "position": 1, "name": "Home" if guide else "THEODORA", "item": SITE + "/"}]
    if p["section"] in CRUMB_DIR:  # sections with a hub page get a middle crumb (the guides: Guides, /guide/); partners go straight to the page
        crumbs.append({"@type": "ListItem", "position": 2, "name": GUIDE_CRUMB_HUB[0] if guide else CRUMB_NAME[p["section"]],
                       "item": SITE + "/" + CRUMB_DIR[p["section"]] + "/"})
    crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1,
                   "name": (p.get("crumb_en") or p["title_en"]) if guide else p["title_en"], "item": url})
    ld = lead + [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": crumbs}]
    if p.get("faq"):
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en",
                   "mainEntity": [{"@type": "Question", "name": q["q_en"], "acceptedAnswer": {"@type": "Answer", "text": strip_tags(q["a_en"])}} for q in p["faq"]]})
    return ld


def faq_html(p, cls=""):
    """The questions; cls "guide-faq" on a guide (the question a size smaller, design spec 2.8)."""
    if not p.get("faq"):
        return ""
    qas = "".join(f'''
      <details class="qa">
        <summary><h3 class="serif">{T(H.escape(q["q_en"]), H.escape(q.get("q_he", "")))}</h3><span class="plus" aria-hidden="true"></span></summary>
        <p class="body">{T(q["a_en"], q.get("a_he", ""))}</p>
      </details>''' for q in p["faq"])
    return f'''
<section class="section wrap{(" " + cls) if cls else ""}">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('Questions', 'שאלות')}</p><h2 class="serif">{T('Questions people ask', 'שאלות נפוצות')}</h2></div></div>
  <div class="qas reveal">{qas}
  </div>
</section>
'''


def related_html(p, all_pages, exclude_projects=False):
    rel = [r for r in p.get("related", []) if any(o["path"].strip("/") == r.strip("/") for o in all_pages)]
    if exclude_projects:
        rel = [r for r in rel if not r.strip("/").startswith("projects/")]
    if not rel:
        return ""
    links = []
    for r in rel:
        o = next(o for o in all_pages if o["path"].strip("/") == r.strip("/"))
        links.append(f'<a href="/{o["path"].strip("/")}/">{T(H.escape(o["title_en"]), H.escape(o.get("title_he", "")))}</a>')
    return f'<div class="readnext"><p class="eyebrow soft" style="margin-top: 24px;">{T("Read next", "להמשך קריאה")}</p>{"".join(links)}</div>'


_posts_cache = None


def posts():
    """Every Art Radar post, newest first, read once per build."""
    global _posts_cache
    if _posts_cache is None:
        _, _posts_cache = sc.read_posts()
    return _posts_cache


def described(p):
    """Pages whose card and Art Radar thumbnails carry alt text (Ron, 2026-09-30): /guide/ and /advisory/ pages."""
    return p["path"].strip("/").split("/")[0] in ("guide", "advisory")


_rotation_cache = None
NEWEST = 2  # the newest posts every default block shows, so a new post is linked from the whole site on day one


def card_posts():
    """The posts that may fill a From Art Radar slot outside /radar/ (site_chrome.card_ok, 2026-11-19): a card image of
    their own, and not set "card": false in content/radar.json. Newest first."""
    return [q for q in posts() if sc.card_ok(q)]


def radar_rotation():
    """The posts of the From Art Radar block on each article page, by page address (2026-11-19). A page that names
    posts in radar_posts shows those that may fill a card (card_posts()); a named post that may not leaves its slot to
    the rotation's next post. A page that names none shows up to two posts that point to it (site_chrome.bridge_target),
    newest first, then the two newest (NEWEST), then, to three, the posts with the fewest links so far from pages
    outside Art Radar (the pages that name them in radar_posts, the homepage's six newest, a topic hub, the blocks
    already filled), newer first on a tie. Only card_posts() fill a slot, so no block shows an empty thumbnail or a
    flyer. Every post keeps links from the site's pages as it ages, not only from the archive. Pages are filled in
    address order, so the build is stable for a given set of posts and pages."""
    global _rotation_cache
    if _rotation_cache is not None:
        return _rotation_cache
    ps = card_posts()
    order = {q["slug"]: i for i, q in enumerate(ps)}
    by = {q["slug"]: q for q in ps}
    all_pages = load_pages()
    filled = sorted((p for p in all_pages if p["section"] != "projects" or p.get("radar_posts")),
                    key=lambda p: p["path"].strip("/"))
    links = {q["slug"]: 0 for q in ps}
    for p in all_pages:
        for s in p.get("radar_posts") or []:
            if s in links:
                links[s] += 1
    for q in ps[:6]:  # the homepage's Art Radar timeline
        links[q["slug"]] += 1
    for t in sc.read_radar_meta()["topics"]:
        if t.get("hub"):
            for s in t["posts"]:
                if s in links:
                    links[s] += 1
    out = {}
    for p in filled:
        here = "/" + p["path"].strip("/") + "/"
        named = p.get("radar_posts") or []
        if named:
            chosen, want, counted = [by[s] for s in named if s in by], len(named), True
        else:
            chosen, want, counted = [q for q in ps if sc.bridge_target(q) == here][:2], 3, False
            for q in ps[:NEWEST]:
                if len(chosen) < want and q not in chosen:
                    chosen.append(q)
        start = len(chosen) if counted else 0
        while len(chosen) < want and len(chosen) < len(ps):
            chosen.append(min((q for q in ps if q not in chosen), key=lambda q: (links[q["slug"]], order[q["slug"]])))
        for q in chosen[start:]:
            links[q["slug"]] += 1
        out[here] = chosen
    _rotation_cache = out
    return out


def radar_html(p):
    """From Art Radar, on every article page: the page's share of radar_rotation(), the posts named in radar_posts or,
    without them, the posts that point to it, the newest posts, and the posts with the fewest links, three in all; only
    posts that may fill a card (card_posts()). Same timeline markup as the homepage and the post pages."""
    here = "/" + p["path"].strip("/") + "/"
    chosen = radar_rotation().get(here) or card_posts()[:3]
    order = {q["slug"]: i for i, q in enumerate(posts())}
    chosen = sorted(chosen, key=lambda q: order[q["slug"]])  # a dated timeline reads newest first
    # radar_topic (2026-11-18): the arrow goes to that topic's hub in place of All posts, while the topic has one
    topic = next((t for t in sc.read_radar_meta()["topics"] if t["slug"] == p.get("radar_topic") and t.get("hub")), None)
    arrow = (f'<a class="arrow" href="/radar/{topic["slug"]}/"><span class="ln"></span>{T(H.escape(topic["label_en"]), H.escape(topic["label_he"]))}</a>'
             if topic else f'<a class="arrow" href="/radar/"><span class="ln"></span>{T("All posts", "כל הפוסטים")}</a>')
    return f'''
<section class="section wrap tight">
  <div class="head reveal">
    <div class="lead"><p class="eyebrow">{T('From Art Radar', 'מ-Art Radar')}</p><h2 class="serif">{T('The art worth seeing, chosen by a curator.', 'האמנות ששווה לראות, בבחירת אוצרת.')}</h2></div>
    {arrow}
  </div>
  <div class="timeline">{sc.timeline(chosen, with_months=False, dims=True, alts=described(p))}
  </div>
</section>
'''


# The Write to Stav block under a page's opening (Nov 1 report, T3, 2026-11-01): opt in with "lead_write": true in the page
# JSON. The same data-write button as the closing CTA, which stays as it is, and one line under it. On guides (since
# 2026-11-01) it sits under the lead and byline with data-loc="guide-lead"; since 2026-11-15 (site audit) the
# advisory, area, local, partner and project pages may carry it too, under their opening paragraph, with
# data-loc="page-lead", so GA4's write_open tells it from the closing button (page-end) and the header (nav).
LEAD_WRITE_LINE = ("Tell me about the space: the walls, the light, the timeline.", "ספרו לי על החלל: הקירות, האור, לוח הזמנים.")


def lead_write_html(p, reveal=False):
    if not p.get("lead_write"):
        return ""
    loc = "guide-lead" if p["section"] == "guide" else "page-lead"
    return f'''
  <div class="lead-write{' reveal' if reveal else ''}">
    <a class="btn" href="{sc.WRITE_PATH}" data-write data-loc="{loc}">{T('Write to Stav', 'כתבו לסתיו')}</a>
    <p class="muted">{T(*LEAD_WRITE_LINE)}</p>
  </div>'''


def cta_html(p):
    cta_en = p.get("cta_en") or CTA_EN
    cta_he = p.get("cta_he") or CTA_HE
    sub = ""
    if p.get("cta_sub_en"):
        sub = f'\n    <p class="muted">{T(p["cta_sub_en"], p.get("cta_sub_he", ""))}</p>'
    contact = ""
    if p["section"] == "area":
        contact = f'\n    <a class="arrow" href="/contact/"><span class="ln"></span>{T("All the ways to reach me", "כל הדרכים ליצור איתי קשר")}</a>'
    # the inline form sits directly above this block on these pages, so the button would ask twice (2026-11-02)
    write = "" if p["slug"] in INLINE_FORM_PAGES else f'''
    <a class="btn" href="{sc.WRITE_PATH}" data-write data-loc="page-end">{T('Write to Stav', 'כתבו לסתיו')}</a>'''
    return f'''
  <div class="cta reveal">
    <h2 class="serif">{T(cta_en, cta_he)}</h2>{sub}{write}
    {sc.phone_link('cta')}{contact}
  </div>'''


# ---------------------------------------------------------------- the guides (Fable's design spec, 2026-09-29)
# A guide page (section "guide"): breadcrumb Home / Advisory / the guide, a tighter h1, the hero diagram as Figure 1, the
# reading column as .prose.guide (text at 720px, figures and tables to 1000px), numbered figures and tables, h2 ids,
# then Questions, the CTA, Read next as cards and links, and From Art Radar last. Body components (content/PAGE-SPEC.md):
# figure.dia (a diagram img plus figcaption), figure.tbl (figcaption plus div.tbl-x holding the table), aside.cnote
# (span.cn-l plus p), div.keynums of div.keynum (span.n, span.l). The build numbers the captions (Figure N / תרשים N,
# Table N / טבלה N; the JSON may leave the number out), adds width and height to diagram imgs from the SVG, and ids to
# every h2 (slug of the English text; the Hebrew twin's h2 takes the same id plus "-he").
FIG_LABEL = {("dia", "en"): "Figure", ("dia", "he"): "תרשים", ("tbl", "en"): "Table", ("tbl", "he"): "טבלה"}
FIGURE_RE = re.compile(r'<figure class="(dia|tbl)">(.*?)</figure>', re.S)
# The /advisory/ hub's guides group, in this order (slugs, like PROJECT_ORDER); guides not listed follow, newest first.
GUIDE_ORDER = ["how-to-choose-art-for-your-home",  # the home pillar leads the group (2026-09-30 SEO fixes)
               "gallery-wall-ideas", "how-to-hang-pictures", "art-above-couch", "dining-room-art", "living-room-art",
               "art-above-bed", "entryway-art", "large-wall-art-ideas",  # the eight home guides, 2026-09-30 (Commit B)
               "art-for-a-small-apartment", "planning-art-in-construction-drawings"]  # answers wave, 2026-09-30
GUIDES_HUB_H2 = ("Practical guides to choosing and placing art", "מדריכים מעשיים לבחירת אמנות ולמיקומה")
GUIDES_HUB_SUB = ('Each guide answers one question with drawings to scale and the measurements in inches and centimeters. If you are about to hire help, start with the five kinds of <a href="/guide/art-consultant-firms/">art consultant firms</a> and how I would choose one.',
                  "כל מדריך עונה על שאלה אחת, עם שרטוטים בקנה מידה והמידות באינצ'ים ובסנטימטרים.")


def number_figures(body, lang, fig_start):
    """Number every diagram figure (from fig_start: the hero diagram is Figure 1) and every table (from 1) in reading order,
    in both twins alike, and give each diagram img its width and height from the SVG when the JSON does not."""
    n = {"dia": fig_start, "tbl": 1}

    def one(m):
        kind, inner = m.group(1), m.group(2)
        num = n[kind]
        n[kind] += 1
        label = f'<span class="fig-n">{FIG_LABEL[kind, lang]} {num}</span>'

        def cap(c):
            text = re.sub(r'<span class="fig-n">.*?</span>', '', c.group(1), flags=re.S).strip()
            if text and not re.fullmatch(r'(?:<span>(?:(?!</?span\b).)*</span>\s*)+', text, re.S):  # one span or several (a note)
                text = f'<span>{text}</span>'
            return f'<figcaption>{label}{text}</figcaption>'
        inner, k = re.subn(r'<figcaption>(.*?)</figcaption>', cap, inner, count=1, flags=re.S)
        if not k:
            inner = (inner.rstrip() + f'\n  <figcaption>{label}</figcaption>\n') if kind == "dia" else f'<figcaption>{label}</figcaption>' + inner
        if kind == "dia":
            def dims(im):
                tag = im.group(0)
                src = re.search(r'\ssrc="([^"]+)"', tag)
                d = src and not re.search(r'\swidth=', tag) and sc.svg_dims(src.group(1))
                return re.sub(r'\s*/?>$', f' width="{d[0]}" height="{d[1]}">', tag) if d else tag
            inner = re.sub(r'<img\b[^>]*>', dims, inner)
        return f'<figure class="{kind}">{inner}</figure>'
    return FIGURE_RE.sub(one, body or "")


def h2_ids(body_en, body_he):
    """Every h2 gets an id: the slug of its English text (ASCII, hyphens), kept if the JSON set one; the Hebrew twin's
    h2 in the same position gets the same id plus "-he", so ids stay unique on the page."""
    ids, seen = [], set()

    def en(m):
        attrs, inner = m.group(1), m.group(2)
        own = re.search(r'\sid="([^"]+)"', attrs)
        base = own.group(1) if own else (re.sub(r"[^a-z0-9]+", "-", strip_tags(inner).lower()).strip("-") or "section")
        i, k = base, 2
        while i in seen:
            i, k = f"{base}-{k}", k + 1
        seen.add(i)
        ids.append(i)
        rest = re.sub(r'\sid="[^"]*"', "", attrs)
        return m.group(0) if own and i == base else f'<h2 id="{i}"{rest}>{inner}</h2>'
    body_en = re.sub(r"<h2\b([^>]*)>(.*?)</h2>", en, body_en, flags=re.S)
    pos = iter(range(10 ** 6))

    def he(m):
        attrs, inner = m.group(1), m.group(2)
        k = next(pos)
        if re.search(r'\sid="', attrs):
            return m.group(0)
        return f'<h2 id="{(ids[k] if k < len(ids) else f"section-{k + 1}")}-he"{attrs}>{inner}</h2>'
    body_he = re.sub(r"<h2\b([^>]*)>(.*?)</h2>", he, body_he, flags=re.S)
    return body_en, body_he


def guide_crumbs(p):
    """The visible trail of a guide, in place of the eyebrow: Home / Guides / the guide (crumb_en or the title,
    clipped to one line by CSS and hidden on a phone, where the h1 sits right under it)."""
    sep = '<span class="sep" aria-hidden="true">/</span>'
    cur = T(H.escape(p.get("crumb_en") or p["title_en"]), H.escape(p.get("crumb_he") or p.get("title_he", "")))
    return (f'<nav class="eyebrow crumbs" aria-label="Breadcrumb"><a href="/">{T("Home", "דף הבית")}</a> {sep} '
            f'<a href="{sc.GUIDES_INDEX}">{T(*GUIDE_CRUMB_HUB)}</a> {sep} <span class="cur" aria-current="page">{cur}</span></nav>')


BYLINE_DEFAULT = ("By Stav Theodor, art curator and advisor at THEODORA in Tenafly, New Jersey",
                  "מאת סתיו תאודור, אוצרת ויועצת אמנות ב-THEODORA בטנפליי, ניו ג'רזי")
BYLINE_NAME = ("Stav Theodor", "סתיו תאודור")  # linked to /about/ where it appears in the line


def guide_byline(p):
    """The visible byline under a guide's lead (Curator microcopy 2026-09-29): byline_en/_he, else the default line;
    the name in it links to /about/. Small caps in muted ink, the site's eyebrow style."""
    def one(text, name):
        t = H.escape(text)
        n = H.escape(name)
        return t.replace(n, f'<a href="/about/">{n}</a>', 1) if n in t else t
    en, he = p.get("byline_en") or BYLINE_DEFAULT[0], p.get("byline_he") or BYLINE_DEFAULT[1]
    return f'\n  <p class="eyebrow soft byline">{T(one(en, BYLINE_NAME[0]), one(he, BYLINE_NAME[1]))}</p>' + guide_dates(p)


def guide_dates(p):
    """Published and Updated under the byline (2026-11-28): the page JSON's date and date_modified (else its date), the
    same two the Article schema carries (ld_blocks); Updated only when it differs from Published. Since 2026-12-12 an
    advisory article carries the same line under its lead (it has no byline); buyer, area and project pages do not."""
    pub = sc.date_twins(p["date"])
    mod = sc.date_twins(p.get("date_modified", p["date"]))
    en, he = f"Published {pub[0]}", f"פורסם {pub[1]}"
    if mod != pub:
        en, he = f"{en} · Updated {mod[0]}", f"{he} · עודכן {mod[1]}"
    return f'\n  <p class="eyebrow soft dates">{T(en, he)}</p>'


def built_pages(all_pages):
    """{path: page} for every page this build writes (it passes check()), for the guides fields."""
    return {o["path"].strip("/"): o for o in all_pages if not check(o, "")}


def guide_next(p, all_pages):
    """Read next on a guide: its related guides as cards (at most three, in the order listed) under a head with the
    "All guides" arrow, then the other related pages as text links under "Also on this site". Without a related guide,
    only the links, under "Read next", and no head."""
    built = built_pages(all_pages)
    rel = [built[r.strip("/")] for r in p.get("related", []) if r.strip("/") in built]
    guides = [o for o in rel if o["section"] == "guide" and sc.guide_cardable(o)][:3]
    rest = [o for o in rel if o not in guides]
    link = lambda o: f'<a href="/{o["path"].strip("/")}/">{T(H.escape(o["title_en"]), H.escape(o.get("title_he", "")))}</a>'
    if not guides:
        links = related_html(p, all_pages)
        return f'\n<section class="section wrap tight guide-next" id="next">\n  {links}\n</section>\n' if links else ""
    h2 = (H.escape(p.get("readnext_h2_en") or "More guides"), H.escape(p.get("readnext_h2_he") or "עוד מדריכים"))
    arrow = f'<a class="arrow" href="{sc.GUIDES_INDEX}"><span class="ln"></span>{T(*sc.GUIDES_ALL)}</a>'
    more = (f'\n  <div class="readnext"><p class="eyebrow soft">{T("Also on this site", "עוד באתר")}</p>{"".join(link(o) for o in rest)}</div>'
            if rest else "")
    return f'''
<section class="section wrap tight guide-next" id="next">
  <div class="head reveal">
    <div class="lead"><p class="eyebrow">{T('Read next', 'להמשך קריאה')}</p><h2 class="serif">{T(*h2)}</h2></div>
    {arrow}
  </div>
  {sc.gcards(guides, described(p))}{more}
</section>
'''


def page_guides(p, all_pages):
    """A content page's #guides strip (the page's optional `guides`, 1 to 6 guide paths): after the reading column and
    before the questions. Heading guides_heading_en/_he, else "The answers in more detail"; no arrow, no sub (design spec 3.2)."""
    if p["section"] == "guide" or not p.get("guides"):
        return ""
    built = built_pages(all_pages)
    h2 = (H.escape(p.get("guides_heading_en") or "The answers in more detail"), H.escape(p.get("guides_heading_he") or "התשובות, בפירוט"))
    return sc.guides_section(sc.pick_guides(p["guides"], built, lambda o: True), h2, tight=True, described=described(p)) + "\n"


# The reviews on a content page (Ron, 2026-10-23, site rules F8: "near the form and on home, contact and /for-designers/"):
# the same sc.reviews_block() the homepage and /contact/ show, only on the slugs in REVIEWS_PAGES, as its own section
# after the FAQ (which comes first on these pages) and directly above the next section: the closing Write to Stav block, or
# on the INLINE_FORM_PAGES (New Jersey, New York) the inline form, which sits above that closing block.
REVIEWS_PAGES = {"for-designers", "art-consultant-tenafly-nj", "art-advisor-bergen-county", "art-curator-new-jersey", "art-curator-new-york"}
RADAR_BEFORE_ASK = {"for-designers"}  # the one article page whose From Art Radar strip stays above the closing ask


def reviews_html(p):
    if p["slug"] not in REVIEWS_PAGES:
        return ""
    return f'''
<section class="section wrap tight">
  {sc.reviews_block()}
</section>'''


# The inline form on a content page (2026-11-02): sc.inline_form_section(), only on the slugs in INLINE_FORM_PAGES, directly
# above the page's closing block, which then drops its Write to Stav button (cta_html). The buyer variant that carries it is in build-home.py (INLINE_FORM_VARIANTS).
INLINE_FORM_PAGES = {"art-curator-new-york", "art-curator-new-jersey"}


def inline_form_html(p):
    return sc.inline_form_section("/" + p["path"].strip("/") + "/", mail=MAIL) if p["slug"] in INLINE_FORM_PAGES else ""


def render_article_page(p, all_pages):
    """Advisory, partner and guide pages: text header, the hero figure, the reading column.
    The hero figure is a before/after proposal space (before_after, a key of content/spaces.json, 2026-09-28):
    the after is brushed over the before by itself once the figure is in view. A page may still carry a plain
    hero_image instead. English opens by default (site owner, 2026-09-26); the Hebrew twin sits behind the switch.
    A guide (section "guide") renders to Fable's guide design (2026-09-29, the block above)."""
    url = f"{SITE}/{p['path'].strip('/')}/"
    guide = p["section"] == "guide"
    ba = p.get("before_after")
    pl = planner_key(p)
    hi = p.get("hero_image")
    hero_src = (hi or {}).get("src")
    if guide and hero_src and hero_src.endswith(".svg"):
        hero_src = None  # no link preview can show an SVG: a guide's og.jpg goes in og_image (design spec 5.7)
    og = SITE + (p.get("og_image") or (sc.space_og(ba) if ba else None) or hero_src or "/og-image.jpg")
    own_og = bool(guide and ba and og == SITE + sc.space_og(ba))
    kicker, kicker_he = kickers(p)
    hero = ""
    if ba:
        hero = "\n  " + sc.before_after(ba, first=True)
    elif hi and guide:
        d = sc.image_dims(hi)
        dims = f' width="{d[0]}" height="{d[1]}"' if d else ''
        hero = f'''
  <figure class="pfig dia">
    <img src="{hi['src']}" {sc.img_alt(hi.get('alt_en', ''), hi.get('alt_he', ''))}{dims} loading="eager" fetchpriority="high" decoding="async">
    <figcaption><span class="fig-n">{T('Figure 1', 'תרשים 1')}</span>{T(H.escape(hi.get("caption_en", "")), H.escape(hi.get("caption_he", "")))}</figcaption>
  </figure>'''
    elif hi:
        cap = ""
        if hi.get("caption_en") or hi.get("caption_he"):
            cap = f'\n    <figcaption>{T(H.escape(hi.get("caption_en", "")), H.escape(hi.get("caption_he", "")))}</figcaption>'
        dims = f' width="{hi["w"]}" height="{hi["h"]}"' if hi.get("w") and hi.get("h") else ''
        tall = ' tall' if hi.get("w") and hi.get("h") and hi["h"] > hi["w"] else ''
        hero = f'''
  <figure class="pfig{tall} reveal">
    <img src="{hi['src']}" {sc.img_alt(hi.get('alt_en', ''), hi.get('alt_he', ''))}{dims} loading="eager" fetchpriority="high" decoding="async">{cap}
  </figure>'''
    if p["section"] == "area":
        top = crumbs_html(p)
    elif guide:
        top = guide_crumbs(p)
    else:
        top = f'<p class="eyebrow">{T(H.escape(kicker), H.escape(kicker_he))}</p>'
    body_en, body_he = lazy_images(p['body_en']), lazy_images(p.get('body_he', ''))
    prose = "prose"
    if guide:
        start = 2 if (hi and not ba) else 1  # the hero diagram is Figure 1
        body_en, body_he = h2_ids(number_figures(body_en, "en", start), number_figures(body_he, "he", start))
        prose = "prose guide"
    head = f'''
<header class="phead{' guide' if guide else ''}">
  {top}
  <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h1>
  <p class="lead">{T(p['lead_en'], p.get('lead_he', ''))}</p>{guide_byline(p) if guide else (guide_dates(p) if p["section"] == "advisory" else '')}{lead_write_html(p)}{hero}
</header>
{planner_html(pl)}
<section class="section wrap tight">
  <div class="{prose}" data-l="he" dir="rtl">
{body_he}
  </div>
  <div class="{prose}" data-l="en">
{body_en}
  </div>
</section>
'''
    if guide:  # the CTA before Read next: the reader who finished a how-to is warm (design spec 2.9)
        # the author box closes the guide's text, before its questions (2026-11-28, sc.author_box())
        body = head + f'''{sc.author_box()}{faq_html(p, "guide-faq")}
<section class="section wrap tight">{cta_html(p)}
</section>
{guide_next(p, all_pages)}{radar_html(p)}'''
    else:
        # From Art Radar after the closing ask (site audit, 2026-11-15), as on the guides: the ask, and on the New Jersey and
        # New York pages the inline form above it, come first. /for-designers/ keeps the strip above its reviews, which
        # sit directly above its ask (RADAR_BEFORE_ASK).
        late = p["slug"] not in RADAR_BEFORE_ASK
        body = head + f'''{page_guides(p, all_pages)}{faq_html(p)}{'' if late else radar_html(p)}{reviews_html(p)}{inline_form_html(p)}
<section class="section wrap tight">{cta_html(p)}
  {related_html(p, all_pages)}
</section>
{radar_html(p) if late else ''}'''
    return (sc.head(f"{p.get('head_title') or p['title_en']} · THEODORA", p["meta_description"], url, og_image=og,
                    og_type="website" if p["section"] == "area" else "article", og_title=p.get("og_title"),
                    # a guide whose hero is a pair previews that pair's 1200 by 630 crop: give its size and what it shows
                    og_card_dims=own_og, og_image_alt=sc.spaces()[ba]['alt_en'] if own_og else None,
                    lang="en", ld=ld_blocks(p, url, og), extra=(sc.ba_preload(ba) if ba else '') + (lighting.head_extra(pl) if pl else ''))
            + sc.body_open() + page_nav(p) + sc.main(body) + sc.tail(scripts='\n'.join(filter(None, [sc.BA_SCRIPT if ba else '', sc.WM_SUB_H1_JS if p.get('nav_sub_en') else '']))))


def planner_key(p):
    """The page's art lighting planner (2026-11-29): "planner": "<key>", a key of content/lighting/rules.json pages, or None.
    A key that is not there renders nothing here; check() blocks the page."""
    k = p.get("planner")
    return k if isinstance(k, str) and k in lighting.RULES["pages"] else None


def planner_html(key):
    """The planner block under the header (lighting.render_block: the answer, the readout, the stage, the Power panel,
    the worked examples and the brief, all in the HTML; the block carries its own loader for js/lighting-planner.js),
    in the page's wrap, as the off-repo harness places it."""
    return f'<div class="wrap">{lighting.render_block(key)}</div>\n' if key else ""


def page_nav(p):
    """The nav, with the small line under the wordmark when the page JSON has nav_sub_en and nav_sub_he
    (/for-designers/, Ron, 2026-09-29; shown by WM_SUB_H1_JS once the h1 has scrolled away)."""
    return sc.nav(sub=(p['nav_sub_en'], p.get('nav_sub_he', ''))) if p.get('nav_sub_en') else sc.nav()


# ---------------------------------------------------------------- the steps layout (/for-designers/ v2, 2026-12-09)
# Ron approved mockup D4.1 for /for-designers/ on 2026-12-09 ("great"), with his own H1 "Let's Art your projects." (W12).
# A page JSON with "layout": "steps" renders here instead of render_article_page(): the hero photo full bleed under the
# transparent nav with the kicker, the h1 and the answer (<p class="lead"> in a <header>, the wiring gate's answer block),
# then the process as a stepper (a start step and the numbered steps, your part beside my part, the installs inside the
# steps), the end line and the timing line, the work, the questions, the reviews (F8), the close with the portrait, and
# Read next. Styled by css/designers.css, loaded on this layout only, every rule under main.dz.
# The copy stays in the page's own fields, so tools/check_pages.py reads it as on every partner page: body_en carries
# the process, the work and the close in plain tags, in this exact shape (STEPS_BODY below; the build stops otherwise):
#   <h2>process heading</h2><p>intro</p>
#   <ol> <li><h3>title</h3><p><strong>Your part</strong> text</p><p><strong>My part</strong> text</p>[<figure>]</li> ... </ol>
#     (the first item is the start step, unnumbered; the rest are numbered 1 to n; a "Your part" that starts with
#     "None" is drawn as an empty part)
#   <p>end line</p><p>timing line</p>
#   <h2>work heading</h2><p>line</p>... <figure>... (the first figure full width, the others in one row)
#   <p>bio</p><h2>closing ask</h2><p><a href="/contact/" data-write data-loc="close">Write to Stav</a></p>
# A figure is <figure>[<a href="/...">]<img src="/images/..." alt="..."> [</a>]<figcaption>caption</figcaption></figure>.
STEPS_CSS = '/css/designers.css?v=STAMP'
STEPS_BODY = re.compile(
    r'<h2>(?P<h2>[^<]+)</h2><p>(?P<intro>[^<]+)</p><ol>(?P<steps>(?:<li>.*?</li>)+)</ol>'
    r'<p>(?P<end>[^<]+)</p><p>(?P<timing>[^<]+)</p>'
    r'<h2>(?P<work_h2>[^<]+)</h2>(?P<work_lines>(?:<p>[^<]+</p>)+)(?P<work_figs>(?:<figure>.*?</figure>)+)'
    r'<p>(?P<bio>[^<]+)</p><h2>(?P<close_h2>[^<]+)</h2><p>(?P<ask><a href="/contact/" data-write data-loc="close">Write to Stav</a>)</p>', re.S)
STEPS_ITEM = re.compile(r'<li><h3>([^<]+)</h3><p><strong>Your part</strong> ([^<]+)</p><p><strong>My part</strong> ([^<]+)</p>((?:<figure>.*?</figure>)?)</li>', re.S)
STEPS_FIG = re.compile(r'<figure>(?:<a href="(/[^"]*)">)?<img src="(/images/[^"]+)" alt="([^"]+)">(?:</a>)?<figcaption>([^<]+)</figcaption></figure>')


def steps_parts(p):
    """body_en split into the layout's parts, or the build stops with what is wrong (the shape above)."""
    m = STEPS_BODY.fullmatch(p["body_en"])
    if not m:
        raise SystemExit(f"{p['_file']}: body_en is not in the steps layout's shape (build-site-pages.py STEPS_BODY)")
    items = STEPS_ITEM.findall(m["steps"])
    if "".join(f"<li><h3>{a}</h3><p><strong>Your part</strong> {b}</p><p><strong>My part</strong> {c}</p>{d}</li>" for a, b, c, d in items) != m["steps"] or len(items) < 2:
        raise SystemExit(f"{p['_file']}: a step in body_en is not <li><h3>..</h3><p><strong>Your part</strong> ..</p><p><strong>My part</strong> ..</p>[<figure>]</li>")
    figs = STEPS_FIG.findall(m["work_figs"])
    rebuilt = "".join("<figure>" + (f'<a href="{h}">' if h else "") + f'<img src="{s}" alt="{a}">' + ("</a>" if h else "")
                      + f"<figcaption>{c}</figcaption></figure>" for h, s, a, c in figs)
    if rebuilt != m["work_figs"] or len(figs) != 3:
        raise SystemExit(f"{p['_file']}: the work in body_en needs exactly three figures, each <figure>[<a>]<img src alt>[</a>]<figcaption></figure>")
    for _, _, _, fig in items:
        if fig and not STEPS_FIG.fullmatch(fig):
            raise SystemExit(f"{p['_file']}: a figure in a step is not <figure><img src alt><figcaption></figure>")
    return m, items, figs


def steps_img(src, alt, eager=False):
    w, h = sc.need_dims(src)
    load = 'fetchpriority="high" decoding="async"' if eager else 'loading="lazy" decoding="async"'
    return f'<img src="{H.escape(src, quote=True)}" width="{w}" height="{h}" alt="{alt}" {load}>'


def steps_hero(p):
    h = p["hero"]
    img = h["image"]
    lines = " ".join(f"<span>{H.escape(x)}</span>" for x in h["h1_lines_en"])
    return f'''
<section class="d-hero" id="top" aria-labelledby="h1">
  <figure class="d-hero-fig">
    <div class="d-hero-band">
      {steps_img(img["src"], H.escape(img["alt_en"], quote=True), eager=True)}
    </div>
    <figcaption class="d-hero-cap">{H.escape(h["cap_en"])}</figcaption>
  </figure>
  <header class="d-hero-copy">
    <p class="d-for">{H.escape(h["kicker_en"])}</p>
    <h1 class="d-h1 serif" id="h1">{lines}</h1>
    <p class="lead">{H.escape(h["sub_en"])}</p>
    <a class="d-btn" href="{sc.WRITE_PATH}" data-write data-loc="hero">{T('Write to Stav', '')}</a>
  </header>
</section>'''


def steps_shot(fig, cls):
    _, src, alt, cap = STEPS_FIG.fullmatch(fig).groups()
    return f'''
        <figure class="d-shot {cls}">
          <div class="d-frame">{steps_img(src, alt)}</div>
          <figcaption>{cap}</figcaption>
        </figure>'''


# a step's install photo and how it is framed (css/designers.css .d-shot-*): by the file, so the JSON stays plain tags
STEPS_SHOT_CLASS = {"/images/projects/p4/closter-dining.webp": "d-shot-dining", "/images/projects/p4/stregis-horses.webp": "d-shot-horses",
                    "/images/projects/p4/storks-wall.webp": "d-shot-storks"}


def steps_process(m, items):
    lis = ""
    for i, (title, yours, mine, fig) in enumerate(items):
        none = " is-none" if yours.startswith("None") else ""
        shot = ""
        if fig:
            src = STEPS_FIG.fullmatch(fig).group(2)
            shot = steps_shot(fig, STEPS_SHOT_CLASS.get(src, ""))
        lis += f'''
      <li class="d-step {'d-step-start' if i == 0 else 'd-num'}">
        <span class="d-mark" aria-hidden="true"></span>
        <h3 class="d-step-t serif">{title}</h3>
        <div class="d-part d-yours{none}"><p class="d-label">Your part</p><p>{yours}</p></div>
        <div class="d-part d-mine"><p class="d-label">My part</p><p>{mine}</p></div>{shot}
      </li>'''
    return f'''
<section class="d-process d-wrap" id="process" aria-labelledby="steps-h">
  <div class="d-process-in">
    <h2 class="d-h2 serif" id="steps-h">{m["h2"]}</h2>
    <p class="d-intro">{m["intro"]}</p>
    <ol class="d-steps">{lis}
    </ol>
    <div class="d-end">
      <span class="d-mark d-mark-end" aria-hidden="true"></span>
      <p class="d-end-line serif">{m["end"]}</p>
    </div>
    <p class="d-timing">{m["timing"]}</p>
  </div>
</section>'''


def steps_work(m, figs):
    def fig(f, cls):
        href, src, alt, cap = f
        img = steps_img(src, alt)
        return f'''
      <figure class="{cls}">
        {f'<a href="{href}">{img}</a>' if href else img}
        <figcaption>{cap}</figcaption>
      </figure>'''
    lines = "".join(f"\n        <p>{x}</p>" for x in re.findall(r"<p>([^<]+)</p>", m["work_lines"]))
    return f'''
<section class="d-proof d-wrap" aria-labelledby="proof-h">
  <div class="d-proof-in">
    <div class="d-proof-head">
      <h2 class="d-h2 serif" id="proof-h">{m["work_h2"]}</h2>
      <div class="d-proof-lines">{lines}
      </div>
    </div>
    <div class="d-work">{fig(figs[0], "d-work-wide")}
      <div class="d-work-row">{fig(figs[1], "d-work-a").replace(chr(10) + "      ", chr(10) + "        ")}{fig(figs[2], "d-work-b").replace(chr(10) + "      ", chr(10) + "        ")}
      </div>
    </div>
  </div>
</section>'''


def steps_faq(p):
    return f'''
<section class="d-faq d-wrap" id="faq" aria-labelledby="faq-h">
  <div class="d-faq-grid">
    <h2 class="d-h2 serif" id="faq-h">{H.escape(p["faq_heading_en"])}</h2>
    <div class="qas">{sc.faq_details(p["faq"], first_open=True)}
    </div>
  </div>
</section>'''


def steps_close(p, m, all_pages):
    pt = p["portrait"]
    return f'''
<section class="d-reviews d-wrap">
  {sc.reviews_block()}
</section>

<section class="d-close d-wrap" id="stav" aria-labelledby="close-h">
  <div class="d-close-grid">
    <figure class="d-portrait">
      {steps_img(pt["src"], H.escape(pt["alt_en"], quote=True))}
    </figure>
    <div class="d-close-ask">
      <p class="d-who">{m["bio"]}</p>
      <h2 class="d-close-line serif" id="close-h">{m["close_h2"]}</h2>
      <a class="d-btn d-btn-lg" href="{sc.WRITE_PATH}" data-write data-loc="close">{T('Write to Stav', '')}</a>
    </div>
  </div>
</section>

<section class="d-next d-wrap">
  {related_html(p, all_pages)}
</section>
'''


def render_steps_page(p, all_pages):
    """A page with "layout": "steps" (/for-designers/ v2): the block above. Head, schema, nav, footer base, mail fallback
    and scripts are the shared ones every content page carries (ld_blocks: the Service, BreadcrumbList and the FAQPage
    of exactly the visible questions)."""
    url = f"{SITE}/{p['path'].strip('/')}/"
    og = SITE + (p.get("og_image") or "/og-image.jpg")
    m, items, figs = steps_parts(p)
    body = (steps_hero(p) + "\n" + steps_process(m, items) + "\n" + steps_work(m, figs) + "\n" + steps_faq(p) + "\n"
            + steps_close(p, m, all_pages))
    extra = sc.img_preload(p["hero"]["image"]["src"]) + f'<link rel="stylesheet" href="{STEPS_CSS}">\n'
    return (sc.head(f"{p.get('head_title') or p['title_en']} · THEODORA", p["meta_description"], url, og_image=og, og_type="article",
                    og_title=p.get("og_title"), lang="en", ld=ld_blocks(p, url, og), extra=extra)
            + sc.body_open() + page_nav(p) + '\n<main class="dz">' + body + '</main>\n'
            + sc.tail(scripts=sc.WM_SUB_H1_JS if p.get('nav_sub_en') else '', quiet=True))


def hero_box_style(hero):
    """The project hero's style: its focus (sc.focus_style) and, since consultant v2 (B.2), --r (width over height) and
    --w (the file's width in px), from which css/theme.css sizes the box before the photo arrives, exactly as the loaded
    photo sizes itself (its own shape, at most 70vh tall, never wider than the column or the file). Without them the box
    was empty until the photo loaded, and the lead under it jumped down: the 0.294 layout shift on the project pages."""
    w, h = sc.need_dims(hero['src'])
    focus = sc.focus_style(hero)
    inner = focus[len(' style="'):-1] + '; ' if focus else ''
    return f' style="{inner}--r:{w / h:.4f};--w:{w}px"'



# ---------------------------------------------------------------- P4 "Catalogue plates" (projects rebuild, 2026-12-07)
# Ron's pick of 2026-12-06: a project page shows the works first, as numbered plates on paper, each drawn in the frame it
# really hangs in (measured on its installation photo), then the technique, then the works in the space, then the story
# (the page's own body, its figures moved to the space section). Everything is in the HTML at build time: the frame's
# layers are percentage paddings computed here, so no script sizes anything. Data: the page JSON's "catalogue" key.
ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
PLATE_WORDS = {1: 'One plate', 2: 'Two plates', 3: 'Three plates', 4: 'Four plates', 5: 'Five plates', 6: 'Six plates',
               7: 'Seven plates', 8: 'Eight plates', 9: 'Nine plates'}
FRAMED = ('framed', 'framed+mat', 'floater')
UP = 1 / 1.5  # a picture is drawn at most 1/1.5 of its own pixels wide: 1.5 file pixels per CSS pixel, sharp on a 2x screen (Ron, 2026-12-12)
# Sharper files on the project pages and /projects/ (site rule I1, 2026-12-07): each photo below is served there from its
# larger, sharper twin in images/projects/p4/. The original file stays as it is for every other page that shows it.
SHARP = {f'/images/projects/{n}.jpg': f'/images/projects/p4/{n}.webp' for n in (
    'bauhaus-2', 'bauhaus-entry', 'caesarea-estate-1', 'closter-dining', 'costa', 'herzliya-entrance', 'hope-artwork', 'manet',
    'ramat-gan-living', 'storks-wall', 'stregis-horses', 'waldorf-lobby')}


def sharp(src):
    return SHARP.get(src, src)


def sharp_img(img):
    """A copy of an image entry (hero, cover, figure) whose src is its sharper twin, if it has one."""
    return dict(img, src=SHARP[img['src']]) if img and img.get('src') in SHARP else img


def pct(x):
    return f'{x * 100:.3f}%'.replace('.000%', '%')


def frame_html(plate, eager=False):
    """One plate in its frame. Widths in the spec are fractions of the artwork's width (frames.js of the mockups);
    each layer's padding is turned into a percentage of its own containing block, so the frame keeps its proportion
    at every width, and the frame's width is set from the plate row's target height (--ph) and the file's aspect."""
    f = plate.get('frame') or {'type': 'photo'}
    t = f.get('type', 'photo')
    w, h = sc.need_dims(plate['src'])
    m = lw = mw = mt = mb = g = 0.0
    if t in FRAMED:
        m, lw = f.get('m', 0.03), f.get('lw', 0) or 0
        mw = f.get('mw', 0) or 0
        mt = f.get('mwt', mw) if f.get('mwt') is not None else mw
        mb = f.get('mwb', mw) if f.get('mwb') is not None else mw
        g = f.get('gap', 0) if t == 'floater' else 0
    k = 1 + 2 * (m + lw + mw + g)
    c1 = k - 2 * m
    c2 = c1 - 2 * lw
    c3 = c2 - 2 * mw
    style = (f"--ar:{w / h:.4f};--k:{k:.4f};--wmax:{round(w * UP * k)}px;--pf:{pct(m / k)};--pl:{pct(lw / c1) if c1 else '0%'};"
             f"--pms:{pct(mw / c2)};--pmt:{pct(mt / c2)};--pmb:{pct(mb / c2)};--pg:{pct(g / c3)};"
             f"--face:{f.get('face', '#1d1c1b')};--lip:{f.get('lip', 'transparent')};--mat:{f.get('mat', 'transparent')};--gapc:{f.get('gapColor', '#111')}")
    kind = t.replace('+', '-')
    glass = ' data-glass' if t in ('framed', 'framed+mat') else ''
    img = (f'<img src="{plate["src"]}" alt="{H.escape(plate.get("alt_en", ""), quote=True)}" width="{w}" height="{h}"'
           f'{"" if eager else " loading=\"lazy\""}>')
    return (f'<span class="fr fr--{kind}" data-profile="{f.get("profile", "flat")}"{glass} style="{style}">'
            f'<span class="fr__face"><span class="fr__lip"><span class="fr__mat"><span class="fr__gap">{img}</span></span></span></span></span>')


def nat_img(src, alt, eager=False):
    w, h = sc.need_dims(src)
    return (f'<img src="{src}" alt="{H.escape(alt or "", quote=True)}" width="{w}" height="{h}" style="--w:{round(w * UP)}px;--ar:{w / h:.4f}"'
            f'{"" if eager else " loading=\"lazy\""}>')


def slug_id(text):
    return re.sub(r'[^a-z0-9]+', '-', H.unescape(re.sub(r'<[^>]+>', '', text)).lower()).strip('-')


def story_body(body):
    """The page body as the story: its figures move to the space section, and each h2 gets an id (the hotels hub
    links to its properties by them)."""
    body = re.sub(r'<figure>.*?</figure>', '', body, flags=re.S)
    return re.sub(r'<h2>(.*?)</h2>', lambda m: f'<h2 id="{slug_id(m.group(1))}">{m.group(1)}</h2>', body)


def body_figures(body):
    out = []
    for m in re.finditer(r'<figure>(.*?)</figure>', body, re.S):
        src = re.search(r'src="([^"]+)"', m.group(1)).group(1)
        alt = re.search(r'alt="([^"]*)"', m.group(1))
        cap = re.search(r'<figcaption>(.*?)</figcaption>', m.group(1), re.S)
        out.append({'src': src, 'alt_en': H.unescape(alt.group(1)) if alt else '', 'caption_en': cap.group(1) if cap else ''})
    return out


# Sharper files on the catalogue pages only (Ron, 2026-12-12: every picture at least 1.5 file pixels per CSS pixel, sharp
# on a 2x screen): the larger version of a file where the larger version keeps the work as it is. Every other file stays
# as it is and is drawn no wider than its pixels allow (--cap, --hw).
SHARP_B = {f'/images/projects/{a}': f'/images/projects/p4/{b}-hi.webp' for a, b in (
    ('p4/storks-wall.webp', 'storks-wall'), ('p4/ramat-gan-living.webp', 'ramat-gan-living'), ('p4/bauhaus-2.webp', 'bauhaus-2'),
    ('p4/bauhaus-entry.webp', 'bauhaus-entry'), ('p4/waldorf-lobby.webp', 'waldorf-lobby'))}


def sharp_b(img):
    img = sharp_img(img)
    return dict(img, src=SHARP_B[img['src']]) if img and img.get('src') in SHARP_B else img


def landscape(src):
    w, h = sc.need_dims(src)
    return w > h * 1.15


def cat_figures(p):
    """The page's photographs in the order the P4 page showed them: the cover (unless the plate leads), then the space
    figures (the hero when it is not the cover, the catalogue's own figures, the body's figures), without repeats and
    without the plates. Each entry carries 'n', its Fig. number on the P4 page (None for the cover)."""
    c = p['catalogue']
    hero = sharp_b(p.get('hero_image') or {})
    cover = sharp_b(c.get('cover', None))
    if cover is None and hero:
        cover = hero
    plates = c.get('plates') or []
    used = {cover['src']} if cover else set()
    used |= {pl['src'] for pl in plates}
    figs = []
    if hero and hero['src'] not in used:
        figs.append(hero)
    figs += [sharp_b(f) for f in (c.get('space') or {}).get('figs', []) + body_figures(p['body_en'])]
    seen, keep = set(used), []
    for f in figs:
        if f['src'] in seen:
            continue
        seen.add(f['src'])
        keep.append(dict(f, n=len(keep) + 1))
    return (dict(cover, n=None) if cover else None), keep


CONNECTIVE = r'(Then|And|But|So|Also)\b'  # a sentence opening on one of these needs the one before it


# Pictures that are the works themselves, flat, not a photograph of the space: never the full-bleed hero.
HERO_NOT = {'/images/projects/storks-triptych.jpg'}
# Composites of several photos: shown whole (framed), never cropped full bleed.
HERO_FRAMED = {'/images/projects/p4/bauhaus-2-hi.webp'}


def cat_hero(p):
    """The B hero (spec lock 2026-12-12): the first landscape photograph of the page (the P4 cover, else the first space
    figure); else the hero_image; else the first plate, whole on the dark ground. Returns (figure, art) where art means
    the picture is shown whole (contain) rather than as a full-bleed photograph."""
    c = p['catalogue']
    cover, figs = cat_figures(p)
    for f in ([cover] if cover else []) + figs:
        if landscape(f['src']) and f['src'] not in HERO_NOT:
            return f, False
    hero = sharp_b(p.get('hero_image') or {})
    if hero:
        f = next((x for x in figs if x['src'] == hero['src']), None) or (cover if cover and cover['src'] == hero['src'] else dict(hero, n=None))
        return f, True
    if c.get('plates'):
        pl = c['plates'][0]
        return {'src': pl['src'], 'alt_en': pl.get('alt_en', ''), 'caption_en': '', 'n': None, 'plate': True}, True
    return None, False


def fig_caption(f):
    """A figure's caption as the P4 page wrote it: a space figure keeps its Fig. number and its caption as written; the
    cover's caption is escaped text."""
    if f.get('n'):
        return f'<b>Fig. {f["n"]}</b>{f.get("caption_en", "")}'
    return H.escape(f.get('caption_en', ''))


def cap_style(src, floor=1.5):
    """--nw (the file's width in px) and --cap: the widest the picture may be drawn so it keeps at least `floor` file
    pixels per CSS pixel (sharp on a 2x screen, Ron 2026-12-12), and --ar."""
    w, h = sc.need_dims(src)
    return f'--ar:{w / h:.4f};--cap:{round(w / floor)}px'


def story_rows(body):
    """body_en as rows: each h2 (with its id) on the left, its words on the right. Words before the first h2 make the
    first row, under the kicker The story."""
    body = lazy_images(story_body(body)).strip()
    parts = re.split(r'(<h2 id="[^"]*">.*?</h2>)', body, flags=re.S)
    rows = []
    pre = parts[0].strip()
    if pre:
        rows.append(f'''
    <div class="srow"><p class="c-kicker">The story</p><div class="sbody prose">{pre}</div></div>''')
    for i in range(1, len(parts), 2):
        h2 = parts[i].replace('<h2 ', '<h2 class="serif" ', 1)
        rows.append(f'''
    <div class="srow">{h2}<div class="sbody prose">{parts[i + 1].strip()}</div></div>''')
    head = '' if pre else '\n    <p class="c-kicker shead">The story</p>'
    return head + ''.join(rows)


def catalogue_html(p):
    """A project page in the business page layout (Mockup B, Ron's pick of 2026-12-12; spec lock
    2026-12-12-project-page-b): hero, opener with the specs strip, the works on paper, the space, the story as rows,
    the close. Same words, images and links as the P4 page; layout only."""
    c = p['catalogue']
    hero_src = sharp_img(p.get('hero_image') or {})
    kicker, _ = kickers(p)
    plates = c.get('plates') or []
    tq = c.get('technique') or {}
    sp = c.get('space') or {}
    hf, art = cat_hero(p)
    _, figs = cat_figures(p)
    figs = [f for f in figs if not hf or f['src'] != hf['src']]
    long = ' long' if len(p['title_en']) > 44 else ''
    # 1. hero
    mode = ''
    if hf:
        w, h = sc.need_dims(hf['src'])
        # full bleed only when the file stays sharp across a 1440 screen (2160 px for 1.5 file pixels per CSS pixel);
        # a smaller landscape file is framed at its own shape, never wider than --hw; a portrait or plate is shown whole
        if art:
            mode = ' art'
        elif w < 2160 or h < 930 or hf['src'] in HERO_FRAMED:
            mode = ' framed'
        focus = sc.focus_style(hf) if not art else ''
        inner = focus[len(' style="'):-1] + ';' if focus else ''
        cap = fig_caption(hf)
        capb = f'<figcaption class="c-hero-cap">{cap}</figcaption>' if cap else ''
        heroimg = (f'<img src="{hf["src"]}" alt="{H.escape(hf.get("alt_en", ""), quote=True)}" width="{w}" height="{h}" '
                   f'style="{inner}{cap_style(hf["src"])}" loading="eager" fetchpriority="high">')
        fig = f'<figure class="c-hero-fig">{heroimg}{capb}</figure>'
    else:
        fig = ''
    hero_box = f' style="--hw:{round(w / 1.5)}px;--hh:{round(h / 1.5)}px;--har:{w / h:.4f}"' if hf else ''
    out = [f'''
<section class="c-hero{mode}{'' if hf else ' type'}" id="top"{hero_box}>
  <div class="c-hero-box">{fig}
  <div class="c-hero-copy">
    <p class="c-kicker">Projects · {H.escape(kicker)}</p>
    <h1 class="c-hero-lines serif{long}">{H.escape(p['title_en'])}</h1>
    {'<a class="c-btn" href="' + sc.WRITE_PATH + '" data-write data-loc="hero">Write to Stav</a>' if p.get('lead_write') else ''}
  </div></div>
</section>''']
    # technique words: each is shown once. The opener's line is the space intro, else the technique's first line, else its
    # second when that one stands alone (not opening on a connective); what the opener used is not repeated below.
    line, more = tq.get('line_en', ''), tq.get('more_en', '')
    p4_figs = cat_figures(p)[1]  # the P4 page showed the space intro only above its space figures: same words, so here too
    if sp.get('intro_en') and p4_figs:
        open_line = sp['intro_en']
    elif line:
        open_line, line = line, ''
    elif more and not re.match(CONNECTIVE, more):
        open_line, more = more, ''
    else:
        open_line = ''
    if not line and more and re.match(CONNECTIVE, more):
        more = ''  # a lone sentence opening on a connective reads out of context; it stays in the story, where it belongs
    # 2. opener: the answer (lead_en) first in the markup, the line beside it on the left
    specs = tq.get('specs', [])
    ops = ''.join(f'<li><strong>{H.escape(k)}</strong> <span>{H.escape(v)}</span></li>' for k, v in specs)
    nops = min(max(len(specs), 2), 5)  # 5 specs sit in one row of 5, never 4 and an orphan
    # when the opener took the whole technique, its kicker comes with it
    tq_kick = '<p class="c-kicker">The technique</p>' if tq and open_line and not (line or more) and open_line != sp.get('intro_en') else ''
    left = f'<div class="c-open-l">{tq_kick}<p class="c-open-line serif{' long' if len(open_line) > 90 else ''}">{H.escape(open_line)}</p></div>' if open_line else ''
    out.append(f'''
<section class="plead"><p class="c-open-answer">{p['lead_en']}</p>{left}{f'<ul class="c-ops n{nops}">{ops}</ul>' if ops else ''}</section>''')

    def tech_block(kick='The technique', tag='h2'):
        if not (line or more):
            return ''
        k = f'<p class="c-kicker">{H.escape(kick)}</p>' if kick else ''
        l = f'<{tag} class="pt-line serif">{H.escape(line)}</{tag}>' if line else ''
        m = f'<p class="pt-more">{H.escape(more)}</p>' if more else ''
        return k + l + m

    details = ''
    if c.get('details'):
        ab = 'abcdefghijkl'
        lis, side = '', 10 ** 6
        for i, d in enumerate(c['details']):
            dw, dh = sc.need_dims(d['src'])
            side = min(side, dw, dh)
            lis += (f'<li><span class="sq"><img src="{d["src"]}" alt="{H.escape(d["label_en"], quote=True)}" '
                    f'width="{dw}" height="{dh}" loading="lazy"></span><i>{ab[i]}. {H.escape(d["label_en"])}</i></li>')
        # every square the same size, at most half its smallest source's pixels (2 file pixels per CSS pixel)
        details = f'<div class="pdet"><h3>Details</h3><p>Cut from the photographs of the works.</p><ul style="--dw:{side // 2}px;--n:{min(len(c['details']), 6)}">{lis}</ul></div>'
    # 3. the works, on paper
    tech_done = False
    if plates:
        n = len(plates)
        title = c.get('plates_title_en') or PLATE_WORDS.get(n, f'{n} plates')
        label = c.get('plates_label_en') or 'The works'
        prop = f'<span class="pprop">{sc.BA_LABEL[0]}.</span>' if hero_src.get('proposal') else ''
        def plate_style(fr):  # the plate's drawn width, for the shrink-wrapped rows (css: .pcat .plates.many)
            ar, k, wm = (re.search(r'--' + v + r':([\d.]+)', fr).group(1) for v in ('ar', 'k', 'wmax'))
            return f' style="--fw:calc(var(--ph) * {ar} * {k});--fm:{wm}px"'
        items = ''.join(f'''
      <figure class="plate"{plate_style(fr)}>{fr}<figcaption>{prop}<span class="no">Plate {ROMAN[i]}</span><b>{H.escape(pl['title_en'])}</b><span class="pnote">{H.escape(pl.get('line_en', ''))}</span></figcaption></figure>'''
            for i, pl in enumerate(plates) for fr in [frame_html(pl, eager=(hf or {}).get('plate') and i == 0)])
        if n == 1:
            side = tech_block() + details
            out.append(f'''
<section class="paper pworks one">
  <div class="pw-grid">
    <div class="pw-plate"><p class="lbl">{H.escape(label)} · {H.escape(title)}</p><div class="plates one">{items}
    </div></div>
    <div class="pw-side">{side}</div>
  </div>
</section>''')
        else:
            cls = ' many' if n > 3 else ''
            if c.get('layout') == 'tri':
                cls += ' tri'
            tb = tech_block()
            if tb and details:
                row = f'<div class="pw-row"><div class="pw-text">{tb}</div>{details}</div>'
            elif tb:
                row = f'<div class="pw-row solo{" two" if line and more else ""}"><div class="pw-text">{tb}</div></div>'
            elif details:
                row = f'<div class="pw-row solo">{details}</div>'
            else:
                row = ''
            out.append(f'''
<section class="paper pworks">
  <div class="pw-head"><p class="lbl">{H.escape(label)}</p><h2>{H.escape(title)}</h2></div>
  <div class="plates{cls}">{items}
  </div>{row}
</section>''')
        tech_done = True
    # 4. in the space
    head_tech = '' if tech_done else tech_block()
    if figs or head_tech:
        t = sp.get('title_en')
        left = f'<h2 class="c-h2 serif">{H.escape(t or "In the space")}</h2>'
        if not figs:  # no figure left: the technique alone, as its own head
            left = ''
        right = f'<div class="pt">{head_tech}</div>' if head_tech else ''
        headcls = 'c-head' if (left and right) else 'c-head solo' + ('' if left else ' tech')
        n = len(figs)
        cells = ''
        for i, f in enumerate(figs):
            span = 'n1' if n == 1 else 'n2' if n == 2 else ('w' if (n % 3 == 2 and i >= n - 2) or (n % 3 == 1 and i >= n - 4) else '')
            cells += f'''
    <li class="c-panel {span}" style="{cap_style(f['src'])}"><figure><img src="{f['src']}" alt="{H.escape(f.get('alt_en', ''), quote=True)}"{sc.dims_attr(f['src'])} loading="lazy"><figcaption>{fig_caption(f)}</figcaption></figure></li>'''
        panels = f'\n  <ol class="c-panels pfigs">{cells}\n  </ol>' if figs else ''
        out.append(f'''
<section class="c-walk c-wrap pwalk">
  <div class="{headcls}">{left}{right}</div>{panels}
</section>''')
    # 5. the story
    out.append(f'''
<section class="prows c-wrap">
  <div class="srows">{story_rows(p['body_en'])}
  </div>
</section>''')
    # 6. close: the Write to Stav block of the P4 page's opening, as a centred line and the button
    if p.get('lead_write'):
        out.append(f'''
<section class="pclose">{lead_write_html(p)}</section>''')
    return ''.join(out)


BUSINESS_CSS = '/css/business.css?v=STAMP'


def render_project_page(p, all_pages, projects):
    """A project: full-bleed hero, one serif lead, the story, three more projects, the next one."""
    url = f"{SITE}/{p['path'].strip('/')}/"
    hero = p.get("hero_image")
    og = SITE + (p.get("og_image") or (hero or {}).get("src") or "/og-image.jpg")
    kicker, kicker_he = kickers(p)
    i = projects.index(p)
    nxt = projects[(i + 1) % len(projects)]
    more = [projects[(i + j) % len(projects)] for j in (1, 2, 3)]
    if hero:
        header = f'''
<header class="phero">
  <img src="{hero['src']}" {sc.img_alt(hero.get('alt_en', ''), hero.get('alt_he', ''))}{sc.dims_attr(hero['src'])}{hero_box_style(hero)} loading="eager" fetchpriority="high">
  <div class="scrim"></div>
  <div class="title">
    <p class="eyebrow">{T('Projects · ' + H.escape(kicker), 'פרויקטים · ' + H.escape(kicker_he))}</p>
    <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h1>
    <p class="cap">{T(H.escape(hero.get('caption_en', '')), H.escape(hero.get('caption_he', '')))}</p>
  </div>
</header>
'''
    else:  # no clean photograph of this project yet: a typographic hero, never another project's photo (2026-09-28)
        header = f'''
<header class="phero type">
  <div class="title">
    <p class="eyebrow">{T('Projects · ' + H.escape(kicker), 'פרויקטים · ' + H.escape(kicker_he))}</p>
    <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h1>
  </div>
</header>
'''
    # The opening paragraph paints at its final look on first paint: no .reveal fade (Ron, 2026-11-26, audit item 7:
    # it was the LCP element on three project pages and waited for the fade). The Write to Stav block under it keeps its fade.
    if p.get("catalogue"):  # P4 (2026-12-07): cover, plates, technique, space, story
        body = catalogue_html(p)
    else:
        body = header + f'''
<section class="plead"><p>{T(p['lead_en'], p.get('lead_he', ''))}</p>{lead_write_html(p, reveal=True)}</section>

<section class="section wrap">
  <div class="prose" data-l="he" dir="rtl">
{lazy_images(p.get('body_he', ''))}
  </div>
  <div class="prose" data-l="en">
{lazy_images(sized_images(p['body_en']))}
  </div>
</section>'''
    body += f'''
{faq_html(p)}
<section class="section wrap">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('More projects', 'עוד פרויקטים')}</p></div><a class="arrow" href="/projects/"><span class="ln"></span>{T('Projects', 'פרויקטים')}</a></div>
  <div class="grid3">{''.join(sc.project_card(dict(q, hero_image=sharp_img(q['hero_image'])) if q.get('hero_image') else q, dims=True) for q in more)}
  </div>
  <div class="next reveal">
    <p class="eyebrow">{T('Next project', 'הפרויקט הבא')}</p>
    <a class="big" href="/{nxt['path'].strip('/')}/">{T(H.escape(nxt['title_en']), H.escape(nxt.get('title_he', '')))}</a>
    {related_html(p, all_pages, exclude_projects=True)}
  </div>
</section>
{radar_html(p) if p.get("radar_posts") else ''}'''
    extra = sc.img_preload(first_src(p)) if first_src(p) else ''
    main = sc.main(body)
    if p.get("catalogue"):  # the business page layout (spec lock 2026-12-12): main.lp from css/business.css, plus .pcat
        extra += f'<link rel="stylesheet" href="{BUSINESS_CSS}">\n'
        main = main.replace('<main>', '<main class="lp pcat">', 1)
    return (sc.head(f"{p.get('head_title') or p['title_en']} · THEODORA", p["meta_description"], url, og_image=og, og_type="article",
                    lang="en", ld=ld_blocks(p, url, og), extra=extra)
            + sc.body_open() + sc.nav() + main + sc.tail())


def first_src(p):
    """The first picture a project page shows: its preload. A catalogue page: its hero picture (cat_hero)."""
    hero = p.get('hero_image')
    c = p.get('catalogue')
    if not c:
        return hero['src'] if hero else None
    hf, _ = cat_hero(p)  # the B hero's picture
    return hf['src'] if hf else None


# /projects/ as H5 "Two doors" (Ron's pick, 2026-12-06): the two chapters of the portfolio, private homes and hotels and
# public, as two doors; the chosen door's list shows below. Both lists are in the HTML; PROJECTS_HUB_JS hides the one not
# chosen (no script: both show). The hotels live on one page, so their cards open its sections.
HOTELS_PATH = "/projects/hotels-and-hospitality-collections/"
HOTEL_CARDS = [  # (name, place, line, image, anchor on the hotels page)
    ("Waldorf Astoria Chengdu", "China", "Sculptural works for the lobby.", "/images/projects/waldorf-lobby.jpg", "waldorf-astoria-chengdu-china"),
    ("St. Regis Amman", "Jordan", "The bar with its horse mosaic, the guest rooms and the residences.", "/images/projects/stregis-bar.jpg", "st-regis-amman-jordan"),
    ("Holland America Line", "At sea", "Restaurant and stateroom art.", "/images/projects/hal-restaurant.jpg", "holland-america-line-and-costa-cruises"),
]
COSTA_CARD = ("Costa Cruises", "At sea", "A ship is a hotel that moves. The art has to be planned for motion and for a constant turnover of guests.",
              "/images/projects/p4/costa-restaurant.webp", "holland-america-line-and-costa-cruises")
PROJECTS_HUB_JS = '''<script>
(function () {
  var doors = document.getElementById('doors');
  if (!doors) return;
  function pick(k, scroll) {
    if (k !== 'hotels') k = 'homes';
    ['homes', 'hotels'].forEach(function (x) {
      document.getElementById('door-' + x).setAttribute('aria-current', x === k ? 'true' : 'false');
      document.getElementById(x).hidden = x !== k;
    });
    if (scroll) {
      var head = document.querySelector('#' + k + ' .listhead');
      if (head && head.getBoundingClientRect().top > window.innerHeight * 0.85) head.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }
  doors.addEventListener('click', function (e) {
    var d = e.target.closest('.door');
    if (!d) return;
    e.preventDefault();
    var k = d.getAttribute('data-k');
    history.replaceState(null, '', '#' + k);
    pick(k, true);
  });
  window.addEventListener('hashchange', function () { pick(location.hash.slice(1), false); });
  pick(location.hash.slice(1), false);
})();
</script>'''


def hub_card(p):
    """An H5 card: a flat artwork whole on a dark mat (card.art), else the page's photo filling the frame."""
    card = p.get('catalogue', {}).get('card', {})
    hero = p.get('hero_image') or {}
    art = card.get('art')
    src = sharp(art or hero.get('src'))
    alt = f"{p['title_en']}, {card.get('place_en', '')}. {card.get('line_en', '')}"
    chip = '<span class="ba-chip">Proposal</span>' if hero.get('proposal') else ''
    pic = (f'<span class="frame{" art" if art else ""}"><img src="{src}" alt="{H.escape(alt, quote=True)}"{sc.dims_attr(src)}'
           f'{"" if art else sc.focus_style(hero)} loading="lazy">{chip}</span>')
    return f'''
      <a class="pcard" href="/{p['path'].strip('/')}/">{pic}<span class="meta"><span class="eyebrow">{H.escape(card.get('place_en', ''))}</span></span><h3 class="serif">{H.escape(p['title_en'])}</h3><p>{H.escape(card.get('line_en', ''))}</p></a>'''


def render_projects_hub(title_en, lead_en, projects):
    url = f"{SITE}/projects/"
    homes = [p for p in projects if p['slug'] not in ('hotels-and-hospitality-collections', 'creating-hope-exhibition-un-geneva')]
    expo = [p for p in projects if p['slug'] == 'creating-hope-exhibition-un-geneva']
    door_homes, door_hotels = sharp("/images/projects/closter-dining.jpg"), sharp("/images/projects/stregis-bar.jpg")
    costa = COSTA_CARD
    hotels = ''.join(f'''
        <a class="pcard" href="{HOTELS_PATH}#{a}"><span class="frame"><img src="{sharp(img)}" alt="{H.escape(f'{n}, {pl}. {ln}', quote=True)}"{sc.dims_attr(sharp(img))} loading="lazy"></span><span class="meta"><span class="eyebrow">{H.escape(pl)}</span></span><h3 class="serif">{H.escape(n)}</h3><p>{H.escape(ln)}</p></a>''' for n, pl, ln, img, a in HOTEL_CARDS)
    ex = ''.join(f'''
      <a class="pcard wide" href="/{p['path'].strip('/')}/"><span class="frame"><img src="{sharp(p['hero_image']['src'])}" alt="{H.escape(p['hero_image'].get('alt_en', ''), quote=True)}"{sc.dims_attr(sharp(p['hero_image']['src']))}{sc.focus_style(p['hero_image'])} loading="lazy"></span><span class="txt"><span class="meta"><span class="eyebrow">Exhibition, {H.escape(p['catalogue']['card']['place_en'])}</span></span><h3 class="serif">{H.escape(p['title_en'])}</h3><p>{H.escape(sc.first_sentence(p['lead_en']))}</p><span class="go">View project <span class="arrow">&rarr;</span></span></span></a>''' for p in expo)
    body = f'''
<header class="h5hero">
  <p class="eyebrow gold">Two ways in</p>
  <h1 class="serif">{H.escape(title_en)}</h1>
  <p class="lead">{lead_en}</p>
</header>
<nav class="doors" id="doors" aria-label="Choose a chapter">
  <a class="door" id="door-homes" href="#homes" data-k="homes"><img src="{door_homes}" alt="A dining space in a newly built house in Closter, New Jersey, with three works over the table"{sc.dims_attr(door_homes)} fetchpriority="high"><span class="lab"><b>Private homes</b><span>{len(homes)} projects</span><em>Open <span class="arrow">&rarr;</span></em></span></a>
  <a class="door" id="door-hotels" href="#hotels" data-k="hotels"><img src="{door_hotels}" alt="The bar at the St. Regis Amman with its horse mosaic"{sc.dims_attr(door_hotels)}><span class="lab"><b>Hotels and public</b><span>4 hotels and ships, {len(expo)} exhibition</span><em>Open <span class="arrow">&rarr;</span></em></span></a>
</nav>
<section id="homes" class="h5panel">
  <div class="listhead"><h2 class="serif">Private homes</h2><p>Caesarea, Tel Aviv and the coast, New York and New Jersey.</p></div>
  <div class="h5grid">{''.join(hub_card(p) for p in homes)}
  </div>
</section>
<section id="hotels" class="h5panel">
  <div class="listhead"><h2 class="serif">Hotels and public</h2><p>The four hospitality collections are told together on one page. The exhibition has its own.</p></div>
  <div class="h5grid hotels">
    <a class="pcard wide first" href="{HOTELS_PATH}#{costa[4]}"><span class="frame"><img src="{costa[3]}" alt="{H.escape(f'{costa[0]}, {costa[1]}. A restaurant on board, plates on the wall and a framed work between the windows', quote=True)}"{sc.dims_attr(costa[3])} loading="lazy"></span><span class="txt"><span class="meta"><span class="eyebrow">Cruise ship, {costa[1]}</span></span><h3 class="serif">{costa[0]}</h3><p>{H.escape(costa[2])}</p><span class="go">View the collections <span class="arrow">&rarr;</span></span></span></a>
    <div class="trio">{hotels}
    </div>{ex}
  </div>
</section>
{who_row("projects")}
{PROJECTS_HUB_JS}'''
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title_en, "url": url, "inLanguage": ["en", "he"],
           "isPartOf": {"@id": SITE + "/#site"},
           "hasPart": [{"@type": "WebPage", "name": p["title_en"], "url": f"{SITE}/{p['path'].strip('/')}/"} for p in projects]},
          {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "THEODORA", "item": SITE + "/"},
               {"@type": "ListItem", "position": 2, "name": title_en, "item": url}]}]
    return (sc.head(f"{HUB_HEAD_TITLE['projects']} · THEODORA", HUB_DESC['projects'], url, og_image=SITE + HUBS["projects"][4], lang="en", ld=ld,
                    extra=sc.img_preload(door_homes))
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail())


def ba_card(p):
    """A hub card for a page whose hero is a before/after proposal: the after, marked a proposal, with its file's own
    width and height (2026-11-26)."""
    k = p["before_after"]
    src = f"/images/spaces/{k}_after-1000.webp"
    return f'''
      <a class="card reveal" href="/{p['path'].strip('/')}/">
        <div class="ph"><img src="{src}" {sc.img_alt(sc.spaces()[k]['alt_en'], sc.spaces()[k].get('alt_he', ''))}{sc.dims_attr(src)} loading="lazy"><span class="ba-chip">{T('Proposal', 'הצעה')}</span></div>
        <h3 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h3>
        <p class="muted">{T(H.escape(sc.first_sentence(p['lead_en'])), H.escape(sc.first_sentence(p.get('lead_he', ''))))}</p>
      </a>'''


def hub_srcset(srcset):
    return ", ".join(f"{u} {w}w" for u, w in srcset)


def hub_preload(hero_src, srcset=None):
    """The hub hero's preload (2026-11-26): the same src, and the same srcset and sizes as hub_hero() writes."""
    return sc.img_preload(hero_src, hub_srcset(srcset), "100vw") if srcset else sc.img_preload(hero_src)


def hub_hero(title_en, title_he, lead_en, lead_he, hero_src, alt_attr, srcset=None):
    """A hub's hero (.phero.hub): the photo, the name as the h1 and the sentence as the lead. alt_attr: the img's alt
    attribute(s), already formed. srcset (optional, 2026-10-25): [(path, width)] candidates, the hero_src among them;
    hero_src stays the src, so a browser without srcset gets the same file as before."""
    ss = (f' srcset="{hub_srcset(srcset)}" sizes="100vw"') if srcset else ''
    return f'''
<header class="phero hub">
  <img src="{hero_src}"{ss} {alt_attr}{sc.dims_attr(hero_src)} loading="eager" fetchpriority="high">
  <div class="scrim"></div>
  <div class="title">
    <h1 class="serif">{T(H.escape(title_en), H.escape(title_he))}</h1>
    <p class="lead">{T(lead_en, lead_he)}</p>
  </div>
</header>
'''


HUB_CTA = f'''
<section class="section wrap tight">
  <div class="cta reveal">
    <h2 class="serif">{T(CTA_EN, CTA_HE)}</h2>
    <a class="btn" href="{sc.WRITE_PATH}" data-write data-loc="page-end">{T('Write to Stav', 'כתבו לסתיו')}</a>
    {sc.phone_link('cta')}
  </div>
</section>
'''


def render_hub(section, title_en, title_he, lead_en, lead_he, pages, hero_src, hero_alt, guides=()):
    """A hub: the hero, the cards, and on /advisory/ the guides group after them (guides: the guide pages with a hero
    diagram, as .gcards; Fable's design, 2026-09-29). Since 2026-10-01 the group shows the first sc.GUIDES_MAX guides and
    the "All guides" arrow to /guide/, which lists them all. Every card and every guide shown is in the CollectionPage's hasPart."""
    url = f"{SITE}/{section}/"
    guides = list(guides)[:sc.GUIDES_MAX]
    # every card image carries its file's width and height and stays lazy (2026-11-26: no card is in a desktop first
    # view; on a phone the first card is, but loading it eagerly made Lighthouse's LCP worse on /projects/ and
    # /advisory/, mobile and desktop, measured, so it was left lazy)
    cards = "".join(sc.project_card(p, dims=True) if (p.get("hero_image") or p["section"] == "projects") else ba_card(p) if p.get("before_after") else f'''
      <a class="card reveal" href="/{p['path'].strip('/')}/">
        <h3 class="serif">{T(H.escape(p['title_en']), H.escape(p.get('title_he', '')))}</h3>
        <p class="muted">{T(H.escape(strip_tags(p['meta_description'])), H.escape(snippet(p.get('lead_he') or '')))}</p>
      </a>''' for p in pages)
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": title_en, "url": url, "inLanguage": ["en", "he"],
           "isPartOf": {"@id": SITE + "/#site"},
           "hasPart": [{"@type": "WebPage", "name": p["title_en"], "url": f"{SITE}/{p['path'].strip('/')}/"} for p in list(pages) + guides]},
          {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "THEODORA", "item": SITE + "/"},
               {"@type": "ListItem", "position": 2, "name": title_en, "item": url}]}]
    body = f'''{hub_hero(title_en, title_he, lead_en, lead_he, hero_src, f'alt="{H.escape(hero_alt, quote=True)}"' + sc.focus_style({"focus": HUB_FOCUS.get(section)}))}
<section class="section wrap tight">
  <div class="grid3">{cards}
  </div>
</section>{sc.guides_section(guides, GUIDES_HUB_H2, GUIDES_HUB_SUB, arrow=True, tight=True, described=section == "advisory")}
{who_row(section)}{HUB_CTA}'''
    desc = HUB_DESC.get(section) or cut_desc(strip_tags(lead_en))
    return (sc.head(f"{HUB_HEAD_TITLE.get(section, title_en)} · THEODORA", desc, url, og_image=SITE + hero_src, lang="en", ld=ld,
                    extra=hub_preload(hero_src))
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail())


# /guide/, the guides index (2026-10-01): every built guide, in the six categories of site_chrome.GUIDE_BUCKETS, under
# a sticky category bar. A guide must sit in exactly one category (by slug, in display order): the build stops on a
# guide in none or in two, and on a slug that is not a guide page, so a new guide cannot go missing from the index.
GUIDE_INDEX = {
    "path": "guide",
    "title": "Guides to Choosing and Placing Art",
    "h1": ("Guides to choosing and placing art", "מדריכים לבחירת אמנות ולמיקומה"),
    "lead": ("Plain answers to the questions people ask before they buy or hang a piece: what size, how high, which work, and for which space. Most come with drawings to scale and the measurements in inches and centimeters.",
             "תשובות פשוטות לשאלות ששואלים לפני שקונים או תולים יצירה: באיזה גודל, באיזה גובה, איזו עבודה, ולאיזה חלל. לרובן מצורפים שרטוטים בקנה מידה והמידות באינצ'ים ובסנטימטרים."),
    "description": "Practical guides to choosing, sizing and hanging art for homes, offices, clinics, hotels and restaurants, with drawings to scale. By Stav Theodor, THEODORA.",
    "hero_src": "/images/home2/hod-hasharon.jpg",
    # QA review 2026-10-25: the hero showed the 810 px file at 1280 px wide; the same photo exists at 976 px (the
    # project page's own file), so it is the larger candidate. Neither file is resized or re-encoded.
    "hero_srcset": [("/images/home2/hod-hasharon.jpg", 810), ("/images/projects/hod-hasharon.jpg", 976)],
    "hero_alt": ("Open living space in a Hod Hasharon villa, a large figurative artwork of a woman's face dissolving into red roses on a concrete wall, garden and pool beyond the glass",
                 "חלל מגורים פתוח בווילה בהוד השרון, עבודה פיגורטיבית גדולה של פני אישה שנמסים לוורדים אדומים על קיר בטון, גינה ובריכה מעבר לזכוכית"),
}
# The groups are the six guide categories, site_chrome.GUIDE_BUCKETS (2026-10-01): the same list the nav's Guides panel
# reads, so the panel, the phone menu and this page cannot disagree.

# The Where I work block (2026-11-01): after the last guide group and before the footer's closing block, one link to
# each local page and each released segment page, the anchor text being that page's own primary term. Never
# /wealth-managers/.
GUIDE_WHERE = {
    "heading": ("Where I work, and for whom", "איפה אני עובדת, ועבור מי"),
    "links": [
        ("/art-curator-new-jersey/", "art consultant in New Jersey", "יועצת אמנות בניו ג'רזי"),
        ("/art-curator-new-york/", "art advisor in New York City", "יועצת אמנות בניו יורק"),
        ("/art-consultant-tenafly-nj/", "art consultant in Tenafly", "יועצת אמנות בטנפליי"),
        ("/art-advisor-bergen-county/", "art advisor in Bergen County", "יועצת אמנות במחוז ברגן"),
        ("/art-advisor-westchester-ny/", "art advisor in Westchester", "יועצת אמנות בווסטצ'סטר"),
        ("/restaurants/", "art for restaurants", "אמנות למסעדות"),
        ("/hotels/", "art for hotels", "אמנות למלונות"),
        ("/law-firms/", "art for law firms", "אמנות למשרדי עורכי דין"),
        ("/medical-practices/", "art for medical practices", "אמנות למרפאות"),
        ("/investment-firms/", "art for investment firms", "אמנות לחברות השקעות"),
    ],
}


def guide_where():
    """/guide/'s Where I work block: the heading, then the ten links in GUIDE_WHERE's order."""
    links = "".join(f'<a href="{u}">{T(en, he)}</a>' for u, en, he in GUIDE_WHERE["links"])
    return f'''
<section class="section wrap tight" id="where-i-work">
  <div class="head reveal"><div class="lead"><h2 class="serif">{T(*GUIDE_WHERE["heading"])}</h2></div></div>
  <div class="readnext who-row reveal">{links}</div>
</section>
'''


def guide_groups(pages):
    """[(key, (h2_en, h2_he), [guide page])] for /guide/: sc.GUIDE_BUCKETS filled with the built guides that have a card."""
    gs = {p["slug"]: p for p in pages if p["section"] == "guide" and sc.guide_cardable(p) and not check(p, "")}
    sc.guide_buckets_check({p["slug"] for p in pages if p["section"] == "guide"})
    return [(k, h2, [gs[s] for s in slugs if s in gs]) for k, h2, _, slugs in sc.GUIDE_BUCKETS]


# The category bar's script: --nav-h follows the nav's real height (the bar sticks right under it), and an
# IntersectionObserver over the groups underlines the group being read (the last one whose heading has passed 40% of
# the screen, the last group at the very bottom), scrolling the bar sideways on a phone to keep it in view.
GUIDE_BAR_JS = '''<script>
(function () {
  var bar = document.querySelector('.gbar'), nav = document.querySelector('.nav');
  if (!bar) { return; }
  var strip = bar.querySelector('.gbar-in');
  var links = Array.prototype.slice.call(bar.querySelectorAll('a'));
  var groups = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
  var root = document.documentElement, current = null;
  function navH() { if (nav) { root.style.setProperty('--nav-h', Math.round(nav.getBoundingClientRect().height) + 'px'); } }
  function pick() {
    var line = window.innerHeight * 0.4, on = -1;
    groups.forEach(function (g, i) { if (g && (g.querySelector('.head') || g).getBoundingClientRect().top <= line) { on = i; } });
    if (window.innerHeight + window.pageYOffset >= document.documentElement.scrollHeight - 4) { on = groups.length - 1; }
    if (bar.getBoundingClientRect().top > (nav ? nav.getBoundingClientRect().height : 0) + 1) { on = -1; }
    var a = on >= 0 ? links[on] : null;
    if (a === current) { return; }
    links.forEach(function (l) { l.classList.toggle('on', l === a); if (l === a) { l.setAttribute('aria-current', 'true'); } else { l.removeAttribute('aria-current'); } });
    current = a;
    if (a && strip.scrollWidth > strip.clientWidth) {
      var ar = a.getBoundingClientRect(), sr = strip.getBoundingClientRect();
      strip.scrollBy({ left: (ar.left + ar.width / 2) - (sr.left + sr.width / 2), behavior: 'smooth' });
    }
  }
  navH();
  window.addEventListener('resize', function () { navH(); pick(); });
  if ('IntersectionObserver' in window) {
    var steps = []; for (var i = 0; i <= 20; i++) { steps.push(i / 20); }
    var io = new IntersectionObserver(pick, { threshold: steps });
    groups.forEach(function (g) { if (g) { io.observe(g); } });
    io.observe(bar);
  }
  window.addEventListener('scroll', function () { if (!('IntersectionObserver' in window)) { pick(); } }, { passive: true });
  window.addEventListener('load', function () { navH(); pick(); });
  pick();
})();
</script>'''


def render_guide_index(pages):
    """/guide/: the hub hero, then one section per group (an h2 and the guide cards, sc.gcards); the footer's closing block ends it.
    A CollectionPage whose hasPart is every guide listed, and a BreadcrumbList Home, Guides (the names of a guide's trail)."""
    g = GUIDE_INDEX
    url = f"{SITE}/{g['path']}/"
    groups = [(k, h2, gs) for k, h2, gs in guide_groups(pages) if gs]
    listed = [p for _, _, gs in groups for p in gs]
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "@id": url + "#page", "name": g["h1"][0], "url": url,
           "description": g["description"], "inLanguage": ["en", "he"], "isPartOf": {"@id": SITE + "/#site"},
           "about": {"@id": SITE + "/#org"},
           "hasPart": [{"@type": "Article", "headline": p["title_en"], "url": f"{SITE}/{p['path'].strip('/')}/"} for p in listed]},
          {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
               {"@type": "ListItem", "position": 2, "name": GUIDE_CRUMB_HUB[0], "item": url}]}]
    sections = "".join(f'''
<section class="section wrap tight guide-group" id="{k}">
  <div class="head reveal">
    <div class="lead"><p class="eyebrow">{T('Guides', 'מדריכים')}</p><h2 class="serif">{T(*h2)}</h2></div>
  </div>
  {sc.gcards(gs, described=True)}
</section>
''' for k, h2, gs in groups)
    tabs = "".join(f'<a href="#{k}">{T(*h2)}</a>' for k, h2, _ in groups)
    gbar = f'''<nav class="gbar" aria-labelledby="gbar-l"><span class="vh" id="gbar-l">{T('Guide categories', 'קטגוריות המדריכים')}</span>
  <div class="gbar-in wrap">{tabs}</div>
</nav>
'''
    top = hub_hero(*g["h1"], *g["lead"], g["hero_src"], sc.img_alt(*g["hero_alt"]), g.get("hero_srcset")) + gbar
    body = sections + guide_where()  # the footer carries the closing line
    # The main landmark starts after the category bar here (2026-11-15): the bar is sticky, and inside <main> it would
    # let go of the screen where main ends, above the footer; as a child of <body> it keeps pinning to the end as before.
    return (sc.head(f"{g['title']} · THEODORA", g["description"], url, og_image=SITE + g["hero_src"], lang="en", ld=ld,
                    extra=hub_preload(g["hero_src"], g.get("hero_srcset")))
            + sc.body_open() + sc.nav() + top + sc.main(body) + sc.tail(scripts=GUIDE_BAR_JS)), len(listed)


def who_row(section):
    """The projects hub's Who I work with row (Ron's SEO brief, 2026-09-29, P1.5): the seven pages for one kind of
    client each, the same list as every footer (site_chrome.WHO_I_WORK_WITH)."""
    if section != "projects":
        return ""
    links = "".join(f'<a href="{u}">{T(en, he)}</a>' for u, en, he in sc.WHO_I_WORK_WITH)
    return f'''
<section class="section wrap tight">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('Who I work with', 'עם מי אני עובדת')}</p></div></div>
  <div class="readnext who-row reveal">{links}</div>
</section>
'''


# /contact/ (Ron's SEO brief, 2026-09-29, P1.1): a real, indexable page in place of the old redirect stub to /#contact.
# The phone, the email with the mail fallback panel, the contact form once site_chrome.FORM_ENDPOINT is set, the service
# area, Art Radar on WhatsApp and the Yelp listing. No hours until Ron confirms them. No street address, ever.
CONTACT = {
    "path": "contact",
    "title": "Contact THEODORA, Art Advisor in Tenafly, NJ",
    "description": "Write to Stav Theodor, art curator and advisor in Tenafly, NJ, about one wall, a whole home, an office or a client's project. Or call (201) 351-8367.",
    "h1": ("Write to Stav", "כתבו לסתיו"),
    # The lede under the h1 (the Curator's /contact/ copy, 2026-11-27): /contact/ only; sc.FOOTER_CTA stays for the footers.
    "lead": ("One wall or a whole home, an office or a hotel, a client's project or an artist you read about on Art Radar: write to me here. A few lines are enough to start.",
             "קיר אחד או בית שלם, משרד או מלון, פרויקט של לקוח או אמן שקראתם עליו ב-Art Radar: כתבו לי כאן. כמה שורות מספיקות כדי להתחיל."),
    # The card heading and the three check lines, /contact/ only (2026-11-27); every other card keeps sc.CONTACT_HEAD and sc.CONTACT_LINES.
    "card_head": ("Here is how it starts.", "כך זה מתחיל."),
    "card_lines": [
        ("I read every message myself and reply by email,&nbsp;personally.", "אני קוראת כל הודעה בעצמי ועונה במייל, אישית."),
        ("If it fits, a first conversation by phone or in the space itself.", "אם זה מתאים, שיחה ראשונה בטלפון או בחלל עצמו."),
        ("I can also work from your designer's or architect's plans, without a site visit.", "אני יכולה לעבוד גם מהתוכניות של המעצב או האדריכל שלכם, בלי להגיע לחלל."),
    ],
    "area": ("Based in Tenafly, New Jersey. Serving Tenafly, Bergen County, New Jersey, New York City and California, with projects in Tel Aviv, and online with clients anywhere.",
             "מבוססת בטנפליי, ניו ג'רזי. משרתת את טנפליי, מחוז ברגן, ניו ג'רזי, ניו יורק וקליפורניה, עם פרויקטים בתל אביב, ועובדת אונליין עם לקוחות בכל מקום."),
    "yelp": ("Find THEODORA on Yelp", "THEODORA ב-Yelp"),
    "gbp": ("Find THEODORA on Google Maps", "THEODORA בגוגל מפות"),  # the Google Business Profile, its url from content/entity.json sameAs (sc.profiles())
}
# The insertion point under the contact card and before Where I work (wave 1, inbound, 2026-10-24), rendered flush
# after the card: CONTACT_AFTER_CARD below. Order under the card: the reviews (sc.reviews_block(), 2026-10-24), then the
# after the yes lines.
# C3 (the Curator's wave 1 copy deck, 2026-10-24): what happens after the client says yes, three lines traced to BRIEF
# (framers and the install team, the certificate of insurance, budget and timeline). /contact/ only.
CONTACT_AFTER_YES_H2 = ('What happens once you say yes?', 'מה קורה אחרי שאומרים כן?')
CONTACT_AFTER_YES = [
    ('<strong>Framing and installation.</strong> Expert framers frame the work, and my own team installs it, after hours for an office.',
     '<strong>מסגור והתקנה.</strong> המסגור נעשה אצל ממסגרים מקצועיים, והצוות שלי מתקין את היצירה, ובמשרדים אחרי שעות העבודה.'),
    ('<strong>Insurance.</strong> I carry insurance, and my certificate of insurance can name your landlord or managing agent.',
     '<strong>ביטוח.</strong> יש לי ביטוח, ובאישור הביטוח שלי יכולים להופיע בעל הנכס או חברת הניהול שלכם.'),
    ('<strong>Budget and timeline.</strong> I work within the budget and timeline you approved, and the job is finished only when the art is installed and you are fully satisfied.',
     '<strong>תקציב ולוח זמנים.</strong> אני עובדת בתוך התקציב ולוח הזמנים שאישרתם, והעבודה מסתיימת רק כשהאמנות מותקנת ואתם מרוצים לגמרי.'),
]
CONTACT_AFTER_CARD = (f'''
  {sc.reviews_block()}
  <div class="after-yes reveal">
    <h2 class="serif">{T(*CONTACT_AFTER_YES_H2)}</h2>
    <ul class="yes-lines">{"".join(f"<li>{T(en, he)}</li>" for en, he in CONTACT_AFTER_YES)}</ul>
  </div>''')


# The service area as a row of place names on /contact/ (2026-09-29), beside the full sentence in CONTACT["area"]
CONTACT_PLACES = [("Tenafly", "טנפליי"), ("Bergen County", "מחוז ברגן"), ("New Jersey", "ניו ג'רזי"),
                  ("New York City", "ניו יורק"), ("California", "קליפורניה"), ("Tel Aviv", "תל אביב")]


def render_contact():
    """/contact/ (redesigned 2026-09-29): the h1 and the closing line, then the same contact block as the homepage's
    #contact (site_chrome.contact_act: since 2026-10-06 the contact card, its Contact eyebrow dropped because the header
    above already says it), then the service area. The footer under it is the quiet one (no second closing block)."""
    url = f"{SITE}/{CONTACT['path']}/"
    intro_en, intro_he = CONTACT["lead"]
    ld = [{"@type": "ContactPage", "@id": url + "#page", "url": url, "name": CONTACT["title"],
           "about": {"@id": SITE + "/#org"}, "inLanguage": ["en", "he"]},
          {"@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Contact", "item": url}]}]
    places = "".join(f"<li>{T(en, he)}</li>" for en, he in CONTACT_PLACES)
    gbp = H.escape(next(u for u, en, he in sc.profiles() if en == 'Google Maps'), quote=True)
    body = f'''
<header class="phead contact-head">
  <p class="eyebrow">{T('Contact', 'יצירת קשר')}</p>
  <h1 class="serif">{T(*CONTACT["h1"])}</h1>
  <p class="lead">{T(intro_en, intro_he)}</p>
</header>

<section class="section wrap tight contact-page">
  {sc.contact_act(f"/{CONTACT['path']}/", h='h2', loc='contact', eyebrow=False, form_first=True,
                  head=CONTACT["card_head"], lines=CONTACT["card_lines"])}{CONTACT_AFTER_CARD}
  <div class="contact-area reveal">
    <p class="eyebrow">{T('Where I work', 'איפה אני עובדת')}</p>
    <ul class="places">{places}</ul>
    <p class="area">{T(*CONTACT["area"])}</p>
    <div class="more">
      <a class="arrow" href="{sc.WHATSAPP}" target="_blank" rel="noopener"><span class="ln"></span>{T('Art Radar on WhatsApp', 'Art Radar בוואטסאפ')}</a>
      <a class="arrow" href="{sc.YELP}" target="_blank" rel="noopener"><span class="ln"></span>{T(*CONTACT["yelp"])}</a>
      <a class="arrow" href="{gbp}" target="_blank" rel="noopener"><span class="ln"></span>{T(*CONTACT["gbp"])}</a>
    </div>
  </div>
</section>
'''
    return (sc.head(CONTACT["title"], CONTACT["description"], url, lang="en", ld=ld)
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail(quiet=True, scripts=sc.CONTACT_WRITE_JS))  # Write to Stav here moves to the form, no reload


# /privacy/ (loop Q-053, 2026-11-19): the disclosure Microsoft Clarity's terms ask for, covering Google Analytics too.
# Strings by the Curator, Hebrew twins included. Indexable and in sitemap-pages.xml like /contact/ and /about/; every
# footer links it (site_chrome.footer(), the museum's page_foot() and the hand-made museum pages).
PRIVACY = {
    "path": "privacy",
    "title": "Privacy | THEODORA",
    "description": "How stavtheodor.com uses Google Analytics, Microsoft Clarity and Formspree, which outside services some pages load, and how to reach me about your data.",
    "eyebrow": ("Privacy", "פרטיות"),
    "h1": ("Privacy on this site", "פרטיות באתר הזה"),
    # who runs the site, the first paragraph (Curator copy, 2026-11-28); the last updated and copyright lines close the page
    "business": ("I run this site under THEODORA, a business name registered in New Jersey. I am Stav Theodor, and I am based in Tenafly, New Jersey.",
                 "את האתר הזה אני מפעילה תחת THEODORA, שם עסק רשום בניו ג'רזי. אני סתיו תאודור, והבסיס שלי בטנפליי, ניו ג'רזי."),
    "updated": ("Last updated: November 29, 2026", "עדכון אחרון: 28 בנובמבר 2026"),
    "copyright": ("© 2026 THEODORA. Text and images on this site belong to THEODORA unless another credit is shown, and every artwork remains the copyright of its artist. Please do not copy them without permission.",
                  "© 2026 THEODORA. הטקסטים והתמונות באתר שייכים ל-THEODORA, אלא אם מופיע קרדיט אחר, וזכויות היוצרים בכל יצירת אמנות שמורות לאמנים שיצרו אותה. אין להעתיק אותם ללא רשות."),
    "paras": [
        ("I use Google Analytics and Microsoft Clarity on this site to understand how visitors use it: the pages viewed, clicks and scrolling. Both services use cookies to do this.",
         "אני משתמשת באתר הזה בגוגל אנליטיקס ובמיקרוסופט קלריטי כדי להבין איך מבקרים משתמשים בו: העמודים שנצפים, הלחיצות והגלילה. שני השירותים משתמשים בעוגיות לשם כך."),
        ("The form you use to write to me is handled by Formspree, which sends what you fill in, such as your name, email and message, to my inbox, along with the page you wrote from, the first page of your visit and the site that linked you here, if any. The form also sends a source field, which records the utm_source tag in the link to the first page of your visit when that tag is on a short list (a search engine, an AI assistant, my newsletter or my Google Business Profile), and stays empty otherwise.",
         "הטופס שדרכו אתם כותבים לי מופעל על ידי שירות פורמספרי, שמעביר את מה שמילאתם, כמו השם, האימייל וההודעה, לתיבת האימייל שלי, יחד עם העמוד שממנו כתבתם, העמוד הראשון בביקור שלכם והאתר שהפנה אתכם לכאן, אם היה כזה."),
        ("Two museum pages load a typeface from Google Fonts and some museum pages show images from Wikimedia, so, as with any service your browser contacts, those services may receive your IP address and the address of the page.",
         "שני עמודים במוזיאון טוענים גופן מגוגל פונטס וחלק מעמודי המוזיאון מציגים תמונות מוויקימדיה, ולכן, כמו כל שירות שהדפדפן שלכם פונה אליו, השירותים האלה עשויים לקבל את כתובת הרשת שלכם ואת כתובת העמוד."),
        ('I do not sell any data. Google and Microsoft explain how they handle data in the <a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google Privacy Policy</a> and the <a href="https://privacy.microsoft.com/privacystatement" target="_blank" rel="noopener">Microsoft Privacy Statement</a>.',
         'אני לא מוכרת שום מידע. גוגל ומיקרוסופט מסבירות איך הן מטפלות במידע ב<a href="https://policies.google.com/privacy" target="_blank" rel="noopener">מדיניות הפרטיות של גוגל</a> וב<a href="https://privacy.microsoft.com/privacystatement" target="_blank" rel="noopener">הצהרת הפרטיות של מיקרוסופט</a>.'),
        ('If you have a question about your data, write to me at <a href="mailto:stav@stavtheodor.com">stav@stavtheodor.com</a>.',
         'אם יש לכם שאלה על המידע שלכם, כתבו לי <span style="white-space:nowrap">ל-<a href="mailto:stav@stavtheodor.com">stav@stavtheodor.com</a></span>.'),
    ],
}


def render_privacy():
    """/privacy/: the header, who runs the site, then five short paragraphs, then the last updated and copyright lines.
    The quiet footer, as on /contact/."""
    url = f"{SITE}/{PRIVACY['path']}/"
    ld = [{"@type": "WebPage", "@id": url + "#page", "url": url, "name": PRIVACY["title"],
           "description": PRIVACY["description"], "about": {"@id": SITE + "/#org"}, "inLanguage": ["en", "he"]},
          {"@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "Privacy", "item": url}]}]
    rows = [PRIVACY["business"]] + PRIVACY["paras"]
    tail = lambda i: "\n" + "\n".join(f'<p class="muted">{PRIVACY[k][i]}</p>' for k in ("updated", "copyright"))
    paras_he = "\n".join(f"<p>{he}</p>" for en, he in rows) + tail(1)
    paras_en = "\n".join(f"<p>{en}</p>" for en, he in rows) + tail(0)
    body = f'''
<header class="phead">
  <p class="eyebrow">{T(*PRIVACY["eyebrow"])}</p>
  <h1 class="serif">{T(*PRIVACY["h1"])}</h1>
</header>

<section class="section wrap tight">
  <div class="prose" data-l="he" dir="rtl">
{paras_he}
  </div>
  <div class="prose" data-l="en">
{paras_en}
  </div>
</section>
'''
    return (sc.head(PRIVACY["title"], PRIVACY["description"], url, lang="en", ld=ld)
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail(quiet=True))


# /about/ (2026-09-29): a real, indexable About page in place of the old redirect stub to /#about. The opening paragraph
# states the entity facts in plain sentences (what THEODORA is, who runs it, where, for whom, how to reach her); everything
# after it is copy already published on the site, read from its source at build time so the two never drift: the
# homepage's #about and #what-i-do paragraphs and service lines (templates/home.html), the partner pages' two promises
# (content/pages/for-designers.json, for-brokers.json) and the page titles of the pages it links. No new claim.
ABOUT = {
    "path": "about",
    "title": "Stav Theodor, Art Curator and Art Advisor",
    "description": "Stav Theodor is an art curator with more than 15 years in the art world, since 2010. She founded THEODORA in 2020. Based in Tenafly, NJ, she works anywhere.",
    "h1": ("About THEODORA and Stav Theodor", "אודות THEODORA וסתיו תאודור"),
    # The opening portrait (the Tenafly page's hero, a real photograph); stav-portrait.jpg stays the og:image
    "portrait": ("/images/projects/stav-couch.webp", 1000, 1250,
                 "Stav Theodor seated on a pale linen sofa beneath a framed painting of a woman playing the piano, hung on a walnut panelled wall",
                 "סתיו תאודור יושבת על ספה מפשתן בהיר, מתחת לציור ממוסגר של אישה מנגנת בפסנתר, התלוי על קיר מחופה עץ אגוז"),
    "og_image": "/images/stav-portrait.jpg",
    # "Who is Stav Theodor?" (AIO play 4, 2026-11-01): the entity answer, answer first, every fact traced to BRIEF.md
    "who_is": ("I am Stav Theodor, an art curator, art advisor and art consultant with more than 15 years in the art world, since 2010. I founded THEODORA Art Advisory by Stav Theodor in 2020; before THEODORA I did curatorial work in established museums and managed an art gallery in Tel Aviv. I am based in Tenafly, New Jersey, and I work with clients anywhere, online and in person. My clients are interior designers and architects, private collectors, home owners, business owners, and hotels and hospitality groups.",
               "אני סתיו תאודור, אוצרת אמנות ויועצת אמנות, עם יותר מ-15 שנה בעולם האמנות, מאז 2010. את THEODORA Art Advisory by Stav Theodor ייסדתי ב-2020. לפני THEODORA עסקתי באוצרות במוזיאונים מבוססים וניהלתי גלריה לאמנות בתל אביב. הבסיס שלי בטנפליי, ניו ג'רזי, ואני עובדת עם לקוחות בכל מקום, אונליין ופנים אל פנים. הלקוחות שלי הם מעצבי פנים ואדריכלים, אספנים פרטיים, בעלי בתים, בעלי עסקים, ומלונות וקבוצות אירוח."),
    # The hero's proof line (Theo, 2026-11-14), under the opening paragraph: the hospitality work and the UN exhibition,
    # BRIEF.md lines 88 to 92 and 97, each linked to its project page
    "proof": ("Alongside private homes, I have spent years building art concepts and collections while collaborating with <a href=\"/projects/hotels-and-hospitality-collections/\">luxury hospitality leaders</a>, among them the Waldorf Astoria Chengdu, the St. Regis Amman and Holland America Line. "
              "I also curated <a href=\"/projects/creating-hope-exhibition-un-geneva/\">Creating Hope</a>, an exhibition of works by 27 Israeli artists, presented at the United Nations Offices in Geneva, Switzerland, in June 2024.",
              "לצד בתים פרטיים, עבדתי שנים על קונספטים ואוספים של אמנות בשיתוף פעולה עם <a href=\"/projects/hotels-and-hospitality-collections/\">מובילים בתחום האירוח היוקרתי</a>, ובהם וולדורף אסטוריה צ'נגדו, סנט רג'יס עמאן והולנד אמריקה ליין. "
              "אצרתי גם את <a href=\"/projects/creating-hope-exhibition-un-geneva/\">Creating Hope</a>, תערוכה ובה עבודות של 27 אמנים ישראלים, שהוצגה במשרדי האומות המאוחדות בז'נבה, שווייץ, ביוני 2024."),
    # Who I represent, second paragraph (Theo, 2026-11-14): the installation promise, BRIEF.md lines 52 and 54
    "install": ("I work with you until the art is on the wall: I have <a href=\"/advisory/framing-and-installing-large-scale-art/\">my own installation team</a>, and I install after hours, so offices, practices, restaurants and hotels can keep working.",
                "אני עובדת איתכם עד שהאמנות תלויה על הקיר: יש לי <a href=\"/advisory/framing-and-installing-large-scale-art/\">צוות התקנה משלי</a>, ואני מתקינה אחרי שעות העבודה, כך שמשרדים, קליניקות, מסעדות ומלונות יכולים להמשיך לעבוד."),
    # The credentials sentence the homepage's #about carried until 2026-09-29 (its facts are now the credentials strip there)
    "credentials": ("I am an art curator with an M.A. in art history from the Faculty of Arts at Ben-Gurion University and a diploma in curatorial and museum studies from the Faculty of Arts at Tel Aviv University. Today I am based in Tenafly, New Jersey, and work in New York, across Bergen County and in Tel Aviv, and online with clients anywhere.",
                    "אני אוצרת אמנות, בעלת תואר שני בתולדות האמנות מהפקולטה למדעי הרוח והחברה באוניברסיטת בן-גוריון ותעודה בלימודי אוצרות ומוזיאולוגיה מהפקולטה לאמנויות באוניברסיטת תל אביב. היום הבסיס שלי בטנפליי, ניו ג'רזי, ואני עובדת בניו יורק, ברחבי מחוז ברגן ובתל אביב, ואונליין עם לקוחות בכל מקום."),
    # Two real project photographs, each with a caption already published on its project page (read at build time):
    # (page path, image src, width, height, where the caption comes from: "hero" or the body figure)
    "photos": [("projects/creating-hope-exhibition-un-geneva", "/images/projects/stav-gallery.jpg", 1600, 1153, "hero"),
               ("projects/caesarea-sea-view-villa-triptych", "/images/projects/storks-wall.jpg", 1600, 1200, "body")],
}
# The disambiguation line (Ron, 2026-09-29): AI engines mixed THEODORA up with two unrelated advisories with similar
# names. The same sentence closes the /about/ opening paragraph, sits in content/entity.json (disambiguatingDescription),
# llms.txt, answers.md and agent.txt.
DISAMBIG = ("THEODORA Art Advisory by Stav Theodor is based in Tenafly, New Jersey, and is not affiliated with "
            "Theadora Art Advisory (Los Angeles) or TSG Art Advisory.",
            "THEODORA Art Advisory by Stav Theodor פועלת מטנפליי, ניו ג'רזי, ואינה קשורה ל-Theadora Art Advisory "
            "(לוס אנג'לס) או ל-TSG Art Advisory.")
# Who I work with on /about/: the footer's seven client pages plus the two audiences without a page of their own
# (AGENTS.md: designers, private collectors, home and business owners), in the order of the entity's opening sentence.
ABOUT_WHO_EXTRA = [(None, "Private collectors", "אספנים פרטיים"), (None, "Home and business owners", "בעלי בתים ובעלי עסקים")]


def home_twins(region):
    """Twins read from templates/home.html: a variant region's (en, he) by its name; 'about' for the (en, he) of each
    body paragraph of the #about section; 'about_line' for its serif statement; 'creds' for the credentials strip's
    markup, whole; 'services' for the ((en, he) heading, (en, he) line) of each service column; 'represent' for the
    (en, he) of the homepage's #represent paragraph."""
    tpl = open("templates/home.html", encoding="utf-8").read()
    # the template is English only since 2026-11-29: the Hebrew of a pair is "" (the Hebrew twin, when there is one)
    pair = re.compile(r'<span data-l="en">(.*?)</span>(?:<span data-l="he" dir="rtl">(.*?)</span>)?', re.S)
    about = re.search(r'<section class="section wrap" id="about">(.*?)</section>', tpl, re.S).group(1)
    if region == "about":
        return [pair.match(m).groups('') for m in re.findall(r'<p class="body">(.*?)</p>', about, re.S)]
    if region == "about_line":
        return pair.search(re.search(r'<h2 class="serif about-line">(.*?)</h2>', about, re.S).group(1)).groups('')
    if region == "represent":
        sec = re.search(r'<section class="section wrap represent" id="represent">(.*?)</section>', tpl, re.S).group(1)
        return pair.match(re.search(r'<p class="body">(.*?)</p>', sec, re.S).group(1)).groups('')
    if region == "creds":
        return re.search(r'<dl class="creds[^"]*">.*?</dl>', about, re.S).group(0)
    if region == "services":
        sec = re.search(r'<section class="cols" id="services"[^>]*>(.*?)</section>', tpl, re.S).group(1)
        return [(pair.search(h).groups(''), pair.search(d).groups(''))
                for h, d in re.findall(r'<h3 class="serif">(.*?)</h3><p class="desc">(.*?)</p>', sec, re.S)]
    return pair.search(re.search(rf'<!--variant:{region}-->(.*?)<!--/variant:{region}-->', tpl, re.S).group(1)).groups('')


def page_by_path(pages, path):
    return next(p for p in pages if p["path"].strip("/") == path)


def about_rows(pages):
    """The reading rows of /about/: [(h2 (en, he), [(en, he) block, ...])]; every sentence is the site's own, published
    elsewhere. A block is a paragraph's inner html, or ('ul', [(en, he) item, ...])."""
    bg = home_twins("about")  # [experience and THEODORA, before THEODORA and recent projects]
    statement = home_twins("intro_statement")
    how = home_twins("what_i_do_p1")
    where = home_twins("what_i_do_p2")
    services = home_twins("services")
    des, bro, adv = (page_by_path(pages, x) for x in ("for-designers", "for-brokers", "for-advisors"))
    credit = ("The credit is yours. I say so to the buyer.", "הקרדיט שלכם. אני אומרת את זה לקונה.")
    assert credit[0] in bro["body_en"], "the brokers' promise changed on /for-brokers/; update the copy of it in about_rows()"
    tenafly = page_by_path(pages, "art-consultant-tenafly-nj")
    bg_h2 = (re.findall(r"<h2>(.*?)</h2>", tenafly["body_en"])[5], "הרקע שלי")  # the page JSON is English only since 2026-11-29
    assert bg_h2 == ("My background", "הרקע שלי"), bg_h2
    link = lambda p, lang: f'<a href="/{p["path"].strip("/")}/">{H.escape(p.get("title_" + lang, ""))}</a>'
    both = lambda f: tuple(f(i, lang) for i, lang in enumerate(("en", "he")))
    return [
        (("Who is Stav Theodor?", "מי היא סתיו תאודור?"), [ABOUT["who_is"]]),
        (bg_h2, [bg[0], bg[1], ABOUT["credentials"]]),
        (("What I do", "מה אני עושה"), [statement, how,
                                       ("ul", [both(lambda i, _: f"<strong>{h[i]}.</strong> {d[i]}.") for h, d in services])]),
        (("Who I represent", "את מי אני מייצגת"), [home_twins("represent"), ABOUT["install"]]),
        (("Where I work", "איפה אני עובדת"), [where]),
        (("For partners", "לשותפים"), [both(lambda i, l: f'{des.get("lead_" + l, "")} {link(des, l)}.'),
                                       both(lambda i, l: f"{credit[i]} {link(bro, l)}."),
                                       both(lambda i, l: f"{link(adv, l)}.")]),
    ]


def about_rows_html(pages):
    out = ""
    for (h_en, h_he), blocks in about_rows(pages):
        cols = []
        for i, lang in enumerate(("en", "he")):
            html = ""
            for b in blocks:
                if b[0] == "ul":
                    html += "<ul>" + "".join(f"<li>{it[i]}</li>" for it in b[1]) + "</ul>"
                else:
                    html += f"<p>{b[i]}</p>"
            cols.append(html)
        out += f'''
  <div class="story-row reveal">
    <h2 class="serif">{T(h_en, h_he)}</h2>
    <div class="prose" data-l="en">{cols[0]}</div>
    <div class="prose" data-l="he" dir="rtl">{cols[1]}</div>
  </div>'''
    return out


def about_photos(pages):
    """Two real project photographs, each captioned with the words its project page already gives it."""
    figs = ""
    for path, src, w, h, where in ABOUT["photos"]:
        p = page_by_path(pages, path)
        if where == "hero":
            hi = p["hero_image"]
            assert hi["src"] == src, (path, hi["src"])
            alt, cap = (hi["alt_en"], hi.get("alt_he", "")), (hi["caption_en"], hi.get("caption_he", ""))
        else:
            got = []
            for lang in ("en",):  # the page JSON is English only since 2026-11-29
                m = re.search(rf'<img src="{re.escape(src)}" alt="([^"]*)"\s*/?><figcaption>(.*?)</figcaption>', p["body_" + lang])
                assert m, f"{path}: the figure with {src} left the {lang} body; update ABOUT['photos']"
                got.append(m.groups())
            got.append(("", ""))
            alt, cap = (got[0][0], got[1][0]), (got[0][1], got[1][1])
        figs += f'''
    <figure class="about-photo reveal">
      <a href="/{path}/"><img src="{src}" {sc.img_alt(*alt)} width="{w}" height="{h}" loading="lazy" decoding="async"></a>
      <figcaption><a href="/{path}/">{T(H.escape(p["title_en"]), H.escape(p.get("title_he", "")))}</a>{T(cap[0], cap[1], cls="cap")}</figcaption>
    </figure>'''
    return figs


# /about/'s links (consultant v2 signed strings, section 4, 2026-11-29): 10 links in two columns, every anchor the footer's
# own (the NY page's FAQ anchor for /for-designers/); the ~48 advisory and guide pages are reached through /advisory/
# and /guide/, and the Contact link left (one ask, P9: the page closes with Write to Stav).
ABOUT_LINKS = [
    (("Where I work", "איפה אני עובדת"), [
        ("/art-curator-new-jersey/", "Art consultant in New Jersey", "יועצת אמנות בניו ג'רזי"),
        ("/art-curator-new-york/", "Art advisor in New York City", "יועצת אמנות בניו יורק"),
        ("/art-advisor-bergen-county/", "Art advisor in Bergen County", "יועצת אמנות במחוז ברגן"),
        ("/art-consultant-tenafly-nj/", "Art consultant in Tenafly", "יועצת אמנות בטנפליי"),
        ("/art-advisor-westchester-ny/", "Art advisor in Westchester", "יועצת אמנות בווסטצ'סטר"),
    ]),
    (("Explore", "באתר"), [
        ("/for-designers/", "Art consultant for interior designers", "יועצת אמנות למעצבי פנים"),
        ("/projects/", "Projects", "פרויקטים"),
        ("/advisory/", "Art advisory", "ייעוץ אמנות"),
        ("/guide/", "Guides", "מדריכים"),
        ("/radar/", "Art Radar", "Art Radar"),
    ]),
]


def about_links(pages):
    """Where else to go from /about/: the places and the site's main sections (ABOUT_LINKS), then the profiles."""
    html = ""
    for (h_en, h_he), links in ABOUT_LINKS:
        a = "".join(f'<a href="{u}">{T(H.escape(en), H.escape(he))}</a>' for u, en, he in links)
        html += f'''
    <div><p class="eyebrow">{T(h_en, h_he)}</p><div class="readnext">{a}</div></div>'''
    # Find THEODORA on (Ron's plan, 2026-10-10), a fourth column: the profiles (six since LinkedIn, 2026-11-28), their addresses read from the sameAs of
    # content/entity.json by sc.profiles(), which stops the build if one is missing; each opens in a new tab, like the
    # footer's Instagram link.
    a = "".join(f'<a href="{H.escape(u, quote=True)}" target="_blank" rel="noopener">{T(H.escape(en), H.escape(he))}</a>'
                for u, en, he in sc.profiles())
    html += f'''
    <div><p class="eyebrow">{T("Find THEODORA on", "מצאו את THEODORA ברשת")}</p><div class="readnext">{a}</div></div>'''
    return html


def render_about(pages):
    """/about/ (redesigned 2026-09-29): a portrait-led opening (the homepage's serif statement, the h1 as a quiet line,
    the entity paragraph), the homepage's credentials strip, the practice story in short rows, Who I work with, two
    real project photographs, the closing ask (Write to Stav first, 2026-11-14), and the links."""
    url = f"{SITE}/{ABOUT['path']}/"
    src, w, h, alt_en, alt_he = ABOUT["portrait"]
    line = home_twins("about_line")
    lead_en = ("THEODORA Art Advisory by Stav Theodor is an art curation and advisory practice, founded and run by Stav Theodor, an art curator and advisor. "
               "THEODORA is based in Tenafly, New Jersey, and serves Tenafly, Bergen County, New Jersey, New York City and California, with projects in Tel Aviv, and works online with clients anywhere. "
               "It works with private homes, interior designers and architects, private collectors, law firms, investment firms, "
               "wealth managers, medical practices, restaurants and boutique hotels. "
               + DISAMBIG[0])
    lead_he = ("THEODORA Art Advisory by Stav Theodor היא פרקטיקה של אוצרות וייעוץ אמנות, שייסדה ומנהלת סתיו תאודור, אוצרת ויועצת אמנות. "
               "THEODORA מבוססת בטנפליי, ניו ג'רזי, ומשרתת את טנפליי, מחוז ברגן, ניו ג'רזי, ניו יורק וקליפורניה, עם פרויקטים בתל אביב, ועובדת אונליין עם לקוחות בכל מקום. "
               "היא עובדת עם בתים פרטיים, מעצבי פנים ואדריכלים, אספנים פרטיים, משרדי עורכי דין, חברות השקעה, "
               "מנהלי הון, מרפאות, מסעדות ומלונות בוטיק. "
               + DISAMBIG[1])
    who = [sc.WHO_I_WORK_WITH[0]] + ABOUT_WHO_EXTRA + sc.WHO_I_WORK_WITH[1:]
    who_html = "".join(
        (f'<a class="who-item" href="{u}"><span class="nm">{T(en, he)}</span><span class="ln"></span></a>' if u
         else f'<span class="who-item"><span class="nm">{T(en, he)}</span></span>') for u, en, he in who)
    ld = [{"@type": "AboutPage", "@id": url + "#page", "url": url, "name": ABOUT["title"], "description": ABOUT["description"],
           "inLanguage": ["en", "he"], "isPartOf": {"@id": SITE + "/#site"},
           "mainEntity": [{"@id": SITE + "/#org"}, {"@id": SITE + "/#stav"}], "about": {"@id": SITE + "/#org"},
           "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + src}},
          {"@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
              {"@type": "ListItem", "position": 2, "name": "About", "item": url}]}]
    body = f'''
<header class="about-hero wrap">
  <figure class="ah-portrait"><img src="{src}" {sc.img_alt(alt_en, alt_he)} width="{w}" height="{h}" loading="eager" fetchpriority="high" decoding="async"></figure>
  <div class="ah-text">
    <p class="eyebrow">{T('About', 'אודות')}</p>
    <p class="serif ah-line">{T(*line)}</p>
    <h1 class="ah-h1">{T(*ABOUT["h1"])}</h1>
    <p class="ah-lead">{T(lead_en, lead_he)}</p>
    <p class="ah-proof">{T(*ABOUT["proof"])}</p>
    <p class="about-sig"><span class="nm">{T('Stav Theodor', 'סתיו תאודור')}</span><span class="role">{T('Founder, art curator and advisor', 'מייסדת, אוצרת ויועצת אמנות')}</span></p>
  </div>
</header>

<section class="section wrap tight">
  {home_twins("creds")}
</section>

<section class="section wrap story">{about_rows_html(pages)}
</section>

<section class="section wrap">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('Who I work with', 'עם מי אני עובדת')}</p><h2 class="serif">{T('Art for every kind of space', 'אמנות לכל סוג של חלל')}</h2></div></div>
  <div class="who-grid reveal">{who_html}</div>
</section>

<section class="section wrap">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('Projects', 'פרויקטים')}</p></div><a class="arrow" href="/projects/"><span class="ln"></span>{T('All projects', 'כל הפרויקטים')}</a></div>
  <div class="about-photos">{about_photos(pages)}
  </div>
</section>

<section class="section wrap">
  <div class="about-cta reveal">
    <h2 class="serif">{T(CTA_EN, CTA_HE)}</h2>
    <div class="acts">
      <a class="btn solid" href="{sc.WRITE_PATH}" data-write data-loc="page-end">{T('Write to Stav', 'כתבו לסתיו')}</a>
      {sc.phone_link('cta')}
    </div>
  </div>
</section>

<section class="section wrap tight">
  <div class="about-more reveal">{about_links(pages)}
  </div>
</section>

'''
    # the portrait is the first screen's picture (the LCP): preloaded like every other hero (2026-11-28, Track 3)
    return (sc.head(f'{ABOUT["title"]} · THEODORA', ABOUT["description"], url, og_image=SITE + ABOUT["og_image"], lang="en", ld=ld,
                    extra=sc.img_preload(ABOUT["portrait"][0]))
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail(quiet=True))


def check(p, out):
    bad = []
    if sc.dash_leftovers(sc.undash_html(out)): bad.append("em/en dash the sanitizer cannot place")
    if re.search(r"\b\d{3}[ .-]\d{3}[ .-]\d{4}\b|\+1 ?\(?\d{3}", out.replace(sc.PHONE_TEL, "").replace(sc.PHONE_SCHEMA, "").replace(sc.PHONE, "")):
        bad.append("phone number other than the business line")
    for k in ["title_en", "lead_en", "body_en", "meta_description"]:
        if not p.get(k): bad.append(f"missing {k}")
    if p["section"] == "projects" and not p.get("hero_image") and not p.get("place_en"):
        bad.append("project page without hero_image needs place_en for its card")
    if p.get("before_after") and p["before_after"] not in sc.spaces(): bad.append(f"before_after {p['before_after']} not in content/spaces.json")
    if "planner" in p and not planner_key(p): bad.append(f"planner {p['planner']!r} not in content/lighting/rules.json pages")
    if p["section"] == "area":
        for k in ("breadcrumb", "service", "og_title"):
            if not p.get(k): bad.append(f"town or county page without {k}")
    return bad


PROJECT_ORDER = [
    'caesarea-garden-villa', 'caesarea-sea-view-villa-triptych', 'closter-new-jersey-new-construction',
    'herzliya-pituach-sea-view-apartment', 'hod-hasharon-private-villa', 'ramat-gan-private-home',
    'caesarea-private-estate', 'caesarea-luxury-residence-home-office', 'manhattan-skyline-residence',
    'tel-aviv-bauhaus-residence', 'tel-aviv-home-of-roni-daloomi', 'tel-aviv-private-residence-shtisel-commission',
    'tel-aviv-renovated-bauhaus-home', 'hotels-and-hospitality-collections', 'creating-hope-exhibition-un-geneva',
]


def ordered_projects(pages):
    by = {p["slug"]: p for p in pages if p["section"] == "projects"}
    missing = [s for s in PROJECT_ORDER if s not in by]
    assert not missing, missing
    extra = sorted(s for s in by if s not in PROJECT_ORDER)
    return [by[s] for s in PROJECT_ORDER + extra]


def ordered_guides(pages):
    """The hub's guides group: every built guide with a hero diagram, in GUIDE_ORDER, then the rest newest first."""
    gs = [p for p in sc.hub_guides(pages) if not check(p, "")]
    known = [next(p for p in gs if p["slug"] == s) for s in GUIDE_ORDER if any(p["slug"] == s for p in gs)]
    return known + sorted((p for p in gs if p not in known), key=lambda p: p.get("date", ""), reverse=True)


HUBS = {
    "advisory": ("Art advisory, answered plainly", "ייעוץ אמנות, בשפה פשוטה",
                 "What an art advisor does, what it costs, and how the work goes from a first conversation to a piece on the wall. Written for people who are about to buy, build, or move.",
                 "מה יועצת אמנות עושה, כמה זה עולה, ואיך התהליך מתקדם משיחה ראשונה ועד יצירה על הקיר. נכתב לאנשים שעומדים לקנות, לבנות או לעבור דירה.",
                 "/images/home2/col-curation.jpg", "Stav Theodor holding a framed work in a gallery corridor lined with paintings"),
    "projects": ("Art curation projects in private homes and hotels", "פרויקטים של אוצרות אמנות בבתים פרטיים ובמלונות",
                 "Homes in Manhattan, New Jersey, Tel Aviv and Caesarea, hotels from Chengdu to Amman, and one exhibition that reached Geneva. Each page tells what the space asked for and what answered it.",
                 "בתים במנהטן, בניו ג'רזי, בתל אביב ובקיסריה, מלונות מצ'נגדו ועד עמאן, ותערוכה אחת שהגיעה לז'נבה. כל עמוד מספר מה החלל ביקש ומה ענה לו.",
                 "/images/projects/waldorf-lobby-hero.jpg", "Lobby of the Waldorf Astoria Chengdu, onyx panels and painted screens curated by THEODORA"),
}
# A hub's <title> and meta description where they differ from its H1 and its lead (Nov 1 2026 report, R2; Ron delegated
# the call on 2026-11-01). Read only in render_hub's sc.head(): the H1, the hero and the CollectionPage name keep HUBS[0].
# A hub not listed keeps its H1 as the title, and a hub with no HUB_DESC string (or an empty one) gets its lead cut by
# cut_desc(): the last full sentence within 158 characters, never a word cut in half (2026-11-28).
HUB_HEAD_TITLE = {"advisory": "Art Advisory, Answered Plainly by a Curator in NJ",
                  "projects": "Art Curation Projects by Stav Theodor"}  # SEO Lead, 2026-11-28
HUB_DESC = {"advisory": "What an art advisor does, how the work goes from a first conversation to a piece on the wall, and how to start. Stav Theodor, Tenafly, NJ. Write to Stav.",
            "projects": "Selected projects by Stav Theodor: homes in Manhattan, New Jersey, Tel Aviv and Caesarea, hotels from Chengdu to Amman, and an exhibition that reached Geneva."}


def cut_desc(text, limit=158):
    """A meta description from a longer text: all of it when it fits, else the last full sentence that ends within
    limit characters, else the words that fit (never a word cut in half)."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    ends = [m.end(1) for m in re.finditer(r"([.!?])(?=\s|$)", text) if m.end(1) <= limit]
    if ends:
        return text[:ends[-1]]
    return text[:limit + 1].rsplit(" ", 1)[0].rstrip(",;:")
# The point of a hub's hero photo that stays in frame when the hero crops it (an object-position, through sc.focus_style).
# /projects/: the Waldorf Chengdu lobby, held a little below center so the sculptures and screens stay in (Ron, 2026-10-06).
HUB_FOCUS = {"projects": "50% 55%", "advisory": "50% 18%"}  # advisory: her head in frame in the clean 16:9 hero (art director, 2026-11-15)


def main():
    sc.guard_index()
    # every page JSON passes tools/check_pages.py before anything is written (2026-09-27): every file under content/ is
    # served publicly, so a page carrying an internal key (editor_note, or a key starting with "_" or "note") stops the build
    if subprocess.run([sys.executable, "tools/check_pages.py"] + sorted(glob.glob("content/pages/*.json"))).returncode:
        sys.exit("build-site-pages: tools/check_pages.py failed, nothing was written (content/PAGE-SPEC.md)")
    pages = load_pages()
    projects = ordered_projects(pages)
    problems = 0
    for p in pages:
        out = (render_project_page(p, pages, projects) if p["section"] == "projects"
               else render_steps_page(p, pages) if p.get("layout") == "steps" else render_article_page(p, pages))
        bad = check(p, out)
        if bad:
            print(f"  BLOCKED {p['path']}: {', '.join(bad)}"); problems += 1; continue
        d = p["path"].strip("/")
        sc.write(os.path.join(d, "index.html"), out, defer=True)
        print(f"  wrote {d}/index.html")
    sc.write(os.path.join(CONTACT["path"], "index.html"), render_contact())
    print(f"  wrote {CONTACT['path']}/index.html" + (" (with the contact form)" if sc.FORM_ENDPOINT else " (no form: site_chrome.FORM_ENDPOINT is empty)"))
    sc.write(os.path.join(ABOUT["path"], "index.html"), render_about(pages))
    print(f"  wrote {ABOUT['path']}/index.html")
    sc.write(os.path.join(PRIVACY["path"], "index.html"), render_privacy())
    print(f"  wrote {PRIVACY['path']}/index.html")
    for sec, (te, th, le, lh, hero_src, hero_alt) in HUBS.items():
        if sec == "projects":
            sec_pages = projects
        else:  # the advisory hub: the two local landing pages first, the town and county pages, then the advisory pages,
            # then the guides whose hero is a before/after (the ten questions guide) as advisory cards; the guides with a
            # hero diagram get their own group after the cards (Fable's design, 2026-09-29; ordered_guides)
            sec_pages = ([p for p in pages if p["section"] == "local"] + [p for p in pages if p["section"] == "area"] + [p for p in pages if p["section"] == sec]
                         + [p for p in pages if p["section"] == "guide" and not p.get("hero_image")])
        sec_pages = [p for p in sec_pages if not check(p, "")]
        guides = ordered_guides(pages)[:sc.GUIDES_MAX] if sec == "advisory" else []
        if not sec_pages: continue
        out = render_projects_hub(te, le, sec_pages) if sec == "projects" else render_hub(sec, te, th, le, lh, sec_pages, hero_src, hero_alt, guides)
        sc.write(os.path.join(sec, "index.html"), out)
        print(f"  wrote {sec}/index.html ({len(sec_pages)} cards" + (f", {len(guides)} guides" if guides else "") + ")")
    out, n = render_guide_index(pages)
    sc.write(os.path.join(GUIDE_INDEX["path"], "index.html"), out)
    print(f"  wrote {GUIDE_INDEX['path']}/index.html ({n} guides)")
    if "--no-sitemap" not in sys.argv:
        subprocess.run([sys.executable, "build-post-pages.py"], check=True)
    if problems: sys.exit(1)


if __name__ == "__main__":
    main()
