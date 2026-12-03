# How to Add a Blog Post to stavtheodor.com

> **First read `AGENTS.md` in this directory.** It carries the multi-AI sync protocol (pull first, work log, collision rules) and the site owner's standing content rules. This guide is the detailed post-authoring reference; AGENTS.md is the law.

Self-contained instructions for an AI agent adding a new "Art Radar" post to Stav Theodor-Kimhi's THEODORA website. Read this whole file before touching anything. It assumes only that you have this repository checked out and shell access on the machine that owns it (`git` and `gh` authenticated as below); no other context is required.

---

## 0. What this site is

- **One file, one source of truth for posts:** `content/posts.html`. Every Art Radar post lives there, newest first. No framework, no npm: three small Python scripts render the site.
- **`index.html` is GENERATED.** The homepage is rendered by `build-home.py` from `templates/home.html` and the data in `content/`. Never add a post to `index.html`, never edit `index.html` by hand: the build overwrites it, and it refuses to run while a post `<article>` is in it.
- **Other generated files (do not hand-edit):** `radar/<slug>/index.html` (one standalone permalink page per post), `radar/index.html` (the archive of every post), `sitemap.xml`, and the advisory/projects/partner/guide pages. If you edit them by hand your changes will be silently overwritten next time someone runs the build.
- **Hand-maintained alongside the posts:** `llms.txt` and `answers.md` (curated, human/LLM-readable summaries, the build does NOT touch these, you must update them yourself, see Step 4). `agent.txt` is a short fact sheet about the business with no post list: a new post does not change it.
- Live at **https://stavtheodor.com** (`www` redirects to the apex). Hosted free on **GitHub Pages**, auto-deploys on every push to `main`.

---

## 1. Repo and account facts (check these before doing anything)

| Fact | Value |
|---|---|
| Local path | the existing local checkout of this repo (do not clone a second copy on the same machine) |
| Canonical GitHub repo | `Ronkimhi/stavtheodor` |
| Git remote name | `origin` → `https://github.com/Ronkimhi/stavtheodor.git` |
| GitHub account that must be active | `Ronkimhi` |
| Branch | `main` |

**Before pushing, always verify:**

```bash
git remote -v          # origin must point to Ronkimhi/stavtheodor.git
gh auth status          # active account for github.com must be "Ronkimhi"
```

If `gh auth status` shows a different account active, switch before pushing:

```bash
gh auth switch -h github.com -u Ronkimhi
gh auth setup-git
```

There is also a deprecated backup remote called `old-backup` (points at an old, now-inert copy of this repo under a different account). **Never push to it.** It only exists as a historical fallback.

---

## 2. Step-by-step: add a new post

### Step 2.1: Write the post content

Posts are written primarily in **Hebrew** (the site's main audience), with **English** metadata (title, JSON-LD description, keywords) for SEO/LLM discoverability.

**MANDATORY (standing rule from the site owner, 2026-07-01): every post is bilingual.** Each post carries TWO body blocks inside the same `<article>`: the Hebrew original, then a **full English translation** in a `<div class="post-body post-body-en" lang="en" dir="ltr">` block. The English version must be a complete, faithful translation of the Hebrew source: not a summary, not a paraphrase. Keep the same paragraph structure, the same emojis, the same links and `<strong>` emphasis, and repeat every `<figure>`/video inside the English block. A site-wide switch shows one language at a time: **every page opens in English** (site owner's decision, 2026-09-26; before that, post pages opened in Hebrew), and a reader who picks עברית once gets Hebrew everywhere after that. Both blocks live in the HTML so search engines and LLMs index both. Do not use em dashes or en dashes anywhere in the English text.

### Step 2.2: Add the post block to `content/posts.html`

Open `content/posts.html`. Every post is **newest-first**, add your new block immediately after the `<!-- POST TEMPLATE -->` comment at the top of the file and before the first existing `<script type="application/ld+json">` / `<article>` pair. Do NOT touch `index.html` (it is generated; the homepage timeline picks up the six newest posts with a card image from this file when you build).

A post is always **two adjacent blocks**: a JSON-LD `<script>` tag, then the `<article>` tag. Do not separate them or add anything between them.

**Full post template (with image)**, copy this exactly and fill in every `{{...}}` placeholder:

```html
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": "{{English headline, e.g. 'Giacometti at the Temple of Dendur, the Met'}}",
    "description": "{{1-3 sentence English summary, this is what search engines and LLMs read to describe the post}}",
    "datePublished": "{{YYYY-MM-DD}}",
    "dateModified": "{{YYYY-MM-DD, same as datePublished unless later edited}}",
    "inLanguage": ["he", "en"],
    "url": "https://stavtheodor.com/radar/{{slug}}/",
    "mainEntityOfPage": "https://stavtheodor.com/radar/{{slug}}/",
    "author": { "@id": "https://stavtheodor.com/#stav" },
    "publisher": { "@id": "https://stavtheodor.com/#org" },
    "isPartOf": { "@id": "https://stavtheodor.com/#site" },
    "keywords": "{{comma-separated English keywords}}"
  }
  </script>
  <article class="post" id="{{slug}}">
    <div class="post-date">{{Month D, YYYY}}</div>
    <h2 class="post-title">{{English headline, same as JSON-LD headline}}</h2>
    <div class="post-body" lang="he" dir="rtl">
      <p>{{Hebrew paragraph one}}</p>
      <p>{{Hebrew paragraph two, etc.}}</p>
      <p>📍 {{venue, in Hebrew}}<br>📅 {{dates, in Hebrew}}</p>
      <figure>
        <img src="images/{{YYYY-MM-DD-slug}}.jpg" alt="{{descriptive English alt text}}" loading="lazy">
        <figcaption>{{English caption}}</figcaption>
      </figure>
    </div>
    <div class="post-body post-body-en" lang="en" dir="ltr">
      <p>{{Full English translation of paragraph one, faithful to the Hebrew}}</p>
      <p>{{Full English translation of paragraph two, etc.}}</p>
      <p>📍 {{venue, in English}}<br>📅 {{dates, in English}}</p>
      <figure>
        <img src="images/{{YYYY-MM-DD-slug}}.jpg" alt="{{same English alt text}}" loading="lazy">
        <figcaption>{{same English caption}}</figcaption>
      </figure>
    </div>
  </article>
```

**The `description` is also the page's meta description** (the snippet a search result shows), so keep it at 155 characters or fewer. When the JSON-LD needs a longer one, add `"meta_description"` (70 to 155 characters) under `posts.<slug>` in `content/radar.json`: it replaces the meta and the link preview only. Neither field is part of the post's text. A post's Hebrew address takes its description from Stav's opening Hebrew sentences, whole sentences only; `"meta_description_he"` under `posts.<slug>` (70 to 155 characters, since 2026-11-29) replaces it there, in the meta, the link preview and that address's JSON-LD, except for the `he_pages` posts, which keep `posts.<slug>.he.description`. Its Hebrew title is the Hebrew headline with the suffix; `"seo_title_he"` under `posts.<slug>` (at most 60 characters with " · THEODORA", since 2026-11-29) replaces it, the `<title>` only, again not on a `he_pages` post.

**Rules for `{{slug}}`:** lowercase, hyphen-separated, no spaces, must be a valid URL path segment and a valid HTML `id` attribute (e.g. `giacometti-dendur`, `fresh-paint-2026`). It becomes both the on-page anchor (`#slug`) and the real permalink path (`/radar/slug/`) once you run the build script in Step 3. **Never reuse an existing slug.**

**If the post has an exhibition/event** (dates, venue), add an `"about"` array to the JSON-LD, right after `"keywords"`:

```json
    "about": [
      {
        "@type": ["Event", "ExhibitionEvent"],
        "name": "{{exhibition name}}",
        "startDate": "{{YYYY-MM-DD, only when the post's own text gives it; else omit it here and see below}}",
        "endDate": "{{YYYY-MM-DD}}",
        "eventStatus": "https://schema.org/EventScheduled",
        "location": {
          "@type": "Museum",
          "name": "{{venue name}}",
          "address": { "@type": "PostalAddress", "addressLocality": "{{city}}", "addressRegion": "{{state, US only}}", "addressCountry": "{{US or IL}}" }
        }
      }
    ]
```

Use `"@type": "Museum"` for museums, `"@type": "Place"` for galleries/other venues (see existing posts for both patterns).

**Every event gets a start date from the venue (Ron, 2026-11-20, ron-decisions row 22).** Stav usually writes "through <date>", so her text gives only the end date. Google's Event results need a `startDate`, so for each event in `"about"` that has none, find the opening date on the **venue's own page** (the gallery's, museum's or auction house's site; its press release page counts) and add it under `posts.<slug>.events` in `content/radar.json`, keyed by the event's exact `"name"`:

```json
"{{slug}}": {"events": {"{{exhibition name, exactly as in about}}": {"start_date": "{{YYYY-MM-DD}}", "start_date_source": "{{https URL of the venue page that states it}}"}}}
```

The build adds it to the page's JSON-LD as `startDate`, right before `endDate`. It never goes into Stav's text or into the stored JSON-LD block in `content/posts.html`. Rules: a listings site or aggregator (Artrabbit, Ocula, Artforum, Time Out, ArtDaily and the like) is never the source, and the build stops on one; the date must not be after the event's `endDate`; never guess or infer a date. When the venue page does not state a start date clearly, write `"start_date": null` with the venue page you read as `start_date_source`: no `startDate` is emitted and `radar_check.py` reports a warning. Any event with no `startDate` and no such entry fails `radar_check.py`, which the Monday and Wednesday loop runs, so a new post without its start dates is caught there.


**Every event gets Google's five Events fields (2026-12-03): offers, organizer, description, performer, image.** The build adds them to each event's JSON-LD from the post itself and from one row per event in `content/event-details.json`, keyed by the post's slug and the event's exact `"name"`:

```json
"{{slug}}": {
  "{{exhibition name, exactly as in about}}": {"performer": ["{{artist}}"], "offer_url": "{{https URL of the official event page}}", "sources": {"offers": "{{the same URL}}"}}
}
```

- `performer`: the artists of the show as the post's English text spells them (up to 10). Names the post does not give may come from the official event page, recorded as `sources.performer`. A fair lists its participating galleries in `performer_org` (Organizations, up to 10, with `sources.performer`). An auction names the artist of the lot.
- `offer_url`: the official page of the event (the venue's, fair's or auction house's own page, never a listings site), with that URL as `sources.offers`, or a page the post links (no source needed).
- `price` and `currency`: only when an official page states the price, recorded as `sources.price`; free admission is `"price": "0"`. A sentence of the post saying admission is free goes in `free`, quoted exactly, with `currency`. No page states a price: keep the url only, never a guess. No availability, no validFrom.
- `image`: a figure of the post for that show, when its caption does not name the show (`images/...` as in the post). Without one the build uses the post's lead image, then the page's og:image.
- `organizer`: only when the host is not the venue in `location` (a fair), with its url only when the post links it.
- `description` needs no row: it is the post's paragraph about the show, never one stating a sum or a percentage (on the Hebrew address its Hebrew twin, else the English description).

The build stops on a value with no source (`event_details_check`). An event that still misses a field prints a **WARNING** naming it and the field; it never fails the build, so add the row in the same PR or the next one.

**Short/note-style post (no image, one-off tip, e.g. a museum-pass tip)**, use `class="post note"` instead of `class="post"`, drop the `"about"` array and the `<figure>` block:

```html
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": "{{headline}}",
    "description": "{{description}}",
    "datePublished": "{{YYYY-MM-DD}}",
    "dateModified": "{{YYYY-MM-DD}}",
    "inLanguage": ["he", "en"],
    "url": "https://stavtheodor.com/radar/{{slug}}/",
    "mainEntityOfPage": "https://stavtheodor.com/radar/{{slug}}/",
    "author": { "@id": "https://stavtheodor.com/#stav" },
    "publisher": { "@id": "https://stavtheodor.com/#org" },
    "isPartOf": { "@id": "https://stavtheodor.com/#site" },
    "keywords": "{{keywords}}"
  }
  </script>
  <article class="post note" id="{{slug}}">
    <div class="post-date">{{Month D, YYYY}}</div>
    <h2 class="post-title">{{headline}}</h2>
    <div class="post-body" lang="he" dir="rtl">
      <p>{{Hebrew paragraph}}</p>
    </div>
    <div class="post-body post-body-en" lang="en" dir="ltr">
      <p>{{Full English translation of the paragraph}}</p>
    </div>
  </article>
```

### Step 2.3: Add the image (if any)

Drop the image file into `images/`, named `YYYY-MM-DD-{{slug}}.jpg` (or `.png`), matching the date and slug of the post. Keep file size reasonable for the web (existing images are optimized to roughly 900px wide, JPEG quality ~72), resize/compress before adding if the source image is large. Reference it in the `<img src="images/...">` tag exactly as named.

**The card image (2026-11-19).** The post's first `<img>` is also its thumbnail on the "From Art Radar" cards outside `/radar/` (the homepage timeline, every article page). Only a post with a card image fills a card slot there; a post with no image is still in `/radar/` and its topic hubs, with no empty thumbnail box, and its slot outside `/radar/` goes to the next post in the rotation. When the first image is not right for a card (an event flyer with baked-in type, dates or sponsor logos, which reads as a reposted flyer at card size), add `"card": false` under `posts.<slug>` in `content/radar.json`: the post then fills no card slot outside `/radar/`, and nothing in the post changes. `radar_check.py` reports such a post as "exempt: no card image" from its two-inbound-links floor. To bring it back, give the post a card-worthy first image (an artwork or an installation shot) and drop the flag.

**The card teaser (2026-11-19).** A card's line under the title is the first sentence of the post's first paragraph, unless that line is thin: under 40 characters once emoji are stripped, or it opens with a greeting (Hi, Hello, Hey, Welcome; היי, הי, שלום) or with the credit line ("From a post by", "מתוך פוסט"), or names Stav's full name ("Kimhi", "קמחי"; site rule W8). Then the English card shows the post's search snippet (`meta_description` under `posts.<slug>` when set, else the JSON-LD `description`), and the Hebrew card the first sentence of the first Hebrew paragraph that passes; if the snippet fails too, English takes the first sentence of the first English paragraph that passes. The rule only chooses which of Stav's own lines (or the existing snippet) a card quotes; it never changes a word of her post. It applies to every card on the site, the homepage included (`card_teasers()` in `site_chrome.py`).

---

## 3. Run the build script (do not skip this)

```bash
cd "$(git rev-parse --show-toplevel)"   # run from anywhere inside the checkout
python3 build.py
```

This regenerates, **for every post including the new one**:
- `radar/<slug>/index.html`, a standalone, indexable page for that post (title, meta tags, OpenGraph, JSON-LD, breadcrumb, the post content, and a "More from Art Radar" list)
- `radar/index.html`, the archive of every post
- `index.html`, the homepage: its Art Radar timeline shows the six newest posts that have a card image (Step 2.3) and the post count
- `sitemap.xml`, completely rewritten from scratch with every page of the site
- the advisory, projects, partner and guide pages (unchanged unless their JSON changed)

It also rewrites, in `content/posts.html` itself:
- Each post's JSON-LD `url` / `mainEntityOfPage` from a same-page anchor (`#slug`) to the real permalink (`/radar/slug/`), if not already set

Every page goes out through the dash sanitizer (`site_chrome.write`): a number range becomes "to", a spaced dash a comma, and the build stops on any dash it cannot place, so write posts without em or en dashes in the first place (Hebrew date ranges read "10 בספטמבר עד 24 באוקטובר"). Then it runs the gates in `tools/check_site.py`: no em or en dash on any page, no phone number but the business line (201) 351-8367, every page has matching English and Hebrew twins, every internal link resolves, every JSON-LD block parses, and every page opens in English (`<html lang="en">`, `<body class="lang-en">`, at least 90% of the visible words Latin). A failed gate prints what and where; fix it and run again. Before pushing, `node tools/check_render.js` repeats the language check in a real browser (headless Chromium through the global Playwright install) and proves the switch shows Hebrew and remembers it.

It does NOT add any visible "Permalink" link to the post cards. Those were removed by the site owner on 2026-07-02; never add one to a post.

**If the build stops with "STOP: index.html contains an Art Radar article"**, a post was pasted into `index.html`. Move its JSON-LD `<script>` + `<article>` pair to the top of `content/posts.html`, run `git checkout index.html`, and build again. **If it errors with "No posts found in content/posts.html"**, the pair you added doesn't match the exact structure above (usually a missing/extra blank line, or the `id="slug"` attribute missing on the `<article>` tag). Fix the structure to match the template exactly and re-run.

---

## 4. Update `llms.txt` and `answers.md` (the build script does NOT do this)

These two files are curated, hand-maintained summaries that AI crawlers (ChatGPT, Claude, Perplexity, etc.) read to understand and cite the site. They must be updated manually for every new post, using the **real permalink** (not an anchor fragment):

**In `llms.txt`**, under `## Recent Posts (Art Radar Archive)`, add a new line at the top of the list:

```
- [{{English headline}}](https://stavtheodor.com/radar/{{slug}}/): {{Month D, YYYY}}. {{1-sentence English summary}}
```

**In `answers.md`**, under `### Art Radar posts`, add the same line at the top of the list.

`agent.txt` has no post list since 2026-10-01: leave it alone. No line in llms.txt, answers.md or agent.txt addresses AI tools, assistants, agents or crawlers: describe the post, never instruct the reader. Write the name as Stav Theodor.

**Do not use `stavtheodor.com/#slug` (anchor) URLs in these two files**, only the real `/radar/slug/` permalinks. That was a stale pattern from before the permalink system existed; keep it fixed going forward.

---

## 5. Commit and push

```bash
cd "$(git rev-parse --show-toplevel)"   # run from anywhere inside the checkout
git add -A
git commit -m "Add post: {{headline}}"
git push origin main
```

`git add -A` is safe here: the generated artifacts (`radar/<slug>/index.html`, `radar/index.html`, `index.html`, `sitemap.xml`) all belong in the commit, they are the live pages, not build scratch. Check `git status` first and leave any file you did not change and do not recognize alone (AGENTS.md Section 1.5).

GitHub Pages redeploys automatically within roughly a minute of the push. No manual deploy trigger, no build step on GitHub's side (the repo is served as-is).

---

## 6. Verify it went live

```bash
# Homepage timeline (six newest) and the archive show the new post
curl -s https://stavtheodor.com/ | grep -o '{{slug}}'
curl -s https://stavtheodor.com/radar/ | grep -o '{{slug}}'

# The standalone permalink page works
curl -s -o /dev/null -w "%{http_code}\n" https://stavtheodor.com/radar/{{slug}}/
curl -s https://stavtheodor.com/radar/{{slug}}/ | grep -oiE "<title>[^<]*</title>"

# Sitemap includes it
curl -s https://stavtheodor.com/sitemap.xml | grep '{{slug}}'
```

Expect `200` and the correct title. **GitHub's CDN caches responses for ~10 minutes** (`Cache-Control: max-age=600`). If a check doesn't show the update immediately, that's expected, wait a few minutes and retry before assuming something is wrong. To bypass the cache entirely for a fast check:

```bash
curl -sk --resolve stavtheodor.com:443:185.199.108.153 https://stavtheodor.com/radar/{{slug}}/
```

---

## 7. What NOT to do

- **Never hand-edit `index.html`, `radar/<slug>/index.html`, `radar/index.html` or `sitemap.xml`.** They're generated. Edit `content/posts.html` and run `python3 build.py` instead. A post pasted into `index.html` stops the build until it is moved.
- **Never push to `old-backup`** (a deprecated, inert copy of this repo). Always push to `origin`.
- **Never touch DNS, GoDaddy, or the domain/HTTPS setup** to add a blog post, none of that is relevant here, it's already configured and stable. If something about the *domain itself* seems broken (not the content), stop and flag it to the site owner rather than guessing.
- **Never modify the Google Analytics tag** (`G-4300MN0Q97` in `index.html`'s `<head>`). It's domain-agnostic and needs no changes, ever.
- **Never commit secrets.** This repo has none, and none should ever be added to it.
- **Don't force-push.** There's no scenario where adding a blog post requires it.

---

## 8. Quick reference (copy-paste checklist)

```
1. Add {JSON-LD <script> + <article>} pair to content/posts.html, right under the POST TEMPLATE comment
   - Hebrew body block AND full English translation block (post-body-en). Both. Always.
   - NEVER into index.html (generated; the build stops if a post is there)
2. Add image to images/ (if any), named YYYY-MM-DD-slug.jpg
3. Add the post's slug to its topics in content/radar.json (or to no_topic); the build stops on a post in neither
   - The JSON-LD description is the page's search snippet: keep it at 155 characters or fewer, or give the post a
     shorter "meta_description" under posts.<slug> in content/radar.json (70 to 155 characters, the build checks it)
   - First image is a flyer, not an artwork? Add "card": false under posts.<slug>: it fills no card outside /radar/
   - A thin opening line (under 40 characters, a greeting, a credit) is never the card teaser: the build picks one
   - Each event in "about" with no startDate: its opening date from the venue's own page under posts.<slug>.events
     (start_date, start_date_source); null when the venue page states none. Never in Stav's text, never a guess
   - Each event: a row in content/event-details.json (performer, offer_url with sources.offers, price only when an
     official page states it); the build prints a WARNING for any event missing offers, organizer, description,
     performer or image
   - Every new post gets a topic and a bridge (posts.<slug>.bridge: a target page picked for search fit, and line_en
     and line_he written in Stav's first person, outside her post text) in the same PR or the next one; when line_en
     does not link the target, its Hebrew title may go in content/radar.json page_titles_he (optional for a bridge:
     without it the Hebrew post names the page by its English title; required for a hub door, the build stops
     without it; the page JSON is English only since 2026-11-29). A late post
     (dated 14 or more days before it goes up) gets a bridge to a page no other post bridges to
4. python3 build.py
5. Update llms.txt and answers.md (real /radar/slug/ URL, not #slug anchor)
6. git remote -v  →  confirm origin = Ronkimhi/stavtheodor.git
7. gh auth status  →  confirm active account = Ronkimhi
8. git add -A && git commit -m "Add post: ..." && git push origin main
9. curl stavtheodor.com/radar/slug/  →  200, correct title (allow ~10 min CDN cache)
```
