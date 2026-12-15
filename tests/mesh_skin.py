"""Regression checks for thin panels, recessed layers and fixed-end drags."""
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cw.resize_handles import geometry,adjust_box
from cw.surface import surface_boxes


def quad(x1,x2,z1,z2,y):
    a,b,c,d=[(x,y,z) for x,z in [(x1,z1),(x2,z1),(x2,z2),(x1,z2)]]
    return [(a,b,c),(a,c,d)]


def check_layers():
    frame=quad(0,20,0,100,0)+quad(80,100,0,100,0)+quad(20,80,0,20,0)+quad(20,80,80,100,0)
    wall=quad(0,100,0,100,30)
    hidden=quad(0,100,0,100,60)
    for faces in (frame,frame+wall+hidden,frame+frame+wall+hidden):
        boxes,stats=surface_boxes(faces,64,2,2,triangles=True,skin=True)
        assert stats['coverage']==1
        def hits(x,y,z):
            return sum(all(abs(a-b)<=d/2 for a,b,d in zip((x,y,z),c,size)) for c,size,_ in boxes)
        assert not hits(50,0,50)
        assert hits(10,0,50)==1 and hits(50,0,90)==1
        if len(faces)>len(frame):
            assert hits(10,30,50)==hits(50,30,50)==hits(50,60,50)==1
            assert not hits(50,15,50)
            assert sum(c[1]==30 for c,_,_ in boxes)==1
    tri=[[(0,0,0),(100,0,0),(20,0,60)]]
    boxes,_=surface_boxes(tri,64,2,2,triangles=True,skin=True)
    assert len(boxes)==1 and boxes[0]['triangle']


def check_ends():
    box=dict(kind='Box',rotation=[24,-15,37],size=[80,60,30],center=[3,4,5])
    for handle in range(6):
        def fixed(s):
            center,axes,half=geometry(s)
            sign=1 if handle%2 else -1
            return [c-sign*t*half[handle//2] for c,t in zip(center,axes[handle//2])]
        for snap in (True,False):
            result=adjust_box(box,handle,30,-18,-.7,.45,2,snap)
            assert math.dist(fixed(box),fixed(result))<1e-6
    for k in range(3):
        result=adjust_box(box,k+6,33,0,0,0,1,True)
        assert result['rotation'][k]%5==0
    assert box['rotation']==[24,-15,37]


if __name__=='__main__':
    check_layers()
    check_ends()
    print('Open frame, hidden wall, duplicate faces, triangle and endpoint drags passed')
