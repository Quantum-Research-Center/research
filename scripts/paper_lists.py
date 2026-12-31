"""What the research papers' lists are made of: items, month sections, and the places of the quantum map a page concerns.

Paths are inside this repository (papers/x/index.html), as in build.py; the site's own pages, such as the map's, lie
above it (frame.up).
"""
import html
import json
import os
from datetime import date
from functools import lru_cache
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # frame.py sits at the repository's root
import frame  # noqa: E402

# The field of a paper that places.json does not yet place on the map.
PAPER_FIELDS = {'foundations': 'quantum-mechanics', 'computing': 'quantum-computing', 'information': 'quantum-information'}


def esc(value):
    return html.escape(str(value), quote=True)


def relative(target, source):
    return os.path.relpath(target, Path(source).parent).replace(os.sep, '/')


def long_date(value):
    d = date.fromisoformat(value)
    return f'{d.day} {d:%B %Y}'


def month_label(month):
    return f'{date.fromisoformat(month[:7] + "-01"):%B %Y}'


def item(label, title, href, text, day, extra='', attributes=''):
    """One entry of a list: its area and day, its title, a summary, and anything more in `extra`."""
    return (f'<li class="news-item"{attributes}><p class="story-label">{esc(label)}<span> · </span><time datetime="{day}">{long_date(day)}</time></p>'
            f'<h3><a href="{esc(href)}">{esc(title)}</a></h3><p class="story-summary">{esc(text)}</p>{extra}</li>')


def by_month(dated):
    """[(day, item)], newest first, as one section per month."""
    months = {}
    for day, entry in dated:
        months.setdefault(day[:7], []).append(entry)
    return ''.join(f'<section class="news-month" id="month-{month}"><h2 class="news-list-heading">{month_label(month)}</h2>'
                   f'<ol class="news-stream">{"".join(entries)}</ol></section>' for month, entries in months.items())


@lru_cache(maxsize=None)
def _walk(root):
    path = root / 'places.json'
    return json.loads(path.read_text()) if path.is_file() else {}


@lru_cache(maxsize=None)
def _places():
    try:
        return frame.places()
    except OSError:
        return {}


def places_of(root, page):
    """The ids of the places the page concerns (places.json)."""
    return _walk(root).get(page, [])


def field_of(place_ids, fields):
    """The field of the first place a page concerns, else 'other'."""
    for pid in place_ids:
        field = pid if pid in fields else _places().get(pid, {}).get('field')
        if field in fields:
            return field
    return 'other'


def paper_field(root, page, topic):
    """The field of the map a paper is coloured by: its first place's, else its research area's."""
    field = field_of(places_of(root, page), {f['id'] for f in frame.shell()['fields']})
    return field if field != 'other' else PAPER_FIELDS[topic]


def concerns(root, page, source):
    """The places of the quantum map `page` concerns, linked from the page `source`."""
    fields = {f['id']: f for f in frame.shell()['fields']}
    links = ''
    for pid in places_of(root, page):
        place = _places().get(pid) or fields.get(pid)
        if not place:
            continue
        field = fields.get(pid if pid in fields else place.get('field'))
        colour = f'var({field["colour"]})' if field else 'var(--muted)'
        links += (f'<a href="{frame.up(source)}map/places/{pid}.html"><span class="dot" style="background:{colour}"></span>'
                  f'{esc(place["name"])}</a>')
    return f'<p class="project-places"><span class="project-places-head">Concerns</span> {links}</p>' if links else ''
