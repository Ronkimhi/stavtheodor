#!/usr/bin/env node
/* The rendered-language check, in a real browser (Chromium via the global Playwright install).

   What it proves, page by page, in a fresh browser context with empty storage:
     - the page opens in English: at least 90% of the words in document.body.innerText are Latin
       and document.documentElement.lang is "en" (site owner's decision, 2026-09-26)
     - the same holds with JavaScript disabled, so the English default is in the markup itself
       (what a crawler that does not run scripts, or a reader with scripts blocked, gets)
   English only, except Art Radar (Ron, 2026-11-29): a page outside /radar/ has no language switch and no hreflang
   link. Every Art Radar page's Hebrew twin, /radar/<path>/he/ (since 2026-11-29 the only Hebrew addresses), opens in
   Hebrew (lang "he", body.lang-he, at least 80% Hebrew words) with and without JavaScript, and on one pair the EN link
   of the Hebrew address lands on the English address in English and the HE link of the English address lands on the
   Hebrew address in Hebrew.
   and on a sample (the homepage, one inner page, /guide/art-lighting/, one buyer page, and the Art Radar archive and
   one post, each with its twin):
     - a stored choice of the other language (radarLang) changes nothing: each address shows its own language, and an
       English address outside /radar/ shows not one Hebrew letter with Hebrew stored
   and once, on one Art Radar post:
     - the switch works: clicking HE goes to the Hebrew address, which shows Hebrew, and a reload keeps it.
   and on the homepage and every buyer variant (C1 since 2026-12-09: its two hero lines carry the same ids), on a 360
   by 780 screen, in English:
     - both opening lines (#l1, #l2) end inside the screen: the right edge of the visible language's
       span is at most 360 px (2026-09-27; a restaurants line reached 398 px). The lines are measured
       after the opening splits their letters, as a phone shows them; without WebGL they are laid out
       for the measurement. Layout, not visibility: the letters may still be at opacity 0.
   and on every buyer variant that brings its own rooms to the opening ("rooms" in its JSON), on a
   1280 by 900 screen and on a 360 by 780 phone (where each room is drawn whole):
     - the page requests the before and the after image of each of its rooms and each answers 200,
       it never requests the homepage's images for a slot the variant replaced, and it logs no
       console error (the blocked analytics requests aside); the entrance plays to its end. Without
       WebGL only the first room is fetched (it is preloaded), so only that pair is required. Since
       2026-11-28 the rooms after the second load only once the page is scrolled, so the check scrolls
       0.4 of a screen after the entrance, as a visitor does. Since 2026-11-29 the opening on the 1280 by 900
       screen starts at the visitor's first move, so the check moves the pointer once the page has loaded.

   Local (default): serves this repo on a loopback port and checks every URL in sitemap.xml
   outside /museum/, then the buyer variants of the homepage (content/variants/*.json: read from
   their JSON so they are checked in both modes; indexable and in the sitemap since 2026-09-28,
   so a variant already in the list is not checked twice). Against
   production, the key pages only:

       node tools/check_render.js
       node tools/check_render.js --base https://stavtheodor.com
       node tools/check_render.js --base https://stavtheodor.com --all

   Needs: node, and playwright installed globally (npm i -g playwright; npx playwright install chromium).
   Exit 1 on any failure. */
'use strict';
const fs = require('fs');
const path = require('path');
const http = require('http');
const { execSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const SITE = 'https://stavtheodor.com';
const MIN_LATIN = 0.9;
const MIN_HEBREW = 0.8;  /* an Art Radar post's Hebrew address (2026-11-18): Stav's English captions and names make the rest */
const HE_ADDRESS = /\/he\/$/;  /* an Art Radar page's Hebrew twin (the only Hebrew addresses since 2026-11-29) */
const KEY_PAGES = ['/', '/advisory/', '/projects/', '/radar/', '/art-curator-new-jersey/', '/art-curator-new-york/'];
const NARROW = { width: 360, height: 780 };  /* the smallest common phone: the opening lines must fit it */
const ANALYTICS = /googletagmanager|google-analytics|gstatic|googleapis|clarity\.ms|formspree\.io/;  /* blocked in every context; formspree.io too, so no check can reach the live form endpoint */

function loadPlaywright() {
  try { return require('playwright'); } catch (e) { /* not on the local path */ }
  const globalRoot = execSync('npm root -g', { encoding: 'utf8' }).trim();
  return require(path.join(globalRoot, 'playwright'));
}

function args() {
  const a = process.argv.slice(2);
  const out = { base: null, all: false };
  for (let i = 0; i < a.length; i++) {
    if (a[i] === '--base') { out.base = a[++i]; }
    else if (a[i] === '--all') { out.all = true; }
    else if (a[i] === '--help' || a[i] === '-h') { console.log(fs.readFileSync(__filename, 'utf8').split('*/')[0]); process.exit(0); }
    else { console.error('unknown argument ' + a[i]); process.exit(2); }
  }
  return out;
}

function sitemapPaths() {
  /* sitemap.xml is an index over child sitemaps (tools/build_sitemap.py); a flat urlset still works */
  const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
  const locs = xml => [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  const index = read('sitemap.xml');
  let urls = [];
  if (index.includes('<sitemapindex')) {
    for (const child of locs(index)) { urls = urls.concat(locs(read(child.replace(SITE + '/', '')))); }
  } else {
    urls = locs(index);
  }
  return urls.map(u => u.replace(SITE, '')).filter(p => !p.startsWith('/museum'));
}

function variantPaths() {
  /* the buyer variants of the homepage, /<path>/ from content/variants/<id>.json (none is fine) */
  const dir = path.join(ROOT, 'content', 'variants');
  if (!fs.existsSync(dir)) { return []; }
  return fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort()
    .map(f => '/' + JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')).path.replace(/^\/+|\/+$/g, '') + '/');
}

function variantRooms() {
  /* the buyer variants that bring their own rooms to the opening: [{ path, rooms }]. Since 2026-12-09 the six business
     pages are C1 (build-home.py render_business): their rooms are the hero and walk photos, with no WebGL opening, so
     only a built page that sets window.THEODORA_ROOMS is checked here (none today; the check stays for a page that does) */
  const dir = path.join(ROOT, 'content', 'variants');
  if (!fs.existsSync(dir)) { return []; }
  const opening = v => { const f = path.join(ROOT, v.path.replace(/^\/+|\/+$/g, ''), 'index.html'); return fs.existsSync(f) && fs.readFileSync(f, 'utf8').includes('window.THEODORA_ROOMS = '); };
  return fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort()
    .map(f => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')))
    .filter(v => Array.isArray(v.rooms) && v.rooms.length && opening(v))
    .map(v => ({ path: '/' + v.path.replace(/^\/+|\/+$/g, '') + '/', rooms: v.rooms, drop: (v.rooms_rest || 'drop') === 'drop' }));
}

function homeRooms() {
  /* the homepage's rooms in slot order, [before, after] under /images/home2/, from PAIRS in js/home-opening.js */
  const js = fs.readFileSync(path.join(ROOT, 'js', 'home-opening.js'), 'utf8');
  return [...js.matchAll(/cap: '\w+',[^\n]*?land: \{ b: '([^']+)', a: '([^']+)'/g)].map(m => [m[1], m[2]]);
}

const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'application/javascript', '.json': 'application/json',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.mp4': 'video/mp4',
  '.xml': 'application/xml', '.txt': 'text/plain; charset=utf-8', '.md': 'text/markdown; charset=utf-8', '.ico': 'image/x-icon' };

function serve() {
  return new Promise(resolve => {
    const server = http.createServer((req, res) => {
      let p = decodeURIComponent(req.url.split('?')[0]);
      if (p.endsWith('/')) { p += 'index.html'; }
      const file = path.join(ROOT, p);
      if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        res.writeHead(404); res.end('not found'); return;
      }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, base: 'http://127.0.0.1:' + server.address().port }));
  });
}

const LATIN = /[A-Za-z][A-Za-z'’\-]*/g;
const HEBREW = /[֐-׿][֐-׿'"׳״\-]*/g;
const wordsOf = text => ({ latin: (text.match(LATIN) || []).length, hebrew: (text.match(HEBREW) || []).length });

/* innerText is read only once the theme stylesheet is applied: before that, nothing is hidden yet */
async function settled(page) {
  await page.waitForFunction(() => Array.from(document.styleSheets).some(s => s.href && s.href.indexOf('/css/theme.css') >= 0), null, { timeout: 15000 });
}

async function readPage(page) {
  await settled(page);
  return page.evaluate(() => ({
    lang: document.documentElement.lang,
    bodyEn: document.body.classList.contains('lang-en'),
    bodyHe: document.body.classList.contains('lang-he'),
    text: document.body.innerText || '',
    title: document.title,
    langSwitch: !!document.querySelector('.lang-switch'),
    hreflang: document.querySelectorAll('link[hreflang]').length,
  }));
}

/* The two opening lines on a narrow phone, in both languages, on each homepage-shaped page: the right edge
   of the visible language's span in #l1 and #l2 must stay inside the screen. Measured after the opening
   has split the letters (what a phone with WebGL shows) or once it has fallen back to the static figures,
   in which case the lines are laid out (body.gl) for the measurement only. Layout, not visibility. */
async function heroWidths(browser, base, paths, quiet) {
  const fails = [];
  let widest = null;
  for (const p of paths) {
    for (const lang of ['en']) {  /* English only since 2026-11-29: the homepage and the buyer pages have no Hebrew address */
      const context = await browser.newContext({ viewport: NARROW });
      await context.route(ANALYTICS, quiet);
      const page = await context.newPage();
      const where = `hero width on ${p} (${lang === 'he' ? 'Hebrew' : 'English'}, ${NARROW.width}x${NARROW.height})`;
      try {
        const resp = await page.goto(base + p + (lang === 'he' ? 'he/' : ''), { waitUntil: 'load', timeout: 45000 });  /* the Hebrew twin (2026-11-28) */
        if (!resp || resp.status() !== 200) { fails.push(`${where}: HTTP ${resp ? resp.status() : 'no response'}`); continue; }
        await page.waitForFunction(() => document.querySelector('#l1 .ch, #l2 .ch') || document.body.classList.contains('static') || !document.getElementById('gl'), null, { timeout: 15000 }).catch(() => {});  /* no #gl: a page without the opening (the C1 business pages, 2026-12-09), its lines laid out at once */
        const lines = await page.evaluate(async (lang) => {
          const body = document.body;
          const shown = body.classList.contains('gl');
          if (!shown) { body.classList.add('gl'); }  /* the lines are displayed only in the WebGL opening (body.gl .line) */
          const spans = ['l1', 'l2'].map(id => [id, document.querySelector('#' + id + ' [data-l="' + lang + '"]')]);
          /* a face whose local() source this machine lacks (css/theme.css Frank Ruhl Fallback, Times New Roman, absent on
             Linux) rejects the load with a NetworkError; the line is measured in the fonts that did load */
          for (const [, s] of spans) { if (s) { await document.fonts.load(getComputedStyle(s).font, s.textContent).catch(() => null); } }
          await document.fonts.ready;
          const out = spans.map(([id, s]) => {
            if (!s) { return { id, missing: true }; }
            const r = s.getBoundingClientRect();
            return { id, text: s.textContent.trim(), left: r.left, right: r.right, width: r.width };
          });
          if (!shown) { body.classList.remove('gl'); }
          return out;
        }, lang);
        for (const l of lines) {
          if (l.missing) { fails.push(`${where}: #${l.id} has no ${lang} span`); continue; }
          if (!(l.width > 0)) { fails.push(`${where}: #${l.id} is not laid out (width ${l.width})`); continue; }
          if (!widest || l.right > widest.right) { widest = { p, lang, id: l.id, right: l.right }; }
          if (l.right > NARROW.width) {
            fails.push(`${where}: #${l.id} "${l.text}" ends at ${l.right.toFixed(1)}px, past the ${NARROW.width}px screen (${l.width.toFixed(1)}px wide from left ${l.left.toFixed(1)}px)`);
          }
        }
      } catch (e) {
        fails.push(`${where}: ${e.message.split('\n')[0]}`);
      } finally {
        await context.close();
      }
    }
  }
  return { fails, widest };
}

/* A buyer variant with its own rooms, on a desktop screen and on a portrait phone (each room drawn whole): the page
   requests the before and after image of every room it brings (only the preloaded first pair without WebGL) and
   each answers 200, it requests no homepage image of a slot it replaced, it logs no console error outside the
   blocked analytics, and the entrance plays to its end. */
const ROOM_VIEWS = [{ viewport: { width: 1280, height: 900 } }, { viewport: NARROW, isMobile: true, hasTouch: true }];

async function roomLoads(browser, base, quiet) {
  const fails = [];
  let checked = 0;
  const variants = variantRooms(), home = homeRooms(), img = n => '/images/home2/' + n;
  if (variants.length && !home.length) { return { fails: ['js/home-opening.js: no rooms read from PAIRS (did its format change?)'], checked }; }
  for (const v of variants) {
    for (const view of ROOM_VIEWS) {
      const context = await browser.newContext(view);
      await context.route(ANALYTICS, quiet);
      const page = await context.newPage();
      const seen = new Map(), errors = [];
      const rel = u => (u.startsWith(base) ? u.slice(base.length) : u).split('?')[0];
      page.on('response', r => seen.set(rel(r.url()), r.status()));
      page.on('requestfailed', r => { if (!ANALYTICS.test(r.url())) { seen.set(rel(r.url()), (r.failure() || {}).errorText || 'failed'); } });
      page.on('console', m => { if (m.type() === 'error' && !ANALYTICS.test(m.location().url || '')) { errors.push(m.text()); } });
      page.on('pageerror', e => errors.push(e.message));
      const where = `rooms on ${v.path} (${view.viewport.width}x${view.viewport.height})`;
      try {
        const resp = await page.goto(base + v.path, { waitUntil: 'load', timeout: 45000 });
        if (!resp || resp.status() !== 200) { fails.push(`${where}: HTTP ${resp ? resp.status() : 'no response'}`); continue; }
        /* on a screen that is not a phone in portrait the opening waits for the visitor's first move (Ron, 2026-11-29,
           "Start on first move"), so the check moves the pointer, as a visitor does */
        if (!view.hasTouch) { await page.mouse.move(Math.round(view.viewport.width / 3), Math.round(view.viewport.height / 3)); }
        const mode = await page.waitForFunction(() => { const d = window.__theodoraBrush; return d && d.mode !== 'boot' && d.mode; }, null, { timeout: 15000 })
          .then(h => h.jsonValue()).catch(() => null);
        if (!mode) { fails.push(`${where}: the opening never started (window.__theodoraBrush.mode stayed "boot")`); }
        const want = (mode === 'gl' ? v.rooms : v.rooms.slice(0, 1)).flatMap(r => [img(r.b), img(r.a)]);
        if (mode === 'gl') {
          await page.waitForFunction(() => window.__theodoraBrush.done, null, { timeout: 20000 })
            .catch(() => fails.push(`${where}: the entrance did not reach its end within 20 s`));
          /* the later rooms load only when they are needed (2026-11-28, speed, Track 3): the first scroll toward the
             chapters asks for them, as a visitor's does */
          await page.mouse.move(Math.round(view.viewport.width / 2), Math.round(view.viewport.height / 2));
          await page.evaluate(() => window.scrollTo(0, Math.round(window.innerHeight * 0.4)));
        }
        for (let t = 0; t < 60 && !want.every(u => seen.has(u)); t++) { await page.waitForTimeout(250); }
        for (const u of want) { if (seen.get(u) !== 200) { fails.push(`${where}: ${u} ${seen.has(u) ? 'answered ' + seen.get(u) : 'was never requested'}`); } }
        /* no homepage image of a replaced slot, and with rooms_rest "drop" none of a dropped slot either */
        home.forEach((pair, slot) => {
          if (slot >= v.rooms.length && !v.drop) { return; }
          pair.forEach(n => {
            if (seen.has(img(n))) { fails.push(`${where}: requested the homepage's ${img(n)}, but slot ${slot} is ${slot < v.rooms.length ? "the variant's own room" : 'dropped (rooms_rest "drop")'}`); }
          });
        });
        /* the static figures: one per room of the variant, plus the homepage's later ones only with rooms_rest "home" */
        if (mode === 'gl') {
          const pairs = await page.evaluate(() => window.__theodoraBrush.pairs);
          const wantPairs = v.drop ? v.rooms.length : Math.max(v.rooms.length, home.length);
          if (pairs !== wantPairs) { fails.push(`${where}: the opening runs ${pairs} rooms, expected ${wantPairs}`); }
        }
        const figs = await page.evaluate(() => document.querySelectorAll('figure.sfig').length);
        const wantFigs = v.drop ? v.rooms.length : Math.max(v.rooms.length, home.length);
        if (figs !== wantFigs) { fails.push(`${where}: ${figs} static figures, expected ${wantFigs}`); }
        errors.forEach(e => fails.push(`${where}: console error: ${e.split('\n')[0]}`));
        checked++;
      } catch (e) {
        fails.push(`${where}: ${e.message.split('\n')[0]}`);
      } finally {
        await context.close();
      }
    }
  }
  return { fails, checked, pages: variants.length };
}

async function main() {
  const opt = args();
  const { chromium } = loadPlaywright();
  let server = null, base = opt.base;
  let pages;
  if (!base) {
    ({ server, base } = await serve());
    pages = sitemapPaths();
  } else {
    base = base.replace(/\/$/, '');
    const sm = sitemapPaths();
    pages = opt.all ? sm : KEY_PAGES.filter(p => sm.includes(p));  /* the key pages this tree actually publishes */
    if (!opt.all) { const post = sm.find(p => p.startsWith('/radar/') && p !== '/radar/'); if (post) { pages.push(post); } }
  }
  pages = pages.concat(variantPaths().filter(p => !pages.includes(p)));  /* after the sitemap paths, in both modes, once each */
  const browser = await chromium.launch();
  const fails = [];
  let checked = 0, heChecked = 0;
  const quiet = r => r.abort();
  for (const p of pages) {
    for (const js of [true, false]) {
      const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, javaScriptEnabled: js });
      await context.route(ANALYTICS, quiet);
      const page = await context.newPage();
      const url = base + p;
      const mode = js ? '' : ' (no JS)';
      try {
        const resp = await page.goto(url, { waitUntil: 'load', timeout: 45000 });
        if (!resp || resp.status() !== 200) { fails.push(`${p}${mode}: HTTP ${resp ? resp.status() : 'no response'}`); continue; }
        const r = await readPage(page);
        const w = wordsOf(r.text);
        if (HE_ADDRESS.test(p)) {
          /* a Hebrew address (every page's twin since 2026-11-28) opens in Hebrew */
          const heShare = w.hebrew / Math.max(1, w.latin + w.hebrew);
          if (r.lang !== 'he') { fails.push(`${p}${mode}: documentElement.lang is "${r.lang}", expected "he"`); }
          if (!r.bodyHe || r.bodyEn) { fails.push(`${p}${mode}: body classes are not lang-he (en=${r.bodyEn}, he=${r.bodyHe})`); }
          if (heShare < MIN_HEBREW) { fails.push(`${p}${mode}: ${Math.round(heShare * 100)}% Hebrew words visible (${w.hebrew} Hebrew, ${w.latin} Latin)`); }
          if (js) { checked++; heChecked++; }
          continue;
        }
        const share = w.latin / Math.max(1, w.latin + w.hebrew);
        if (r.lang !== 'en') { fails.push(`${p}${mode}: documentElement.lang is "${r.lang}", expected "en"`); }
        if (!r.bodyEn || r.bodyHe) { fails.push(`${p}${mode}: body classes are not lang-en (en=${r.bodyEn}, he=${r.bodyHe})`); }
        if (share < MIN_LATIN) { fails.push(`${p}${mode}: ${Math.round(share * 100)}% Latin words visible (${w.latin} Latin, ${w.hebrew} Hebrew)`); }
        if (!p.startsWith('/radar/') && (r.langSwitch || r.hreflang)) { fails.push(`${p}${mode}: a language switch or an hreflang link outside /radar/ (English only, 2026-11-29)`); }
        if (js) { checked++; }
      } catch (e) {
        fails.push(`${p}${mode}: ${e.message.split('\n')[0]}`);
      } finally {
        await context.close();
      }
    }
  }

  /* the two addresses of a paired post (2026-11-18): the EN link on the Hebrew address lands on the main address in
     English, and the HE link on the main address lands on the Hebrew address in Hebrew, each with fresh storage */
  const heAddr = pages.find(p => HE_ADDRESS.test(p));
  if (heAddr) {
    const mainAddr = heAddr.replace(/he\/$/, '');
    for (const [from, pick, to, want] of [[heAddr, 'en', mainAddr, 'en'], [mainAddr, 'he', heAddr, 'he']]) {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
      await ctx.route(ANALYTICS, quiet);
      const pg = await ctx.newPage();
      try {
        await pg.goto(base + from, { waitUntil: 'load', timeout: 45000 });
        await Promise.all([pg.waitForURL(base + to, { timeout: 15000 }), pg.click(`.lang-switch a[data-lang="${pick}"]`, { timeout: 10000 })]);
        await pg.waitForLoadState('load');
        const r = await readPage(pg);
        if (r.lang !== want || (want === 'he' ? !r.bodyHe : !r.bodyEn)) { fails.push(`switch link on ${from}: landed on ${to} with lang="${r.lang}"`); }
      } catch (e) {
        fails.push(`switch link on ${from}: ${e.message.split('\n')[0]}`);
      } finally {
        await ctx.close();
      }
    }
  }

  /* a stored choice of the other language changes nothing (2026-11-28): every address is pinned to its own language,
     so a visitor who picked Hebrew elsewhere still reads an English address in English, and the reverse */
  const inner = pages.find(p => p !== '/' && !p.startsWith('/radar/') && !HE_ADDRESS.test(p)) || pages.find(p => p !== '/' && !HE_ADDRESS.test(p)) || '/';
  const hubs = (JSON.parse(fs.readFileSync(path.join(ROOT, 'content', 'radar.json'), 'utf8')).topics || []).filter(t => t.hub).map(t => '/radar/' + t.slug + '/');
  const post = pages.find(p => p.startsWith('/radar/') && p !== '/radar/' && !hubs.includes(p) && !HE_ADDRESS.test(p));  /* a post, not a topic hub */
  const sample = ['/', inner, '/guide/art-lighting/', variantPaths()[0], '/radar/', post].filter(Boolean).flatMap(p => [p, p + 'he/']).filter(p => pages.includes(p));
  for (const p of sample) {
    const own = HE_ADDRESS.test(p) ? 'he' : 'en';
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    await ctx.route(ANALYTICS, quiet);
    await ctx.addInitScript(l => { try { localStorage.setItem('radarLang', l); } catch (e) {} }, own === 'he' ? 'en' : 'he');
    const pg = await ctx.newPage();
    try {
      await pg.goto(base + p, { waitUntil: 'load', timeout: 45000 });
      const r = await readPage(pg);
      const w = wordsOf(r.text);
      const share = (own === 'he' ? w.hebrew : w.latin) / Math.max(1, w.latin + w.hebrew);
      if (r.lang !== own || (own === 'he' ? !r.bodyHe || r.bodyEn : !r.bodyEn || r.bodyHe) || share < (own === 'he' ? MIN_HEBREW : MIN_LATIN)) {
        fails.push(`${p} with the other language stored: lang="${r.lang}", ${w.latin} Latin, ${w.hebrew} Hebrew words (it must show its own language)`);
      }
      if (!p.startsWith('/radar/') && /[\u0590-\u05ff]/.test(r.text)) { fails.push(`${p} with Hebrew stored: a Hebrew letter on an English only page`); }
    } catch (e) {
      fails.push(`${p} with the other language stored: ${e.message.split('\n')[0]}`);
    } finally {
      await ctx.close();
    }
  }

  /* the switch, on one Art Radar post (no other page has one since 2026-11-29): pick HE, the Hebrew address opens in
     Hebrew, reload, still Hebrew */
  const switchPage = post || '/radar/';
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await context.route(ANALYTICS, quiet);
  const page = await context.newPage();
  try {
    await page.goto(base + switchPage, { waitUntil: 'load', timeout: 45000 });
    await Promise.all([page.waitForURL(base + switchPage + 'he/', { timeout: 15000 }), page.click('.lang-switch a[data-lang="he"]', { timeout: 10000 })]);
    await page.waitForLoadState('load');
    let r = await readPage(page);
    let w = wordsOf(r.text);
    if (r.lang !== 'he' || !r.bodyHe) { fails.push(`switch on ${switchPage}: after clicking HE lang="${r.lang}", body.lang-he=${r.bodyHe}`); }
    if (w.hebrew <= w.latin) { fails.push(`switch on ${switchPage}: Hebrew not showing after the click (${w.hebrew} Hebrew, ${w.latin} Latin)`); }
    await page.reload({ waitUntil: 'load', timeout: 45000 });
    r = await readPage(page);
    w = wordsOf(r.text);
    if (r.lang !== 'he' || !r.bodyHe || w.hebrew <= w.latin) { fails.push(`switch on ${switchPage}: the choice did not survive a reload (lang="${r.lang}", ${w.hebrew} Hebrew, ${w.latin} Latin)`); }
  } catch (e) {
    fails.push(`switch on ${switchPage}: ${e.message.split('\n')[0]}`);
  } finally {
    await context.close();
  }

  /* the opening lines on a narrow phone: the homepage and every buyer variant, in English */
  const heroPages = ['/'].concat(variantPaths());
  const hero = await heroWidths(browser, base, heroPages, quiet);
  fails.push(...hero.fails);

  /* the buyer variants' own rooms in the opening */
  const rooms = await roomLoads(browser, base, quiet);
  fails.push(...rooms.fails);

  await browser.close();
  if (server) { server.close(); }
  if (fails.length) {
    console.log(fails.join('\n'));
    console.log(`\ncheck_render: ${fails.length} failure(s) over ${checked} page(s) at ${base}`);
    process.exit(1);
  }
  const w = hero.widest;
  console.log(`check_render: OK, ${checked - heChecked} page(s) open in English and ${heChecked} Hebrew address(es) in Hebrew, with and without JavaScript; ${heAddr ? 'the switch links cross between the two addresses' : 'no Hebrew address in this tree'}; English pages (>= ${MIN_LATIN * 100}% Latin, lang="en") at ${base}; a stored choice of the other language changes nothing on ${sample.length} sampled address(es); the switch goes to the Hebrew address and it stays Hebrew on reload (${switchPage}); no switch or hreflang outside /radar/; `
    + `the opening lines fit a ${NARROW.width}px screen on ${heroPages.length} page(s) in English (widest: ${w ? `${w.right.toFixed(1)}px, #${w.id} on ${w.p} in ${w.lang === 'he' ? 'Hebrew' : 'English'}` : 'none measured'}); `
    + (rooms.pages ? `${rooms.pages} variant(s) load their own opening rooms, desktop and phone, with no console error` : 'no variant brings its own opening rooms'));
}

main().catch(e => { console.error(e); process.exit(1); });
