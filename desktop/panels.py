"""Suggest a convex exterior patch in the same coordinates as the Fit tracer."""
from math import isfinite
from statistics import median
from workshop import bounds, sub, cross, unit
from collections import defaultdict

def cut_plane(part,spec):
    # RearHood is a projection only. The game item, material slots and socket stay Hood.
    return 'RearHood' if part=='Hood' and spec.get('rearHood') else part

def projection(part):
    if part=='Hood':return 0,1,2,1
    if part in ('DoorTrunk','RearHood'):return 1,2,0,-1
    return 0,2,1,1 if part.endswith('Right') else -1

def sample(body,part,us,vs,layers=None):
    # Orthographic depth map. Only rasterize the projected bounds of each face.
    i,j,k,sign=projection(part)
    grid={}
    for tris in body.values():
        for tri in tris:
            a,b,c=(v[0] for v in tri)
            bx,by=b[i]-a[i],b[j]-a[j]
            cx,cy=c[i]-a[i],c[j]-a[j]
            det=bx*cy-by*cx
            if abs(det)<1e-7:continue
            left,right=min(a[i],b[i],c[i]),max(a[i],b[i],c[i])
            bottom,top=min(a[j],b[j],c[j]),max(a[j],b[j],c[j])
            if right<us[0] or left>us[-1] or top<vs[0] or bottom>vs[-1]:continue
            for x,u in enumerate(us):
                if not left<=u<=right:continue
                for y,v in enumerate(vs):
                    if not bottom<=v<=top:continue
                    r=((u-a[i])*cy-(v-a[j])*cx)/det
                    t=((v-a[j])*bx-(u-a[i])*by)/det
                    if min(r,t,1-r-t)<-1e-6:continue
                    z=sign*(a[k]+r*(b[k]-a[k])+t*(c[k]-a[k]))
                    if layers is not None:
                        layers[x,y]=min(z,layers.get((x,y),1e20))
                    grid[x,y]=max(z,grid.get((x,y),-1e20))
    return grid

def suggest(body,part):
    box=bounds(v[0] for ts in body.values() for tri in ts for v in tri)
    i,j,k,sign=projection(part)
    def at(axis,t):
        a,b=box[axis]
        return a+(b-a)*t
    hood=part=='Hood'
    hatch=part=='DoorTrunk'
    if part=='RearHood':span=(.14,.86,.16,.39)
    elif hood:span=(.69,.976,.15,.85)
    elif hatch:span=(.12,.88,.26,.92)
    elif part.startswith('DoorFront'):span=(.504,.704,.14,.94)
    else:span=(.316,.496,.14,.94)
    u0,u1,v0,v1=span
    us=[at(i,u0+(u1-u0)*x/30) for x in range(31)]
    vs=[at(j,v0+(v1-v0)*y/20) for y in range(21)]
    grid=sample(body,part,us,vs)
    if len(grid)<420:raise ValueError('No continuous panel here. Check orientation or trace manually.')
    center=[z for (x,y),z in grid.items() if 10<=x<=20 and 6<=y<=14]
    if len(center)<60:raise ValueError('Opening already present or surface missing. Trace manually.')
    base=median(center)
    if base<sign*at(k,.5):raise ValueError('Only the far side was detected. Trace manually.')
    # Follow the flat bonnet until the windshield rises or the grille drops.
    lo,hi=0,30
    if hood:
        def level(x):
            row=[grid[x,y] for y in range(5,16) if (x,y) in grid]
            return median(row) if len(row)>=7 else None
        for step in (-1,1):
            prev=base
            for x in range(15,31 if step>0 else -1,step):
                z=level(x)
                if z is None or abs(z-prev)>max(3,(us[1]-us[0])*.48) or abs(z-base)>15:break
                prev=z
                if step<0:lo=x
                else:hi=x
        if hi-lo<13:raise ValueError('No clear hood surface. Trace manually.')
    left,right=us[lo],us[hi]
    bottom,top=vs[0],vs[-1]
    inset=0 if hood or part=='RearHood' else (right-left)*(.055 if hatch else .09)
    outline=[[left,bottom],[right,bottom],[right-inset,top],[left+inset,top]]
    pivot,depth=estimate(body,part,outline)
    return dict(outline=outline,pivot=pivot,depth=depth,thickness=1.5)

def estimate(body,part,outline):
    (a,b),(c,d)=bounds(p[:2] for p in outline)
    us=[a+(b-a)*(x+.5)/15 for x in range(15)]
    vs=[c+(d-c)*(y+.5)/11 for y in range(11)]
    grid=sample(body,part,us,vs)
    if not grid:raise ValueError('Outline misses the body')
    i,j,k,sign=projection(part)
    upright=part in ('DoorTrunk','RearHood')
    edge=[z for (x,y),z in grid.items() if (x<=1 if part=='Hood' else y>=9 if upright else x>=13 and 1<=y<=6)]
    z=median(edge or grid.values())
    pivot=[0,0,0]
    pivot[i],pivot[j],pivot[k]=(a,(c+d)/2,z) if part=='Hood' else ((a+b)/2,d,-z) if upright else (b,c+.32*(d-c),sign*z)
    low=sorted(grid.values())[len(grid)//12]
    return pivot,round(max(6,min(18 if part=='Hood' else 38,z-low+4)),2)

def backing(panel,part,thickness):
    """Give a thin exterior skin an inward-facing lining and rim along open edges."""
    if not isfinite(thickness) or not 0<=thickness<=5:raise ValueError('Use a lining thickness of 0 to 5 cm')
    if not thickness:return panel
    _,_,axis,sign=projection(part)
    edges=defaultdict(list)
    def inside(v):
        p,n,uv=v
        q=list(p);q[axis]-=sign*thickness
        return tuple(q),tuple(-x for x in n),uv
    def key(v):return tuple(round(x,4) for x in v[0])
    out={slot:list(tris) for slot,tris in panel.items()}
    for slot,tris in panel.items():
        for tri in tris:
            out[slot].append(tuple(inside(v) for v in reversed(tri)))
            for a,b in zip(tri,tri[1:]+tri[:1]):
                edges[tuple(sorted((key(a),key(b))))].append((slot,a,b))
    for matches in edges.values():
        if len(matches)!=1:continue
        slot,a,b=matches[0]
        aa,bb=inside(a),inside(b)
        n=cross(sub(a[0],b[0]),sub(aa[0],b[0]))
        if sum(x*x for x in n)<1e-10:continue
        normal=unit(n)
        for face in ((b,a,aa),(b,aa,bb)):
            out[slot].append(tuple((p,normal,uv) for p,_,uv in face))
    return out

def clearance(groups,orig,positions,anchors,rotate,disabled=(),contacts=None,spec=None):
    """Sweep a bounded sample of panel vertices and face centers against the body."""
    from motion import SWING,angle
    def dot(a,b):
        return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
    def tree(faces):
        box=bounds(p for tri in faces for p in tri)
        if len(faces)<=8:
            return box,None,[(a,sub(b,a),sub(c,a)) for a,b,c in faces]
        dim=max(range(3),key=lambda i:box[i][1]-box[i][0])
        faces.sort(key=lambda t:t[0][dim]+t[1][dim]+t[2][dim])
        mid=len(faces)//2
        return box,tree(faces[:mid]),tree(faces[mid:])
    def check(node,p,delta,segment):
        box,left,right=node
        for i in range(3):
            if box[i][1]<segment[i][0] or box[i][0]>segment[i][1]:return False
        if left:return check(left,p,delta,segment) or check(right,p,delta,segment)
        for a,b,c in right:
            h=cross(delta,c)
            det=dot(b,h)
            if abs(det)<1e-7:continue
            s=sub(p,a)
            u=dot(s,h)/det
            if not 0<=u<=1:continue
            q=cross(s,b)
            v=dot(delta,q)/det
            if 0<=v<=1-u:
                fraction=dot(c,q)/det
                if 1e-5<fraction<=1:return fraction
        return False
    mesh=tree([tuple(v[0] for v in t) for ts in groups.get('Body',orig['Body']).values() for t in ts])
    hits={}
    for name,(_,degrees) in (spec or SWING).items():
        if name in disabled:continue
        pivot=positions[anchors[name]]
        faces=[t for ts in groups.get(name,orig.get(name,{})).values() for t in ts]
        points=set()
        for t in faces[::max(1,(len(faces)+149)//150)]:
            points.update(tuple(v[0]) for v in t)
            points.add(tuple(sum(v[0][i] for v in t)/3 for i in range(3)))
        samples=sorted(points)
        samples=samples[::max(1,(len(samples)+179)//180)]
        def pose(percent):
            r=angle(name,percent,spec)
            return [tuple(x+y for x,y in zip(rotate(v,r),pivot)) for v in samples]
        closed=previous=pose(0)
        steps=32
        for step in range(1,steps+1):
            current=pose(100*step/steps)
            count=0
            # Ignore the seated seam and hinge pins, where the closed panel
            # is expected to touch or slightly overlap the body.
            for start,a,b in zip(closed,previous,current):
                displacement=sub(a,start)
                if dot(displacement,displacement)<9:continue
                delta=sub(b,a)
                t=check(mesh,a,delta,bounds((a,b)))
                if not t:continue
                degrees_at=round(abs(degrees)*(step-1+t)/steps,1)
                hits[name]=min(hits.get(name,degrees_at),degrees_at)
                if contacts is None:break
                point=[round(x+t*d,2) for x,d in zip(a,delta)]
                contacts.setdefault(name,[]).append([degrees_at,point])
                count+=1
                if count>=6:break
            if name in hits and contacts is None:break
            previous=current
    return hits

def clearance_note(hits):
    if not hits:return 'No body crossings found in sampled paths. Verify in game.'
    return 'Sampled crossings near '+', '.join('%s %g°'%(k,v) for k,v in hits.items())
