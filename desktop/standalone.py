from workshop import *
from motion import generate
from fitting import inactive_doors,cabin_layout,DOOR_LABELS,CABIN_MODES,CABIN_LABELS
from PakKit import read_base_assets
from VehicleEdits import rename_asset,patch_windshield_item,attach_factory_wheels
from VehicleHotkey import bind_vehicle,factory_entry,loadout_entry,graph_script
from Build_SIERRA import sockets,read_vector,add_collision_boxes
from Handling import wheel_templates
from CookedEdits import Graph
import re,json,uuid
PAKS=BASE.parent/'UnderTheSandREDUX/Content/Paks'
STOCK='UnderTheSandREDUX-WindowsNoEditor.pak'
from Build_SIERRA import property_tag
ROOT='UnderTheSandREDUX/Content/'
GLASS='SM_Item_Windshield_Hamster'
SKIN={'MAT_':'PolygonFarm/Materials/Mat_PolygonFarm_01_A',
      'T_':'PolygonFarm/Textures/T_PolygonFarm_01_A_clean'}

def stock_assets(path):
    """Read only the vehicle, its interactive panels and skin templates."""
    doors='_ITEMS/Doors/Hamster/'
    stems=['_CARS/Hamster/CAR_Hamster','_CARS/Hamster/Meshes/SM_Car_Hamster_Body',
           '_ITEMS/Windshield/Meshes/'+GLASS,*SKIN.values()]
    for side in ('FrontLeft','FrontRight','RearLeft','RearRight'):
        stems.extend([doors+'ITEM_CarDoor_Hamster'+side,doors+'Meshes/SM_Car_Hamster_Door'+side])
    stems.extend(doors+x for x in ('ITEM_CarHood_Hamster','ITEM_CarTrunkDoor_Hamster',
                                   'Meshes/SM_Car_Hamster_Hood','Meshes/SM_Car_Hamster_DoorTrunk'))
    required={ROOT+x+ext:None for x in stems for ext in ('.uasset','.uexp')}
    required[ROOT+SKIN['T_']+'.ubulk']=None
    from fitting import Assets,DONORS
    from engine_bay import POWER
    extras=DONORS|set(POWER.values())
    data=read_base_assets(path,required,select=lambda k:k.endswith(('.uasset','.uexp')) and Path(k).stem in extras)
    result=Assets({k:v for k,v in data.items() if Path(k).stem not in POWER.values()})
    result.power={k:v for k,v in data.items() if Path(k).stem in POWER.values()}
    return result

def remap(p,paths):
    # Rename only cloned packages. The suspension and gas tank still use stock assets.
    for source,target in paths.items():
        rename_asset(p,'/Game/'+source,'/Game/'+target)
    for source,target in paths.items():
        rename_asset(p,leaf(source),leaf(target))

def identify(p,uid):
    p.append_names(['Tags','NameProperty','ArrayProperty',uid])
    default='Default__CAR_Hamster_C'
    data=export_bytes(p,default)
    if 'Tags' in property_list(p,data)[0]:raise ValueError('Unexpected stock vehicle tags')
    tag=property_tag(p,'Tags','ArrayProperty',pack('i',1)+p.fname(uid),p.fname('NameProperty'))
    replace_export(p,default,tag+data)
    # A custom car must not trigger the Hamster discovery achievement.
    found=export_bytes(p,'ImFound')
    if unpack('ii',found,24)!=(18,14) or found[42:46]!=b'\x16\x04\x0b\x53':
        raise ValueError('Unexpected discovery callback in stock vehicle')
    replace_export(p,'ImFound',found[:24]+pack('ii',3,3)+b'\x04\x0b\x53'+found[46:])

def put(out,stem,p):
    out[stem+'.uasset']=bytes(p.header)
    out[stem+'.uexp']=bytes(p.exports)
def merge(paks,uid,key,out,active):
    labels=['BP_Hero','Vehicle_DemoBase','_ITEM_Windshield_parent']
    stock=read_base_assets(paks/STOCK,{},select=lambda k:Path(k).stem in labels and k.endswith(('.uasset','.uexp')))
    current=dict(stock)
    used=[]
    if key not in ('F7','F6','F8','F5','F9','F4','F3'):raise ValueError('Unsupported shortcut')
    if active:
        def priority(p):
            m=re.search(r'_(\d+)_P.pak$',p.name)
            return (int(m[1]) if m else 0,p.name)
        for path in sorted(paks.rglob('*_P.pak'),key=priority):
            f=read_pak(path)
            if any('/car_'+uid.lower()+'.uasset' in k.lower() for k in f):raise ValueError('Vehicle ID already installed. Remove the previous export before rebuilding.')
            if any('/VWManifest/' in k and k.endswith('/'+key+'.json') for k in f):raise ValueError('Select a different shortcut')
            if stock.keys() & f.keys():
                current.update({k:v for k,v in f.items() if k in stock})
                used.append(path.name)
    hero,h=package(current,labels[0]);base,b=package(current,labels[1]);wind,w=package(current,labels[2])
    orig=package(stock,labels[1])[1]
    factory,added=factory_entry(b,orig)
    loadout=loadout_entry(b,orig)
    wheels=Graph(b,"Vehicle_DemoBase",graph_script(b,orig,45083))
    attach_factory_wheels(wheels)
    if wheels.program.vm:wheels.finish()
    vehicle='/Game/_CARS/'+uid+'/CAR_'+uid
    bind_vehicle(h,package(stock,labels[0])[1],vehicle,factory,loadout,(key,key),uid)
    prev=unpack('I',w.exports,2553)[0]
    assert w.exports[2552]==6
    struct.pack_into('<I',w.exports,2553,0x8ea)
    patch_windshield_item(w,[(vehicle,'/Game/_CARS/'+uid+'/Meshes/SM_Car_'+uid+'_Windshield')])
    pos=w.exports.rindex(pack('BI',6,0x8ea)+b'\x53')
    struct.pack_into('<I',w.exports,pos+1,prev)
    put(out,hero,h);put(out,base,b);put(out,wind,w)
    return used
def texture(p,name,delta):
    data=export_bytes(p,name);i=data.index(b'PF_DXT1\0')
    def adjust(at):struct.pack_into('<Q',data,at,unpack('Q',data,at)[0]+delta)
    adjust(i-24);at=i+16
    for _ in range(unpack('I',data,i+12)[0]):
        _,flags,size,_,offset=unpack('IIIIQ',data,at)
        if flags==72:adjust(at+16)
        at+=36+(size if flags==72 else 0)
    replace_export(p,name,data)
def tune(p,settings):
    for label in p.names:
        if label.startswith(('meshBrakePad','meshSuspension')) and label.endswith('_GEN_VARIABLE'):
            d=export_bytes(p,label);v=read_vector(p,d,'RelativeLocation')
            if v:
                pos=wheel(v,'F' if v[0]>0 else 'R',settings)
                struct.pack_into('<fff',d,property_list(p,d)[0]['RelativeLocation'].value,*pos)
                replace_export(p,label,d)
    default='Default__CAR_Hamster_C'
    d=export_bytes(p,default);fields=property_list(p,d)[0];gears=fields['Gears'];at=gears.value+53
    for _ in range(unpack('i',d,gears.value)[0]):
        tags,at=property_list(p,d,at,gears.end);at+=8
        for k in ('MinTorque','MaxTorque','StartSpeed','EndSpeed','UpShift','DownShift'):
            if k not in tags:continue
            factor=settings.get('Torque' if 'Torque' in k else 'GearSpeed',100)/100
            t=tags[k];assert t.kind=='FloatProperty'
            struct.pack_into('<f',d,t.value,unpack('f',d,t.value)[0]*factor)
    assert at==gears.end
    replace_export(p,default,d)
    if settings.get('Mass',100)!=100:
        d=export_bytes(p,'VehicleMesh');inst=property_list(p,d)[0]['BodyInstance']
        tag=property_list(p,d,inst.value,inst.end)[0]['MassInKgOverride']
        struct.pack_into('<f',d,tag.value,unpack('f',d,tag.value)[0]*settings['Mass']/100)
        replace_export(p,'VehicleMesh',d)
    for corner,name in wheel_templates(p).items():
        d=export_bytes(p,name);tags=property_list(p,d)[0]
        for k in ('SpringStrength','ShockAbsorption','BrakePressure','MaxSteeringAngle','WheelTravel'):
            factor=settings.get(k,100)/100
            if factor==1 or k not in tags:continue
            t=tags[k];assert t.kind=='FloatProperty'
            struct.pack_into('<f',d,t.value,unpack('f',d,t.value)[0]*factor)
        drive=settings.get('drive','Default')
        if drive!='Default':
            value=int(drive=='AWD' or drive[0]==corner[0])
            if 'isDrivingWheel' in tags:d[tags['isDrivingWheel'].start+24]=value
            else:
                from Build_SIERRA import property_tag
                d=property_tag(p,'isDrivingWheel','BoolProperty',b'',bytes([value]))+d
        t=tags['RelativeLocation']
        if len(d)!=len(export_bytes(p,name)):t=property_list(p,d)[0]['RelativeLocation']
        xyz=wheel(unpack('fff',d,t.value),corner,settings)
        struct.pack_into('<fff',d,t.value,*xyz)
        replace_export(p,name,d)
def wheel(v,c,s):
    x,y,z=v
    return x+s.get('Wheelbase',0)*(.5 if c[0]=='F' else -.5),y+s.get('Track',0)*(.5 if y>0 else -.5),z+s.get('Height',0)
DOOR_SOCKETS=dict(DoorFrontLeft='socDoorLeft',DoorFrontRight='socDoorRight',
                  DoorRearLeft='socDoorLeft_Rear',DoorRearRight='socDoorRight_Rear')


def door_sequence(p,disabled):
    """Keep graph size and all VM addresses fixed. Change only the factory sequence."""
    if not disabled:return
    name='ExecuteUbergraph_CAR_Hamster'
    data=export_bytes(p,name)
    # The six stock blocks end with PopExecutionFlow. Five addresses are
    # stacked in reverse order, followed by fallthrough to the driver's door.
    targets=[40,454,868,1282,1696,2110]
    labels=['Door_Hamster'+side for side in ('FrontLeft','FrontRight','RearLeft','RearRight')]
    labels+=['Hood_Hamster','TrunkDoor_Hamster']
    start=3103
    pushes=b''.join(pack('BI',0x4c,t) for t in targets[:0:-1])
    if unpack('ii',data,start-8)!=(4190,5670) or data[start+23:start+48]!=pushes:
        raise ValueError('Unrecognized Hamster door sequence')
    for i,label in enumerate(labels):
        base=start+48+i*522
        if data[base+521]!=0x4d or data[base+103:base+108]!=pack('Bi',0x20,p.ref('ITEM_Car'+label+'_C')):
            raise ValueError('Unexpected factory panel block '+label)
    active=targets[:4-len(disabled)]+targets[4:]
    code=b''.join(pack('BI',0x4c,t) for t in active[:0:-1])+pack('BI',0x06,active[0])
    data[start+23:start+48]=code.ljust(25,bytes([0x0b]))
    replace_export(p,name,data)


def fit_cabin(p,layout,mode,edit=None):
    from interior import CONTROLS,BASE,TRIM,xyz
    from Build_SIERRA import property_tag
    drop=layout['drop']
    mounts=(edit or {}).get('mounts',{})
    targets={v:xyz(mounts[k]) for k,v in CONTROLS.items() if k in mounts}
    def stock(component):
        return read_vector(p,export_bytes(p,component+'_GEN_VARIABLE'),'RelativeLocation')
    if 'meshHandbrake' in targets:
        targets[BASE]=[a+b-c for a,b,c in zip(targets['meshHandbrake'],stock(BASE),stock('meshHandbrake'))]
    radio=targets.get('childMagnitola')
    shift=[a-b for a,b in zip(radio,stock('childMagnitola'))] if radio else [0,0,-drop*.7]
    if not targets and not drop and not layout['trim']:return shift
    for component in ('armInside','childSunVisorLeft','childSunVisorRight',*CONTROLS.values(),BASE):
        if component not in targets:
            if not layout['trim'] and not drop:continue
            if component=='childPedalModule':continue
        label=component+'_GEN_VARIABLE'
        data=export_bytes(p,label)
        tags=property_list(p,data)[0]
        if component in targets:
            if 'RelativeLocation' not in tags:raise ValueError('Missing mount '+component)
            struct.pack_into('<fff',data,tags['RelativeLocation'].value,*targets[component])
            if component in TRIM and 'bVisible' in tags:data[tags['bVisible'].start+24]=1
        elif component.startswith('childSunVisor'):
            # Clear both references so a child actor cannot recreate the visor.
            for field in ('ChildActorClass','ChildActorTemplate'):
                tag=tags[field]
                if tag.end-tag.value!=4:raise ValueError('Unsupported visor component')
                struct.pack_into('<i',data,tag.value,0)
        elif component in TRIM:
            if mode!='minimal':continue
            if 'bVisible' in tags:data[tags['bVisible'].start+24]=0
            else:data=property_tag(p,'bVisible','BoolProperty',b'',bytes([0]))+data
        else:
            pos=read_vector(p,data,'RelativeLocation')
            if not pos:raise ValueError('Missing cabin location for '+component)
            delta=drop if component=='armInside' else drop*.7
            struct.pack_into('<f',data,tags['RelativeLocation'].value+8,pos[2]-delta)
        replace_export(p,label,data)
    return shift


def compile_car(files,car,uid,groups,settings):
    if not re.fullmatch('VW[A-Z0-9]{6,16}',uid):raise ValueError('Use VW followed by 6 to 16 uppercase letters or digits')
    if car not in names:raise ValueError('Select the stock Hamster base')
    disabled=inactive_doors(settings)
    layout=cabin_layout(groups,settings)
    groups={k:v for k,v in groups.items() if k not in disabled}
    out={}
    generated=generate(groups,settings.get('autoCollision','Stock'),settings.get('sockets'),settings.get('fit'),files)
    from interior import decorate
    edit=settings.get('interior',{})
    if edit.get('name') or edit.get('trunk') or settings.get('engineBay') or any('outline' in v for v in settings.get('fit',{}).values()):
        name=mesh_label(car,'Body')
        import engine_bay
        stock=groups.get('Body') or body_triangles(package(files,name)[1],name)
        groups=engine_bay.decorate(files,decorate(groups,stock,settings,files),stock,settings,groups)
    if settings.get('skin'):custom_atlas(files,out,uid,settings['skin'])
    paths={}
    for k in files:
        if not k.endswith('.uasset'):continue
        source=k[len(ROOT):-7]
        if source in SKIN.values():continue
        if 'Hamster' not in source:raise ValueError('Unexpected vehicle asset: '+source)
        paths[source]=source.replace('Hamster',uid)
        if leaf(source)==GLASS:paths[source]=f'_CARS/{uid}/Meshes/SM_Car_{uid}_Windshield'
    # Resolve the radio displacement before editing its cassette socket.
    for source,target in sorted(paths.items(),key=lambda item:leaf(item[0])!='CAR_Hamster'):
        label=leaf(source)
        _,p=package(files,label)
        if label=='CAR_Hamster':
            door_sequence(p,disabled)
            cassette=fit_cabin(p,layout,settings.get('cabin','stock'),edit)
            tune(p,settings)
            identify(p,uid)
        if label.startswith('SM_'):
            part='Windshield' if label==GLASS else label.split('_',3)[-1]
            if part=='Body':
                if disabled:
                    from Build_SIERRA import remove_mesh_sockets
                    mounts={DOOR_SOCKETS[k] for k in disabled}
                    if remove_mesh_sockets(p,label,mounts)!=mounts:raise ValueError('Missing stock door mounts')
                for n,start,d in sockets(p):
                    v=read_vector(p,d,'RelativeLocation')
                    if not v:continue
                    if n.startswith('Wheel'):v=wheel(v,n[-2:],settings)
                    v=settings.get('sockets',{}).get(n,v)
                    if n=='socCassette':v=[a+b for a,b in zip(v,cassette)]
                    if n=='socSteeringWheel':
                        v=[v[0],v[1],v[2]-layout['drop']*.7]
                    struct.pack_into('<fff',p.exports,start+property_list(p,d)[0]['RelativeLocation'].value,*v)
                    if n in ('socEngine','socAccum','socRadiator') and n in settings.get('rotations',{}):
                        tag=property_list(p,d)[0]['RelativeRotation']
                        struct.pack_into('<fff',p.exports,start+tag.value,*settings['rotations'][n])
                if 'collision' in settings and part not in generated:replace_boxes(p,settings['collision'])
                if settings.get('boxes'):add_collision_boxes(p,settings['boxes'])
            if part in generated:
                manual=(settings.get('collision',[])+settings.get('boxes',[])) if part=='Body' else []
                fit_collision(p,generated[part],manual)
            if part in groups:
                g=dict(groups[part]);mats=[]
                count=len(mesh_info(p,label)[4])
                if 99 in g:
                    g[count]=g.pop(99)
                    mats=[(count,'/Game/_CARS/'+uid+'/Materials/MAT_'+uid+'Skin','Material')]
                if max(g)>=count+len(mats):raise ValueError('Unsupported material on '+part)
                render(p,label,g,mats)
        remap(p,paths)
        if label.startswith('SM_') and 'BodySetup' in p.names:fix_physics_bulk_offset(p)
        put(out,ROOT+target,p)
    if settings.get('collisionParts'):
        from vehicle_collision import apply_overrides
        apply_overrides(out,uid,settings)
    return out
def export(files,car,uid,groups,settings,dest,paks=PAKS):
    out=compile_car(files,car,uid,groups,settings)
    key=settings.get('key','F7')
    used=merge(paks,uid,key,out,settings.get('active',False))
    manifest={k:v for k,v in settings.items() if k!='skin'}
    if manifest.get('engineBay'):
        manifest['engineBay']={k:v for k,v in manifest['engineBay'].items() if k!='source'}
    out['UnderTheSandREDUX/Content/VWManifest/'+uid+'/'+key+'.json']=json.dumps(dict(uid=uid,settings=manifest,mods=used)).encode()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path=Path(tmp)/'check.pak';path.write_bytes(make_patch_pak(out))
        f=read_pak(path);assert f==out
        originals={'/Game/'+k[len(ROOT):-7] for k in files if k.endswith('.uasset') and 'Hamster' in k}
        for k in f:
            if not k.endswith('.uasset'):continue
            label=Path(k).stem;p=package(f,label)[1]
            if uid in k:
                if originals.intersection(p.imports):raise ValueError('Unconverted stock reference in '+label)
                if label.startswith('SM_Car_'):read_lod(p,label)
        car_pkg=package(f,'CAR_'+uid)[1]
        defaults=export_bytes(car_pkg,'Default__CAR_'+uid+'_C')
        tag=property_list(car_pkg,defaults)[0]['Tags']
        assert car_pkg.fname(uid) in defaults[tag.value:tag.end]
        refs={'UnderTheSandREDUX/Content/'+n[6:]+'.uasset' for k in f if uid in k and k.endswith('.uasset') for n in package(f,Path(k).stem)[1].imports if n.startswith('/Game/')}
        needed=refs-f.keys()
        missing=needed-read_base_assets(paks/STOCK,{},optional_paths=needed).keys()
        if missing:raise ValueError('Missing vehicle references: '+str(missing))
        assert ('/Game/_CARS/'+uid+'/CAR_'+uid).encode() in package(f,'BP_Hero')[1].exports
        os.replace(path,dest)
    return used
def boxes(p):
    d=export_bytes(p,'BodySetup');agg=property_list(p,d)[0]['AggGeom']
    t=property_list(p,d,agg.value,agg.end)[0].get('BoxElems')
    if t is None:return []
    at=t.value+53;items=[]
    for _ in range(unpack('I',d,t.value)[0]):
        tags,at=property_list(p,d,at,t.end);at+=8
        xyz=lambda k:list(unpack('fff',d,tags[k].value)) if k in tags else [0,0,0]
        items.append([xyz('Center'),[unpack('f',d,tags[k].value)[0] for k in 'XYZ'],xyz('Rotation')])
    assert at==t.end
    return items
def fit_collision(p,generated,manual):
    # Keep the indexed PhysX streams intact. Disable the original shapes
    # only on parts for which replacement boxes are being written.
    p.append_names(['ECollisionEnabled::NoCollision'])
    d=export_bytes(p,'BodySetup')
    agg=property_list(p,d)[0]['AggGeom']
    hull=property_list(p,d,agg.value,agg.end)[0].get('ConvexElems')
    if hull:
        at=hull.value+53
        for _ in range(unpack('I',d,hull.value)[0]):
            tags,at=property_list(p,d,at,hull.end);at+=8
            flag=tags['CollisionEnabled']
            if flag.end-flag.value!=8:raise ValueError('Unsupported collision flags')
            d[flag.value:flag.end]=p.fname('ECollisionEnabled::NoCollision')
            d[tags['bContributeToMass'].start+24]=0
        if at!=hull.end:raise ValueError('Invalid hull array')
        replace_export(p,'BodySetup',d)
    from Build_SIERRA import use_simple_for_traces
    use_simple_for_traces(p)
    replace_boxes(p,generated+manual)
    # Generated shapes replace the mass-bearing hulls. Extra manual boxes
    # retain the editor's non-mass-bearing behavior.
    d=export_bytes(p,'BodySetup')
    agg=property_list(p,d)[0]['AggGeom']
    t=property_list(p,d,agg.value,agg.end)[0]['BoxElems']
    at=t.value+53
    for _ in generated:
        tags,at=property_list(p,d,at,t.end);at+=8
        d[tags['bContributeToMass'].start+24]=1
    replace_export(p,'BodySetup',d)
    if len(boxes(p))!=len(generated)+len(manual):raise ValueError('Collision round trip failed')

def replace_boxes(p,items):
    d=export_bytes(p,'BodySetup');agg=property_list(p,d)[0]['AggGeom']
    t=property_list(p,d,agg.value,agg.end)[0].get('BoxElems')
    if t is None:
        if items:add_collision_boxes(p,items)
        return
    del d[t.start:t.end]
    struct.pack_into('<I',d,agg.start+16,agg.end-agg.value-(t.end-t.start))
    replace_export(p,'BodySetup',d)
    if items:add_collision_boxes(p,items)
def custom_atlas(files,out,uid,path):
    from PIL import Image
    im=Image.open(path).convert('RGB')
    paths={src:f'_CARS/{uid}/Materials/{prefix}{uid}Skin' for prefix,src in SKIN.items()}
    for prefix,src in SKIN.items():
        stem,p=package(files,leaf(src))
        size=len(p.header)
        remap(p,paths)
        target=ROOT+paths[src]
        if prefix=='T_':
            name=prefix+uid+'Skin';texture(p,name,len(p.header)-size)
            d=export_bytes(p,name);blob=bytearray(files[stem+'.ubulk'])
            i=d.index(b'PF_DXT1\0');at=i+16
            for _ in range(unpack('I',d,i+12)[0]):
                _,flags,num,_,offset=unpack('IIIIQ',d,at)
                dim=at+24+(num if flags==72 else 0)
                w,h,_=unpack('III',d,dim)
                buf=io.BytesIO();im.resize((max(4,w),max(4,h))).save(buf,format='DDS',pixel_format='DXT1')
                block=buf.getvalue()[128:]
                if len(block)!=num:raise ValueError('DXT1 texture compression requires a newer Pillow. Upgrade with python -m pip install -U Pillow.')
                if flags==72:d[at+24:dim]=block
                else:blob[offset:offset+num]=block
                at=dim+12
            replace_export(p,name,d);out[target+'.ubulk']=bytes(blob)
        put(out,target,p)


