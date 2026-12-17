"""Auto depth must pick the deck and vertical return without cutting into cargo space."""
import json
from math import dist, isclose
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from fitting import cut, fit_parts
from studio import ANCHOR, preview_cut, rotated
from workshop import cross, sub


def band(a, b, left=-65, right=65):
    p, q, r, s = [((x, y, z), (0, 0, 1), (x / 250, y / 100))
                  for (x, z), y in ((a, left), (a, right), (b, left), (b, right))]
    return [(p, q, r), (q, r, s)]


def area(tris):
    return sum(dist((0,0,0), cross(sub(b[0], a[0]), sub(c[0], a[0]))) / 2
               for a, b, c in tris)


def check():
    a, b, c = (-200, 50), (-200, 85), (-125, 85)
    lid = band(a,b) + band(b,c)
    # The floor ends near the rim, the lamp sits outside the left edge.
    body = {99:lid, 96:band((-200,48),(-60,48)), 97:band((-199,51),(-65,51)),
            98:band(a,b,-73,-56), 0:band((160,14),(160,110))}
    pivot = [-125,0,85]
    for path in ([a,b,c],[a,c]):
        rim = [[y,z,-x] for y, side in ((-50,path),(50,path[::-1])) for x,z in side]
        for points in (rim,rim[::-1]):
            rest, panel = cut(body,'DoorTrunk',points,pivot,None)
            assert set(panel) == {99}, panel.keys()
            assert isclose(area(panel[99]), 100*(35+75))
            for slot,tris in body.items():
                assert isclose(area(rest[slot])+area(panel.get(slot,[])),area(tris))
            for tri in panel[99]:
                for (x,y,z),_,(u,v) in tri:
                    assert isclose(u,(x+pivot[0])/250) and isclose(v,y/100)
            _,inset = cut(body,'DoorTrunk',points,pivot,None,gap=.4)
            assert .9*area(panel[99]) < area(inset[99]) < area(panel[99])
            expected=preview_cut(body,'DoorTrunk',points,pivot,None,False)
            assert sum(color=='#39f6c4' for color,_ in expected)==len(panel[99])
            spec=dict(outline=points,pivot=pivot,whole=True,depth=1,fitHinge=True)
            state=dict(autoBacking=False,fit=dict(DoorTrunk=spec),sockets=dict(socTrunkDoor=pivot[:]))
            for _ in range(2):
                groups={'Body':body}
                fit_parts(None,{},groups,state,ANCHOR,rotated)
                assert isclose(area(groups['DoorTrunk'][99]),area(panel[99]))
                state=json.loads(json.dumps(state))
    partial=[rim[0][:2]]+rim[1:]
    _,patch=cut(body,'DoorTrunk',partial,pivot,None)
    assert set(patch)=={99} and isclose(area(patch[99]),11000)
    exclude=[v[0] for v in lid[0]]
    _,patch=cut(body,'DoorTrunk',rim,pivot,None,surface={'exclude':[exclude]})
    assert 7500 < area(patch[99]) < 11000
    # A matching folded bonnet at the front, seen from above.
    front={slot:[tuple((( -x,y,z),n,uv) for (x,y,z),n,uv in tri) for tri in tris]
           for slot,tris in body.items()}
    hood=[[-x,y,z] for y,side in ((-50,[a,b,c]),(50,[c,b,a])) for x,z in side]
    _,patch=cut(front,'Hood',hood,[125,0,85],None)
    assert set(patch)=={99} and isclose(area(patch[99]),11000)
    # Legacy outlines retain the old, explicitly requested hinge reach.
    manual=[[-50,51],[50,51],[50,84],[-50,84]]
    _,short=cut(body,'DoorTrunk',manual,[-200,0,85],.1)
    assert set(short)=={99} and isclose(area(short[99]),3300)
    _,auto=cut(body,'DoorTrunk',manual,[0,0,0],None)
    assert isclose(area(auto[99]),3300)
    print('Whole-panel folds, winding, floors, lamp, gap, UVs, overrides, preview, reload and manual reach passed')


if __name__=='__main__':
    check()
