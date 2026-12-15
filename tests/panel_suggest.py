"""Run with the veh folder and a temporary output directory."""
import sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy

def check(veh,out):
    from studio import Studio,tk,fd,STOCK,stock_assets,export,rotated
    from panels import clearance
    from motion import SWING
    def tri(*points):return tuple((p,(0,0,1),(0,0)) for p in points)
    # A stationary obstacle crosses the arc of an opening hood.
    fixture={k:{} for k in SWING}
    fixture['Hood']={0:[tri((100,0,0),(100,1,0),(99,0,0))]}
    anchors={k:k for k in SWING}
    pos={k:[0,0,0] for k in anchors}
    for z,expected in [(50,True),(200,False)]:
        fixture['Body']={0:[tri((60,-30,z),(115,-30,z),(85,40,z))]}
        assert ('Hood' in clearance(fixture,fixture,pos,anchors,rotated))==expected
    root=tk.Tk();root.withdraw()
    files=stock_assets(veh.parent/STOCK)
    app=Studio(root,files,veh.parent)
    src=next(veh.glob('*suburban*/SUV_02.obj'))
    out.mkdir(exist_ok=True)
    with patch.object(fd,'askopenfilename',return_value=str(src)):app.load()
    app.set(app.uid,'VWAUT070')
    app.assemble_parts()
    app.tabs.select(6)
    app.panel.set('Hood');app.read_panel()
    before=deepcopy(app.groups)
    pivot=app.positions['socHood'][:]
    app.suggest_cut()
    assert app.groups==before and app.trace
    app.cancel_trace()
    assert app.groups==before and app.positions['socHood']==pivot
    app.suggest_cut();app.trace_done()
    assert app.generated['Hood']
    print(app.fit['Hood'],len(app.generated['Hood']),flush=True)
    app.reset_panel()
    assert app.groups==before and app.positions['socHood']==pivot
    app.suggest_cut();app.trace_done()
    project=out/'SUV.utsvehicle'
    with patch.object(fd,'asksaveasfilename',return_value=str(project)):app.save_project()
    body=deepcopy(app.groups)
    with patch.object(fd,'askopenfilename',return_value=str(project)):app.open_project()
    assert app.groups==body
    export(files,'Hamster',app.uid.get(),app.groups,app.settings(),out/'SUV.pak',veh.parent)
    app.check_clearance();print(app.contact.cget('text'))
    app.tabs.select(7);closed=app.scene[:];app.all_pose(100)
    assert app.scene!=closed
    app.all_pose(0);assert app.scene==closed
    # With splitting off, exercise the six directions on a single combined mesh.
    app.tabs.select(6);app.reset()
    with patch.object(fd,'askopenfilename',return_value=str(src)):app.load()
    app.axis.current(8);app.apply()
    for key in ('DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight','Hood','DoorTrunk'):
        app.panel.set(key);app.read_panel();app.suggest_cut()
        app.trace_done()
        assert app.generated[key] and app.fit[key]['originalPivot']
    root.destroy()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:
        with zipfile.ZipFile(Path(__file__).resolve().parents[1]/'dist/UTS_Vehicle_Workshop_0.7.0.zip') as z:z.extractall(t)
        sys.path.insert(0,t)
        check(*[Path(p).resolve() for p in sys.argv[1:]])
