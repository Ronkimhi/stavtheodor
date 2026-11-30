/* The art lighting planner (stavtheodor.com, 2026-11-29; from the r1b prototype). One planner per page, inside the
   server-rendered block from lighting.py ([data-lp]). The page already shows the answer, the default numbers, the
   worked examples and the brief as text; this script makes them live. It is loaded by the block's own small loader on
   the first touch of the planner, or when the planner scrolls into view, or at once when the address carries a setup.
   Data comes from data-data, js/lighting-data.js (written by lighting.py from content/lighting/), images are binary WebP from
   /images/lighting/. Every visitor string comes from the two-language table; both twins of every slot are kept
   current, so the site's language switch needs nothing from here but a redraw of the drawings. No library. */
(function () {
  'use strict';
  var root = document.querySelector('[data-lp]');
  if (!root || root.__lpOn) return;
  root.__lpOn = true;
  var D2R = Math.PI / 180;
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function rh(x) { return Math.round(x * 2) / 2; }                     /* nearest half, halves up (lighting.py does the same) */
  function nIn(x) { var r = rh(x); return r % 1 === 0 ? r.toFixed(0) : r.toFixed(1); }
  function cm(x) { return Math.round(x * 2.54); }
  function nFt(ft) { return ft % 1 === 0 ? ft.toFixed(0) : ft.toFixed(1); }
  var $ = function (s, r) { return (r || root).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || root).querySelectorAll(s)); };
  var LANGS = ['en', 'he'];
  function curLang() { return document.body.classList.contains('lang-he') || document.documentElement.lang === 'he' ? 'he' : 'en'; }

  var DATA, STR, RULES, SPACES, WORKS, IMG, CANON;
  function T(k, v, L) {
    var s = (STR[L] && STR[L][k] != null) ? STR[L][k] : (STR.en[k] != null ? STR.en[k] : k);
    if (v) s = s.replace(/\{(\w+)\}/g, function (m, n) { return v[n] != null ? v[n] : m; });
    return s;
  }
  function U(k, v, L) { return T(k, v, L); }
  function inCm(x, L) { return U('u_in_cm', { n: nIn(x), cm: cm(x) }, L); }
  function ftCm(ft, L) { return U('u_ft_cm', { n: nFt(ft), cm: Math.round(ft * 30.48) }, L); }
  function ftT(ft, L) { return U('u_ft', { n: nFt(ft) }, L); }
  function by(w, h, L) { return U('u_by', { w: nIn(w), h: nIn(h) }, L); }
  function twin(fn) { return { en: fn('en'), he: fn('he') }; }
  /* a slot holds an English and a Hebrew twin; write both, so the switch shows the right one at once */
  function setSlot(name, tw, html) {
    $$('[data-slot="' + name + '"]').forEach(function (el) {
      LANGS.forEach(function (L) {
        var t = el.querySelector('[data-l="' + L + '"]');
        if (!t) { t = document.createElement('span'); t.setAttribute('data-l', L); t.setAttribute('lang', L); if (L === 'he') t.setAttribute('dir', 'rtl'); el.appendChild(t); }
        if (html) t.innerHTML = tw[L]; else t.textContent = tw[L];
      });
    });
  }

  var stage = $('[data-lp-stage]'), cv = $('[data-lp-cv]'), fb = $('[data-lp-plate]'), track = $('[data-lp-track]');
  var A_MIN = 10, A_MAX = 60;
  var st = { space: null, work: null, angle: 30, fx: 'ceiling', ba: false, split: 0.5, beam: 'auto', surf: 'auto', ceilFt: null, scale: 1, power: null, day: false };
  var tday = 0, todFrom = 0, todTo = 0, todStart = 0, raf = 0, touched = false, ready = false;
  var gl = null, prog = null, U_ = {}, PREP = null, own = null, lay = null, artTex = null, nrmTex = null, catchTex = null, forceMode = -1;
  var sp = null, noGL = false, DBG = { noShadow: false }, artInfo = null;
  window.__lp = { ready: false, err: null, errors: [] };

  /* ---------- loading: binary images, same origin ---------- */
  var imgCache = {};
  function loadImg(src) {
    if (imgCache[src]) return imgCache[src];
    imgCache[src] = new Promise(function (res, rej) {
      var i = new Image(); i.decoding = 'async';
      i.onload = function () { (i.decode ? i.decode() : Promise.resolve()).then(function () { res(i); }, function () { res(i); }); };
      i.onerror = function () { delete imgCache[src]; rej(new Error('image failed ' + src)); }; i.src = src;
    });
    return imgCache[src];
  }
  function plateSrc(s, k) { return IMG + 'spaces/' + s.id + '/' + k + '.webp'; }
  function platesOf(s, keys) {
    keys = keys.filter(function (k) { return s.plates[k]; });
    return Promise.all(keys.map(function (k) { return loadImg(plateSrc(s, k)); })).then(function (a) { var o = {}; keys.forEach(function (k, i) { o[k] = a[i]; }); return o; });
  }
  function workImg(w) { return loadImg(IMG + 'art/' + w.slug + '.webp'); }
  var EXT = {};
  function extentOf(img, key) {
    if (key && EXT[key]) return EXT[key];
    var W = 256, H = Math.max(1, Math.round(256 * (img.naturalHeight || img.height) / (img.naturalWidth || img.width))), c = document.createElement('canvas'); c.width = W; c.height = H;
    var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, W, H); var d = x.getImageData(0, 0, W, H).data, x0 = W, x1 = -1, y0 = H, y1 = -1;
    for (var yy = 0; yy < H; yy++) for (var xx = 0; xx < W; xx++) if (d[(yy * W + xx) * 4 + 3] > 128) { if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
    var e = x1 < 0 ? [0, 0, 1, 1] : [x0 / W, y0 / H, (x1 + 1 - x0) / W, (y1 + 1 - y0) / H];
    if (key) EXT[key] = e; return e;
  }
  function workNrm(w) { return loadImg(IMG + 'art/' + w.slug + '-n.webp'); }

  /* ---------- the numbers: one distance function for every readout ---------- */
  var ZK = { tooClose: 'wrong', close: 'risky', good: 'good', far: 'risky', tooFar: 'wrong' };
  var ZC = { good: '#8FB89A', risky: '#D9A25B', wrong: '#C8644E' };
  function zoneOf(a) { if (a < 20) return 'tooClose'; if (a < 25) return 'close'; if (a <= 35) return 'good'; if (a <= 45) return 'far'; return 'tooFar'; }
  function zoneName(z, L) { return T('z_' + ZK[z], null, L); }
  function whyKey(z, sf) {
    if (z === 'far' || z === 'tooFar') return 'why_' + z + '_' + (sf === 'glazed' ? 'glazed' : sf === 'varnished' ? 'varnished' : 'matte');
    return 'why_' + z;
  }
  function ceilNow() { return st.ceilFt || sp.ceilingFt; }
  function pCenter() { return sp.printCenterIn || RULES.geometry.art_center_in; }   /* the printed center: 57 in, or the space's own with its reason (lighting.py center_of) */
  function dropIn() { return Math.max(18, ceilNow() * 12 - pCenter() - (sp.fixtureDropIn || 0)); }   /* printed: the guide's 57 in center, never the plate's (I7, 2026-11-29) */   /* lighting.py drop_of: ceiling less center less any fixture drop; the visitor's ceiling moves the fixture, not the work */
  function distOf(a) { return Math.tan(a * D2R) * dropIn(); }
  function picAvail() { return !!(sp && sp.plates.picGood); }
  /* the spaces with a photographed picture light, named from the data (none held), for note_pic_only */
  function picSpaces(L) {
    var held = DATA.held || [], ids = DATA.order.filter(function (id) { return SPACES[id].plates.picGood && held.indexOf(id) < 0; });
    var w = ids.map(function (id) { return (L === 'he' ? 'ב' : '') + SPACES[id]['where_' + L]; });
    var last = w.pop(), s = w.length ? w.join(', ') + (L === 'he' ? ' ו' : ' and ') + last : (last || '');
    return { spaces: s };
  }
  /* where the light hangs below the ceiling (the two-story space), its height is printed after the ceiling, as in the table */
  function lightRow(m, L) {
    if (!sp.fixtureDropIn) return '';
    var h = pCenter() + m.drop, t = U('u_light_h', { n: nIn(h), cm: cm(h), d: nIn(m.drop) }, L) + ', ' + U('u_light_drop', { s: nIn(sp.fixtureDropIn) }, L);
    return ' ' + T('th_light', null, L) + ': ' + t + '.';
  }
  function picMax() { return RULES.picture_light.width_max_pct / 100; }   /* half to two thirds of the work's width (makers' rule) */
  function picMode() { return st.fx === 'picture' && picAvail(); }
  function picHeld() { var h = RULES && RULES.picture_light && RULES.picture_light.swap_held_in; return !!(picMode() && h && h.indexOf(sp.id) >= 0 && photoHere() && !DBG.noHold); }   /* DBG.noHold: the checks look at the held swaps */
  function powerNow() { return st.power || sp.power; }
  function powerName(id, L) { var c = RULES.power.choices[id]; return c ? c[L] : id; }

  function readout() {
    if (!sp || !STR) return;
    var a = Math.round(st.angle), z = zoneOf(a), sf = surfOf(workBySlug(st.work));
    if (picMode()) {
      setSlot('zname', twin(function (L) { return T('z_pic', null, L); })); root.style.setProperty('--lp-zc', ZC.good);
      setSlot('big', twin(function (L) { return T('pic_big', null, L); }));
      setSlot('dist', twin(function (L) { return T('pic_dist', null, L); }));
      setSlot('why', twin(function (L) { return T('why_pic', null, L); }));
    } else {
      setSlot('zname', twin(function (L) { return zoneName(z, L); })); root.style.setProperty('--lp-zc', ZC[ZK[z]]);
      setSlot('big', twin(function (L) { return T('big_angle', { a: a }, L); }));
      setSlot('dist', twin(function (L) { return T('dist', { d: inCm(distOf(a), L) }, L); }));
      setSlot('why', twin(function (L) { return T(whyKey(z, sf), null, L); }));
    }
    setSlot('pwline', twin(function (L) { return T(picMode() ? 'pwline_pic' : 'pwline_ceil', { p: powerName(powerNow(), L) }, L); }));
    var pc = (st.angle - A_MIN) / (A_MAX - A_MIN) * 100;
    $('.lp-fill').style.width = pc + '%'; $('.lp-thumb').style.left = pc + '%'; var hn = $('[data-lp-hint]'); if (hn) hn.style.left = pc + '%';
    track.classList.toggle('off', !!picMode());
    track.setAttribute('aria-valuenow', String(a));
    track.setAttribute('aria-valuetext', T('slider_text', { a: a, zone: zoneName(z, curLang()).toLowerCase() }, curLang()));
    if (noGL) plateStill();
    briefSoon(); urlSoon();
  }

  /* ---------- how the light moves with the angle; pixel offsets are the apartment's, scaled by each plate's inches ---------- */
  var BEAM_AUTO = 30;
  function bAuto() {
    /* Beam on Auto, for a work other than the one photographed: cap the beam at the work's diagonal plus 12 in, so a
       smaller work does not uncover the hot pool the photographed work hid (art director, fix 2) */
    if (!lay || lay.photo || !lay.sizeIn) return 1;
    var d = Math.hypot(lay.sizeIn[0], lay.sizeIn[1]) + 12, d0 = Math.hypot(sp.work.sizeIn[0], sp.work.sizeIn[1]) + 12;
    return 1;   /* round 2: the wall beside a swap must match the photograph, so the beam keeps its width; the hidden core is capped where the wall is built */
  }
  function params(a, beam) {
    var t = clamp((30 - a) / 20, 0, 1), u = clamp((a - 30) / 30, 0, 1), k = sp.pxPerIn / 9.88 * sp.poolScale;
    var auto = beam === 'auto', b = auto ? bAuto() : clamp(+beam / BEAM_AUTO, 0.4, 2.2), ba = auto ? 1 : b;   /* auto: narrower, not hotter */
    return {
      sx: Math.pow(0.55, t) * Math.pow(2.2, u) * b, su: (1 + 1.7 * t) * (1 + 1.8 * u) * b, sd: (1 - 0.3 * t) * (1 + 0.9 * u) * b,
      dy: (-235 * t + 60 * u) * k, pk: (1 + 1.1 * t) * (1 - 0.32 * u), ga: (1 - 0.12 * t) * (1 - 0.64 * u) / Math.pow(ba, 1.3), gb: (1 - 0.4 * t) * (1 - 0.35 * u) / Math.pow(ba, 0.6),
      bs: (1 + 0.35 * t) * Math.pow(2.0, u) * Math.sqrt(b), bsy: (1 + 0.5 * t) * (1 + 1.0 * u) * Math.sqrt(b), bdy: -260 * t * k
    };
  }
  var IDP = { sx: 1, su: 1, sd: 1, dy: 0, pk: 1, ga: 1, gb: 1, bs: 1, bsy: 1, bdy: 0 };
  /* the same pool the shader draws, on the CPU, for the falloff match (fix 7) */
  function poolJS(X, Y, P) {
    var f = sp.pool, y = Math.min(Y, sp.floorY), dx = Math.abs(X - f.cx), dy = y - (f.cy + P.dy), wy = dy < 0 ? f.wu * P.su : f.wd * P.sd, pw = f.pw * P.pk;
    var core = f.A * P.ga * Math.exp(-0.5 * Math.pow(dx / (f.wx * P.sx), pw) - 0.5 * Math.pow(Math.abs(dy) / wy, pw));
    var hx = (X - f.cx) / (f.bx * P.bs), hy = (y - f.bcy - P.bdy) / (f.by * P.bsy);
    return core + f.B * P.gb * Math.exp(-0.5 * hx * hx - 0.5 * hy * hy);
  }
  /* syn: a picture light drawn by the engine for a work other than the one photographed (fix 10) */
  function picSyn() { return picMode() && curMode() === 1; }
  function synBar() {
    var b = lay && lay.box ? lay.box : sp.work.box;
    return { cx: b[0] + b[2] / 2, y: b[1] - 3 * sp.pxPerIn, w: b[2] * 0.6 };
  }
  function lampOf(a) {
    if (picMode()) {
      if (picSyn()) { var B = synBar(); return { x: B.cx, y: B.y, out: 7 }; }
      var w = lay && lay.box ? lay.box : sp.work.box;
      var pb = sp.picBar; return { x: pb ? pb[0] : w[0] + w[2] / 2, y: pb ? pb[1] : w[1] - 5 * sp.pxPerIn, out: 7 };
    }
    /* round 4: the lamp stands where its beam lands across the wall (the fitted pool's center), not where the fixture appears in
       the photograph: in office and two-story the camera's perspective puts the head 35 and 15 in to one side, which cast
       every swap's shadow sideways instead of down */
    return { x: sp.pool && sp.pool.cx ? sp.pool.cx : sp.fixturePx[0], y: sp.fixturePx[1], out: Math.tan(clamp(a, 5, 80) * D2R) * sp.dropIn };
  }
  /* glare check, as in the P1 planner: mirror the lamp in the wall; where the line from it to the eye crosses the wall is where it shows */
  function glareOf(a, box, sizeIn) {
    var L = lampOf(a), eye = sp.eyeIn, d = 72;
    var lampH = picMode() ? sp.artCenterIn + sizeIn[1] / 2 + 3 : ceilNow() * 12 - (sp.fixtureDropIn || 0);   /* the light's real height on this plate, as before the 57 in print rule */
    var lx = picMode() ? 7 : L.out;
    var y = lampH + (eye - lampH) * (lx / (lx + d));
    var bot = sp.artCenterIn - sizeIn[1] / 2, top = sp.artCenterIn + sizeIn[1] / 2;
    var cy = box[1] + box[3] / 2;
    var py = cy - (y - sp.artCenterIn) * sp.pxPerIn;
    var near = clamp(1 - Math.max(bot - y, y - top, 0) / 4, 0, 1);
    return { y: y, hit: y >= bot && y <= top, py: py, px: L.x, near: near, eye: eye, d: d };
  }

  /* ---------- the compositor ---------- */
  var VS = '#version 300 es\nin vec2 aP;out vec2 vUv;void main(){vUv=vec2(aP.x*.5+.5,.5-aP.y*.5);gl_Position=vec4(aP,0.,1.);}';
  var FS = [
    '#version 300 es', 'precision highp float;', 'in vec2 vUv;out vec4 o;',
    'uniform sampler2D tGood,tOff,tDay,tCatch,tF0,tF1,tF2,tArt,tNrm,tOrig,tGP,tOP,tDP,tAmb;',
    'uniform vec2 PL;uniform vec4 uCrop;uniform vec3 uCw;uniform float uOffW;',
    'uniform vec4 uF1;uniform vec4 uF2;uniform vec3 uF3;',
    'uniform vec4 uPa[6];uniform vec4 uLa[2];uniform vec4 uGa[2];uniform float uSplit;',
    'uniform float uDay;uniform vec4 uWall;uniform float uSofa;',
    'uniform vec3 uDA[6];uniform vec3 uDK;',
    'uniform int uMode;uniform vec4 uPatch;uniform vec4 uOrigR;',
    'uniform vec4 uWB;uniform vec3 uGain;uniform float uPpi,uRel,uGloss,uArtLod;',
    /* the art director's fixes (2026-11-29): shadow, edge, falloff, day pool, clamp, grain, softness, picture light, catchlights */
    'uniform vec4 uShadow;uniform float uEdge,uGrad,uDayPool,uClampBelow,uLodBias,uGrain,uTexS,uPpd,uShoulder;',
    'uniform vec4 uSyn;uniform vec3 uSynA;uniform vec3 uSynL;uniform vec4 uCatch;uniform float uLow,uRim,uPwMax;uniform vec4 uHole;uniform vec3 uGainD;uniform vec4 uCord;',
    'float lum(vec3 c){return dot(c,vec3(.2126,.7152,.0722));}',
    'vec3 enc(vec3 c){c=clamp(c,0.,1.);return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(vec3(.0031308),c));}',
    'vec3 encU(vec3 c){c=max(c,0.);return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(vec3(.0031308),c));}',
    'float pool(vec2 q,vec4 a,vec4 b,vec2 c){',
    ' float dx=abs(q.x-uF1.y), dy=q.y-(uF1.z+a.w);',
    ' float wy=dy<0.?uF2.x*a.y:uF2.y*a.z; float pw=min(uF2.z*b.x,uPwMax);',
    ' float core=uF1.x*b.y*exp(-.5*pow(dx/(uF1.w*a.x),pw)-.5*pow(abs(dy)/wy,pw));',
    ' float hx=(q.x-uF1.y)/(uF3.x*b.w), hy=(q.y-uF3.z-c.y)/(uF3.y*c.x);',
    ' return core+uF2.w*b.z*exp(-.5*hx*hx-.5*hy*hy);}',
    'float inb(vec2 u){return step(0.,u.x)*step(u.x,1.)*step(0.,u.y)*step(u.y,1.);}',
    /* the work's own extent inside its image (the cutouts carry uneven margins): the box maps to it, so a tondo stays round */
    'uniform vec4 uAUV,uShBox,uPicM; uniform float uSharp,uShMode; vec2 AU(vec2 u){return uAUV.xy+clamp(u,0.,1.)*uAUV.zw;}',
    'vec3 dayA(vec2 p){vec2 s=p/1000.;return max(uDA[0]+uDA[1]*s.x+uDA[2]*s.y+uDA[3]*s.x*s.x+uDA[4]*s.y*s.y+uDA[5]*s.x*s.y,vec3(.04));}',
    'float hash(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}',
    /* the drawn picture light: a wash from the bar, flat to d1 below it, then falling 3:1 over the work; a little spill above */
    'float synShape(vec2 p){ float d=p.y-uSyn.y, hw=uSyn.z*.5, dx=abs(p.x-uSyn.x), dd=max(d,0.);',
    ' float sx=.32*hw+.4*dd; float hor=exp(-.5*pow(max(dx-hw*.75,0.)/sx,2.));',
    ' float v=d<0.?.28*exp(d/(1.1*uSynL.z)):(d<uSynL.y?1.:exp(-(d-uSynL.y)/uSynL.x));',
    ' return hor*v;}',
    'void main(){',
    ' vec2 uv=uCrop.xy+vUv*uCrop.zw; vec2 p=uv*PL;',
    ' int si=(uSplit>=0.&&vUv.x>uSplit)?1:0;',
    ' vec4 P1=uPa[si*3],P2=uPa[si*3+1],P3=uPa[si*3+2],LA=uLa[si],GA=uGa[si];',
    ' vec3 g=texture(tGood,uv).rgb, f=texture(tOff,uv).rgb, dd=texture(tDay,uv).rgb;',
    ' vec3 M=max(g-f,0.), D=g-f;',
    ' vec2 q=vec2(p.x,min(p.y,uSofa));',
    ' float E=pool(q,vec4(1.,1.,1.,0.),vec4(1.,1.,1.,1.),vec2(1.,0.));',
    ' float E2=pool(q,P1,P2,P3.xy);',
    /* fix 2: under a swapped work the wall is never brighter than the light at the work's bottom edge */
    ' float R=smoothstep(uWall.x,uWall.x+24.,p.x)*(1.-smoothstep(uWall.y-24.,uWall.y,p.x))*smoothstep(uWall.z,uWall.z+18.,p.y)*(1.-smoothstep(uWall.w-40.,uWall.w,p.y));',
    ' E2=mix(E,E2,R);',
    ' vec3 night;',
    ' if(E2<=E){ night=f+D*(E2/max(E,1e-4)); }',
    ' else {',
    '  float lk=mix(lum(uCw)*clamp(lum(f)/uOffW,0.,2.),lum(M)/max(E,1e-4),smoothstep(.04,.16,E));',
    '  float lg=lum(g); vec3 ch=mix(uCw,g/max(lg,1e-4),smoothstep(.004,.03,lg));',
    '  night=g+ch*lk*(E2-E);',
    ' }',
    ' vec2 fu=(p-uPatch.xy)/(uPatch.zw-uPatch.xy); float inP=inb(fu);',
    ' vec3 Lo=texture(tF0,fu).rgb;',
    /* fix 10: the drawn picture light on the wall (its spill, scaled by the wall's own texture) */
    /* fix 10, round 3: the photographed picture light (empty wall, light on minus light off) moved to the swap's top and scaled to its width */
    ' vec3 pdL=vec3(0.); if(uSyn.w>0.){ vec2 pu2=(uPicM.xy+(p-uPicM.zw)/uSyn.z)/PL;',
    /* round 4: the room is the picture-light photograph itself; the bar (sharp) and its wash (smooth) move to the swap's top */
    '  vec4 Wa=texture(tOP,uv); vec3 W1=Wa.rgb, W2=texture(tOP,pu2).rgb; vec2 m1=texture(tDP,uv).rg, m2=texture(tDP,pu2).rg;',
    '  vec3 e1=texture(tGP,uv).rgb, e2=texture(tGP,pu2).rgb, n1=texture(tOrig,uv).rgb, n2=texture(tOrig,pu2).rgb;',
    /* the wall with the bar's light taken off is never darker than the same wall with the light off (f, empty-off) */
    /* the wash comes off where it was photographed exactly, pixel by pixel (the plate less the lamp-off plate less the room), under its soft window; the moved copy is the smooth one */
    '  vec3 b1=mix(e1,n1,m1.g); night=mix(b1,b1-max(b1-f-texture(tAmb,uv).rgb,0.)*Wa.a+W2,m1.r)+(e2-n2)*m2.g; pdL=max(W2,vec3(0.)); }',
    ' vec2 hc0=vec2(uHole.x+uHole.z,uHole.y+uHole.w)*.5, hh0=vec2(uHole.z-uHole.x,uHole.w-uHole.y)*.5; vec2 dq0=abs(p-hc0)-hh0; float inH0=1.-smoothstep(-40.,40.,max(dq0.x,dq0.y));',
    ' vec3 Ad=dayA(p), KE=uDK*E, KE2=uDK*E2;',
    /* fix 2: by day a swapped work keeps a quarter of the pool, on the wall and below it alike (no mask, no edge) */
    ' vec3 dayCut=vec3(1.);',
    ' float rat=clamp(E2/max(E,1e-4),0.,6.);',
    ' vec3 c; float artA=0.;',
    ' float ppd=max(uPpd,.25);',
    /* fix 12: on glaze, the lamp is a small sharp catchlight, never a veil */
    ' float spark=0.; if(GA.w>0.){ float dl=length(p-GA.xy); spark=(1.-smoothstep(GA.z-ppd,GA.z+ppd,dl))*GA.w; }',
    ' if(uMode==0){',
    '  vec3 day=mix(dd,dd*(Ad+KE2)/(Ad+KE),R);',
    '  night=max(night,0.);',
    '  vec2 au0=(p-uWB.xy)/uWB.zw;',
    '  if(uCatch.w>0.&&inb(au0)>0.){ float k=texture(tCatch,AU(au0)-uCatch.xy).r; night+=vec3(1.,.95,.86)*k*uCatch.z*clamp(lum(M)*3.,0.,1.); }',
    '  night+=vec3(1.,.95,.86)*spark*inb((p-uOrigR.xy)/(uOrigR.zw-uOrigR.xy));',
    '  c=mix(night,day,uDay);',
    ' } else {',
    '  vec2 au=(p-uWB.xy)/uWB.zw;',
    '  float ia=inb(au);',
    '  float al=uMode==2?ia:texture(tArt,AU(au)).a*ia;',
    /* fix 4: the work's shadow, cast from the lamp: 0.55 at contact to 0.15 at its end, blur 1 to 4 px, and a contact line */
    '  float s=0.;',
    '  if(uShadow.x>0.&&al<1.){',
    '   vec2 dv=p-LA.xy; float Lp=length(dv)*LA.w/(1.+LA.w);',
    '   if(uShMode>.5&&p.x>uShBox.x&&p.x<uShBox.z&&p.y>uShBox.y&&p.y<uShBox.w){',
    /* an irregular work: one cast silhouette at three quarters of its depth, its penumbra growing with the throw, and a soft contact shade */
    /* round 4: the penumbra grows with the throw but never past 1.5 in, and the shade thins along it, so a deep work at a steep angle casts one shadow about depth / tan(angle) long, not a grey veil over the wall */
    '    vec2 ak=(LA.xy+dv/(1.+.75*LA.w)-uWB.xy)/uWB.zw; float pen=clamp(Lp*.25,2.*ppd,1.5*uPpi);',
    '    float ok=length(max(abs(ak-.5)-.5,0.)*uWB.zw), oa=length(max(abs(au-.5)-.5,0.)*uWB.zw);',
    '    float a=textureLod(tArt,AU(clamp(ak,0.,1.)),uArtLod+log2(max(pen,1.))).a*exp(-ok/max(pen,1.));',
    '    float ao=textureLod(tArt,AU(clamp(au,0.,1.)),uArtLod+log2(max(5.*ppd,1.))).a*exp(-oa/max(5.*ppd,1.));',
    '    s=max(a*.5*(1.-.55*clamp(Lp/(16.*uPpi),0.,1.)),ao*.4);',
    '   } else if(p.x>uShBox.x&&p.x<uShBox.z&&p.y>uShBox.y&&p.y<uShBox.w){',
    /* g4: the penumbra grows along the throw (a lamp is not a point), up to 1.5 in at the shadow's far edge, so the far edge is soft, never a straight line */
    '    for(int k=1;k<=48;k++){ float fr=float(k)/48.; float bl=max(max(mix(1.,4.,fr)*ppd,Lp/48.*1.5),min(1.5*uPpi,.2*fr*Lp));',
    /* sampled half a blur further in, so the blurred edge meets the work: the contact stays the darkest part */
    '     float fs=min(1.,fr+.5*bl/max(Lp,1.)); vec2 ak=(LA.xy+dv/(1.+fs*LA.w)-uWB.xy)/uWB.zw; if(inb(ak)<=0.) continue;',
    '     float a=textureLod(tArt,AU(ak),uArtLod+log2(max(bl,1.))).a;',
    '     s=max(s,a*mix(uShadow.y,uShadow.z,fr)); } }',
    '   float fc=clamp(uShadow.w*ppd/max(Lp,1.),0.,1.); vec2 pc=LA.xy+dv/(1.+fc*LA.w); vec2 ac=(pc-uWB.xy)/uWB.zw;',
    '   s=max(s,texture(tArt,AU(ac)).a*inb(ac)*.6);',
    '   vec2 eb=min(p-uShBox.xy,uShBox.zw-p); s*=smoothstep(0.,.15*min(uShBox.z-uShBox.x,uShBox.w-uShBox.y),min(eb.x,eb.y));',
    '   s*=1.-al;',
    '  }',
    '  float wm=R*(1.-smoothstep(uSofa-8.,uSofa+8.,p.y));',
    '  night=max(night,0.)*(1.-s*wm);',   /* a multiply, as specified: 0.55 at contact to 0.15 at the end */
    '  vec3 day=dayCut*mix(dd,dd*(Ad+KE2*(1.-.7*s*wm))/(Ad+KE),R);',
    '  c=mix(night,day,uDay);',
    /* fix 3: a canvas shows its side as a thin edge along the top only, shaded to 0.6 of its face */
    '  float lip=0.; if(uEdge>0.){ float dy=uWB.y-p.y; lip=step(0.,dy)*step(dy,uEdge*ppd)*step(0.,au.x)*step(au.x,1.); }',
    '  if(al>0.||lip>0.){',
    '   vec2 aus=lip>0.&&al<=0.?vec2(au.x,.004):au;',
    '   vec3 lf=texture(tF1,fu).rgb, Ld=texture(tF2,fu).rgb;',
    '   vec3 rho; float shade=1., occ=1.; vec3 spec=vec3(0.);',
    '   float lod=uArtLod+uLodBias;',
    '   vec3 rhoD=vec3(0.);',
    '   if(uMode==2){ rho=texture(tOrig,(p-uOrigR.xy)/(uOrigR.zw-uOrigR.xy)).rgb; rhoD=rho; }',
    '   else {',
    '    vec3 tx=textureLod(tArt,AU(aus),lod).rgb; vec3 tb=textureLod(tArt,AU(aus),lod+1.6).rgb; tx=max(tx+uSharp*(tx-tb),vec3(0.)); rho=tx*uGain; rhoD=tx*uGainD;',   /* no per-channel clip: the gain is relative to the wall, and a clipped channel shifts the color (fix 1) */
    '    vec4 nr=textureLod(tNrm,AU(aus),lod); vec3 n=normalize(nr.xyz*2.-1.); float h=nr.a;',
    '    vec3 L=normalize(vec3((LA.x-p.x)/uPpi,(p.y-LA.y)/uPpi,max(LA.z,.5)));',
    '    vec3 Lr=normalize(vec3(0.,.45,1.));',
    '    float r=(max(dot(n,L),0.)/L.z)/max(dot(n,Lr)/Lr.z,.25);',
    '    float graze=clamp((1.-L.z)*1.6,0.,1.);',
    '    shade=mix(1.,clamp(r,.3,1.8),uRel*mix(.35,.75,graze));',
    '    occ=1.+uRel*(.2+.45*graze)*(h-.5)*1.2;',
    '    vec3 H=normalize(L+vec3(0.,-.15,1.));',
    '    spec=uCw*pow(max(dot(n,H),0.),160.)*uGloss*.35*h;',
    '   }',
    /* fix 7: the pool falls off down the work as it does on the wall; fix 10: or the drawn picture light lights it */
    '   vec3 lamp=uSyn.w>0.?pdL:lf*rat*pow(uGrad,.5-clamp(au.y,0.,1.));',
    '   vec3 illN=Lo*mix(1.,occ,.5)+lamp*shade*occ;',
    '   vec3 illD=dayCut*Ld*(Ad+KE2*shade*occ)/(Ad+KE)*mix(1.,occ,.5);',
    '   vec3 col=mix(rho*illN,rhoD*illD,uDay)+spec*lum(lamp)*(1.-.6*uDay);',
    /* fix 9: the photo\'s own grain on the work */
    '   col*=1.+uGrain*(hash(floor(p*uTexS))-.5)*3.46;',
    '   if(uCatch.w>0.){ float k=texture(tCatch,AU(au)-uCatch.xy).r; col+=vec3(1.,.95,.86)*k*uCatch.z*clamp(lum(lamp)*3.,0.,1.)*(1.-uDay); }',
    '   col+=vec3(1.,.95,.86)*spark*(1.-uDay);',
    '   if(lip>0.&&al<=0.){ col*=.6; c=mix(c,col,lip); } else c=mix(c,col,al);',
    '   artA=max(al,lip);',
    '  }',
    ' }',
    ' float mx=max(c.r,max(c.g,c.b));',
    ' vec3 cw=mix(c,vec3(mx),clamp((mx-1.)*.8,0.,.4));',
    ' vec3 e=enc(cw)*255.;',
    /* fix 8: on the work, a filmic shoulder from 200 to at most 245, on the brightest channel, the others in proportion,
       so a saturated color keeps its hue instead of clipping one channel (fix 1) */
    ' if(uShoulder>0.&&artA>0.){ vec3 eu=encU(c)*255.; float m=max(eu.r,max(eu.g,eu.b)); if(m>200.){ float m2=200.+45.*(1.-exp(-(m-200.)/45.)); eu*=m2/m; } e=mix(e,eu,artA); }',
    ' if(uCord.w>0.&&p.y>uCord.y&&p.y<uCord.z){ float k=1.-smoothstep(uCord.w*.5-ppd*.5,uCord.w*.5+ppd*.5,abs(p.x-uCord.x)); e=mix(e,e*.84,k); }',
    ' o=vec4(clamp(e/255.,0.,1.),1.);',
    '}'
  ].join('\n');

  function shd(type, src) {
    var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  var UNIT = { tGood: 0, tOff: 1, tDay: 2, tCatch: 3, tF0: 4, tF1: 5, tF2: 6, tArt: 7, tNrm: 8, tOrig: 9, tGP: 10, tOP: 11, tDP: 12, tAmb: 13 };
  function texFrom(unit, src, w, h, kind) {
    var t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    if (kind === 'f16') gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.FLOAT, src);
    else if (kind === 'lin8') { if (w) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, src); }
    else if (w) gl.texImage2D(gl.TEXTURE_2D, 0, gl.SRGB8_ALPHA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.SRGB8_ALPHA8, gl.RGBA, gl.UNSIGNED_BYTE, src);
    if (kind === 'srgb') { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); }
    else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  function texLinMip(unit, img) {
    var t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  function bind(name, t) { gl.activeTexture(gl.TEXTURE0 + UNIT[name]); gl.bindTexture(gl.TEXTURE_2D, t); }
  var DUMMY = null;
  function initGL() {
    gl = cv.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false, alpha: false, premultipliedAlpha: false });
    if (!gl) throw new Error('no webgl2');
    prog = gl.createProgram();
    gl.attachShader(prog, shd(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, shd(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    var b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(prog, 'aP'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    for (var n in UNIT) gl.uniform1i(gl.getUniformLocation(prog, n), UNIT[n]);
    ['PL', 'uCrop', 'uCw', 'uOffW', 'uF1', 'uF2', 'uF3', 'uPa', 'uLa', 'uGa', 'uSplit', 'uDay', 'uWall', 'uSofa', 'uDA', 'uDK', 'uMode', 'uPatch', 'uOrigR',
      'uWB', 'uGain', 'uPpi', 'uRel', 'uGloss', 'uArtLod', 'uShadow', 'uEdge', 'uGrad', 'uDayPool', 'uClampBelow', 'uLodBias', 'uGrain', 'uTexS', 'uPpd', 'uShoulder',
      'uSyn', 'uSynA', 'uSynL', 'uCatch', 'uLow', 'uRim', 'uHole', 'uPwMax', 'uGainD', 'uCord', 'uAUV', 'uShBox', 'uSharp', 'uPicM', 'uShMode'].forEach(function (n) { U_[n] = gl.getUniformLocation(prog, n); });
    DUMMY = texFrom(3, new Uint8Array([0, 0, 0, 255]), 1, 1, 'lin8');
    canvasLost();
  }
  function canvasLost() {
    cv.addEventListener('webglcontextlost', function (e) { e.preventDefault(); toNoGL(); });
  }

  /* ==========================================================================================
     PREPARE A SPACE, in the browser, from its plates: the smooth light on the wall (lamp off,
     lamp on, day, and the picture light where it was photographed), filled across the work;
     and the empty wall, the work and its shadow replaced by the wall's own plaster, relit.
     ========================================================================================== */
  var LIN = new Float32Array(256);
  for (var li = 0; li < 256; li++) { var cc = li / 255; LIN[li] = cc <= 0.04045 ? cc / 12.92 : Math.pow((cc + 0.055) / 1.055, 2.4); }
  function encByte(v) { v = clamp(v, 0, 1); return Math.round((v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055) * 255); }
  function pixels(img) {
    var c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight;
    var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0);
    return x.getImageData(0, 0, c.width, c.height);
  }
  function poolAt(X, Y) {
    var f = sp.pool, y = Math.min(Y, sp.floorY), dx = Math.abs(X - f.cx), dy = y - f.cy, wy = dy < 0 ? f.wu : f.wd;
    return f.A * Math.exp(-0.5 * Math.pow(dx / f.wx, f.pw) - 0.5 * Math.pow(Math.abs(dy) / wy, f.pw)) +
      f.B * Math.exp(-0.5 * Math.pow((X - f.cx) / f.bx, 2) - 0.5 * Math.pow((y - f.bcy) / f.by, 2));
  }
  function dayAAt(X, Y, c) { var a = sp.day.A[c], x = X / 1000, y = Y / 1000; return Math.max(0.04, a[0] + a[1] * x + a[2] * y + a[3] * x * x + a[4] * y * y + a[5] * x * y); }
  function boxBlur(a, W, H, n, r) {
    var tmp = new Float32Array(a.length), src = a, dst = tmp, k, x, y, c;
    for (var pass = 0; pass < 3; pass++) {
      for (y = 0; y < H; y++) for (c = 0; c < n; c++) {
        var acc = 0, cnt = 2 * r + 1;
        for (k = -r; k <= r; k++) { x = clamp(k, 0, W - 1); acc += src[(y * W + x) * n + c]; }
        for (x = 0; x < W; x++) {
          dst[(y * W + x) * n + c] = acc / cnt;
          acc += src[(y * W + clamp(x + r + 1, 0, W - 1)) * n + c] - src[(y * W + clamp(x - r, 0, W - 1)) * n + c];
        }
      }
      for (x = 0; x < W; x++) for (c = 0; c < n; c++) {
        var acc2 = 0, cnt2 = 2 * r + 1;
        for (k = -r; k <= r; k++) { y = clamp(k, 0, H - 1); acc2 += dst[(y * W + x) * n + c]; }
        for (y = 0; y < H; y++) {
          src[(y * W + x) * n + c] = acc2 / cnt2;
          acc2 += dst[(clamp(y + r + 1, 0, H - 1) * W + x) * n + c] - dst[(clamp(y - r, 0, H - 1) * W + x) * n + c];
        }
      }
    }
    return src;
  }
  function pushPull(v, w, W, H) {
    if (W <= 1 && H <= 1) return v;
    var W2 = Math.ceil(W / 2), H2 = Math.ceil(H / 2), v2 = new Float32Array(W2 * H2 * 3), w2 = new Float32Array(W2 * H2);
    for (var y = 0; y < H2; y++) for (var x = 0; x < W2; x++) {
      var sw = 0, s0 = 0, s1 = 0, s2 = 0;
      for (var j = 0; j < 2; j++) for (var i = 0; i < 2; i++) {
        var q = Math.min(H - 1, 2 * y + j) * W + Math.min(W - 1, 2 * x + i), ww = w[q];
        sw += ww; s0 += ww * v[q * 3]; s1 += ww * v[q * 3 + 1]; s2 += ww * v[q * 3 + 2];
      }
      var o = y * W2 + x;
      if (sw > 0) { v2[o * 3] = s0 / sw; v2[o * 3 + 1] = s1 / sw; v2[o * 3 + 2] = s2 / sw; }
      w2[o] = Math.min(1, sw);
    }
    var c2 = pushPull(v2, w2, W2, H2), out = new Float32Array(W * H * 3);
    for (var Y = 0; Y < H; Y++) for (var X = 0; X < W; X++) {
      var fx = clamp((X + 0.5) / 2 - 0.5, 0, W2 - 1), fy = clamp((Y + 0.5) / 2 - 0.5, 0, H2 - 1);
      var x0 = Math.floor(fx), y0 = Math.floor(fy), x1 = Math.min(W2 - 1, x0 + 1), y1 = Math.min(H2 - 1, y0 + 1), tx = fx - x0, ty = fy - y0;
      var P = Y * W + X, wv = clamp(w[P], 0, 1);
      for (var c = 0; c < 3; c++) {
        var cc2 = (c2[(y0 * W2 + x0) * 3 + c] * (1 - tx) + c2[(y0 * W2 + x1) * 3 + c] * tx) * (1 - ty) + (c2[(y1 * W2 + x0) * 3 + c] * (1 - tx) + c2[(y1 * W2 + x1) * 3 + c] * tx) * ty;
        out[P * 3 + c] = wv * v[P * 3 + c] + (1 - wv) * cc2;
      }
    }
    return out;
  }
  function smoothField(val, mask, W, H, r) {
    var n = W * H, num = new Float32Array(n * 3), den = new Float32Array(n);
    for (var i = 0; i < n; i++) { var m = mask[i]; den[i] = m; num[i * 3] = val[i * 3] * m; num[i * 3 + 1] = val[i * 3 + 1] * m; num[i * 3 + 2] = val[i * 3 + 2] * m; }
    boxBlur(num, W, H, 3, r); boxBlur(den, W, H, 1, r);
    var v = new Float32Array(n * 3), w = new Float32Array(n);
    for (var k = 0; k < n; k++) {
      var d = den[k];
      if (d > 1e-3) { v[k * 3] = num[k * 3] / d; v[k * 3 + 1] = num[k * 3 + 1] / d; v[k * 3 + 2] = num[k * 3 + 2] / d; }
      w[k] = clamp((d - 0.15) / 0.35, 0, 1);
    }
    return pushPull(v, w, W, H);
  }
  function delTex(T) { if (!T) return; for (var k in T) if (T[k] && T[k] !== DUMMY) gl.deleteTexture(T[k]); }

  /* ==========================================================================================
     A SPACE. The photographed work is shown on the space's own plates, as photographed (mode 0): nothing is computed.
     A swapped work (mode 1) stands on the empty-wall photographs of the same space (round 3): the
     wall, its light by night and by day, and the room are all photographs, so there is no footprint, no inpainting
     and no relit rectangle. The light that falls on the work is the empty wall's own light, smoothed: room light from
     empty-off, the lamp's from empty-good minus empty-off, daylight from empty-day. Loaded on the first swap.
     ========================================================================================== */
  function prepareBase(imgs) {
    var t0 = performance.now(), TW = imgs.good.naturalWidth, TH = imgs.good.naturalHeight, s = TW / sp.plate[0], T = {};
    T.good = texFrom(0, imgs.good, 0, 0, 'srgb'); T.off = texFrom(1, imgs.off, 0, 0, 'srgb'); T.day = texFrom(2, imgs.day, 0, 0, 'srgb');
    if (PREP) delTex(PREP.tex);
    var b = sp.work.box, P = sp.patch;
    PREP = { TW: TW, TH: TH, s: s, tex: T, imgs: imgs, origRect: [b[0], b[1], b[0] + b[2], b[1] + b[3]], patchPlate: [P[0], P[1], P[2], P[3]], ms: Math.round(performance.now() - t0), grain: 0.02, pic: null, swap: null, cal: null };
  }
  function prepareSwap(e) {
    var t0 = performance.now(), TW = PREP.TW, TH = PREP.TH, s = PREP.s, P = sp.patch;
    var x0 = Math.floor(P[0] * s), y0 = Math.floor(P[1] * s), W = Math.ceil(P[2] * s) - x0, H = Math.ceil(P[3] * s) - y0, n = W * H, i, c, x, y;
    var px = { eg: pixels(e.good), eo: pixels(e.off), ed: pixels(e.day), good: pixels(PREP.imgs.good), day: pixels(PREP.imgs.day) };
    function lin(id) {
      var d = px[id].data, a = new Float32Array(n * 3);
      for (var yy = 0; yy < H; yy++) for (var xx = 0; xx < W; xx++) { var q = ((y0 + yy) * TW + x0 + xx) * 4, k = (yy * W + xx) * 3; a[k] = LIN[d[q]]; a[k + 1] = LIN[d[q + 1]]; a[k + 2] = LIN[d[q + 2]]; }
      return a;
    }
    var eg = lin('eg'), eo = lin('eo'), ed = lin('ed'), wallY = sp.floorY - 6, Y = new Float32Array(n), mask = new Float32Array(n);
    /* the light fields are fitted on plain wall: on the wall, and not something much darker than the plaster around it */
    var lg = new Float32Array(n * 3); for (i = 0; i < n; i++) lg[i * 3] = lg[i * 3 + 1] = lg[i * 3 + 2] = 0.2126 * eg[i * 3] + 0.7152 * eg[i * 3 + 1] + 0.0722 * eg[i * 3 + 2];
    var b24 = boxBlur(new Float32Array(lg), W, H, 3, 24);
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      i = y * W + x; var Xp = (x0 + x + 0.5) / s, Yp = (y0 + y + 0.5) / s; Y[i] = Yp;
      var onWall = Xp > sp.wall[0] + 10 && Xp < sp.wall[1] - 10 && Yp > sp.wall[2] + 8 && Yp < wallY;
      mask[i] = onWall && lg[i * 3] > 0.6 * b24[i * 3] ? 1 : 0;
    }
    var Fo = smoothField(eo, mask, W, H, 9), Fg = smoothField(eg, mask, W, H, 9), Fd = smoothField(ed, mask, W, H, 9);
    var F0 = new Float32Array(n * 4), F1 = new Float32Array(n * 4), F2 = new Float32Array(n * 4);
    for (i = 0; i < n; i++) { for (c = 0; c < 3; c++) { F0[i * 4 + c] = Fo[i * 3 + c]; F1[i * 4 + c] = Math.max(0, Fg[i * 3 + c] - Fo[i * 3 + c]); F2[i * 4 + c] = Fd[i * 3 + c]; } F0[i * 4 + 3] = F1[i * 4 + 3] = F2[i * 4 + 3] = 1; }
    /* the wall's own grain, high frequency only, for the work (fix 9) */
    var gs = 0, gn = 0;
    for (y = 1; y < H - 1; y += 2) for (x = 1; x < W - 2; x += 2) {
      var i0 = y * W + x, i1 = i0 + 1; if (!mask[i0] || !mask[i1]) continue;
      var r0 = lg[i0 * 3] / Math.max(1e-4, 0.2126 * Fg[i0 * 3] + 0.7152 * Fg[i0 * 3 + 1] + 0.0722 * Fg[i0 * 3 + 2]), r1 = lg[i1 * 3] / Math.max(1e-4, 0.2126 * Fg[i1 * 3] + 0.7152 * Fg[i1 * 3 + 1] + 0.0722 * Fg[i1 * 3 + 2]);
      var dd2 = r0 - r1; if (Math.abs(dd2) < 0.25) { gs += dd2 * dd2; gn++; }
    }
    var T = PREP.tex;
    PREP.eOffImg = e.off;
    T.eGood = texFrom(0, e.good, 0, 0, 'srgb'); T.eOff = texFrom(1, e.off, 0, 0, 'srgb'); T.eDay = texFrom(2, e.day, 0, 0, 'srgb');
    T.f0 = texFrom(4, F0, W, H, 'f16'); T.f1 = texFrom(5, F1, W, H, 'f16'); T.f2 = texFrom(6, F2, W, H, 'f16');
    PREP.grain = gn ? Math.sqrt(gs / gn / 2) : 0.02;
    PREP.patchPlate = [x0 / s, y0 / s, (x0 + W) / s, (y0 + H) / s];
    PREP.swap = { ms: Math.round(performance.now() - t0) };
    PREP.cal = { x0: x0, y0: y0, W: W, H: H, F0: F0, F1: F1, F2: F2, Y: Y, good: lin('good'), lin: lin };
  }
  var swapLoading = null;
  function needSwap() { return !!(lay && !lay.photo) || forceMode === 1; }
  function ensureSwap(force) {
    if (noGL || !PREP || (!force && !needSwap())) return Promise.resolve();
    if (PREP.swap) return Promise.resolve();
    if (swapLoading && swapLoading.sp === sp && swapLoading.prep === PREP) return swapLoading.p;
    var S = sp, PR = PREP; stage.classList.add('loading');
    var p = Promise.all(['empty-good', 'empty-off', 'empty-day'].map(function (k) { return loadImg(plateSrc(S, k)); })).then(function (a) {
      if (S !== sp || PREP !== PR) return; prepareSwap({ good: a[0], off: a[1], day: a[2] }); stage.classList.remove('loading');
    });
    swapLoading = { sp: S, prep: PR, p: p };
    return p;
  }
  /* the picture light: the photographed plates for the photographed work; for a swap, the empty wall with the brass
     light lit (empty-picGood), its bar and its wash moved to the swap's top (fix 10) */
  var picLoading = null;
  /* The picture light on a swap (round 4): the room is the empty wall with the brass light on (empty-picGood), as
     photographed; only the light the bar adds is moved to the swap's top. That light is split in two: the bar itself
     (sharp, inside a tight rectangle) and its wash, taken as a smooth field (no edge anywhere in it, so a moved and
     scaled copy of it can never draw a ring or a box). The wash is the picture-light plate minus the lamp-off plate,
     less the room's own light filled in smoothly from the wall around, under a soft window, from plain wall above the
     first furniture under the bar. Textures: tOP rgb the wash; tDP r plain wall, g the bar. */
  function barField(pic, off) {
    var q = 4, W = Math.ceil(pic.naturalWidth / q), H = Math.ceil(pic.naturalHeight / q), s = W / sp.plate[0], n = W * H;
    function px(img) { var c = document.createElement('canvas'); c.width = W; c.height = H; var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, W, H); return x.getImageData(0, 0, W, H).data; }
    var P = px(pic), O = px(off), D = new Float32Array(n * 3), keep = new Float32Array(n), lo = new Float32Array(n), pb = sp.picBarEmpty, w = pb[2];
    var pw = new Float32Array(n), bm = new Float32Array(n), g = new Float32Array(n), ww = new Float32Array(n), i, c;
    for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
      i = y * W + x; var Xp = (x + 0.5) / s, Yp = (y + 0.5) / s;
      for (c = 0; c < 3; c++) D[i * 3 + c] = LIN[P[i * 4 + c]] - LIN[O[i * 4 + c]];
      var wall = Xp > sp.wall[0] + 10 && Xp < sp.wall[1] - 10 && Yp > sp.wall[2] + 8 && Yp < sp.floorY - 6;
      var e = Math.pow((Xp - pb[0]) / (2.2 * w), 2) + Math.pow((Yp - (pb[1] + 1.2 * w)) / (1.9 * w), 2);
      keep[i] = wall && e > 1.05 ? 1 : 0;
      lo[i] = 0.2126 * LIN[O[i * 4]] + 0.7152 * LIN[O[i * 4 + 1]] + 0.0722 * LIN[O[i * 4 + 2]];
      ww[i] = clamp(Math.min(Xp - sp.wall[0], sp.wall[1] - Xp, Yp - sp.wall[2], sp.floorY - Yp) / 70, 0, 1);
      bm[i] = Math.abs(Xp - pb[0]) < 0.6 * w && Yp > Math.max(pb[1] - 0.26 * w, sp.wall[2] + 6) && Yp < pb[1] + 0.035 * w ? 1 : 0;   /* the bar and its mount, on the wall only (never the ceiling line above it) */
      g[i] = Math.exp(-0.5 * Math.pow((Xp - pb[0]) / (1.25 * w), 2) - 0.5 * Math.pow(Math.max(0, Yp - (pb[1] + 0.6 * w)) / (1.3 * w), 2) - 0.5 * Math.pow(Math.min(0, Yp - pb[1]) / (0.6 * w), 2));
    }
    var lb = boxBlur(new Float32Array(lo), W, H, 1, 6);
    for (i = 0; i < n; i++) pw[i] = bm[i] || (lo[i] > 0.7 * lb[i] && lo[i] < 1.4 * lb[i]) ? 1 : 0;   /* no furniture or object; the wall's bounds are a soft window (ww), never an edge */
    /* the first furniture under the bar: the wash is taken from the wall above it, so its shadow never travels */
    var yc = H, x0b = Math.max(0, Math.floor((pb[0] - 0.8 * w) * s)), x1b = Math.min(W - 1, Math.ceil((pb[0] + 0.8 * w) * s));
    for (var yy = Math.ceil((pb[1] + 0.4 * w) * s); yy < H && yc === H; yy++) { var cnt = 0; for (var xx = x0b; xx <= x1b; xx++) cnt += pw[yy * W + xx]; if (cnt < 0.5 * (x1b - x0b + 1)) yc = yy; }
    pw = boxBlur(boxBlur(pw, W, H, 1, 1).map(function (v) { return v > 0.97 ? 1 : 0; }), W, H, 1, 2);
    var S = smoothField(D, keep, W, H, 8), Wv = new Float32Array(n * 3), src = new Float32Array(n), win = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var yy2 = Math.floor(i / W), fy = 1 - clamp((yy2 - (yc - 0.5 * w * s)) / (0.45 * w * s), 0, 1); fy = fy * fy * (3 - 2 * fy);
      src[i] = pw[i] > 0.99 && !bm[i] && ww[i] > 0 ? 1 : 0;
      for (c = 0; c < 3; c++) Wv[i * 3 + c] = Math.max(0, D[i * 3 + c] - S[i * 3 + c]) * g[i] * fy;
      win[i] = g[i] * fy;
    }
    /* smooth: filled across the bar and anything that is not plain wall, then blurred; no step survives */
    var Wf = smoothField(Wv, src, W, H, 3); boxBlur(Wf, W, H, 3, 3);
    var wwb = boxBlur(ww, W, H, 1, 4); for (i = 0; i < n; i++) { var t2 = wwb[i] * wwb[i] * (3 - 2 * wwb[i]); Wf[i * 3] *= t2; Wf[i * 3 + 1] *= t2; Wf[i * 3 + 2] *= t2; }
    var bmb = boxBlur(bm, W, H, 1, 2), F = new Float32Array(n * 4), G = new Uint8Array(n * 4), A4 = new Float32Array(n * 4);
    for (i = 0; i < n; i++) {
      F[i * 4] = Wf[i * 3]; F[i * 4 + 1] = Wf[i * 3 + 1]; F[i * 4 + 2] = Wf[i * 3 + 2]; F[i * 4 + 3] = win[i];   /* the exact removal is not held back at the wall's edge: nothing is left of the old bar's light */
      A4[i * 4] = S[i * 3]; A4[i * 4 + 1] = S[i * 3 + 1]; A4[i * 4 + 2] = S[i * 3 + 2]; A4[i * 4 + 3] = 1;
      G[i * 4] = Math.round(clamp(pw[i], 0, 1) * 255); G[i * 4 + 1] = Math.round(clamp(bmb[i], 0, 1) * 255); G[i * 4 + 3] = 255;
    }
    /* the wall behind the bar, filled in from around it: the bar is lifted off its own wall, never off a hole */
    var Pl = new Float32Array(n * 3), nb = new Float32Array(n), bd = boxBlur(new Float32Array(bm), W, H, 1, 2);
    for (i = 0; i < n; i++) {
      for (c = 0; c < 3; c++) Pl[i * 3 + c] = LIN[P[i * 4 + c]];
      var Xn = ((i % W) + 0.5) / s, Yn = (Math.floor(i / W) + 0.5) / s, under = Math.abs(Xn - pb[0]) < 0.75 * w && Yn > pb[1] && Yn < pb[1] + 0.5 * w;
      nb[i] = bd[i] > 0.01 || under ? 0 : 1;   /* filled from the wall above and beside the bar, never from the bright wash right under it */
    }
    var En = smoothField(Pl, nb, W, H, 2), E4 = new Float32Array(n * 4);
    for (i = 0; i < n; i++) { E4[i * 4] = En[i * 3]; E4[i * 4 + 1] = En[i * 3 + 1]; E4[i * 4 + 2] = En[i * 3 + 2]; E4[i * 4 + 3] = 1; }
    return { a: texFrom(11, F, W, H, 'f16'), w: texFrom(12, G, W, H, 'lin8'), e: texFrom(9, E4, W, H, 'f16'), s: texFrom(13, A4, W, H, 'f16') };
  }
  function wantCord() { return !!(sp && sp.plates.picCord && powerNow() === 'plug_in'); }
  function ensurePic() {
    if (!picAvail()) return Promise.resolve();
    var cord = wantCord(), kg = cord ? 'picGoodCord' : 'picGood', ko = cord ? 'picOffCord' : 'picOff', swap = needSwap() && sp.plates.emptyPic;
    if (noGL) return loadImg(plateSrc(sp, kg)).then(function () {});
    if (PREP && PREP.pic && PREP.pic.cord === cord && (!swap || PREP.tex.ePic)) return Promise.resolve();
    var S = sp, PR = PREP; stage.classList.add('loading');
    var keys = [kg, ko].concat(swap ? ['empty-picGood'] : []);
    var p = Promise.all(keys.map(function (k) { return loadImg(plateSrc(S, k)); })).then(function (a) {
      if (S !== sp || PREP !== PR) return; var T = PREP.tex;
      if (T.pic) gl.deleteTexture(T.pic); if (T.picOff) gl.deleteTexture(T.picOff);
      T.pic = texFrom(0, a[0], 0, 0, 'srgb'); T.picOff = texFrom(1, a[1], 0, 0, 'srgb');
      if (a[2] && !T.ePic) { T.ePic = texFrom(10, a[2], 0, 0, 'srgb'); var bf = barField(a[2], PREP.eOffImg); T.picA = bf.a; T.picW = bf.w; T.picE = bf.e; T.picS = bf.s; }
      PREP.pic = { cord: cord }; stage.classList.remove('loading');
    });
    picLoading = { sp: S, cord: cord, p: p };
    return p;
  }

  /* The color of a work as this space shows it: baked per space by lighting.py's bake step (calib.ceil and calib.pic,
     the photographed work against its own cutout). Computed here only when a space has no bake yet (?lpbake). */
  function calibrate() {
    var own0 = workBySlug(sp.work.slug); if (!own0) return Promise.resolve();
    return ensureSwap(true).then(function () { return workImg(own0); }).then(function (img) {
      var C = PREP.cal, s = PREP.s, b = sp.work.box, bw = Math.round(b[2] * s), bh = Math.round(b[3] * s);
      var cvs = document.createElement('canvas'); cvs.width = bw; cvs.height = bh;
      var ee = extentOf(img, img.src), cx = cvs.getContext('2d', { willReadFrequently: true }); cx.drawImage(img, ee[0] * img.naturalWidth, ee[1] * img.naturalHeight, ee[2] * img.naturalWidth, ee[3] * img.naturalHeight, 0, 0, bw, bh);
      var d = cx.getImageData(0, 0, bw, bh).data, nC = [0, 0, 0], dC = [0, 0, 0], nD = [0, 0, 0], dD = [0, 0, 0], dayL = C.lin('day');
      var bx0 = Math.round(b[0] * s) - C.x0, by0 = Math.round(b[1] * s) - C.y0;
      for (var y = 2; y < bh - 2; y++) for (var x = 2; x < bw - 2; x++) {
        var q = (y * bw + x) * 4; if (d[q + 3] < 250) continue;
        var X = bx0 + x, Y = by0 + y; if (X < 0 || Y < 0 || X >= C.W || Y >= C.H) continue;
        var i = Y * C.W + X;
        for (var c = 0; c < 3; c++) {
          var cut = LIN[d[q + c]];
          nC[c] += C.good[i * 3 + c]; dC[c] += (C.F0[i * 4 + c] + C.F1[i * 4 + c]) * cut;
          nD[c] += dayL[i * 3 + c]; dD[c] += C.F2[i * 4 + c] * cut;
        }
      }
      sp.calib = sp.calib || {};
      sp.calib.ceil = nC.map(function (v, c) { return +(v / Math.max(dC[c], 1e-6)).toFixed(4); });
      sp.calib.day = nD.map(function (v, c) { return +(v / Math.max(dD[c], 1e-6)).toFixed(4); });
    });
  }
  /* fix 1: a swapped work takes the photographed work's per-channel gain, its chroma held to R/G x0.97 to 1.08 and
     B/G x0.88 to 1.02 of it; the damped version (half strength on color) only moves inside that window */
  function damp(g) { var l = 0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2]; return g.map(function (v) { return l * Math.pow(Math.max(v, 1e-4) / Math.max(l, 1e-4), 0.5); }); }
  function swapGain(raw) {
    var d = damp(raw), rg0 = raw[0] / raw[1], bg0 = raw[2] / raw[1];
    var rg = clamp(d[0] / d[1], rg0 * 0.97, rg0 * 1.08), bg = clamp(d[2] / d[1], bg0 * 0.88, bg0 * 1.02);
    var l = 0.2126 * d[0] + 0.7152 * d[1] + 0.0722 * d[2], gG = l / (0.2126 * rg + 0.7152 + 0.0722 * bg);
    return [rg * gG, gG, bg * gG];
  }

  /* ==========================================================================================
     THE WORK ON THE WALL: its own size, capped by my size for the space and by the
     photographed work (so nothing in front of the wall is ever covered), centered where the
     photographed work hangs.
     ========================================================================================== */
  function workBySlug(s) { if (s === 'own') return own; if (!WORKS) return null; for (var i = 0; i < WORKS.length; i++) if (WORKS[i].slug === s) return WORKS[i]; return null; }
  function capIn() { var c = sp.curatorIn, b = sp.work.boxIn; return [Math.min(c[0], b[0]), Math.min(c[1], b[1])]; }
  function realSize(w) { if (!w) return sp.work.sizeIn; var r = w.size_in || sp.work.sizeIn;   /* the catalog size, in every space */ return [r[0] * st.scale, r[1] * st.scale]; }
  function fitIn(w, h) { var c = capIn(), k = Math.min(1, c[0] / w, c[1] / h); return [w * k, h * k]; }
  var SURF = {
    relief: { rel: 1.0, gloss: 0.0, glare: 0.0 }, canvas: { rel: 0.35, gloss: 0.0, glare: 0.25 }, glazed: { rel: 0.45, gloss: 1.0, glare: 1.0 },
    varnished: { rel: 0.35, gloss: 0.35, glare: 0.55 }, textured: { rel: 1.3, gloss: 0.0, glare: 0.0 }, photo: { rel: 0.0, gloss: 0.0, glare: 0.2 }
  };
  function surfOf(w) { var s = st.surf !== 'auto' ? st.surf : (w ? w.surface : 'canvas'); return SURF[s] ? s : 'canvas'; }
  function allowed(w, S) { S = S || sp; return !!w && (DBG.allowAll || w.own || w.slug === S.work.slug || !w.show || w.show.indexOf(S.id) >= 0); }
  function photoHere() { return !!workBySlug(sp.work.slug); }   /* an uncleared work, removed from works.json, is never shown, even where it was photographed */
  function layout(w) {
    if (!w) return null;
    if (w.slug === sp.work.slug && forceMode !== 1) return { photo: true, sizeIn: w.size_in || sp.work.sizeIn, real: w.size_in || sp.work.sizeIn, box: sp.work.box };   /* printed at its catalog size */
    /* round 4: where the picture light on a swap is not yet right (rules.picture_light.swap_held_in), the picture light shows on the photographed work */
    var real = realSize(w), sz = fitIn(real[0], real[1]), base = sz;
    if (picHeld() && forceMode !== 1) return { photo: true, held: true, sizeIn: sz, real: real, capped: sz[0] < real[0] - 0.25, box: sp.work.box };   /* the numbers stay the chosen work's */
    if (w.slug === sp.work.slug) return { photo: false, sizeIn: sp.work.sizeIn, real: sp.work.sizeIn, box: sp.work.box, base: base };
    var c = sp.work.center, Wp = sz[0] * sp.pxPerIn, Hp = sz[1] * sp.pxPerIn;
    return { photo: false, sizeIn: sz, real: real, capped: sz[0] < real[0] - 0.25, base: base, box: [c[0] - Wp / 2, c[1] - Hp / 2, Wp, Hp] };
  }
  var artSeq = 0;
  function buildArt(w) {
    var seq = ++artSeq;
    var p = w.own ? Promise.resolve([w.img, w.nrm]) : Promise.all([workImg(w), workNrm(w)]);
    return p.then(function (a) {
      if (seq !== artSeq || !gl) return;
      if (artTex) gl.deleteTexture(artTex); if (nrmTex) gl.deleteTexture(nrmTex);
      artTex = texFrom(UNIT.tArt, a[0], 0, 0, 'srgb');
      nrmTex = texLinMip(UNIT.tNrm, a[1]);
      lay.texW = a[0].naturalWidth || a[0].width; lay.texH = a[0].naturalHeight || a[0].height; lay.uv = extentOf(a[0], w.own ? null : w.slug); lay.cover = coverOf(a[0], lay.uv);
      artInfo = lowBand(a[0]);
      buildCatch(w);
      setTimeout(function () { tuneColor(w); }, 0);
    });
  }
  function lowBand(img) {
    var Wc = 64, Hc = 64, c = document.createElement('canvas'); c.width = Wc; c.height = Hc;
    var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, Wc, Hc);
    var d = x.getImageData(0, Math.round(Hc * 0.8), Wc, Hc - Math.round(Hc * 0.8)).data, sum = [0, 0, 0], n = 0;
    for (var i = 0; i < d.length; i += 4) { if (d[i + 3] < 128) continue; sum[0] += LIN[d[i]]; sum[1] += LIN[d[i + 1]]; sum[2] += LIN[d[i + 2]]; n++; }
    return { low: n ? sum.map(function (v) { return Math.min(0.92, v / n); }) : [0.3, 0.3, 0.3] };
  }
  /* fix 12: one small dot per plate of a glazed work, drawn once; the shader shifts it with the lamp */
  var catchFor = null;
  function buildCatch(w) {
    if (!gl) return;
    if (!w || !w.catch) { catchFor = null; return; }
    if (catchFor === w.slug && catchTex) return;
    var Wc = 512, ar = w.size_in[1] / w.size_in[0], Hc = Math.round(Wc * ar), c = document.createElement('canvas'); c.width = Wc; c.height = Hc;
    var x = c.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, Wc, Hc);
    var r = 3.2;
    w.catch.forEach(function (q) { var g = x.createRadialGradient(q[0] * Wc, q[1] * Hc, 0, q[0] * Wc, q[1] * Hc, r); g.addColorStop(0, '#fff'); g.addColorStop(0.55, '#fff'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.beginPath(); x.arc(q[0] * Wc, q[1] * Hc, r, 0, 7); x.fill(); });
    if (catchTex) gl.deleteTexture(catchTex);
    catchTex = texFrom(UNIT.tCatch, c, 0, 0, 'lin8'); catchFor = w.slug;
  }

  /* ---------- drawing ---------- */
  function size() {
    var r = stage.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.max(1, Math.round(r.width * d)), h = Math.max(1, Math.round(r.height * d));
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
  }
  var CROP = null;
  function phone() { return window.innerWidth < 640; }
  function cropOf() {
    var AR = sp.plate[0] / sp.plate[1], w = cv.width, h = cv.height, ca = w / h, zw = 1, zh = 1;
    if (ca < AR) zw = ca / AR; else zh = AR / ca;
    var f = phone() ? sp.focusPhone : sp.focus;
    var x0 = clamp(f[0] - zw / 2, 0, 1 - zw), y0 = clamp((1 - zh) * f[1], 0, 1 - zh);
    return [x0, y0, zw, zh];
  }
  function stateUniforms(a, beam) { return { p: picMode() ? IDP : params(a, beam), L: lampOf(a) }; }
  function rTarget(a) {   /* fix 7: the falloff top to bottom on the work, 2.5:1 at 12 degrees, 1.3:1 at 30 */
    var T = [[10, 2.7], [12, 2.5], [22, 1.7], [30, 1.3], [40, 1.15], [55, 1.05], [60, 1.04]];
    for (var i = 1; i < T.length; i++) if (a <= T[i][0]) { var t = (a - T[i - 1][0]) / (T[i][0] - T[i - 1][0]); return T[i - 1][1] + (T[i][1] - T[i - 1][1]) * clamp(t, 0, 1); }
    return 1.04;
  }
  function gradFor(a, beam, box) {
    /* the total light on the work (room light plus lamp), 10 percent from the top against 10 percent from the bottom,
       solved for the factor the shader applies to the lamp (pow(g, 0.5 - v)) */
    if (!PREP || !PREP.cal) return 1;
    var C = PREP.cal, s = PREP.s, P = params(a, beam), cx = box[0] + box[2] / 2;
    function at(Yp) {
      var X = clamp(Math.round(cx * s) - C.x0, 0, C.W - 1), Y = clamp(Math.round(Yp * s) - C.y0, 0, C.H - 1), i = Y * C.W + X;
      var lo = 0.2126 * C.F0[i * 4] + 0.7152 * C.F0[i * 4 + 1] + 0.0722 * C.F0[i * 4 + 2], lf = 0.2126 * C.F1[i * 4] + 0.7152 * C.F1[i * 4 + 1] + 0.0722 * C.F1[i * 4 + 2];
      return [lo, lf * clamp(poolJS(cx, Yp, P) / Math.max(poolJS(cx, Yp, IDP), 1e-4), 0, 6)];
    }
    var T = at(box[1] + box[3] * 0.1), B = at(box[1] + box[3] * 0.9), R = Math.pow(rTarget(a), 1.4);   /* shade and albedo flatten what the eye reads: aim past it */
    function ratio(g) { return (T[0] + T[1] * Math.pow(g, 0.4)) / Math.max(B[0] + B[1] * Math.pow(g, -0.4), 1e-6); }
    var lo = 0.2, hi = 12;
    if (ratio(hi) < R) return hi; if (ratio(lo) > R) return lo;
    for (var k = 0; k < 30; k++) { var m = Math.sqrt(lo * hi); if (ratio(m) < R) lo = m; else hi = m; }
    return Math.sqrt(lo * hi);
  }
  function lowFor(a, beam, box, cal, gx) {
    if (!PREP || !artInfo) return 0;
    var C = PREP.cal, s = PREP.s, P = params(a, beam), cx = box[0] + box[2] / 2, Yp = box[1] + box[3] * 0.9;
    var X = clamp(Math.round(cx * s) - C.x0, 0, C.W - 1), Y = clamp(Math.round(Yp * s) - C.y0, 0, C.H - 1), i = Y * C.W + X;
    var rat = clamp(poolJS(cx, Yp, P) / Math.max(poolJS(cx, Yp, IDP), 1e-4), 0, 6), g = gradFor(a, beam, box);
    var ill = [0, 1, 2].map(function (c) { return C.F0[i * 4 + c] + C.F1[i * 4 + c] * rat * Math.pow(g, -0.4); });
    var al = artInfo.low;
    return 0.2126 * al[0] * cal[0] * gx * ill[0] + 0.7152 * al[1] * cal[1] * gx * ill[1] + 0.0722 * al[2] * cal[2] * gx * ill[2];
  }
  function catchOffset(box) {   /* where each plate's catchlight sits: the half vector between lamp and eye on a shallow dome */
    var L = lampOf(st.angle), cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2;
    var lv = [(L.x - cx) / sp.pxPerIn, (cy - L.y) / sp.pxPerIn, Math.max(L.out, 0.5)], ln = Math.hypot(lv[0], lv[1], lv[2]);
    var ev = [0, sp.eyeIn - sp.artCenterIn, 72], en = Math.hypot(ev[0], ev[1], ev[2]);
    var h = [lv[0] / ln + ev[0] / en, lv[1] / ln + ev[1] / en, lv[2] / ln + ev[2] / en], hn = Math.hypot(h[0], h[1], h[2]);
    var k = 0.85 / 0.42, ox = clamp(h[0] / hn * k, -0.85, 0.85), oy = clamp(h[1] / hn * k, -0.85, 0.85);
    var w = workBySlug(st.work), r = w && w.catch ? w.catch[0][2] : 0.06, ar = w ? w.size_in[0] / w.size_in[1] : 1;
    return [-ox * r, oy * r * ar];   /* uv: the shader samples at au minus this */
  }
  function setUniforms(mode) {
    var w = cv.width, h = cv.height;
    gl.viewport(0, 0, w, h);
    CROP = cropOf(); gl.uniform4f(U_.uCrop, CROP[0], CROP[1], CROP[2], CROP[3]);
    gl.uniform2f(U_.PL, sp.plate[0], sp.plate[1]);
    var f = sp.pool, pic = picMode(), syn = pic && mode === 1, ppd = CROP[2] * sp.plate[0] / Math.max(w, 1);
    gl.uniform3fv(U_.uCw, sp.lampColor); gl.uniform1f(U_.uOffW, sp.offWall);
    gl.uniform4f(U_.uF1, f.A, f.cx, f.cy, f.wx); gl.uniform4f(U_.uF2, f.wu, f.wd, f.pw, f.B); gl.uniform3f(U_.uF3, f.bx, f.by, f.bcy);
    var wk = workBySlug(st.work), sname = surfOf(wk), surf = SURF[sname], sizeIn = lay && lay.sizeIn ? lay.sizeIn : sp.work.sizeIn, box = lay && lay.box ? lay.box : sp.work.box;
    var sets = [stateUniforms(st.angle, st.beam), stateUniforms(30, 'auto')], pa = [], la = [], ga = [];
    var depth = wk && wk.depth_in ? wk.depth_in : 1.5;
    sets.forEach(function (S, i) {
      var p = S.p; pa.push(p.sx, p.su, p.sd, p.dy, p.pk, p.ga, p.gb, p.bs, p.bsy, p.bdy, 0, 0);
      var dEff = depth * (pic ? 0.5 : 1);
      /* g4: the shadow reaches depth / tan(angle) at the work's bottom edge, not past it, when the lamp is close above the work (office: 24 in) */
      var capK = pic ? 1 : sp.dropIn / (sp.dropIn + sizeIn[1] / 2);
      la.push(S.L.x, S.L.y, S.L.out, capK * dEff / Math.max(S.L.out, 0.6));   /* shadow offset = depth x throw / setback, about depth / tan(angle) at the work */
      var G = glareOf(i ? 30 : st.angle, box, sizeIn), photoGlaze = mode === 0 && (SURF[sp.work.surface] || {}).glare > 0.5;
      var plates = (mode === 0 ? workBySlug(sp.work.slug) : wk); plates = plates && plates.catch;
      var gs = plates ? 0 : (mode === 0 ? (photoGlaze ? 1 : 0) : surf.glare) * G.near;
      ga.push(G.px, G.py, 2.2 * ppd, DBG.noCatch ? 0 : gs * (pic ? 0.6 : 1));
    });
    gl.uniform4fv(U_.uPa, pa); gl.uniform4fv(U_.uLa, la); gl.uniform4fv(U_.uGa, ga);
    gl.uniform1f(U_.uSplit, st.ba && !pic ? st.split : -1);
    gl.uniform1f(U_.uDay, tday);
    /* a swap: the angle's relight fades out just below the wall's foot, not on the wall above it, so no band of unrelit
       wall sits above the sideboard at steep angles (round 3, house at 12 degrees); the floor stays as photographed */
    gl.uniform4f(U_.uWall, sp.wall[0], sp.wall[1], sp.wall[2], mode === 1 ? sp.wall[3] + 40 : sp.wall[3]); gl.uniform1f(U_.uSofa, sp.floorY);
    var da = []; for (var k = 0; k < 6; k++) for (var c = 0; c < 3; c++) da.push(sp.day.A[c][k]);
    gl.uniform3fv(U_.uDA, da);
    var dk = sp.day.damp * (pic ? 0 : 1);
    gl.uniform3f(U_.uDK, sp.day.K[0] * sp.lampColor[0] * dk, sp.day.K[1] * sp.lampColor[1] * dk, sp.day.K[2] * sp.lampColor[2] * dk);
    gl.uniform1i(U_.uMode, mode);
    var T = PREP.tex, sw = mode !== 0 && PREP.swap, hasPic = pic && PREP.pic, D0 = DUMMY;
    if (sw) {   /* a swap: the empty-wall photographs; under a picture light the lamp-off wall plus the moved picture light */
      bind('tGood', syn ? T.eOff : T.eGood); bind('tOff', T.eOff); bind('tDay', T.eDay);
      bind('tF0', T.f0); bind('tF1', T.f1); bind('tF2', T.f2); bind('tGP', T.ePic || D0); bind('tOP', T.picA || D0);
    } else {
      bind('tGood', hasPic ? T.pic : T.good); bind('tOff', hasPic ? T.picOff : T.off); bind('tDay', T.day);
      bind('tF0', T.f0 || D0); bind('tF1', T.f1 || D0); bind('tF2', T.f2 || D0); bind('tGP', D0);
    }
    if (!(sw && T.picA)) { bind('tOP', D0); bind('tDP', D0); bind('tOrig', D0); } else { bind('tDP', T.picW); bind('tOrig', T.picE); }
    bind('tAmb', sw && T.picS ? T.picS : D0);
    if (artTex) { bind('tArt', artTex); bind('tNrm', nrmTex); }
    var pp = PREP.patchPlate; gl.uniform4f(U_.uPatch, pp[0], pp[1], pp[2], pp[3]);
    var oR = PREP.origRect; gl.uniform4f(U_.uOrigR, oR[0], oR[1], oR[2], oR[3]);
    if (mode === 2) gl.uniform4f(U_.uWB, oR[0], oR[1], oR[2] - oR[0], oR[3] - oR[1]);
    else if ((lay && lay.empty) || DBG.empty) gl.uniform4f(U_.uWB, -9000, -9000, 10, 10);
    else gl.uniform4f(U_.uWB, box[0], box[1], box[2], box[3]);
    /* the gain: the photographed work's own (baked), for the photographed work in the check; a swap gets fix 1 */
    var own0 = workBySlug(sp.work.slug), cb = sp.calib || {}, raw = (pic && !syn && cb.pic) ? cb.pic : (cb.ceil || [1, 1, 1]);
    /* fix: the swap path's own bias, measured once per space by the bake (the photographed work through the swap path against the photograph) */
    var fx3 = (!(pic && !syn) && cb.fix) ? cb.fix : [1, 1, 1];
    var cal = mode === 1 && wk && wk.slug !== sp.work.slug ? swapGain([raw[0] * fx3[0], raw[1] * fx3[1], raw[2] * fx3[2]]) : (mode === 1 ? [raw[0] * fx3[0], raw[1] * fx3[1], raw[2] * fx3[2]] : raw);
    var gx = (wk && !wk.own && wk.gain ? wk.gain : 0.7) / (own0 && own0.gain ? own0.gain : 0.7);
    var tk = TUNE[sp.id + '/' + (wk && wk.slug) + (pic ? '/pic' : '')], tn = mode === 1 && tk ? tk.n : [1, 1, 1], td = mode === 1 && tk && !pic ? tk.d : [1, 1, 1];
    gl.uniform3f(U_.uGain, cal[0] * gx * tn[0], cal[1] * gx * tn[1], cal[2] * gx * tn[2]);
    var rawD = cb.day || raw, calD = mode === 1 && wk && wk.slug !== sp.work.slug ? swapGain([rawD[0] * fx3[0], rawD[1] * fx3[1], rawD[2] * fx3[2]]) : (mode === 1 ? [rawD[0] * fx3[0], rawD[1] * fx3[1], rawD[2] * fx3[2]] : rawD);
    gl.uniform3f(U_.uGainD, calD[0] * gx * td[0], calD[1] * gx * td[1], calD[2] * gx * td[2]);
    gl.uniform1f(U_.uPpi, sp.pxPerIn);
    gl.uniform1f(U_.uRel, surf.rel); gl.uniform1f(U_.uGloss, surf.gloss);
    var uv = mode === 0 ? (EXT[sp.work.slug] || [0, 0, 1, 1]) : (lay && lay.uv ? lay.uv : [0, 0, 1, 1]); gl.uniform4f(U_.uAUV, uv[0], uv[1], uv[2], uv[3]);
    var tw = lay && lay.texW ? lay.texW * uv[2] : 1000; gl.uniform1f(U_.uArtLod, Math.max(0, Math.log2(tw / Math.max(box[2], 1))));
    var swap = mode === 1 && !(lay && lay.empty);
    gl.uniform4f(U_.uShadow, swap && !DBG.noShadow ? 1 : 0, 0.55, 0.15, 1.5);
    /* one soft silhouette for works with an open outline (irregular, round, or a cutout under 90 percent opaque: Paper Fans, the tondo,
       Plates); a solid relief (Folded Reds, Ruffle) casts the canvas's dense shadow at its full depth, crisp and darkest at contact (round 4) */
    gl.uniform1f(U_.uShMode, wk && (wk.shape === 'irregular' || wk.shape === 'round' || (lay && lay.cover < 0.9)) ? 1 : 0);
    var Lm = 1.6 * ((sets[0].L.out > 0 ? depth / Math.max(sets[0].L.out - depth, 0.6) : 0.2) * (Math.hypot(box[0] + box[2] - sets[0].L.x, box[1] + box[3] - sets[0].L.y) + Math.hypot(box[2], box[3])) + 20);
    gl.uniform4f(U_.uShBox, box[0] - Lm, box[1] - Lm, box[0] + box[2] + Lm, box[1] + box[3] + Lm);
    var flat = wk && (wk.own || sname === 'canvas' || sname === 'photo' || sname === 'varnished') && !(wk.shape === 'round' || wk.shape === 'irregular');
    gl.uniform1f(U_.uEdge, swap && flat ? 1.5 * Math.min(window.devicePixelRatio || 1, 2) : 0);
    gl.uniform1f(U_.uGrad, swap && !pic ? gradFor(st.angle, st.beam, box) : 1);
    gl.uniform1f(U_.uDayPool, 1);
    gl.uniform1f(U_.uClampBelow, 0);
    gl.uniform1f(U_.uLow, 0);
    gl.uniform1f(U_.uPwMax, 2.4);
    gl.uniform1f(U_.uRim, PREP.rim || 1); var hb = sp.work.hole; gl.uniform4f(U_.uHole, hb[0], hb[1], hb[2], hb[3]);
    gl.uniform1f(U_.uLodBias, swap ? (sp.soft || 0) : 0);
    gl.uniform1f(U_.uSharp, mode === 1 ? (DBG.sharp != null ? DBG.sharp : (sp.sharp != null ? sp.sharp : 0.9)) : 0);   /* per space: as crisp as the photograph there */
    gl.uniform1f(U_.uGrain, swap ? PREP.grain : 0);
    gl.uniform1f(U_.uTexS, PREP.s);
    gl.uniform1f(U_.uPpd, ppd);
    gl.uniform1f(U_.uShoulder, swap ? 1 : 0);
    if (syn && sw && T.ePic && sp.picBarEmpty) {
      var B = synBar(), pb = sp.picBarEmpty, sc = B.w / pb[2];
      gl.uniform4f(U_.uSyn, 0, 0, sc, 1); gl.uniform4f(U_.uPicM, pb[0], pb[1], B.cx, B.y);
    } else { gl.uniform4f(U_.uSyn, 0, 0, 1, 0); gl.uniform4f(U_.uPicM, 0, 0, 0, 0); }
    if (syn && powerNow() === 'plug_in') gl.uniform4f(U_.uCord, box[0] + box[2] / 2, box[1] + box[3], sp.floorY - 2, 2.5 * Math.min(window.devicePixelRatio || 1, 2) * ppd); else gl.uniform4f(U_.uCord, 0, 0, 0, 0);
    var cw = mode === 0 ? workBySlug(sp.work.slug) : wk;
    if (cw && cw.catch && catchTex && catchFor === cw.slug && (sname === 'glazed' || mode === 0) && !DBG.noCatch) {
      var co = catchOffset(box); bind('tCatch', catchTex); gl.uniform4f(U_.uCatch, co[0], co[1], 1.4, 1);
    } else { bind('tCatch', DUMMY); gl.uniform4f(U_.uCatch, 0, 0, 0, 0); }
  }
  function curMode() { if (forceMode >= 0) return forceMode; return lay && !lay.photo && artTex && PREP && PREP.swap ? 1 : 0; }   /* a swap draws only once its empty-wall plates are in */
  function draw() {
    if (!ready || noGL) return;
    size();
    setUniforms(curMode());
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    placeSplit();
  }
  function ease(x) { return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; }
  function frame(now) {
    raf = 0;
    if (todStart) { var k = Math.min(1, (now - todStart) / 600); tday = todFrom + (todTo - todFrom) * ease(k); if (k >= 1) todStart = 0; else req(); }
    draw();
  }
  function req() { if (!raf && !noGL) raf = requestAnimationFrame(frame); }

  /* ---------- no WebGL: the still plate, the numbers, one line ---------- */
  function toNoGL() {
    noGL = true; ready = false; root.classList.add('lp-nogl');
    var n = $('[data-lp-nogl]'); if (n) n.hidden = false;
    cv.style.display = 'none'; plateStill();
  }
  function plateStill() {
    if (!sp) return;
    var k = picMode() ? (wantCord() ? 'picGoodCord' : 'picGood') : (st.day ? 'day' : 'good'), src = plateSrc(sp, k);
    if (fb.getAttribute('src') !== src) fb.setAttribute('src', src);
  }

  /* ---------- input: the light ---------- */
  function setAngle(a) { if (!sp || !STR) return; st.angle = Math.min(A_MAX, Math.max(A_MIN, a)); readout(); req(); }
  function firstTouch() { if (!touched) { touched = true; var h = $('[data-lp-hint]'); if (h) h.classList.add('gone'); } }
  function fromTrack(e) { var r = track.getBoundingClientRect(); var x = (e.clientX - r.left) / r.width; setAngle(A_MIN + x * (A_MAX - A_MIN)); }
  track.addEventListener('pointerdown', function (e) { if (!window.__lp.ready) return; firstTouch(); track.setPointerCapture(e.pointerId); fromTrack(e); });
  track.addEventListener('pointermove', function (e) { if (track.hasPointerCapture(e.pointerId)) fromTrack(e); });
  track.addEventListener('keydown', function (e) {
    var s = e.shiftKey ? 5 : 1, a = Math.round(st.angle);
    if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') a -= s; else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') a += s;
    else if (e.key === 'Home') a = A_MIN; else if (e.key === 'End') a = A_MAX; else return;
    e.preventDefault(); firstTouch(); setAngle(a);
  });
  var drag = null;
  stage.addEventListener('pointerdown', function (e) { if (!window.__lp.ready) return; if (e.target.closest('.lp-split') || picMode() || e.target.closest('[data-lp-crop]')) return; drag = { x: e.clientX, a: st.angle, id: e.pointerId, moved: false }; });
  stage.addEventListener('pointermove', function (e) {
    if (!drag || drag.id !== e.pointerId) return;
    var dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) > 4) { drag.moved = true; try { stage.setPointerCapture(e.pointerId); } catch (_) {} firstTouch(); }
    if (drag.moved) setAngle(drag.a + dx / stage.clientWidth * (A_MAX - A_MIN) * 1.1);
  });
  function endDrag() { drag = null; }
  stage.addEventListener('pointerup', endDrag); stage.addEventListener('pointercancel', endDrag);

  /* ---------- time of day ---------- */
  function setTod(day) {
    if (day && picMode()) { setFx('ceiling'); note('note_day_pic'); }
    st.day = !!day;
    $$('[data-tod]').forEach(function (b) { var on = (b.getAttribute('data-tod') === 'day') === !!day; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
    if (noGL) { plateStill(); briefSoon(); return; }
    var v = day ? 1 : 0;
    if (v === todTo && !todStart) return;
    todFrom = tday; todTo = v; todStart = performance.now(); req(); briefSoon();
  }

  /* ---------- fixture ---------- */
  var noteTimer = 0;
  function note(k, v) { var n = $('[data-lp-note]'); setSlot('note', twin(function (L) { return T(k, v ? v(L) : null, L); })); n.classList.add('show'); clearTimeout(noteTimer); noteTimer = setTimeout(function () { n.classList.remove('show'); }, 3400); }
  function setFx(fx) {
    if (fx === 'picture' && !picAvail()) { note('note_pic_only', picSpaces); fx = 'ceiling'; }
    st.fx = fx;
    $$('[data-fx]').forEach(function (b) { var on = b.getAttribute('data-fx') === fx; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
    if (picMode() && st.ba) setBa(false);
    if (picMode() && st.day) setTod(false);
    readout();
    var was = lay; lay = layout(workBySlug(st.work));
    if (lay && lay.held && !(was && was.held)) note('note_pic_held');
    if (was && was.held && lay && !lay.photo) return setWork(st.work);   /* back to the ceiling light: the swap comes back */
    if (lay && lay.held) { buildCatch(workBySlug(sp.work.slug)); return ensurePic().then(function () { readout(); req(); }); }
    if (picMode()) return ensureSwap().then(ensurePic).then(function () { readout(); req(); tuneSoon(); });
    req(); tuneSoon(); return Promise.resolve();
  }
  /* ---------- before and after ---------- */
  function setBa(on) {
    if (on && picMode()) { note('note_ba_pic'); on = false; }
    st.ba = on;
    if (on) { var b = lay && lay.box ? lay.box : sp.work.box; st.split = clamp(((b[0] + b[2] / 2) / sp.plate[0] - (CROP ? CROP[0] : 0)) / (CROP ? CROP[2] : 1), 0.08, 0.92); }
    $$('[data-ba]').forEach(function (b) { var v = (b.getAttribute('data-ba') === 'on') === on; b.classList.toggle('on', v); b.setAttribute('aria-pressed', String(v)); });
    root.classList.toggle('lp-ba-on', on);
    req();
  }
  function placeSplit() {
    var sl = $('[data-lp-split]'); if (!st.ba || !sl) return;
    sl.style.left = (st.split * 100) + '%';
    var b = lay && lay.box ? lay.box : sp.work.box, cy = ((b[1] + b[3] / 2) / sp.plate[1] - CROP[1]) / CROP[3], hd = $('[data-lp-splithd]');
    hd.style.top = 'calc(' + clamp(cy * 100, 12, 88) + '% - 19px)';
    hd.setAttribute('aria-valuenow', String(Math.round(st.split * 100)));
  }
  (function () {
    var hd = $('[data-lp-splithd]'); if (!hd) return;
    function mv(e) { var r = stage.getBoundingClientRect(); st.split = clamp((e.clientX - r.left) / r.width, 0.03, 0.97); req(); }
    hd.addEventListener('pointerdown', function (e) { e.stopPropagation(); hd.setPointerCapture(e.pointerId); });
    hd.addEventListener('pointermove', function (e) { if (hd.hasPointerCapture(e.pointerId)) { e.stopPropagation(); mv(e); } });
    hd.addEventListener('keydown', function (e) { if (e.key === 'ArrowLeft') st.split = clamp(st.split - 0.02, 0.03, 0.97); else if (e.key === 'ArrowRight') st.split = clamp(st.split + 0.02, 0.03, 0.97); else return; e.preventDefault(); req(); });
  })();

  /* ---------- more options: one small menu per pill ---------- */
  var CEILS = [8, 8.5, 9, 9.5, 10, 11, 12, 14, 16, 18];
  var pop = $('[data-lp-pop]'), popKey = null, popBtn = null;
  function tw2(fn) { return '<span data-l="en" lang="en">' + fn('en') + '</span><span data-l="he" lang="he" dir="rtl">' + fn('he') + '</span>'; }
  function popHtml(k) {
    var h = '', i;
    if (k === 'ceil') {
      h = '<p class="pt">' + tw2(function (L) { return esc(T('pop_ceil_t', null, L)); }) + '</p><div class="ch">';
      for (i = 0; i < CEILS.length; i++) { if (CEILS[i] * 12 - pCenter() - (sp.fixtureDropIn || 0) < 18) continue; h += '<button type="button" data-set="ceil" data-v="' + CEILS[i] + '" class="' + (CEILS[i] === ceilNow() ? 'on' : '') + '">' + tw2(function (L) { return esc(ftT(CEILS[i], L)); }) + '</button>'; }
      h += '</div><p class="ft">' + tw2(function (L) { return esc(T('pop_ceil_ft', { ft: ftT(sp.ceilingFt, L) }, L)); }) + '</p>';
    } else if (k === 'size') {
      var L0 = lay || {}, sz = L0.real || L0.sizeIn || [0, 0];
      ['width', 'height'].forEach(function (d, j) {
        h += '<div class="sz"><span>' + tw2(function (L) { return esc(T(d, null, L)); }) + '</span><button type="button" data-set="size" data-v="-1" aria-label="' + esc(T('smaller', null, curLang())) + '">-</button><b>' + tw2(function (L) { return esc(U('u_in', { n: nIn(sz[j]) }, L)); }) + '</b><button type="button" data-set="size" data-v="1" aria-label="' + esc(T('larger', null, curLang())) + '">+</button></div>';
      });
      h = '<p class="pt">' + tw2(function (L) { return esc(T('pop_size_t', null, L)); }) + '</p>' + h;
      h += '<p class="ft">' + tw2(function (L) { return esc(L0.photo ? T('size_photo', null, L) : T('size_cap', { w: nIn(capIn()[0]), h: nIn(capIn()[1]) }, L)); }) + '</p>';
    } else if (k === 'beam') {
      h = '<p class="pt">' + tw2(function (L) { return esc(T('pop_beam_t', null, L)); }) + '</p><div class="ch">';
      ['auto', '15', '25', '36', '60'].forEach(function (b) { h += '<button type="button" data-set="beam" data-v="' + b + '" class="' + (st.beam === b ? 'on' : '') + '">' + tw2(function (L) { return b === 'auto' ? esc(T('auto', null, L)) : b + '°'; }) + '</button>'; });
      h += '</div><p class="ft">' + tw2(function (L) { return esc(T('beam_ft', null, L)); }) + '</p>';
    } else if (k === 'surf') {
      h = '<p class="pt">' + tw2(function (L) { return esc(T('pop_surf_t', null, L)); }) + '</p><div class="ch">';
      [['auto', 'auto'], ['glazed', 's_glazed'], ['varnished', 's_varnished'], ['textured', 's_textured']].forEach(function (b) { h += '<button type="button" data-set="surf" data-v="' + b[0] + '" class="' + (st.surf === b[0] ? 'on' : '') + '">' + tw2(function (L) { return esc(T(b[1], null, L)); }) + '</button>'; });
      h += '</div>';
    }
    return h;
  }
  function placePop() {
    if (!popBtn) return;
    var r = popBtn.getBoundingClientRect(), m = root.getBoundingClientRect();
    pop.style.left = clamp(r.left - m.left, 8, Math.max(8, m.width - pop.offsetWidth - 8)) + 'px';
    pop.style.top = (r.top - m.top - pop.offsetHeight - 8) + 'px';
  }
  function openPop(btn) {
    var k = btn.getAttribute('data-pop');
    if (popKey === k && !pop.hidden && popBtn === btn) { closePop(); return; }
    popKey = k; popBtn = btn; pop.innerHTML = popHtml(k); pop.hidden = false;
    $$('[data-pop]').forEach(function (b) { b.classList.toggle('open', b === btn); b.setAttribute('aria-expanded', String(b === btn)); });
    placePop();
  }
  function closePop() { pop.hidden = true; popKey = null; $$('[data-pop]').forEach(function (b) { b.classList.remove('open'); b.setAttribute('aria-expanded', 'false'); }); }
  function refreshPop() { if (popKey && popBtn && !pop.hidden) { pop.innerHTML = popHtml(popKey); placePop(); } }
  function pills() {
    var sz = lay && lay.real ? lay.real : sp.work.sizeIn;
    setSlot('v-ceil', twin(function (L) { return ftT(ceilNow(), L); }));
    setSlot('v-size', twin(function (L) { return by(sz[0], sz[1], L); }));
    setSlot('v-beam', twin(function (L) { return st.beam === 'auto' ? T('auto', null, L) : st.beam + '°'; }));
    setSlot('v-surf', twin(function (L) { return st.surf === 'auto' ? T('auto', null, L) : T('s_' + st.surf, null, L); }));
  }
  pop.addEventListener('click', function (e) {
    var b = e.target.closest('[data-set]'); if (!b) return;
    var k = b.getAttribute('data-set'), v = b.getAttribute('data-v');
    if (k === 'ceil') { st.ceilFt = +v === sp.ceilingFt ? null : +v; readout(); }
    else if (k === 'beam') st.beam = v;
    else if (k === 'surf') { st.surf = v; readout(); }
    else if (k === 'size') {
      if (lay && lay.photo) { note('note_resize'); return; }
      st.scale = clamp(Math.round((st.scale + (+v) * 0.05) * 100) / 100, 0.4, 1);
      if (st.scale >= 1 && +v > 0) note('note_largest');
      lay = layout(workBySlug(st.work)); if (artTex && lay) { lay.texW = lay.texW || 1000; }
    }
    pills(); refreshPop(); req(); briefSoon(); urlSoon();
  });

  /* ---------- the strips, built from the lists; an uncleared work is one entry less in works.json ---------- */
  var PLUS = '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M7 2v10M2 7h10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>';
  function buildStrips() {
    $$('[data-strip="space"]').forEach(function (row) {
      row.innerHTML = DATA.order.map(function (id) {
        var S = SPACES[id], on = S === sp;
        if ((DATA.held || []).indexOf(id) >= 0) return '<button type="button" class="th sp soon" data-soon-space="' + id + '" aria-disabled="true"><span class="ti"><img alt="" src="' + plateSrc(S, 'thumb') + '" width="56" height="40"><span class="wtag">' + tw2(function (L) { return esc(T('coming', null, L)); }) + '</span></span><span class="tn">' + tw2(function (L) { return esc(S['name_' + L]); }) + '</span></button>';
        return '<button type="button" class="th sp' + (on ? ' on' : '') + '" data-space="' + id + '" aria-pressed="' + on + '"><span class="ti"><img alt="" src="' + plateSrc(S, 'thumb') + '" width="56" height="40"></span><span class="tn">' + tw2(function (L) { return esc(S['name_' + L]); }) + '</span></button>';
      }).join('');
    });
    $$('[data-strip="work"]').forEach(function (row) {
      var h = '<button type="button" class="th wk own' + (st.work === 'own' ? ' on' : '') + '" data-work="own" aria-pressed="' + (st.work === 'own') + '"><span class="ti">' + (own ? '<img alt="" src="' + own.url + '">' : PLUS) + '</span><span class="tn">' + tw2(function (L) { return esc(T('own', null, L)); }) + '</span></button>';
      WORKS.forEach(function (w) {
        var here = sp && sp.work.slug === w.slug, ok = allowed(w);
        if (!ok) { h += '<button type="button" class="th wk soon" data-soon="' + w.slug + '" aria-disabled="true"><span class="ti"><img alt="" src="' + IMG + 'art/' + w.slug + '-t.webp"><span class="wtag">' + tw2(function (L) { return esc(T('coming', null, L)); }) + '</span></span><span class="tn">' + tw2(function (L) { return esc(w['title_' + L]); }) + '</span></button>'; return; }
        h += '<button type="button" class="th wk' + (st.work === w.slug ? ' on' : '') + '" data-work="' + w.slug + '" aria-pressed="' + (st.work === w.slug) + '"><span class="ti"><img alt="" src="' + IMG + 'art/' + w.slug + '-t.webp">' + (here ? '<span class="wtag">' + tw2(function (L) { return esc(T('photographed_here', null, L)); }) + '</span>' : '') + '</span><span class="tn">' + tw2(function (L) { return esc(w['title_' + L]); }) + '</span></button>';
      });
      row.innerHTML = h;
    });
  }
  var pending = null;
  root.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('[data-work],[data-space],[data-fx],[data-tod],[data-ba],[data-pop],[data-brief],[data-pw]') : null;
    if (!window.__lp.ready) { if (t) { e.preventDefault(); pending = t; } return; }   /* before the data: remember, replay once ready */
    if (!t) { if ((e.composedPath ? e.composedPath() : []).indexOf(pop) < 0) closePop(); return; }
    if (t.hasAttribute('data-pop')) { openPop(t); return; }
    closePop();
    if (t.hasAttribute('data-space')) { var id = t.getAttribute('data-space'); if (SPACES[id]) setSpace(id); return; }
    if (t.hasAttribute('data-fx')) { setFx(t.getAttribute('data-fx')); return; }
    if (t.hasAttribute('data-tod')) { setTod(t.getAttribute('data-tod') === 'day'); return; }
    if (t.hasAttribute('data-ba')) { setBa(t.getAttribute('data-ba') === 'on'); return; }
    if (t.hasAttribute('data-pw')) { setPower(t.getAttribute('data-pw')); return; }
    if (t.hasAttribute('data-brief')) { e.preventDefault(); briefNow(); var sh = $('[data-lp-sheet]'); var y = sh.getBoundingClientRect().top + window.pageYOffset - 80; try { window.scrollTo({ top: y, behavior: 'smooth' }); } catch (err) { window.scrollTo(0, y); } return; }
    var w = t.getAttribute('data-work');
    if (w === 'own') { if (own && st.work !== 'own') { setWork('own'); return; } $('[data-lp-file]').click(); return; }
    setWork(w);
  });
  root.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closePop(); closeCrop(); } });
  window.addEventListener('resize', function () { placePop(); });

  /* ---------- power: the panel under the stage, the readout and the brief ---------- */
  function setPower(id) {
    if (!RULES.power.choices[id]) return;
    st.power = id === sp.power ? null : id; if (id !== sp.power) st.power = id;
    powerPanel(); readout(); briefNow(); urlSoon();
    if (picMode()) ensurePic().then(function () { req(); });
    else req();
  }
  function powerPanel() {
    var fit = powerNow(), on = powerNow();   /* one rule: the lit card is the one that fits (the page's or the visitor's choice, else the space's) */
    $$('[data-lp-power] [data-pw]').forEach(function (b) {
      var id = b.getAttribute('data-pw'); b.classList.toggle('is-fit', id === fit); b.classList.toggle('is-on', id === on); b.setAttribute('aria-pressed', String(id === on));
      var lf = b.querySelectorAll('.lp-fit');   /* the page renders "fits this space" on the default space's card only: it moves with the space */
      if (id === fit && !lf.length) { var nm = b.querySelector('.lp-pwn'); if (nm) nm.insertAdjacentHTML('afterend', '<span class="lp-fit">' + tw2(function (L) { return esc(T('fits', null, L)); }) + '</span>'); }
      if (id !== fit) for (var q = 0; q < lf.length; q++) lf[q].parentNode.removeChild(lf[q]);
    });
  }

  /* ---------- your own picture: read here, scaled down, never sent anywhere; cropped to the work by four corners (fix 11) ---------- */
  $('[data-lp-file]').addEventListener('change', function () {
    var f = this.files && this.files[0]; if (!f) return;
    var rd = new FileReader();
    rd.onload = function () { loadImg(rd.result).then(openCrop); };
    rd.readAsDataURL(f);
    this.value = '';
  });
  var crop = null;
  function detectQuad(img) {
    /* the work is where the photo is busy (local contrast), not merely lighter: a lit band of wall above it is smooth */
    var k = Math.min(1, 256 / Math.max(img.naturalWidth, img.naturalHeight)), W = Math.max(8, Math.round(img.naturalWidth * k)), H = Math.max(8, Math.round(img.naturalHeight * k));
    var c = document.createElement('canvas'); c.width = W; c.height = H; var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, W, H);
    var d = x.getImageData(0, 0, W, H).data, Lm = new Float32Array(W * H), sd = new Float32Array(W * H), i, xx, yy;
    for (i = 0; i < W * H; i++) Lm[i] = 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2];
    var r = 2;
    for (yy = r; yy < H - r; yy++) for (xx = r; xx < W - r; xx++) {
      var s1 = 0, s2 = 0, n = 0;
      for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) { var v = Lm[(yy + dy) * W + xx + dx]; s1 += v; s2 += v * v; n++; }
      sd[yy * W + xx] = Math.sqrt(Math.max(0, s2 / n - (s1 / n) * (s1 / n)));
    }
    var bord = []; for (xx = r; xx < W - r; xx++) { bord.push(sd[r * W + xx], sd[(H - r - 1) * W + xx]); } for (yy = r; yy < H - r; yy++) { bord.push(sd[yy * W + r], sd[yy * W + W - r - 1]); }
    bord.sort(function (p, q) { return p - q; });
    var thr = Math.max(7, bord[Math.floor(bord.length * 0.9)] * 1.8);
    /* rows and columns where most of the span is busy: the work's extent */
    var rows = new Float32Array(H), cols = new Float32Array(W);
    for (yy = 0; yy < H; yy++) for (xx = 0; xx < W; xx++) if (sd[yy * W + xx] > thr) { rows[yy]++; cols[xx]++; }
    function span(a, len, other) { var mx = 0, j; for (j = 0; j < len; j++) mx = Math.max(mx, a[j]); var t = mx * 0.35, lo = -1, hi = -1; for (j = 0; j < len; j++) if (a[j] > t) { if (lo < 0) lo = j; hi = j; } return [lo, hi, mx / other]; }
    var ry = span(rows, H, W), cx = span(cols, W, H), whole = [[0, 0], [1, 0], [1, 1], [0, 1]];
    if (ry[0] < 0 || cx[0] < 0) return whole;
    /* the corners: the busy pixel nearest each corner of that extent */
    var X0 = cx[0], X1 = cx[1], Y0 = ry[0], Y1 = ry[1], best = [1e9, 1e9, 1e9, 1e9], pts = [[X0, Y0], [X1, Y0], [X1, Y1], [X0, Y1]];
    for (yy = Math.max(0, Y0 - 3); yy <= Math.min(H - 1, Y1 + 3); yy++) for (xx = Math.max(0, X0 - 3); xx <= Math.min(W - 1, X1 + 3); xx++) {
      if (sd[yy * W + xx] <= thr) continue;
      [[X0, Y0], [X1, Y0], [X1, Y1], [X0, Y1]].forEach(function (q, j) { var dd = Math.abs(xx - q[0]) + Math.abs(yy - q[1]); if (dd < best[j]) { best[j] = dd; pts[j] = [xx, yy]; } });
    }
    var Q = pts.map(function (p) { return [clamp(p[0] / (W - 1), 0, 1), clamp(p[1] / (H - 1), 0, 1)]; });
    var area = Math.abs((Q[2][0] - Q[0][0]) * (Q[3][1] - Q[1][1]) - (Q[3][0] - Q[1][0]) * (Q[2][1] - Q[0][1])) / 2;
    return area > 0.92 || area < 0.04 ? whole : Q;
  }
  function openCrop(img) {
    var box = $('[data-lp-crop]'); if (!box) return;
    crop = { img: img, q: detectQuad(img) };
    box.hidden = false; drawCrop(); stage.classList.add('cropping');
    $('[data-lp-crop] [data-crop="use"]').focus();
  }
  function closeCrop() { var box = $('[data-lp-crop]'); if (box && !box.hidden) { box.hidden = true; stage.classList.remove('cropping'); crop = null; } }
  function cropFit() {
    var c = $('[data-lp-crop] canvas'), r = c.parentNode.getBoundingClientRect(), iw = crop.img.naturalWidth, ih = crop.img.naturalHeight;
    var k = Math.min(r.width / iw, r.height / ih), w = iw * k, h = ih * k; return { k: k, w: w, h: h, x: (r.width - w) / 2, y: (r.height - h) / 2, r: r };
  }
  function drawCrop() {
    if (!crop) return;
    var c = $('[data-lp-crop] canvas'), F = cropFit(), d = Math.min(window.devicePixelRatio || 1, 2);
    c.width = Math.round(F.r.width * d); c.height = Math.round(F.r.height * d); c.style.width = F.r.width + 'px'; c.style.height = F.r.height + 'px';
    var x = c.getContext('2d'); x.setTransform(d, 0, 0, d, 0, 0); x.clearRect(0, 0, F.r.width, F.r.height);
    x.drawImage(crop.img, F.x, F.y, F.w, F.h);
    var P = crop.q.map(function (p) { return [F.x + p[0] * F.w, F.y + p[1] * F.h]; });
    x.fillStyle = 'rgba(10,10,14,0.55)'; x.beginPath(); x.rect(0, 0, F.r.width, F.r.height); x.moveTo(P[0][0], P[0][1]); for (var i = 3; i >= 0; i--) x.lineTo(P[i][0], P[i][1]); x.closePath(); x.fill('evenodd');
    x.strokeStyle = '#D6B67A'; x.lineWidth = 1.5; x.beginPath(); P.forEach(function (p, i) { if (i) x.lineTo(p[0], p[1]); else x.moveTo(p[0], p[1]); }); x.closePath(); x.stroke();
    $$('[data-lp-crop] .cq').forEach(function (h, i) { h.style.left = P[i][0] + 'px'; h.style.top = P[i][1] + 'px'; });
  }
  (function () {
    var box = $('[data-lp-crop]'); if (!box) return;
    $$('.cq', box).forEach(function (h, i) {
      h.addEventListener('pointerdown', function (e) { e.preventDefault(); e.stopPropagation(); h.setPointerCapture(e.pointerId); });
      h.addEventListener('pointermove', function (e) {
        if (!h.hasPointerCapture(e.pointerId) || !crop) return; var F = cropFit();
        crop.q[i] = [clamp((e.clientX - F.r.left - F.x) / F.w, 0, 1), clamp((e.clientY - F.r.top - F.y) / F.h, 0, 1)]; drawCrop();
      });
      h.addEventListener('keydown', function (e) {
        if (!crop) return; var dx = e.key === 'ArrowLeft' ? -0.01 : e.key === 'ArrowRight' ? 0.01 : 0, dy = e.key === 'ArrowUp' ? -0.01 : e.key === 'ArrowDown' ? 0.01 : 0;
        if (!dx && !dy) return; e.preventDefault(); crop.q[i] = [clamp(crop.q[i][0] + dx, 0, 1), clamp(crop.q[i][1] + dy, 0, 1)]; drawCrop();
      });
    });
    box.addEventListener('click', function (e) {
      var b = e.target.closest('[data-crop]'); if (!b || !crop) return;
      var a = b.getAttribute('data-crop');
      if (a === 'cancel') { closeCrop(); return; }
      if (a === 'whole') crop.q = [[0, 0], [1, 0], [1, 1], [0, 1]];
      var img = crop.img, q = crop.q; closeCrop(); useOwn(img, q);
    });
  })();
  /* the quad to a rectangle: a homography, inverse mapped, about 1000 px on the long side */
  function homography(src, dst) {
    var A = [], b = [];
    for (var i = 0; i < 4; i++) {
      var x = src[i][0], y = src[i][1], u = dst[i][0], v = dst[i][1];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    for (var c = 0; c < 8; c++) {
      var piv = c; for (var r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[piv][c])) piv = r;
      var t = A[c]; A[c] = A[piv]; A[piv] = t; var tb = b[c]; b[c] = b[piv]; b[piv] = tb;
      for (r = 0; r < 8; r++) { if (r === c) continue; var f = A[r][c] / A[c][c]; for (var k = c; k < 8; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; }
    }
    var h = b.map(function (v, i) { return v / A[i][i]; }); h.push(1); return h;
  }
  function useOwn(img, q) {
    var iw = img.naturalWidth, ih = img.naturalHeight, P = q.map(function (p) { return [p[0] * iw, p[1] * ih]; });
    var wTop = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), wBot = Math.hypot(P[2][0] - P[3][0], P[2][1] - P[3][1]);
    var hL = Math.hypot(P[3][0] - P[0][0], P[3][1] - P[0][1]), hR = Math.hypot(P[2][0] - P[1][0], P[2][1] - P[1][1]);
    var ar = ((wTop + wBot) / 2) / Math.max(1, (hL + hR) / 2), Wo = ar >= 1 ? 1000 : Math.round(1000 * ar), Ho = ar >= 1 ? Math.round(1000 / ar) : 1000;
    var Hm = homography([[0, 0], [Wo, 0], [Wo, Ho], [0, Ho]], P);
    var sc = document.createElement('canvas'); sc.width = iw; sc.height = ih; var sx = sc.getContext('2d', { willReadFrequently: true }); sx.drawImage(img, 0, 0);
    var sd = sx.getImageData(0, 0, iw, ih).data, oc = document.createElement('canvas'); oc.width = Wo; oc.height = Ho;
    var ox = oc.getContext('2d'), od = ox.createImageData(Wo, Ho), o = od.data;
    for (var y = 0; y < Ho; y++) for (var x = 0; x < Wo; x++) {
      var dn = Hm[6] * x + Hm[7] * y + 1, u = (Hm[0] * x + Hm[1] * y + Hm[2]) / dn, v = (Hm[3] * x + Hm[4] * y + Hm[5]) / dn;
      var xi = clamp(Math.round(u), 0, iw - 1), yi = clamp(Math.round(v), 0, ih - 1), s = (yi * iw + xi) * 4, t = (y * Wo + x) * 4;
      o[t] = sd[s]; o[t + 1] = sd[s + 1]; o[t + 2] = sd[s + 2]; o[t + 3] = 255;
    }
    ox.putImageData(od, 0, 0);
    var n = document.createElement('canvas'); n.width = 4; n.height = 4; var nx = n.getContext('2d'); nx.fillStyle = 'rgb(128,128,255)'; nx.fillRect(0, 0, 4, 4);
    var cap = capIn(), w0 = ar >= cap[0] / cap[1] ? cap[0] : cap[1] * ar;
    own = { slug: 'own', own: true, title_en: T('own', null, 'en'), title_he: T('own', null, 'he'), medium_en: 'your picture', medium_he: 'התמונה שלכם', surface: 'canvas', shape: 'rect', img: oc, nrm: n, size_in: [w0, w0 / ar], depth_in: 1.5, url: oc.toDataURL('image/jpeg', 0.8) };
    setWork('own');
  }

  function setWork(slug) {
    var w = workBySlug(slug); if (!w || !allowed(w)) return Promise.resolve();
    st.work = slug; st.scale = 1; buildStrips();
    lay = layout(w); pills(); refreshPop(); briefSoon(); urlSoon(); readout();
    if (!ready) return Promise.resolve();
    if (lay.held) note('note_pic_held');
    if (lay.photo) { buildCatch(lay.held ? workBySlug(sp.work.slug) : w); if (picMode()) ensurePic().then(req); req(); return Promise.resolve(); }
    return Promise.all([ensureSwap(true), buildArt(w)]).then(function () { return picMode() ? ensurePic() : null; }).then(function () { req(); tuneSoon(); }, function (err) { window.__lp.errors.push(String(err)); });
  }
  var spaceSeq = 0;
  function setSpace(id, keep) {
    var S = SPACES[id], seq = ++spaceSeq; if (!S) return Promise.resolve();
    keep = keep || {};
    sp = S; st.space = id; st.ceilFt = null; st.scale = 1; st.power = null;
    if (st.fx === 'picture' && !S.plates.picGood) st.fx = 'ceiling';
    $$('[data-fx]').forEach(function (b) { var on = b.getAttribute('data-fx') === st.fx; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
    var wslug = keep.work && workBySlug(keep.work) && allowed(workBySlug(keep.work), S) ? keep.work : (photoHere() ? S.work.slug : WORKS.filter(function (w) { return allowed(w, S); })[0].slug);
    st.work = wslug; lay = layout(workBySlug(wslug));
    buildStrips(); powerPanel(); readout(); pills();
    if (noGL) { plateStill(); return Promise.resolve(); }
    stage.classList.add('loading');
    PREP && delTex(PREP.tex); PREP = null; ready = false; picLoading = null;
    return platesOf(S, ['good', 'off', 'day']).then(function (imgs) {
      if (seq !== spaceSeq) return;
      if (!gl) initGL();
      prepareBase(imgs);
      var w0 = workBySlug(S.work.slug); if (w0 && w0.catch) workImg(w0).then(function (im) { extentOf(im, w0.slug); req(); });
      if (!S.calib || !S.calib.ceil || BAKE) return calibrate();
    }).then(function () {
      if (seq !== spaceSeq) return;
      ready = true; stage.classList.remove('loading'); root.classList.add('lp-live');
      return setWork(wslug);
    }).then(function () {
      if (seq !== spaceSeq) return;
      if (st.fx === 'picture') return ensurePic().then(function () { if (BAKE) return calibrate(); });
    }).then(function () { if (st.ba) setBa(true); req(); }, function (err) {
      if (seq !== spaceSeq) return;
      window.__lp.errors.push(String(err && err.message || err));
      if (/webgl/i.test(String(err))) toNoGL(); else { stage.classList.remove('loading'); note('note_failed'); }
    });
  }

  /* ==========================================================================================
     THE LIGHTING BRIEF: a title from their choices, their light now beside where I would put it,
     the rows with their sources, their wall three ways. Server-rendered for the default; live here.
     ========================================================================================== */
  function model() {
    var w = workBySlug(st.work) || {}, sz = lay && lay.sizeIn ? lay.sizeIn : sp.work.sizeIn, real = lay && lay.real ? lay.real : sz, a = Math.round(st.angle), drop = dropIn();
    var s = Math.tan(st.angle * D2R) * drop, rec = Math.tan(30 * D2R) * drop, zk = zoneOf(a), sf = surfOf(w);
    var L = Math.sqrt(s * s + drop * drop), Lrec = drop / Math.cos(30 * D2R);
    var need = Math.max(2 * Math.atan((real[0] / 2) / Lrec) / D2R, (Math.atan2(rec, drop - real[1] / 2) - Math.atan2(rec, drop + real[1] / 2)) / D2R);   /* the printed size, not the size drawn on a capped wall */
    var beam = RULES.geometry.standard_beams_deg.filter(function (b) { return b >= need; })[0] || null;
    var lvl = sf === 'photo' ? 'paper' : (/paper/i.test(w.medium_en || '') ? 'paper' : (sf === 'glazed' ? 'hard' : 'paint'));
    return { shown: lay && lay.capped ? lay.sizeIn : null, real: real, w: w, sz: sz, a: a, drop: drop, s: s, rec: rec, zk: zk, sf: sf, glazed: sf === 'glazed' || sf === 'varnished', L: L, Lrec: Lrec, need: need, beam: beam, lvl: lvl,
      pic: !!picMode(), tall: real[1] > RULES.picture_light.tall_work_limit_in,   /* the printed size decides, not the size drawn on this wall (g6) */ G: glareOf(st.angle, lay && lay.box || sp.work.box, sz), power: powerNow() };
  }
  function workTitle(m, L) { return m.w['title_' + L] || T('own', null, L); }
  function title(m, L) { return T('brief_title', { work: workTitle(m, L), size: by(m.real[0], m.real[1], L), where: sp['where_' + L], ft: ftT(ceilNow(), L) }, L); }
  function picRange(m, L) { return U('u_range_in', { a: nIn(m.real[0] * 0.5), b: nIn(m.real[0] * picMax()), ca: cm(m.real[0] * 0.5), cb: cm(m.real[0] * picMax()) }, L); }   /* of the printed width */
  function status(m, L) {
    var o = {}, zc = ZC[ZK[m.zk]];
    if (m.pic) {
      o.now = '<span class="zd3" style="background:' + ZC.good + '"></span>' + esc(T('now_pic', null, L));
      if (m.tall) { o.rec = esc(T('rec_pic_tall', { d: inCm(m.rec, L) }, L)); o.line = '<b>' + esc(T('line_tall', null, L)) + '</b>'; o.ok = false; }
      else { o.rec = esc(T('rec_pic_same', { a: nIn(m.real[0] * 0.5), b: nIn(m.real[0] * picMax()) }, L)); o.line = esc(T('line_ok', null, L)); o.ok = true; }
      return o;
    }
    o.now = '<span class="zd3" style="background:' + zc + '"></span>' + esc(T('now_zone', { zone: zoneName(m.zk, L), a: m.a, d: inCm(m.s, L) }, L));
    o.rec = esc(T('rec_ceil', { d: inCm(m.rec, L) }, L));
    var d = m.s - m.rec;
    if (Math.abs(d) < 1.25) { o.line = esc(T('line_ok', null, L)); o.ok = true; }
    else o.line = esc(T(d > 0 ? 'line_move_in' : 'line_move_out', { d: '\u0001' + inCm(Math.abs(d), L) + '\u0002' }, L)).replace('\u0001', '<b>').replace('\u0002', '</b>');
    return o;
  }
  function groups(m, L) {
    var g1 = [], g2 = [], g3 = [], w = m.w, fxr = RULES.fixtures[sp.fixture];
    g1.push({ k: T('k_space', null, L), v: sp['label_' + L] + '. ' + sp['constraint_' + L] });
    g1.push({ k: T('k_ceiling', null, L), v: st.ceilFt && st.ceilFt !== sp.ceilingFt ? T('ceil_v_set', { ft: ftCm(st.ceilFt, L), ft0: ftT(sp.ceilingFt, L) }, L) : T('ceil_v', { ft: ftCm(ceilNow(), L) }, L)  + lightRow(m, L) });
    g1.push({ k: T('k_artwork', null, L), v: T(sp['centerLine_' + L] ? 'art_v_own' : 'art_v', { title: workTitle(m, L), medium: w['medium_' + L] || '', size: by(m.real[0], m.real[1], L), wc: cm(m.real[0]), hc: cm(m.real[1]), c: inCm(pCenter(), L), line: sp['centerLine_' + L] || '' }, L) + (m.shown && !(lay && lay.held) ? T('shown_at', { size: by(m.shown[0], m.shown[1], L) }, L) : ''), src: T('src_curator', null, L) });
    var sx = m.sf === 'glazed' ? T('surf_glazed_x', null, L) : m.sf === 'varnished' ? T('surf_varnished_x', null, L) : (m.sf === 'relief' || m.sf === 'textured') ? T('surf_relief_x', null, L) : '';
    g1.push({ k: T('k_surface', null, L), v: T(st.surf === 'auto' ? 'surf_auto' : 'surf_set', { s: T('s_' + m.sf, null, L) }, L) + sx, src: T('src_choice', null, L) });
    if (!m.pic) {
      g1.push({ k: T('k_position', null, L), v: T('pos_v', { d: inCm(m.rec, L), dy: inCm(m.s, L), a: m.a }, L), src: T('src_geometry', null, L), warn: ZK[m.zk] === 'wrong' });
      g1.push({ k: T('k_aim', null, L), v: T('aim_v', { zone: zoneName(m.zk, L).toLowerCase() }, L), src: T('src_designers', null, L) });
      g1.push({ k: T('k_throw', null, L), v: T('throw_v', { l: inCm(m.L, L), lr: inCm(m.Lrec, L) }, L), src: T('src_geometry', null, L) });
    }
    if (m.glazed) g1.push({ k: T('k_glare', null, L), v: (m.G.hit ? T('glare_hit', { s: T(m.sf === 'glazed' ? 'glare_glaze' : 'glare_varnish', null, L) }, L) : T('glare_clear', null, L)) + T('glare_eye', { eye: T(sp.eyeIn < 55 ? 'seated' : 'standing', null, L), h: inCm(sp.eyeIn, L) }, L), src: T('src_geometry', null, L), warn: m.G.hit });
    else g1.push({ k: T('k_glare', null, L), v: T('glare_none', null, L), src: T('src_geometry', null, L) });
    /* the fixture line follows the size warning: a work over 40 in tall gets a ceiling light, also when the picture light is chosen */
    g2.push({ k: T('k_fixture', null, L), v: m.pic ? (m.tall ? T('fx_tall_v', { fixture: fxr[L] }, L) : T('fx_pic_v', null, L)) : fxr[L] });
    var PW = RULES.power.choices[m.power];
    g2.push({ k: T(m.pic && !m.tall ? 'k_power' : 'k_power_ceil', null, L), v: PW[L] + '. ' + PW['c_' + L], src: T('src_practice', null, L), power: true });
    if (m.pic && !m.tall) g2.push({ k: T('k_piclight', null, L), v: T('piclight_v', { range: picRange(m, L) }, L), src: T('src_makers', null, L) });
    if (!m.pic || m.tall) g2.push({ k: T('k_beam', null, L), v: (m.beam ? T('beam_v', { b: m.beam, name: RULES.geometry.beam_names[m.beam][L], need: Math.round(m.need) }, L) : T('beam_none', { need: Math.round(m.need) }, L)) + (st.beam !== 'auto' && !m.pic ? T('beam_yours', { b: st.beam }, L) : ''), src: T('src_geometry', null, L) });
    g2.push({ k: T('k_color', null, L), v: RULES.color[L], src: T('src_cci_led', null, L) });
    g2.push({ k: T('k_uv', null, L), v: RULES.uv[L], src: T('src_cci', null, L) });
    var lv = RULES.levels[m.lvl];
    g3.push({ k: T('k_level', null, L), v: U('u_lux', { n: L === 'he' ? (lv.lux_he || lv.lux) : lv.lux }, L) + '. ' + lv[L], src: T(lv.src || 'src_levels', null, L) });
    g3.push({ k: T('k_dimming', null, L), v: RULES.dimming[L], src: T('src_cci_led', null, L) });
    g3.push({ k: T('k_mistake', null, L), v: (RULES.mistakes[m.sf === 'textured' ? 'relief' : m.sf] || RULES.mistakes.canvas)[L] });
    return [{ h: T('g_where', null, L), rows: g1 }, { h: T('g_buy', null, L), rows: g2 }, { h: T('g_live', null, L), rows: g3 }];
  }
  function listHtml(m, L) {
    var h = [];
    groups(m, L).forEach(function (gr) {
      h.push('<h4 class="bg-h">' + esc(gr.h) + '</h4><dl>');
      gr.rows.forEach(function (r) {
        h.push('<div class="r"><dt>' + esc(r.k) + '</dt><dd' + (r.warn ? ' class="warn"' : '') + (r.power ? ' data-row="power"' : '') + '>' + esc(r.v) + (r.src ? '<span class="src">' + esc(r.src) + '</span>' : '') + '</dd></div>');
      });
      h.push('</dl>');
    });
    return h.join('');
  }
  var briefT = 0;
  function briefSoon() { clearTimeout(briefT); briefT = setTimeout(briefNow, 140); }
  function briefNow() {
    if (!sp || !lay) return;
    var m = model();
    setSlot('btitle', twin(function (L) { return title(m, L); }));
    setSlot('bcap', twin(function (L) { return esc(sp['cap_' + L]); }), true);   /* unsigned */
    var so = twin(function (L) { return status(m, L); });
    setSlot('bnow', { en: so.en.now, he: so.he.now }, true); setSlot('brec', { en: so.en.rec, he: so.he.rec }, true); setSlot('bline', { en: so.en.line, he: so.he.line }, true);
    $$('[data-slot="bline"]').forEach(function (e) { e.classList.toggle('ok', !!so.en.ok); });
    setSlot('blist', twin(function (L) { return listHtml(m, L); }), true);
    setSlot('bmini', twin(function (L) { return T('mini_tag', { t: T(st.day ? 'mini_tag_day' : 'mini_tag_night', null, L), f: m.pic ? T('mini_pic', null, L) : m.a + '°' }, L); }));
    drawSide(m); drawPlan(m); mini();
  }
  function mini() {
    var c = $('[data-lp-mini]'); if (!c) return;
    var W = 480, H = 360; if (c.width !== W) { c.width = W; c.height = H; }
    var x = c.getContext('2d');
    if (!ready || !CROP || noGL) { var im = fb; if (im && im.complete && im.naturalWidth) { try { x.drawImage(im, 0, 0, W, H); } catch (e) {} } return; }
    var b = lay && lay.box ? lay.box : sp.work.box;
    var fx = (b[0] + b[2] / 2) / sp.plate[0], fy = ((b[1] + b[3] / 2) * 0.75 + sp.fixturePx[1] * 0.25) / sp.plate[1];
    var sw = Math.min(1, Math.max(b[2] / sp.plate[0] * 2.4, 0.38)) * cv.width / CROP[2], sh2 = sw * H / W;
    var cxp = (fx - CROP[0]) / CROP[2] * cv.width, cyp = (fy - CROP[1]) / CROP[3] * cv.height;
    var sx = clamp(cxp - sw / 2, 0, Math.max(0, cv.width - sw)), sy = clamp(cyp - sh2 / 2, 0, Math.max(0, cv.height - sh2));
    try { draw(); x.drawImage(cv, sx, sy, Math.min(sw, cv.width), Math.min(sh2, cv.height), 0, 0, W, H); } catch (e) {}
  }
  function line(x1, y1, x2, y2, s2) { return '<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" ' + s2 + '/>'; }
  function rect(x, y, w, h, s2) { return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + Math.max(0, w).toFixed(1) + '" height="' + Math.max(0, h).toFixed(1) + '" ' + s2 + '/>'; }
  function text(x, y, t, cls, anchor) { return '<text x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" class="' + cls + '"' + (anchor ? ' text-anchor="' + anchor + '"' : '') + '>' + esc(t) + '</text>'; }
  function dimH(x1, x2, y, label, g) {
    var a = Math.min(x1, x2), b = Math.max(x1, x2), s2 = 'stroke="' + (g ? 'rgba(242,240,236,0.55)' : '#D6B67A') + '" stroke-width="1"' + (g ? ' stroke-dasharray="3 3"' : '');
    return line(a, y, b, y, s2) + line(a, y - 4, a, y + 4, s2) + line(b, y - 4, b, y + 4, s2) + (label ? text((a + b) / 2, y - 6, label, g ? 'bsv-g' : 'bsv-l', 'middle') : '');
  }
  function sideSvg(m, L) {
    var W = 440, Hh = 210, o = [], Hc = ceilNow() * 12, center = pCenter(), lightH = Hc - (sp.fixtureDropIn || 0),   /* the rule's 57 in center and the printed light height, as in the rows */ top = center + m.sz[1] / 2, bot = center - m.sz[1] / 2;
    var curX = m.pic ? 7 : m.s, recX = m.pic ? 7 : m.rec, D = Math.max(curX, recX, 72) + 26, l = 46, r = 18, t = 34, b = 22;
    var k = Math.min((W - l - r) / D, (Hh - t - b) / Hc), floorY = t + Hc * k + ((Hh - t - b) - Hc * k) / 2, ceilY = floorY - Hc * k;
    var X = function (i) { return l + i * k; }, Y = function (i) { return floorY - i * k; }, ink = 'stroke="#F2F0EC" stroke-opacity="0.42" stroke-width="1"';
    o.push(line(l, ceilY, W - r, ceilY, ink) + line(l, floorY, W - r, floorY, ink) + line(l, ceilY, l, floorY, 'stroke="#F2F0EC" stroke-opacity="0.7" stroke-width="1.6"'));
    o.push(text(W - r, ceilY - 6, T('lg_ceiling', { ft: ftCm(ceilNow(), L) }, L), 'bsv-m', 'end'));
    o.push(rect(l, Y(top), Math.max(3, (m.w.depth_in || 1.5) * k + 2), (top - bot) * k, 'fill="#B4553C"'));
    o.push(text(l - 10, Y(center) + 3.5, U('u_in', { n: nIn(center) }, L), 'bsv-m', 'end'));
    var ex = X(72), ey = Y(sp.eyeIn);
    o.push('<circle cx="' + ex.toFixed(1) + '" cy="' + (ey - 5).toFixed(1) + '" r="4" fill="none" ' + ink + '/>' + line(ex, ey, ex, floorY, ink));
    var zc = m.pic ? ZC.good : ZC[ZK[m.zk]];
    if (m.pic) {
      o.push(line(l, Y(top + 3), l + 7 * k, Y(top + 3), 'stroke="' + zc + '" stroke-width="3" stroke-linecap="round"') + text(l + 9 * k + 4, Y(top + 3) + 4, T('lg_pic_side', null, L), 'bsv-l'));
    } else {
      var ly = Y(lightH) + 4, ghost = Math.abs(curX - recX) >= 1.25;
      if (ghost) o.push(line(X(recX), ly, l, Y(center), 'stroke="#F2F0EC" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="4 3"') + '<circle cx="' + X(recX).toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="5" fill="#0D0D12" stroke="#F2F0EC" stroke-opacity="0.6" stroke-width="1" stroke-dasharray="2 2"/>');
      o.push(line(X(curX), ly, l, Y(center), 'stroke="' + zc + '" stroke-width="1.6"') + '<circle cx="' + X(curX).toFixed(1) + '" cy="' + ly.toFixed(1) + '" r="5.5" fill="' + zc + '" stroke="#0D0D12" stroke-width="1.5"/>');
      o.push(text(X(curX) + 8, ly + 24, m.a + '°', 'bsv-l'));
      o.push(dimH(l, X(curX), ceilY - 14, inCm(curX, L)));
      if (ghost) o.push(dimH(l, X(recX), floorY + 14, T('mine', null, L) + ' ' + inCm(recX, L), true));
    }
    return { vb: '0 0 ' + W + ' ' + Hh, body: o.join('') };
  }
  function planSvg(m, L) {
    var W = 440, Hh = 178, o = [], curX = m.pic ? 0 : m.s, recX = m.pic ? 0 : m.rec, deep = Math.max(curX, recX, 24) + 14;
    var span = Math.max(m.sz[0] * 1.7, m.sz[0] + 40), k = Math.min((W - 60) / span, (Hh - 62) / deep), cx = W / 2, wy = 34;
    var X = function (i) { return cx + i * k; }, Y = function (i) { return wy + i * k; }, zc = m.pic ? ZC.good : ZC[ZK[m.zk]];
    o.push(rect(cx - span * k / 2, wy - 8, span * k, 8, 'fill="#F2F0EC" fill-opacity="0.08"') + line(cx - span * k / 2, wy, cx + span * k / 2, wy, 'stroke="#F2F0EC" stroke-opacity="0.7" stroke-width="1.6"'));
    o.push(text(cx - span * k / 2, wy + 15, T('lg_artwall', null, L), 'bsv-m'));
    o.push(rect(X(-m.sz[0] / 2), wy, m.sz[0] * k, Math.max(3, (m.w.depth_in || 1.5) * k), 'fill="#B4553C"'));
    o.push(dimH(X(-m.sz[0] / 2), X(m.sz[0] / 2), wy - 12, T('lg_wide', { d: inCm(m.real[0], L) }, L)));   /* labelled with the printed width */
    if (m.pic) {
      var pw = m.sz[0] * 0.6;
      o.push(line(X(-pw / 2), wy + 6, X(pw / 2), wy + 6, 'stroke="' + zc + '" stroke-width="3" stroke-linecap="round"') + text(cx, wy + 26, T('lg_pic_plan', { a: nIn(m.real[0] * 0.5), b: nIn(m.real[0] * picMax()) }, L), 'bsv-l', 'middle'));
    } else {
      var ghost = Math.abs(curX - recX) >= 1.25;
      if (ghost) o.push('<circle cx="' + cx.toFixed(1) + '" cy="' + Y(recX).toFixed(1) + '" r="5" fill="none" stroke="#F2F0EC" stroke-opacity="0.6" stroke-width="1" stroke-dasharray="2 2"/>' + text(cx - 22, Y(recX) + 4, T('mine', null, L) + ' ' + inCm(recX, L), 'bsv-g', 'end'));
      o.push('<circle cx="' + cx.toFixed(1) + '" cy="' + Y(curX).toFixed(1) + '" r="6" fill="' + zc + '" stroke="#0D0D12" stroke-width="1.5"/>');
      var dx = cx + 16; o.push(line(dx, wy, dx, Y(curX), 'stroke="#D6B67A" stroke-width="1"') + text(dx + 7, (wy + Y(curX)) / 2 + 2, T('lg_out', { d: inCm(curX, L) }, L), 'bsv-l') + text(dx + 7, (wy + Y(curX)) / 2 + 15, T('lg_centered', null, L), 'bsv-m'));
    }
    return { vb: '0 0 ' + W + ' ' + Hh, body: o.join('') };
  }
  function drawSvg(sel, fn, m) {
    LANGS.forEach(function (L) {
      $$(sel + '[data-l="' + L + '"]').forEach(function (sv) { var r = fn(m, L); sv.setAttribute('viewBox', r.vb); sv.innerHTML = r.body; });
    });
  }
  function drawSide(m) { drawSvg('svg[data-lp-side]', sideSvg, m); }
  function drawPlan(m) { drawSvg('svg[data-lp-plan]', planSvg, m); }

  /* ---------- the address: every choice is in it, so a brief links back to the exact setup ---------- */
  function stateQuery() {
    var q = ['space=' + encodeURIComponent(sp.id)];
    if (st.work && st.work !== 'own' && st.work !== sp.work.slug) q.push('work=' + encodeURIComponent(st.work));
    if (st.ceilFt && st.ceilFt !== sp.ceilingFt) q.push('ceil=' + st.ceilFt);
    if (st.fx !== 'ceiling') q.push('fx=' + st.fx);
    if (st.power) q.push('pw=' + st.power);
    if (Math.round(st.angle) !== 30) q.push('a=' + Math.round(st.angle));
    return q.join('&');
  }
  function stateUrl() { return CANON + '?' + stateQuery(); }
  var urlT = 0;
  function urlSoon() {
    if (!sp || !ready && !noGL) return;
    clearTimeout(urlT);
    urlT = setTimeout(function () {
      try { var q = stateQuery(); history.replaceState(history.state, '', location.pathname + '?' + q + location.hash); } catch (e) {}
    }, 300);
  }
  function readUrl() {
    var o = {}, s = location.search.replace(/^\?/, '');
    s.split('&').forEach(function (kv) { if (!kv) return; var p = kv.split('='); o[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || ''); });
    return o;
  }

  function briefText() {
    var L = curLang(), m = model(), g = groups(m, L), o = status(m, L), strip = function (h) { var d = document.createElement('div'); d.innerHTML = h; return d.textContent.replace(/\s+/g, ' ').trim(); };
    var lines = [title(m, L), T('prepared', null, L), T('brief_link', { url: stateUrl() }, L), '', T('now_k', null, L) + ': ' + strip(o.now), T('rec_k', null, L) + ': ' + strip(o.rec), strip(o.line), ''];
    g.forEach(function (gr) { lines.push(gr.h.toUpperCase()); gr.rows.forEach(function (r) { lines.push(r.k + ': ' + r.v + (r.src ? ' [' + r.src + ']' : '')); }); lines.push(''); });
    return lines.concat(RULES.disclaimers[L]).join('\n');
  }
  $('[data-lp-copy]').addEventListener('click', function () {
    if (!window.__lp.ready) return;
    var t = briefText(), btn = this, L = curLang();
    window.__lp.lastBrief = t;
    var done = function (ok) {
      setSlot('copybtn', twin(function (LL) { return T(ok ? 'copied' : 'copy', null, LL); }));
      btn.classList.toggle('done', ok);
      setSlot('copied', twin(function (LL) { return T(ok ? 'copied_msg' : 'copy_fail', null, LL); }));
      $('[data-slot="copied"]').classList.add('on');
      setTimeout(function () { $('[data-slot="copied"]').classList.remove('on'); setSlot('copybtn', twin(function (LL) { return T('copy', null, LL); })); btn.classList.remove('done'); }, 3600);
    };
    var fallback = function () { try { var ta = document.createElement('textarea'); ta.value = t; ta.setAttribute('readonly', ''); ta.style.position = 'absolute'; ta.style.left = '-9999px'; document.body.appendChild(ta); ta.select(); var ok = document.execCommand && document.execCommand('copy'); document.body.removeChild(ta); done(!!ok); } catch (e) { done(false); } };
    try { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(function () { done(true); }, fallback); else fallback(); } catch (e) { fallback(); }
    void L;
  });

  if (window.ResizeObserver) new ResizeObserver(function () { req(); }).observe(stage); else window.addEventListener('resize', req);
  /* the language switch: the twins are already current; the slider's words follow it */
  if (window.MutationObserver) new MutationObserver(function () { if (sp && WORKS && lay) { readout(); } }).observe(document.body, { attributes: true, attributeFilter: ['class'] });

  /* ---------- the check: re-composite at plate resolution and compare against the photograph ---------- */
  function measure(a, mode) {
    var keep = { a: st.angle, w: cv.width, h: cv.height, m: forceMode, l: lay };
    st.angle = a; cv.width = PREP.TW; cv.height = PREP.TH;
    function shot(md) {
      forceMode = md; if (md === 1) { lay = layout(workBySlug(sp.work.slug)); lay.texW = keep.l && keep.l.texW || lay.texW; } else lay = keep.l;
      setUniforms(md); gl.uniform4f(U_.uCrop, 0, 0, 1, 1); gl.uniform1f(U_.uSplit, -1); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      var buf = new Uint8Array(PREP.TW * PREP.TH * 4); gl.readPixels(0, 0, PREP.TW, PREP.TH, gl.RGBA, gl.UNSIGNED_BYTE, buf); return buf;
    }
    var r0 = shot(0), r2 = shot(mode), s = PREP.s;
    function stats(rc) {
      var x0 = Math.round(rc[0] * s), x1 = Math.round(rc[2] * s), y0 = Math.round(rc[1] * s), y1 = Math.round(rc[3] * s), se = 0, ae = 0, n = 0, sb = [0, 0, 0];
      for (var y = y0; y < y1; y++) for (var x = x0; x < x1; x++) {
        var q = ((PREP.TH - 1 - y) * PREP.TW + x) * 4;
        for (var c = 0; c < 3; c++) { var d = r0[q + c] - r2[q + c]; se += d * d; ae += Math.abs(d); sb[c] += r2[q + c] - r0[q + c]; n++; }
      }
      return { meanAbs: +(ae / n).toFixed(2), psnr: +(10 * Math.log10(255 * 255 / Math.max(se / n, 1e-9))).toFixed(1), bias: sb.map(function (v) { return +(v / (n / 3)).toFixed(1); }) };
    }
    var b = sp.work.box, inner = [b[0] + b[2] * 0.1, b[1] + b[3] * 0.1, b[0] + b[2] * 0.9, b[1] + b[3] * 0.9];
    var res = { space: sp.id, angle: a, mode: mode, work: stats(inner), workPlusShadow: stats(sp.work.hole) };
    forceMode = keep.m; lay = keep.l; st.angle = keep.a; cv.width = keep.w; cv.height = keep.h; draw();
    return res;
  }
  /* the rendered plate, at plate resolution, for the checks (canvas pixels top-down, RGBA) */
  function grab() {
    var keep = { w: cv.width, h: cv.height };
    cv.width = PREP.TW; cv.height = PREP.TH; var md = curMode(); setUniforms(md); gl.uniform4f(U_.uCrop, 0, 0, 1, 1); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    var buf = new Uint8Array(PREP.TW * PREP.TH * 4); gl.readPixels(0, 0, PREP.TW, PREP.TH, gl.RGBA, gl.UNSIGNED_BYTE, buf);
    cv.width = keep.w; cv.height = keep.h; draw();
    return { w: PREP.TW, h: PREP.TH, s: PREP.s, data: buf };
  }

  /* fix 1, closed loop: the render's color over the work's opaque pixels against its own source file (R/G, B/G) */
  function ratiosOn(g, box, img) {
    var s = g.s, bw = Math.max(1, Math.round(box[2] * s)), bh = Math.max(1, Math.round(box[3] * s)), c = document.createElement('canvas'); c.width = bw; c.height = bh;
    var e = extentOf(img, img.src), iw = img.naturalWidth, ih = img.naturalHeight;
    var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, e[0] * iw, e[1] * ih, e[2] * iw, e[3] * ih, 0, 0, bw, bh); var a = x.getImageData(0, 0, bw, bh).data, r = [0, 0, 0], q = [0, 0, 0];
    for (var yy = 0; yy < bh; yy += 2) for (var xx = 0; xx < bw; xx += 2) {
      var k = (yy * bw + xx) * 4; if (a[k + 3] < 240) continue;
      var tx = Math.round(box[0] * s) + xx, ty = Math.round(box[1] * s) + yy; if (tx < 0 || ty < 0 || tx >= g.w || ty >= g.h) continue;
      var i = ((g.h - 1 - ty) * g.w + tx) * 4;
      for (var ch = 0; ch < 3; ch++) { r[ch] += LIN[g.data[i + ch]]; q[ch] += LIN[a[k + ch]]; }
    }
    return [(r[0] / r[1]) / (q[0] / q[1]), (r[2] / r[1]) / (q[2] / q[1])];
  }
  var TUNE = {};
  /* the share of a cutout's own extent that is opaque: a work of separate pieces (plates, fans) casts one soft silhouette,
     not one shadow per sample step (the streak copies of round 3) */
  function coverOf(img, uv) {
    try {
      var c = document.createElement('canvas'); c.width = c.height = 64; var x = c.getContext('2d', { willReadFrequently: true }), iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
      x.drawImage(img, uv[0] * iw, uv[1] * ih, uv[2] * iw, uv[3] * ih, 0, 0, 64, 64);
      var d = x.getImageData(0, 0, 64, 64).data, n = 0; for (var i = 3; i < d.length; i += 4) if (d[i] > 128) n++;
      return n / 4096;
    } catch (e) { return 1; }
  }
  function tuneSoon() { var w = workBySlug(st.work); if (w && artTex) setTimeout(function () { tuneColor(w); }, 0); }
  function tuneColor(w) {
    var pm = picMode();
    if (!gl || noGL || !w || w.own || !w.ref || DBG.empty || curMode() !== 1 || (pm && !(PREP && PREP.tex.ePic && PREP.tex.picA))) return;
    var key = sp.id + '/' + w.slug + (pm ? '/pic' : ''); if (TUNE[key]) return;   /* the picture light has its own tune, by night only */
    TUNE[key] = { n: [1, 1, 1], d: [1, 1, 1] };
    workImg(w).then(function (img) {
      if (!lay || st.work !== w.slug || curMode() !== 1 || picMode() !== pm) { delete TUNE[key]; return; }
      var keepD = tday, out = {};
      [['n', 0, w.ref.n], ['d', 1, w.ref.d || w.ref.n]].slice(0, pm ? 1 : 2).forEach(function (t) {
        for (var it = 0; it < 2; it++) {   /* two passes: the shoulder makes it a little nonlinear */
          tday = t[1]; var rr = ratiosOn(grab(), lay.box, img), rel = [rr[0] / t[2][0], rr[1] / t[2][1]], c0 = TUNE[key][t[0]];
          TUNE[key][t[0]] = [c0[0] * clamp(rel[0], 0.99, 1.05) / rel[0], 1, c0[2] * clamp(rel[1], 0.91, 0.99) / rel[1]];
          out[t[0]] = rel;
        }
      });
      tday = keepD; window.__lp.tune = { key: key, rel: out, corr: TUNE[key] }; req();
    });
  }

  /* the bake's check: the photographed work rendered through the swap path, against the photograph, per channel */
  function checkFix() {
    var w0 = workBySlug(sp.work.slug), keepF = forceMode, keepL = lay;
    if (sp.calib) sp.calib.fix = [1, 1, 1];
    forceMode = 1; lay = layout(w0);
    return Promise.all([buildArt(w0), workImg(w0), ensureSwap(true)]).then(function (r) {
      var g1 = grab(); forceMode = 0; lay = layout(w0); var g0 = grab(); forceMode = keepF; lay = keepL;
      var b = sp.work.box, s = g1.s, bw = Math.round(b[2] * s), bh = Math.round(b[3] * s), c = document.createElement('canvas'); c.width = bw; c.height = bh;
      var e2 = extentOf(r[1], r[1].src), x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(r[1], e2[0] * r[1].naturalWidth, e2[1] * r[1].naturalHeight, e2[2] * r[1].naturalWidth, e2[3] * r[1].naturalHeight, 0, 0, bw, bh); var a = x.getImageData(0, 0, bw, bh).data, m0 = [0, 0, 0], m1 = [0, 0, 0];
      for (var yy = 0; yy < bh; yy += 2) for (var xx = 0; xx < bw; xx += 2) {
        if (a[(yy * bw + xx) * 4 + 3] < 245) continue;
        var tx = Math.round(b[0] * s) + xx, ty = Math.round(b[1] * s) + yy, i = ((g1.h - 1 - ty) * g1.w + tx) * 4;
        for (var k = 0; k < 3; k++) { m0[k] += LIN[g0.data[i + k]]; m1[k] += LIN[g1.data[i + k]]; }
      }
      var f = m0.map(function (v, k) { return +(v / Math.max(m1[k], 1e-6)).toFixed(4); });
      sp.calib.fix = f; sp.calib.photo = ratiosOn(g0, sp.work.box, r[1]).map(function (v) { return +v.toFixed(4); });
      var kd = tday; tday = 1; forceMode = 0; lay = layout(w0); var gd = grab(); tday = kd; forceMode = keepF; lay = keepL;
      sp.calib.photoDay = ratiosOn(gd, sp.work.box, r[1]).map(function (v) { return +v.toFixed(4); }); draw(); return f;
    });
  }

  /* ---------- start ---------- */
  var BAKE = /[?&]lpbake=1/.test(location.search);
  function start(d) {
    DATA = d; STR = d.strings; RULES = d.rules; SPACES = d.spaces; WORKS = d.works; IMG = d.img; CANON = root.getAttribute('data-canonical') || RULES.canonical;
    for (var sid in SPACES) SPACES[sid].id = sid;
    var q = readUrl(), alias = RULES.preset_alias || {};
    var pre = root.getAttribute('data-preset') || DATA.order[0]; pre = alias[pre] || pre;
    var heldL = DATA.held || [], okSp = function (id) { return !!SPACES[id] && heldL.indexOf(id) < 0; }, firstOk = DATA.order.filter(okSp)[0];
    var sid0 = okSp(q.space) ? q.space : (okSp(pre) ? pre : firstOk);
    st.fx = q.fx === 'picture' || (!q.fx && root.getAttribute('data-fx') === 'picture') ? 'picture' : 'ceiling';
    var pw0 = q.pw || root.getAttribute('data-pw');
    var ang = q.a != null && q.a !== '' && !isNaN(+q.a) ? clamp(+q.a, A_MIN, A_MAX) : 30;
    var ceil0 = q.ceil && !isNaN(+q.ceil) ? +q.ceil : null;
    sp = SPACES[sid0];
    try { if (!document.createElement('canvas').getContext('webgl2')) throw new Error('no webgl2'); } catch (e) { toNoGL(); }
    if (!noGL) { cv.style.display = ''; }
    /* restore in order: the space first (it resets the rest), then the work, the ceiling, the fixture, the power and the angle */
    return setSpace(sid0, { work: q.work }).then(function () {
      if (ceil0 && CEILS.indexOf(ceil0) >= 0) st.ceilFt = ceil0 === sp.ceilingFt ? null : ceil0;
      if (pw0 && RULES.power.choices[pw0]) st.power = pw0 === sp.power ? null : pw0;
      st.angle = ang;
      powerPanel(); pills();
      return st.fx === 'picture' ? setFx('picture') : null;
    }).then(function () {
      readout(); briefNow(); req();
      window.__lp.ready = true;
      var wk0 = window.__lpWake; window.__lpWake = null;
      if (!pending && wk0 && wk0.closest) pending = wk0.closest('[data-work],[data-space],[data-fx],[data-tod],[data-ba],[data-pop],[data-pw]');
      if (pending && root.contains(pending)) { var t = pending; pending = null; t.click(); }
    });
  }
  window.__lp.api = {
    set: function (v) { firstTouch(); setAngle(v); }, tod: setTod, work: setWork, space: setSpace, fx: setFx, ba: setBa, power: setPower,
    opt: function (k, v) { if (k === 'beam') st.beam = v; else if (k === 'surf') st.surf = v; else if (k === 'ceil') { st.ceilFt = v; } else if (k === 'scale') { st.scale = v; lay = layout(workBySlug(st.work)); } else if (k === 'split') st.split = v; pills(); readout(); req(); briefSoon(); },
    measure: measure, grab: grab, mode: function (m) { forceMode = m; lay = layout(workBySlug(st.work)); if (m === 1 && lay && !lay.photo) return buildArt(workBySlug(st.work)).then(req); req(); },
    state: function () { return { space: sp.id, work: st.work, angle: st.angle, fx: st.fx, ba: st.ba, power: powerNow(), lay: lay, prepMs: PREP && PREP.ms, noGL: noGL, mode: ready ? curMode() : -1, grain: PREP && PREP.grain, picA: PREP && PREP.pic && PREP.pic.A, ePic: !!(PREP && PREP.tex.picA), calib: sp.calib, url: stateUrl(), crop: CROP, ringN: PREP && PREP.ringN, rim: PREP && PREP.rim }; },
    brief: function () { briefNow(); return briefText(); }, briefText: briefText, model: function () { var m = model(); return { s: m.s, rec: m.rec, beam: m.beam, need: m.need, lvl: m.lvl, power: m.power, pic: m.pic, tall: m.tall }; },
    ratios: function (day) { var w = workBySlug(st.work), keep = tday; tday = day ? 1 : 0; var g = grab(); tday = keep; draw(); return workImg(w).then(function (img) { return ratiosOn(g, lay.box, img); }); },
    checkFix: checkFix, calibrate: function () { return calibrate().then(function () { return sp.calib; }); },
    syn: function () { return picSyn() ? synBar() : null; }, dbg: DBG, box: function () { return { box: lay && lay.box || sp.work.box, photoBox: sp.work.box, plate: sp.plate, ppi: sp.pxPerIn, crop: CROP, cv: [cv.width, cv.height] }; },
    pic: ensurePic, own: useOwn, openCrop: openCrop, detect: detectQuad, draw: function () { draw(); }, uniforms: function () { return { grad: gradFor(st.angle, st.beam, lay && lay.box || sp.work.box), bAuto: bAuto() }; }
  };
  /* the data is a script (lighting.py writes js/lighting-data.js, one global): the site's publish step does not ship .json */
  new Promise(function (ok, no) {
    if (window.THEODORA_LIGHTING) return ok(window.THEODORA_LIGHTING);
    var s = document.createElement('script'); s.src = root.getAttribute('data-data'); s.async = true;
    s.onload = function () { window.THEODORA_LIGHTING ? ok(window.THEODORA_LIGHTING) : no(new Error('data missing')); };
    s.onerror = function () { no(new Error('data ' + s.src)); };
    document.head.appendChild(s);
  }).then(start).catch(function (err) {
    window.__lp.err = String(err && err.stack || err); toNoGL();
  });
})();
