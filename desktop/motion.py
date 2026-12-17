"""Collision fitted to closed, part-local surfaces. Preview never mutates the mesh."""
from math import isfinite,prod

DETAIL={'Stock':(0,0),'Light':(12,2),'Balanced':(48,4),'Detailed':(80,8),'Sloped':(48,4),'Surface':(96,16)}
# Measured in the game. The open hatch's Euler triple (-82,180,180) is -98 pitch.
SWING={'DoorFrontLeft':(1,65),'DoorFrontRight':(1,-65),
       'DoorRearLeft':(1,65),'DoorRearRight':(1,-65),'Hood':(0,60),'DoorTrunk':(0,-98)}

REAR_HOOD_ANGLE=-98

def swings(settings,groups):
    result=dict(SWING)
    if settings.get('fit',{}).get('Hood',{}).get('rearHood'):result['Hood']=(0,REAR_HOOD_ANGLE)
    if settings.get('dropGate'):result['DoorTrunk']=(0,90)
    if settings.get('rearHinges'):
        result.update(DoorRearLeft=(1,-65),DoorRearRight=(1,65))
    if 'Bedbox' in groups:result['Bedbox']=(0,-78)
    return result

def angle(part,amount,spec=None):
    axis,end=(spec or SWING)[part]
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

def notch_band(part,spec):
    """Reserve a thin collision region across the deepest inward corner."""
    if not (spec.get('follow') or spec.get('gap')) or any(spec.get('angles',[])):return
    points=spec.get('outline')
    if not points:return
    from panels import projection,cut_plane
    axes=projection(cut_plane(part,spec))[:2]
    # Surface picks also carry signed depth. The notch test uses only the
    # two cut-plane coordinates, even in a mixed legacy and 3D outline.
    points=[p[:2] for p in points]
    winding=sum(x*v-y*u for (x,y),(u,v) in zip(points,points[1:]+points[:1]))
    best=4
    band=None
    for n,p in enumerate(points):
        a,b=points[n-1],points[(n+1)%len(points)]
        dx,dy=b[0]-a[0],b[1]-a[1]
        cross=dx*(p[1]-a[1])-dy*(p[0]-a[0])
        if cross*winding<=0:continue
        depth=abs(cross)/max(1e-8,(dx*dx+dy*dy)**.5)
        t=int(abs(dx)<abs(dy))
        if depth<=best or (a[t]-p[t])*(b[t]-p[t])>=0:continue
        axis=axes[t]
        scale=spec.get('size',[100]*3)[axis]/100
        half=min(abs(a[t]-p[t]),abs(b[t]-p[t]))*.2*scale
        if half<2:continue
        center=(p[t]-spec['pivot'][axis])*scale+spec.get('shift',[0]*3)[axis]
        best=depth;band=(axis,center-half,center+half)
    return band

def surface_boxes(groups,limit,doors=None,band=None):
    faces=[tuple(v[0] for v in t) for tris in groups.values() for t in tris]
    if not faces:raise ValueError('Cannot fit collision to an empty mesh')
    def cell(polys):
        bounds=extent(polys)
        sizes=[hi-lo for lo,hi in bounds]
        if not all(isfinite(v) for v in sizes):raise ValueError('Invalid mesh bounds')
        return prod(max(x,2) for x in sizes),bounds,polys
    cells=[cell(faces)]
    if band and limit>=4:
        axis,low,high=band
        left,rest=clip(faces,axis,low)
        center,right=clip(rest,axis,high)
        if left and center and right:cells=list(map(cell,(left,center,right)))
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

def generate(groups,level,sockets=None,fit=None,assets=None):
    body,panel=DETAIL[level]
    if not body:return {}
    doors={'Left':[],'Right':[]}
    if level!='Surface':
        hinges=[('DoorFrontLeft','socDoorLeft'),('DoorFrontRight','socDoorRight'),
                        ('DoorRearLeft','socDoorLeft_Rear'),('DoorRearRight','socDoorRight_Rear')]
        for k,hinge in hinges:
            if k not in groups or not sockets or hinge not in sockets:continue
            spans=extent([[v[0] for v in t] for ts in groups[k].values() for t in ts])
            doors['Left' if k.endswith('Left') else 'Right'].append(
                [(a+off,b+off) for (a,b),off in zip(spans,sockets[hinge])])
    def fitted(k,v):
        if level=='Surface':
            from cw.surface import surface_boxes as shell
            # Surface fitting depends only on ordered local positions and the box budget.
            # Keep one entry per component and return independent editable boxes.
            from copy import deepcopy
            budget,spacing,thickness=(body,7.5,5.) if k=='Body' else (panel,3.,3.)
            faces=tuple(tuple(tuple(pt[0]) for pt in tri) for tris in v.values() for tri in tris)
            cache=assets.__dict__.setdefault('_surface_cache',{}) if hasattr(assets,'__dict__') else {}
            key=(budget,spacing,thickness,faces)
            old=cache.get(k)
            if old and old[0]==key:return deepcopy(old[1])
            result=shell(faces,budget,spacing,thickness)[0]
            cache[k]=(key,deepcopy(result))
            return result
        band=notch_band(k,(fit or {}).get(k,{}))
        if level=='Sloped' and k!='Body' and not band and not (fit or {}).get(k,{}).get('outline'):
            from cw.angled import panel_box
            box=panel_box([[pt[0] for pt in tri] for tris in v.values() for tri in tris])
            if box:return [box]
        return surface_boxes(v,body if k=='Body' else panel,doors,band)
    return {k:fitted(k,v) for k,v in groups.items() if k=='Body' or k in SWING or k=='Bedbox' or (level=='Surface' and k=='Windshield')}
