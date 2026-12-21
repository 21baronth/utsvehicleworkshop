"""Run with Python, optionally passing the path to the original WindowsNoEditor PAK."""
from pathlib import Path
from math import dist,isclose
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from panel_builder import geometry,sheets,collisions,decorate,OWNERS,add,sub,cross,ZERO
from panel_editor import Editor,blank,openings,pick,pick_loop
from studio import ANCHOR,stock_assets,package,compile_car,body_triangles,mesh_label,boxes,rotated
from motion import swings,angle

def area(tri):
    a,b,c=tri
    return .5*dist(ZERO,cross(sub(b,a),sub(c,a)))

def check():
    quad=[(0,0,0),(20,0,0),(20,20,0),(0,20,0)]
    tri=quad[:3]
    base=dict(blank(1),points=quad)
    body={2:geometry(base,{})}
    concave=dict(base,points=[*tri,(10,10,0),quad[-1]])
    assert isclose(sum(map(area,sheets(concave,{}))),300)
    thick=sheets(dict(concave,thickness=.5),{})
    assert not openings(thick)
    for mode in ('Box','Extrude'):
        p=dict(base,mode=mode,points=quad[::2] if mode=='Box' else quad)
        assert not openings(sheets(p,{}))
        assert len(openings(sheets(dict(p,cap=False),{})))==1
    try:sheets(dict(base,points=quad[::2]+quad[1::2]),{})
    except ValueError:pass
    else:raise AssertionError('Accepted a crossed outline')
    # A raised patch in the middle should move only samples within reach.
    raised={2:geometry(dict(base,points=[(x,y,4) for x,y,z in quad]),{})}
    f=dict(base,mode='Follow surface')
    assert (10,10,4) in [p for t in sheets(f,raised) for p in t]
    assert all(p[2]==0 for t in sheets(dict(f,reach=2),raised) for p in t)
    uv=geometry(dict(base,material='Project texture',tile=20,u=.125,v=.25),{})
    assert len(uv)==4 and uv[0][0][2]==(.125,1.25)
    assert uv[0][0][0]==uv[1][-1][0] and add(uv[0][0][1],uv[1][-1][1])==ZERO
    axes=[(1,0,0),(0,1,0),(0,0,1)]
    ts=[tuple(v[0] for v in t) for t in body[2]]
    assert pick(ts,axes,(.1,.1),3,'Vertex')==(0,0,0)
    assert pick(ts,axes,(10,-.15),3,'Edge')==(10,0,0)
    assert pick(ts,axes,(10,3),3,'Surface')==(10,3,0)
    loops=openings(ts)
    assert len(loops)==1 and pick_loop(loops,axes,(6,1),2)==0
    assert not collisions({'Body':body},dict(builtPanels=[base]))
    original={'Body':body,'DoorTrunk':body}
    s=dict(sockets={'socTrunkDoor':[30,20,15]},collisionParts={'Body':{},'DoorTrunk':{}})
    editor=Editor(None,original,original,s,ANCHOR,False)
    assert editor.action(dict(op='find'))['opening']
    assert editor.action(dict(op='pick',axes=axes,xy=[10,0],scale=3))['loop']==0
    editor.action(dict(op='fill'))
    editor.action(dict(op='set',values=dict(owner='DoorTrunk',collision=True)))
    saved=editor.action(dict(op='apply'))
    assert saved['review']==['DoorTrunk']
    s['builtPanels']=json.loads(json.dumps(saved['saved']))
    result=decorate(original,s,strict=True)
    assert 96 in result['DoorTrunk'] and 96 not in original['DoorTrunk']
    assert set(collisions(original,s))=={'DoorTrunk'}
    s['sockets']['socTrunkDoor'][0]+=1
    moved=Editor(None,original,original,s,ANCHOR,False)
    assert all(a[0]==b[0]+1 for a,b in zip(moved.items[0]['points'],editor.items[0]['points']))
    assert not moved.action(dict(op='apply'))['review']
    mirrored=moved.action(dict(op='mirror'))['panel']
    assert all(y<.01 for x,y,z in mirrored['points'])
    assert not decorate(original,dict(s,disabledPanels=['DoorTrunk']))['DoorTrunk'].get(96)
    moved.action(dict(op='undo'))
    moved.action(dict(op='set',values=dict(visible=False)))
    hidden=moved.action(dict(op='apply'))['saved']
    assert not collisions(original,dict(s,builtPanels=hidden))
    print('Panel geometry, UVs, snapping, openings, attachments and edit transactions passed.')

def cooked(pak):
    files=stock_assets(pak)
    uid='VWPANEL01'
    groups={}
    for k in OWNERS:
        name=mesh_label('Hamster','DoorTrunk' if k=='Bedbox' else k)
        groups[k]=body_triangles(package(files,name)[1],name)
    pts=[(-10.,-15.,2.),(13.,-15.,2.),(12.,17.,6.),(-10.,17.,6.)]
    cfg=dict(sockets={'socBedbox':[-72.,0.,124.]})
    panels=[dict(blank(i+1),owner=k,points=pts,material='Metal',collision=True) for i,k in enumerate(groups)]
    s=dict(cfg,builtPanels=panels)
    base=compile_car(files,'Hamster',uid,groups,cfg)
    out=compile_car(files,'Hamster',uid,groups,s)
    extra=collisions(groups,s)
    for k in groups:
        name='SM_Car_'+uid+'_'+k
        old=package(base,name)[1]
        new=package(out,name)[1]
        size=lambda p:sum(map(len,body_triangles(p,name).values()))
        assert size(new)==size(old)+4,k
        assert len(boxes(new))==len(boxes(old))+len(extra[k]),k
        vertices=[v[0] for ts in body_triangles(new,name).values() for tri in ts for v in tri]
        assert all(min(dist(p,q) for q in vertices)<.001 for p in pts),k
        if k!='Body':
            assert dist(pts[0],rotated(pts[0],angle(k,100,swings(s,groups))))>1
    print('PAK mesh and collision checks passed on',len(groups),'attachment targets.')

if __name__=='__main__':
    check()
    if len(sys.argv)>1:cooked(Path(sys.argv[1]))
