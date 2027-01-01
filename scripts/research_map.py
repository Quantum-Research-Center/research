"""The research map: every selected paper as a dot at the rim, the works they share as dots further in, by year.

Radius is time, from 1935 at the centre to the newest paper at the rim; angle is the field of the quantum map, and a
shared work sits in the direction of the papers that cite it, so what many fields rest on ends up in the middle. The
orange ring outside the rim marks the papers whose entry states an open question, and a blinking circle the papers added
in the latest update. research-map.js draws it and shows
an overview, or the selected dot, beside it. The citations are in content/citations.json (citations.py).
"""
import collections
import json
import math
import re

import citations
import frame
from tex import plain  # noqa: E402
from paper_lists import PAPER_FIELDS, field_of, places_of, relative

SOURCE = 'papers/index.html'   # the page the map opens
DATA = 'papers/map.json'
MAIN = 3          # works a dot is said to rest on most
SPACE = 0.0125    # least distance between two dots, where the rim is at 1
# Year -> radius. The recent decades hold most works, so they get most of the room.
SCALE = [(1930, .03), (1960, .10), (1980, .19), (1990, .27), (2000, .44), (2010, .58), (2020, .73), (2026, .84), (2027, .85)]
RIM = (.88, 1.0)  # the selected papers, from the first to the last submitted
# Semantic Scholar confuses some works with a reprint, a review or another paper of the same name: its title -> ours.
CORRECT = {
    'The Einstein-Podolsky-Rosen paradox': ('On the Einstein Podolsky Rosen paradox', 1964, 'J. S. Bell'),
    'Quantum Computation and Quantum Information': ('Quantum Computation and Quantum Information', 2000, 'M. A. Nielsen and I. L. Chuang'),
    'A Theory of the Quantum Error-Correcting Codes': ('Theory of quantum error-correcting codes', 1997, 'E. Knill and R. Laflamme'),
    'Probability Inequalities for Sums of Bounded Random Variables': ('Probability inequalities for sums of bounded random variables', 1963, 'W. Hoeffding'),
}
# Books, reviews and software: many papers use them, none is built on them, so no lineage runs through them.
TOOL = re.compile(r'''\b(?:review|colloquium|textbook|handbook|lectures?|introduction to|matrix analysis|elements of information theory|convex optimization
    |stim|qiskit|lean 4|mathlib|python|toolbox|theorem prover|theory of quantum information|principles of quantum)\b
    |^(?:quantum\ computation\ and\ quantum\ information|quantum\ entanglement|quantum\ information\ theory|bell\ nonlocality)\W*$'''.replace('\n', '').replace('    ', ''), re.I)
AGE = 12          # years after which a forerunner counts half: the closest step back comes before the distant classic
OPEN = re.compile(r'(?<!was )(?<!were )(?<!been )(?<!was left )(?<!were left )\bopen\b(?! (?:system|source|quantum|access|boundar|destination|string|set\b|dynamic|chain|neighbo|circuit|question by|by ))', re.I)


def radius(year):
    year = max(SCALE[0][0], min(SCALE[-1][0], year))
    for (a, r), (b, s) in zip(SCALE, SCALE[1:]):
        if year <= b:
            return r + (s - r) * (year - a) / (b - a)


PARTICLES = {'van', 'von', 'de', 'den', 'der', 'del', 'di', 'da', 'dos', 'du', 'la', 'le', 'ter', 'ten'}


def short(who, year):
    """The name of a work on the map: 'Bell 1964', 'Knill & Laflamme 1997', 'Clauser et al. 1969'; none without its authors."""
    if not who.strip():
        return ''
    def surname(name):
        words = name.split()
        first = len(words) - 1
        while first > 1 and words[first - 1].lower() in PARTICLES:
            first -= 1
        return ' '.join(words[first:])
    if who.endswith(' et al.'):
        return f'{surname(who.removesuffix(" et al."))} et al. {year}'
    return ' & '.join(surname(n) for n in who.split(' and ')) + f' {year}'


def sentences(text):
    """The sentences of an entry's text, never cut inside a formula."""
    hold = []
    text = re.sub(r'\\\(.*?\\\)|\\\[.*?\\\]', lambda m: hold.append(m[0]) or f'\x01{len(hold) - 1}\x02', text, flags=re.S)
    return [re.sub('\x01(\\d+)\x02', lambda m: hold[int(m[1])], s) for s in re.split(r'(?<=[.?!])\s+(?=[A-Z\x01])', text)]


def open_questions(paper):
    """What the entry itself says is open: from its limitations, then from the end of its description."""
    found = [s for s in sentences(paper['limitations']) + sentences(paper['description'][-1]) if OPEN.search(s)]
    return list(dict.fromkeys(found))[:3]


def spread(nodes):
    """Give each dot the free spot nearest to where it belongs; the works cited most are placed first."""
    grid = collections.defaultdict(list)

    def free(x, y):
        a, b = int(x // SPACE), int(y // SPACE)
        return all((x - u) ** 2 + (y - v) ** 2 >= SPACE ** 2 for i in (-1, 0, 1) for j in (-1, 0, 1) for u, v in grid[a + i, b + j])

    for n in sorted(nodes, key=lambda n: (-n['n'], n['id'])):
        for step in range(4000):
            ring = (step + 1) // 2 * (1 if step % 2 else -1)       # 0, 1, -1, 2, -2 ... along the circle
            turn, level = ring % 60 if ring >= 0 else -(-ring % 60), abs(ring) // 60
            r = n['r'] + level * SPACE * (-1) ** level * .5
            t = n['t'] + turn * SPACE * .5 / max(r, SPACE)
            x, y = r * math.sin(t), -r * math.cos(t)
            if free(x, y):
                break
        grid[int(x // SPACE), int(y // SPACE)].append((x, y))
        n['x'], n['y'] = round(x, 4), round(y, 4)


def graph(root, papers, paper_path):
    """{fields, nodes, links}: the dots with their positions, and [newer, older, main?] by position in `nodes`."""
    data = citations.load()
    fields = frame.shell()['fields']
    order = [f['id'] for f in fields]
    known = [f for f in order]
    where = {}
    for p in papers:
        ids = places_of(root, paper_path(p))
        field = field_of(ids, set(known)) if ids else PAPER_FIELDS[p['topic']]
        where[p['id']] = (order.index(field) if field in order else order.index(PAPER_FIELDS[p['topic']]), ids[0] if ids else '')
    # The rim: papers in the order of field, then place, then day, so that neighbours are about the same thing.
    rim = sorted(papers, key=lambda p: (*where[p['id']], p['submitted'], p['id']))
    days = sorted({p['submitted'] for p in papers if p['submitted'] >= '2026-10'})
    # Every field gets room for its name; the rest of the circle is shared out by the number of papers.
    gap, least = .06, .42
    size = collections.Counter(where[p['id']][0] for p in rim)
    room = 2 * math.pi - (gap + least) * len(size)
    width = {f: least + room * n / len(rim) for f, n in size.items()}
    nodes, sectors, angle, last = [], [], 0, None
    for p in rim:
        field = where[p['id']][0]
        if field != last:
            angle += gap
            sectors.append([field, angle, angle])
            last = field
        turn = width[field] / size[field]
        late = days.index(p['submitted']) / max(1, len(days) - 1) if p['submitted'] in days else 0
        nodes.append(dict(id=p['id'], k='p', t=angle + turn / 2, r=RIM[0] + (RIM[1] - RIM[0]) * late, f=field, n=0, paper=p))
        angle += turn
        sectors[-1][2] = angle
    at = {n['id']: i for i, n in enumerate(nodes)}
    owner = {w: at[i] for i, w in data['own'].items() if i in at}   # a cited work that is one of our papers
    citers = collections.defaultdict(set)
    for i, refs in data['papers'].items():
        for w in refs:
            if i in at and owner.get(w) != at[i]:
                citers[w].add(at[i])
    number = dict(owner)
    for w in sorted(w for w, by in citers.items() if len(by) >= citations.SHARED and w not in owner):
        record = data['works'][w]
        if len(record) < 3 or not record[1]:
            continue   # not fetched yet
        by = [nodes[c] for c in citers[w]]
        x, y = sum(math.sin(c['t']) for c in by), sum(math.cos(c['t']) for c in by)
        title, year, who = CORRECT.get(record[1], record[1:4])
        if not year:
            continue
        number[w] = len(nodes)
        count = collections.Counter(c['f'] for c in by)
        nodes.append(dict(id='w%d' % w, k='w', t=math.atan2(x, y), r=radius(year), year=year, title=title, who=who, arxiv=record[4],
                          doi=record[5], fields=len(count), f=count.most_common(1)[0][0] if count.most_common(1)[0][1] * 3 >= len(by) * 2 else -1))
    for w, i in number.items():
        nodes[i]['n'] = len(citers.get(w, ()))
    spread(nodes)
    # Links. A dot's main works are the ones cited by the papers most like it: shared citers, measured against how
    # often each is cited anyway, so that a textbook cited by everyone does not crowd out the closest forerunner.
    cited = {i: citers.get(w, set()) | ({i} if nodes[i]['k'] == 'p' else set()) for w, i in number.items()}
    when = lambda i: nodes[i]['paper']['submitted'] if nodes[i]['k'] == 'p' else str(nodes[i]['year'])
    links = []

    def link(i, refs):
        older = sorted({number[w] for w in refs if w in number and number[w] != i and when(number[w])[:4] <= when(i)[:4]
                        and not (nodes[number[w]]['k'] == 'p' and when(number[w]) > when(i))})
        own = cited.get(i, set())
        if nodes[i]['k'] == 'p':   # a paper's neighbours: the papers that share its references
            near = collections.Counter(c for j in older for c in cited[j] if c != i)
            score = lambda j: sum(near[c] for c in cited[j] if c != i) / (4 + len(cited[j])) ** 1.2
        else:
            score = lambda j: len(own & cited[j]) / math.sqrt(4 + len(cited[j]))
        year = lambda j: int(when(j)[:4])
        rank = {j: score(j) / (1 + (year(i) - year(j)) / AGE) for j in older if not (nodes[j]['k'] == 'w' and TOOL.search(nodes[j]['title']))}
        main = set(sorted(rank, key=lambda j: (-rank[j], j))[:MAIN])
        links.extend([i, j, int(j in main)] for j in older)

    for i, refs in data['papers'].items():
        if i in at:
            link(at[i], refs)
    for w, i in sorted(number.items()):
        if nodes[i]['k'] == 'w':
            link(i, data['refs'].get(str(w), []))
    latest = max(p['approved_on'] for p in papers)     # the day of the last update that added papers
    out = []
    for n in nodes:
        if n['k'] == 'p':
            p = n['paper']
            out.append(dict(k='p', id=n['id'], x=n['x'], y=n['y'], f=n['f'], n=n['n'], t=p['title'], w=p['authors'], d=p['submitted'], q=p['problem'],
                            a=p['result'], o=open_questions(p), h=relative(paper_path(p), SOURCE), **({'u': plain(p['title'])} if '\\(' in p['title'] else {}), z=int(not data['papers'].get(n['id'])),
                            new=int(p['approved_on'] == latest)))
        else:
            url = 'https://arxiv.org/abs/' + n['arxiv'] if n['arxiv'] else 'https://doi.org/' + n['doi'] if n['doi'] else ''
            out.append(dict(k='w', id=n['id'], x=n['x'], y=n['y'], f=n['f'], n=n['n'], t=n['title'], w=n['who'], d=str(n['year']), h=url, s=n['fields'], l=short(n['who'], n['year'])))
    return dict(fields=[[f['name'], f['colour']] for f in fields], sectors=[[f, round(a, 4), round(b, 4)] for f, a, b in sectors],
                rings=[[y, round(radius(y), 4)] for y in (1960, 1980, 2000, 2010, 2020)], rim=RIM, nodes=out, links=links, updated=latest)


FIGURE = ('<div class="rmap"><div class="rmap-tools"><label for="rmap-find">Find on the map</label><input id="rmap-find" type="search" autocomplete="off" placeholder="Title, author or arXiv number">'
          '<button type="button" id="rmap-in" aria-label="Zoom in">+</button><button type="button" id="rmap-out" aria-label="Zoom out">−</button><button type="button" id="rmap-all">Whole map</button></div>'
          '<ul id="rmap-hits" hidden></ul><div class="rmap-view"><svg id="rmap" role="img" aria-label="Papers at the rim, the works they rest on further in, by year"></svg>'
          '<p class="rmap-key"><span><i class="k-paper"></i>Paper analysed on this website, coloured by field</span><span><i class="k-work"></i>Earlier work they cite, drawn pale; larger when more of our papers cite it</span>'
          '<span><i class="k-open"></i>States an open question</span><span><i class="k-new"></i>Added in the latest update</span>'
          '<span>Distance from the centre is time: within the tinted band, newer papers sit nearer the edge</span></p><p class="rmap-key rmap-fields"></p></div><section id="rmap-panel" aria-label="Overview, or the selected dot" aria-live="polite" tabindex="0"></section></div>')


def render(root, papers, paper_path):
    """(the figure and its note, the data it reads), for the top of the Research papers page."""
    g = graph(root, papers, paper_path)
    body = (FIGURE + '<p class="rmap-note">The papers are from arXiv; their reference lists come from Semantic Scholar and have gaps. The lines followed from a dot are its '
            'closest forerunners, chosen by which works are cited together. That is a guide to the lineage and not a claim by the authors.</p>'
            f'<script defer src="{relative("research-map.js", SOURCE)}" data-map="map.json"></script>')
    return body, json.dumps(g, ensure_ascii=False, separators=(',', ':')) + '\n'
