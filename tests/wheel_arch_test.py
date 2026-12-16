"""Synthetic fenders and export offsets. No game installation or display needed."""
import sys
import unittest
from unittest.mock import patch
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from wheel_arch import detect, fit, fit_current, guide_mounts
from standalone import wheel
from assembly import assemble
import tire_fit


def shell(centers=(-138, 162), offset=0, scale=1, right=None):
    """Two faceted fenders with flat crowns and tapered shoulders."""
    for side in (-1, 1):
        edge = [(-250, 40)]
        for x in (right if side > 0 and right is not None else centers):
            edge.extend([(x-44, 40), (x-23, 80), (x+23, 80), (x+44, 40)])
        edge.append((250, 40))
        def vertex(x, z):
            return (offset + x * scale, side * 100 * scale, z * scale)
        for (a, z), (b, h) in zip(edge, edge[1:]):
            yield (vertex(a, z), vertex(b, h), vertex(a, 140))
            yield (vertex(a, 140), vertex(b, 140), vertex(b, h))


class ArchTests(unittest.TestCase):
    def setUp(self):
        self.files = SimpleNamespace(
            layouts={'Hamster': {'center': [-30, 0, 45]}},
            wheel_mounts={'FL': (151, -95, 30), 'RL': (-210, -95, 30),
                          'FR': (151, 95, 30), 'RR': (-210, 95, 30)})
        self.settings = dict(Track=5, Height=3, Wheelbase=1, AxleShift=4,
                             sockets={'socHood': [120, 0, 108]}, fit={'Hood': {'outline': []}})

    def test_scale_translation_and_triangle_order(self):
        for factor in (.65, 1, 2):
            rear, front = detect(reversed(list(shell(offset=22, scale=factor))))
            self.assertAlmostEqual(rear.x, 22-138*factor, delta=1.3*factor)
            self.assertAlmostEqual(front.x, 22+162*factor, delta=1.3*factor)

    def test_refit_and_export_both_axles(self):
        original = deepcopy(self.settings)
        groups = {'Body': {0: [[(p, None) for p in t] for t in shell()]}}
        for _ in range(2):
            fit_current(groups, self.files, {'Body': {'mode': 1}}, self.settings)
            for k, v in self.files.wheel_mounts.items():
                x, y, z = wheel(v, k, self.settings)
                self.assertAlmostEqual(x, 162 if k[0] == 'F' else -138, delta=1)
                self.assertEqual(y, -93 if k[1] == 'L' else 93)
                self.assertEqual(z, 20)
            for k, v in guide_mounts(self.files).items():
                x, y, z = wheel(v, k, self.settings)
                self.assertEqual(80 - z - 39, 6)  # six cm crown clearance
            self.assertEqual(self.settings['sockets'], original['sockets'])
            self.assertEqual(self.settings['fit'], original['fit'])

    def test_optional_estimates_and_custom_radius(self):
        fit(shell(), self.files, self.settings, clearance=False)
        self.assertEqual((self.settings['Track'], self.settings['Height']), (5, 3))
        self.settings['engineBay'] = {'tire': [35, 24, 2]}
        fit(shell(), self.files, self.settings)
        self.assertEqual(self.settings['Height'], -6)

    def test_ambiguous_or_unrepresentable_geometry_is_atomic(self):
        before = deepcopy(self.settings)
        for geometry in ([], shell(()), shell((0,)), shell((-150, 0, 150)),
                         shell(right=()), shell(right=(-110, 162)), shell(offset=200)):
            with self.assertRaises(ValueError):
                fit(geometry, self.files, self.settings)
            self.assertEqual(self.settings, before)

    def test_avoid_mixed_donor_or_live_alignment(self):
        for mode, align in ((0, False), (1, True)):
            with self.assertRaises(ValueError):
                fit_current({'Body': {}}, self.files, {'Body': {'mode': mode}}, {'align': align})

    def test_auto_assembly_prefers_wheels_and_falls_back_to_arches(self):
        self.settings['fit'] = {}
        self.files.layouts['Hamster'].update(length=500, wheelbase=361, track=190)
        orig = {'Body': {0: [[(p, None) for p in t] for t in shell()]}}
        def run(geometry, references=()):
            rows = [(('Body', 0), tri, None) for tri in geometry]
            rows += [(('Wheel', 0), (p,)*3, None) for p in references for _ in range(2)]
            parts = {'Body': {'axis': 0, 'path': 'test.obj'}}
            with patch('assembly.model', return_value=rows):
                assemble(parts, self.settings, orig, self.files, {}, {}, 'Preserve', detect=False)
        wheels = [(x, y, 40) for x in (-125, 125) for y in (-80, 80)]
        run(shell(), wheels)
        self.assertEqual(self.settings['Wheelbase'], 250-361)
        self.assertEqual(self.settings['AxleShift'], 0)
        run(shell())
        self.assertAlmostEqual(self.settings['Wheelbase'], 300-361, delta=1)
        self.assertAlmostEqual(self.settings['AxleShift'], 41.5, delta=1)
        previous = deepcopy(self.settings)
        run(shell())
        self.assertEqual(self.settings, previous)
        # A high spare in the road-wheel group skews one of the four centers.
        suspect = wheels + [(-220, 80, 125)]
        run(shell(), suspect)
        self.assertAlmostEqual(self.settings['Wheelbase'], 300-361, delta=1)
        previous = deepcopy(self.settings)
        run(shell(()), suspect)
        self.assertEqual(self.settings, previous)

    def test_sidewall_clipping_and_interior_edge_extrema(self):
        # Both end points of this flat edge are outside the tire.
        tri = ((-70, -3, 60), (70, -3, 60), (2, 4, 60))
        self.assertEqual(tire_fit.interval(tri, 0, 0, 1, 0, 30, 10), (30, 90))
        self.assertEqual(tire_fit.interval(tri, 0, 40, 1, 0, 30, 10)[0], float("inf"))
        self.assertEqual(tire_fit.interval(tri, 0, 0, 0, 1, 30, 1), (30, 90))

    def test_fitted_ceiling_survives_tuning_and_droop(self):
        self.files.tires = dict(radius=49, half=15.2, scale=.95, limit=55, angle=25, travel=10)
        settings = dict(self.settings, ShockAbsorption=91, rearDamping=67)
        fit(shell(), self.files, settings)
        self.assertEqual((settings['ShockAbsorption'], settings['rearDamping']), (91, 67))
        stop = settings['tireStop']
        long = tire_fit.specification(self.files, dict(settings, WheelTravel=140))
        self.assertAlmostEqual(long['limit'], stop)
        self.assertAlmostEqual(long['droop'], long['centers']['FL'][2]-14)
        src = long, tire_fit.nearby(shell(), long)
        for value, height in ((-110, long['droop']), (0, long['rest']), (110, stop)):
            pose = tire_fit.preview(src, 0, value)
            self.assertAlmostEqual(pose['z'], height)
        self.assertAlmostEqual(tire_fit.preview(src, 0, -50)['z'], (long['droop']+long['rest'])/2)
        self.assertLess(tire_fit.specification(self.files, dict(settings, WheelTravel=75))['limit'], stop)
        with self.assertRaises(ValueError):
            tire_fit.specification(self.files, dict(settings, Height=settings['Height']+12))
        for invalid in (float('nan'), True, 65, '1'):
            with self.assertRaises(ValueError):
                tire_fit.specification(self.files, dict(settings, tireStop=invalid))
        legacy = dict(settings)
        del legacy['tireStop']
        self.assertAlmostEqual(tire_fit.specification(self.files, legacy)['limit'], stop, places=3)
        self.assertEqual(tire_fit.specification(self.files, dict(settings, tireFit=None))['limit'], 55)

    def test_stock_size_live_contact_and_suspension_fit(self):
        self.files.tires = dict(radius=49, half=15.2, scale=.95, limit=55, angle=25, travel=10)
        settings = self.settings
        fit(shell(), self.files, settings, clearance=False)
        before = tire_fit.specification(self.files, settings)
        self.assertEqual(before['limit'], 55)
        self.assertAlmostEqual(before['radius'], 46.55)
        src = before, tire_fit.nearby(shell(), before)
        self.assertEqual(len(tire_fit.preview(src, 100, 100)['hits']), 4)
        fit(shell(), self.files, settings)
        fitted = deepcopy(settings)
        spec = tire_fit.specification(self.files, settings)
        self.assertLess(spec['scale'], .95)
        self.assertAlmostEqual(spec['limit']-spec['rest'], 10)
        src = spec, tire_fit.nearby(shell(), spec)
        for turn in range(-100, 101, 10):
            for load in (0, 50, 100):
                pose = tire_fit.preview(src, turn, load)
                self.assertEqual(pose['hits'], [])
                self.assertAlmostEqual(pose['tires'][0]['yaw'], turn/4)
                self.assertEqual(pose['tires'][2]['yaw'], 0)
        fit(shell(), self.files, settings)
        self.assertEqual(fitted, settings)
        with self.assertRaises(ValueError):
            tire_fit.specification(self.files, dict(settings, tireFit=1.5))
        self.files.tires['limit'] = 35
        impossible = dict(settings, WheelTravel=400)
        with self.assertRaises(ValueError):
            fit(shell(), self.files, impossible)
        self.assertEqual(impossible, dict(settings, WheelTravel=400))

    def test_legacy_project_default_and_tuning_limit(self):
        self.assertEqual(wheel((100, -80, 30), 'FL', {}), (100, -80, 30))
        with self.assertRaises(ValueError):
            wheel((100, -80, 30), 'FL', {'AxleShift': 151})


if __name__ == '__main__':
    unittest.main()
