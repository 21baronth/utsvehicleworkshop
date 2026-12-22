"""Run with Python from any folder. No game installation is needed."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from vehicle_book import DIRECTORY, ROOT, register_workshop


class BookExport(unittest.TestCase):
    uid = 'VWBOOK0001'
    stem = ROOT + '_CARS/VWBOOK0001/CAR_VWBOOK0001'

    def setUp(self):
        self.vehicle = {self.stem + '.uasset': b'header', self.stem + '.uexp': b'data'}

    def registration(self, settings):
        files = self.vehicle.copy()
        path = register_workshop(files, self.uid, settings)
        self.assertEqual(path, DIRECTORY + 'workshop.vwbook0001.json')
        marker = DIRECTORY + 'Registry/VB' + b'workshop.vwbook0001'.hex()
        self.assertEqual(files.keys() - self.vehicle.keys(),
                         {path, marker + '.uasset', marker + '.uexp'})
        self.assertEqual(files[marker + '.uasset'][:4], bytes.fromhex('c1832a9e'))
        data = json.loads(files[path])
        self.assertEqual(data['spawn']['class'],
                         '/Game/_CARS/VWBOOK0001/CAR_VWBOOK0001.CAR_VWBOOK0001_C')
        return data, files[marker + '.uexp']

    def test_old_project(self):
        record, table = self.registration({})
        self.assertEqual(record['name'], self.uid)
        self.assertEqual(record['spawn']['distance_cm'], 950)
        self.assertTrue(record['discoverable'])
        self.assertIn(b'vehicle\0', table)
        self.assertNotIn('author', record)
        dashboard, _ = self.registration({'interior': {'name': '  Desert    Fog '},
                                          'vehicleBook': {'name': ' '}})
        self.assertEqual(dashboard['name'], 'Desert Fog')

    def test_revision(self):
        a, _ = self.registration({})
        options = dict(author='Équipe', name='Courier', version='1.2',
                       distance_cm=2000, discoverable=False)
        b, table = self.registration({'vehicleBook': options, 'key': 'F8',
                                      'skin': 'private.png', 'active': True})
        self.assertEqual(a['id'], b['id'])
        self.assertEqual(b['spawn']['distance_cm'], 2000)
        self.assertFalse(b['discoverable'])
        for value in [b'Courier\0', 'Équipe  /  1.2'.encode('utf-16le'),
                      b'spawnonly\0', b'2000\0', b['spawn']['class'].encode('ascii')]:
            self.assertIn(value, table)
        self.assertNotIn(b'private.png', table)
        self.assertNotIn('skin', b)

    def test_no_partial_registration(self):
        for option in [{'distance_cm': 949}, {'distance_cm': 2001}, {'distance_cm': True},
                       {'author': 'X'*37}, {'version': 'x'*17}, {'name': 'N'*41},
                       {'discoverable': 1}, {'name': 'bad\0name'}]:
            with self.subTest(option=option):
                files = self.vehicle.copy()
                with self.assertRaises(ValueError):
                    register_workshop(files, self.uid, {'vehicleBook': option})
                self.assertEqual(files, self.vehicle)
        with self.assertRaises(ValueError):
            register_workshop({}, self.uid, {})
        register_workshop(self.vehicle, self.uid, {})
        original = self.vehicle.copy()
        with self.assertRaises(ValueError):
            register_workshop(self.vehicle, self.uid, {'vehicleBook': {'name':'New'}})
        self.assertEqual(original, self.vehicle)


if __name__ == '__main__':
    unittest.main()
