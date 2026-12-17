"""Container brackets. Positions are local to the mounting mesh, in cm."""
import math
import struct
from copy import deepcopy
from Build_SIERRA import (sockets, read_vector, export_bytes, property_list, property_tag,
                          vector_tag, replace_export, EXPORT_RECORD_SIZE)
from CookedEdits import add_imports, clone_owned_exports, CORE, ENGINE
from fitting import package, inactive_doors, SIDE_DOORS
from assembly import mesh_box

NAMES = tuple('socHolder'+(str(i) if i>1 else '') for i in range(1,11))
OWNERS = ('Body',*SIDE_DOORS,'DoorTrunk')
SIDES = {'Left':0,'Right':180,'Front':90,'Rear':-90}
KINDS = ('Gasoline','Oil','Water')
PRESETS = ('Pickup','Car','Van','Camper','Truck')
ZERO = (0,0,0)


def stock(files, settings):
    """Import old projects on demand, retaining per-mesh names and inclinations."""
    if 'holders' in settings:
        return deepcopy(settings['holders'])
    off = set(settings.get('omittedSockets',()))
    rows = []
    for part in ('Body','DoorTrunk'):
        if part in inactive_doors(settings):continue
        if part=='DoorTrunk' and (settings.get('uprightHolders') or off.issuperset(NAMES[:4])):continue
        pkg = package(files,'SM_Car_Hamster_'+part)[1]
        for name,_,data in sockets(pkg):
            if name not in NAMES or (part=='Body' and name in off):continue
            xyz = read_vector(pkg,data,'RelativeLocation')
            rot = read_vector(pkg,data,'RelativeRotation','Rotator') or ZERO
            if part=='Body':
                xyz = settings.get('sockets',{}).get(name,xyz)
                if settings.get('uprightHolders'):rot=(0,rot[1],0)
                rot = settings.get('rotations',{}).get(name,rot)
            side = min(SIDES,key=lambda k:abs((SIDES[k]-rot[1]+180)%360-180))
            rows.append(dict(name=name,part=part,pos=list(xyz),rot=list(rot),side=side,
                             upright=not (rot[0] or rot[2]),kind=KINDS[0]))
    return rows


def validate(rows):
    if not isinstance(rows,list) or len(rows)>10:raise ValueError('Choose 0 to 10 holders.')
    seen = set()
    for r in rows:
        if (not isinstance(r,dict) or r.get('name') not in NAMES or r.get('part') not in OWNERS
            or r.get('side') not in (*SIDES,'Custom') or r.get('kind') not in KINDS):
            raise ValueError('Invalid holder settings.')
        key = r['part'],r['name']
        if key in seen:raise ValueError('Each holder on a panel must have a unique socket.')
        seen.add(key)
        for field in ('pos','rot'):
            v = r.get(field)
            if not isinstance(v,list) or len(v)!=3 or not all(
                    type(x) in (float,int) and math.isfinite(x) and abs(x)<=100000 for x in v):
                raise ValueError('Enter three finite numbers for each holder position and rotation.')


def for_export(files,settings):
    rows = stock(files,settings)
    validate(rows)
    result = {}
    for row in rows:
        if row['part'] in inactive_doors(settings):
            raise ValueError('Move or remove the holder on the disabled panel in Holder Manager.')
        result.setdefault(row['part'],[]).append(row)
    return result


def write_mesh(files,pkg,label,rows):
    """Keep Unreal's tagged and native socket lists identical, including empty lists."""
    existing = {n:(start,d) for n,start,d in sockets(pkg) if n in NAMES}
    if not existing and not rows:return
    wanted = {r['name']:r for r in rows}
    for name in existing.keys() & wanted.keys():
        start,d = existing[name]
        tags = property_list(pkg,d)[0]
        for prop,key in [('RelativeLocation','pos'),('RelativeRotation','rot')]:
            struct.pack_into('<fff',pkg.exports,start+tags[prop].value,*wanted[name][key])
    extra = [r for r in rows if r['name'] not in existing]
    if not extra and set(existing)==set(wanted):return
    new_refs = []
    if extra:
        # Door meshes have no socket exports or class imports. Borrow the
        # verified socket record layout and rebuild all references locally.
        src = package(files,'SM_Car_Hamster_Body')[1]
        at = src.export_entry('StaticMeshSocket')[0]
        template = bytearray(src.header[at:at+EXPORT_RECORD_SIZE])
        cls,default = add_imports(pkg,[('Class',CORE,'StaticMeshSocket',ENGINE),
                                       ('StaticMeshSocket',ENGINE,'Default__StaticMeshSocket',ENGINE)])
        pkg.append_names(['Sockets','SocketName','NameProperty','ArrayProperty','ObjectProperty',
                          'RelativeLocation','RelativeRotation','StructProperty','Vector','Rotator',
                          *[r['name'] for r in extra]])
        owner = (pkg.export_entry(label)[0]-pkg.export_offset)//EXPORT_RECORD_SIZE+1
        struct.pack_into('<4i',template,0,cls,0,default,owner)
        struct.pack_into('<4i',template,88,0,0,2,1)
        clones = []
        for i,row in enumerate(extra,1):
            data = (property_tag(pkg,'SocketName','NameProperty',pkg.fname(row['name']))+
                    vector_tag(pkg,'RelativeLocation',row['pos'])+
                    property_tag(pkg,'RelativeRotation','StructProperty',struct.pack('<fff',*row['rot']),
                                 pkg.fname('Rotator')+bytes(16))+pkg.fname('None')+bytes(4))
            ref = pkg.export_count+i
            new_refs.append(ref)
            clones.append((ref,('StaticMeshSocket',ref),data))
        clone_owned_exports(pkg,owner,clones,new_refs,
                            {ref:(template,(cls,default,owner)) for ref in new_refs})
    mesh = export_bytes(pkg,label)
    props,end = property_list(pkg,mesh)
    tag = props.get('Sockets')
    # These specific cooked Hamster meshes store the native list after
    # the property terminator, GUID, strip flags, body and navigation refs.
    native = end+42
    prior = mesh[tag.value:tag.end] if tag else bytes(4)
    if mesh[native:native+len(prior)]!=prior or mesh[end:end+8]!=pkg.fname('None'):
        raise ValueError('Unexpected native socket table in '+label)
    labels = {start:n for n,start,_ in sockets(pkg)}
    refs = []
    for (ref,) in struct.iter_unpack('<i',prior[4:]):
        at = pkg.export_offset+(ref-1)*EXPORT_RECORD_SIZE
        offset = struct.unpack_from('<q',pkg.header,at+36)[0]-len(pkg.header)
        name = labels[offset]
        if name not in NAMES or name in wanted:refs.append(ref)
    refs.extend(new_refs)
    payload = struct.pack('<%di'%(len(refs)+1),len(refs),*refs)
    mesh[native:native+len(prior)] = payload
    entry = property_tag(pkg,'Sockets','ArrayProperty',payload,pkg.fname('ObjectProperty'))
    if tag:mesh[tag.start:tag.end] = entry
    else:mesh[end:end] = entry
    replace_export(pkg,label,mesh)


def preview(target,files,row):
    """Draw the actual stock bracket and its nested can. Neither is baked in."""
    from game_preview import mount
    model,color = {'Gasoline':('Gas','#ef7251'),'Oil':('Oil','#ecad44'),
                   'Water':('Water','#46bdd9')}[row['kind']]
    label = 'SM_Item_Holder_'+model+'Canister'
    mount(target,files,label,('#a4c0c2',),row['pos'],row['rot'])
    if row.get('empty'):return
    pkg = package(files.guide_assets,label)[1]
    _,_,d = next(sockets(pkg))
    child = (read_vector(pkg,d,'RelativeLocation'),
             read_vector(pkg,d,'RelativeRotation','Rotator') or ZERO,(1,1,1))
    can = 'SM_Item_'+model+'Canister'+('' if model=='Water' else '_Full')
    mount(target,files,can,(color,),row['pos'],row['rot'],child=child)


def offset(a,b,sign=1):
    return [x+sign*y for x,y in zip(a,b)]


def extent(points):
    return [(min(v),max(v)) for v in zip(*points)]


def contact(a,b):
    return all(x<v and u<y for (x,y),(u,v) in zip(a,b))


def plane(side):
    # Screen horizontal, vertical and depth axes, positive direction of depth
    return {'Left':(0,2,1,-1),'Right':(0,2,1,1),'Front':(1,2,0,1),
            'Rear':(1,2,0,-1),'Top':(0,1,2,1)}[side]


def outer(mesh,side,point):
    """Intersect a line through the marker with the chosen mesh in its local space."""
    i,j,k,sign = plane(side)
    best = None
    for faces in mesh.values():
        for face in faces:
            a,b,c = (v[0] for v in face)
            x,y = point[i]-a[i],point[j]-a[j]
            u,v = b[i]-a[i],b[j]-a[j]
            w,h = c[i]-a[i],c[j]-a[j]
            det = u*h-v*w
            if abs(det)<1e-7:continue
            m,n = (x*h-y*w)/det,(y*u-x*v)/det
            if min(m,n,1-m-n)<-1e-6:continue
            z = a[k]+m*(b[k]-a[k])+n*(c[k]-a[k])
            if best is None or sign*z>sign*best:best=z
    return best


def facing(row):
    if row['side']!='Custom':return row['side']
    return min(SIDES,key=lambda k:abs((SIDES[k]-row['rot'][1]+180)%360-180))


def place(row,mesh,strict=True):
    side = facing(row)
    hit = outer(mesh,side,row['pos'])
    if hit is None or (row['part']=='Body' and plane(side)[3]*hit<0):
        if strict:raise ValueError('No surface here. Move the marker over the selected panel.')
        return False
    _,_,k,sign = plane(side)
    # The mounting tabs extend about two cm behind the holder pivot.
    row['pos'][k] = round(hit+sign*2,4)
    return True


def free_name(rows):
    return next(n for n in NAMES if not any(r['name']==n for r in rows))


def layout(body,count,preset,fuel=None):
    if type(count)!=int or not 0<=count<=10:raise ValueError('Choose 0 to 10 holders.')
    if not count:return []
    (back,front),(left,right),(low,top) = mesh_box(body)
    # Use comparable proportions across scaled imports. Leave room for doors
    # at the front and keep the full can below the roof.
    a,b,height = {'Pickup':(.09,.39,.39),'Car':(.09,.31,.34),'Van':(.09,.64,.36),
                  'Camper':(.085,.62,.31),'Truck':(.08,.56,.41)}[preset]
    length = front-back
    z = low+max(16,min(top-low-40,(top-low)*height))
    rows = []
    for side,n in (('Left',(count+1)//2),('Right',count//2)):
        span = min(max(length*(b-a),(n-1)*47),max(0,length*(1-a)-24))
        if not n:continue
        # Prefer one continuous run of exterior metal. A ray through an open
        # door can otherwise land on the opposite interior wall.
        from panels import sample
        xs = [back+length*i/120 for i in range(121)]
        grid = sample(body,'DoorFront'+side,xs,[z])
        sign = plane(side)[3]
        spans = []
        begin = None
        for idx,u in enumerate(xs):
            hit = grid.get((idx,0))
            valid = (hit is not None and hit>sign*(left+right)/2+.29*(right-left)
                     and not (fuel and sign*fuel[1]>0 and abs(fuel[2]-z)<45 and abs(fuel[0]-u)<15))
            if valid and begin is None:begin=u
            if begin is not None and (not valid or idx==120):
                spans.append((begin+23,xs[idx if valid else idx-1]-23))
                begin=None
        start = back+max(23,length*a)
        runs = [(lo,hi) for lo,hi in spans if hi-lo>=45*(n-1)]
        if runs:
            lo,hi=min(runs,key=lambda r:abs((r[0]+r[1])/2-(start+span/2)))
            span=min(span,hi-lo)
            start=max(lo,min(hi-span,start))
        for j in range(n):
            x = start+span*(j/(n-1) if n>1 else .5)
            p = [x,left if side=='Left' else right,z]
            row = dict(name=free_name(rows),part='Body',side=side,kind='Gasoline',
                       pos=[round(v,3) for v in p],rot=[0,SIDES[side],0],upright=True)
            place(row,body,False)
            rows.append(row)
    return rows


class Manager:
    def __init__(self,files,groups,orig,s,anchors):
        self.files,self.s = files,s
        self.rows = stock(files,s)
        validate(self.rows)
        self.index,self.view,self.preset = 0,facing(self.rows[0]) if self.rows else 'Left','Camper'
        self.past,self.future = [],[]
        self.meshes = {p:groups.get(p,orig.get(p)) for p in (*OWNERS,'Hood')
                       if p not in inactive_doors(s) and (p in groups or p in orig)}
        self.pins = {p:s['sockets'][anchors[p]] for p in self.meshes if p!='Body'}
        self.pins['Body'] = ZERO
        self.backgrounds = {}
        self.graphics = {}
        self.warnings = None

    def pin(self,r):
        return self.pins.get(r['part'],ZERO)

    def world(self,r):
        return offset(self.pin(r),r['pos'])

    def location(self,r,p):
        r['pos'] = offset(p,self.pin(r),-1)

    def action(self,args):
        op = args.get('op','open')
        if op=='view':
            plane(args['value'])
            self.view=args['value']
            if self.rows and self.view!='Top' and facing(self.rows[self.index])!=self.view:
                self.index=next((i for i,r in enumerate(self.rows) if facing(r)==self.view),self.index)
        elif op in ('undo','redo'):
            a,b = (self.past,self.future) if op=='undo' else (self.future,self.past)
            if a:
                b.append((self.rows,self.index))
                self.rows,self.index = a.pop()
                self.warnings = None
        elif op=='select':
            self.index = args['value']
            if self.view!='Top':self.view = facing(self.rows[self.index])
        elif op=='check':
            self.warnings = self.check()
        elif op!='open':
            old = self.rows,self.index
            self.rows=deepcopy(self.rows)
            try:
                self.edit(op,args)
                validate(self.rows)
            except Exception:
                self.rows,self.index=old
                raise
            if self.rows!=old[0]:
                self.past.append(old)
                del self.past[:-32]
                self.future.clear()
                self.warnings=None
            if self.rows and op in ('mirror','side','owner','layout','count','remove') and self.view!='Top':
                self.view = facing(self.rows[self.index])
        return self.render()

    def edit(self,op,args):
        rows = self.rows
        value = args.get('value')
        if op in ('layout','count'):
            preset = args.get('preset',self.preset)
            if preset not in PRESETS:raise ValueError('Choose a vehicle layout.')
            proposed = layout(self.meshes['Body'],value,preset,self.s['sockets'].get('socFuelCap'))
            self.preset = preset
            if op=='layout' or not rows:
                self.rows,self.index = proposed,0
            elif value<len(rows):
                del rows[value:]
                self.index=max(0,min(self.index,value-1))
            else:
                while len(rows)<value:
                    candidate=max(proposed,key=lambda x:min(math.dist(x['pos'],self.world(y)) for y in rows))
                    proposed.remove(candidate)
                    candidate['name']=free_name(rows)
                    rows.append(candidate)
                    self.index=len(rows)-1
            return
        if not rows:raise ValueError('Add a holder first.')
        if op=='move':self.index=args.get('index',self.index)
        r = rows[self.index]
        if op=='remove':
            rows.pop(self.index)
            self.index=max(0,min(len(rows)-1,self.index))
            return
        if op=='mirror':
            if len(rows)>=10:raise ValueError('Remove a holder before mirroring. Maximum 10.')
            p=self.world(r)
            p[1]*=-1
            twin=deepcopy(r)
            part=r['part']
            if part in SIDE_DOORS:
                part=part.replace('Left','Right') if part.endswith('Left') else part.replace('Right','Left')
            if part not in self.meshes:raise ValueError('The opposite door is disabled.')
            twin.update(part=part,name=free_name(rows),side={'Left':'Right','Right':'Left'}.get(r['side'],r['side']))
            pitch,yaw,roll=r['rot']
            twin['rot']=[-pitch,(180-yaw)%360,roll]
            self.location(twin,p)
            place(twin,self.meshes[part],False)
            self.index=len(rows)
            rows.append(twin)
            return
        if op=='owner':
            if value not in self.meshes or value not in OWNERS:raise ValueError('Choose an enabled panel.')
            if value!=r['part']:
                r['part']=value
                if any(x is not r and x['name']==r['name'] and x['part']==value for x in rows):
                    r['name']=free_name(rows)
                r['pos']=[(u+v)/2 for u,v in mesh_box(self.meshes[value])]
                if value!='Body':
                    r['side']='Rear' if value=='DoorTrunk' else 'Left' if value.endswith('Left') else 'Right'
                    r['rot']=[0,SIDES[r['side']],0]
                place(r,self.meshes[value],False)
            return
        if op=='straighten':
            for x in rows:
                x['rot']=[0,x['rot'][1],0]
                x['upright']=True
            return
        if r['part'] not in self.meshes:raise ValueError('Choose an enabled panel or remove this holder.')
        mesh=self.meshes[r['part']]
        if op=='pos':self.location(r,value)
        elif op=='move':
            p=self.world(r)
            i,j,_,_=plane(self.view)
            p[i],p[j]=self.unproject(*value)
            self.location(r,p)
            if args.get('snap') and self.view!='Top':place(r,mesh)
        elif op=='side':
            if value in SIDES:
                previous=facing(r)
                r['rot']=[0,SIDES[value],0]
                if plane(value)[0]!=plane(previous)[0]:
                    i,_,_,_=plane(value)
                    r['pos'][i]=sum(mesh_box(mesh)[i])/2
            r['side']=value
            place(r,mesh,False)
        elif op=='kind':r['kind']=value
        elif op=='empty':r['empty']=bool(value)
        elif op=='rot':
            r['rot']=value
            if r['upright']:r['rot'][0]=r['rot'][2]=0
            r['side']='Custom'
        elif op=='upright':
            r['upright']=bool(value)
            if value:r['rot']=[0,r['rot'][1],0]
        elif op=='snap':place(r,mesh)
        elif op=='distribute':
            same=[x for x in rows if x['part']==r['part'] and facing(x)==facing(r)]
            axis=plane(facing(r))[0]
            same.sort(key=lambda x:x['pos'][axis])
            if len(same)<2:raise ValueError('Add two holders to the same face of this panel.')
            a,b=mesh_box(mesh)[axis]
            start,end=same[0]['pos'][axis],same[-1]['pos'][axis]
            if len(same)==2 or end-start<45*(len(same)-1):start,end=a+23,b-23
            if end-start<43.4*(len(same)-1):raise ValueError('This face is too short for that many brackets.')
            for j,x in enumerate(same):
                x['pos'][axis]=start+(end-start)*j/(len(same)-1)
                x['pos'][2]=r['pos'][2]
                place(x,mesh)
        else:raise ValueError('Unknown holder edit.')


    def graphic(self,r):
        key=(r['kind'],r.get('empty',False),tuple(r['rot']))
        if key not in self.graphics:
            if len(self.graphics)>48:self.graphics.clear()
            target={}
            preview(target,self.files,dict(r,pos=ZERO))
            faces=[(slot,[v[0] for v in face]) for slot,ts in target.items() for face in ts]
            if not faces:raise ValueError('Holder mesh unavailable. Check the original game PAK.')
            self.graphics[key]=(faces,extent(p for _,tri in faces for p in tri))
        return self.graphics[key]

    def check(self):
        from cw.collision_core import quaternion,rotate
        from motion import swings,angle
        from tire_fit import specification
        from itertools import product
        issues=[]
        motion=swings(self.s,self.meshes)
        wheels={}
        if getattr(self.files,'tires',None):
            spec=specification(self.files,self.s)
            radius=spec['radius']
            for name,(x,y,z) in spec['centers'].items():
                reach=spec['half']+(radius*abs(math.sin(math.radians(spec['angle']))) if name.startswith('F') else 0)
                wheels[name]=[(x-radius,x+radius),(y-reach,y+reach),
                              (z-radius-spec.get('droop',10),z+radius+spec['travel'])]
        panel_points={p:list(product(*mesh_box(m))) for p,m in self.meshes.items() if p in motion}
        boxes=[]
        for i,r in enumerate(self.rows,1):
            p=r['part']
            if p not in self.meshes:
                issues.append(f'#{i} is on a disabled panel. Reassign or remove it.')
                continue
            axis=plane(facing(r))[2]
            z=outer(self.meshes[p],facing(r),r['pos'])
            if z is None or abs(z-r['pos'][axis])>6 or (p=='Body' and plane(facing(r))[3]*z<0):
                issues.append(f'#{i} may be off the surface. Check the mount.')
            fuel=self.s['sockets'].get('socFuelCap')
            if fuel and math.dist(fuel,self.world(r))<37:issues.append(f'#{i} may block fuel access.')
            points=[offset(q,r['pos']) for q in product(*self.graphic(r)[1])]
            boxes.append((i,p,points))
        found=set()
        for t in range(0,101,10):
            def region(part,points):
                pivot=self.pins[part]
                if part not in motion or t==0:return extent(offset(v,pivot) for v in points)
                q=quaternion(angle(part,t,motion))
                return extent(offset(rotate(v,q),pivot) for v in points)
            panels={p:region(p,points) for p,points in panel_points.items()}
            prior=[]
            for i,part,points in boxes:
                box=region(part,points)
                targets=[*prior,*[(p,b) for p,b in panels.items() if p!=part],
                         *[(k+' tire',b) for k,b in wheels.items()]]
                for name,target in targets:
                    if (i,name) not in found and contact(box,target):
                        issues.append(f'#{i} may touch {name} at {t}% open.')
                        found.add((i,name))
                prior.append(('#'+str(i),box))
        return issues

    def render(self):
        from base64 import b64encode
        from depth_view import render_pixels,png
        w,h=800,450
        i,j,k,sign=plane(self.view)
        bounds=mesh_box(self.meshes['Body'])
        scale=min((w-96)/(bounds[i][1]-bounds[i][0]+35),(h-78)/(bounds[j][1]-bounds[j][0]+65))
        self.scale=scale
        cx,cy=sum(bounds[i])/2,sum(bounds[j])/2
        horizontal=-1 if self.view in ('Right','Front') else 1
        def project(p):
            return w/2+(p[i]-cx)*scale*horizontal,h/2-(p[j]-cy)*scale,-sign*p[k]
        self.unproject=lambda x,y:(cx+(x-w/2)/scale*horizontal,cy-(y-h/2)/scale)
        def encode(scene,fn,width,height):
            pixels=render_pixels(scene,fn,width,height)
            return b64encode(png(pixels,width,height)).decode('ascii')
        if self.view not in self.backgrounds:
            scene=[]
            for p,mesh in self.meshes.items():
                for slot,faces in mesh.items():
                    color='#50828c' if slot==1 else '#72828c' if p=='Body' else '#ac9776'
                    scene.extend((color,[offset(v[0],self.pins[p]) for v in tri]) for tri in faces)
            self.backgrounds[self.view]=encode(scene,project,w,h)
        marks=[]
        images={}
        for n,r in enumerate(self.rows):
            side=facing(r)
            if self.view!='Top' and side!=self.view:continue
            x,y,_=project(self.world(r))
            key=str((side,r['kind'],r['rot'],r.get('empty',False)))
            if key not in images:
                faces,bb=self.graphic(r)
                size=2*min(400,math.ceil(2+scale*max(abs(x) for a in bb for x in a)))
                def sprite(p):
                    return size/2+p[i]*scale*horizontal,size/2-p[j]*scale,-sign*p[k]
                images[key]=encode(faces,sprite,size,size)
            marks.append([n,x,y,key])
        return dict(rows=self.rows,index=self.index,view=self.view,preset=self.preset,
                    owners=[p for p in OWNERS if p in self.meshes],marks=marks,images=images,
                    background=self.backgrounds[self.view],undo=bool(self.past),redo=bool(self.future),
                    issues=self.warnings,position=self.world(self.rows[self.index]) if self.rows else [])
