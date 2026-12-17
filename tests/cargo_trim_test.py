"""Run python tests/cargo_trim_test.py without the game or a display."""
import sys
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cargo_trim import strip, reverse, returns, fit, sheets, axle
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
def lining(options,w=wheel):
    return list(sheets(fit(body,options,w),options))
rim=lining(dict(t,wells=False))
grid=sample({2:rim},'Hood',[-40,40],[-87,-70,70,87])
assert set(grid)=={(0,1),(0,2),(1,0),(1,1),(1,2),(1,3)}
for f,g in zip(rim[::2],rim[1::2]):assert reverse(f)==g
from tire_fit import interval
for options in (t,dict(t,floorOnly=True),dict(t,omitFloor=True),dict(t,adaptive=False)):
    # Check the full set of sheets, not just a cosmetic wheel cover.
    mesh=lining(options)
    assert mesh
    for face in mesh:
        for side in (-1,1):
            lo,hi=interval([v[0] for v in face],0,side*74,1,0,39,13)
            assert lo>21 or hi<0
    if options.get('floorOnly'):assert all(v[0][2]==30 for face in mesh for v in face)
    if options.get('omitFloor'):assert not sample({2:mesh},'Hood',[0],[0])
assert len(lining(dict(t,wells=False,adaptive=False)))==len(lining(dict(t,adaptive=False),(300,0,21,74)))
# A housing that fits below the rim has a raised shoulder and open space underneath.
roof=lining(dict(t,adaptive=False),(0,0,20,74,33,15))
assert sample({2:roof},'Hood',[0],[-61,0,61])=={(0,0):53,(0,1):30,(0,2):53}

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
assert a==decorate(groups,{},s) and groups==original and len(a['Body'][2])==0
assert len(a['Body'][0])==6 and reverse(face) in a['Body'][0]
# Atlas paint on a vertical fender must survive cut backing. Its recessed
# return must head into the hood opening, never straight down the skin.
painted={**groups,'Body':{99:[face]}}
out=decorate(painted,{},s)['Body']
assert len(out[99])==6 and reverse(face) in out[99] and painted['Body'][99]==[face]
assert all(p[0]>0 for tri in out[99] for p,_,_ in tri if p[2]<80)
assert 2 not in {k for k,fs in decorate(painted,{},dict(s,sealCuts=False))['Body'].items() if fs}
assert len(decorate(painted,{},dict(s,innerFaces=False))['Body'][99])==5
print('Tapered rim, axle alignment, wheel caps, cut returns, glass and two-sided checks passed')

# Long deck and a narrower vertical face between the taillights.
# Use the real surface cutter so the lid comes back in hinge-local coordinates.
from fitting import cut,face_key
from cargo_trim import fit,closures,sheets,cap_ranges
from tire_fit import interval
a,b,c,d,e,f=[(x,y,z) for x,z in [(35,60),(-50,60),(-50,42)] for y in (-32,32)]
deck=[tri(a,c,d),tri(a,d,b),tri(c,e,f),tri(c,f,d)]
side=[tri((-50,-70,60),(-50,-32,60),(-50,-32,42)),
      tri((-50,32,60),(-50,70,60),(-50,32,42))]
pivot=(35,0,60)
surface=dict(include=[face_key(v[0] for v in face) for face in deck])
rest,lid=cut({0:deck+side},'DoorTrunk',[],pivot,depth=1,surface=surface)
assert len(lid[0])==4 and len(rest[0])==2
groups={'Body':rest,'DoorTrunk':lid}
settings=dict(sockets=dict(socTrunkDoor=pivot),fit={'DoorTrunk':dict(outline=[],pivot=pivot,surface=surface)})
panels=closures(groups,settings)
for adaptive in (True,False):
    for wall in ('Auto','Full','Low sill','Open'):
        cargo=dict(t,adaptive=adaptive,rearWall=wall,wells=False)
        plan=fit(rest,cargo,None,panels)
        assert plan['opening']==(-33.5,33.5,40.5)
        fixed=decorate(groups,{},dict(settings,interior=dict(trunk=cargo)))
        # Look through the opening and ignore the partition at the back seats.
        rear=[face for face in fixed['Body'][2] if max(v[0][0] for v in face)<-35]
        probe=sample({2:rear},'DoorTrunk',[-30,0,30],[45,54,58])
        assert not probe,(adaptive,wall,probe)
        if wall in ('Auto','Full'):
            assert len(sample({2:rear},'DoorTrunk',[-45,45],[46]))==2
            assert sample({2:rear},'DoorTrunk',[0],[36])
        if wall=='Open':assert not list(cap_ranges(plan))
        assert fixed['DoorTrunk'] is lid
# The automatic backing on the wider deck must not widen the opening.
backed=deck+list(strip((-50,-64,58.5),(-50,64,58.5),(-50,64,60),(-50,-64,60)))
assert fit(rest,t,None,{'DoorTrunk':backed})['opening']==(-33.5,33.5,40.5)
assert fit(rest,t,None,panels,drop=True)['wall']=='Open'
assert fit(rest,t,None,{'DoorTrunk':deck[:2]})['opening'] is None
assert not closures(groups,dict(settings,disabledPanels=['DoorTrunk']))
# A bedbox lid caps the rim without cutting the rear wall.
cover=list(strip((-55,-64,54),(-55,64,54),(55,64,54),(55,-64,54)))
limited=fit(rest,t,None,{'Bedbox':cover})
assert max(limited['rims'])<=52.5 and limited['opening'] is None
print('Surface-cut L-shaped hatch, taillight shoulders, rear wall modes and bedbox clearance passed')

# A raked sedan lid leaves the tub several cm forward of the cut sill.
# Check the floor from above and the opening from behind, independently.
e,f=(-60,-32,42),(-60,32,42)
raked=deck[:2]+[tri(c,e,f),tri(c,f,d)]
sill=[tri(e,f,(-60,32,20)),tri(e,(-60,32,20),(-60,-32,20)),
      tri(e,c,(-60,-66,42)),tri(f,d,(-60,66,42))]
surface=dict(include=[face_key(v[0] for v in face) for face in raked])
rest,lid=cut({0:raked+sill},'DoorTrunk',[],pivot,depth=1,surface=surface)
groups={'Body':rest,'DoorTrunk':lid}
settings['fit']['DoorTrunk']['surface']=surface
for option in ({},{'rearWall':'Open'},{'floorOnly':True},{'omitFloor':True},{'adaptive':False}):
    cargo=dict(t,**option)
    s=dict(settings,interior=dict(trunk=cargo))
    fixed=decorate(groups,{},s)['Body'][2]
    rear={2:[face for face in fixed if max(v[0][0] for v in face)<-35]}
    assert not sample(rear,'DoorTrunk',[-30,0,30],[43,50,58])
    seam=sample(rear,'Hood',[-59,-55,-51],[-31,0,31])
    if option:assert not seam,option
    else:
        assert len(seam)==9 and max(seam.values())<42
        # At each lower corner a side strip joins the sill to the shoulder.
        for sign,part in ((-1,'DoorFrontLeft'),(1,'DoorFrontRight')):
            side={2:[face for face in rear[2] if all(v[0][1]*sign>30 for v in face)]}
            assert sample(side,part,[-55],[43])
    unsealed=decorate(groups,{},dict(s,sealCuts=False))['Body'][2]
    assert not sample({2:unsealed},'Hood',[-55],[0])
print('Recessed floor joins the sill below a raked lid and respects the trim controls')

# The Crown Victoria has a split sill. Its short end edges run from the
# cut jambs to points inside the lining. The tub is inset 1.5 cm per side.
from cargo_trim import corner_seals,sill_return
plan=dict(opening=(-59.5,60.5,67),wall='Auto',rims=[98],
          left=[[(-281,-56.5,67)]],right=[[(-281,57.5,67)]])
for y,sign in ((-58,-1),(59,1)):
    base=(-291,y,68.9)
    inner=(-291,y-sign*3,68.9)
    top=(-283,y,100.8)
    side=y-sign*1.5
    trunk=dict(size=[100,114,31])
    assert sill_return(base,inner,plan,trunk)==((-281,inner[1],67),(-281,side,67))
    assert sill_return(base,top,plan,trunk)==((-281,side,97.8),(-281,side,67))
    assert not sill_return((-291,y+sign,68.9),inner,plan,trunk)
    assert not sill_return(base,top,dict(plan,wall='Open'),trunk)
    # An inner fold and an outer crease do not share a vertex with the sill.
    floor=(-281,side,67)
    joins=[((-291.2,y,65.9),floor),((-290.8,y,67),floor),
           ((-292.4,y,69.2),(-281,side,69.2))]
    seals=list(corner_seals(joins,plan['opening']))
    assert seals and seals==list(corner_seals(joins[::-1]+joins,plan['opening']))
    assert any({v[0] for v in face}=={joins[0][0],joins[1][0],floor} for face in seals)
    assert all(abs(v[0][1]-y)<=1.5 for face in seals for v in face)
    assert not list(corner_seals([joins[0],((-270,y,67),floor)],plan['opening']))
assert not sill_return((-283,-58,96),(-283,59,96),plan,trunk)
assert not sill_return(base,top,dict(plan,right=[[(-281,40,67)]]),trunk)
print('Inset tub joins both split sill corners without spanning the aperture')

# Physics has to support a loose item at the visible floor height while
# leaving space to move it in through the cut between the taillights.
from cargo_trim import collision_boxes
def contains(box,point):
    center,size,rotation=box
    assert not any(rotation) and min(size)>0
    return all(abs(a-b)<=s/2+1e-6 for a,b,s in zip(point,center,size))
for choice in ({},{'floorOnly':True},{'omitFloor':True},{'rearWall':'Open'},{'rearWall':'Low sill'}):
    cargo=dict(t,**choice)
    plan=fit(rest,cargo,None,closures(groups,settings))
    boxes=collision_boxes(plan,cargo)
    x0=plan['left'][0][0][0]
    floor=plan['floor']
    def blocked(x,y,z):return any(contains(box,(x,y,z)) for box in boxes)
    for x in (x0+1,-15,0,20):
        assert blocked(x,0,floor-.1)==(not choice.get('omitFloor'))
        if not choice.get('omitFloor'):assert blocked(x,0,floor)
        assert not blocked(x,0,floor+1) or x<x0+3
    for x in (x0,x0+2,-15,0,20):
        for y in (-31,0,31):
            assert not blocked(x,y,45)
    assert blocked(x0+1,0,floor+2)==(not choice.get('floorOnly') and choice.get('rearWall')!='Open')
    assert blocked(49,0,45)==(not choice.get('floorOnly'))
print('Cargo support, open hatch path, optional walls, low sill and floor height passed')
