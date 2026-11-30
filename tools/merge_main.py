#!/usr/bin/env python3
"""Brings main into a PR branch without the conflicts every open PR has with every other one (2026-11-28).

Superseded on 2026-11-29 by tools/catch_up.py, the one command for a catch up: since then the sitemaps are not
committed and the lastmod store is a frozen seed, so the sitemap and store handling below no longer applies.

    python3 tools/merge_main.py                   fetch origin, merge origin/main, rebuild, commit the merge
    python3 tools/merge_main.py --no-fetch        merge what origin/main already points at
    python3 tools/merge_main.py --target REF      merge another ref

Every PR rebuilds the sitemap files and adds a Work Log line at the top of AGENTS.md section 7, so once one PR merges,
every other open PR conflicts in the same four files: sitemap.xml, sitemap-pages.xml, tools/sitemap-lastmod.json and
AGENTS.md. None of those is a real conflict. This resolves them and stops on anything else:
  - the sitemap XML files are taken from main: build.py writes them again from the merged tree
  - tools/sitemap-lastmod.json is merged URL by URL: a URL only one side changed takes that side; a URL both changed
    takes the later lastmod. The rebuild then dates every page by its merged content, as it always does
  - AGENTS.md: a conflict inside the Work Log (section 7) keeps both sides' lines, newest first; a conflict anywhere
    else in the file is left for a person, as is a Work Log conflict where one side edited an existing line
Then it runs python3 build.py, stages what the build changed and commits the merge, so gate's "built output matches
source" holds. Anything it cannot resolve stops it with the merge still open: fix the files by hand, or
git merge --abort. It needs a clean working tree (untracked files are left alone).
It runs here only. GitHub's own merge check and its Update branch button do not use it: merge main in with this,
then push. It works on the repo of the current folder, so a branch cut before this file existed runs main's copy
from outside the tree (a copy inside tools/ would block the merge that brings the file in):
    git show origin/main:tools/merge_main.py > "${TMPDIR:-/tmp}/merge_main.py" && python3 "${TMPDIR:-/tmp}/merge_main.py"
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime

def _top():
    """The repo the command runs in, not the one this file sits in: a branch cut before this tool existed runs a copy
    from outside its tree (see the docstring)."""
    try:
        return subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit('merge_main: run it inside the site repo')


ROOT = _top()
REBUILT = ('sitemap.xml', 'sitemap-pages.xml', 'sitemap-radar.xml', 'sitemap-museum.xml')
STORE = 'tools/sitemap-lastmod.json'
AGENTS = 'AGENTS.md'
WORK_LOG = re.compile(r'^## 7\. Work Log\b')
DATED = re.compile(r'^- (\d{4}-\d{2}-\d{2})')


def git(*args, check=True, text=True):
    r = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=text)
    if check and r.returncode:
        sys.exit(f'merge_main: git {" ".join(args)} failed\n{r.stdout}{r.stderr}')
    return r


def stage(n, path):
    """A conflicted file's text at stage n (1 base, 2 ours, 3 theirs), or None when that side has no file."""
    r = git('show', f':{n}:{path}', check=False)
    return r.stdout if r.returncode == 0 else None


def when(entry):
    try:
        return datetime.fromisoformat(entry['lastmod'])
    except (KeyError, TypeError, ValueError):
        return datetime.min.replace(tzinfo=None)


def later(a, b):
    """The entry with the later lastmod; ours on a tie. Dates with and without a zone are compared as given."""
    da, db = when(a), when(b)
    try:
        return b if db > da else a
    except TypeError:
        return b if str(b.get('lastmod')) > str(a.get('lastmod')) else a


def merge_store(base, ours, theirs):
    """{url: {fp, lastmod}} merged URL by URL; None drops the URL."""
    out = {}
    for key in sorted(set(base) | set(ours) | set(theirs)):
        b, o, t = base.get(key), ours.get(key), theirs.get(key)
        if o == t:
            pick = o
        elif o == b:
            pick = t
        elif t == b:
            pick = o
        elif o is None or t is None:
            pick = o or t  # one side dropped a URL the other changed: keep it, the rebuild drops it if it is gone
        else:
            pick = later(o, t)
        if pick is not None:
            out[key] = pick
    return out


def store_text(store):
    """The same layout tools/build_sitemap.py writes."""
    lines = [f'  {json.dumps(k)}: {json.dumps(store[k], sort_keys=True)}' for k in sorted(store)]
    return '{\n' + ',\n'.join(lines) + '\n}\n'


def resolve_store():
    texts = [stage(n, STORE) for n in (1, 2, 3)]
    try:
        base, ours, theirs = [json.loads(t) if t else {} for t in texts]
    except ValueError:
        return False
    open(os.path.join(ROOT, STORE), 'w', encoding='utf-8', newline='\n').write(store_text(merge_store(base, ours, theirs)))
    return True


def merge_work_log(ours, base, theirs):
    """AGENTS.md merged with git merge-file; Work Log conflicts keep both sides. Returns (text, ok)."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, text in (('ours', ours), ('base', base), ('theirs', theirs)):
            p = os.path.join(d, name)
            open(p, 'w', encoding='utf-8', newline='').write(text or '')
            paths.append(p)
        r = subprocess.run(['git', 'merge-file', '-p', '--diff3', '-L', 'ours', '-L', 'base', '-L', 'theirs', *paths],
                           capture_output=True)
    merged = r.stdout.decode('utf-8')
    if r.returncode == 0:
        return merged, True
    out, in_log, ok = [], False, True
    lines = merged.splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.startswith('<<<<<<< '):
            in_log = in_log or bool(WORK_LOG.match(line))
            out.append(line)
            i += 1
            continue
        side, parts = 'ours', {'ours': [], 'base': [], 'theirs': []}
        i += 1
        while i < len(lines) and not lines[i].startswith('>>>>>>> '):
            if lines[i].startswith('||||||| '):
                side = 'base'
            elif lines[i].startswith('=======') and lines[i].strip() == '=======':
                side = 'theirs'
            else:
                parts[side].append(lines[i])
            i += 1
        i += 1  # the >>>>>>> line
        if in_log and not any(l.strip() for l in parts['base']):
            new = parts['ours'] + [l for l in parts['theirs'] if l not in parts['ours']]
            # newest first; a stable sort keeps ours above theirs on the same day (ours lands on main later)
            new.sort(key=lambda l: (DATED.match(l).group(1) if DATED.match(l) else ''), reverse=True)
            out.extend(new)
        else:
            ok = False
            out.append('<<<<<<< ours\n' + ''.join(parts['ours']) + '||||||| base\n' + ''.join(parts['base'])
                       + '=======\n' + ''.join(parts['theirs']) + '>>>>>>> theirs\n')
    return ''.join(out), ok


def resolve_agents():
    text, ok = merge_work_log(stage(2, AGENTS), stage(1, AGENTS), stage(3, AGENTS))
    if ok:
        open(os.path.join(ROOT, AGENTS), 'w', encoding='utf-8', newline='').write(text)
    return ok


def untracked():
    return set(git('ls-files', '--others', '--exclude-standard').stdout.splitlines())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--target', default='origin/main')
    ap.add_argument('--no-fetch', action='store_true')
    a = ap.parse_args()
    if git('status', '--porcelain', '--untracked-files=no').stdout.strip():
        sys.exit('merge_main: commit or stash your changes first, the working tree is not clean')
    if os.path.exists(os.path.join(git('rev-parse', '--git-dir').stdout.strip(), 'MERGE_HEAD')):
        sys.exit('merge_main: a merge is already in progress')
    if not a.no_fetch and a.target.startswith('origin/'):
        git('fetch', 'origin')
    before = untracked()
    r = git('merge', '--no-ff', '--no-commit', a.target, check=False)
    if 'Already up to date' in r.stdout:
        print(f'merge_main: already up to date with {a.target}')
        return 0
    conflicted = git('diff', '--name-only', '--diff-filter=U').stdout.split()
    left = []
    for path in conflicted:
        if path in REBUILT:
            done = git('checkout', '--theirs', '--', path, check=False).returncode == 0
        elif path == STORE:
            done = resolve_store()
        elif path == AGENTS:
            done = resolve_agents()
        else:
            done = False
        if done:
            git('add', '--', path)
            print(f'merge_main: resolved {path}')
        else:
            left.append(path)
    if r.returncode and not conflicted:
        sys.exit(f'merge_main: git merge failed\n{r.stdout}{r.stderr}')
    if left:
        print('merge_main: these need a person (the merge is still open; fix and commit, or git merge --abort):')
        print('\n'.join('  ' + p for p in left))
        return 1
    b = subprocess.run([sys.executable, 'build.py'], cwd=ROOT, capture_output=True, text=True)
    if b.returncode:
        print(b.stdout[-3000:] + b.stderr[-3000:])
        print('merge_main: build.py failed on the merged tree (the merge is still open)')
        return 1
    git('add', '-u')
    new = sorted(untracked() - before)
    if new:
        git('add', '--', *new)
    git('commit', '--no-edit')
    print(f'merge_main: merged {a.target}, rebuilt, committed {git("rev-parse", "--short", "HEAD").stdout.strip()}')
    branch = git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    print(f'merge_main: next step, push the branch: git push origin {branch}' if branch != 'HEAD'
          else 'merge_main: next step, push the branch')
    return 0


if __name__ == '__main__':
    sys.exit(main())
