"""Stock-derived mounting layouts, panel fitting and UV-preserving body cuts."""
from panels import backing,projection,cut_plane
from math import floor,hypot,inf
from math import isfinite
from workshop import bounds,defaultdict,cross,sub,unit
from mesh import package,mesh_info,body_triangles,property_list,unpack
from Build_SIERRA import sockets,read_vector

BAY=('socEngine','socAccum','socRadiator')
BASES={k:'SM_Car_'+k+'_Body' for k in ('Hamster','Bear','Cobra','Farmer','Sparrow')}
BASES.update(Pickup='SM_CarPickup_Body',Wrangel='SM_CarWrangel_Body')
PANELS={
 'Sparrow':('SM_Car_Sparrow_DoorLeft','SM_Car_Sparrow_DoorRight','SM_Car_Sparrow_Hood','SM_Car_Sparrow_TrunkDoor'),
 'Badger':('SM_Car_Badger_DoorLeft','SM_Car_Badger_DoorRight','SM_Car_Badger_Hood','SM_Car_Badger_DoorTrunk'),
 'Farmer':('SM_Car_Farmer_DoorLeft',None,'SM_Car_Farmer_Hood','SM_Car_Farmer_TrunkDoor'),
 'Bear':('SM_Item_CardDoor_Bear_Left','SM_Item_CardDoor_Bear_Right','SM_Item_CardHood_Bear','SM_Car_Bear_TrunkDoor'),
 'Varan':('SM_Item_DoorLeft_Varan','SM_Item_DoorRight_Varan','SM_Item_DoorHood_Varan',None),
 'Wrangel':('SM_CarWrangel_DoorLeft','SM_CarWrangel_DoorRight','SM_CarWrangel_Hood','SM_CarWrangel_TrunkDoor'),
 'Pickup':('SM_CarPickup_DoorLeft',None,'SM_CarPickup_Hood','SM_CarPickup_TrunkDoor'),
 'Cobra':(None,None,'SM_Car_Cobra_Hood',None)}
DONORS=set(BASES.values())|{n for row in PANELS.values() for n in row if n}

def panel_index(part):
    return 2 if part=='Hood' else 3 if part=='DoorTrunk' else int(part.endswith('Right'))

def choices(part):
    return ['Hamster']+[k for k,row in PANELS.items() if row[panel_index(part)] or (part.endswith('Right') and row[0])]

class Assets(dict):
    def __init__(self,files):
        super().__init__((k,v) for k,v in files.items() if k.split('/')[-1].split('.')[0] not in DONORS-{'SM_Car_Hamster_Body'})
        self.library=files
        self.layouts={}
        for key,label in BASES.items():
            p=package(files,label)[1]
            pos={};rot={}
            for n,_,d in sockets(p):
                if n in BAY or n.startswith('Wheel'):
                    pos[n]=list(read_vector(p,d,'RelativeLocation'))
                    tag=property_list(p,d)[0].get('RelativeRotation')
                    rot[n]=list(unpack('fff',d,tag.value)) if tag else [0,0,0]
            ext=bounds(mesh_info(p,label)[0])
            center=[sum(pos['Wheel'+c][j] for c in ('FL','FR','RL','RR'))/4 for j in range(3)]
            self.layouts[key]=dict(center=center,length=ext[0][1]-ext[0][0],width=ext[1][1]-ext[1][0],
                wheelbase=pos['WheelFL'][0]-pos['WheelRL'][0],track=pos['WheelFR'][1]-pos['WheelFL'][1],
                bay={k:[pos[k],rot[k]] for k in BAY})
        self.donors={}
        self.frames={}
    def panel(self,key,part):
        row=PANELS[key];label=row[panel_index(part)] or row[0]
        if label not in self.donors:
            p=package(self.library,label)[1]
            self.donors[label]=body_triangles(p,label),mesh_info(p,label)[4]
        groups,mats=self.donors[label]
        mirror=not row[panel_index(part)]
        out=defaultdict(list)
        for slot,tris in groups.items():
            name=mats[slot]
            dest=1 if name=='M_Glass_Shattered_04' and part!='Hood' else (1 if part=='Hood' else 2) if name=='Mat_PolygonStreetRacer_01_A' else 0
            for tri in tris:
                if mirror:tri=tuple(((x,-y,z),(i,-j,k),uv) for (x,y,z),(i,j,k),uv in reversed(tri))
                out[dest].append(tri)
        return out

def transform(groups,scale,angles,offset,rotate):
    if not all(isfinite(x) for x in [*scale,*angles,*offset]) or min(scale)<=0:raise ValueError('Check panel transform')
    def vertex(v):
        p,n,uv=v
        pos=rotate([a*b for a,b in zip(p,scale)],angles)
        normal=rotate(unit(tuple(a/b for a,b in zip(n,scale))),angles)
        return tuple(a+b for a,b in zip(pos,offset)),normal,uv
    return {k:[tuple(map(vertex,t)) for t in tris] for k,tris in groups.items()}

def split(poly,plane):
    inside=[];outside=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        x,y=plane(a[0]),plane(b[0])
        (inside if x>=0 else outside).append(a)
        if x*y<0:
            t=x/(x-y)
            pt=tuple(tuple(i+(j-i)*t for i,j in zip(u,v)) for u,v in zip(a,b))
            inside.append(pt);outside.append(pt)
        elif x==0:outside.append(a)
    return inside,outside

def fan(poly):
    for i in range(1,len(poly)-1):
        a,b,c=poly[0],poly[i],poly[i+1]
        if sum(x*x for x in cross(sub(b[0],a[0]),sub(c[0],a[0])))>1e-10:
            yield a,b,c

def convex_pieces(outline):
    """Peel ears only until the remaining polygon is convex."""
    from math import isfinite
    if not 3<=len(outline)<=128:raise ValueError('Mark 3 to 128 points')
    if not all(isfinite(x) and isfinite(y) for x,y in outline):raise ValueError('Invalid coordinates')
    def turn(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def overlaps(a,b,c,d):
        return all(max(a[k],b[k])>=min(c[k],d[k]) for k in (0,1))
    edges=list(zip(outline,outline[1:]+outline[:1]))
    if any((x-u)**2+(y-v)**2<1e-6 for (x,y),(u,v) in edges):raise ValueError('Separate overlapping corners')
    area=sum(x*v-y*u for (x,y),(u,v) in edges)
    if abs(area)<1:raise ValueError('Panel outline is too small')
    sign=1 if area>0 else -1
    for k,(a,b) in enumerate(edges):
        c=outline[(k+2)%len(edges)]
        if abs(turn(a,b,c))<1e-8 and sum((a[i]-b[i])*(c[i]-b[i]) for i in (0,1))>0:
            raise ValueError('Remove the folded edge')
        for h,(c,d) in enumerate(edges[k+2:],k+2):
            if not k and h==len(edges)-1:continue
            if (overlaps(a,b,c,d) and overlaps(c,d,a,b) and
                turn(a,b,c)*turn(a,b,d)<=0 and turn(c,d,a)*turn(c,d,b)<=0):
                raise ValueError('Outline edges cannot cross or touch')
    poly=outline[:]
    while True:
        corners=[(poly[k-1],p,poly[(k+1)%len(poly)]) for k,p in enumerate(poly)]
        if all(sign*turn(*t)>=-1e-8 for t in corners):
            yield poly,sign
            return
        for k,(a,b,c) in enumerate(corners):
            if sign*turn(a,b,c)<=1e-8:continue
            if any(min(sign*turn(u,v,p) for u,v in ((a,b),(b,c),(c,a)))>=-1e-8
                   for p in poly if p not in (a,b,c)):continue
            yield [a,b,c],sign
            poly.pop(k)
            break
        else:raise ValueError('Separate overlapping corners')

def inset_polygon(points,gap):
    """Offset each edge toward the interior, rejecting folded or collapsed gaps."""
    edges=list(zip(points,points[1:]+points[:1]))
    sign=1 if sum(x*v-y*u for (x,y),(u,v) in edges)>0 else -1
    normals=[]
    for (x,y),(u,v) in edges:
        length=hypot(u-x,v-y)
        normals.append((sign*(y-v)/length,sign*(u-x)/length))
    result=[]
    for n,(x,y) in enumerate(points):
        a,b=normals[n-1];c,d=normals[n]
        den=1+a*c+b*d
        if den<.02:raise ValueError('Gap is too large for a sharp corner')
        result.append([x+gap*(a+c)/den,y+gap*(b+d)/den])
    for n,((x,y),(u,v)) in enumerate(edges):
        a,b=result[n];c,d=result[(n+1)%len(points)]
        if (u-x)*(c-a)+(v-y)*(d-b)<=0:raise ValueError('Reduce the gap near short edges')
    list(convex_pieces(result))
    return result

def outline_frame(body,part,points):
    """Fit a common viewing direction to the picked rim, including folded lids.

    Points store U, V and optionally the signed outward distance at the click.
    The third coordinate mirrors with the door. Older planar points still work.
    """
    i,j,k,sign=projection(part)
    def local(p):return p[i],p[j],sign*p[k]
    if not 3<=len(points)<=128:raise ValueError('Mark 3 to 128 points')
    if not all(len(p) in (2,3) and all(isfinite(v) for v in p) for p in points):
        raise ValueError('Invalid outline coordinates')
    sampled=[p for p in points if len(p)==3]
    if len(sampled)<3:
        return local,[p[:2] for p in points],None
    if len(sampled)!=len(points):
        # Recover old 2D points from the visible skin. Interpolate only for
        # clicks off the mesh so the other picks still define the fold.
        distance=skin_depth(body,part,0,minimum=-inf)
        def fill(n,p):
            if len(p)==3:return p
            origin=[0,0,0]
            origin[i],origin[j]=p
            surface=-distance(origin)
            if isfinite(surface):return (*p,surface)
            left=next(d for d in range(1,len(points)) if len(points[n-d])==3)
            right=next(d for d in range(1,len(points)) if len(points[(n+d)%len(points)])==3)
            value=(right*points[n-left][2]+left*points[(n+right)%len(points)][2])/(left+right)
            return (*p,value)
        points=[fill(n,p) for n,p in enumerate(points)]
    # Newell normal. Orient it toward the outside independently of winding.
    area=[cross(a,b) for a,b in zip(points,points[1:]+points[:1])]
    a,b,c=unit(tuple(sum(axis) for axis in zip(*area)))
    if (c if abs(c)>1e-6 else (a if part=='Hood' else b))<0:
        a,b,c=-a,-b,-c
    # Rotate the normal to +Z. Keep the original geometry and UVs in world space.
    def rotate(x,y,z):
        offset=(a*x+b*y)/(1+c)+z
        return x-a*offset,y-b*offset,a*x+b*y+c*z
    def project(p):return rotate(*local(p))
    rim=[rotate(*p) for p in points]
    return project,[p[:2] for p in rim],min(p[2] for p in rim)


def skin_depth(body,part,depth,project=None,minimum=None):
    """Measure depth behind the exterior at each clipped vertex using indexed rays."""
    i,j,k,sign=projection(part)
    bins=defaultdict(list)
    # Keep the index bounded on imports that still need unit conversion.
    box=bounds(v[0] for tris in body.values() for tri in tris for v in tri)
    cell=max(16,*[(hi-lo)/48 for lo,hi in box])
    if project:i,j,k,sign=0,1,2,1
    lo=inf;hi=-inf
    for group in body.values():
        for face in group:
            a,b,c=[project(v[0]) if project else v[0] for v in face]
            lo=min(lo,a[k],b[k],c[k]);hi=max(hi,a[k],b[k],c[k])
            u,v=b[i]-a[i],b[j]-a[j]
            r,s=c[i]-a[i],c[j]-a[j]
            det=u*s-v*r
            if abs(det)<1e-8:continue
            def cells(axis):
                q=(a[axis],b[axis],c[axis])
                return range(floor(min(q)/cell),floor(max(q)/cell)+1)
            entry=(a,u,v,r,s,det,b[k]-a[k],c[k]-a[k])
            for x in cells(i):
                for y in cells(j):bins[x,y].append(entry)
    cache={}
    mid=sign*(lo+hi)/2 if minimum is None else minimum
    def distance(p):
        if project:p=project(p)
        x,y=p[i],p[j]
        if (x,y) not in cache:
            front=-inf
            for a,u,v,r,s,det,h,l in bins.get((floor(x/cell),floor(y/cell)),()):
                t=((x-a[i])*s-(y-a[j])*r)/det
                w=((y-a[j])*u-(x-a[i])*v)/det
                if min(t,w,1-t-w)>=-1e-6:
                    front=max(front,sign*(a[k]+t*h+w*l))
            cache[x,y]=max(mid,front-depth)
        return sign*p[k]-cache[x,y]
    return distance

def detect_seams(body,part,outline):
    """Move outline edges onto nearby parallel boundaries, material seams or creases."""
    original=outline
    outline=[p[:2] for p in original]
    list(convex_pieces(outline))
    i,j,k,sign=projection(part)
    edges=defaultdict(list)
    for slot,group in body.items():
        for tri in group:
            pts=[tuple(round(x,4) for x in v[0]) for v in tri]
            a,b,c=pts
            normal=unit(cross(sub(b,a),sub(c,a)))
            for p,q in zip(pts,pts[1:]+pts[:1]):
                edges[tuple(sorted((p,q)))].append((slot,normal))
    visible=skin_depth(body,part,4)
    candidates=[]
    for (a,b),neighbors in edges.items():
        slot,n=neighbors[0]
        if len(neighbors)>1 and all(t==slot and abs(sum(x*y for x,y in zip(n,m)))>.94 for t,m in neighbors[1:]):continue
        length=hypot(b[i]-a[i],b[j]-a[j])
        if length<2 or visible([(x+y)/2 for x,y in zip(a,b)])<-.01:continue
        candidates.append((a,b,length))
    lines=[]
    for (x,y),(u,v) in zip(outline,outline[1:]+outline[:1]):
        length=hypot(u-x,v-y)
        tx,ty=(u-x)/length,(v-y)/length
        best=shift=0
        for a,b,size in candidates:
            if abs((b[i]-a[i])*tx+(b[j]-a[j])*ty)<.985*size:continue
            left,right=sorted((p[i]-x)*tx+(p[j]-y)*ty for p in (a,b))
            overlap=min(length,right)-max(0,left)
            delta=((a[j]+b[j])/2-y)*tx-((a[i]+b[i])/2-x)*ty
            if overlap<.22*length or abs(delta)>8:continue
            score=overlap/(1+abs(delta)*.3)
            if score>best:best=score;shift=delta
        lines.append((-ty,tx,shift))
    result=[]
    for h,(x,y) in enumerate(outline):
        a,b,e=lines[h-1];c,d,f=lines[h]
        det=a*d-b*c
        if abs(det)<.12:result.append([x,y]);continue
        dx,dy=(e*d-b*f)/det,(a*f-e*c)/det
        result.append([x+dx,y+dy] if hypot(dx,dy)<=11 else [x,y])
    list(convex_pieces(result))
    if all(hypot(a-x,b-y)<.01 for (x,y),(a,b) in zip(outline,result)):
        raise ValueError('No stronger seam within 8 cm. Outline unchanged.')
    return [p+list(old[2:]) for p,old in zip(result,original)]

def vertex_key(point):
    # Match web preview precision. OBJ UV seams duplicate vertex indices.
    return tuple(round(x,3) for x in point)


def face_key(points):
    return tuple(sorted(vertex_key(p) for p in points))


def surface_loop(faces,points,seed=None,exact=False):
    """Walk mesh edges between picks, then isolate the smaller bounded sheet."""
    from heapq import heappush,heappop
    from math import dist,hypot
    picks=list(map(vertex_key,points))
    if len(picks)<3 or (not exact and len(picks)>128) or len(set(picks))!=len(picks):
        raise ValueError('Pick 3–128 distinct surface vertices. The loop closes automatically.')
    def edge(a,b):return (a,b) if a<b else (b,a)
    graph=defaultdict(set)
    owners=defaultdict(set)
    sides={}
    for f in faces:
        if len(set(f))!=3:continue
        a,b,c=f
        sides[f]=(edge(a,b),edge(b,c),edge(c,a))
        for u,v in sides[f]:
            graph[u].add(v);graph[v].add(u)
            owners[u,v].add(f)
    if any(p not in graph for p in picks):
        raise ValueError('Surface point missing. Clear the 3D trace and pick again.')
    def route(start,end):
        queue=[(dist(start,end),0.,start)]
        cost={start:0.}
        previous={}
        while queue:
            _,length,p=heappop(queue)
            if p==end:
                chain=[end]
                while chain[-1]!=start:chain.append(previous[chain[-1]])
                return chain[::-1]
            if length>cost[p]:continue
            for q in graph[p]:
                if q in stops and q!=end:continue
                step=length+dist(p,q)
                if step<cost.get(q,inf):
                    cost[q]=step
                    previous[q]=p
                    heappush(queue,(step+dist(q,end),step,q))
        raise ValueError('Disconnected surface. Use Include face for separate pieces.')
    stops=set(picks)
    path=picks if exact else []
    if not exact:
        for a,b in zip(picks,picks[1:]+picks[:1]):
            path.extend(route(a,b)[:-1])
    if len(set(path))!=len(path):
        raise ValueError('3D trace overlaps itself. Add a point along the bend or undo.')
    border={edge(a,b) for a,b in zip(path,path[1:]+path[:1])}
    seen=set()
    regions=[]
    patches=[]
    for start in sorted(set().union(*(owners[e] for e in border))):
        if start in seen:continue
        stack=[start];region=set();touch=set();joins=set();area=0.
        while stack:
            f=stack.pop()
            if f in seen:continue
            seen.add(f);region.add(f)
            a,b,c=f
            area+=hypot(*cross(sub(b,a),sub(c,a)))
            for e in sides[f]:
                if e in border:touch.add(e)
                elif len(owners[e])==2:stack.extend(owners[e]-seen)
                elif len(owners[e])>2:joins.add(e)
        if touch==border and all(len(owners[e]&region)==1 for e in border):
            regions.append((area,region))
        elif exact and joins and all(len(owners[e]&region)==1 for e in touch):
            patches.append((touch,joins,area,region))
    # A glass edge can be shared with both the deck and the interior shelf.
    # Join only sheets contributing different portions of the drawn perimeter.
    if patches:
        pending=[(frozenset([i]),*patch) for i,patch in enumerate(patches)]
        visited=set()
        while pending and len(visited)<2048:
            ids,touch,joins,area,region=pending.pop()
            if ids in visited:continue
            visited.add(ids)
            if touch==border:
                regions.append((area,region))
                continue
            for i,(more,seams,size,piece) in enumerate(patches):
                if i not in ids and not touch&more and joins&seams:
                    pending.append((ids|{i},touch|more,joins^seams,area+size,region|piece))
    if not regions:
        raise ValueError('No closed patch on this surface. Trace a smaller loop or include faces.')
    if seed is not None:
        from smart_cut import weights
        regions=[item for item in regions if any(weights(seed,f) for f in item[1])]
        if len(regions)!=1:raise ValueError('Pick inside the panel and away from its border.')
    return min(regions,key=lambda item:item[0])[1],path


def surface_cut(body,part,outline,hinge,depth,gap,follow,surface,path):
    """Whole-face edits take precedence over the planar clip, including its gap."""
    available={face_key(v[0] for v in tri) for tris in body.values() for tri in tris}
    include=set(map(face_key,surface.get('include',[])))
    exclude=set(map(face_key,surface.get('exclude',[])))
    if (include|exclude)-available:
        raise ValueError('A selected face changed. Clear face edits and select again.')
    if surface.get('loop'):
        if surface.get('smart'):
            from smart_cut import build
            body,region,route,parents=build(body,surface)
            include={child for key in include for child in parents[key]}
            exclude={child for key in exclude for child in parents[key]}
        else:region,route=surface_loop(available,surface['loop'],surface.get('inside'))
        include.update(region)
        if path is not None:path.extend(route)
    include-=exclude
    panel,rest,other=defaultdict(list),defaultdict(list),defaultdict(list)
    for slot,tris in body.items():
        for tri in tris:
            key=face_key(v[0] for v in tri)
            if key in include:
                dest=slot if slot in (0,96,97,98,99) or (slot==1 and part not in ('Hood','RearHood')) else 0
                panel[dest].append(tuple((tuple(sub(p,hinge)),n,uv) for p,n,uv in tri))
            elif key in exclude or not outline:rest[slot].append(tri)
            else:other[slot].append(tri)
    if outline and other:
        outside,patch=cut(other,part,outline,hinge,depth,gap,follow,_partial=True,_skin_body=body)
        for slot,tris in outside.items():rest[slot].extend(tris)
        for slot,tris in patch.items():panel[slot].extend(tris)
    if not panel or not rest:raise ValueError('Select part of the body and leave some faces attached.')
    return dict(rest),dict(panel)


def cut(body,part,outline,hinge,depth=25,gap=0,follow=False,_trim=False,surface=None,path=None,_partial=False,_skin_body=None,_project=None):
    if surface and any(surface.get(k) for k in ('loop','include','exclude')):
        return surface_cut(body,part,outline,hinge,depth,gap,follow,surface,path)
    i,j,axis,direction=projection(part)
    if not 0<=gap<=5:raise ValueError('Set a panel gap from 0 to 5 cm')
    if depth is None:
        _project,outline,lowest=outline_frame(_skin_body or body,part,outline)
        # Allow recesses and inner trim, but stop at the exterior layer instead
        # of extruding the selection through the boot floor or the opposite door.
        reach=max(3,min(12,.08*min(hi-lo for lo,hi in bounds(outline))))
        skin=skin_depth(_skin_body or body,part,reach,_project,None if lowest is None else lowest-reach)
    else:
        if not 0<depth<=500:raise ValueError('Set a cut depth between 0 and 500 cm')
        outline=[p[:2] for p in outline]
        skin=skin_depth(_skin_body or body,part,depth) if follow else None
    def edge(x,y,u,v,sign):
        if not _project:
            return lambda p:sign*((u-x)*(p[j]-y)-(v-y)*(p[i]-x))
        # Compile each tilted clipping plane once, outside the triangle loop.
        a,b,c=(sign*((u-x)*t-(v-y)*s) for s,t,_ in axes)
        offset=sign*(v*x-u*y)
        def test(p):
            d=a*p[0]+b*p[1]+c*p[2]+offset
            return 0 if abs(d)<1e-7 else d
        return test
    if _project:axes=[_project(v) for v in ((1,0,0),(0,1,0),(0,0,1))]
    panel=defaultdict(list)
    for piece,sign in convex_pieces(outline):
        planes=[] if skin or _trim else [lambda p:direction*(p[axis]-hinge[axis])+depth]
        for (x,y),(u,v) in zip(piece,piece[1:]+piece[:1]):
            planes.append(edge(x,y,u,v,sign))
        if skin:
            # An opening such as a wheel arch can expose the cabin as the next
            # visible surface. Restrict door cuts to a band behind the hinge.
            if axis==1 and depth is not None:
                planes.append(lambda p:direction*(p[axis]-hinge[axis])+max(25,2*depth))
            planes.append(skin)
        rest=defaultdict(list)
        for slot,tris in body.items():
            for tri in tris:
                if any(all(test(v[0])<0 for v in tri) for test in planes if test is not skin):
                    rest[slot].append(tri)
                    continue
                poly=list(tri)
                for plane in planes:
                    if not poly:break
                    if plane is skin and depth is None:
                        # A floor or bulkhead can touch the rim and immediately
                        # turn into the cabin. Do not shave a strip off that face.
                        center=tuple(sum(v[0][n] for v in poly)/len(poly) for n in range(3))
                        if skin(center)<0:
                            rest[slot].extend(fan(poly))
                            poly=[]
                            break
                    if all(plane(v[0])>=0 for v in poly):continue
                    poly,off=split(poly,plane)
                    rest[slot].extend(fan(off))
                if poly:
                    dest=slot if slot in (0,96,97,98,99) or (slot==1 and part not in ('Hood','RearHood')) else 0
                    local=[(tuple(sub(p,hinge)),n,uv) for p,n,uv in poly]
                    panel[dest].extend(fan(local))
        body=rest
    if not _partial and (not any(panel.values()) or (not _trim and not any(rest.values()))):raise ValueError('Outline must select part of the body')
    if gap and any(panel.values()):
        u,v=_project(hinge)[:2] if _project else (hinge[i],hinge[j])
        inset=[[x-u,y-v] for x,y in inset_polygon(outline,gap)]
        _,panel=cut(panel,part,inset,[0,0,0],_trim=True,_project=_project)
    return {k:v for k,v in rest.items() if v},{k:v for k,v in panel.items() if v}

SIDE_DOORS=('DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight')
DOOR_LABELS=('0 · No side doors','1 · Front left','2 · Front pair','3 · Front pair + rear left','4 · Both pairs','1 · Front right')
DOOR_STATES=('functional','fixed','removed')
# The right-only preset has a separate index so old counts 0..4 remain stable.
DOOR_PRESETS=tuple(SIDE_DOORS[:i] for i in range(5)) + (('DoorFrontRight',),)

def door_modes(settings,separated=()):
    count=settings.get('doorCount',4)
    if type(count)!=int or not 0<=count<=4:raise ValueError('Choose 0 to 4 side doors.')
    modes=settings.get('doorModes',{})
    if not isinstance(modes,dict) or any(k not in SIDE_DOORS or v not in DOOR_STATES for k,v in modes.items()):
        raise ValueError('Choose Functional, Fixed or Removed for each side door.')
    # In old projects disabling a named or traced panel left its skin in the body.
    return {k:modes.get(k,'functional' if i<count else
                        'fixed' if k in (separated or ()) or 'outline' in settings.get('fit',{}).get(k,{}) else 'removed')
            for i,k in enumerate(SIDE_DOORS)}

def fixed_doors(settings):
    return tuple(k for k in SIDE_DOORS if settings.get('doorModes',{}).get(k)=='fixed')

def right_entry(settings):
    modes=door_modes(settings)
    return modes['DoorFrontRight']=='functional' and modes['DoorFrontLeft']!='functional'

def weld_doors(groups,orig,settings,anchors,imported=False):
    # Run after panel fitting and donor substitution. All panel vertices are
    # hinge-local, even when the original source was a body-space OBJ group.
    for key in fixed_doors(settings):
        mesh=groups.pop(key,None)
        if mesh is None:
            if imported:continue  # An uncut skin is already part of the import.
            mesh=orig[key]
        offset=settings['sockets'][anchors[key]]
        body=dict(groups.get('Body',orig.get('Body',{})))
        if settings.get('builtPanels'):
            import panel_builder
            for panel in settings['builtPanels']:
                if panel['owner']==key and panel['visible']:
                    slot=panel_builder.SLOTS[panel['material']]
                    faces=panel_builder.geometry(panel,mesh)
                    mesh={**mesh,slot:[*mesh.get(slot,()),*faces]}
        for slot,tris in mesh.items():
            if not tris:continue
            moved=[tuple((tuple(x+d for x,d in zip(p,offset)),n,uv) for p,n,uv in tri) for tri in tris]
            body[slot]=[*body.get(slot,()),*moved]
        groups['Body']=body

CABIN_MODES=('fit','minimal','stock')
CABIN_LABELS=('Fit controls to roof','Fit and hide trim','Original game placement')


def inactive_doors(settings):
    return tuple(k for k,v in door_modes(settings).items() if v!='functional')+tuple(
        k for k in ('Hood','DoorTrunk') if k in settings.get('disabledPanels',()))


def cabin_layout(groups,settings):
    """Offsets are applied once, at export. Keep saved socket coordinates editable."""
    from panels import sample
    from statistics import median
    mode=settings.get('cabin','stock')
    if mode not in CABIN_MODES:raise ValueError('Unknown cabin mode')
    if mode=='stock' or 'Body' not in groups:return dict(drop=0,trim=False,roof=None)
    # Sample above the driver and passenger. Ignore the floor and isolated roof racks.
    heights=sample(groups['Body'],'Hood',[-65,-50,-35,-20,-5,10],[-55,-40,-25,25,40,55])
    tops=[h for h in heights.values() if h>=115]
    roof=round(median(tops),1) if len(tops)>=6 else None
    drop=round(min(60,max(0,201-roof)),1) if roof else 0
    return dict(drop=drop,trim=mode=='minimal' or drop>0,roof=roof)


def fit_parts(files,orig,groups,s,anchors,rotate,separated=None,backed=None):
    imported='Body' in groups
    spec=s.get('fit',{})
    size=s.get('shell',[100,100])
    factor=[size[0]/100,size[1]/100,1]
    if separated and s.get('align'):
        wheels=separated.get('Wheel',[])
        if not wheels:raise ValueError('No named wheel objects. Disable wheel alignment.')
        mid=[(a+b)/2 for a,b in bounds(wheels)]
        centers=[]
        for front in (False,True):
            for right in (False,True):
                pts=[p for p in wheels if (p[0]>mid[0])==front and (p[1]>mid[1])==right]
                if not pts:raise ValueError('Four wheel groups required. Check orientation.')
                centers.append([(a+b)/2 for a,b in bounds(pts)])
        x,y,z=map(list,zip(*centers))
        wb=(x[2]+x[3]-x[0]-x[1])/2
        track=(y[1]+y[3]-y[0]-y[2])/2
        stock=files.layouts['Hamster']
        # Legacy aligned imports used socket spacing to size the body itself.
        scale=[(stock.get('socketBase',stock['wheelbase'])+s.get('Wheelbase',0))/wb,
               (stock.get('socketTrack',stock['track'])+s.get('Track',0))/track,1]
        origin=[stock['center'][0]+s.get('AxleShift',0),stock['center'][1],stock['center'][2]+s.get('Height',0)]
        shift=[a-sum(b)*c/4 for a,b,c in zip(origin,(x,y,z),scale)]
        groups['Body']=transform(groups['Body'],scale,[0]*3,shift,rotate)
        for key in separated:
            if key!='Wheel':separated[key]=transform(separated[key],scale,[0]*3,shift,rotate)
    elif factor!=[1,1,1]:
        groups['Body']=transform(groups.get('Body',orig['Body']),factor,[0]*3,[0]*3,rotate)
    disabled=inactive_doors(s)
    welded=fixed_doors(s)
    for part in anchors:
        if part in disabled and part not in welded:
            if s.get('doorModes',{}).get(part)=='removed':
                groups.pop(part,None)
                item=spec.get(part,{})
                if 'outline' in item and imported:
                    # Keep the aperture but discard the detached skin.
                    groups['Body'],_=cut(groups['Body'],cut_plane(part,item),item['outline'],item['pivot'],
                        None if item.get('whole') else item.get('depth',25),item.get('gap',0),
                        item.get('follow',False),surface=item.get('surface'))
                continue
            # A named panel split from this body stays welded in its original
            # coordinates. Loose and traced door edits remain in project data.
            groups.pop(part,None)
            if part in SIDE_DOORS and separated and part in separated:
                fixed=transform(separated[part],[1]*3 if s.get('align') else factor,[0]*3,[0]*3,rotate)
                for slot,tris in fixed.items():groups['Body'].setdefault(slot,[]).extend(tris)
            continue
        if part=='Bedbox':
            if not separated or part not in separated:continue
            from assembly import hinge,mesh_box
            s['sockets'].setdefault(anchors[part],hinge(part,mesh_box(separated[part])))
        if part=='Windshield':continue
        item=spec.get(part,{})
        auto=separated and part in separated and part not in groups and not item.get('source')
        if auto:
            hinge=s['sockets'][anchors[part]]
            groups[part]=transform(separated[part],[1]*3 if s.get('align') else factor,[0]*3,[-x for x in hinge],rotate)
        plane=cut_plane(part,item)
        if 'outline' in item:
            if not imported:raise ValueError('Import a body to trace a panel')
            depth=None if item.get('whole') else item.get('depth',25)
            groups['Body'],groups[part]=cut(groups['Body'],plane,item['outline'],item['pivot'],depth,item.get('gap',0),item.get('follow',False),surface=item.get('surface'))
            groups[part]=backing(groups[part],plane,item.get('thickness',0))
            if (part=='DoorTrunk' or plane=='RearHood') and item.get('fitHinge'):
                # Keep the cut plane independent of the moving panel's origin.
                # Otherwise adjusting a hinge changes which faces are cut.
                from assembly import hinge
                if 'mountPivot' not in item:
                    pts=[tuple(a+b for a,b in zip(v[0],item['pivot'])) for ts in groups[part].values() for t in ts for v in t]
                    point=hinge('DoorTrunk',bounds(pts),pts) if plane=='RearHood' else hinge(part,bounds(pts),pts,s)
                    item['mountPivot']=point
                    s['sockets'][anchors[part]]=point[:]
                center=[a-b for a,b in zip(item['pivot'],item['mountPivot'])]
                groups[part]=transform(groups[part],[1]*3,[0]*3,center,rotate)
        elif item.get('source'):
            key=item['source']
            groups[part]=orig[part] if key=='Hamster' else files.panel(key,part)
        if (part in groups and not item.get('source') and not item.get('thickness')
                and s.get('autoBacking',True)):
            from fit_checks import skin_axis
            axis=skin_axis(groups[part],plane)
            if axis:
                groups[part]=backing(groups[part],axis,1.5)
                if backed is not None:backed.append(part)
        if item or factor!=[1,1,1]:
            scale=[a*b/100 for a,b in zip(item.get('size',[100]*3),[1]*3 if auto or 'outline' in item else factor)]
            groups[part]=transform(groups[part] if part in groups else orig[part],scale,item.get('angles',[0]*3),item.get('shift',[0]*3),rotate)
            if auto and item.get('trimOffsets'):
                from clearance_fit import trim_offsets
                groups[part]=trim_offsets(groups[part],item['trimOffsets'])
    if separated and 'Windshield' in separated and 'Windshield' not in groups:
        from mount_fit import front_glass
        pivot=s['sockets'][anchors['Windshield']]
        pane=transform(separated['Windshield'],[1]*3 if s.get('align') else factor,[0]*3,[0]*3,rotate)
        front,fixed=front_glass(pane[0],groups.get('Body'))
        if fixed:
            # Fixed panes must not detach or shatter with the removable front glass.
            body=groups['Body']
            groups['Body']={**body,1:[*body.get(1,()),*fixed]}
            box=bounds(v[0] for t in front for v in t)
            # Rebase the old all-windows pivot. Preserve adjustments near the actual pane.
            if any(x<a-10 or x>b+10 for x,(a,b) in zip(pivot,box)):
                pivot=[(a+b)/2 for a,b in box]
                s['sockets'][anchors['Windshield']]=pivot
        glass=transform({0:front},[1]*3,[0]*3,[-x for x in pivot],rotate)
        (_, _),(left,right),(bottom,top)=bounds(v[0] for t in glass[0] for v in t)
        (u0,u1),(v0,v1)=bounds(v[2] for t in orig['Windshield'][0] for v in t)
        def project(v):
            (x,y,z),n,_=v
            return (x,y,z),n,(u0+(u1-u0)*(z-bottom)/max(top-bottom,1e-9),v0+(v1-v0)*(right-y)/max(right-left,1e-9))
        groups['Windshield']={0:[tuple(map(project,t)) for t in glass[0]]}
    elif factor!=[1,1,1]:
        groups['Windshield']=transform(groups.get('Windshield',orig['Windshield']),factor,[0]*3,[0]*3,rotate)

# The cooked bodies share materials between the cabin and running gear.
# Upper cut and half-width in donor-local cm, below the seats and inboard
# of the painted rockers. Keep the original lower faces, including UV seams.
FRAME_LIMITS={'Hamster':(72,82),'Bear':(125,106),'Cobra':(66,70),
              'Farmer':(64,83),'Sparrow':(57,89),'Pickup':(74,91),'Wrangel':(62,83)}

def chassis(files,s):
    key=s.get('frame') or 'Hamster'
    if key not in files.frames:
        label=BASES[key]
        pkg=package(files.library,label)[1]
        materials=mesh_info(pkg,label)[4]
        top,width=FRAME_LIMITS[key]
        faces=[]
        for slot,tris in body_triangles(pkg,label).items():
            if 'Polygon' not in materials[slot]:continue
            for tri in tris:
                poly=list(tri)
                for plane in (lambda p:top-p[2],lambda p:width-p[1],lambda p:width+p[1]):
                    poly,_=split(poly,plane)
                    if not poly:break
                faces.extend(fan(poly))
        files.frames[key]=faces
    layout=files.layouts[key]
    stock=files.layouts['Hamster']
    cx,cy,cz=layout['center']
    x0,y0,z0=stock['center']
    x0+=s.get('AxleShift',0)
    z0+=s.get('Height',0)
    half=layout['wheelbase']/2
    target=(stock['wheelbase']+s.get('Wheelbase',0))/2
    track=(stock['track']+s.get('Track',0))/layout['track']
    length,width=s.get('shell',[100,100])
    overhang=stock['length']*length/100/layout['length']
    outer=stock['width']*width/100/layout['width']
    def stretch(v,limit,inner,outer):
        core=max(-limit,min(limit,v))
        return core*inner+(v-core)*outer
    def point(v):
        x,y,z=v[0]
        return (x0+stretch(x-cx,half,target/half,overhang),
                y0+stretch(y-cy,layout['track']/2,track,outer),z0+z-cz)
    return [tuple(map(point,t)) for t in files.frames[key]]
