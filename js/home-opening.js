/* The opening. Ported from the approved "Same Room" concept: a house brush paints the room out of the
   dark, a wall stroke brushes the art onto the wall, a bloom finishes it, the wet band dries. Then four
   scroll chapters, each the same gesture on another room. Falls back to static figures without WebGL. */
(function boot() {
  var PHONE = window.THEODORA_PHONE; /* phone opening v2 (js/home-opening-phone.js): it calls boot() once its own entrance is over */
  if (PHONE && PHONE.hold) { PHONE.boot = boot; return; }
  var $ = function (s) { return document.querySelector(s); };
  var clamp = function (x, a, b) { return Math.min(b, Math.max(a, x)); };
  var ss = function (a, b, x) { var t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  var body = document.body;
  var canvas = $('#gl'), hero = $('#hero'), chain = $('#chain'), intro = $('#intro'), page = $('#page');
  var markIn = $('.mark-in'), cue = $('.cue'), cap = $('#cap'), band = $('.band'), introH1 = $('#intro-h1');
  var line1 = $('#l1'), line2 = $('#l2'), heroWrite = $('.hero-ui .hero-write');
  var SLOW = 1.3; /* the entrance runs at 1/SLOW speed: same order, same easing, 1.3x longer */
  var reduce = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);
  var forceNoGl = location.hash === '#nogl' || /[?&]nogl=1/.test(location.search);
  var touch = !!((window.matchMedia && matchMedia('(pointer: coarse)').matches) || ('ontouchstart' in window));
  var dbg = window.__theodoraBrush = { mode: 'boot', t0: 0, done: false, touch: touch };

  var tl = null, st = null, glDead = false;
  /* the phone opening's stage (js/home-opening-phone.js): its real photos of the first room, over this canvas */
  var stage = (PHONE && document.documentElement.classList.contains('open2')) ? $('#ph-stage') : null, stageOp = 1;
  function goStatic(why) {
    if (body.classList.contains('static')) { return; }
    glDead = true; dbg.mode = 'static';
    /* the phone stage becomes the hero's picture (css/theme.css): its caption (room p3, the stage's room) only with its after photo on screen, and
       line 1 stays faded once the phone opening has ended (as the static figures, which carry no line) */
    if (stage) {
      stage.style.opacity = ''; stage.style.visibility = ''; stage.style.transition = '';
      var sa = stage.querySelector('.ph-a'), art = !!(sa && sa.naturalWidth && (sa.style.opacity === '1' || document.documentElement.classList.contains('ph-end')) && !afterFailed && !PHONE.noAfter);
      if (cap) { if (art) { cap.setAttribute('data-show', 'p3'); } else { cap.removeAttribute('data-show'); } cap.style.opacity = art ? 1 : 0; }
    }
    /* a static figure's caption names the art in its photo: never shown over a photo that failed, nor, after a stall
       (the watchdog, a lost context), over one that has not arrived (2026-11-26) */
    Array.prototype.forEach.call(document.querySelectorAll('.sfig'), function (f) {
      var im = f.querySelector('img'), fc = f.querySelector('figcaption');
      if (!im || !fc || (im.complete && im.naturalWidth)) { return; }
      var off = function () { fc.style.visibility = 'hidden'; }, on = function () { fc.style.visibility = ''; };
      if (im.complete || why) { off(); }
      im.addEventListener('error', off); im.addEventListener('load', on);
    });
    if (tl) { tl.kill(); tl = null; }
    if (st) { st.kill(); st = null; }
    if (window.gsap) { gsap.killTweensOf([markIn, cue, line1, line2, cap]); }
    [markIn, cue, line1, line2, introH1, band].forEach(function (el) { if (el) { el.style.opacity = ''; el.style.transform = ''; } });
    if (stage && PHONE.done && line1) { line1.style.opacity = 0; }
    /* the Write link scrolls away with the static hero: no inline fade left on it from holdDom (?open=1) */
    if (!PHONE && heroWrite) { heroWrite.style.opacity = ''; heroWrite.style.pointerEvents = ''; heroWrite.style.transition = ''; }
    body.classList.remove('gl');
    if (chain) { chain.style.height = ''; }
    body.classList.add('static');
    if (reduce) { body.classList.add('reduced'); }
    if (window.ScrollTrigger) { ScrollTrigger.refresh(); }
  }
  if (!window.gsap || !window.ScrollTrigger || !window.SplitText || reduce || forceNoGl || !body.classList.contains('gl')) { goStatic(); return; }
  gsap.registerPlugin(ScrollTrigger, SplitText);
  ScrollTrigger.config({ ignoreMobileResize: true });
  /* a refresh measures every trigger by scrolling to 0 and back. css/theme.css sets html { scroll-behavior: smooth } (no
     Lenis on touch screens), and Chromium then runs that scroll to 0 as a smooth scroll that has not moved yet when the
     trigger is measured: a refresh while the page is scrolled (a reload or a return that restores the position) gave
     the opening a start of minus the scroll offset, so back at the top its progress never reached 0 and the first room
     stayed blended with the next one, or showed the wrong room (2026-11-27, Iris gate 3c). The refresh now runs with
     scroll-behavior auto, as GSAP expects, read back at once (Chromium's scrollTo uses the style it last computed, so
     the scroll to 0 that follows in the same task would still be smooth); anchor links keep their smooth scroll. */
  var rootEl = document.documentElement;
  /* the computed value is read back at once: Chromium's scrollTo uses the style it last computed, so without it the
     scroll to 0 that follows in the same task would still be smooth */
  ScrollTrigger.addEventListener('refreshInit', function () { rootEl.style.scrollBehavior = 'auto'; void getComputedStyle(rootEl).scrollBehavior; });
  ScrollTrigger.addEventListener('refresh', function () { rootEl.style.scrollBehavior = ''; });

  var gl = null;
  try {
    var opts = { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: false };
    gl = canvas.getContext('webgl', opts) || canvas.getContext('experimental-webgl', opts);
  } catch (e) { gl = null; }
  if (!gl) { goStatic(); return; }

  var VS = 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }';
  /* the split test of the look (site_chrome.AB_BOOT, 2026-12-10): in the light arm (html.v-a) the opening paints from a white
     ground, and the bottom shade under the lines stays the dark register's own colour, split off the ground */
  var LIGHT = document.documentElement.classList.contains('v-a');
  var FS = [
  '#ifdef GL_FRAGMENT_PRECISION_HIGH', 'precision highp float;', '#else', 'precision mediump float;', '#endif',
  'uniform vec2 uRes; uniform float uTime;',
  'uniform sampler2D tBefore; uniform sampler2D tAfter; uniform sampler2D tNext;',
  'uniform vec2 uFocal; uniform float uImgAspect; uniform vec2 uNextFocal; uniform float uNextAspect; uniform vec3 uBg;',
  'uniform float uFade;',
  'uniform int uLayerA;',
  'uniform vec2 uA0[5]; uniform vec2 uAD[5]; uniform float uAL[5]; uniform float uAH[5]; uniform float uAW[5];',
  'uniform float uARad; uniform float uASeed; uniform float uASpread;',
  'uniform vec2 uB0; uniform vec2 uBD; uniform float uBL; uniform float uBH; uniform float uBW; uniform float uBRad; uniform float uBSeed;',
  'uniform vec2 uBloomO; uniform float uBloomR; uniform vec2 uBloomBias; uniform float uBloomSeed;',
  'uniform float uScrim; uniform float uXfade;',
  'uniform float uFit; uniform vec4 uRect; uniform float uRectAspect;',
  'uniform float uSettled;',
  'float hash(vec2 p){ vec3 p3 = fract(vec3(p.xyx) * 0.1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }',
  'float noise(vec2 p){ vec2 i = floor(p); vec2 f = fract(p); f = f*f*(3.0-2.0*f);',
  '  return mix(mix(hash(i), hash(i+vec2(1.0,0.0)), f.x), mix(hash(i+vec2(0.0,1.0)), hash(i+vec2(1.0,1.0)), f.x), f.y); }',
  'float fbm3(vec2 p){ float v = 0.0; float a = 0.5; for (int i = 0; i < 3; i++){ v += a*noise(p); p = p*2.03 + vec2(17.1, 9.3); a *= 0.5; } return v; }',
  /* cover crop of an image of aspect ia into a viewport of aspect `aspect`, keeping the focal point */
  'vec2 coverUV(vec2 td, float aspect, float ia, vec2 f){',
  '  if (aspect > ia){ float vr = ia/aspect; float v0 = clamp(f.y - 0.5*vr, 0.0, 1.0 - vr); return vec2(td.x, v0 + td.y*vr); }',
  '  float ur = aspect/ia; float u0 = clamp(f.x - 0.5*ur, 0.0, 1.0 - ur); return vec2(u0 + td.x*ur, td.y); }',
  /* one painted segment: bristle streaks along the tangent, ragged edge, torn rounded front, wet band behind the head */
  'float paintSeg(vec2 p, vec2 a, vec2 dir, float len, float head, float wf, float rad, float seed, float ragged, float style, inout float wet, inout float wetU, inout float wetB){',
  '  if (head <= 0.0) return 0.0;',
  '  float t = dot(p - a, dir); float hd = min(head, len); float u = clamp(t, 0.0, hd);',
  '  float d = length(p - (a + dir*u));',
  '  if (d > rad*1.35) return 0.0;',
  '  float v = dot(p - a, vec2(-dir.y, dir.x));',
  '  float bristle = noise(vec2(v*90.0 + seed, u*3.0))*0.35;',
  '  float m = 0.0; float edge = rad;',
  '  if (style < 0.5){',
  /* style 0, the house brush: rounded front, bristle streaks trailing at the head, dry-brush lines on both side edges */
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
  /* style 1, the wall stroke: each bristle lane leads or lags, so the head is a torn comb, never a straight wipe */
  '    edge = rad*(0.72 + bristle + ragged + (noise(vec2(u*48.0 + seed, v*6.0)) - 0.5)*0.07);',
  '    m = 1.0 - smoothstep(edge - 0.0035, edge + 0.0035, d);',
  '    float lead = (noise(vec2(v*70.0 + seed, 3.0)) - 0.5)*0.6 + (noise(vec2(v*230.0 + seed, 7.0)) - 0.5)*0.25;',
  '    float front = hd + lead*rad;',
  '    m *= 1.0 - smoothstep(front - 0.02 - ragged*0.2, front + 0.012, t);',
  '  }',
  '  float w = m * (1.0 - smoothstep(0.0, 0.10, hd - u)) * wf;',
  '  if (w > wet){ wet = w; wetU = u; wetB = bristle; }',
  '  return m; }',
  'void main(){',
  '  vec2 fragN = gl_FragCoord.xy / uRes; vec2 td = vec2(fragN.x, 1.0 - fragN.y);',
  '  float aspect = uRes.x / uRes.y;',
  /* portrait fit: the room is drawn whole inside uRect (x, y, w, h in viewport fractions, top down), the rest is ground */
  '  if (uFit > 0.5){ td = (td - uRect.xy) / uRect.zw; aspect = uRectAspect;',
  '    if (td.x < 0.0 || td.x > 1.0 || td.y < 0.0 || td.y > 1.0){ gl_FragColor = vec4(uBg, 1.0); return; } }',
  '  vec2 uv = coverUV(td, aspect, uImgAspect, uFocal);',
  /* settled (2026-11-26): the house brush is off, the bloom covers every pixel (uBloomR 1.6; d is at most about 1.28
     for uv and the bloom origin inside the unit square) and the wall stroke is dry, so the two mixes below take
     weight 1 everywhere and the brushes' noise can be skipped. The mixes stay, weighted by the uniform (1 when
     settled), so the result is bit for bit what the full path draws */
  '  vec3 col;',
  '  if (uSettled > 0.5){ col = mix(mix(uBg, texture2D(tBefore, uv).rgb, uSettled), texture2D(tAfter, uv).rgb, uSettled); } else {',
  '  vec3 before = texture2D(tBefore, uv).rgb; vec3 after = texture2D(tAfter, uv).rgb;',
  '  float wet = 0.0; float wetU = 0.0; float wetB = 0.17; float maskA = 1.0;',
  '  if (uLayerA > 0){',
  '    vec2 pA = aspect >= 1.0 ? vec2(td.x*aspect, td.y) : vec2(td.x, td.y/aspect);',
  '    float ragA = fbm3(pA*14.0 + uASeed)*0.18; maskA = 0.0;',
  '    for (int i = 0; i < 5; i++){',
  '      maskA = max(maskA, paintSeg(pA, uA0[i], uAD[i], uAL[i], uAH[i], uAW[i], uARad*uASpread, uASeed + float(i)*7.0, ragA, 0.0, wet, wetU, wetB)); } }',
  '  float ragB = fbm3(uv*14.0 + uBSeed)*0.18;',
  '  float maskB = paintSeg(uv, uB0, uBD, uBL, uBH, uBW, uBRad, uBSeed, ragB, 1.0, wet, wetU, wetB);',
  '  float bloom = 0.0;',
  '  if (uBloomR > 0.0){ vec2 dv = uv - uBloomO; float d = length(dv*vec2(1.0, 0.6)) + max(0.0, dot(dv, uBloomBias));',
  '    d += (fbm3(uv*6.0 + uBloomSeed) - 0.44)*0.25; bloom = 1.0 - smoothstep(uBloomR - 0.02, uBloomR + 0.02, d); }',
  '  col = mix(uBg, before, maskA);',
  '  col = mix(col, after, max(maskB, bloom));',
  '  wet *= (0.85 + 0.15*noise(vec2(wetU*40.0, uTime*0.4)));',
  '  col += wet*0.08*vec3(1.0, 0.97, 0.92);',
  '  col *= 1.0 + (wetB - 0.17)*0.16*wet; }',
  '  if (uXfade > 0.0) col = mix(col, texture2D(tNext, coverUV(td, aspect, uNextAspect, uNextFocal)).rgb, uXfade);',
  LIGHT ? '  col = mix(col, vec3(0.0588, 0.0588, 0.0784), (1.0 - smoothstep(0.0, 0.42, fragN.y))*0.85*uScrim);'
        : '  col = mix(col, uBg, (1.0 - smoothstep(0.0, 0.42, fragN.y))*0.85*uScrim);',
  '  col = mix(col, uBg, uFade);',
  '  gl_FragColor = vec4(col, 1.0); }'
  ].join('\n');

  function compile(type, src) {
    var sh = gl.createShader(type); gl.shaderSource(sh, src); gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(sh)); return null; }
    return sh;
  }
  var vs = compile(gl.VERTEX_SHADER, VS), fs = compile(gl.FRAGMENT_SHADER, FS);
  if (!vs || !fs) { goStatic(); return; }
  var prog = gl.createProgram(); gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(prog)); goStatic(); return; }
  gl.useProgram(prog);
  var buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  var pLoc = gl.getAttribLocation(prog, 'p'); gl.enableVertexAttribArray(pLoc); gl.vertexAttribPointer(pLoc, 2, gl.FLOAT, false, 0, 0);
  var L = {};
  ['uRes', 'uTime', 'tBefore', 'tAfter', 'tNext', 'uFocal', 'uImgAspect', 'uNextFocal', 'uNextAspect', 'uBg', 'uFade', 'uLayerA', 'uA0', 'uAD', 'uAL', 'uAH', 'uAW', 'uARad', 'uASeed', 'uASpread',
   'uB0', 'uBD', 'uBL', 'uBH', 'uBW', 'uBRad', 'uBSeed', 'uBloomO', 'uBloomR', 'uBloomBias', 'uBloomSeed', 'uScrim', 'uXfade', 'uFit', 'uRect', 'uRectAspect', 'uSettled'].forEach(function (n) { L[n] = gl.getUniformLocation(prog, n); });
  gl.uniform1i(L.tBefore, 0); gl.uniform1i(L.tAfter, 1); gl.uniform1i(L.tNext, 2);
  if (LIGHT) { gl.uniform3f(L.uBg, 255 / 255, 255 / 255, 255 / 255); } else { gl.uniform3f(L.uBg, 15 / 255, 15 / 255, 20 / 255); }

  /* textures: 1800 px wide webp (about 130 to 210 KB each, 2026-09-26); touch devices upload at a 1600 px long edge */
  var placeholder = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, placeholder);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(LIGHT ? [255, 255, 255, 255] : [15, 15, 20, 255]));
  var imgs = {}, loading = {}, texCache = {};
  function texSource(img) {
    if (!touch) { return img; }
    var w = img.naturalWidth, h = img.naturalHeight, m = Math.max(w, h);
    if (m <= 1600) { return img; }
    var s = 1600 / m, c = document.createElement('canvas');
    c.width = Math.round(w * s); c.height = Math.round(h * s);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return c;
  }
  function makeTex(img) {
    var t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, texSource(img));
    return t;
  }
  function loadImg(name) {
    if (imgs[name]) { return Promise.resolve(imgs[name]); }
    if (loading[name]) { return loading[name]; }
    /* the phone opening has loaded (or is loading) this photo already: a decoded copy (from the memory cache, no second
       request), null if it failed, or undefined if the phone opening never loaded it (then it loads here) */
    var pw = PHONE && PHONE.wait && PHONE.wait[name];
    if (pw) {
      loading[name] = pw.then(function (im) {
        /* undefined: the phone opening never loaded it, so it loads here. Its entry goes too, or loadImg would find the same
           resolved promise again and loop for good (wave 3: a first-room photo that failed fast froze the page) */
        if (im === undefined) { delete loading[name]; if (PHONE && PHONE.wait) { delete PHONE.wait[name]; } return loadImg(name); }
        if (im) { imgs[name] = im; dirty(); }
        return im;
      });
      return loading[name];
    }
    loading[name] = new Promise(function (res) {
      var im = new Image();
      im.onload = function () { var done = function () { imgs[name] = im; dirty(); res(im); };
        if (im.decode) { im.decode().then(done, done); } else { done(); } };
      im.onerror = function () { res(null); };
      im.src = '/images/home2/' + name;
    });
    return loading[name];
  }
  function getTex(name) {
    if (!name) { return placeholder; }
    if (texCache[name]) { return texCache[name]; }
    if (imgs[name]) { texCache[name] = makeTex(imgs[name]); return texCache[name]; }
    loadImg(name);
    return placeholder;
  }
  /* the later rooms (2026-11-26). The next room (PAIRS[1], before then after) loads as soon as both images of the
     first room are in (loadNext), so it arrives during the entrance without competing with the first room and the
     hero's cross-fade has it on the first scroll. The rooms after it (PAIRS[2] on) load one after another, chained
     after the next room, once the entrance ends, is skipped (Escape, or a page that opens scrolled) or the page is
     scrolled into a chapter (loadRest). A texture a chapter needs before its turn in the chain still loads on demand
     (getTex), and the placeholder (the ground colour) stands in until it arrives, as before. */
  var nextIn = null, restStarted = false;
  /* the first room's after image: ready once decoded, failed or given up on (the watchdog, below); whenAfter runs f
     then, or now */
  var afterReady = false, afterWait = [];
  /* the first room's after image failed or was given up on (2026-11-26): the first room then ends on its painted before
     image, with no caption, and never on the placeholder (the ground colour) in the after image's place */
  var afterFailed = false;
  function whenAfter(f) { if (afterReady) { f(); } else { afterWait.push(f); } }
  function afterIn() {
    if (afterReady) { return; }
    afterReady = dbg.after = true; dbg.afterAt = performance.now();
    afterWait.splice(0).forEach(function (f) { f(); });
  }
  function loadNext() {
    if (!nextIn) {
      var v = (PAIRS[1] && !glDead) ? vr(PAIRS[1]) : null;
      dbg.next = !!v;
      nextIn = v ? loadImg(v.b).then(function () { return loadImg(v.a); }) : Promise.resolve();
    }
    return nextIn;
  }
  /* the next room, once the opening is over and the browser is idle after the page's load (2026-11-28, speed, Track 3:
     the later rooms load only when they are needed): the hero's cross-fade to it starts with the first scroll, so it is
     fetched before that, never during the first paint or the stroke; a scroll that comes first loads it at once (loadRest) */
  function nextWhenIdle() {
    if (glDead || nextIn) { return; }
    var go = function () { if (window.requestIdleCallback) { requestIdleCallback(function () { if (!glDead) { loadNext(); } }, { timeout: 2000 }); } else { setTimeout(loadNext, 200); } };
    if (document.readyState === 'complete') { go(); } else { window.addEventListener('load', go, { once: true }); }
  }
  function loadRest() {
    if (restStarted || glDead) { return; }
    restStarted = dbg.rest = true;
    var rest = [];
    PAIRS.slice(2).forEach(function (p) { var v = vr(p); rest.push(v.b, v.a); });
    loadNext().then(function next() { var nm = !glDead && rest.shift(); if (nm) { loadImg(nm).then(next); } });
  }
  function pruneTex(keep) {
    Object.keys(texCache).forEach(function (n) {
      if (keep.indexOf(n) < 0) { gl.deleteTexture(texCache[n]); delete texCache[n]; }
    });
  }

  /* the rooms. rect is the artwork in the after image (u0, v0, u1, v1), from the pairs manifest;
     fx, fy the cover focal points; `from` the side of the artwork with more wall, where the brush lands.
     A pair may carry a `port` variant for portrait and phone screens; none does at present. hi: the room has
     2400 px twins of both images (below). */
  var PAIRS = [
    { id: 'p3', cap: 'p3',   seed: 3.7,  land: { b: 'pairs/p3_before.webp', a: 'pairs/p3_after.webp', w: 1800, h: 1200, rect: [0.554, 0.139, 0.709, 0.515], fx: 0.63, fy: 0.40, from: 'right', hi: 1 } },
    { id: 'p4', cap: 'p4',   seed: 11.3, land: { b: 'pairs/p4_before.webp', a: 'pairs/p4_after.webp', w: 1800, h: 1180, rect: [0.828, 0.204, 0.987, 0.513], fx: 0.86, fy: 0.38, from: 'left', hi: 1 } },
    { id: 'p5', cap: 'p5',   seed: 19.9, land: { b: 'pairs/p5_before.webp', a: 'pairs/p5_after.webp', w: 1800, h: 1201, rect: [0.026, 0.000, 0.200, 0.593], fx: 0.15, fy: 0.35, from: 'right', hi: 1 } },
    { id: 'p1', cap: 'p1',   seed: 27.1, land: { b: 'pairs/p1_before.webp', a: 'pairs/p1_after.webp', w: 1800, h: 1201, rect: [0.842, 0.152, 0.977, 0.528], fx: 0.85, fy: 0.40, from: 'left', hi: 1 } }
  ];
  /* a buyer variant's own rooms (2026-09-27): build-home.py sets window.THEODORA_ROOMS on a variant page whose
     content/variants/<id>.json has "rooms", one { slot, b, a, w, h, rect, fx, fy, from, seed } per room it
     replaces (slot 0 is the first fold). The room takes over the slot's land fields and seed, and drops any
     portrait variant, which belongs to the homepage's room; the slot keeps its cap key, and the build has put
     the room's caption under that key in #cap. No list, nothing changes. */
  var ROOMS = window.THEODORA_ROOMS;
  if (Array.isArray(ROOMS)) {
    ROOMS.forEach(function (r) {
      var p = r && PAIRS[r.slot];
      if (!p) { return; }
      ['b', 'a', 'w', 'h', 'rect', 'fx', 'fy', 'from', 'hi'].forEach(function (k) { p.land[k] = r[k]; });
      if (typeof r.seed === 'number') { p.seed = r.seed; }
      delete p.port;
    });
    /* rooms_rest "drop" (the default beside rooms, 2026-09-28): the opening ends with the variant's last room instead
       of going on through the homepage's, and the scroll spacer shrinks to match (50vh, then 55vh a chapter) */
    if (window.THEODORA_ROOMS_ONLY && ROOMS.length) {
      PAIRS.length = Math.min(PAIRS.length, ROOMS.length);
      chain.style.height = (50 + 55 * (PAIRS.length - 1)) + 'vh';
    }
  }
  /* 2400 px textures (2026-10-06): a room with hi has a <name>-2400.webp twin of both images (same room, same crop,
     same shape). They load only where the canvas is wider than about 2000 device px on a fine pointer (HI_MQ; DPR is
     capped at 2 there, see sizeCanvas). Phones and touch screens stay on the 1800 px files: their DPR is capped at
     1.5 and texSource draws their textures at 1600 px at most. build-home.py puts this same query (read from this
     line) on the preload links, so the first pair is fetched once, at the size used here. */
  var HI_MQ = '(pointer: fine) and (not (any-pointer: coarse)) and ((width > 2000px) or ((width > 1600px) and (resolution >= 1.25dppx)) or ((width > 1333px) and (resolution >= 1.5dppx)) or ((width > 1000px) and (resolution >= 2dppx)))';
  var hiRes = dbg.hi = !touch && !!(window.matchMedia && matchMedia(HI_MQ).matches);
  if (hiRes) {
    PAIRS.forEach(function (p) {
      [p.land, p.port].forEach(function (v) {
        if (v && v.hi) { v.b = v.b.replace(/\.webp$/, '-2400.webp'); v.a = v.a.replace(/\.webp$/, '-2400.webp'); }
      });
    });
  }
  /* the wall stroke runs across the artwork's vertical centre, lands half a radius outside the rect on the
     wall side and ends 0.6 radius past the far edge; radius 0.62 x rect height, capped for the tall canvases;
     the bloom opens from the rect centre */
  function deriveStroke(v) {
    var r = v.rect, h = r[3] - r[1], cy = (r[1] + r[3]) / 2, rad = Math.min(0.62 * h, 0.32);
    var x0 = v.from === 'left' ? r[0] - 0.5 * rad : r[2] + 0.5 * rad;
    var x1 = v.from === 'left' ? r[2] + 0.6 * rad : r[0] - 0.6 * rad;
    v.b0 = [x0, cy + 0.015 * h]; v.b1 = [x1, cy - 0.015 * h];
    var dx = v.b1[0] - v.b0[0], dy = v.b1[1] - v.b0[1];
    v.len = Math.hypot(dx, dy); v.dir = [dx / v.len, dy / v.len];
    v.rad = rad; v.bo = [(r[0] + r[2]) / 2, cy]; v.aspect = v.w / v.h;
  }
  PAIRS.forEach(function (p) { deriveStroke(p.land); if (p.port) { deriveStroke(p.port); } });
  dbg.pairs = PAIRS.length;
  function portrait() { return canvas.clientHeight > canvas.clientWidth; }
  function vr(p) { return (p.port && portrait()) ? p.port : p.land; }

  /* portrait fit (2026-09-27): below FIT_BELOW (width / height) a cover fit showed about a third of each
     room and the wall stroke started and ended off screen, so the room is drawn whole instead: FIT_W of the
     screen width, FIT_ASPECT (the rooms are 3:2), centred, on the ground colour. Every brush then works inside
     that rectangle exactly as it does on a desktop screen of the same shape. Landscape keeps the cover fit. */
  var FIT_BELOW = 0.9, FIT_ASPECT = 1.5, FIT_W = 1.0;
  var fit = dbg.fit = { on: false, x: 0, y: 0, w: 1, h: 1, aspect: 1 };
  function computeFit() {
    var W = Math.max(1, canvas.width), H = Math.max(1, canvas.height);
    fit.on = canvas.clientWidth / Math.max(1, canvas.clientHeight) <= FIT_BELOW; /* matches max-aspect-ratio: 9/10 in theme.css */
    if (!fit.on) { fit.x = 0; fit.y = 0; fit.w = 1; fit.h = 1; fit.aspect = W / H; return; }
    var rw = Math.round(W * FIT_W), rh = Math.round(rw / FIT_ASPECT);
    if (rh > H) { rh = H; rw = Math.round(rh * FIT_ASPECT); }
    fit.x = Math.round((W - rw) / 2) / W; fit.y = Math.round((H - rh) / 2) / H;
    fit.w = rw / W; fit.h = rh / H; fit.aspect = rw / rh;
  }

  /* the house painter's zigzag, viewport fractions (or fit-rectangle fractions), top down */
  var DT = [[-0.05, 0.12, 1.05, 0.19], [1.05, 0.54, -0.05, 0.46], [-0.05, 0.81, 1.05, 0.87]];
  var PH = [[-0.05, 0.07, 1.05, 0.09], [1.05, 0.30, -0.05, 0.28], [-0.05, 0.49, 1.05, 0.51], [1.05, 0.72, -0.05, 0.70], [-0.05, 0.91, 1.05, 0.93]];
  var passes = [], spreadMin = 1.25, spreadMax = 1.45;
  function buildPasses() {
    var aspect = fit.on ? fit.aspect : canvas.clientWidth / Math.max(1, canvas.clientHeight);
    var fr = aspect < 1 ? PH : DT;
    spreadMin = aspect < 1 ? 1.5 : 1.25; spreadMax = aspect < 1 ? 1.9 : 1.45;
    var toU = function (x, y) { return aspect >= 1 ? [x * aspect, y] : [x, y / aspect]; };
    passes = fr.map(function (s) {
      var a = toU(s[0], s[1]), b = toU(s[2], s[3]); var dx = b[0] - a[0], dy = b[1] - a[1]; var len = Math.hypot(dx, dy);
      return { a: a, d: [dx / len, dy / len], len: len };
    });
  }

  /* uniforms as plain numbers so GSAP can tween them */
  var U = { layerA: 1, spread: 1.25, h0: 0, h1: 0, h2: 0, h3: 0, h4: 0, w0: 1, w1: 1, w2: 1, w3: 1, w4: 1,
            bh: 0, bw: 1, bloom: 0, scrim: 0, xfade: 0, fade: 0, pair: PAIRS[0], next: PAIRS[1] || null };
  var dirtyFlag = true, t0 = performance.now(), covered = false;
  function dirty() { dirtyFlag = true; }
  function texNames() { var v = vr(U.pair), n = U.next ? vr(U.next) : null; return { b: v.b, a: v.a, n: n ? n.b : null }; }
  function wetAlive() {
    if (U.bw > 0.001 && U.bh > 0) { return true; }
    for (var i = 0; i < 5; i++) { if (U['w' + i] > 0.001 && U['h' + i] > 0 && U.layerA > 0) { return true; } }
    return false;
  }
  var A0 = new Float32Array(10), AD = new Float32Array(10), AL = new Float32Array(5), AH = new Float32Array(5), AW = new Float32Array(5);
  function draw() {
    dirtyFlag = false;
    var p = U.pair, v = vr(p), nv = U.next ? vr(U.next) : v;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.uniform2f(L.uRes, canvas.width, canvas.height);
    gl.uniform1f(L.uTime, (performance.now() - t0) / 1000);
    gl.uniform2f(L.uFocal, v.fx, v.fy); gl.uniform1f(L.uImgAspect, v.aspect);
    gl.uniform2f(L.uNextFocal, nv.fx, nv.fy); gl.uniform1f(L.uNextAspect, nv.aspect);
    gl.uniform1f(L.uFade, U.fade);
    gl.uniform1i(L.uLayerA, U.layerA);
    for (var i = 0; i < 5; i++) {
      var s = passes[i];
      if (s) { A0[i * 2] = s.a[0]; A0[i * 2 + 1] = s.a[1]; AD[i * 2] = s.d[0]; AD[i * 2 + 1] = s.d[1]; AL[i] = s.len; AH[i] = U['h' + i] * s.len; AW[i] = U['w' + i]; }
      else { A0[i * 2] = 0; A0[i * 2 + 1] = 0; AD[i * 2] = 1; AD[i * 2 + 1] = 0; AL[i] = 0; AH[i] = 0; AW[i] = 0; }
    }
    gl.uniform2fv(L.uA0, A0); gl.uniform2fv(L.uAD, AD); gl.uniform1fv(L.uAL, AL); gl.uniform1fv(L.uAH, AH); gl.uniform1fv(L.uAW, AW);
    gl.uniform1f(L.uARad, 0.19); gl.uniform1f(L.uASeed, 5.3); gl.uniform1f(L.uASpread, U.spread);
    gl.uniform2f(L.uB0, v.b0[0], v.b0[1]); gl.uniform2f(L.uBD, v.dir[0], v.dir[1]); gl.uniform1f(L.uBL, v.len);
    gl.uniform1f(L.uBH, U.bh * v.len); gl.uniform1f(L.uBW, U.bw); gl.uniform1f(L.uBRad, v.rad); gl.uniform1f(L.uBSeed, p.seed);
    gl.uniform2f(L.uBloomO, v.bo[0], v.bo[1]); gl.uniform1f(L.uBloomR, U.bloom); gl.uniform2f(L.uBloomBias, 0, 0); gl.uniform1f(L.uBloomSeed, p.seed * 1.7);
    gl.uniform1f(L.uScrim, U.scrim); gl.uniform1f(L.uXfade, U.xfade);
    gl.uniform1f(L.uFit, fit.on ? 1 : 0); gl.uniform4f(L.uRect, fit.x, fit.y, fit.w, fit.h); gl.uniform1f(L.uRectAspect, fit.aspect);
    /* settled: the house brush is off, the bloom is fully open and the wall stroke has dried (see the shader) */
    gl.uniform1f(L.uSettled, (U.layerA === 0 && U.bloom >= 1.6 && U.bw <= 0) ? 1 : 0);
    var n = texNames();
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, getTex(n.b));
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, getTex(n.a));
    /* the next room is sampled only while uXfade > 0: until the later rooms are due (loadRest), an unsampled
       slot gets the placeholder, so drawing the entrance does not fetch the next room early */
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, (restStarted || U.xfade > 0) ? getTex(n.n) : placeholder);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function sizeCanvas() {
    var dpr = Math.min(window.devicePixelRatio || 1, touch ? 1.5 : 2);
    var w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
    if (canvas.width === w && canvas.height === h) { return; }
    canvas.width = w; canvas.height = h; dirty();
  }
  sizeCanvas(); computeFit(); buildPasses();
  window.addEventListener('resize', function () { sizeCanvas(); computeFit(); buildPasses(); dirty(); });
  gsap.ticker.add(function () { if (glDead || covered) { return; } if (dirtyFlag || wetAlive()) { draw(); } });
  canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); goStatic('lost'); });

  /* caption for the proposal: one line per room (data-cap = the pair id), visible whenever any after pixel is on screen, bilingual twins follow the switch */
  var capKey = '', capOn = false;
  function capSet(key) {
    if (key === null) { if (capOn) { capOn = false; gsap.to(cap, { opacity: 0, duration: 0.2, overwrite: true }); } return; }
    if (key !== capKey) { capKey = key; cap.setAttribute('data-show', key); }
    if (!capOn) { capOn = true; gsap.to(cap, { opacity: 1, duration: 0.2, overwrite: true }); }
  }
  /* a page already scrolled when this boots (the visitor swiped the moment the stroke let go): the stage eases to its
     first value over 0.4 s instead of jumping (ScrollTrigger sets the scrubbed progress at once on creation) */
  var stageEaseUntil = -1;
  function stageOpacity(op) {
    if (stageEaseUntil < 0) { stageEaseUntil = op === stageOp ? 0 : performance.now() + 400; }
    if (op === stageOp) { return; } stageOp = op;
    var ease = performance.now() < stageEaseUntil;
    stage.style.transition = ease ? 'opacity .4s ease, visibility 0s linear ' + (op > 0 ? '0s' : '.4s') : '';
    stage.style.opacity = op; stage.style.visibility = op > 0 ? 'visible' : 'hidden';
  }
  var canvasOp = 1;
  function canvasOpacity(op) {
    if (op === canvasOp) { return; } canvasOp = op;
    canvas.style.opacity = op; canvas.style.visibility = op > 0 ? 'visible' : 'hidden';
  }

  /* wet paint while the finger moves, dries 1.2 s after it stops */
  var dryCall = null, dryTween = null;
  function killDry() { if (dryCall) { dryCall.kill(); } if (dryTween) { dryTween.kill(); } dryCall = null; dryTween = null; }
  function startDry() { dryTween = gsap.to(U, { bw: 0, duration: 0.9, ease: 'power2.inOut', onUpdate: dirty }); }
  function wetTouch() {
    if (dryTween) { dryTween.kill(); dryTween = null; }
    U.bw = 1;
    if (dryCall) { dryCall.restart(true); } else { dryCall = gsap.delayedCall(0.3, startDry); }
  }

  /* scroll: hero out over the first 50vh, three chapters of 55vh on the 215vh spacer, then the intro block's own
     100svh: the block slides over the fixed canvas while the canvas fades to the page ground and the h1 settles in.
     One smoothed progress for all of it. */
  var CH = PAIRS.length - 1;
  var entranceDone = false, skipping = false, lastP = -1;
  /* line 2, its scrim and the first screen's Write link are held at the top and leave with the scroll (Ron, 2026-11-29:
     line 2 should "just stay there, and then, with a scroll, it's disappearing"; the link rode up over the fixed rooms).
     Where the stage opening ran (PHONE) js/home-opening-phone.js owns line 2 and the stage's scrim, and the Write link
     fade in templates/home.html owns the link; this file owns all three only without it (?open=1). Read from the scroll
     itself, never from the smoothed progress P (scrub 1 s), so nothing rides up over the rooms: line 2 and the scrim over
     L2_FADE of the window height, the link over HW_FADE px, both before the cross-fade (q 0.4, 20% of the height). */
  var L2_FADE = 0.12, HW_FADE = 80, hwOn = false;
  function rawY() { return Math.max(0, (window.pageYOffset || 0) - (st ? st.start : 0)); }
  function holdK() { var t = clamp(rawY() / Math.max(1, L2_FADE * (window.innerHeight || 800)), 0, 1); return 1 - t * t * (3 - 2 * t); }
  function holdDom() {
    if (PHONE) { return; }
    if (entranceDone && !afterFailed && line2) { line2.style.opacity = holdK().toFixed(3); }
    if (!heroWrite) { return; }
    var y = rawY();
    if (y <= 0) { if (hwOn) { hwOn = false; heroWrite.style.opacity = ''; heroWrite.style.pointerEvents = ''; heroWrite.style.transition = ''; } return; }
    var k = Math.max(0, 1 - y / HW_FADE);
    hwOn = true; heroWrite.style.transition = 'none'; heroWrite.style.opacity = k.toFixed(3); heroWrite.style.pointerEvents = k < 0.5 ? 'none' : '';
  }
  function applyScroll(P) {
    if (glDead || st === null) { return; }
    var total = Math.max(1, st.end - st.start), heroDist = Math.max(1, hero.offsetHeight * 0.5);
    var chainDist = Math.max(1, chain.offsetHeight - heroDist), blockDist = Math.max(1, total - heroDist - chainDist);
    var y = P * total, q = clamp(y / heroDist, 0, 1), cp = clamp((y - heroDist) / chainDist, 0, 1), a = clamp((y - heroDist - chainDist) / blockDist, 0, 1);
    dbg.progress = P; dbg.y = y;
    if (P > 0) { loadRest(); } /* the page is moving toward the chapters: their rooms are due now */
    markIn.style.opacity = 1 - ss(0, 0.4, q);
    holdDom();
    canvasOpacity(1);
    if (cp <= 0) {
      U.pair = PAIRS[0]; U.next = PAIRS[1] || null;
      if (entranceDone && !skipping) { U.layerA = 0; U.bh = afterFailed ? 0 : 1; U.bloom = afterFailed ? 0 : 1.6; U.scrim = (PHONE || afterFailed) ? 0 : holdK(); U.bw = 0; killDry(); }
      /* the phone stage shows the first room until this boot has finished: under it the room is its before image */
      else if (stage && !skipping) { U.layerA = 0; U.bh = 0; U.bloom = 0; U.scrim = 0; U.bw = 0; }
      U.xfade = PAIRS[1] ? ss(0.4, 1, q) : 0; U.fade = 0;
      if (entranceDone) { capSet(U.xfade < 1 && !afterFailed ? PAIRS[0].cap : null); }
    } else {
      var idx = CH > 0 ? Math.min(CH - 1, Math.floor(cp * CH)) : -1, local = CH > 0 ? cp * CH - idx : 1;
      var pr = PAIRS[idx + 1], nx = PAIRS[idx + 2] || null;
      U.pair = pr; U.next = nx; U.layerA = 0; U.scrim = 0;
      U.bh = ss(0, 0.80, local);
      U.bloom = ss(0.50, 0.84, local) * 1.6;
      U.xfade = nx ? ss(0.84, 1, local) : 0;
      /* the last room is seen whole, then the canvas fades to the ground as the intro block rises over it */
      U.fade = ss(0, 0.55, a);
      capSet((U.bh > 0 && U.xfade < 1 && a < 0.3) ? pr.cap : null);
      if (P !== lastP && local < 0.9 && a <= 0) { wetTouch(); }
    }
    band.style.opacity = 1 - U.fade;
    /* the phone stage's sharp photo stays over this canvas while the first room is still, and gives way inside the hero's
       cross-fade to the next room, over its first quarter (xfade 0 to 0.25), never while the room is at rest */
    if (stage) { stageOpacity(cp <= 0 ? 1 - ss(0, 0.25, U.xfade) : 0); }
    var r = ss(0.35, 0.95, a);
    introH1.style.opacity = 0.5 + 0.5 * r;
    introH1.style.transform = 'translateY(' + (22 * (1 - r)).toFixed(2) + 'px)';
    var n = texNames(); pruneTex([n.b, n.a, n.n]);
    lastP = P; dirty();
  }
  var prox = { p: 0 };
  st = ScrollTrigger.create({
    trigger: hero, start: 'top top', endTrigger: intro, end: 'bottom bottom', scrub: 1.0,
    animation: gsap.to(prox, { p: 1, ease: 'none', duration: 1, onUpdate: function () { applyScroll(prox.p); } }),
    onRefresh: function () { applyScroll(prox.p); }
  });
  /* once the intro block has slid over the canvas the canvas is hidden and stops drawing */
  ScrollTrigger.create({ trigger: page, start: 'top top',
    onEnter: function () { covered = true; dbg.covered = true; canvasOpacity(0); },
    onLeaveBack: function () { covered = false; dbg.covered = false; canvasOpacity(1); dirty(); } });

  /* the entrance */
  var wantSkip = false, started = false, skipQueued = false, l2chars = null;
  /* line 1 leaves; line 2 is left to its owner (holdDom, or js/home-opening-phone.js after the stage opening): a skip
     mid-letters shows the whole line, and it leaves only without the after image (no "right art" over a bare room) */
  function finishDom(d) {
    gsap.to(line1, { opacity: 0, duration: d, ease: 'power2.out', overwrite: true });
    if (!PHONE) {
      if (afterFailed) { gsap.to(line2, { opacity: 0, duration: d, ease: 'power2.out', overwrite: true }); }
      else if (l2chars) { gsap.to(l2chars, { opacity: 1, y: 0, duration: d, ease: 'power2.out', overwrite: true }); }
    }
    gsap.to(cue, { opacity: 1, duration: d, ease: 'power2.out', overwrite: true });
  }
  function skipEntrance() {
    if (entranceDone || skipping) { return; }
    if (!started) { wantSkip = true; return; }
    /* the end state shows the after image: a skip (Escape, or a page that opens scrolled) waits for it */
    if (!afterReady) {
      if (!skipQueued) { skipQueued = true; whenAfter(function () { if (!glDead) { skipEntrance(); } }); }
      return;
    }
    skipping = true;
    if (tl) { tl.kill(); }
    /* no after image: the house brush finishes and the room stays on its before image (bh and bloom 0), no caption */
    var fin = { spread: spreadMax, bh: afterFailed ? 0 : 1, bloom: afterFailed ? 0 : 1.6, scrim: (PHONE || afterFailed) ? 0 : holdK(), bw: 0 };
    for (var i = 0; i < 5; i++) { fin['h' + i] = 1; fin['w' + i] = 0; }
    gsap.killTweensOf(U);
    var done = function () { skipping = false; entranceDone = true; dbg.done = true; U.layerA = 0; dirty(); applyScroll(prox.p); nextWhenIdle(); };
    /* after the phone opening (PHONE.skip) the stage covers the room: the end state is set at once, nothing to animate */
    var now = !!(PHONE && PHONE.skip);
    if (!now) { gsap.to(U, Object.assign(fin, { duration: 0.3, ease: 'power2.out', onUpdate: dirty, onComplete: done })); }
    finishDom(0.3);
    capSet(afterFailed ? null : PAIRS[0].cap);
    if (now) { Object.assign(U, fin); done(); }
  }
  /* Escape, a tap, the wheel, a touch or a scroll skip the entrance (2026-11-28, speed, Track 3: Ron's ruling that a tap
     or a scroll ends the opening; from 2026-09-27 to then only Escape did, and the page was held still). Every screen with
     WebGL now opens on the stage (js/home-opening-phone.js) and boots this script already finished; the full entrance
     below plays only under ?open=1, the old opening kept for testing. */
  function onSkip(e) {
    if (e.type === 'keydown' && e.key !== 'Escape') { return; }
    if (e.type === 'scroll' && (window.pageYOffset || 0) <= 2) { return; }
    ['keydown', 'pointerdown', 'wheel', 'touchstart', 'scroll'].forEach(function (t) { window.removeEventListener(t, onSkip, { passive: true }); });
    skipEntrance();
  }
  ['keydown', 'pointerdown', 'wheel', 'touchstart', 'scroll'].forEach(function (t) { window.addEventListener(t, onSkip, { passive: true }); });

  function startEntrance() {
    started = true; dbg.mode = 'gl';
    computeFit(); buildPasses();
    U.spread = spreadMin;
    U.pair = PAIRS[0]; U.next = PAIRS[1] || null;
    /* a page that opens already scrolled (restored position, a #hash link) skips straight to the end */
    if (wantSkip || (PHONE && PHONE.skip) || (window.pageYOffset || document.documentElement.scrollTop) > 2) { skipEntrance(); return; }
    var lang = body.classList.contains('lang-he') ? 'he' : 'en';
    var e1 = line1.querySelector('[data-l="' + lang + '"]') || line1, e2 = line2.querySelector('[data-l="' + lang + '"]') || line2;
    var n = passes.length, durA = (2.0 + (n - 1) * 0.08) / n;
    var s1 = new SplitText(e1, { type: 'chars', charsClass: 'ch' });
    var s2 = new SplitText(e2, { type: 'chars', charsClass: 'ch' }); l2chars = s2.chars;
    gsap.set(s1.chars.concat(s2.chars), { opacity: 0, y: 10 });
    gsap.set([line1, line2], { opacity: 1 });
    tl = gsap.timeline({ paused: true, onComplete: function () { entranceDone = true; dbg.done = true; U.layerA = 0; dirty(); applyScroll(prox.p); nextWhenIdle(); } });
    for (var i = 0; i < n; i++) {
      var t = 0.30 + i * (durA - 0.08);
      tl.to(U, { ['h' + i]: 1, duration: durA, ease: 'power2.inOut', onUpdate: dirty }, t);
      tl.to(U, { ['w' + i]: 0, duration: 1.2, ease: 'power2.inOut', onUpdate: dirty }, t + durA);
    }
    tl.to(U, { spread: spreadMax, duration: 1.2, ease: 'power2.inOut', onUpdate: dirty }, 0.8);
    tl.to(U, { scrim: 1, duration: 0.4, ease: 'power2.out', onUpdate: dirty }, 1.5);
    tl.to(s1.chars, { opacity: 1, y: 0, duration: 0.7, ease: 'power2.out', stagger: 0.03 }, 1.60);
    tl.to(line1, { opacity: 0, duration: 0.35, ease: 'power2.in' }, 3.00);
    tl.to(U, { scrim: 0, duration: 0.35, ease: 'power2.in', onUpdate: dirty }, 3.00);
    tl.call(function () { capSet(PAIRS[0].cap); }, null, 3.30);
    tl.to(U, { bh: 1, duration: 1.1, ease: 'power3.inOut', onUpdate: dirty }, 3.30);
    tl.to(U, { bw: 0, duration: 1.2, ease: 'power2.inOut', onUpdate: dirty }, 4.40);
    tl.to(U, { bloom: 1.6, duration: 1.0, ease: 'power2.inOut', onUpdate: dirty }, 4.20);
    tl.to(U, { scrim: 1, duration: 0.4, ease: 'power2.out', onUpdate: dirty }, 4.20);
    tl.to(s2.chars, { opacity: 1, y: 0, duration: 0.7, ease: 'power2.out', stagger: 0.03 }, 4.30);
    /* line 2 and the scrim stay up from here (2026-11-29): applyScroll (holdDom, U.scrim) takes them down with the scroll */
    tl.to(cue, { opacity: 1, duration: 0.5, ease: 'power2.out' }, 5.86);
    tl.timeScale(1 / SLOW);
    holdForAfter();
    dbg.t0 = performance.now();
    tl.play();
  }

  /* the after image (2026-11-26). The entrance starts once the before image is in. Nothing it draws before the wall
     stroke samples the after image: the house brush paints the before image only, the wall stroke head (uBH) and the
     bloom (uBloomR) are 0 until 3.30 on the timeline (about 4.3 s in), so the after mix weighs exactly 0, and uSettled
     is off while the house brush layer is on. If the after image is still on its way when the entrance starts,
     everything from 3.30 on (the caption, the wall stroke, the bloom, line 2, the end) is moved far down the timeline:
     the house brush, line 1 and the drying run as usual, and the room then holds, painted, dry and quiet. The moment
     the after image is decoded, that part goes back to 3.30 exactly if the playhead has not reached it yet, or starts
     at the playhead if it is holding. The placeholder is never drawn in its place. */
  var HOLD_T = 3.30, HOLD_GAP = 1e4;
  function holdForAfter() {
    if (!tl || (afterReady && !afterFailed)) { return; }
    var tl0 = tl, held = tl0.getChildren(false, true, true).filter(function (c) { return c.startTime() >= HOLD_T - 1e-6; });
    held.forEach(function (c) { c.__t0 = c.startTime(); c.startTime(c.__t0 + HOLD_GAP); });
    dbg.hold = { armed: true, held: false };
    whenAfter(function () {
      if (tl0 !== tl || glDead) { return; }
      /* the after image failed: the held part never plays (its wall stroke would paint the placeholder); at 3.30, or now
         if the playhead is already there, the entrance closes the way Escape does, on the painted before room */
      if (afterFailed) {
        dbg.hold = { armed: false, failed: true };
        if (tl0.time() >= HOLD_T) { skipEntrance(); } else { tl0.call(function () { if (tl0 === tl) { skipEntrance(); } }, null, HOLD_T); }
        return;
      }
      /* 2 ms ahead of the playhead, so the next tick starts the held part with its callbacks, never inside this one */
      var late = tl0.time() >= HOLD_T ? tl0.time() + 0.002 - HOLD_T : 0;
      held.forEach(function (c) { c.startTime(c.__t0 + late); });
      dbg.hold = { armed: false, held: late > 0, heldFor: late * SLOW };
    });
  }

  /* the start gate (2026-11-26): the before image of the first room only. The after image loads beside it (its preload
     has low priority, the before image's high) and is waited for only where it is drawn (holdForAfter, skipEntrance).
     No wait for the fonts any more: they are preloaded with font-display swap, line 1 first shows 1.6 s into the
     timeline (about 2.1 s), and SplitText splits by characters only, which measures nothing. A failed image counts as
     arrived, as before (the placeholder stands in). Once both are in, the next room loads (loadNext); the rooms after
     it follow when the entrance ends (loadRest). */
  var first = vr(PAIRS[0]);
  /* the phone opening gave up on the after image (PHONE.noAfter): it is not waited for here either */
  if (PHONE && PHONE.noAfter) { afterFailed = dbg.afterFailed = true; afterIn(); }
  var gotBefore = loadImg(first.b), gotAfter = afterFailed ? Promise.resolve(null) : loadImg(first.a);
  gotAfter.then(function (im) { if (!im && !afterReady) { afterFailed = dbg.afterFailed = true; } afterIn(); });
  gotBefore.then(function () {
    if (glDead) { return; }
    startEntrance();
  });
  /* the watchdog (2026-11-26): a first-room request that never answers and never fails would leave the entrance
     waiting for good. WATCHDOG ms after this script runs: if the before
     image is still not in, nothing has been painted, so the page falls back to the static figures (goStatic). If the
     before image is in but the after image is not, the after image counts as failed, the same path as an image error
     (every waiter is released, the placeholder stands in), and an entrance already holding at 3.30 closes the way
     Escape does, in 0.3 s. Either image arriving later only fills its texture (loadImg); nothing else waits on it. */
  var WATCHDOG = 8000;
  setTimeout(function () {
    if (glDead) { return; }
    if (!started) { dbg.watchdog = 'before'; goStatic('watchdog'); return; }
    if (afterReady) { return; }
    dbg.watchdog = 'after';
    afterFailed = dbg.afterFailed = true;
    afterIn();
    if (tl && !entranceDone && !skipping && tl.time() >= HOLD_T) { skipEntrance(); }
    loadNext();
  }, WATCHDOG);
})();
