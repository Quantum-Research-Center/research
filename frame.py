"""The Quantum Research Center site's frame, which every page of this repository is built inside.

The site publishes its frame as assets/shell.json (contract 1): the head every page loads, the site bar and its
pieces (logo, navigation links), the footer, the MathJax tags, the six fields of the quantum map with their colours,
and the content versions of its shared scripts and stylesheets. {root} stands where a page puts the path up to the
site's root. The frame is read, in order, from the QRC_SHELL variable, a checkout of the site beside this repository,
or the live site; the quantum map's places likewise, from QRC_PLACES, the checkout, or the live dataset.
This repository is served at <site>/research/, the address research has always had.
"""
import json
import os
import posixpath
import re
import urllib.request
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MOUNT = 'research'
SECTION = 'research'  # the section of the site bar this repository's pages belong to
CONTRACT = 1
SITE = 'https://quantumresearch.center'
SIBLING = ROOT.parent / 'quantumresearchcenter'


def _read(source):
    if re.match(r'https?://', source):
        request = urllib.request.Request(source, headers={'User-Agent': 'qrc-component-build/1.0'})
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.loads(reply.read().decode())
    return json.loads(Path(source).read_text())


@lru_cache(maxsize=None)
def shell():
    local = SIBLING / 'assets/shell.json'
    source = os.environ.get('QRC_SHELL') or (str(local) if local.is_file() else f'{SITE}/assets/shell.json')
    frame = _read(source)
    if frame.get('contract') != CONTRACT:
        raise SystemExit(f'{source}: shell contract {frame.get("contract")}, this build expects {CONTRACT}')
    return frame


@lru_cache(maxsize=None)
def places():
    """id -> place of the quantum map, from its published dataset (the map repository's data/places.json, at /map/)."""
    local = ROOT.parent / 'map/data/places.json'  # a checkout of the map repository beside this one
    source = os.environ.get('QRC_PLACES') or (str(local) if local.is_file() else f'{SITE}/map/data/places.json')
    return {p['id']: p for p in _read(source)['places']}


def up(source):
    """The path from a page of this repository (a path inside it, e.g. computing/01-x.html) up to the site's root."""
    return '../' * (source.count('/') + 1)


def site_path(directory, url):
    """The site path a relative URL written in a page of `directory` points to (None if it leaves the site)."""
    rel = posixpath.normpath(posixpath.join(MOUNT, Path(directory).resolve().relative_to(ROOT).as_posix(), url))
    return None if rel.startswith('..') else rel


def site_files():
    """A checkout of the site's repository, for builds that copy its static files (a course's offline edition):
    QRC_SITE, or the checkout beside this repository."""
    path = Path(os.environ.get('QRC_SITE') or SIBLING)
    if not (path / 'styles.css').is_file():
        raise SystemExit(f'no checkout of the site at {path}; set QRC_SITE')
    return path


@lru_cache(maxsize=None)
def moves():
    """The quantum map's proof moves, each with the places and papers that use it (the map repository's moves.json)."""
    local = ROOT.parent / 'map/moves.json'
    source = os.environ.get('QRC_MOVES') or (str(local) if local.is_file() else f'{SITE}/map/moves.json')
    return _read(source)


@lru_cache(maxsize=None)
def news_pages():
    """The pages of the news, from its manifest (the news repository's qrc.json): an article about a paper names it under
    `papers`. Without the manifest the papers' pages only lack those links."""
    local = ROOT.parent / 'news/qrc.json'
    source = os.environ.get('QRC_NEWS') or (str(local) if local.is_file() else f'{SITE}/news/qrc.json')
    try:
        return _read(source)['pages']
    except (OSError, ValueError):
        return []


def page(source, title, description, body, assets='', kind='website', mathjax=False):
    """A complete page of this repository inside the site's frame, with its section marked in the bar. `kind` is its Open
    Graph type; `mathjax` loads MathJax even where the page's own text has no TeX, for a script that writes some."""
    from html import escape
    from site_navigation import site_crumbs as crumbs
    from tex import plain   # scripts/, which the build puts on the path
    f, root = shell(), up(source)
    fill = lambda text: text.replace('{root}', root)
    e = lambda value: escape(str(value), quote=True)
    url = f'{f["site"]["url"]}/{MOUNT}/{source.removesuffix("index.html")}'
    title_tex, title, description = title, plain(title), plain(description)   # a tab, a search result and a card hold no formula
    social = (f'<meta property="og:type" content="{kind}"><meta property="og:site_name" content="{e(f["site"]["name"])}">'
              f'<meta property="og:title" content="{e(title)} | {e(f["site"]["name"])}"><meta property="og:description" content="{e(description)}">'
              f'<meta property="og:url" content="{e(url)}"><meta name="twitter:card" content="summary">')
    mathjax = fill(f['mathjax']) if mathjax or '\\(' in body or '\\[' in body else ''
    bar = fill(f['bar']).replace(f'data-section="{SECTION}"', f'data-section="{SECTION}" aria-current="location"')
    if 'class="breadcrumbs' not in body:
        body = crumbs(source, title_tex) + body
    return ('<!doctype html><!-- Generated by build.py in the research repository. Edit its sources and rebuild. -->\n'
            f'<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(title)} | {e(f["site"]["name"])}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{e(url)}">'
            f'{social}{fill(f["head"])}{mathjax}{assets}{fill(f["refinements"])}</head>\n'
            f'<body class="editorial">{bar}<main id="main" tabindex="-1" class="editorial-main">{body}</main>{fill(f["footer"])}</body></html>')
