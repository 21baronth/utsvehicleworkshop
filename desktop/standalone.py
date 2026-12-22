from workshop import *
from motion import generate
import panel_builder
from fitting import inactive_doors,fixed_doors,weld_doors,cabin_layout,DOOR_LABELS,CABIN_MODES,CABIN_LABELS
from PakKit import read_base_assets
from VehicleEdits import rename_asset,patch_windshield_item,attach_factory_wheels
from VehicleHotkey import bind_vehicle,factory_entry,loadout_entry,graph_script
from Build_SIERRA import sockets,read_vector,add_collision_boxes
from Handling import wheel_templates
from CookedEdits import Graph
import hatch_state
from vehicle_book import register_workshop
import re,json,uuid
PAKS=BASE.parent/'UnderTheSandREDUX/Content/Paks'
STOCK='UnderTheSandREDUX-WindowsNoEditor.pak'
from Build_SIERRA import property_tag
ROOT='UnderTheSandREDUX/Content/'
GLASS='SM_Item_Windshield_Hamster'
HOOD_PARENT='_ITEM_CarHood_parent'
PANEL_PARENTS={HOOD_PARENT,hatch_state.PARENT}
SKIN={'MAT_':'PolygonFarm/Materials/Mat_PolygonFarm_01_A',
      'T_':'PolygonFarm/Textures/T_PolygonFarm_01_A_clean'}

# Explicit OBJ material names can reference the game's own UV atlases.
# Virtual slots are resolved per mesh because the hood lacks a glass slot.
NATIVE={'mat_carpaint':0,'m_glass_shattered_04':1,'mat_carheadlight':3,
        'mat_carblinklight':4,'mat_carbackdrive':5,'mat_carbrakelight':6,
        'mat_polygonstreetracer_01_a':96,'mat_polygonfarm_01_a':97,'mat_metal':98}
STREET='PolygonStreetRacer/Texture/T_PolygonStreetRacer_01_A'
EXTRA_MATERIALS={97:'/Game/'+SKIN['MAT_'],98:'/Game/_EFFECTS/Materials/Materials/MAT_Metal'}

def native_color(files,slot,triangle):
    if slot==98:return '#aab3b9'
    # Sample DXT1 directly so the browser needs no imaging dependency for stock trim.
    if slot not in files.atlases:return '#78878a'
    width,height,data,offset=files.atlases[slot]
    x,y=[int(sum(v[2][axis] for v in triangle)*size/3)%size for axis,size in enumerate((width,height))]
    a,b,indices=unpack('HHI',data,offset+8*((y//4)*(width//4)+x//4))
    index=(indices>>(2*(4*(y%4)+x%4)))&3
    def rgb(n):return ((n>>11)*255//31,((n>>5)&63)*255//63,(n&31)*255//31)
    c,d=rgb(a),rgb(b)
    if index<2:color=(c,d)[index]
    elif a<=b:color=tuple((u+v)//2 for u,v in zip(c,d)) if index==2 else (0,0,0)
    else:color=tuple(((4-index)*u+(index-1)*v)//3 for u,v in zip(c,d))
    return '#%02x%02x%02x'%color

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
    from placement import GLASS_MODELS
    from socket_preview import MESHES
    wind=set(GLASS_MODELS.values())
    def tire_file(key):
        return '/_ITEMS/Wheels/' in key and key.rsplit('/',1)[-1].startswith(('ITEM_WheelTire_','SM_Item_WheelTire_'))
    from game_preview import EXTRAS
    extras=EXTRAS|MESHES|wind|DONORS|PANEL_PARENTS|set(POWER.values())|set(CAP_MESHES.values())
    street_files={ROOT+STREET+ext for ext in ('.uexp','.ubulk')}
    data=read_base_assets(path,required,select=lambda k:(k.endswith(('.uasset','.uexp')) and (Path(k).stem in extras or tire_file(k))) or k in street_files)
    # Preview-only meshes never enter the export package or the donor library.
    guides={k:data.pop(k) for k in list(data) if Path(k).stem in MESHES}
    # Keep the tire available to tire_fit.measure as well as the assembled preview.
    guides.update({k:v for k,v in data.items() if Path(k).stem in EXTRAS})
    import tire_fit
    result=Assets({k:v for k,v in data.items() if k not in guides and Path(k).stem not in PANEL_PARENTS and not tire_file(k) and k not in street_files and Path(k).stem not in POWER.values() and Path(k).stem not in CAP_MESHES.values() and Path(k).stem not in wind})
    # The spoiler's mesh and item blueprint share a filename.
    result.guide_assets={k:v for k,v in guides.items() if Path(k).stem!='ITEM_Spoiler_1' or '/Meshes/' in k}
    result.tires=tire_fit.measure(data,package(result,'CAR_Hamster')[1])
    # The attachment sockets are inboard of the simulated hubs. Frame dimensions
    # and named-wheel assembly must use the same centers as Fit wheel arches.
    from wheel_arch import stock_mounts
    hubs=stock_mounts(result)
    layout=result.layouts['Hamster']
    layout['socketTrack']=layout['track']
    layout['socketBase']=layout['wheelbase']
    layout.update(track=hubs['FR'][1]-hubs['FL'][1],wheelbase=hubs['FL'][0]-hubs['RL'][0])
    result.library.update({k:v for k,v in data.items() if Path(k).stem in wind or Path(k).stem in PANEL_PARENTS})
    result.caps={}
    for donor,label in CAP_MESHES.items():
        result.caps[donor]=body_triangles(package(data,label)[1],label)[0]
    result.atlases={}
    for slot,stem in [(96,STREET),(97,SKIN['T_'])]:
        source=ROOT+stem
        d=data.get(source+'.uexp',b'')
        i=d.find(b'PF_DXT1'+bytes(1))
        if i<0 or source+'.ubulk' not in data:continue
        _,flags,size,_,offset,w,h=unpack('IIIIQII',d,i+16)
        blob=data[source+'.ubulk']
        if flags!=72 and w*h==2*size and w%4==h%4==0 and offset+size<=len(blob):
            result.atlases[slot]=(w,h,blob,offset)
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
def workshop_archive(path,uid):
    return re.fullmatch(r'UnderTheSand_Workshop_'+re.escape(uid)+r'_\d+_P\.pak',
                        path.name,re.I) is not None


def collision_grab(header):
    return b'UTfinal\0' in header and b'BoxTraceSingleForObjects\0' in header


def merge(paks,uid,key,out,active):
    labels=['BP_Hero','Vehicle_DemoBase','_ITEM_Windshield_parent']
    stock=read_base_assets(paks/STOCK,{},select=lambda k:Path(k).stem in labels and k.endswith(('.uasset','.uexp')))
    current=dict(stock)
    used=[]
    grab_source=None
    hero_source=None
    hero_key=ROOT+'_HERO/BP_Hero.uasset'
    if key not in ('F7','F6','F8','F5','F9','F4','F3'):raise ValueError('Unsupported shortcut')
    if active:
        def priority(p):
            m=re.search(r'_(\d+)_P.pak$',p.name)
            return (int(m[1]) if m else 0,p.name)
        for path in sorted(paks.rglob('*_P.pak'),key=priority):
            f=read_pak(path)
            if workshop_archive(path,uid) and any(k.startswith(ROOT+'VWManifest/'+uid+'/') for k in f):
                # Rebuild a revision without inheriting its previous Blueprint overrides.
                continue
            if any('/car_'+uid.lower()+'.uasset' in k.lower() for k in f):raise ValueError('Vehicle ID already installed in '+path.name)
            if any('/VWManifest/' in k and k.endswith('/'+key+'.json') for k in f):raise ValueError('Select a different shortcut')
            if hero_key in f:
                hero_source=path.name
                if 'BaronsUnderTheTweaksAndFixes' in path.name and collision_grab(f[hero_key]):
                    grab_source=path.name
            if stock.keys() & f.keys():
                current.update({k:v for k,v in f.items() if k in stock})
                used.append(path.name)
    if grab_source and not collision_grab(current[hero_key]):
        raise ValueError(f'{hero_source} overrides the grab fix in {grab_source}. Update or move the conflicting PAK before exporting.')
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
def fuel_mount(p):
    return list(read_vector(p,export_bytes(p,'childGasTank_GEN_VARIABLE'),'RelativeLocation'))

# The Pickup fuel door pivots at its front edge. Keep the editable socket
# centered on the filler recess so changing the donor does not shift the hole.
CAP_MESHES={'Hamster':'SM_Car_Hamster_GasCap','Pickup':'SM_Car_GasTankCap'}
FUEL_CAPS=tuple(CAP_MESHES)
PICKUP_CAP_SCALE=(0.60158819,0.38553312,0.68992007)
PICKUP_CAP_OFFSET=(11.6373,-0.2604,-0.2204)

def fuel_origin(center,donor):
    if donor not in FUEL_CAPS:raise ValueError('Unknown fuel cap donor')
    if donor=='Pickup':return tuple(c+d for c,d in zip(center,PICKUP_CAP_OFFSET))
    return center

def preview_fuel_cap(files,settings):
    donor=settings.get('fuelCap','Hamster')
    pivot=fuel_origin(settings['sockets']['socFuelCap'],donor)
    scale=PICKUP_CAP_SCALE if donor=='Pickup' else (1,1,1)
    def place(xyz):return tuple(x*s+d for x,s,d in zip(xyz,scale,pivot))
    return [tuple((place(p),n,uv) for p,n,uv in tri) for tri in files.caps[donor]]

def fit_fuel_cap(p,settings):
    donor=settings.get('fuelCap','Hamster')
    center=settings.get('sockets',{}).get('socFuelCap')
    if center is None and donor=='Hamster':return
    from Build_SIERRA import upsert_vector
    name='childGasTank_GEN_VARIABLE'
    d=export_bytes(p,name)
    pivot=fuel_origin(center if center is not None else fuel_mount(p),donor)
    upsert_vector(p,d,'RelativeLocation',pivot)
    if donor=='Pickup':
        # Reuse the stock Blueprint, its mesh, interaction volume and timeline.
        # Only the cloned vehicle changes. No global tank asset is overwritten.
        rename_asset(p,'BP_GasTank_Hamster','BP_CarGasTank')
        upsert_vector(p,d,'RelativeScale3D',PICKUP_CAP_SCALE)
    replace_export(p,name,d)

def tune(p,settings):
    fit_fuel_cap(p,settings)
    from mount_fit import fit_running_gear
    fit_running_gear(p,settings)
    from mount_fit import apply_component_fit
    apply_component_fit(p,settings)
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
            setting=settings.get(k,100)
            if k=='ShockAbsorption' and corner.startswith('R') and settings.get('rearDamping') is not None:
                setting=settings['rearDamping']
            if type(setting) not in (int,float) or not 1<=setting<=400:
                raise ValueError('Use 1 to 400 percent for '+k)
            factor=setting/100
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
    shift=s.get('AxleShift',0)
    if not -150<=shift<=150:raise ValueError('Axle shift limited to 150 cm')
    return x+shift+s.get('Wheelbase',0)*(.5 if c[0]=='F' else -.5),y+s.get('Track',0)*(.5 if y>0 else -.5),z+s.get('Height',0)
DOOR_SOCKETS=dict(DoorFrontLeft='socDoorLeft',DoorFrontRight='socDoorRight',
                  DoorRearLeft='socDoorLeft_Rear',DoorRearRight='socDoorRight_Rear')


PANEL_SOCKETS={**DOOR_SOCKETS,'Hood':'socHood','DoorTrunk':'socTrunkDoor'}

def door_sequence(p,disabled,lid_target=None):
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
    active=[t for k,t in zip(PANEL_SOCKETS,targets) if k not in disabled]
    if lid_target is not None:active.append(lid_target)
    # With every panel disabled the original block terminator returns to the caller.
    code=b''.join(pack('BI',0x4c,t) for t in active[:0:-1])
    if not active:code=bytes([0x4d])
    elif len(active)<len(targets) or active[0]!=targets[0]:code+=pack('BI',0x06,active[0])
    if len(code)>25:raise ValueError('Invalid factory panel dispatch size')
    data[start+23:start+48]=code.ljust(25,bytes([0x0b]))
    replace_export(p,name,data)


def fit_cabin(p,layout,mode,edit=None,camera=None,adjustments=None):
    from interior import CONTROLS,BASE,TRIM,xyz
    from Build_SIERRA import property_tag
    drop=layout['drop']
    mounts=(edit or {}).get('mounts',{})
    targets={v:xyz(mounts[k]) for k,v in CONTROLS.items() if k in mounts}
    def stock(component):
        return read_vector(p,export_bytes(p,component+'_GEN_VARIABLE'),'RelativeLocation')
    for label,offset in (adjustments or {}).items():
        key=CONTROLS[label]
        if key not in targets:targets[key]=[x+d for x,d in zip(stock(key),offset)]
    if 'meshHandbrake' in targets:
        targets[BASE]=[a+b-c for a,b,c in zip(targets['meshHandbrake'],stock(BASE),stock('meshHandbrake'))]
    if camera is not None and list(stock('armInside'))!=camera:targets['armInside']=camera
    if not targets and not drop and not layout['trim']:return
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


def panel_defaults(p,label,settings,lid=False):
    # Keep the item parent intact. Its own timeline drives the fitted mesh.
    if label=='ITEM_CarTrunkDoor_Hamster' and (lid or settings.get('dropGate')):
        key='Default__'+label+'_C'
        data=export_bytes(p,key)
        t=property_list(p,data)[0]['OpeningAngle']
        if t.kind!='FloatProperty':raise ValueError('Unsupported hatch animation')
        struct.pack_into('<f',data,t.value,-78 if lid else 90)
        if lid:
            p.append_names(['ToSocket','CanAttachTo_Sockets','NameProperty','ArrayProperty','socBedbox'])
            socket=p.fname('socBedbox')
            data=property_tag(p,'ToSocket','NameProperty',socket)+property_tag(
                p,'CanAttachTo_Sockets','ArrayProperty',pack('i',1)+socket,p.fname('NameProperty'))+data
        replace_export(p,key,data)
    if settings.get('rearHinges') and label in ('ITEM_CarDoor_HamsterRearLeft','ITEM_CarDoor_HamsterRearRight'):
        key='Default__'+label+'_C'
        data=export_bytes(p,key)
        t=property_list(p,data)[0].get('RotationDirection')
        sign=-1 if label.endswith('Left') else 1
        if t:
            if t.kind!='IntProperty':raise ValueError('Unsupported rear door animation')
            struct.pack_into('<i',data,t.value,sign)
        else:
            p.append_names(['RotationDirection','IntProperty'])
            data=property_tag(p,'RotationDirection','IntProperty',pack('i',sign))+data
        replace_export(p,key,data)


def spawn_lid(p,path,with_gate=True):
    # Reuse the stock factory block and its temporaries sequentially. Queue
    # the normal tailgate first, so even a rejected lid cannot suppress it.
    from CookedEdits import CORE,ENGINE
    from PakKit import raw
    name='ExecuteUbergraph_CAR_Hamster'
    _,_,start=p.export_entry(name)
    graph=Graph(p,'CAR_Hamster',start+3103)
    cls=leaf(path)+'_C'
    graph.imports([('Package',CORE,'/Game/'+path,None),
                   ('BlueprintGeneratedClass',ENGINE,cls,'/Game/'+path)],[])
    data=export_bytes(p,name)
    push=pack('BI',0x4c,2110)
    block=bytes(data[3103+2658:3103+3180])
    original=pack('Bi',0x20,p.ref('ITEM_CarTrunkDoor_Hamster_C'))
    if (with_gate and data[3126:3131] not in (push,pack('BI',0x06,2110))) or block.count(original)!=1 or block[-1]!=0x4d:
        raise ValueError('Unrecognized hatch factory block')
    entry=graph.end
    if with_gate:
        data[3126:3131]=pack('BI',data[3126],entry)
        replace_export(p,name,data)
    graph.program=raw((push if with_gate else b'')+block.replace(original,pack('Bi',0x20,p.ref(cls))),419 if with_gate else 414)
    graph.finish()
    return entry


def automatic_boxes(groups,settings,files,plan=None):
    """Keep the lining out of the outer shell fit and its mass calculation."""
    generated=generate(groups,settings.get('autoCollision','Stock'),settings.get('sockets'),settings.get('fit'),files)
    if 'Body' in generated and settings.get('modelCollision'):
        from mount_fit import fuel_clearance
        generated['Body']=fuel_clearance(generated['Body'],settings)
    trunk=settings.get('interior',{}).get('trunk')
    if 'Body' not in generated or not trunk:return generated,[]
    import cargo_trim
    if plan is None:
        plan=cargo_trim.fit(groups['Body'],trunk,cargo_trim.axle(files,settings),
                            cargo_trim.closures(groups,settings),settings.get('dropGate'))
    if trunk.get('omitFloor') and not trunk.get('floorOnly'):
        return generated,cargo_trim.collision_boxes(plan,trunk)
    from cargo_clearance import supports
    covered=supports(plan,generated['Body'],settings.get('collision',[])+settings.get('boxes',[]))
    return generated,cargo_trim.collision_boxes(plan,trunk,covered)

def panel_sources(groups,settings,files):
    """A stock project doesn't have a replacement mesh until a patch is applied."""
    if 'Body' in groups or not settings.get('builtPanels'):return groups
    result=dict(groups)
    for panel in settings['builtPanels']:
        k=panel['owner']
        if k in result or k not in panel_builder.OWNERS or k=='Bedbox' or not panel['visible'] or k in inactive_doors(settings):continue
        label=mesh_label('Hamster',k)
        result[k]=body_triangles(package(files,label)[1],label)
    return result

def preview_boxes(groups,settings,files):
    generated,trim=automatic_boxes(groups,settings,files)
    if trim:generated['Body'].extend(trim)
    for part,boxes in panel_builder.collisions(panel_sources(groups,settings,files),settings).items():
        generated.setdefault(part,[]).extend(boxes)
    return generated

def rear_hood_parent(files,out,uid,paths):
    # The hood timeline interpolates literal pitches, unlike the hatch's
    # OpeningAngle property. Give only this vehicle a separate animation.
    from motion import REAR_HOOD_ANGLE
    stem,p=package(files.library,HOOD_PARENT)
    name='ExecuteUbergraph_'+HOOD_PARENT
    data=export_bytes(p,name)
    lerp=pack('BfBf',0x1e,0.,0x1e,60.)
    if data.count(lerp)!=1:raise ValueError('Unsupported stock hood animation')
    struct.pack_into('<f',data,data.index(lerp)+len(lerp)-4,REAR_HOOD_ANGLE)
    replace_export(p,name,data)
    source=stem[len(ROOT):]
    target='_ITEMS/Doors/'+uid+'/_ITEM_RearCover_'+uid
    remap(p,{source:target})
    put(out,ROOT+target,p)
    paths[source]=target

def compile_car(files,car,uid,groups,settings):
    if not re.fullmatch('VW[A-Z0-9]{6,16}',uid):raise ValueError('Use VW followed by 6 to 16 uppercase letters or digits')
    if car not in names:raise ValueError('Select the stock Hamster base')
    import shovel
    from placement import omitted_sockets
    disabled=inactive_doors(settings)
    # The editors already merged fixed panels before preview and collision.
    # Also support direct callers that pass unmerged panels or a stock car.
    fixed=fixed_doors(settings)
    if fixed and ('Body' not in groups or any(k in groups for k in fixed)):
        groups=dict(groups)
        orig={}
        name=mesh_label(car,'Body')
        body=package(files,name)[1]
        pins={k:read_vector(body,data,'RelativeLocation') for k,_,data in sockets(body)}
        pins.update(settings.get('sockets',{}))
        if 'Body' not in groups:
            orig['Body']=body_triangles(body,name)
            for key in fixed:
                if key not in groups:
                    label=mesh_label(car,key)
                    orig[key]=body_triangles(package(files,label)[1],label)
        weld_doors(groups,orig,dict(settings,sockets=pins),DOOR_SOCKETS,'Body' in groups)
    omitted=omitted_sockets(settings)
    import holders
    holder_plan=holders.for_export(files,settings)
    layout=cabin_layout(groups,settings)
    import cabin_fit
    cabin,_,camera=cabin_fit.resolve(files,groups,layout,settings)
    groups={k:v for k,v in groups.items() if k not in disabled}
    out={}
    generated,trim=automatic_boxes(groups,settings,files)
    unpatched=panel_sources(groups,settings,files)
    additions=panel_builder.collisions(unpatched,settings)
    groups=unpatched
    from interior import decorate
    edit=settings.get('interior',{})
    if edit.get('name') or edit.get('trunk') or settings.get('engineBay') or any('outline' in v for v in settings.get('fit',{}).values()):
        name=mesh_label(car,'Body')
        import engine_bay
        stock=groups.get('Body') or body_triangles(package(files,name)[1],name)
        groups=engine_bay.decorate(files,decorate(groups,stock,settings,files),stock,settings,groups)
    groups=panel_builder.decorate(groups,settings,unpatched,strict=True)
    if settings.get('skin'):custom_atlas(files,out,uid,settings['skin'])
    paths={}
    for k in files:
        if not k.endswith('.uasset'):continue
        source=k[len(ROOT):-7]
        if source in SKIN.values():continue
        if 'Hamster' not in source:raise ValueError('Unexpected vehicle asset: '+source)
        paths[source]=source.replace('Hamster',uid)
        if leaf(source)==GLASS:paths[source]=f'_CARS/{uid}/Meshes/SM_Car_{uid}_Windshield'
    lid='Bedbox' in groups
    if lid and 'socBedbox' not in settings.get('sockets',{}):raise ValueError('Assign the bedbox lid again to create its hinge.')
    items=list(paths.items())
    if 'Hood' in groups and settings.get('fit',{}).get('Hood',{}).get('rearHood'):
        rear_hood_parent(files,out,uid,paths)
    extra=dict(paths)
    if lid:
        for source,target in paths.items():
            if leaf(source) in ('ITEM_CarTrunkDoor_Hamster','SM_Car_Hamster_DoorTrunk'):
                extra[source]=target.replace('ITEM_CarTrunkDoor_', 'ITEM_CarBedbox_').replace('_DoorTrunk','_Bedbox')
                items.append((source,extra[source]))
                if leaf(source).startswith('ITEM_'):lid_path=extra[source]
    for source,target in items:
        label=leaf(source)
        _,p=package(files,label)
        is_lid=target!=paths[source]
        panel_defaults(p,label,settings,is_lid)
        if label=='CAR_Hamster':
            if lid and 'DoorTrunk' in disabled:
                # Reserve a dispatch address while the original script still has its stock size.
                start=p.export_entry('ExecuteUbergraph_CAR_Hamster')[2]+3103
                entry=Graph(p,'CAR_Hamster',start).end
                door_sequence(p,disabled,entry)
                if spawn_lid(p,lid_path,False)!=entry:raise ValueError('Unexpected lid address')
            else:
                door_sequence(p,disabled)
                if lid:spawn_lid(p,lid_path)
            shifts=cabin_fit.controls(cabin_fit.stock(files),layout,cabin[cabin_fit.WHEEL])
            fit_cabin(p,layout,settings.get('cabin','stock'),edit,camera,shifts)
            from mount_fit import fit_access
            fit_access(p,groups,settings,cabin[cabin_fit.DRIVER],cabin_fit.stock(files)[cabin_fit.DRIVER])
            import tire_fit
            tire_fit.apply(p,settings,files)
            tune(p,settings)
            identify(p,uid)
        if label.startswith('SM_'):
            part='Windshield' if label==GLASS else label.split('_',3)[-1]
            if is_lid:part='Bedbox'
            if part=='Body':
                if lid:
                    from Build_SIERRA import add_shovel_socket
                    add_shovel_socket(p,'socBedbox',settings['sockets']['socBedbox'],(0,0,0),label)
                mounts={PANEL_SOCKETS[k] for k in disabled} | (omitted - {shovel.NAME} - set(holders.NAMES))
                if mounts:
                    from Build_SIERRA import remove_mesh_sockets
                    if remove_mesh_sockets(p,label,mounts)!=mounts:raise ValueError('Missing stock attachment points')
                for n,start,d in sockets(p):
                    v=read_vector(p,d,'RelativeLocation')
                    if not v:continue
                    if n.startswith('Wheel'):v=wheel(v,n[-2:],settings)
                    v=settings.get('sockets',{}).get(n,v)
                    if n in cabin:v=cabin[n]
                    struct.pack_into('<fff',p.exports,start+property_list(p,d)[0]['RelativeLocation'].value,*v)
                    if n in ('socEngine','socAccum','socRadiator') and n in settings.get('rotations',{}):
                        tag=property_list(p,d)[0]['RelativeRotation']
                        struct.pack_into('<fff',p.exports,start+tag.value,*settings['rotations'][n])
                if 'collision' in settings and part not in generated:replace_boxes(p,settings['collision'])
                if settings.get('boxes'):add_collision_boxes(p,settings['boxes'])
            if label==shovel.MESH:
                # The bedbox is cloned from the hatch, but must not get a second mount.
                shovel.apply(p,settings,is_lid or 'DoorTrunk' in disabled or shovel.NAME in omitted)
            if part in holders.OWNERS or is_lid:
                holders.write_mesh(files,p,label,holder_plan.get(part,[]))
            if is_lid and part not in generated:
                from motion import surface_boxes
                generated[part]=surface_boxes(unpatched[part],1)
            if (settings.get('modelCollision') and 'Body' in generated and settings.get('autoCollision')=='Surface'
                    and part not in groups and part not in settings.get('collisionParts',{})):
                # An unassigned template is a reference. Its cooked hull must
                # not create an invisible barrier around the new model.
                fit_collision(p,[],[])
            if part in generated:
                manual=(trim+settings.get('collision',[])+settings.get('boxes',[])) if part=='Body' else []
                fit_collision(p,generated[part],manual)
            if part in additions:add_collision_boxes(p,additions[part])
            if part in groups:
                g=dict(groups[part]);mats=[]
                count=len(mesh_info(p,label)[4])
                if 96 in g:
                    slot=1 if part=='Hood' else 2
                    g[slot]=g.get(slot,[])+g.pop(96)
                extra_materials={**EXTRA_MATERIALS,99:'/Game/_CARS/'+uid+'/Materials/MAT_'+uid+'Skin'}
                for virtual,path in extra_materials.items():
                    if virtual not in g:continue
                    slot=count+len(mats)
                    g[slot]=g.pop(virtual)
                    mats.append((slot,path,'Material'))
                if max(g)>=count+len(mats):raise ValueError('Unsupported material on '+part)
                render(p,label,g,mats)
        if label=='ITEM_CarTrunkDoor_Hamster' and not is_lid and groups.get('DoorTrunk'):
            # Only the custom main hatch inherits the saved-state behavior.
            # A bedbox shares this donor but must keep its own stock timeline.
            stem,parent=package(files.library,hatch_state.PARENT)
            hatch_state.remember_hatch(parent)
            private='_ITEMS/Doors/'+uid+'/_ITEM_Trunk_'+uid
            redirect={stem[len(ROOT):]:private}
            remap(parent,redirect)
            put(out,ROOT+private,parent)
            remap(p,redirect)
        remap(p,extra if is_lid else paths)
        if label.startswith('SM_') and 'BodySetup' in p.names:fix_physics_bulk_offset(p)
        put(out,ROOT+target,p)
    if settings.get('collisionParts'):
        from vehicle_collision import apply_overrides
        apply_overrides(out,uid,settings)
    return out
def export(files,car,uid,groups,settings,dest,paks=PAKS):
    out=compile_car(files,car,uid,groups,settings)
    key=settings.get('key','F7')
    portable=settings.get('bookOnly',False)
    if type(portable) is not bool or (portable and settings.get('active')):
        raise ValueError('Select one export target. Vehicle Book exports do not merge installed mods.')
    # Portable cars never carry a copy of the shared player, factory or glass logic.
    # The UTTAF integration resolves their windshield by permanent vehicle ID.
    used=[] if portable else merge(paks,uid,key,out,settings.get('active',False))
    manifest={k:v for k,v in settings.items() if k not in ('skin','hingeHistory','previousCollision')}
    if manifest.get('engineBay'):
        manifest['engineBay']={k:v for k,v in manifest['engineBay'].items() if k!='source'}
    if portable:
        manifest.pop('key',None)
        manifest['requires']='UTTAF 2.17.1 + Vehicle Book 0.4'
    out[ROOT+'VWManifest/'+uid+'/'+('book' if portable else key)+'.json']=json.dumps(dict(uid=uid,settings=manifest,mods=used)).encode()
    register_workshop(out,uid,settings)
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
        if portable:
            allowed=tuple(ROOT+n for n in ('_CARS/'+uid+'/', '_ITEMS/Doors/'+uid+'/', 'VWManifest/'+uid+'/', 'VehicleBook/'))
            unexpected=[k for k in f if not k.startswith(allowed)]
            if unexpected:raise ValueError('Shared files in Vehicle Book export: '+str(unexpected[:3]))
            for ext in ('.uasset','.uexp'):
                if ROOT+'_CARS/'+uid+'/Meshes/SM_Car_'+uid+'_Windshield'+ext not in f:
                    raise ValueError('Vehicle Book export is missing its windshield mesh')
        else:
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
    if not generated and not manual:return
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
    im=path if isinstance(path,Image.Image) else Image.open(path).convert('RGB')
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
