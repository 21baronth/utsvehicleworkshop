"""Run with no arguments, or supply the stock PAK to verify the cooked components."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))

from mount_fit import front_glass, fuel_clearance


def pane(a, b, c, d):
    return [tuple((v, None, None) for v in tri) for tri in [(a,b,c), (a,c,d)]]


def test_glass():
    body = {0: pane((-300,-100,0), (-300,100,0), (300,100,0), (300,-100,0))}
    front = []
    for y in [-65, 2]:
        front += pane((264,y,120), (264,y+63,120), (235,y+63,176), (235,y,176))
    fixed = pane((-280,-60,99), (-280,60,99), (-280,60,159), (-280,-60,159))
    fixed += pane((10,-95,110), (120,-95,110), (120,-95,160), (10,-95,160))
    fixed += pane((250,-50,206), (250,50,206), (250,50,226), (250,-50,226))
    assert front_glass(fixed + front, body) == (front, fixed)
    assert front_glass(front, body) == (front, [])
    assert front_glass(fixed[:2], body) == (fixed[:2], [])


def test_latch():
    center = [-241.82,-100.39,108.28]
    panel = ([-202,-98,86], [180,9.6,89], [0,0,0])
    far = ([-202,98,86], [180,9.6,89], [0,0,0])
    assert fuel_clearance([panel], {}) == [panel]
    pieces = fuel_clearance([panel, far], {'sockets': {'socFuelCap': center}})
    assert pieces[-1] == far and len(pieces) == 5
    area = 0
    for p, size, rot in pieces[:-1]:
        assert any(abs(p[i]-center[i]) >= size[i]/2+12-1e-5 for i in (0,2))
        area += size[0]*size[2]
    assert abs(area - (180*89-24*24)) < 1e-5


def cooked(stock):
    from standalone import stock_assets, package, compile_car, export_bytes, read_vector
    from Handling import wheel_templates
    files = stock_assets(stock)
    settings = dict(sockets={'socDriver':[138.15,.78,37.55]}, Track=-48.704,
                    Wheelbase=-29.6378, AxleShift=105.2064, Height=-10,
                    tireFit=.6911, tireStop=35.2804, cabin='stock')
    out = compile_car(files, 'Hamster', 'VWTESTMNT', {}, settings)
    car = package(out, 'CAR_VWTESTMNT')[1]
    base = package(files, 'CAR_Hamster')[1]
    def vector(key, prop='RelativeLocation'):
        return read_vector(car, export_bytes(car, key+'_GEN_VARIABLE'), prop)
    for k, name in [('F','Front'), ('R','Rear')]:
        key = 'meshSuspension'+name
        x,y,_ = vector(key)
        sy = vector(key, 'RelativeScale3D')[1]
        left, right = y-185.23*sy, y-4.11*sy
        assert abs(left+right)<.05 and 61<right<70.648, (name,left,right)
        for side, extent in [('L',left), ('R',right)]:
            wheel = wheel_templates(car)[k+side]
            hub = read_vector(car, export_bytes(car, wheel), 'RelativeLocation')
            assert abs(hub[0]-x)<.05 and 5<abs(hub[1]-extent)<7
            pad = 'meshBrakePad'+k+side
            stock_scale = read_vector(base, export_bytes(base, pad+'_GEN_VARIABLE'), 'RelativeScale3D')
            for fitted, original in zip(vector(pad, 'RelativeScale3D'), stock_scale):
                assert abs(fitted-original*settings['tireFit']/.95)<1e-5
            assert abs(vector(pad)[1]-hub[1])<2 and abs(vector(pad)[1])>abs(extent)
    enter, leave, landing = [vector(name) for name in ('boxEnterLeft','boxExitLeft','arrExitPosition')]
    assert all(abs(v[0]-144)<40 for v in (enter,leave,landing)), (enter,leave,landing)
    assert landing[1]<leave[1]<-90 and landing[2]<leave[2]


if __name__ == '__main__':
    test_glass()
    test_latch()
    if len(sys.argv)>1:
        cooked(Path(sys.argv[1]))
    print('Mount fitting checks passed')
