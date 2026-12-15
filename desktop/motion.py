"""Collision fitted to closed, part-local surfaces. Preview never mutates the mesh."""
from math import isfinite,prod

DETAIL={'Stock':(0,0),'Light':(12,2),'Balanced':(48,4),'Detailed':(80,8)}
# Measured in the game. The open hatch's Euler triple (-82,180,180) is -98 pitch.
SWING={'DoorFrontLeft':(1,65),'DoorFrontRight':(1,-65),
       'DoorRearLeft':(1,65),'DoorRearRight':(1,-65),'Hood':(0,60),'DoorTrunk':(0,-98)}

def angle(part,amount):
    axis,end=SWING[part]
    r=[0,0,0]
    r[axis]=end*amount/100
    return r

def clip(polys,axis,pos):
    # Clip crossing triangles instead of assigning whole triangles by centroid.
    low=[];high=[]
    for face in polys:
        ds=[v[axis]-pos for v in face]
        if max(ds)<=0:low.append(face);continue
        if min(ds)>=0:high.append(face);continue
        left=[];right=[]
        for i,v in enumerate(face):
            a,b=ds[i-1],ds[i]
            if a*b<0:
                pt=tuple(x+(y-x)*a/(a-b) for x,y in zip(face[i-1],v))
                left.append(pt);right.append(pt)
            if b<=0:left.append(v)
            if b>=0:right.append(v)
        low.append(left);high.append(right)
    return low,high

def extent(polys):
    pts=[v for poly in polys for v in poly]
    return [(min(c),max(c)) for c in zip(*pts)]

def surface_boxes(groups,limit,doors=None):
    faces=[tuple(v[0] for v in t) for tris in groups.values() for t in tris]
    if not faces:raise ValueError('Cannot fit collision to an empty mesh')
    def cell(polys):
        bounds=extent(polys)
        sizes=[hi-lo for lo,hi in bounds]
        if not all(isfinite(v) for v in sizes):raise ValueError('Invalid mesh bounds')
        return prod(max(x,2) for x in sizes),bounds,polys
    cells=[cell(faces)]
    if limit>=12:
        # Separate the side skins from the cabin. Otherwise a fender or
        # rear pillar can fill the space below an open hood or hatch.
        left,right=cells[0][1][1]
        width=right-left
        if width>30:
            edge,rest=clip(faces,1,left+.16*width)
            center,other=clip(rest,1,right-.16*width)
            cells=[cell(center)] if center else []
            for side,skin in [('Left',edge),('Right',other)]:
                # Keep pillars and sills in their own regions. Without these
                # splits a bounding box can stretch across a door opening.
                if not skin:continue
                if not doors or limit<32:
                    cells.append(cell(skin));continue
                for ranges in sorted(doors.get(side,[])):
                    (x0,x1),_,(z0,z1)=ranges
                    dx,dz=x1-x0,z1-z0
                    if dx<12 or dz<12:continue
                    before,rest=clip(skin,0,x0+.12*dx)
                    opening,skin=clip(rest,0,x1-.12*dx)
                    sill,above=clip(opening,2,z0+.275*dz)
                    middle,roof=clip(above,2,z1-.09*dz)
                    # Keep the two jambs from spanning the center of the opening.
                    jamb,interior=clip(middle,0,x0+.25*dx)
                    interior,far=clip(interior,0,x1-.30*dx)
                    for group in (before,sill,jamb,interior,far,roof):
                        if group:cells.append(cell(group))
                if skin:cells.append(cell(skin))
    # Split the largest occupied volume first. Prefer planes that expose
    # empty space, with a fallback to the longest axis for continuous shells.
    while len(cells)<limit:
        i=max(range(len(cells)),key=lambda j:cells[j][0])
        vol,bb,polys=cells[i]
        if vol<=0:break
        size=[b-a for a,b in bb]
        best=None
        for axis,(a,b) in enumerate(bb):
            if b-a<6 or b-a<max(size)*.2:continue
            lo,hi=clip(polys,axis,(a+b)/2)
            if not lo or not hi:continue
            l,h=cell(lo),cell(hi)
            score=(vol-l[0]-h[0])/vol+.09*size[axis]/max(size)
            if best is None or score>best[0]:best=score,l,h
        if best is None:
            cells[i]=(0,bb,polys)
        else:cells[i:i+1]=best[1:]
    return [[[round((a+b)/2,5) for a,b in bb],
             [round(max(2,b-a),5) for a,b in bb],[0,0,0]] for _,bb,_ in cells]

def generate(groups,level,sockets=None):
    body,panel=DETAIL[level]
    if not body:return {}
    doors={'Left':[],'Right':[]}
    for k,hinge in [('DoorFrontLeft','socDoorLeft'),('DoorFrontRight','socDoorRight'),
                    ('DoorRearLeft','socDoorLeft_Rear'),('DoorRearRight','socDoorRight_Rear')]:
        if k not in groups or not sockets or hinge not in sockets:continue
        spans=extent([[v[0] for v in t] for ts in groups[k].values() for t in ts])
        doors['Left' if k.endswith('Left') else 'Right'].append(
            [(a+off,b+off) for (a,b),off in zip(spans,sockets[hinge])])
    return {k:surface_boxes(v,body if k=='Body' else panel,doors)
            for k,v in groups.items() if k=='Body' or k in SWING}
