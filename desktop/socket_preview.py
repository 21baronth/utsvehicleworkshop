"""Lightweight, socket-local fitting guides. Nothing here is added to a project or PAK."""
from math import cos, sin, pi, isfinite
import re
import struct
import shovel

from cabin_fit import DRIVER, PELVIS, WRISTS, GRIP
from cw.collision_core import quaternion, rotate
from fitting import BAY, sockets, property_list, body_triangles, package
from workshop import sub, cross, unit

# Representative accessories, read only from the user's own stock archive.
ITEMS={
    'socSteeringWheel':('Standard wheel','SM_Item_SteeringWheel_1'),
    'socCassette':('Cassette','SM_Item_Cassette_1'),
    'socBumperFront':('Front bumper 1','SM_Item_BumperFront_1'),
    'socCarLabel':('Badge 4','SM_Item_CarLabel_4'),
    'socRoofSlot1':('Roof rack 1','SM_Item_CarRoof_1'),
    'socSpoiler':('Spoiler 1','ITEM_Spoiler_1'),
    'socOrnament':('Ornament 1','SM_Item_CarOrnament_1_full'),
    shovel.NAME:('Long shovel','SM_Item_Shovel_2'),
    'socHolder':('Fuel can holder','SM_Item_Holder_GasCanister'),
}
MESHES={item[1] for item in ITEMS.values()} | {
    'SM_Item_Holder_OilCanister','SM_Item_Holder_WaterCanister',
    'SM_Item_GasCanister_Full','SM_Item_OilCanister_Full','SM_Item_WaterCanister'}
ZERO=(0,0,0)

def transforms(files):
    if not hasattr(files,'guide_transforms'):
        mesh=package(files,'SM_Car_Hamster_Body')[1]
        result={}
        for name,_,data in sockets(mesh):
            props=property_list(mesh,data)[0]
            def vector(key,default):
                if key not in props:return default
                return struct.unpack_from('<fff',data,props[key].value)
            result[name]=(vector('RelativeRotation',ZERO),vector('RelativeScale',(1,1,1)))
        files.guide_transforms=result
    return files.guide_transforms

def driver():
    """Seated mannequin in vehicle axes. The stock pivot is well outside the torso."""
    def section(a,b,width,depth):
        axis=unit(sub(b,a))
        u=unit(cross(axis,(0,1,0)))
        v=cross(axis,u)
        def ring(center):
            return [tuple(c+depth*x*cos(t*pi/4)+width*y*sin(t*pi/4)
                          for c,x,y in zip(center,u,v)) for t in range(8)]
        start,end=ring(a),ring(b)
        for i in range(8):
            yield start[i-1],start[i],end[i]
            yield end[i],end[i-1],start[i-1]
        for i in range(1,7):
            yield start[0],start[i+1],start[i]
            yield end[0],end[i],end[i+1]
    x,y,z=PELVIS
    yield from section((x,y,z-4),(x-5,y,z+56),19,12)
    yield from section((x-4,y,z+56),(x-3,y,z+65),7,7)
    yield from section((x,y,z+64),(x-2,y,z+92),10,12)
    for sign in (-1,1):
        knee=(x+43,y+sign*12,z+4)
        elbow=(x+14,y+sign*24,z+30)
        wrist=(WRISTS[0],WRISTS[1]+sign*25.6,WRISTS[2])
        yield from section((x,y+sign*11,z),knee,9,10)
        yield from section(knee,(x+60,knee[1],z-34),7,7)
        yield from section((x-6,y+sign*19,z+50),elbow,6,6)
        yield from section(elbow,wrist,5,5)
        yield from section(wrist,(wrist[0]+GRIP[0]+3,*wrist[1:]),5,4)

def simplify(label,triangles):
    """Weld seams and cluster dense meshes, keeping their original attachment origin."""
    lookup={}
    def index(p):
        p=tuple(round(n,3) for n in p)
        return lookup.setdefault(p,len(lookup))
    faces=[tuple(map(index,t)) for t in triangles]
    points=list(lookup)
    if not points or not all(isfinite(c) for p in points for c in p):return None
    spans=[max(a)-min(a) for a in zip(*points)]
    size=' × '.join(f'{d:.1f}' for d in spans)
    if len(faces)>420:
        # Decimate a copy. Normalizing each axis keeps thin sheet metal and glass.
        low=[min(a) for a in zip(*points)]
        for count in (14,9,6,4,3):
            cells={};sums=[];mapping=[]
            for p in points:
                cell=tuple(round((v-a)*count/max(1,d)) for v,a,d in zip(p,low,spans))
                i=cells.setdefault(cell,len(cells))
                if i==len(sums):sums.append([0,0,0,0])
                for j in range(3):sums[i][j]+=p[j]
                sums[i][3]+=1
                mapping.append(i)
            reduced={}
            for a,b,c in faces:
                tri=(mapping[a],mapping[b],mapping[c])
                if len(set(tri))==3:reduced.setdefault(tuple(sorted(tri)),tri)
            if len(reduced)<=420:break
        points=[tuple(round(v/n,3) for v in (x,y,z)) for x,y,z,n in sums]
        faces=list(reduced.values())
    if not faces:return None
    # Suppress triangulation diagonals. Smooth edges appear only on the silhouette.
    adjacent={};normals=[]
    for i,(a,b,c) in enumerate(faces):
        normals.append(unit(cross(sub(points[b],points[a]),sub(points[c],points[a]))))
        for u,v in ((a,b),(b,c),(c,a)):
            adjacent.setdefault((min(u,v),max(u,v)),[]).append(i)
    edges=[]
    for (a,b),pair in adjacent.items():
        if len(pair)==2 and sum(x*y for x,y in zip(normals[pair[0]],normals[pair[1]]))>.72:
            edges.append((a,b,*pair))
        else:edges.append((a,b))
    # Leave the actual socket centered, even for asymmetric parts such as doors.
    radius=max(sum(c*c for c in p)**.5 for p in points)
    zoom=max(.3,min(64,185/max(1,radius)))
    return dict(label=f'{label} · {size} cm',points=points,faces=faces,edges=edges,zoom=zoom)

def model(files,groups,original,anchors,settings,name,engine='VRUM'):
    """Cache per socket and source mesh. Dragging only changes the final translation."""
    from standalone import preview_fuel_cap
    import engine_bay
    part=next((k for k,v in anchors.items() if v==name),None)
    mesh=groups.get(part,original.get(part))
    stock=transforms(files)
    rotation,scale=stock.get(name,(ZERO,(1,1,1)))
    if name==shovel.NAME:_,rotation,scale=shovel.stock(files)
    if name.startswith('socHolder') and settings.get('uprightHolders'):rotation=(0,rotation[1],0)
    if name in BAY or name==shovel.NAME or name.startswith('socHolder'):
        rotation=settings.get('rotations',{}).get(name,rotation)
    donor=settings.get('fuelCap','Hamster')
    key=(tuple(rotation),donor if name=='socFuelCap' else None,engine if name=='socEngine' else None)
    cache=files.__dict__.setdefault('socket_guides',{})
    old=cache.get(name)
    if old and old[0] is mesh and old[1]==key:return old[2]
    def triangles(g):
        return (tuple(v[0] for v in tri) for fs in g.values() for tri in fs)
    def make():
        if name==DRIVER:return simplify('Seated driver estimate',driver())
        if part:
            if not mesh:return None
            return simplify('Fitted panel' if part in groups else 'Stock panel',triangles(mesh))
        if name=='socFuelCap':
            faces=preview_fuel_cap(files,dict(sockets={name:ZERO},fuelCap=donor))
            return simplify(donor+' fuel cap',triangles({0:faces}))
        if name in BAY:
            # Match Edit engine bay, including the engine variant and user rotation.
            title=(engine,'Battery','Radiator')[BAY.index(name)]
            faces=engine_bay.component(files,title,(ZERO,rotation))
            return simplify(title,triangles({0:faces}))
        item=ITEMS.get('socHolder' if name.startswith('socHolder') else name)
        if not item:return None
        title,label=item
        # Cooked meshes with numbered FNames store the suffix separately.
        raw=body_triangles(package(files.guide_assets,label)[1],re.sub(r'_\d+$','',label))
        q=quaternion(rotation)
        def place(p):return rotate(tuple(a*b for a,b in zip(p,scale)),q)
        return simplify(title,(tuple(map(place,t)) for t in triangles(raw)))
    try:result=make()
    except (KeyError,ValueError,IndexError,struct.error):
        # An optional item missing from a game build must never block placement.
        result=None
    cache[name]=(mesh,key,result)
    return result
