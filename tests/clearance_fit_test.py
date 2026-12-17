"""Regression tests for opt-in clearance fixes. No game files required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import clearance_fit as cf
from interior import solid
from studio import ANCHOR,rotated


def block(center,size):
    return list(solid(center,size))


class ClearanceTests(unittest.TestCase):
    def setUp(self):
        self.door = 'DoorFrontLeft'
        self.rear = 'DoorTrunk'
        self.settings = dict(sockets={'socDoorLeft':[80,-65,95],'socTrunkDoor':[-185,0,55]})
        self.groups = {
            'Body':{0:block((82,-65,90),(3,12,110))+block((-175,0,66),(40,100,8))},
            self.door:{0:block((-50,-3,0),(100,6,110))},
            self.rear:{0:block((-12,0,-5),(24,90,14))}}
        self.issues = [['socDoorLeft','door'],['socTrunkDoor','flap']]

    def review(self,parts=None):
        return cf.plans(None,self.groups,{},self.settings,ANCHOR,rotated,
                        parts or {},self.groups,self.issues)

    def test_review_is_read_only_and_selection_is_independent(self):
        before = deepcopy(self.settings)
        plans = self.review()
        self.assertEqual(self.settings,before)
        self.assertEqual(len(plans),2)
        cf.apply(self.settings,json.loads(json.dumps(plans[:1])))
        self.assertEqual(self.settings['sockets']['socTrunkDoor'],before['sockets']['socTrunkDoor'])
        self.assertNotIn('dropGate',self.settings)
        self.assertLess(self.settings['sockets']['socDoorLeft'][1],-70)
        self.assertEqual([p['title'] for p in self.review()],['Rear flap'])

    def test_protect_authored_panels(self):
        self.settings['collisionParts'] = {self.rear:{}}
        self.assertEqual(self.review({self.door:{}}),[])
        self.settings['fit'] = {self.door:dict(source='Pickup')}
        self.assertEqual(self.review(),[])

    def test_no_tall_hatch_conversion(self):
        self.groups[self.rear][0] = block((-12,0,33),(24,90,90))
        self.settings['disabledPanels'] = [self.door]
        self.assertEqual(self.review(),[])

    def test_do_not_offer_a_blocked_door(self):
        self.groups['Body'][0] += block((35,-100,100),(60,10,60))
        self.assertNotIn('Front left door',[p['title'] for p in self.review()])

    def test_trim_is_rigid_and_keeps_uv_normals_and_glass(self):
        mesh = {0:block((0,0,0),(50,5,50))+block((4,6,0),(10,2,2)),
                1:block((0,0,35),(50,1,20))}
        saved = deepcopy(mesh)
        shifted = cf.trim_offsets(mesh,[dict(start=12,count=12,x=-2)])
        self.assertEqual(mesh,saved)
        self.assertEqual(shifted[1],mesh[1])
        self.assertEqual(shifted[0][:12],mesh[0][:12])
        for a,b in zip(shifted[0][12:],mesh[0][12:]):
            for (p,n,uv),(q,m,st) in zip(a,b):
                self.assertEqual((p[0]+2,*p[1:],n,uv),(*q,m,st))
        for start,count,dx in [(24,12,-1),(12,99,-1),(12,12,8)]:
            with self.assertRaises(ValueError):
                cf.trim_offsets(mesh,[dict(start=start,count=count,x=dx)])

    def test_equipment_rejects_liner_intersection(self):
        pins = dict(zip(cf.BAY,([50,0,22],[40,20,20],[58,0,23])))
        s = dict(sockets=pins,engineBay=dict(center=[50,0,0],size=[80,70,60],mode='Stock donor'))
        files = SimpleNamespace(layouts={'Hamster':{'bay':{k:(p,[0,0,0]) for k,p in pins.items()}}})
        def component(files,label,mount):
            return block(mount[0],{'VRUM':(16,18,10),'Radiator':(4,22,18),'Battery':(6,6,6)}[label])
        body = {0:block((50,0,-2),(90,80,2))}
        hood = {0:block((50,0,55),(85,75,2))}
        with patch.object(cf.bay,'source',return_value=(body,hood)), patch.object(cf.bay,'component',component):
            with patch.object(cf.bay,'mesh',return_value=block((50,0,22),(1,50,40))):
                self.assertIsNone(cf.equipment(files,{}, {},s,'VRUM'))
            with patch.object(cf.bay,'mesh',return_value=[]):
                plan = cf.equipment(files,{}, {},s,'VRUM')
                self.assertLess(plan['change']['sockets']['socEngine'][0],50)
                self.assertNotIn('engineBay',plan['change'])
                self.assertEqual(pins['socEngine'][0],50)


if __name__=='__main__':
    unittest.main()
