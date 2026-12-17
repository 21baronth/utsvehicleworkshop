"""Check packaged Quick guide targets without starting Tk or external applications."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from package_release import build
from guide_books import SITE, books
import quick_guide


def check():
    dist = ROOT / 'dist'
    expected = list(books(dist))
    assert [title for title, _, _ in expected] == ['Product manual', 'Sierra guide']
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        with ZipFile(build(folder)) as bundle:
            assert not any(name.endswith('.pdf') for name in bundle.namelist())
            assert json.loads(bundle.read('tune-profiles.json')) == json.loads(
                (dist / 'tune-profiles.json').read_bytes())
            bundle.extractall(folder)
        assert list(books(folder)) == expected
        for _, cover, href in expected:
            assert SITE + href in readme
            assert (folder / cover).read_bytes() == (dist / cover).read_bytes()
            with patch.object(quick_guide, 'book_folder', return_value=folder), \
                    patch.object(os, 'startfile', create=True) as start, \
                    patch('webbrowser.open', return_value=True) as browser:
                quick_guide.open_book(None, href)
                browser.assert_called_once_with(SITE + href, new=2)
                start.assert_not_called()
                # An earlier edition can have the same filename.
                stale = folder / 'docs' / href.split('?')[0]
                stale.write_bytes(b'outdated')
                browser.reset_mock()
                quick_guide.open_book(None, href)
                browser.assert_called_once_with(SITE + href, new=2)
                start.assert_not_called()
        with ZipFile(build(folder, offline=True)) as bundle:
            bundle.extractall(folder)
        with patch.object(quick_guide, 'book_folder', return_value=folder), \
                patch.object(os, 'startfile', create=True) as start, \
                patch('webbrowser.open') as browser:
            for _, _, href in expected:
                quick_guide.open_book(None, href)
                start.assert_called_once_with(folder / 'docs' / href.split('?')[0])
                start.reset_mock()
            browser.assert_not_called()
    print('Windows covers, revisioned links, stale copy fallback, offline PDFs and bundled Tune data passed')


if __name__ == '__main__':
    check()
