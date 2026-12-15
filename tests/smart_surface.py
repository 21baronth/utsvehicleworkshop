"""Regression cases for panel routing across folded and subdivided surfaces."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from workshop import cross,sub
from math import hypot
from fitting import cut,face_key
from smart_cut import build
from copy import deepcopy
import json

def tri(*ps):return tuple((p,(0,0,1),(p[0]/100,p[1]/100)) for p in ps)
a,b,c,d,e,f=[(x,y,z) for x,z in [(0,0),(100,0),(100,-50)] for y in (0,100)]
faces=[[a,c,d],[a,d,b],[c,e,f],[c,f,d]]
body={99:[tri(*ps) for ps in faces]}
def area(mesh):
    return sum(hypot(*cross(sub(b[0],a[0]),sub(c[0],a[0])))/2 for tris in mesh.values() for a,b,c in tris)
def test(points,ids,seed):
    s=dict(smart=True,loop=points,sources=[faces[i] for i in ids],inside=seed)
    orig=deepcopy(body)
    path=[]
    rest,panel=cut(body,'Hood',[],[0,0,0],surface=json.loads(json.dumps(s)),path=path)
    assert body==orig and len(path)>=len(points)
    assert abs(area(rest)+area(panel)-area(body))<.1
    for g in (rest,panel):
        for t in g[99]:
            for p,n,uv in t:
                assert max(abs(uv[i]*100-p[i]) for i in range(2))<.004
    expected=build(body,s,preview=True)
    assert expected[0]==points[0]
    cache={}
    for _ in range(3):
        assert build(body,s,preview=True,cache=cache)==expected
        assert len(cache['mesh'].tris)==len(faces)
    before=cache['mesh']
    assert build(deepcopy(body),s,preview=True,cache=cache)==expected
    assert cache['mesh'] is not before
    return s,area(panel)

s,size=test([(20,20,0),(80,20,0),(80,80,0),(20,80,0)],[0,0,1,1],(60,50,0))
assert abs(size-3600)<.01
s['inside']=(10,60,0)
assert abs(area(cut(body,'Hood',[],[0,0,0],surface=s)[1])-11400)<.01
s,size=test([(22,27,0),(100,27,-25),(100,77,-25),(22,77,0)],[1,2,3,1],(60,50,0))
assert 4800<size<5500
s['exclude']=[faces[0]]
s['include']=[faces[2]]
rest,panel=cut(body,'Hood',[],[0,0,0],surface=s)
assert area(panel)>2500
s['loop'][0]=(600,600,0)
try:build(body,s)
except ValueError:pass
else:raise AssertionError('stale point accepted')
print('Face splitting, interior choice, folded path, area, UVs, overrides and stale picks passed')
