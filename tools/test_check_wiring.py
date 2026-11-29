#!/usr/bin/env python3
"""Tests for tools/check_wiring.py on tiny synthetic sites built in a temp folder. Standard library only.

    python3 tools/test_check_wiring.py

Every rule is shown to pass on a clean fixture and to fail on a fixture broken for that rule alone; the baseline,
the Hebrew twin's inheritance and the git selection (a new untracked page, a cache key only change) are covered too.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_wiring as W  # noqa: E402

SITE = W.SITE
GUIDES = ('alpha', 'beta', 'gamma', 'delta')
BUCKETS = [('home', ('alpha', 'beta', 'gamma', 'delta'))]


def page(title, desc, body, h1=None, lead='The answer, first.', ld='{"@context": "https://schema.org"}', he=False):
    h1 = f'<h1 class="serif">{title}</h1>' if h1 is None else h1
    lead_html = f'<p class="lead">{lead}</p>' if lead else ''
    ld_html = f'<script type="application/ld+json">{ld}</script>' if ld is not None else ''
    lang = 'he' if he else 'en'
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<title>{title} · THEODORA</title>\n'
            f'<meta name="description" content="{desc}">\n{ld_html}\n</head>\n<body class="lang-{lang}">\n'
            f'<nav class="nav"><a href="/guide/alpha/">menu</a><a href="/guide/beta/">menu</a><a href="/guide/gamma/">m</a>'
            f'<a href="/guide/delta/">m</a></nav>\n<main>\n<header class="phead guide">{h1}{lead_html}</header>\n'
            f'<section class="section wrap tight"><div class="prose">{body}</div></section>\n</main>\n'
            f'<footer class="foot"><a href="/guide/alpha/">footer</a></footer>\n</body>\n</html>\n')


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def build(root, skip_link_to=None, drop_llms=None, kw=None, he=False):
    """A clean site: a homepage, the /guide/ hub and four guides that each link the other three in their prose."""
    urls = ['/', '/guide/'] + [f'/guide/{g}/' for g in GUIDES]
    write(root, 'index.html', page('Home', 'The home page.', '<p>Welcome.</p>'))
    write(root, 'guide/index.html', page('Guides', 'Every guide.', ''.join(f'<a href="/guide/{g}/">{g}</a>' for g in GUIDES)))
    for g in GUIDES:
        links = ''.join(f'<a href="/guide/{o}/">{o}</a>' for o in GUIDES if o != g and o != skip_link_to)
        write(root, f'guide/{g}/index.html', page(f'Guide {g}', f'All about {g}.', f'<p>Read {links}.</p>'))
        write(root, f'content/pages/{g}.json', json.dumps({'path': f'guide/{g}', 'section': 'guide'}))
        if he:
            links_he = ''.join(f'<a href="/guide/{o}/he/">{o}</a>' for o in GUIDES if o != g)
            write(root, f'guide/{g}/he/index.html', page(f'Madrich {g}', f'Hakol al {g}.', f'<p>{links_he}</p>', he=True))
    if he:
        write(root, 'guide/he/index.html', page('Madrichim', 'Kol hamadrichim.', ''.join(f'<a href="/guide/{g}/he/">{g}</a>' for g in GUIDES), he=True))
        write(root, 'he/index.html', page('Bayit', 'Daf habayit.', '<p>Shalom.</p>', he=True))
        urls += ['/he/', '/guide/he/'] + [f'/guide/{g}/he/' for g in GUIDES]
    write(root, 'sitemap-pages.xml', '<urlset>' + ''.join(f'<url><loc>{SITE}{u}</loc></url>' for u in urls) + '</urlset>')
    write(root, 'llms.txt', '# THEODORA\n' + ''.join(f'- [x]({SITE}{u}): line\n' for u in urls
                                                       if '/he/' not in u and u != drop_llms and not u.endswith('he/')))
    write(root, 'llms-full.txt', ''.join(f'### {g}\n\nURL: {SITE}/guide/{g}/\n\n' for g in GUIDES))
    kmap = {'_source': 'test', '/': 'art advisor', '/guide/': 'guides'}
    kmap.update({f'/guide/{g}/': f'{g} keyword' for g in GUIDES})
    kmap.update(kw or {})
    write(root, 'content/keyword-map.json', json.dumps({k: v for k, v in kmap.items() if v is not None}))


def guide_pages(he=False):
    out = {f'guide/{g}/index.html' for g in GUIDES}
    return out | ({f'guide/{g}/he/index.html' for g in GUIDES} if he else set())


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='wiring-')

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def fails(self, buckets=BUCKETS, he=False, only=None):
        site = W.Site(self.root, buckets)
        sel = only or guide_pages(he)
        return [(p, r) for p, r, _ in W.check(site, sel)]

    def rules(self, **kw):
        return {r for _, r in self.fails(**kw)}


class Rules(Fixture):
    def test_clean_passes(self):
        build(self.root)
        self.assertEqual(self.fails(), [])

    def test_sitemap(self):
        build(self.root)
        s = W.read(os.path.join(self.root, 'sitemap-pages.xml')).replace(f'<loc>{SITE}/guide/beta/</loc>', '<loc>x</loc>')
        write(self.root, 'sitemap-pages.xml', s)
        self.assertEqual(self.fails(), [('guide/beta/index.html', 'sitemap')])

    def test_sitemap_twice(self):
        build(self.root)
        s = W.read(os.path.join(self.root, 'sitemap-pages.xml'))
        write(self.root, 'sitemap-pages.xml', s.replace('</urlset>', f'<url><loc>{SITE}/guide/beta/</loc></url></urlset>'))
        self.assertEqual(self.fails(), [('guide/beta/index.html', 'sitemap')])

    def test_llms_exact_url(self):
        build(self.root, drop_llms='/guide/gamma/')
        self.assertEqual(self.fails(), [('guide/gamma/index.html', 'llms')])

    def test_llms_full(self):
        build(self.root)
        s = W.read(os.path.join(self.root, 'llms-full.txt')).replace(f'URL: {SITE}/guide/delta/', 'URL: elsewhere')
        write(self.root, 'llms-full.txt', s)
        self.assertEqual(self.fails(), [('guide/delta/index.html', 'llms-full')])

    def test_hub_link(self):
        build(self.root)
        write(self.root, 'guide/index.html', page('Guides', 'Every guide.', '<a href="/guide/alpha/">a</a><a href="/guide/beta/">b</a><a href="/guide/gamma/">c</a>'))
        self.assertEqual(self.fails(), [('guide/delta/index.html', 'hub')])

    def test_hub_bucket(self):
        build(self.root)
        self.assertEqual(self.fails(buckets=[('home', ('alpha', 'beta', 'gamma')), ('x', ('alpha',))]),
                         [('guide/alpha/index.html', 'hub'), ('guide/delta/index.html', 'hub')])

    def test_jsonld(self):
        build(self.root)
        write(self.root, 'guide/alpha/index.html', page('Guide alpha', 'All about alpha.',
              '<a href="/guide/beta/">b</a><a href="/guide/gamma/">c</a><a href="/guide/delta/">d</a>', ld='{"broken": '))
        self.assertEqual(self.fails(), [('guide/alpha/index.html', 'jsonld')])

    def test_title_and_desc_unique(self):
        build(self.root)
        write(self.root, 'guide/alpha/index.html', page('Guide beta', 'All about beta.',
              '<a href="/guide/beta/">b</a><a href="/guide/gamma/">c</a><a href="/guide/delta/">d</a>'))
        self.assertEqual(sorted(self.fails()), [('guide/alpha/index.html', 'desc-unique'), ('guide/alpha/index.html', 'title-unique'),
                                                ('guide/beta/index.html', 'desc-unique'), ('guide/beta/index.html', 'title-unique')])

    def test_h1(self):
        build(self.root)
        write(self.root, 'guide/alpha/index.html', page('Guide alpha', 'All about alpha.',
              '<h1>second</h1><a href="/guide/beta/">b</a><a href="/guide/gamma/">c</a><a href="/guide/delta/">d</a>'))
        self.assertEqual(self.fails(), [('guide/alpha/index.html', 'h1')])

    def test_answer(self):
        build(self.root)
        write(self.root, 'guide/alpha/index.html', page('Guide alpha', 'All about alpha.',
              '<p class="lead">not in the header</p><a href="/guide/beta/">b</a><a href="/guide/gamma/">c</a><a href="/guide/delta/">d</a>', lead=''))
        self.assertEqual(self.fails(), [('guide/alpha/index.html', 'answer')])

    def test_links_in_ignores_nav_footer_and_counts_content(self):
        build(self.root, skip_link_to='delta')  # delta keeps its nav and footer links, and the hub's, but loses the prose ones
        self.assertEqual(self.fails(), [('guide/delta/index.html', 'links-in')])

    def test_links_in_repeated_section_is_chrome(self):
        build(self.root, skip_link_to='delta')
        block = '<section class="section wrap"><a href="/guide/delta/">same block everywhere</a></section>'
        for g in ('alpha', 'beta', 'gamma'):
            s = W.read(os.path.join(self.root, f'guide/{g}/index.html')).replace('</main>', block + '</main>')
            write(self.root, f'guide/{g}/index.html', s)
        self.assertEqual(self.fails(), [('guide/delta/index.html', 'links-in')])

    def test_rotation_and_listing_links_do_not_count(self):
        build(self.root, skip_link_to='delta')
        for i, g in enumerate(('alpha', 'beta', 'gamma')):  # different bytes on each page, so not caught as repeated chrome
            blocks = (f'<div class="grid3"><a href="/guide/delta/">card {i}</a></div>',
                      f'<div class="timeline"><a href="/guide/delta/">entry {i}</a></div>',
                      f'<div class="gcards"><a href="/guide/delta/">listing {i}</a></div>')
            s = W.read(os.path.join(self.root, f'guide/{g}/index.html')).replace('</main>', blocks[i] + '</main>')
            write(self.root, f'guide/{g}/index.html', s)
        self.assertEqual(self.fails(), [('guide/delta/index.html', 'links-in')])
        # a guide card the page itself chose (its Read next) does count
        for g in ('alpha', 'beta', 'gamma'):
            s = W.read(os.path.join(self.root, f'guide/{g}/index.html')).replace(
                '</main>', f'<section class="section wrap tight guide-next" id="next"><div class="gcards"><a href="/guide/delta/">{g} picks</a></div></section></main>')
            write(self.root, f'guide/{g}/index.html', s)
        self.assertEqual(self.fails(), [])

    def test_hub_is_not_an_editorial_source(self):
        build(self.root, skip_link_to='delta')
        site = W.Site(self.root, BUCKETS)
        self.assertNotIn('guide/index.html', site.links(True).get('guide/delta/index.html', set()))
        self.assertIn('guide/index.html', site.links(False).get('guide/delta/index.html', set()))

    def test_radar_post_keeps_loose_count(self):
        build(self.root)
        write(self.root, 'content/posts.html', '<article class="post article" id="show">x</article>')
        write(self.root, 'radar/show/index.html', page('A show', 'A post.', '<p>post</p>', lead=''))
        for g in ('alpha', 'beta', 'gamma'):
            s = W.read(os.path.join(self.root, f'guide/{g}/index.html')).replace(
                '</main>', f'<div class="timeline"><a href="/radar/show/">{g} strip</a></div></main>')
            write(self.root, f'guide/{g}/index.html', s)
        site = W.Site(self.root, BUCKETS)
        self.assertNotIn('links-in', {r for _, r, _ in W.check(site, {'radar/show/index.html'})})

    def test_suggestions_exclude_pages_that_link(self):
        build(self.root, skip_link_to='delta')
        site = W.Site(self.root, BUCKETS)
        sug = W.suggestions(site, 'guide/delta/index.html', site.keyword_map())
        self.assertTrue(sug and f'{SITE}/guide/alpha/' in sug and f'{SITE}/guide/' not in sug)

    def test_keyword_row(self):
        build(self.root, kw={'/guide/beta/': None})
        self.assertEqual(self.fails(), [('guide/beta/index.html', 'keyword')])

    def test_keyword_unique_folds_case_and_space(self):
        build(self.root, kw={'/guide/beta/': '  Alpha   KEYWORD '})
        self.assertEqual(sorted(self.fails()), [('guide/alpha/index.html', 'keyword-unique'), ('guide/beta/index.html', 'keyword-unique')])

    def test_hebrew_twin_inherits_en_rows(self):
        build(self.root, he=True, drop_llms='/guide/beta/', kw={'/guide/gamma/': None})
        self.assertEqual(sorted(self.fails(he=True)), [
            ('guide/beta/he/index.html', 'llms'), ('guide/beta/index.html', 'llms'),
            ('guide/gamma/he/index.html', 'keyword'), ('guide/gamma/index.html', 'keyword')])

    def test_radar_post_type_exemptions(self):
        build(self.root)
        write(self.root, 'content/posts.html', '<article class="post article" id="show">x</article>')
        write(self.root, 'radar/show/index.html', page('A show', 'A post.', '<p>post</p>', lead=''))
        site = W.Site(self.root, BUCKETS)
        self.assertEqual(site.kinds['radar/show/index.html'], 'radar-post')
        rules = {r for _, r, _ in W.check(site, {'radar/show/index.html'})}
        self.assertFalse(rules & {'answer', 'keyword', 'keyword-unique'})
        self.assertTrue({'llms', 'hub', 'links-in'} <= rules)


class Cli(Fixture):
    def run_main(self, *argv):
        buf = io.StringIO()
        code = W.main(list(argv) + ['--root', self.root], buckets=BUCKETS, out=lambda s: buf.write(s + '\n'))
        return code, buf.getvalue()

    def test_baseline_excuses_known_pairs_only(self):
        build(self.root, drop_llms='/guide/gamma/')
        code, text = self.run_main('--all')
        self.assertEqual(code, 1)
        self.assertIn(f'check_wiring: FAIL {SITE}/guide/gamma/: llms:', text)
        self.assertEqual(self.run_main('--all', '--write-baseline')[0], 0)
        code, text = self.run_main('--all')
        self.assertEqual(code, 0, text)
        self.assertNotIn('FAIL', text)
        self.assertIn(f'check_wiring: baseline {SITE}/guide/gamma/: llms', text)
        self.assertIn('check_wiring: OK (6 pages checked, ', text)
        write(self.root, 'content/keyword-map.json', json.dumps({'/': 'a', '/guide/': 'b', '/guide/alpha/': 'c', '/guide/beta/': 'd', '/guide/delta/': 'e'}))
        code, text = self.run_main('--all')  # gamma had a baseline for llms only, not for keyword
        self.assertEqual(code, 1)
        self.assertIn(f'FAIL {SITE}/guide/gamma/: keyword:', text)

    def test_github_summary(self):
        build(self.root, drop_llms='/guide/gamma/')
        path = os.path.join(self.root, 'summary.md')
        os.environ['GITHUB_STEP_SUMMARY'] = path
        try:
            self.run_main('--all', '--github-summary')
        finally:
            del os.environ['GITHUB_STEP_SUMMARY']
        self.assertIn(f'check_wiring: FAIL {SITE}/guide/gamma/: llms:', W.read(path))

    def git(self, *args):
        subprocess.run(['git', '-C', self.root] + list(args), check=True, capture_output=True)

    def test_git_selection(self):
        build(self.root)
        self.git('init', '-q', '-b', 'main')
        self.git('-c', 'user.email=t@t', '-c', 'user.name=t', 'add', '-A')
        self.git('-c', 'user.email=t@t', '-c', 'user.name=t', 'commit', '-qm', 'base')
        code, text = self.run_main('--base', 'main')
        self.assertEqual((code, '0 pages checked' in text), (0, True), text)
        # a cache key only change selects nothing
        s = W.read(os.path.join(self.root, 'guide/alpha/index.html'))
        write(self.root, 'guide/alpha/index.html', s.replace('<head>', '<head>\n<link rel="stylesheet" href="/css/theme.css?v=1">'))
        self.git('-c', 'user.email=t@t', '-c', 'user.name=t', 'commit', '-qam', 'key')
        write(self.root, 'guide/alpha/index.html', s.replace('<head>', '<head>\n<link rel="stylesheet" href="/css/theme.css?v=2">'))
        code, text = self.run_main('--base', 'main')
        self.assertIn('0 pages checked', text)
        # a new untracked guide with no links in is selected and fails
        write(self.root, 'content/pages/epsilon.json', json.dumps({'path': 'guide/epsilon', 'section': 'guide'}))
        write(self.root, 'guide/epsilon/index.html', page('Guide epsilon', 'All about epsilon.', '<p>new</p>'))
        code, text = self.run_main('--base', 'main')
        self.assertEqual(code, 1)
        self.assertIn(f'FAIL {SITE}/guide/epsilon/: links-in:', text)
        self.assertNotIn(f'FAIL {SITE}/guide/alpha/', text)
        # a global input (llms.txt) selects every page
        write(self.root, 'llms.txt', '# empty\n')
        code, text = self.run_main('--base', 'main')
        self.assertIn('global input changed', text)
        self.assertIn(f'FAIL {SITE}/guide/alpha/: llms:', text)


if __name__ == '__main__':
    unittest.main(verbosity=1)
