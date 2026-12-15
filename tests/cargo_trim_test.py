"""Run python tests/cargo_trim_test.py without the game or a display."""
import sys
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cargo_trim import strip, reverse, returns, extensions, axle
from panels import sample
from interior import decorate

def tri(a,b,c):
    return tuple((p,(0,0,1),(.1,.2)) for p in (a,b,c))

# A tapered body and offset rear axle. Probe the actual generated sheets.
body={0:[]}
for s in (-1,1):
    body[0].extend(strip((-60,75*s,0),(60,95*s,0),(60,95*s,100),(-60,75*s,100)))
t=dict(center=[0,0,30],size=[100,130,30])
files=SimpleNamespace(layouts={'Hamster':dict(center=(80,0,20),wheelbase=140,track=144)})
wheel=axle(files,dict(Wheelbase=20,Track=4,Height=1))
assert wheel==(0,0,21,74)
assert not list(extensions(body,dict(t,floorOnly=True),wheel))
assert not list(extensions(body,dict(t,wells=False,adaptive=False),wheel))
rim=list(extensions(body,dict(t,wells=False),wheel))
grid=sample({2:rim},'Hood',[-40,40],[-87,-70,70,87])
assert set(grid)=={(0,1),(0,2),(1,0),(1,1),(1,2),(1,3)}
wells=list(extensions(body,dict(t,adaptive=False),wheel))
grid=sample({2:wells},'Hood',[0],[-61,0,61])
assert set(grid)=={(0,0),(0,2)} and grid[0,0]==grid[0,2]>30
assert not list(extensions(body,dict(t,adaptive=False),(300,0,21,74)))
for f,g in zip(rim[::2],rim[1::2]):assert reverse(f)==g

# Only the shared boundary on a traced panel should acquire a return.
p,q=(0,0,80),(0,20,80)
face=tri(p,q,(-30,25,80))
skin={0:[face]}
groups={'Body':skin,'Hood':{0:[tri(p,q,(30,25,80))]}}
s={'fit':{'Hood':dict(outline=[],pivot=[0,0,0])}}
def trim(m=skin,**kw):return list(returns(m,groups,dict(s,**kw)))
assert len(trim(innerFaces=False))==4
assert trim(sealCuts=False)==[reverse(face)]
assert not trim(sealCuts=False,innerFaces=False)
assert not trim({1:[face]})
assert not trim({0:[face,reverse(face)]})
original=deepcopy(groups)
a=decorate(groups,{},s)
assert a==decorate(groups,{},s) and groups==original and len(a['Body'][2])==5
print('Tapered rim, axle alignment, wheel caps, cut returns, glass and two-sided checks passed')
