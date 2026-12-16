"""Fit stationary bay trim to the hood, body, front axle and steering sweep."""
from math import sin,cos,radians,sqrt
from cargo_trim import strip
from panels import sample
from interior import solid,xyz

def sweep(files,s,edit):
    layout=files.layouts['Hamster']
    x,y,z=layout['center']
    radius,width,pad=xyz(edit.get('tire',[39,24,2]))
    if not (5<=radius<=120 and 2<=width<=100 and 0<=pad<=20):
        raise ValueError('Use tire radius 5–120, width 2–100 and margin 0–20 cm.')
    if getattr(files,'tires',None):
        from tire_fit import specification
        tire=specification(files,s)
        cx,cy,_=tire['centers']['FR']
        return (cx,y,tire['rest'],abs(cy),max(radius,tire['radius'])+pad,
                max(width/2,tire['half'])+pad,tire['angle'],tire['limit']-tire['rest'])
    return (x+s.get('AxleShift',0)+(layout['wheelbase']+s.get('Wheelbase',0))/2,y,z+s.get('Height',0),
            (layout['track']+s.get('Track',0))/2,radius+pad,width/2+pad,
            min(90,25*s.get('MaxSteeringAngle',100)/100),10*s.get('WheelTravel',100)/100)

def reach(wheel,x,z):
    """Outermost lateral extent at X,Z of a vertically travelling, yawed tire."""
    wx,_,wz,_,radius,half,angle,travel=wheel
    dz=max(0,abs(z-wz)-travel)
    if dz>=radius:return 0
    length=sqrt(radius*radius-dz*dz)
    dx=abs(x-wx)
    best=half if dx<=length else 0
    # Intersect the X slice with both slabs of the rotated tire section.
    for step in range(1,15):
        a=radians(angle*step/14)
        c,s=cos(a),sin(a)
        if s<1e-8:continue
        if c<1e-8:
            if dx<=half:best=max(best,length)
            continue
        lo=max((-length-dx*c)/s,(dx*s-half)/c)
        hi=min((length-dx*c)/s,(dx*s+half)/c)
        if lo<=hi:best=max(best,abs(lo),abs(hi))
    return best

def sections(files,edit,body,hood,s):
    from engine_bay import lower
    x,y,z=edit['center'];a,b,h=edit['size']
    wheel=sweep(files,s,edit)
    wy,track=wheel[1],wheel[3]
    xs=[x+a*(i/32-.5) for i in range(33)]
    ys=[y+b*(i/16-.5) for i in range(17)]
    tops=lower(hood,xs,ys) if hood else sample(body,'Hood',xs,ys)
    # Avoid following the floor when a separate hood is unavailable.
    def height(i,j):
        v=tops.get((i,j),z+h+2)
        return min(z+h,v-1.5) if v>z+h*.65 else z+h
    result={}
    for side,part in ((-1,'DoorFrontLeft'),(1,'DoorFrontRight')):
        levels=[z+h*i/8 for i in range(9)]
        contour=sample(body,part,xs,levels)
        rows=[]
        for i,u in enumerate(xs):
            top=height(i,0 if side<0 else 16)
            # Raise the crown locally under the hood when the wheel at
            # full compression sits higher than the nominal side wall.
            if edit.get('wells',True):
                crown=wheel[2]+wheel[7]+sqrt(max(0,wheel[4]**2-(u-wheel[0])**2))
                ceiling=tops.get((i,0 if side<0 else 16),top)-1.5
                top=max(top,min(crown,ceiling))
            row=[]
            for j in range(9):
                v=z+(top-z)*j/8
                width=b/2
                edge=contour.get((i,j),0)-side*y
                if edit.get('fenders',True) and edge>b*.3:
                    # Blend the upper fender out toward the actual body. Keep
                    # its lower edge at the requested floor width.
                    width=min(edge-2,width+min(b*.045,max(0,edge-width-2)*.25)*(j/8)**2)
                    if i in (0,len(xs)-1):width=min(width,b/2)
                if edit.get('wells',True):
                    extent=reach(wheel,u,v)
                    if extent:width=min(width,track+side*(wy-y)-extent)
                row.append((u,y+side*max(.1,width),v))
            rows.append(row)
        result[side]=rows
    return result

def trim(files,edit,body,hood,s):
    from engine_bay import extent,lower
    x,y,z=edit['center'];a,b,h=edit['size']
    sides=sections(files,edit,body,hood,s)
    if edit.get('fenders',True) or edit.get('wells',True):
        for rows in sides.values():
            for p,q in zip(rows,rows[1:]):
                for j in range(8):yield from strip(p[j],p[j+1],q[j+1],q[j])
    if edit.get('supports',True):
        for i in (0,-1):
            left,right=sides[-1][i],sides[1][i]
            for j in range(8):
                # Leave the radiator face open, with a sill and side posts.
                if i==0 or j in (0,7):
                    yield from strip(left[j],right[j],right[j+1],left[j+1])
                else:
                    for row,sign in ((left,1),(right,-1)):
                        p,q=row[j:j+2]
                        def post(v):return (v[0],v[1]+sign*min(5,b*.09),v[2])
                        yield from strip(p,post(p),post(q),q)
        yield from solid((x+a/2-1,y,z+1),(2,b*.72,2))
    if not edit.get('hoodSeal',True):return
    # Project the inner perimeter outward to the last supported point under
    # the hood. Overlap the fixed body skin but stay below the moving lid.
    loop=[r[-1] for r in sides[-1]]+[r[-1] for r in reversed(sides[1])]
    for i in (33,0):
        p,q=loop[i-1],loop[i]
        loop[i:i]=[tuple(v+(w-v)*j/16 for v,w in zip(p,q)) for j in range(1,16)]
    surface=hood or body
    (x0,x1),(y0,y1),_=extent(surface)
    us=[x0+(x1-x0)*i/64 for i in range(65)]
    vs=[y0+(y1-y0)*i/64 for i in range(65)]
    grid=lower(surface,us,vs) if hood else sample(body,'Hood',us,vs)
    if hood:
        # Back the fixed edge itself. A flat overlap below the lip still lets
        # shallow sight lines pass between the two one-sided sheets.
        from cargo_trim import boundaries
        def at_edge(p):
            i=round(64*(p[0]-x0)/max(.001,x1-x0))
            j=round(64*(p[1]-y0)/max(.001,y1-y0))
            nearest=min((abs(p[2]-grid[u,v]) for u in range(i-2,i+3)
                         for v in range(j-2,j+3) if (u,v) in grid),default=100)
            return nearest<7 and any((u,v) not in grid for u,v in
                ((i-2,j),(i+2,j),(i,j-2),(i,j+2)))
        def hem(p):
            dx,dy=p[0]-x,p[1]-y
            distance=max(1,(dx*dx+dy*dy)**.5)
            return (p[0]+dx*.35/distance,p[1]+dy*.35/distance,p[2]-min(h*.25,10))
        for p,q,_,_ in boundaries(body):
            # A long edge can extend past the corner where a shorter
            # triangle meets it. Clip the span before testing the ends.
            start,end=0.,1.
            for i,(lo,hi) in enumerate(((x0,x1),(y0,y1))):
                delta=q[i]-p[i]
                if abs(delta)<1e-7:continue
                low,high=sorted(((lo-1-p[i])/delta,(hi+1-p[i])/delta))
                start,end=max(start,low),min(end,high)
            if start>=end:continue
            def lerp(t):return tuple(v+t*(w-v) for v,w in zip(p,q))
            m,n=lerp(start),lerp(end)
            if at_edge(m) and at_edge(n) and at_edge(lerp((start+end)/2)):
                yield from strip(m,n,hem(n),hem(m))
    def outer(p):
        dx,dy=p[0]-x,p[1]-y
        distance=max(.1,(dx*dx+dy*dy)**.5)
        last=p
        for j in range(1,41):
            u=p[0]+dx*j/distance;v=p[1]+dy*j/distance
            i=round(64*(u-x0)/max(.001,x1-x0))
            k=round(64*(v-y0)/max(.001,y1-y0))
            level=grid.get((i,k),0)
            if level<z+h*.6:break
            last=(u,v,level-1.2)
            if not hood and j>=6:break
        return (last[0]+dx*2/distance,last[1]+dy*2/distance,last[2]-.35)
    rim=list(map(outer,loop))
    for i,p in enumerate(loop):
        yield from strip(loop[i-1],p,rim[i],rim[i-1])
