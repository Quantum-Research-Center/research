"""The projects as their own repositories describe them.

projects.json here decides which projects appear, their order, theme and scope. What a project says about itself it
keeps in project.json at the root of its own repository, on the main branch:

    title, objective, description, question, status    text; an empty text clears the copy here
    places                                             ids of the quantum map

The file is read from a checkout beside this repository, else from GitHub. A field it leaves out, and every field of a
file that is missing, unreachable or invalid, keeps the copy in projects.json, with a warning.
A project marked "self": false here has no such file. QRC_PROJECTS=copy reads no repository at all.
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import frame

ROOT = Path(__file__).resolve().parent
TEXTS = ('title', 'objective', 'description', 'question', 'status')
TIMEOUT = 20


def read(org, repo):
    """The text of a project's own project.json."""
    checkout = ROOT.parent / repo
    if checkout.is_dir():
        return (checkout / 'project.json').read_text()
    url = f'{org.replace("https://github.com/", "https://raw.githubusercontent.com/")}/{repo}/main/project.json'
    request = urllib.request.Request(url, headers={'User-Agent': 'qrc-component-build/1.0'})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:
        return reply.read().decode()


def merge(project, text, known):
    """`project` with the fields of its own file; ValueError if the file does not hold what a card needs."""
    own = json.loads(text)
    if not isinstance(own, dict):
        raise ValueError('not an object')
    unknown = sorted(set(own) - {*TEXTS, 'places'})
    if unknown:
        raise ValueError('unknown fields: ' + ', '.join(unknown))
    for key in TEXTS:
        if key in own and not isinstance(own[key], str):
            raise ValueError(f'{key} is not text')
    places = own.get('places', [])
    if not isinstance(places, list) or not all(isinstance(p, str) for p in places):
        raise ValueError('places is not a list of ids')
    missing = [p for p in places if p not in known]
    if missing:
        raise ValueError('places not on the quantum map: ' + ', '.join(missing))
    merged = {**project, **own}
    if not merged.get('title', '').strip() or project.get('theme') and not merged.get('objective', '').strip():
        raise ValueError('title or objective is empty')
    return merged


def warn(message):
    print(('::warning::' if os.environ.get('GITHUB_ACTIONS') else 'warning: ') + message, file=sys.stderr)


@lru_cache(maxsize=None)
def _load():
    data = json.loads((ROOT / 'projects.json').read_text())
    if os.environ.get('QRC_PROJECTS') == 'copy':
        return data
    known = {f['id'] for f in frame.shell()['fields']} | set(frame.places())

    def describe(project):
        if project.get('self') is False:
            return project
        try:
            return merge(project, read(data['org'], project['repo']), known)
        except (OSError, ValueError) as error:  # URLError is an OSError, a JSON or decoding error a ValueError
            warn(f'{project["repo"]}/project.json: {error}; using the copy in projects.json')
            return project
    with ThreadPoolExecutor(8) as pool:
        return {**data, 'projects': list(pool.map(describe, data['projects']))}


def load_projects():
    """projects.json, each project with what its own repository says about it."""
    return json.loads(json.dumps(_load()))
