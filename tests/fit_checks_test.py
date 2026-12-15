"""Run with python tests/fit_checks_test.py. No game files or display needed."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from fit_checks import skin_axis, cargo_open, stock_fit, messages
from studio import ANCHOR, rotated
from panels import backing, clearance
from motion import SWING
from fitting import fit_parts

def face(*points):
    return tuple((p,(0,0,1),(0,0)) for p in points)

def sheet(z):
    a,b,c,d=(-100,-70,z),(-100,70,z),(100,70,z),(100,-70,z)
    return {0:[face(a,b,c),face(a,c,d)]}

skin=sheet(0)
assert skin_axis(skin,'DoorTrunk')=='Hood'
assert not skin_axis(backing(skin,'Hood',1.5),'Hood')
assert not skin_axis({0:skin[0]+[t[::-1] for t in skin[0]]},'Hood')
assert not skin_axis({0:skin[0]+sheet(-4)[0]},'Hood')
for auto,count in [(True,12),(False,2)]:
    groups={'Hood':skin}
    fit_parts(None,{},groups,{'autoBacking':auto},ANCHOR,rotated)
    assert len(groups['Hood'][0])==count and len(skin[0])==2
assert 'float' in stock_fit(skin,skin,'Hood',(0,0,20))
assert 'overlap' in stock_fit(skin,skin,'Hood',(0,0,0))
assert not stock_fit(skin,skin,'Hood',(0,0,90))
body={0:skin[0]+[face((10,0,100),(15,0,100),(10,10,100))]}
assert cargo_open(body)
body[0]+=sheet(40)[0]
assert not cargo_open(body)
assert messages({'cargo':True},{}) and not messages({'cargo':True},{'trunk':{'floorOnly':True}})
fixture={k:{} for k in SWING}
fixture['Hood']={0:[face((100,0,0),(100,1,0),(99,0,0))]}
fixture['Body']={0:[face((60,-30,z),(115,-30,z),(85,40,z)) for z in (30,50)]}
contacts={}
clearance(fixture,fixture,{v:[0]*3 for v in ANCHOR.values()},ANCHOR,rotated,contacts=contacts)
assert {round(p[2]) for a,p in contacts['Hood']}=={30,50}
print('Backing, stock fit, cargo coverage and multiple swing contacts passed')
