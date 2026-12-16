"""Build the Windows / Pyodide bundle referenced by the local editor."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import re

ROOT = Path(__file__).resolve().parents[1]


def build():
    desktop = ROOT / 'desktop'
    dist = ROOT / 'dist'
    worker = (dist / 'worker.js').read_text(encoding='utf-8')
    match = re.search(r'Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-[0-9.]+(?:-preview)?\.zip', worker)
    if not match:
        raise ValueError('Expected the worker to reference a versioned ZIP')
    destination = dist / match.group()
    if destination.name not in (dist / 'index.html').read_text(encoding='utf-8'):
        raise ValueError('The Windows download and web worker must use the same bundle')
    sources = [desktop / 'Launch.cmd', desktop / 'README.txt', *desktop.glob('*.py'), *desktop.glob('cw/*.py')]
    with TemporaryDirectory(dir=dist) as work:
        archive = Path(work) / destination.name
        with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
            for path in sorted(sources):
                if path.suffix == '.py':
                    compile(path.read_bytes(), str(path), 'exec')
                bundle.write(path, path.relative_to(desktop).as_posix())
        with ZipFile(archive) as bundle:
            if bundle.testzip() or not {'studio.py', 'placement.py', 'bay_ui.py', 'cw/__init__.py'} <= set(bundle.namelist()):
                raise ValueError('Incomplete Windows archive')
        archive.replace(destination)
    return destination


if __name__ == '__main__':
    print(build())
