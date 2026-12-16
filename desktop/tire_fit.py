"""Stock tire sizes, suspension limits and conservative turning clearance (cm)."""
from math import cos, sin, radians, hypot, sqrt, inf, ceil

# Loaded wheel centers typically sit a few cm above the suspension component.
# This is the nominal pose only. The upper limit is exported to the vehicle.
SAG = 4.0
CORNERS = ('FL','FR','RL','RR')


def measure(assets, car):
    """Measure the working tire meshes, excluding obsolete alternatives."""
    from mesh import mesh_info, package, export_bytes, unpack
    from Handling import property_list, wheel_templates
    keys={k.rsplit('/',1)[-1][:-7] for k in assets if k.endswith('.uasset')}
    sizes=[]
    for label in sorted(keys):
        if not label.startswith('ITEM_WheelTire_'):continue
        for name in package(assets,label)[1].imports:
            if name not in keys or not name.startswith('SM_Item_WheelTire_'):continue
            vertices=mesh_info(package(assets,name)[1],name)[0]
            sizes.append((max(hypot(x,z) for x,y,z in vertices),max(abs(y) for x,y,z in vertices)))
    if not sizes:return None
    def values(label,*names):
        d=export_bytes(car,label)
        fields=property_list(car,d)[0]
        return [unpack('f',d,fields[n].value)[0] for n in names]
    scale,limit=values('Default__CAR_Hamster_C','WheelRadiusMultiplier','WheelMaxZposition')
    angle,travel=values(wheel_templates(car)['FL'],'MaxSteeringAngle','WheelTravel')
    return dict(radius=max(r for r,h in sizes),half=max(h for r,h in sizes),
                scale=round(scale,6),limit=limit,angle=angle,travel=travel)


# Percentages of the stock templates. Applying a preset is explicit so
# loading or refitting an existing project cannot overwrite manual tuning.
FIRM_SPRINGS=dict(SpringStrength=120,ShockAbsorption=80)
EXTRA_DAMPING=dict(SpringStrength=100,ShockAbsorption=135)


def specification(files,s):
    """One source of dimensions for preview, housing generation and export."""
    from wheel_arch import stock_mounts
    from standalone import wheel
    stock=files.tires
    if not stock:raise ValueError('Cannot measure stock tires. Restore the original game PAK.')
    scale=s.get('tireFit')
    if scale is None:scale=stock['scale']
    if not isinstance(scale,(float,int)) or not .25<=scale<=stock['scale']:
        raise ValueError('Invalid tire scale. Restore stock tires or refit the arches.')
    mounts=stock_mounts(files)
    centers={k:wheel(mounts[k],k,s) for k in CORNERS}
    rest=centers['FL'][2]+SAG
    travel=stock['travel']*s.get('WheelTravel',100)/100
    limit=min(stock['limit'],rest+travel) if s.get('tireFit') else stock['limit']
    # The fit checked an absolute arch ceiling. Moving the mounts or
    # lengthening travel later must never raise that ceiling.
    saved=s.get('tireStop')
    if s.get('tireFit') and saved is not None:
        if type(saved) not in (float,int) or not 0<saved<=stock['limit']+.001:
            raise ValueError('Invalid fitted wheel stop. Restore stock tires or refit the arches.')
        limit=min(limit,saved)
    if s.get('tireFit') and limit<=rest:
        raise ValueError('Wheel height leaves no suspension travel. Lower the wheels or refit the arches.')
    return dict(centers=centers,firmSprings=FIRM_SPRINGS.copy(),extraDamping=EXTRA_DAMPING.copy(),
                radius=stock['radius']*scale,half=stock['half']*scale,
                scale=scale,stock=stock['scale'],droop=centers['FL'][2]-travel,
                rest=min(rest,limit),limit=limit,
                angle=min(100,stock['angle']*s.get('MaxSteeringAngle',100)/100),travel=travel)


def fitted_stop(files,settings,height):
    """Remember the body-space ceiling from this fit, ignoring a previous fit."""
    from wheel_arch import stock_mounts
    travel=files.tires['travel']*settings.get('WheelTravel',100)/100
    return round(min(files.tires['limit'],stock_mounts(files)['FL'][2]+height+SAG+travel),4)


def apply(car,settings,files):
    """Only patch the cloned vehicle. Do not modify the shared tire items."""
    if not settings.get('tireFit'):return
    import struct
    from mesh import export_bytes
    from VehicleEdits import replace_export
    from Handling import property_list
    spec=specification(files,settings)
    name='Default__CAR_Hamster_C'
    data=export_bytes(car,name)
    tags=property_list(car,data)[0]
    for key,v in [('WheelRadiusMultiplier',spec['scale']),('WheelMaxZposition',spec['limit'])]:
        if tags[key].kind!='FloatProperty':raise ValueError('Unsupported wheel property '+key)
        struct.pack_into('<f',data,tags[key].value,v)
    replace_export(car,name,data)


def clip(poly,h,sign):
    out=[]
    a=poly[-1];d=h-sign*a[1]
    for b in poly:
        e=h-sign*b[1]
        if (d<0)!=(e<0):
            t=d/(d-e)
            out.append((a[0]+t*(b[0]-a[0]),sign*h,a[2]+t*(b[2]-a[2])))
        if e>=0:out.append(b)
        d=e;a=b
    return out


def interval(tri,cx,cy,c,s,r,h):
    """Hub heights where a solid tire intersects a triangle.

    Clip to the two sidewalls, project into the tire plane, then offset
    each edge by a disk. Include tangencies between mesh vertices.
    """
    poly=[((x-cx)*c+(y-cy)*s,(y-cy)*c-(x-cx)*s,z) for x,y,z in tri]
    for sign in (1,-1):
        if not poly:return inf,-inf
        poly=clip(poly,h,sign)
    if not poly:return inf,-inf
    low,high=inf,-inf
    a=poly[-1]
    for b in poly:
        x,_,z=a;u,_,w=b;a=b
        if x>u:x,u,z,w=u,x,w,z
        if x>r or u< -r:continue
        if u-x<1e-7:
            gap=sqrt(max(0,r*r-x*x))
            low=min(low,min(z,w)-gap);high=max(high,max(z,w)+gap)
            continue
        slope=(w-z)/(u-x)
        tangent=r*slope/hypot(1,slope)
        v=max(x,min(u,-tangent))
        low=min(low,z+(v-x)*slope-sqrt(max(0,r*r-v*v)))
        v=max(x,min(u,tangent))
        high=max(high,z+(v-x)*slope+sqrt(max(0,r*r-v*v)))
    return low,high


def nearby(tris,spec,extra=0):
    """Cull once per vehicle, before moving the preview sliders."""
    reach=hypot(spec['radius'],spec['half'])+4+extra
    centers=spec['centers']
    result={k:[] for k in centers}
    for tri in tris:
        a,b,c=tri
        if min(a[2],b[2],c[2])>spec['limit']+reach:continue
        x0=min(a[0],b[0],c[0])-reach;x1=max(a[0],b[0],c[0])+reach
        y0=min(a[1],b[1],c[1])-reach;y1=max(a[1],b[1],c[1])+reach
        for k,(x,y,_) in centers.items():
            if x0<=x<=x1 and y0<=y<=y1:result[k].append(tri)
    return result


def solve(tris,pair,files,s,keep_track=False):
    """Maximize tire size while keeping both shoulder edges and the liner clear."""
    stock=files.tires
    spec=specification(files,dict(s,tireFit=None,Height=0))
    candidates=nearby(tris,spec,8)
    ceiling=min(o.top for o in pair)
    width=min(o.width for o in pair)
    angle=spec['angle']
    # Pad the steering samples for intervening angles and suspension camber.
    limit=spec['limit']
    first=min(spec['radius'],width*.5)
    steps=max(1,ceil(angle/5))
    turns=[0]+[sign*angle*j/steps for j in range(steps,0,-1) for sign in (1,-1)]
    for j in range(32):
        scale=min(stock['scale'],round((first-j)/stock['radius'],4))
        if scale<stock['scale']*.5:break
        r=stock['radius']*scale
        half=stock['half']*scale
        for extra in ((0,) if keep_track else (0,2,4,6,8)):
            track=s.get('Track',0)+2*extra
            if abs(track)>150:continue
            stop=min(limit,ceiling-r-2)
            floor=max(ceiling-r-9,spec['travel']+6)
            if stop<floor:continue
            for k,(x,y,_) in spec['centers'].items():
                y+=extra if y>0 else -extra
                for degrees in (turns if k[0]=='F' else [0]):
                    c=cos(radians(degrees));sn=sin(radians(degrees))
                    for tri in candidates[k]:
                        if min(tri[0][2],tri[1][2],tri[2][2])>stop+r+2:continue
                        lo,hi=interval(tri,x,y,c,sn,r+1.5,half+1.5)
                        if hi<floor-2*spec['travel']-SAG:continue
                        stop=min(stop,lo)
                        if stop<floor:break
                    if stop<floor:break
                if stop<floor:break
            if stop>=floor:
                return scale,track,round(stop-spec['travel']-spec['rest'],4)
    raise ValueError('No safe tire fit. Check the body scale, separate wheels and open the arches, or disable the height estimate to fit spacing only.')


def preview_source(files,groups,orig,s):
    """Keep the fixed shell independent of the chosen viewport layer."""
    import interior,engine_bay
    body=groups.get('Body') or orig['Body']
    if s.get('engineBay') or s.get('interior') or any('outline' in v for v in s.get('fit',{}).values()):
        body=engine_bay.decorate(files,interior.decorate(groups,body,s,files),body,s,groups).get('Body',body)
    tris=(tuple(v[0] for v in t) for faces in body.values() for t in faces)
    spec=specification(files,s)
    return spec,nearby(tris,spec)


def preview(source,steering,compression):
    """Only the small per-corner triangle sets are touched while dragging."""
    spec,by_corner=source
    angle=max(-1,min(1,steering/100))*spec['angle']
    target=spec['droop'] if compression<0 else spec['limit']
    z=spec['rest']+(target-spec['rest'])*min(1,abs(compression)/100)
    tires=[]
    hits=[]
    for k in CORNERS:
        x,y,_=spec['centers'][k]
        yaw=angle if k[0]=='F' else 0
        c,s=cos(radians(yaw)),sin(radians(yaw))
        r,h=spec['radius'],spec['half']
        contact=[]
        for tri in by_corner[k]:
            if min(tri[0][2],tri[1][2],tri[2][2])>z+r:continue
            lo,hi=interval(tri,x,y,c,s,r,h)
            if lo<=z<=hi:
                contact.append(tri)
                if len(contact)==32:break
        if contact:hits.append(k)
        tires.append(dict(key=k,center=(x,y,z),yaw=yaw,contact=contact))
    return dict(tires=tires,angle=angle,z=z,hits=hits)


def summary(spec):
    return 'Tire R %.1f × %.1f cm wide · hub Z %.1f / %.1f / %.1f cm (droop / rest / stop)'%(
        spec['radius'],2*spec['half'],spec['droop'],spec['rest'],spec['limit'])
