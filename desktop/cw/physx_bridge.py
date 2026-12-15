"""Isolated PhysX 3.4 cook/load helper using this game's own DLLs.

ABI verified against NVIDIA PhysX-3.4 headers and local DLL runtime. Native calls
run only in a subprocess so a native failure cannot terminate the editor.
"""
import base64,ctypes as C,json,os,struct,subprocess,sys
from pathlib import Path

if __package__:from .app_paths import game_root
else:from app_paths import game_root
DLLS=game_root()/'Engine/Binaries/ThirdParty/PhysX3/Win64/VS2015'
P=C.c_void_p;U=C.c_uint32;F=C.CFUNCTYPE

def request(payload):
    run=subprocess.run([sys.executable,'-E','-s',str(Path(__file__).resolve()),'--worker'],input=json.dumps(payload),capture_output=True,text=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if run.returncode:raise ValueError('PhysX processing failed: '+(run.stderr or run.stdout or str(run.returncode))[-1200:])
    return json.loads(run.stdout)

class Runtime:
    def __init__(self):
        self.cookie=os.add_dll_directory(str(DLLS));self.common=C.CDLL(str(DLLS/'PhysX3Common_x64.dll'));self.foundationlib=C.CDLL(str(DLLS/'PxFoundation_x64.dll'));self.cookinglib=C.CDLL(str(DLLS/'PhysX3Cooking_x64.dll'));self.physicslib=C.CDLL(str(DLLS/'PhysX3_x64.dll'))
        self.crt=C.CDLL('msvcrt');self.crt._aligned_malloc.argtypes=[C.c_size_t,C.c_size_t];self.crt._aligned_malloc.restype=P;self.crt._aligned_free.argtypes=[P]
        self.keep=[];self.errors=[];self.dtor=F(None,P,U)(lambda *args:None)
        alloc=self.obj([self.dtor,F(P,P,C.c_size_t,P,P,C.c_int)(lambda self_,n,*args:self.crt._aligned_malloc(n,16)),F(None,P,P)(lambda self_,ptr:self.crt._aligned_free(ptr))])
        error=self.obj([self.dtor,F(None,P,U,P,P,C.c_int)(lambda self_,code,msg,file,line:self.errors.append(C.string_at(msg).decode(errors='replace')))])
        self.foundationlib.PxCreateFoundation.argtypes=[U,P,P];self.foundationlib.PxCreateFoundation.restype=P
        self.foundation=self.foundationlib.PxCreateFoundation(0x01000000,alloc,error)
        if not self.foundation:raise ValueError(str(self.errors))
        params=bytearray(68)
        for fmt,at,args in [('IfffI',0,(0,.025,.06,.0007,1)),('fff',24,(1,1000,10)),('IIff',36,(0,0,.55,0)),('fIII',52,(.55,0,0,32))]:struct.pack_into('<'+fmt,params,at,*args)
        self.cookinglib.PxCreateCooking.argtypes=[U,P,P];self.cookinglib.PxCreateCooking.restype=P
        self.cooking=self.cookinglib.PxCreateCooking(0x03040000,self.foundation,C.create_string_buffer(bytes(params)))
        self.physicslib.PxCreateBasePhysics.argtypes=[U,P,P,C.c_bool,P];self.physicslib.PxCreateBasePhysics.restype=P
        self.physics=self.physicslib.PxCreateBasePhysics(0x03040000,self.foundation,(C.c_float*3)(1,1000,10),False,None)
        if not self.cooking or not self.physics:raise ValueError(str(self.errors))
    def obj(self,functions):
        table=(P*len(functions))(*[C.cast(f,P).value for f in functions]);obj=(P*1)(C.addressof(table));self.keep.extend(functions+[table,obj]);return C.addressof(obj)
    def method(self,obj,index,result,*args):return F(result,P,*args)(C.cast(C.cast(obj,C.POINTER(P))[0],C.POINTER(P))[index])
    def load(self,data,offset=0,triangle=False):
        cursor=[offset];failed=[False]
        def read(self_,dest,n):
            chunk=data[cursor[0]:cursor[0]+n]
            if len(chunk)!=n:failed[0]=True
            C.memmove(dest,chunk,len(chunk));cursor[0]+=len(chunk);return len(chunk)
        stream=self.obj([F(U,P,P,U)(read),self.dtor]);mesh=self.method(self.physics,5 if triangle else 11,P,P)(self.physics,stream)
        if not mesh or failed[0]:raise ValueError('Runtime rejected physics mesh: '+str(self.errors[-3:]))
        return cursor[0]
    def cook(self,vertices):
        points=(C.c_float*(3*len(vertices)))(*[v for point in vertices for v in point]);desc=bytearray(80)
        struct.pack_into('<I',desc,0,12);struct.pack_into('<Q',desc,8,C.addressof(points));struct.pack_into('<I',desc,16,len(vertices));struct.pack_into('<HHH',desc,72,2,255,255)
        chunks=[]
        def write(self_,src,n):chunks.append(C.string_at(src,n));return n
        output=self.obj([F(U,P,P,U)(write),self.dtor]);condition=U(99)
        ok=self.method(self.cooking,7,C.c_bool,P,P,P)(self.cooking,C.create_string_buffer(bytes(desc)),output,C.byref(condition));blob=b''.join(chunks)
        if not ok or condition.value!=0:raise ValueError('Convex cooking failed or exceeded limits: '+str(self.errors[-3:]))
        if self.load(blob)!=len(blob):raise ValueError('Cooked mesh size mismatch')
        return blob
    def split(self,bulk):
        if len(bulk)<13 or bulk[0]!=1:raise ValueError('Unsupported physics container endianness')
        counts=struct.unpack_from('<III',bulk,1)
        if max(counts)>10000:raise ValueError('Invalid physics container counts')
        at=13;groups=[]
        for group,count in enumerate(counts[:2]):
            entries=[]
            for _ in range(count):
                start=at;present=bulk[at];at+=1
                if present==1:at=self.load(bulk,at)
                elif present!=0:raise ValueError('Invalid convex entry flag')
                entries.append(bulk[start:at])
            groups.append(entries)
        # Preserve triangle data, UV mapping and remap payload verbatim. Validate
        # triangle streams with the runtime before accepting the boundary.
        remainder=bulk[at:];cursor=at
        for _ in range(counts[2]):cursor=self.load(bulk,cursor,triangle=True)
        return counts,groups,remainder

def enc(x):return base64.b64encode(x).decode('ascii')
def dec(x):return base64.b64decode(x,validate=True)

if __name__=='__main__':
    try:
        args=json.load(sys.stdin);runtime=Runtime();result={}
        if 'vertices' in args:
            result['hulls']=[{'normal':enc(runtime.cook(v)),'mirrored':enc(runtime.cook([[-p[0],p[1],p[2]] for p in v]))} for v in args['vertices']]
        if 'bulk' in args:
            counts,groups,tail=runtime.split(dec(args['bulk']));result.update(counts=counts,groups=[[enc(b) for b in g] for g in groups],tail=enc(tail))
        print(json.dumps(result))
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(1)
