"""The site bar's links and a page's breadcrumb, for the pages of this repository.

The links come from the site's frame (frame.py), with Research marked as the section every page here belongs to.
The breadcrumb leads from the map: Map › Research › the lists or categories above the page › the page.
"""
from html import escape
import posixpath

from frame import SECTION, shell


def site_navigation(source, cls='site-nav'):
    """The bar's links for a page at `source` (a path inside this repository), with Research marked."""
    root = '../' * (source.count('/') + 1)
    nav = shell()['nav'].replace('{root}', root).replace(f'data-section="{SECTION}"', f'data-section="{SECTION}" aria-current="location"')
    return nav.replace('class="primary-nav editorial-nav"', f'class="primary-nav {escape(cls, quote=True)}"')


def site_crumbs(source, title, middle=()):
    """Map › Research › the steps in `middle` ((path inside this repository, label)) › the page."""
    rel = lambda target: posixpath.relpath(target, posixpath.dirname(source) or '.')
    root = '../' * (source.count('/') + 1)
    items = [(root + 'map/index.html', 'Map')] + ([] if source == 'index.html' else [(rel('index.html'), 'Research')])
    items += [(rel(path), label) for path, label in middle]
    links = ''.join(f'<li><a href="{escape(h, quote=True)}">{escape(label)}</a></li>' for h, label in items)
    return f'<nav class="breadcrumbs site-crumbs" aria-label="Breadcrumb"><ol>{links}<li><span aria-current="page">{escape(title)}</span></li></ol></nav>'
