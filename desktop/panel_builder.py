"""Manual patches. Project points are in closed component space, in cm."""
from collections import defaultdict
from math import cos, sin, dist, isfinite, radians
from fitting import convex_pieces, inactive_doors
from workshop import cross, sub, unit

MODES = {
    'Fill outline': 'Click around a gap in order. The last edge closes automatically.',
    'Bridge edges': 'Pick A1, A2 on one edge, then B1, B2 in the same direction on the other.',
    'Extrude': 'Outline the base. Signed depth extends along its normal. Clear End cap for open walls.',
    'Follow surface': 'Trace the surface. Interior points follow the attachment mesh within the reach limit.',
    'Box': 'Pick opposite XY corners. The first point sets the base Z. Depth sets signed height.'
}
SLOTS = {'Lining':96, 'Paint':0, 'Metal':98, 'Street atlas':96, 'Farm atlas':97, 'Project texture':99}
OWNERS = {'Body':'Body', 'Hood':'Hood', 'DoorTrunk':'Trunk / tailgate', 'Bedbox':'Bedbox',
          'DoorFrontLeft':'Front left door', 'DoorFrontRight':'Front right door',
          'DoorRearLeft':'Rear left door', 'DoorRearRight':'Rear right door'}
ZERO = (0.,0.,0.)

def add(a,b):
    return tuple(x+y for x,y in zip(a,b))

def mul(a,k):
    return tuple(x*k for x in a)

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def normal(points):
    v = ZERO
    for a,b in zip(points,points[1:]+points[:1]):
        v = add(v,cross(a,b))
    if dot(v,v)<1e-8: raise ValueError('Move a point to give the panel some area.')
    return unit(v)

def basis(n):
    axis = min(range(3),key=lambda i:abs(n[i]))
    u = unit(cross(tuple(int(i==axis) for i in range(3)),n))
    return u,cross(n,u)

def project(p,axes):
    return tuple(dot(p,a) for a in axes)

def triangles(points,n):
    axes = basis(n)
    lookup = {project(p,axes):p for p in points}
    if len(lookup)!=len(points): raise ValueError('Separate overlapping points.')
    for poly,_ in convex_pieces(list(lookup)):
        for i in range(1,len(poly)-1):
            face = tuple(lookup[q] for q in (poly[0],poly[i],poly[i+1]))
            if dist(cross(sub(face[1],face[0]),sub(face[2],face[0])),ZERO)>1e-7:
                yield face

def conform(faces,n,mesh,reach):
    """Refine the patch and raycast along its normal. Leave unsupported samples in the gap."""
    axes = basis(n)
    bounds = [project(p,axes) for tri in faces for p in tri]
    lo,hi = [tuple(map(fn,zip(*bounds))) for fn in (min,max)]
    source = []
    for tris in mesh.values():
        for tri in tris:
            a,b,c = (v[0] for v in tri)
            x,y = project(a,axes)
            u,v = project(b,axes)
            w,h = project(c,axes)
            if max(x,u,w)<lo[0] or min(x,u,w)>hi[0] or max(y,v,h)<lo[1] or min(y,v,h)>hi[1]: continue
            u-=x; v-=y; w-=x; h-=y
            det = u*h-w*v
            if abs(det)<1e-8: continue
            source.append((x,y,u,v,w,h,det,dot(a,n),dot(sub(b,a),n),dot(sub(c,a),n)))
    samples = {p:p for t in faces for p in t}
    def snap(p):
        if p in samples: return samples[p]
        i,j,z = project(p,(*axes,n))
        best = None
        for x,y,u,v,w,h,d,start,da,db in source:
            a = ((i-x)*h-(j-y)*w)/d
            if not -1e-6<=a<=1.000001: continue
            b = ((j-y)*u-(i-x)*v)/d
            if b< -1e-6 or a+b>1.000001: continue
            delta = start+da*a+db*b-z
            if abs(delta)<=reach and (best is None or abs(delta)<abs(best)): best=delta
        samples[p] = add(p,mul(n,best or 0))
        return samples[p]
    for _ in range(2 if len(faces)<32 else 1):
        split = []
        for a,b,c in faces:
            i,j,k = [mul(add(p,q),.5) for p,q in ((a,b),(b,c),(c,a))]
            split.extend(((a,i,k),(i,b,j),(k,j,c),(i,j,k)))
        faces=split
    return [tuple(map(snap,tri)) for tri in faces]

def sheets(panel,mesh):
    """Return front sheets, their boundary walls and any second skin."""
    points = list(map(tuple,panel['points']))
    mode = panel['mode']
    if mode not in MODES or panel['material'] not in SLOTS: raise ValueError('Unknown panel mode or material.')
    size = {'Box':2,'Bridge edges':4}.get(mode)
    if size and len(points)!=size: raise ValueError(MODES[mode])
    if not size and not 3<=len(points)<=128: raise ValueError('Mark 3 to 128 points around the edge.')
    if any(len(p)!=3 or any(not isfinite(x) or abs(x)>50000 for x in p) for p in points):
        raise ValueError('Invalid point coordinates.')
    for key,low,high in [('depth',-2000,2000),('thickness',0,50),('reach',0,100),('tile',0,5000),
                         ('angle',-360,360),('u',-100,100),('v',-100,100)]:
        if not low<=panel[key]<=high: raise ValueError(f'{key} must be between {low} and {high}.')
    if mode=='Box':
        (x,y,z),(i,j,_) = points
        points = [(min(x,i),min(y,j),z),(max(x,i),min(y,j),z),(max(x,i),max(y,j),z),(min(x,i),max(y,j),z)]
    if mode=='Bridge edges': points[2:]=points[2:][::-1]
    n = normal(points)
    faces = list(triangles(points,n))
    if mode=='Follow surface': faces=conform(faces,n,mesh,panel['reach'])
    if mode in ('Box','Extrude'):
        depth = panel['depth']
        if abs(depth)<.1: raise ValueError('Set at least 0.1 cm of depth.')
        # Mirror reverses winding, but the reflected extrusion must end on the reflected side.
        if mode=='Extrude' and panel.get('reflected'): depth=-depth
        shift = mul(n,depth)
        base = faces
        faces = [tuple(reversed(t)) for t in base]
        if panel['cap']:faces.extend(tuple(add(p,shift) for p in t) for t in base)
        for a,b in zip(points,points[1:]+points[:1]):
            c,d=add(b,shift),add(a,shift)
            faces.extend(((a,b,c),(a,c,d)))
        if depth<0:faces=[t[::-1] for t in faces]
    elif panel.get('reflected'):faces=[t[::-1] for t in faces]
    if panel['flip']:faces=[t[::-1] for t in faces]
    if not panel['thickness']:return faces
    # Offset shared vertices once, then seal only exposed edges, never internal diagonals.
    normals=defaultdict(lambda:ZERO)
    edges={}
    for t in faces:
        n=normal(t)
        for a,b in zip(t,t[1:]+t[:1]):
            normals[a]=add(normals[a],n)
            key=tuple(sorted((a,b)))
            edges[key]=None if key in edges else (a,b)
    back={a:add(a,mul(unit(v),-panel['thickness'])) for a,v in normals.items()}
    result=faces+[tuple(back[p] for p in reversed(t)) for t in faces]
    for edge in edges.values():
        if edge:
            a,b=edge
            result.extend(((b,a,back[a]),(b,back[a],back[b])))
    return result

def geometry(panel,mesh):
    faces=sheets(panel,mesh)
    # Share a UV frame across the entire plane, including concave ears.
    angle=radians(panel['angle'])
    c,s=cos(angle),sin(angle)
    frames={}
    axes=[(0,1),(1,2),(0,2)]
    for i,j in axes:
        pts=[(p[i],p[j]) for face in faces for p in face]
        x,y=map(min,zip(*pts))
        frames[i,j]=(x,y,panel['tile'] or max(.001,max(a for a,b in pts)-x),
                      panel['tile'] or max(.001,max(b for a,b in pts)-y))
    result=[]
    for t in faces:
        n=mul(normal(t),-1)  # UE winding
        i,j=axes[(max(range(3),key=lambda k:abs(n[k]))+1)%3]
        x,y,w,h=frames[i,j]
        def uv(p):
            if panel['material']=='Lining':return (.0806,.769)
            a,b=(p[i]-x)/w-.5,.5-(p[j]-y)/h
            return (.5+panel['u']+c*a-s*b,.5+panel['v']+s*a+c*b)
        result.append(tuple((p,n,uv(p)) for p in t))
        if panel['double']:result.append(tuple((p,mul(n,-1),uv(p)) for p in reversed(t)))
    return result

def decorate(groups,settings,source=None,strict=False):
    """Append after automatic fitting, cuts and lining. Do not change the cached vehicle."""
    result=dict(groups)
    disabled=inactive_doors(settings)
    for panel in settings.get('builtPanels',[]):
        k=panel['owner']
        if not panel['visible'] or k in disabled:continue
        if k not in groups or k not in OWNERS:
            if strict:raise ValueError('Reassign or hide missing attachment for '+panel['name'])
            continue
        slot=SLOTS[panel['material']]
        if strict and slot==99 and not settings.get('skin'):raise ValueError('Load a project texture for '+panel['name'])
        tris=geometry(panel,(source or groups).get(k,groups[k]))
        dst=dict(result[k])
        dst[slot]=[*dst.get(slot,()),*tris]
        result[k]=dst
    return result

def clearance_meshes(groups,orig,settings):
    """Include patches in articulation checks without changing the source for auto-fit."""
    if not settings.get('builtPanels'):return groups
    return decorate(groups if 'Body' in groups else {**orig,**groups},settings)

def collisions(groups,settings):
    result=defaultdict(list)
    for p in settings.get('builtPanels',[]):
        key=p['owner']
        if not p['visible'] or not p['collision'] or key not in groups or key in inactive_doors(settings):continue
        from cw.surface import surface_boxes
        from cw.angled import fit
        faces=sheets(p,groups[key])
        boxes,_=surface_boxes(faces,24,3.,max(1.,p['thickness']))
        if not boxes:boxes=[fit([v for tri in faces for v in tri],1.)[0]]
        result[key].extend(boxes)
    return dict(result)
