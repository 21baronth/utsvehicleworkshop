"""Run with python tests/chassis.py <stock PAK> <body OBJ>."""
from pathlib import Path
from unittest.mock import patch
import sys, tempfile, zipfile

def run(stock, obj):
    from studio import Studio, tk, fd, stock_assets
    from fitting import BASES, FRAME_LIMITS
    files = stock_assets(stock)
    root = tk.Tk()
    root.withdraw()
    try:
        app = Studio(root, files, stock.parent)
        with patch.object(fd, 'askopenfilename', return_value=str(obj)):
            app.load()
        assert app.parts['Body']['mode'] == 1
        assert set(app.ranges) == {'Body'}
        assert app.reference_count > 0
        custom = app.scene[app.reference_count:]
        geometry, collision = app.groups, app.generated
        app.preview.set('Custom only')
        app.update()
        assert app.scene == custom
        app.preview.set('Full build')
        app.update()
        assert 'Windshield' in app.ranges and not app.reference_count
        # Full build shows the separate stock cap. The imported shell stays intact.
        count=len(app.ranges['Body'])
        app.fuel_cap.current(1)
        app.update()
        assert len(app.ranges['Body'])==count-68+28
        app.preview.set('Custom only')
        app.update()
        assert app.scene==custom
        assert app.groups == geometry and app.generated == collision
        app.preview.set('Auto')
        app.mode.current(0)
        app.apply()
        assert set(app.ranges) == {'Body'}
        assert len(app.ranges['Body']) == len(custom)
        assert sum(map(len,app.groups['Body'].values())) > len(custom)
        app.mode.current(1)
        app.apply()
        app.preview.set('Chassis only')
        for key in BASES:
            app.base.set(key)
            app.base_read()
            app.apply_frame()
            assert len(app.scene) == app.reference_count > 0 and not app.ranges
            high, width = FRAME_LIMITS[key]
            points = [v[0] for t in files.frames[key] for v in t]
            assert max(p[2] for p in points) <= high + 1e-5
            assert max(abs(p[1]) for p in points) <= width + 1e-5
            assert max(p[0] for p in points)-min(p[0] for p in points) > files.layouts[key]['wheelbase']
            print(key, app.reference_count)
    finally:
        root.destroy()

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(Path(__file__).resolve().parents[1]/'dist/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.24.0.zip') as z:
            z.extractall(tmp)
        sys.path.insert(0,tmp)
        run(*[Path(a).resolve() for a in sys.argv[1:]])
