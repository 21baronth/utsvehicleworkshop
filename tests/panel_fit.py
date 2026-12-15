"""Run with python tests/fitting.py <original WindowsNoEditor.pak>."""
from pathlib import Path
from unittest.mock import patch
import sys, tempfile, zipfile, os

def run(stock, folder):
    from studio import (tk,ttk,Studio,fd,stock_assets,PARTS,choices,mesh_label,package,
                        render,export,read_pak,mesh_info,BAY,sockets,property_list,unpack)
    from fitting import cut
    from archive_import import scan
    files=stock_assets(stock)
    assert len(files.layouts)==7
    count=0
    for part in PARTS[1:-1]:
        for key in choices(part)[1:]:
            label=mesh_label('Hamster',part)
            p=package(files,label)[1]
            render(p,label,files.panel(key,part))
            count+=1
    print('Stock panel conversions',count)
    def vertex(x,z):return ((x,-90,z),(0,-1,0),(x/10,z/10))
    tri=(vertex(0,0),vertex(10,0),vertex(0,10))
    pivot=[2,-90,2]
    outside,panel=cut({99:[tri]},'DoorFrontLeft',[[2,2],[4,2],[4,4],[2,4]],pivot)
    def area(t):
        (a,b,c)=[v[0] for v in t]
        return abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))/2
    assert abs(sum(map(area,panel[99]))-4)<1e-6
    assert abs(sum(map(area,outside[99]))-46)<1e-6
    for t in panel[99]:
        for (x,y,z),_,(u,v) in t:
            assert abs(u*10-x-2)<1e-6 and abs(v*10-z-2)<1e-6
    path=folder/'bundle.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('parts/Body.obj','v -1 -1 0\nv 1 -1 0\nv 1 -1 1\nv 0 1 0\nf 1 2 3\nf 1 4 3\n')
        z.writestr('../escape.obj','skip')
        z.writestr('notes.txt','skip')
        z.writestr('sample/door_fl.OBJ','v -1 -1 0\nv 1 -1 0\nv 1 1 1\nf 1 2 3\n')
    assert [r['hint'] for r in scan(path)]==['Body','DoorFrontLeft']
    root=tk.Tk();root.withdraw()
    app=Studio(root,files,stock.parent)
    def hidden(parent):
        t=original(parent);t.withdraw();return t
    original=tk.Toplevel
    with patch.object(tk,'Toplevel',hidden),patch.dict(os.environ,{'LOCALAPPDATA':str(folder)}):
        app.load_zip(path)
        dialog=root.winfo_children()[-1]
        next(w for w in dialog.winfo_children() if isinstance(w,ttk.Button)).invoke()
    assert set(app.parts)=={'Body','DoorFrontLeft'}
    path.unlink()
    app.base.set('Cobra');app.base_read();app.apply_frame()
    app.bay.set('Farmer');app.apply_bay()
    app.socket.set('socAccum');app.socket_read();app.set(app.rot,'5 20 30');app.socket_apply()
    app.panel.set('Hood');app.read_panel();app.source.set('Badger');app.apply_panel()
    proj=folder/'test.utsvehicle'
    with patch.object(fd,'asksaveasfilename',return_value=str(proj)):app.save_project()
    app.cache.clear()
    with patch.object(fd,'askopenfilename',return_value=str(proj)):app.open_project()
    assert app.frame=='Cobra' and app.bay_name=='Farmer' and app.fit['Hood']['source']=='Badger'
    dest=folder/'test.pak'
    export(files,'Hamster','VWFIT040',app.groups,app.settings(),dest,stock.parent)
    f=read_pak(dest)
    p=package(f,'SM_Car_VWFIT040_Body')[1]
    locs={}
    for name,_,d in sockets(p):
        if name in BAY:
            assert tuple(app.rotations[name])==unpack('fff',d,property_list(p,d)[0]['RelativeRotation'].value)
        if name.startswith('Wheel'):locs[name]=unpack('fff',d,property_list(p,d)[0]['RelativeLocation'].value)
    assert abs(locs['WheelFL'][0]-locs['WheelRL'][0]-files.layouts['Cobra']['wheelbase'])<.01
    assert not any('Farmer' in k or 'Badger' in k for k in f)
    root.destroy()
    print('ZIP, project reload, cut UVs, bay rotation and wheelbase passed')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(Path(__file__).resolve().parents[1]/'dist/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.20.0.zip') as z:z.extractall(tmp)
        sys.path.insert(0,tmp)
        run(Path(sys.argv[1]).resolve(),Path(tmp))
