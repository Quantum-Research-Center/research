#!/usr/bin/env python3
"""Build the research pages of the Quantum Research Center, served at <site>/research/.

    python3 build.py                  write the pages beside their sources, and qrc.json
    python3 build.py --publish _site  then copy what is served to _site

Sources: research.json (the research questions by category, and the papers they cite), content/research/ (each
question's manuscript), theorems.json and content/theorems/ (Theorem of the Day), students.json, projects.json (the
organization's project repositories) and places.json (the places of the quantum map each page concerns). Pages are
built inside the site's frame (frame.py) and are not committed. qrc.json is this repository's manifest for the site:
every page served here with its places, and the projects with the places they work on.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import frame  # noqa: E402
from asset_versions import version_assets  # noqa: E402
from page_template import fill  # noqa: E402
from project_figures import figure  # noqa: E402
from site_logo import site_logo  # noqa: E402
from site_navigation import site_crumbs, site_navigation  # noqa: E402

TEMPLATE = ROOT / 'templates/reader.html.in'
THEOREM_HOME = 'theorem-of-the-day/index.html'
THEOREM_SECTIONS = [('statement', 'The theorem'), ('proof', 'The proof'), ('discovery', 'New result'), ('check', 'Worked check')]
SERVED = {'.html', '.css', '.svg', '.json', '.js', '.xml'}


def esc(value):
    return escape(str(value), quote=True)


def relative(target, source):
    return os.path.relpath(target, Path(source).parent).replace(os.sep, '/')


def load(name):
    return json.loads((ROOT / name).read_text())


def records(book):
    """The research tree flattened in reading order, each item with its page path and its ancestors."""
    result = []

    def walk(nodes, parents=()):
        siblings = set()
        for node in nodes:
            slug = node['id']
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug):
                raise ValueError('Invalid topic slug: ' + slug)
            if slug in siblings:
                raise ValueError('Duplicate sibling topic: ' + slug)
            siblings.add(slug)
            item = dict(node, _path='/'.join([p['id'] for p in parents] + [slug]) + '/index.html', _parents=parents)
            result.append(item)
            walk(node.get('children', []), (*parents, item))
    walk(book['categories'])
    return result


def theorem_date(value):
    day = datetime.date.fromisoformat(value)
    return f'{day.day} {day:%B %Y}'


def theorem_entries(theorem_book):
    """Theorems newest first, each with its page path; ids and dates must be unique."""
    entries = []
    for item in theorem_book['theorems']:
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', item['id']):
            raise ValueError('Invalid theorem slug: ' + item['id'])
        theorem_date(item['date'])
        entries.append(dict(item, _path=f'theorem-of-the-day/{item["id"]}/index.html'))
    for key in ('id', 'date'):
        if len({item[key] for item in entries}) != len(entries):
            raise ValueError('Duplicate theorem ' + key)
    if not entries:
        raise ValueError('Theorem of the Day needs at least one theorem')
    return sorted(entries, key=lambda item: item['date'], reverse=True)


def place_link(pid, source, places, fields):
    """A link to a place of the quantum map, with its field's colour."""
    place = places.get(pid) or fields.get(pid) or {'name': pid}
    field = fields.get(pid if pid in fields else place.get('field'))
    colour = f'var({field["colour"]})' if field else 'var(--muted)'
    root = '../' * (source.count('/') + 1)
    return (f'<a href="{root}map/places/{esc(pid)}.html"><span class="dot" style="background:{colour}"></span>'
            f'{esc(place["name"])}</a>')


def render(book):
    """site path inside this repository -> page."""
    shell = frame.shell()
    site, email = shell['site']['url'], shell['site']['email']
    fields = {f['id']: f for f in shell['fields']}
    places = frame.places()
    walk = load('places.json')
    entries = records(book)
    for item in entries:
        if not item['paragraphs']:
            raise ValueError('Empty topic: ' + item['id'])
        for ref in item['papers']:
            if ref not in book['papers']:
                raise ValueError('Unknown paper: ' + ref)
    outputs = {}
    path = lambda item: item['_path']

    def link(item, source):
        return f'<a href="{relative(path(item), source)}">{esc(item["title"])}</a>'

    def bibliography(refs):
        out = '<ol class="references">'
        for ref in refs:
            paper = book['papers'][ref]
            out += (f'<li><a href="{esc(paper["url"])}">{esc(paper["title"])}</a><p>{esc(paper["authors"])}. {paper["year"]}. '
                    f'<span class="reference-type">{esc(paper["kind"])}</span></p><p class="annotation">{esc(paper["note"])}</p></li>')
        return out + '</ol>'

    children = {None: []}
    for item in entries:
        children.setdefault(path(item['_parents'][-1]) if item['_parents'] else None, []).append(item)

    def toc(source, current=''):
        def branch(parent=None):
            out = '<ul class="contents-list">' if parent is None else '<ul>'
            for item in children.get(parent, []):
                anchor = link(item, source)
                if current and path(item) == path(current):
                    anchor = anchor.replace('<a ', '<a aria-current="page" ', 1)
                out += '<li class="chapter research-node">' + anchor + (branch(path(item)) if path(item) in children else '') + '</li>'
            return out + '</ul>'
        return branch()

    def concerns(source, ids, label='Concerns'):
        return (f'<p class="project-places"><span class="project-places-head">{label}</span> '
                + ''.join(place_link(pid, source, places, fields) for pid in ids) + '</p>') if ids else ''

    def page(source, title, body, sections, current=None, previous=None, next_item=None, description=None):
        """A reading page: the contents of research beside the text, as the site's research pages have always had."""
        prefix = '../' * (source.count('/') + 1)
        if 'class="breadcrumbs' not in body:
            body = site_crumbs(source, title) + body
        pager = '<nav class="page-navigation" aria-label="Reading navigation">'
        if previous:
            pager += f'<a rel="prev" href="{relative(path(previous), source)}"><small>← Previous</small>{esc(previous["title"])}</a>'
        elif current:
            pager += f'<a rel="prev" href="{relative("index.html", source)}"><small>← Previous</small>Research</a>'
        else:
            pager += '<span></span>'
        if next_item:
            pager += f'<a rel="next" href="{relative(path(next_item), source)}"><small>Next →</small>{esc(next_item["title"])}</a>'
        pager = pager + '</nav>' if current or next_item else ''
        local = '<nav class="on-page" aria-label="On this page"><p>On this page</p>' + ''.join(
            f'<a href="#{anchor}">{esc(label)}</a>' for anchor, label in sections) + '</nav>'
        description = description or (current['summary'] if current else 'Research questions in quantum science.')
        canonical = f'{site}/{frame.MOUNT}/{source.removesuffix("index.html")}'
        mathjax = frame.shell()['mathjax'].replace('{root}', prefix) if '\\(' in body or '\\[' in body else ''
        plain = re.sub(r'\\[()\[\]]', '', description)
        social = (f'<meta property="og:type" content="website"><meta property="og:site_name" content="Quantum Research Center">'
                  f'<meta property="og:title" content="{esc(title)} | Quantum Research Center"><meta property="og:description" content="{esc(plain)}">'
                  f'<meta property="og:url" content="{esc(canonical)}"><meta name="twitter:card" content="summary">')
        research_page = current and current.get('manuscript') or source.startswith('theorem-of-the-day/') and source != THEOREM_HOME
        outputs[source] = fill(TEMPLATE, dict(
            TITLE=esc(title) + ' | Quantum Research Center', DESCRIPTION=esc(description), CANONICAL=canonical, SOCIAL=social, SITE_DATA='',
            PREFIX=prefix, MATHJAX=mathjax, EMAIL=email, BODY_CLASS='reader' + (' research-question' if research_page else ''),
            INTRO_CURRENT='', INTRO_TARGET=relative('index.html', source), INTRO_LABEL='Research', SIDEBAR=toc(source, current),
            OUTER_BODY='<div class="book-body">', INNER_BODY='', TOOLBAR_CLASS='', TOOLBAR_LINK=site_logo('editorial-brand', prefix + 'index.html'),
            NAVIGATION=site_navigation(source),
            FONT_TOGGLE='<button id="font-toggle" type="button" aria-label="Increase text size" aria-pressed="false" hidden>Aa</button>',
            BODY=body, PAGER=pager, LOCAL=local))

    def dossiers(items, source):
        """Each question as a short dossier: its title, what it asks, and the places of the map it concerns."""
        return '<ol class="research-dossiers">' + ''.join(
            f'<li class="research-dossier"><h3><a href="{relative(path(i), source)}">{esc(i["title"])}</a></h3>'
            f'<p>{esc(i["summary"])}</p>{concerns(source, walk.get(path(i), []))}</li>' for i in items) + '</ol>'

    # The research questions and their categories.
    for index, item in enumerate(entries):
        source = path(item)
        question = bool(item.get('manuscript'))
        body = (site_crumbs(source, item['title'], [(path(p), p['title']) for p in item['_parents']])
                + f'<header class="research-heading"><p class="kicker">{"Research question" if question else "Research category"}</p>'
                f'<h1>{esc(item["title"])}</h1><p class="lead">{esc(item["summary"])}</p></header>')
        sections = []
        if question:
            manuscript = ROOT / item['manuscript']
            if not manuscript.resolve().is_relative_to((ROOT / 'content/research').resolve()):
                raise ValueError('Research manuscript outside content/research')
            body += ('<p class="research-reading-note">A worked entry into an open research direction · Sources checked '
                     + item.get('reviewed', '20 October 2026') + '</p>' + concerns(source, walk.get(source, [])) + manuscript.read_text())
            sections = [('perspective', 'The question'), ('mathematics', 'The mathematics'), ('known', 'Known results'),
                        ('frontier', 'The frontier'), ('investigation', 'Next investigation')]
        else:
            body += '<section id="overview"><h2>The field in perspective</h2>' + ''.join('<p>' + esc(p) + '</p>' for p in item['paragraphs']) + '</section>'
            sections.append(('overview', 'Perspective'))
            if children.get(source):
                body += '<section id="topics"><h2>Fundamental questions</h2>' + dossiers(children[source], source) + '</section>'
                sections.append(('topics', 'Research questions'))
            if item['questions']:
                body += '<section id="questions"><h2>Open problems</h2><ul>' + ''.join('<li>' + esc(q) + '</li>' for q in item['questions']) + '</ul></section>'
                sections.append(('questions', 'Open problems'))
        if item['papers']:
            body += ('<section id="references"><h2>Selected references</h2>' + bibliography(item['papers'])
                     + '<p class="reference-note">Years refer to first arXiv submission. Publication details are available in the linked records.</p></section>')
            sections.append(('references', 'Selected references'))
        page(source, item['title'], body, sections, item, entries[index - 1] if index else None, entries[index + 1] if index + 1 < len(entries) else None)

    # Theorem of the Day.
    theorem_book = load('theorems.json')
    theorems = theorem_entries(theorem_book)

    def card(item, source):
        return ('<li><a href="' + relative(item['_path'], source) + '">' + esc(item['title']) + '<span aria-hidden="true"> ↗</span></a>'
                '<p class="theorem-meta">' + esc(theorem_date(item['date'])) + ' · ' + esc(item['field']) + '</p><p>' + esc(item['summary']) + '</p>'
                '<p class="theorem-meta">New result: ' + esc(item['new_result']) + '</p></li>')
    latest, earlier = theorems[0], theorems[1:]
    body = (site_crumbs(THEOREM_HOME, 'Theorem of the Day') + '<header class="title-page"><p class="kicker">Research</p><h1>Theorem of the Day</h1>'
            '<p class="subtitle">' + esc(theorem_book['summary']) + '</p></header>'
            '<section id="today"><h2>Today’s theorem</h2><ol class="research-question-list">' + card(latest, THEOREM_HOME) + '</ol></section>'
            '<section id="format"><h2>How each entry works</h2><p>Each entry states a theorem from quantum mechanics, quantum computing, or quantum '
            'information theory precisely, with its assumptions, and gives a complete proof. It then derives a new result from the same idea and '
            'proves it in full. A worked check with numbers follows, so the reader can verify both results by hand.</p>'
            '<p>A new result is our own contribution and has not been peer reviewed. Each entry says which parts are already known, cites the '
            'closest prior work, and invites corrections.</p></section>')
    sections = [('today', 'Today’s theorem'), ('format', 'How entries work')]
    if earlier:
        body += '<section id="archive"><h2>Earlier theorems</h2><ol class="research-question-list">' + ''.join(card(i, THEOREM_HOME) for i in earlier) + '</ol></section>'
        sections.append(('archive', 'Earlier theorems'))
    page(THEOREM_HOME, 'Theorem of the Day', body, sections, description=theorem_book['summary'])
    for index, item in enumerate(theorems):
        source, manuscript = item['_path'], ROOT / item['manuscript']
        if not manuscript.resolve().is_relative_to((ROOT / 'content/theorems').resolve()):
            raise ValueError('Theorem manuscript outside content/theorems')
        body = (site_crumbs(source, item['title'], [(THEOREM_HOME, 'Theorem of the Day')])
                + '<header class="research-heading"><p class="kicker">Theorem of the Day · ' + esc(theorem_date(item['date'])) + '</p>'
                '<h1>' + esc(item['title']) + '</h1><p class="lead">' + esc(item['summary']) + '</p></header>'
                '<p class="research-reading-note">' + esc(item['field']) + ' · Statement, complete proof, and a new result: ' + esc(item['new_result']) + '</p>'
                + manuscript.read_text())
        refs = ''.join('<li>' + (f'<a href="{esc(r["url"])}">{esc(r["title"])}</a>' if r.get('url') else '<cite>' + esc(r['title']) + '</cite>')
                       + f'<p>{esc(r["authors"])}. {r["year"]}.</p><p class="annotation">{esc(r["note"])}</p></li>' for r in item['references'])
        body += '<section id="references"><h2>References</h2><ol class="references">' + refs + '</ol></section>'
        pager = '<nav class="page-navigation" aria-label="Theorem navigation">'
        pager += (f'<a rel="prev" href="{relative(theorems[index + 1]["_path"], source)}"><small>← Earlier</small>{esc(theorems[index + 1]["title"])}</a>'
                  if index + 1 < len(theorems) else '<span></span>')
        pager += (f'<a rel="next" href="{relative(theorems[index - 1]["_path"], source)}"><small>Later →</small>{esc(theorems[index - 1]["title"])}</a>' if index else '')
        page(source, item['title'], body + pager + '</nav>', THEOREM_SECTIONS + [('references', 'References')], description=item['summary'])

    # Students.
    source = 'students/index.html'
    body = (site_crumbs(source, 'Students and contributions') + '<header class="title-page"><p class="kicker">Research community</p>'
            '<h1>Students and contributions</h1><p class="subtitle">Student projects and documented contributions across our research areas.</p></header>'
            '<section id="contributions"><h2>Student contributions</h2>')
    students = load('students.json')['students']
    if not students:
        body += '<p>Student profiles and contributions will be added here as projects are documented.</p>'

    def student_url(value):
        url = urlsplit(value)
        if url.scheme not in ('', 'https', 'http') or url.netloc and not url.scheme:
            raise ValueError('Unsupported student link: ' + value)
        return esc(value) if url.scheme else esc(relative(value.removeprefix('research/'), source))
    for student in students:
        body += '<section class="student-profile"><h3>' + esc(student['name']) + '</h3>'
        if student.get('affiliation'):
            body += '<p class="student-affiliation">' + esc(student['affiliation']) + '</p>'
        body += '<ul class="student-contributions">'
        for c in student['contributions']:
            title = esc(c['title'])
            if c.get('topic'):
                title = '<a href="' + student_url(c['topic']) + '">' + title + '</a>'
            body += '<li><h4>' + title + '</h4>'
            if c.get('problem'):
                body += '<p><strong>Problem:</strong> ' + esc(c['problem']) + '</p>'
            body += '<p>' + ('<strong>Contribution:</strong> ' if c.get('problem') else '') + esc(c['description']) + '</p>'
            meta = [c.get('period'), c.get('status')]
            if any(meta):
                body += '<p class="contribution-meta">' + esc(' · '.join(x for x in meta if x)) + '</p>'
            if c.get('outputs'):
                body += '<ul class="contribution-outputs">' + ''.join('<li><a href="' + student_url(o['url']) + '">' + esc(o['label']) + '</a></li>' for o in c['outputs']) + '</ul>'
            body += '</li>'
        body += '</ul></section>'
    page(source, 'Students and contributions', body + '</section>', [('contributions', 'Student contributions')],
         description='Student projects, papers, and documented contributions to work at the Center.')

    # Projects: each repository with its objective, by theme.
    projects = load('projects.json')
    source = 'projects/index.html'
    themes = projects['themes']
    for p in projects['projects']:
        if not re.fullmatch(r'[A-Za-z0-9._-]+', p['repo']):
            raise ValueError('Unsupported repository name: ' + p['repo'])
        if p.get('theme') and (p['theme'] not in {t['id'] for t in themes} or not p.get('objective')):
            raise ValueError('A project with a theme needs a known theme and an objective: ' + p['repo'])
    in_theme = lambda tid: [p for p in projects['projects'] if p.get('theme') == tid]

    def project_home(p):
        return f"{projects['site']}/{p['repo']}/" if p.get('website') else f"{projects['org']}/{p['repo']}"

    def project_links(p):
        links = ([('Open the project', project_home(p))] if p.get('website') else []) + [('Repository on GitHub', f"{projects['org']}/{p['repo']}")]
        return '<ul class="contribution-outputs">' + ''.join(f'<li><a href="{esc(u)}">{label}</a></li>' for label, u in links) + '</ul>'

    def project(p):
        return (f'<li class="research-dossier" id="{esc(p["repo"])}"><h3>{esc(p["title"])}</h3>'
                + (f'<p>{esc(p["objective"])}</p>' if p.get('objective') else '')
                + (f'<p>{esc(p["description"])}</p>' if p.get('description') else '')
                + (f'<p class="contribution-meta">{esc(p["status"])}</p>' if p.get('status') else '') + project_links(p) + '</li>')
    body = (site_crumbs(source, 'Projects') + '<header class="title-page"><p class="kicker">Research projects</p><h1>Projects</h1>'
            '<p class="subtitle">From the assumptions of quantum theory to the limits of what can be inferred.</p></header>')
    sections = []
    for anchor, name, members in [(t['id'], t['title'], in_theme(t['id'])) for t in themes] + [('other-projects', 'Other repositories', in_theme(None))]:
        if members:
            body += (f'<section id="{esc(anchor)}" class="project-group"><h2>{esc(name)}</h2><ol class="research-dossiers">'
                     + ''.join(project(p) for p in members) + '</ol></section>')
            sections.append((anchor, name))
    page(source, 'Projects', body, sections, description='Research projects on the assumptions and limits of quantum theory, on quantum systems, and on logic, agents and asteroids.')

    # The bibliography of every paper the questions cite.
    used = list(dict.fromkeys(ref for item in entries for ref in item['papers']))
    page('references/index.html', 'Bibliography', '<p class="kicker">Reference material</p><h1>Bibliography</h1><p class="lead">Papers cited across '
         'the research questions, with links to the sources.</p><section id="papers"><h2>Research papers and reviews</h2>' + bibliography(used) + '</section>',
         [('papers', 'Papers and reviews')], description='Papers cited across the research questions, with links to journals and preprint servers.')

    # The front page: the projects theme by theme, each led by its figure, then an index of the questions.
    source = 'index.html'
    body = ('<header class="editorial-intro"><p class="eyebrow">Research</p><h1>Research projects</h1>'
            '<p>Quantum theory predicts what we observe with great precision, yet what the world is like when no one is looking '
            'remains unsettled. It permits what no classical world allows, and forbids what once seemed harmless, such as making a copy. '
            'To understand it is to understand why the line between the two falls where it does.</p></header><div class="research-projects" id="projects">')
    for theme in themes:
        body += (f'<section class="project-theme" id="{esc(theme["id"])}"><h2>{esc(theme["title"])}</h2><p class="project-theme-summary">{esc(theme["summary"])}</p>'
                 '<ol class="project-row">' + ''.join(
                     f'<li id="{esc(p["repo"])}">{figure(p["repo"])}<h3><a href="{esc(project_home(p))}">{esc(p["title"])}</a></h3>'
                     f'<p>{esc(p["objective"])}</p></li>' for p in in_theme(theme['id'])) + '</ol></section>')
    body += '<p class="all-projects">'
    pending = [p for p in in_theme(None) if p.get('status')]
    if pending:
        body += 'In preparation: ' + ', '.join(f'<a href="{esc(project_home(p))}">{esc(p["title"])}</a>' for p in pending) + '. '
    body += ('<a href="projects/index.html">All projects and repositories</a></p></div>'
             '<section class="research-questions" id="questions"><h2>Research questions</h2>'
             '<p class="research-field-summary">A theory can be exact in its predictions and still leave us unsure what it says. '
             'These questions begin where calculation is possible and understanding is not yet complete.</p><div class="question-index">')
    for category in children[None]:
        body += (f'<section id="{esc(category["id"])}"><h3>{link(category, source)}</h3><ul>'
                 + ''.join(f'<li>{link(i, source)}</li>' for i in children.get(path(category), [])) + '</ul></section>')
    body += ('</div></section><section class="research-more" id="more"><h2>Also in research</h2><ul>'
             f'<li><a href="{THEOREM_HOME}">Theorem of the Day</a><span>Latest: {esc(latest["title"])}</span></li>'
             '<li><a href="students/index.html">Students and contributions</a><span>student projects and their results</span></li>'
             '<li><a href="references/index.html">Bibliography</a><span>every paper the questions cite</span></li></ul></section>')
    outputs[source] = frame.page(source, 'Research', 'Research on what quantum theory assumes and forbids, what quantum systems can do, '
                                 'and how far anything can be known from what is derived, done or seen.', body, '<link rel="stylesheet" href="research.css">')

    # Old addresses: the plain list, and pages reorganized earlier, forward to where their content is now.
    forwards = {'list.html': 'index.html', **load('redirects.json')}
    for old, target in forwards.items():
        if old in outputs or target not in outputs:
            raise ValueError('Invalid research redirect: ' + old + ' → ' + target)
        href = esc(relative(target, old))
        outputs[old] = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                        f'<title>Research page moved | Quantum Research Center</title><meta name="robots" content="noindex">'
                        f'<link rel="canonical" href="{esc(site + "/" + frame.MOUNT + "/" + target.removesuffix("index.html"))}">'
                        f'<meta http-equiv="refresh" content="0;url={href}"></head><body><main><h1>Research has been reorganized</h1>'
                        f'<p>This page now leads to a related research page. <a href="{href}">Continue →</a></p></main></body></html>')
    return {name: version_assets(text, (ROOT / name).parent) for name, text in outputs.items()}, entries, theorems, projects


def check(outputs):
    """Every page has one title and unique ids, and every link inside this repository resolves."""
    for name, text in outputs.items():
        ids = re.findall(r'\sid="([^"]+)"', text)
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate ids: ' + name)
        for ref in re.findall(r'(?:href|src)="([^"#?]+)', text):
            if re.match(r'[a-z]+:|//', ref):
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(name), ref))
            if target.startswith('..'):
                continue  # the site's own pages and files, which the site checks
            if target not in outputs and not (ROOT / target).is_file():
                raise ValueError(f'Broken link: {name} → {ref}')


def manifest(outputs, entries, theorems, projects):
    """qrc.json, contract 1: the pages served here (paths inside this repository), their places, and the projects."""
    walk = load('places.json')
    kinds = {i['_path']: 'question' if i.get('manuscript') else 'category' for i in entries}
    kinds.update({t['_path']: 'theorem' for t in theorems})
    titles = {i['_path']: i['title'] for i in entries} | {t['_path']: t['title'] for t in theorems}
    pages = []
    for name, text in sorted(outputs.items()):
        if 'http-equiv="refresh"' in text:
            continue
        title = titles.get(name) or re.search(r'<title>(.*?)(?: \| [^<]*)?</title>', text).group(1)
        entry = {'href': name, 'title': title, 'kind': 'list' if name == 'index.html' else kinds.get(name, 'page')}
        if walk.get(name):
            entry['places'] = walk[name]
        pages.append(entry)
    missing = sorted(set(walk) - {p['href'] for p in pages})
    if missing:
        raise SystemExit('places.json names pages that are not built: ' + ', '.join(missing))
    out = [{'id': p['repo'], 'title': p['title'], 'question': p.get('question', ''), 'description': p.get('description', ''),
            'places': p.get('places', []) if p.get('scope') != 'other' else [], 'site': f"{projects['site']}/{p['repo']}/",
            'repository': f"{projects['org']}/{p['repo']}", 'status': p.get('status', '')} for p in projects['projects']]
    return {'contract': 1, 'component': 'research', 'mount': frame.MOUNT, 'title': 'Research', 'front': 'index.html',
            'pages': pages, 'projects': out}


def part(built):
    """part.json, contract 1: what the site reads from research in the reader's browser, so that a new question reaches
    the site's landing page, search and bar menu without a build of the site.

        pages: [[title, site path, kind, context, [place ids]]]  every page; the open questions in the order of the index
        menu:  [[label, site path, note]]                       the questions, then the standing pages, the front page last
    """
    site = lambda href: f'{frame.MOUNT}/{href}'
    kinds = {'question': 'Research question', 'category': 'Research', 'theorem': 'Theorem of the Day', 'list': 'Research', 'page': 'Research'}
    pages = [[p['title'], site(p['href']), kinds[p['kind']], '', p.get('places', [])] for p in built['pages']]
    menu = ([[p['title'], site(p['href']), ''] for p in built['pages'] if p['kind'] == 'question'][:8]
            + [['Theorem of the Day', site('theorem-of-the-day/index.html'), ''], ['Projects', site('projects/index.html'), ''],
               ['All research', site('index.html'), '']])
    return {'contract': 1, 'part': 'research', 'pages': pages, 'menu': menu, **project_figures_part()}


def project_figures_part():
    """The projects as the front page leads with them, for the site's landing page: theme by theme, each project with
    its figure (project_figures.py) and its objective, and the stylesheet that draws the figures.

        projects: [[theme title, [[title, address, objective, figure]]]]   css: the stamped address of research.css
    """
    projects = load('projects.json')
    home = lambda p: f"{projects['site']}/{p['repo']}/" if p.get('website') else f"{projects['org']}/{p['repo']}"
    themes = [[t['title'], [[p['title'], home(p), p['objective'], figure(p['repo'])]
                            for p in projects['projects'] if p.get('theme') == t['id']]] for t in projects['themes']]
    css = re.search(r'href="(research\.css\?v=[^"]+)"', (ROOT / 'index.html').read_text())
    return {'projects': [t for t in themes if t[1]], **({'css': f'{frame.MOUNT}/{css.group(1)}'} if css else {})}


def sitemap(built):
    """sitemap.xml: the research pages, which the site's sitemap index lists with the other parts'."""
    base = frame.shell()['site']['url'].rstrip('/')
    urls = ''.join(f'<url><loc>{escape(base)}/{frame.MOUNT}/{escape(p["href"].removesuffix("index.html"))}</loc></url>' for p in built['pages'])
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>\n'


def build():
    outputs, entries, theorems, projects = render(load('research.json'))
    check(outputs)
    for name, text in outputs.items():
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_text('<!doctype html><!-- Generated by build.py in the research repository. Edit its sources and rebuild. -->\n'
                                 + text.removeprefix('<!doctype html>').lstrip('\n') if not text.startswith('<!doctype html><!--') else text)
    built = manifest(outputs, entries, theorems, projects)
    (ROOT / 'qrc.json').write_text(json.dumps(built, indent=1, ensure_ascii=False) + '\n')
    (ROOT / 'part.json').write_text(json.dumps(part(built), ensure_ascii=False, separators=(',', ':')) + '\n')
    (ROOT / 'sitemap.xml').write_text(sitemap(built))
    return outputs


def publish(target, outputs):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    files = [ROOT / name for name in outputs] + [ROOT / 'research.css', ROOT / 'script.js', ROOT / 'qrc.json', ROOT / 'part.json', ROOT / 'sitemap.xml'] + sorted((ROOT / 'assets').glob('*'))
    for path in files:
        if path.is_file() and path.suffix in SERVED:
            (target / path.relative_to(ROOT)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target / path.relative_to(ROOT))
    (target / '.nojekyll').write_text('')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--publish', metavar='DIR', help='after building, copy what is served to DIR')
    args = parser.parse_args()
    outputs = build()
    print(f'Built {len(outputs)} pages and qrc.json.')
    if args.publish:
        publish(args.publish, outputs)
        print(f'Published to {args.publish}.')


if __name__ == '__main__':
    main()
