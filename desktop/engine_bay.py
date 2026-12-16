"""Fixed engine compartment meshes and a shared orthographic mounting editor."""
from copy import deepcopy
from math import isfinite, hypot, sin, cos, radians
from types import SimpleNamespace
from fitting import BASES,BAY,split,fan,transform
from workshop import bounds,fit,package,mesh_info,body_triangles,unit
from formats import objread
from interior import xyz,lining,solid
from panels import sample
import front_trim

MODES=['Generated','Stock donor','Custom OBJ']
AXES=['Z up / +X','Z up / -Y','Z up / -X','Z up / +Y','Y up / +X','Y up / +Z','Y up / -X','Y up / -Z','Y up / +Z mirrored']
NAMES=['Engine','Battery','Radiator']
# Rear firewall X, front support X, half width, bottom, rim in donor-local cm.
LIMITS={'Hamster':(64,208,72,53,128),'Bear':(235,356,85,102,206),
        'Cobra':(62,160,58,51,107),'Farmer':(114,251,75,40,126),
        'Sparrow':(108,262,76,29,101),'Pickup':(103,235,77,58,141),
        'Wrangel':(67,169,69,58,136)}
UV=(.0806,.769)

def crop(face,box):
    poly=list(face)
    for i,(lo,hi) in enumerate(box):
        for plane in (lambda p:p[i]-lo,lambda p:hi-p[i]):
            poly,_=split(poly,plane)
            if not poly:return
    yield from fan(poly)

def source_box(key):
    back,front,w,base,top=LIMITS[key]
    return [(back,front),(-w,w),(base,top)]

def donor(files,key):
    cache=files.__dict__.setdefault('bay_faces',{})
    if key not in cache:
        label=BASES[key]
        p=package(files.library,label)[1]
        mats=mesh_info(p,label)[4]
        faces=[]
        for slot,group in body_triangles(p,label).items():
            mat=mats[slot] or ''
            if 'Polygon' not in mat and mat not in ('MAT_CarPaint','MAT_Black','MAT_cGray'):continue
            for tri in group:
                for f in crop(tri,source_box(key)):
                    # Retain compatible atlas coordinates. Other game palettes use neutral trim.
                    faces.append(tuple((v,unit(n),uv if mat=='Mat_PolygonStreetRacer_01_A' else UV) for v,n,uv in f))
        if not faces:raise ValueError('No compartment faces found for '+key)
        cache[key]=faces
    return cache[key]

def box(edit):
    x,y,z=xyz(edit['center'])
    a,b,h=xyz(edit['size'])
    if min(a,b,h)<6:raise ValueError('Use a length, width and height of at least 6 cm.')
    return [(x-a/2,x+a/2),(y-b/2,y+b/2),(z,z+h)]

def mapping(edit):
    src=source_box(edit['donor'])
    dst=box(edit)
    scale=[(b-a)/(v-u) for (a,b),(u,v) in zip(dst,src)]
    offset=[a-u*k for (a,b),(u,v),k in zip(dst,src,scale)]
    return scale,offset

def fitted(files,edit):
    scale,offset=mapping(edit)
    return {n:[[round(x*k+t,3) for x,k,t in zip(v,scale,offset)],r[:]]
            for n,(v,r) in files.layouts[edit['donor']]['bay'].items()}

def custom(edit):
    data=edit.get('source','')
    if not data:raise ValueError('Choose a separate engine bay OBJ.')
    if len(data)>8000000:raise ValueError('Use an engine bay OBJ under 8 MB.')
    rows=[]
    for _,face,_ in objread(SimpleNamespace(read_text=lambda **kw:data.lstrip('\ufeff'))):
        if len(rows)>=20000:raise ValueError('Reduce the bay to 20,000 triangles or fewer.')
        if not all(len(p)==3 and all(isfinite(n) for n in p) for p in face):raise ValueError('Invalid OBJ vertex.')
        rows.append(('2',face))
    if not rows:raise ValueError('No OBJ faces found.')
    axis=edit.get('axis',0)
    if axis not in range(len(AXES)):raise ValueError('Invalid OBJ orientation.')
    g=fit(rows,box(edit),axis,[100]*3+[0]*3,bool(edit.get('flip'))!=(axis==8),True)
    return [tuple((p,n,UV) for p,n,_ in f) for f in g[2]]

def trim_donor(files,faces,mounts):
    # Cut only the donor shell, leaving the fitted vehicle skin and custom OBJ alone.
    # The union supports switching engine families without changing export geometry.
    for n,labels in zip(BAY,[('VRUM','SATAMA'),('Battery',),('Radiator',)]):
        parts=[f for label in labels for f in component(files,label,mounts[n])]
        limits=extent({2:parts})
        out=[]
        for f in faces:
            if any(all(v[0][i]<=lo-1 for v in f) or all(v[0][i]>=hi+1 for v in f) for i,(lo,hi) in enumerate(limits)):
                out.append(f)
                continue
            inside=list(f)
            for i,(low,high) in enumerate(limits):
                for plane in (lambda p:p[i]-low+1,lambda p:high+1-p[i]):
                    inside,outside=split(inside,plane)
                    out.extend(fan(outside))
                    if not inside:break
                if not inside:break
        faces=out
    if not faces:raise ValueError('Trimming removed the entire donor. Move the mounts or disable trim.')
    return [tuple((p,unit(n),uv) for p,n,uv in f) for f in faces]

def mesh(files,edit,mounts=None,body=None,hood=None,vehicle=None):
    mode=edit['mode']
    box(edit)
    if mode not in MODES or edit['donor'] not in BASES:raise ValueError('Unknown engine bay type or donor.')
    faces=[]
    if mode=='Stock donor':
        scale,offset=mapping(edit)
        faces=transform({2:donor(files,edit['donor'])},scale,(0,0,0),offset,lambda v,r:tuple(v))[2]
    if mode=='Stock donor' and edit.get('trim'):
        faces=trim_donor(files,faces,mounts)
    if mode=='Custom OBJ':faces=custom(edit)
    if body and edit.get('adaptive'):
        edit=front_trim.fit_floor(edit,body)
        sides=front_trim.sections(files,edit,body,hood,vehicle or {})
        if faces:
            faces=list(front_trim.trim_shell(faces,files,edit,vehicle or {},sides))
        faces.extend(front_trim.trim(files,edit,body,hood,vehicle or {},sides))
        return faces
    if mode=='Generated' or edit.get('lining'):
        tub=dict(center=edit['center'],size=edit['size'])
        if not edit.get('bayFloor',True):tub['omitFloor']=True
        for center,size in lining(tub):faces.extend(solid(center,size))
    if mode=='Generated':
        # Raised inner wheel housings and a lower radiator ledge, open above.
        x,y,z=edit['center'];a,b,h=edit['size']
        for sign in (-1,1):
            faces.extend(solid((x,y+sign*.414*b,z+h*.19),(.58*a,.14*b,h*.38)))
        faces.extend(solid((x+.45*a,y,z+.09*h),(.08*a,b-3,.18*h)))
    return faces

def decorate(files,groups,stock,settings,plain=None):
    edit=settings.get('engineBay')
    if not edit:return groups
    body=dict(groups.get('Body',stock))
    mounts={n:[settings['sockets'][n],settings.get('rotations',{}).get(n,files.layouts['Hamster']['bay'][n][1])] for n in BAY}
    shell,hood=source(plain if plain is not None else groups,{'Body':stock},settings)
    body[2]=list(body.get(2,[]))+mesh(files,edit,mounts,shell,hood,settings)
    return dict(groups,Body=body)

def extent(body):
    return bounds(v[0] for fs in body.values() for f in fs for v in f)

def source(groups,orig,s):
    body=groups.get('Body',orig['Body'])
    hood=groups.get('Hood')
    if hood is None and 'Body' not in groups:hood=orig.get('Hood')
    if hood:
        hood=transform(hood,[1]*3,[0]*3,s['sockets']['socHood'],lambda v,r:tuple(v))
    return body,hood

def suggest(body,hood):
    (rear,front),(left,right),(low,roof)=extent(body)
    length=front-rear
    back=front-.292*length
    end=front-.06*length
    y=(left+right)/2
    width=(right-left)*.64
    if hood:
        (x0,x1),(y0,y1),_=extent(hood)
        if x1-x0>30 and y1-y0>30 and x1>back:
            back=max(x0+3,front-length*.41)
            end=min(x1-3,front-4)
            width=min((right-left)*.79,(y1-y0)*.9)
            y=(y0+y1)/2
            if end-back<15:back,end=front-.292*length,front-.06*length
    xs=[back+(end-back)*i/12 for i in range(13)]
    ys=[y+width*j/12 for j in range(-6,7)]
    grid=lower(hood,xs,ys) if hood else sample(body,'Hood',xs,ys)
    tops=sorted(grid.values())
    rim=(tops[len(tops)//30] if tops else low+.58*(roof-low))-3
    if rim-low<20:rim=low+.55*(roof-low)
    height=max(8,min(90,rim-low-2))
    return dict(center=[round((back+end)/2,2),round(y,2),round(rim-height,2)],
                size=[round(end-back,2),round(width,2),round(height,2)])

POWER={'VRUM':'SM_Item_Engine_VRUM_1_NEW','SATAMA':'SM_Item_Engine_Satama_New',
       'Battery':'SM_Item_Accum','Radiator':'SM_Item_Radiator_New'}
COLORS=['#e99c4e','#a89ae9','#6eaff0']

def component(files,label,mount):
    cache=files.__dict__.setdefault('power_faces',{})
    if label not in cache:
        name=POWER[label]
        cache[label]=body_triangles(package(files.power,name)[1],name)
    pos,rot=mount
    # Fit probes and real placements have different translations but often
    # share a rotation. Keep one of each per stock component.
    placed=files.__dict__.setdefault('placed_power',{})
    key=(label,not any(pos))
    pose=(tuple(pos),tuple(rot))
    old=placed.get(key)
    if old and old[0]==pose:return old[1]
    if not all(isfinite(v) for v in (*pos,*rot)):raise ValueError('Invalid mount')
    # Unreal FRotator applies roll, pitch and then yaw in vehicle coordinates.
    p,y,r=map(radians,rot)
    cp,sp,cy,sy,cr,sr=cos(p),sin(p),cos(y),sin(y),cos(r),sin(r)
    def rotate(v,_):
        x,y,z=v
        y,z=y*cr+z*sr,z*cr-y*sr
        x,z=x*cp-z*sp,z*cp+x*sp
        return x*cy-y*sy,x*sy+y*cy,z
    positions={};normals={}
    def vertex(v):
        point,normal,uv=v
        if point not in positions:
            x,y,z=rotate(point,None)
            positions[point]=(x+pos[0],y+pos[1],z+pos[2])
        if normal not in normals:normals[normal]=rotate(unit(normal),None)
        return positions[point],normals[normal],uv
    faces=[tuple(map(vertex,f)) for fs in cache[label].values() for f in fs]
    placed[key]=(pose,faces)
    return faces

def lower(g,xs,ys):
    inv={0:[tuple(((x,y,-z),n,t) for (x,y,z),n,t in f) for fs in g.values() for f in fs]}
    return {p:-h for p,h in sample(inv,'Hood',xs,ys).items()}

def fit_clearance(files,edit,hood,body,engine):
    # Keep the original socket angles. Constrain the real, unscaled item bounds.
    mounts=fitted(files,edit)
    (a,b),(l,r),(base,rim)=box(front_trim.fit_floor(edit,body))
    def clamp(x,lo,hi):return max(lo,min(x,hi)) if hi>=lo else (lo+hi)/2
    custom_shell=custom(edit) if edit['mode']=='Custom OBJ' else []
    ext={}
    for n,label in zip(BAY,[engine,'Battery','Radiator']):
        ext[n]=extent({2:component(files,label,[[0,0,0],mounts[n][1]])})
    for n in reversed(BAY):
        pos=mounts[n][0]
        (x0,x1),(y0,y1),(z0,z1)=ext[n]
        right=b-2 if n=='socRadiator' else mounts['socRadiator'][0][0]+ext['socRadiator'][0][0]-2
        x=clamp(pos[0],a+2-x0,right-x1)
        y=clamp(pos[1],l+2-y0,r-2-y1)
        if n=='socAccum':
            edge=ext['socEngine'][1]
            if y<(l+r)/2:y=max(l+2-y0,min(y,(l+r)/2+edge[0]-2-y1))
            else:y=min(r-2-y1,max(y,(l+r)/2+edge[1]+2-y0))
        if n=='socEngine':
            battery=mounts['socAccum'][0][1]
            near,far=ext['socAccum'][1]
            if battery<(l+r)/2:y=max(y,min(r-2-y1,battery+far+2-y0))
            else:y=min(y,max(l+2-y0,battery+near-2-y1))
        xs=[x+x0+(x1-x0)*i/6 for i in range(7)]
        ys=[y+y0+(y1-y0)*i/6 for i in range(7)]
        heights=lower(hood,xs,ys) if hood else sample(body,'Hood',xs,ys)
        ceiling=min(heights.values(),default=rim)-2
        floor=base+1
        if edit['mode']=='Generated':
            if n=='socAccum':floor+=(rim-base)*.38
            if n=='socRadiator':floor+=(rim-base)*.18
        z=clamp(pos[2],floor-z0,ceiling-z1)
        if custom_shell and n=='socAccum':
            # Follow recessed or tapered side walls at the battery's actual footprint.
            region=[(x+x0,x+x1),(l,r),(z+z0,z+z1)]
            band=[v[0][1] for tri in custom_shell for face in crop(tri,region) for v in face]
            if y<(l+r)/2:
                edge=max((q for q in band if q<l+(r-l)*.2),default=l)
                y=max(y,edge+1-y0)
            else:
                edge=min((q for q in band if q>r-(r-l)*.2),default=r)
                y=min(y,edge-1-y1)
        pos[:]=[round(v,3) for v in (x,y,z)]
    return mounts

def triangles(faces):
    # Store bounds and edge vectors once for broad-phase pruning.
    out=[]
    for face in faces:
        a,b,c=(v[0] for v in face)
        ab=tuple(q-p for p,q in zip(a,b))
        ac=tuple(q-p for p,q in zip(a,c))
        out.append((bounds((a,b,c)),a,ab,ac,(a,b,c)))
    return out

def piercing(points,triangle):
    # Two-sided segment / triangle test. Ignore a shared edge or resting contact.
    _,(x,y,z),(u,v,w),(l,m,n),_=triangle
    for j,(a,b,c) in enumerate(points):
        i,k,h=points[j-1]
        i-=a;k-=b;h-=c
        p,q,r=k*n-h*m,h*l-i*n,i*m-k*l
        det=u*p+v*q+w*r
        if abs(det)<1e-8:continue
        dx,dy,dz=a-x,b-y,c-z
        t=(p*dx+q*dy+r*dz)/det
        if t<=1e-6 or t>=1-1e-6:continue
        f,g,o=dy*w-dz*v,dz*u-dx*w,dx*v-dy*u
        s=(i*f+k*g+h*o)/det
        if s<=1e-6 or s+t>=1-1e-6:continue
        d=(l*f+m*g+n*o)/det
        if 1e-5<d<1-1e-5:return a+i*d,b+k*d,c+h*d

def crossings(left,right):
    if not left or not right:return []
    def search(group,other):
        if len(group)<len(other):group,other=other,group
        if len(group)>10:
            axis=max(range(3),key=lambda j:max(t[0][j][1] for t in group)-min(t[0][j][0] for t in group))
            ordered=sorted(group,key=lambda t:sum(t[0][axis]))
            mid=len(group)//2
            for half in (ordered[:mid],ordered[mid:]):
                a=min(t[0][axis][0] for t in half)
                b=max(t[0][axis][1] for t in half)
                keep=[t for t in other if t[0][axis][0]<=b and a<=t[0][axis][1]]
                if keep:yield from search(half,keep)
            return
        for t in group:
            (x,X),(y,Y),(z,Z)=t[0]
            for u in other:
                (a,A),(b,B),(c,C)=u[0]
                if x>A or a>X or y>B or b>Y or z>C or c>Z:continue
                point=piercing(t[4],u) or piercing(u[4],t)
                if point:yield point
    from itertools import islice
    return list(islice(search(left,right),80))

def check(body,hood,edit,mounts,faces,items):
    # Probe the projected surface envelopes, including narrow walls and socket centers.
    (a,b),(l,r),(_,top)=box(edit)
    xs=[a+(b-a)*i/48 for i in range(49)]
    ys=[l+(r-l)*i/48 for i in range(49)]
    for n in BAY:
        x,y,z=mounts[n][0]
        xs.append(x);ys.append(y)
    xs=sorted(set(xs));ys=sorted(set(ys))
    limits=lower(hood,xs,ys) if hood else sample(body,'Hood',xs,ys)
    gaps=[];overlap=[];spans=[];hits=[]
    fixed=triangles([face for group in body.values() for face in group]) if edit.get('adaptive') else []
    lid=triangles([face for group in hood.values() for face in group]) if hood and fixed else []
    for name,fs in zip(['Bay',*NAMES],[faces,*items]):
        if not fs:
            gaps.append(None)
            continue
        roof=sample({2:fs},'Hood',xs,ys)
        values=[limits[k]-v for k,v in roof.items() if k in limits]
        gaps.append(round(min(values),1) if values else None)
        if values and min(values)<0:
            for (i,j),v in roof.items():
                if (i,j) in limits and v>limits[i,j]:hits.append((xs[i],ys[j],v))
        tris=triangles(fs)
        if name!='Bay':
            for surface,target in [('Body',fixed),('Hood',lid)]:
                if not target:continue
                points=crossings(target,tris)
                if points:
                    overlap.append(surface+' / '+name)
                    hits.extend(points)
        for other,parts in spans:
            points=crossings(parts,tris)
            if points:
                overlap.append(other+' / '+name)
                hits.extend(points)
        spans.append((name,tris))
    return ('Hood underside' if hood else 'Body surface estimate'),gaps,overlap,hits

def editor(files,body,hood,edit,mounts,selected=0,side=False,click=None,snap=True,refit=False,load=False,show=(True,True,True),engine='VRUM',cache=None,vehicle=None):
    # A cache belongs to one editor session with a fixed body and hood.
    if cache is None:cache={}
    if 'target' not in cache:cache['target']=suggest(body,hood)
    target=cache['target']
    reset=not edit.get('center') or refit
    if reset:edit.update(deepcopy(target))
    edit.setdefault('mode',MODES[0])
    edit.setdefault('donor','Hamster')
    edit.setdefault('adaptive',True)
    if reset:edit.update(front_trim.fit_floor(edit,body))
    if 'tire' not in edit and getattr(files,'tires',None):
        from tire_fit import specification
        tires=specification(files,vehicle or {})
        edit['tire']=[round(tires['radius'],2),round(tires['half']*2,2),2]
    edit.setdefault('tire',[39,24,2])
    actual=box(edit)
    tune=tuple((vehicle or {}).get(k,0) for k in ('Wheelbase','Track','Height','AxleShift','tireFit','tireStop','MaxSteeringAngle','WheelTravel'))
    if cache.get('template')!=(edit,engine):
        cache['factory']=fit_clearance(files,edit,hood,body,engine)
        cache['template']=(deepcopy(edit),engine)
    factory=cache['factory']
    if load:mounts={k:[p[:],r[:]] for k,(p,r) in factory.items()}
    for n in BAY:
        xyz(mounts[n][0]);xyz(mounts[n][1])
    def shell():
        inputs=(edit,tune,mounts if edit.get('trim') and edit['mode']=='Stock donor' else None)
        if cache.get('shell_key')!=inputs:
            cache['shell']=mesh(files,edit,mounts,body,hood,vehicle)
            cache['shell_key']=deepcopy(inputs)
        return cache['shell']
    x,y,z=target['center'];a,b,h=target['size']
    scale=min(720/(a if side else b),405/(h if side else a))
    def screen(pos):
        u,v,w=pos
        return [460+scale*(u-x),280-scale*(w-z-h/2)] if side else [460+scale*(v-y),280-scale*(u-x)]
    key=BAY[selected]
    note=''
    if click:
        u,v=click
        anchor=factory[key][0]
        ax,ay=screen(anchor)
        if snap and hypot(u-ax,v-ay)<16:
            mounts[key][0]=anchor[:]
            note='Snapped to fitted '+edit['donor']+' mount'
        else:
            p=mounts[key][0][:]
            if side:p[0],p[2]=x+(u-460)/scale,z+h/2+(280-v)/scale
            else:
                p[0],p[1]=x+(280-v)/scale,y+(u-460)/scale
                if snap:
                    hit=sample({2:shell()},'Hood',[p[0]],[p[1]])
                    if hit:
                        p[2]=hit[0,0]
                        note='Snapped to bay surface'
            mounts[key][0]=xyz([round(q,2) for q in p])
            if not note:note='Moved in view plane'
    faces=shell()
    analysis=(edit,tune,mounts,show,engine)
    if cache.get('analysis')!=analysis:
        items=[component(files,label,mounts[n]) if flag else [] for label,n,flag in zip([engine,'Battery','Radiator'],BAY,show)]
        cache['check']=check(body,hood,edit,mounts,faces,items)
        cache['items']=items
        cache['views']={}
        cache['analysis']=deepcopy(analysis)
    limits,gaps,overlap,hits=cache['check']
    rows=cache['views'].get(side)
    def draw(f,layer):
        points=[v[0] for v in f]
        if layer==0:
            if not side and min(p[2] for p in points)>z+h+2:return
            if side and min(p[1] for p in points)<y-2:return
        pts=[screen(p) for p in points]
        if any(max(p[i] for p in pts)<0 or min(p[i] for p in pts)>limit for i,limit in enumerate((920,560))):return
        n=f[0][1]
        c=int(35+min(1,abs(.45*n[0]-.3*n[1]+.72*n[2]))*48)
        color=('#%02x%02x%02x'%(c,c+12,c+16) if layer==0 else
               '#%02x%02x%02x'%(c-10,c+84,c+68) if layer==1 else '#efaa58')
        if layer>=3:
            base=COLORS[layer-3]
            color='#'+''.join('%02x'%int(int(base[i:i+2],16)*(.4+c/140)) for i in (1,3,5))
        rows.append([min(layer,2),round(sum(-p[1] if side else p[2] for p in points),2),color,
                     [round(t,1) for pt in pts for t in pt]])
    if rows is None:
        rows=[]
        for group in body.values():
            for f in group:draw(f,0)
        for f in faces:draw(f,1)
        if side and hood:
            for group in hood.values():
                for f in group:draw(f,2)
        for i,group in enumerate(cache['items']):
            for f in group:draw(f,3+i)
        rows.sort(key=lambda row:row[:2])
        cache['views'][side]=rows
    def fmt(n):return '—' if n is None else '%g'%n
    report=limits+' · cm\n'+'   '.join(k+' '+fmt(v) for k,v in zip(['Bay',*NAMES],gaps))
    if any(g is not None and g<0 for g in gaps):report+='\nCheck negative gaps before export.'
    if overlap:report+='\nPossible overlap · '+', '.join(overlap)
    if edit['adaptive'] and edit.get('wells',True):
        wheel=front_trim.sweep(files,vehicle or {},edit)
        report+='\nSteering ±%g° · compression %g cm'%wheel[-2:]
        peak=wheel[2]+wheel[4]+wheel[7]
        fender=sample(body,'Hood',[wheel[0]],[wheel[1]-wheel[3],wheel[1]+wheel[3]])
        if peak>min(fender.values(),default=actual[2][1]):
            report+=' · check tire height at full compression'
        for name,fs in zip(NAMES,cache['items']):
            clash=[]
            for f in fs:
                for (u,v,w),_,_ in f:
                    reach=front_trim.reach(wheel,u,w)
                    if reach and abs(abs(v-wheel[1])-wheel[3])<reach:clash.append((u,v,w))
                if len(clash)>12:break
            if clash:
                report+=' · tire / '+name
                hits=hits+clash
    if not note:note='Gold ring = fitted mount. Drag or click to move.'
    if hits:note+=' Red = possible clipping.'
    pins=[[name,*screen(mounts[n][0])] for name,n in zip(NAMES,BAY)]
    corners=[screen([p,q,r]) for p in actual[0] for q in actual[1] for r in actual[2]]
    rect=[min(a) for a in zip(*corners)]+[max(a) for a in zip(*corners)]
    return dict(hits=[screen(p) for p in hits],edit=edit,mounts=mounts,pins=pins,ring=screen(factory[key][0]),rect=rect,rows=rows,
                modes=MODES,axes=AXES,donors=list(BASES),keys=BAY,report=report,note=note,count=len(faces))
