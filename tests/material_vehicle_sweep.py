"""Run with python tests/material_vehicle_sweep.py path/to/veh [path/to/stock.pak].
Read-only. Use the rendered skin and warnings in the JSON report for review.
"""
import json,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import Studio,stock_assets,mesh_label,body_triangles,package,STOCK
import materials

def check(path,orig,files):
    obj=SimpleNamespace(cache={},orig=orig,image=False,texture_on=SimpleNamespace(get=lambda:True))
    item=dict(path=str(path),materials=materials.source.local(path),sourceTransforms=True,
              axis=4 if path.suffix.lower()=='.glb' else 0,mode=1,flip=False,
              scale='100 100 100',offset='0 0 0')
    item['axis']=materials.initial_axis(obj,item,'Body')
    materials.prepare(obj,files,{'Body':item},None)
    groups=Studio.geometry(obj,'Body',item)
    src=materials.sources(obj,item)
    checks=materials.inspect(src)
    plan=obj.material_plan
    if 99 in groups:
        assert plan.image is not None
        assert all(materials.healthy([v[2] for v in tri]) for tri in groups[99])
    return dict(name=path.name,slots={k:len(v) for k,v in groups.items()},maps=len(src.images),
                atlas=plan.image.size if plan.image else None,
                issues={k:len(v) for k,v in checks.items()},notes=plan.notes)

def sweep(veh,stock):
    files=stock_assets(stock)
    name=mesh_label('Hamster','Body')
    orig={'Body':body_triangles(package(files,name)[1],name)}
    for path in sorted(veh.rglob('*')):
        if path.is_file() and path.suffix.lower() in ('.obj','.glb','.fbx'):
            try:yield check(path,orig,files)
            except Exception as exc:yield dict(name=path.name,error=type(exc).__name__+' '+str(exc))

if __name__=='__main__':
    folder=Path(sys.argv[1])
    results=list(sweep(folder,Path(sys.argv[2]) if len(sys.argv)>2 else folder.parent/STOCK))
    print(json.dumps(results,indent=2))
    if not results or any('error' in row for row in results):sys.exit(1)
