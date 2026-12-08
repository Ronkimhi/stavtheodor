/* The phone opening, v2 (2026-11-26, the phone default): "the room is already there, the brush paints the art".
   Runs only where the inline boot in templates/home.html (region phone_open) set html.open2 and
   window.THEODORA_PHONE: its phone test PHONE_MQ (a coarse pointer, a portrait screen as FIT_BELOW in
   js/home-opening.js, at most 820 px wide), unless ?open=1 asks for the old opening.

   The before photo and line 1 are real HTML in #ph-stage, painted without any script. This file waits for
   three things: the after photo decoded, its own WebGL ready, and line 1 readable for READ_MS. Then it plays
   the segment of the desktop entrance from 3.00 to 5.86 (js/home-opening.js startEntrance): line 1 fades, the
   wall stroke and the bloom paint the after photo onto the wall with the same brush, seeds and easing, line 2
   comes in, the nav appears and the page is free. The canvas sits over the before <img> with a transparent
   ground and draws only after pixels, alpha = coverage, so every before pixel on screen is the real photo.
   When the wet band has dried the canvas hands over to the real after <img>, at full device resolution.
   The house brush (layer A, the five passes) does not run here.

   Once both photos of the first room are in, the next room's two photos load one after the other (as loadNext
   in js/home-opening.js). Every photo this file loads is handed to js/home-opening.js in THEODORA_PHONE.wait
   (name -> a promise of a decoded image, or null if it failed), so the full opening never fetches them again.
   Afterwards js/home-opening.js starts on idle (THEODORA_PHONE.boot, set by its first lines) in its
   finished state (THEODORA_PHONE.skip), loads the later rooms, and sets the stage's opacity from its own scroll
   progress: the sharp photo stays on top of its canvas until the hero's cross-fade to the next room begins.

   Failure paths. No WebGL, reduced motion or an error: a plain 0.6 s cross-fade. The after photo fails, or is
   not in WATCHDOG ms after this file runs: the before photo stays, with no caption, line 1 fades and the page is
   handed over with THEODORA_PHONE.noAfter (js/home-opening.js then keeps the before room too). Escape, a tap or a
   scroll at any moment jumps to the end state; nothing holds the page still (2026-11-28, speed, Track 3: Ron's
   ruling that a tap or a scroll ends the opening, ron-decisions 12 and 15).

   Every screen (2026-11-28): since the first paint is this stage's before photo on every screen with the WebGL opening,
   this file runs on landscape screens too, where the room fills the window (css/theme.css) and the canvas covers it,
   so the shader's cover fit is the photo's crop. P.hi: the 2400 px files, as js/home-opening.js draws them there.
   The next room is no longer loaded here: js/home-opening.js loads it once the page is idle after the opening.

   A scroll on every screen but a phone in portrait (2026-12-07, MOVE: P.src, the screens that start this file at the
   visitor's first move): a first move that is a scroll used to jump to the end state in one frame (the art popped in).
   There the scroll is the visitor's start, so it never ends the opening: the stroke starts as soon as the after photo is
   decoded and its WebGL is ready (no READ_MS wait once the page has scrolled), plays at the desktop entrance's own speed
   (js/home-opening.js, SLOW 1.3; with html.hl-top, from the scroll on, 1.3 times that, SCROLL_BOOST in play()), and
   line 2 and its scrim follow the scroll (holdK) while it plays. Only a page scrolled
   past FAR of the window height (the first room is gone from the hero there) gets the end state, as a 0.45 s cross-fade.
   A phone in portrait keeps the rule above: a tap or a scroll ends the opening at once. */
(function () {
  var P = window.THEODORA_PHONE;
  if (!P || P.started) { return; }
  P.started = true;
  P.wait = P.wait || {};
  var READ_MS = 900;       /* line 1 is readable at least this long before the stroke starts */
  var MOVE = !!P.src;      /* every screen but a phone in portrait: started at the first move, a scroll plays the stroke */
  var RATE = MOVE ? 1 / 1.3 : 1.1; /* the phone plays the segment at 1.1x the unslowed timeline (2.53 s to unlock); MOVE at the desktop's 1/1.3 */
  var FAR = 0.6;           /* MOVE: scrolled past this share of the window height, the end state (a 0.45 s cross-fade) */
  var WATCHDOG = 8000;     /* as in js/home-opening.js: an after photo not in by then counts as failed */
  var L2_FADE = 0.12;      /* line 2 and its scrim leave over the first 12% of the window height of scroll (holdK) */
  /* the page's own rooms (wave 3): P.room is the slot 0 room js/home-opening.js will draw (the homepage's p3, or a buyer
     page's own first room: its files, w, h, rect, fx, fy, from, seed and caption key), P.next its slot 1 (null for a page
     with one room). build-home.py renders both from the same rooms as window.THEODORA_ROOMS and checks the built page. */
  var ROOM = P.room, NX = P.next;
  if (!ROOM || !ROOM.b || !ROOM.a || !ROOM.rect) { if (P.fail) { P.fail(); } return; }
  var SEED = ROOM.seed;    /* PAIRS[0].seed */
  var LAND = ROOM;         /* PAIRS[0].land: w, h, rect, fx, fy, from */
  var hiName = function (n) { return n.replace(/\.webp$/, '-2400.webp'); };
  /* PAIRS[0]: the files js/home-opening.js will ask for (the 2400 px twins where it takes them, P.hi) */
  var FIRST = P.hi ? [hiName(ROOM.b), hiName(ROOM.a)] : [ROOM.b, ROOM.a];
  var R = document.documentElement, dbg = P.dbg = { state: 'boot' };
  var clamp = function (x, a, b) { return Math.min(b, Math.max(a, x)); };
  var now = function () { return performance.now(); };

  function whenParsed(fn) { if (document.getElementById('page') || document.readyState !== 'loading') { fn(); } else { setTimeout(function () { whenParsed(fn); }, 25); } }
  whenParsed(function () { try { init(); } catch (e) { dbg.err = String(e); if (P.fail) { P.fail(); } } });

  function init() {
    var body = document.body, $ = function (s) { return document.querySelector(s); };
    var stage = $('#ph-stage'), room = stage && stage.querySelector('.ph-room');
    var imgB = room && room.querySelector('.ph-b'), imgA = room && room.querySelector('.ph-a'), scrimEl = stage && stage.querySelector('.ph-scrim');
    var line1 = $('#l1'), line2 = $('#l2'), cap = $('#cap'), cue = $('.cue');
    if (!stage || !imgA || !imgB || !line1 || !line2) { if (P.fail) { P.fail(); } return; }
    var glMode = body.classList.contains('gl');
    var reduce = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
    var state = 'wait', booted = false, afterOk = false, afterDone = false, beforeOk = false;
    dbg.state = state;
    function ok(im) { return !!(im && im.complete && im.naturalWidth); }
    /* the after photo is known to be missing: it failed, or the watchdog gave up on it */
    function noArt() { return afterDone && !afterOk; }

    /* ---- line 1 and the Write link sit under the room's measured bottom (css/theme.css, --ph-rb) ---- */
    function pin() {
      if ((window.pageYOffset || 0) > 1 || getComputedStyle(stage).position !== 'fixed') { return; }
      var rb = room.getBoundingClientRect().bottom;
      if (rb > 0) { R.style.setProperty('--ph-rb', rb.toFixed(2) + 'px'); R.classList.add('ph-rb'); dbg.rb = rb; }
    }
    pin();
    window.addEventListener('load', pin);

    /* ---- the end of the opening, whichever way it comes ---- */
    /* line 2 stays (Ron, 2026-11-29: "I want it to just stay there, and then, with a scroll, it's disappearing"): it and
       its scrim are held at the top and leave with the scroll (holdK, holdScroll), on every screen this file runs on.
       A jump before or during its letters shows the whole line. Never over a room whose after photo is missing: a jump
       before the after photo is in takes line 2 and the scrim down, and they come back with the photo (whenLoaded), so a
       photo that then fails leaves them down. */
    function showEnd(d, missing) {
      var inNow = ok(imgA), d2 = inNow ? Math.min(d, 0.35) : 0.35;
      /* MOVE's cross-fade (FAR) starts on a painted frame: the scripts this scroll added may hold the main thread first */
      /* MOVE: the before <img> takes the after photo (P.shown) only once the fade is over: there the <source> media does
         not match, so its src is what is on screen, and setting it at the start of the fade showed the art at once */
      var shown = function () { if (P.shown && !P.noAfter) { P.shown(); } };
      var art = function () { if (!P.noAfter) { fade(imgA, 1, d); capOn(); if (MOVE && d) { setTimeout(shown, d * 1000 + 50); } else { shown(); } } };
      if (!missing) { whenLoaded(imgA, MOVE && dbg.far ? function () { requestAnimationFrame(function () { requestAnimationFrame(art); }); } : art); }
      fade(line1, 0, Math.min(d, 0.35));
      if (missing || !inNow) { fade(line2, 0, Math.min(d, 0.35)); scrim(0); }
      if (!missing) {
        whenLoaded(imgA, function () {
          if (P.noAfter) { return; }
          Array.prototype.forEach.call(line2.querySelectorAll('.ch'), function (c) { c.style.opacity = 1; c.style.transform = 'none'; });
          var k = holdK(); P.l2 = dbg.l2 = true;
          fade(line2, k, d2); scrim(k, d2);
          holdScroll();
        });
      }
      if (cue) { fade(cue, 1, 0.5); }
    }
    /* 1 at the top, 0 once the page has scrolled L2_FADE of the window height (smoothstep), read from the scroll itself,
       never from the opening's smoothed progress, so the line never rides up over the rooms; the cross-fade to the next
       room starts at 20% of the window height (js/home-opening.js applyScroll), so line 2 is gone well before it.
       With html.hl-top (2026-12-08, the headline upper left, pinned over the fixed room by html.hl-pin) the line stays in
       full for as long as the first room is the picture and leaves with it: 1 to HL_HOLD of the window height, 0 at
       HL_GONE, as the cross-fade to the next room runs from 20% to 50%; the Write link script in templates/home.html
       takes the link down on the same curve. */
    var HL_HOLD = 0.20, HL_GONE = 0.45;
    function hlTop() { return R.classList.contains('hl-top'); }
    function holdK() {
      var h = window.innerHeight || 800, y = window.pageYOffset || 0;
      var t = hlTop() ? clamp((y / h - HL_HOLD) / (HL_GONE - HL_HOLD), 0, 1) : clamp(y / Math.max(1, L2_FADE * h), 0, 1);
      return 1 - t * t * (3 - 2 * t);
    }
    var holding = false, holdRaf = 0;
    function holdScroll() {
      if (holding) { return; } holding = true;
      var apply = function () { holdRaf = 0; var k = holdK(); line2.style.transition = 'none'; line2.style.opacity = k.toFixed(3); scrim(k); };
      window.addEventListener('scroll', function () { if (!holdRaf) { holdRaf = requestAnimationFrame(apply); } }, { passive: true });
      /* a resize that turns hl-top on or off changes the curve: on a page with it, follow */
      if (P.hl) { window.addEventListener('resize', function () { if (!holdRaf) { holdRaf = requestAnimationFrame(apply); } }); }
    }
    /* a jump before the after photo has arrived: it fades in (with its caption) when it lands, never pops */
    function whenLoaded(im, fn) { if (ok(im)) { fn(); } else { im.addEventListener('load', fn, { once: true }); } }
    function fade(el, op, d) {
      if (!el) { return; }
      el.style.transition = d ? 'opacity ' + d + 's ease' : 'none';
      el.style.opacity = op;
    }
    /* the caption names the art: only ever with the after photo on screen */
    function capOn() { if (!cap || !ok(imgA) || P.noAfter) { return; } cap.setAttribute('data-show', ROOM.cap || 'p3'); fade(cap, 1, 0.2); }
    function scrim(v, d) { if (scrimEl) { scrimEl.style.transition = d ? 'opacity ' + d + 's ease' : 'none'; scrimEl.style.opacity = v; } }
    function finish(d, quick, missing) {
      if (state === 'end') { return; }
      state = dbg.state = 'end'; P.done = true; dbg.end = now();
      if (missing) { P.noAfter = dbg.noAfter = true; }
      clearTimeout(watchdog);
      stopTimeline();
      /* MOVE's cross-fade cut into a running stroke: the canvas holds its last frame until the after photo is up */
      if (MOVE && dbg.far && gl) { if (raf) { cancelAnimationFrame(raf); raf = 0; } setTimeout(dropGl, d * 1000 + 100); } else { dropGl(); }
      showEnd(d, missing);
      /* hand the opacities back to js/home-opening.js (GSAP) without a CSS transition in the way */
      setTimeout(function () { [cap, cue, line1, line2].forEach(function (el) { if (el) { el.style.transition = ''; } }); }, 700);
      /* MOVE's cross-fade: js/home-opening.js boots once it is over, so its set-up never eats the fade */
      if (MOVE && dbg.far) { setTimeout(function () { release(true); }, d * 1000 + 100); } else { release(!!quick); }
    }
    /* hand js/home-opening.js the page: it boots already finished. On idle after a played entrance, at once after a jump. */
    function release(quick) {
      if (booted) { return; } booted = true;
      P.hold = false; P.skip = true;
      /* the full opening's scripts are added only now (the loader in templates/home.html), so they never run during the stroke */
      if (P.more) { P.more(); }
      var settleT = 0;
      var go = function () {
        window.removeEventListener('scroll', go); window.removeEventListener('scroll', settle); clearTimeout(settleT);
        if (dbg.boot) { return; } dbg.boot = now(); if (P.boot) { var b = P.boot; P.boot = null; b(); }
      };
      var settle = function () { clearTimeout(settleT); settleT = setTimeout(go, 250); };
      /* opened at an anchor (/#faq): the browser may still be scrolling there, smoothly, and the full opening's
         ScrollTrigger set-up would stop that scroll short; it boots once the page has been still for 250 ms */
      var id = location.hash.length > 1 ? location.hash.slice(1) : '';
      if (quick && id && document.getElementById(id)) { dbg.settle = true; window.addEventListener('scroll', settle, { passive: true }); settle(); setTimeout(go, 3000); return; }
      if (quick || !window.requestIdleCallback) { setTimeout(go, quick ? 0 : 200); } else { requestIdleCallback(go, { timeout: 1200 }); }
      /* a visitor who scrolls before that moment gets the full opening at once, so the rooms follow the scroll */
      window.addEventListener('scroll', go, { passive: true });
    }

    /* ---- nothing holds the page (2026-11-28): Escape, a tap or a scroll ends the opening at once ---- */
    window.addEventListener('keydown', function (e) { if (e.key === 'Escape' && state !== 'end') { finish(0.3, true, noArt()); } });
    /* a phone visitor who scrolls, before or during the stroke, gets the end state at once. MOVE (2026-12-07): a scroll
       starts the stroke without the READ_MS wait and never cuts it; only a scroll past FAR ends it, as a cross-fade */
    var readNow = null;
    function far() { return (window.pageYOffset || 0) > FAR * (window.innerHeight || 800); }
    window.addEventListener('scroll', function () {
      if (state === 'end' || (window.pageYOffset || 0) <= 2) { return; }
      if (!MOVE) { dbg.jumped = true; finish(0.3, true, noArt()); return; }
      if (far()) { dbg.far = true; finish(0.45, true, noArt()); return; }
      dbg.scrolled = true; if (readNow) { readNow(); }
    }, { passive: true });
    window.addEventListener('pointerdown', function () { if (state !== 'end') { dbg.tapped = true; finish(0.3, true, noArt()); } }, { passive: true });
    /* a turn between portrait and landscape mid-opening: the end state (the stage's box changes shape) */
    var port = function () { return !!(window.matchMedia && matchMedia('(max-aspect-ratio: 9/10)').matches); }, port0 = port();
    window.addEventListener('resize', function () {
      pin();
      if (state !== 'end' && port() !== port0) { dbg.rotated = true; finish(0, true, noArt()); }
    });
    var watchdog = 0;
    if ((window.pageYOffset || 0) > 2) {
      if (!MOVE) { dbg.jumped = true; finish(0, true, false); }
      else if (far()) { dbg.far = true; finish(0.45, true, false); } else { dbg.scrolled = true; }
    }

    /* ---- no WebGL in this layout, reduced motion: the plain cross-fade ---- */
    var gl = null, canvas = null, L = {}, tex = null, U = { bh: 0, bw: 1, bloom: 0 }, raf = 0, t0gl = now(), V = derive(LAND);
    if (state === 'wait' && glMode && !reduce) { try { gl = setupGl(); } catch (e) { gl = null; dbg.err = String(e).slice(0, 300); } }
    function crossfade() { if (state !== 'wait') { return; } finish(0.6); }

    /* ---- the gate: after photo decoded, WebGL ready, line 1 read ---- */
    /* the after photo is requested only once the before photo is in (the inline script after #ph-stage, P.after):
       nothing about it is read before then (an <img> with no source yet decodes to an error at once) */
    var asked = new Promise(function (res) { if (P.aWhy || !P.after) { res(); } else { (P.aGo = P.aGo || []).push(res); } });
    var decoded = asked.then(function () {
      return new Promise(function (res, rej) {
        if (ok(imgA)) { res(); return; }
        if (imgA.complete && imgA.currentSrc) { rej(new Error('after photo')); return; }
        imgA.addEventListener('load', function () { res(); }, { once: true });
        imgA.addEventListener('error', function () { rej(new Error('after photo')); }, { once: true });
      });
    }).then(function () { return imgA.decode ? imgA.decode() : null; })
      .catch(function () { return ok(imgA) ? null : Promise.reject(new Error('after photo')); })
      .then(function () { afterOk = dbg.after = afterDone = true; dbg.afterAt = now(); return imgA; },
            function (e) { afterDone = true; throw e; });
    /* the before photo and line 1 are both on screen for READ_MS: counted from the later of the first contentful
       paint (line 1) and the before photo's first frame, so a slow photo still gets its moment before the brush */
    var beforeShown = (imgB.decode ? imgB.decode() : Promise.resolve()).then(function () { beforeOk = true; }, function () { beforeOk = ok(imgB); })
      .then(function () { dbg.beforeOk = beforeOk; return beforeOk ? imgB : null; });
    /* js/home-opening.js gets its own decoded copies, from the memory cache (no new request): the stage's <img> elements
       follow their <source> media, so a turn to landscape empties them, and a texture must never be read from one */
    function copy(im) {
      if (!im) { return null; }
      return new Promise(function (res) {
        var c = new Image(), done = function () { res(c.naturalWidth ? c : null); };
        c.onload = function () { if (c.decode) { c.decode().then(done, done); } else { done(); } }; c.onerror = function () { res(null); };
        c.src = im.currentSrc || im.src;
      });
    }
    P.wait[FIRST[0]] = beforeShown.then(copy);
    P.wait[FIRST[1]] = decoded.then(copy, function () { return null; });
    var read = beforeShown.then(function () { return new Promise(function (res) {
      if (MOVE) { readNow = res; if (dbg.scrolled) { res(); return; } }
      requestAnimationFrame(function () { requestAnimationFrame(function () {
        var fcp = (performance.getEntriesByName && performance.getEntriesByName('first-contentful-paint')[0]) || null;
        var t1 = Math.max(fcp ? fcp.startTime : 0, dbg.before = now());
        dbg.fcp = fcp ? fcp.startTime : null; setTimeout(res, Math.max(0, READ_MS - (now() - t1)));
      }); });
    }); });
    if (state !== 'wait') { return; }
    /* the watchdog: the after photo not in by now counts as failed (the before room stays, no caption); the after photo
       in but not the before photo: the plain cross-fade to the after photo */
    watchdog = setTimeout(function () {
      if (state !== 'wait') { return; }
      dbg.watchdog = afterOk ? 'before' : 'after';
      if (afterOk) { crossfade(); } else { afterDone = true; finish(0.3, true, true); }
    }, WATCHDOG);
    Promise.all([decoded, read]).then(function () {
      if (state !== 'wait') { return; }
      if (!gl || !beforeOk) { crossfade(); return; }
      try { uploadAfter(); play(); } catch (e) { dbg.err = String(e); dropGl(); crossfade(); }
    }, function () { dbg.err = 'after photo'; if (state === 'wait') { finish(0.3, false, true); } });

    /* ---- WebGL: the wall stroke and the bloom, after pixels only ---- */
    function derive(v) { /* deriveStroke in js/home-opening.js, verbatim in effect */
      var r = v.rect, h = r[3] - r[1], cy = (r[1] + r[3]) / 2, rad = Math.min(0.62 * h, 0.32);
      var x0 = v.from === 'left' ? r[0] - 0.5 * rad : r[2] + 0.5 * rad;
      var x1 = v.from === 'left' ? r[2] + 0.6 * rad : r[0] - 0.6 * rad;
      var o = { b0: [x0, cy + 0.015 * h], b1: [x1, cy - 0.015 * h], rad: rad, bo: [(r[0] + r[2]) / 2, cy], aspect: v.w / v.h, fx: v.fx, fy: v.fy };
      var dx = o.b1[0] - o.b0[0], dy = o.b1[1] - o.b0[1]; o.len = Math.hypot(dx, dy); o.dir = [dx / o.len, dy / o.len];
      return o;
    }
    function setupGl() {
      canvas = document.createElement('canvas');
      canvas.className = 'ph-gl';
      var opts = { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: false };
      var g = canvas.getContext('webgl', opts) || canvas.getContext('experimental-webgl', opts);
      if (!g) { return null; }
      var VS = 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }';
      /* hash, noise, fbm3, coverUV and paintSeg are copied unchanged from the FS in js/home-opening.js */
      var FS = [
        '#ifdef GL_FRAGMENT_PRECISION_HIGH', 'precision highp float;', '#else', 'precision mediump float;', '#endif',
        'uniform vec2 uRes; uniform float uTime; uniform sampler2D tAfter; uniform vec2 uFocal; uniform float uImgAspect;',
        'uniform vec2 uB0; uniform vec2 uBD; uniform float uBL; uniform float uBH; uniform float uBW; uniform float uBRad; uniform float uBSeed;',
        'uniform vec2 uBloomO; uniform float uBloomR; uniform vec2 uBloomBias; uniform float uBloomSeed;',
        'float hash(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }',
        'float noise(vec2 p){ vec2 i = floor(p); vec2 f = fract(p); f = f*f*(3.0-2.0*f);',
        '  return mix(mix(hash(i), hash(i+vec2(1.0,0.0)), f.x), mix(hash(i+vec2(0.0,1.0)), hash(i+vec2(1.0,1.0)), f.x), f.y); }',
        'float fbm3(vec2 p){ float v = 0.0; float a = 0.5; for (int i = 0; i < 3; i++){ v += a*noise(p); p = p*2.03 + vec2(17.1, 9.3); a *= 0.5; } return v; }',
        'vec2 coverUV(vec2 td, float aspect, float ia, vec2 f){',
        '  if (aspect > ia){ float vr = ia/aspect; float v0 = clamp(f.y - 0.5*vr, 0.0, 1.0 - vr); return vec2(td.x, v0 + td.y*vr); }',
        '  float ur = aspect/ia; float u0 = clamp(f.x - 0.5*ur, 0.0, 1.0 - ur); return vec2(u0 + td.x*ur, td.y); }',
        'float paintSeg(vec2 p, vec2 a, vec2 dir, float len, float head, float wf, float rad, float seed, float ragged, float style, inout float wet, inout float wetU, inout float wetB){',
        '  if (head <= 0.0) return 0.0;',
        '  float t = dot(p - a, dir); float hd = min(head, len); float u = clamp(t, 0.0, hd);',
        '  float d = length(p - (a + dir*u));',
        '  if (d > rad*1.35) return 0.0;',
        '  float v = dot(p - a, vec2(-dir.y, dir.x));',
        '  float bristle = noise(vec2(v*90.0 + seed, u*3.0))*0.35;',
        '  float m = 0.0; float edge = rad;',
        '  if (style < 0.5){',
        '    edge = rad*(0.80 + bristle*0.6 + ragged*0.5 + (noise(vec2(u*36.0 + seed, v*5.0)) - 0.5)*0.05);',
        '    m = 1.0 - smoothstep(edge - 0.004, edge + 0.004, d);',
        '    float lead = (noise(vec2(v*120.0 + seed, 5.0)) - 0.5)*0.16 + (noise(vec2(v*420.0 + seed, 9.0)) - 0.5)*0.06;',
        '    float front = hd + lead*rad;',
        '    m *= 1.0 - smoothstep(front - 0.012, front + 0.008, t);',
        '    float streaks = smoothstep(0.30, 0.62, noise(vec2(v*140.0 + seed, u*2.0)));',
        '    m *= mix(1.0, streaks, 0.85*smoothstep(front - 0.22*rad, front - 0.02*rad, t));',
        '    float lines = smoothstep(0.35, 0.60, noise(vec2(v*160.0 + seed, u*1.6)));',
        '    m *= mix(1.0, lines, 0.8*smoothstep(edge - 0.16*rad, edge - 0.02*rad, d));',
        '  } else {',
        '    edge = rad*(0.72 + bristle + ragged + (noise(vec2(u*48.0 + seed, v*6.0)) - 0.5)*0.07);',
        '    m = 1.0 - smoothstep(edge - 0.0035, edge + 0.0035, d);',
        '    float lead = (noise(vec2(v*70.0 + seed, 3.0)) - 0.5)*0.6 + (noise(vec2(v*230.0 + seed, 7.0)) - 0.5)*0.25;',
        '    float front = hd + lead*rad;',
        '    m *= 1.0 - smoothstep(front - 0.02 - ragged*0.2, front + 0.012, t);',
        '  }',
        '  float w = m * (1.0 - smoothstep(0.0, 0.10, hd - u)) * wf;',
        '  if (w > wet){ wet = w; wetU = u; wetB = bristle; }',
        '  return m; }',
        /* the main of js/home-opening.js without layer A, the scrim (CSS, .ph-scrim), the cross-fade and the fade:
           the room fills this canvas, so td runs 0..1 across it; the output is the after photo, premultiplied, at
           alpha = coverage, with the wet band on it exactly as there */
        'void main(){',
        '  vec2 fragN = gl_FragCoord.xy / uRes; vec2 td = vec2(fragN.x, 1.0 - fragN.y);',
        '  vec2 uv = coverUV(td, uRes.x / uRes.y, uImgAspect, uFocal);',
        '  float wet = 0.0; float wetU = 0.0; float wetB = 0.17;',
        '  float ragB = fbm3(uv*14.0 + uBSeed)*0.18;',
        '  float maskB = paintSeg(uv, uB0, uBD, uBL, uBH, uBW, uBRad, uBSeed, ragB, 1.0, wet, wetU, wetB);',
        '  float bloom = 0.0;',
        '  if (uBloomR > 0.0){ vec2 dv = uv - uBloomO; float d = length(dv*vec2(1.0, 0.6)) + max(0.0, dot(dv, uBloomBias));',
        '    d += (fbm3(uv*6.0 + uBloomSeed) - 0.44)*0.25; bloom = 1.0 - smoothstep(uBloomR - 0.02, uBloomR + 0.02, d); }',
        '  float a = max(maskB, bloom);',
        '  if (a <= 0.0){ gl_FragColor = vec4(0.0); return; }',
        '  vec3 col = texture2D(tAfter, uv).rgb;',
        '  wet *= (0.85 + 0.15*noise(vec2(wetU*40.0, uTime*0.4)));',
        '  col += wet*0.08*vec3(1.0, 0.97, 0.92);',
        '  col *= 1.0 + (wetB - 0.17)*0.16*wet;',
        '  gl_FragColor = vec4(clamp(col, 0.0, 1.0)*a, a); }'
      ].join('\n');
      var sh = function (type, src) { var s = g.createShader(type); g.shaderSource(s, src); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) { throw new Error(g.getShaderInfoLog(s)); } return s; };
      var prog = g.createProgram(); g.attachShader(prog, sh(g.VERTEX_SHADER, VS)); g.attachShader(prog, sh(g.FRAGMENT_SHADER, FS)); g.linkProgram(prog);
      if (!g.getProgramParameter(prog, g.LINK_STATUS)) { throw new Error(g.getProgramInfoLog(prog)); }
      g.useProgram(prog);
      var buf = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, buf);
      g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
      var pl = g.getAttribLocation(prog, 'p'); g.enableVertexAttribArray(pl); g.vertexAttribPointer(pl, 2, g.FLOAT, false, 0, 0);
      ['uRes', 'uTime', 'tAfter', 'uFocal', 'uImgAspect', 'uB0', 'uBD', 'uBL', 'uBH', 'uBW', 'uBRad', 'uBSeed', 'uBloomO', 'uBloomR', 'uBloomBias', 'uBloomSeed'].forEach(function (n) { L[n] = g.getUniformLocation(prog, n); });
      g.uniform1i(L.tAfter, 0);
      canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); if (state === 'run' && gl) { dbg.err = 'context lost'; dropGl(); finish(0.6); } });
      room.appendChild(canvas);
      return g;
    }
    function sizeCanvas() {
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var w = Math.max(1, Math.round(room.clientWidth * dpr)), h = Math.max(1, Math.round(room.clientHeight * dpr));
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    }
    function uploadAfter() {
      tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, imgA); /* the full 1800 px photo, no downscale */
      sizeCanvas();
    }
    function draw() {
      sizeCanvas();
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      if (U.bh <= 0 && U.bloom <= 0) { return; }
      gl.uniform2f(L.uRes, canvas.width, canvas.height); gl.uniform1f(L.uTime, (now() - t0gl) / 1000);
      gl.uniform2f(L.uFocal, V.fx, V.fy); gl.uniform1f(L.uImgAspect, V.aspect);
      gl.uniform2f(L.uB0, V.b0[0], V.b0[1]); gl.uniform2f(L.uBD, V.dir[0], V.dir[1]); gl.uniform1f(L.uBL, V.len);
      gl.uniform1f(L.uBH, U.bh * V.len); gl.uniform1f(L.uBW, U.bw); gl.uniform1f(L.uBRad, V.rad); gl.uniform1f(L.uBSeed, SEED);
      gl.uniform2f(L.uBloomO, V.bo[0], V.bo[1]); gl.uniform1f(L.uBloomR, U.bloom); gl.uniform2f(L.uBloomBias, 0, 0); gl.uniform1f(L.uBloomSeed, SEED * 1.7);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    function dropGl() {
      if (raf) { cancelAnimationFrame(raf); raf = 0; }
      if (!gl) { return; }
      var g = gl; gl = null;
      setTimeout(function () { try { var x = g.getExtension('WEBGL_lose_context'); if (x) { x.loseContext(); } } catch (e) {} if (canvas && canvas.parentNode) { canvas.parentNode.removeChild(canvas); } }, 400);
      if (canvas) { canvas.style.transition = 'opacity .3s ease'; canvas.style.opacity = 0; }
    }

    /* ---- the timeline: the desktop's 3.00 to 5.86, in its own units (t - 3.00), at RATE ---- */
    var E = { /* GSAP's power eases: power2 is cubic, power3 quartic */
      p2in: function (t) { return t * t * t; },
      p2out: function (t) { return 1 - Math.pow(1 - t, 3); },
      p2io: function (t) { return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; },
      p3io: function (t) { return t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2; }
    };
    var steps = [], tStart = 0;
    function tw(at, dur, ease, from, to, set) { steps.push({ at: at, d: dur, e: ease, a: from, b: to, set: set, done: false }); }
    function call(at, fn) { steps.push({ at: at, fn: fn, done: false }); }
    function stopTimeline() { (steps || []).forEach(function (s) { s.done = true; }); }
    function styleOp(el) { return function (v) { el.style.transition = 'none'; el.style.opacity = v; }; }
    function split(el) { /* letters of both languages, as SplitText does for the active one on the desktop */
      var out = [];
      Array.prototype.forEach.call(el.querySelectorAll('[data-l]'), function (span) {
        var txt = span.textContent; span.textContent = '';
        for (var i = 0; i < txt.length; i++) {
          var c = txt.charAt(i);
          if (c === ' ') { span.appendChild(document.createTextNode(' ')); continue; }
          var ch = document.createElement('span'); ch.className = 'ch'; ch.textContent = c;
          ch.style.opacity = 0; ch.style.transform = 'translateY(10px)';
          span.appendChild(ch); out.push({ el: ch, lang: span.getAttribute('data-l'), i: 0 });
        }
      });
      var n = { en: 0, he: 0 }; out.forEach(function (o) { o.i = n[o.lang] = (n[o.lang] || 0) + 1; o.i -= 1; });
      return out;
    }
    function play() {
      state = dbg.state = 'run';
      var chars = split(line2);
      /* MOVE: line 2 and the scrim's return are held to the scroll (holdK) on every frame, as after the end (holdScroll) */
      var scrimV = null, held = function () { var k = holdK(); line2.style.transition = 'none'; line2.style.opacity = k.toFixed(3); if (scrimV !== null) { scrim(scrimV * k); } };
      if (MOVE) { held(); } else { line2.style.opacity = 1; }
      tw(0.00, 0.35, E.p2in, 1, 0, styleOp(line1));
      tw(0.00, 0.35, E.p2in, 1, 0, function (v) { scrim(v); });
      call(0.30, capOn);
      tw(0.30, 1.10, E.p3io, 0, 1, function (v) { U.bh = v; });
      tw(1.40, 1.20, E.p2io, 1, 0, function (v) { U.bw = v; });
      tw(1.20, 1.00, E.p2io, 0, 1.6, function (v) { U.bloom = v; });
      tw(1.20, 0.40, E.p2out, 0, 1, function (v) { if (MOVE) { scrimV = v; } else { scrim(v); } });
      chars.forEach(function (c) {
        tw(1.30 + c.i * 0.03, 0.70, E.p2out, 0, 1, function (v) { c.el.style.opacity = v; c.el.style.transform = 'translateY(' + (10 * (1 - v)).toFixed(2) + 'px)'; });
      });
      /* the wet band is dry at 2.60: the after <img> goes under the canvas, the canvas fades out over it */
      call(2.60, function () { fade(imgA, 1, 0); if (P.shown) { P.shown(); } dropGl(); dbg.handoff = now(); });
      /* line 2 and its scrim stay up (showEnd): no timed fade since 2026-11-29 */
      call(2.78, function () { dbg.free = now(); });
      if (cue) { tw(2.86, 0.50, E.p2out, 0, 1, styleOp(cue)); }
      call(3.36, function () { finish(0); });
      /* MOVE, already scrolled: line 1 has scrolled away with the page, so the clock starts 0.20 in (line 1 at 80%) */
      tStart = now() - (MOVE && dbg.scrolled ? 200 / RATE : 0); dbg.t0 = tStart;
      /* the clock is accumulated per frame (2026-12-08), so its pace can change mid-run: with html.hl-top, a visitor who
         has scrolled during the opening (dbg.scrolled) gets the rest of it SCROLL_BOOST times faster (1.3: the unslowed
         timeline), so "The right art." is written while the held line is still on screen. Without hl-top, or with no
         scroll, the pace is the one it always had (the sum equals (now - tStart) * RATE). */
      var SCROLL_BOOST = 1.3, tAcc = (MOVE && dbg.scrolled ? 0.20 : 0), tLast = now();
      var frame = function () {
        raf = 0;
        try {
          var tNow = now(); tAcc += Math.max(0, tNow - tLast) / 1000 * RATE * (MOVE && dbg.scrolled && hlTop() ? SCROLL_BOOST : 1); tLast = tNow;
          var t = tAcc;
          for (var i = 0; i < steps.length; i++) {
            var s = steps[i];
            if (s.done || t < s.at) { continue; }
            if (s.fn) { s.done = true; s.fn(); continue; }
            var k = clamp((t - s.at) / s.d, 0, 1);
            s.set(s.a + (s.b - s.a) * s.e(k));
            if (k >= 1) { s.done = true; }
          }
          if (MOVE) { held(); }
          if (gl) { draw(); }
        } catch (e) { dbg.err = String(e); dropGl(); finish(0.3, true); return; }
        if (state === 'run') { raf = requestAnimationFrame(frame); }
      };
      raf = requestAnimationFrame(frame);
    }
  }
})();
