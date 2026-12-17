"""Run with no assets, or pass the stock PAK and one or more fitted workshop PAKs."""
import json
import math
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import cabin_fit as cf
from standalone import read_pak,stock_assets,package,export_bytes,read_vector,sockets

def surface(x,y,width,length,height):
    a,b,c,d=[((u,v,height),(0,0,1),(0,0)) for u,v in
             ((x,y),(x+length,y),(x+length,y+width),(x,y+width))]
    return [(a,b,c),(a,c,d)]

def check():
    refs={cf.DRIVER:[-42,1,52],cf.WHEEL:[29,-42,131],cf.TAPE:[48,0,116],
          'armInside':[-33,-45,177],'childMagnitola':[34,0,119]}
    files=SimpleNamespace(_cabin_anchors=refs)
    stock=dict(roof=None,drop=0)
    layout=dict(roof=168,drop=33)
    def cab(x):
        return {0:surface(x,-62,42,54,65)+surface(x-12,-62,42,12,118)
                  +surface(-110,-85,170,240,168)+surface(-110,-85,170,240,38)}
    settings=dict(sockets={k:refs[k][:] for k in cf.POINTS})
    assert cf.sync(files,{},stock,settings)==refs['armInside']
    assert all(settings['sockets'][k]==refs[k] for k in cf.POINTS)
    assert cf.seat({0:surface(-60,-60,60,120,68)},refs[cf.DRIVER],168) is None
    first=cf.fitted(refs,cab(0),layout,settings)
    second=cf.fitted(refs,cab(24),layout,settings)
    for k in (cf.DRIVER,cf.WHEEL):
        assert abs(second[k][0]-first[k][0]-24)<.001
    groups={'Body':cab(0)}
    camera=cf.sync(files,groups,layout,settings)
    assert first==settings['sockets']
    saved=deepcopy(settings)
    assert cf.sync(files,groups,layout,settings)==camera and settings==saved
    pins=settings['sockets']
    pins[cf.DRIVER][0]+=7
    assert abs(cf.sync(files,groups,layout,settings)[0]-camera[0]-7)<1e-6
    wheel=cf.fitted(refs,cab(0),layout,settings,focus=cf.WHEEL)
    assert list(wheel)==[cf.WHEEL] and abs(wheel[cf.WHEEL][0]-first[cf.WHEEL][0]-7)<1e-6
    settings['interior']={'mounts':{'Radio':[57,6,91]}}
    cf.sync(files,groups,layout,settings)
    assert math.dist(pins[cf.TAPE],[71,6,88])<1e-6
    pins[cf.TAPE][0]+=2
    settings['interior']['mounts']['Radio'][0]-=5
    cf.sync(files,groups,layout,settings)
    assert math.dist(pins[cf.TAPE],[68,6,88])<1e-6
    assert cf.fitted(refs,cab(0),layout,settings,focus=cf.TAPE)=={cf.TAPE:[66,6,88]}
    legacy={'sockets':{cf.DRIVER:[-13,2,25],cf.WHEEL:[49,-42,138],cf.TAPE:[47,0,115]}}
    cf.sync(files,groups,layout,legacy)
    assert legacy['sockets']=={cf.DRIVER:[-13,2,25],cf.WHEEL:[49,-42,114.9],cf.TAPE:[47,0,91.9]}
    snapshot=deepcopy(legacy)
    cf.sync(files,groups,layout,legacy)
    assert legacy==snapshot
    print('Seat geometry, fallback, camera tracking, wheel grip, radio edits and legacy conversion passed')

def verify(files,path):
    out=read_pak(path)
    manifest=json.loads(next(v for k,v in out.items() if '/VWManifest/' in k))
    uid=manifest['uid']
    s=manifest['settings']
    mesh=package(out,'SM_Car_'+uid+'_Body')[1]
    car=package(out,'CAR_'+uid)[1]
    pins={n:read_vector(mesh,d,'RelativeLocation') for n,_,d in sockets(mesh) if n in cf.POINTS}
    for k in cf.POINTS:
        assert math.dist(pins[k],s['sockets'][k])<.001,k
    refs=cf.stock(files)
    def pos(key):
        return read_vector(car,export_bytes(car,key+'_GEN_VARIABLE'),'RelativeLocation')
    assert math.dist(cf.translate(refs[cf.TAPE],pos('childMagnitola'),refs['childMagnitola']),pins[cf.TAPE])<.001
    assert math.dist(cf.steering(pins[cf.DRIVER]),pins[cf.WHEEL])<.001
    assert math.dist(cf.eye(refs,pins[cf.DRIVER],{}),pos('armInside'))<.001
    assert pos('actorScaleSpeedometer')[0]>pins[cf.WHEEL][0]
    print(path.name,'exported coordinates, cockpit camera and radio offset passed')

if __name__=='__main__':
    check()
    if len(sys.argv)>1:
        stock=stock_assets(Path(sys.argv[1]))
        for filename in sys.argv[2:]:verify(stock,Path(filename))
