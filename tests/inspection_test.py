"""Run with Python. Optionally supply a stock PAK for the asset checks."""
import json
import math
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import cabin_fit as cf
import inspection as ins
import driver_pose as rig

STOCK = Path(sys.argv.pop()) if len(sys.argv)>1 and sys.argv[-1].lower().endswith('.pak') else None


def plane(z):
    a,b,c,d = [((x,y,z),None,None) for x,y in ((-90,-70),(90,-70),(90,70),(-90,70))]
    return {0:[(a,b,c),(a,c,d)]}


class Inspection(unittest.TestCase):
    def setUp(self):
        self.layout = {'drop':0,'roof':None}
        self.refs = {cf.DRIVER:[-42,1,52],cf.WHEEL:[29,-42,131],cf.TAPE:[48,0,116],
                     'armInside':[-33,-45,177],'childMagnitola':[34,0,119]}
        self.files = SimpleNamespace(_cabin_anchors=self.refs)
        self.s = {'sockets':{k:self.refs[k][:] for k in cf.POINTS}}

    def sync(self):
        return cf.sync(self.files,{},self.layout,self.s)

    def test_parent_and_manual_trim_survive_reload(self):
        self.sync()
        self.s['sockets'][cf.WHEEL][2] += 4
        self.sync()
        self.s['sockets'][cf.DRIVER][0] += 21
        self.assertEqual(self.sync(),[-12,-45,177])
        self.assertEqual(self.s['sockets'][cf.WHEEL],[50,-42,135])
        self.s = json.loads(json.dumps(self.s))
        snapshot = deepcopy(self.s)
        self.sync()
        self.assertEqual(snapshot,self.s)
        self.s['cabinFrame']['linkWheel'] = False
        self.s['sockets'][cf.DRIVER][0] += 3
        self.sync()
        self.assertEqual(self.s['sockets'][cf.WHEEL],[50,-42,135])

    def test_explicit_pair_wins(self):
        self.sync()
        self.s['sockets'].update(socDriver=[152,1,38],socSteeringWheel=[188,-44,133])
        self.sync()
        self.assertEqual(self.s['sockets'][cf.WHEEL],[188,-44,133])

    def test_socket_checks_ignore_omitted(self):
        s = self.s
        s['sockets'].update(socCassette=[1186,0,116],socHolder=[-555,0,99])
        s['omittedSockets'] = ['socHolder']
        orig = {'Body':{0:plane(0)[0]+plane(180)[0]}}
        issues = ins.quick(self.files,{},orig,s,{},layout=self.layout)
        self.assertEqual([k for k,_ in issues],[cf.TAPE])
        for bad in ([math.nan,0,0],[2,4],[True,1,0],['x',1,0]):
            s['sockets'][cf.TAPE] = bad
            with self.assertRaisesRegex(ValueError, 'socCassette'):
                ins.validate_points(s)

    def test_hand_and_arm_geometry(self):
        frames = rig.frames()
        self.assertEqual(len(frames),25)
        self.assertEqual(len(frames[12]['ring']),48)
        for i,arm in enumerate(rig.BONES):
            j = 9+6*i
            self.assertLess(math.dist(frames[12]['body'][j][1],arm[1]),.0001)
            self.assertLess(math.dist(frames[12]['body'][j+1][1],arm[2]),.0001)
            for frame in frames:
                for k in [0,1]:
                    segment = frame['body'][j+k]
                    self.assertAlmostEqual(math.dist(*segment[:2]),math.dist(arm[k],arm[k+1]),places=4)
        self.assertNotEqual(frames[0]['body'],frames[-1]['body'])

    def test_disconnected_glass(self):
        self.assertFalse(ins.glass_check(plane(100),{0:[tuple(((x/3,y/3,z),n,uv) for (x,y,z),n,uv in t)
                                                     for t in plane(0)[0]]},(0,0,100)))
        self.assertTrue(ins.glass_check(plane(100),{},(0,0,100)))
        pane = {0:[tuple(((x/4,y/4,z),n,uv) for (x,y,z),n,uv in t) for t in plane(0)[0]]}
        self.assertIn('float',ins.glass_check(plane(100),pane,(0,0,34)))
        self.assertIn('pivot',ins.glass_check(plane(100),plane(100),(0,0,0)))

    def test_manual_collision_modes(self):
        shape = dict(kind='Box',size=[12,8,24],center=[-245,-109,100],rotation=[0,45,0],mode='QueryOnly')
        areas = [dict(label='Fuel clearance',center=[-245,-100,100])]
        s = {'collisionParts':{'Body':{'shapes':[shape]}}}
        original = deepcopy(s)
        self.assertTrue(ins.access_checks(areas,ins.collision_tests(None,{},s),{}))
        self.assertEqual(original,s)
        for mode in ('NoCollision','PhysicsOnly'):
            shape['mode']=mode
            self.assertFalse(ins.access_checks(areas,ins.collision_tests(None,{},s),{}))

    @unittest.skipUnless(STOCK,'Supply a stock PAK to verify cooked access targets')
    def test_cooked_access(self):
        from standalone import stock_assets, compile_car, package, export_bytes, read_vector
        files = stock_assets(STOCK)
        s = self.s
        s['sockets'].update(socDriver=[138.15,.78,37.55],socFuelCap=[-242,-100,108])
        areas = ins.zones(files,{},s)
        self.assertEqual([a['label'] for a in areas],['Enter','Exit','Landing','Fuel clearance'])
        vehicle = compile_car(files,'Hamster','VWTESTFIT',{},s)
        car = package(vehicle,'CAR_VWTESTFIT')[1]
        for name,area in zip(('boxEnterLeft','boxExitLeft','arrExitPosition'),areas):
            data=export_bytes(car,name+'_GEN_VARIABLE')
            self.assertLess(math.dist(read_vector(car,data,'RelativeLocation'),area['center']),.001)
        self.assertAlmostEqual(areas[0]['half'][2],12.31,places=2)

    @unittest.skipUnless(STOCK,'Supply a stock PAK to verify the factory baseline')
    def test_factory_baseline(self):
        from studio import PARTS, ANCHOR, rotated, mesh_label, body_triangles
        from standalone import stock_assets, package, sockets, read_vector, fuel_mount
        files = stock_assets(STOCK)
        orig = {}
        for part in PARTS:
            name = mesh_label('Hamster',part)
            orig[part] = body_triangles(package(files,name)[1],name)
        mesh = package(files,'SM_Car_Hamster_Body')[1]
        pins = {k:list(read_vector(mesh,data,'RelativeLocation')) for k,_,data in sockets(mesh)
                if read_vector(mesh,data,'RelativeLocation') and not k.startswith('Wheel')}
        pins[ins.FUEL] = fuel_mount(package(files,'CAR_Hamster')[1])
        s = dict(sockets=pins,autoCollision='Stock',cabin='stock')
        self.assertEqual(ins.inspect(files,{},orig,s,ANCHOR,rotated)['issues'],[])
        pins['socRadiator'] = list(pins['socEngine'])
        self.assertTrue(list(ins.equipment_checks(files,s,'VRUM')))


if __name__ == '__main__':
    unittest.main()
