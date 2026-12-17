"""Cabin coordinates in vehicle-local cm, shared by the two editors and the PAK writer."""
from math import dist
from statistics import median
from Build_SIERRA import read_vector,sockets
from workshop import package,export_bytes
from panels import sample
from interior import xyz

DRIVER='socDriver'
WHEEL='socSteeringWheel'
TAPE='socCassette'
POINTS=(DRIVER,WHEEL,TAPE)

# Local offsets measured with the game's Muscle_Driver animation and wheel 1.
# The character pivot is near the centreline. Its seated pelvis is far to the left.
PELVIS=(5.85,-44.78,44.63)
WRISTS=(50.74,-44.59,96.0)
# The rim sits 7.7 cm behind and 2.1 cm above the socket. Grip at mid-palm.
GRIP=(6.5,0.,0.)
RIM=(-7.7,0.,2.1)
ZERO=(0.,0.,0.)

def translate(point,target,origin=ZERO):
    return [x+(b-a) for x,b,a in zip(point,target,origin)]

def stock(files):
    cached=getattr(files,'_cabin_anchors',None)
    if cached is not None:return cached
    car=package(files,'CAR_Hamster')[1]
    mesh=package(files,'SM_Car_Hamster_Body')[1]
    refs={k:read_vector(mesh,d,'RelativeLocation') for k,_,d in sockets(mesh) if k in POINTS}
    for name in ('armInside','childMagnitola'):
        refs[name]=read_vector(car,export_bytes(car,name+'_GEN_VARIABLE'),'RelativeLocation')
    if hasattr(files,'__dict__'):files._cabin_anchors=refs
    return refs

def shifts(refs,layout,settings):
    shift=[0.,0.,-layout['drop']*.7]
    radio=settings.get('interior',{}).get('mounts',{}).get('Radio')
    return {WHEEL:shift,TAPE:shift if radio is None else translate(xyz(radio),ZERO,refs['childMagnitola'])}

def eye(refs,driver,layout):
    # Never apply the body drop again to an already seated driver.
    pos=translate(refs['armInside'],driver,refs[DRIVER])
    if layout.get('roof') is not None:pos[2]=min(pos[2],layout['roof']-19)
    return pos

def steering(driver):
    return translate(translate(driver,WRISTS),GRIP,RIM)

def controls(refs,layout,wheel):
    # A long cab can put the donor gauges between the wheel and the driver.
    # Shift the unedited instrument cluster as a unit, ahead of the new column.
    if not layout.get('roof') or wheel[0]-refs[WHEEL][0]<10:return {}
    shift=translate(wheel,ZERO,refs[WHEEL])
    moves={k:shift for k in ('Speedometer','Fuel gauge','Warning lamps','Ignition','Pedals')}
    # Keep the centre switches clear of the driver's forearm, on the centreline.
    for name in ('Hazards','Headlights','Aux lights'):
        moves[name]=[shift[0],0.,-layout['drop']*.7]
    return moves

def seat(body,hint,roof):
    """Look for a cushion in front of a raised backrest on the driver side.

    Sample in the fitted mesh, including through roofed cabins. Reject thin trim,
    floors without back support and slopes. Prefer a broad patch under the driver.
    """
    if not roof:return None
    rear=round((hint[0]-68)/4)*4
    lateral=round((hint[1]+PELVIS[1])/4)*4
    xs=list(range(rear,rear+176,4))
    ys=list(range(lateral-36,lateral+37,4))
    inside={k:[f for f in fs if all(v[0][2]<roof-18 for v in f)] for k,fs in body.items()}
    z=sample(inside,'Hood',xs,ys)
    best=None
    for i in range(4,len(xs)-8):
        for j in range(3,len(ys)-3):
            # ~24 x 30 cm of support, directly ahead of an upright face.
            surface=[z.get((i+u,j+v)) for u in (0,3,6,8) for v in (-3,0,3)]
            if None in surface or max(surface)-min(surface)>10:continue
            h=median(surface)
            if not 73<=roof-h<=140:continue
            back=[max(z.get((i-u,j+v),-1e6) for u in (1,2,3,4)) for v in (-2,0,2)]
            if min(back)-h<18:continue
            width=sum(abs(z.get((i+4,j+v),-1e6)-h)<8 for v in range(-5,6))
            # The pelvis is near the back edge of the cushion. Allow for
            # compression and reserve room for the character's hair under the roof.
            point=[xs[i]-PELVIS[0],ys[j]-PELVIS[1],min(h+6-PELVIS[2],roof-145)]
            score=abs(point[0]-hint[0])+.9*abs(ys[j]-lateral)+abs(point[2]-hint[2])*.55-3*width
            if best is None or score<best[0]:best=score,point
    return best[1] if best else None

def fitted(refs,body,layout,settings,hint=None,focus=None):
    offsets=shifts(refs,layout,settings)
    tape=translate(refs[TAPE],offsets[TAPE])
    if focus==TAPE:return {TAPE:tape}
    if focus==WHEEL:
        current=settings['sockets'][DRIVER]
        if not layout.get('roof') and dist(current,refs[DRIVER])<.01:
            return {WHEEL:list(refs[WHEEL])}
        return {WHEEL:steering(current)}
    driver=list(hint or refs[DRIVER])
    found=None
    if layout.get('roof') is not None:
        driver[2]=min(refs[DRIVER][2]-layout['drop']*.7,layout['roof']-145)
        wheel=settings.get('sockets',{}).get(WHEEL)
        if wheel and dist(wheel,refs[WHEEL])>30:
            # A forward cab or a camper can put the cushion far from the donor.
            # Start behind the column and find the underside of the local roof.
            hint=[wheel[0]-WRISTS[0],wheel[1]-WRISTS[1],wheel[2]-WRISTS[2]]
            above=[v[0][2] for fs in body.values() for f in fs for v in f
                   if abs(v[0][0]-hint[0])<85 and abs(v[0][1]-wheel[1])<65 and v[0][2]>wheel[2]+60]
            ceiling=min(above+[layout['roof']])
            found=seat(body,hint,ceiling)
            if found and (abs(found[0]-hint[0])>36 or abs(found[1]-hint[1])>22):found=None
        driver=found or seat(body,driver,layout['roof']) or driver
    if focus==DRIVER:return {DRIVER:driver}
    if not layout.get('roof') and dist(driver,refs[DRIVER])<.01:
        wheel=translate(refs[WHEEL],offsets[WHEEL])
    else:wheel=steering(driver)
    if found:
        # Keep the hub behind manually mounted instruments in a short cab.
        mounts=settings.get('interior',{}).get('mounts',{})
        gauge=mounts.get('Speedometer')
        if gauge and driver[0]+38<gauge[0]<wheel[0]+12:
            wheel[0]=gauge[0]-12
    return {DRIVER:driver,WHEEL:wheel,TAPE:tape}

def resolve(files,groups,layout,settings):
    """Keep editable positions in final space. Earlier saves stored pre-drop XYZ.

    Only apply the change since the last preview. This preserves manual offsets
    when changing the radio, undoing edits or opening an already converted file.
    """
    refs=stock(files)
    current=settings.get('sockets',{})
    previous=settings.get('cabinFrame',{})
    offsets=shifts(refs,layout,settings)
    points={k:list(current.get(k,refs[k])) for k in POINTS}
    for k,shift in offsets.items():
        old=previous.get(k,ZERO) if k in current else ZERO
        if old!=shift:points[k]=translate(points[k],shift,xyz(old))
    # Fit untouched defaults on first import. Keep custom points on existing builds.
    imported='Body' in groups and layout.get('roof') is not None
    if imported and not previous.get('fitted') and dist(points[DRIVER],refs[DRIVER])<.001:
        suggested=fitted(refs,groups['Body'],layout,settings)
        points[DRIVER]=suggested[DRIVER]
        if dist(points[WHEEL],translate(refs[WHEEL],offsets[WHEEL]))<.01:
            points[WHEEL]=suggested[WHEEL]
    # Keep the user's column adjustment when moving the seat. An explicit
    # wheel edit (including a bulk fit) wins over the inherited translation.
    linked=previous.get('linkWheel',True)
    parent=previous.get('driver')
    child=previous.get('column')
    if linked and parent and child and dist(child,points[WHEEL])<.0001:
        points[WHEEL]=translate(points[WHEEL],points[DRIVER],parent)
    frame=dict(offsets,fitted=imported or previous.get('fitted',False),
               driver=points[DRIVER][:],column=points[WHEEL][:],linkWheel=linked)
    return points,frame,eye(refs,points[DRIVER],layout)

def sync(files,groups,layout,settings):
    points,frame,camera=resolve(files,groups,layout,settings)
    settings['sockets'].update(points)
    settings['cabinFrame']=frame
    return camera
