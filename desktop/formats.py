import json,struct,io,zlib,math
from pathlib import Path
def triangles(points,uv,ids,material,tex=None):
    for i in range(1,len(ids)-1):
        a=(0,i,i+1)
        yield material,tuple(points[ids[j]] for j in a),tuple(uv[j] for j in a) if uv else None
def classify(name):
    import re
    token=re.sub('[^A-Z0-9]+','_',name.upper()).strip('_')
    token=re.sub(r'_(?:CUBE|CIRCLE|PLANE|MESH|TORUS)(?:_|$).*','',token)
    token=re.sub(r'_\d{3}$','',token)
    if re.match(r'^(WHEEL|TYRE|TIRE|RIM)(?:_|[0-9]|$)',token):return 'Wheel'
    if token in ('WINDSHIELD','WINDSCREEN','FRONT_GLASS','WINDOW_F','WIN_F'):return 'Windshield'
    if token in ('HOOD','BONNET','CAR_HOOD'):return 'Hood'
    if token.startswith('DOOR_TYPE') and token.endswith(('LEFT','RIGHT')):
        return 'DoorFront'+token.split('_')[-1].title()
    if token in ('DOOR_BACK','DOOR_B','WIN_B','TRUNK','HATCH','TAILGATE','BOOTLID','DOORTRUNK','TRUNK_DOOR'):return 'DoorTrunk'
    if any(x in token for x in ('DOOR','WINDOW','WIN_')):
        key=re.sub('WINDOW|DOOR|WIN|_','',token).replace('LEFT','L').replace('RIGHT','R')
        key=key.replace('FRONT','F').replace('REAR','B').replace('BACK','B')
        if key in ('L','LD','FL','LF','L1','1L'):return 'DoorFrontLeft'
        if key in ('R','RD','FR','RF','R1','1R'):return 'DoorFrontRight'
        if key in ('RL','BL','LB','L2','2L'):return 'DoorRearLeft'
        if key in ('RR','BR','RB','R2','2R'):return 'DoorRearRight'
    return group_part(name)

def group_part(name):
    import re
    token=name.upper().split('.')[0]
    if re.match(r'^(WHEEL|TYRE|TIRE|RIM)(_|$|[0-9])',token):return 'Wheel'
    numbered=re.match(r'^(?:WIN_)?DOOR_([LR])([12])(?:_|$)',token)
    if numbered:
        side,row=numbered.groups()
        return 'Door'+('Front' if row=='1' else 'Rear')+('Left' if side=='L' else 'Right')
    if re.match(r'^(?:DOOR|WIN)_B(?:_|$)',token):return 'DoorTrunk'
    if token in ('HOOD','BONNET'):return 'Hood'
    if token in ('TRUNK','HATCH','TAILGATE'):return 'DoorTrunk'
    m=re.match(r'^(?:DOOR|WIN|WINDOW)[_-]?(FL|FR|BL|BR|RL|RR)(?:_|$)',token)
    if m:
        a,b=m[1]
        return 'Door'+('Front' if a=='F' else 'Rear')+('Left' if b=='L' else 'Right')
    return 'Body'

def objread(path,named=False):
    group='Body';label='Body';index=0
    pts=[];uv=[];mat='paint'
    for line in path.read_text(encoding='utf-8-sig',errors='replace').splitlines():
        w=line.split('#')[0].split()
        if not w:continue
        if named and w[0] in ('o','g') and len(w)>1:
            index+=1
            label=' '.join(w[1:])
            group=classify(label) if named in ('assembly','objects') else group_part(w[1])
        if w[0]=='v':pts.append(tuple(map(float,w[1:4])))
        if w[0]=='vt':uv.append((float(w[1]),1-float(w[2])))
        if w[0]=='usemtl':mat=' '.join(w[1:]).lower()
        if w[0]=='f':
            def idx(s):
                k=int(s)
                if not k:raise ValueError('Invalid OBJ index')
                return k-1 if k>0 else k
            f=[v.split('/') for v in w[1:]]
            tex=[uv[idx(v[1])] for v in f] if all(len(v)>1 and v[1] for v in f) else None
            material='glass' if named and mat in ('window','windows') else mat
            tag=(group,material) if named else material
            if named in ('objects','surfaces'):tag=(index,label,group,material)
            yield from triangles(pts,tex,[idx(v[0]) for v in f],tag)
def glb_names(g):
    used=set()
    for i,m in enumerate(g.get('materials',[])):
        name=(m.get('name') or 'material '+str(i+1)).lower()
        while name in used:name+=' #'+str(i+1)
        used.add(name)
        yield name

def glb(path,named=False):
    data=path.read_bytes()
    if struct.unpack_from('<4sII',data)!=(b'glTF',2,len(data)):raise ValueError('Use GLB 2.0')
    n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n]);binary=data[28+n:]
    names=list(glb_names(g))
    def acc(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        if 'sparse' in a or v['buffer']!=0:raise ValueError('Use an embedded dense GLB')
        fmt=struct.Struct('<'+{5121:'B',5123:'H',5125:'I',5126:'f'}[a['componentType']]*{'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']])
        if a['count']>1000000:raise ValueError('Reduce mesh size')
        start=v.get('byteOffset',0)+a.get('byteOffset',0)
        rows=[fmt.unpack_from(binary,start+i*v.get('byteStride',fmt.size)) for i in range(a['count'])]
        if a.get('normalized') and a['componentType'] in (5121,5123):
            k=255 if a['componentType']==5121 else 65535
            return [tuple(v/k for v in row) for row in rows]
        return rows
    def node(i,parent,seen,inherited="Body",branch=()):
        if i in seen:raise ValueError('Cycle in GLB')
        o=g['nodes'][i];m=o.get('matrix')
        branch=branch+(i,)
        part=classify(o.get('name','')) if named else 'Body'
        if named and part=='Body' and 'mesh' in o:part=classify(g['meshes'][o['mesh']].get('name',''))
        if part=='Body':part=inherited
        def tr(p):
            if m:return parent(tuple(m[j+12]+sum(m[4*k+j]*p[k] for k in range(3)) for j in range(3)))
            a,b,c=[u*v for u,v in zip(p,o.get('scale',[1]*3))]
            x,y,z,w=o.get('rotation',[0,0,0,1]);l,h,r=2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a)
            return parent(tuple(u+v for u,v in zip((a+w*l+y*r-z*h,b+w*h+z*l-x*r,c+w*r+x*h-y*l),o.get('translation',[0]*3))))
        if 'mesh' in o:
            for q in g['meshes'][o['mesh']]['primitives']:
                if q.get('mode',4)!=4:raise ValueError('Triangulate the GLB first')
                attr=q['attributes'];pts=list(map(tr,acc(attr['POSITION'])))
                info=g['materials'][q['material']] if 'material' in q else {}
                tex=info.get('pbrMetallicRoughness',{}).get('baseColorTexture',{})
                transform=tex.get('extensions',{}).get('KHR_texture_transform',{})
                channel='TEXCOORD_'+str(transform.get('texCoord',tex.get('texCoord',0)))
                uv=acc(attr[channel]) if channel in attr else None
                if uv and transform:
                    dx,dy=transform.get('offset',(0,0))
                    sx,sy=transform.get('scale',(1,1))
                    angle=transform.get('rotation',0)
                    c,s=math.cos(angle),math.sin(angle)
                    uv=[(dx+c*sx*u-s*sy*v,dy+s*sx*u+c*sy*v) for u,v in uv]
                ids=[j[0] for j in acc(q['indices'])] if 'indices' in q else list(range(len(pts)))
                mat=names[q['material']] if 'material' in q else 'paint'
                if named:mat=(part,'glass' if mat in ('window','windows') else mat)
                if named in ('objects','surfaces'):
                    label=o.get('name') or g['meshes'][o['mesh']].get('name') or 'Node '+str(i)
                    mat=(branch,label,*mat)
                for j in range(0,len(ids),3):
                    f=ids[j:j+3];yield mat,tuple(pts[k] for k in f),tuple(uv[k] for k in f) if uv else None
        for child in o.get('children',[]):yield from node(child,tr,seen|{i},part,branch)
    for i in g['scenes'][g.get('scene',0)]['nodes']:yield from node(i,lambda p:p,set())
def fbx_uv(entries):
    """Resolve the primary UV set for one geometry, independent of node order."""
    sets={}
    primary=None
    for kind,data in entries:
        if kind=='LayerElementUV':
            index,fields=data
            values=dict(fields)
            if values.get('UV'):sets[index]=values
        elif kind=='Layer' and data[0]==0:
            for name,fields in data[1]:
                if name!='LayerElement':continue
                link=dict(fields)
                if link.get('Type')=='LayerElementUV':
                    primary=link.get('TypedIndex')
                    break
    if not sets:return None
    # Layer zero can point to a nonzero typed index. Some writers omit
    # the Layer table entirely. Prefer channel zero in those files.
    layer=sets.get(primary) or sets.get(0) or next(iter(sets.values()))
    coords=layer['UV']
    if len(coords)%2:raise ValueError('Incomplete FBX UV pair')
    mapping=layer.get('MappingInformationType','ByPolygonVertex')
    indices=layer.get('UVIndex')
    reference=layer.get('ReferenceInformationType','IndexToDirect' if indices else 'Direct')
    if reference=='Direct':indices=None
    elif reference not in ('IndexToDirect','Index') or indices is None:
        raise ValueError('Unsupported or missing FBX UV references')
    if mapping not in ('ByPolygonVertex','ByVertice','ByVertex','ByControlPoint','ByPolygon','AllSame'):
        raise ValueError('Unsupported FBX UV mapping: '+str(mapping))

    def lookup(corner,vertex,polygon):
        if mapping=='ByPolygonVertex':i=corner
        elif mapping=='ByPolygon':i=polygon
        elif mapping=='AllSame':i=0
        else:i=vertex
        if indices is not None:
            if i>=len(indices):raise ValueError('Incomplete FBX UV index array')
            i=indices[i]
        if not isinstance(i,int) or i<0 or 2*i+1>=len(coords):
            raise ValueError('FBX UV index outside the primary layer')
        u,v=coords[2*i:2*i+2]
        if not math.isfinite(u) or not math.isfinite(v):raise ValueError('Non-finite FBX UV')
        return u,1-v
    return lookup


def fbx_tree(path):
    s=io.BytesIO(path.read_bytes())
    if not s.read(23).startswith(b'Kaydara FBX Binary'):raise ValueError('Use binary FBX with baked transforms')
    def read(fmt):
        f=struct.Struct('<'+fmt);return f.unpack(s.read(f.size))
    wide=read('I')[0]>=7500
    def prop():
        kind=s.read(1).decode()
        if kind in ('S','R'):
            length=read('I')[0]
            if kind=='R' and length<=32*1024*1024:return s.read(length)
            if length>1024*1024:raise ValueError('Oversized FBX property')
            return s.read(length).split(bytes(1))[0].decode('utf8','replace')
        return read({'L':'q','I':'i','D':'d','F':'f','C':'?','Y':'h'}[kind])[0]
    def nodes(end,parent=None):
        while s.tell()<end:
            stop,n,size,l=read('QQQB' if wide else 'IIIB')
            if not stop:return
            if stop<=s.tell() or stop>end:raise ValueError('Bad FBX node')
            name=s.read(l).decode('ascii');limit=s.tell()+size
            if name in ('Vertices','PolygonVertexIndex','UV','UVIndex','Materials'):
                kind=s.read(1).decode();count,enc,packed=read('III')
                if count>3000000 or kind not in 'idfl':raise ValueError('Unsupported FBX array')
                block=s.read(packed)
                if enc:block=zlib.decompressobj().decompress(block,count*8+1)
                value=struct.unpack('<'+str(count)+('q' if kind=='l' else kind),block)
            elif ((parent=='Geometry' and name in ('Layer','LayerElementUV','LayerElementMaterial'))
                  or (parent in ('LayerElementUV','LayerElementMaterial') and name in ('MappingInformationType','ReferenceInformationType'))
                  or name in ('FileName','Filename','RelativeFilename','Content')
                  or (parent=='LayerElement' and name in ('Type','TypedIndex'))):
                if n>1 or limit>stop:raise ValueError('Invalid FBX layer property')
                value=prop() if n else None
            elif name in ('Geometry','Model','C','P','Texture','Video','Material'):
                if n>64 or limit>stop:raise ValueError('Unsupported FBX properties')
                value=[prop() for _ in range(n)]
            else:value=None
            s.seek(limit)
            if (parent=='Geometry' and name in ('Layer','LayerElementUV','LayerElementMaterial')) or name in ('Model','Geometry','Texture','Video','Material'):
                value=(value,list(nodes(stop,name)))
            elif name in ('Objects','Geometry','LayerElement') or name in ('Connections','Properties70'):
                value=list(nodes(stop,name))
            s.seek(stop);yield name,value
    return dict(nodes(path.stat().st_size))

def fbx_names(tree):
    used=set()
    for typ,data in tree.get('Objects',[]):
        if typ!='Material':continue
        meta,fields=data
        name=meta[1].lower() or 'material '+str(meta[0])
        while name in used:name+=' #'+str(meta[0])
        used.add(name)
        yield meta[0],name

def fbx(path,named=False):
    tree=fbx_tree(path)
    names=dict(fbx_names(tree))
    links={}
    for k,c in tree.get('Connections',[]):
        if k=='C' and len(c)>=3 and c[0]=='OO' and c[1] in names:
            links.setdefault(c[2],[]).append(names[c[1]])
    parents={c[1]:c[2] for k,c in (tree.get('Connections') or []) if k=='C' and len(c)>=3 and c[0]=='OO'}
    models={}
    if named:
        for typ,data in tree.get('Objects',[]):
            if typ!='Model':continue
            meta,entries=data
            props={v[0]:v[4:] for k,v in dict(entries).get('Properties70',[]) if k=='P' and len(v)>4}
            models[meta[0]]=meta[1],props
    for name,objects in tree.items():
        if name!='Objects':continue
        for k,entries in objects:
            if k!='Geometry':continue
            meta,entries=entries
            g=dict(entries)
            if 'PolygonVertexIndex' not in g:continue
            v=g['Vertices'];pts=list(zip(v[::3],v[1::3],v[2::3]))
            slots=links.get(parents.get(meta[0]),['paint'])
            layer=dict(g.get('LayerElementMaterial',(0,[]))[1])
            indices=layer.get('Materials',())
            per_face=layer.get('MappingInformationType')=='ByPolygon'
            if named:
                current=parents.get(meta[0]);seen=set()
                label=meta[1];part=classify(label)
                object_name=models.get(current,(label,))[0] or label
                while current in models:
                    if current in seen or len(seen)>64:raise ValueError('Bad FBX hierarchy')
                    seen.add(current)
                    label,props=models[current]
                    if part=='Body':part=classify(label)
                    if named!='surfaces':pts=fbx_transform(pts,props)
                    current=parents.get(current)
            lookup=fbx_uv(entries)
            face=[];uv=[];polygon=0
            for j,index in enumerate(g['PolygonVertexIndex']):
                vertex=index if index>=0 else ~index
                face.append(vertex)
                if lookup:uv.append(lookup(j,vertex,polygon))
                if index<0:
                    idx=indices[polygon if per_face else 0] if indices else 0
                    mat=slots[idx] if 0<=idx<len(slots) else 'paint'
                    material=(meta[0],object_name,part,mat) if named in ('objects','surfaces') else (part,mat) if named else mat
                    yield from triangles(pts,uv,face,material)
                    face=[];uv=[];polygon+=1
def fbx_transform(points,props):
    # Static meshes with ordinary local TRS, composed from child to parent.
    if any(any(props.get(k,[])) for k in ('RotationPivot','ScalingPivot','PreRotation','PostRotation','GeometricRotation','GeometricTranslation')):
        raise ValueError('Bake FBX pivots and rotations before assembly')
    scale=props.get('Lcl Scaling',[1]*3)
    shift=props.get('Lcl Translation',[0]*3)
    angles=props.get('Lcl Rotation',[0]*3)
    order=props.get('RotationOrder',[0])[0]
    if order not in range(6):raise ValueError('Bake FBX rotation order first')
    out=[[x*y for x,y in zip(p,scale)] for p in points]
    for i in ((0,1,2),(0,2,1),(1,2,0),(1,0,2),(2,0,1),(2,1,0))[order]:
        if not angles[i]:continue
        a=math.radians(angles[i]);c,s=math.cos(a),math.sin(a)
        j,k=(i+1)%3,(i+2)%3
        for p in out:p[j],p[k]=p[j]*c-p[k]*s,p[j]*s+p[k]*c
    return [tuple(x+y for x,y in zip(p,shift)) for p in out]

def model(path,named=False):
    path=Path(path);rows=[]
    for row in {'.fbx':fbx,'.glb':glb,'.obj':objread}[path.suffix.lower()](path,named):
        if len(rows)>=100000:raise ValueError('Maximum 100,000 triangles per part')
        if not all(math.isfinite(x) for p in row[1] for x in p):raise ValueError('Non-finite vertex')
        rows.append(row)
    if not rows:raise ValueError('No mesh faces')
    return rows
