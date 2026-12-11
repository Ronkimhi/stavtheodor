#!/usr/bin/env python3
"""Write the light twin of every diagram, for the light arm of the split test of the look (2026-12-10).

    python3 tools/build_light_svgs.py        (build.py runs it)

Every diagram under images/ (<name>.svg, drawn light on transparent for the dark site) gets a twin <name>.light.svg
beside it, the same drawing with its five colours mapped for a white ground. In the light arm (html.v-a) the boot
script in <head> (site_chrome.AB_BOOT) points each diagram <img> at its twin before it loads; the dark site never
asks for one. Twins are generated, never hand-edited: edit the diagram and build. A twin whose diagram is gone is
removed. They are not pages and carry no link, so no sitemap lists them.

Fails (exit 1) when a diagram still holds one of the five source colours after the mapping, so a diagram drawn in a
new colour cannot reach the light arm unmapped.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The five colours every diagram is drawn in, and their light twins (Gallery White): ink lines and labels, soft,
# second labels, the frame fill, and the dimension and eye lines (one quiet bronze, so measures read apart from objects).
LIGHT = {
    '#F2F0EC': '#111113',
    '#D8D5CF': '#33333A',
    '#A5A3AC': '#5E5E68',
    '#1A1A20': '#F5F5F6',
    '#9D7663': '#8A5A44',
}
TWIN = '.light.svg'


def twin_of(path):
    return path[:-len('.svg')] + TWIN


def light(text):
    for a, b in LIGHT.items():
        text = re.sub(re.escape(a), b, text, flags=re.I)
    return text


def main():
    os.chdir(ROOT)
    every = sorted(glob.glob('images/**/*.svg', recursive=True))
    sources = [p for p in every if not p.endswith(TWIN)]
    problems, written = [], 0
    for src in sources:
        with open(src, encoding='utf-8') as fh:
            text = light(fh.read())
        left = [c for c in LIGHT if c.lower() in text.lower()]
        if left:
            problems.append(f'{src}: source colours left after the mapping: {", ".join(left)}')
            continue
        dst = twin_of(src)
        old = open(dst, encoding='utf-8').read() if os.path.exists(dst) else None
        if old != text:
            with open(dst, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(text)
            written += 1
    keep = {twin_of(p) for p in sources}
    stale = [p for p in every if p.endswith(TWIN) and p not in keep]
    for p in stale:
        os.remove(p)
    if problems:
        print('\n'.join(problems))
        sys.exit(1)
    print(f'light diagram twins: {len(sources)} diagrams, {written} written, {len(stale)} stale removed')


if __name__ == '__main__':
    main()
