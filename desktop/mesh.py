import io,hashlib,struct
from math import sqrt
from pathlib import Path
from PakKit import MAGIC,read_string,read,unpack,pack,CookedBlueprint,make_patch_pak
from BadgerGeometry import read_lod,find_position_buffer
from SierraMesh import make_buffers,material_records
from VehicleEdits import export_bytes,replace_export
from Handling import property_list
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
WINDOW=-1
def read_pak(path):
    data = path.read_bytes()
    footer = data[-221:]
    magic, version, start, size = unpack("IIQQ", footer, 17)
    assert (magic, version, footer[16]) == (MAGIC, 8, 0)
    index = data[start:start+size]
    assert hashlib.sha1(index).digest() == footer[41:61]
    stream = io.BytesIO(index)
    assert read_string(stream) == "../../../"
    result = {}
    for _ in range(read(stream, "i")[0]):
        name = read_string(stream)
        offset, stored, size, codec = read(stream, "QQQI")
        digest = stream.read(20)
        flags, _ = read(stream, "BI")
        assert stored == size and not codec and not flags and offset+53+size <= start
        payload = data[offset+53:offset+53+size]
        assert hashlib.sha1(payload).digest() == digest
        result[name] = payload
    return result


def package(files, label):
    stem, = (name[:-7] for name in files if name.endswith(f"/{label}.uasset"))
    return stem, CookedBlueprint(files[stem+".uasset"], files[stem+".uexp"])


def mesh_info(pkg, label):
    raw = export_bytes(pkg, label)
    vertices, normals, uv, sections = read_lod(pkg, label)
    _, materials = material_records(pkg, raw)
    names = [pkg.imports[-m[0]-1] if m[0] else None for m in materials]
    return vertices, normals, uv, sections, names
def fix_physics_bulk_offset(pkg):
    body = export_bytes(pkg,"BodySetup")
    _, term = property_list(pkg,body)
    _, _, start = pkg.export_entry("BodySetup")
    _, count, _ = unpack("III", body, term + 28)
    assert count == 1 and unpack("I",body,term+48)[0] & 0x40
    struct.pack_into("<q",body,term+60,len(pkg.header)+start+term+68)
    replace_export(pkg,"BodySetup",body)

def body_triangles(pkg,label):
    points,normals,coords,groups=read_lod(pkg,label)
    out=defaultdict(list)
    for slot,faces in groups:
        out[slot].extend(tuple((points[i],normals[i],coords[i]) for i in face) for face in faces)
    return out


def render(pkg,label,groups,materials=()):
    """Replace LOD0 while preserving sockets, collision and material assignments."""
    data=export_bytes(pkg,label)
    old,_,_,old_sections=read_lod(pkg,label)
    p_at=find_position_buffer(data)
    s_at=p_at-12-len(old_sections)*36
    assert unpack("I",data,s_at-4)[0]==len(old_sections)
    m_at,mats=material_records(pkg,data)
    old_limits=[(min(t),max(t)) for t in zip(*old)]
    old_bounds=tuple((a+b)/2 for a,b in old_limits)+tuple((b-a)/2 for a,b in old_limits)
    b_at=next(i for i in range(m_at-28,p_at,-1) if
              all(abs(a-b)<.015 for a,b in zip(unpack("6f",data,i),old_bounds)))
    tail=data[b_at+28:]
    for slot,path,kind in materials:
        name=leaf(path)
        add_imports(pkg,[("Package",CORE,path,None),(kind,ENGINE,name,path)])
        if slot == len(mats):
            template=data[m_at+4:m_at+40]
            tail+=pack("i",pkg.ref(name))+template[4:]
            struct.pack_into("<i",tail,m_at-(b_at+28),len(mats)+1)
            mats.append((pkg.ref(name),0,0))
        else:
            struct.pack_into("<i",tail,m_at+4+36*slot-(b_at+28),pkg.ref(name))

    points,normals,uvs,indices,recs=[],[],[],[],[]
    mapping={}
    flags={slot:unpack("9I",data,s_at+i*36)[5:] for i,(slot,fs) in enumerate(old_sections) if fs}
    for slot,triangles in sorted(groups.items()):
        if not triangles: continue
        first=len(indices)
        for triangle in triangles:
            for key in triangle:
                if key not in mapping:
                    mapping[key]=len(points)
                    p,n,t=key
                    points.append(p);normals.append(n);uvs.append(t)
                indices.append(mapping[key])
        used=indices[first:]
        section_flags=flags.get(slot,(1,1,0,1))
        if slot==WINDOW and label in (CAR_BODY,GATE):
            section_flags=(0,0,0,1)
        recs.append(pack("9I",slot,first,len(used)//3,min(used),max(used),*section_flags))
    assert len(recs) <= 15
    span=[(min(t),max(t)) for t in zip(*points)]
    origin=tuple((a+b)/2 for a,b in span);extent=tuple((b-a)/2 for a,b in span)
    radius=max(sqrt(sum(x*x for x in sub(p,origin))) for p in points)
    prefix=data[:s_at]
    struct.pack_into("<I",prefix,s_at-4,len(recs))
    bounds=property_list(pkg,prefix)[0]["ExtendedBounds"]
    values=property_list(pkg,prefix,bounds.value,bounds.end)[0]
    for key,xyz in (("Origin",origin),("BoxExtent",extent),("SphereRadius",(radius,))):
        struct.pack_into("<"+"f"*len(xyz),prefix,values[key].value,*xyz)
    uv_count=unpack("I",data,p_at+20+12*len(old))[0]
    buffers,totals=make_buffers(points,normals,indices,uvs,uv_count)
    data=(prefix+b"".join(recs)+data[p_at-12:p_at]+buffers+bytes(8+12*(len(recs)-1))+
          totals+data[b_at-7:b_at]+pack("7f",*origin,*extent,radius)+tail)
    replace_export(pkg,label,data)
    decoded=read_lod(pkg,label)
    assert len(decoded[0])==len(points) and sum(len(f) for _,f in decoded[3])*3==len(indices)
    if "BodySetup" in pkg.names:
        fix_physics_bulk_offset(pkg)
from collections import defaultdict
from CookedEdits import CORE,ENGINE,add_imports
def leaf(path):return path.rsplit('/',1)[1]
