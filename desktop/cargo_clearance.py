"""Cargo support and moving-panel measurements in vehicle space (cm)."""
from math import ceil, cos, radians, sin
from panels import sample
from cw.collision_core import quaternion, rotate


def deck_height(body, center, size):
    """Look for one broad, nearly level sheet, not a frame rail or a roof."""
    x,y,z=center
    length,width,height=size
    low=z-min(5,height*.2)
    high=z+min(18,height*.6)
    # Ignore vertical sides, windows and projections outside the cargo band.
    candidates=[]
    for slot,faces in body.items():
        if slot==1:continue
        for f in faces:
            a,b,c=(v[0] for v in f)
            if min(a[2],b[2],c[2])>high or max(a[2],b[2],c[2])<low:continue
            if max(a[0],b[0],c[0])<x-length/2 or min(a[0],b[0],c[0])>x+length/2:continue
            u,v,w=(b[i]-a[i] for i in range(3))
            r,s,t=(c[i]-a[i] for i in range(3))
            if (u*s-v*r)**2>16*((v*t-w*s)**2+(w*r-u*t)**2):candidates.append(f)
    xs=[x+length*i/18 for i in range(-8,9)]
    ys=[y+width*i/14 for i in range(-6,7)]
    grid=sample({0:candidates},'Hood',xs,ys)
    hits=sorted(h for h in grid.values() if low<=h<=high)
    if len(hits)<.90*len(xs)*len(ys):return
    mid=hits[len(hits)//2]
    deck={(i,j):h for (i,j),h in grid.items() if low<=h<=high and abs(h-mid)<=2.5}
    # Require longitudinal continuity and a solid central load path.
    if len(deck)<.9*len(xs)*len(ys):return
    if any((i,j) not in deck for i in range(1,16) for j in range(3,10)):return
    if any(sum((i,j) in deck for j in range(13))<9 for i in range(17)):return
    levels=sorted(deck.values())
    return levels[int(.92*len(levels))]


def subtract(rect,cover):
    """Remaining XY rectangles after removing the intersection."""
    x,u,y,v=rect
    a,b,c,d=cover
    a,b,c,d=max(a,x),min(b,u),max(c,y),min(d,v)
    if a>=b or c>=d:return [rect]
    return [r for r in ((x,a,y,v),(b,u,y,v),(a,b,y,c),(a,b,d,v))
            if r[1]-r[0]>=.1 and r[3]-r[2]>=.1]


def supports(plan,automatic,manual=()):
    """Reuse automatic flat deck contacts and fill only uncovered floor areas.

    The generator supplies fresh copies. Never edit a hand-authored shape.
    """
    floor=plan['floor']
    x0,x1=plan['left'][0][0][0],plan['left'][-1][0][0]
    y0=min(row[0][1] for row in plan['left'])
    y1=max(row[0][1] for row in plan['right'])
    covered=[]
    for editable,boxes in ((True,automatic),(False,manual)):
        for center,size,angles in boxes:
            x,y,z=center
            l,w,h=size
            if abs(angles[1])>.01 or max(abs(angles[0]),abs(angles[2]))>1:continue
            if x+l/2<=x0 or x-l/2>=x1 or y+w/2<=y0 or y-w/2>=y1:continue
            if (editable and plan['reuse'] and x0<=x<=x1 and y0<=y<=y1 and
                    h<=10 and min(l,w)>=2*h and floor-2<=z+h/2<=floor+5):
                # Surface boxes include skin thickness on both sides. Bring
                # their upper contact back to the rib tops without adding mass.
                angles[0]=angles[2]=0
                center[2]=floor-h/2
                z=center[2]
            if z+h/2>=floor-.05 and z-h/2<floor and not any(angles):
                covered.append((x-l/2,x+l/2,y-w/2,y+w/2))
    return covered


def corners(box):
    center,size,angles=box
    q=quaternion(angles)
    for mask in range(8):
        v=rotate([h*(.5 if mask&(1<<i) else -.5) for i,h in enumerate(size)],q)
        yield tuple(a+b for a,b in zip(center,v))


def faces(boxes):
    for box in boxes:
        pts=list(corners(box))
        for ids in ((0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5)):
            yield tuple(pts[i] for i in ids)


def span(poly,rect):
    """Clip a polygon to a vertical cargo column, including slender lid edges."""
    for i,bound,side in ((0,rect[0],1),(0,rect[1],-1),(1,rect[2],1),(1,rect[3],-1)):
        out=[]
        for a,b in zip(poly[-1:]+poly[:-1],poly):
            da,db=(a[i]-bound)*side,(b[i]-bound)*side
            if (da>=0)!=(db>=0):
                u=da/(da-db)
                out.append(tuple(x+u*(y-x) for x,y in zip(a,b)))
            if db>=0:out.append(b)
        if not out:return None
        poly=out
    return min(v[2] for v in poly),max(v[2] for v in poly)


def panel_limit(polygons,pivot,end,rect,floor):
    """Lowest occupied height across the footprint at closed and intermediate poses."""
    px,py,pz=pivot
    closed=limit=at=None
    candidates=[poly for poly in polygons if min(v[1]+py for v in poly)<=rect[3] and max(v[1]+py for v in poly)>=rect[2]]
    steps=ceil(abs(end)/2)
    for i in range(steps+1):
        deg=i*end/max(1,steps)
        c,s=cos(radians(deg)),sin(radians(deg))
        for poly in candidates:
            p=[(px+x*c-z*s,py+y,pz+x*s+z*c) for x,y,z in poly]
            interval=span(p,rect)
            if not interval or interval[1]<floor+.01:continue
            value=max(0,interval[0]-floor)
            if i==0:closed=value if closed is None else min(closed,value)
            if limit is None or value<limit:limit,at=value,deg
        if limit==0:break
    return closed,limit,at


def inspect(body,groups,files,settings,t,plan,lids):
    """Only run the motion check inside the editor, never bake test cargo."""
    from standalone import automatic_boxes
    from motion import swings
    from interior import xyz
    area=t.get('cargoArea','Bedbox' if 'Bedbox' in lids else 'Main bed')
    if area not in ('Main bed','Bedbox'):raise ValueError('Select Main bed or Bedbox.')
    length,width,height=xyz(t.get('cargoSize',[12.9,14.9,20.4]))
    if min(length,width,height)<=0:raise ValueError('Cargo dimensions must be positive.')
    box=area=='Bedbox'
    check={'area':area,'warning':False,'size':[length,width,height]}
    def unavailable(reason):
        return dict(check,warning=True,message=reason)
    if box and 'Bedbox' not in lids:return unavailable('No bedbox lid. Assign a lid or select Main bed.')
    if box:
        xx,yy,zz=zip(*(pt[0] for tri in lids['Bedbox'] for pt in tri))
        x0,x1,y0,y1=min(xx),max(xx),min(yy),max(yy)
    else:
        x0,x1=(row[0][0] for row in (plan['left'][0],plan['left'][-1]))
        y0=min(r[0][1] for r in plan['left'])
        y1=max(r[0][1] for r in plan['right'])
    dx,dy=t.get('cargoX',0),t.get('cargoY',0)
    if not all(isinstance(n,(float,int)) and -1000<=n<=1000 for n in (dx,dy)):
        raise ValueError('Use cargo offsets between -1000 and 1000 cm.')
    x=(x0+x1)/2+dx
    y=(y0+y1)/2+dy
    rect=(x-length/2,x+length/2,y-width/2,y+width/2)
    if rect[0]<x0 or rect[1]>x1 or rect[2]<y0 or rect[3]>y1:
        return unavailable('Cargo extends beyond the compartment. Reduce its size or move it inward.')
    if box:
        xs=[x+length*i/4 for i in (-1,0,1)]
        ys=[y+width*i/4 for i in (-1,0,1)]
        # A canopy or roof above the bedbox must not hide its bottom.
        ceiling=max(zz)-1
        below={k:[f for f in fs if min(v[0][2] for v in f)<ceiling]
               for k,fs in body.items() if k!=1}
        levels=sample(below,'Hood',xs,ys)
        hits=[v for v in levels.values() if v<ceiling]
        if len(hits)<5:return unavailable('No continuous floor under this bedbox sample. Check the lid and offsets.')
        floor=max(hits)
    else:floor=plan['floor']
    # Use the same presets, sockets and contact geometry as the exported PAK.
    config=dict(settings,interior=dict(settings.get('interior',{}),trunk=t))
    # The other presets partition the shell around door openings, so
    # they need the complete component set for the same result as export.
    source=groups
    if settings.get('autoCollision')=='Surface':
        source={k:v for k,v in groups.items() if k in ('Body','Bedbox','DoorTrunk')}
    generated,extra=automatic_boxes(source,config,files,plan)
    overrides=settings.get('collisionParts') or {}
    estimated='Body' in overrides or 'Body' not in generated
    if not estimated:
        fixed=generated['Body']+extra+settings.get('collision',[])+settings.get('boxes',[])
        # Check top contact at the center, avoiding walls and overhead panels.
        at_center=(x-.01,x+.01,y-.01,y+.01)
        tops=[s[1] for face in faces(fixed) if (s:=span(face,at_center)) and floor-4<=s[1]<=floor+7]
        if tops:floor=max(tops)
        else:estimated=True
    check.update(bounds=[*rect,floor,floor+height],floor=floor)
    if not box and any(row[0][1]>rect[2] or other[0][1]<rect[3]
                       for row,other in zip(plan['left'],plan['right']) if rect[0]<=row[0][0]<=rect[1]):
        return unavailable('Cargo overlaps the side or wheel clearance. Reduce its width.')
    obstruction=False
    if not estimated:
        # Include the sides of the box, wheel housings and stationary bulkheads.
        for shape in fixed:
            intervals=[s for face in faces([shape]) if (s:=span(face,rect))]
            if (intervals and min(s[0] for s in intervals)<floor+height
                    and max(s[1] for s in intervals)>floor+.25):
                obstruction=True
                break
    spec=swings(settings,groups)
    best=None
    for key,socket in (('Bedbox','socBedbox'),('DoorTrunk','socTrunkDoor')):
        if key not in lids:continue
        pivot=settings['sockets'][socket]
        if key in generated and key not in overrides:
            polygons=faces(generated[key])
        else:
            polygons=[tuple(v[0] for v in face) for tris in groups[key].values() for face in tris]
            estimated=True
        closed,limit,at=panel_limit(polygons,pivot,spec[key][1],rect,floor)
        if limit is not None and (best is None or limit<best[0]):best=limit,closed,at,key
    prefix='Mesh estimate · verify collision. ' if estimated else ''
    if obstruction:prefix+='Cargo overlaps fixed collision. Move or resize it. '
    if best is None:
        if box:return unavailable('No lid over this position. Check the bedbox hinge and footprint.')
        return dict(check,warning=estimated or obstruction or not lids,message=prefix+('No panel crosses this load.' if lids else 'No moving rear panel to check.'))
    limit,closed,at,key=best
    gap=limit-height
    label='Bedbox' if key=='Bedbox' else ('Tailgate' if settings.get('dropGate') else 'Hatch')
    message=f'{label} · usable {limit:.1f} cm · '
    if closed is not None:message+=f'closed gap {closed-height:+.1f} cm · '
    if gap<0:message+=f'Collision risk at {abs(at):.0f}° · lower cargo by {-gap:.1f} cm or more.'
    elif gap<1:message+=f'Tight clearance · {gap:.1f} cm at {abs(at):.0f}°.'
    elif at==0:message+='Lid clears all sampled positions.'
    else:message+=f'Minimum gap {gap:.1f} cm at {abs(at):.0f}°.'
    return dict(check,usable=limit,closed=closed,clearance=gap,angle=at,warning=gap<1 or estimated or obstruction,message=prefix+message)
