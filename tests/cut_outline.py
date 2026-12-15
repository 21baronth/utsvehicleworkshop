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

# The inset trims only the panel. The opening and the original UV mapping stay fixed.
from fitting import detect_seams,inset_polygon
square=[[2,2],[18,2],[18,18],[2,18]]
rest,panel=cut(body,'Hood',square,[0,0,0],gap=.5)
def measure(mesh):
    return sum(area([p[:2] for p,_,_ in tri]) for tris in mesh.values() for tri in tris)
assert isclose(measure(rest),400-16**2)
assert isclose(measure(panel),15**2)
assert detect_seams(body,'Hood',square)==[[0,0],[20,0],[20,20],[0,20]]
for outline in (notch,notch[::-1]):
    rest,panel=cut(body,'Hood',outline,[0,0,0],gap=.5)
    assert isclose(measure(panel),area(inset_polygon(outline,.5)),abs_tol=1e-5)
    assert isclose(measure(rest),400-area(outline))
for gap in (-1,5.1,4):
    try:cut(body,'Hood',notch,[0,0,0],gap=gap)
    except ValueError:pass
    else:raise AssertionError('Accepted an invalid or collapsed gap')
# Sloping skin above a parallel interior, plus a floor on the far side.
def layer(z,slope):
    def point(x,y):return ((x,y,z+slope*x),(0,0,1),(x/20,y/20))
    a,b,c,d=[point(*xy) for xy in ((0,0),(20,0),(20,20),(0,20))]
    return [(a,b,c),(a,c,d)]
shell={0:layer(10,.5)+layer(6,.5)+layer(-20,0)}
rest,panel=cut(shell,'Hood',square,[0,0,20],depth=2,follow=True)
assert isclose(measure(panel),256)
assert isclose(measure(rest),1200-256)
assert all(isclose(z+20,10+x*.5) for tri in panel[0] for (x,y,z),_,_ in tri)
print('Panel gap, seam, sloping exterior and interior exclusion checks passed')

# A centered notch must remain open even with the four-box Balanced setting.
from motion import generate
vcut=[[1,1],[10,9],[19,1],[19,19],[1,19]]
_,patch=cut(body,'Hood',vcut,[0,0,0],gap=.5)
spec=dict(outline=vcut,pivot=[0,0,0],gap=.5)
boxes=generate({'Hood':patch},'Balanced',fit={'Hood':spec})['Hood']
def covers(x,y):
    return any(abs(x-c[0])<=size[0]/2 and abs(y-c[1])<=size[1]/2 for c,size,_ in boxes)
assert len(boxes)==4 and not covers(10,5) and covers(10,12)
print('Balanced notch collision check passed')

# A wheel-arch recess must not pull a deep cabin face into the door.
def side(y,left,right):
    def v(x,z):return ((x,y,z),(0,1,0),(0,0))
    a,b,c,d=[v(*xy) for xy in ((left,0),(right,0),(right,20),(left,20))]
    return [(a,b,c),(a,c,d)]
door_shell={0:side(90,0,10)+side(35,12,20)+side(-90,0,20)}
_,door=cut(door_shell,'DoorRearRight',square,[0,90,0],depth=18,follow=True)
assert all(abs(y)<1e-5 for t in door[0] for (x,y,z),_,_ in t)
print('Door recess check passed')
