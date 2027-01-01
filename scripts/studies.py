#!/usr/bin/env python3
"""The studies: one domain and one question in each project, each worked out on a git branch of that project's repository.

    python3 scripts/studies.py list                 every study with its stage
    python3 scripts/studies.py next                 the study to work on today
    python3 scripts/studies.py open <repo>|--all    make the branch, in a checkout of its own, with its files
    python3 scripts/studies.py direct <repo> <text>  add the lead's guidance, which the next session follows first
    python3 scripts/studies.py stage <repo> <stage> <what happened>   record progress
    python3 scripts/studies.py page <repo>          write the study's page from study.json
    python3 scripts/studies.py check <repo>         the gate: everything a merge needs
    python3 scripts/studies.py approve <repo>       the lead's approval of the study as it stands; only on the lead's own word
    python3 scripts/studies.py merge <repo>         run the gate, then merge into the project's local main
    python3 scripts/studies.py publish <repo>       push the branch, or main once it is merged
    python3 scripts/studies.py folders <repo>|--all  show every branch as a folder in the project's own branches/

The agenda is content/studies.json, the procedure content/STUDIES.md. A study's own record is
branches/<branch>/study.json on its branch. The research build reads the records for the page of active branches.
Nothing but `publish` contacts a remote for writing. The checkouts are in ~/.local/share/qrc-studies (QRC_STUDIES),
so the working copies beside this repository are touched only by `merge` and by `folders`, which also runs after `open`
and `merge`.
"""
import argparse
import datetime
import functools
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORG = 'https://github.com/Quantum-Research-Center'
RAW = 'https://raw.githubusercontent.com/Quantum-Research-Center'
STAGES = {'planned': 'Planned', 'question': 'Question', 'framework': 'Framework', 'results': 'Results',
          'review': 'Review', 'approval': 'Approval', 'merged': 'Merged'}
RESULTS = {'proved': 'Proved', 'computed': 'Computed', 'known': 'Known before', 'refuted': 'Refuted', 'conjectured': 'Conjectured'}
LEAN_LIMIT = 300  # seconds for the Lean proof
AXIOMS = {'propext', 'Classical.choice', 'Quot.sound'}  # Lean's own; anything else, such as sorryAx, is a gap
# The site's own MathJax. Whole addresses, so that a study page also works before its project has a site.
MATHJAX = ('<script defer src="https://quantumresearch.center/assets/mathjax-config.js"></script>'
           '<script defer src="https://quantumresearch.center/assets/vendor/mathjax/tex-svg.js"></script>')
TEX = re.compile(r'\\\(.*?\\\)|\\\[.*?\\\]', re.S)
SYMBOL = re.compile('[√∑∏∫⊗⊕≤≥≠≈∈∉⊂⊆∀∃∞∂∇†ℂℝℤℕℋα-ωΓΔΘΛΞΠΣΦΨΩ₀-₉⁰¹²³⁴-⁹ⁿ⁻⟨⟩‖]')
CHECK_LIMIT = 180  # seconds for one check script; the procedure asks for about a minute
NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')


# ---- the agenda and the records ------------------------------------------------------------------------------

def agenda():
    studies = json.loads((ROOT / 'content/studies.json').read_text())['studies']
    seen = set()
    for s in studies:
        missing = [k for k in ('repo', 'branch', 'domain', 'title', 'question', 'why', 'first', 'done') if not s.get(k)]
        if missing:
            raise ValueError(f'{s.get("repo")}: no {", ".join(missing)}')
        if not NAME.fullmatch(s['repo']) or not NAME.fullmatch(s['branch']) or s['branch'] == 'main':
            raise ValueError(f'invalid name: {s["repo"]}/{s["branch"]}')
        if (s['repo'], s['branch']) in seen:
            raise ValueError(f'listed twice: {s["repo"]}/{s["branch"]}')
        seen.add((s['repo'], s['branch']))
    return studies


def folder(study):
    return f'branches/{study["branch"]}'


def validate(record):
    """The problems of a study.json, as a list."""
    if not isinstance(record, dict):
        return ['study.json is not an object']
    out = [f'no {k}' for k in ('title', 'domain', 'question', 'opened', 'updated') if not record.get(k)]
    if record.get('stage') not in STAGES or record.get('stage') == 'planned':
        out.append(f'unknown stage {record.get("stage")!r}')
    log = record.get('log')
    if not isinstance(log, list) or not log or not all(isinstance(e, dict) and e.get('date') and e.get('text') for e in log):
        out.append('log needs entries with a date and a text')
    for r in record.get('results', []):
        if not isinstance(r, dict) or r.get('status') not in RESULTS or not r.get('claim') or not r.get('evidence'):
            out.append('a result needs a claim, a known status and its evidence')
    return out


def git(where, *args, check=True):
    run = subprocess.run(['git', '-C', str(where), *args], capture_output=True, text=True)
    if check and run.returncode:
        raise SystemExit(f'git {" ".join(args)} in {where}:\n{run.stderr.strip() or run.stdout.strip()}')
    return run.stdout.strip() if run.returncode == 0 else None


@functools.cache
def fetched(url):
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'qrc-component-build/1.0'})
        with urllib.request.urlopen(request, timeout=20) as reply:
            return reply.read().decode()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def record(study):
    """(study.json, the git ref it was read from), or (None, None) while the study has no branch.

    Read from the project's checkout beside this repository, else from GitHub: the branch first, then main."""
    path, checkout = f'{folder(study)}/study.json', ROOT.parent / study['repo']
    if checkout.is_dir():
        refs = (study['branch'], f'origin/{study["branch"]}', 'main')
        read = lambda ref: git(checkout, 'show', f'{ref}:{path}', check=False)
    else:
        refs = (study['branch'], 'main')
        read = lambda ref: fetched(f'{RAW}/{study["repo"]}/{ref}/{path}')
    for ref in refs:
        text = read(ref)
        if text:
            found = json.loads(text)
            problems = validate(found)
            if problems:
                raise ValueError('; '.join(problems))
            return found, ref.removeprefix('origin/')
    return None, None


def load_studies():
    """Every study of the agenda with its record. A record that cannot be read is reported, and the agenda is shown."""
    def one(study):
        if os.environ.get('QRC_PROJECTS') == 'copy':
            return {**study, 'stage': 'planned', 'ref': None}
        try:
            found, ref = record(study)
        except (OSError, ValueError) as error:
            text = f'{study["repo"]}/{study["branch"]}: {error}; showing the agenda only'
            print(('::warning::' if os.environ.get('GITHUB_ACTIONS') else 'warning: ') + text, file=sys.stderr)
            found, ref = None, None
        return {**study, 'stage': 'planned', **(found or {}), 'repo': study['repo'], 'branch': study['branch'], 'ref': ref}
    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(one, agenda()))


def order(studies):
    """The open studies: the one nearest to its merge first, then the agenda's order."""
    rank = {'approval': -1, 'review': 0, 'results': 1, 'framework': 2, 'question': 3, 'planned': 3}
    return sorted((s for s in studies if s['stage'] != 'merged'), key=lambda s: rank[s['stage']])


# ---- the page of active branches -----------------------------------------------------------------------------

def studies_body(studies, titles):
    """The body of branches/index.html."""
    esc = lambda v: escape(str(v), quote=True)
    steps = [k for k in STAGES if k != 'planned']

    def track(stage):
        at = steps.index(stage) if stage in steps else -1
        return (f'<ol class="study-track" aria-label="Stage: {STAGES[stage]}">' + ''.join(
            f'<li class="{"done" if i < at or stage == "merged" else "now" if i == at else "ahead"}"{" aria-current=step" if i == at else ""}>{STAGES[k]}</li>'
            for i, k in enumerate(steps)) + '</ol>')

    def card(s):
        base = f'{ORG}/{s["repo"]}'
        links = []
        if s['ref']:
            tree = f'{base}/tree/{s["ref"]}/{folder(s)}'
            if s.get('paper'):
                links.append((f'{base}/blob/{s["ref"]}/{folder(s)}/{s["paper"]}', 'Paper'))
            links.append((tree, 'Branch on GitHub' if s['stage'] != 'merged' else 'Files on GitHub'))
        results = ''.join(f'<li><b>{RESULTS[r["status"]]}</b> {esc(r["claim"])}</li>' for r in s.get('results', []))
        last = s['log'][-1] if s.get('log') else None
        return (f'<li class="research-card study" id="{esc(s["repo"])}-{esc(s["branch"])}"><p class="study-project">{esc(titles.get(s["repo"], s["repo"].capitalize()))} · {esc(s["domain"])}</p>'
                f'<h3>{esc(s["title"])}</h3><p>{esc(s["question"])}</p>{track(s["stage"])}'
                + (f'<ul class="study-results">{results}</ul>' if results else f'<p class="study-why">{esc(s["why"])}</p>')
                + (f'<p class="study-last"><time datetime="{esc(last["date"])}">{esc(last["date"])}</time> {esc(last["text"])}</p>' if last else '')
                + ('<ul class="contribution-outputs">' + ''.join(f'<li><a href="{esc(u)}">{t}</a></li>' for u, t in links) + '</ul>' if links else '') + '</li>')

    def section(anchor, title, chosen):
        return (f'<section class="project-theme" id="{anchor}"><h2>{title}</h2><ol class="study-list">{"".join(map(card, chosen))}</ol></section>') if chosen else ''
    active = order(studies)
    moving = [s for s in active if s['stage'] in ('approval', 'review', 'results', 'framework')]
    return ('<header class="editorial-intro compact"><p class="eyebrow">Research</p><h1>Active branches</h1>'
            '<p>To ask well is already to know what would count as an answer. Between the two lies the work: finding the terms in which '
            'the question can be decided, and giving up what does not survive a proof.</p></header><div class="research-studies">'
            + section('under-way', 'Under way', moving)
            + section('asked', 'Asked', [s for s in active if s not in moving])
            + section('answered', 'Answered', sorted((s for s in studies if s['stage'] == 'merged'), key=lambda s: s['updated'], reverse=True)) + '</div>')


# ---- the commands --------------------------------------------------------------------------------------------

def home():
    return Path(os.environ.get('QRC_STUDIES') or Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'qrc-studies')


def today():
    return datetime.date.today().isoformat()


def pick(repo):
    found = [s for s in load_studies() if s['repo'] == repo]
    if not found:
        raise SystemExit(f'No study of {repo} in content/studies.json')
    return next((s for s in found if s['stage'] != 'merged'), found[-1])


def checkout_of(study):
    path = ROOT.parent / study['repo']
    if not path.is_dir():
        raise SystemExit(f'No checkout of {study["repo"]} beside this repository')
    return path


def worktree(study):
    path = home() / study['repo'] / study['branch']
    if not path.is_dir():
        raise SystemExit(f'{study["repo"]}/{study["branch"]} has no checkout; run: studies.py open {study["repo"]}')
    return path


def write(path, value):
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False) + '\n')


def commit(where, message, *paths):
    git(where, 'add', '--', *paths)
    if git(where, 'status', '--porcelain', '--', *paths):
        git(where, 'commit', '-q', '-m', message + '\n\nCo-Authored-By: Claude <noreply@anthropic.com>', '--', *paths)


FRAMEWORK = """# {title}

{question}

{why}

## What is known

To be filled from the papers themselves, read in full. Name for each the statement used and where it stands.

## Framework

Definitions, assumptions, and the form in which the question can be decided.

## Method

First step: {first}

## Done when

{done}
"""


def open_study(study):
    main, path = checkout_of(study), home() / study['repo'] / study['branch']
    if path.is_dir():
        print(f'{study["repo"]}/{study["branch"]}: already open in {path}')
        return
    git(main, 'fetch', '-q', 'origin', check=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    branch = study['branch']
    if git(main, 'rev-parse', '-q', '--verify', f'refs/heads/{branch}', check=False):
        git(main, 'worktree', 'add', '-q', str(path), branch)
    elif git(main, 'rev-parse', '-q', '--verify', f'refs/remotes/origin/{branch}', check=False):
        git(main, 'worktree', 'add', '-q', '--track', '-b', branch, str(path), f'origin/{branch}')
    else:
        git(main, 'worktree', 'add', '-q', '--no-track', '-b', branch, str(path), 'main')
    place = path / folder(study)
    if not (place / 'study.json').exists():
        (place / 'checks').mkdir(parents=True, exist_ok=True)
        keep = {k: study[k] for k in ('title', 'domain', 'question', 'why', 'first', 'done')}
        write(place / 'study.json', {**keep, 'stage': 'question', 'opened': today(), 'updated': today(), 'results': [], 'open': [],
                                     'log': [{'date': today(), 'text': 'The question was chosen and the branch opened.'}]})
        (place / 'framework.md').write_text(FRAMEWORK.format(**keep))
        write_page(study, path)
        commit(path, f'{study["title"]}: the question', folder(study))
    print(f'{study["repo"]}/{branch}: open in {path}')


# What a commit must change for its author to be an author of the study: not only the record, the page or the review.
RECORDS = ('study.json', 'index.html', 'review.md')
MACHINE = re.compile(r'\b(claude|gpt|chatgpt|copilot|gemini|codex)\b|\[bot\]|noreply@anthropic\.com', re.I)


def contributors(where, ref, place):
    """The people who worked on the study in `place`, from its history in git, by the number of their commits.

    The commit that opens a study does not count, nor one that only keeps its record, reviews it or merges it. Co-authors
    named in a commit count. An AI is never an author; content/people.json joins the names one person has used."""
    file = ROOT / 'content/people.json'
    same = json.loads(file.read_text())['names'] if file.is_file() else {}
    log = git(where, 'log', '--no-merges', '--reverse', '--name-only', '--format=%x01%an <%ae>%x02%(trailers:key=Co-Authored-By,valueonly,separator=%x02)%x03', ref, '--', place)
    count = {}
    for n, entry in enumerate(log.split('\x01')[1:]):
        who, _, files = entry.partition('\x03')
        if n == 0 or not any(f.strip() and f.removeprefix(place + '/') not in RECORDS for f in files.splitlines()):
            continue
        people = {same.get(name, name) for person in who.split('\x02') if person.strip() and not MACHINE.search(person) for name in [person.split('<')[0].strip()]}
        for name in people:
            count[name] = count.get(name, 0) + 1
    return sorted(count, key=lambda name: -count[name])


def set_stage(study, stage, text):
    if stage not in STAGES or stage in ('planned', 'merged'):
        raise SystemExit('A stage is one of: question, framework, results, review, approval. `merge` sets merged.')
    path = worktree(study)
    file = path / folder(study) / 'study.json'
    data = json.loads(file.read_text())
    data.update(stage=stage, updated=today())
    data['log'].append({'date': today(), 'text': text})
    write(file, data)
    write_page(study, path)
    commit(path, f'{study["title"]}: {text}', folder(study))
    print(f'{study["repo"]}/{study["branch"]}: {STAGES[stage]}')


def prose(text):
    """The plain Markdown of a study's notes as HTML: headings, paragraphs, lists, bold and code."""
    inline = lambda t: re.sub(r'`([^`]+)`', r'<code>\1</code>', re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escape(' '.join(t.split()))))
    out = []
    for block in re.split(r'\n\s*\n|\n(?=#)|(?<=\n)(?=## )', text.strip()):
        block = block.strip()
        if block.startswith('#'):
            head, _, rest = block.partition('\n')
            out.append(f'<h{min(3, 1 + len(head) - len(head.lstrip("#")))}>{inline(head.lstrip("# "))}</h{min(3, 1 + len(head) - len(head.lstrip("#")))}>')
            block = rest.strip()
        if re.match(r'[-*] ', block):
            out.append('<ul>' + ''.join(f'<li>{inline(i)}</li>' for i in re.split(r'(?:^|\n)[-*] ', block)[1:]) + '</ul>')
        elif block:
            out.append(f'<p>{inline(block)}</p>')
    return '<section>' + ''.join(out) + '</section>' if out else ''


def bare_maths(data, place):
    """(file, the words around it) for the first symbol in each text that MathJax would not set."""
    texts = [('study.json', s) for s in strings({k: v for k, v in data.items() if k != 'log'})] + [(f'{n}', (place / n).read_text()) for n in ('framework.md', 'review.md') if (place / n).is_file()]
    for name, text in texts:
        rest = TEX.sub(lambda m: ' ' * len(m.group()), re.sub(r'`[^`]*`', lambda m: ' ' * len(m.group()), text))
        found = SYMBOL.search(rest)
        if found:
            yield name, ' '.join(text[max(0, found.start() - 25):found.end() + 25].split())


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for v in (value.values() if isinstance(value, dict) else value):
            yield from strings(v)


def write_page(study, path):
    """branches/<branch>/index.html, which the project's own list of branches names by its title."""
    place = path / folder(study)
    d = json.loads((place / 'study.json').read_text())
    e = lambda v: escape(str(v), quote=True)
    style = next((f'<link rel="stylesheet" href="../../{c}">' for c in ('problems/style.css', 'assets/style.css') if (path / c).is_file()),
                 '<style>body{max-width:46rem;margin:3rem auto;padding:0 1.2rem;font:17px/1.6 Georgia,serif}a{color:#1b5e8f}</style>')
    listing = lambda title, items: f'<section><h2>{title}</h2><ul>{"".join(items)}</ul></section>' if items else ''
    source = f'{ORG}/{study["repo"]}/tree/{"main" if d["stage"] == "merged" else study["branch"]}/{folder(study)}'
    files = ([(d['paper'], 'Paper (PDF)')] if d.get('paper') and (place / d['paper']).is_file() else []) + [(source, 'All files: source, checks, proofs and history')]
    lean = d.get('lean')
    proofs = ([f'<li>{e(says)} (<code>{e(name)}</code>)</li>' for name, says in lean['theorems'].items()] + ([f'<li>Not covered: {e(lean["open"])}</li>'] if lean.get('open') else [])
              if isinstance(lean, dict) else [f'<li>{e(lean)}</li>'] if lean else [])
    notes = ''.join(prose((place / name).read_text()) for name in ('direction.md', 'framework.md', 'review.md') if (place / name).is_file())
    (place / 'index.html').write_text(
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{e(d["title"])} · Study</title>{style}{MATHJAX}</head>\n<body>'
        '<nav class="crumbs wrap"><a href="../index.html">← Active branches</a></nav>\n'
        f'<header class="mast wrap"><div class="eyebrow">{e(d["domain"])}</div><h1>{e(d["title"])}</h1><p class="claim">{e(d["question"])}</p><p class="hint">{STAGES[d["stage"]]} · {e(d["updated"])}</p></header>\n'
        f'<main class="wrap page"><section><p>{e(d["why"])}</p>' + (f'<p>{e(d["summary"])}</p>' if d.get('summary') else '') + '</section>\n'
        + listing('Results', [f'<li><b>{RESULTS[r["status"]]}.</b> {e(r["claim"])}</li>' for r in d.get('results', [])])
        + listing('Proved in Lean', proofs)
        + listing('Still open', [f'<li>{e(q)}</li>' for q in d.get('open', [])])
        + listing('Files', [f'<li><a href="{e(f)}">{t}</a></li>' for f, t in files])
        + listing('Progress', [f'<li>{e(x["date"])}: {e(x["text"])}</li>' for x in d['log']])
        + notes + '</main></body></html>\n')


def direct(study, text):
    """Add to direction.md what the lead wants next. A study that waited for approval goes back to work."""
    attended()
    path = worktree(study)
    file = path / folder(study) / 'direction.md'
    before = file.read_text() if file.is_file() else '# Direction\n'
    file.write_text(f'{before}\n**{today()}.** {text.strip()}\n')
    data = json.loads((path / folder(study) / 'study.json').read_text())
    data.update(stage='results' if data['stage'] in ('review', 'approval') else data['stage'], updated=today())
    data.pop('approved', None)
    data['log'].append({'date': today(), 'text': 'New direction: ' + text.strip()})
    write(path / folder(study) / 'study.json', data)
    write_page(study, path)
    commit(path, f'{study["title"]}: direction', folder(study))
    print(f'{study["repo"]}/{study["branch"]}: recorded')


def attended():
    if os.environ.get('QRC_UNATTENDED'):
        raise SystemExit('Direction, approval and merging belong to the lead, not to an unattended session')


def approve(study):
    """Record that the lead approves the study as it stands. Any later change to its content voids this."""
    attended()
    path = worktree(study)
    problems = [p for p in gate(study, path) if p != UNAPPROVED]
    if problems:
        raise SystemExit('Not ready for approval:\n- ' + '\n- '.join(problems))
    file = path / folder(study) / 'study.json'
    data = json.loads(file.read_text())
    name = git(path, 'var', 'GIT_AUTHOR_IDENT').split(' <')[0]
    data['approved'] = {'by': name, 'date': today(), 'commit': git(path, 'rev-parse', 'HEAD')}
    data['log'].append({'date': today(), 'text': f'Approved by {name}.'})
    write(file, data)
    write_page(study, path)
    commit(path, f'{study["title"]}: approved', folder(study))
    print(f'{study["repo"]}/{study["branch"]}: approved by {name}')


UNAPPROVED = 'the lead has not approved the study as it now stands'


def approved(study, path, data):
    """Whether the approval still covers the content: only the record and the page may have changed since."""
    given = (data.get('approved') or {}).get('commit')
    changed = git(path, 'diff', '--name-only', given, 'HEAD', '--', folder(study), check=False) if given else None
    return changed is not None and {f.removeprefix(folder(study) + '/') for f in changed.splitlines()} <= {'study.json', 'index.html'}


def lean_problem(place, lean):
    """What is wrong with the study's Lean proof, or None. `lean` names the file and its theorems, or says why there is none."""
    if isinstance(lean, str) and lean.strip():
        return None
    if not isinstance(lean, dict) or not lean.get('theorems') or not (place / str(lean.get('file'))).is_file():
        return 'study.json needs "lean": the file and the theorems it proves, or a sentence on why there is no Lean proof'
    pin = place / 'lean/lean-toolchain'
    if not pin.is_file():
        return 'lean/lean-toolchain is missing'
    homes = [d.parent for d in ROOT.parent.glob('*/lean-toolchain') if d.read_text().strip() == pin.read_text().strip()
             and (d.parent / '.lake/packages/mathlib/.lake/build/lib/lean/Mathlib.olean').is_file()]
    if not homes:
        return f'no checkout beside this repository has Mathlib built for {pin.read_text().strip()}'
    names = list(lean['theorems'])
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp) / 'Check.lean'
        test.write_text((place / lean['file']).read_text() + '\n' + ''.join(f'#print axioms {n}\n' for n in names))
        lake = shutil.which('lake') or str(Path.home() / '.elan/bin/lake')
        try:
            run = subprocess.run([lake, 'env', 'lean', str(test)], cwd=homes[0], capture_output=True, text=True, timeout=LEAN_LIMIT)
        except (OSError, subprocess.TimeoutExpired) as error:
            return f'the Lean proof could not be checked: {error}'
    return lean_verdict(run.returncode, run.stdout, names)


def lean_verdict(code, out, names):
    if code:
        return 'the Lean proof fails: ' + out.strip()[:400]
    for name in names:
        found = re.search(rf"'{re.escape(name)}' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", out)
        extra = {a.strip() for a in (found.group(1) or '').split(',') if a.strip()} - AXIOMS if found else None
        if extra is None or extra:
            return f'{name} is not proved in Lean' + (f': it rests on {", ".join(sorted(extra))}' if extra else '')


def gate(study, path):
    """What keeps the study in `path` from being merged, as a list; empty when it may be."""
    place = path / folder(study)
    try:
        data = json.loads((place / 'study.json').read_text())
    except (OSError, ValueError) as error:
        return [f'study.json: {error}']
    out = validate(data)
    if git(path, 'status', '--porcelain'):
        out.append('there are uncommitted files')
    if data.get('stage') != 'approval':
        out.append(f'the stage is {data.get("stage")}, not approval')
    if not any(r.get('status') in ('proved', 'refuted') for r in data.get('results', [])):
        out.append('no result is proved or refuted: a study without one is not finished')
    for r in data.get('results', []):
        for name in re.findall(r'checks/[\w./-]+\.\w+', str(r.get('evidence', ''))):
            if not (place / name).is_file():
                out.append(f'evidence is missing: {name}')
    framework = (place / 'framework.md').read_text() if (place / 'framework.md').is_file() else ''
    if 'To be filled' in framework or '## What is known' not in framework:
        out.append('framework.md does not say what is known')
    for name, text in bare_maths(data, place):
        out.append(f'{name} has maths that is not TeX between \\( and \\): "{text}"')
    review = (place / 'review.md').read_text() if (place / 'review.md').is_file() else ''
    if not re.search(r'^Verdict: accept\s*$', review, re.M):
        out.append('review.md has no line "Verdict: accept"')
    if not re.search(r'^Reviewer: (?!.*\bauthor\b)\S.*$', review, re.M | re.I):
        out.append('review.md names no reviewer other than the author')
    people = contributors(path, 'HEAD', folder(study))
    reviewer = re.search(r'^Reviewer: (.+)$', review, re.M)
    if reviewer and any(name.lower() in reviewer.group(1).lower() for name in people):
        out.append('the reviewer is one of the authors')
    source = (place / 'paper.tex').read_text() if (place / 'paper.tex').is_file() else ''
    line = re.search(r'\\author\{(.*)\}', source)
    absent = [name for name in people if not line or name not in line.group(1)]
    if absent:
        out.append('the paper\'s author line lacks ' + ', '.join(absent))
    if not data.get('ai'):
        out.append('study.json does not say what part AI had in the work ("ai")')
    changed = (git(path, 'diff', '--name-only', 'main...HEAD') or '').splitlines()
    outside = [f for f in changed if not f.startswith(folder(study) + '/') and f not in data.get('touches', [])]
    if outside:
        out.append('files outside the study, not listed in "touches": ' + ', '.join(outside))
    scripts = sorted((place / 'checks').glob('*.py'))
    if not scripts:
        out.append('checks/ has no script')

    def script(file):
        try:
            run = subprocess.run([sys.executable, file.name], cwd=file.parent, capture_output=True, text=True, timeout=CHECK_LIMIT)
        except subprocess.TimeoutExpired:
            return f'checks/{file.name} took more than {CHECK_LIMIT} seconds'
        return f'checks/{file.name} fails: {(run.stderr or run.stdout).strip()[-400:]}' if run.returncode else None

    def paper():
        name = data.get('paper')
        if not name or not (place / name).is_file():
            return 'there is no paper'
        source = (place / name).with_suffix('.tex')
        if not source.is_file():
            return f'{source.name} is missing'
        with tempfile.TemporaryDirectory() as tmp:
            try:
                for _ in range(3):
                    run = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', '-no-shell-escape', f'-output-directory={tmp}', source.name],
                                         cwd=place, capture_output=True, text=True, errors='replace', timeout=120)
            except (OSError, subprocess.TimeoutExpired) as error:
                return f'the paper could not be built: {error}'
            if run.returncode:
                return f'the paper does not build: {run.stdout[-400:]}'
            if 'undefined' in run.stdout:
                return 'the paper has undefined references'
    with ThreadPoolExecutor(4) as pool:
        lean, built = pool.submit(lean_problem, place, data.get('lean')), pool.submit(paper)
        out += [p for p in [*pool.map(script, scripts), built.result(), lean.result()] if p]
    if not approved(study, path, data):
        out.append(UNAPPROVED)
    return out


def merge(study):
    attended()
    path, main = worktree(study), checkout_of(study)
    if git(main, 'branch', '--show-current') != 'main':
        raise SystemExit(f'{main} is not on main; nothing was merged')
    if git(path, 'merge-base', '--is-ancestor', 'main', 'HEAD', check=False) is None:
        git(path, 'merge', '-q', '--no-edit', 'main')  # main moved on: the gate must see the result of the merge
    problems = gate(study, path)
    if problems:
        raise SystemExit('Not merged:\n- ' + '\n- '.join(problems))
    file = path / folder(study) / 'study.json'
    data = json.loads(file.read_text())
    data.update(stage='merged', updated=today())
    data['log'].append({'date': today(), 'text': 'The study passed its checks and review and was merged.'})
    before = git(path, 'rev-parse', 'HEAD')
    write(file, data)
    write_page(study, path)
    commit(path, f'{study["title"]}: merged', folder(study))
    run = subprocess.run(['git', '-C', str(main), 'merge', '-q', '--no-ff', '-m', f'Merge the study: {study["title"]}', study['branch']], capture_output=True, text=True)
    if run.returncode:
        git(main, 'merge', '--abort', check=False)
        git(path, 'reset', '-q', '--keep', before)
        raise SystemExit(f'git could not merge into {main}; both are as they were:\n{run.stderr.strip()}')
    git(main, 'worktree', 'remove', str(path))
    git(main, 'merge-base', '--is-ancestor', study['branch'], 'main')  # stops here if a commit would be lost
    git(main, 'branch', '-q', '-D', study['branch'])
    print(f'{study["repo"]}: merged into the local main. Publish with: studies.py publish {study["repo"]}')


def publish(study):
    main = checkout_of(study)
    if study['stage'] == 'merged':
        git(main, 'push', 'origin', 'main')
        if git(main, 'ls-remote', '--heads', 'origin', study['branch']):
            git(main, 'push', 'origin', '--delete', study['branch'])
        print(f'{study["repo"]}: main is pushed. Make the paper citable with: reports.py register {study["repo"]} {study["branch"]}')
    else:
        git(worktree(study), 'push', '-u', 'origin', study['branch'])
        print(f'{study["repo"]}/{study["branch"]}: pushed')
    # The project's site is built from main, so a push to a branch does not rebuild it.
    run = subprocess.run(['gh', 'workflow', 'run', 'pages.yml', '-R', f'Quantum-Research-Center/{study["repo"]}', '--ref', 'main'], capture_output=True, text=True)
    print('its site is being rebuilt' if run.returncode == 0 else f'its site was not rebuilt: {run.stderr.strip()}')


# ---- every branch as a folder of the project -----------------------------------------------------------------

def folders(repo):
    """Show each branch of a project as branches/<branch>/ in its working copy on main, and list it on branches/index.html.

    The folder is a link to the branch's checkout: to its own folder there, else to the whole checkout. A branch without a
    checkout gets one. Git ignores the links, and a real folder on main is left as it is."""
    main = ROOT.parent / repo
    if not main.is_dir():
        return f'{repo}: no checkout beside this repository'
    if git(main, 'branch', '--show-current') != 'main':
        return f'{repo}: not on main; left as it is'
    out, ignore = main / 'branches', main / 'branches/.gitignore'
    if git(main, 'ls-files', 'branches/.gitignore'):
        return f'{repo}: branches/.gitignore is tracked; left as it is'
    git(main, 'worktree', 'prune')
    places = {}
    for block in (git(main, 'worktree', 'list', '--porcelain') or '').split('\n\n'):
        about = dict(line.partition(' ')[::2] for line in block.splitlines())
        if about.get('branch'):
            places[about['branch'].removeprefix('refs/heads/')] = Path(about['worktree'])
    remote = set((git(main, 'for-each-ref', '--format=%(refname:lstrip=3)', 'refs/remotes/origin') or '').split()) - {'HEAD'}
    local = set((git(main, 'for-each-ref', '--format=%(refname:lstrip=2)', 'refs/heads') or '').split())
    names = sorted((remote | local) - {'main'})
    ours = ignore.read_text().splitlines() if ignore.is_file() else []
    for old in out.iterdir() if out.is_dir() else ():
        if old.is_symlink():
            old.unlink()
    linked, kept = {}, []
    for name in names:
        slug = name.replace('/', '-')
        if (out / slug).exists():
            kept.append(name)
            continue
        if name not in places:
            places[name] = home() / repo / slug
            places[name].parent.mkdir(parents=True, exist_ok=True)
            new = [str(places[name]), name] if name in local else ['--track', '-b', name, str(places[name]), f'origin/{name}']
            git(main, 'worktree', 'add', '-q', *new)
        own = places[name] / 'branches' / slug
        out.mkdir(exist_ok=True)
        (out / slug).symlink_to(own if own.is_dir() else places[name], target_is_directory=True)
        linked[name] = slug
    page, rules = out / 'index.html', [line for s in linked.values() for line in (f'/{s}', f'!/{s}/')]  # the link, not a real folder
    if not git(main, 'ls-files', 'branches/index.html') and (not page.exists() or '/index.html' in ours):
        page.unlink(missing_ok=True)
        if names:
            local_page(main, repo, names)
            rules.append('/index.html')
    if rules:
        ignore.write_text('\n'.join(['# Written by scripts/studies.py folders, in the research repository', '/.gitignore', *rules]) + '\n')
    elif ours:
        ignore.unlink()
    said = f'{repo}: ' + (', '.join([*linked, *(f'{k} (its own folder)' for k in kept)]) or 'no other branches')
    script = main / 'build_branches.py'
    if script.is_file():
        if git(main, 'status', '--porcelain', '--', 'build_branches.py'):
            said += '; build_branches.py has uncommitted changes and was not run'
        else:
            run = subprocess.run([sys.executable, '-B', script.name], cwd=main, capture_output=True, text=True)
            if run.returncode:
                said += '; its page was not refreshed: ' + (run.stderr.strip().splitlines() or ['build_branches.py failed'])[-1]
    return said


def local_page(main, repo, names):
    """branches/index.html for a project whose page is otherwise made only when its site is published."""
    spec = importlib.util.spec_from_file_location('active_branches', Path(__file__).resolve().parents[1] / '.github/actions/active-branches/active_branches.py')
    action = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(action)
    found, other = [], ''
    for name in names:
        slug = name.replace('/', '-')
        file = main / 'branches' / slug / 'study.json'
        if file.is_file():
            found.append((slug, json.loads(file.read_text()), {}))
        else:
            other += (f'<section id="{escape(slug)}"><h2><a href="{escape(slug)}/">{escape(name)}</a></h2><p>No study on this branch.</p>'
                      f'<p class="hint"><a href="{ORG}/{repo}/tree/{escape(name)}">Branch on GitHub</a></p></section>')
    action.listing(main, found, f'Quantum-Research-Center/{repo}')
    page = main / 'branches/index.html'
    text = page.read_text(encoding='utf-8')
    if other:
        text = text.replace('<p>No active branches.</p>', '', 1).replace('</main>', other + '</main>', 1)
    page.write_text(text, encoding='utf-8')


def show_folders(repos):
    def one(repo):
        try:
            return folders(repo)
        except (OSError, ValueError, subprocess.CalledProcessError, SystemExit) as error:
            return f'{repo}: the folders were not refreshed: {getattr(error, "stderr", None) or error}'
    with ThreadPoolExecutor(6) as pool:
        print('\n'.join(pool.map(one, dict.fromkeys(repos))))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    sub.add_parser('next')
    direction = sub.add_parser('direct')
    direction.add_argument('repo')
    direction.add_argument('text')
    for name in ('open', 'folders'):
        which = sub.add_parser(name)
        which.add_argument('repo', nargs='?')
        which.add_argument('--all', action='store_true')
    stage = sub.add_parser('stage')
    stage.add_argument('repo')
    stage.add_argument('stage')
    stage.add_argument('text')
    for name in ('page', 'check', 'approve', 'merge', 'publish'):
        sub.add_parser(name).add_argument('repo')
    args = parser.parse_args()
    if args.command == 'list':
        for s in load_studies():
            print(f'{STAGES[s["stage"]]:<10} {s["repo"]:<19} {s["branch"]:<21} {s["title"]}')
    elif args.command == 'next':
        chosen = [s for s in order(load_studies()) if s['stage'] != 'approval']
        if not chosen:
            raise SystemExit('Every study is merged or waits for approval. Add new questions to content/studies.json.')
        print(chosen[0]['repo'])
    elif args.command == 'open':
        if not args.all and not args.repo:
            parser.error('open needs a repository or --all')
        chosen = [s for s in (load_studies() if args.all else [pick(args.repo)]) if s['stage'] != 'merged']
        for s in chosen:
            open_study(s)
        show_folders(s['repo'] for s in chosen)
    elif args.command == 'folders':
        if not args.all and not args.repo:
            parser.error('folders needs a repository or --all')
        repos = [s['repo'] for s in agenda()]
        if args.repo and args.repo not in repos:
            raise SystemExit(f'No study of {args.repo} in content/studies.json')
        show_folders(repos if args.all else [args.repo])
    elif args.command == 'stage':
        set_stage(pick(args.repo), args.stage, args.text)
    elif args.command == 'direct':
        direct(pick(args.repo), args.text)
    elif args.command == 'approve':
        approve(pick(args.repo))
    elif args.command == 'page':
        s = pick(args.repo)
        write_page(s, worktree(s))
    elif args.command == 'check':
        s = pick(args.repo)
        problems = gate(s, worktree(s))
        if problems:
            raise SystemExit('Not ready:\n- ' + '\n- '.join(problems))
        print('Ready to merge.')
    else:
        {'merge': merge, 'publish': publish}[args.command](pick(args.repo))
        if args.command == 'merge':
            show_folders([args.repo])


if __name__ == '__main__':
    main()
