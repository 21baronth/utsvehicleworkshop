"""Source object routing tests. Optional Camaro path exercises the shared editor pipeline."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from object_manager import Catalog
from assembly import panel_side,hinge
from formats import model

with TemporaryDirectory() as folder:
    path=Path(folder)/'body.obj'
    path.write_text("""o panel
v 0 0 0
v 0 1 0
v 1 0 0
v 1 1 0
v 1 1 1
v 0 1 0
v 1 0 0
vt 0 0
vt 1 0
vt 0 1
usemtl paint
f 1/1 2/2 3/3
usemtl window
f 6 7 4
f 1 4 5
o panel
f 1 2 3
""")
    source=Catalog(path)
    view=source.view(dict(axis=0))
    assert source.ids==['0','0','2','3']
    assert len(view['objects'])==2
    draft=view['draft']
    assert source.routed(draft)==model(path,'assembly')
    draft.update(roles={'0':'DoorFrontLeft','2':'Exclude','3':'Trim'},locks=['0'])
    a,b,c,d=source.routed(draft)
    assert panel_side(a[0][0],a[1],0,0)=='DoorFrontLeft'
    assert a[2]==source.rows[0][2] and b[0][1]=='glass'
    assert c[0][0]=='Exclude' and d[0][0]=='Body'
    path.write_text(path.read_text()+'# changed')
    try:Catalog(path).routed(draft)
    except ValueError:pass
    else:raise AssertionError('Expected changed-file rejection')
    assert hinge('DoorTrunk',[(-200,-100),(-40,40),(50,100)],[(-200,0,50),(-100,0,100)])==[-100,0,100]
print('Object boundaries, explicit side, materials, UVs, exclusion, source identity and roof hinge passed')

if len(sys.argv)>1:
    path=Path(sys.argv[1])
    c=Catalog(path)
    view=c.view(dict(axis=0))
    assert len(view['objects'])==12 and len(view['pieces'])==63
    assert c.routed(view['draft'])==model(path,'assembly')
    print('Camaro source identity and 63 connected pieces passed')
