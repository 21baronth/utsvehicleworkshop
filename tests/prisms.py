"""Geometry checks. Optional argument: a stock-based exported Vehicle Workshop PAK on Windows."""
from pathlib import Path
from itertools import permutations
import math
import sys
import json
import struct
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cw.prism import triangle,expand,face_prism,LAYOUTS
from cw.surface import generate_layout
from cw.collision_core import shape_points


def compare(shape,pieces):
    actual=[p for piece in pieces for p in shape_points(piece)]
    for p in shape_points(shape):
        assert min(math.dist(p,v) for v in actual)<.001,(shape,p)


def geometry():
    for points in permutations([(4,90),(0,0),(83,10)]):
        wedge=triangle(points,7,35)
        for x,z in points:
            for y in (31.5,38.5):
                assert min(math.dist((x,y,z),v) for v in shape_points(wedge))<.0001
        wedge.update(scale=[1.2,.05,1.4],rotation=[33,18,-52])
        compare(wedge,expand([wedge]))
    for points in [((0,0),(1,1),(2,2)),((2,2),(2,2),(1,0))]:
        try:triangle(points,4)
        except ValueError:pass
        else:raise AssertionError('Degenerate triangle accepted')
    verts=[[0,0,0],[100,10,0],[100,20,60],[0,10,60]]
    opts=dict(method='surface',policy='auto',cell=3,thickness=4,limit=64,triangles=True)
    wedge=face_prism(verts[:3],4)
    pts=shape_points(wedge)
    for p in verts[:3]:
        assert min(math.dist(p,[(u+v)/2 for u,v in zip(a,b)]) for a,b in zip(pts[::2],pts[1::2]))<.0001
    auto,_=generate_layout(verts,[[0,1,2]],[],opts)
    assert len(auto)==1 and auto[0]['triangle']
    again,_=generate_layout(verts,[[0,1,2]],auto,opts)
    assert auto==again
    plain,_=generate_layout(verts,[[0,1,2],[2,3,0]],[],opts)
    assert not any(s.get('triangle') for s in plain)
    print('Triangle winding, dimensions, compound rotation, invalid points and surface generation passed')


def native(path):
    from mesh import read_pak
    from vehicle_collision import PARTS,document
    from cw.physx_bridge import request,enc
    def bulk(doc):
        tail=doc.body[doc.term:]
        return tail[68:68+struct.unpack_from('<I',tail,52)[0]]
    out=read_pak(path)
    uid=json.loads(next(v for k,v in out.items() if 'VWManifest/' in k))['uid']
    for part in PARTS:
        doc=document(out,uid,part)
        original=bulk(doc)
        assert hashlib.sha256(original).hexdigest() in LAYOUTS
        before=request(dict(bulk=enc(original)))
        wedge=triangle([[0,0],[80,20],[35,50]],6,2)
        updated=document(doc.build(doc.shapes+[wedge]),uid,part)
        after=request(dict(bulk=enc(bulk(updated))))
        compare(wedge,[s for s in updated.shapes if s['kind']=='Convex'][-2:])
        assert before['tail']==after['tail']
        for a,b in zip(before['groups'],after['groups']):assert a==b[:-2]
    print('All eight PAK components passed native PhysX loading and preservation checks')


if __name__=='__main__':
    geometry()
    if len(sys.argv)>1:native(Path(sys.argv[1]))
