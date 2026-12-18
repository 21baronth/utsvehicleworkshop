"""Exercise socket guides on a withdrawn editor. Pass the stock PAK and optionally a project."""
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import ANCHOR, Studio, fd, socket_preview, stock_assets, tk

def check(app):
    app.preview.set('Full build')
    app.tabs.select(1)
    app.root.update()
    app.update()
    original=deepcopy(app.settings())
    assert not set(app.files.guide_assets).intersection(app.files)
    assert not set(app.files.guide_assets).intersection(app.files.library)
    def select(name):
        app.socket.set(name)
        app.socket_read()
    count=0
    for name,*_ in app.socket_steps:
        select(name)
        item=app.current_item
        if name=='socBedbox' and 'Bedbox' not in app.groups:
            assert item is None
            continue
        assert item and item['faces'] and len(item['faces'])<=420,name
        assert all(i<len(item['points']) for f in item['faces'] for i in f)
        assert item is socket_preview.model(app.files,app.groups,app.orig,ANCHOR,original,name)
        count+=1
    select('socDriver')
    assert app.cabin_view and app.c.find_withtag('socketItem')
    app.item_toggle.invoke()
    assert not app.c.find_withtag('socketItem') and app.frame_item.instate(['disabled'])
    app.item_toggle.invoke()
    assert app.c.find_withtag('socketItem')
    select('socCassette')
    app.frame_item.invoke()
    assert not app.cabin_view and app.zoom>10
    assert app.socket_center==tuple(app.positions['socCassette'])
    select('socEngine')
    assert app.zoom<=6 and app.current_item['label'].startswith('VRUM')
    app.preview_engine.set('SATAMA')
    app.draw()
    assert app.current_item['label'].startswith('SATAMA')
    select('socRadiator')
    item=app.current_item
    before=app.rotations['socRadiator']
    app.rotations['socRadiator']=[0,before[1]+90,0]
    app.draw()
    assert app.current_item['points']!=item['points']
    app.rotations['socRadiator']=before
    select('socHolder')
    # Custom holder layouts disable the stock holder guide. Verify it stays
    # hidden and exercise the same drag path with a visible mount instead.
    mount='socHolder'
    if mount in app.off_mounts:
        assert app.current_item is None and not app.c.find_withtag('socketItem')
        mount='socRadiator'
        select(mount)
    old=app.positions[mount]
    shifted=old.copy()
    shifted[0]+=4
    model=app.current_item
    first=app.c.coords(app.c.find_withtag('socketItem')[0])
    app.positions[mount]=shifted
    app.draw(True)
    assert app.current_item is model
    assert first!=app.c.coords(app.c.find_withtag('socketItem')[0])
    app.positions[mount]=old
    app.tabs.select(0)
    app.root.update()
    assert not app.c.find_withtag('socketItem')
    assert app.settings()==original
    print(count,'socket guides passed, including cabin, visibility, framing, rotation, drag and settings isolation')

if __name__=='__main__':
    root=tk.Tk()
    root.withdraw()
    try:
        stock=Path(sys.argv[1])
        with patch.object(Studio,'guard',lambda self,fn:fn()):
            app=Studio(root,stock_assets(stock),stock.parent)
            if len(sys.argv)>2:
                with patch.object(fd,'askopenfilename',return_value=sys.argv[2]):
                    app.open_project()
            with patch.object(app.c,'winfo_width',return_value=800),patch.object(app.c,'winfo_height',return_value=580):
                check(app)
    finally:
        root.destroy()
