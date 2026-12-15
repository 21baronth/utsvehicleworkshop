"""Stock-derived mounting layouts, panel fitting and UV-preserving body cuts."""
from panels import backing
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

def cut(body,part,outline,hinge,depth=25):
    top=part=='Hood';rear=part=='DoorTrunk'
    i,j=(0,1) if top else (1,2) if rear else (0,2)
    # Exclude the cabin and far skin beyond the hinge's inward reach.
    if not 0<depth<=500:raise ValueError('Set a cut depth between 0 and 500 cm')
    axis,direction=(2,1) if top else (0,-1) if rear else (1,1 if part.endswith('Right') else -1)
    panel=defaultdict(list)
    for piece,sign in convex_pieces(outline):
        planes=[lambda p:direction*(p[axis]-hinge[axis])+depth]
        for (x,y),(u,v) in zip(piece,piece[1:]+piece[:1]):
            planes.append(lambda p,x=x,y=y,u=u,v=v:sign*((u-x)*(p[j]-y)-(v-y)*(p[i]-x)))
        rest=defaultdict(list)
        for slot,tris in body.items():
            for tri in tris:
                if any(all(test(v[0])<0 for v in tri) for test in planes):
                    rest[slot].append(tri)
                    continue
                poly=list(tri)
                for plane in planes:
                    if not poly:break
                    if all(plane(v[0])>=0 for v in poly):continue
                    poly,off=split(poly,plane)
                    rest[slot].extend(fan(off))
                if poly:
                    dest=slot if slot in (0,99) or (slot==1 and not top) else 0
                    local=[(tuple(sub(p,hinge)),n,uv) for p,n,uv in poly]
                    panel[dest].extend(fan(local))
        body=rest
    if not any(panel.values()) or not any(rest.values()):raise ValueError('Outline must select part of the body')
    return {k:v for k,v in rest.items() if v},{k:v for k,v in panel.items() if v}

def fit_parts(files,orig,groups,s,anchors,rotate,separated=None):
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
        scale=[(stock['wheelbase']+s.get('Wheelbase',0))/wb,(stock['track']+s.get('Track',0))/track,1]
        origin=[stock['center'][0],stock['center'][1],stock['center'][2]+s.get('Height',0)]
        shift=[a-sum(b)*c/4 for a,b,c in zip(origin,(x,y,z),scale)]
        groups['Body']=transform(groups['Body'],scale,[0]*3,shift,rotate)
        for key in separated:
            if key!='Wheel':separated[key]=transform(separated[key],scale,[0]*3,shift,rotate)
    elif factor!=[1,1,1]:
        groups['Body']=transform(groups.get('Body',orig['Body']),factor,[0]*3,[0]*3,rotate)
    for part in anchors:
        if part=='Windshield':continue
        item=spec.get(part,{})
        auto=separated and part in separated and part not in groups and not item.get('source')
        if auto:
            hinge=s['sockets'][anchors[part]]
            groups[part]=transform(separated[part],[1]*3 if s.get('align') else factor,[0]*3,[-x for x in hinge],rotate)
        if 'outline' in item:
            if not imported:raise ValueError('Import a body to trace a panel')
            groups['Body'],groups[part]=cut(groups['Body'],part,item['outline'],item['pivot'],item.get('depth',25))
            groups[part]=backing(groups[part],part,item.get('thickness',0))
        elif item.get('source'):
            key=item['source']
            groups[part]=orig[part] if key=='Hamster' else files.panel(key,part)
        if item or factor!=[1,1,1]:
            scale=[a*b/100 for a,b in zip(item.get('size',[100]*3),[1]*3 if auto or 'outline' in item else factor)]
            groups[part]=transform(groups.get(part,orig[part]),scale,item.get('angles',[0]*3),item.get('shift',[0]*3),rotate)
    if separated and 'Windshield' in separated and 'Windshield' not in groups:
        pivot=s['sockets'][anchors['Windshield']]
        glass=transform(separated['Windshield'],[1]*3 if s.get('align') else factor,[0]*3,[-x for x in pivot],rotate)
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
