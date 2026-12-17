"""Opt-in clearance repairs in vehicle centimeters. No imported faces are discarded."""
from copy import deepcopy
from math import dist, isfinite
import engine_bay as bay
from assembly import mesh_box
from fitting import transform, BAY
from motion import swings, angle
from panels import clearance
from workshop import bounds, sub

FRONT = ('DoorFrontLeft','DoorFrontRight')


def pieces(mesh):
    """Group welded vertices across UV seams, keeping separate handles rigid."""
    faces = [(slot,i,t) for slot,fs in mesh.items() for i,t in enumerate(fs)]
    parent = list(range(len(faces)))
    def root(i):
        while parent[i]!=i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    vertices = {}
    for i,(_,_,face) in enumerate(faces):
        for point,_,_ in face:
            key = tuple(round(x,3) for x in point)
            a,b = root(i),root(vertices.setdefault(key,i))
            parent[max(a,b)] = min(a,b)
    groups = {}
    for i,row in enumerate(faces):
        groups.setdefault(root(i),[]).append(row)
    return groups


def trim_offsets(mesh, offsets):
    """Saved offsets identify a rigid island in the original named panel."""
    result = {slot:list(fs) for slot,fs in mesh.items()}
    islands = pieces(mesh)
    for item in offsets:
        rows = islands.get(item['start'],[])
        if not rows or len(rows)!=item['count'] or any(slot==1 for slot,_,_ in rows):
            raise ValueError('Panel trim changed. Reset its fit and inspect again.')
        dx = item.get('x')
        if type(dx) not in (float,int) or not isfinite(dx) or abs(dx)>4:
            raise ValueError('Invalid inner trim adjustment.')
        for slot,i,face in rows:
            result[slot][i] = tuple(((p[0]+dx,p[1],p[2]),n,uv) for p,n,uv in face)
    return result


def flatten(mesh):
    return [t for fs in mesh.values() for t in fs]


def near_body(body, region):
    return bay.triangles([t for fs in body.values() for t in fs
        if all(max(row)>=a and min(row)<=b for row,(a,b) in zip(zip(*(v[0] for v in t)),region))])


def overlaps(fixed, moving):
    return bool(bay.crossings(fixed,bay.triangles(moving)))


def pose(mesh, pivot, rot, rotate):
    return flatten(transform(mesh,(1,1,1),rot,pivot,rotate))


def reduce_trim(panel, pivot, fixed, rotate, sign, skin):
    """Try sliding only a small, disconnected inner trim island along the panel."""
    adjustments = []
    box = mesh_box(panel)
    for start,rows in pieces(panel).items():
        if any(slot==1 for slot,_,_ in rows):continue
        pts = [v[0] for _,_,f in rows for v in f]
        shape = bounds(pts)
        if (max(sign*(p[1]+pivot[1]) for p in pts)>=skin-1 or
                any(shape[i][1]-shape[i][0]>.58*(box[i][1]-box[i][0]) for i in (0,2))):
            continue
        island = {0:[f for _,_,f in rows]}
        if not overlaps(fixed,pose(island,pivot,(0,0,0),rotate)):continue
        for dx in (-1,1,-2,2,-3,3):
            if shape[0][0]+dx<box[0][0] or shape[0][1]+dx>box[0][1]:continue
            pos = [pivot[0]+dx,*pivot[1:]]
            if not overlaps(fixed,pose(island,pos,(0,0,0),rotate)):
                adjustments.append(dict(start=start,count=len(rows),x=dx))
                break
    return adjustments


def proposal(key, groups, s, anchors, rotate):
    old = s['sockets'][anchors[key]]
    source = groups[key]
    box = mesh_box(source)
    (lo,hi),(left,right),(bottom,top) = [(a+p,b+p) for (a,b),p in zip(box,old)]
    length,width,height = hi-lo,right-left,top-bottom
    if min(length,width,height)<.1:return
    center = [(a+b)*.5 for a,b in box]
    pivot = list(old)
    drop = key=='DoorTrunk'
    if drop:
        # A shallow low service flap recessed under a rear wall cannot lift
        # through the floor. Never change a full-size hatch or pickup tailgate.
        floor = mesh_box(groups['Body'])[2][0]
        if (s.get('dropGate') or hi>0 or height>35 or height>width*.45 or length<height or
                bottom-floor>15 or bottom-length<8 or s.get('interior',{}).get('trunk')):
            return
        inset = min(1.4,length*.06)
        pivot = [hi-inset,(left+right)*.5,bottom]
        scale = [1-inset/length,1-min(.025,2/width),1]
        shift = [-inset*scale[0],0,0]
        region = [(lo-height-4,hi+4),(left-4,right+4),(bottom-length-4,top+5)]
        note = f'Use a lower hinge for the low rear flap. Open down 90°. Inset the back edge {inset:.1f} cm and narrow by {width*(1-scale[1]):.1f} cm.'
    else:
        if length<40 or height<40:return
        sign = -1 if key.endswith('Left') else 1
        # Probe the leading edge itself, excluding mirrors and projecting handles.
        edge = [sign*(v[0][1]+old[1]) for f in flatten(source) for v in f
                if v[0][0]+old[0]>=hi-max(1,length*.01)]
        if not edge:return
        skin = max(edge)
        gap = min(.65,length*.007)
        lift = min(.75,height*.007)
        pivot = [hi-gap,sign*(skin+lift),old[2]]
        if dist(pivot,old)>min(length*.25,24):return
        scale = [1-2*gap/length,1,1-min(.015,1.75/height)]
        shift = [(center[i]+old[i]-pivot[i])*(1-scale[i]) for i in range(3)]
        shift[1] = sign*lift
        # Bias the seam slightly toward the sill to avoid scraping the step.
        shift[2] += min(.17,height*.003)
        region = [(lo-10,hi+width+6),(left-length if sign<0 else left-5,
                  right+length if sign>0 else right+5),(bottom-5,top+5)]
        note = f'Move the hinge to the outer leading edge and allow {gap*10:.1f} mm per side. Keep glass and trim together.'
    fixed = near_body(groups['Body'],region)
    if not fixed:return
    spec = dict(size=[100*x for x in scale],shift=shift,angles=[0,0,0])
    panel = transform(source,scale,spec['angles'],
                      [v*k+d for v,k,d in zip(sub(old,pivot),scale,shift)],rotate)
    if not drop:
        offsets = reduce_trim(panel,pivot,fixed,rotate,sign,skin)
        if offsets:
            panel = trim_offsets(panel,offsets)
            spec['trimOffsets'] = offsets
            note += f" Slide inner trim by up to {max(abs(row['x']) for row in offsets)} cm."
    settings = dict(s,dropGate=drop or s.get('dropGate',False))
    motion = {key:swings(settings,groups)[key]}
    # Test both directions of triangle penetration, including small moves near
    # the closed seam. Also require the normal continuous sample paths to pass.
    for percent in (0,.5,1,2,3,5,8,12,18,25,35,50,65,80,100):
        if overlaps(fixed,pose(panel,pivot,angle(key,percent,motion),rotate)):return
    if clearance({key:panel,'Body':groups['Body']},groups,{anchors[key]:pivot},anchors,rotate,spec=motion):return
    change = dict(sockets={anchors[key]:pivot},fit={key:spec})
    if drop:change['dropGate'] = True
    return dict(title={'DoorTrunk':'Rear flap','DoorFrontLeft':'Front left door',
                       'DoorFrontRight':'Front right door'}[key],note=note,change=change)


def plans(files,groups,orig,s,anchors,rotate,parts,separated,issues,engine='VRUM'):
    """Return small editable patches. Never replace hand-authored collision."""
    result = []
    keys = {k for k,_ in issues}
    for key in (*FRONT,'DoorTrunk'):
        if anchors[key] not in keys or key not in groups or 'Body' not in groups:continue
        if (key in parts or key not in (separated or {}) or key in s.get('collisionParts',{}) or
                s.get('fit',{}).get(key) or key in s.get('disabledPanels',[])):continue
        plan = proposal(key,groups,s,anchors,rotate)
        if plan:result.append(plan)
    if 'socRadiator' in keys and s.get('engineBay'):
        plan = equipment(files,groups,orig,s,engine)
        if plan:result.append(plan)
    return result


def apply(s, plans):
    for plan in plans:
        patch = deepcopy(plan['change'])
        for k in ('sockets','fit'):
            if k in patch:s.setdefault(k,{}).update(patch[k])
        if 'dropGate' in patch:
            s['dropGate'] = patch['dropGate']
            s.get('hingeHistory',{}).pop('DoorTrunk',None)
        if 'engineBay' in patch:s['engineBay'] = patch['engineBay']


def equipment(files, groups, orig, s, engine):
    """Try small mount changes, then a lower radiator in a shallow generated bay."""
    edit = s['engineBay']
    if engine not in ('VRUM','SATAMA'):engine = 'VRUM'
    pins = s['sockets']
    if any(k not in pins for k in BAY):return
    labels = (engine,'Battery','Radiator')
    body,hood = bay.source(groups,orig,s)
    if not body or not hood:return
    refs = files.layouts['Hamster']['bay']
    angles = {k:s.get('rotations',{}).get(k,refs[k][1]) for k in BAY}
    def components(points):
        return [bay.component(files,label,(points[k],angles[k])) for k,label in zip(BAY,labels)]
    motor,battery,radiator = components(pins)
    if not overlaps(bay.triangles(motor),radiator):return
    rear,front = bay.box(edit)[0]
    base = bay.box(bay.front_trim.fit_floor(edit,body) if edit.get('adaptive') else edit)[2][0]
    eb = mesh_box({0:motor})
    rb = mesh_box({0:radiator})
    gap = eb[0][1]-rb[0][0]+1
    lower = base+.4-rb[2][0]
    if pins[BAY[2]][0]<=pins[BAY[0]][0]:return
    options = []
    if 0<gap<=12:
        options.extend([(-gap,0,0,0,0),(-gap/2,0,gap/2,0,0)])
    adaptive = edit['mode']=='Generated' and edit.get('adaptive')
    if adaptive and -min(24,edit['size'][2]*.4)<=lower<0:
        options.extend([(0,0,0,lower,0),(-2,.5,-2,lower,0),(-2,.5,-2,lower,2)])
    envelope = bay.triangles(flatten(body)+flatten(hood))
    for mx,mz,rx,rz,bz in options:
        shifts = ((mx,mz),(0,bz),(rx,rz))
        points = {k:[pins[k][0]+dx,pins[k][1],pins[k][2]+dz] for k,(dx,dz) in zip(BAY,shifts)}
        items = components(points)
        shapes = [bay.triangles(fs) for fs in items]
        if any(bay.crossings(t,u) for i,t in enumerate(shapes) for u in shapes[:i]):continue
        if any(bay.crossings(envelope,t) for t in shapes):continue
        box = mesh_box({0:sum(items,[])})
        if box[2][0]<base or box[0][1]>front:continue
        candidate = deepcopy(edit)
        if adaptive:
            # Keep the grille fixed. Expand the firewall only as far as needed.
            wall = min(rear,box[0][0]-2)
            width = max(edit['size'][1],2*max(abs(y-edit['center'][1])+4 for y in box[1]))
            if rear-wall>36 or width-edit['size'][1]>20:continue
            candidate['center'][0] = (front+wall)/2
            candidate['size'][:2] = [front-wall,width]
            candidate['tightLiner'] = True
        mounts = {k:[points[k],angles[k]] for k in BAY}
        if adaptive and box[2][0]<bay.front_trim.fit_floor(candidate,body)['center'][2]:continue
        shell = bay.mesh(files,candidate,mounts,body,hood,s)
        _,gaps,contacts,_ = bay.check(body,hood,candidate,mounts,shell,items)
        if contacts or any(gap is not None and gap<0 for gap in gaps):continue
        details = []
        for name,(dx,dz) in zip(labels,shifts):
            if dx or dz:details.append(f'{name} ΔX {dx:+.1f}, ΔZ {dz:+.1f} cm')
        if adaptive:details.append(f"Refit liner to {front-wall:.1f} × {width:.1f} cm")
        patch = dict(sockets=points)
        if adaptive:patch['engineBay'] = candidate
        return dict(title='Engine bay',note=' · '.join(details),change=patch)
