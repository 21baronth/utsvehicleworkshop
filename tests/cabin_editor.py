"""Run with the original PAK followed by any cabin test exports."""
import sys,json,math,struct
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from standalone import (read_pak,stock_assets,compile_car,package,export_bytes,read_vector,
                        property_list,sockets,body_triangles,ROOT)
from interior import CONTROLS,BASE,TRIM,editor,geometry,decorate,BADGE
import cargo_trim

def position(p,key):
    return read_vector(p,export_bytes(p,key+'_GEN_VARIABLE'),'RelativeLocation')

def verify(files,out,uid,edit,settings=None,project=None):
    edit=dict(edit,mounts=edit.get('mounts',{}))
    original=package(files,'CAR_Hamster')[1]
    car=package(out,'CAR_'+uid)[1]
    for label,key in CONTROLS.items():
        if label not in edit['mounts']:continue
        assert math.dist(position(car,key),edit['mounts'][label])<.001,label
    if 'Handbrake' in edit['mounts']:
        def delta(p):return [x-y for x,y in zip(position(p,BASE),position(p,'meshHandbrake'))]
        assert math.dist(delta(car),delta(original))<.001
    for k in TRIM:
        if ('Shifter' if k=='meshGearStick' else 'Handbrake') in edit['mounts']:
            data=export_bytes(car,k+'_GEN_VARIABLE')
            flag=property_list(car,data)[0].get('bVisible')
            assert not flag or data[flag.start+24]
    label='SM_Car_'+uid+'_Body'
    p=package(out,label)[1]
    if 'Radio' in edit['mounts']:
        def offset(body,car):
            point=next(read_vector(body,d,'RelativeLocation') for n,_,d in sockets(body) if n=='socCassette')
            return [x-y for x,y in zip(point,position(car,'childMagnitola'))]
        assert math.dist(offset(p,car),offset(package(files,'SM_Car_Hamster_Body')[1],original))<.001
    def key(k,t):return k,tuple(sorted(tuple(struct.unpack('<f',struct.pack('<f',x))[0] for x in v[0]) for v in t))
    expected=Counter(key(k,f) for k,f in geometry(edit))
    if edit.get('trunk'):
        # Reconstruct the original fitted shell from the saved project. The
        # cooked body now contains the lining and must not be used as its input.
        from studio import PARTS,mesh_label,prepare_geometry
        from types import SimpleNamespace
        import tempfile,base64
        orig={k:body_triangles(package(files,mesh_label('Hamster',k))[1],mesh_label('Hamster',k)) for k in PARTS}
        groups={}
        s=settings or {}
        if project:
            data=json.loads(project.read_text(encoding='utf8'))
            state=data.get('state',data)
            s=state['settings']
            obj=SimpleNamespace(cache={},image=bool(s.get('skin') or state.get('skin')),orig=orig,
                                texture_on=SimpleNamespace(get=lambda:True))
            with tempfile.TemporaryDirectory() as folder:
                parts=state['parts']
                for k,item in parts.items():
                    if k in data.get('media',{}):
                        src=Path(folder)/(k+'.'+item['ext'])
                        src.write_bytes(base64.b64decode(data['media'][k][1].split(',')[-1]))
                        item['path']=str(src)
                groups,_=prepare_geometry(obj,files,parts,s)
        body=groups.get('Body',orig['Body'])
        t=edit['trunk']
        plan=cargo_trim.fit(body,t,cargo_trim.axle(files,s),cargo_trim.closures(groups,s),s.get('dropGate'))
        expected.update(key(2,f) for f in cargo_trim.sheets(plan,t))
    actual=Counter(key(k,f) for k,faces in body_triangles(p,label).items() for f in faces)
    # Positions in the cooked mesh are stored as single precision.
    assert not expected-actual,(len(expected-actual),next(iter(expected-actual)))
    print(uid,sum(expected.values()),'generated faces and',len(edit['mounts']),'placements verified')

if __name__=='__main__':
    files=stock_assets(Path(sys.argv[1]))
    label='SM_Car_Hamster_Body'
    body=body_triangles(package(files,label)[1],label)
    layout={'drop':0}
    edits={}
    top=editor(body,files,layout,edits,'trunk')
    assert top['count']>0
    floor=editor(body,files,layout,{'trunk':dict(edits['trunk'],floorOnly=True)},'trunk')
    assert 0<floor['count']<top['count']
    for view in ('Side','Rear opening'):
        assert editor(body,files,layout,edits,'trunk',trunk_view=view)['count']==top['count']
    snap=editor(body,files,layout,edits)
    radio=editor(body,files,layout,edits,click=snap['origin'])
    assert radio['pos']==snap['pos']
    edits.update(name='BARON 17',letter=[5,.7,15])
    editor(body,files,layout,edits,selected=BADGE)
    original=len(body[2])
    for _ in range(2):decorate({},body,dict(interior=edits))
    assert len(body[2])==original
    out=compile_car(files,'Hamster','VWTEST017',{},dict(interior=edits))
    verify(files,out,'VWTEST017',edits)
    for filename in sys.argv[2:]:
        out=read_pak(Path(filename))
        m=json.loads(next(v for k,v in out.items() if k.startswith(ROOT+'VWManifest/')))
        project=next((Path(filename).with_suffix(ext) for ext in ('.vwproject','.utsvehicle')
                      if Path(filename).with_suffix(ext).is_file()),None)
        verify(files,out,m['uid'],m['settings']['interior'],m['settings'],project)
