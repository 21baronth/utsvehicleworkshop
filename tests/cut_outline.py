"""Geometry checks for the Fit outline editor. Run from the repository root."""
import sys
from pathlib import Path
from math import sin,cos,pi,isclose
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from fitting import cut

def vertex(x,y):
    return (x,y,0),(0,0,1),(x/20,y/20)

a,b,c,d=[vertex(*p) for p in [(0,0),(20,0),(20,20),(0,20)]]
body={99:[(a,b,c),(a,c,d)]}
def area(points):
    return abs(sum(x*v-y*u for (x,y),(u,v) in zip(points,points[1:]+points[:1])))/2

def check(points):
    rest,panel=cut(body,'Hood',points,[0,0,0])
    def measure(mesh):
        for tri in mesh[99]:
            for (x,y,z),_,(u,v) in tri:
                assert abs(u-x/20)<1e-6 and abs(v-y/20)<1e-6
        return sum(area([p[:2] for p,_,_ in tri]) for tri in mesh[99])
    used=measure(panel)
    assert isclose(used,area(points),abs_tol=1e-5),(used,area(points))
    assert isclose(used+measure(rest),400,abs_tol=1e-5)

notch=[[1,1],[17,1],[17,17],[11,17],[11,6],[5,6],[5,17],[1,17]]
check(notch)
check(notch[::-1])
circle=[[10+8*cos(t*pi/64),10+8*sin(t*pi/64)] for t in range(128)]
check(circle)
for bad in (circle+[[10,10]],[[1,1],[16,16],[15,1],[1,17]]):
    try:cut(body,'Hood',bad,[0,0,0])
    except ValueError:pass
    else:raise AssertionError('Invalid outline was accepted')
print('Outline limits, area, winding, UVs and crossing checks passed')
