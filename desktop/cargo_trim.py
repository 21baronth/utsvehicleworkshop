"""Stationary cargo trim and panel returns. All positions in vehicle cm."""
from collections import defaultdict
from math import dist, sqrt
import cargo_clearance
from panels import sample, projection
from workshop import cross, sub, unit

UV=(.0806,.769)

def reverse(face):
    return tuple((p,tuple(-v for v in normal),uv) for p,normal,uv in reversed(face))

def strip(a,b,c,d):
    """Interior sheets must also render from low camera angles."""
    for p,q,r in ((a,b,c),(a,c,d)):
        n=cross(sub(r,p),sub(q,p))
        if sum(v*v for v in n)<1e-8:continue
        normal=unit(n)
        face=tuple((v,normal,UV) for v in (p,q,r))
        yield face
        yield reverse(face)

def axle(files,settings):
    layout=files.layouts['Hamster']
    x,y,z=layout['center']
    if getattr(files,'tires',None):
        from tire_fit import specification
        tire=specification(files,settings)
        cx,cy,_=tire['centers']['RR']
        return cx,y,tire['limit'],abs(cy),tire['radius']+2,tire['half']+2
    return (x+settings.get('AxleShift',0)-(layout['wheelbase']+settings.get('Wheelbase',0))/2,y,
            z+settings.get('Height',0),(layout['track']+settings.get('Track',0))/2)

def closures(groups,settings):
    """Closed moving panels, in vehicle space. Never add these to the lining."""
    result={}
    for name,socket in (('DoorTrunk','socTrunkDoor'),('Bedbox','socBedbox')):
        pivot=settings.get('sockets',{}).get(socket)
        if not pivot or name in settings.get('disabledPanels',()):continue
        faces=[tuple((tuple(a+b for a,b in zip(p,pivot)),n,uv) for p,n,uv in f)
               for fs in groups.get(name,{}).values() for f in fs]
        if faces:result[name]=faces
    return result


def wheel_size(wheel):
    if len(wheel)>4:return wheel[4:]
    track=wheel[3]
    return max(22,min(55,track*.56)),max(9,min(20,track*.21))


def opening(faces,rear,length,y,width,floor,rim):
    """Measure the rear-facing part alone. A long, flat deck can turn down
    between the tail lights even when the complete lid is nearly horizontal."""
    if not faces:return None
    points=[]
    for f in faces:
        a,b,c=(v[0] for v in f)
        nx,ny,nz=cross(sub(b,a),sub(c,a))
        if abs(nx)<1e-6 or abs(nx)<.7*sqrt(ny*ny+nz*nz):continue
        # Ignore the hinge edge, distant trim and thin top/bottom returns.
        if min(a[0],b[0],c[0])>rear+.4*length or max(a[0],b[0],c[0])<rear-.45*length:continue
        if min(a[2],b[2],c[2])>rim+1 or max(a[2],b[2],c[2])<floor-2:continue
        if min(a[1],b[1],c[1])>y+width/2 or max(a[1],b[1],c[1])<y-width/2:continue
        points.extend((a,b,c))
    if not points:return None
    _,yy,zz=zip(*points)
    if max(zz)-min(zz)<1 or max(yy)-min(yy)<2:return None
    # Auto-backing closes a thin edge along the full width of the deck.
    # Do not mistake that edge for the deeper drop between the tail lights.
    if max(zz)-min(zz)>4:
        top=max(zz)
        yy=[p[1] for i in range(0,len(points),3) if min(v[2] for v in points[i:i+3])<top-2
            for p in points[i:i+3]]
    # Reserve the whole moving width even on a sloped or stepped rear panel.
    # A small inset keeps the fixed lining clear of the cut seam.
    return min(yy)-1.5,max(yy)+1.5,min(zz)-1.5


def cap_ranges(plan):
    """Y intervals and maximum fixed heights at the cargo opening."""
    left,right=plan['left'][0],plan['right'][0]
    z,top=plan['floor'],plan['rims'][0]
    if plan['wall']=='Open':return
    if plan['wall']=='Low sill':top=min(top,z+3)
    lo,hi=left[2][1],right[2][1]
    if not plan['opening']:
        yield lo,hi,top
        return
    a,b,lip=plan['opening']
    for start,end,height in ((lo,min(hi,a),top),(max(lo,a),min(hi,b),min(top,lip)),(max(lo,b),hi,top)):
        if end>start and height>z:yield start,end,height


def fit(body,t,wheel,lids=None,drop=False):
    """Cross sections shared by the dialog, viewport, tire checks and export."""
    from interior import xyz
    from math import ceil
    x,y,z=xyz(t['center'])
    length,width,h=xyz(t['size'])
    if min(length,width,h)<4:raise ValueError('Use a trunk length, width and height of at least 4 cm.')
    rear,front=x-length/2,x+length/2
    rim=z+h
    auto=t.get('adaptive',True)
    lids=lids or {}
    wall=t.get('rearWall','Auto')
    if wall not in ('Auto','Full','Low sill','Open'):raise ValueError('Unknown trunk rear wall.')
    ys=[y+width*j/16 for j in range(-7,8)]
    existing=cargo_clearance.deck_height(body,(x,y,z),(length,width,h))
    reuse=existing is not None and existing<=rim-3 and t.get('reuseFloor',auto)
    if reuse and not auto:z=existing
    aperture=opening(lids.get('DoorTrunk'),rear,length,y,width,z,rim)
    if wall=='Auto':wall='Open' if drop else 'Full'
    if auto:
        # Seat the tub on a broad underbody or a present pickup bed, ignoring
        # isolated axle stubs and distant roofs. Leave hand-set higher floors alone.
        bottom={}
        probe=[rear+length*i/16 for i in range(17)]
        top=sample(body,'Hood',probe,ys[4:-4],bottom)
        def support(grid):
            heights=sorted(v for v in grid.values() if z-10<=v<=z+min(10,h*.35))
            if len(heights)>=40:return heights[int(.9*len(heights))]+1
            return z
        if aperture and aperture[2]<z:
            # Lower a suggested floor to a deeper cut, staying above the
            # actual underbody. Do not pull the floor down into empty space.
            base=sorted(v for v in bottom.values() if v<z)
            if len(base)>=40:z=min(z,max(aperture[2],base[int(.9*len(base))]+1))
        z=max(z,min(rim-3,max(support(bottom),support(top))))
        if reuse:z=existing
        # Keep the floor just inside a closed upright tailgate. On a sloping
        # liftback use the deepest panel surface within the tub's height.
        levels=[z+(rim-z)*j/12 for j in range(13)]
        if aperture:
            inside={}
            sample({'lid':lids['DoorTrunk']},'DoorTrunk',ys,levels,inside)
            if inside:
                edge=-min(inside.values())+1.5
                if rear-.24*length<=edge<=rear+.35*length:rear=edge
        else:
            back=sample(body,'DoorTrunk',ys[4:-4],levels)
            hits=sorted(-v for v in back.values() if rear<=-v<rear+.2*length)
            if len(hits)>20:rear=max(rear,hits[len(hits)//2]+1)

    count=min(72,max(24,ceil((front-rear)/4)))
    dx=(front-rear)/count
    xs=[rear+dx*i for i in range(count+1)]
    rims=[rim]*len(xs)
    if auto:
        # Keep a fixed lining below a closed hatch or bedbox lid, including
        # thin panels that disappear when taking only the outermost sample.
        roof=sample(body,'Hood',xs,ys)
        underside={}
        if lids:sample(lids,'Hood',xs,ys,underside)
        for i in range(len(xs)):
            cover=[roof[i,j] for j in range(3,12) if (i,j) in roof and roof[i,j]>z+4]
            if len(cover)>=5:rims[i]=min(rims[i],sorted(cover)[1]-1.5)
            cap=min((v for (k,j),v in underside.items() if abs(k-i)<=1 and v>z+3),default=rim+2)
            rims[i]=min(rims[i],cap-1.5)

    sides={}
    levels=[z+(rim-z)*j/24 for j in range(25)]
    if wheel:
        wx,wy,wz,track=wheel[:4]
        radius,half_tire=wheel_size(wheel)
    for side,part in ((-1,'DoorFrontLeft'),(1,'DoorFrontRight')):
        depths=sample(body,part,xs,levels) if auto else {}
        rows=[]
        for i,u in enumerate(xs):
            top=rims[i]
            # Sample both adjacent cells so an edge joining two stations
            # cannot cut diagonally through the start of an existing arch.
            bands=[]
            for j,v in enumerate(levels):
                if v>top+(rim-z)/24:break
                spans=[side_depth-side*y for k in (i-1,i,i+1)
                       if (side_depth:=depths.get((k,j))) is not None and side_depth-side*y>width*.1]
                if spans:bands.append((v,max(.25,min(spans)-1.5)))
            edge=min((d for v,d in bands if v>=top-(rim-z)/12),default=width/2)
            outer=min(width/2,edge)
            inner=min([outer]+[d for _,d in bands])
            peak=max([z]+[v+(rim-z)/24 for v,d in bands if d<outer-.25])
            lip_limit=None
            if wheel and t.get('wells',True):
                # The axle height is the full compression stop. Bound the
                # whole span, not just vertices on the ideal circle.
                delta=max(0,abs(u-wx)-dx)
                gap=track+side*(wy-y)-half_tire
                if delta<radius:
                    crown=wz+sqrt(radius**2-delta**2)
                    if crown>=top:lip_limit=gap
                    if crown>z and gap<outer:
                        inner=min(inner,gap)
                        peak=max(peak,crown)
            if inner<=0:raise ValueError('Center the trunk between the rear tires or raise its floor.')
            peak=min(top,max(z,peak))
            if peak>=top-.1:outer=inner
            # Keep the crown elevation at a collapsed shoulder. Dropping the
            # duplicate corner to floor level would cut a diagonal through the tire.
            if outer-inner<.25:outer=inner
            lip=outer
            if auto and not t.get('floorOnly') and outer>=width/2-.01:
                lip=max(outer,min(edge+1.25,outer+width*.32))
            if lip_limit is not None:lip=min(lip,lip_limit)
            def point(span,level):return (u,y+side*span,level)
            rows.append((point(inner,z),point(inner,peak),point(outer,peak),
                         point(outer,top),point(lip,top)))
        sides[side]=rows
    return dict(left=sides[-1],right=sides[1],wall=wall,floor=z,rims=rims,opening=aperture,existing=existing,reuse=reuse)


def collision_boxes(plan,t,covered=()):
    """Thin, non-mass-bearing supports, in the same coordinates as the lining."""
    left,right=plan['left'],plan['right']
    floor=plan['floor']
    only=t.get('floorOnly',False)
    boxes=[]
    def add(x,u,y,v,z,w):
        if min(u-x,v-y,w-z)<.1:return
        boxes.append([[(x+u)/2,(y+v)/2,(z+w)/2],[u-x,v-y,w-z],[0,0,0]])
    # Combine adjacent stations of similar width. Stay inside the tightest
    # section of each run, including where a wheel well meets the floor.
    stations=[(a[0][0],a[0][1],b[0][1],h)
              for a,b,h in zip(left,right,plan['rims'])]
    i=0
    while i<len(stations)-1:
        x,lo,hi,top=stations[i]
        j=i+1
        while j<len(stations):
            u,l,r,h=stations[j]
            if j>i+1 and (abs(lo-l)>1 or abs(hi-r)>1 or abs(top-h)>2):break
            lo,hi,top=max(lo,l),min(hi,r),min(top,h)
            j+=1
        i=j-1
        u=stations[i][0]
        if only or not t.get('omitFloor'):
            strips=[(x,u,lo,hi)]
            for cover in covered:
                strips=[piece for rect in strips for piece in cargo_clearance.subtract(rect,cover)]
            for rect in strips:add(*rect,floor-3,floor)
        if only:continue
        depth=min(3,(hi-lo)/4)
        a,b=lo+depth,hi-depth
        if x==stations[0][0] and plan['opening']:
            l,r,_=plan['opening']
            a,b=min(a,l),max(b,r)
        add(x,u,lo,a,floor,top)
        add(x,u,b,hi,floor,top)
    if only:return boxes
    rear,lo,hi,_=stations[0]
    front,l,r,top=stations[-1]
    depth=min(3,(front-rear)/4)
    add(front-depth,front,l,r,floor,top)
    for a,b,h in cap_ranges(plan):
        add(rear,rear+depth,max(lo,a),min(hi,b),floor,h)
    return boxes


def sheets(plan,t):
    left,right=plan['left'],plan['right']
    only=t.get('floorOnly',False)
    for i in range(1,len(left)):
        if not plan['reuse'] and (only or not t.get('omitFloor')):
            yield from strip(left[i-1][0],left[i][0],right[i][0],right[i-1][0])
        if only:continue
        for rows in (left,right):
            p,q=rows[i-1],rows[i]
            for j in range(4):yield from strip(p[j],p[j+1],q[j+1],q[j])
    if only:return
    # End caps stop at the same shoulders as the side sheets. Leave the
    # center of an open tailgate free of a fixed, full-height rear wall.
    for i in (0,-1):
        a,b=left[i],right[i]
        ranges=cap_ranges(plan) if i==0 else [(a[2][1],b[2][1],plan['rims'][i])]
        for lo,hi,top in ranges:
            for p,q in ((a[2],a[1]),(a[0],b[0]),(b[1],b[2])):
                start,end=max(lo,p[1]),min(hi,q[1])
                if end<=start or top<=p[2]:continue
                x=p[0]
                yield from strip((x,start,p[2]),(x,end,p[2]),(x,end,top),(x,start,top))


def rim_at(plan,u):
    """Interpolate a fitted rim for returns around traced hatch edges."""
    left,right=plan['left'],plan['right']
    first,last=left[0][0][0],left[-1][0][0]
    u=min(last,max(first,u))
    k=(u-first)/(last-first)*(len(left)-1)
    i=min(len(left)-2,int(k))
    def edge(rows):
        return tuple(a+(b-a)*(k-i) for a,b in zip(rows[i][3],rows[i+1][3]))
    a,b=edge(left),edge(right)
    return u,a[1],b[1],a[2]

def cutaway(body,t,plan,wheel,lids,view,show_lid=True,check=None):
    """Project the actual lining and closed panels, without adding preview meshes."""
    from math import cos,sin,pi
    side=view=='Side'
    rear=view=='Rear opening'
    left,right=plan['left'],plan['right']
    start=left[0][0][0]
    x=(left[0][0][0]+left[-1][0][0])/2
    y=t['center'][1]
    length=left[-1][0][0]-left[0][0][0]
    width=max(b[-1][1]-a[-1][1] for a,b in zip(left,right))
    low,high=plan['floor'],max(plan['rims'])
    bounds=(check or {}).get('bounds')
    if bounds:
        a,b,c,d,base_z,load_z=bounds
        limits=[start,start+length,a,b]
        if check['area']=='Bedbox':
            limits.extend(v[0][0] for f in lids['Bedbox'] for v in f)
        x=(max(limits)+min(limits))/2
        length=max(limits)-min(limits)
        width=max(width,2*(y-c),2*(d-y))
        high=max(high,load_z)
    radius=wheel_size(wheel)[0] if wheel else 0
    if rear:
        lid_top=max((v[0][2] for f in lids.get('DoorTrunk',()) for v in f),default=high)
        top=max(high,lid_top)
        scale=min(680/max(40,width),420/max(45,top-low))
        def screen(p):return 460+(p[1]-y)*scale,280+((low+top)/2-p[2])*scale
    elif side:
        base=min(low-12,wheel[2]-radius if wheel else low-12)
        lid_top=max((v[0][2] for fs in lids.values() for f in fs for v in f),default=high)
        top=max(high+20,lid_top+5,wheel[2]+radius if wheel else high+20)
        scale=min(780/max(40,length),470/max(40,top-base))
        def screen(p):return 460+(p[0]-x)*scale,280+((base+top)/2-p[2])*scale
    else:
        scale=min(740/max(40,width),445/max(40,length))
        def screen(p):return 460+(p[1]-y)*scale,280-(p[0]-x)*scale
    rows=[]
    def add(points,col,depth):
        poly=list(map(screen,points))
        if any(max(p[i] for p in poly)<0 or min(p[i] for p in poly)>limit for i,limit in enumerate((920,560))):return
        if len(poly)<3:return
        area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))
        if abs(area)<.05:return
        rows.append((depth,col,[round(q,1) for p in poly for q in p]))
    for slot,fs in body.items():
        if slot==1:continue
        for f in fs:
            points=[v[0] for v in f]
            if rear:
                if max(p[0] for p in points)>start+5:continue
                depth=-sum(p[0] for p in points)/3
            elif side:
                if min(p[1] for p in points)>y:continue
                depth=sum(p[1]-y for p in points)/3
            else:
                if min(p[2] for p in points)>high+1:continue
                if max(p[2] for p in points)>high+1:
                    from fitting import split
                    poly,_=split(list(f),lambda p:high+1-p[2])
                    points=[v[0] for v in poly]
                    if len(points)<3:continue
                depth=sum(p[2] for p in points)/len(points)
            shade=int(43+30*abs(f[0][1][1 if side else 2]))
            add(points,'#%02x%02x%02x'%(shade,shade+13,shade+18),depth)
    rows.sort(key=lambda row:row[0])
    if show_lid and (side or rear):
        for fs in lids.values():
            for f in fs:add([v[0] for v in f],'#bb7c3f',0)
    # Each strip emits both windings. Draw a single copy per triangle.
    faces=list(sheets(plan,t))
    for f in faces[::2]:
        pts=[v[0] for v in f]
        if side and min(p[1] for p in pts)>y:continue
        if rear and any(p[0]>start+.01 for p in pts):continue
        color='#41928b' if rear or all(abs(p[2]-low)<.01 for p in pts) else '#246663'
        add(pts,color,0)
    lines=[]
    def line(points,color):
        lines.append((color,[round(q,1) for p in points for q in screen(p)]))
    if rear:
        if not t.get('floorOnly'):
            line(left[0][:4],'#78ffe1')
            line(right[0][:4],'#78ffe1')
        if not t.get('omitFloor') or t.get('floorOnly'):line([left[0][0],right[0][0]],'#78ffe1')
    elif side:
        if wheel:
            wx,wy,wz=wheel[:3]
            line([(wx+radius*cos(i*pi/48),wy,wz+radius*sin(i*pi/48)) for i in range(97)],'#ffd075')
        if not t.get('floorOnly'):
            line([r[3] for r in left],'#78ffe1')
            for lo,hi,top in cap_ranges(plan):
                if lo<=y<=hi:line([(start,y,low),(start,y,top)],'#78ffe1')
        if not t.get('omitFloor') or t.get('floorOnly'):line([r[0] for r in left],'#78ffe1')
    else:
        for path in (left,right):
            line([r[0] for r in path],'#8dfce7')
            if not t.get('floorOnly'):line([r[3] for r in path],'#58c6b4')
        if not t.get('floorOnly'):
            for lo,hi,top in cap_ranges(plan):line([(start,lo,top),(start,hi,top)],'#ffd075')
    if bounds:
        corners=[(a,c,base_z),(b,c,base_z),(b,d,base_z),(a,d,base_z)]
        if side or rear:
            edge=(b,c) if side else (a,d)
            corners=[(a,c,base_z),(*edge,base_z),(*edge,load_z),(a,c,load_z)]
            if 'usable' in check:
                z=base_z+check['usable']
                line([(a,c,z),(*edge,z)],'#f3d899')
        line(corners+corners[:1],'#ff7868' if check['warning'] else '#8deda2')
    narrow=min(b[0][1]-a[0][1] for a,b in zip(left,right))
    wall='Open' if t.get('floorOnly') else plan['wall']
    if plan['opening'] and wall!='Open':wall='cut to lid'
    note=f'Floor Z {low:.1f} cm · narrowest width {narrow:.1f} cm · rear {wall.lower()}. '
    if t.get('omitFloor'):note+='Walls only. '
    elif plan['reuse']:note+='Reusing existing floor. '
    else:note+='Generated floor. '
    if side:note+='Gold shows the compressed tire envelope. '
    else:note+='Teal shows the fixed lining. '
    if rear or side:
        if not lids:note+='No separate lid detected. '
        elif show_lid:note+='Orange moves with the lid. '
        else:note+='Lid hidden for inspection. '
    return dict(rows=rows,lines=lines,note=note+'Use Surface collision on an imported body for cargo support.',count=len(faces))


def key(p):
    return tuple(round(v,3) for v in p)

def boundaries(body):
    edges={}
    counts=defaultdict(int)
    for slot,faces in body.items():
        if slot==1:continue  # window glass
        for face in faces:
            pts=[key(v[0]) for v in face]
            counts[tuple(sorted(pts))]+=1
            for a,b in zip(pts,pts[1:]+pts[:1]):
                edge=tuple(sorted((a,b)))
                edges[edge]=None if edge in edges else face
    return [(a,b,f,counts[tuple(sorted(key(v[0]) for v in f))]==1)
            for (a,b),f in edges.items() if f and a!=b]

def sill_return(a,b,plan,trunk):
    """Connect a recessed tub to the sill and both taillight jambs."""
    if (not plan or not plan['opening'] or plan['wall']=='Open' or
            not trunk.get('adaptive',True) or trunk.get('floorOnly') or trunk.get('omitFloor')):
        return
    l,r,lip=plan['opening']
    rear,lo,z=plan['left'][0][0]
    hi=plan['right'][0][0][1]
    # Keep the seal local to the rear face and inside the wheel wells.
    reach=min(30,trunk['size'][0]*.25)
    if z>lip+.01 or not all(0<rear-p[0]<=reach for p in (a,b)):return
    rim=plan['rims'][0]
    def corner(y):
        # The aperture includes 1.5 cm of clearance on either side.
        if abs(y-(l+1.5))<.1:return max(l,lo)
        if abs(y-(r-1.5))<.1:return min(r,hi)
    def join(p):
        _,y,h=p
        side=corner(y)
        # The tub can sit just inside the cut. Allow the two actual jambs
        # to reach its side walls without drawing across a wheel well.
        if side is None:
            if not max(l,lo)<=y<=min(r,hi):return
        elif abs(side-y)>3:return
        if abs(h-(lip+1.5))<=2:
            top=min(lip,rim,z+3 if plan['wall']=='Low sill' else rim)
            return rear,y if side is None else side,top
        # End the side strip where the fixed shoulder begins. Never span
        # the opening with a strip between opposite upper corners.
        if side is not None and lip<h<=rim+4:return rear,side,min(h-3,rim)
    u,v=join(a),join(b)
    if u and v and (max(u[2],v[2])<=lip or u[1]==v[1]):return v,u

def corner_seals(joins,opening):
    """Join separate sill and jamb edges at a stepped lower corner."""
    left,right,lip=opening
    for y in (left+1.5,right-1.5):
        # Only link short offsets on the same jamb. Some models have an
        # extra fold between the exterior panel and the inner sill.
        local=sorted({(p,q) for p,q in joins if abs(p[1]-y)<.1 and abs(p[2]-lip)<=3},
                     key=lambda pair:(pair[0][2],pair[0][0]))
        for (a,u),(b,v) in zip(local,local[1:]):
            if not .01<dist(a,b)<=4 or abs(u[1]-v[1])>.1:continue
            yield from strip(a,b,v,u)
            yield from strip(a,b,(b[0],b[1],b[2]+3),(a[0],a[1],a[2]+3))

def returns(body,groups,settings,plan=None,backings=None):
    """Find open jambs next to a traced panel. Leave unrelated holes alone."""
    seal=settings.get('sealCuts',True)
    inside=settings.get('innerFaces',True)
    if not (seal or inside):return
    edges=None
    seen=set()
    # Back faces share the original paint or atlas, including its UVs.
    # A coincident triangle assigned to gray trim can win the depth test.
    slots={id(face):slot for slot,faces in body.items() for face in faces} if backings is not None else {}
    for part,item in settings.get('fit',{}).items():
        if 'outline' not in item or part not in groups:continue
        pivot=item.get('mountPivot',item['pivot'])
        if edges is None:edges=boundaries(body)
        from math import floor
        gap=item.get('gap',0)+.05
        def cell(p):return tuple(floor(v/gap) for v in p)
        bins=defaultdict(list)
        for fs in groups[part].values():
            for face in fs:
                for v in face:
                    p=tuple(a+b for a,b in zip(v[0],pivot))
                    bins[cell(p)].append(p)
        def close(p):
            x,y,z=cell(p)
            return any(dist(p,q)<=gap for i in (x,x-1,x+1) for j in (y,y-1,y+1)
                       for k in (z,z-1,z+1) for q in bins.get((i,j,k),()))
        from panels import cut_plane
        axis,sign=projection(cut_plane(part,item))[2:]
        if part=='DoorTrunk':
            points=[p for bucket in bins.values() for p in bucket]
            span=[max(c)-min(c) for c in zip(*points)]
            if span and span[0]>span[2]:axis,sign=2,1
        # A straight downward return can lie on the outside of a vertical
        # fender or grille. Tuck its lower edge toward the hood opening.
        hood_center=None
        if part=='Hood' and axis==2 and bins:
            hood_center=[(min(c)+max(c))/2 for c in zip(*(p for ps in bins.values() for p in ps))]
        def inset(p,down=False):
            if hood_center:
                dx,dy=hood_center[0]-p[0],hood_center[1]-p[1]
                k=1.5/max(3,sqrt(dx*dx+dy*dy))
                return p[0]+dx*k,p[1]+dy*k,p[2]-3
            if down:return (p[0],p[1],p[2]-3)
            return tuple(x-(3*sign if i==axis else 0) for i,x in enumerate(p))
        trunk=settings.get('interior',{}).get('trunk')
        def rim_point(p):
            # Join the lower cut to the tub. Keep upper pillars and the
            # window opening clear, even on a liftback with a steep rake.
            if not (part=='DoorTrunk' and trunk and trunk.get('adaptive',True)
                    and not trunk.get('floorOnly')):return
            x,y,z=trunk['center']
            length,width,height=trunk['size']
            if plan:
                u,lo,hi,rim=rim_at(plan,p[0])
                if plan['wall']!='Full' and lo+3<p[1]<hi-3:return
                if plan['opening']:
                    l,r,base=plan['opening']
                    if l<=p[1]<=r and p[2]>=base:return
            else:
                u,lo,hi,rim=max(x-length*.5,p[0]),y-width*.5,y+width*.5,z+height
            if not 0<p[2]-rim<=min(42,height+6):return
            if not x-length*.68<=p[0]<=x+length*.5:return
            if abs(p[1]-y)>width*.82:return
            return u,max(lo,min(hi,p[1])),rim
        joins=[]
        for a,b,face,single in edges:
            if not close(a) or not close(b):continue
            if seal:
                c,d=rim_point(b),rim_point(a)
                if plan and plan['opening'] and part=='DoorTrunk':
                    l,r,base=plan['opening']
                    if max(a[1],b[1])>=l and min(a[1],b[1])<=r and max(a[2],b[2])>=base:
                        # A long cut edge can have both ends outside the opening.
                        # Never stretch it into a curtain across the rear panel.
                        c=d=None
                if c and d:yield from strip(a,b,c,d)
                else:
                    # Keep the usual recessed seam under the lid backing.
                    # Continue it to the floor even if the lid leans inward.
                    bridge=sill_return(a,b,plan,trunk) if part=='DoorTrunk' and trunk else None
                    u,v=inset(a,bridge),inset(b,bridge)
                    rim=strip(a,b,v,u)
                    if hood_center and backings is not None:
                        # Extend each painted edge's UVs down the return. A
                        # uniform gray band shows through even a narrow seam.
                        uv={key(p):tex for p,_,tex in face}
                        uv[u],uv[v]=uv[a],uv[b]
                        for triangle in rim:
                            backings[slots[id(face)]].append(tuple((p,n,uv[p]) for p,n,_ in triangle))
                    else:yield from rim
                    if bridge:
                        yield from strip(u,v,*bridge)
                        joins.extend(((u,bridge[1]),(v,bridge[0])))
            if inside and single and id(face) not in seen:
                seen.add(id(face))
                if backings is None:yield reverse(face)
                else:backings[slots[id(face)]].append(reverse(face))
        if joins:yield from corner_seals(joins,plan['opening'])
