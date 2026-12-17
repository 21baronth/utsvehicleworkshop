"""Run with python tests/holder_manager_test.py [original-game.pak]."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import holders
from interior import solid
from motion import notch_band
from studio import ANCHOR,stock_assets
from standalone import compile_car

PAK=Path(sys.argv.pop()) if len(sys.argv)>1 and sys.argv[-1].endswith('.pak') else None


class Editor(unittest.TestCase):
    def setUp(self):
        self.box={0:list(solid((0,0,130),(600,200,180)))}
        self.s=dict(holders=[],sockets={})
        self.manager=holders.Manager(None,{'Body':self.box},{},self.s,ANCHOR)

    def test_layouts_and_counts(self):
        for preset in holders.PRESETS:
            for count in range(11):
                rows=holders.layout(self.box,count,preset)
                holders.validate(rows)
                self.assertEqual(len(rows),count)
                for r in rows:
                    self.assertEqual(abs(r['pos'][1]),102)
                    self.assertEqual(r['rot'][2],0)
        with self.assertRaises(ValueError):holders.layout(self.box,11,'Car')

    def test_edit_selection(self):
        m=self.manager
        m.edit('layout',dict(preset='Camper',value=3))
        m.edit('rot',dict(value=[15,10,-10]))
        self.assertEqual(m.rows[0]['rot'],[0,10,0])
        m.edit('upright',dict(value=False))
        m.edit('rot',dict(value=[15,10,-10]))
        m.edit('mirror',{})
        self.assertEqual(m.rows[3]['rot'],[-15,170,-10])
        m.edit('straighten',{})
        self.assertEqual(m.rows[3]['rot'],[0,170,0])
        m.edit('side',dict(value='Rear'))
        self.assertEqual(m.rows[3]['pos'][0],-302)
        m.edit('side',dict(value='Front'))
        self.assertEqual(m.rows[3]['pos'][0],302)
        m.edit('count',dict(value=0))
        self.assertEqual(m.rows,[])

    def test_invalid_data(self):
        row=holders.layout(self.box,1,'Truck')[0]
        for rows in ([row,row],[dict(row,pos=[0,0,float('nan')])],[dict(row,part='Hood')]):
            with self.assertRaises(ValueError):holders.validate(rows)

    def test_notch_preserves_depth(self):
        points=[[10,0],[100,0],[100,100],[64,100],[53,65],[35,100],[10,100]]
        for k in ['Hood','DoorFrontLeft','DoorTrunk']:
            spec=dict(gap=.25,outline=points,pivot=[0]*3)
            expected=notch_band(k,spec)
            self.assertIsNotNone(expected)
            picked=[xy+[80] for xy in points]
            original=deepcopy(picked)
            self.assertEqual(notch_band(k,dict(spec,outline=picked)),expected)
            self.assertEqual(picked,original)
            picked[0]=points[0]
            self.assertEqual(notch_band(k,dict(spec,outline=picked)),expected)


@unittest.skipUnless(PAK,'Supply original game PAK')
class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files=stock_assets(PAK)

    def test_original_and_upright(self):
        stock=holders.stock(self.files,{})
        self.assertEqual(len(stock),6)
        self.assertGreater(stock[0]['rot'][2],10)
        new=holders.stock(self.files,dict(uprightHolders=True))
        self.assertEqual(len(new),4)
        self.assertTrue(all(r['rot'][2]==0 for r in new))
        self.assertEqual(holders.stock(self.files,dict(omittedSockets=holders.NAMES[:4])),[])

    def test_mesh_tables_and_clearance(self):
        from workspace_controls import active_sockets
        body={0:list(solid((0,0,130),(600,200,180)))}
        rows=holders.layout(body,10,'Van')
        for i,r in enumerate(rows):r['kind']=holders.KINDS[i%3]
        for parts in ([],['DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight','DoorTrunk'],None):
            current=deepcopy(rows) if parts is not None else []
            for i,p in enumerate(parts or []):current[i]['part']=p
            settings=dict(sockets={},holders=json.loads(json.dumps(current)))
            out=compile_car(self.files,'Hamster','VWHOLDERS',{},settings)
            for name in ('Body','DoorTrunk',*(parts or [])):
                active=active_sockets(out,'SM_Car_VWHOLDERS_'+name)
                self.assertEqual(active.intersection(holders.NAMES),{r['name'] for r in current if r['part']==name})
        settings=dict(sockets={},holders=rows)
        m=holders.Manager(self.files,{'Body':body},{},settings,ANCHOR)
        self.assertFalse(m.check())
        m.rows[1]['pos']=m.rows[0]['pos'][:]
        self.assertTrue(any('touch #1' in s for s in m.check()))
        m.action(dict(op='view',value='Right'))
        self.assertEqual(len(m.render()['marks']),5)


if __name__=='__main__':unittest.main()
