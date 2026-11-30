#!/usr/bin/env python3
"""Keeps a PR labelled auto-ship inside the lane that may merge with nobody looking.

    python3 tools/check_lane.py                 in Actions: the PR comes from $GITHUB_EVENT_PATH
    python3 tools/check_lane.py --event FILE    any JSON of the shape {"pull_request": {...}}

Without the label there is nothing to check. With it, the PR fails when it touches:
  - .github/, tools/, museum/tools/, CNAME, content/FROZEN.json, content/locked-phrases.json or
    content/banned-phrases.json (the lists tools/check_site.py gates against: a PR that edits the list and the page
    together could pass its own gate), tools/sitemap-lastmod.json included: since 2026-11-29 it is a frozen seed the build
    never writes, so a PR that changes it needs a person
  - content/keyword-map.json beyond new keys: a removed key or a changed value (one primary keyword per URL), a deleted
    file or one that is not a JSON object
  - the Google Analytics tag, a robots meta tag (noindex) or a redirect in any page
  - a page's existence: deleting one is a person's call
  - a buyer page's opening line, intro.line_en or intro.line_he in content/variants/*.json (site rule W12), a new
    buyer page's line included

Pages are read as built, tag by tag and not line by line, so a title edit next to the tag does not trip it. The gate
proves the built pages match the source, so a change in a generator shows up here. ship.yml runs main's copy of this
file before merging, so a PR cannot talk its way past by editing it.
Run from inside the repo. Exit 1 on a hit, 2 when the event cannot be read. Self test: tools/test_gate_checks.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_frozen import changes, load_json, load_pr, show

LABEL = 'auto-ship'
GA_ID = 'G-4300MN0Q97'
LOCKED_DIRS = ('.github/', 'tools/', 'museum/tools/')
LOCKED_FILES = {'CNAME', 'content/FROZEN.json', 'content/locked-phrases.json', 'content/banned-phrases.json'}
KEYWORD_MAP = 'content/keyword-map.json'  # under the label it may only gain keys (2026-11-29)
GENERATED = set()  # nothing under tools/ is written by the build any more (the lastmod store is a frozen seed, 2026-11-29)
NOT_PAGES = ('content/', 'templates/', 'tools/', 'museum/tools/')
OPENING = ('line_en', 'line_he')

ROBOTS = re.compile(r'<meta\b[^>]*\bname\s*=\s*["\']?(?:robots|googlebot)\b[^>]*>', re.I)
REFRESH = re.compile(r'<meta\b[^>]*\bhttp-equiv\s*=\s*["\']?refresh\b[^>]*>|location\.replace\([^)]*\)', re.I)
SCRIPT = re.compile(r'<script\b[^>]*>.*?</script>', re.I | re.S)
GA_MARK = re.compile(r'googletagmanager|gtag\(\s*["\']config["\']|\bG-[A-Z0-9]{8,}\b')
GA_IDS = re.compile(r'\bG-[A-Z0-9]{8,}\b')


def ga_tags(html):
    return sorted(s for s in SCRIPT.findall(html) if GA_MARK.search(s))


def is_page(path):
    return path.endswith('.html') and not path.startswith(NOT_PAGES)


def page_hits(status, path, old, new):
    """What a change to one built page breaks. old and new are its text, None when the file is not on that side."""
    if status == 'D':
        return ['deletes a page']
    hits = []
    if old is None:  # a new page: it may carry the site's own tag, and nothing else
        strangers = sorted(set(GA_IDS.findall(' '.join(ga_tags(new)))) - {GA_ID})
        if strangers:
            hits.append(f'carries another analytics id: {", ".join(strangers)}')
    elif ga_tags(old) != ga_tags(new):
        hits.append('changes the Google Analytics tag')
    for pattern, what in ((ROBOTS, 'a robots meta tag (noindex)'), (REFRESH, 'a redirect')):
        before = sorted(pattern.findall(old or ''))
        if before != sorted(pattern.findall(new)):
            hits.append(f'{"adds" if old is None else "changes"} {what}')
    return hits


def opening_lines(data):
    intro = data.get('intro') if isinstance(data, dict) else None
    return {k: intro.get(k) for k in OPENING} if isinstance(intro, dict) else {}


def keyword_map_hits(old, new):
    """old and new: the parsed map at the merge base and at the head (None: missing or unreadable). A new file passes."""
    if not isinstance(new, dict):
        return ['deletes the keyword map or leaves it unreadable (not a JSON object)']
    if old is None:
        return []
    if not isinstance(old, dict):
        return []
    # keys that start with "_" are notes (the export's _source and date), not URLs: a re-export may change them
    return [f'{"removes" if k not in new else "changes"} the key {k!r} (the auto-ship lane may only add keys)'
            for k in old if not k.startswith('_') and (k not in new or new[k] != old[k])]


def violations(start, head, changed):
    out = []
    for status, path in changed:
        if path in GENERATED:
            continue
        if path in LOCKED_FILES or path.startswith(LOCKED_DIRS):
            out.append(f'{path}: outside the lane')
        elif is_page(path):
            old = show(start, path) if status != 'A' else None
            new = show(head, path) if status != 'D' else None
            text = [None if b is None else b.decode('utf-8', 'replace') for b in (old, new)]
            out += [f'{path}: {hit}' for hit in page_hits(status, path, text[0], text[1])]
        elif path == KEYWORD_MAP:
            out += [f'{path}: {hit}' for hit in keyword_map_hits(load_json(start, path) if status != 'A' else None,
                                                                 load_json(head, path) if status != 'D' else None)]
        elif path.startswith('content/variants/') and path.endswith('.json'):
            if opening_lines(load_json(start, path)) != opening_lines(load_json(head, path)):
                out.append(f'{path}: changes a buyer opening line (W12)')
    return out


def main(argv):
    pr = load_pr(argv)
    if LABEL not in {label['name'] for label in pr['labels']}:
        print(f'check_lane: OK, no {LABEL} label, a person merges this one')
        return 0
    start, head, changed = changes(pr)
    found = violations(start, head, changed)
    for line in found:
        print(f'  {line}')
    if found:
        print(f'check_lane: FAIL, {len(found)} change(s) a person must merge: remove the {LABEL} label or the change')
        return 1
    print(f'check_lane: OK, {len(changed)} file(s) inside the lane')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
