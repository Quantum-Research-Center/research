#!/usr/bin/env python3
"""The reports: the Center's own citation system. Each finished study's paper gets a number that never changes.

    python3 scripts/reports.py authors <repo>               who the authors of a study are, from its branch
    python3 scripts/reports.py register <repo> [<branch>]   number a merged and published study, or add a version to its number
    python3 scripts/reports.py list                         every report

The authors are the people who contributed to the study's branch, read from git (studies.contributors). Nobody is added by hand.
content/reports.json is the register and reports/<number>/v<n>.pdf the cited files. The build writes a page for each number, with
its references, the reports that cite it, and the citation as BibTeX and CSL-JSON, and stops if a file differs from the one
registered. A number is never reused, and a version is never replaced. To cite a report from another, put its number in
the \\bibitem. Every version carries its SWHID (ISO/IEC 18670), computed here from git: it names the exact files of the study, and
resolves once Software Heritage has archived the repository.
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studies  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CENTER = 'Quantum Research Center'
NUMBER = re.compile(r'QRC-\d{4}-\d{3,}')
ARXIV = re.compile(r'arXiv:(\d{4}\.\d{4,5})', re.I)


def load(root=None):
    file = (root or ROOT) / 'content/reports.json'
    return json.loads(file.read_text())['reports'] if file.is_file() else []


def problems(reports, root=None):
    """What is wrong with the register, as a list. A cited file must still be the one that was registered."""
    out, seen = [], set()
    for r in reports:
        if not NUMBER.fullmatch(r['number']) or r['number'] in seen:
            out.append(f'invalid or repeated number: {r["number"]}')
        seen.add(r['number'])
        if not r['authors']:
            out.append(f'{r["number"]}: no authors')
        for n, v in enumerate(r['versions'], 1):
            file = (root or ROOT) / f'reports/{r["number"]}/v{n}.pdf'
            if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != v['sha256']:
                out.append(f'{r["number"]}: v{n}.pdf is missing or is not the file that was registered')
    return out


# ---- the pages -----------------------------------------------------------------------------------------------

def bibtex(r, url):
    last = r['versions'][-1]
    clean = lambda v: re.sub(r'([&%#_])', r'\\\1', v)
    authors = ' and '.join(map(clean, r['authors']))
    lines = [('title', '{' + clean(r['title']) + '}'), ('author', authors), ('institution', CENTER), ('number', r['number']),
             ('year', last['date'][:4]), ('note', f'Version {len(r["versions"])}'), ('url', url)]
    return f'@techreport{{{r["number"]},\n' + ',\n'.join(f'  {k} = {{{v}}}' for k, v in lines) + '\n}'


def csl(r, url):
    """The citation as CSL-JSON, which Zotero and other reference managers read."""
    last = r['versions'][-1]
    return {'id': r['number'], 'type': 'report', 'title': r['title'], 'author': [{'literal': a} for a in r['authors']], 'publisher': CENTER, 'number': r['number'],
            'version': str(len(r['versions'])), 'issued': {'date-parts': [[int(x) for x in last['date'].split('-')]]}, 'abstract': r['abstract'], 'URL': url}


def citation(r, url):
    return f'{", ".join(r["authors"])} ({r["versions"][-1]["date"][:4]}). {r["title"]}. Report {r["number"]}, version {len(r["versions"])}, {CENTER}. {url}'


def cited_by(reports):
    """{number: the reports whose latest version cites it}"""
    out = {}
    for r in reports:
        for number in sorted({x['report'] for x in r['references'] if x.get('report')} - {r['number']}):
            out.setdefault(number, []).append(r)
    return out


def files(reports, site):
    """{path: text} of what programs read: each citation, and the whole register with its citation links."""
    out = {}
    if not reports:
        return out
    dump = lambda v: json.dumps(v, indent=1, ensure_ascii=False) + '\n'
    citing = cited_by(reports)
    for r in reports:
        url = f'{site}/reports/{r["number"]}/'
        out[f'reports/{r["number"]}/cite.bib'] = bibtex(r, url) + '\n'
        out[f'reports/{r["number"]}/cite.json'] = dump([csl(r, url)])
    out['reports/reports.json'] = dump({'reports': [{**r, 'url': f'{site}/reports/{r["number"]}/', 'cited_by': [c['number'] for c in citing.get(r['number'], [])]} for r in reports]})
    return out


def pages(reports, site):
    """{path: (title, description, body, head)} for the list of reports and each report; nothing while there are none."""
    e = lambda v: escape(str(v), quote=True)
    out = {}
    if not reports:
        return out
    css = lambda up: f'<link rel="stylesheet" href="{up}research.css">'
    citing = cited_by(reports)
    known = {r['number'] for r in reports}

    def reference(x):
        url = f'../{x["report"]}/index.html' if x.get('report') in known else f'https://arxiv.org/abs/{x["arxiv"]}' if x.get('arxiv') else ''
        return '<li>' + e(x['text']) + (f' <a href="{e(url)}">{"Report" if x.get("report") in known else "arXiv"}</a>' if url else '') + '</li>'
    rows = ''.join(f'<li class="research-card"><p class="study-project">{e(r["number"])} · {e(r["domain"])}</p><h3><a href="{r["number"]}/index.html">{e(r["title"])}</a></h3>'
                   f'<p>{e(", ".join(r["authors"]))}</p><p>{e(r["abstract"])}</p></li>' for r in sorted(reports, key=lambda r: r['number'], reverse=True))
    out['reports/index.html'] = ('Reports', 'The reports of the Quantum Research Center, each under a permanent number.',
                                 '<header class="editorial-intro compact"><p class="eyebrow">Research</p><h1>Reports</h1><p>A result can be built on, or corrected, '
                                 f'only if it can be found again in the words in which it was stated.</p></header><ol class="study-list">{rows}</ol>', css('../'))
    for r in reports:
        base = f'{site}/reports/{r["number"]}/'
        count = len(r['versions'])
        last = r['versions'][-1]
        meta = [('citation_title', r['title']), *(('citation_author', a) for a in r['authors']), ('citation_publication_date', last['date'].replace('-', '/')),
                ('citation_technical_report_institution', CENTER), ('citation_technical_report_number', r['number']),
                ('citation_pdf_url', f'{base}v{count}.pdf')]
        versions = ''.join(f'<li id="v{n}"><a href="v{n}.pdf">Version {n}</a>, <time datetime="{v["date"]}">{v["date"]}</time>. '
                           f'<a href="{studies.ORG}/{e(r["repo"])}/tree/{v["commit"]}/branches/{e(r["branch"])}">Source and checks</a>. {e(v["review"])}<br>'
                           f'<code>{e(v["swhid"])}</code></li>' for n, v in reversed(list(enumerate(r['versions'], 1))))
        out[f'reports/{r["number"]}/index.html'] = (
            r['title'], r['abstract'],
            f'<header class="editorial-intro compact"><p class="eyebrow">Report {e(r["number"])}</p><h1>{e(r["title"])}</h1><p>{e(", ".join(r["authors"]))}</p></header>'
            f'<div class="report"><section><h2>Abstract</h2><p>{e(r["abstract"])}</p><p><a href="v{count}.pdf">Read the paper (PDF)</a></p></section>'
            f'<section><h2>Cite</h2><p>{e(citation(r, base))}</p><pre>{e(bibtex(r, base))}</pre>'
            '<p><a href="cite.bib">BibTeX</a> · <a href="cite.json">CSL-JSON</a></p></section>'
            + (f'<section><h2>Cited by</h2><ul>{"".join(f'''<li><a href="../{c["number"]}/index.html">{e(c["title"])}</a> ({c["number"]})</li>''' for c in citing[r["number"]])}</ul></section>' if citing.get(r['number']) else '')
            + f'<section><h2>References</h2><ol>{"".join(map(reference, r["references"]))}</ol></section>'
            f'<section><h2>Versions</h2><ol class="report-versions">{versions}</ol></section>'
            f'<section><h2>The part of AI</h2><p>{e(r["ai"])}</p></section></div>',
            css('../../') + ''.join(f'<meta name="{k}" content="{e(v)}">' for k, v in meta))
    return out


# ---- the commands --------------------------------------------------------------------------------------------

def save(reports):
    studies.write(ROOT / 'content/reports.json', {'reports': reports})


def references(source):
    """The paper's bibliography as plain text, with the arXiv number or report number of each entry."""
    found = re.search(r'\\begin\{thebibliography\}\{[^}]*\}(.*?)\\end\{thebibliography\}', source, re.S)
    out = []
    for item in re.split(r'\\bibitem(?:\[[^\]]*\])?\{[^}]*\}', found.group(1))[1:] if found else []:
        text = re.sub(r'\\[a-zA-Z]+\s*|[{}$]', '', re.sub(r'\\([&%#_])', r'\1', item).replace('\\ ', ' ').replace('~', ' ').replace('--', '–'))
        arxiv, report = ARXIV.search(text), NUMBER.search(text)
        out.append({'text': re.sub(r'\s+', ' ', text).strip(), **({'arxiv': arxiv.group(1)} if arxiv else {}), **({'report': report.group()} if report else {})})
    return out


def title_of(data, source):
    if data.get('paper_title'):
        return data['paper_title']
    found = re.search(r'\\title\{([^{}]*)\}', source)
    title = re.sub(r'\s+', ' ', found.group(1).replace('\\\\', ' ')).strip() if found else ''
    if not title or re.search(r'[\\$]', title):
        raise SystemExit('The title has TeX in it; put a plain one in study.json as "paper_title"')
    return title


def register(repo, branch=None):
    found = [s for s in studies.agenda() if s['repo'] == repo and branch in (None, s['branch'])]
    if len(found) != 1:
        raise SystemExit(f'{len(found)} studies of {repo} match; name the branch')
    study = found[0]
    main, place = studies.checkout_of(study), studies.folder(study)
    studies.git(main, 'fetch', '-q', 'origin')
    text = studies.git(main, 'show', f'origin/main:{place}/study.json', check=False)
    data = json.loads(text) if text else {}
    if data.get('stage') != 'merged':
        raise SystemExit(f'{repo}/{study["branch"]} is not merged and published on GitHub; only a reviewed study gets a number')
    commit = studies.git(main, 'log', '-1', '--format=%H', 'origin/main', '--', place)
    read = lambda name: studies.git(main, 'show', f'{commit}:{place}/{name}')
    tree = studies.git(main, 'rev-parse', f'{commit}:{place}')
    pdf = subprocess.run(['git', '-C', str(main), 'show', f'{commit}:{place}/{data["paper"]}'], capture_output=True, check=True).stdout
    reviewer = re.search(r'^Reviewer: (.+)$', read('review.md'), re.M).group(1).strip()
    reports = load()
    report = next((r for r in reports if (r['repo'], r['branch']) == (repo, study['branch'])), None)
    swhid = f'swh:1:dir:{tree};origin={studies.ORG}/{repo};anchor=swh:1:rev:{commit};path=/{place}/'
    if report and report['versions'][-1]['swhid'].split(';')[0] == swhid.split(';')[0]:
        raise SystemExit(f'{report["number"]} already holds this version')
    source = read(data['paper'].removesuffix('.pdf') + '.tex')
    authors = studies.contributors(main, commit, place)
    if not authors:
        raise SystemExit('No person has contributed to this study: its content comes only from unattended sessions. A report needs an author')
    cites = references(source)
    lost = {x['report'] for x in cites if x.get('report')} - {r['number'] for r in reports}
    if not cites or lost:
        raise SystemExit(f'It cites reports that do not exist: {", ".join(sorted(lost))}' if lost else 'The paper has no thebibliography')
    about = {'authors': authors, 'references': cites, 'ai': data['ai'], 'title': title_of(data, source), 'abstract': data.get('summary') or data['question'], 'domain': data['domain']}
    if report:
        report.update(about)
    else:
        year = datetime.date.today().year
        taken = [int(r['number'].split('-')[2]) for r in reports if r['number'].startswith(f'QRC-{year}-')]
        report = {'number': f'QRC-{year}-{max(taken, default=0) + 1:03d}', 'repo': repo, 'branch': study['branch'], **about, 'versions': []}
        reports.append(report)
    report['versions'].append({'date': datetime.date.today().isoformat(), 'commit': commit, 'swhid': swhid, 'sha256': hashlib.sha256(pdf).hexdigest(),
                               'review': f'Reviewed by {reviewer}.'})
    file = ROOT / f'reports/{report["number"]}/v{len(report["versions"])}.pdf'
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(pdf)
    save(reports)
    print(f'{report["number"]}, version {len(report["versions"])}: {report["title"]}')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    new = sub.add_parser('register')
    new.add_argument('repo')
    new.add_argument('branch', nargs='?')
    sub.add_parser('authors').add_argument('repo')
    args = parser.parse_args()
    if args.command == 'list':
        for r in load():
            print(f'{r["number"]}  v{len(r["versions"])}  {r["title"]} ({", ".join(r["authors"])})')
    elif args.command == 'register':
        register(args.repo, args.branch)
    else:
        study = studies.pick(args.repo)
        ref = study['branch'] if study['stage'] != 'merged' else 'main'
        print('\n'.join(studies.contributors(studies.checkout_of(study), ref, studies.folder(study))) or 'No person yet')


if __name__ == '__main__':
    main()
