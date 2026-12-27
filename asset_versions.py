"""Stamp each script and stylesheet a page links with its content version, so readers never reuse stale files.

A file of this repository is hashed; a shared file of the site (styles.css, navigation.js, assets/...) takes the version
the site's frame publishes for it (frame.py), since the site, not this repository, serves it.
"""
from hashlib import sha256
from pathlib import Path
import re

from frame import MOUNT, ROOT, shell, site_path


def version_assets(source, directory):
    directory = Path(directory)
    versions = shell()['versions']

    def stamp(match):
        attribute, url = match.groups()
        shared = site_path(directory, url)  # where the URL points on the site, whatever this checkout's folder is called
        own = ROOT / shared.removeprefix(MOUNT + '/') if shared and shared.startswith(MOUNT + '/') else None
        if own is not None and own.is_file():
            return f'{attribute}="{url}?v={sha256(own.read_bytes()).hexdigest()[:10]}"'
        return f'{attribute}="{url}?v={versions[shared]}"' if shared in versions else match.group(0)

    return re.sub(r'(href|src)="((?![a-z]+:|//)[^"?#]+\.(?:css|js))(?:\?v=[0-9a-f]+)?"', stamp, source)


def version_pages(directory):
    """Run after generated scripts are written so every digest matches its final bytes."""
    directory = Path(directory)
    for page in directory.glob('*.html'):
        source = page.read_text()
        stamped = version_assets(source, directory)
        if stamped != source:
            page.write_text(stamped)
