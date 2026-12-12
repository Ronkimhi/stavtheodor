#!/usr/bin/env node
/* check_widths.js: the width gate for stavtheodor.com (2026-11-15: every page a change touches is checked at several
   widths before it goes live; 2026-11-29: the gate's named layout checks, one per past reviewer catch).

   Usage:
     node tools/check_widths.js --root . [--base <git ref>]            (default: the PR's touched pages, see below)
     node tools/check_widths.js --root . --pages /,/hotels/
          [--pages-from-diff <a>..<b>] [--full] [--dry-run] [--widths 375,700,1024,1280,1440,1920] [--langs en,he]
          [--out <dir>] [--shots | --no-shots] [--json <file>] [--jobs 4]
          [--baseline tools/widths-baseline.json | --baseline none] [--write-baseline]
     node tools/check_widths.js --selftest

   What it does: serves the built static site on a loopback port (as tools/check_render.js does), opens every page
   at every width in fresh Chromium contexts, and checks it. The site is English (site-rules W9, amended 2026-11-29):
   every page is shot in English; Hebrew is shot only for the Art Radar posts that have a Hebrew address
   (content/radar.json he_pages), at that real /he/ address, where html lang="he" is asserted. A page key is always
   the English address: a changed /he/ page maps to it, so both languages of a post are shot once. The Hebrew checks
   below therefore run on Art Radar post /he/ pages only.

   Each shot is two visits: as a visitor (motion on; the first screen after the entrance settles) and in the site's
   reduced-motion layout (every section shown). Both are scrolled through so lazy images load, then measured.

   Checks, each with a stable id printed in its failure line (`FAIL <page> <lang> <width>: [id] ...`):
     [http] [load] [lang] [console-error]   the page answers 200, loads, shows its language, logs no console error
     [overflow]         document wider than the screen by more than 2 px
     [wide-element]     an element reaching past the screen edge, not clipped by a parent (outermost only)
     [clipped-heading]  a heading whose text is cut by overflow hidden or an ellipsis
     [phone-only-hidden]  >= 1024 px, after the opening settles (html.open2 set; set by the check if the opening did
                        not, since the rule under test is CSS): no [data-phone-only] element is displayed
     [hero-write-fade]  >= 1024 px, on a page with the first-screen Write link (.hero-ui .hero-write, not phone-only):
                        55% of the window height into the scroll it has faded under half opacity or left the screen (it
                        rode over the rooms). Until 2026-12-08 the mark was 200 px (the link's 80 px fade); the headline
                        upper left (html.hl-top) holds the link with the lines to 20% of the height and lets it go by 45%,
                        while the first room is the picture, and the old 80 px fade passes the new mark too
     [contact-visible]  on / and one inner page in English and one Hebrew post, in one page instance resized without reload through
                        every width 880..1000 and 320..1920 every 20 px: a visible nav element links to /contact/
                        (or /contact/he/) or carries [data-write]; the failing width range is printed. The inner page
                        is /about/ or /contact/ when touched, else the first touched main-site page; /museum/ pages carry
                        the museum crumb nav, which never links /contact/, so they are never the inner page, and a
                        museum-only run checks /about/ instead
     [footer-dot]       320, 375, 414: in footer .copy no visible "·" is the first or last glyph of a rendered line
                        (glyph rects of the text nodes themselves, so a bare text node counts)
     [he-list-aligned]  Hebrew post with a .timeline (its read-next cards), 375 and 768: each .entry::before marker sits right of the
                        card and within 40 px of its right edge
     [lone-word]        Hebrew post, 375, 768, 1024, 1440: an h1, h2 or h3 (.entry h3, .qa h3 included) on 2+ lines has
                        2+ words on its last line; no .nw span is split across lines
     [hero-crop]        /projects/<slug>/ pages, 1440 and 375: the .phero > img hero is not object-fit cover, or its
                        box aspect equals the image's natural aspect within 1%; on a catalogue page (main.lp.pcat), at
                        1440 only, the framed or whole-picture hero (.c-hero.framed, .c-hero.art) instead
     [he-header-side]   Hebrew post, 375 and 1440: the page h1, the post date and byline (and a .phead lead or byline) end at the right edge of their
                        content column: every rendered line ends within 24 px of it. The column is found by walking up
                        from the element to <main>: a box flush with its parent's right edge or anchored on the left
                        (the Hebrew /contact/ header of 2026-11-27, 340 px short) is passed through, the first box
                        inset on both sides is the column. Centred text (text-align center) is exempt.
   Extra widths are resizes inside existing visits: 320 and 414 in the 375 visit, 768 in the 1024 visit.

   Baseline (tools/widths-baseline.json): every offender on clean main, keyed by page, lang, width, check id and
   element selector. A match prints as `baseline ...` and does not fail; anything new fails; a baseline entry for a
   shot of this run that is no longer found prints as `stale ...` (not a failure; regenerate). [http], [load],
   [lang] and [console-error] are never baselined. --write-baseline rewrites the file from this run (run it on clean
   main with the full sample). Line breaks depend on the font rasteriser: regenerate on the CI platform.

   Page selection (no --pages): the diff of the merge base of --base (default $GATE_BASE_SHA, then origin/main) and
   HEAD, against the working tree (uncommitted and untracked files count; in CI the tree is HEAD).
   --pages-from-diff <a>..<b> uses that exact commit range instead.
     1. content diff: a built <dir>/index.html whose diff is more than the theme.css cache-key line (a page whose
        only change is that line is listed as theme_key_only). content/pages/*.json and content/variants/*.json map
        to their "path", content/posts.html to /radar/, templates/home.html to /.
     2. sample: when the diff touches a shared layout file (css/, js/, fonts/, templates/, site_chrome.py, a root
        build*.py, this checker, its baseline or .github/workflows/gate.yml), TEMPLATE_SAMPLE is added, one page per
        page type. Content-diff pages of one page type whose changed lines all appear on a kept page of that type
        collapse into it ("same change as").
     3. image: every changed image adds the built pages that show it, collapsed the same way.
   At most MAX_PAGES pages are shot (never the whole site); the rest are printed as over the cap.
   --full: every HTML page in the diff plus the old key-page sample. --dry-run prints the list and exits 0.

   Screenshots: only with --out (or --shots): <out>/<page>/<lang>-<width>-top.png and <lang>-<width>.png (full page,
   reduced motion). The summary <out>/widths.json (or --json, else a temp file) is always written.

   Exit codes: 0 no new failure; 1 any FAIL line; 2 bad arguments or no Playwright.

   Playwright: the normal require path (NODE_PATH included), then $PLAYWRIGHT_DIR, then the global npm root (CI:
   npm install -g playwright; playwright install --with-deps chromium). Nothing is installed by this tool. */
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { execSync, execFileSync, spawnSync } = require('child_process');

const DEFAULT_WIDTHS = [375, 700, 1024, 1280, 1440, 1920];
const DEFAULT_LANGS = ['en', 'he'];
const BLOCKED = /googletagmanager|google-analytics|clarity\.ms|formspree|gstatic|googleapis/;
const OVERFLOW_LIMIT = 2;
const MAX_PAGES = 15;
const DEFAULT_BASELINE = path.join(__dirname, 'widths-baseline.json');
const HARD = new Set(['http', 'load', 'lang', 'console-error']);  /* never baselined */
/* the named checks a full-sample run must exercise at least once (a check that examined nothing passed vacuously) */
const NAMED = ['hero-write-fade', 'contact-visible', 'footer-dot', 'he-list-aligned', 'lone-word', 'hero-crop', 'he-header-side'];
/* --full only: the old key-page sample for a shared file */
const GLOBAL_SAMPLE = ['/', '/about/', '/contact/', '/hotels/', '/advisory/', '/projects/', '/radar/'];
const GLOBAL_FILE = /^(css|js|fonts)\/|^site_chrome\.py$|^build[-.\w]*\.py$|^build-[\w-]+\.py$|^tools\/check_widths\.js$|^tools\/widths-baseline\.json$|^\.github\/workflows\/gate\.yml$/;
/* a shared layout file: a change here can move any page, so the template sample is added. The checker, its baseline
   and the gate workflow are here too, so a change to the gate runs the full sample (and its PR times the worst case) */
const SHARED_LAYOUT = /^(css|js|fonts|templates)\/|^site_chrome\.py$|^build[-.\w]*\.py$|^tools\/check_widths\.js$|^tools\/widths-baseline\.json$|^\.github\/workflows\/gate\.yml$/;
/* the only line a CSS edit changes on every built page (site_chrome.py THEME_CSS) */
const THEME_LINE = /^<link rel="stylesheet" href="\/css\/theme\.css\?v=[^"]*">$/;
const IMAGE_FILE = /^images\/|\.(jpe?g|png|webp|avif|gif|svg)$/i;
const URL_TOKEN = /[^\s"'()<>,\\]+\.[A-Za-z0-9]{2,5}(?:[?#][^\s"'()<>,\\]*)?(?![^\s"'()<>,\\])/g;
const SITE_HOST = /^(www\.)?stavtheodor\.com$/i;
/* contact-visible: every width 880..1000 (the 901..979 hole of 2026-11-26) and 320..1920 every 20 px */
const CONTACT_WIDTHS = (() => { const s = new Set(); for (let w = 880; w <= 1000; w++) { s.add(w); } for (let w = 320; w <= 1920; w += 20) { s.add(w); } return [...s].sort((a, b) => a - b); })();
/* TEMPLATE_SAMPLE: one page per page type of the built site (2026-11-28, from the build scripts and a scan of the
   built pages), the page of its type that carries the most components. Keys are English addresses. Every named
   check has a target here: /projects/<slug>/ (hero-crop), /hotels/ (a buyer page, phone-only link), / (the
   first-screen Write link), the Radar post (in he_pages: its /he/ address carries the Hebrew checks, its read-next
   .timeline the list check), /about/ (contact-visible's inner page). If a path stops existing the run prints it loudly; replace it with the richest page of
   the same type. */
const TEMPLATE_SAMPLE = [
  { path: '/', type: 'home', why: 'templates/home.html via build-home.py: WebGL opening, film, Art Radar timeline, gallery, reviews, FAQ, form' },
  { path: '/hotels/', type: 'buyer page', why: 'content/variants via build-home.py: hero image, phone-only Write link, gallery, table, FAQ, form' },
  { path: '/radar/', type: 'Radar archive', why: 'build-post-pages.py archive: hub layout, the full timeline' },
  { path: '/radar/seven-israeli-works-nathan-zach/', type: 'Radar post', why: 'build-post-pages.py post: 20 images, timeline cards, read-next; a Hebrew address (he_pages), the Hebrew checks run there' },
  { path: '/radar/israeli-artists/', type: 'Radar topic hub', why: 'build-post-pages.py topic hub: hub layout, timeline, read-next' },
  { path: '/guide/art-above-couch/', type: 'guide', why: 'render_article_page, section guide: FAQ, timeline, before/after stage, tables, diagrams' },
  { path: '/guide/', type: 'guide index', why: 'render_guide_index: grouped guide cards' },
  { path: '/advisory/art-for-an-office-or-business/', type: 'advisory article', why: 'render_article_page, section advisory: FAQ, timeline, before/after stage, cards' },
  { path: '/advisory/', type: 'section hub', why: 'render_hub (advisory, projects): hero, gallery, cards' },
  { path: '/art-curator-new-york/', type: 'town page', why: 'render_article_page, section area: FAQ, timeline, before/after stage, inline form, reviews' },
  { path: '/projects/creating-hope-exhibition-un-geneva/', type: 'project page', why: 'render_project_page: hero, gallery plus timeline' },
  { path: '/about/', type: 'about', why: 'render_about' },
  { path: '/contact/', type: 'contact', why: 'render_contact: the full form (never submitted; formspree blocked), the Hebrew header' },
  { path: '/privacy/', type: 'privacy', why: 'render_privacy: long plain prose, no images' },
];

function loadPlaywright() {
  const tries = [['require path', 'playwright']];
  if (process.env.PLAYWRIGHT_DIR) { tries.push(['$PLAYWRIGHT_DIR', process.env.PLAYWRIGHT_DIR]); }
  try { tries.push(['global npm', path.join(execSync('npm root -g', { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim(), 'playwright')]); } catch (e) { /* no npm */ }
  for (const [label, p] of tries) {
    try {
      const pw = require(p);
      let version = '?'; try { version = require(label === 'require path' ? 'playwright/package.json' : path.join(p, 'package.json')).version; } catch (e) { /* unknown */ }
      return { pw, version, from: `${label === 'require path' ? 'require path' : `${label}: ${p}`} (playwright ${version})` };
    } catch (e) { /* next */ }
  }
  return null;
}

function parseArgs(argv) {
  const out = { root: null, pages: [], diff: null, base: null, full: false, dryRun: false, widths: DEFAULT_WIDTHS, langs: DEFAULT_LANGS,
    out: null, shots: null, json: null, jobs: 4, baseline: DEFAULT_BASELINE, writeBaseline: false, selftest: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => { if (i + 1 >= argv.length) { usage(`${a} needs a value`); } return argv[++i]; };
    if (a === '--root') { out.root = path.resolve(next()); }
    else if (a === '--pages') { out.pages = out.pages.concat(next().split(',').map(s => s.trim()).filter(Boolean)); }
    else if (a === '--pages-from-diff') { out.diff = next(); }
    else if (a === '--base') { out.base = next(); }
    else if (a === '--widths') { out.widths = next().split(',').map(s => parseInt(s, 10)).filter(n => n > 0); }
    else if (a === '--langs') { out.langs = next().split(',').map(s => s.trim()).filter(s => s === 'en' || s === 'he'); }
    else if (a === '--out') { out.out = path.resolve(next()); }
    else if (a === '--json') { out.json = path.resolve(next()); }
    else if (a === '--jobs') { out.jobs = Math.max(1, parseInt(next(), 10) || 1); }
    else if (a === '--baseline') { const v = next(); out.baseline = v === 'none' ? null : path.resolve(v); }
    else if (a === '--write-baseline') { out.writeBaseline = true; }
    else if (a === '--full') { out.full = true; }
    else if (a === '--dry-run') { out.dryRun = true; }
    else if (a === '--shots') { out.shots = true; }
    else if (a === '--no-shots') { out.shots = false; }
    else if (a === '--selftest') { out.selftest = true; }
    else if (a === '--help' || a === '-h') { console.log(fs.readFileSync(__filename, 'utf8').split('*/')[0]); process.exit(0); }
    else { usage(`unknown argument ${a}`); }
  }
  if (out.shots === null) { out.shots = !!out.out; }  /* screenshots only when asked for a folder (CI: none, to keep time down) */
  return out;
}

function usage(msg) {
  console.error(`check_widths: ${msg}\nusage: node tools/check_widths.js --root <dir> [--base <ref> | --pages-from-diff a..b | --pages /,/hotels/] [--full] [--dry-run] [--widths 375,1280] [--langs en,he] [--out <dir>] [--baseline <file>|none] [--write-baseline]`);
  process.exit(2);
}

const normPath = p => { let s = '/' + String(p).replace(/^\/+/, ''); if (!s.endsWith('/') && !path.extname(s)) { s += '/'; } return s; };
/* the English key of an address: /hotels/he/ -> /hotels/, /he/ -> / */
const enKey = p => { p = normPath(p); return p === '/he/' ? '/' : p.replace(/\/he\/$/, '/'); };
const heAddr = p => (p === '/' ? '/he/' : p + 'he/');
const addrOf = (p, lang) => (lang === 'he' ? heAddr(p) : p);
const pageFile = (root, p) => { const f = path.join(root, decodeURIComponent(p)); return p.endsWith('/') ? path.join(f, 'index.html') : f; };
const slugOf = p => (p === '/' ? 'home' : p.replace(/^\/+|\/+$/g, '').replace(/\//g, '__').replace(/[^\w.-]/g, '_'));
/* the Art Radar posts with a Hebrew address (content/radar.json he_pages): the only pages shot in Hebrew */
function hePosts(root) {
  try { const d = JSON.parse(fs.readFileSync(path.join(root, 'content', 'radar.json'), 'utf8')); return new Set((d.he_pages || []).map(s => `/radar/${s}/`)); } catch (e) { return new Set(); }
}
const isProjectPage = p => /^\/projects\/[^/]+\/$/.test(p) && p !== '/projects/he/';

function jsonPath(root, rel) {
  try { const d = JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8')); return d.path ? normPath(d.path) : null; } catch (e) { return null; }
}

function variantPaths(root) {
  const dir = path.join(root, 'content', 'variants');
  if (!fs.existsSync(dir)) { return []; }
  return fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort().map(f => jsonPath(root, path.join('content', 'variants', f))).filter(Boolean);
}

const git = (root, args) => execFileSync('git', ['-C', root].concat(args), { encoding: 'utf8', maxBuffer: 512 * 1024 * 1024 });
const builtPagePath = f => (f === 'index.html' ? '/' : /(^|\/)index\.html$/.test(f) ? '/' + path.dirname(f) + '/' : null);

/* the diff source: an exact commit range (--pages-from-diff a..b), or the merge base of --base and HEAD against the
   working tree (uncommitted and untracked files included) */
function resolveDiff(root, opt) {
  if (opt.diff) { return { spec: opt.diff, worktree: false, label: opt.diff }; }
  const base = opt.base || process.env.GATE_BASE_SHA || 'origin/main';
  let mb;
  try { mb = git(root, ['merge-base', base, 'HEAD']).trim(); } catch (e) { usage(`no merge base of ${base} and HEAD in ${root}`); }
  return { spec: mb, worktree: true, label: `${base} (merge base ${mb.slice(0, 10)}) .. working tree` };
}
function changedFiles(root, d) {
  const files = git(root, ['diff', '--name-only', d.spec]).split('\n').filter(Boolean);
  if (d.worktree) { git(root, ['ls-files', '--others', '--exclude-standard']).split('\n').filter(Boolean).forEach(f => { if (!files.includes(f)) { files.push(f); } }); }
  return files;
}

/* --full: the old mapping, every HTML page in the diff, with the reason for each */
function pagesFromDiffFull(root, d) {
  const files = changedFiles(root, d);
  const hits = new Map(), unmapped = [];
  const add = (p, why) => { p = enKey(p); if (!hits.has(p)) { hits.set(p, why); } };
  for (const f of files) {
    if (builtPagePath(f)) { add(builtPagePath(f), f); }
    else if (/^content\/(pages|variants)\/[^/]+\.json$/.test(f)) { const p = jsonPath(root, f); if (p) { add(p, f); } else { unmapped.push(f); } }
    else if (f === 'templates/home.html') { add('/', f); variantPaths(root).forEach(p => add(p, f)); }
    else if (f === 'content/posts.html') { add('/radar/', f); }
    else if (GLOBAL_FILE.test(f)) { GLOBAL_SAMPLE.forEach(p => add(p, `${f} (shared file: key-page sample)`)); }
    else if (!IMAGE_FILE.test(f)) { unmapped.push(f); }
  }
  const images = files.filter(f => IMAGE_FILE.test(f));
  const unreferenced = addImagePages(root, images, hits, null, false);
  return { mode: 'full', files, hits, unmapped, image_files: images, unreferenced_images: unreferenced };
}

/* the changed lines of every built index.html in the diff: Map(file -> array of "+line" / "-line") */
function changedLines(root, d, htmlFiles, untracked) {
  const out = new Map(htmlFiles.map(f => [f, []]));
  if (!htmlFiles.length) { return out; }
  htmlFiles.filter(f => untracked.has(f)).forEach(f => out.get(f).push(`#new page ${f}`));
  const tracked = htmlFiles.filter(f => !untracked.has(f));
  if (!tracked.length) { return out; }
  const text = git(root, ['diff', '-U0', '--no-color', '--no-ext-diff', d.spec, '--'].concat(tracked));
  let cur = null;
  for (const l of text.split('\n')) {
    if (l.startsWith('diff --git ')) { const m = l.match(/ b\/(.+)$/); cur = m && out.has(m[1]) ? m[1] : null; continue; }
    if (!cur) { continue; }
    if (/^(new|deleted) file mode/.test(l)) { out.get(cur).push(`#${l.split(' ')[0]} page ${cur}`); continue; }
    if (l.startsWith('+++') || l.startsWith('---') || l.startsWith('@@') || l.startsWith('index ') || l.startsWith('\\')) { continue; }
    if (l[0] === '+' || l[0] === '-') { out.get(cur).push(l[0] + l.slice(1).trim()); }
  }
  return out;
}

/* the page type of an English page key, for collapsing repeats: page JSON section, buyer variant, /radar/ shape.
   null (never collapsed) for anything else: home, hubs and indexes, about, contact, museum. */
function pageTyper(root) {
  const bySection = new Map();
  const dir = path.join(root, 'content', 'pages');
  if (fs.existsSync(dir)) {
    for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.json'))) {
      try { const d = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')); if (d.path && d.section) { bySection.set(normPath(d.path), 'section ' + d.section); } } catch (e) { /* skip */ }
    }
  }
  const variants = new Set(variantPaths(root));
  return p => {
    if (bySection.has(p)) { return bySection.get(p); }
    if (variants.has(p)) { return 'buyer page'; }
    if (p === '/radar/') { return null; }
    if (/^\/radar\/[^/]+\/$/.test(p)) {
      let html = ''; try { html = fs.readFileSync(pageFile(root, p), 'utf8'); } catch (e) { return null; }
      return /class="hub/.test(html) ? 'radar hub' : 'radar post';
    }
    return null;
  };
}

function builtHtmlFiles(root) {
  const out = [];
  const walk = rel => {
    let ents = []; try { ents = fs.readdirSync(path.join(root, rel), { withFileTypes: true }); } catch (e) { return; }
    for (const e of ents) {
      if (e.name.startsWith('.') || e.name === 'node_modules') { continue; }
      const r = rel ? rel + '/' + e.name : e.name;
      if (e.isDirectory()) { walk(r); } else if (e.name === 'index.html') { out.push(r); }
    }
  };
  walk('');
  return out.sort();
}

/* which built pages (English keys; a /he/ twin counts for its key) show which changed images */
function imageRefs(root, images) {
  const want = new Set(images), refs = new Map();
  if (!want.size) { return refs; }
  for (const rel of builtHtmlFiles(root)) {
    const addr = builtPagePath(rel), p = enKey(addr);
    let html = ''; try { html = fs.readFileSync(path.join(root, rel), 'utf8'); } catch (e) { continue; }
    html = html.replace(/\\\//g, '/').replace(/&quot;|&#34;|&#x22;/gi, '"').replace(/&#39;|&#x27;|&apos;/gi, "'").replace(/&amp;/gi, '&');
    const base = new URL(addr, 'https://stavtheodor.com');
    for (const m of html.matchAll(URL_TOKEN)) {
      let f = null;
      try { const u = new URL(m[0], base); if (!SITE_HOST.test(u.hostname)) { continue; } f = decodeURIComponent(u.pathname).replace(/^\/+/, ''); } catch (e) { continue; }
      if (want.has(f)) { if (!refs.has(p)) { refs.set(p, new Set()); } refs.get(p).add(f); }
    }
  }
  return refs;
}

/* changed images: add the pages that show them to hits, collapsed within one page type (greedy); throws when a
   changed image a page shows is on no checked page of that page's type. Returns the unreferenced images. */
function addImagePages(root, images, hits, collapsed, collapse) {
  const refs = imageRefs(root, images);
  const typeOf = pageTyper(root);
  const tOf = p => typeOf(p) || 'page ' + p;
  const key = (t, f) => t + '\u0000' + f;
  const covered = new Set();
  const cover = p => { const r = refs.get(p); if (r) { const t = tOf(p); r.forEach(f => covered.add(key(t, f))); } };
  const label = (p, only) => { const r = [...refs.get(p)].filter(f => !only || only.has(f)).sort(); return `image: ${r[0]}${r.length > 1 ? ` (+${r.length - 1} more)` : ''}`; };
  const take = p => {
    const t = tOf(p), own = new Set([...refs.get(p)].filter(f => !covered.has(key(t, f))));
    hits.set(p, label(p, own.size ? own : null));
    cover(p);
    if (collapsed) { const i = collapsed.findIndex(c => c.path === p); if (i >= 0) { collapsed.splice(i, 1); } }
  };
  for (const p of [...refs.keys()].sort()) { if (hits.has(p)) { hits.set(p, `${hits.get(p)} + ${label(p)}`); cover(p); } }
  const todo = [...refs.keys()].filter(p => !hits.has(p)).sort();
  if (!collapse) { todo.forEach(take); }
  for (;;) {
    let best = null, bestN = 0;
    for (const p of todo) {
      if (hits.has(p)) { continue; }
      const t = tOf(p); let n = 0; refs.get(p).forEach(f => { if (!covered.has(key(t, f))) { n++; } });
      if (n > bestN) { best = p; bestN = n; }
    }
    if (!best) { break; }
    take(best);
  }
  for (const p of todo) {
    if (hits.has(p)) { continue; }
    const t = tOf(p), mine = refs.get(p);
    let as = null, asN = -1;
    for (const k of hits.keys()) { const kr = refs.get(k); if (!kr || tOf(k) !== t) { continue; } let n = 0; mine.forEach(f => { if (kr.has(f)) { n++; } }); if (n > asN) { as = k; asN = n; } }
    const prev = collapsed.find(c => c.path === p);
    if (prev) { prev.images = [...mine].sort(); prev.images_same_as = as; } else { collapsed.push({ path: p, same_as: as, type: typeOf(p), images: [...mine].sort() }); }
  }
  for (const [p, r] of refs) { for (const f of r) { if (!covered.has(key(tOf(p), f))) { throw new Error(`check_widths: internal error, changed image ${f} on ${p} is on no checked page of type ${tOf(p)}`); } } }
  const shown = new Set(); refs.forEach(r => r.forEach(f => shown.add(f)));
  return images.filter(f => !shown.has(f));
}

/* default mode: content-touched pages plus, when shared layout changed, TEMPLATE_SAMPLE, repeats collapsed */
function pagesFromDiff(root, d, full) {
  if (full) { return pagesFromDiffFull(root, d); }
  const files = changedFiles(root, d);
  const untracked = new Set(d.worktree ? git(root, ['ls-files', '--others', '--exclude-standard']).split('\n').filter(Boolean) : []);
  const hits = new Map(), unmapped = [], themeOnly = [], collapsed = [];
  const add = (p, why) => { p = enKey(p); if (!hits.has(p)) { hits.set(p, why); } };
  const sharedFiles = files.filter(f => SHARED_LAYOUT.test(f));
  const shared = sharedFiles.length > 0;
  const htmlFiles = files.filter(f => builtPagePath(f));
  const lines = changedLines(root, d, htmlFiles, untracked);
  /* content lines per English key (the /he/ twin's lines join its key): everything but the theme.css cache-key line */
  const content = new Map(), themeKeys = new Set();
  for (const [f, ls] of lines) {
    const k = enKey(builtPagePath(f));
    const own = ls.filter(x => !THEME_LINE.test(x.slice(1)));
    if (!own.length) { themeKeys.add(k); continue; }
    if (!content.has(k)) { content.set(k, { file: f, lines: new Set() }); }
    own.forEach(x => content.get(k).lines.add(x));
  }
  themeKeys.forEach(k => { if (!content.has(k)) { themeOnly.push(k); } });
  const sample = new Map(TEMPLATE_SAMPLE.map(s => [normPath(s.path), s]));
  const keep = new Map();
  if (shared) {
    const typeOf = pageTyper(root);
    const key = (t, x) => t + '\u0000' + x;
    const covered = new Set();
    const take = (p, c) => { keep.set(p, `content diff: ${c.file}`); c.lines.forEach(x => covered.add(key(c.type, x))); };
    for (const [p, c] of content) { c.type = typeOf(p); }
    for (const [p, c] of content) { if (sample.has(p) || !c.type) { take(p, c); } }
    for (;;) {
      let best = null, bestN = 0;
      for (const [p, c] of [...content].sort((a, b) => (a[0] < b[0] ? -1 : 1))) {
        if (keep.has(p)) { continue; }
        let n = 0; c.lines.forEach(x => { if (!covered.has(key(c.type, x))) { n++; } });
        if (n > bestN) { best = p; bestN = n; }
      }
      if (!best) { break; }
      take(best, content.get(best));
    }
    for (const [p, c] of content) {
      if (keep.has(p)) { continue; }
      let as = null, asN = -1;
      for (const k of keep.keys()) { const kc = content.get(k); if (kc.type !== c.type) { continue; } let n = 0; c.lines.forEach(x => { if (kc.lines.has(x)) { n++; } }); if (n > asN) { as = k; asN = n; } }
      collapsed.push({ path: p, same_as: as, type: c.type, lines: c.lines.size });
    }
    const kept = new Set(); keep.forEach((_, k) => { const kc = content.get(k); kc.lines.forEach(x => kept.add(key(kc.type, x))); });
    for (const [p, c] of content) { for (const x of c.lines) { if (!kept.has(key(c.type, x))) { throw new Error(`check_widths: internal error, a changed line of ${p} is on no checked page of type ${c.type}`); } } }
  } else {
    for (const [p, c] of content) { keep.set(p, `content diff: ${c.file}`); }
  }
  keep.forEach((why, p) => add(p, why));
  for (const f of files) {
    if (builtPagePath(f)) { continue; }
    if (/^content\/(pages|variants)\/[^/]+\.json$/.test(f)) { const p = jsonPath(root, f); if (p) { add(p, `content diff: ${f}`); } else { unmapped.push(f); } }
    else if (f === 'templates/home.html') { add('/', `content diff: ${f}`); }
    else if (f === 'content/posts.html') { add('/radar/', `content diff: ${f}`); }
    else if (!SHARED_LAYOUT.test(f) && !IMAGE_FILE.test(f)) { unmapped.push(f); }
  }
  if (shared) {
    for (const [p, s] of sample) {
      if (!fs.existsSync(pageFile(root, p))) { console.error(`check_widths: WARNING sample page ${p} (${s.type}) has no file in --root; replace it in TEMPLATE_SAMPLE with the richest page of that type`); }
      hits.set(p, hits.has(p) ? `${hits.get(p)} + sample: ${s.type}` : `sample: ${s.type}`);
    }
  }
  const images = files.filter(f => IMAGE_FILE.test(f));
  const unreferenced = addImagePages(root, images, hits, collapsed, true);
  return { mode: 'touched', files, hits, unmapped, shared_layout_files: sharedFiles, theme_key_only: themeOnly.filter(p => !hits.has(p)), collapsed,
    image_files: images, unreferenced_images: unreferenced };
}

const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'application/javascript', '.mjs': 'application/javascript',
  '.json': 'application/json', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.avif': 'image/avif',
  '.gif': 'image/gif', '.svg': 'image/svg+xml', '.mp4': 'video/mp4', '.webm': 'video/webm', '.xml': 'application/xml',
  '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8', '.ico': 'image/x-icon', '.woff2': 'font/woff2',
  '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf', '.pdf': 'application/pdf' };

/* the static server of tools/check_render.js, rooted at --root */
function serve(root) {
  return new Promise(resolve => {
    const server = http.createServer((req, res) => {
      let p = decodeURIComponent(req.url.split('?')[0]);
      if (p.endsWith('/')) { p += 'index.html'; }
      const file = path.join(root, p);
      if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end('not found'); return; }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream' });
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, base: 'http://127.0.0.1:' + server.address().port }));
  });
}

/* scroll once to the bottom (lazy images, reveal-on-scroll), back to the top, then wait for fonts and images;
   loading="lazy" images are switched to eager in the test page only, so every image is in before the checks */
async function settle(page) {
  await page.evaluate(() => { document.querySelectorAll('img[loading="lazy"]').forEach(i => { i.loading = 'eager'; }); }).catch(() => {});
  await page.evaluate(async () => {
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const h = () => Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0);
    const step = Math.max(400, Math.floor(window.innerHeight * 0.8));
    for (let y = 0, n = 0; y < h() && n < 80; y += step, n++) { window.scrollTo(0, y); await sleep(60); }
    window.scrollTo(0, h()); await sleep(200);
    window.scrollTo(0, 0); await sleep(200);
  }).catch(() => {});
  await page.evaluate(async () => {
    await document.fonts.ready;
    const imgs = Array.from(document.images).filter(i => !i.complete);
    await Promise.race([Promise.all(imgs.map(i => new Promise(r => { i.addEventListener('load', r, { once: true }); i.addEventListener('error', r, { once: true }); }))),
      new Promise(r => setTimeout(r, 8000))]);
  }).catch(() => {});
  await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(300);
}

/* a resize inside a visit: the new viewport, two frames for resize handlers and layout, fonts */
async function resizeTo(page, width, height) {
  await page.setViewportSize({ width, height });
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
  await page.evaluate(() => document.fonts.ready).catch(() => {});
}

/* The in-page library: every check that runs in the page. Injected once per visit (window.__cw). Each check returns
   { examined, found: [{ selector, msg }] }. */
function pageLib() {
  const pf = v => parseFloat(v) || 0;
  const R = n => Math.round(n);
  /* a stable selector: up to 5 levels, id stops, classes (2) plus :nth-of-type whenever a sibling shares the tag */
  const cssPath = el => {
    const parts = [];
    for (let e = el; e && e.nodeType === 1 && parts.length < 5; e = e.parentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { parts.unshift(s + '#' + e.id); break; }
      const cls = Array.from(e.classList).slice(0, 2);
      if (cls.length) { s += '.' + cls.join('.'); }
      const sib = e.parentElement ? Array.from(e.parentElement.children).filter(c => c.tagName === e.tagName) : [];
      if (sib.length > 1) { s += `:nth-of-type(${sib.indexOf(e) + 1})`; }
      parts.unshift(s);
      if (e === document.body) { break; }
    }
    return parts.join(' > ');
  };
  const snip = el => (el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  const rendered = el => { if (!el.getClientRects().length) { return false; } const cs = getComputedStyle(el); return cs.display !== 'none' && cs.visibility !== 'hidden'; };
  /* visible to a reader: laid out, in the viewport, no hidden or near-transparent ancestor */
  const seen = el => {
    const r = el.getBoundingClientRect();
    if (!(r.width > 1 && r.height > 1)) { return false; }
    if (r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) { return false; }
    for (let a = el; a && a.nodeType === 1; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.display === 'none' || cs.visibility === 'hidden' || pf(cs.opacity) < 0.1) { return false; }
    }
    return true;
  };
  /* the rendered text nodes under el (skips display none and the 1 px visually hidden spans) */
  const textNodes = el => {
    const out = [];
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (!n.nodeValue) { continue; }
      const p = n.parentElement; if (!p) { continue; }
      const pr = p.getBoundingClientRect();
      if (!p.getClientRects().length || pr.width <= 1 || pr.height <= 1) { continue; }
      if (getComputedStyle(p).visibility === 'hidden') { continue; }
      out.push(n);
    }
    return out;
  };
  const firstRect = rng => { for (const r of rng.getClientRects()) { if (r.width > 0 && r.height > 0) { return r; } } return null; };
  /* the words of el in logical order, a word may cross node boundaries: [{ text, rect, rects }] */
  const words = el => {
    const nodes = textNodes(el);
    const out = [];
    let cur = null;
    const flush = () => { if (cur) { const rng = document.createRange(); rng.setStart(cur.sn, cur.so); rng.setEnd(cur.en, cur.eo); const rects = [...rng.getClientRects()].filter(r => r.width > 0 && r.height > 0); if (rects.length) { out.push({ text: cur.text, rect: rects[0], rects }); } cur = null; } };
    for (const n of nodes) {
      const s = n.nodeValue;
      for (let i = 0; i < s.length; i++) {
        if (/\s/.test(s[i])) { flush(); continue; }
        if (!cur) { cur = { sn: n, so: i, text: '' }; }
        cur.en = n; cur.eo = i + 1; cur.text += s[i];
      }
    }
    flush();
    return out;
  };
  /* group items with a rect into rendered lines by vertical position (logical order is line order) */
  const linesOf = items => {
    const lines = [];
    for (const it of items) {
      const cy = (it.rect.top + it.rect.bottom) / 2;
      const last = lines[lines.length - 1];
      if (last && cy <= last.bottom && cy >= last.top) { last.items.push(it); last.top = Math.min(last.top, it.rect.top); last.bottom = Math.max(last.bottom, it.rect.bottom); }
      else { lines.push({ top: it.rect.top, bottom: it.rect.bottom, items: [it] }); }
    }
    return lines;
  };
  const isHe = () => document.documentElement.lang === 'he';

  /* [phone-only-hidden] */
  function phoneOnly() {
    const els = [...document.querySelectorAll('[data-phone-only]')];
    const html = document.documentElement;
    let forced = false;
    if (els.length && !html.classList.contains('open2')) { html.classList.add('open2'); forced = true; }  /* the bug needed html.open2: test the CSS with it set */
    const found = els.filter(rendered).map(el => { const r = el.getBoundingClientRect(); return { selector: cssPath(el), msg: `${cssPath(el)} ("${snip(el)}") is displayed at ${R(r.left)},${R(r.top)} ${R(r.width)}x${R(r.height)} (display ${getComputedStyle(el).display}) off phones${forced ? ' (html.open2 set by the check)' : ''}` }; });
    if (forced) { html.classList.remove('open2'); }
    return { examined: els.length, found };
  }
  /* [hero-write-fade], read at the top and after the scroll by the caller */
  function heroWrite() {
    const el = document.querySelector('.hero-ui .hero-write:not([data-phone-only])');
    if (!el || !rendered(el)) { return null; }
    const r = el.getBoundingClientRect();
    let op = 1; for (let a = el; a && a.nodeType === 1; a = a.parentElement) { op *= pf(getComputedStyle(a).opacity); }
    return { selector: cssPath(el), text: snip(el), opacity: Math.round(op * 100) / 100, top: R(r.top), bottom: R(r.bottom), inView: r.bottom > 0 && r.top < innerHeight && r.width > 1 };
  }
  /* [contact-visible] at the current width */
  function contactVisible() {
    const nav = document.querySelector('nav.nav') || document.querySelector('nav');
    if (!nav) { return { nav: false, n: 0, visible: false }; }
    const cands = [...nav.querySelectorAll('a[href], [data-write]')].filter(a => {
      if (a.hasAttribute('data-write')) { return true; }
      try { return /^\/(he\/)?contact\/(he\/)?$/.test(new URL(a.getAttribute('href'), location.href).pathname); } catch (e) { return false; }
    });
    const vis = cands.filter(seen);
    return { nav: true, n: cands.length, visible: vis.length > 0, which: vis.map(cssPath).slice(0, 3) };
  }
  /* [footer-dot] at the current width */
  function footerDot() {
    const copies = [...document.querySelectorAll('footer .copy, .foot .copy')].filter(rendered);
    const found = [];
    let examined = 0;
    for (const copy of copies) {
      const glyphs = [];
      for (const n of textNodes(copy)) {
        const s = n.nodeValue;
        for (let i = 0; i < s.length; i++) {
          if (/\s/.test(s[i])) { continue; }
          const rng = document.createRange(); rng.setStart(n, i); rng.setEnd(n, i + 1);
          const rect = firstRect(rng);
          if (rect) { glyphs.push({ ch: s[i], rect, node: n }); }
        }
      }
      for (const line of linesOf(glyphs)) {
        const dots = line.items.filter(g => g.ch === '·');
        if (!dots.length) { continue; }
        examined += dots.length;
        const left = Math.min(...line.items.map(g => g.rect.left)), right = Math.max(...line.items.map(g => g.rect.right));
        for (const d of dots) {
          const edge = d.rect.left <= left + 0.5 ? 'left' : d.rect.right >= right - 0.5 ? 'right' : null;  /* visual ends, so either reading direction */
          if (!edge) { continue; }
          const holder = d.node.parentElement === copy ? 'a bare text node' : cssPath(d.node.parentElement);
          const text = line.items.map(g => g.ch).join('');
          found.push({ selector: cssPath(copy), msg: `${cssPath(copy)}: "·" (${holder}) is the glyph at the ${edge} end of a rendered line ("${text.slice(0, 50)}")` });
        }
      }
    }
    return { examined, found };
  }
  /* [he-list-aligned] at the current width */
  function heList() {
    if (!isHe()) { return { examined: 0, found: [] }; }
    const found = [];
    let examined = 0;
    document.querySelectorAll('.timeline .entry').forEach(e => {
      if (!rendered(e)) { return; }
      const ps = getComputedStyle(e, '::before');
      if (ps.content === 'none' || ps.content === 'normal' || ps.display === 'none') { return; }
      const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
      const w = pf(ps.width) + pf(ps.borderLeftWidth) + pf(ps.borderRightWidth) + pf(ps.paddingLeft) + pf(ps.paddingRight);
      const cbL = r.left + pf(cs.borderLeftWidth), cbR = r.right - pf(cs.borderRightWidth);
      let mL;
      if (ps.left !== 'auto' && ps.left !== '') { mL = cbL + pf(ps.left) + pf(ps.marginLeft); }
      else if (ps.right !== 'auto' && ps.right !== '') { mL = cbR - pf(ps.right) - pf(ps.marginRight) - w; }
      else { return; }
      examined++;
      const mR = mL + w, gap = mL - r.right;
      if (mL < r.right - 1 || gap > 40) {
        const where = mR <= r.left + 1 ? 'left of the card' : mL < r.right - 1 ? 'inside the card' : `${R(gap)}px right of the card`;
        found.push({ selector: cssPath(e), msg: `${cssPath(e)}::before marker at ${R(mL)}..${R(mR)} is ${where} (card ${R(r.left)}..${R(r.right)}); it must sit right of the card, within 40px of its right edge` });
      }
    });
    return { examined, found };
  }
  /* [lone-word] at the current width */
  function loneWord() {
    if (!isHe()) { return { examined: 0, found: [] }; }
    const found = [];
    let examined = 0;
    for (const h of document.querySelectorAll('h1, h2, h3')) {
      if (!rendered(h)) { continue; }
      const ws = words(h).filter(w => /[\p{L}\p{N}]/u.test(w.text));
      if (!ws.length) { continue; }
      examined++;
      const lines = linesOf(ws);
      if (lines.length >= 2 && lines[lines.length - 1].items.length === 1) {
        const lone = lines[lines.length - 1].items[0].text;
        found.push({ selector: cssPath(h), msg: `${cssPath(h)} ("${snip(h)}") wraps to ${lines.length} lines and its last line is the one word "${lone}"` });
      }
    }
    for (const s of document.querySelectorAll('.nw')) {
      if (!rendered(s)) { continue; }
      examined++;
      const rects = [...s.getClientRects()].filter(r => r.width > 0 && r.height > 0);
      const lines = linesOf(rects.map(rect => ({ rect })));
      if (lines.length > 1) { found.push({ selector: cssPath(s), msg: `${cssPath(s)} ("${snip(s)}") is split across ${lines.length} lines (.nw must stay on one line)` }); }
    }
    return { examined, found };
  }
  /* [hero-crop] */
  function heroCrop() {
    /* a catalogue project page (main.lp.pcat, the business page layout of 2026-12-12) has no .phero: its full-bleed hero
       crops by design, so above the phone breakpoint the framed or whole-picture hero is the one held uncropped */
    const img = document.querySelector('.phero:not(.hub):not(.archive):not(.type) > img')
      || (innerWidth > 760 ? document.querySelector('main.pcat .c-hero:is(.framed, .art) .c-hero-fig > img') : null);
    if (!img || !rendered(img)) { return { examined: 0, found: [] }; }
    if (!img.naturalWidth || !img.naturalHeight) { return { examined: 1, found: [{ selector: cssPath(img), msg: `${cssPath(img)}: the hero image did not load (${img.currentSrc || img.src})` }] }; }
    const cs = getComputedStyle(img), r = img.getBoundingClientRect();
    const fit = cs.objectFit;
    if (fit !== 'cover') { return { examined: 1, found: [] }; }
    const cw = r.width - pf(cs.paddingLeft) - pf(cs.paddingRight) - pf(cs.borderLeftWidth) - pf(cs.borderRightWidth);
    const ch = r.height - pf(cs.paddingTop) - pf(cs.paddingBottom) - pf(cs.borderTopWidth) - pf(cs.borderBottomWidth);
    const box = cw / ch, nat = img.naturalWidth / img.naturalHeight;
    if (Math.abs(box / nat - 1) <= 0.01) { return { examined: 1, found: [] }; }
    const cut = box > nat ? `${Math.round((1 - nat / box) * 100)}% of its height` : `${Math.round((1 - box / nat) * 100)}% of its width`;
    return { examined: 1, found: [{ selector: cssPath(img), msg: `${cssPath(img)}: object-fit cover crops the hero, box ${R(cw)}x${R(ch)} (aspect ${box.toFixed(3)}) vs image ${img.naturalWidth}x${img.naturalHeight} (${nat.toFixed(3)}), ${cut} cut` }] };
  }
  /* [he-header-side]: the content column of el, walking up to <main> (see the header) */
  function column(el) {
    let acc = 0, x = el;
    const anchoredLeft = [];
    for (;;) {
      const cs = getComputedStyle(x), r = x.getBoundingClientRect();
      acc += pf(cs.paddingRight) + pf(cs.borderRightWidth);
      const p = x.parentElement;
      if (!p || x.tagName === 'MAIN' || x === document.body) { return { right: r.right - acc, box: cssPath(x), anchoredLeft }; }
      const pcs = getComputedStyle(p), pr = p.getBoundingClientRect();
      const pcl = pr.left + pf(pcs.borderLeftWidth) + pf(pcs.paddingLeft), pcr = pr.right - pf(pcs.borderRightWidth) - pf(pcs.paddingRight);
      const rightGap = pcr - r.right, leftGap = r.left - pcl;
      if (rightGap > 2 && leftGap > 2) { return { right: r.right - acc, box: cssPath(x), anchoredLeft }; }
      if (rightGap > 2) { anchoredLeft.push(`${cssPath(x)} sits on the left, ${R(rightGap)}px short of ${cssPath(p)}`); }
      x = p;
    }
  }
  function headerSide() {
    if (!isHe()) { return { examined: 0, found: [], exempt: 0 }; }
    const h1 = document.querySelector('main h1') || document.querySelector('h1');
    const els = [h1].concat([...document.querySelectorAll('.phead .lead, .phead .byline, .post-date, .post-byline')]).filter(e => e && rendered(e));
    const found = [];
    let examined = 0, exempt = 0;
    for (const el of els) {
      const ws = words(el);
      if (!ws.length) { continue; }
      const ta = getComputedStyle(el).textAlign;
      if (/center/.test(ta)) { exempt++; continue; }
      examined++;
      const lines = linesOf(ws).map(l => ({ left: Math.min(...l.items.map(w => Math.min(...w.rects.map(q => q.left)))), right: Math.max(...l.items.map(w => Math.max(...w.rects.map(q => q.right)))) }));
      const col = column(el);
      const minRight = Math.min(...lines.map(l => l.right)), textLeft = Math.min(...lines.map(l => l.left)), textRight = Math.max(...lines.map(l => l.right));
      const short = col.right - minRight;
      if (short > 24) {
        found.push({ selector: cssPath(el), msg: `${cssPath(el)} ("${snip(el).slice(0, 40)}") text ends ${R(short)}px short of its column's right edge (text ${R(textLeft)}..${R(textRight)} on ${lines.length} line(s), column right ${R(col.right)} from ${col.box}; text-align ${ta}, direction ${getComputedStyle(el).direction})${col.anchoredLeft.length ? '; ' + col.anchoredLeft.join('; ') : ''}` });
      }
    }
    return { examined, found, exempt };
  }
  window.__cw = { phoneOnly, heroWrite, contactVisible, footerDot, heList, loneWord, heroCrop, headerSide, cssPath };
}

/* measured in the page: overflow, every outermost element past the viewport, clipped headings (no caps: a capped list
   would let a new offender hide behind baselined ones) */
function measure(vw) {
  const cssPath = window.__cw.cssPath;
  const doc = document.documentElement;
  const scrollWidth = Math.max(doc.scrollWidth, document.body ? document.body.scrollWidth : 0);
  const overflow = Math.max(0, scrollWidth - vw);
  const sx = window.scrollX;
  const clips = cs => /hidden|clip|auto|scroll/.test(cs.overflowX) || /hidden|clip/.test(cs.overflow);
  const clippedInside = (el) => {
    for (let a = el.parentElement; a && a !== document.body && a !== doc; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.position === 'fixed') { return true; }
      if (clips(cs)) { const r = a.getBoundingClientRect(); if (r.right <= vw + 2 && r.left >= -2) { return true; } }
    }
    return false;
  };
  const wide = [];
  const all = document.body ? document.body.getElementsByTagName('*') : [];
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) { continue; }
    const left = r.left + sx, right = r.right + sx;
    if (right <= vw + 2 && left >= -2) { continue; }
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || cs.position === 'fixed') { continue; }
    if (clippedInside(el)) { continue; }
    if (wide.some(w => w.el.contains(el))) { continue; }
    wide.push({ el, selector: cssPath(el), left: Math.round(left), right: Math.round(right), width: Math.round(r.width) });
  }
  const clipped = [];
  for (const h of document.querySelectorAll('h1,h2,h3,h4,h5,h6')) {
    const r = h.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) { continue; }
    const cs = getComputedStyle(h);
    if (cs.visibility === 'hidden') { continue; }
    let why = null;
    if (/hidden|clip/.test(cs.overflowX + cs.overflowY) && (h.scrollWidth > h.clientWidth + 1 || h.scrollHeight > h.clientHeight + 1)) {
      why = `own overflow ${cs.overflowX}/${cs.overflowY}: content ${h.scrollWidth}x${h.scrollHeight} in ${h.clientWidth}x${h.clientHeight}`;
    } else if (cs.textOverflow === 'ellipsis' && h.scrollWidth > h.clientWidth + 1) {
      why = 'text-overflow ellipsis';
    } else {
      for (let a = h.parentElement; a && a !== document.body; a = a.parentElement) {
        const ac = getComputedStyle(a);
        if (ac.position === 'fixed') { break; }
        if (/hidden|clip/.test(ac.overflowX + ac.overflowY)) {
          const ar = a.getBoundingClientRect();
          if (r.right > ar.right + 2 || r.left < ar.left - 2) { why = `cut by ${cssPath(a)} (overflow ${ac.overflowX}/${ac.overflowY}): heading ${Math.round(r.left)} to ${Math.round(r.right)}, box ${Math.round(ar.left)} to ${Math.round(ar.right)}`; }
          break;
        }
      }
    }
    if (why) { clipped.push({ selector: cssPath(h), text: (h.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80), why }); }
  }
  return {
    scrollWidth, overflow,
    wide: wide.map(({ selector, left, right, width }) => ({ selector, left, right, width })),
    clipped,
    lang: { html: doc.lang, bodyHe: !!(document.body && document.body.classList.contains('lang-he')) },
  };
}

async function visit(browser, base, addr, width, reduced, sink) {
  const isMobile = width < 768;
  const context = await browser.newContext({ viewport: { width, height: isMobile ? 812 : 900 }, isMobile, hasTouch: isMobile,
    deviceScaleFactor: 1, reducedMotion: reduced ? 'reduce' : 'no-preference' });
  await context.route(BLOCKED, r => r.abort());
  const page = await context.newPage();
  const tag = reduced ? ' [reduced motion]' : '';
  page.on('console', m => { if (m.type() === 'error' && !BLOCKED.test((m.location() || {}).url || '') && !BLOCKED.test(m.text())) { sink.console.push(m.text().split('\n')[0].slice(0, 300) + tag); } });
  page.on('pageerror', e => sink.console.push(('uncaught: ' + e.message).split('\n')[0].slice(0, 300) + tag));
  page.on('requestfailed', r => { const err = (r.failure() || {}).errorText || ''; if (/ERR_ABORTED/.test(err) && /\.(mp4|webm|mov|mp3)(\?|$)/i.test(r.url())) { return; }
    if (!BLOCKED.test(r.url())) { sink.failed.push({ url: r.url().replace(base, ''), error: err || 'failed' }); } });
  page.on('response', r => { if (r.status() >= 400 && !BLOCKED.test(r.url())) { sink.failed.push({ url: r.url().replace(base, ''), status: r.status() }); } });
  const resp = await page.goto(base + addr, { waitUntil: 'load', timeout: 45000 });
  await page.evaluate(pageLib);
  return { context, page, status: resp ? resp.status() : null };
}

const lib = (page, fn) => page.evaluate(f => window.__cw[f](), fn);

/* the named layout checks of one width, in the reduced-motion visit (the static layout, every section shown) */
async function layoutChecks(page, p, lang, width, add, cover) {
  const run = async (id, fn, w) => { const r = await lib(page, fn); cover(id, r.examined); r.found.forEach(f => add(id, f.selector, f.msg, w)); return r; };
  if ([320, 375, 414].includes(width)) { await run('footer-dot', 'footerDot', width); }
  if (lang === 'he' && [375, 768].includes(width)) { await run('he-list-aligned', 'heList', width); }
  if (lang === 'he' && [375, 768, 1024, 1440].includes(width)) { await run('lone-word', 'loneWord', width); }
  if (isProjectPage(p) && [375, 1440].includes(width)) { await run('hero-crop', 'heroCrop', width); }
  if (lang === 'he' && [375, 1440].includes(width)) { const r = await run('he-header-side', 'headerSide', width); if (r.exempt) { cover('he-header-side:centred-exempt', r.exempt); } }
}
/* extra widths measured by resizing an existing visit: 320 and 414 in the 375 one, 768 in the 1024 one */
const EXTRA = { 375: [320, 414], 1024: [768] };

async function shoot(browser, base, p, lang, width, outDir, takeShots) {
  const addr = addrOf(p, lang);
  const sink = { console: [], failed: [] };
  const shot = { page: p, address: addr, lang, width, file: null, file_top: null, status: null, overflow_px: null, overflow_reduced_px: null, scroll_width: null,
    findings: [], coverage: {}, console_errors: sink.console, failed_requests: sink.failed, notes: [] };
  const add = (check, selector, msg, w) => { const k = check + '\u0000' + selector + '\u0000' + (w || width); if (!shot.findings.some(f => f.k === k)) { shot.findings.push({ k, check, selector, msg, width: w || width }); } };
  const cover = (id, n) => { shot.coverage[id] = (shot.coverage[id] || 0) + (n || 0); };
  const dir = path.join(outDir || '.', slugOf(p));
  if (takeShots) { fs.mkdirSync(dir, { recursive: true }); }
  const merge = (m) => {
    m.wide.forEach(w => add('wide-element', w.selector, `${w.selector} reaches ${w.left}..${w.right}px (${w.width}px wide) past the ${width}px screen`));
    m.clipped.forEach(c => add('clipped-heading', c.selector, `${c.selector} ("${c.text}") is clipped: ${c.why}`));
    if (m.lang.html !== lang || (lang === 'he') !== m.lang.bodyHe) { add('lang', 'html', `${addr} shows html lang "${m.lang.html}", body.lang-he ${m.lang.bodyHe}, expected ${lang}`); }
  };
  for (const reduced of [false, true]) {
    let v = null;
    try {
      v = await visit(browser, base, addr, width, reduced, sink);
      if (!reduced) { shot.status = v.status; }
      if (!reduced) {
        /* the entrance: on the opening pages (/ and the buyer pages) js/home-opening-phone.js reports on
           window.THEODORA_PHONE.dbg (boot, wait, run, end; dbg.before once the before photo is decoded). The -top shot
           is the settled first paint; then the opening is let run to its end before the page is measured. A page
           without the stage waits for __theodoraBrush done or static, else a short pause. */
        const hasStage = await v.page.evaluate(() => !!window.THEODORA_PHONE).catch(() => false);
        await v.page.evaluate(() => document.fonts.ready).catch(() => {});
        if (hasStage) {
          await v.page.waitForFunction(() => { const d = window.THEODORA_PHONE.dbg; return d && (d.before || d.state === 'end' || d.err); }, null, { timeout: 15000 }).catch(() => {});
          await v.page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
        } else {
          await v.page.waitForFunction(() => { const b = window.__theodoraBrush; return !b || b.done || b.mode === 'static'; }, null, { timeout: 15000 }).catch(() => {});
          await v.page.waitForTimeout(1200);
        }
        if (takeShots) {
          const top = path.join(dir, `${lang}-${width}-top.png`);
          await v.page.screenshot({ path: top, timeout: 30000 }).catch(e => shot.notes.push('top screenshot failed: ' + e.message.split('\n')[0]));
          if (fs.existsSync(top)) { shot.file_top = path.relative(outDir, top); }
        }
        if (hasStage) {
          await v.page.waitForFunction(() => { const P = window.THEODORA_PHONE, b = window.__theodoraBrush; return (P && (P.done || !P.dbg || P.dbg.state === 'end' || P.dbg.err)) && (!b || b.done || b.mode === 'static'); }, null, { timeout: 15000 }).catch(() => {});
          await v.page.waitForTimeout(600);
        }
        if (width >= 1024) {
          /* [phone-only-hidden], after the opening settled (html.open2) */
          const po = await lib(v.page, 'phoneOnly');
          cover('phone-only-hidden', po.examined);
          po.found.forEach(f => add('phone-only-hidden', f.selector, f.msg));
          /* [hero-write-fade]: the first-screen Write link must not ride over the rooms once the scroll starts */
          const top = await lib(v.page, 'heroWrite');
          if (top && top.inView && top.opacity >= 0.5) {
            cover('hero-write-fade', 1);
            await v.page.mouse.move(Math.round(width / 2), 300).catch(() => {});
            /* 55% of the window height: past the hold of the headline upper left (gone at 45%), before the next room */
            const want = await v.page.evaluate(() => Math.round(innerHeight * 0.55));
            await v.page.mouse.wheel(0, want).catch(() => {});
            /* wait for the scroll itself (the homepage scrolls smoothly), not a clock */
            const moved = await v.page.waitForFunction(w => window.scrollY >= w - 2, want, { timeout: 4000 }).then(() => true).catch(() => false);
            if (!moved) { await v.page.evaluate(w => window.scrollTo(0, w), want); await v.page.waitForFunction(w => window.scrollY >= w - 2, want, { timeout: 2500 }).catch(() => {}); }
            await v.page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))).catch(() => {});
            await v.page.waitForTimeout(150);
            const after = await lib(v.page, 'heroWrite');
            const y = await v.page.evaluate(() => Math.round(window.scrollY));
            if (after && after.inView && after.opacity >= 0.5) {
              add('hero-write-fade', after.selector, `${after.selector} ("${after.text}") still shows at opacity ${after.opacity} ${y}px into the scroll (top ${after.top}px of a ${await v.page.evaluate(() => innerHeight)}px screen); it must fade out or leave before it rides over the rooms`);
            }
            await v.page.evaluate(() => window.scrollTo(0, 0));
            await v.page.waitForTimeout(150);
          }
        }
      }
      await settle(v.page);
      const m = await v.page.evaluate(measure, width);
      if (reduced) { shot.overflow_reduced_px = m.overflow; } else { shot.overflow_px = m.overflow; shot.scroll_width = m.scrollWidth; }
      merge(m);
      if (reduced) {
        await layoutChecks(v.page, p, lang, width, add, cover);
        if (takeShots) {
          const file = path.join(dir, `${lang}-${width}.png`);
          await v.page.screenshot({ path: file, fullPage: true, timeout: 60000 }).catch(e => shot.notes.push('screenshot failed: ' + e.message.split('\n')[0]));
          if (fs.existsSync(file)) { shot.file = path.relative(outDir, file); }
        }
        for (const w of EXTRA[width] || []) {
          await resizeTo(v.page, w, w < 768 ? 812 : 900);
          await layoutChecks(v.page, p, lang, w, add, cover);
        }
      }
    } catch (e) {
      shot.notes.push(`error${reduced ? ' (reduced motion)' : ''}: ` + e.message.split('\n')[0]);
      add('load', reduced ? 'page-reduced' : 'page', `${addr}${reduced ? ' (reduced motion: the layout checks did not run)' : ''} did not load or check: ${e.message.split('\n')[0]}`);
    } finally {
      if (v) { await v.context.close().catch(() => {}); }
    }
  }
  shot.overflow_px = Math.max(shot.overflow_px || 0, shot.overflow_reduced_px || 0);
  if (shot.status !== null && shot.status !== 200) { add('http', 'page', `${addr} answered HTTP ${shot.status}`); }
  if (shot.overflow_px > OVERFLOW_LIMIT) { add('overflow', 'document', `the page is ${shot.overflow_px}px wider than the ${width}px screen (scrollWidth ${shot.scroll_width})`); }
  sink.console.forEach((c, i) => { if (i < 5) { add('console-error', 'console#' + i, `console error: ${c}`); } });
  return shot;
}

/* [contact-visible]: one reduced-motion page instance per page and language, resized without reload */
async function contactPass(browser, base, p, lang) {
  const addr = addrOf(p, lang);
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  await context.route(BLOCKED, r => r.abort());
  const page = await context.newPage();
  const res = { page: p, address: addr, lang, widths: CONTACT_WIDTHS.length, failing: [], error: null };
  try {
    await page.goto(base + addr, { waitUntil: 'load', timeout: 45000 });
    await page.evaluate(pageLib);
    await page.evaluate(() => document.fonts.ready).catch(() => {});
    await page.waitForTimeout(300);
    for (const w of CONTACT_WIDTHS) {
      await resizeTo(page, w, 900);
      const r = await lib(page, 'contactVisible');
      if (!r.visible) { res.failing.push(w); res.nav = r.nav; res.cands = r.n; }
    }
  } catch (e) {
    res.error = e.message.split('\n')[0];
  } finally {
    await context.close().catch(() => {});
  }
  return res;
}
const ranges = ws => { const out = []; for (const w of ws) { const last = out[out.length - 1]; const step = w >= 880 && w <= 1001 ? 1 : 20; if (last && w - last[1] <= step) { last[1] = w; } else { out.push([w, w]); } } return out.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)); };

function loadBaseline(file) {
  if (!file) { return { file: null, entries: [] }; }
  if (!fs.existsSync(file)) { return { file, entries: [], missing: true }; }
  const d = JSON.parse(fs.readFileSync(file, 'utf8'));
  return { file, entries: d.entries || [] };
}
const bkey = e => [e.page, e.lang, e.width, e.check, e.selector].join('|');

/* a small pool: n concurrent jobs, results in order */
async function pool(jobs, n, onEach) {
  const results = new Array(jobs.length);
  let i = 0, printed = 0;
  const worker = async () => {
    while (i < jobs.length) {
      const k = i++;
      results[k] = await jobs[k]();
      while (printed < jobs.length && results[printed] !== undefined) { onEach(results[printed]); printed++; }
    }
  };
  await Promise.all(Array.from({ length: Math.min(n, jobs.length) }, worker));
  return results;
}

async function run(opt) {
  if (!opt.root || !fs.existsSync(opt.root)) { usage('--root must be an existing directory'); }
  const t0 = Date.now();
  const reasons = new Map();
  opt.pages.forEach(p => { const k = enKey(p); if (!reasons.has(k)) { reasons.set(k, '--pages'); } });
  let diff = null, dsrc = null;
  if (opt.diff || opt.base || !opt.pages.length) {
    dsrc = resolveDiff(opt.root, opt);
    diff = pagesFromDiff(opt.root, dsrc, opt.full);
    for (const [p, why] of diff.hits) { if (!reasons.has(p)) { reasons.set(p, why); } }
  }
  const skipped = [...reasons.keys()].filter(p => !fs.existsSync(pageFile(opt.root, p)));
  let pages = [...reasons.keys()].filter(p => !skipped.includes(p));
  /* the cap: --pages first, then the sample (one page per type: every named check keeps its target), then content and
     image pages; never the whole site */
  let overCap = [];
  if (pages.length > MAX_PAGES) {
    const rank = p => (reasons.get(p) === '--pages' ? 0 : /sample:/.test(reasons.get(p)) ? 1 : 2);
    const ordered = pages.slice().sort((a, b) => rank(a) - rank(b));
    overCap = ordered.slice(MAX_PAGES);
    pages = pages.filter(p => !overCap.includes(p));
  }
  if (diff) {
    console.log(`check_widths: diff ${dsrc.label}`);
    console.log(`check_widths: ${diff.mode === 'full' ? '--full, every HTML page in the diff' : 'content-touched pages' + (diff.shared_layout_files.length ? ' plus the template sample (shared layout: ' + diff.shared_layout_files.slice(0, 6).join(', ') + (diff.shared_layout_files.length > 6 ? ', ...' : '') + ')' : '')}`);
    if (diff.mode !== 'full') { console.log(`  left out: ${diff.theme_key_only.length} page(s) whose only change is the theme.css cache key, ${diff.collapsed.length} page(s) with the same change as a checked page`); }
    const groups = new Map();
    for (const c of diff.collapsed || []) { if (!groups.has(c.same_as)) { groups.set(c.same_as, []); } groups.get(c.same_as).push(c.path); }
    for (const [as, ps] of groups) { console.log(`  same change as ${as} (same page type): ${ps.length} page(s): ${ps.slice(0, 4).join(', ')}${ps.length > 4 ? ', ...' : ''}`); }
    const un = diff.unreferenced_images || [];
    if (diff.image_files && diff.image_files.length) { console.log(`  changed images: ${diff.image_files.length}, shown on a built page: ${diff.image_files.length - un.length}, unreferenced: ${un.length}`); }
  }
  const heSet = hePosts(opt.root);
  const heMissing = pages.filter(p => opt.langs.includes('he') && (!heSet.has(p) || !fs.existsSync(pageFile(opt.root, heAddr(p)))));
  const plan = [];
  for (const p of pages) { for (const lang of opt.langs) { if (lang === 'he' && heMissing.includes(p)) { continue; } for (const w of opt.widths) { plan.push({ p, lang, w }); } } }
  console.log(`check_widths: ${pages.length} page(s), ${opt.langs.join('+')} at ${opt.widths.join(',')} = ${plan.length} shot(s) (two visits each), ${opt.jobs} at a time; screenshots ${opt.shots ? 'on' : 'off'}`);
  for (const p of pages) { console.log(`  ${p}${opt.langs.includes('he') && !heMissing.includes(p) ? ' (+ Hebrew address)' : ''}  (${reasons.get(p)})`); }
  if (skipped.length) { console.log(`  skipped, no file in root: ${skipped.join(', ')}`); }
  if (overCap.length) { console.log(`  over the ${MAX_PAGES}-page cap, not shot: ${overCap.join(', ')}`); }
  if (opt.dryRun) { return 0; }
  const pl = loadPlaywright();
  if (!pl) { console.error('check_widths: no Playwright found (require path / NODE_PATH, $PLAYWRIGHT_DIR, global npm root)'); process.exit(2); }
  if (!pages.length) { console.log('check_widths: no pages to check'); return 0; }
  const outDir = opt.out;
  if (outDir) { fs.mkdirSync(outDir, { recursive: true }); }
  const jsonFile = opt.json || (outDir ? path.join(outDir, 'widths.json') : path.join(os.tmpdir(), 'check-widths', 'widths.json'));
  fs.mkdirSync(path.dirname(jsonFile), { recursive: true });
  const bl = loadBaseline(opt.writeBaseline ? null : opt.baseline);
  if (bl.missing) { console.log(`check_widths: WARNING baseline ${bl.file} not found: every offender fails`); }
  const blKeys = new Map(bl.entries.map(e => [bkey(e), e]));
  const matched = new Set();
  const all = [];  /* every finding: { page, lang, width, check, selector, msg, status } */
  const coverage = {};
  let fails = 0, baselined = 0;
  const report = f => {
    const k = bkey(f);
    if (!HARD.has(f.check) && blKeys.has(k)) { f.status = 'baseline'; matched.add(k); baselined++; } else { f.status = 'FAIL'; fails++; }
    all.push(f);
    console.log(`${f.status} ${f.page} ${f.lang} ${f.widthLabel || f.width}: [${f.check}] ${f.msg}`);
  };
  const { server, base } = await serve(opt.root);
  const browser = await pl.pw.chromium.launch(process.env.CHECK_WIDTHS_NO_WEBGL ? { args: ['--disable-3d-apis', '--disable-webgl'] } : {});
  const shots = [];
  let contact = [];
  try {
    await pool(plan.map(s => () => shoot(browser, base, s.p, s.lang, s.w, outDir, opt.shots)), opt.jobs, s => {
      shots.push(s);
      Object.entries(s.coverage).forEach(([id, n]) => { coverage[id] = (coverage[id] || 0) + n; });
      console.log(`shot ${s.page} ${s.lang} ${s.width}: overflow ${s.overflow_px}px, ${s.findings.length} finding(s), ${s.console_errors.length} console error(s), ${s.failed_requests.length} failed request(s)${s.notes.length ? '; ' + s.notes.join('; ') : ''}`);
      for (const f of s.findings) { report({ page: s.page, lang: s.lang, width: f.width, check: f.check, selector: f.selector, msg: f.msg }); }
    });
    /* [contact-visible] on / and one inner page, each language */
    const museum = p => /^\/museum(\/|$)/.test(p);
    const inner = ['/about/', '/contact/'].find(p => pages.includes(p)) || pages.find(p => p !== '/' && !museum(p))
      || (pages.some(museum) && fs.existsSync(pageFile(opt.root, '/about/')) ? '/about/' : null);
    const targets = [pages.includes('/') ? '/' : null, inner].filter(Boolean);
    const cjobs = [];
    if (opt.langs.includes('en')) { targets.forEach(p => cjobs.push(() => contactPass(browser, base, p, 'en'))); }
    const hePost = pages.find(p => opt.langs.includes('he') && !heMissing.includes(p));
    if (hePost) { cjobs.push(() => contactPass(browser, base, hePost, 'he')); }
    contact = await pool(cjobs, opt.jobs, r => {
      coverage['contact-visible'] = (coverage['contact-visible'] || 0) + (r.error ? 0 : r.widths);
      console.log(`contact ${r.page} ${r.lang}: ${r.widths} width(s) 320..1920 resized in one page, ${r.failing.length} without a visible contact link${r.error ? '; error: ' + r.error : ''}`);
      if (r.error) { report({ page: r.page, lang: r.lang, width: 'all', check: 'load', selector: 'page', msg: `${r.address} did not load: ${r.error}` }); return; }
      if (!r.failing.length) { return; }
      /* one line per page and language, keyed per width for the baseline */
      /* the nav is shared chrome: its baseline is keyed by language and width on any page ("*") */
      const ck = w => bkey({ page: '*', lang: r.lang, width: w, check: 'contact-visible', selector: 'nav' });
      const fresh = r.failing.filter(w => !blKeys.has(ck(w)));
      r.failing.filter(w => !fresh.includes(w)).forEach(w => { matched.add(ck(w)); });
      const msg = w => `${r.nav ? `no visible nav element links to /contact/ or carries [data-write] (${r.cands} candidate(s) in the nav, all hidden)` : 'no nav on the page'} at ${w.length} width(s): ${ranges(w).join(', ')}`;
      if (fresh.length) {
        fails++;
        console.log(`FAIL ${r.page} ${r.lang} ${ranges(fresh).join(',')}: [contact-visible] ${msg(fresh)}`);
      }
      if (r.failing.length > fresh.length) { const old = r.failing.filter(w => !fresh.includes(w)); baselined += old.length; console.log(`baseline ${r.page} ${r.lang} ${ranges(old).join(',')}: [contact-visible] ${msg(old)}`); }
      r.failing.forEach(w => all.push({ page: '*', seenOn: r.page, lang: r.lang, width: w, check: 'contact-visible', selector: 'nav', msg: 'no visible contact link in the nav', status: fresh.includes(w) ? 'FAIL' : 'baseline' }));
    });
  } finally {
    await browser.close();
    server.close();
  }
  /* stale baseline entries: in a shot of this run, not found */
  const shotKeys = new Set(shots.map(s => [s.page, s.lang].join('|')));
  const stale = bl.entries.filter(e => !matched.has(bkey(e)) && (e.check === 'contact-visible'
    ? contact.some(c => c.lang === e.lang && !c.error)
    : shotKeys.has([e.page, e.lang].join('|')) && opt.widths.concat([320, 414, 768]).includes(e.width)));
  stale.forEach(e => console.log(`stale ${e.page} ${e.lang} ${e.width}: [${e.check}] ${e.selector} (in the baseline, not found this run)`));
  /* coverage: a full-sample run at the default widths and languages must exercise every named check */
  const fullSample = TEMPLATE_SAMPLE.every(s => pages.includes(s.path)) && DEFAULT_WIDTHS.every(w => opt.widths.includes(w)) && DEFAULT_LANGS.every(l => opt.langs.includes(l));
  console.log(`check_widths: examined per check: ${NAMED.map(id => `[${id}] ${coverage[id] || 0}`).join(', ')}${coverage['he-header-side:centred-exempt'] ? ` (he-header-side: ${coverage['he-header-side:centred-exempt']} centred, exempt)` : ''}`);
  if (fullSample) {
    for (const id of NAMED) { if (!coverage[id]) { fails++; console.log(`FAIL sample all all: [coverage] the named check [${id}] examined nothing on the full template sample (it would pass vacuously)`); } }
  }
  if (opt.writeBaseline) {
    const file = opt.baseline || DEFAULT_BASELINE;
    const entries = all.filter(f => !HARD.has(f.check)).map(f => ({ page: f.page, lang: f.lang, width: f.width, check: f.check, selector: f.selector, msg: f.msg }))
      .sort((a, b) => (bkey(a) < bkey(b) ? -1 : bkey(a) > bkey(b) ? 1 : 0));
    const uniq = []; const seenK = new Set(); entries.forEach(e => { if (!seenK.has(bkey(e))) { seenK.add(bkey(e)); uniq.push(e); } });
    const counts = {}; uniq.forEach(e => { counts[e.check] = (counts[e.check] || 0) + 1; });
    fs.writeFileSync(file, JSON.stringify({
      about: 'tools/check_widths.js baseline: offenders already on main, keyed by page, lang, width, check and selector. A match prints as baseline and does not fail; anything new fails. Regenerate with --write-baseline on clean main, full sample, on the CI platform (line breaks depend on the font rasteriser).',
      generated: new Date().toISOString().slice(0, 10), platform: `${process.platform} ${os.release()}`, playwright: pl.version,
      counts, entries: uniq }, null, 1) + '\n');
    console.log(`check_widths: wrote ${uniq.length} baseline entr${uniq.length === 1 ? 'y' : 'ies'} to ${file}: ${JSON.stringify(counts)}`);
    fails = all.filter(f => HARD.has(f.check)).length;
  }
  const secs = Math.round((Date.now() - t0) / 1000);
  fs.writeFileSync(jsonFile, JSON.stringify({
    tool: 'check_widths.js', generated: new Date().toISOString(), root: opt.root, playwright: pl.from, seconds: secs,
    widths: opt.widths, langs: opt.langs, overflow_limit_px: OVERFLOW_LIMIT, blocked_hosts: String(BLOCKED), baseline: bl.file,
    pages: pages.map(p => ({ path: p, reason: reasons.get(p), hebrew: !heMissing.includes(p) })), skipped_no_file: skipped, over_cap: overCap,
    diff: diff ? { source: dsrc.label, files: diff.files, unmapped: diff.unmapped, mode: diff.mode, shared_layout_files: diff.shared_layout_files || null,
      theme_key_only: diff.theme_key_only || null, collapsed: diff.collapsed || null, image_files: diff.image_files || [], unreferenced_images: diff.unreferenced_images || [] } : null,
    summary: { shots: shots.length, fail: fails, baseline: baselined, stale: stale.length, coverage, pass: fails === 0 },
    findings: all, stale, contact,
    shots: shots.map(s => ({ ...s, findings: s.findings.map(({ k, ...f }) => f) })),
  }, null, 1));
  console.log(`\ncheck_widths: ${fails ? 'FAIL' : 'PASS'}, ${fails} new failure(s), ${baselined} baseline match(es), ${stale.length} stale baseline entr${stale.length === 1 ? 'y' : 'ies'} over ${shots.length} shot(s) in ${secs}s; report ${jsonFile} (Playwright from ${pl.from})`);
  return fails ? 1 : 0;
}

/* --selftest: two fixture sites, one spawn each. "bad" has one deliberate offender per check and must exit 1 with a
   FAIL line carrying every id; "clean" has the same pages fixed and must exit 0 with no FAIL line. */
function selftest() {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'check-widths-selftest-'));
  const doc = (lang, body, css) => `<!DOCTYPE html><html lang="${lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>t</title>`
    + `<style>body{margin:0;font:16px/1.5 monospace} main{display:block;padding:0 20px} h1,h2,h3{font:20px/1.3 monospace;margin:20px 0} ${css}</style></head>`
    + `<body class="lang-${lang}"><main>${body}</main></body></html>`;
  const sq = '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="#c33"/></svg>';
  const sites = {
    bad: {
      css: {
        en: '@media (min-width:901px) and (max-width:979px){ .nav .nav-write{display:none} }',
        he: '',
      },
      home: lang => `<nav class="nav"><a class="nav-write" href="/contact/${lang === 'he' ? 'he/' : ''}" data-write>Write</a></nav>`
        + `<div class="hero-ui"><a class="hero-write" data-phone-only href="/contact/">Write to Stav</a>`
        + `<a class="hero-write" href="/contact/" style="position:fixed;left:20px;top:300px">Write to Stav</a></div>`
        + `<div style="width:1920px;height:20px;background:#c33">deliberately 1920px wide</div>`
        + `<footer class="foot"><p class="copy" style="width:19.5ch">AAAAAAAAAAAAAAAAA · <a href="/privacy/">PRIVACY</a></p></footer>`,
      he: `<h1 style="text-align:left">aaaa bbbb</h1><h2 style="width:10ch">aaaa bbbb cccc</h2><p style="width:4ch"><span class="nw">aaa bbb</span></p>`
        + `<div class="timeline" style="position:relative;padding-right:28px"><div class="entry" style="position:relative;height:40px">card</div></div>`,
      heCss: '.entry::before{content:"";position:absolute;width:7px;height:7px;left:-25px;top:10px;background:#000}',
      project: '<header class="phero"><img src="/sq.svg" style="display:block;width:100%;aspect-ratio:16/9;object-fit:cover"></header>',
    },
    clean: {
      css: { en: '', he: '' },
      home: lang => `<nav class="nav"><a class="nav-write" href="/contact/${lang === 'he' ? 'he/' : ''}" data-write>Write</a></nav>`
        + `<div class="hero-ui"><a class="hero-write" data-phone-only href="/contact/" style="display:none">Write to Stav</a>`
        + `<a class="hero-write" href="/contact/">Write to Stav</a></div>`
        + `<p style="max-width:100%">A clean page that fits any screen.</p><div style="height:200vh"></div>`
        + `<footer class="foot"><p class="copy">AAAA · BBBB <a href="/privacy/">PRIVACY</a></p></footer>`,
      he: `<h1 style="direction:rtl">aaaa bbbb</h1><h2 style="width:10ch">aaaa bbbb cccc dddd</h2><p style="width:4ch"><span class="nw" style="white-space:nowrap">aaa</span></p>`
        + `<div class="timeline" style="position:relative;padding-right:28px"><div class="entry" style="position:relative;height:40px">card</div></div>`,
      heCss: '.entry::before{content:"";position:absolute;width:7px;height:7px;right:-25px;top:10px;background:#000}',
      project: '<header class="phero"><img src="/sq.svg" style="display:block;width:100px;height:100px;object-fit:cover"></header>',
    },
  };
  const want = { bad: ['wide-element', 'overflow', 'phone-only-hidden', 'hero-write-fade', 'contact-visible', 'footer-dot', 'he-list-aligned', 'lone-word', 'hero-crop', 'he-header-side'], clean: [] };
  let ok = true;
  for (const [name, s] of Object.entries(sites)) {
    const root = path.join(tmp, name);
    const put = (rel, html) => { const f = path.join(root, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, html); };
    put('sq.svg', sq);
    /* English pages, plus one Art Radar post with a Hebrew address (content/radar.json he_pages) that carries the Hebrew
       offenders; the /he/ twin of a page that is not such a post is never shot, so its offenders must not show */
    put('content/radar.json', JSON.stringify({ he_pages: ['demo'] }));
    put('index.html', doc('en', s.home('en'), s.css.en));
    put('he/index.html', doc('he', s.he + '<div style="width:1920px;height:20px">not shot</div>', s.heCss));
    put('inner/index.html', doc('en', s.home('en'), s.css.en));
    put('projects/demo/index.html', doc('en', s.project, s.css.en));
    put('radar/demo/index.html', doc('en', s.home('en'), s.css.en));
    put('radar/demo/he/index.html', doc('he', s.home('he') + s.he, s.css.he + s.heCss));
    const r = spawnSync(process.execPath, [__filename, '--root', root, '--pages', '/,/inner/,/projects/demo/,/radar/demo/', '--widths', '375,1024,1440', '--langs', 'en,he',
      '--baseline', 'none', '--json', path.join(tmp, name + '.json'), '--jobs', '4'], { encoding: 'utf8' });
    const out = (r.stdout || '') + (r.stderr || '');
    const failIds = new Set([...out.matchAll(/^FAIL [^:]+: \[([\w-]+)\]/gm)].map(m => m[1]));
    const heShots = [...out.matchAll(/^shot (\S+) he /gm)].map(m => m[1]);
    if (heShots.some(p => p !== '/radar/demo/') || !heShots.length) { failIds.add('hebrew-scope'); }
    const missing = want[name].filter(id => !failIds.has(id));
    const extraIds = name === 'clean' ? [...failIds] : [];
    const pass = r.status === (name === 'bad' ? 1 : 0) && !missing.length && !extraIds.length;
    ok = ok && pass;
    console.log(`selftest ${name}: exit ${r.status}, FAIL ids [${[...failIds].sort().join(', ')}]${missing.length ? `, missing [${missing.join(', ')}]` : ''}${extraIds.length ? `, unexpected [${extraIds.join(', ')}]` : ''}: ${pass ? 'PASS' : 'FAIL'}`);
    if (!pass) { console.log(out.split('\n').filter(l => /^(FAIL|shot|check_widths|Error)/.test(l)).slice(0, 60).join('\n')); }
  }
  /* a museum-only run: the museum crumb nav never links /contact/, so the contact pass skips the museum page and checks
     /about/ instead; a broken /about/ nav must still fail there, a clean one must pass */
  for (const name of ['bad', 'clean']) {
    const s = sites[name];
    const root = path.join(tmp, 'museum-' + name);
    const put = (rel, html) => { const f = path.join(root, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, html); };
    put('index.html', doc('en', '<p>home</p>', ''));
    put('about/index.html', doc('en', s.home('en').replace(/<div style="width:1920px[^]*$/, ''), s.css.en));
    put('museum/artists/demo/index.html', doc('en', '<nav class="crumb"><a href="/">THEODORA</a> <a href="/museum/">The Museum</a></nav><p>museum page</p>', ''));
    const r = spawnSync(process.execPath, [__filename, '--root', root, '--pages', '/museum/artists/demo/', '--widths', '375', '--langs', 'en',
      '--baseline', 'none', '--json', path.join(tmp, 'museum-' + name + '.json'), '--jobs', '2'], { encoding: 'utf8' });
    const out = (r.stdout || '') + (r.stderr || '');
    const onAbout = /^contact \/about\/ en:/m.test(out), onMuseum = /^contact \/museum\//m.test(out);
    const failed = /^FAIL \* en [^:]+: \[contact-visible\]|^FAIL \/about\/ en [^:]+: \[contact-visible\]/m.test(out);
    const pass = onAbout && !onMuseum && (name === 'bad' ? r.status === 1 && failed : r.status === 0 && !failed);
    ok = ok && pass;
    console.log(`selftest museum-only ${name}: exit ${r.status}, contact pass on /about/ ${onAbout}, on the museum page ${onMuseum}, contact-visible failed ${failed}`);
    if (!pass) { console.log(out.split('\n').filter(l => /^(FAIL|shot|contact|check_widths|Error)/.test(l)).slice(0, 40).join('\n')); }
  }
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`check_widths selftest: ${ok ? 'PASS' : 'FAIL'}`);
  return ok ? 0 : 1;
}

const opt = parseArgs(process.argv.slice(2));
if (opt.selftest) { process.exit(selftest()); }
run(opt).then(code => process.exit(code)).catch(e => { console.error(e); process.exit(2); });
