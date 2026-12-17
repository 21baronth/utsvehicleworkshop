"""Run with an optional original game PAK. No GUI, game or project file required."""
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import game_preview as preview
from depth_view import render_pixels
from studio import scene_inputs, preview_parts, stock_assets, package, body_triangles, mesh_label, PARTS
from fitting import sockets
from Build_SIERRA import read_vector

def glass():
    def at(z):return [(0,0,z),(4,0,z),(0,4,z)]
    pane=(preview.GLASS,at(-1))
    body=('#333333',at(0))
    def draw(*scene):return render_pixels(scene,lambda v:v,5,5)
    assert draw(body,pane)==draw(pane,body,pane)!=draw(body)
    assert draw(body,(preview.GLASS,at(1)))==draw(body)
    assert 0<draw(pane)[3]<255

def motion():
    scene=[(0,[(0,0,0)]),(1,[(2,2,3)])]
    pose={'tires':[dict(key='FL',yaw=90,center=(1,2,7))]}
    moved=preview.wheel_pose(scene,{'PreviewFL':range(1,2)},pose,3)
    assert moved[1][1]==((1,3,7),) and moved[0]==scene[0] and scene[1][1]==[(2,2,3)]
    s={'sockets':{'socSteeringWheel':[0,0,0]}}
    key=deepcopy(scene_inputs(s,'Game preview'))
    simple=deepcopy(scene_inputs(s,'Auto'))
    s['sockets']['socSteeringWheel'][0]=20
    assert key!=scene_inputs(s,'Game preview') and simple==scene_inputs(s,'Auto')

def stock(path):
    files=stock_assets(path)
    assert not any(Path(k).stem in preview.EXTRAS for k in files)
    assert all(preview.mesh(files,k) for k in (preview.TIRE,preview.RIM,*filter(None,preview.DASH.values())))
    orig={}
    for part in PARTS:
        label=mesh_label('Hamster',part)
        orig[part]=body_triangles(package(files,label)[1],label)
    pkg=package(files,'SM_Car_Hamster_Body')[1]
    mounts={k:list(read_vector(pkg,data,'RelativeLocation') or (0,0,0)) for k,_,data in sockets(pkg)}
    s=dict(sockets=mounts,cabin='stock',doorCount=2,disabledPanels=['DoorTrunk'])
    obj=SimpleNamespace(orig=orig)
    saved=deepcopy((orig,s))
    def view(name,tracing=False):
        return preview_parts(obj,files,{}, {},s,None,name,tracing=tracing)[0]
    plain=view('Full build')
    game=view('Game preview')
    assert all(game['Preview'+k] for k in ('FL','FR','RL','RR'))
    assert game['Equipment'] and game['Windshield'][preview.GLASS]
    assert 'DoorTrunk' not in game and 'DoorRearLeft' not in game and 'DoorFrontLeft' in game
    cut=view('Cabin cutaway')
    assert 'DoorFrontLeft' not in cut and 'Windshield' not in cut and cut['Equipment']
    assert view('Game preview',True)=={'Body':orig['Body']}
    assert 'Equipment' not in plain and view('Full build')==plain
    assert (orig,s)==saved
    print('Stock assembly, cutaway, disabled parts and project isolation passed')

if __name__=='__main__':
    glass()
    motion()
    print('Glass depth, wheel pose and cache invalidation passed')
    if len(sys.argv)>1:stock(Path(sys.argv[1]))
