"""Run with python tests/orbit.py <stock PAK> <SUV.utsvehicle> [output PNG]."""
import math,sys,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch

def check(stock,project,output=None):
    from depth_view import render_pixels
    from studio import tk,Studio,fd,stock_assets
    # Two coincident projections switch which face is nearer across the image.
    first=('#ff0000',[(0,0,-1),(100,0,1),(0,100,-1)])
    second=('#0000ff',[(0,0,0),(100,0,0),(0,100,0)])
    for order in ([first,second],[second,first]):
        buf=render_pixels(order,lambda v:v,100,100)
        assert buf[4*10]>0 and buf[4*80+2]>0
    root=tk.Tk();root.withdraw()
    app=Studio(root,stock_assets(stock),stock.parent)
    with patch.object(fd,'askopenfilename',return_value=str(project)):app.open_project()
    c=app.c
    with patch.object(c,'winfo_width',return_value=800),patch.object(c,'winfo_height',return_value=600):
        assert len(app.scene)>3600
        for i in range(36):
            app.angle=math.radians(10*i)
            app.draw(True)
            assert app.layer.width()==800 and app.layer.height()==600
            assert not app.layer.transparency_get(400,300)
        app.angle=-.8
        app.draw()
        if output:app.layer.write(str(output),format='png')
    root.destroy()
    print('Depth order and 36 desktop SUV angles passed')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(Path(__file__).resolve().parents[1]/'dist/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.20.0.zip') as z:z.extractall(tmp)
        sys.path.insert(0,tmp)
        check(*[Path(arg).resolve() for arg in sys.argv[1:]])
