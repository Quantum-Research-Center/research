#!/usr/bin/env python3
"""Build the research pages of the Quantum Research Center, served at <site>/research/.

    python3 build.py                  write the pages beside their sources, and qrc.json
    python3 build.py --publish _site  then copy what is served to _site

Sources: research.json (the research questions by category, and the papers they cite), content/research/ (each
question's manuscript), students.json (the students and their work), projects.json and each project's own
project.json (project_sources.py), the studies (content/studies.json and each study's own
study.json, scripts/studies.py), the reports (content/reports.json, scripts/reports.py), the figures (project_figures.py, question_figures.py), content/papers/ (the selected
arXiv papers, scripts/paper_pages.py) and places.json (the places of the quantum map each page concerns). Pages are
built inside the site's frame (frame.py) and are not committed. qrc.json is this repository's manifest for the site:
every page served here with its places, and the projects with the places they work on.
"""
import argparse
import json
import os
import re
import shutil
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import frame  # noqa: E402
import paper_pages  # noqa: E402
import reports  # noqa: E402
from asset_versions import version_assets  # noqa: E402
from paper_lists import long_date, paper_field  # noqa: E402
from page_template import fill  # noqa: E402
from project_figures import figure  # noqa: E402
from project_sources import load_projects  # noqa: E402
from question_figures import hero_figure, question_figure, work_figure  # noqa: E402
from site_logo import site_logo  # noqa: E402
from site_navigation import site_crumbs, site_navigation  # noqa: E402
from studies import load_studies, studies_body  # noqa: E402
from tex import plain  # noqa: E402

TEMPLATE = ROOT / 'templates/reader.html.in'
SERVED = {'.html', '.css', '.svg', '.json', '.js', '.xml', '.pdf', '.bib'}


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
        mathjax = frame.shell()['mathjax'].replace('{root}', prefix) if '\\(' in body or '\\[' in body or 'data-tex' in body else ''
        title, description = plain(title), plain(description)   # a tab, a search result and a card hold no formula
        social = (f'<meta property="og:type" content="website"><meta property="og:site_name" content="Quantum Research Center">'
                  f'<meta property="og:title" content="{esc(title)} | Quantum Research Center"><meta property="og:description" content="{esc(description)}">'
                  f'<meta property="og:url" content="{esc(canonical)}"><meta name="twitter:card" content="summary">')
        research_page = current and current.get('manuscript')
        outputs[source] = fill(TEMPLATE, dict(
            TITLE=esc(title) + ' | Quantum Research Center', DESCRIPTION=esc(description), CANONICAL=canonical, SOCIAL=social, SITE_DATA='',
            PREFIX=prefix, MATHJAX=mathjax, EMAIL=email, BODY_CLASS='reader' + (' research-question' if research_page else ''),
            INTRO_CURRENT='', INTRO_TARGET=relative('index.html', source), INTRO_LABEL='Research', SIDEBAR=toc(source, current),
            OUTER_BODY='<div class="book-body">', INNER_BODY='', TOOLBAR_CLASS='', TOOLBAR_LINK=site_logo('editorial-brand', prefix + 'index.html'),
            NAVIGATION=site_navigation(source),
            FONT_TOGGLE='<button id="font-toggle" type="button" aria-label="Increase text size" aria-pressed="false" hidden>Aa</button>',
            BODY=body, PAGER=pager, LOCAL=local))

    def dossiers(items, source):
        """Each question as a card: its figure, its title, what it asks, and the places of the map it concerns."""
        return '<ol class="research-dossiers">' + ''.join(
            f'<li class="research-dossier research-card">{question_figure(i["id"]) if i.get("manuscript") else ""}<h3><a href="{relative(path(i), source)}">{esc(i["title"])}</a></h3>'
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
                     + item.get('reviewed', '20 October 2026') + '</p>' + concerns(source, walk.get(source, [])) + question_figure(item['id']) + manuscript.read_text())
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

    # Students: each work in full, then each student with the works they took part in.
    source = 'students/index.html'
    record = load('students.json')
    works, students = record['works'], record['students']

    def student_url(value):
        url = urlsplit(value)
        if url.scheme not in ('', 'https', 'http') or url.netloc and not url.scheme:
            raise ValueError('Unsupported student link: ' + value)
        return esc(value) if url.scheme else esc(relative(value.removeprefix('research/'), source))
    took_part = {wid: [s['name'] for s in students for c in s['contributions'] if c['work'] == wid] for wid in works}
    for student in students:
        for c in student['contributions']:
            if c['work'] not in works:
                raise ValueError(f'Unknown work of {student["name"]}: {c["work"]}')
    for wid, names in took_part.items():
        if not names:
            raise ValueError('A work without a student: ' + wid)

    def work_meta(w):
        return '<p class="contribution-meta">' + esc(' · '.join(x for x in (w['kind'], w.get('venue'), w.get('period')) if x)) + '</p>'

    def work(wid, w):
        out = (f'<section class="research-card student-work" id="{esc(wid)}">{work_figure(wid)}<h3>{esc(w["title"])}</h3>{work_meta(w)}'
               f'<p class="work-authors">{esc(", ".join(w["authors"]))}</p><h4>Problem</h4><p>{esc(w["problem"])}</p>')
        if w.get('approach'):
            out += f'<h4>{"Approach" if w.get("results") else "Background"}</h4><p>{esc(w["approach"])}</p>'
        if w.get('results'):
            out += '<h4>Results</h4><ul>' + ''.join(f'<li>{esc(r)}</li>' for r in w['results']) + '</ul>'
        if w.get('outputs'):
            out += '<ul class="contribution-outputs">' + ''.join(f'<li><a href="{student_url(o["url"])}">{esc(o["label"])}</a></li>' for o in w['outputs']) + '</ul>'
        return out + '</section>'
    body = (site_crumbs(source, 'Students and contributions') + '<header class="title-page"><p class="kicker">Research community</p>'
            '<h1>Students and contributions</h1><p class="subtitle">A question belongs to whoever takes it seriously.</p></header>'
            '<section id="contributions"><h2>The work</h2>' + ''.join(work(wid, w) for wid, w in works.items()) + '</section>'
            '<section id="students"><h2>The students</h2><ul class="student-list">')
    for student in students:
        body += (f'<li class="research-card"><h3>{esc(student["name"])}</h3>'
                 + (f'<p class="student-affiliation">{esc(student["affiliation"])}</p>' if student.get('affiliation') else '') + '<ul>'
                 + ''.join(f'<li><a href="#{esc(c["work"])}">{esc(works[c["work"]]["title"])}</a>'
                           + (f'<span>{esc(c["role"])}</span>' if c.get('role') else '') + '</li>' for c in student['contributions']) + '</ul></li>')
    page(source, 'Students and contributions', body + '</ul></section>', [('contributions', 'The work'), ('students', 'The students')],
         description='Papers and projects by students of the Center: the problems, the approaches and the results.')

    # Projects: each repository with its objective, by theme.
    projects = load_projects()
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

    def project_card(p, more=''):
        """A project as a card: its figure when it has a theme, its title, and its objective or else its status."""
        lead = p.get('objective') or p.get('status')
        return (f'<li class="research-card" id="{esc(p["repo"])}">{figure(p["repo"]) if p.get("theme") else ""}'
                f'<h3><a href="{esc(project_home(p))}">{esc(p["title"])}</a></h3>' + (f'<p>{esc(lead)}</p>' if lead else '') + more + '</li>')

    def theme_section(anchor, title, summary, cards):
        return (f'<section class="project-theme" id="{esc(anchor)}"><h2>{esc(title)}</h2>'
                + (f'<p class="project-theme-summary">{esc(summary)}</p>' if summary else '') + f'<ol class="project-row">{cards}</ol></section>')

    def project_details(p):
        return (f'<p class="project-description">{esc(p["description"])}</p>' if p.get('description') else '') + project_links(p)
    # The projects page: the front page's cards, with each project's description and links.
    body = ('<header class="editorial-intro compact"><p class="eyebrow">Research</p><h1>Projects</h1>'
            '<p>From the assumptions of quantum theory to the limits of what can be inferred.</p></header><div class="research-projects">')
    for t in themes:
        body += theme_section(t['id'], t['title'], t['summary'], ''.join(project_card(p, project_details(p)) for p in in_theme(t['id'])))
    if in_theme(None):
        body += theme_section('other-projects', 'Other repositories', '', ''.join(project_card(p, project_details(p)) for p in in_theme(None)))
    outputs[source] = frame.page(source, 'Projects', 'Research projects on the assumptions and limits of quantum theory, on quantum systems, and on logic, '
                                 'agents and asteroids.', body + '</div>', '<link rel="stylesheet" href="../research.css">')

    # The active branches: the studies under way in the projects' repositories (scripts/studies.py).
    source = 'branches/index.html'
    outputs[source] = frame.page(source, 'Active branches', 'The studies under way in the projects of the Quantum Research Center: the question of each, '
                                 'how far it has come, and what has been shown.', studies_body(load_studies(), {p['repo']: p['title'] for p in projects['projects']}),
                                 '<link rel="stylesheet" href="../research.css">', mathjax=True)

    # The reports: finished studies under permanent numbers (scripts/reports.py).
    numbered = reports.load()
    wrong = reports.problems(numbered)
    if wrong:
        raise ValueError('; '.join(wrong))
    written = reports.pages(numbered, f'{site}/{frame.MOUNT}')
    for source, (title, description, body, head) in written.items():
        outputs[source] = frame.page(source, title, description, body, head)

    def latest_papers():
        """The papers of the latest update, each marked with the field of the map it belongs to."""
        papers = paper_pages.latest(ROOT)
        if not papers:
            return ''
        return ('<section class="research-papers" id="papers"><h2><a href="papers/index.html">Research papers</a></h2>'
                f'<p class="research-field-summary">New arXiv papers, read in full: the question, the result, and the methods worked out. Selected on {long_date(papers[0]["approved_on"])}:</p><ul>'
                + ''.join(f'<li><span class="dot" style="background:var({fields[paper_field(ROOT, paper_pages.paper_path(p), p["topic"])]["colour"]})"></span>'
                          f'<a href="{paper_pages.paper_path(p)}">{esc(p["title"])}</a></li>' for p in papers)
                + '</ul><p class="all-projects"><a href="papers/index.html">All papers, and the map of the works they rest on</a></p></section>')

    # The front page: the opening figure, the projects theme by theme, the questions field by field, and the students' work.
    source = 'index.html'
    body = ('<header class="research-hero"><div><p class="eyebrow">Research</p><h1>Research projects</h1>'
            '<p>Quantum theory predicts what we observe with great precision, yet what the world is like when no one is looking '
            'remains unsettled. It permits what no classical world allows, and forbids what once seemed harmless, such as making a copy. '
            f'To understand it is to understand why the line between the two falls where it does.</p></div>{hero_figure()}</header>'
            '<div class="research-projects" id="projects">')
    for theme in themes:
        body += theme_section(theme['id'], theme['title'], theme['summary'], ''.join(project_card(p) for p in in_theme(theme['id'])))
    pending = [p for p in in_theme(None) if p.get('status')]
    if pending:
        body += '<ul class="pending-projects">' + ''.join(project_card(p) for p in pending) + '</ul>'
    body += ('<p class="all-projects"><a href="projects/index.html">All projects and repositories</a> · <a href="branches/index.html">Active branches</a>'
             + (' · <a href="reports/index.html">Reports</a>' if written else '') + '</p></div>' + latest_papers()
             + '<section class="research-questions" id="questions"><h2>Research questions</h2>'
             '<p class="research-field-summary">A theory can be exact in its predictions and still leave us unsure what it says. '
             'These questions begin where calculation is possible and understanding is not yet complete.</p>')
    for category in children[None]:
        body += (f'<section class="question-field" id="{esc(category["id"])}"><h3>{link(category, source)}</h3><ul class="question-cards">'
                 + ''.join(f'<li class="research-card">{question_figure(i["id"])}<h4>{link(i, source)}</h4></li>' for i in children.get(path(category), [])) + '</ul></section>')
    body += ('</section><section class="research-students" id="students"><h2>Student contributions</h2><ul class="question-cards">' + ''.join(
        f'<li class="research-card">{work_figure(wid)}<h4><a href="students/index.html#{esc(wid)}">{esc(w["title"])}</a></h4>'
        f'<p class="work-students">{esc(", ".join(took_part[wid]))}</p>{work_meta(w)}</li>' for wid, w in works.items())
        + '</ul><p class="all-projects"><a href="students/index.html">Problems, approaches and results</a></p></section>')
    outputs[source] = frame.page(source, 'Research', 'Research on what quantum theory assumes and forbids, what quantum systems can do, '
                                 'and how far anything can be known from what is derived, done or seen.', body, '<link rel="stylesheet" href="research.css">')

    outputs.update(paper_pages.render(ROOT)[0])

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
    return {name: version_assets(text, (ROOT / name).parent) for name, text in outputs.items()}, entries, projects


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


def manifest(outputs, entries, projects):
    """qrc.json, contract 1: the pages served here (paths inside this repository), their places, and the projects."""
    walk = load('places.json')
    kinds = {i['_path']: 'question' if i.get('manuscript') else 'category' for i in entries}
    titles = {i['_path']: i['title'] for i in entries}
    papers = {paper_pages.paper_path(p): p for p in paper_pages.load_papers(ROOT)['papers'] if p['status'] == 'approved'}
    pages = []
    for name, text in sorted(outputs.items()):
        if 'http-equiv="refresh"' in text or name == paper_pages.REVIEW:
            continue
        title = titles.get(name) or re.search(r'<title>(.*?)(?: \| [^<]*)?</title>', text).group(1)
        entry = {'href': name, 'title': title, 'kind': 'list' if name == 'index.html' else kinds.get(name, 'page')}
        if name in papers:
            p = papers[name]
            entry.update(kind='paper', title=plain(p['title']), id=p['id'], methods=[m['technique'] for m in p['methods']],
                         date=p['submitted'], lastmod=p['approved_on'])
            if entry['title'] != p['title']:
                entry['tex'] = p['title']   # the title as a page sets it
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
            'pages': pages, 'files': sorted(paper_pages.render(ROOT)[1]), 'projects': out}


def part(built):
    """part.json, contract 1: what the site reads from research in the reader's browser, so that a new question or paper reaches
    the site's landing page, search and bar menu without a build of the site.

        pages: [[title, site path, kind, context, [place ids]]]  every page; the open questions in the order of the index,
                                                                then the papers, newest first, each with the day it was selected as context
        menu:  [[label, site path, note]]                       projects, papers, students and questions, the front page last
    """
    site = lambda href: f'{frame.MOUNT}/{href}'
    kinds = {'question': 'Research question', 'category': 'Research', 'list': 'Research', 'page': 'Research'}
    pages = [[p['title'], site(p['href']), kinds[p['kind']], '', p.get('places', [])] for p in built['pages'] if p['kind'] != 'paper']
    papers = sorted((p for p in built['pages'] if p['kind'] == 'paper'), key=lambda p: (p['lastmod'], p['href']), reverse=True)
    pages += [[p['title'], site(p['href']), 'Paper', p['lastmod'], p.get('places', [])] for p in papers]
    menu = [['Projects', site('projects/index.html'), ''], ['Research papers', site('papers/index.html'), ''], ['Students', site('students/index.html'), ''],
            ['Research questions', site('index.html#questions'), ''], ['All research', site('index.html'), '']]
    return {'contract': 1, 'part': 'research', 'pages': pages, 'menu': menu, **project_figures_part()}


def project_figures_part():
    """The projects as the front page leads with them, for the site's landing page: theme by theme, each project with
    its figure (project_figures.py) and its objective, and the stylesheet that draws the figures.

        projects: [[theme title, [[title, address, objective, figure, [place ids]]]]]   css: the stamped address of research.css
    """
    projects = load_projects()
    home = lambda p: f"{projects['site']}/{p['repo']}/" if p.get('website') else f"{projects['org']}/{p['repo']}"
    themes = [[t['title'], [[p['title'], home(p), p['objective'], figure(p['repo']),
                             p.get('places', []) if p.get('scope') != 'other' else []]
                            for p in projects['projects'] if p.get('theme') == t['id']]] for t in projects['themes']]
    css = re.search(r'href="(research\.css\?v=[^"]+)"', (ROOT / 'index.html').read_text())
    return {'projects': [t for t in themes if t[1]], **({'css': f'{frame.MOUNT}/{css.group(1)}'} if css else {})}


def sitemap(built):
    """sitemap.xml: the research pages, which the site's sitemap index lists with the other parts'."""
    base = frame.shell()['site']['url'].rstrip('/')
    urls = ''.join(f'<url><loc>{escape(base)}/{frame.MOUNT}/{escape(p["href"].removesuffix("index.html"))}</loc>'
                   + (f'<lastmod>{p["lastmod"]}</lastmod>' if p.get('lastmod') else '') + '</url>' for p in built['pages'])
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>\n'


def remove_withdrawn(outputs):
    """Remove the page of a paper that is no longer published, which an earlier build wrote."""
    for page in ROOT.glob('papers/*/index.html'):
        if page.relative_to(ROOT).as_posix() not in outputs and '<!-- Generated by build.py' in page.read_text()[:200]:
            page.unlink()
            if not any(page.parent.iterdir()):
                page.parent.rmdir()


def build():
    outputs, entries, projects = render(load('research.json'))
    cited = reports.files(reports.load(), f'{frame.shell()["site"]["url"]}/{frame.MOUNT}')
    for name, text in cited.items():
        (ROOT / name).write_text(text)
    check(outputs)
    for name, text in outputs.items():
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_text('<!doctype html><!-- Generated by build.py in the research repository. Edit its sources and rebuild. -->\n'
                                 + text.removeprefix('<!doctype html>').lstrip('\n') if not text.startswith('<!doctype html><!--') else text)
    for name, text in paper_pages.render(ROOT)[1].items():
        (ROOT / name).write_text(text)
    remove_withdrawn(outputs)
    built = manifest(outputs, entries, projects)
    (ROOT / 'qrc.json').write_text(json.dumps(built, indent=1, ensure_ascii=False) + '\n')
    (ROOT / 'part.json').write_text(json.dumps(part(built), ensure_ascii=False, separators=(',', ':')) + '\n')
    (ROOT / 'sitemap.xml').write_text(sitemap(built))
    return outputs


def publish(target, outputs):
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    files = [ROOT / name for name in (*outputs, *paper_pages.render(ROOT)[1])] + [
        ROOT / 'research.css', ROOT / 'script.js', ROOT / 'papers.css', ROOT / 'paper-browse.js', ROOT / 'paper-review.js', ROOT / 'research-map.js', ROOT / 'qrc.json', ROOT / 'part.json', ROOT / 'sitemap.xml'] + sorted((ROOT / 'assets').glob('*')) + sorted((ROOT / 'reports').glob('*/*.*')) + [ROOT / 'reports/reports.json']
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
