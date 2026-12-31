#!/usr/bin/env python3
"""Fetch what each selected paper cites, for the research map (research_map.py), into content/citations.json.

    python3 scripts/citations.py            papers and shared works not fetched yet
    python3 scripts/citations.py --retry    also the papers that had no reference list last time

The lists come from Semantic Scholar's public API, which needs no key but refuses frequent requests; the script asks for
many works at once, waits when refused, and saves after every reply, so it can be stopped and run again.

content/citations.json: `works` is a list of [Semantic Scholar id, title, year, authors, arXiv id, DOI] (only the id
until a work is shared), and `papers` and `refs` give, for each paper by arXiv id and each shared work by its number,
the numbers of the works it cites.
"""
import argparse
import collections
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / 'content/citations.json'
API = 'https://api.semanticscholar.org/graph/v1/paper/batch?fields='
SHARED = 3   # a work is on the map when this many selected papers cite it
BATCH = 120


def load():
    return json.loads(FILE.read_text()) if FILE.is_file() else {'works': [], 'papers': {}, 'refs': {}, 'own': {}}


def save(data):
    temporary = FILE.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('],[', '],\n[') + '\n')
    os.replace(temporary, FILE)


def ask(ids, fields):
    body = json.dumps({'ids': ids}).encode()
    for attempt in range(9):
        try:
            request = urllib.request.Request(API + fields, body, {'Content-Type': 'application/json'})
            with urllib.request.urlopen(request, timeout=90) as reply:
                return json.loads(reply.read().decode())
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise
            time.sleep(3 + 3 * attempt)
    raise SystemExit('Semantic Scholar keeps refusing; run this again later. What was fetched is saved.')


def matched(ids, replies, identity):
    """id -> reply. Replies are matched by the identity they carry: the service leaves out works it does not know, so a
    reply's position says nothing.
    What is not matched stays without a list."""
    by = {identity(r): r for r in replies if r}
    return {i: by.get(i) for i in ids}


def arxiv_of(reply):
    return (reply.get('externalIds') or {}).get('ArXiv')


def shared(data):
    """work number -> how many selected papers cite it, for the works on the map."""
    count = collections.Counter(w for refs in data['papers'].values() for w in refs)
    return {w: n for w, n in count.items() if n >= SHARED}


def numbered(data, index, references):
    out = []
    for r in references or []:
        if r.get('paperId'):
            if r['paperId'] not in index:
                index[r['paperId']] = len(data['works'])
                data['works'].append([r['paperId']])
            out.append(index[r['paperId']])
    return sorted(set(out))


def add_paper(data, index, paper, reply):
    data['papers'][paper] = numbered(data, index, (reply or {}).get('references'))
    if reply:
        data['own'][paper] = numbered(data, index, [reply])[0]


def by_line(reply):
    names = [a['name'] for a in reply.get('authors') or []]
    return names[0] + (' et al.' if len(names) > 2 else f' and {names[1]}' if len(names) == 2 else '') if names else ''


def add_work(data, index, w, reply):
    if reply:
        ids = reply.get('externalIds') or {}
        data['works'][w] = [data['works'][w][0], reply['title'], reply.get('year'), by_line(reply),
                            ids.get('ArXiv', ''), ids.get('DOI', '')]
    data['refs'][str(w)] = numbered(data, index, (reply or {}).get('references'))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--retry', action='store_true', help='ask again about papers without a reference list')
    args = parser.parse_args()
    data = load()
    index = {w[0]: n for n, w in enumerate(data['works'])}
    papers = [json.loads(p.read_text()) for p in sorted((ROOT / 'content/papers').glob('*.json')) if p.name != '_collection.json']
    todo = [p['id'] for p in papers if p['status'] == 'approved' and (p['id'] not in data['papers'] or args.retry and not data['papers'][p['id']])]
    for k in range(0, len(todo), BATCH):
        ids = todo[k:k + BATCH]
        for paper, reply in matched(ids, ask(['ARXIV:' + i for i in ids], 'externalIds,references.paperId'), arxiv_of).items():
            add_paper(data, index, paper, reply)
        save(data)
    todo = [w for w in shared(data) if str(w) not in data['refs']]
    for k in range(0, len(todo), BATCH):
        some = todo[k:k + BATCH]
        number = {data['works'][w][0]: w for w in some}
        replies = ask(list(number), 'title,year,authors,externalIds,references.paperId')
        for key, reply in matched(list(number), replies, lambda r: r['paperId']).items():
            add_work(data, index, number[key], reply)
        save(data)
        print(f'{k + len(some)} of {len(todo)} shared works', flush=True)
    none = [i for i, refs in data['papers'].items() if not refs]
    print(f'{len(data["papers"])} papers, {len(none)} without a reference list; {len(shared(data))} works cited by {SHARED} or more.')
    if none:
        print('Without a list:', ' '.join(none))


if __name__ == '__main__':
    sys.exit(main())
