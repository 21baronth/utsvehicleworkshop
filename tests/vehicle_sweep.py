"""Run with python tests/vehicle_sweep.py path/to/veh [path/to/report.csv] [--surface]."""
import sys,csv,zipfile,tempfile,math
from pathlib import Path
from types import SimpleNamespace
def sweep(veh,report,surface=False):
    from studio import Studio,stock_assets,package,body_triangles,PARTS,ANCHOR,mesh_label,STOCK,fit_parts,rotated,generate
    files=stock_assets(veh.parent/STOCK)
    orig={}
    from studio import sockets,read_vector
    for part in PARTS:
        n=mesh_label('Hamster',part)
        p=package(files,n)[1]
        orig[part]=body_triangles(p,n)
        if part=='Body':pos={k:list(read_vector(p,d,'RelativeLocation')) for k,_,d in sockets(p) if k in ANCHOR.values()}
    results=[]
    for path in sorted(veh.rglob('*')):
        ext=path.suffix.lower()
        if ext not in ('.obj','.glb','.fbx'):continue
        obj=SimpleNamespace(cache={},orig=orig,image=False,texture_on=SimpleNamespace(get=lambda:False))
        config=dict(axis=8 if ext=='.obj' else 4 if ext=='.glb' else 0,scale='100 100 100',offset='0 0 0',flip=False,mode=1,path=str(path))
        split={}
        groups={'Body':Studio.geometry(obj,'Body',config,split)}
        fit_parts(files,orig,groups,dict(sockets=pos),ANCHOR,rotated,split)
        auto=generate(groups,'Surface' if surface else 'Balanced',pos)
        for key,boxes in auto.items():
            if surface:
                assert 1<=len(boxes)<=(96 if key=='Body' else 16)
                for c,d,r in boxes:assert min(d)>0 and all(map(math.isfinite,c+d+r))
                continue
            assert 1<=len(boxes)<=(48 if key=='Body' else 4)
            limits=[[(x-h/2-.001,x+h/2+.001) for x,h in zip(center,size)] for center,size,_ in boxes]
            for c,d,r in boxes:assert min(d)>0 and all(map(math.isfinite,c+d))
            points={v[0] for ts in groups[key].values() for t in ts for v in t}
            assert all(any(all(a<=x<=b for x,(a,b) in zip(v,bb)) for bb in limits) for v in points),(path,key)
        results.append([str(path.relative_to(veh)),ext,len(auto)-1,sum(map(len,auto.values()))])
    if report:
        with open(report,'w',encoding='utf8',newline='') as f:
            w=csv.writer(f);w.writerow(['File','Format','Named panels','Generated boxes']);w.writerows(results)
    print(len(results),'models passed,',sum(r[2] for r in results),'named panels')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(Path(__file__).resolve().parents[1]/'dist/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.19.0.zip') as z:z.extractall(folder)
        sys.path.insert(0,folder)
        args=[a for a in sys.argv[1:] if a!='--surface']
        sweep(Path(args[0]).resolve(),args[1] if len(args)>1 else None,'--surface' in sys.argv)
