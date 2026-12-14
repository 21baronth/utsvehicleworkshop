"""Convert the supplied SIERRA OBJ geometry to an inlined UE 4.27 static mesh."""

from math import isfinite, sqrt
from pathlib import Path
from zipfile import Path as ZipPath
from zipfile import ZipFile

from CookedEdits import CORE, ENGINE, add_imports
from PakKit import pack, unpack
from VehicleEdits import rename_asset, replace_export

DONOR = "SM_Prop_Truck_Rusted_01"
MODEL = "SM_SIERRA98_Body"
FARM_MATERIAL = "/Game/PolygonFarm/Materials/Mat_PolygonFarm_01_A"
BADGER_MATERIAL = "/Game/PolygonStreetRacer/Materials/Mat_PolygonStreetRacer_01_A"
PAINT_MATERIAL = "/Game/_EFFECTS/Painting/MAT_CarPaint"
PAINT_SURFACE = 5
REAR_BRAKE_SURFACE = 6
REAR_REVERSE_SURFACE = 7
REAR_BLINK_SURFACE = 8
METAL_SURFACE = 9
BADGER_GLASS_SLOT = 7
DOOR_GLASS_SLOTS = {"SM_Car_Farmer_DoorLeft": 0, "SM_Car_Sparrow_DoorRight": 2}
CLEAR_GLASS_UV = (0, 1)
MATERIAL_RECORD_SIZE = 36
# Render sections, position buffer and native bounds within each stock export.
RENDER_LAYOUTS = {
    DONOR: (765, 813, 596698, 0),
    "SM_Car_Farmer_DoorLeft": (1421, 1541, 51310, 1),
    "SM_Car_Sparrow_DoorRight": (1421, 1541, 44374, 0),
    "SM_Car_Farmer_Hood": (1093, 1177, 31962, 1),
    "SM_Car_Farmer_TrunkDoor": (810, 858, 7795, 0),
    "SM_CarPickup_Body": (3346, 3646, 880647, 0),
    "SM_CarFarmer_Windshield": (736, 784, 4041, 0),
}
# Centers of neutral, paint and lamp swatches in the stock Farm atlas.
SURFACES = {
    0: (249, 349), 2: (265, 359), 3: (270, 383), 4: (265, 365),
    5: (244, 345), 6: (96, 335), 7: (265, 365), 9: (267, 372),
    10: (248, 351), 11: (268, 377), 12: (265, 361), 13: (265, 376),
    14: (235, 327), 15: (239, 331), 17: (245, 346), 20: (234, 326),
    21: (135, 368), 22: (267, 375), 23: (241, 332), 24: (266, 374),
    25: (269, 370), 26: (244, 334),
}


def obj_mesh(archive, number):
    positions, normals, triangles = [], [], []
    name = f"model_{number}.obj"
    stream = (archive / name).open("rb") if isinstance(archive, (Path, ZipPath)) else archive.open(name)
    with stream as source:
        for line in source:
            fields = line.split()
            if not fields:
                continue
            if fields[0] == b"v":
                positions.append(tuple(map(float, fields[1:])))
            elif fields[0] == b"vn":
                x, y, z = map(float, fields[1:])
                normals.append(unit((-y, x, z)))
            elif fields[0] == b"f":
                split = [corner.split(b"/") for corner in fields[1:]]
                corners = tuple((int(p[0])-1, int(p[-1])-1) for p in split)
                if len(corners) != 3:
                    raise ValueError("Expected a triangulated SIERRA model")
                if len({v for v, _ in corners}) == 3:
                    triangles.append(corners)
    return positions, normals, triangles


def convert(point):
    x, y, z = point
    return 215-2.43*y, 2.65*(x-81.5), 2.56*(z-18.56)+64.4


def wheel_face(points):
    return all((x < 51.3 or x > 111.6) and z < 37
               and (-27.6 < y < 10.2 or 126.5 < y < 163.7) for x, y, z in points)


def cross(a, b):
    return a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]


def unit(xyz):
    length = sqrt(sum(x*x for x in xyz))
    if not isfinite(length) or length < 1e-10:
        return (0.0, 0.0, 1.0)
    return tuple(x/length for x in xyz)


def read_geometry(path: Path):
    vertices, normals, indices, uvs = [], [], [], []
    mapping = {}
    with ZipFile(path) as archive:
        for number, (u, v) in SURFACES.items():
            points, directions, faces = obj_mesh(archive, number)
            for tri in faces:
                source = [points[p] for p, _ in tri]
                if number in (0, 3) and wheel_face(source):
                    continue
                if number == 7 and all(10 < y < 98 and z > 58 for _, y, z in source):
                    continue
                a, b, c = map(convert, source)
                face = cross(tuple(v-u for u, v in zip(a, b)), tuple(v-u for u, v in zip(a, c)))
                if sum(x*x for x in face) < 1e-7:
                    continue
                for point, (_, direction) in zip((a, c, b), (tri[0], tri[2], tri[1])):
                    normal = directions[direction]
                    key = tuple(round(x, 3) for x in point+normal) + (u, v)
                    index = mapping.get(key)
                    if index is None:
                        index = len(vertices)
                        mapping[key] = index
                        vertices.append(point)
                        normals.append(normal)
                        uvs.append((u/640, v/640))
                    indices.append(index)
    return vertices, normals, indices, uvs


def make_buffers(vertices, normals, indices, uvs, uv_channels=2):
    count = len(vertices)
    positions = b"".join(pack("fff", *vertex) for vertex in vertices)
    tangents = bytearray()
    texcoords = bytearray()
    for (x, _, z), normal, uv in zip(vertices, normals, uvs):
        reference = (0, 0, 1) if abs(normal[2]) < 0.95 else (0, 1, 0)
        tangent = unit(cross(reference, normal))
        tangents += pack("8b", *(round(127*v) for v in tangent), 127,
                         *(round(127*v) for v in normal), 127)
        lightmap = ((x+302)/700, z/300)
        texcoords += pack(f"{2*uv_channels}e", *uv, *(lightmap*(uv_channels-1)))

    result = b"\x01\x08" + pack("4I", 12, count, 12, count) + positions
    result += b"\x01\x00" + pack("6I", uv_channels, count, 0, 0, 8, count) + tangents
    result += pack("II", 4, uv_channels*count) + texcoords
    result += b"\x01\x00" + bytes(8)  # No vertex-color stream.

    wide = len(vertices) > 65535
    kind = "I" if wide else "H"
    primary = pack(f"{len(indices)}{kind}", *indices)
    triangles = list(zip(indices[0::3], indices[1::3], indices[2::3]))
    reverse = b"".join(pack("3"+kind, a, c, b) for a, b, c in triangles)
    # Match duplicate vertices at OBJ normal seams for depth rendering.
    welded = {}
    remap = [welded.setdefault(point, i) for i, point in enumerate(vertices)]
    depth = b"".join(pack("3"+kind, remap[a], remap[b], remap[c]) for a, b, c in triangles)
    reversed_depth = b"".join(pack("3"+kind, remap[a], remap[c], remap[b]) for a, b, c in triangles)
    # These stock materials have no tessellation. Populate boundary adjacency
    # for the donor's optional index stream.
    adjacency = b"".join(pack("12"+kind, a, b, c, a, b, b, c, c, a, a, b, c) for a, b, c in triangles)
    index_buffers = (primary, reverse, depth, reversed_depth, adjacency)
    for buffer in index_buffers:
        result += pack("III", wide, 1, len(buffer)) + buffer + bytes(4)
    result += bytes(16)  # Empty editor wireframe indices.
    totals = pack("III", len(positions)+len(tangents)+len(texcoords)+sum(map(len, index_buffers)),
                  len(depth), len(reverse)+len(reversed_depth))
    return result, totals


def material_records(package, stock):
    for count in range(1, 33):
        start = len(stock) - 4 - count*MATERIAL_RECORD_SIZE
        if start > 0 and unpack("i", stock, start)[0] == count:
            material_refs = [unpack("iii", stock, start+4+i*MATERIAL_RECORD_SIZE) for i in range(count)]
            if all(-len(package.imports) <= ref <= 0 and 0 <= label < len(package.names) and number >= 0
                   for ref, label, number in material_refs):
                return start, material_refs
    raise ValueError("Could not read the native material slots")


def mesh_material_slots(package, stock, slots, trim_material, painted, metal, extra_trim):
    start, material_refs = material_records(package, stock)
    records = [bytes(stock[at:at+MATERIAL_RECORD_SIZE])
               for at in range(start+4, start+4+len(material_refs)*MATERIAL_RECORD_SIZE, MATERIAL_RECORD_SIZE)]

    def append_material(path, label, template, kind="Material"):
        material = path.rsplit("/", 1)[-1]
        add_imports(package, [("Package", CORE, path, None), (kind, ENGINE, material, path)])
        package.append_names([label])
        index = len(records)
        records.append(pack("i", package.ref(material)) + package.fname(label) + template[12:])
        return index

    if painted:
        paint_ref = package.ref("MAT_CarPaint") if "MAT_CarPaint" in package.imports else None
        paint = next((i for i, (ref, _, _) in enumerate(material_refs) if ref == paint_ref), None)
        if paint is None:
            paint = append_material(PAINT_MATERIAL, "SIERRAExteriorPaint", records[0])
        elif paint in slots.values():
            trim = append_material(trim_material, "SIERRAStaticTrim", records[paint])
            slots = {surface: trim if slot == paint else slot for surface, slot in slots.items()}
        slots[PAINT_SURFACE] = paint
    if metal:
        path, kind = metal
        slots[METAL_SURFACE] = append_material(path, "SIERRAMetalTrim", records[0], kind)
    if extra_trim:
        slots[0] = append_material(FARM_MATERIAL, "SIERRAStaticTrim", records[0])
    return stock[:start] + pack("i", len(records)) + b"".join(records), slots


def patch_mesh(package, geometry, donor=DONOR, name=MODEL, local_game_path=None, metal=None):
    rename_asset(package, donor, name)
    if local_game_path:
        folder, mesh = local_game_path.rsplit("/", 1)
        original_folder = ("/Game/_ITEMS/Doors/Sparrow" if donor == "SM_Car_Sparrow_DoorRight"
                           else "/Game/_ITEMS/Doors/Farmer")
        if donor == "SM_CarPickup_Body":
            original_folder = "/Game/_CARS/Pickup/Meshes"
        rename_asset(package, original_folder+"/"+name, folder+"/"+mesh)
    if donor == "SM_Car_Sparrow_DoorRight":
        rename_asset(package, BADGER_MATERIAL, FARM_MATERIAL)
        rename_asset(package, "Mat_PolygonStreetRacer_01_A", "Mat_PolygonFarm_01_A")
    vertices, normals, indices, uvs, *ranges = geometry
    surfaces = ranges[0] if ranges else [(0, 0, len(indices))]
    _, size, start = package.export_entry(name)
    stock = package.exports[start:start+size]
    sections_at, positions_at, bounds_at, material = RENDER_LAYOUTS[donor]
    section_count = (positions_at-sections_at-12)//36
    if stock[positions_at:positions_at+6] != b"\x01\x08\x0c\0\0\0" or unpack("I", stock, sections_at-4)[0] != section_count:
        raise ValueError("Unexpected model export layout")
    prefix = bytearray(stock[:sections_at])
    slots = {
        "SM_CarPickup_Body": (0,1,BADGER_GLASS_SLOT,2,3,0,4,5,6),
        "SM_Car_Farmer_DoorLeft": (1,2,DOOR_GLASS_SLOTS["SM_Car_Farmer_DoorLeft"]),
        "SM_Car_Sparrow_DoorRight": (0,1,DOOR_GLASS_SLOTS["SM_Car_Sparrow_DoorRight"]),
        "SM_CarFarmer_Windshield": (0,0,0),
    }.get(donor, (material,))
    slots = dict(enumerate(slots))
    painted = any(surface == PAINT_SURFACE for surface, _, _ in surfaces)
    if painted or metal:
        trim = BADGER_MATERIAL if donor in ("SM_Car_Farmer_DoorLeft", "SM_Car_Sparrow_DoorRight") else FARM_MATERIAL
        stock, slots = mesh_material_slots(package, stock, slots, trim, painted, metal, bool(metal and not painted))

    # Match native render bounds to the converted mesh, including the top-level
    # ExtendedBounds metadata used by the component.
    limits = [(min(axis), max(axis)) for axis in zip(*vertices)]
    origin = tuple((lo+hi)/2 for lo, hi in limits)
    extents = tuple((hi-lo)/2 for lo, hi in limits)
    radius = max(sqrt(sum((v-o)**2 for v, o in zip(point, origin))) for point in vertices)
    bounds_start = prefix.index(package.fname("ExtendedBounds"))+49
    bounds_end = bounds_start+159
    for prop, kind, values, tag_size in (("Origin", "StructProperty", origin, 49),
                                         ("BoxExtent", "StructProperty", extents, 49),
                                         ("SphereRadius", "FloatProperty", (radius,), 25)):
        at = prefix.index(package.fname(prop)+package.fname(kind), bounds_start, bounds_end)+tag_size
        prefix[at:at+4*len(values)] = pack("f"*len(values), *values)

    uv_channels = 7 if donor == "SM_CarFarmer_Windshield" else 2
    buffers, totals = make_buffers(vertices, normals, indices, uvs, uv_channels)
    # Preserve the donor's material slots and collision asset. The unused
    # render sections have no faces, leaving their cooked metadata valid.
    sections = bytearray()
    for surface, first, count in surfaces:
        used_indices = indices[first:first+count]
        opaque = int(surface != 2)
        sections += pack("9I", slots[surface], first, count//3, min(used_indices), max(used_indices),
                         opaque, opaque, 0, 1)
    section_count = max(section_count, len(surfaces))
    prefix[-4:] = pack("I", section_count)
    sections += pack("9I", material, len(indices), 0, 0, 0, 0, 0, 0, 0)*(section_count-len(surfaces))
    tail = bytes(8 + 12*(section_count-1)) + totals + bytes(stock[bounds_at-7:bounds_at])
    tail += pack("7f", *origin, *extents, radius) + bytes(stock[bounds_at+28:])
    payload = prefix + sections + stock[positions_at-12:positions_at] + buffers + tail
    replace_export(package, name, payload)
