"""Local UE4.27 collision authoring. Cooked hull geometry remains intact."""
from pathlib import Path
import copy, hashlib, io, math, re, struct
from .PakKit import CookedBlueprint, read_base_assets, read_string, read, unpack, pack, make_patch_pak, MAGIC
from .PropertyTags import property_list, property_at, name_at

MODES = ['NoCollision', 'QueryOnly', 'PhysicsOnly', 'QueryAndPhysics']
KINDS = {'BoxElems':'Box', 'SphereElems':'Sphere', 'SphylElems':'Capsule', 'ConvexElems':'Convex'}
STRUCTS = {'Box':'KBoxElem','Sphere':'KSphereElem','Capsule':'KSphylElem','Convex':'KConvexElem'}

def tag(p,n,t,v,sub=None,extra=None):
    info = (p.fname(sub)+bytes(16) if t=='StructProperty' else p.fname(sub)) if sub else b''
    if extra is not None: info=extra
    return p.fname(n)+p.fname(t)+pack('ii',len(v),0)+info+b'\0'+v

class Archive:
    def __init__(self,path):
        self.path=Path(path).resolve();self.entries={};self.version=0
        if self.path.suffix.lower()=='.uasset':
            self.names=[self.path.name, self.path.with_suffix('.uexp').name];return
        with self.path.open('rb') as f:
            f.seek(-221,2);footer=f.read(221)
            magic,self.version,at,size=unpack('IIQQ',footer,17)
            if magic!=MAGIC or footer[16]:raise ValueError('Expected an unencrypted UNDER the SAND PAK.')
            if self.version==8:
                f.seek(at);raw=f.read(size)
                if hashlib.sha1(raw).digest()!=footer[41:61]:raise ValueError('PAK index checksum failed')
                s=io.BytesIO(raw)
                if read_string(s)!='../../../':raise ValueError('Unsupported mount point')
                for _ in range(read(s,'i')[0]):
                    n=read_string(s);offset,stored,length,method=read(s,'QQQI');digest=s.read(20);flags,block=read(s,'BI')
                    if method or flags or stored!=length:raise ValueError('Compressed V8 PAK is not supported')
                    self.entries[n]=(offset,length,digest)
                self.names=list(self.entries)
            elif self.version==11:
                self.names=[]
                read_base_assets(self.path,{},select=lambda n:self.names.append(n) or False)
            else:raise ValueError('Supported PAK versions: game V11 and mod V8')
    def get(self,names):
        if not self.version:return {n:(self.path.parent/n).read_bytes() for n in names}
        if self.version==11:return read_base_assets(self.path,{},select=lambda n:n in names)
        out={}
        with self.path.open('rb') as f:
            for n in names:
                at,size,digest=self.entries[n];f.seek(at+53);data=f.read(size)
                if hashlib.sha1(data).digest()!=digest:raise ValueError('PAK asset checksum failed: '+n)
                out[n]=data
        return out
    def meshes(self):
        return sorted(n[:-7] for n in self.names if n.endswith('.uasset') and n.rsplit('/',1)[-1].startswith('SM_') and n[:-7]+'.uexp' in self.names)

    def vehicle_mesh_links(self):
        """Read explicit CAR Blueprint visual-only shell -> VehicleMesh roles.

        Only pair components with identity relative transforms. This is evidence
        from this source archive, not a simulation of inherited/runtime settings.
        """
        if hasattr(self,'_vehicle_links'):return self._vehicle_links
        links={}
        for key in self.names:
            if not key.endswith('.uasset') or not key.rsplit('/',1)[-1].startswith('CAR_') or key[:-7]+'.uexp' not in self.names:continue
            data=self.get({key,key[:-7]+'.uexp'});p=CookedBlueprint(data[key],data[key[:-7]+'.uexp'])
            import_offset=unpack('i',p.header,69)[0];components=[]
            for i in range(p.export_count):
                record=p.export_offset+i*104;size,off=unpack('qq',p.header,record+28);raw=p.exports[off-len(p.header):off-len(p.header)+size]
                try:fields,_=property_list(p,raw)
                except (ValueError,IndexError,struct.error):continue
                if 'StaticMesh' not in fields:continue
                ref=unpack('i',raw,fields['StaticMesh'].value)[0]
                if ref>=0:continue
                outer=unpack('i',p.header,import_offset+(-ref-1)*28+16)[0]
                if outer>=0:continue
                path=p.imports[-outer-1]
                if not path.startswith('/Game/'):continue
                asset='UnderTheSandREDUX/Content/'+path[6:]
                if asset+'.uasset' not in self.names:continue
                identity=True
                for prop,default in [('RelativeLocation',(0,0,0)),('RelativeRotation',(0,0,0)),('RelativeScale3D',(1,1,1))]:
                    if prop in fields and any(abs(a-b)>1e-5 for a,b in zip(unpack('3f',raw,fields[prop].value),default)):identity=False
                disabled=False
                if 'BodyInstance' in fields:
                    tag=fields['BodyInstance'];body,_=property_list(p,raw,tag.value,tag.end)
                    for prop in ('CollisionProfileName','CollisionEnabled'):
                        if prop in body and name_at(p,raw,body[prop].value).split('::')[-1]=='NoCollision':disabled=True
                components.append((name_at(p,p.header,record+16),asset,disabled,identity))
            chassis=next((asset for label,asset,disabled,identity in components if label=='VehicleMesh' and not disabled and identity),None)
            if chassis:
                for label,asset,disabled,identity in components:
                    if disabled and identity and asset!=chassis and asset.endswith('_Body'):
                        links[asset]={'collision':chassis,'blueprint':key[:-7],'component':label}
        self._vehicle_links=links
        return links

def quaternion(rot):
    # Unreal Rotator pitch/yaw/roll, converted using UE's left-handed convention.
    p,y,r=[math.radians(v)/2 for v in rot];sp,sy,sr=map(math.sin,(p,y,r));cp,cy,cr=map(math.cos,(p,y,r))
    return (cr*sp*sy-sr*cp*cy,-cr*sp*cy-sr*cp*sy,cr*cp*sy-sr*sp*cy,cr*cp*cy+sr*sp*sy)

def rotate(v,q):
    x,y,z,w=q;a,b,c=v
    tx,ty,tz=2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a)
    return (a+w*tx+y*tz-z*ty,b+w*ty+z*tx-x*tz,c+w*tz+x*ty-y*tx)

def euler(q):
    x,y,z,w=q;s=z*x-w*y
    if abs(s)>.4999995:
        pitch=math.copysign(90,s);yaw=math.degrees(math.atan2(2*(w*z+x*y),1-2*(y*y+z*z)))
        roll=(-yaw-2*math.degrees(math.atan2(x,w))) if s<0 else (yaw-2*math.degrees(math.atan2(x,w)))
        return [pitch,yaw,roll]
    return [math.degrees(math.asin(2*s)),math.degrees(math.atan2(2*(w*z+x*y),1-2*(y*y+z*z))),math.degrees(math.atan2(-2*(w*x+y*z),1-2*(x*x+y*y)))]

class Document:
    def __init__(self,archive,key):
        self.archive=archive;self.key=key
        self.assets=archive.get({key+e for e in ('.uasset','.uexp','.ubulk') if key+e in archive.names})
        self.p=CookedBlueprint(self.assets[key+'.uasset'],self.assets[key+'.uexp'])
        self.fingerprint=hashlib.sha256(self.assets[key+'.uasset']+self.assets[key+'.uexp']).hexdigest()
        self.body_name=None
        for i in range(self.p.export_count):
            rec=self.p.export_offset+i*104;ref=unpack('i',self.p.header,rec)[0]
            if ref<0 and self.p.imports[-ref-1]=='BodySetup':
                self.body_name=self.p.names[unpack('i',self.p.header,rec+16)[0]];break
        if not self.body_name:raise ValueError('This mesh has no BodySetup collision asset.')
        _,size,start=self.p.export_entry(self.body_name);self.body=bytes(self.p.exports[start:start+size])
        fields,self.term=property_list(self.p,self.body);agg=fields.get('AggGeom')
        self.arrays={};self.shapes=[]
        if agg:
            fs,_=property_list(self.p,self.body,agg.value,agg.end)
            for name,t in fs.items():
                if name not in KINDS:
                    raise ValueError('Unsupported collision element array: '+name)
                count=unpack('i',self.body,t.value)[0];self.arrays[name]=t
                if not count:continue
                inner=property_at(self.p,self.body,t.value+4,t.end);pos=inner.value
                for j in range(count):
                    f,end=property_list(self.p,self.body,pos,inner.end)
                    s={'kind':KINDS[name],'label':f'{KINDS[name]} {j+1}','raw':self.body[pos:end+8].hex(),'center':[0.,0.,0.],'rotation':[0.,0.,0.],'size':[50.,50.,50.],'scale':[1.,1.,1.],'mode':'QueryAndPhysics','mass':True,'vertices':[]}
                    for k in ('Center','Rotation'):
                        if k in f:s[k.lower()]=list(unpack('3f',self.body,f[k].value))
                    for k in ('X','Y','Z','Radius','Length'):
                        if k in f:s[k]=unpack('f',self.body,f[k].value)[0]
                    s['size']=[s.get(k,50.) for k in ('X','Y','Z')]
                    if 'CollisionEnabled' in f:s['mode']=name_at(self.p,self.body,f['CollisionEnabled'].value).split('::')[-1]
                    if 'bContributeToMass' in f:s['mass']=bool(self.body[f['bContributeToMass'].start+24])
                    if 'Transform' in f:
                        tf,_=property_list(self.p,self.body,f['Transform'].value,f['Transform'].end)
                        for key,dest,n in [('Translation','center',3),('Scale3D','scale',3),('Rotation','quaternion',4)]:
                            if key in tf:s[dest]=list(unpack(str(n)+'f',self.body,tf[key].value))
                        s['rotation']=euler(s.get('quaternion',[0,0,0,1]))
                    if 'VertexData' in f:
                        t2=f['VertexData'];n=unpack('i',self.body,t2.value)[0]
                        if n:
                            inn=property_at(self.p,self.body,t2.value+4,t2.end)
                            if inn.end-inn.value!=n*12:raise ValueError('Unexpected hull vertex layout')
                            s['vertices']=[list(unpack('3f',self.body,inn.value+i*12)) for i in range(n)]
                    self.shapes.append(s);pos=end+8
                if pos!=inner.end:raise ValueError('Collision array boundary mismatch')
        self.original=copy.deepcopy(self.shapes)
        self.vertices,self.triangles=self.mesh_geometry()

    def mesh_geometry(self):
        # Validate the inline position, tangent, UV and primary index buffers together.
        data=self.p.exports
        for m in re.finditer(b'\x01\x08\x0c\x00\x00\x00',data):
            at=m.start()
            try:
                stride,n,stride2,n2=unpack('4I',data,at+2)
                if not 2<n<500000 or (stride,stride2,n2)!=(12,12,n):continue
                end=at+18+n*12
                if data[end:end+2]!=b'\x01\x00':continue
                uv,count,hi,full,tstride,tc=unpack('6I',data,end+2)
                if not 1<=uv<=8 or count!=n or tc!=n or tstride not in (8,16):continue
                pos=end+26+tstride*n;ustride,ucount=unpack('II',data,pos)
                if ucount!=uv*n or ustride not in (4,8):continue
                pos+=8+ustride*ucount
                if data[pos:pos+2]!=b'\x01\x00':continue
                cstride,cn=unpack('II',data,pos+2);pos+=10+cstride*cn
                wide,elem,length=unpack('III',data,pos);pos+=12
                if wide not in (0,1) or elem!=1 or length%(12 if wide else 6):continue
                indices=unpack(str(length//(4 if wide else 2))+('I' if wide else 'H'),data,pos)
                if not indices or max(indices)>=n:continue
                verts=[unpack('3f',data,at+18+i*12) for i in range(n)]
                if not all(math.isfinite(v) and abs(v)<1e7 for xyz in verts for v in xyz):continue
                return verts,[indices[i:i+3] for i in range(0,len(indices),3)]
            except (ValueError,struct.error,IndexError):continue
        return [],[]

    def validate(self,shapes):
        if any(s.get('triangle') for s in shapes):
            from .prism import expand
            shapes=expand(shapes)
        if len(shapes)>1000:raise ValueError('Maximum 1000 collision shapes')
        for s in shapes:
            if s['kind'] not in STRUCTS or s['mode'] not in MODES:raise ValueError('Unknown shape type or collision mode')
            for field in ('center','rotation','size','scale'):
                if len(s[field])!=3 or not all(isinstance(v,(int,float)) and math.isfinite(v) and abs(v)<1e6 for v in s[field]):raise ValueError('Invalid '+field)
            for field in ('Radius','Length'):
                v=s.get(field,1)
                if not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<v<1e6:raise ValueError('Invalid '+field)
            if min(s['size']+s['scale']+[s.get('Radius',1),s.get('Length',1)])<=0:raise ValueError('Dimensions and scale must be positive')
        # Convex cooked data is indexed; never delete/reorder or invent hull entries.
        old=[s['raw'] for s in self.original if s['kind']=='Convex']
        new=[s['raw'] for s in shapes if s['kind']=='Convex' and not s.get('_cooked')]
        if old!=new:raise ValueError('Cooked hulls must be preserved in order; disable instead of deleting.')
        for s in shapes:
            if s.get('_cooked'):
                if s['kind']!='Convex' or s.get('raw') or not 4<=len(s['vertices'])<=255:raise ValueError('Invalid generated convex hull')
                if not all(len(v)==3 and all(math.isfinite(x) for x in v) for v in s['vertices']):raise ValueError('Invalid generated hull vertices')

    def build(self,shapes):
        from .prism import expand
        shapes=expand(shapes)
        self.validate(shapes)
        if shapes==self.original:return dict(self.assets)
        p=CookedBlueprint(self.assets[self.key+'.uasset'],self.assets[self.key+'.uexp'])
        p.append_names(['AggGeom','KAggregateGeom','ArrayProperty','StructProperty','FloatProperty','BoolProperty','ByteProperty','Vector','Rotator','Quat','Transform','Center','Rotation','Translation','Scale3D','X','Y','Z','Radius','Length','CollisionEnabled','bContributeToMass','ECollisionEnabled']+list(KINDS)+list(STRUCTS.values())+['ECollisionEnabled::'+m for m in MODES])
        additions=[s for s in shapes if s.get('_cooked')]
        if additions:p.append_names(['VertexData','IndexData','IntProperty','ElemBox','Box'])
        def merge(raw,updates):
            fs,term=property_list(p,raw);edits=[]
            for name,value in updates.items():
                t=fs.get(name);edits.append((t.start,t.end,value) if t else (term,term,value))
            d=bytearray(raw)
            for a,b,v in sorted(edits,key=lambda x:x[0],reverse=True):d[a:b]=v
            return bytes(d)
        def vec(n,v,sub='Vector'):return tag(p,n,'StructProperty',pack('3f',*v),sub)
        arrays=[]
        for arr,kind in KINDS.items():
            entries=[]
            for s in (x for x in shapes if x['kind']==kind):
                raw=bytes.fromhex(s['raw']) if s.get('raw') else p.fname('None')
                updates={'CollisionEnabled':tag(p,'CollisionEnabled','ByteProperty',p.fname('ECollisionEnabled::'+s['mode']),'ECollisionEnabled'),'bContributeToMass':tag(p,'bContributeToMass','BoolProperty',b'',extra=bytes([s['mass']]))}
                if kind=='Convex':
                    if s.get('_cooked'):
                        points=s['vertices'];buffer=b''.join(pack('3f',*v) for v in points)
                        inner=tag(p,'VertexData','StructProperty',buffer,'Vector')
                        updates['VertexData']=tag(p,'VertexData','ArrayProperty',pack('i',len(points))+inner,'StructProperty')
                        updates['IndexData']=tag(p,'IndexData','ArrayProperty',pack('i',0),'IntProperty')
                        bounds=[min(v[i] for v in points) for i in range(3)]+[max(v[i] for v in points) for i in range(3)]
                        updates['ElemBox']=tag(p,'ElemBox','StructProperty',pack('6f',*bounds)+b'\x01','Box')
                    fs,_=property_list(p,raw);t=fs.get('Transform');tr=raw[t.value:t.end] if t else p.fname('None')
                    # Preserve the original quaternion exactly unless its rotation changed.
                    orig=next((o for o in self.original if o['raw']==s['raw']),None)
                    q=s.get('quaternion',[0,0,0,1]) if orig and s['rotation']==orig['rotation'] else quaternion(s['rotation'])
                    tr=merge(tr,{'Translation':vec('Translation',s['center']),'Scale3D':vec('Scale3D',s['scale']),'Rotation':tag(p,'Rotation','StructProperty',pack('4f',*q),'Quat')})
                    updates['Transform']=tag(p,'Transform','StructProperty',tr,'Transform')
                else:
                    updates['Center']=vec('Center',s['center'])
                    if kind!='Sphere':updates['Rotation']=vec('Rotation',s['rotation'],'Rotator')
                    dims=dict(zip(('X','Y','Z'),s['size'])) if kind=='Box' else {'Radius':s.get('Radius',25.)}
                    if kind=='Capsule':dims['Length']=s.get('Length',50.)
                    updates.update({k:tag(p,k,'FloatProperty',pack('f',v)) for k,v in dims.items()})
                entries.append(merge(raw,updates))
            if entries:
                inner=tag(p,arr,'StructProperty',b''.join(entries),STRUCTS[kind])
                arrays.append(tag(p,arr,'ArrayProperty',pack('i',len(entries))+inner,'StructProperty'))
        body=merge(self.body,{'AggGeom':tag(p,'AggGeom','StructProperty',b''.join(arrays)+p.fname('None'),'KAggregateGeom')})
        _,end=property_list(p,body);_,_,start=p.export_entry(self.body_name)
        # FFormatContainer inline PhysX bulk data offset. The cooked bytes stay unchanged.
        old_tail=self.body[self.term:];tail=bytearray(body[end:])
        if len(tail)>68 and unpack('III',tail,28)==(1,1,1) and unpack('I',tail,48)[0]&0x40:
            length,disk=unpack('II',tail,52)
            if length!=disk or length>len(tail)-68:raise ValueError('Invalid inline PhysX bulk length; export aborted')
            if additions:
                from .prism import portable_append
                bulk=bytes(tail[68:68+length])
                expected=sum(s['kind']=='Convex' for s in self.original)
                payload=portable_append(bulk,additions,expected)
                if payload is None:
                    import sys
                    if sys.platform=='emscripten':
                        raise ValueError('This physics asset needs Windows validation. Use the original supported game PAK for browser triangles.')
                    from .physx_bridge import request,enc,dec
                    native=request({'bulk':enc(bulk)})
                    normal,mirrored,triangles=native['counts']
                    if normal!=expected or mirrored not in (0,expected):raise ValueError('Physics hull count does not match original shape array')
                    # Validate all newly cooked streams in the same runtime parser.
                    newnormal=[b'\x01'+dec(s['_cooked']['normal']) for s in additions]
                    newmirror=[b'\x01'+dec(s['_cooked']['mirrored']) for s in additions]
                    append_mirror=mirrored==expected
                    payload=b'\x01'+pack('III',normal+len(additions),mirrored+(len(additions) if append_mirror else 0),triangles)
                    payload+=b''.join(dec(v) for v in native['groups'][0])+b''.join(newnormal)
                    payload+=b''.join(dec(v) for v in native['groups'][1])+(b''.join(newmirror) if append_mirror else b'')+dec(native['tail'])
                    checked=request({'bulk':enc(payload)})
                    if checked['counts'][0]!=normal+len(additions):raise ValueError('New cooked hull verification failed')
                tail[68:68+length]=payload;struct.pack_into('<II',tail,52,len(payload),len(payload))
                import uuid
                tail[12:28]=uuid.uuid4().bytes_le
            struct.pack_into('<q',tail,60,len(p.header)+start+end+68)
            body=body[:end]+tail
        else:raise ValueError('Unsupported native BodySetup layout; export aborted')
        p.replace_export(self.body_name,body)
        out=dict(self.assets);out[self.key+'.uasset']=bytes(p.header);out[self.key+'.uexp']=bytes(p.exports)
        return out

    def export(self,path,shapes):
        target=Path(path).resolve()
        if target==self.archive.path:raise ValueError('Export to a new PAK; the source cannot be overwritten.')
        if not self.key.startswith(('UnderTheSandREDUX/Content/','Engine/Content/')):
            raise ValueError('Loose assets need their original package path. Import from a PAK to export a game patch.')
        payload=make_patch_pak(self.build(shapes));tmp=target.with_suffix('.pak.tmp');tmp.write_bytes(payload);tmp.replace(target)

def merge_all_collisions(shapes):
    """Return a compound union without adding empty space or disabling hulls."""
    from .collision_union import union_boxes
    return union_boxes(shapes)


def shape_points(s):
    kind=s['kind'];center=s['center'];q=quaternion(s['rotation'])
    if kind=='Convex':points=[tuple(v*a for v,a in zip(x,s['scale'])) for x in s['vertices']]
    elif kind=='Box':points=[(x*s['size'][0]/2,y*s['size'][1]/2,z*s['size'][2]/2) for x in (-1,1) for y in (-1,1) for z in (-1,1)]
    else:
        r=s.get('Radius',25);h=s.get('Length',50)/2 if kind=='Capsule' else 0
        points=[]
        for j in range(9):
            lat=-math.pi/2+j*math.pi/8
            for i in range(16):
                a=i*math.pi/8;points.append((r*math.cos(lat)*math.cos(a),r*math.cos(lat)*math.sin(a),r*math.sin(lat)+(h if lat>=0 else -h)))
    return [tuple(a+b for a,b in zip(rotate(v,q),center)) for v in points]
