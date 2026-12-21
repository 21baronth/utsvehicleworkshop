"""Run with python tests/panel_sweep.py .../Content/Paks/veh. Reads source models only."""
from pathlib import Path
import sys,json,math
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import (Studio,stock_assets,package,body_triangles,PARTS,ANCHOR,mesh_label,STOCK,
                    fit_parts,rotated,sockets,read_vector,cross,sub)
from panel_editor import Editor,blank
from panel_builder import MODES,decorate,collisions

def sweep(veh):
    files=stock_assets(veh.parent/STOCK)
    orig={}
    for part in PARTS:
        name=mesh_label('Hamster',part)
        pkg=package(files,name)[1]
        orig[part]=body_triangles(pkg,name)
        if part=='Body':
            pos={k:list(read_vector(pkg,d,'RelativeLocation')) for k,_,d in sockets(pkg) if k in ANCHOR.values()}
    results=[]
    for path in sorted(veh.rglob('*')):
        ext=path.suffix.lower()
        if ext not in ('.obj','.glb','.fbx'):continue
        obj=SimpleNamespace(cache={},orig=orig,image=False,texture_on=SimpleNamespace(get=lambda:False))
        config=dict(axis={'.obj':8,'.glb':4,'.fbx':0}[ext],scale='100 100 100',offset='0 0 0',
                    flip=False,mode=1,path=str(path))
        split={}
        groups={'Body':Studio.geometry(obj,'Body',config,split)}
        settings=dict(sockets={k:v[:] for k,v in pos.items()})
        fit_parts(files,orig,groups,settings,ANCHOR,rotated,split)
        editor=Editor(files,groups,orig,settings,ANCHOR,False)
        def area(t):
            a,b,c=t
            return sum(q*q for q in cross(sub(b,a),sub(c,a)))
        a,b,c=max(editor.base['Body'],key=area)
        d=tuple(x+y-z for x,y,z in zip(b,c,a))
        lo,hi=[tuple(map(f,zip(*(p for t in editor.base['Body'] for p in t)))) for f in (min,max)]
        counts=editor.action(dict(op='find'))['openings']
        if counts:
            assert editor.action(dict(op='fill'))['overlay']
            assert not editor.action(dict(op='undo'))['overlay']
        for mode in MODES:
            pts={'Box':[lo,hi],'Bridge edges':[a,b,c,d]}.get(mode,[a,b,c])
            editor.items=[dict(blank(1),mode=mode,points=pts,collision=True)]
            saved=json.loads(json.dumps(editor.action(dict(op='apply'))['saved']))
            s=dict(settings,builtPanels=saved)
            result=decorate(groups,s,strict=True)
            assert len(result['Body'][96])>len(groups['Body'].get(96,[]))
            boxes=collisions(groups,s)['Body']
            assert boxes and all(min(size)>0 and all(map(math.isfinite,center+size+rot)) for center,size,rot in boxes)
        print('PASS',path.name,len(counts),'closed boundaries',flush=True)
        results.append(len(counts))
    print(len(results),'models,',len(MODES)*len(results),'mode checks,',sum(bool(x) for x in results),'with openings')

if __name__=='__main__':sweep(Path(sys.argv[1]))
