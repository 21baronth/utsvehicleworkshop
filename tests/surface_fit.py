"""Exercise the same generator used by the viewport, embedded editors and PAK builder."""
from pathlib import Path
from math import atan2,degrees,isclose
from copy import deepcopy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cw.surface import surface_boxes,generate_layout,_basis
from cw.collision_core import rotate,quaternion
from motion import generate


def panels(strips):
    verts=[]
    triangles=[]
    for (x,z),(x1,z1),left,right in strips:
        i=len(verts)
        verts.extend([(x,left,z),(x,right,z),(x1,left,z1),(x1,right,z1)])
        triangles.extend([(i,i+1,i+2),(i+3,i+2,i+1)])
    return verts,triangles


def check():
    # Shallow bonnet, steep glass, roof, rear glass and short rear crease.
    profile=[(-240,50),(-220,70),(-65,80),(-10,132),(88,132),(158,88),(204,88),(230,104)]
    verts,tris=panels([(a,b,-80,80) for a,b in zip(profile,profile[1:])])
    faces=[[verts[i] for i in tri] for tri in tris]
    boxes,stats=surface_boxes(faces,32,4,5)
    assert stats['coverage']>.99
    for (x,z),(x1,z1) in zip(profile,profile[1:]):
        theta=degrees(atan2(z1-z,x1-x))
        assert any(abs(c[0]-(x+x1)/2)<5 and abs(c[2]-(z+z1)/2)<5 and
                   min(d)<6 and abs(r[0]-theta)<.5 for c,d,r in boxes),(theta,boxes)
    assert len(boxes)<=len(profile)
    # Rotation displayed by the editor agrees with Unreal, including compound slopes.
    for u,v,d in ((0,1,2),(2,1,0),(0,2,1)):
        axes,angles=_basis(u,v,d,.3,-.52)
        for axis in range(3):
            direction=rotate([int(i==axis) for i in range(3)],quaternion(angles))
            assert all(isclose(a,b,abs_tol=1e-6) for a,b in zip(direction,axes[axis]))
    # Opposite rails around a large opening must not merge across the aperture.
    sides,ts=panels([((0,0),(160,45),a,b) for a,b in [(-80,-60),(60,80)]])
    rails,_=surface_boxes([[sides[i] for i in t] for t in ts],16,5,4)
    assert len(rails)==2 and all(abs(c[1])>=60 and d[1]<=21 for c,d,r in rails)
    group={0:[[(pt,(0,0,1),(0,0)) for pt in tri] for tri in faces]}
    generated=generate({'Body':group,'Windshield':group},'Surface')
    assert len(generated['Body'])<20 and 'Windshield' in generated
    opts=dict(method='surface',limit=32,cell=4,thickness=5,policy='auto')
    original,_=generate_layout(verts,tris,[],opts)
    manual=dict(original[0],generated=None,center=[600,300,200],label='Manual')
    locked=dict(manual,generated='vehicle-auto',locked=True,center=[600,300,250])
    auto=dict(manual,generated='vehicle-auto',mass=True)
    hull=dict(manual,kind='Convex',raw='stock',mass=True)
    source=[manual,auto,locked,hull]
    snapshot=deepcopy(source)
    result,report=generate_layout(verts,tris,source,opts)
    assert source==snapshot and result[:3]==[manual,locked,hull]
    assert report['angled']>=4 and all(s['mass'] for s in result[3:])
    again,_=generate_layout(verts,tris,result,opts)
    assert again==result
    clean,_=generate_layout(verts,tris,source,dict(opts,policy='all'))
    assert clean[0]==locked and clean[1]['mode']=='NoCollision' and clean[1]['raw']=='stock'
    assert source==snapshot
    limited,report=generate_layout(verts,tris,[],dict(opts,limit=3))
    assert len(limited)==3 and report['coverage']<1
    print('Exterior profile, tilt, openings, glass, locks, history safety and budget checks passed')


if __name__=='__main__':check()
