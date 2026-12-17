"""Assembled inspection layers. All additional geometry is in body space, for display only."""
import re
import struct
from math import cos, sin, radians
from cw.collision_core import quaternion, rotate
from workshop import package, body_triangles, export_bytes
from Build_SIERRA import read_vector
from fitting import BAY, cabin_layout, split, fan
import engine_bay
import interior
import socket_preview
import tire_fit
import mount_fit

VIEWS=('Game preview','Cabin cutaway')
GLASS='preview-glass'
TIRE='SM_Item_WheelTire_2_new'
RIM='SM_Item_WheelBody_6'
DASH={
    'Speedometer':'SM_CarScale_Body','Fuel gauge':'SM_CarScale_Body',
    'Radio':'SM_CarMagnitola','Hazards':'SM_BlinkButton','Ignition':'SM_Ignition',
    'Headlights':'SM_CarButton_Headlight','Aux lights':'SM_CarButton_Headlight',
    'Shifter':'SM_CarGearStick_Default','Handbrake':interior.BASE,
    'Pedals':'SM_Veh_Attach_Pedal_Short_03',
    'Warning lamps':None,
}
# Child actor labels stay out of the exported asset library.
PEDALS='BP_CarPedalModule'
GAUGES={'Speedometer':'BP_CarScale_Speedometer','Fuel gauge':'BP_CarScale_Fuel'}
BRAKE_SLOT='SM_Veh_Attach_Handbrake_Slot_01'
EXTRAS={mount_fit.BRAKE,mount_fit.SUSPENSION,TIRE,RIM,BRAKE_SLOT,PEDALS,*GAUGES.values(),*filter(None,DASH.values()),
        'SM_CarScale_BodyBack','SM_CarScale_Arrow','SM_Veh_Attach_Pedal_Short_01','SM_Veh_Attach_Pedal_Long_03'}
ZERO=(0,0,0)
UNIT=(1,1,1)

def mesh(files,label):
    cache=files.__dict__.setdefault('assembled_meshes',{})
    if label not in cache:
        try:
            pkg=package(files.guide_assets,label)[1]
            # Numbered Unreal names may keep their suffix outside the name map.
            key=label if label in pkg.names else re.sub(r'_\d+$','',label)
            cache[label]=body_triangles(pkg,key)
        except (KeyError,ValueError,IndexError,struct.error):
            # Optional accessories vary between game builds.
            cache[label]={}
    return cache[label]


def component_pose(pkg,component):
    data=export_bytes(pkg,component+'_GEN_VARIABLE')
    return (read_vector(pkg,data,'RelativeLocation') or ZERO,
            read_vector(pkg,data,'RelativeRotation','Rotator') or ZERO,
            read_vector(pkg,data,'RelativeScale3D') or UNIT)

def mount(target,files,label,colors,center,rotation=ZERO,scale=UNIT,child=None):
    q=quaternion(rotation)
    if child:
        offset,angles,size=child
        local_q=quaternion(angles)
    points={}
    def place(v):
        p,n,uv=v
        if p not in points:
            point=p
            if child:
                shifted=rotate([a*b for a,b in zip(p,size)],local_q)
                point=[a+b for a,b in zip(shifted,offset)]
            local=rotate([a*b for a,b in zip(point,scale)],q)
            points[p]=tuple(a+b for a,b in zip(local,center))
        return points[p],n,uv
    for slot,faces in mesh(files,label).items():
        target.setdefault(colors[slot%len(colors)],[]).extend(tuple(map(place,t)) for t in faces)

def wheels(files,s):
    if not files.tires:return {}
    spec=tire_fit.specification(files,s)
    result={}
    for key,(x,y,_) in spec['centers'].items():
        center=(x,y,spec['rest'])
        size=spec['scale']
        scale=(size,size if key.endswith('L') else -size,size)
        layer=result['Preview'+key]={}
        mount(layer,files,TIRE,('#303339',),center,scale=scale)
        mount(layer,files,RIM,('#b6b7ae','#494e53'),center,scale=scale)
    # The game moves the suspension from template height to the hubs at runtime.
    for name,part,pos,scale,rotation in mount_fit.running_gear(package(files,'CAR_Hamster')[1],s):
        if part==mount_fit.SUSPENSION:
            layer=result['PreviewAxle'+('F' if 'Front' in name else 'R')]={}
            colors=('#46484c',)
        else:
            layer=result['Preview'+name.split('_')[0][-2:]]
            colors=('#818589','#6f4944')
        mount(layer,files,part,colors,(*pos[:2],spec['rest']),rotation,scale)
    return result

def wheel_pose(scene,ranges,pose,rest):
    moving=scene.copy()
    for tire in pose['tires']:
        x,y,z=tire['center']
        angle=radians(tire['yaw'])
        c,d=cos(angle),sin(angle)
        for i in ranges.get('Preview'+tire['key'],()):
            slot,face=scene[i]
            moving[i]=(slot,tuple((x+c*(a-x)-d*(b-y),y+d*(a-x)+c*(b-y),h+z-rest) for a,b,h in face))
        if tire['key'].endswith('L'):
            for i in ranges.get('PreviewAxle'+tire['key'][0],()):
                slot,face=scene[i]
                moving[i]=(slot,tuple((a,b,h+z-rest) for a,b,h in face))
    return moving

def equipment(files,s,layout,engine):
    result={}
    sockets=s['sockets']
    for key,label,color in zip(BAY,(engine,'Battery','Radiator'),('#999996','#36434e','#787f85')):
        if key in sockets:
            rot=s.get('rotations',{}).get(key,files.layouts['Hamster']['bay'][key][1])
            result[color]=engine_bay.component(files,label,(sockets[key],rot))
    stock=socket_preview.transforms(files)
    for name in ('socSteeringWheel','socCassette'):
        if name in sockets:
            mount(result,files,socket_preview.ITEMS[name][1],('#25292e',),sockets[name],*stock.get(name,(ZERO,UNIT)))
    car=package(files,'CAR_Hamster')[1]
    overrides=s.get('interior',{}).get('mounts',{})
    anchors=interior.anchors(files,layout,s)
    for name,label in DASH.items():
        if s.get('cabin')=='minimal' and name in ('Shifter','Handbrake') and name not in overrides:continue
        center=overrides.get(name,anchors[name])
        base,rotation,scale=component_pose(car,interior.CONTROLS[name])
        if name=='Warning lamps':
            # The indicator sprites sit on a scaled 100 cm cube in the stock actor.
            result['#262c30']=list(interior.solid(center,[11*scale[0],42.7*scale[1],1.7*scale[2]],-radians(rotation[0])))
            continue
        colors=('#ce6649',) if name=='Hazards' else ('#484e55','#93989b','#1c2022')
        mount(result,files,label,colors,center,rotation,scale)
        if name=='Handbrake':
            slot,rot,size=component_pose(car,interior.BASE)
            origin=[a+b-c for a,b,c in zip(center,slot,base)]
            mount(result,files,BRAKE_SLOT,colors,origin,rot,size)
        if name not in GAUGES and name!='Pedals':continue
        components=(('meshClutch','SM_Veh_Attach_Pedal_Short_01','#383c40'),
                    ('meshGas','SM_Veh_Attach_Pedal_Long_03','#464b50')) if name=='Pedals' else (
                    ('meshBack','SM_CarScale_BodyBack','#dedccc'),('meshArrow','SM_CarScale_Arrow','#d76135'))
        try:
            pkg=package(files.guide_assets,GAUGES.get(name,PEDALS))[1]
            for component,part,color in components:
                mount(result,files,part,(color,),center,rotation,scale,component_pose(pkg,component))
        except (KeyError,ValueError,IndexError,struct.error):
            # Older stock archives may only supply the main instrument mesh.
            continue
    return result

def below(faces,height):
    """Clip a temporary roof section without losing UVs along the cut."""
    for face in faces:
        if all(v[0][2]<=height for v in face):yield face
        elif any(v[0][2]<height for v in face):
            yield from fan(split(face,lambda p:height-p[2])[0])

def assemble(files,visible,groups,s,view,engine='VRUM'):
    layout=cabin_layout(groups,s)
    cutaway=view=='Cabin cutaway'
    wheel=s['sockets'].get('socSteeringWheel',(0,0,130))
    ceiling=max(wheel[2]+10,min(wheel[2]+36,(layout['roof'] or 201)-45))
    result={}
    for part,slots in visible.items():
        if cutaway and (part.startswith(('DoorFront','DoorRear')) or part=='Windshield'):continue
        layer=result[part]={}
        for slot,faces in slots.items():
            if cutaway and part=='Body':faces=list(below(faces,ceiling))
            if slot==1 or part=='Windshield':
                layer.setdefault(GLASS,[]).extend(faces)
            else:layer[slot]=faces
    if not cutaway and s.get('holders'):
        from holders import preview
        for row in s['holders']:
            part=row['part']
            if part in result:
                preview(result[part],files,row)
    result['Equipment']=equipment(files,s,layout,engine)
    result.update(wheels(files,s))
    return result
