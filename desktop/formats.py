import json,struct,io,zlib,math
from pathlib import Path
def triangles(points,uv,ids,material,tex=None):
    for i in range(1,len(ids)-1):
        a=(0,i,i+1)
        yield material,tuple(points[ids[j]] for j in a),tuple(uv[j] for j in a) if uv else None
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
    group='Body'
    pts=[];uv=[];mat='paint'
    for line in path.read_text(encoding='utf-8-sig',errors='replace').splitlines():
        w=line.split('#')[0].split()
        if not w:continue
        if named and w[0] in ('o','g') and len(w)>1:group=group_part(w[1])
        if w[0]=='v':pts.append(tuple(map(float,w[1:4])))
        if w[0]=='vt':uv.append((float(w[1]),1-float(w[2])))
        if w[0]=='usemtl':mat=w[1].lower()
        if w[0]=='f':
            def idx(s):
                k=int(s)
                if not k:raise ValueError('Invalid OBJ index')
                return k-1 if k>0 else k
            f=[v.split('/') for v in w[1:]]
            tex=[uv[idx(v[1])] for v in f] if all(len(v)>1 and v[1] for v in f) else None
            material='glass' if named and mat in ('window','windows') else mat
            yield from triangles(pts,tex,[idx(v[0]) for v in f],(group,material) if named else material)
def glb(path):
    data=path.read_bytes()
    if struct.unpack_from('<4sII',data)!=(b'glTF',2,len(data)):raise ValueError('Use GLB 2.0')
    n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n]);binary=data[28+n:]
    def acc(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]
        if 'sparse' in a or v['buffer']!=0:raise ValueError('Use an embedded dense GLB')
        fmt=struct.Struct('<'+{5121:'B',5123:'H',5125:'I',5126:'f'}[a['componentType']]*{'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']])
        if a['count']>1000000:raise ValueError('Reduce mesh size')
        start=v.get('byteOffset',0)+a.get('byteOffset',0)
        return [fmt.unpack_from(binary,start+i*v.get('byteStride',fmt.size)) for i in range(a['count'])]
    def node(i,parent,seen):
        if i in seen:raise ValueError('Cycle in GLB')
        o=g['nodes'][i];m=o.get('matrix')
        def tr(p):
            if m:return parent(tuple(m[j+12]+sum(m[4*k+j]*p[k] for k in range(3)) for j in range(3)))
            a,b,c=[u*v for u,v in zip(p,o.get('scale',[1]*3))]
            x,y,z,w=o.get('rotation',[0,0,0,1]);l,h,r=2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a)
            return parent(tuple(u+v for u,v in zip((a+w*l+y*r-z*h,b+w*h+z*l-x*r,c+w*r+x*h-y*l),o.get('translation',[0]*3))))
        if 'mesh' in o:
            for q in g['meshes'][o['mesh']]['primitives']:
                if q.get('mode',4)!=4:raise ValueError('Triangulate the GLB first')
                attr=q['attributes'];pts=list(map(tr,acc(attr['POSITION'])))
                uv=acc(attr['TEXCOORD_0']) if 'TEXCOORD_0' in attr else None
                ids=[j[0] for j in acc(q['indices'])] if 'indices' in q else list(range(len(pts)))
                mat=g['materials'][q['material']].get('name','paint').lower() if 'material' in q else 'paint'
                for j in range(0,len(ids),3):
                    f=ids[j:j+3];yield mat,tuple(pts[k] for k in f),tuple(uv[k] for k in f) if uv else None
        for child in o.get('children',[]):yield from node(child,tr,seen|{i})
    for i in g['scenes'][g.get('scene',0)]['nodes']:yield from node(i,lambda p:p,set())
def fbx(path):
    s=io.BytesIO(path.read_bytes())
    if not s.read(23).startswith(b'Kaydara FBX Binary'):raise ValueError('Use binary FBX with baked transforms')
    def read(fmt):
        f=struct.Struct('<'+fmt);return f.unpack(s.read(f.size))
    wide=read('I')[0]>=7500
    def nodes(end):
        while s.tell()<end:
            stop,n,size,l=read('QQQB' if wide else 'IIIB')
            if not stop:return
            if stop<=s.tell() or stop>end:raise ValueError('Bad FBX node')
            name=s.read(l).decode('ascii');limit=s.tell()+size
            if name in ('Vertices','PolygonVertexIndex','UV','UVIndex'):
                kind=s.read(1).decode();count,enc,packed=read('III')
                if count>3000000 or kind not in 'idfl':raise ValueError('Unsupported FBX array')
                block=s.read(packed)
                if enc:block=zlib.decompressobj().decompress(block,count*8+1)
                value=struct.unpack('<'+str(count)+('q' if kind=='l' else kind),block)
            else:value=None
            s.seek(limit)
            if name in ('Objects','Geometry','LayerElementUV'):value=list(nodes(stop))
            s.seek(stop);yield name,value
    for name,objects in nodes(path.stat().st_size):
        if name!='Objects':continue
        for k,entries in objects:
            if k!='Geometry':continue
            g=dict(entries)
            if 'PolygonVertexIndex' not in g:continue
            v=g['Vertices'];pts=list(zip(v[::3],v[1::3],v[2::3]))
            t=dict(g.get('LayerElementUV',[]));u=t.get('UV',());ix=t.get('UVIndex')
            face=[];uv=[]
            for j,index in enumerate(g['PolygonVertexIndex']):
                face.append(index if index>=0 else ~index)
                if u:
                    a=2*(ix[j] if ix else j);uv.append((u[a],1-u[a+1]))
                if index<0:
                    yield from triangles(pts,uv,face,'paint');face=[];uv=[]
def model(path):
    path=Path(path);rows=[]
    for row in {'.fbx':fbx,'.glb':glb,'.obj':objread}[path.suffix.lower()](path):
        if len(rows)>=100000:raise ValueError('Maximum 100,000 triangles per part')
        if not all(math.isfinite(x) for p in row[1] for x in p):raise ValueError('Non-finite vertex')
        rows.append(row)
    if not rows:raise ValueError('No mesh faces')
    return rows
