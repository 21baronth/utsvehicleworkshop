"""Run with stock PAK, optionally followed by workshop exports with adjacent projects."""
import json,math,struct,sys
from collections import Counter
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from standalone import stock_assets,package,read_pak,body_triangles,sockets,read_vector,property_list
import engine_bay as eb

def mesh_key(face):
    return tuple(sorted(struct.pack('<fff',*v[0]) for v in face))

def verify(files,path):
    out=read_pak(path)
    m=json.loads(next(v for k,v in out.items() if '/VWManifest/' in k))
    settings=m['settings']
    assert 'source' not in settings['engineBay']
    project=path.with_suffix('.vwproject')
    if not project.exists():project=path.with_suffix('.utsvehicle')
    data=json.loads(project.read_text(encoding='utf-8'))
    s=data.get('state',data)['settings']
    edit=s['engineBay']
    label='SM_Car_'+m['uid']+'_Body'
    p=package(out,label)[1]
    found={}
    for key,_,d in sockets(p):
        if key not in eb.BAY:continue
        pos=read_vector(p,d,'RelativeLocation')
        tag=property_list(p,d)[0]['RelativeRotation']
        rot=struct.unpack_from('<fff',d,tag.value)
        assert math.dist(pos,s['sockets'][key])<.001
        assert math.dist(rot,s['rotations'][key])<.001
        found[key]=[s['sockets'][key],s['rotations'][key]]
    assert len(found)==3
    if edit.get('adaptive'):
        # Rebuild the unlined car so the projected seal sees exactly the
        # same cut boundaries as it did at export time.
        import tempfile,base64
        from types import SimpleNamespace
        from studio import PARTS,mesh_label,prepare_geometry
        car=data.get('state',data)
        orig={key:body_triangles(package(files,mesh_label('Hamster',key))[1],mesh_label('Hamster',key)) for key in PARTS}
        obj=SimpleNamespace(cache={},image=bool(s.get('skin') or car.get('skin')),orig=orig,
                            texture_on=SimpleNamespace(get=lambda:True))
        with tempfile.TemporaryDirectory() as folder:
            parts=deepcopy(car['parts'])
            for k,item in parts.items():
                if k in data.get('media',{}):
                    _,url=data['media'][k]
                    src=Path(folder)/(k+'.'+item['ext'])
                    src.write_bytes(base64.b64decode(url.split(',')[-1]))
                    item['path']=str(src)
            groups,_=prepare_geometry(obj,files,parts,s)
            body,hood=eb.source(groups,orig,s)
            faces=eb.mesh(files,edit,found,body,hood,s)
    else:faces=eb.mesh(files,edit,found)
    inserted=Counter(map(mesh_key,faces))
    actual=Counter(map(mesh_key,body_triangles(p,label)[2]))
    assert not inserted-actual
    assert not any(n in k for n in eb.POWER.values() for k in out)
    print(project.suffix,edit['mode'],len(faces),'faces and all socket transforms passed')
    return actual-inserted

def checks(files):
    name='SM_Car_Hamster_Body'
    body=body_triangles(package(files,name)[1],name)
    mounts=files.layouts['Hamster']['bay']
    for key in eb.BASES:
        draft=dict(mode='Stock donor',donor=key,size=[136,142,72],center=[135,0,48],trim=True)
        before=deepcopy(draft)
        faces=eb.mesh(files,draft,mounts)
        assert faces and draft==before
        for n,label in zip(eb.BAY,['VRUM','Battery','Radiator']):
            assert not eb.crossings(eb.triangles(faces),eb.triangles(eb.component(files,label,mounts[n])))
    assert len(eb.component(files,'SATAMA',mounts['socEngine']))!=len(eb.component(files,'VRUM',mounts['socEngine']))
    for side in (True,False):
        draft=dict(size=[136,142,72],center=[135,0,48])
        r=eb.editor(files,body,None,draft,deepcopy(mounts),side=side,click=[400,340],show=[False]*3)
        assert r['mounts']['socEngine'][0]!=mounts['socEngine'][0]
        assert all(row[0]<2 for row in r['rows'])
    # Switching cameras may reuse clearance. Editing a mount or the lining cannot.
    cache={}
    edit=dict(size=[136,142,72],center=[135,0,48])
    moved=deepcopy(mounts)
    for i in range(5):
        if i==2:moved['socEngine'][0][2]+=40
        if i==3:edit['size'][1]+=10
        opts=dict(side=bool(i%2),engine='SATAMA' if i==4 else 'VRUM')
        current=eb.editor(files,body,None,edit,moved,cache=cache,**opts)
        assert current==eb.editor(files,body,None,deepcopy(edit),deepcopy(moved),**opts)
    # A triangle passing through a second surface is visible in the overlap report.
    f=lambda points:tuple((v,(0,0,1),(0,0)) for v in points)
    left=eb.triangles([f([(0,0,0),(10,0,0),(0,10,0)])])
    right=eb.triangles([f([(1,1,-2),(1,1,2),(6,2,2)])])
    assert eb.crossings(left,right)
    print('Seven donor crops, trim, preview toggles, placement and clipping passed')

if __name__=='__main__':
    files=stock_assets(Path(sys.argv[1]))
    checks(files)
    rest=[verify(files,Path(p)) for p in sys.argv[2:]]
    if len(rest)==3:
        assert rest[0]==rest[1]==rest[2]
        print('Original trim is unchanged and no preview parts were baked into the body')
