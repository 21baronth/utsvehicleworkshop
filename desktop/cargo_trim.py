"""Stationary cargo trim and panel returns. All positions in vehicle cm."""
from collections import defaultdict
from math import dist, sqrt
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

def extensions(body,t,wheel):
    if not t or t.get('floorOnly'):return
    x,y,z=t['center']
    length,width,h=t['size']
    rear,front=x-length/2,x+length/2
    rim=z+h
    if t.get('adaptive',True):
        # Bridge the top of the tub to the actual inner silhouette. Cap
        # extrapolation so an open rear end cannot reach the front bumper.
        back=sample(body,'DoorTrunk',[y-width*.3,y,y+width*.3],[rim])
        lip=max(rear-min(24,length*.18),min(rear,-min(back.values())+.5)) if back else rear
        xs=[lip]+[rear+length*i/24 for i in range(25)]
        if rear-lip>.05:
            left,right=y-width/2,y+width/2
            yield from strip((lip,left,rim),(lip,right,rim),(rear,right,rim),(rear,left,rim))
        for sign,part in ((-1,'DoorFrontLeft'),(1,'DoorFrontRight')):
            depths=sample(body,part,xs,[rim,rim+min(4,h*.12)])
            inner=y+sign*width/2
            rows=[]
            for i,u in enumerate(xs):
                hits=[depths[i,j] for j in (0,1) if (i,j) in depths]
                span=min(hits)-sign*inner if hits else 0
                outer=inner+sign*max(0,min(span-.25,width*.32))
                rows.append(((u,inner,rim),(u,outer,rim),(u,outer,rim+min(4,h*.12) if span>0 else rim)))
            for a,b in zip(rows,rows[1:]):
                for j in range(2):yield from strip(a[j],b[j],b[j+1],a[j+1])
    if wheel and t.get('wells',True):
        # Follow the rear axle and track adjustments, including an offset tub.
        wx,wy,wz,track=wheel[:4]
        if len(wheel)>4:radius,half_tire=wheel[4:]
        else:
            radius=max(22,min(55,track*.56))
            half_tire=max(9,min(20,track*.21))
        if wz+radius<=z:return
        reach=sqrt(max(0,radius**2-max(0,z-wz)**2))
        start,end=max(rear+1.5,wx-reach),min(front-1.5,wx+reach)
        if end-start<1:return
        for sign in (-1,1):
            outside=y+sign*(width/2-1.5)
            inside=sign*max(sign*y,sign*wy+track-half_tire)
            if sign*(outside-inside)<.5:continue
            slices=[]
            for i in range(17):
                u=start+(end-start)*i/16
                top=max(z,min(rim-.2,wz+sqrt(max(0,radius**2-(u-wx)**2))))
                slices.append(((u,inside,z),(u,inside,top),(u,outside,top),(u,outside,z)))
            for a,b in zip(slices,slices[1:]):
                for j in range(2):yield from strip(a[j],b[j],b[j+1],a[j+1])
            for cap in (slices[0],slices[-1]):yield from strip(*cap)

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

def returns(body,groups,settings):
    """Find open jambs next to a traced panel. Leave unrelated holes alone."""
    seal=settings.get('sealCuts',True)
    inside=settings.get('innerFaces',True)
    if not (seal or inside):return
    edges=None
    seen=set()
    for part,item in settings.get('fit',{}).items():
        if 'outline' not in item or part not in groups:continue
        pivot=item['pivot']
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
        axis,sign=projection(part)[2:]
        if part=='DoorTrunk':
            points=[p for bucket in bins.values() for p in bucket]
            span=[max(c)-min(c) for c in zip(*points)]
            if span and span[0]>span[2]:axis,sign=2,1
        def inset(p):
            return tuple(x-(3*sign if i==axis else 0) for i,x in enumerate(p))
        trunk=settings.get('interior',{}).get('trunk')
        def rim_point(p):
            # Join the lower cut to the tub. Keep upper pillars and the
            # window opening clear, even on a liftback with a steep rake.
            if not (part=='DoorTrunk' and trunk and trunk.get('adaptive',True)
                    and not trunk.get('floorOnly')):return
            x,y,z=trunk['center']
            length,width,height=trunk['size']
            rim=z+height
            if not 0<p[2]-rim<=min(42,height+6):return
            if not x-length*.68<=p[0]<=x+length*.5:return
            if abs(p[1]-y)>width*.82:return
            return max(x-length*.5,p[0]),y+max(-width*.5,min(width*.5,p[1]-y)),rim
        for a,b,face,single in edges:
            if not close(a) or not close(b):continue
            if seal:
                c,d=rim_point(b),rim_point(a)
                if c and d:yield from strip(a,b,c,d)
                else:yield from strip(a,b,inset(b),inset(a))
            if inside and single and id(face) not in seen:
                seen.add(id(face))
                yield reverse(face)
