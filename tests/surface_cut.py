"""A bent hood, vertical nose, UV seams, hidden skin and individual overrides."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from fitting import cut,face_key
from studio import preview_cut
from copy import deepcopy

a,b,c,d,e,f,g,h=[(x,y,z) for x,z in [(0,10),(30,10),(30,0),(30,-20)] for y in (-10,10)]
def tri(*ps):
    return tuple((p,(0,0,1),(i/3,.75)) for i,p in enumerate(ps))
body={99:[tri(a,c,d),tri(a,d,b),tri(c,e,f),tri(c,f,d),tri(e,g,h),tri(e,h,f)],
      0:[tri((0,-10,6),(30,-10,6),(30,10,6))]}
pivot=[0,0,10]
original=deepcopy(body)
def key(t):return face_key(p for p,_,_ in t)
def run(spec,outline=[]):
    path=[]
    saved=json.loads(json.dumps(spec))
    rest,panel=cut(body,'Hood',outline,pivot,depth=1,surface=saved,path=path)
    scene=preview_cut(body,'Hood',outline,pivot,1,False,surface=saved)
    moving={face_key(points) for color,points in scene if color=='#39f6c4'}
    stationary={key(t) for tris in rest.values() for t in tris}
    assert not moving&stationary and body==original
    assert len(moving)==sum(map(len,panel.values()))
    for t in panel[99]:
        assert all(uv==(i/3,.75) for i,(_,_,uv) in enumerate(t))
    return moving,path

loop=[a,c,e,f,d,b]
top,front,bumper=[set(map(key,body[99][n:n+2])) for n in (0,2,4)]
moving,path=run(dict(loop=loop))
assert path==loop and moving==top|front
moving,_=run(dict(loop=loop[::-1],exclude=[key(body[99][2])],include=[key(body[99][4])]))
assert moving==(top|front|{key(body[99][4])})-{key(body[99][2])}
moving,_=run(dict(include=list(front),exclude=[key(body[99][0])]),[p[:2] for p in (a,c,d,b)])
assert moving==(top|front)-{key(body[99][0])}
assert run(dict(include=list(front)))[0]==front
for bad in (dict(loop=[a,a,c]),dict(loop=[a,c,(1,2,3)]),dict(include=[(a,b,f)])):
    try:run(bad)
    except ValueError:continue
    raise AssertionError(bad)
print('Bent hood, backing skin, UVs, override precedence, stale picks and preview parity passed')
