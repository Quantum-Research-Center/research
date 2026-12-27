"""The site logo, as the site's frame gives it (frame.py)."""
from frame import shell


def site_logo(cls, href):
    return shell()['logo'].replace('{cls}', cls).replace('{root}index.html', href)
