"""Adaptive bay geometry tests. Optional original game archive enables clipping probes."""
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import engine_bay as bay
import front_trim as trim
from interior import solid
from standalone import stock_assets

files=SimpleNamespace(layouts={'Hamster':dict(center=[0,0,40],track=168,wheelbase=260)})
body={0:list(solid((130,0,20),(180,200,5)))}
hood={0:list(solid((130,0,111),(160,147,2)))}
edit=dict(mode='Generated',donor='Hamster',center=[130,0,35],size=[140,130,65],adaptive=True)
original=deepcopy(edit)
base=trim.sweep(files,{},edit)
tuned=trim.sweep(files,dict(MaxSteeringAngle=145,WheelTravel=170,Track=10,Height=5),edit)
assert tuned[:4]==(130,0,45,89)
assert tuned[-2:]==(36.25,17)
assert trim.reach(tuned,155,60)>trim.reach(base,155,60)
assert trim.reach(tuned,130,98)>trim.reach(base,130,98)
assert not trim.reach(tuned,350,45)
faces=bay.mesh(files,edit,None,body,hood,{})
assert edit==original
for key in ('wells','hoodSeal','supports'):
    assert bay.mesh(files,dict(edit,**{key:False}),None,body,hood,{})!=faces
# A recessed wheel well can sit well inside the requested bay width.
# The floor must follow the wall feet even when the original wheel clears it.
recess={0:list(solid((130,0,43),(180,80,2)))}
for sign in (-1,1):
    recess[0].extend(solid((130,39*sign,65),(94,2,44)))
fitted=trim.fit_floor(edit,recess)
assert fitted['center'][2]==43.5 and fitted['size'][2]==56.5
assert trim.fit_floor(fitted,recess)==fitted and edit==original
test=dict(edit,hoodSeal=False,supports=False)
lined=bay.mesh(files,test,None,recess,hood,{})
bare=bay.mesh(files,dict(test,bayFloor=False),None,recess,hood,{})
floor=[f for f in lined if all(v[0][2]==43.5 for v in f)]
assert floor and len(lined)-len(bare)==len(floor)
assert min(v[0][2] for f in lined for v in f)>=43.5
assert all(abs(y)<=38.001 for f in floor for (x,y,z),_,_ in f if 90<x<170)
# A donor triangle spanning the entire wheel must be cut even when no vertex
# is inside the well. No input face or texture coordinates should be overwritten.
sides=trim.sections(files,fitted,recess,hood,{})
face=tuple((v,(0,1,0),(.125,.375)) for v in [(50,60,40),(210,60,50),(210,60,75)])
cut=list(trim.trim_shell([face],files,fitted,{},sides))
assert cut and all(v[2]==(.125,.375) for f in cut for v in f)
for f in cut:
    assert min(v[0][2] for v in f)>=43.5
    assert min(v[0][0] for v in f)>170 or max(v[0][0] for v in f)<90
assert face[0][0]==(50,60,40)
print('Recessed wheel wells, fitted floor, floor omission and donor spans passed')
try:trim.sweep(files,{},dict(edit,tire=[-1,2,3]))
except ValueError:pass
else:raise AssertionError('Invalid radius accepted')
print('Wheel sweep, housing, support and rim tests passed')
if len(sys.argv)>1:
    files=stock_assets(Path(sys.argv[1]))
    mounts=deepcopy(files.layouts['Hamster']['bay'])
    cache={}
    for mode in bay.MODES:
        draft=dict(edit,mode=mode,source='v -1 -1 0\nv 1 -1 0\nv 0 1 1\nf 1 2 3\n')
        def view(**kw):
            return bay.editor(files,body,hood,draft,mounts,cache=cache,**kw)
        for name,component in zip(bay.BAY,bay.NAMES):
            mounts[name][0]=[130,0,100]
            result=view()
            assert result['hits'] and component in result['report']
            mounts[name]=deepcopy(files.layouts['Hamster']['bay'][name])
        assert view(vehicle={'WheelTravel':200})==bay.editor(files,body,hood,draft,mounts,vehicle={'WheelTravel':200})
        print(mode,'component and suspension preview passed')
