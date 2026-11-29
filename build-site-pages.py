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
# BreadcrumbList, [name_en, name_he, path] per step, the page itself last), `service` (the Service node: name,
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
        {"@type": "ListItem", "position": i + 1, "name": en, "item": SITE + path} for i, (en, _he, path) in enumerate(p["breadcrumb"])]}
    ld = [service, crumbs]
    if p.get("faq"):
        ld.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q["q_en"], "acceptedAnswer": {"@type": "Answer", "text": strip_tags(q["a_en"])}} for q in p["faq"]]})
    return ld


def crumbs_html(p):
    """The visible breadcrumb of a town or county page, in place of the eyebrow: every step but the last is a link."""
    steps = []
    for i, (en, he, path) in enumerate(p["breadcrumb"]):
        label = T(H.escape(en), H.escape(he))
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
        <summary><h3 class="serif">{T(H.escape(q["q_en"]), H.escape(q["q_he"]))}</h3><span class="plus" aria-hidden="true"></span></summary>
        <p class="body">{T(q["a_en"], q["a_he"])}</p>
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
        links.append(f'<a href="/{o["path"].strip("/")}/">{T(H.escape(o["title_en"]), H.escape(o.get("title_he") or o["title_en"]))}</a>')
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
        sub = f'\n    <p class="muted">{T(p["cta_sub_en"], p["cta_sub_he"])}</p>'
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
GUIDES_HUB_SUB = ("Each guide answers one question with drawings to scale and the measurements in inches and centimeters.",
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
    cur = T(H.escape(p.get("crumb_en") or p["title_en"]), H.escape(p.get("crumb_he") or p["title_he"]))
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
    same two the Article schema carries (ld_blocks); Updated only when it differs from Published."""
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
    link = lambda o: f'<a href="/{o["path"].strip("/")}/">{T(H.escape(o["title_en"]), H.escape(o.get("title_he") or o["title_en"]))}</a>'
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
    body_en, body_he = lazy_images(p['body_en']), lazy_images(p['body_he'])
    prose = "prose"
    if guide:
        start = 2 if (hi and not ba) else 1  # the hero diagram is Figure 1
        body_en, body_he = h2_ids(number_figures(body_en, "en", start), number_figures(body_he, "he", start))
        prose = "prose guide"
    head = f'''
<header class="phead{' guide' if guide else ''}">
  {top}
  <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p['title_he']))}</h1>
  <p class="lead">{T(p['lead_en'], p['lead_he'])}</p>{guide_byline(p) if guide else ''}{lead_write_html(p)}{hero}
</header>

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
                    lang="en", ld=ld_blocks(p, url, og), extra=sc.ba_preload(ba) if ba else '')
            + sc.body_open() + page_nav(p) + sc.main(body) + sc.tail(scripts='\n'.join(filter(None, [sc.BA_SCRIPT if ba else '', sc.WM_SUB_H1_JS if p.get('nav_sub_en') else '']))))


def page_nav(p):
    """The nav, with the small line under the wordmark when the page JSON has nav_sub_en and nav_sub_he
    (/for-designers/, Ron, 2026-09-29; shown by WM_SUB_H1_JS once the h1 has scrolled away)."""
    return sc.nav(sub=(p['nav_sub_en'], p['nav_sub_he'])) if p.get('nav_sub_en') else sc.nav()


def hero_box_style(hero):
    """The project hero's style: its focus (sc.focus_style) and, since consultant v2 (B.2), --r (width over height) and
    --w (the file's width in px), from which css/theme.css sizes the box before the photo arrives, exactly as the loaded
    photo sizes itself (its own shape, at most 70vh tall, never wider than the column or the file). Without them the box
    was empty until the photo loaded, and the lead under it jumped down: the 0.294 layout shift on the project pages."""
    w, h = sc.need_dims(hero['src'])
    focus = sc.focus_style(hero)
    inner = focus[len(' style="'):-1] + '; ' if focus else ''
    return f' style="{inner}--r:{w / h:.4f};--w:{w}px"'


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
    <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p['title_he']))}</h1>
    <p class="cap">{T(H.escape(hero.get('caption_en', '')), H.escape(hero.get('caption_he', '')))}</p>
  </div>
</header>
'''
    else:  # no clean photograph of this project yet: a typographic hero, never another project's photo (2026-09-28)
        header = f'''
<header class="phero type">
  <div class="title">
    <p class="eyebrow">{T('Projects · ' + H.escape(kicker), 'פרויקטים · ' + H.escape(kicker_he))}</p>
    <h1 class="serif">{T(H.escape(p['title_en']), H.escape(p['title_he']))}</h1>
  </div>
</header>
'''
    # The opening paragraph paints at its final look on first paint: no .reveal fade (Ron, 2026-11-26, audit item 7:
    # it was the LCP element on three project pages and waited for the fade). The Write to Stav block under it keeps its fade.
    body = header + f'''
<section class="plead"><p>{T(p['lead_en'], p['lead_he'])}</p>{lead_write_html(p, reveal=True)}</section>

<section class="section wrap">
  <div class="prose" data-l="he" dir="rtl">
{lazy_images(sized_images(p['body_he']))}
  </div>
  <div class="prose" data-l="en">
{lazy_images(sized_images(p['body_en']))}
  </div>
</section>
{faq_html(p)}
<section class="section wrap">
  <div class="head reveal"><div class="lead"><p class="eyebrow">{T('More projects', 'עוד פרויקטים')}</p></div><a class="arrow" href="/projects/"><span class="ln"></span>{T('Projects', 'פרויקטים')}</a></div>
  <div class="grid3">{''.join(sc.project_card(q, dims=True) for q in more)}
  </div>
  <div class="next reveal">
    <p class="eyebrow">{T('Next project', 'הפרויקט הבא')}</p>
    <a class="big" href="/{nxt['path'].strip('/')}/">{T(H.escape(nxt['title_en']), H.escape(nxt['title_he']))}</a>
    {related_html(p, all_pages, exclude_projects=True)}
  </div>
</section>
{radar_html(p) if p.get("radar_posts") else ''}'''
    return (sc.head(f"{p.get('head_title') or p['title_en']} · THEODORA", p["meta_description"], url, og_image=og, og_type="article",
                    lang="en", ld=ld_blocks(p, url, og), extra=sc.img_preload(hero['src']) if hero else '')
            + sc.body_open() + sc.nav() + sc.main(body) + sc.tail())


def ba_card(p):
    """A hub card for a page whose hero is a before/after proposal: the after, marked a proposal, with its file's own
    width and height (2026-11-26)."""
    k = p["before_after"]
    src = f"/images/spaces/{k}_after-1000.webp"
    return f'''
      <a class="card reveal" href="/{p['path'].strip('/')}/">
        <div class="ph"><img src="{src}" {sc.img_alt(sc.spaces()[k]['alt_en'], sc.spaces()[k].get('alt_he', ''))}{sc.dims_attr(src)} loading="lazy"><span class="ba-chip">{T('Proposal', 'הצעה')}</span></div>
        <h3 class="serif">{T(H.escape(p['title_en']), H.escape(p['title_he']))}</h3>
        <p class="muted">{T(H.escape(sc.first_sentence(p['lead_en'])), H.escape(sc.first_sentence(p['lead_he'])))}</p>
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
        <h3 class="serif">{T(H.escape(p['title_en']), H.escape(p['title_he']))}</h3>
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
    # the Hebrew address's title (before " · THEODORA") and description (consultant v2 strings, 2026-11-29)
    "title_he": "מדריכים לבחירת אמנות ולמיקומה",
    "description_he": "מדריכים מעשיים לבחירה, להתאמת גודל ולתלייה של אמנות לבתים, למשרדים, למרפאות, למלונות ולמסעדות, עם שרטוטים בקנה מידה. מאת סתיו תאודור.",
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
    "title_he": "יצירת קשר עם THEODORA, יועצת אמנות בטנפליי",
    "description_he": "כתבו לסתיו תאודור, אוצרת ויועצת אמנות בטנפליי, ניו ג'רזי, על קיר אחד, בית שלם, משרד או פרויקט של לקוח. כמה שורות מספיקות כדי להתחיל.",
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
    "updated": ("Last updated: November 28, 2026", "עדכון אחרון: 28 בנובמבר 2026"),
    "copyright": ("© 2026 THEODORA. Text and images on this site belong to THEODORA unless another credit is shown, and every artwork remains the copyright of its artist. Please do not copy them without permission.",
                  "© 2026 THEODORA. הטקסטים והתמונות באתר שייכים ל-THEODORA, אלא אם מופיע קרדיט אחר, וזכויות היוצרים בכל יצירת אמנות שמורות לאמנים שיצרו אותה. אין להעתיק אותם ללא רשות."),
    "paras": [
        ("I use Google Analytics and Microsoft Clarity on this site to understand how visitors use it: the pages viewed, clicks and scrolling. Both services use cookies to do this.",
         "אני משתמשת באתר הזה בגוגל אנליטיקס ובמיקרוסופט קלריטי כדי להבין איך מבקרים משתמשים בו: העמודים שנצפים, הלחיצות והגלילה. שני השירותים משתמשים בעוגיות לשם כך."),
        ("The form you use to write to me is handled by Formspree, which sends what you fill in, such as your name, email and message, to my inbox, along with the page you wrote from, the first page of your visit and the site that linked you here, if any.",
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
    "title_he": "סתיו תאודור, אוצרת אמנות ויועצת אמנות",
    "description_he": "סתיו תאודור היא אוצרת אמנות עם יותר מ-15 שנה בעולם האמנות, מאז 2010. היא ייסדה את THEODORA ב-2020. הבסיס שלה בטנפליי, והיא עובדת בכל מקום.",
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
    pair = re.compile(r'<span data-l="en">(.*?)</span><span data-l="he" dir="rtl">(.*?)</span>', re.S)
    about = re.search(r'<section class="section wrap" id="about">(.*?)</section>', tpl, re.S).group(1)
    if region == "about":
        return [pair.match(m).groups() for m in re.findall(r'<p class="body">(.*?)</p>', about, re.S)]
    if region == "about_line":
        return pair.search(re.search(r'<h2 class="serif about-line">(.*?)</h2>', about, re.S).group(1)).groups()
    if region == "represent":
        sec = re.search(r'<section class="section wrap represent" id="represent">(.*?)</section>', tpl, re.S).group(1)
        return pair.match(re.search(r'<p class="body">(.*?)</p>', sec, re.S).group(1)).groups()
    if region == "creds":
        return re.search(r'<dl class="creds[^"]*">.*?</dl>', about, re.S).group(0)
    if region == "services":
        sec = re.search(r'<section class="cols" id="services"[^>]*>(.*?)</section>', tpl, re.S).group(1)
        return [(pair.search(h).groups(), pair.search(d).groups())
                for h, d in re.findall(r'<h3 class="serif">(.*?)</h3><p class="desc">(.*?)</p>', sec, re.S)]
    return pair.search(re.search(rf'<!--variant:{region}-->(.*?)<!--/variant:{region}-->', tpl, re.S).group(1)).groups()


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
    for text, src in ((credit[0], bro["body_en"]), (credit[1], bro["body_he"])):
        assert text in src, "the brokers' promise changed on /for-brokers/; update the copy of it in about_rows()"
    tenafly = page_by_path(pages, "art-consultant-tenafly-nj")
    bg_h2 = (re.findall(r"<h2>(.*?)</h2>", tenafly["body_en"])[5], re.findall(r"<h2>(.*?)</h2>", tenafly["body_he"])[5])
    assert bg_h2 == ("My background", "הרקע שלי"), bg_h2
    link = lambda p, lang: f'<a href="/{p["path"].strip("/")}/">{H.escape(p["title_" + lang])}</a>'
    both = lambda f: tuple(f(i, lang) for i, lang in enumerate(("en", "he")))
    return [
        (("Who is Stav Theodor?", "מי היא סתיו תאודור?"), [ABOUT["who_is"]]),
        (bg_h2, [bg[0], bg[1], ABOUT["credentials"]]),
        (("What I do", "מה אני עושה"), [statement, how,
                                       ("ul", [both(lambda i, _: f"<strong>{h[i]}.</strong> {d[i]}.") for h, d in services])]),
        (("Who I represent", "את מי אני מייצגת"), [home_twins("represent"), ABOUT["install"]]),
        (("Where I work", "איפה אני עובדת"), [where]),
        (("For partners", "לשותפים"), [both(lambda i, l: f'{des["lead_" + l]} {link(des, l)}.'),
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
            alt, cap = (hi["alt_en"], hi["alt_he"]), (hi["caption_en"], hi["caption_he"])
        else:
            got = []
            for lang in ("en", "he"):
                m = re.search(rf'<img src="{re.escape(src)}" alt="([^"]*)"\s*/?><figcaption>(.*?)</figcaption>', p["body_" + lang])
                assert m, f"{path}: the figure with {src} left the {lang} body; update ABOUT['photos']"
                got.append(m.groups())
            alt, cap = (got[0][0], got[1][0]), (got[0][1], got[1][1])
        figs += f'''
    <figure class="about-photo reveal">
      <a href="/{path}/"><img src="{src}" {sc.img_alt(*alt)} width="{w}" height="{h}" loading="lazy" decoding="async"></a>
      <figcaption><a href="/{path}/">{T(H.escape(p["title_en"]), H.escape(p["title_he"]))}</a>{T(cap[0], cap[1], cls="cap")}</figcaption>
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
        # Art Radar sits in a Latin span inside the Hebrew, as the footer sets it
        he_html = lambda he: '<span class="lat" lang="en">Art Radar</span>' if he == "Art Radar" else H.escape(he)
        a = "".join(f'<a href="{u}">{T(H.escape(en), he_html(he))}</a>' for u, en, he in links)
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


HE_TITLE_MAX = 60  # a Hebrew <title> with " · THEODORA", checked only when head_title_he is set (consultant v2, A1.2)


def he_head(p):
    """(title, description) of the page's Hebrew address when the JSON sets head_title_he or meta_description_he;
    a field it does not set is taken from the page itself by lang_split, as before (None for both: all of it is)."""
    t, d = p.get("head_title_he"), p.get("meta_description_he")
    return (f"{t} · THEODORA" if t else None, d or None) if (t or d) else None


def check(p, out):
    bad = []
    t = (he_head(p) or (None, None))[0]
    if t and len(t) > HE_TITLE_MAX:
        bad.append(f"head_title_he: the title with ' · THEODORA' is over {HE_TITLE_MAX} characters")
    if p.get("meta_description_he") and len(p["meta_description_he"]) > 160:
        bad.append("meta_description_he over 160 chars")
    if sc.dash_leftovers(sc.undash_html(out)): bad.append("em/en dash the sanitizer cannot place")
    if re.search(r"\b\d{3}[ .-]\d{3}[ .-]\d{4}\b|\+1 ?\(?\d{3}", out.replace(sc.PHONE_TEL, "").replace(sc.PHONE_SCHEMA, "").replace(sc.PHONE, "")):
        bad.append("phone number other than the business line")
    for k in ["title_en", "title_he", "lead_en", "lead_he", "body_en", "body_he", "meta_description"]:
        if not p.get(k): bad.append(f"missing {k}")
    if p["section"] == "projects" and not p.get("hero_image") and not (p.get("place_en") and p.get("place_he")):
        bad.append("project page without hero_image needs place_en and place_he for its card")
    if p.get("before_after") and p["before_after"] not in sc.spaces(): bad.append(f"before_after {p['before_after']} not in content/spaces.json")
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
# The hubs' Hebrew addresses: title (before " · THEODORA") and description (consultant v2 strings, 2026-11-29)
HUB_HEAD_TITLE_HE = {"advisory": "ייעוץ אמנות בשפה פשוטה, מאוצרת בניו ג'רזי", "projects": "פרויקטים של אוצרות אמנות מאת סתיו תאודור"}
HUB_DESC_HE = {"advisory": "מה עושה יועצת אמנות, איך העבודה מתקדמת משיחה ראשונה ועד יצירה על הקיר, ואיך מתחילים. סתיו תאודור, טנפליי, ניו ג'רזי. כתבו לסתיו.",
               "projects": "פרויקטים נבחרים של סתיו תאודור: בתים במנהטן, בניו ג'רזי, בתל אביב ובקיסריה, מלונות מצ'נגדו ועד עמאן, ותערוכה שהגיעה לז'נבה."}


def he_pair(title_he, desc_he):
    """sc.write()'s he_meta from a Hebrew title (without the suffix) and description, or None when neither is set."""
    return (f"{title_he} · THEODORA" if title_he else None, desc_he or None) if (title_he or desc_he) else None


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
        out = render_project_page(p, pages, projects) if p["section"] == "projects" else render_article_page(p, pages)
        bad = check(p, out)
        if bad:
            print(f"  BLOCKED {p['path']}: {', '.join(bad)}"); problems += 1; continue
        d = p["path"].strip("/")
        sc.write(os.path.join(d, "index.html"), out, defer=True, he_meta=he_head(p))
        print(f"  wrote {d}/index.html")
    sc.write(os.path.join(CONTACT["path"], "index.html"), render_contact(), he_meta=he_pair(CONTACT.get("title_he"), CONTACT.get("description_he")))
    print(f"  wrote {CONTACT['path']}/index.html" + (" (with the contact form)" if sc.FORM_ENDPOINT else " (no form: site_chrome.FORM_ENDPOINT is empty)"))
    sc.write(os.path.join(ABOUT["path"], "index.html"), render_about(pages), he_meta=he_pair(ABOUT.get("title_he"), ABOUT.get("description_he")))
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
        sc.write(os.path.join(sec, "index.html"), render_hub(sec, te, th, le, lh, sec_pages, hero_src, hero_alt, guides),
                 he_meta=he_pair(HUB_HEAD_TITLE_HE.get(sec), HUB_DESC_HE.get(sec)))
        print(f"  wrote {sec}/index.html ({len(sec_pages)} cards" + (f", {len(guides)} guides" if guides else "") + ")")
    out, n = render_guide_index(pages)
    sc.write(os.path.join(GUIDE_INDEX["path"], "index.html"), out, he_meta=he_pair(GUIDE_INDEX.get("title_he"), GUIDE_INDEX.get("description_he")))
    print(f"  wrote {GUIDE_INDEX['path']}/index.html ({n} guides)")
    if "--no-sitemap" not in sys.argv:
        subprocess.run([sys.executable, "build-post-pages.py"], check=True)
    if problems: sys.exit(1)


if __name__ == "__main__":
    main()
