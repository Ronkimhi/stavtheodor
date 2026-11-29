#!/usr/bin/env python3
"""
build_artist_pages.py: generates static, crawlable HTML for The Museum:

  museum/artists/index.html          the collection directory (20 periods, all artists)
  museum/artists/<slug>/index.html   one placard-style page per artist

These are the indexable, LLM-readable faces of the interactive museum
(the timeline and 3D galleries are JS apps that crawlers can't walk).
All text comes verbatim from museum/data/*.json, which the fetch pipeline
sources from Wikipedia/Wikidata/Commons, except the dashes: every page goes
through the site's shared dash sanitizer (site_chrome.undash_html), so no em
or en dash reaches a page. Each page also carries the business line in its
header, the name, place and phone in its footer, and one JSON-LD graph that
starts with the site-wide nodes (content/entity.json), all from site_chrome
(Ron's SEO brief, 2026-09-29). python3 build.py runs this script. By hand:

    python3 museum/tools/build_artist_pages.py
"""

import html
import json
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
MUSEUM = HERE.parent
sys.path.insert(0, str(MUSEUM.parent))
import site_chrome as sc  # noqa: E402  (the repo root's shared chrome: dash sanitizer, phone, entity graph)

DATA = MUSEUM / "data"
OUT = MUSEUM / "artists"
SITE = "https://stavtheodor.com"

GA_SNIPPET = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-4300MN0Q97"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  if (!navigator.webdriver) {
    gtag('js', new Date());
    gtag('config', 'G-4300MN0Q97');
  }
</script>"""

THEME_SNIPPET = """<script>
(function () {
  try {
    var t = localStorage.getItem('museumTheme') || 'light';
    document.documentElement.dataset.theme = t;
  } catch (e) {}
})();
</script>"""

# A work's width and height attributes only reserve its space while the file loads. Once the file answers
# (loaded or failed) they come off, so the box is sized exactly as it was before they existed: Chrome rounds
# an attribute width capped by the column a fraction of a pixel apart from the file's own (a whole pixel on a
# long thin work), and a file that fails shows as a small broken image again, not an empty reserved frame.
WORK_SIZE_JS = """<script>
function workSized(e) {
  var t = e.target;
  if (t.tagName === 'IMG' && t.parentNode && t.parentNode.className === 'work') {
    t.removeAttribute('width'); t.removeAttribute('height');
  }
}
document.addEventListener('load', workSized, true);
document.addEventListener('error', workSized, true);
</script>"""

# The museum names who made it, on every page, with a link home (2026-11-28, the move to museum.stavtheodor.com).
CREDIT = f'<a href="{SITE}/">Created by THEODORA Art Advisory</a>'

# The Walk the 3D gallery button goes to its room (the gallery is an app shell, noindex, never a crawlable link).
GALLERY_JS = """<script>
document.addEventListener('click', function (e) {
  var b = e.target && e.target.closest ? e.target.closest('[data-gallery]') : null;
  if (b) { location.href = b.getAttribute('data-gallery'); }
});
</script>"""

PAGE_CSS = """<style>
  body { max-width: 760px; margin: 0 auto; padding: 92px 24px 80px; }
  .crumb { font-size: 12.5px; letter-spacing: 0.18em; text-transform: uppercase; }
  .crumb a { text-decoration: none; color: var(--ink-soft); }
  .crumb a:hover { color: var(--bronze); }
  h1 { font-size: clamp(30px, 5vw, 42px); font-weight: 500; letter-spacing: 0.08em;
       text-transform: uppercase; margin-top: 18px; line-height: 1.15; }
  .lede { font-style: italic; color: var(--ink-soft); margin-top: 6px; font-size: 18px; }
  .portrait { width: 132px; height: 156px; object-fit: cover; border: 1px solid var(--hairline);
              filter: grayscale(55%) sepia(6%); float: right; margin: 8px 0 14px 22px; }
  .bio { margin-top: 26px; font-size: 17.5px; line-height: 1.65; color: var(--ink-soft); }
  .ctas { margin: 28px 0 8px; display: flex; gap: 14px; flex-wrap: wrap; }
  .cta { display: inline-block; padding: 12px 24px; border: 1px solid var(--bronze);
         color: var(--bronze); text-decoration: none; font-size: 13.5px;
         letter-spacing: 0.18em; text-transform: uppercase; }
  .cta:hover { background: var(--bronze); color: var(--ivory); }
  button.cta { background: none; font: inherit; font-size: 13.5px; line-height: inherit; cursor: pointer; }
  .credit { margin: 0 0 10px; font-size: 13px; letter-spacing: 0.08em; }
  .credit a { color: var(--ink-soft); }
  .copyright-note { margin-top: 24px; font-style: italic; color: var(--ink-soft); }
  .work { margin-top: 54px; border-top: 1px solid var(--hairline); padding-top: 34px; }
  /* width and height are the served file's own (they reserve the space before it loads); content-box with
     100% less the 2px border keeps every work exactly the size it had without them */
  .work img { max-width: calc(100% - 2px); height: auto; box-sizing: content-box;
              border: 1px solid var(--hairline); background: rgba(var(--paper), 1); }
  .work h2 { font-size: 25px; font-weight: 500; font-style: italic; margin-top: 16px; }
  .meta { color: var(--ink-soft); font-size: 15px; margin-top: 4px; }
  .meta span { display: inline-block; margin-right: 16px; }
  .work p { margin-top: 12px; font-size: 16.5px; line-height: 1.62; color: var(--ink-soft); }
  .fact { margin-top: 10px; }
  .fact a { font-size: 13px; font-style: italic; white-space: nowrap; }
  .work-attr { font-size: 12px !important; opacity: 0.7; }
  .work-attr a { color: inherit; }
  .attr { margin-top: 60px; font-size: 12.5px; color: var(--ink-soft); opacity: 0.8; }
  .attr a { color: inherit; }
  /* directory */
  .period { margin-top: 46px; border-top: 1px solid var(--hairline); padding-top: 26px; }
  .period h2 { font-size: 20px; letter-spacing: 0.2em; text-transform: uppercase; font-weight: 500; }
  .period .years { color: var(--bronze); font-size: 14px; letter-spacing: 0.12em; }
  .period p { margin-top: 10px; font-size: 16px; line-height: 1.6; color: var(--ink-soft); }
  .period ul { margin: 14px 0 0 0; padding: 0; list-style: none; }
  .period li { padding: 7px 0; border-bottom: 1px dotted var(--hairline); font-size: 17px; }
  .period li a { text-decoration: none; color: var(--ink); }
  .period li a:hover { color: var(--bronze); }
  .period li .sub { color: var(--ink-soft); font-size: 14px; font-style: italic; }
  .crumb .call { float: right; letter-spacing: 0.08em; }
  .nap-foot { margin-top: 48px; padding-top: 22px; border-top: 1px solid var(--hairline); }
  .nap { font-style: normal; font-size: 14.5px; line-height: 1.7; color: var(--ink-soft); }
  .nap a { color: inherit; }
</style>"""


def esc(s):
    return html.escape(str(s or ""), quote=True)


def fmt_year(y):
    # Negative years are BCE (the ancient wing of the timeline).
    if y is None:
        return ""
    return f"{-y} BCE" if y < 0 else str(y)


def fmt_range(start, end):
    if start is None:
        return ""
    if end is None or end == start:
        return fmt_year(start)
    if start < 0 and end < 0:
        return f"{-start} to {-end} BCE"
    if start < 0:
        return f"{-start} BCE to {end} CE"
    return f"{start} to {end}"


def life(a):
    if not a.get("born"):
        return ""
    if not a.get("died"):
        return f"c. {fmt_year(a['born'])}" if a["born"] < 0 else f"b. {a['born']}"
    return fmt_range(a["born"], a["died"])


def one_liner(a):
    import re
    return re.sub(r"\s*\((?:born |b\. )?\d{4}[^)]*\)", "", a.get("oneLiner") or "")


# Words a period follows without ending the sentence: initials (one capital letter) and the abbreviations the
# Wikipedia extracts use (c. 1500, St. Peter, Mt. Athos).
ABBREV = {"c", "ca", "st", "mt", "dr", "mr", "mrs", "ms", "jr", "sr", "fr", "ste", "vs", "no", "approx", "e.g", "i.e",
          "lit", "fl", "b", "d"}
SMALL = {"a", "an", "the", "of", "in", "on", "at", "to", "and", "or", "by", "for", "from", "with", "who", "whom",
         "whose", "which", "that", "is", "was", "are", "were", "as", "its", "his", "her", "their", "such", "but"}


# A sentence may end at a clause boundary only where the clause it drops opens with one of these words (a
# relative clause, a participle or apposition that adds to a sentence already complete), and only when what is
# left has its own verb.
OPENERS = {"which", "who", "whose", "where", "when", "as", "and", "known", "located", "generally", "widely",
           "regarded", "considered", "especially", "succeeding", "depicting", "holding", "caught", "emerging",
           "influenced", "it", "about", "famous", "best", "most", "often", "originally", "renowned", "making",
           "whom", "while", "although", "though", "with", "today", "now", "built", "completed", "founded",
           "including", "especially", "notably", "usually", "since"}
VERB = re.compile(r"\b(?:is|was|are|were|has|had|became|remains|contains|depicts|represents|stands)\b")


def first_sentence(text):
    """The first sentence of a Wikipedia extract, parentheticals out. A period ends it only when the word before
    it is not an initial or a known abbreviation (the old split on '. ' cut "c. 1500" and "J. M. W. Turner")."""
    import re
    s = text
    while True:  # nested parentheticals, innermost first
        t = re.sub(r"\s*\([^()]*\)", "", s)
        if t == s:
            break
        s = t
    s = re.sub(r"\s+", " ", s).strip()
    for m in re.finditer(r"[.!?](?=\s+[A-Z0-9\"“'‘])", s):
        word = re.search(r"([\w.]+)$", s[:m.start()])
        w = (word.group(1) if word else "").lower()
        if len(w) == 1 or w in ABBREV or (w.count(".") and len(w.replace(".", "")) <= 3):
            continue
        return s[:m.start()].rstrip(" ,;:") + s[m.start()]
    return s.rstrip(" ,;:") if s.endswith((".", "!", "?")) else s.rstrip(" ,;:") + "."


def fallback_sentence(a, text):
    """One sentence from the data when the extract's first sentence cannot be ended cleanly in time: the name,
    the extract's own verb (is or was), the one line without its parentheticals, the dates in parentheses."""
    line = re.sub(r"\s*\([^()]*\)", "", one_liner(a)).strip().rstrip(".")
    m = VERB.search(first_sentence(text))
    verb = m.group(0) if m and m.group(0) in ("is", "was") else ("was" if a.get("died") else "is")
    if not line:
        return f"{a['name']} in The Museum at THEODORA."
    art = "an" if line[0].lower() in "aeiou" else "a"
    dates = f" ({life(a)})" if life(a) else ""
    return f"{a['name']}{dates} {verb} {art} {line}."


def meta_desc(text, fallback, limit=160):
    """A meta description of at most `limit` characters that ends on a complete sentence (2026-11-28; the
    length cap is Ron's, 2026-09-30). The extract's first sentence when it fits; when it does not, the same
    sentence ended at its last clause boundary (a comma, semicolon or colon) that leaves at least 70 characters
    and does not end on a small word; when no boundary works, `fallback`, a sentence built from the data
    (the name, the one line and the dates). Never an ellipsis, never a word cut mid clause."""
    import re
    s = first_sentence(text)
    if len(s) <= limit:
        return s
    body = s[:-1]
    for m in reversed(list(re.finditer(r"[,;:](?= )", body))):
        head = body[:m.start()].rstrip()
        rest = body[m.end():].split()
        last = head.split(" ")[-1].lower()
        opener = rest[0].lower() if rest else ""
        if opener == "and":  # "..., and the first empire" after a one clause head; never the last item of a list
            opener = "and" if ("," not in head and len(rest) > 1
                               and rest[1].lower() in {"the", "a", "an", "is", "was", "its", "his", "her"}) else ""
        if (70 <= len(head) + 1 <= limit and last not in SMALL and opener in OPENERS and VERB.search(head)
                and not re.search(r",\s*(?:but|or|more|less|whose|which|who)\b[^,]*$", head)):
            return head + "."
    return fallback if len(fallback) <= limit else fallback[:limit].rsplit(" ", 1)[0].rstrip(" ,;:") + "."


def head(title, desc, canonical, og_image, images=True):
    # Cormorant Garamond is self-hosted (museum/css/cormorant-garamond.css, the files Google served, 2026-11-26):
    # the latin roman file is preloaded (crossorigin, as every font fetch is CORS), and pages that show works
    # warm up the Wikimedia host. The <img> tags carry no crossorigin, so neither does the preconnect.
    wm = '\n<link rel="preconnect" href="https://upload.wikimedia.org">' if images else ""
    js = "\n" + WORK_SIZE_JS if images else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta property="og:site_name" content="THEODORA">
<link rel="preload" href="/museum/fonts/cormorant-garamond-latin.woff2" as="font" type="font/woff2" crossorigin>{wm}
<link rel="stylesheet" href="/museum/css/cormorant-garamond.css">
{THEME_SNIPPET}{js}
<link rel="stylesheet" href="/museum/css/museum-core.css">
{PAGE_CSS}
{GA_SNIPPET}
{sc.CLARITY_SNIPPET}"""


def artist_jsonld(a):
    works = []
    for p in a["paintings"]:
        w = {
            "@type": "VisualArtwork",
            "name": p["title"],
            "creator": {"@type": "Person", "name": a["name"]},
            "image": p["image"].get("thumb1600") or p["image"].get("thumb640"),
        }
        if p.get("year"):
            w["dateCreated"] = str(p["year"])
        if p.get("story"):
            w["description"] = p["story"]["extract"][:300]
        works.append(w)
    data = {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "mainEntity": {
            "@type": "Person",
            "name": a["name"],
            "description": one_liner(a),
            # schema.org dates omitted for BCE entries (negative years are not
            # valid ISO 8601, and ancient nodes are often works, not people)
            "birthDate": str(a["born"]) if (a.get("born") or 0) > 0 else "",
            "deathDate": str(a["died"]) if (a.get("died") or 0) > 0 else "",
            "sameAs": a.get("wikipedia"),
            "image": (a.get("portrait") or {}).get("thumb"),
        },
        "hasPart": works,
        "isPartOf": {"@type": "CollectionPage", "name": "The Museum",
                     "url": f"{SITE}/museum/"},
        "license": "https://creativecommons.org/licenses/by-sa/4.0/",
    }
    return ld(data)


def ld(data):
    """The page's one JSON-LD graph: the site-wide nodes first, then this page's node."""
    return ('<script type="application/ld+json">'
            + json.dumps(sc.page_graph([data]), ensure_ascii=False) + "</script>")


def page_foot():
    """The name, place and phone every page ends on (English: the museum has no language switch), and
    the click_phone event for GA."""
    return (f'<footer class="nap-foot"><p class="credit">{CREDIT}</p><address class="nap">THEODORA · Stav Theodor, art advisor and consultant<br>'
            f'Tenafly, New Jersey 07670 · Serving Tenafly, Bergen County, New Jersey and New York City, with projects in Tel Aviv, and online with clients anywhere<br>'
            f'<a href="{sc.PHONE_TEL}" data-loc="footer">{sc.PHONE}</a> · '
            f'<a href="mailto:{sc.EMAIL}" data-loc="footer">{sc.EMAIL}</a> · <a href="/privacy/">Privacy</a></address></footer>\n{sc.CALL_JS}'
            f'\n{GALLERY_JS}')


def crumb(extra=""):
    return (f'<nav class="crumb"><a class="call" href="{sc.PHONE_TEL}" data-loc="header" '
            f'aria-label="Call THEODORA at {sc.PHONE}">{sc.PHONE}</a><a href="/">THEODORA</a> · '
            f'<a href="/museum/">The Museum</a> · '
            f'<a href="/museum/artists/">The Collection</a>{extra}</nav>')


def served_size(img):
    """The pixel size of the file the page shows, from the data: a Commons thumbnail (NNNpx- in the file name,
    lossy-page1-NNNpx- for a TIFF) is NNN wide with the original's proportions, its height rounded half down
    (as Commons does for most files), unless the original is narrower (Commons never upscales); anything else
    is the original. As width and height, it reserves the work's space before it loads; where the data is off
    (a re-uploaded original, a 3D model's preview) only that reservation is, since the attributes come off
    once the file answers (WORK_SIZE_JS)."""
    import math
    import re
    w, h = img.get("pxW"), img.get("pxH")
    if not (w and h):
        return None
    url = img.get("thumb640") or ""
    m = re.search(r"/(?:[a-z0-9]+-)*?(\d+)px-[^/]*$", url) if "/thumb/" in url else None
    if m and int(m.group(1)) < w:
        tw = int(m.group(1))
        return tw, math.ceil(h * tw / w - 0.5)
    return w, h


def painting_block(p, first=False):
    img = p["image"]
    dims = f"{p['cm']['h']} × {p['cm']['w']} cm" if p.get("cm") else ""
    meta = "".join(f"<span>{esc(x)}</span>" for x in
                   [p.get("year"), dims, p.get("collection")] if x)
    story = (f"<p>{esc(p['story']['extract'])}</p>" if p.get("story") else "")
    facts = "".join(
        f'<p class="fact">{esc(f["text"])} '
        f'<a href="{esc(f["source"])}" target="_blank" rel="noopener">{esc(f["section"])} →</a></p>'
        for f in p.get("facts") or [])
    lic = p.get("license") or {}
    credit_bits = " · ".join(
        x for x in [lic.get("credit"), lic.get("name")]
        if x and not x.lower().startswith("unknown"))
    commons_url = ("https://commons.wikimedia.org/wiki/"
                   + urllib.parse.quote(img.get("file") or "", safe=":"))
    attr = (f'<p class="work-attr">{esc(credit_bits)}{" · " if credit_bits else ""}'
            f'<a href="{esc(commons_url)}" target="_blank" rel="noopener">Wikimedia Commons</a></p>')
    # The first work can be the largest thing on a short page's first screen: fetch it at once, first in
    # line; every later work waits until the reader scrolls near it.
    load = ' fetchpriority="high"' if first else ' loading="lazy"'
    wh = served_size(img)
    size = f' width="{wh[0]}" height="{wh[1]}"' if wh else ""
    return f"""<section class="work">
<img{load} src="{esc(img.get('thumb640'))}"{size} alt="{esc(p['title'])}">
<h2>{esc(p['title'])}</h2>
<div class="meta">{meta}</div>
{story}{facts}
{attr}
</section>"""


def build_artist(a):
    name = a["name"]
    desc_src = (a.get("bio") or {}).get("extract") or one_liner(a)
    desc = meta_desc(desc_src, fallback_sentence(a, desc_src))
    og = ""
    if a["paintings"]:
        og = a["paintings"][0]["image"].get("thumb1600") or ""
    if not og:
        og = (a.get("portrait") or {}).get("thumb") or f"{SITE}/og-image.jpg"
    canonical = f"{SITE}/museum/artists/{a['slug']}/"

    if a["hasGallery"]:
        # A button, not a link (2026-11-28): the gallery is one noindex app shell, and 141 crawlable
        # ?artist= links to it only spent crawl budget. GALLERY_JS sends the click there.
        ctas = (f'<button type="button" class="cta" data-gallery="/museum/gallery/?artist={a["slug"]}">'
                f'Walk the 3D gallery · {len(a["paintings"])} works →</button>'
                f'<a class="cta" href="/museum/#artist={a["slug"]}">See on the timeline</a>')
        works = "".join(painting_block(p, i == 0) for i, p in enumerate(a["paintings"]))
    else:
        ctas = f'<a class="cta" href="/museum/#artist={a["slug"]}">See on the timeline</a>'
        works = (f'<p class="copyright-note">The paintings are still under copyright '
                 f'and cannot be hung in this museum. '
                 f'<a href="{esc(a["wikipedia"])}" target="_blank" rel="noopener">'
                 f'View the work on Wikipedia →</a></p>')

    portrait = ""
    if (a.get("portrait") or {}).get("thumb"):
        portrait = (f'<img class="portrait" src="{esc(a["portrait"]["thumb"])}" '
                    f'alt="Portrait of {esc(name)}">')

    return f"""{head(f"{name} · The Museum · THEODORA", desc, canonical, og)}
{artist_jsonld(a)}
</head>
<body>
{crumb(f' · <span>{esc(name)}</span>')}
{portrait}
<h1>{esc(name)}</h1>
<p class="lede">{esc(', '.join(x for x in [one_liner(a), life(a)] if x))}</p>
<div class="bio">{esc((a.get('bio') or {}).get('extract') or '')}</div>
<div class="ctas">{ctas}</div>
{works}
<p class="attr">Text: <a href="{esc((a.get('bio') or {}).get('source') or a.get('wikipedia'))}"
target="_blank" rel="noopener">Wikipedia</a> (CC BY-SA 4.0) ·
Images: <a href="https://commons.wikimedia.org/" target="_blank" rel="noopener">Wikimedia Commons</a>,
public domain or Creative Commons (attribution with each work) ·
Part of <a href="/museum/">The Museum</a> at THEODORA</p>
{page_foot()}
</body>
</html>
"""


def build_directory(index, artists_full):
    by_period = {}
    for a in index["artists"]:
        by_period.setdefault(a["periods"][0], []).append(a)

    sections = []
    for p in index["periods"]:
        arts = by_period.get(p["id"], [])
        if not arts:
            continue
        items = "".join(
            f'<li><a href="/museum/artists/{a["slug"]}/">{esc(a["name"])}</a> '
            f'<span class="sub">{esc(", ".join(x for x in [one_liner(a), life(a)] if x))}'
            f'{" · " + str(a["paintingCount"]) + " works in the gallery" if a["hasGallery"] else ""}'
            f'</span></li>'
            for a in sorted(arts, key=lambda x: x.get("born") or 0))
        sections.append(f"""<section class="period">
<h2>{esc(p['name'])} <span class="years">{fmt_range(p['start'], p['end'])}</span></h2>
<p>{esc(p['summary'])}</p>
<ul>{items}</ul>
</section>""")

    n_gallery = sum(1 for a in index["artists"] if a["hasGallery"])
    desc = (f"The Museum at THEODORA: {len(index['periods'])} periods of art history and "
            f"{len(index['artists'])} artists, {n_gallery} with walkable 3D galleries of freely "
            f"licensed works. Facts from Wikipedia.")
    jsonld = ld({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "The Collection · The Museum · THEODORA",
        "url": f"{SITE}/museum/artists/",
        "description": desc,
        "hasPart": [{"@type": "ProfilePage",
                     "url": f"{SITE}/museum/artists/{a['slug']}/",
                     "name": a["name"]} for a in index["artists"]],
        "license": "https://creativecommons.org/licenses/by-sa/4.0/",
    })

    return f"""{head("The Collection · The Museum · THEODORA", desc, f"{SITE}/museum/artists/", f"{SITE}/og-image.jpg", images=False)}
{jsonld}
</head>
<body>
{crumb()}
<h1>The Collection</h1>
<p class="lede">{len(index['periods'])} periods · {len(index['artists'])} artists ·
{n_gallery} walkable 3D galleries. Every fact and image from Wikipedia and Wikimedia Commons.</p>
<div class="ctas"><a class="cta" href="/museum/">Open the interactive timeline →</a></div>
{''.join(sections)}
<p class="attr">Text: Wikipedia (CC BY-SA 4.0) · Images: Wikimedia Commons, public domain or
Creative Commons (attribution with each work) ·
Machine-readable data: <a href="/museum/data/index.json">index.json</a></p>
{page_foot()}
</body>
</html>
"""


def write(path, page):
    """Through the site's dash sanitizer; a dash it cannot place stops the build."""
    page = sc.undash_html(page)
    left = sc.dash_leftovers(page)
    if left:
        raise SystemExit(f"{path} NOT written: em or en dash left: {left[:3]!r}")
    path.write_text(page, encoding="utf-8")


def main():
    index = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    count = 0
    artists_full = {}
    for ia in index["artists"]:
        a = json.loads((DATA / "artists" / f"{ia['slug']}.json").read_text(encoding="utf-8"))
        artists_full[ia["slug"]] = a
        d = OUT / ia["slug"]
        d.mkdir(exist_ok=True)
        write(d / "index.html", build_artist(a))
        count += 1
    write(OUT / "index.html", build_directory(index, artists_full))
    sync_timeline_ld()
    print(f"wrote {count} artist pages + the collection directory; museum/index.html graph in sync")


def sync_timeline_ld():
    """museum/index.html (the timeline app) is written by hand, but its JSON-LD graph starts with the same
    site-wide nodes as every page: rebuild that graph from content/entity.json and keep the page's own nodes."""
    import re
    path = MUSEUM / "index.html"
    page = path.read_text(encoding="utf-8")
    m = re.search(r'(<script type="application/ld\+json">\n)(.*?)(\n</script>)', page, re.S)
    if not m:
        raise SystemExit("museum/index.html: no JSON-LD block to keep in sync")
    site_ids = {n["@id"] for n in sc.entity_nodes()}
    own = [n for n in json.loads(m.group(2))["@graph"] if n.get("@id") not in site_ids]
    block = json.dumps(sc.page_graph(own), ensure_ascii=False, indent=2)
    new = page[:m.start(2)] + block + page[m.end(2):]
    if new != page:
        write(path, new)


if __name__ == "__main__":
    main()
