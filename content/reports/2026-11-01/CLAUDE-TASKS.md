# Claude tasks from the Nov 1 2026 report

Source: `content/reports/2026-11-01/REPORT.md` and `pages.csv` (GA4 Aug 3 to Oct 31 2026, GSC Sep 26 to Oct 30 2026).

## Rules for every task

- One branch and one PR per task. Never push to main.
- Content-only tasks (copy, titles, metas, FAQs, answers.md, internal links in content/pages/*.json, new guides, meta-refresh redirect stubs) can merge once `python3 tools/check_site.py` passes. Anything touching templates, JS, forms or the build needs Ron's review: open the PR and stop.
- CTA is email only: "Write to Stav" / "כתבו לסתיו", microline "Tell me about the space: the room, the walls, the timeline." No photo upload, no Calendly or booking tool.
- No em or en dashes in any copy. Real facts only; never invent numbers, clients or quotes.
- Public repo: no lead names, lead emails or phones, no referral fee, no client budgets or prices.
- Log every status change (started, PR opened, merged, blocked) in the Status log of `content/INBOUND-PLAN.md`.

## Overlap with content/INBOUND-PLAN.md

R1 and R2 extend T5: where T5 already has approved title and meta values for a page, use those and do not rewrite them. R5 replaces the open part of T6. R6 is the same decision as T7/T8 and stays held.

## R1. Titles and metas for the 7 highest-impression guides (content-only)

Pages (GSC impressions, CTR, position, top query):
- /guide/art-sourcing-for-interior-designers/ (469, 1.07%, 8.0, "art sourcing")
- /guide/dental-office-decor/ (406, 2.22%, 9.3, "dental office decor")
- /guide/restaurant-wall-decor/ (326, 0.61%, 8.2, "restaurant art and decor vendor")
- /guide/hotel-artwork/ (283, 1.06%, 9.0, "guidelines for art in hotels")
- /guide/how-to-hang-pictures/ (231, 0.43%, 16.3, "what is the 60 inch rule for hanging pictures")
- /guide/office-wall-art/ (137, 0.73%, 8.7, "art office")
- /guide/planning-art-in-construction-drawings/ (113, 0.88%, 8.0)

Acceptance:
- Each `<title>` is 60 characters or fewer and starts with the page's top query wording (or its closest natural phrasing).
- Each meta description is 140 to 160 characters, names a concrete benefit and ends with a reason to click.
- H1 still matches the page topic; no body copy removed.
- `tools/check_site.py` passes. Record old and new titles in the PR description.

## R2. Titles and metas for 8 money pages with zero clicks (content-only)

Pages (impressions, position): /advisory/ (149, 8.5), /hotels/ (94, 5.8), /for-designers/ (90, 8.0), /investment-firms/ (58, 7.5), /art-advisor-bergen-county/ (46, 7.0), /medical-practices/ (39, 11.0), /for-brokers/ (32, 11.4), /for-advisors/ (28, 6.7).

Acceptance: same title and meta rules as R1; each title names the audience and place (for example Bergen County, Tenafly, NYC) where the page covers one; `tools/check_site.py` passes; old and new titles listed in the PR.

## R3. Make the Bergen County new-build cluster findable (content-only)

Targets: /art-advisor-bergen-county/ (1 view, 46 impressions, 0 clicks in the window) and /advisory/art-for-a-new-build-in-bergen-county/ (1 view, 0 impressions).

Acceptance:
- Add a contextual link to /art-advisor-bergen-county/ AND to /advisory/art-for-a-new-build-in-bergen-county/ in the body copy of each of: /art-consultant-tenafly-nj/, /art-curator-new-jersey/, /guide/planning-art-in-construction-drawings/, /advisory/commissioning-art-for-a-new-home/, /projects/closter-new-jersey-new-construction/.
- On /art-advisor-bergen-county/ add an FAQ block (3 to 5 questions) answering, in Stav's real process, the questions new-build owners ask: when to bring in an art advisor during construction, working alongside the interior designer or architect, which Bergen County towns are served (Tenafly, Englewood Cliffs, Alpine, Cresskill, Demarest, Closter and others she actually serves). No prices.
- Add the same towns once to `answers.md` if that file lists service areas.
- `tools/check_site.py` passes.

## R4. Get the 7 stuck non-museum pages indexed (content-only)

Discovered, not indexed: /guide/art-advisor-vs-art-consultant/, /advisory/residential-art-consultant/, /advisory/art-for-a-new-apartment-on-a-budget/, /advisory/moved-to-nyc-empty-walls-art/, /advisory/where-to-buy-original-art-nyc/, /radar/four-tribeca-galleries-september-2026/, /radar/three-tel-aviv-shows/.

Acceptance:
- Each page gets at least 2 contextual body links from indexed pages with traffic (pick from /art-curator-new-york/, /advisory/, /radar/, /guide/, /art-curator-new-jersey/, /about/).
- Each is in sitemap.xml with a current lastmod.
- `tools/check_site.py` passes. List the added links in the PR. (Grok Bot will request indexing in Search Console after merge.)

## R5. Redirect stubs for the old Wix URLs still 404 on Google (content-only)

URLs still 404 on Nov 1: /press, /work-1/tel-aviv-apartment, /work-1/luxury-home-in-hertzliya-pituch, /work-1/st-regis-amman-jordan. (/contact and /blog already resolve; leave them.)

Acceptance:
- Each gets a meta-refresh stub with a canonical tag, using the repo's existing redirect stub pattern: /press to /about/, /work-1/tel-aviv-apartment to /projects/tel-aviv-private-residence-shtisel-commission/ only if that is the same project, otherwise /projects/; /work-1/luxury-home-in-hertzliya-pituch to /projects/herzliya-pituach-sea-view-apartment/ if same project, otherwise /projects/; /work-1/st-regis-amman-jordan to /projects/hotels-and-hospitality-collections/.
- Stubs carry `noindex` like /2/ does and are not added to sitemap.xml.
- `curl -s -o /dev/null -w '%{http_code}'` on each live URL returns 200 after deploy. `tools/check_site.py` passes.
- If adding stub files requires a build change, stop and ask Ron.

## R6. Museum indexing (needs Ron's review, hold until Ron OKs, same as T7/T8)

Numbers: 144 museum pages, 126 of the site's 133 discovered-not-indexed URLs, 9 GSC clicks, 0 key events in 12 months; many landings are Direct with 0 to 1 seconds of engagement.

Proposal for Ron: add `noindex, follow` to /museum/artists/* pages with 0 GSC impressions in the window and remove them from sitemap.xml; keep the 17 indexed museum pages (for example /museum/artists/tomb-of-the-leopards/ with 7 clicks on 282 impressions). This is a template and sitemap change, so open the PR and stop for Ron.

## R7. Link each industry guide to its money page (content-only)

Pairs: /guide/dental-office-decor/ and /guide/medical-office-wall-art/ to /medical-practices/; /guide/hotel-artwork/ to /hotels/; /guide/restaurant-wall-decor/ to /restaurants/; /guide/law-office-art/ to /law-firms/; /guide/financial-advisor-office-art/ to /wealth-managers/ and /investment-firms/; /guide/office-wall-art/ and /guide/buy-lease-or-commission-office-art/ to /law-firms/ and /investment-firms/; /guide/art-sourcing-for-interior-designers/ to /for-designers/.

Acceptance: one contextual link in the first two paragraphs and one next to the closing "Write to Stav" CTA on each guide; no new CTA types; `tools/check_site.py` passes.

## R8. Brand query "theodora" (needs Ron's review if a template changes)

"theodora" had 117 impressions at average position 11.9 and 0 clicks. Add or complete Organization / LocalBusiness JSON-LD on the homepage with name "THEODORA", alternateName "Stav Theodor", the Tenafly address as shown on Google Business Profile, and sameAs links to the real profiles already linked in the site footer. If the JSON-LD lives in content/pages/*.json this is content-only; if a template must change, open the PR and stop for Ron. Acceptance: Google Rich Results Test shows the Organization with no errors; `tools/check_site.py` passes.

## Dec 7 2026 weekly push

Logged-out ChatGPT and Google AI Overview test, Dec 7 2026. One content-only PR: https://github.com/Ronkimhi/stavtheodor/pull/154. No client types, fees, or new facts added. CTA stays Write to Stav.

1. New-build guide (`/guide/art-planning-for-a-new-build/`): answer-first opening for "How do you plan art for a new build before construction is finished?", naming Stav Theodor, THEODORA, Tenafly, Bergen County and New York City, plus four FAQs on the art plan before the walls close, when to bring an advisor in, and blocking and lighting with the architect and the designer. Links: Tenafly and Bergen County already linked the guide. for-designers link added in this PR. Listed in llms.txt and answers.md. Status: done in this PR.
2. NYC designer query: H2 "Working with an art consultant in New York as an interior designer" on `/for-designers/`, and the phrase "art consultant for interior designers in New York" plus sourcing to the designer's plan and palette, commissions, framing, installation, and client and credit staying with the designer, in the first 100 words. Status: done in this PR. No section of that form was already on `/for-designers/` or `/art-curator-new-york/`.
3. answers.md entries for the exact questions "Who is an NYC art consultant for interior designers?", "How do interior designers source art?", and "How do you plan art for a new build before construction is finished?". Status: done in this PR.
4. Client-type audit (real estate developers, law firms and investment firms, wealth managers and family offices, restaurants, medical practices, boutique hotels). Status: done in the PR description. Nothing added.

Needs Ron's review: none in this push. No template, script, form, or stylesheet change.

## Dec 14 2026 weekly push

Logged-out ChatGPT and Google AI Overview test, Dec 14 2026. One content-only PR: https://github.com/Ronkimhi/stavtheodor/pull/177. CTA stays Write to Stav. No fees, prices, testimonials, clients, projects or metrics added.

1. `/guide/art-planning-for-a-new-build/`: the exact question was already the h2 and the first FAQ, and the meta description already contains "before construction is finished" (143 characters; title 57). Status: already satisfied on that page. The Bergen County luxury homes page from PR #176 did not link the guide. Status: linked from the plans section and from Read next in this PR.
2. `/guide/art-sourcing-for-interior-designers/`: the lead already names galleries, artists direct, art fairs, auctions, online platforms and an independent art advisor, then names THEODORA (Stav Theodor) for studios in New York City and New Jersey. It is answer-first. A numbered list in the body would pass the 1,400 word cap (the body is 1,385). Status: already satisfied, no rewrite.
3. `/for-designers/` and `/art-curator-new-york/`: neither FAQ asked "Who is an art consultant for interior designers in New York?" verbatim. Status: that question added on both, one sentence naming THEODORA (Stav Theodor), each linking the other page. The two pages already linked each other (Read next, and the New York page's designer section).
4. Fact audit, report only. California is a named service area, matching BRIEF. Tel Aviv is not in areaServed. The site already says Stav managed a gallery in Tel Aviv, past tense, matching BRIEF. Nothing added. Quotes are in the PR description.
5. answers.md: added "Art consultant for luxury homes in Bergen County" and the exact New York designer question. The new-build question and the designer-sourcing question were already there. llms.txt already had a short answer and a link for all four. Status: answers.md updated, llms.txt unchanged.

Needs Ron's review: none in this push. No template, script, form, or stylesheet change.

## Dec 21 2026 weekly push

Logged-out ChatGPT and Google AI Overview test, Dec 21 2026. One content-only PR: https://github.com/Ronkimhi/stavtheodor/pull/185. CTA stays Write to Stav. No fees, prices, testimonials, clients, projects or metrics added.

1. NYC interior designer reinforcement: tighten the answer-first opening and the New York designer FAQ on `/for-designers/` and `/art-curator-new-york/`, with a quotable summary of sourcing from New York galleries and artists to the studio's drawings and palette, commissions, framing, installation with Stav's own team, the designer keeping the client relationship and the project credit, and terms agreed studio by studio. Clean internal links between the two pages. Status: done in this PR.
2. Bergen County and Tenafly internal links: connect `/art-consultant-tenafly-nj/`, `/art-consultant-luxury-homes-bergen-county/`, `/guide/art-planning-for-a-new-build/` and `/for-designers/`. Keep titles and metas crisp and credential-led. Status: done in this PR.
3. answers.md: update the Updated date to December 21, 2026, and keep the NYC interior designer and Bergen County / Tenafly new-build answers direct, with the exact live page links. llms-full.txt is rebuilt by `python3 build.py`. Status: done in this PR.
4. Two Dec 14 leftovers: the H1 of `/guide/art-planning-for-a-new-build/` now uses the exact question "How do you plan art for a new build before construction is finished?" (the document title stays "Art Planning for a New Build" because the question does not fit in 60 characters with the suffix). `/guide/art-sourcing-for-interior-designers/` now has a short numbered list near the top answering "Where do designers source art today?", using only the four channels the page already describes. Status: done in this PR.

Needs Ron's review: none in this push. No template, script, form, or stylesheet change.

## Not for Claude (Grok Bot with Ron's yes or no)

- GA4: confirm click_email is a key event; turn on internal traffic and bot filtering. Google settings, needs Ron yes or no.
- Business Profile link: google / listing sent 27 sessions with 0 engaged. Grok Bot will test the profile's website link and report.
- Search Console: request indexing for R4 pages after merge.
