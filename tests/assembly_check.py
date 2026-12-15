"""Check assembly against a local model folder and original game PAK."""
import sys
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy

def sweep(veh):
    from studio import (stock_assets,STOCK,PARTS,package,mesh_label,body_triangles,sockets,read_vector,
                        Studio,assemble,ANCHOR,fit_parts,rotated,generate)
    from assembly import mesh_box
    f=stock_assets(veh.parent/STOCK)
    orig={}
    for part in PARTS:
        label=mesh_label('Hamster',part)
        p=package(f,label)[1]
        orig[part]=body_triangles(p,label)
        if part=='Body':initial={k:list(read_vector(p,d,'RelativeLocation')) for k,_,d in sockets(p) if read_vector(p,d,'RelativeLocation') and not k.startswith('Wheel')}
    for file in sorted(veh.rglob('*')):
        if file.suffix.lower() not in ('.obj','.glb','.fbx'):continue
        parts={'Body':dict(path=str(file),axis=0,flip=False)}
        s=dict(sockets=deepcopy(initial))
        obj=SimpleNamespace(cache={},orig=orig,image=None,texture_on=SimpleNamespace(get=lambda:False))
        report=assemble(parts,s,orig,f,ANCHOR,initial,'Smart')
        sep={}
        groups={'Body':Studio.geometry(obj,'Body',parts['Body'],sep)}
        fit_parts(f,orig,groups,s,ANCHOR,rotated,sep)
        boxes=generate(groups,'Balanced',s['sockets'])
        assert boxes.get('Body')
        for k in sep:
            if k=='Wheel':continue
            before=mesh_box(sep[k])
            after=mesh_box(groups[k])
            assert max(abs(u-v-off) for a,b,off in zip(before,after,s['sockets'][ANCHOR[k]]) for u,v in zip(a,b))<.001
        if file.stem=='SUV_02':
            assert len(groups)==6 and parts['Body']['axis']==8
            assert abs(s['Wheelbase']+f.layouts['Hamster']['wheelbase']-332.1)<.1
            assert abs(s['Track']+f.layouts['Hamster']['track']-173.6)<.1
        print(file.name,parts['Body']['axis'],len(groups)-1,report,flush=True)
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
    sweep(Path(sys.argv[1]).resolve())
