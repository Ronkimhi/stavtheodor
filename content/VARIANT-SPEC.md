# Business page spec (content/variants/<id>.json)

One JSON file per business page (the six "buyer variants": medical practices, law firms, investment firms, wealth managers, hotels, restaurants). Since 2026-12-09 every one renders in the C1 layout Ron approved (site-rules B5, the business LP v2 row; Ron: "Yes, I approve it."): `build-home.py` `render_business()` fills `templates/business.html`, styled by `css/business.css` on top of the shared theme, at /<path>/index.html. The homepage is no longer the frame: it keeps `templates/home.html` and its WebGL opening, and a business page carries none of it (no opening, film, Art Radar, About, Projects, Advisory rows or reviews). Do not write the HTML by hand, and never edit the output folder.

Section order (each a section id the build requires once): the hero (`#top`), the opener with its operations strip (`#opener`), the three-space walk (`#walk`), before and after (`#before-after`), seven steps (`#steps`), the usual way against a curator as a real table (`#compare`), on /hotels/ only the hospitality work as quiet text (`#proof`), five questions (`#faq`), guides (`#guides`), on /hotels/ only the inline contact card (`INLINE_FORM_VARIANTS` in build-home.py), and the close with Stav's portrait in black and white (`#stav`). The shared nav, the footer's base (quiet: the close is the page's closing block), the mail fallback, the FAQPage, Service and BreadcrumbList schema beside the site-wide graph, and the scripts come from `site_chrome`, as on every page. The one ask is Write to Stav, to /contact/, in the hero and the close.

English only (Ron, 2026-11-29: the site is English only, except Art Radar). A business page carries no Hebrew: no key ending in `_he` and no Hebrew letter in any string. `tools/check_variants.py` (check d) fails one that does. The field names keep their `_en` ending.

A business page is indexable and its own canonical, listed once in `sitemap-pages.xml`, with a `Service` and a `BreadcrumbList` beside its FAQPage, and named in llms.txt, agent.txt and answers.md. It is linked from every footer's Who I work with column (`site_chrome.WHO_I_WORK_WITH`), from the projects hub, from related pages and the other business pages, and from the homepage's "Who I work with" section (`#industries`: one tile per page, from `INDUSTRIES` in `build-home.py`, its line the page's `intro.line`, its image `images/home2/industries/<id>.webp` from `python3 tools/make_industry_thumbs.py`). `tools/check_site.py` (the `variants` gate) enforces all of it. `intro.line` is Ron's agreed main message, verbatim (`content/locked-phrases.json`); search wording never goes into the hero lines or the opener line.

```json
{
  "id": "example-buyer",
  "path": "example-buyer",
  "approved": "Ron 2026-12-09",
  "nav_sub_en": "for example buyers",
  "head": {"title": "...", "description": "...", "og_title": "...", "og_description": "...",
           "og_image": "/images/home2/variants/example-buyer/example-buyer_og.jpg", "og_image_alt": "..."},
  "hero": {"l1_en": "An example space.", "l2_en": "The right art."},
  "rooms": [{"b": "variants/example-buyer/example-buyer_before.webp", "a": "variants/example-buyer/example-buyer_after.webp",
             "w": 1800, "h": 1200, "rect": [0.56, 0.13, 0.72, 0.51], "fx": 0.63, "fy": 0.34, "from": "right",
             "cap_en": "Proposal. ...", "alt_en": "..."}],
  "intro": {"eyebrow_en": "For example buyers", "h1_en": "Art consultant for example buyers in New York City and New Jersey", "line_en": "Ron's agreed line."},
  "service": {"service_type": "Art consulting and curation for example buyers", "audience": "Example buyers", "area_served": ["New York City", "New Jersey"]},
  "opener": {"answer_en": "I am Stav Theodor, art curator and advisor, founder of THEODORA in Tenafly, New Jersey. ...",
             "ops": [{"label_en": "My own installation team", "line_en": "... <a href=\"/advisory/framing-and-installing-large-scale-art/\">framers</a> ..."}]},
  "walk": {"eyebrow_en": "Space by space", "h2_en": "...", "lead_en": "...",
           "panels": [{"h3_en": "Arrival", "lines_en": ["...", "...", "..."], "room": 0, "cap_en": "Proposal. ..."}],
           "after_en": "More on <a href=\"/advisory/art-for-an-office-or-business/\">art for an office or a business</a>."},
  "before_after": {"space": "medical-office-wall-art_hero", "cap_en": "Proposal. ..."},
  "steps": {"eyebrow_en": "Start to finish", "h2_en": "...", "lead_en": "...", "items": [{"h3_en": "Discovery.", "p_en": "..."}]},
  "compare": {"eyebrow_en": "Before you decide", "h2_en": "How do ... usually get art, and what does a curator change?", "intro_en": "...",
              "cols": {"aspect_en": "Aspect", "usual_en": "The usual way", "curator_en": "With a curator"},
              "rows": [{"aspect_en": "Representation", "usual_en": "...", "curator_en": "..."}]},
  "faq": [{"q_en": "Is there an art curator for ... in New Jersey and New York?", "a_en": "Yes. I am Stav Theodor, ..."}],
  "guides_heading_en": "Guides for example buyers: ...",
  "guides": ["guide/large-wall-art-ideas", "guide/how-to-hang-pictures"],
  "work_line_en": "Work you can see: <a href=\"/projects/...\">...</a>. More in <a href=\"/projects/\">projects</a>.",
  "close": {"bio_en": "I am <a href=\"/about/\">Stav Theodor</a>, ...", "body_en": "For private homes, see ..."},
  "cta_en": "Tell me about your reception: the walls, the light, the timeline.",
  "mail_subject": "Example subject line"
}
```

The example is shortened ("..." and one entry where the page needs more). Optional: `head.og_image` with `head.og_image_alt`, `walk.after_en`, `compare.note_en`, and `proof` (hotels). No other keys, none starting with `_`.

| Field | Where it shows | Limit |
|---|---|---|
| `id`, `path` | the file name and the address /<path>/ | a slug; one or two slug segments, the last one the id; not a folder of the site or a growth page |
| `approved` | nowhere; who approved the copy and when | `Ron YYYY-MM-DD` or `Stav YYYY-MM-DD` |
| `nav_sub_en` | the small line under the wordmark, shown once the h1 has scrolled away (`site_chrome.WM_SUB_H1_JS`) | at most 32, lowercase "for ..." |
| `head.title`, `head.description`, `head.og_title`, `head.og_description` | title, meta description, share card | 30 to 70, 70 to 160, at most 70, at most 160 |
| `head.og_image`, `head.og_image_alt` | the page's own link preview | a 1200 by 630 JPEG under 300 KB in `images/home2/variants/<id>/`; at most 160 |
| `hero.l1_en`, `hero.l2_en` | the two big lines over the hero photo (ids `l1`, `l2`; `tools/check_render.js` measures them on a 360 px phone) | at most 18 each |
| `rooms` | the photos: `rooms[0]` is the hero (its `cap_en` the hero caption, `alt_en` its alt, `fx` its crop), and each walk panel names one by index | 1 to 4 rooms; the image rules below |
| `intro.eyebrow_en`, `intro.h1_en`, `intro.line_en` | the hero kicker, the page's one h1, the opener's big line (Ron's message, also the homepage tile's line) | at most 24, 40 to 110, at most 60 |
| `service` | the `Service` schema: `service_type`, `audience`, `area_served` (from New York City and New Jersey, never Tel Aviv) | never shown |
| `opener.answer_en` | the answer block right after the hero: the direct "who does this" answer (`tools/check_wiring.py` answer rule) | 80 to 480; names Stav Theodor and THEODORA |
| `opener.ops` | the operations strip: four items, a label and a line | exactly 4; label at most 60, line at most 200 |
| `walk` | eyebrow, h2, lead, three panels (h3, three lines, the room index, a caption), and an optional line after them | exactly 3 panels of exactly 3 lines; eyebrow at most 24, h2 at most 120, lead and after at most 320, h3 at most 40, a line at most 120, caption starts `Proposal. ` and at most 120 |
| `before_after` | the range slider: `space` is a pair in `content/spaces.json` (its four images, the alts from that file), `cap_en` its caption | caption starts `Proposal. `, at most 120 |
| `steps` | eyebrow, h2, lead, seven steps (h3 and one line) | exactly 7; h3 at most 40, line at most 160; lead at most 320 |
| `compare` | the comparison, a real `<table>` (Aspect, the usual way, with a curator; `th scope="row"`; on a phone each row reads as a card, the DOM stays a table) | required; h2 at most 120 and ending in "?", intro at most 320, 2 to 8 rows, a header cell at most 40, a body cell at most 240 |
| `proof` (hotels) | the hospitality work as quiet text: each item's name links its project page, then its line | h2 ending in "?", line at most 200, 1 to 6 items, name at most 60, line at most 120, `href` a built `/projects/<slug>/` page; no photo |
| `faq` | the questions, an accordion (`details.qa`, the first open, every answer in the HTML) and the FAQPage schema from the same list | 5 to 7; questions at most 110 characters ending in "?"; answers 40 to 90 words |
| `guides_heading_en`, `guides` | the guides block: the heading, one text card per page (its own title up to the colon), and All guides to /guide/ | heading at most 90; 1 to 6 `guide/<slug>` or `advisory/<slug>` pages, built |
| `work_line_en` | the close: work you can see, linking project pages (never as clients of this kind) | at most 600 |
| `close.bio_en`, `close.body_en` | the close: who Stav is, linking /about/; the place line | at most 320 and 400 |
| `cta_en` | the close's heading | 40 to 140 |
| `mail_subject` | the subject of every mail link on the page, the fallback panel's included | 8 to 60, English, no brackets, different in every page |

Rooms: `b` and `a` are two `.webp` files in `images/home2/variants/<id>/` (paths under `images/home2/`), each under 600 KB, `w` by `h` pixels (at most 1800 wide, about 3:2), never an image of the homepage's rooms; `rect` inside 0 to 1, `fx` and `fy` 0 to 1, `from` left or right, `seed` optional (all kept from the opening the pages had until 2026-12-09; `tools/make_industry_thumbs.py` cuts the homepage tile from a room); `cap_en` starts `Proposal. ` (at most 120), `alt_en` at most 160 and follows the pattern "[space] at a [segment]: [the work] above [furniture or wall]".

Text rules: English only; no en or em dashes, no phone number (the shared chrome adds the business line), no "contact form"; Stav speaks as "I" (the checker warns on "we", "our" and "us" outside the questions); no hype words (the list in `tools/check_pages.py`); no fee of Stav's and no $ or % figure at all (`content/BRIEF.md` section 5); facts only from `content/BRIEF.md`; every AI render is a captioned Proposal. Every field is plain text, written as it should read (`&`, quotes and apostrophes as they are), except the fields that may link: `opener.ops[i].line_en`, `walk.lead_en`, `walk.after_en`, `steps.lead_en`, `work_line_en`, `close.bio_en`, `close.body_en` and the FAQ answers. Those may carry `<a href="/...">` and nothing else: a site-relative link to an existing, indexable page (never an external, `//`, `#anchor` or mailto href, never the page itself; the other business pages are fine), no other tag, no attribute but `href`. The page shows it as a working link (`site_chrome.faq_answer_html` escapes the rest), and the FAQPage schema carries the same answer with the same link.

Paths, deleting, validating: changing a page's `path` leaves the old folder behind; `python3 build.py` then fails the `variants` gate ("stale variant folder? git rm -r <folder>") until it is removed. Deleting a page: `git rm` the JSON, the folder and its images, and its `INDUSTRIES` entry and tile. Validate before you hand off, a draft anywhere on disk included (name it `<id>.json`; the image paths in it are read from the repo):

```
python3 tools/check_variants.py content/variants/<id>.json
python3 tools/check_variants.py /any/folder/<id>.json
```

It must print OK (warnings do not fail). Then `python3 build.py` renders every page and runs the gates.
