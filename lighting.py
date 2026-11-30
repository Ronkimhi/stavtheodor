#!/usr/bin/env python3
"""The art lighting planner, server side (stavtheodor.com, 2026-11-29).

content/lighting/ holds the rules (every number with its source label), the per-space calibration, the works and the
two-language string table. This module computes from them and renders, for a page and its preset, the block that exists
with JavaScript off: the answer to the page's question, the readout for the default scenario, the Power panel, the worked
examples (each space at its own ceiling), the setback by ceiling height, and the brief's text. It also writes the data
file the script fetches (content/ is not where the page reads from), and checks itself.

  python3 -c "import lighting; lighting.selftest()"        the gate (numbers, parity, Hebrew, dashes)
  python3 lighting.py data                                  writes js/lighting-data.js (window.THEODORA_LIGHTING)
  python3 lighting.py harness                               writes harness.html and harness-battery.html (local check)

The script (js/lighting-planner.js) computes the same numbers from the same files and the same string table, so the
page, the live guide and the tool cannot drift apart: selftest() asserts the guide's table, and the harness test asserts
that every server-rendered number equals what the engine shows for that space.
"""
import html as H
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, 'content', 'lighting')
IMG = '/images/lighting/'
JS_SRC = '/js/lighting-planner.js?v=20261129g8'
DATA_SRC = '/js/lighting-data.js?v=20261129p1'   # a script, not .json: the site's publish step does not ship .json
CSS_SRC = '/css/lighting.css?v=20261129p1'
SITE = 'https://stavtheodor.com'
WRITE_PATH = '/contact/'
TAN30 = math.tan(math.radians(30))


def _load(name):
    return json.load(open(os.path.join(CONTENT, name), encoding='utf-8'))


RULES, STR, SPACES, WORKS = _load('rules.json'), _load('strings.json'), _load('spaces.json'), _load('works.json')
WORK = {w['slug']: w for w in WORKS}
PICMAX = RULES['picture_light']['width_max_pct'] / 100   # makers' rule: half to two thirds of the work's width


def held():
    return set(RULES.get('spaces_held', []))


def order_all():
    """Every space with its plates and its photographed work (held ones included: the engine greys them)."""
    out = []
    for sid, s in SPACES.items():
        if s['work']['slug'] not in WORK:
            continue
        if os.path.isdir(os.path.join(ROOT, 'images', 'lighting')) and not os.path.isfile(os.path.join(ROOT, 'images', 'lighting', 'spaces', sid, 'good.webp')):
            continue
        out.append(sid)
    return out


def order():
    """The spaces the planner offers: a space whose photographed work was removed (an uncleared work) or whose plates are
    missing drops out by itself, so clearing a work is one entry less in works.json plus its plates."""
    return [sid for sid in order_all() if sid not in held()]   # rules.spaces_held: out of the table, the text and the block


# ---------------------------------------------------------------- numbers (the same as the script, halves up)
def half_up(x):
    return math.floor(x + 0.5)


def rh(x):
    return math.floor(x * 2 + 0.5) / 2


def n_in(x):
    r = rh(x)
    return str(int(r)) if r % 1 == 0 else f'{r:.1f}'


def cm(x):
    return half_up(x * 2.54)


def n_ft(ft):
    return str(int(ft)) if ft % 1 == 0 else f'{ft:.1f}'


def T(key, v=None, L='en'):
    s = STR[L].get(key, STR['en'].get(key, key))
    if v:
        s = re.sub(r'\{(\w+)\}', lambda m: str(v[m.group(1)]) if m.group(1) in v else m.group(0), s)
    return s


def in_cm(x, L):
    return T('u_in_cm', {'n': n_in(x), 'cm': cm(x)}, L)


def ft_cm(ft, L):
    return T('u_ft_cm', {'n': n_ft(ft), 'cm': half_up(ft * 30.48)}, L)


def ft_t(ft, L):
    return T('u_ft', {'n': n_ft(ft)}, L)


def by(w, h, L):
    return T('u_by', {'w': n_in(w), 'h': n_in(h)}, L)


def drop_of(ceiling_ft, center_in=57, fixture_drop_in=0):
    """The one rule for every row, table and the engine: the light's height above the center of the work is the ceiling
    height less the center height, less any stated fixture drop (a light hung below the ceiling, shown in its row)."""
    return ceiling_ft * 12 - center_in - fixture_drop_in


def setback(ceiling_ft, center_in=57, fixture_drop_in=0):
    """The guide's rule: tan(30 deg) times the height of the light above the center of the work."""
    return TAN30 * drop_of(ceiling_ft, center_in, fixture_drop_in)


CENTER = RULES['geometry']['art_center_in']   # the guide's center line (57 in; the live guides say 57 to 60)


def center_of(s):
    """The center a space prints: the rule's 57 in, or the space's own where its photograph and the placement spec put it
    elsewhere (office 84, restaurant 68), always printed with its reason (centerLine) and the 57 in alternative."""
    return s.get('printCenterIn', CENTER)


def print_drop(s):
    """Every printed height, setback and throw: the ceiling (less any stated fixture drop) above the guide's 57 in center."""
    return max(18, drop_of(s['ceilingFt'], center_of(s), s.get('fixtureDropIn', 0)))


def size_of(s):
    """The work's catalog size, the same in every space (never the plate's drawn size)."""
    w = WORK.get(s['work']['slug'])
    return w['size_in'] if w and w.get('size_in') else s['work']['sizeIn']


def space_drop(s):
    """The renderer's own calibration (data dropIn); never printed."""
    return max(18, drop_of(s['ceilingFt'], s['artCenterIn'], s.get('fixtureDropIn', 0)))


def zone_of(a):
    return 'tooClose' if a < 20 else 'close' if a < 25 else 'good' if a <= 35 else 'far' if a <= 45 else 'tooFar'


ZK = {'tooClose': 'wrong', 'close': 'risky', 'good': 'good', 'far': 'risky', 'tooFar': 'wrong'}


def why_key(z, sf):
    if z in ('far', 'tooFar'):
        return f'why_{z}_' + ('glazed' if sf == 'glazed' else 'varnished' if sf == 'varnished' else 'matte')
    return 'why_' + z


def level_of(w, sf):
    if sf == 'photo' or re.search('paper', w.get('medium_en', ''), re.I):
        return 'paper'
    return 'hard' if sf == 'glazed' else 'paint'


def need_of(drop, size):
    """The beam a work needs at the 30 degree setback, from its printed size."""
    rec, lrec = TAN30 * drop, drop / math.cos(math.radians(30))
    return max(2 * math.degrees(math.atan((size[0] / 2) / lrec)), math.degrees(math.atan2(rec, drop - size[1] / 2) - math.atan2(rec, drop + size[1] / 2)))


def scenario(sid, fx='ceiling', power=None, angle=30):
    """The planner's model for a space as it opens: its photographed work, its own ceiling, the angle given."""
    s = SPACES[sid]
    w = WORK.get(s['work']['slug'], {})
    sz = size_of(s)
    drop = print_drop(s)
    sb = math.tan(math.radians(angle)) * drop
    rec = TAN30 * drop
    lrec = drop / math.cos(math.radians(30))
    need = need_of(drop, sz)
    beam = next((b for b in RULES['geometry']['standard_beams_deg'] if b >= need), None)
    sf = w.get('surface', s['work']['surface'])
    pic = fx == 'picture' and bool(s['plates'].get('picGood'))
    # glare check (as the script): the lamp mirrored in the wall, the line to a viewer 72 in out
    eye, d = s['eyeIn'], 72
    if pic:
        lamp_h, lx = center_of(s) + sz[1] / 2 + 3, 7
    else:
        lamp_h, lx = center_of(s) + drop, math.tan(math.radians(min(max(angle, 5), 80))) * drop
    y = lamp_h + (eye - lamp_h) * (lx / (lx + d))
    hit = center_of(s) - sz[1] / 2 <= y <= center_of(s) + sz[1] / 2
    return {'sid': sid, 's': s, 'w': w, 'sz': sz, 'a': half_up(angle), 'drop': drop, 'sb': sb, 'rec': rec, 'L': math.hypot(sb, drop), 'Lrec': lrec,
            'need': need, 'beam': beam, 'sf': sf, 'glazed': sf in ('glazed', 'varnished'), 'lvl': level_of(w, sf), 'pic': pic,
            'tall': sz[1] > RULES['picture_light']['tall_work_limit_in'], 'hit': hit, 'power': power or s['power'], 'zk': zone_of(half_up(angle))}


def title(m, L):
    s = m['s']
    return T('brief_title', {'work': m['w'].get('title_' + L) or T('own', None, L), 'size': by(m['sz'][0], m['sz'][1], L), 'where': s['where_' + L], 'ft': ft_t(s['ceilingFt'], L)}, L)


def status(m, L):
    if m['pic']:
        now = f'<span class="zd3" style="background:#8FB89A"></span>' + H.escape(T('now_pic', None, L), quote=False)
        if m['tall']:
            return now, H.escape(T('rec_pic_tall', {'d': in_cm(m['rec'], L)}, L), quote=False), '<b>' + H.escape(T('line_tall', None, L), quote=False) + '</b>', False
        return now, H.escape(T('rec_pic_same', {'a': n_in(m['sz'][0] * 0.5), 'b': n_in(m['sz'][0] * PICMAX)}, L), quote=False), H.escape(T('line_ok', None, L), quote=False), True
    zc = {'good': '#8FB89A', 'risky': '#D9A25B', 'wrong': '#C8644E'}[ZK[m['zk']]]
    now = f'<span class="zd3" style="background:{zc}"></span>' + H.escape(T('now_zone', {'zone': T('z_' + ZK[m['zk']], None, L), 'a': m['a'], 'd': in_cm(m['sb'], L)}, L), quote=False)
    rec = H.escape(T('rec_ceil', {'d': in_cm(m['rec'], L)}, L), quote=False)
    d = m['sb'] - m['rec']
    if abs(d) < 1.25:
        return now, rec, H.escape(T('line_ok', None, L), quote=False), True
    line = H.escape(T('line_move_in' if d > 0 else 'line_move_out', {'d': '\x01' + in_cm(abs(d), L) + '\x02'}, L), quote=False).replace('\x01', '<b>').replace('\x02', '</b>')
    return now, rec, line, False


def groups(m, L):
    s, w = m['s'], m['w']
    fxr = RULES['fixtures'][s['fixture']]
    g1, g2, g3 = [], [], []
    g1.append({'k': T('k_space', None, L), 'v': s['label_' + L] + '. ' + s['constraint_' + L]})
    g1.append({'k': T('k_ceiling', None, L), 'v': T('ceil_v', {'ft': ft_cm(s['ceilingFt'], L)}, L) + ((' ' + T('th_light', None, L) + ': ' + light_h(s, m, L) + '.') if s.get('fixtureDropIn') else '')})
    av = {'title': w.get('title_' + L) or T('own', None, L), 'medium': w.get('medium_' + L, ''), 'size': by(m['sz'][0], m['sz'][1], L),
          'wc': cm(m['sz'][0]), 'hc': cm(m['sz'][1]), 'c': in_cm(center_of(s), L), 'line': s.get('centerLine_' + L, '')}
    g1.append({'k': T('k_artwork', None, L), 'v': T('art_v_own' if s.get('centerLine_' + L) else 'art_v', av, L), 'src': T('src_curator', None, L)})
    sx = {'glazed': 'surf_glazed_x', 'varnished': 'surf_varnished_x', 'relief': 'surf_relief_x', 'textured': 'surf_relief_x'}.get(m['sf'])
    g1.append({'k': T('k_surface', None, L), 'v': T('surf_auto', {'s': T('s_' + m['sf'], None, L)}, L) + (T(sx, None, L) if sx else ''), 'src': T('src_choice', None, L)})
    if not m['pic']:
        g1.append({'k': T('k_position', None, L), 'v': T('pos_v', {'d': in_cm(m['rec'], L), 'dy': in_cm(m['sb'], L), 'a': m['a']}, L), 'src': T('src_geometry', None, L), 'warn': ZK[m['zk']] == 'wrong'})
        g1.append({'k': T('k_aim', None, L), 'v': T('aim_v', {'zone': T('z_' + ZK[m['zk']], None, L).lower()}, L), 'src': T('src_designers', None, L)})
        g1.append({'k': T('k_throw', None, L), 'v': T('throw_v', {'l': in_cm(m['L'], L), 'lr': in_cm(m['Lrec'], L)}, L), 'src': T('src_geometry', None, L)})
    if m['glazed']:
        v = (T('glare_hit', {'s': T('glare_glaze' if m['sf'] == 'glazed' else 'glare_varnish', None, L)}, L) if m['hit'] else T('glare_clear', None, L))
        v += T('glare_eye', {'eye': T('seated' if s['eyeIn'] < 55 else 'standing', None, L), 'h': in_cm(s['eyeIn'], L)}, L)
        g1.append({'k': T('k_glare', None, L), 'v': v, 'src': T('src_geometry', None, L), 'warn': m['hit']})
    else:
        g1.append({'k': T('k_glare', None, L), 'v': T('glare_none', None, L), 'src': T('src_geometry', None, L)})
    g2.append({'k': T('k_fixture', None, L), 'v': (T('fx_tall_v', {'fixture': fxr[L]}, L) if m['tall'] else T('fx_pic_v', None, L)) if m['pic'] else fxr[L]})
    pw = RULES['power']['choices'][m['power']]
    g2.append({'k': T('k_power' if m['pic'] and not m['tall'] else 'k_power_ceil', None, L), 'v': pw[L] + '. ' + pw['c_' + L], 'src': T('src_practice', None, L), 'power': True})
    if m['pic'] and not m['tall']:
        rng = T('u_range_in', {'a': n_in(m['sz'][0] * .5), 'b': n_in(m['sz'][0] * PICMAX), 'ca': cm(m['sz'][0] * .5), 'cb': cm(m['sz'][0] * PICMAX)}, L)
        g2.append({'k': T('k_piclight', None, L), 'v': T('piclight_v', {'range': rng}, L), 'src': T('src_makers', None, L)})
    if not m['pic'] or m['tall']:
        if m['beam']:
            v = T('beam_v', {'b': m['beam'], 'name': RULES['geometry']['beam_names'][str(m['beam'])][L], 'need': half_up(m['need'])}, L)
        else:
            v = T('beam_none', {'need': half_up(m['need'])}, L)
        g2.append({'k': T('k_beam', None, L), 'v': v, 'src': T('src_geometry', None, L)})
    g2.append({'k': T('k_color', None, L), 'v': RULES['color'][L], 'src': T('src_cci_led', None, L)})
    g2.append({'k': T('k_uv', None, L), 'v': RULES['uv'][L], 'src': T('src_cci', None, L)})
    lv = RULES['levels'][m['lvl']]
    g3.append({'k': T('k_level', None, L), 'v': T('u_lux', {'n': lv.get('lux_he', lv['lux']) if L == 'he' else lv['lux']}, L) + '. ' + lv[L], 'src': T(lv.get('src', 'src_levels'), None, L)})
    g3.append({'k': T('k_dimming', None, L), 'v': RULES['dimming'][L], 'src': T('src_cci_led', None, L)})
    mk = RULES['mistakes'].get('relief' if m['sf'] == 'textured' else m['sf'], RULES['mistakes']['canvas'])
    g3.append({'k': T('k_mistake', None, L), 'v': mk[L]})
    return [(T('g_where', None, L), g1), (T('g_buy', None, L), g2), (T('g_live', None, L), g3)]


def list_html(m, L):
    e = lambda x: H.escape(x, quote=False)
    out = []
    for h, rows in groups(m, L):
        out.append(f'<h4 class="bg-h">{e(h)}</h4><dl>')
        for r in rows:
            cls = ' class="warn"' if r.get('warn') else ''
            pw = ' data-row="power"' if r.get('power') else ''
            src = f'<span class="src">{e(r["src"])}</span>' if r.get('src') else ''
            out.append(f'<div class="r"><dt>{e(r["k"])}</dt><dd{cls}{pw}>{e(r["v"])}{src}</dd></div>')
        out.append('</dl>')
    return ''.join(out)


def brief_text(m, L, url):
    strip = lambda h: re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', h))).strip()
    now, rec, line, _ = status(m, L)
    lines = [title(m, L), T('prepared', None, L), T('brief_link', {'url': url}, L), '', T('now_k', None, L) + ': ' + strip(now), T('rec_k', None, L) + ': ' + strip(rec), strip(line), '']
    for h, rows in groups(m, L):
        lines.append(h.upper())
        for r in rows:
            lines.append(r['k'] + ': ' + r['v'] + (f' [{r["src"]}]' if r.get('src') else ''))
        lines.append('')
    return '\n'.join(lines + RULES['disclaimers'][L])


# ---------------------------------------------------------------- markup
def tw(en, he, tag='span', cls='', attrs=''):
    c = f' class="{cls}"' if cls else ''
    return f'<{tag}{c}{attrs} data-l="en" lang="en">{en}</{tag}><{tag}{c}{attrs} data-l="he" lang="he" dir="rtl">{he}</{tag}>'


def ts(key, v=None, tag='span', cls=''):
    return tw(H.escape(T(key, v, 'en'), quote=False), H.escape(T(key, v, 'he'), quote=False), tag, cls)


def lab(key, idb):
    """A visually hidden label in both languages, for aria-labelledby: the one-language pages keep their own twin only."""
    return (f'<span class="vh" id="{idb}-en" data-l="en" lang="en">{H.escape(T(key, None, "en"), quote=False)}</span>'
            f'<span class="vh" id="{idb}-he" data-l="he" lang="he" dir="rtl">{H.escape(T(key, None, "he"), quote=False)}</span>')


def slot(name, en, he, tag='span', cls='', html=False):
    e = (lambda x: x) if html else (lambda x: H.escape(x, quote=False))
    c = f' class="{cls}"' if cls else ''
    return f'<{tag}{c} data-slot="{name}">{tw(e(en), e(he))}</{tag}>'


POWER_SVG = {
    'hardwired': '<svg viewBox="0 0 160 100" aria-hidden="true"><rect x="8" y="8" width="144" height="84" rx="3" class="pw-wall"/><path d="M40 30h80" class="pw-bar"/><path d="M80 30v-8h-6" class="pw-arm"/><rect x="66" y="16" width="16" height="10" rx="1.5" class="pw-plate"/><path d="M74 21c0 14-30 14-30 40v24" class="pw-wire" stroke-dasharray="3 3"/><rect x="36" y="80" width="16" height="10" rx="1.5" class="pw-box"/><path d="M44 36l-10 20h92l-10-20" class="pw-beam"/><rect x="48" y="44" width="64" height="40" class="pw-art"/></svg>',
    'plug_in': '<svg viewBox="0 0 160 100" aria-hidden="true"><rect x="8" y="8" width="144" height="84" rx="3" class="pw-wall"/><path d="M40 30h80" class="pw-bar"/><path d="M80 30v-8h-6" class="pw-arm"/><rect x="66" y="16" width="16" height="10" rx="1.5" class="pw-plate"/><path d="M82 21c18 0 22 6 22 18v34c0 8 4 10 12 10h12" class="pw-cord"/><rect x="126" y="76" width="14" height="14" rx="2" class="pw-box"/><path d="M131 81v4M135 81v4" class="pw-pin"/><path d="M44 36l-10 20h92l-10-20" class="pw-beam"/><rect x="48" y="44" width="64" height="40" class="pw-art"/></svg>',
    'battery': '<svg viewBox="0 0 160 100" aria-hidden="true"><rect x="8" y="8" width="144" height="84" rx="3" class="pw-wall"/><path d="M40 30h80" class="pw-bar"/><path d="M80 30v-8h-6" class="pw-arm"/><rect x="64" y="14" width="22" height="13" rx="2" class="pw-plate"/><rect x="68" y="17.5" width="12" height="6" rx="1" class="pw-cell"/><path d="M80 19.5v2" class="pw-pin"/><path d="M44 36l-10 20h92l-10-20" class="pw-beam"/><rect x="48" y="44" width="64" height="40" class="pw-art"/></svg>',
}

LOADER_JS = '''<script>
/* The planner's loader (lighting.py): the engine and its plates load on the first touch of the planner, when the
   planner scrolls into view, or at once when the address carries a setup. Until then the page is text and one photo. */
(function () {
  var r = document.querySelector('[data-lp]'); if (!r) return;
  var done = false;
  function go() { if (done) return; done = true; var s = document.createElement('script'); s.src = r.getAttribute('data-js'); s.async = true; document.head.appendChild(s); }
  if (/[?&](space|work|fx|pw|a|ceil)=/.test(location.search)) { go(); return; }
  ['pointerdown', 'pointerenter', 'focusin', 'keydown', 'touchstart'].forEach(function (t) { r.addEventListener(t, go, { once: true, passive: true }); });
  r.addEventListener('click', function (e) { if (!(window.__lp && window.__lp.ready)) { window.__lpWake = e.target; } }, true);   /* the click that woke it is replayed */
  if ('IntersectionObserver' in window) {
    var seen = null, st = r.querySelector('[data-lp-stage]') || r;
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (seen === null) { seen = e.isIntersecting; return; } if (e.isIntersecting && !seen) { io.disconnect(); go(); } seen = e.isIntersecting; }); }, { threshold: 0.15 });
    io.observe(st);
  }
})();
</script>'''


def page_conf(page):
    P = RULES['pages']
    if page not in P:
        raise KeyError(f'no planner page {page!r} in content/lighting/rules.json pages')
    c = dict(P[page])
    alias = RULES.get('preset_alias', {})
    c['preset'] = alias.get(c['preset'], c['preset'])
    if c['preset'] not in order():
        c['preset'] = order()[0]
    return c


def answer(page, L):
    c = page_conf(page)
    m = scenario(c['preset'], c.get('fixture', 'ceiling'), c.get('power'))
    return re.sub(r'\{(\w+)\}', lambda x: {'ft': ft_t(m['s']['ceilingFt'], L), 'd': in_cm(m['rec'], L), 'drop': in_cm(m['drop'], L)}[x.group(1)], c['a_' + L])


def thl(key):
    """A body cell's column name in both languages, shown above it when a phone stacks the table."""
    return f' data-th-en="{H.escape(T(key, None, "en"), quote=True)}" data-th-he="{H.escape(T(key, None, "he"), quote=True)}"'


def light_h(s, m, L):
    """The light's height in a row: where it is, how far above the center, and any drop below the ceiling."""
    h = center_of(s) + m['drop']
    t = T('u_light_h', {'n': n_in(h), 'cm': cm(h), 'd': n_in(m['drop'])}, L)
    if s.get('fixtureDropIn'):
        t += ', ' + T('u_light_drop', {'s': n_in(s['fixtureDropIn'])}, L)
    return t


def table_html():
    e = lambda x: H.escape(x, quote=False)
    head = ''.join(f'<th scope="col">{ts(k)}</th>' for k in ('th_space', 'th_ceiling', 'th_light', 'th_work', 'th_setback', 'th_beam', 'th_fixture', 'th_level', 'th_power'))
    rows = []
    for sid in order():
        m = scenario(sid)
        s, w = m['s'], m['w']
        lv = RULES['levels'][m['lvl']]
        cells = [
            tw(e(s['name_en']), e(s['name_he'])),
            tw(e(ft_cm(s['ceilingFt'], 'en')), e(ft_cm(s['ceilingFt'], 'he'))),
            tw(e(light_h(s, m, 'en')), e(light_h(s, m, 'he'))),
            tw(e(by(*m['sz'], 'en') + ', ' + w['medium_en']), e(by(*m['sz'], 'he') + ', ' + w['medium_he'])),
            tw(e(in_cm(m['rec'], 'en')), e(in_cm(m['rec'], 'he'))),
            tw(e(T('row_beam', {'b': m['beam']}, 'en') if m['beam'] else T('row_beam_none', None, 'en')), e(T('row_beam', {'b': m['beam']}, 'he') if m['beam'] else T('row_beam_none', None, 'he'))),
            tw(e(RULES['fixtures'][s['fixture']]['short_en']), e(RULES['fixtures'][s['fixture']]['short_he'])),
            tw(e(T('u_lux', {'n': lv['lux']}, 'en')), e(T('u_lux', {'n': lv.get('lux_he', lv['lux'])}, 'he'))),
            tw(e(RULES['power']['choices'][s['power']]['en']), e(RULES['power']['choices'][s['power']]['he'])),
        ]
        hk = ('th_ceiling', 'th_light', 'th_work', 'th_setback', 'th_beam', 'th_fixture', 'th_level', 'th_power')
        tds = ''.join(f'<td{thl(hk[i])}>{c}</td>' for i, c in enumerate(cells[1:]))
        rows.append(f'<tr data-space="{sid}" data-setback="{n_in(m["rec"])}" data-light-in="{n_in(center_of(s) + m["drop"])}" data-drop-in="{n_in(m["drop"])}"><th scope="row">{cells[0]}</th>' + tds + '</tr>')
    t1 = f'''<figure class="tbl lp-tbl"><figcaption>{ts('tbl_cap')}</figcaption><div class="tbl-x"><table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div></figure>'''
    rows2 = []
    for ft in RULES['geometry']['ceiling_table_ft']:
        d = setback(ft, RULES['geometry']['art_center_in'])
        rows2.append(f'<tr><th scope="row">{tw(e(ft_cm(ft, "en")), e(ft_cm(ft, "he")))}</th><td{thl("th_spot")}>{tw(e(in_cm(d, "en")), e(in_cm(d, "he")))}</td></tr>')
    t2 = f'''<figure class="tbl lp-tbl lp-tbl2"><figcaption>{ts('tbl2_cap')}</figcaption><div class="tbl-x"><table><thead><tr><th scope="col">{ts('th_ceiling_h')}</th><th scope="col">{ts('th_spot')}</th></tr></thead><tbody>{''.join(rows2)}</tbody></table></div></figure>'''
    return t1 + t2


def self_link(page):
    """The power panel never links the page it is on (the battery guide embeds the planner)."""
    return bool(page) and RULES['power']['guide_link'].strip('/').split('/')[-1] == page


def guide_link_ok():
    href = RULES['power']['guide_link'].strip('/')
    pages = os.path.join(ROOT, 'content', 'pages')
    if not os.path.isdir(pages):
        return True   # the staging folder: no site pages to check against
    return os.path.isfile(os.path.join(pages, href.split('/')[-1] + '.json'))


def power_table():
    """The three power choices as text, so the comparison exists without the cards (AIO)."""
    e = lambda x: H.escape(x, quote=False)
    rows = ''.join(f'<tr><th scope="row">{tw(e(c["en"]), e(c["he"]))}</th><td{thl("th_pw_get")}>{tw(e(c["c_en"]), e(c["c_he"]))}</td><td{thl("th_pw_fits")}>{tw(e(c["fits_en"]), e(c["fits_he"]))}</td></tr>'
                   for c in (RULES['power']['choices'][p] for p in RULES['power']['order']))
    return f'<figure class="tbl lp-tbl lp-pwtbl"><figcaption>{ts("pw_tbl_cap")}</figcaption><div class="tbl-x"><table><thead><tr><th scope="col">{ts("th_power")}</th><th scope="col">{ts("th_pw_get")}</th><th scope="col">{ts("th_pw_fits")}</th></tr></thead><tbody>{rows}</tbody></table></div></figure>'


def power_html(m, page=None):
    e = lambda x: H.escape(x, quote=False)
    cards = []
    for pid in RULES['power']['order']:
        c = RULES['power']['choices'][pid]
        fit = m['power']   # one rule for the tag and the lit card: the page's power if it sets one, else the space's
        cls = ' is-fit' if pid == fit else ''
        cls += ' is-on' if pid == m['power'] else ''
        cards.append(f'''<button type="button" class="lp-pw{cls}" data-pw="{pid}" aria-pressed="{'true' if pid == m['power'] else 'false'}">{POWER_SVG[pid]}<span class="lp-pwn">{tw(e(c['en']), e(c['he']))}</span>{('<span class="lp-fit">' + ts('fits') + '</span>') if pid == fit else ''}<span class="lp-pwc">{tw(e(c['c_en']), e(c['c_he']))}</span><span class="lp-pwf">{tw(e(c['fits_en']), e(c['fits_he']))}</span></button>''')
    return f'''<div class="lp-power" data-lp-power>
  <div class="lp-pwhead"><h3 class="serif">{ts('pw_h')}</h3><p class="muted">{ts('pw_intro')}</p></div>
  <div class="lp-pwgrid">{''.join(cards)}</div>
  {power_table()}
  {f'<a class="arrow lp-pwlink" href="{RULES["power"]["guide_link"]}"><span class="ln"></span>{ts("pw_link")}</a>' if guide_link_ok() and not self_link(page) else ''}
</div>'''


def facts_html(m):
    s, lv = m['s'], RULES['levels'][m['lvl']]
    e = lambda x: H.escape(x, quote=False)
    beam_en = T('row_beam', {'b': m['beam']}, 'en') if m['beam'] else T('row_beam_none', None, 'en')
    beam_he = T('row_beam', {'b': m['beam']}, 'he') if m['beam'] else T('row_beam_none', None, 'he')
    items = [
        ('read_k_angle', '30°', '30°'),
        ('read_k_setback', in_cm(m['rec'], 'en'), in_cm(m['rec'], 'he')),
        ('read_k_beam', beam_en, beam_he),
        ('read_k_color', T('read_color_v', None, 'en'), T('read_color_v', None, 'he')),
        ('read_k_level', T('u_lux', {'n': lv['lux']}, 'en'), T('u_lux', {'n': lv.get('lux_he', lv['lux'])}, 'he')),
        ('read_k_power', RULES['power']['choices'][m['power']]['en'], RULES['power']['choices'][m['power']]['he']),
    ]
    if m['pic']:
        items[0] = ('read_k_angle', T('z_pic', None, 'en'), T('z_pic', None, 'he'))
        items[1] = ('read_k_setback', T('u_range_in', {'a': n_in(m['sz'][0] * .5), 'b': n_in(m['sz'][0] * PICMAX), 'ca': cm(m['sz'][0] * .5), 'cb': cm(m['sz'][0] * PICMAX)}, 'en'),
                    T('u_range_in', {'a': n_in(m['sz'][0] * .5), 'b': n_in(m['sz'][0] * PICMAX), 'ca': cm(m['sz'][0] * .5), 'cb': cm(m['sz'][0] * PICMAX)}, 'he'))
    t = tw(e(T('read_title', {'where': s['label_en'], 'ft': ft_t(s['ceilingFt'], 'en'), 'work': m['w']['title_en']}, 'en')),
           e(T('read_title', {'where': s['label_he'], 'ft': ft_t(s['ceilingFt'], 'he'), 'work': m['w']['title_he']}, 'he')))
    dl = ''.join(f'<div><dt>{ts(k)}</dt><dd>{tw(e(en), e(he))}</dd></div>' for k, en, he in items)
    return f'<div class="lp-facts"><p class="lp-facts-t"><span class="lp-k">{ts("default_scenario")}</span> {t}</p><dl>{dl}</dl></div>'


def render_block(page='art-lighting'):
    """The planner block for a page: everything a reader, a crawler or an AI engine needs is in this HTML."""
    c = page_conf(page)
    sid = c['preset']
    m = scenario(sid, c.get('fixture', 'ceiling'), c.get('power'))
    s = m['s']
    e = lambda x: H.escape(x, quote=False)
    canon = RULES['canonical']
    plate = 'picGood' if m['pic'] else 'good'
    alt_en = f"{s['label_en']} at night, {m['w']['title_en']} on the wall, lit by {'a picture light' if m['pic'] else 'one ceiling light'}"
    alt_he = f"{s['label_he']} בלילה, והעבודה {m['w']['title_he']} על הקיר מוארת ב{'מנורת תמונה' if m['pic'] else 'ספוט תקרה אחד'}"
    z = zone_of(30)
    why_en, why_he = (T('why_pic', None, 'en'), T('why_pic', None, 'he')) if m['pic'] else (T(why_key(z, m['sf']), None, 'en'), T(why_key(z, m['sf']), None, 'he'))
    big = (T('pic_big', None, 'en'), T('pic_big', None, 'he')) if m['pic'] else (T('big_angle', {'a': 30}, 'en'), T('big_angle', {'a': 30}, 'he'))
    dist = (T('pic_dist', None, 'en'), T('pic_dist', None, 'he')) if m['pic'] else (T('dist', {'d': in_cm(m['rec'], 'en')}, 'en'), T('dist', {'d': in_cm(m['rec'], 'he')}, 'he'))
    zname = (T('z_pic', None, 'en'), T('z_pic', None, 'he')) if m['pic'] else (T('z_good', None, 'en'), T('z_good', None, 'he'))
    pwk = 'pwline_pic' if m['pic'] else 'pwline_ceil'
    pname = RULES['power']['choices'][m['power']]
    now_en, rec_en, line_en, ok = status(m, 'en')
    now_he, rec_he, line_he, _ = status(m, 'he')
    ok_cls = ' ok' if ok else ''
    fx_btn = lambda f: f'<button type="button" class="{"on" if (f == "picture") == m["pic"] else ""}" data-fx="{f}" aria-pressed="{"true" if (f == "picture") == m["pic"] else "false"}">{ts("fx_" + f)}</button>'
    pill = lambda k, en, he: f'<button type="button" class="opt" data-pop="{k}" aria-expanded="false">{ts("opt_" + k)}<b data-slot="v-{k}">{tw(e(en), e(he))}</b></button>'
    sz = m['sz']
    sun = '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>'
    moon = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M12.5 10.2A5.2 5.2 0 0 1 5.8 3.5a5.2 5.2 0 1 0 6.7 6.7Z" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/></svg>'
    arrow = '<svg viewBox="0 0 16 10" aria-hidden="true"><path d="M1 5h13M10 1.5 14 5l-4 3.5" stroke="currentColor" stroke-width="1.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    grip = '<svg viewBox="0 0 18 10" aria-hidden="true"><path d="M5 1 1 5l4 4M13 1l4 4-4 4" stroke="currentColor" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return f'''
<section class="lp" id="planner" data-lp data-page="{page}" data-preset="{sid}" data-fx="{'picture' if m['pic'] else 'ceiling'}" data-pw="{c.get('power') or ''}" data-mode="{c.get('mode', 'hub')}" data-canonical="{canon}" data-js="{JS_SRC}" data-data="{DATA_SRC}" aria-labelledby="lp-q">
  <div class="lp-answer">
    <p class="eyebrow">{ts('planner')}</p>
    <h2 class="serif" id="lp-q">{tw(e(c['q_en']), e(c['q_he']))}</h2>
    <p class="lp-lead" data-lp-answer>{tw(e(answer(page, 'en')), e(answer(page, 'he')))}</p>
    {facts_html(m)}
  </div>
  <div class="lp-tool">
    <div class="lp-stagewrap">
      <div class="lp-stage" data-lp-stage>
        <img class="lp-plate" data-lp-plate src="{IMG}spaces/{sid}/{plate}.webp" width="1920" height="1072" alt="{H.escape(alt_en, quote=True)}" data-alt-he="{H.escape(alt_he, quote=True)}" fetchpriority="high" decoding="async">
        <canvas data-lp-cv aria-hidden="true" style="display:none"></canvas>
        <div class="lp-split" data-lp-split><i></i><span class="lp-hd" data-lp-splithd role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50"><span class="vh">{ts('split_label')}</span>{grip}</span></div>
        <span class="lp-stag lp-stagl">{ts('your_light')}</span><span class="lp-stag lp-stagr">{ts('good_range_tag')}</span>
        <span class="lp-proposal">{ts('proposal')}</span>
        <div class="lp-note" data-lp-note role="status"><span data-slot="note"></span></div>
        <div class="lp-crop" data-lp-crop hidden role="dialog" aria-labelledby="lp-crop-en lp-crop-he">{lab('crop_t', 'lp-crop')}
          <div class="lp-cropin"><canvas></canvas><span class="cq" tabindex="0"></span><span class="cq" tabindex="0"></span><span class="cq" tabindex="0"></span><span class="cq" tabindex="0"></span></div>
          <div class="lp-cropbar"><p>{ts('crop_help')}</p><button type="button" class="btn solid" data-crop="use">{ts('crop_use')}</button><button type="button" class="btn" data-crop="whole">{ts('crop_whole')}</button><button type="button" class="lp-link" data-crop="cancel">{ts('crop_cancel')}</button></div>
        </div>
      </div>
      <div class="lp-read" data-lp-read aria-live="polite">
        <div class="lp-zone"><i></i>{slot('zname', *zname)}</div>
        {slot('big', *big, tag='div', cls='lp-big')}
        {slot('dist', *dist, tag='div', cls='lp-small')}
        {slot('why', why_en, why_he, tag='div', cls='lp-why')}
        {slot('pwline', T(pwk, {'p': pname['en']}, 'en'), T(pwk, {'p': pname['he']}, 'he'), tag='div', cls='lp-pwline')}
      </div>
    </div>
    <p class="lp-noglnote" data-lp-nogl hidden>{ts('nogl')}</p>
    <div class="lp-ctl">
      <div class="lp-r1"><div class="lbl">{ts('light_angle')}</div>
        {lab('slider_label', 'lp-sl')}<div class="lp-track" data-lp-track role="slider" tabindex="0" aria-labelledby="lp-sl-en lp-sl-he" aria-valuemin="10" aria-valuemax="60" aria-valuenow="30"><span class="lp-fill"></span><span class="lp-thumb"></span></div>
        <div class="lp-words">{ts('too_close')}<span class="g">{ts('good')}</span>{ts('too_far')}<span class="lp-hint" data-lp-hint>{ts('drag_hint')}</span></div>
      </div>
      <div class="lp-r2">
        <div class="lp-grp"><div class="lbl">{ts('space')}</div><div class="lp-row" data-strip="space"></div></div>
        <div class="lp-grp"><div class="lbl">{ts('work')}<span class="nt">{ts('work_note')}</span></div><div class="lp-row" data-strip="work"></div></div>
      </div>
      <div class="lp-r3">
        <div class="lp-c"><div class="lbl">{ts('fixture')}</div><div class="seg" role="group">{fx_btn('ceiling')}{fx_btn('picture')}</div></div>
        <div class="lp-c"><div class="lbl">{ts('tod')}</div><div class="seg ic" role="group"><button type="button" data-tod="day" aria-pressed="false"><span class="vh">{ts('day')}</span>{sun}</button><button type="button" class="on" data-tod="night" aria-pressed="true"><span class="vh">{ts('night')}</span>{moon}</button></div></div>
        <div class="lp-c"><div class="lbl">{ts('ba')}</div><div class="seg" role="group"><button type="button" class="on" data-ba="off" aria-pressed="true">{ts('off')}</button><button type="button" data-ba="on" aria-pressed="false">{ts('on')}</button></div></div>
        <div class="lp-c lp-more"><div class="lbl">{ts('more')}</div><div class="pills">{pill('ceil', ft_t(s['ceilingFt'], 'en'), ft_t(s['ceilingFt'], 'he'))}{pill('size', by(*sz, 'en'), by(*sz, 'he'))}{pill('beam', T('auto', None, 'en'), T('auto', None, 'he'))}{pill('surf', T('auto', None, 'en'), T('auto', None, 'he'))}</div></div>
        <a class="lp-brieflink" href="#lp-brief" data-brief>{ts('see_brief')}{arrow}</a>
      </div>
      <div class="lp-pop" data-lp-pop role="dialog" hidden></div>
      <input type="file" data-lp-file accept="image/*" class="vh" tabindex="-1" aria-hidden="true">
    </div>
  </div>
  {power_html(m, page)}
  {table_html()}
  <section class="lp-sheet" id="lp-brief" data-lp-sheet aria-labelledby="lp-btitle">
    <div class="bs">
      <aside class="bs-vis">
        <figure class="bs-fig"><figcaption>{ts('fig_wall')}<span data-slot="bmini"></span></figcaption><div class="mbox">{lab('fig_wall', 'lp-mw')}<canvas data-lp-mini role="img" aria-labelledby="lp-mw-en lp-mw-he"></canvas></div></figure>
        <figure class="bs-fig"><figcaption>{ts('fig_side')}<span class="lg"><i class="sw"></i>{ts('yours')}<i class="sw gh"></i>{ts('mine')}</span></figcaption><svg data-lp-side data-l="en" role="img" aria-label="{e(T('fig_side'))}"></svg><svg data-lp-side data-l="he" dir="rtl" role="img" aria-label="{e(T('fig_side', None, 'he'))}"></svg></figure>
        <figure class="bs-fig"><figcaption>{ts('fig_plan')}</figcaption><svg data-lp-plan data-l="en" role="img" aria-label="{e(T('fig_plan'))}"></svg><svg data-lp-plan data-l="he" dir="rtl" role="img" aria-label="{e(T('fig_plan', None, 'he'))}"></svg></figure>
      </aside>
      <div class="bs-text">
        <p class="eyebrow">{ts('brief_eyebrow')}</p>
        <h3 id="lp-btitle" class="serif bs-title" data-slot="btitle">{tw(e(title(m, 'en')), e(title(m, 'he')))}</h3>
        <p class="bs-cap" data-slot="bcap">{tw(e(s['cap_en']), e(s['cap_he']))}</p>
        <div class="bs-st" aria-live="polite"><div><p class="bs-k">{ts('now_k')}</p><p class="bs-v" data-slot="bnow">{tw(now_en, now_he)}</p></div><div><p class="bs-k">{ts('rec_k')}</p><p class="bs-v" data-slot="brec">{tw(rec_en, rec_he)}</p></div><p class="bs-line{ok_cls}" data-slot="bline">{tw(line_en, line_he)}</p></div>
        <div class="bs-list" data-slot="blist">{tw(list_html(m, 'en'), list_html(m, 'he'), tag='div')}</div>
        <p class="bs-disc">{tw(e(' '.join(RULES['disclaimers']['en'])), e(' '.join(RULES['disclaimers']['he'])))}</p>
        <div class="actions"><button type="button" class="btn solid lp-copy" data-lp-copy><span data-slot="copybtn">{tw(e(T('copy')), e(T('copy', None, 'he')))}</span></button><a class="btn" href="{WRITE_PATH}" data-write data-loc="planner-brief">{ts('write')}</a><p class="copied" data-slot="copied" role="status" aria-live="polite"></p></div>
      </div>
    </div>
  </section>
</section>
{LOADER_JS}
'''


def head_extra(page='art-lighting'):
    """What a planner page adds to head(extra=): the stylesheet (planner pages only, so THEME_CSS is not bumped site-wide)
    and the first-screen plate, fetched early: it is the LCP element."""
    c = page_conf(page)
    m = scenario(c['preset'], c.get('fixture', 'ceiling'), c.get('power'))
    plate = 'picGood' if m['pic'] else 'good'
    return (f'<link rel="stylesheet" href="{CSS_SRC}">\n'
            f'<link rel="preload" as="image" href="{IMG}spaces/{c["preset"]}/{plate}.webp" type="image/webp" fetchpriority="high">\n')


# ---------------------------------------------------------------- the data file the script fetches
def data():
    keep_rules = {k: RULES[k] for k in ('spaces_held', 'geometry', 'picture_light', 'color', 'uv', 'dimming', 'levels', 'mistakes', 'fixtures', 'power', 'disclaimers', 'canonical', 'preset_alias')}
    sp = {}
    for sid in order_all():
        d = dict(SPACES[sid]); d['dropIn'] = space_drop(d); d.pop('cap_status', None); sp[sid] = d
    return strip_notes({'order': order_all(), 'held': sorted(held()), 'img': IMG, 'strings': STR, 'rules': keep_rules, 'spaces': sp, 'works': WORKS})


def strip_notes(node):
    """The public data file carries no internal notes: keys ending in _note or _status are dropped (they name review rounds)."""
    if isinstance(node, dict):
        return {k: strip_notes(v) for k, v in node.items() if not (k.endswith('_note') or k.endswith('_status'))}
    if isinstance(node, list):
        return [strip_notes(v) for v in node]
    return node


def write_data(path=None):
    path = path or os.path.join(ROOT, 'js', 'lighting-data.js')
    s = 'window.THEODORA_LIGHTING=' + json.dumps(data(), ensure_ascii=False, separators=(',', ':')) + ';\n'
    open(path, 'w', encoding='utf-8').write(s)
    old = os.path.join(ROOT, 'js', 'lighting-data.json')
    if os.path.exists(old):
        os.remove(old)
    return path, len(s.encode('utf-8'))


# ---------------------------------------------------------------- the gate
LATIN = re.compile(r'[A-Za-z]')
HE_WHITELIST = ('THEODORA', 'stavtheodor.com')
DASHES = re.compile('[\\u2013\\u2014]')


def _he_strings():
    for k, v in STR['he'].items():
        yield 'strings.he.' + k, v
    def walk(node, trail):
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str) and (k == 'he' or k.endswith('_he')):
                    yield trail + '.' + k, v
                else:
                    yield from walk(v, trail + '.' + k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from walk(v, f'{trail}[{i}]')
    yield from walk(RULES, 'rules')
    yield from walk(SPACES, 'spaces')
    yield from walk(WORKS, 'works')
    for i, d in enumerate(RULES['disclaimers']['he']):
        yield f'rules.disclaimers.he[{i}]', d


def selftest(verbose=True):
    fails = []
    # 1. the guide's table: 22.5, 29.5 and 36.5 in at 8, 9 and 10 ft for a 57 in center, as in how-to-light-art
    for ft, want in RULES['geometry']['parity_in'].items():
        got = rh(setback(float(ft), 57))
        if got != want:
            fails.append(f'setback at {ft} ft: {got}, the guide says {want}')
    assert n_in(setback(8)) == '22.5' and n_in(setback(9)) == '29.5' and n_in(setback(10)) == '36.5'
    # 2. the per-space values, from each space's photographed fixture height (dropIn); these are the numbers the engine shows
    want_space = {'apartment': '26', 'prewar': '33', 'rental': '26', 'house': '29.5', 'double': '36.5', 'office': '18.5', 'restaurant': '30', 'hotel': '45.5'}
    for sid, want in want_space.items():
        if sid not in SPACES:
            continue
        got = n_in(scenario(sid)['rec'])
        if got != want:
            fails.append(f'{sid}: setback {got} in, expected {want}')
    # 3. half up, like the script (Python's round() is half to even)
    if n_in(25.25) != '25.5' or n_in(0.25) != '0.5' or cm(0.5 / 2.54) != 1:
        fails.append('rounding is not half up')
    # 4. the strings: every English key has a Hebrew twin and the other way
    miss = set(STR['en']) ^ set(STR['he'])
    if miss:
        fails.append(f'string keys without a twin: {sorted(miss)}')
    for k in STR['en']:
        if set(re.findall(r'\{(\w+)\}', STR['en'][k])) != set(re.findall(r'\{(\w+)\}', STR['he'][k])):
            fails.append(f'string {k}: placeholders differ between en and he')
    # 5. Hebrew carries no Latin letters (check_site strips <script>, so the runtime table is checked here)
    for where, s in _he_strings():
        t = s
        for w in HE_WHITELIST:
            t = t.replace(w, '')
        t = re.sub(r'\{\w+\}', '', t)
        if LATIN.search(t):
            fails.append(f'Latin in Hebrew: {where}: {s[:60]}')
    # 6. no em or en dash anywhere in the content
    for name in os.listdir(CONTENT):
        if DASHES.search(open(os.path.join(CONTENT, name), encoding='utf-8').read()):
            fails.append(f'em or en dash in content/lighting/{name}')
    # 7. US spelling in what a visitor reads
    uk = re.compile(r'\b(colour|centre|centred|storeys?|watercolours?|grey|neighbour|favourite|metres?)\b', re.I)
    for k, v in STR['en'].items():
        if uk.search(v):
            fails.append(f'British spelling in strings.en.{k}')
    blob = json.dumps(RULES) + json.dumps({s: {k: v for k, v in d.items() if k.endswith('_en')} for s, d in SPACES.items()}) + json.dumps([{k: v for k, v in w.items() if k.endswith('_en')} for w in WORKS])
    if uk.search(blob):
        fails.append('British spelling in rules, spaces or works: ' + uk.search(blob).group(0))
    # 8. the public repo: no internal notes or quotes in the content files
    def internal(node, trail=''):
        if isinstance(node, dict):
            for k, v in node.items():
                if k.startswith('_') or k.lower().startswith('note') or k in ('voice', 'cross_visual'):
                    yield trail + '.' + k
                yield from internal(v, trail + '.' + k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from internal(v, f'{trail}[{i}]')
    for name, node in (('rules', RULES), ('spaces', SPACES), ('works', WORKS)):
        for k in internal(node, name):
            fails.append(f'internal key {k}')
    # 9. battery leads over rechargeable; every space has a power, every power a guide link
    if not RULES['power']['choices']['battery']['en'].lower().startswith('battery'):
        fails.append('battery must lead the battery or rechargeable label')
    for sid, s in SPACES.items():
        if s['power'] not in RULES['power']['choices']:
            fails.append(f'{sid}: power {s["power"]} unknown')
    # 10. the block renders for every page, with its answer, readout, table and brief, and the Write to Stav link carries data-write
    for page in RULES['pages']:
        b = render_block(page)
        c = page_conf(page)
        m = scenario(c['preset'], c.get('fixture', 'ceiling'), c.get('power'))
        for need in ( 'data-write data-loc="planner-brief"', 'href="/contact/"', 'class="tbl lp-tbl"', 'lp-pwtbl') + ((RULES['power']['guide_link'],) if guide_link_ok() and not self_link(page) else ()):
            if need not in b:
                fails.append(f'{page}: block lacks {need!r}')
        if DASHES.search(b):
            fails.append(f'{page}: em or en dash in the block')
        if self_link(page) and ('href="' + RULES['power']['guide_link'] + '"') in b:
            fails.append(f'{page}: the power panel links the page it is on')
        lit = re.search(r'class="lp-pw[^"]*is-on[^"]*"', b); tag = re.search(r'class="lp-pw[^"]*is-fit[^"]*"', b)
        if not lit or not tag or lit.start() != tag.start():
            fails.append(f'{page}: the lit power card and the fits tag disagree')
        if b.count('class="lp-fit"') != 1:
            fails.append(f'{page}: "fits this space" must show on one power card only')
        if 'Stav Theodor' in b or 'סתיו תאודור' in b:
            fails.append(f'{page}: a space caption is signed')
        if any('data-l="en"' not in t for t in re.findall(r'<[^>]*aria-label="[^"]*[A-Za-z][^>]*>', b)):
            fails.append(f'{page}: an English aria-label without a Hebrew twin')
        if 'photographed there' in b:
            fails.append(f'{page}: the worked examples call the generated spaces photographed')
        if b.count('data-l="en"') != b.count('data-l="he"'):
            fails.append(f'{page}: {b.count(chr(100) + "ata-l=" + chr(34) + "en")} English twins against a different number of Hebrew twins')
    # 10a. the block's answer prints no per-space height: the 30 degree rule only
    for page in ('art-lighting',):   # the hub; the office embed keeps its rule-made {d} (57 in center)
        for L in ('en', 'he'):
            if re.search(r'\{(ft|d|drop)\}', page_conf(page)['a_' + L]):
                fails.append(f'{page}: the answer carries a per-space height ({L})')
    # 10b. every row adds up: center + drop + fixture drop = ceiling, and the setback is tan(30) x that drop, in the table, the data and the engine's input
    D = data()
    for sid in order():
        sx = SPACES[sid]
        dr = space_drop(sx)
        pdr = print_drop(sx)
        if abs(center_of(sx) + pdr + sx.get('fixtureDropIn', 0) - sx['ceilingFt'] * 12) > 1e-6:
            fails.append(f'{sid}: {center_of(sx)} + {pdr} + {sx.get("fixtureDropIn", 0)} in is not its {sx["ceilingFt"]} ft ceiling')
        mm = scenario(sid)
        if mm['drop'] != pdr or n_in(mm['rec']) != n_in(TAN30 * pdr) or mm['sz'] != size_of(sx):
            fails.append(f'{sid}: a printed number does not come from the rule (drop, setback or catalog size)')
        rb = render_block('art-lighting')
        if sid in order() and f'data-space="{sid}" data-setback="{n_in(TAN30 * pdr)}" data-light-in="{n_in(center_of(sx) + pdr)}" data-drop-in="{n_in(pdr)}"' not in rb:
            fails.append(f'{sid}: its worked-table row is not the rule')
        if sx.get('fixtureDropIn', 0) == 0 and center_of(sx) == CENTER and sx['ceilingFt'] in RULES['geometry']['ceiling_table_ft'] and n_in(setback(sx['ceilingFt'])) != n_in(mm['rec']):
            fails.append(f'{sid}: its row and the ceiling table disagree')
        if abs(sx['dropIn'] - dr) > 1e-6 or abs(D['spaces'][sid]['dropIn'] - dr) > 1e-6:
            fails.append(f'{sid}: dropIn {sx["dropIn"]} in disagrees with the rule ({dr})')
        if re.search(r'\d', sx['cap_en']):
            fails.append(f'{sid}: a caption with a number')
    # 10c. no plate calibration in what is printed: the center, the light's height and the sizes come from the rule and the catalog
    blk = render_block('art-lighting')
    for sid in order():
        sx = SPACES[sid]
        if sx['artCenterIn'] != center_of(sx) and in_cm(sx['artCenterIn'], 'en') in blk:
            fails.append(f'{sid}: the plate center height is printed')
        if sx['work']['sizeIn'] != size_of(sx) and by(*sx['work']['sizeIn'], 'en') in blk:
            fails.append(f'{sid}: the plate drawn size is printed')
    # 10c2. a space that prints its own center gives the reason and the 57 in alternative, and only those that do
    for sid, sx in SPACES.items():
        if center_of(sx) != CENTER:
            for L in ('en', 'he'):
                ln = sx.get('centerLine_' + L, '')
                if not ln or n_in(center_of(sx)) not in ln or n_in(CENTER) not in ln:
                    fails.append(f'{sid}: its own center ({center_of(sx)} in) is printed without its reason and the 57 in alternative ({L})')
        elif sx.get('centerLine_en'):
            fails.append(f'{sid}: a center line without its own center')
    # 10d. a held space is out of the table and the text
    for sid in held():
        if f'data-space="{sid}"' in blk:
            fails.append(f'{sid}: held, but in the worked table')
    # 10f. the picture light is 50 to 67 percent of the printed width, for every work, and tall is the printed height (g6)
    for sid in order_all():
        for w in WORKS:
            pw, ph = w['size_in']
            a, b = rh(pw * 0.5), rh(pw * PICMAX)
            if not (0.5 * pw - 0.25 <= a <= 0.5 * pw + 0.25 and 0.5 * pw <= b <= 0.67 * pw + 0.25):
                fails.append(f'{sid}/{w["slug"]}: picture light {a} to {b} in is not 50 to 67 percent of {pw} in')
    for sid in order():
        mm = scenario(sid, 'picture')
        if mm['sz'] != size_of(SPACES[sid]) or mm['tall'] != (size_of(SPACES[sid])[1] > RULES['picture_light']['tall_work_limit_in']):
            fails.append(f'{sid}: the picture light reads a size other than the printed one')
    # 10g. the beam each work needs comes from its printed size, in every space (never the size drawn on a capped wall)
    for sid in order_all():
        sx = SPACES[sid]
        for w in WORKS:
            nd = need_of(print_drop(sx), w['size_in'])
            bm = next((b for b in RULES['geometry']['standard_beams_deg'] if b >= nd), None)
            if bm is not None and bm < nd:
                fails.append(f'{sid}/{w["slug"]}: beam {bm} under the {nd:.0f} degrees its printed size needs')
        if abs(scenario(sid)['need'] - need_of(print_drop(sx), size_of(sx))) > 1e-9:
            fails.append(f'{sid}: the beam is not computed from the printed size')
    # 10e. the public data file carries no internal notes
    if re.search(r'"\w+_(note|status)"\s*:', json.dumps(data(), ensure_ascii=False)):
        fails.append('data: an internal _note or _status key reaches the public file')
    # 11. the brief text carries the canonical address with its state
    bt = brief_text(scenario('apartment'), 'en', RULES['canonical'] + '?space=apartment')
    if 'stavtheodor.com/guide/art-lighting/?' not in bt:
        fails.append('brief text lacks the planner address with its state')
    # 12. medical pages open the office preset
    if RULES['preset_alias'].get('medical') != 'office':
        fails.append('medical pages must map to the office preset')
    if verbose:
        print('lighting selftest: ' + ('OK' if not fails else 'FAIL\n  - ' + '\n  - '.join(fails)))
    if fails:
        raise AssertionError('\n'.join(fails))
    return True


# ---------------------------------------------------------------- the local harness (not for the site)
HARNESS_HEAD = '''<!DOCTYPE html>
<html lang="en" data-default-lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{title} · THEODORA (planner harness)</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{canon}">
<link rel="preload" as="font" type="font/woff2" href="/fonts/dm-serif-display-latin.woff2" crossorigin>
<link rel="preload" as="font" type="font/woff2" href="/fonts/plus-jakarta-sans-latin.woff2" crossorigin>
<link rel="stylesheet" href="/css/theme.css">
{extra}</head>
<body class="lang-en">
<script>
/* the site's LANG_BOOT, reduced: ?lang=he or a stored choice */
(function () {{
  document.documentElement.classList.add('js');
  var lang = 'en';
  try {{ var s = localStorage.getItem('radarLang'); if (s === 'he' || s === 'en') lang = s; }} catch (e) {{}}
  var q = /[?&]lang=(he|en)/.exec(location.search); if (q) lang = q[1];
  document.body.classList.toggle('lang-en', lang === 'en'); document.body.classList.toggle('lang-he', lang === 'he');
  document.documentElement.lang = lang;
}})();
</script>
<nav class="nav is-scrolled" style="position:sticky"><a class="wordmark" href="#">THEODORA</a><div class="links"><button type="button" class="lang-switch-h" onclick="var he=!document.body.classList.contains('lang-he');document.body.classList.toggle('lang-he',he);document.body.classList.toggle('lang-en',!he);document.documentElement.lang=he?'he':'en';">EN / עב</button></div></nav>
<main>
<header class="phead guide">
  <p class="eyebrow">{crumb}</p>
  <h1 class="serif">{h1}</h1>
  <p class="lead">{lead}</p>
</header>
'''


def harness(page, path, h1, lead, crumb):
    head = HARNESS_HEAD.format(title=H.escape(h1[0]), canon=RULES['canonical'], extra=head_extra(page),
                               h1=tw(H.escape(h1[0]), H.escape(h1[1])), lead=tw(H.escape(lead[0]), H.escape(lead[1])), crumb=tw(H.escape(crumb[0]), H.escape(crumb[1])))
    body = render_block(page)
    tail = '''
<section class="section wrap tight"><div class="prose guide" data-l="en"><h2>The rest of the guide</h2><p>The guide's own text continues here on the real page.</p></div><div class="prose guide" data-l="he" dir="rtl"><h2>המשך המדריך</h2><p>הטקסט של המדריך ממשיך כאן בעמוד האמיתי.</p></div></section>
</main>
<script>
/* the site's Write to Stav pop-up stands in here as a marker: the planner only has to carry data-write and data-loc */
document.addEventListener('click', function (e) { var a = e.target.closest('[data-write]'); if (!a) return; e.preventDefault(); window.__writeOpen = a.getAttribute('data-loc'); });
</script>
</body>
</html>
'''
    open(os.path.join(ROOT, path), 'w', encoding='utf-8').write(head + '<div class="wrap">' + body + '</div>' + tail)


def write_harness():
    harness('art-lighting', 'harness.html', ('Art lighting: how to light art, wall by wall', 'תאורת אמנות: איך מאירים אמנות, קיר אחר קיר'),
            ('Move the light until the words say good, then take the brief to your electrician.', 'הזיזו את האור עד שמופיעה המילה טוב, ואז קחו את התדריך לחשמלאי.'),
            ('Guides · Lighting', 'מדריכים · תאורה'))
    harness('battery-picture-lights', 'harness-battery.html', ('Battery picture lights: what they can and cannot do', 'מנורות תמונה על סוללה: מה הן יכולות ומה לא'),
            ('No cord and no electrician, at the price of less light and regular charging.', 'בלי כבל ובלי חשמלאי, במחיר של פחות אור וטעינה סדירה.'),
            ('Guides · Lighting', 'מדריכים · תאורה'))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if cmd in ('data', 'all'):
        print('data', write_data())
    if cmd in ('harness', 'all'):
        write_harness(); print('harness written')
    if cmd in ('selftest', 'all'):
        selftest()
