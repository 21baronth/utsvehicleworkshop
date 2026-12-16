"""Offline profile tests. Optionally pass one or more city bus PAKs exported by the editors."""
import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from vehicle_collision import new_profile, document, shape_points, PARTS
from standalone import read_pak, package, export_bytes, pack, HOOD_PARENT
from workshop import bounds

s=dict(autoCollision='Stock',collision=['manual'],boxes=['legacy'],
       collisionParts={'Body':'shell','Hood':'cover','DoorFrontLeft':'door'})
new_profile(s,['Hood'])
assert s['autoCollision']=='Surface'
assert s['collisionParts']=={'Body':'shell','DoorFrontLeft':'door'}
assert s['collision']==['manual'] and s['previousCollision']=={'Hood':'cover'}
new_profile(s,['Body'])
assert s['modelCollision'] and not s['collision'] and 'boxes' not in s
assert not s['collisionParts'] and s['previousCollision']=={'Body':'shell','Hood':'cover','DoorFrontLeft':'door'}
new_profile(s,[])
assert not s['collisionParts'] and len(s['previousCollision'])==3

def check_bus(path):
    files=read_pak(Path(path))
    info=json.loads(next(v for k,v in files.items() if '/VWManifest/' in k))
    uid=info['uid']
    settings=info['settings']
    assert settings['autoCollision']=='Surface' and settings['modelCollision']
    assert not settings.get('collision') and not settings.get('collisionParts')
    hood=settings.get('fit',{}).get('Hood',{}).get('rearHood')
    counts={}
    for key in PARTS:
        mesh=document(files,uid,key)
        active=[s for s in mesh.shapes if s['mode']!='NoCollision']
        if not active:continue
        counts[key]=len(active)
        box=bounds(mesh.vertices)
        fitted=bounds(p for s in active for p in shape_points(s))
        for (lo,hi),(a,b) in zip(box,fitted):
            assert lo-8<a and b<hi+8,(key,box,fitted)
        if key=='Body':
            assert abs(fitted[2][1]-box[2][1])<6
            assert abs(fitted[0][1]-box[0][1])<8 and abs(fitted[0][0]-box[0][0])<8
    assert set(counts)==({'Body','Hood'} if hood else {'Body'}),counts
    item=package(files,'ITEM_CarHood_'+uid)[1]
    parent='_ITEM_RearCover_'+uid
    assert not any(Path(k).stem==HOOD_PARENT for k in files)
    if hood:
        assert parent+'_C' in item.names
        assert settings['sockets']['socHood'][0]<0
        graph=export_bytes(package(files,parent)[1],'ExecuteUbergraph_'+parent)
        assert graph.count(pack('BfBf',0x1e,0.,0x1e,-98.))==1
    else:
        assert HOOD_PARENT+'_C' in item.names and parent+'_C' not in item.names
    print(Path(path).name,counts)

if __name__=='__main__':
    for path in sys.argv[1:]:check_bus(path)
    print('Import collision checks passed')
