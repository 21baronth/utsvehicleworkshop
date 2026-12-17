"""Run with the veh folder and a temporary output directory."""
import sys
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy

def check(veh,out):
    from studio import Studio,tk,fd,STOCK,stock_assets,export,rotated
    from materials import export_settings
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
    assert app.highlight and any(col=="#39f6c4" for col,_ in app.highlight)
    app.cancel_trace()
    assert app.groups==before and app.positions['socHood']==pivot
    app.suggest_cut();app.trace_done()
    assert app.generated['Hood']
    print(app.fit['Hood'],len(app.generated['Hood']),flush=True)
    app.reset_panel()
    assert app.groups==before and app.positions['socHood']==pivot
    from types import SimpleNamespace
    app.suggest_cut()
    with patch.object(app.c,'winfo_width',return_value=770),patch.object(app.c,'winfo_height',return_value=540):
        app.draw()
        a,b=app.handles[:2]
        x,y=[(i+j)/2 for i,j in zip(a,b)]
        app.trace_click(SimpleNamespace(x=x,y=y,state=0))
        app.trace_move(SimpleNamespace(x=x,y=y-18))
        assert len(app.trace)==5 and app.trace[1][1]>app.trace[0][1]
        app.cut_command('Undo');assert len(app.trace)==4
        app.cut_command('Redo');assert len(app.trace)==5
        shape=deepcopy(app.trace)
        for cmd in ('Copy','Clear','Paste','Flip U','Undo'):app.cut_command(cmd)
        assert app.trace==shape
        app.angle=.32;app.pitch=1.15;app.pan_x=30;app.pan_y=12;app.draw()
        x,y=app.handles[1]
        app.trace_click(SimpleNamespace(x=x,y=y,state=0))
        assert app.vertex==1
        app.cut_command('Round corner');assert len(app.trace)==9
        app.cut_command('Undo');assert app.trace==shape
        app.snap_mode.set('Grid 1 cm')
        assert all(v==round(v) for v in app.trace_coords(SimpleNamespace(x=x,y=y)))
        app.snap_mode.set('Free')
        for mode in ('Edge','Vertex'):
            app.snap_mode.set(mode)
            assert len(app.trace_coords(SimpleNamespace(x=x,y=y)))==3
            app.whole.set(False)
            assert len(app.trace_coords(SimpleNamespace(x=x,y=y)))==2
            app.whole.set(True)
        app.snap_mode.set('Free')
        app.cut_command('Delete');assert len(app.trace)==4
        app.cut_command('Undo');assert app.trace==shape
    app.trace_done()
    saved=deepcopy(app.groups)
    app.project_step(False);assert not app.fit.get('Hood')
    app.project_step(True);assert app.groups==saved
    with patch.object(app.c,'winfo_width',return_value=770),patch.object(app.c,'winfo_height',return_value=540):
        app.draw()
        for modifier in (0,1,4):
            x,y,u,v,k,anchor=app.axes[0]
            old=deepcopy(app.settings())
            app.trace_click(SimpleNamespace(x=x,y=y,state=modifier))
            app.trace_move(SimpleNamespace(x=x+5*u,y=y+5*v))
            app.axis_finish(None)
            assert app.settings()!=old
            app.project_step(False);assert app.settings()==old

    app.trace_start();assert app.trace==shape
    app.cut_command('Clear');app.cancel_trace()
    assert app.groups==saved
    app.trace_start();app.trace_done()
    assert app.groups==saved and app.fit['Hood']['originalPivot']==pivot
    project=out/'SUV.utsvehicle'
    with patch.object(fd,'asksaveasfilename',return_value=str(project)):app.save_project()
    body=deepcopy(app.groups)
    with patch.object(fd,'askopenfilename',return_value=str(project)):app.open_project()
    assert app.groups==body
    export(files,'Hamster',app.uid.get(),app.groups,export_settings(app,app.settings()),out/'SUV.pak',veh.parent)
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
        if key.endswith('Right'):
            app.cut_command('Mirror opposite cut')
            assert app.trace==app.fit[key.replace('Right','Left')]['outline']
        if key=='Hood':
            original=deepcopy(app.trace)
            app.find_seams()
            assert app.trace!=original
            app.cut_command('Undo');assert app.trace==original
        app.set(app.gap,'0.5');app.follow.set(True)
        app.trace_done()
        assert app.fit[key]['follow'] and app.fit[key]['gap']==.5
        assert app.generated[key] and app.fit[key]['originalPivot']
    root.destroy()
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
    check(*[Path(p).resolve() for p in sys.argv[1:]])
