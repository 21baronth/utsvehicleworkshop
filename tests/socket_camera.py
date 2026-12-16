"""Check the socket cameras on a stock or imported build. No visible window or live input."""
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import Studio,stock_assets,tk,fd,PARTS

def check(stock,project=None):
    root=tk.Tk()
    root.withdraw()
    try:
        with patch.object(Studio,'guard',lambda self,fn:fn()):
            app=Studio(root,stock_assets(stock),stock.parent)
            root.update()
            if project:
                with patch.object(fd,'askopenfilename',return_value=str(project)):
                    app.open_project()
            app.preview.set('Full build')
            app.tabs.select(1)
            root.update()
            app.update()
            with patch.object(app.c,'winfo_width',return_value=800),patch.object(app.c,'winfo_height',return_value=580):
                check_views(app)
    finally:
        root.destroy()

def check_views(a):
    def select(name):
        a.socket.set(name)
        a.socket_read()
    def camera():
        return a.angle,a.pitch,a.zoom,getattr(a,'pan_x',0),getattr(a,'pan_y',0)
    def mouse(x,y):
        return SimpleNamespace(x=x,y=y,state=0)
    def centered():
        point=a.positions[a.socket.get()]
        assert a.project(point)[:2]==(400,290)
    select('socDriver')
    assert a.cabin_view and a.c.find_withtag('cabin')
    saved=camera()
    settings=deepcopy(a.settings())
    doors=[i for name in PARTS[1:5] for i in a.ranges.get(name,())]
    assert doors
    source=a.closed
    a.socket_views['orbit'].invoke()
    centered()
    assert not a.cabin_view and a.socket_center is not None
    assert a.scene is source and a._rendered_scene is a.open_cabin
    assert len(a.open_cabin)==len(source)-len(doors)
    hidden=set(doors)
    assert a.open_cabin==[tri for i,tri in enumerate(source) if i not in hidden]
    assert not a.socket_visible('socDoorLeft')
    a.trace_click(mouse(100,100))
    a.trace_move(mouse(145,130))
    a.axis_finish(mouse(145,130))
    assert camera()[0]!=saved[0]
    centered()
    assert a.settings()==settings
    a.socket_step(1)
    assert a.socket.get()=='socSteeringWheel' and a._rendered_scene is a.open_cabin
    centered()
    a.view_inverted.set(True)
    a.draw()
    x,y,u,v,axis,point=next(row for row in a.axes if row[4]==0)
    old=point[:]
    a.trace_click(mouse(x,y))
    a.trace_move(mouse(x+5*u,y+5*v))
    a.axis_finish(mouse(x,y))
    new=a.positions['socSteeringWheel']
    assert abs(new[0]-old[0]-5)<.02 and new[1:]==old[1:]
    assert a.socket_center==tuple(old)
    a.socket_views['orbit'].invoke()
    centered()
    a.socket_step(1)
    assert a.socket.get()=='socCassette'
    centered()
    a.socket_views['exterior'].invoke()
    assert camera()==saved and a._rendered_scene is a.open_cabin
    a.socket_views['seat'].invoke()
    assert a.cabin_view
    a.right_press(mouse(80,100))
    assert a.right_orbit
    a.drag(mouse(116,125))
    a.right_release(mouse(116,125))
    assert not a.cabin_view and a._rendered_scene is a.open_cabin
    centered()
    a.socket_step(1)
    assert a.socket.get()=='socWindshield'
    assert a._rendered_scene is a.closed and a.closed is source
    assert a.settings()['sockets']['socDoorLeft']==settings['sockets']['socDoorLeft']
    select('socDoorLeft')
    assert a.socket_visible('socDoorLeft')
    assert a._rendered_scene is source
    select('socDriver')
    a.tabs.select(0)
    a.change_tab(None)
    assert camera()==saved and a.socket_center is None and a._rendered_scene is a.closed
    print('Socket camera checks passed with',len(source),'triangles and',len(doors),'hidden side door triangles')

if __name__=='__main__':
    check(*(Path(a).resolve() for a in sys.argv[1:]))
