"""Small binary fixtures exercise the FBX reader used by both editions."""
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from formats import model


def prop(value):
    if isinstance(value, bytes):
        return b'R' + struct.pack('<I',len(value)) + value
    if isinstance(value, str):
        return b'S' + struct.pack('<I', len(value)) + value.encode('ascii')
    if isinstance(value, int):
        return b'I' + struct.pack('<i', value)
    kind, values = value
    raw = zlib.compress(struct.pack('<' + kind * len(values), *values))
    return kind.encode() + struct.pack('<III', len(values), 1, len(raw)) + raw


def node(name, *properties, children=()):
    return name, properties, children


def binary(layers, version, objects=(), connections=()):
    header = struct.Struct('<QQQB' if version >= 7500 else '<IIIB')
    end = bytes(header.size)
    data = bytearray(b'Kaydara FBX Binary  \x00\x1a\x00' + struct.pack('<I', version))

    def write(name, properties, children):
        start = len(data)
        payload = b''.join(map(prop, properties))
        data.extend(end + name.encode() + payload)
        for child in children:
            write(*child)
        if children:
            data.extend(end)
        header.pack_into(data, start, len(data), len(properties), len(payload), len(name))

    geometry = node('Geometry', 1, 'Body', 'Mesh', children=[
        node('Vertices', ('d', (0,0,0, 1,0,0, 1,1,0, 0,1,0))),
        node('PolygonVertexIndex', ('i', (0,1,-3, 0,2,-4))),
        *layers,
    ])
    write(*node('Objects', children=[geometry,*objects]))
    if connections:write(*node('Connections',children=connections))
    return data + end


def link(index, layer=0):
    return node('Layer', layer, children=[
        node('LayerElement', children=[node('Type', 'LayerElementNormal'), node('TypedIndex', 0)]),
        node('LayerElement', children=[node('Type', 'LayerElementUV'), node('TypedIndex', index)]),
    ])


def channel(index, mapping, coords, indices=None):
    fields = [node('MappingInformationType', mapping),
              node('ReferenceInformationType', 'Direct' if indices is None else 'IndexToDirect'),
              node('UV', ('d', coords))]
    if indices is not None:
        fields.append(node('UVIndex', ('i', indices)))
    return node('LayerElementUV', index, children=fields)


class FbxUVTest(unittest.TestCase):
    coords = (0,0, 1,0, 1,1, 0,.75)
    paint = channel(0, 'ByPolygonVertex', coords, (0,1,2, 3,2,0))
    lightmap = channel(1, 'AllSame', (.5,.5))
    expected = [((0,1),(1,1),(1,0)), ((0,.25),(1,0),(0,1))]

    def read(self, *layers, named=False, version=7400):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'example.fbx'
            path.write_bytes(binary(layers, version))
            return [uv for _, _, uv in model(path, named)]

    def test_primary_layer_preserves_uv_seam(self):
        for named in (False, True, 'objects'):
            for version in (7400, 7500):
                with self.subTest(named=named, version=version):
                    uv = self.read(self.paint, self.lightmap, link(0), link(1, 1),
                                   named=named, version=version)
                    self.assertEqual(uv, self.expected)

    def test_nonzero_primary_link_beats_order_and_index_zero(self):
        self.assertEqual(self.read(link(1), self.lightmap, self.paint), [((.5,.5),)*3]*2)

    def test_no_layer_table_or_uv(self):
        self.assertEqual(self.read(self.lightmap, self.paint), self.expected)
        self.assertEqual(self.read(self.paint, self.lightmap), self.expected)
        self.assertEqual(self.read(self.lightmap), [((.5,.5),)*3]*2)
        self.assertEqual(self.read(), [None, None])

    def test_control_point_and_polygon_mappings(self):
        for mapping in ('ByVertice', 'ByVertex', 'ByControlPoint'):
            uv = self.read(channel(0, mapping, self.coords))
            self.assertEqual(uv, [self.expected[0], ((0,1),(1,0),(0,.25))])
        uv = self.read(channel(0, 'ByVertice', self.coords, (3,2,1,0)))
        self.assertEqual(uv, [((0,.25),(1,0),(1,1)), ((0,.25),(1,1),(0,1))])
        self.assertEqual(self.read(channel(0, 'ByPolygon', self.coords, (3,1))),
                         [((0,.25),)*3, ((1,1),)*3])

    def test_direct_corners_keep_tiling_and_invert_v_once(self):
        coords = (-1,.25, 0,1, 1,1, 2,.75, 1,1, 0,0)
        self.assertEqual(self.read(channel(0, 'ByPolygonVertex', coords)),
                         [((-1,.75),(0,0),(1,0)), ((2,.25),(1,0),(0,1))])

    def test_bad_primary_data_does_not_silently_use_secondary(self):
        for coords, indices in [(self.coords, (-1,)), (self.coords, (4,)),
                                (self.coords, (1,2)), ((0,1,2), None),
                                ((float('nan'),0), None)]:
            with self.subTest(coords=coords, indices=indices), self.assertRaises(ValueError):
                self.read(channel(0, 'ByPolygonVertex', coords, indices), self.lightmap)


if __name__ == '__main__':
    unittest.main()
