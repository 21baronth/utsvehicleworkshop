"""Run with python tests/stock_export.py <path to original WindowsNoEditor.pak>."""
from pathlib import Path
import sys, tempfile, zipfile, json, re
from unittest.mock import patch

def test_export(stock, folder):
    from studio import Studio, tk, fd, stock_assets, export, read_pak, package, boxes, read_lod, STOCK
    from standalone import read_base_assets, graph_script
    from VehicleEdits import Graph, attach_factory_wheels
    stock_base = read_base_assets(stock, {}, select=lambda k: '/Vehicle_DemoBase.' in k)
    original = package(stock_base, 'Vehicle_DemoBase')[1]
    assert stock.name == STOCK
    root = tk.Tk()
    root.withdraw()
    app = Studio(root, stock_assets(stock), stock.parent)
    assert not app.settings()['active']
    for tab in range(5):
        app.tabs.select(tab)
        root.update()
    obj = folder / 'shell.obj'
    obj.write_text("""v -2 -1 0
v 2 -1 0
v 2 1 0
v 0 0 1
vt 0 0
vt 0 1
vt 1 0
f 1/1 2/2 3/3
f 1/1 2/2 4/3
f 1/1 3/2 4/3
f 3/1 2/2 4/3
""")
    app.mode.current(1)
    with patch.object(fd,'askopenfilename',return_value=str(obj)):
        app.load()
    app.set(app.scale,'105 100 100')
    app.apply()
    app.part.set('Windshield')
    app.select()
    app.mode.current(1)
    glass = folder/'glass.obj'
    glass.write_text("v 1 -2 0\nv 1 2 0\nv -1 2 1\nv -1 -2 1\nf 1 2 3\nf 1 3 4\n")
    with patch.object(fd,'askopenfilename',return_value=str(glass)):
        app.load()
    uid = 'VWSTOCK01'
    for skin in (False, True):
        if skin:
            from PIL import Image
            image = folder / 'skin.png'
            Image.new('RGB',(16,16),'red').save(image)
            app.set_image(str(image))
            app.box_new()
            app.update()
        dest = folder/'result.pak'
        assert export(app.files,app.car.get(),uid,app.groups,app.settings(),dest,stock.parent)==[]
        files = read_pak(dest)
        # An export must already contain all eight redirects. A second pass
        # should recognize them without appending another attachment routine.
        base = package(files, 'Vehicle_DemoBase')[1]
        graph = Graph(base, 'Vehicle_DemoBase', graph_script(base, original, 45083))
        before = bytes(base.exports)
        attach_factory_wheels(graph)
        assert graph.program.vm == 0 and bytes(base.exports) == before
        label = 'SM_Car_'+uid+'_Body'
        mesh = package(files,label)[1]
        assert sum(len(t) for _,t in read_lod(mesh,label)[3])==4
        actual=boxes(mesh)
        generated=app.generated['Body']
        assert len(actual)==len(generated)+len(app.collision)
        assert actual[len(generated):]==app.collision
        for src,dst in zip(generated,actual):
            assert all(abs(x-y)<.001 for a,b in zip(src,dst) for x,y in zip(a,b))
        from mesh import mesh_info
        label = 'SM_Car_'+uid+'_Windshield'
        points,_,uv,_,materials = mesh_info(package(files,label)[1],label)
        assert materials == ['M_Glass_Shattered_04']
        assert len(set(uv)) == 4
        # Height drives U, and the left edge gets the highest V.
        for axis,channel in ((2,0),(1,1)):
            pairs = sorted((p[axis],t[channel]) for p,t in zip(points,uv))
            delta = pairs[-1][1]-pairs[0][1]
            assert (0.40 < delta < 0.41) if channel==0 else (delta == -1)
        assert any('T_'+uid+'Skin.ubulk' in k for k in files)==skin
        assert not any('/Hamster/' in k or '/Wagon/' in k for k in files)
        from vehicle_book import DIRECTORY, native_entries, parse_registration
        path = DIRECTORY+'workshop.'+uid.lower()+'.json'
        record, stem = parse_registration(path, files[path])
        assert record['name']==uid and record['discoverable']
        assert record['spawn']['distance_cm']==950
        assert all(stem+suffix in files for suffix in ('.uasset','.uexp'))
        table = native_entries(record)
        assert {k:v for k,v in files.items() if '/VehicleBook/Registry/' in k}==table
        manifest = next(v for k,v in files.items() if '/VWManifest/' in k and k.endswith('.json'))
        assert json.loads(manifest)['mods']==[]
        print('Verified',dest.stat().st_size,'bytes, texture',skin)
        # The portable target uses the same model and registry, with no shared
        # overrides or Ctrl reservations. Check both skin and no-skin projects.
        app.profile.current(2)
        app.export_target()
        s=app.settings()
        assert s['bookOnly'] and not s['active'] and app.key.instate(['disabled'])
        assert export(app.files,app.car.get(),uid,app.groups,s,dest,stock.parent)==[]
        portable=read_pak(dest)
        assert {k:v for k,v in portable.items() if '/VWManifest/' not in k}=={
            k:v for k,v in files.items() if '/VWManifest/' not in k and
            not any(x in k for x in ('/BP_Hero.', '/Vehicle_DemoBase.', '/_ITEM_Windshield_parent.'))}
        name=next(k for k in portable if '/VWManifest/' in k)
        config=json.loads(portable[name])['settings']
        assert name.endswith('/book.json') and 'key' not in config and config['bookOnly']
        assert 'Vehicle Book' in config['requires']
        app.profile.current(0)
        app.export_target()
        assert not app.key.instate(['disabled'])
    root.destroy()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        dist = Path(__file__).resolve().parents[1]/'dist'
        worker = (dist/'worker.js').read_text(encoding='utf-8')
        bundle = re.search(r'Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-[0-9.]+(?:-preview)?\.zip', worker)
        assert bundle, 'Missing worker bundle'
        with zipfile.ZipFile(dist/bundle.group()) as archive:
            assert archive.testzip() is None
            assert not any(n.endswith('.pak') for n in archive.namelist())
            archive.extractall(folder)
        sys.path.insert(0,tmp)
        test_export(Path(sys.argv[1]).resolve(),folder)
