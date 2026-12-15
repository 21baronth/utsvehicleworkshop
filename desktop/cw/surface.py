"""Fit thin collision boxes to visible mesh patches, independent of voxel fill."""
from math import asin, atan2, ceil, degrees, floor, isfinite, sqrt
from .collision_core import quaternion, rotate


def _normalize(v):
    length=sqrt(sum(x*x for x in v))
    return [x/length for x in v]


def _cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]


def _basis(u,v,d,a,b):
    # Tangent along the first projected coordinate, then the plane normal.
    # Restore a right-handed frame before extracting Unreal pitch, yaw and roll.
    normal=[0.,0.,0.]
    normal[u],normal[v],normal[d]=-a,-b,1.
    tangent=[0.,0.,0.]
    tangent[u],tangent[d]=1.,a
    axes=[None]*3
    axes[u],axes[d]=_normalize(tangent),_normalize(normal)
    axes[v]=_cross(axes[(v+1)%3],axes[(v+2)%3])
    x,y,z=axes
    angles=[degrees(asin(max(-1,min(1,x[2])))),degrees(atan2(x[1],x[0])),degrees(atan2(-y[2],z[2]))]
    return axes,angles


def _cast(faces,lo,span,step,u,v,d,check,skin=False):
    """Keep both outer depth hits. All faces occlude, even nearly edge-on faces."""
    nu,nv=[max(1,ceil(span[i]/step)) for i in (u,v)]
    du,dv=span[u]/nu,span[v]/nv
    if min(du,dv)<1e-6:return
    front,back={},{}
    depths={}
    for index,(p,q,r) in enumerate(faces):
        if index%256==0:check()
        x,y=(p[u]-lo[u])/du-.5,(p[v]-lo[v])/dv-.5
        ax,ay=(q[u]-p[u])/du,(q[v]-p[v])/dv
        bx,by=(r[u]-p[u])/du,(r[v]-p[v])/dv
        det=ax*by-ay*bx
        if abs(det)<1e-10:continue
        az,bz=q[d]-p[d],r[d]-p[d]
        a=(by*az-ay*bz)/det/du
        b=(ax*bz-bx*az)/det/dv
        # Each triangle belongs to just one projection, including at 45 degrees.
        visible=max((1,d),(abs(a),u),(abs(b),v))[1]==d
        if skin and not visible:continue
        start=max(0,ceil(x+min(0,ax,bx)-1e-7))
        end=min(nu-1,floor(x+max(0,ax,bx)+1e-7))
        for j in range(max(0,ceil(y+min(0,ay,by)-1e-7)),min(nv-1,floor(y+max(0,ay,by)+1e-7))+1):
            for i in range(start,end+1):
                m=((i-x)*by-(j-y)*bx)/det
                if not -1e-7<=m<=1+1e-7:continue
                n=(ax*(j-y)-ay*(i-x))/det
                if n < -1e-7 or m+n>1+1e-7:continue
                z=p[d]+m*az+n*bz
                key=(i,j)
                hit=(z,a,b,visible,index)
                if skin:
                    # Separate layers even when hidden behind the outer shell.
                    # Collapse coplanar doubles (two-sided OBJ materials).
                    column=depths.setdefault(key,{})
                    column.setdefault(round(z,4),hit)
                    continue
                if key not in front or z>front[key][0]:front[key]=hit
                if key not in back or z<back[key][0]:back[key]=hit
    if skin:
        # Trace neighbouring samples on the same sheet. Depth order changes
        # at a window, but the uninterrupted wall behind it is still one panel.
        while depths:
            check()
            seed=next(iter(depths))
            hit=depths[seed].pop(min(depths[seed]))
            if not depths[seed]:del depths[seed]
            layer={seed:hit}
            pending=[seed]
            while pending:
                i,j=pending.pop()
                z,a,b=layer[i,j][:3]
                for x,y in ((i+1,j),(i-1,j),(i,j+1),(i,j-1)):
                    key=x,y
                    if key in layer or key not in depths:continue
                    target=z+(x-i)*du*a+(y-j)*dv*b
                    column=depths[key]
                    nearest=min(column,key=lambda h:abs(h-target))
                    h,s,t=column[nearest][:3]
                    if abs(h-target)>step*.25 or (s-a)**2+(t-b)**2>.18**2:continue
                    layer[key]=column.pop(nearest)
                    if not column:del depths[key]
                    pending.append(key)
            yield du,dv,0,layer
        return
    for side,layer in ((1,front),(-1,back)):
        # A single-sided skin can be visible from both directions.
        yield du,dv,side,{k:h for k,h in layer.items() if h[3] and
              (side==1 or front[k][0]-h[0]>step*.5)}


def _rectangles(layer,du,dv,tolerance,check):
    """Join neighbours only while their normals and distances agree with the seed plane."""
    remaining=set(layer)
    for seed in sorted(layer,key=lambda k:(k[1],k[0])):
        if seed not in remaining:continue
        check()
        i,j=seed
        z,a,b=layer[seed][:3]
        def fits(x,y):
            if (x,y) not in remaining:return False
            h,s,t=layer[x,y][:3]
            return (abs(h-z-(x-i)*du*a-(y-j)*dv*b)<=tolerance and
                    (s-a)**2+(t-b)**2<=.18**2)
        # Try both growth orders so a narrow extension cannot steal a broad patch.
        options=[]
        for across in (True,False):
            x0=x1=i
            y1=j
            for horiz in (across,not across):
                if horiz:
                    while all(fits(x1+1,y) for y in range(j,y1+1)):x1+=1
                    while all(fits(x0-1,y) for y in range(j,y1+1)):x0-=1
                else:
                    while all(fits(x,y1+1) for x in range(x0,x1+1)):y1+=1
            options.append(((x1-x0+1)*(y1-j+1),x0,x1,y1))
        count,left,right,top=max(options)
        keys=[(x,y) for x in range(left,right+1) for y in range(j,top+1)]
        remaining.difference_update(keys)
        # Least squares in the regular projected grid, retaining the original
        # face slope in the narrow direction of a one-sample trim strip.
        mx,my=(left+right)*.5,(j+top)*.5
        mean=sum(layer[k][0] for k in keys)/count
        if right>left:a=sum((x-mx)*(layer[x,y][0]-mean) for x,y in keys)/(du*sum((x-mx)**2 for x,y in keys))
        if top>j:b=sum((y-my)*(layer[x,y][0]-mean) for x,y in keys)/(dv*sum((y-my)**2 for x,y in keys))
        yield mx,my,mean,a,b,(right-left+1)*du,(top-j+1)*dv,keys


def _joined(layer,du,dv,tolerance,check):
    """Unify tapered strips across a windscreen without spanning window cutouts."""
    patches=list(_rectangles(layer,du,dv,tolerance,check))
    owner={k:i for i,p in enumerate(patches) for k in p[-1]}
    edges=[set() for _ in patches]
    for (x,y),i in owner.items():
        for k in ((x+1,y),(x,y+1)):
            j=owner.get(k)
            if j is not None and j!=i:
                edges[i].add(j)
                edges[j].add(i)
    seen=set()
    for i in sorted(range(len(patches)),key=lambda k:-len(patches[k][-1])):
        if i in seen:continue
        seen.add(i)
        mx,my,z,a,b,w,h,keys=patches[i]
        if len(keys)<3:
            yield patches[i]
            continue
        left,bottom=keys[0]
        right,top=keys[-1]
        pending=edges[i]-seen
        tested=set()
        keys=keys[:]
        while pending:
            j=max(pending,key=lambda k:(len(patches[k][-1]),-k))
            pending.remove(j)
            tested.add(j)
            x,y,height,s,t,width,depth,more=patches[j]
            if (s-a)**2+(t-b)**2>.14**2:continue
            xl=min(left,more[0][0]);xh=max(right,more[-1][0])
            yl=min(bottom,more[0][1]);yh=max(top,more[-1][1])
            if len(keys)+len(more)<.87*(xh-xl+1)*(yh-yl+1):continue
            if any(abs(layer[k,l][0]-z-a*(k-mx)*du-b*(l-my)*dv)>tolerance for k,l in more):continue
            # Missing samples are allowed at tapered outer edges only.
            if (xh-xl+1)*(yh-yl+1)>len(keys)+len(more):
                if any((k,l) not in layer for k in range(xl+1,xh) for l in range(yl+1,yh)):continue
            left,right,bottom,top=xl,xh,yl,yh
            seen.add(j)
            keys.extend(more)
            pending.update(edges[j]-seen-tested)
        cx,cy=(left+right)/2,(bottom+top)/2
        yield cx,cy,z+a*(cx-mx)*du+b*(cy-my)*dv,a,b,(right-left+1)*du,(top-bottom+1)*dv,keys


def surface_boxes(faces,limit=64,spacing=5.,thickness=5.,cancel=None,progress=None,triangles=False,skin=False):
    """Return component-local [center, dimensions, rotator] triples and coverage stats."""
    if not faces:raise ValueError('The component has no mesh faces.')
    if not 1<=limit<=512 or not 0.5<=spacing<=100 or not .5<=thickness<=50:
        raise ValueError('Use 1–512 boxes, 0.5–100 cm sampling and 0.5–50 cm thickness.')
    def check():
        if cancel is not None and cancel.is_set():raise ValueError('Cancelled')
    bounds=[(min(c),max(c)) for c in zip(*(p for f in faces for p in f))]
    lo=[a for a,b in bounds]
    span=[b-a for a,b in bounds]
    if len(span)!=3 or not all(isfinite(x) for x in span):raise ValueError('Invalid mesh bounds')
    step=max(max(span)/192,min(spacing,max(span)/20))
    if step<1e-5:raise ValueError('The component has no measurable surface.')
    # A single narrow panel should follow the actual face angle, including
    # shallow slopes whose entire rise fits inside one sampling interval.
    if not (skin or triangles) and len(faces)<=12000 and min(span)<.36*max(span):
        from .angled import panel_box
        panel=panel_box(faces)
        if panel and min(panel[1])<=thickness*1.6:
            thin=panel[1].index(min(panel[1]))
            panel[1][thin]=max(panel[1][thin],thickness)
            return [panel],dict(coverage=1.,patches=1,spacing=step)
    candidates=[]
    for u,v,d in ((0,1,2),(2,1,0),(0,2,1)):
        if progress:progress(('Sampling mesh layers along ' if skin else 'Sampling exterior along ')+'XYZ'[d]+'…')
        for du,dv,side,layer in _cast(faces,lo,span,step,u,v,d,check,skin):
            if triangles:
                from .prism import tapered_faces
                for area,wedge in tapered_faces(faces,layer,u,v,du,dv,thickness):
                    candidates.append((area*1.5,area,wedge))
            for mx,my,height,a,b,w,h,keys in (_rectangles if skin else _joined)(layer,du,dv,min(thickness*.55,step*.58),check):
                axes,angles=_basis(u,v,d,a,b)
                center=[0.,0.,0.]
                center[u],center[v],center[d]=lo[u]+(mx+.5)*du,lo[v]+(my+.5)*dv,height
                size=[0.,0.,0.]
                size[u]=w*sqrt(1+a*a)+h*abs(b*axes[u][d])
                size[v]=h*sqrt(1+b*b/(1+a*a))
                err=max(abs(layer[x,y][0]-height-a*(x-mx)*du-b*(y-my)*dv) for x,y in keys)
                size[d]=thickness+2*err*axes[d][d]
                area=size[u]*size[v]
                # Reward continuous sloping bands and long narrow rails.
                score=area*(1+.75*min(1,max(abs(a),abs(b))*8))
                if len(keys)==1:score*=.1
                candidates.append((score,len(keys)*du*dv/axes[d][d],[center,size,angles]))
    if not candidates:raise ValueError('No visible patches at this resolution. Reduce the sample spacing.')
    candidates.sort(key=lambda item:-item[0])
    selected=candidates[:limit]
    coverage=sum(c[1] for c in selected)/sum(c[1] for c in candidates)
    return [c[2] for c in selected],dict(coverage=coverage,patches=len(candidates),spacing=step)



GENERATED={'vehicle-auto','wireframe-fill','surface-fit'}

def generate_layout(vertices,triangles,shapes,options,cancel=None,progress=None):
    """Single regeneration policy shared by the Windows editor and web worker."""
    method=options['method']
    if method not in ('surface','skin','volume'):raise ValueError('Unknown collision method')
    surface=method!='volume'
    policy=options['policy']
    if policy not in ('auto','boxes','add','all'):raise ValueError('Unknown replacement policy')
    kept=[]
    removed=[]
    for s in shapes:
        if policy=='all' and not s.get('locked'):
            # PhysX references the cooked hull list by index. Retire the original
            # hull in place, never delete or reorder it.
            if s['mode']!='NoCollision':removed.append(s)
            if s['kind']=='Convex' and not s.get('_cooked') and not s.get('triangle'):
                kept.append(dict(s,mode='NoCollision',mass=False,_cleared=True))
        elif ((s['kind']=='Box' or (policy=='auto' and s.get('triangle'))) and not s.get('locked') and
            (policy=='boxes' or policy=='auto' and s.get('generated') in GENERATED)):
            removed.append(s)
        else:kept.append(s)
    capacity=min(512,1000-len(kept)-sum(bool(s.get('triangle')) for s in kept))
    if capacity<=0:raise ValueError('No room for more collision boxes.')
    limit=options['limit']
    if not isinstance(limit,int) or not 0<=limit<=512:raise ValueError('Invalid box budget')
    mass=any(s['mass'] and s['mode']!='NoCollision' for s in removed)
    if surface:
        if not limit:raise ValueError('Choose a positive surface box budget.')
        faces=[[vertices[i] for i in tri] for tri in triangles]
        fitted,stats=surface_boxes(faces,min(capacity,limit),options['cell'],options['thickness'],cancel,progress,options.get('triangles',False),skin=method=='skin')
        boxes=[]
        # Skip surfaces fully enclosed by retained boxes, including locked ones.
        # Small overlap is useful at panel seams. Never alter a retained shape.
        from .collision_core import shape_points
        obstacles=[]
        for item in kept:
            if item['kind']!='Box' or item['mode']=='NoCollision':continue
            x,y,z,w=quaternion(item['rotation'])
            obstacles.append((item['center'],item['size'],(-x,-y,-z,w)))
        for item in fitted:
            if isinstance(item,dict):
                box=dict(item,label='Wedge '+str(len(boxes)+1),mass=mass)
            else:
                center,size,r=item
                box=dict(kind='Box',label='Surface '+str(len(boxes)+1),raw='',center=center,
                         size=size,rotation=r,scale=[1,1,1],mode='QueryAndPhysics',mass=mass,
                         vertices=[],generated='surface-fit')
            if obstacles:
                pts=shape_points(box)
                if any(all(all(abs(t)<=length/2+.0001 for t,length in zip(
                    rotate([a-b for a,b in zip(p,c)],q),dim)) for p in pts)
                    for c,dim,q in obstacles):continue
            boxes.append(box)
    else:
        from .mesh_fill import generate_compact_collision
        boxes,stats=generate_compact_collision(vertices,triangles,options['cell'],capacity,cancel,progress,
                    kept,limit,options.get('slopes',True))
        for box in boxes:box['mass']=mass
    if removed and not boxes:raise ValueError('No new boxes. Existing collision was left unchanged.')
    angled=sum(any(abs(x)>.1 for x in s['rotation']) for s in boxes)
    wedges=sum(bool(b.get('triangle')) for b in boxes)
    if len(kept)+len(boxes)+wedges+sum(bool(s.get('triangle')) for s in kept)>1000:
        raise ValueError('Reduce the budget. Each triangle uses two convex pieces.')
    noun='shape' if len(boxes)==1 else 'shapes'
    message=f'{len(boxes)} {noun} · {angled} angled · {len(removed)} replaced'
    if wedges:message+=f' · {wedges} triangular'
    if surface:
        message+=f" · {stats['coverage']:.0%} of sampled patch area"
        if stats['coverage']<.85:message+=' · Raise the budget for more detail'
    return kept+boxes,dict(stats,summary=message,first=len(kept),added=len(boxes),angled=angled)
