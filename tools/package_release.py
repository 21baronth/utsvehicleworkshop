"""Build the Windows / Pyodide bundle referenced by the local editor."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop'))
from guide_books import books, matches_revision


def build(output_dir=None, *, offline=False):
    desktop = ROOT / 'desktop'
    dist = ROOT / 'dist'
    worker = (dist / 'worker.js').read_text(encoding='utf-8')
    match = re.search(r'Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-[0-9.]+(?:-preview)?\.zip', worker)
    if not match:
        raise ValueError('Expected the worker to reference a versioned ZIP')
    if match.group() not in (dist / 'index.html').read_text(encoding='utf-8'):
        raise ValueError('The Windows download and web worker must use the same bundle')
    destination = (output_dir or dist) / match.group()
    if offline:
        # Keep the large PDFs out of the shared web worker download.
        destination = destination.with_name(destination.stem + '-offline.zip')
    destination.parent.mkdir(parents=True, exist_ok=True)
    sources = [desktop / 'Launch.cmd', desktop / 'README.txt', *desktop.glob('*.py'), *desktop.glob('cw/*.py')]
    links = {cover: href for _, cover, href in books(dist)}
    with TemporaryDirectory(dir=destination.parent) as work:
        archive = Path(work) / destination.name
        with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
            for path in sorted(sources):
                if path.suffix == '.py':
                    compile(path.read_bytes(), str(path), 'exec')
                bundle.write(path, path.relative_to(desktop).as_posix())
            bundle.write(dist / 'tune-profiles.json', 'tune-profiles.json')
            bundle.writestr('docs/books.json', json.dumps(links, indent=2))
            for cover, href in links.items():
                bundle.write(dist / cover, cover)
                if offline:
                    filename, revision = href.split('?rev=')
                    pdf = dist / filename
                    if not matches_revision(pdf, revision):
                        raise ValueError('PDF differs from the published revision: ' + filename)
                    bundle.write(pdf, 'docs/' + filename)
        with ZipFile(archive) as bundle:
            required = {'studio.py', 'placement.py', 'bay_ui.py', 'cw/__init__.py',
                        'vehicle_book.py', 'native_table.py',
                        'quick_guide.py', 'guide_books.py', 'docs/books.json', 'tune_profiles.py', 'tune-profiles.json', *links}
            if bundle.testzip() or not required <= set(bundle.namelist()):
                raise ValueError('Incomplete Windows archive')
        archive.replace(destination)
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--offline', action='store_true', help='Build a separate Windows ZIP with both PDFs')
    args = parser.parse_args()
    print(build(args.output_dir, offline=args.offline))
