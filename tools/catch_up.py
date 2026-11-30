#!/usr/bin/env python3
"""Catch a PR branch up with main in one command (2026-11-29). Standard library only.

    python3 tools/catch_up.py               fetch, merge origin/main, resolve the generated conflicts, build, commit, push
    python3 tools/catch_up.py --no-push     everything but the push
    python3 tools/catch_up.py --no-fetch    merge what origin/main already points at

A branch that does not have this file yet runs main's copy from outside its tree:
    git fetch origin && git show origin/main:tools/catch_up.py > "${TMPDIR:-/tmp}/catch_up.py" && python3 "${TMPDIR:-/tmp}/catch_up.py"

It works on the repo of the current folder and refuses to run on main. It merges origin/main with a merge commit
(never a rebase, never a force push) and resolves only conflicts that are purely generated:
  - a built page (any .html outside content/, templates/, tools/) and llms-full.txt: main's side is taken, then
    python3 build.py writes the file again from the merged sources. A file the build does not rewrite (a hand made
    page) is put back in conflict and listed for a person
  - sitemap.xml, sitemap-pages.xml, sitemap-radar.xml: built at deploy and never committed since 2026-11-29; a
    modify/delete conflict takes the delete, whichever side deleted (the file stays on disk, gitignored)
  - tools/sitemap-lastmod.json, the frozen lastmod seed: always main's copy, conflict or not
  - a source hunk (site_chrome.py, lighting.py, templates/home.html, any other file) whose two sides differ only in
    ?v= cache keys and, in a .py file, comment lines: the side that carries ?v=STAMP (keys are stamped at deploy)
Any other conflict stops it with the merge still open and prints the files: fix them by hand and commit, or run
git merge --abort. It needs a clean working tree (untracked files are left alone). Exit 0 merged (or already up to
date), 1 stopped, 2 refused.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

SITEMAPS = ('sitemap.xml', 'sitemap-pages.xml', 'sitemap-radar.xml')
SEED = 'tools/sitemap-lastmod.json'
GENERATED_TEXT = ('llms-full.txt',)
NOT_BUILT = ('content/', 'templates/', 'tools/', 'museum/tools/')
KEY = re.compile(r'\?v=[\w.-]+')
MARK = 'catch_up: not rebuilt'


def top():
    r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if r.returncode:
        sys.exit('catch_up: run it inside the site repo')
    return r.stdout.strip()


ROOT = top()


def git(*args, check=True):
    r = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f'catch_up: git {" ".join(args)} failed\n{r.stdout}{r.stderr}')
    return r


def stage(n, path):
    """A conflicted file's text at stage n (1 base, 2 ours, 3 theirs), or None when that side has no file."""
    r = git('show', f':{n}:{path}', check=False)
    return r.stdout if r.returncode == 0 else None


def is_built(path):
    return (path.endswith('.html') and not path.startswith(NOT_BUILT)) or path in GENERATED_TEXT


def write(path, text):
    with open(os.path.join(ROOT, path), 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def plain(lines, py):
    """A hunk side with its cache keys blanked and, in Python, its comment lines dropped."""
    out = [KEY.sub('?v=', l).rstrip() for l in lines if not (py and l.lstrip().startswith('#'))]
    return [l for l in out if l]


def resolve_keys(path):
    """Merge one source file hunk by hunk; a hunk resolves only when its sides differ in keys (and comments)."""
    base, ours, theirs = stage(1, path), stage(2, path), stage(3, path)
    if ours is None or theirs is None:
        return False
    py = path.endswith('.py')
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, text in (('ours', ours), ('base', base or ''), ('theirs', theirs)):
            p = os.path.join(d, name)
            open(p, 'w', encoding='utf-8', newline='').write(text)
            paths.append(p)
        r = subprocess.run(['git', 'merge-file', '-p', '--diff3', '-L', 'ours', '-L', 'base', '-L', 'theirs', *paths],
                           capture_output=True)
    lines = r.stdout.decode('utf-8').splitlines(keepends=True)
    out, i = [], 0
    while i < len(lines):
        if not lines[i].startswith('<<<<<<< '):
            out.append(lines[i])
            i += 1
            continue
        side, parts = 'ours', {'ours': [], 'base': [], 'theirs': []}
        i += 1
        while i < len(lines) and not lines[i].startswith('>>>>>>> '):
            if lines[i].startswith('||||||| '):
                side = 'base'
            elif lines[i].rstrip('\n') == '=======':
                side = 'theirs'
            else:
                parts[side].append(lines[i])
            i += 1
        i += 1
        if plain(parts['ours'], py) != plain(parts['theirs'], py):
            return False
        has = {s: any('?v=STAMP' in l for l in parts[s]) for s in ('ours', 'theirs')}
        if not (has['ours'] or has['theirs']):
            return False  # two hand set keys: a person picks
        out.extend(parts['theirs'] if has['theirs'] else parts['ours'])
    write(path, ''.join(out))
    return True


def untracked():
    return set(git('ls-files', '--others', '--exclude-standard').stdout.splitlines())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--target', default='origin/main')
    ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--no-push', action='store_true')
    a = ap.parse_args()
    branch = git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    if branch in ('main', 'HEAD'):
        print(f'catch_up: refusing on {branch}: run it on a PR branch')
        return 2
    if git('status', '--porcelain', '--untracked-files=no').stdout.strip():
        print('catch_up: commit or stash your changes first, the working tree is not clean')
        return 2
    if os.path.exists(os.path.join(ROOT, git('rev-parse', '--git-dir').stdout.strip(), 'MERGE_HEAD')):
        print('catch_up: a merge is already in progress')
        return 2
    if not a.no_fetch:
        git('fetch', 'origin')
    before = untracked()
    r = git('merge', '--no-ff', '--no-commit', a.target, check=False)
    if 'Already up to date' in r.stdout:
        print(f'catch_up: already up to date with {a.target}')
        return 0
    conflicted = git('diff', '--name-only', '--diff-filter=U').stdout.split()
    if r.returncode and not conflicted:
        sys.exit(f'catch_up: git merge failed\n{r.stdout}{r.stderr}')
    left, rebuilt = [], []
    for path in conflicted:
        theirs = stage(3, path)
        if path in SITEMAPS:
            git('rm', '-q', '--cached', '--', path)  # untracked either way: the build writes it, git ignores it
            print(f'catch_up: {path}: built at deploy and not committed, took the delete')
        elif path == SEED:
            print(f'catch_up: {path}: the frozen seed, took main\'s copy')
        elif is_built(path):
            if theirs is None:
                git('rm', '-q', '--', path)
            else:
                write(path, theirs + ('\n<!-- %s -->\n' % MARK if path.endswith('.html') else '\n%s\n' % MARK))
                git('add', '--', path)
                rebuilt.append(path)
            print(f'catch_up: {path}: took main\'s side, the build writes it again (checked after the build)')
        elif resolve_keys(path):
            git('add', '--', path)
            print(f'catch_up: {path}: only cache keys differed, took the ?v=STAMP side')
        else:
            left.append(path)
    # the seed is frozen: whatever the branch did to it, main's copy wins
    if git('cat-file', '-e', f'{a.target}:{SEED}', check=False).returncode == 0:
        git('checkout', a.target, '--', SEED)
    if left:
        print('catch_up: these need a person (the merge is still open; fix and commit, or git merge --abort):')
        print('\n'.join('  ' + p for p in left))
        return 1
    b = subprocess.run([sys.executable, 'build.py'], cwd=ROOT, capture_output=True, text=True)
    hand = [p for p in rebuilt if os.path.exists(os.path.join(ROOT, p))
            and MARK in open(os.path.join(ROOT, p), encoding='utf-8', errors='replace').read()]
    for p in hand:
        git('checkout', '-m', '--', p)
    if hand:
        print('catch_up: the build does not write these, so they are hand made and need a person (merge still open):')
        print('\n'.join('  ' + p for p in hand))
        return 1
    if b.returncode:
        print(b.stdout[-3000:] + b.stderr[-3000:])
        print('catch_up: python3 build.py failed on the merged tree (the merge is still open)')
        return 1
    git('add', '-u')
    new = sorted(untracked() - before)
    if new:
        git('add', '--', *new)
    git('commit', '--no-edit')
    sha = git('rev-parse', '--short', 'HEAD').stdout.strip()
    print(f'catch_up: merged {a.target}, rebuilt, committed {sha}')
    if a.no_push:
        print(f'catch_up: not pushed (--no-push): git push origin {branch}')
        return 0
    p = git('push', 'origin', f'HEAD:refs/heads/{branch}', check=False)
    if p.returncode:
        print(p.stdout + p.stderr)
        print('catch_up: the push failed; the merge commit is local')
        return 1
    print(f'catch_up: pushed {branch}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
