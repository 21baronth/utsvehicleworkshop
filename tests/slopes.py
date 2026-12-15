"""Geometry regressions for the shared web and Windows fill implementation."""
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cw.angled import angled_box
from cw.mesh_fill import generate_compact_collision
from cw.collision_core import quaternion,rotate,shape_points

def check():
    ramp=[[x,y,z] for x,z in [(0,0),(80,40),(150,40)] for y in [0,60]]
    faces=[[0,1,2],[1,3,2],[2,3,4],[3,5,4]]
    for order,axis,sign in [((0,1,2),0,1),((0,2,1),1,1),((1,0,2),2,-1)]:
        points=[[p[i] for i in order] for p in ramp]
        pieces,stats=generate_compact_collision(points,faces)
        assert stats['angled']==1 and len(pieces)==2
        assert math.isclose(pieces[0]['rotation'][axis],sign*math.degrees(math.atan(.5)))
        assert not any(pieces[1]['rotation'])
        flat,_=generate_compact_collision(points,faces,slopes=False)
        assert len(flat)==4 and not any(any(b['rotation']) for b in flat)
        exact,_=generate_compact_collision(points,faces,target_boxes=0)
        assert [dict(b,fill_cell_size=10.) for b in exact]==flat
        panel,_=generate_compact_collision(points,faces[:2])
        assert len(panel)==1 and any(panel[0]['rotation'])
        repeated,_=generate_compact_collision(points,faces[:2],existing_shapes=panel)
        assert repeated==[]
        manual=angled_box(flat,[0,1,2])
        assert len(manual)==2 and manual[0]==flat[-1]
        box=manual[-1]
        x,y,z,w=quaternion(box['rotation'])
        for old in flat[:3]:
            for p in shape_points(old):
                local=rotate([v-c for v,c in zip(p,box['center'])],(-x,-y,-z,w))
                assert all(abs(a)<=b/2+.0001 for a,b in zip(local,box['size']))
        for flag,value in [('mass',True),('mode','NoCollision'),('locked',True)]:
            bad=[dict(flat[0],**{flag:value})]+flat[1:]
            try:angled_box(bad,[0,1,2])
            except ValueError:pass
            else:raise AssertionError(flag)
    print('Pitch, yaw, roll, mixed ramp, exact mode, repeat fill and manual edits passed')

if __name__=='__main__':check()
