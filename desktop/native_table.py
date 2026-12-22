"""Write a minimal data-only, unversioned UE4.27 StringTable package."""
from struct import pack as _pack,pack_into
import zlib, uuid

def pack(fmt,*v):
    return _pack('<'+fmt,*v)

def string(s):
    if not s:return pack('i',0)
    if s.isascii():return pack('i',len(s)+1)+s.encode()+b'\0'
    b=s.encode('utf-16le')+b'\0\0'
    return pack('i',-(len(b)//2))+b

def hashes(name):
    folded=0
    for c in name.upper().encode('ascii'):
        term=((folded^c)&255)<<24
        for _ in range(8):
            term=((term<<1)&0xffffffff)^(0x04c11db7 if term&0x80000000 else 0)
        folded=(folded>>8)^term
    return pack('HH',folded&65535,zlib.crc32(name.encode('utf-32le'))&65535)

def make_table(key, pairs, directory='VehicleBook/Registry'):
    name=f'/Game/{directory}/{key}'
    names=[name,'/Script/CoreUObject','/Script/Engine','Class','Default__StringTable','None','Package',key,'StringTable']
    namemap=b''.join(string(x)+hashes(x) for x in names)
    payload=pack('iii',5,0,0)+string(key)+pack('i',len(pairs))
    payload+=b''.join(string(k)+string(v) for k,v in pairs.items())+pack('i',0)
    imports=pack('21i',1,0,3,0,-2,8,0,1,0,6,0,0,2,0,2,0,8,0,-2,4,0)
    im=193+len(namemap);ex=im+len(imports);deps=ex+104;hdr=deps+16
    summary=bytearray(193)
    pack_into('<IiiiiiI',summary,0,0x9e2a83c1,-7,0,0,0,0,hdr)
    summary[28:37]=string('None')
    pack_into('<I9i',summary,37,0x80000000,len(names),193,0,0,1,ex,3,im,deps)
    summary[93:109]=uuid.uuid5(uuid.NAMESPACE_URL,name+str(zlib.crc32(payload))).bytes
    pack_into('<iii',summary,109,1,1,len(names))
    pack_into('<Iiiq4i',summary,157,zlib.crc32(payload),0,deps+4,hdr+len(payload),0,0,2,deps+8)
    export=pack('26i',-1,0,-3,0,7,0,11,len(payload),0,hdr,0,0,0,0,0,0,0,0,0,1,1,0,0,0,2,0)
    data=bytes(summary)+namemap+imports+export+pack('iiii',0,0,-1,-3)
    if len(data)!=hdr:raise ValueError('Wrong table length')
    stem='UnderTheSandREDUX/Content/'+directory+'/'+key
    return {stem+'.uasset':data,stem+'.uexp':payload+pack('I',0x9e2a83c1)}
