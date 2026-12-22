"""Geometry shared by the preview and the cloned vehicle components. Units are cm."""
from math import dist
from Build_SIERRA import read_vector,upsert_vector
from mesh import export_bytes,replace_export
from workshop import bounds

SUSPENSION='SM_Car_Hamster_Suspension'
BRAKE='SM_Prop_BrakePad_01'

def running_gear(car,s):
    """Fit a single continuous axle between a pair of moving hubs."""
    from standalone import wheel
    from Handling import wheel_templates
    hubs={k:read_vector(car,export_bytes(car,n),'RelativeLocation') for k,n in wheel_templates(car).items()}
    # In the cooked stock mesh the shaft runs along -Y from the right hub.
    # Its endpoints are at -185.23 and -4.11 in component space.
    center=-94.67
    span=181.12
    size=(s.get('tireFit') or .95)/.95
    for axle,title in [('F','Front'),('R','Rear')]:
        left,right=[wheel(hubs[axle+k],axle,s) for k in ('L','R')]
        for key in ['meshSuspension'+title,'meshBrakePad'+axle+'L','meshBrakePad'+axle+'R']:
            label=key+'_GEN_VARIABLE'
            if label not in car.names:continue
            d=export_bytes(car,label)
            loc=read_vector(car,d,'RelativeLocation')
            if not loc:continue
            position=list(wheel(loc,axle,s))
            scale=read_vector(car,d,'RelativeScale3D') or (1,1,1)
            if key.startswith('meshSuspension'):
                if s.get('Track') or abs(size-1)>.0001:
                    # Stop inside each disc. Moving the right pivot alone leaves
                    # the entire width error protruding through the left wheel.
                    length=right[1]-left[1]-2*8.5*size
                    if length<=0:raise ValueError('Wheel track is too narrow for the axle.')
                    scale=(size,length/span,size)
                    position[1]=(left[1]+right[1])*.5-center*scale[1]
                    position[0]=(left[0]+right[0])*.5
                mesh=SUSPENSION
            else:
                if abs(size-1)>.0001:
                    hub=left if key.endswith('L') else right
                    position[:2]=[a+(b-a)*size for a,b in zip(hub[:2],position[:2])]
                    scale=tuple(a*size for a in scale)
                mesh=BRAKE
            yield label,mesh,position,scale,read_vector(car,d,'RelativeRotation','Rotator') or (0,0,0)

def fit_running_gear(car,s):
    for label,_,pos,scale,_ in running_gear(car,s):
        data=export_bytes(car,label)
        upsert_vector(car,data,'RelativeLocation',pos)
        if scale!=(1,1,1):upsert_vector(car,data,'RelativeScale3D',scale)
        replace_export(car,label,data)

def access(car,groups,s,driver,reference):
    """Move the entry target, exit interaction volume and landing spot together."""
    from cabin_fit import PELVIS
    def stock(name):
        return read_vector(car,export_bytes(car,name+'_GEN_VARIABLE'),'RelativeLocation')
    from fitting import right_entry
    right=right_entry(s)
    if not right and 'Body' not in groups and dist(driver,reference)<.01:return {}
    x,y,z=[a+b for a,b in zip(driver,PELVIS)]
    if right:
        # The stock interaction components are named Left even for a right
        # entrance. Keep the seat target behind the *closed* door, then
        # put the exit trace and character capsule outside that same sill.
        door=groups.get('DoorFrontRight')
        hinge=s.get('sockets',{}).get('socDoorRight') or stock('boxEnterLeft')
        sill=hinge[1]
        threshold=x+6
        if door:
            (a,b),(_,outer),_=bounds(v[0] for ts in door.values() for f in ts for v in f)
            if b-a>38:
                threshold=max(a+hinge[0]+18,min(b+hinge[0]-18,threshold))
            sill=max(sill,outer+hinge[1])
        elif 'socDoorRight' not in s.get('sockets',{}):
            sill=abs(stock('boxExitLeft')[1])-10
        edge=sill
        if 'Body' in groups:
            # Account for steps and fenders near the opening, not the whole bed.
            edge=max([sill]+[p[1] for ts in groups['Body'].values() for tri in ts for p,_,_ in tri
                             if abs(p[0]-threshold)<35 and z-80<p[2]<z+30])
        return {'boxEnterLeft':(threshold,max(sill-47,min(y,sill-34)),z+9),
                'boxExitLeft':(threshold,sill+10,z+34),
                'arrExitPosition':(threshold,edge+59,stock('arrExitPosition')[2])}
    # Leave room for a character capsule beyond the left side of the cab.
    left=y-50
    if 'Body' in groups:
        pts=[p for tris in groups['Body'].values() for t in tris for p,_,_ in t
             if abs(p[0]-x)<95 and z-65<p[2]<z+80]
        if pts:left=min(left,min(p[1] for p in pts))
    threshold=x
    door=groups.get('DoorFrontLeft')
    hinge=s.get('sockets',{}).get('socDoorLeft')
    if door and hinge and 'DoorFrontLeft' not in s.get('disabledPanels',[]):
        (a,b),(l,_),_=bounds(v[0] for ts in door.values() for f in ts for v in f)
        if b-a>38 and a+hinge[0]-30<=x<=b+hinge[0]+30:
            threshold=max(a+hinge[0]+18,min(b+hinge[0]-18,x+8))
            left=min(left,l+hinge[1])
    # Preserve the stock relation to the pelvis and keep the exit arrow at
    # ground level. No height adjustment from a raised seat belongs on it.
    entry=stock('boxEnterLeft')
    return {'boxEnterLeft':tuple(a+b-c for a,b,c in zip(entry,driver,reference)),
            'boxExitLeft':(threshold,left-10,z+37),
            'arrExitPosition':(threshold,left-52,stock('arrExitPosition')[2])}

def apply_component_fit(car,settings):
    """Preserve calibrated workshop vehicles across normal project re-exports."""
    from math import isfinite
    allowed={'CenterOfMass','Hitch_Towball','spotHeadlightL','spotHeadlightR','Vehicle_ExhaustController'}
    fit=settings.get('componentFit',{})
    if not isinstance(fit,dict) or set(fit)-allowed:raise ValueError('Unknown chassis calibration.')
    for key,xyz in fit.items():
        if not isinstance(xyz,(list,tuple)) or len(xyz)!=3 or not all(type(v) in (float,int) and isfinite(v) and abs(v)<=5000 for v in xyz):
            raise ValueError('Invalid chassis calibration for '+key)
        fields=[(key+'_GEN_VARIABLE','RelativeLocation')]
        if key=='CenterOfMass':
            fields=[('Default__CAR_Hamster_C',key),('Vehicle_CenterOfMass_GEN_VARIABLE','RelativeLocation')]
        for label,field in fields:
            data=export_bytes(car,label)
            upsert_vector(car,data,field,xyz)
            replace_export(car,label,data)

def fit_access(car,groups,s,driver,reference):
    for key,pos in access(car,groups,s,driver,reference).items():
        name=key+'_GEN_VARIABLE'
        data=export_bytes(car,name)
        upsert_vector(car,data,'RelativeLocation',pos)
        replace_export(car,name,data)


def front_glass(faces,body):
    """Separate distant camper windows from a front windscreen in an OBJ glass group.

    Only split on strong evidence. Keep paired windscreens and connected wraparound
    glass intact. Never classify a single loose windshield file by its location.
    """
    if len(faces)<3 or not body or not any(body.values()):return faces,[]
    (back,nose),(left,right),_=bounds(p for fs in body.values() for t in fs for p,_,_ in t)
    length=nose-back
    if length<100 or right-left<60:return faces,[]
    neighbors={}
    for i,face in enumerate(faces):
        for p,_,_ in face:neighbors.setdefault(tuple(round(x,2) for x in p),[]).append(i)
    seen=set()
    regions=[]
    for i in range(len(faces)):
        if i in seen:continue
        stack=[i];indices=set()
        while stack:
            j=stack.pop()
            if j in seen:continue
            seen.add(j);indices.add(j)
            for p,_,_ in faces[j]:stack.extend(neighbors.pop(tuple(round(x,2) for x in p),()))
        (a,b),(l,r),(u,v)=bounds(pt[0] for j in indices for pt in faces[j])
        regions.append((indices,(a+b)/2,(l+r)/2,(u+v)/2,r-l,v-u,b-a))
    if len(regions)==1:return faces,[]
    candidates=[row for row in regions if row[1]>back+length*.55 and row[4]>.18*(right-left)
                and row[5]>15 and row[6]<.3*length]
    if not candidates:return faces,[]
    # A shallow clerestory above the driver's windscreen is fixed glass.
    main=max(candidates,key=lambda t:t[4]*t[5])
    front=set()
    for idx,x,y,z,w,h,d in regions:
        if abs(x-main[1])<max(25,.09*length) and abs(z-main[3])<max(15,.66*main[5]):
            front.update(idx)
    if len(front)==len(faces):return faces,[]
    return [t for i,t in enumerate(faces) if i in front],[t for i,t in enumerate(faces) if i not in front]

def fuel_clearance(boxes,settings):
    """Leave a local recess in automatically generated side panels at the latch."""
    from cw.collision_core import quaternion,rotate
    center=settings.get('sockets',{}).get('socFuelCap')
    if not center:return boxes
    x,y,z=center
    result=[]
    for item in boxes:
        c,size,rot=item
        # Ignore the floor, wheel housings and unrelated side of the vehicle.
        if c[1]*y<=0 or size[1]>30 or abs(y-c[1])>size[1]/2+5:
            result.append(item);continue
        q=quaternion(rot)
        if abs(rotate((0,1,0),q)[1])<.98:
            result.append(item);continue
        local=rotate((x-c[0],y-c[1],z-c[2]),(-q[0],-q[1],-q[2],q[3]))
        a,b,h=[v/2 for v in size]
        if abs(local[1])>b+2:
            result.append(item);continue
        reach=14 if settings.get('fuelCap')=='Pickup' else 12
        l=max(-a,local[0]-reach);r=min(a,local[0]+reach)
        u=max(-h,local[2]-12);v=min(h,local[2]+12)
        if l>=r or u>=v:
            result.append(item);continue
        def section(lo,hi,bottom,top):
            if hi-lo<.1 or top-bottom<.1:return
            delta=rotate(((lo+hi)*.5,0,(bottom+top)*.5),q)
            result.append(([p+d for p,d in zip(c,delta)],[hi-lo,size[1],top-bottom],rot))
        section(-a,l,-h,h);section(r,a,-h,h)
        section(l,r,-h,u);section(l,r,v,h)
    return result
