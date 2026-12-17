"""Cabin component placement, rear compartment and raised badge geometry (cm)."""
from math import atan,degrees,cos,sin,radians,isfinite,dist
from workshop import bounds,cross,sub,unit,package,export_bytes
from Build_SIERRA import read_vector
import cargo_trim

CONTROLS={
 'Speedometer':'actorScaleSpeedometer','Fuel gauge':'actorScaleFuel',
 'Warning lamps':'childDashboardLamps','Radio':'childMagnitola','Ignition':'childIgnition',
 'Hazards':'meshBlinkButton','Headlights':'meshHeadlightButton',
 'Aux lights':'meshAdditionaLlightButton','Shifter':'meshGearStick',
 'Handbrake':'meshHandbrake','Pedals':'childPedalModule'}
FLOOR={'Shifter','Handbrake','Pedals'}
BADGE='Dash name'
BASE='SM_Veh_Attach_Handbrake_03'
TRIM=('meshGearStick','meshHandbrake',BASE)

def xyz(v):
    if len(v)!=3 or not all(isfinite(n) and abs(n)<=5000 for n in v):
        raise ValueError('Enter three valid coordinates in cm.')
    return list(v)

def anchors(files,layout,vehicle=None):
    p=package(files,'CAR_Hamster')[1]
    result={}
    shifts={}
    if vehicle and 'socSteeringWheel' in vehicle.get('sockets',{}):
        import cabin_fit
        shifts=cabin_fit.controls(cabin_fit.stock(files),layout,vehicle['sockets'][cabin_fit.WHEEL])
    for name,key in CONTROLS.items():
        v=list(read_vector(p,export_bytes(p,key+'_GEN_VARIABLE'),'RelativeLocation'))
        if name in shifts:v=[x+d for x,d in zip(v,shifts[name])]
        elif name not in FLOOR:v[2]-=layout['drop']*.7
        result[name]=[round(x,3) for x in v]
    result[BADGE]=[33,42,round(134-layout['drop']*.7,2)]
    return result

def suggest(body):
    # The rear quarter is behind the passenger compartment, along negative X.
    pts=[v[0] for fs in body.values() for f in fs for v in f]
    (rear,front),(l,r),(bottom,roof)=bounds(pts)
    length=front-rear
    back=rear+.055*length
    end=rear+.29*length
    sides=[p for p in pts if back<=p[0]<=end]
    if sides:
        (_, _),(l,r),(_,top)=bounds(sides)
    else:top=roof
    rim=min(top, bottom+.56*(roof-bottom))-4
    height=max(8,min(42,(rim-bottom)*.42))
    return dict(center=[round((back+end)/2,1),round((l+r)/2,1),round(rim-height,1)],
                size=[max(5,round(end-back,1)),max(5,round((r-l)*.76,1)),round(height,1)])

def lining(t):
    if not t:return []
    x,y,z=xyz(t['center'])
    a,b,h=xyz(t['size'])
    if min(a,b,h)<4:raise ValueError('Use a trunk length, width and height of at least 4 cm.')
    result=[] if t.get('omitFloor') else [((x,y,z-.75),(a,b,1.5))]
    if not t.get('floorOnly'):
        for sign in (-1,1):
            result.append(((x,y+sign*(b/2-.75),z+h/2),(a,1.5,h)))
            result.append(((x+sign*(a/2-.75),y,z+h/2),(1.5,b-3,h)))
    return result

# Seven rows, five columns. Each byte encodes one vertical stroke column.
FONT=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789- .',
    ('7e1111117e 7f49494936 3e41414122 7f4141221c 7f49494941 7f09090901 '
     '3e41495172 7f0808087f 00417f4100 2040403f00 7f08142241 7f40404040 '
     '7f020c027f 7f0408107f 3e4141413e 7f09090906 3e4151215e 7f09192946 '
     '4649494931 01017f0101 3f4040403f 1f2040201f 7f2018207f 6314081463 '
     '0304780403 6151494543 3e5149453e 00427f4000 4261514946 2141454b31 '
     '1814127f10 2745454539 3c4a494930 0171090503 3649494936 064949291e '
     '0808080808 0000000000 0060600000').split()))

def boxes(edit):
    text=edit.get('name','').strip().upper()
    if not text:return
    if len(text)>24 or any(ch not in FONT for ch in text):
        raise ValueError('Use up to 24 letters A–Z, numbers, spaces, dots or hyphens.')
    x,y,z=xyz(edit['mounts'][BADGE])
    height,depth,tilt=xyz(edit.get('letter',[4,.5,0]))
    if not (1<=height<=20 and .1<=depth<=5 and abs(tilt)<=85):
        raise ValueError('Use height 1–20 cm, relief 0.1–5 cm and tilt ±85°.')
    angle=radians(tilt)
    def point(d,u,v):return x+d*cos(angle)+v*sin(angle),y+u,z+v*cos(angle)-d*sin(angle)
    step=height/7
    width=(len(text)*6-1)*step
    # The backing strip anchors the lettering even over a missing dashboard face.
    yield point(0,0,0),(.6,width+2*step,height+2*step),angle,2
    columns=[b for ch in text for b in bytes.fromhex(FONT[ch]+'00')]
    for row in range(7):
        start=None
        for i,col in enumerate(columns):
            if col&(1<<row):
                if start is None:start=i
            elif start is not None:
                yield point(-.3-depth/2,(start+i)*step/2-width/2,(3-row)*step),(depth,(i-start)*step,step),angle,0
                start=None

def geometry(edit):
    for center,size,a,slot in boxes(edit):
        for face in solid(center,size,a):yield slot,face

def solid(center,size,a=0):
    pts=[]
    for i in range(8):
        x,y,z=[s*(.5 if i&(1<<j) else -.5) for j,s in enumerate(size)]
        pts.append((center[0]+x*cos(a)+z*sin(a),center[1]+y,center[2]+z*cos(a)-x*sin(a)))
    for i,j,k,l in ((0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)):
        normal=unit(cross(sub(pts[j],pts[i]),sub(pts[k],pts[i])))
        for ids in ((i,k,j),(i,l,k)):
            yield tuple((pts[m],normal,(.0806,.769)) for m in ids)

def decorate(groups,stock,settings,files=None,panels=None):
    edit=settings.get('interior',{})
    if not (edit.get('trunk') or edit.get('name') or settings.get('fit')):return groups
    body=dict(groups.get('Body',stock))
    for slot in (0,2):body[slot]=list(body.get(slot,[]))
    source=groups.get('Body',stock)
    for k,f in geometry(edit):body[k].append(f)
    trunk=edit.get('trunk')
    plan=None
    if trunk:
        wheel=cargo_trim.axle(files,settings) if files else None
        lids=cargo_trim.closures(groups if panels is None else panels,settings)
        plan=cargo_trim.fit(source,trunk,wheel,lids,settings.get('dropGate'))
        body[2].extend(cargo_trim.sheets(plan,trunk))
    from collections import defaultdict
    backings=defaultdict(list)
    body[2].extend(cargo_trim.returns(source,groups,settings,plan,backings))
    for slot,faces in backings.items():
        body[slot]=[*body[slot],*faces]
    return dict(groups,Body=body)

def editor(body,files,layout,edit,mode='cabin',selected='Radio',click=None,snap=True,guide=False,vehicle=None,groups=None,trunk_view='Overhead',refit=False,show_lid=True):
    """Shared fixed-seat perspective and cargo cutaways, in 920 × 560 units."""
    if mode=='trunk':
        s=vehicle or {}
        t=edit.setdefault('trunk',{})
        if refit or not t:t.update(suggest(body))
        wheel=cargo_trim.axle(files,s)
        lids=cargo_trim.closures(groups or {},s)
        plan=cargo_trim.fit(body,t,wheel,lids,s.get('dropGate'))
        import cargo_clearance
        check=cargo_clearance.inspect(body,groups or {},files,s,t,plan,lids)
        return dict(edit=edit,cargo=check,**cargo_trim.cutaway(body,t,plan,wheel,lids,trunk_view,show_lid,check))
    defaults=anchors(files,layout,vehicle)
    mounts=edit.setdefault('mounts',{})
    camera=[-70,0,round(173-layout['drop'],1)]
    eye=xyz(edit.get('eye',camera))
    placements={k:xyz(mounts.get(k,v)) for k,v in defaults.items()}
    if edit.get('name'):mounts[BADGE]=placements[BADGE]
    c,s=cos(radians(35)),sin(radians(35))
    def view(p):
        dx,dy,dz=sub(p,eye)
        return (dy,-(dx*s+dz*c),c*dx-s*dz)
    def project(p):
        a,b,d=p
        return [round(460+390*a/d,2),round(280+390*b/d,2),d]
    def faces():
        for slot,fs in body.items():
            if slot==1:continue
            for f in fs:yield f,'body'
        for slot,f in geometry(edit):
            yield f,'letter' if slot==0 else 'trim'
    rows=[]
    best=None
    slope=None
    for f,kind in faces():
        poly=[view(v[0]) for v in f]
        # Clip triangles crossing the camera plane before dividing by depth.
        clipped=[]
        for a,b in zip(poly[-1:]+poly[:-1],poly):
            if (a[2]<4)!=(b[2]<4):
                t=(4-a[2])/(b[2]-a[2])
                clipped.append(tuple(u+(v-u)*t for u,v in zip(a,b)))
            if b[2]>=4:clipped.append(b)
        if len(clipped)<3:continue
        poly=[project(p) for p in clipped]
        if any(max(p[i] for p in poly)<0 or min(p[i] for p in poly)>limit for i,limit in enumerate((920,560))):continue
        if click and kind=='body' and not guide:
            u,v=click
            a=poly[0]
            for b,d in zip(poly[1:],poly[2:]):
                det=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1])
                if abs(det)<1e-7:continue
                i=((b[1]-d[1])*(u-d[0])+(d[0]-b[0])*(v-d[1]))/det
                j=((d[1]-a[1])*(u-d[0])+(a[0]-d[0])*(v-d[1]))/det
                if min(i,j,1-i-j)<-1e-6:continue
                depth=1/(i/a[2]+j/b[2]+(1-i-j)/d[2])
                if 10<depth<185 and (best is None or depth<best):
                    best=depth
                    nx,_,nz=cross(sub(f[1][0],f[0][0]),sub(f[2][0],f[0][0]))
                    slope=round(degrees(atan(-nz/nx)),1) if abs(nx)>1e-5 else None
        n=f[0][1]
        light=int(42+38*abs(.35*n[0]-.32*n[1]+.75*n[2]))
        color={'body':'#%02x%02x%02x'%(light,light+12,light+18),'letter':'#ffbd68','trim':'#192126'}[kind]
        # Keep the raised face legible even when the whole dash is a single large triangle.
        depth=sum(p[2] for p in poly)/len(poly)
        if kind!='body':depth-=600 if kind=='letter' else 300
        rows.append((depth,color,[round(q,1) for p in poly for q in p[:2]]))
    rows.sort(reverse=True,key=lambda row:row[0])
    def screen(p):
        v=view(p)
        return project(v)[:2] if v[2]>4 else [-100,-100]
    note=''
    if click:
        origin=defaults[selected]
        if snap and dist(click,screen(origin))<14:
            pos=origin
            note='Snapped to factory mount'
        else:
            a,b=(click[0]-460)/390,(click[1]-280)/390
            ray=(c-b*s,a,-s-b*c)
            if best is None:
                axis=2 if selected in FLOOR else 0
                if abs(ray[axis])<.001:raise ValueError('Point closer to the selected part.')
                best=(origin[axis]-eye[axis])/ray[axis]
                if not 5<best<185:raise ValueError('Outside the cabin. Pick a closer point.')
                note='Placed on factory depth plane'
            else:
                note='Snapped to body surface'
                if selected==BADGE and slope is not None and abs(slope)<=75:
                    edit['letter']=[*edit.get('letter',[4,.5,0])[:2],slope]
                    note+=f' · dash tilt {slope:g}°'
            pos=[round(e+best*r,2) for e,r in zip(eye,ray)]
        placements[selected]=mounts[selected]=pos
        if selected==BADGE and edit.get('name'):
            result=editor(body,files,layout,edit,mode,selected,vehicle=vehicle)
            result['note']=note
            return result
    pins=[[k,*screen(v),k in mounts] for k,v in placements.items()]
    return dict(edit=edit,parts=list(defaults),rows=rows,pins=pins,origin=screen(defaults[selected]),
                pos=placements[selected],camera=camera,note=note)
