#!/usr/bin/env python3
"""Add the studies on a project's git branches to its collected site, and list them on branches/index.html.

    python3 active_branches.py <site folder> <owner/repository>      run in a checkout of the project

A study is the folder branches/<branch>/ on the branch of that name, with a study.json (content/STUDIES.md in the research
repository). Its files are copied as they are on the branch. A project that already has a page of active branches keeps it, and
its entry for the study is filled in. A project without one gets the page, and a link to it from the front page.
"""
import json
import re
import subprocess
import sys
from html import escape
from pathlib import Path

STAGES = {'question': 'Question', 'framework': 'Framework', 'results': 'Results', 'review': 'Under review', 'approval': 'Waiting for approval', 'merged': 'Merged'}
MATHJAX = ('<script defer src="https://quantumresearch.center/assets/mathjax-config.js"></script>'
           '<script defer src="https://quantumresearch.center/assets/vendor/mathjax/tex-svg.js"></script>')
LINK = '<a href="branches/index.html">Active branches</a>'


def git(*args, text=True):
    return subprocess.run(['git', *args], capture_output=True, text=text, check=True).stdout


def studies():
    """(branch, study.json, {file: bytes}) for every branch on origin that holds a study of its own name."""
    out = []
    for name in sorted(git('for-each-ref', '--format=%(refname:strip=3)', 'refs/remotes/origin').split()):
        if name in ('HEAD', 'main') or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name):
            continue
        place, files = f'branches/{name}/', {}
        for row in git('ls-tree', '-r', '-z', f'origin/{name}', place).split('\0'):
            if row:
                about, path = row.split('\t', 1)
                mode, kind, digest = about.split()
                if mode in ('100644', '100755') and '..' not in Path(path).parts:  # files only, no links
                    files[path.removeprefix(place)] = git('cat-file', 'blob', digest, text=False)
        if 'study.json' in files and 'index.html' in files:
            try:
                out.append((name, json.loads(files['study.json']), files))
            except ValueError as error:
                print(f'::warning::{name}: study.json: {error}')
    return out


def entry(name, s, repository):
    e = lambda v: escape(str(v), quote=True)
    last = s['log'][-1] if s.get('log') else None
    paper = f' · <a href="{e(name)}/{e(s["paper"])}">Paper (draft)</a>' if s.get('paper') else ''
    return (f'<section id="{e(name)}"><h2><a href="{e(name)}/index.html">{e(s.get("title", name))}</a></h2><p>{e(s.get("question", ""))}</p>'
            f'<p><b>{STAGES.get(s.get("stage"), "In progress")}.</b>' + (f' {e(last["date"])}: {e(last["text"])}' if last else '') + '</p>'
            f'<p class="hint"><a href="{e(name)}/index.html">Read the study</a>{paper} · <a href="https://github.com/{e(repository)}/tree/{e(name)}">Branch on GitHub</a></p></section>')


def listing(site, found, repository):
    """The page of active branches: the project's own, with the studies filled in, or a new one."""
    page = site / 'branches/index.html'
    if page.is_file():
        text = page.read_text(encoding='utf-8')
        missing = []
        for name, s, _ in found:
            own = re.compile(r'<section><h2>' + re.escape(escape(name)) + r'</h2>.*?</section>', re.S)
            text, done = own.subn(lambda _: entry(name, s, repository), text, count=1)
            if not done:
                missing.append(entry(name, s, repository))
        if missing:
            text = text.replace('<p>No active branches.</p>', '', 1)
            text, done = re.subn(r'(<div class="branches">|<main[^>]*>)', lambda m: m.group(1) + '\n'.join(missing), text, count=1)
        if 'mathjax' not in text.lower():
            text = text.replace('</head>', MATHJAX + '</head>', 1)
        page.write_text(text, encoding='utf-8')
        return
    style = next((f'<link rel="stylesheet" href="../{c}">' for c in ('problems/style.css', 'assets/style.css') if (site / c).is_file()),
                 '<style>body{max-width:46rem;margin:3rem auto;padding:0 1.2rem;font:17px/1.6 Georgia,serif}a{color:#1b5e8f}</style>')
    body = '\n'.join(entry(name, s, repository) for name, s, _ in found) or '<p>No active branches.</p>'
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                    f'<title>Active branches</title>{style}{MATHJAX}</head>\n<body><nav class="crumbs wrap"><a href="../index.html">← Back to the project</a></nav>\n'
                    '<header class="mast wrap"><h1>Active branches</h1><p class="claim">A question is open until someone can be shown the answer.</p></header>\n'
                    f'<main class="wrap page">{body}</main></body></html>\n', encoding='utf-8')


def link(site):
    """A link to the page from the project's front page, unless it has one."""
    front = site / 'index.html'
    text = front.read_text(encoding='utf-8') if front.is_file() else ''
    if not text or 'href="branches/index.html"' in text:
        return
    for before in (r'(?=<span class="counts")', r'(?=</nav>)'):  # the line under the title, else the page's own menu
        if before.startswith('(?=<span') or '<nav class="nav"' in text:
            new, done = re.subn(before, LINK + '\n', text, count=1)
            if done:
                break
    else:
        new, done = re.subn(r'(</h1>(?:\s*<p[^>]*>.*?</p>)?)', lambda m: m.group(1) + f'<p>{LINK}</p>', text, count=1, flags=re.S)
    if done:
        front.write_text(new, encoding='utf-8')
    else:
        print('::warning::no place for a link to the active branches on the front page')


def main(site, repository):
    site = Path(site)
    git('fetch', '-q', '--depth', '1', 'origin', '+refs/heads/*:refs/remotes/origin/*')
    found = studies()
    for name, _, files in found:
        for path, content in files.items():
            target = site / 'branches' / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    listing(site, found, repository)
    link(site)
    print('Active studies:', ', '.join(name for name, _, _ in found) or 'none')


if __name__ == '__main__':
    main(*sys.argv[1:])
