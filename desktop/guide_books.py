"""Use the web Quick guide's cover and PDF pairs in source and Windows builds."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

SITE = 'https://21baronth.github.io/utsvehicleworkshop/dist/'
COVERS = {
    'product-manual-cover.png': ('Product manual', 'Product-Manual'),
    'sierra-guide-cover.png': ('Sierra guide', 'Guide'),
}


class _BookLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'data-cover' in attrs:
            self.links[attrs['data-cover']] = attrs.get('href', '')


def books(folder):
    """Read the small packaged index, or the original site footer in a checkout."""
    index = folder / 'docs' / 'books.json'
    if index.is_file():
        links = json.loads(index.read_text(encoding='utf-8'))
    else:
        parser = _BookLinks()
        parser.feed((folder / 'index.html').read_text(encoding='utf-8'))
        links = parser.links
    for cover, (title, kind) in COVERS.items():
        path = 'docs/' + cover
        href = links.get(path, '')
        if not re.fullmatch(r'Vehicle-Workshop-' + kind + r'-\d+\.\d+\.\d+\.pdf\?rev=[0-9a-f]+', href):
            raise ValueError('Missing or invalid PDF link for ' + title)
        yield title, path, href


def matches_revision(path, revision):
    # A manual update may reuse the same versioned filename.
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest().startswith(revision)


def book_folder():
    here = Path(__file__).resolve().parent
    return here if (here / 'docs' / 'books.json').is_file() else here.parent / 'dist'
