from workshop import *
from PakKit import read_base_assets
from VehicleEdits import rename_asset,patch_windshield_item
from WagonHotkey import bind_wagon,factory_entry,loadout_entry
from Build_SIERRA import sockets,read_vector,add_collision_boxes
from Handling import wheel_templates
import re,json,uuid
PAKS=BASE.parent/'UnderTheSandREDUX/Content/Paks'
STOCK='UnderTheSandREDUX-WindowsNoEditor.pak'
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
    vehicle='/Game/_CARS/'+uid+'/CAR_'+uid
    bind_wagon(h,package(stock,labels[0])[1],vehicle,factory,loadout,(key,key),uid)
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
    default=next(n for n in p.names if n in ('Default__CAR_Wagon_C','Default__CAR_Huntress_C'))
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
def compile_car(files,car,uid,groups,settings):
    if not re.fullmatch('VW[A-Z0-9]{6,16}',uid):raise ValueError('Use VW followed by 6 to 16 uppercase letters or digits')
    src='Wagon' if car=='Outback' else 'Huntress'
    out={}
    if settings.get('skin'):custom_atlas(files,out,uid,settings['skin'])
    for k in files:
        if '/'+src+'/' not in k or not k.endswith('.uasset'):continue
        label=Path(k).stem;stem,p=package(files,label)
        old=len(p.header)
        if label=='CAR_'+src:tune(p,settings)
        if label.startswith('SM_Car_'):
            part=label.split('_',3)[-1]
            if part=='Body':
                for n,start,d in sockets(p):
                    v=read_vector(p,d,'RelativeLocation')
                    if not v:continue
                    if n.startswith('Wheel'):v=wheel(v,n[-2:],settings)
                    v=settings.get('sockets',{}).get(n,v)
                    struct.pack_into('<fff',p.exports,start+property_list(p,d)[0]['RelativeLocation'].value,*v)
                if 'collision' in settings:replace_boxes(p,settings['collision'])
                if settings.get('boxes'):add_collision_boxes(p,settings['boxes'])
            if part in groups:
                g=dict(groups[part]);mats=[]
                count=len(mesh_info(p,label)[4])
                if 99 in g:
                    g[count]=g.pop(99)
                    mats=[(count,'/Game/_CARS/'+uid+'/Materials/MAT_'+uid+'Skin','Material')]
                if max(g)>=count+len(mats):raise ValueError('Unsupported material on '+part)
                render(p,label,g,mats)
        if src=='Huntress':
            rename_asset(p,'/Game/_CARS/Wagon/Materials/MAT_WagonAtlas','/Game/_CARS/Huntress/Materials/MAT_HuntressAtlas')
            rename_asset(p,'MAT_WagonAtlas','MAT_HuntressAtlas')
        rename_asset(p,src,uid)
        rename_asset(p,'OUTBACK',uid)
        rename_asset(p,'HUNTRESS',uid)
        new=label.replace(src,uid);target=stem.replace(src,uid)
        if label.startswith('T_'):
            texture(p,new,len(p.header)-old)
            out[target+'.ubulk']=files[stem+'.ubulk']
        if label.startswith('SM_Car_') and 'BodySetup' in p.names:fix_physics_bulk_offset(p)
        put(out,target,p)
    return out
def export(files,car,uid,groups,settings,dest,paks=PAKS):
    out=compile_car(files,car,uid,groups,settings)
    key=settings.get('key','F7')
    used=merge(paks,uid,key,out,settings.get('active',True))
    out['UnderTheSandREDUX/Content/VWManifest/'+uid+'/'+key+'.json']=json.dumps(dict(uid=uid,settings={k:v for k,v in settings.items() if k!='skin'},mods=used)).encode()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        path=Path(tmp)/'check.pak';path.write_bytes(make_patch_pak(out))
        f=read_pak(path);assert f==out
        for k in f:
            if not k.endswith('.uasset'):continue
            label=Path(k).stem;p=package(f,label)[1]
            if uid in k:
                assert not any('/Wagon/' in n or '/Huntress/' in n for n in p.imports)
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
    t=property_list(p,d,agg.value,agg.end)[0]['BoxElems']
    at=t.value+53;items=[]
    for _ in range(unpack('I',d,t.value)[0]):
        tags,at=property_list(p,d,at,t.end);at+=8
        xyz=lambda k:list(unpack('fff',d,tags[k].value)) if k in tags else [0,0,0]
        items.append([xyz('Center'),[unpack('f',d,tags[k].value)[0] for k in 'XYZ'],xyz('Rotation')])
    assert at==t.end
    return items
def replace_boxes(p,items):
    d=export_bytes(p,'BodySetup');agg=property_list(p,d)[0]['AggGeom']
    t=property_list(p,d,agg.value,agg.end)[0]['BoxElems']
    del d[t.start:t.end]
    struct.pack_into('<I',d,agg.start+16,agg.end-agg.value-(t.end-t.start))
    replace_export(p,'BodySetup',d)
    if items:add_collision_boxes(p,items)
def custom_atlas(files,out,uid,path):
    from PIL import Image
    im=Image.open(path).convert('RGB')
    for prefix in ('T_','MAT_'):
        old=prefix+'WagonAtlas';stem,p=package(files,old)
        size=len(p.header)
        rename_asset(p,'WagonAtlas',uid+'Skin')
        rename_asset(p,'/Wagon/','/'+uid+'/')
        target=stem.replace('WagonAtlas',uid+'Skin').replace('/Wagon/','/'+uid+'/')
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
                assert len(block)==num
                if flags==72:d[at+24:dim]=block
                else:blob[offset:offset+num]=block
                at=dim+12
            replace_export(p,name,d);out[target+'.ubulk']=bytes(blob)
        put(out,target,p)


