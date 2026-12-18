"""Exercise preview invalidation and independent collision edits without a game archive."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from copy import deepcopy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import Studio,prepare_geometry,generate
from cw.surface import surface_boxes

def face(n):
    return tuple((p,(0,0,1),(0,0)) for p in ((0,0,n),(50,0,n),(50,90,n)))

obj=SimpleNamespace(orig={},image=False,cache={'same.obj':[face(0)]})
parts={'Body':dict(path='same.obj',mode=1)}
s=dict(sockets={'socHood':[30,0,90]},fit={},Torque=100)
files=SimpleNamespace()
with patch.object(Studio,'geometry',side_effect=lambda obj,*args:{0:obj.cache['same.obj']}) as fit:
    def update():return prepare_geometry(obj,files,parts,s)[0]
    first=update()
    s['Torque']=105
    assert update() is first and fit.call_count==1
    s['sockets']['socHood'][0]+=2
    update()
    parts['Body']['mode']=2
    update()
    obj.cache['same.obj']=[face(6)]
    assert update()!=first and fit.call_count==4
with patch('cw.surface.surface_boxes',wraps=surface_boxes) as cook:
    groups={'Body':{0:[face(0)]},'Hood':{0:[face(7)]}}
    initial=generate(groups,'Surface',assets=files)
    expected=deepcopy(initial)
    initial['Body'].clear()
    assert generate(groups,'Surface',assets=files)==expected and cook.call_count==2
    groups['Hood'][0][0]=face(17)
    assert generate(groups,'Surface',assets=files)!=expected and cook.call_count==3
print('Model replacement, hinge edits, tuning reuse and collision invalidation passed')

# A burst of mouse events should render just the final camera, then one sharp frame.
from depth_view import queue_motion,cancel_motion,motion_step
jobs={};frames=[]
def schedule(fn):
    jobs[fn]=fn
    return fn
def flush():
    assert len(jobs)==1
    jobs.popitem()[1]()
canvas=SimpleNamespace(after_idle=schedule,after=lambda delay,fn:schedule(fn),after_cancel=jobs.pop)
def draw(fast=False):
    frames.append((yaw,fast))
for yaw in range(20):queue_motion(canvas,draw)
flush()
yaw=20
queue_motion(canvas,draw)
flush()
flush()
assert frames==[(19,True),(20,True),(20,False)]
queue_motion(canvas,draw)
cancel_motion(canvas)
assert not jobs and motion_step(964,811)==3
print('Motion batching, cancellation and full quality redraw passed')
