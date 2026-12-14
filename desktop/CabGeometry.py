"""Split the SIERRA's moving panels and furnish the crew cab."""

from contextlib import nullcontext
from collections import defaultdict
from math import cos, sin, tau
from zipfile import Path as ZipPath
from zipfile import ZipFile

from SierraMesh import (CLEAR_GLASS_UV, METAL_SURFACE, PAINT_SURFACE, REAR_BLINK_SURFACE, REAR_BRAKE_SURFACE, REAR_REVERSE_SURFACE,
                       SURFACES, convert, cross, obj_mesh, unit, wheel_face)


HINGES = {"left": (171, -103, 142), "right": (171, 105, 142), "hood": (183, 0, 174),
          "tailgate": (-250, .715, 121.8)}
FUEL_CAP = (-64, -108.5, 143)
WINDSHIELD = (159, 1, 200)
WINDSHIELD_PITCH = -37
ENGINE_MOUNT = (229, 10, 91)
BATTERY_MOUNT = (225, -57, 107)
RADIATOR_MOUNT = (280, 1, 116)
SPOILER_MOUNT = (-235, 1, 175.5)
REAR_LAMP_X = -254.8
REAR_LAMP_Y = (-96.0, 97.43)
REAR_BRAKE_Z = 157.5
REAR_REVERSE_Z = 142.0
TOOLBOX_PIVOT = (-25, 0.65, 188.2)
TOOLBOX_LID_SIZE = (63.4, 207.8, 6.6)
TOOLBOX_WALLS = (
    ((-56, .65, 163.1), (62, 195, 3)),
    ((-85.75, .65, 176.5), (2.5, 195, 24)),
    ((-26.25, .65, 176.5), (2.5, 195, 24)),
    ((-56, -95.6, 176.5), (57, 2.5, 24)),
    ((-56, 96.9, 176.5), (57, 2.5, 24)),
)
BED_DECK = 126.3
BED_REAR, BED_FRONT = -245.35, -23.0
BED_LEFT, BED_RIGHT = -91.0, 93.0
BED_ENTRY = (-249.1, BED_REAR)
BED_FRONT_WALL = ((BED_FRONT, 1, 151), (5, 184, 49.4))
BED_BUMPER = ((-258.1, 1, 102), (20, 196, 21.5))
CAB_FLOOR_TOP, CAB_FLOOR_BOTTOM = 90.0, 84.0
CAB_FLOOR_SECTIONS = ((-19, -7, 100), (-7, 48, 103), (48, 150, 94), (150, 173, 97))
CAB_SILLS = tuple(((108, 1+side*94, 85.5), (112, 20, 8)) for side in (-1, 1))
TAILGATE_INNER_FACE = -245.34
TAILGATE_BOX = ((-250.25, .715, 147.15), (9.82, 181.5, 55.7))
BED_UV = (0.09155, 0.77002)
DASH_PAD_UV = (0.49121, 0.52881)
WIPER_UV = (0.08093, 0.75049)
TRIM = (268, 377)
CLOTH = (270, 383)
VINYL = (267, 372)
METAL = (235, 327)
HOOD_DEPTH = 6.4
GUARD_VERTEX_IDS = {0: (43405, 47681), 25: (0,), 26: (0,)}
REAR_HOUSING_VERTEX_IDS = {0: (50034, 50048), 6: (9864, 9919), 7: (6171, 6226)}
# Lower remnants of the Badger's A-pillars in material section 1.
DASH_PILLAR_FACES = {1783, 1784, 1795, 1796, 1948, 1949, 1952, 1953}


class Mesh:
    def __init__(self):
        self.points, self.normals, self.indices, self.uvs = [], [], [], []
        self.vertices = {}
        self.surfaces = {0: self.indices, **{slot: [] for slot in range(1, METAL_SURFACE+1)}}

    def face(self, polygon, swatch, surface=0):
        if surface == 0 and swatch == SURFACES[6]:
            surface = PAINT_SURFACE
        for i in range(1, len(polygon)-1):
            triangle = polygon[0], polygon[i], polygon[i+1]
            a, b, c = (corner[0] for corner in triangle)
            normal = cross(tuple(y-x for x, y in zip(a, b)), tuple(y-x for x, y in zip(a, c)))
            if sum(x*x for x in normal) < 1e-7:
                continue
            for corner in (triangle[0], triangle[2], triangle[1]):
                point, direction = corner[:2]
                uv = tuple(value/640 for value in swatch) if swatch else corner[2]
                key = tuple(round(x, 3) for x in point+direction)+uv
                index = self.vertices.get(key)
                if index is None:
                    index = len(self.points)
                    self.vertices[key] = index
                    self.points.append(point)
                    self.normals.append(direction)
                    self.uvs.append(uv)
                self.surfaces[surface].append(index)

    def flat(self, points, swatch, surface=0, uv=None):
        a, b, c = points[:3]
        normal = unit(cross(tuple(y-x for x, y in zip(a, b)), tuple(y-x for x, y in zip(a, c))))
        self.face([(p, normal, uv) for p in points], swatch, surface)

    def loft(self, rings, swatch, surface=0):
        self.flat(rings[0][::-1], swatch, surface)
        self.flat(rings[-1], swatch, surface)
        for lower, upper in zip(rings, rings[1:]):
            for i, j in zip(range(len(lower)), (*range(1, len(lower)), 0)):
                self.flat([lower[i], lower[j], upper[j], upper[i]], swatch, surface)

    def cushion(self, center, dimensions, swatch, bevel=4, lean=0, surface=0):
        x, y, z = center
        dx, dy, dz = (value/2 for value in dimensions)
        rings = []
        for height, inset in ((-dz, bevel), (-dz+bevel, 0), (dz-bevel, 0), (dz, bevel)):
            l, r = x-dx+inset+height*lean, x+dx-inset+height*lean
            a, b = y-dy+inset, y+dy-inset
            c = min(bevel, (r-l)/4, (b-a)/4)
            rings.append([(l+c, a, z+height), (r-c, a, z+height), (r, a+c, z+height),
                          (r, b-c, z+height), (r-c, b, z+height), (l+c, b, z+height),
                          (l, b-c, z+height), (l, a+c, z+height)])
        self.loft(rings, swatch, surface)

    def geometry(self, fit, scale, hinge=None):
        origin = fit(hinge) if hinge else (0, 0, 0)
        indices, sections = [], []
        for surface, faces in self.surfaces.items():
            if faces:
                sections.append((surface, len(indices), len(faces)))
                indices.extend(faces)
        return ([tuple(x-o for x, o in zip(fit(p), origin)) for p in self.points],
                [unit(tuple(x/s for x, s in zip(n, scale))) for n in self.normals],
                indices, self.uvs, sections)


def split(polygon, plane):
    inside, outside = [], []
    previous = polygon[-1]
    previous_value = plane(previous[0])
    for corner in polygon:
        value = plane(corner[0])
        if (value >= 0) != (previous_value >= 0):
            fraction = previous_value/(previous_value-value)
            point = tuple(a+fraction*(b-a) for a, b in zip(previous[0], corner[0]))
            normal = unit(tuple(a+fraction*(b-a) for a, b in zip(previous[1], corner[1])))
            inside.append((point, normal))
            outside.append((point, normal))
        (inside if value >= 0 else outside).append(corner)
        previous, previous_value = corner, value
    return inside, outside


DOOR_SEAMS = (
    lambda p: p[0]-46,
    lambda p: p[0]-46-0.19*(120-p[2]),
    lambda p: p[0]-46-0.035*(p[2]-172),
    lambda p: 174-p[0]-0.15*(160-p[2]),
    lambda p: 174-p[0]-0.91*(p[2]-168),
    lambda p: p[2]-85,
    lambda p: 229-p[2],
)


def door_inset(point):
    x, y, z = point
    return 110+0.992*(x-110), y, 151+0.993*(z-151)


def cut_door(polygon, side):
    # Follow the front-door shut line through the window surround and down to the sill.
    outside = []
    for plane in (lambda p: p[1]*side-72, *DOOR_SEAMS):
        polygon, remainder = split(polygon, plane)
        if len(remainder) >= 3:
            outside.append(remainder)
        if len(polygon) < 3:
            return [], outside
    return polygon, outside


def hood_faces(points, faces):
    # The hood is one connected paint island in the supplied OBJ.
    allowed = [(i, face) for i, face in enumerate(faces)
               if all(points[p][0] > 182 and abs(points[p][1]) < 96 and points[p][2] > 150 for p, _ in face)]
    weld = [tuple(round(x, 3) for x in point) for point in points]
    neighbors = {}
    for i, face in allowed:
        for p, _ in face:
            neighbors.setdefault(weld[p], []).append(i)
    first = next(i for i, face in allowed if any(p == 4836 for p, _ in face))
    connected, pending = {first}, [first]
    while pending:
        for p, _ in faces[pending.pop()]:
            for i in neighbors[weld[p]]:
                if i not in connected:
                    connected.add(i)
                    pending.append(i)
            # Each point's neighboring faces need to be traversed only once.
            neighbors[weld[p]].clear()
    if len(connected) < 1500:
        raise ValueError("Could not identify the complete SIERRA bonnet")
    return connected


# Dash pad overlap, front of the pad, underside of the glass seal and engine-bay seam.
COWL_SECTIONS = (
    ((155.5,-92,163.9), (173.5,-92,169.5), (181,-92,171.7), (183.7,-92,171.7)),
    ((151,-82,161.9), (161,-82,163.0), (186,-82,172.9), (187.3,-82,172.9)),
    ((151,-76,163.4), (163,-76,163.5), (186.4,-76,173.45), (189.3,-76,173.42)),
    ((153,-72,171.05), (165,-72,171.10), (186.7,-72,174.25), (190.63,-72,173.77)),
    ((154,-67,171.05), (168,-67,171.10), (187,-67,174.75), (192.3,-67,174.2)),
    ((154,-39,171.05), (169.6,-39,171.10), (189,-39,176.05), (197.5,-39,175.55)),
    ((154,1,171.05), (169.6,1,171.10), (190,1,176.35), (200.25,1,175.8)),
    ((154,41,171.05), (169.6,41,171.10), (189,41,176.05), (197.5,41,175.55)),
    ((154,69,171.05), (168,69,171.10), (187,69,174.75), (192.3,69,174.2)),
    ((153,74,171.05), (165,74,171.10), (186.7,74,174.25), (190.63,74,173.77)),
    ((151,78,163.4), (163,78,163.5), (186.4,78,173.45), (189.3,78,173.42)),
    ((151,84,161.9), (161,84,163.0), (186,84,172.9), (187.3,84,172.9)),
    ((155.5,94,163.9), (173.5,94,169.5), (181,94,171.7), (183.7,94,171.7)),
)


def engine_bay_sections():
    # Each section has a skin overlap, a folded rim and a floor joint.
    # The cowl supplies the rear sections so the visible edges share vertices.
    rear = []
    for *_, outer in COWL_SECTIONS:
        x,y,z = outer
        w = (y-1)/93
        rear.append((outer, (x+3,1+90*w,z-6.5), (181,1+77*w,85)))
    left = []
    for x,outer_width,outer_z,inner_width,inner_z in (
        (188,97,170.6,85,164.0), (194,96.7,169.9,84,162.0),
        (210,96.3,168.2,84,160.4), (225,95.7,167.6,83.5,159.1),
        (240,95.2,166.2,82.8,157.4), (255,94.4,164.1,82,155.5),
        (270,93.8,161.7,81,152.8), (280,92.7,160.5,80.5,151.4),
        (290,91.8,157.7,80,149.5), (296,90,153.2,79.5,147.8),
    ):
        left.append(((x,1-outer_width,outer_z),
                     (x,1-inner_width,inner_z), (x,1-77,85)))
    front = []
    for w,x,z,throat_x,throat_w,throat_z,floor_x,floor_w in (
        (90,304.1,150.8,296.9,79,145.6,299.2,77),
        (85,306.5,150.5,297.3,75,143.4,301,73),
        (75,308.8,151.0,298.5,67,142.0,303,64),
        (60,312.7,150.1,299.0,54,141.4,303,51),
        (44,316.0,149.9,299.2,40,141.1,303,37),
        (25,319.7,149.7,299.4,23,140.8,303,22),
        (10,321.3,149.5,299.6,9,140.6,303,9),
        (0,322.3,149.4,299.7,0,140.5,303,0),
    ):
        front.append(((x,1-w,z), (throat_x,1-throat_w,throat_z), (floor_x,1-floor_w,85)))

    def mirror(section):
        return tuple((x,2-y,z) for x,y,z in section)

    return (rear[0], *left, *front, *(mirror(part) for part in reversed(front[:-1])),
            *(mirror(part) for part in reversed(left)), *reversed(rear[1:]))


def engine_bay(body):
    def fold(outer,inner):
        x,y,z = outer
        u,v,w = inner
        return x+.085*(u-x), y+.085*(v-y), min(z-6.5,w+1.4)

    sections = engine_bay_sections()
    floor = [part[2] for part in sections]
    body.loft([[(x,y,z-4) for x,y,z in floor], floor], TRIM)
    for (outer,inner,foot),(next_outer,next_inner,next_foot) in zip(sections, sections[1:]+sections[:1]):
        shoulder, next_shoulder = fold(outer,inner), fold(next_outer,next_inner)
        body.flat([outer, next_outer, next_shoulder, shoulder], TRIM)
        body.flat([shoulder, next_shoulder, next_inner, inner], VINYL)
        wall = [inner, next_inner, next_foot, foot]
        body.flat(wall, VINYL)
        body.flat(wall[::-1], TRIM)

    # Retain the fixed radiator and battery mounting hardware.
    body.cushion((300, 1, 89), (10, 166, 12), TRIM, 3)
    x, y, z = BATTERY_MOUNT
    body.cushion((x, y, z-2.5), (57, 36, 4), TRIM, 1)
    body.cushion((x, y-8, 94), (43, 17, 19), TRIM, 1.5)
    body.cushion((-247, 1, 123), (8, 177, 5), TRIM, 1)


def finish_dash_surround(body):
    # Continue the dashboard below its stock top and tuck the forward lip
    # under the original windshield frame and painted cowl.
    for left,right in zip(COWL_SECTIONS,COWL_SECTIONS[1:]):
        for (a,b),(c,d) in zip(zip(left,left[1:]),zip(right,right[1:])):
            body.flat([a,b,d,c], None, 1, DASH_PAD_UV)
        inner,next_inner = left[0],right[0]
        underside = [(x,y,z-7.5) for x,y,z in (inner,next_inner)]
        body.flat([inner,next_inner,*reversed(underside)], TRIM)

    # Close the dashboard ends through to the sill with a shaped kick panel.
    # The overlapping lip stays outboard of the pedals and switchgear.
    jamb = (
        ((143,79,86), (161,90,86), (173,104,87)),
        ((146,79,108), (161,88,108), (174,105,110)),
        ((148,79,144), (162,87,144), (178,105,145)),
        ((151,77,157), (163,87,160), (178,99,164)),
        ((155.5,81,162), (173.5,88,167), (181,92,170.8)),
    )
    for side in (-1,1):
        def hand(point):
            x,y,z = point
            return x, side*y+1, z

        for (dash,inner,outer),(next_dash,next_inner,next_outer) in zip(jamb,jamb[1:]):
            for panel in ((dash,inner,next_inner,next_dash), (inner,outer,next_outer,next_inner)):
                panel = list(map(hand, panel))
                body.flat(panel if side < 0 else panel[::-1], VINYL)
            paint = list(map(hand, (outer,(outer[0]+5,*outer[1:]),(next_outer[0]+5,*next_outer[1:]),next_outer)))
            body.flat(paint if side < 0 else paint[::-1], SURFACES[6])
        crown = list(map(hand, jamb[-1]))
        cowl_end = COWL_SECTIONS[0 if side < 0 else -1][:3]
        for a,b,c,d in zip(crown,crown[1:],cowl_end[1:],cowl_end):
            cap = [a,b,c,d]
            body.flat(cap[::-1] if side < 0 else cap, None, 1, DASH_PAD_UV)
    for center, dimensions in CAB_SILLS:
        body.cushion(center, dimensions, TRIM, 2)


def cabin_floor(body):
    # Close the pan on both sides, including the underside visible between the frame rails.
    outline = []
    for rear, front, half_width in CAB_FLOOR_SECTIONS:
        left, right = 1-half_width, 1+half_width
        corners = [(rear, left), (front, left), (front, right), (rear, right)]
        body.flat([(x, y, CAB_FLOOR_TOP) for x, y in corners], VINYL)
        body.flat([(x, y, CAB_FLOOR_BOTTOM) for x, y in reversed(corners)], TRIM)
        outline += corners[:2]
    for rear, front, half_width in reversed(CAB_FLOOR_SECTIONS):
        outline.extend(((front, 1+half_width), (rear, 1+half_width)))
    for (ax, ay), (bx, by) in zip(outline, outline[1:]+outline[:1]):
        body.flat([(ax, ay, CAB_FLOOR_BOTTOM), (bx, by, CAB_FLOOR_BOTTOM),
                   (bx, by, CAB_FLOOR_TOP), (ax, ay, CAB_FLOOR_TOP)], TRIM)

def face_groups(vertices, faces):
    neighbors = defaultdict(list)
    for i, face in enumerate(faces):
        for point in face:
            neighbors[tuple(round(x, 3) for x in vertices[point])].append(i)
    remaining = set(range(len(faces)))
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        group, pending = [], [seed]
        while pending:
            current = pending.pop()
            group.append(current)
            for point in faces[current]:
                for neighbor in neighbors[tuple(round(x, 3) for x in vertices[point])]:
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        pending.append(neighbor)
        yield seed, group


def add_glass(parts, source):
    points, normals, original = obj_mesh(source, 1)
    points = list(map(convert, points))
    faces = [tuple(p for p, _ in face) for face in original]
    panes = 0
    windshield_found = False
    for _, group in face_groups(points, faces):
        vertices = [points[p] for i in group for p in faces[i]]
        low, high = tuple(map(min, zip(*vertices))), tuple(map(max, zip(*vertices)))
        if 125 < low[0] < 140 and 185 < high[0] < 195 and low[1] < -80 and high[1] > 80:
            fit_windshield(parts, points, normals, original, group)
            windshield_found = True
            continue
        if not (165 < low[2] < 188 and 220 < high[2] < 231 and high[0]<160):
            continue
        front = low[0] > 53
        section = ("left" if low[1] < 0 else "right") if front else "body"
        for i in group:
            polygon = []
            for p, n in original[i]:
                point = points[p]
                if front:
                    point = door_inset(point)
                # Badger samples its clean tint at a fixed corner of the glass material.
                polygon.append((point, normals[n], CLEAR_GLASS_UV))
            parts[section].face(polygon, None, 2)
        panes += 1
    if panes != 5 or not windshield_found:
        raise ValueError("Could not find all six SIERRA cab windows")


def inset_windshield(point):
    x, y, z = point
    ox, oy, oz = WINDSHIELD
    return ox+(x-ox)*.978-1.3, oy+(y-oy)*.978, oz+(z-oz)*.978-1.3


def fit_windshield(parts, points, normals, faces, group):
    # The sealing lip follows the perimeter of the original cab opening.
    glass, body = parts["windshield"], parts["body"]

    def glass_vertex(vertex, normal):
        return inset_windshield(points[vertex]), normals[normal], CLEAR_GLASS_UV

    edges = mesh_edges([[(points[p], normals[n]) for p, n in faces[i]] for i in group])
    for i in group:
        glass.face([glass_vertex(p, n) for p, n in faces[i]], None, 2)
    for count, a, b in edges.values():
        if count == 1:
            gasket = [a, b, inset_windshield(b), inset_windshield(a)]
            body.flat(gasket, VINYL)
            body.flat(gasket[::-1], VINYL)


def mesh_edges(skin):
    edges = {}
    for polygon in skin:
        points = [p for p,_ in polygon]
        for a,b in zip(points, points[1:]+points[:1]):
            key = tuple(sorted(tuple(round(x, 3) for x in p) for p in (a,b)))
            count, _, _ = edges.get(key,(0,a,b))
            edges[key] = (count+1,a,b)
    return edges


def face_key(points):
    return tuple(sorted(tuple(round(axis, 3) for axis in point) for point in points))


def badge_face_keys(source):
    removed = set()
    for number, seed in ((22, 322), (23, 0)):
        points, _, faces = obj_mesh(source, number)
        points = list(map(convert, points))
        faces = [tuple(vertex for vertex, _ in face) for face in faces]
        for i in dict(face_groups(points, faces))[seed]:
            removed.add(face_key(points[vertex] for vertex in faces[i]))
    return removed


def enclose_hood(hood, skin):
    def underside(point):
        x,y,z = point
        return x+(250-x)*.012, y+(1-y)*.012, z-HOOD_DEPTH

    for polygon in skin:
        hood.face(polygon, SURFACES[6])
        hood.face([(underside(p), tuple(-a for a in n)) for p,n in polygon[::-1]], VINYL)
    for count,a,b in mesh_edges(skin).values():
        if count == 1:
            hood.flat([b,a,underside(a),underside(b)], SURFACES[6])


def enclose_door(door, body, side, skin):
    def inside(point):
        x, y, z = point
        thickness = 11.5-max(0,min(z-148,70))*0.04
        return x, y-side*thickness, z

    def before_inset(point):
        x, y, z = point
        return 110+(x-110)/0.992, y, 151+(z-151)/0.993

    # The OBJ stores both windings of the same skin. Weld only the outward
    # polygons so the perimeter and window aperture each get a solid return.
    outside = {}
    for polygon in skin:
        key = face_key(p for p,_ in polygon)
        facing = sum(side*n[1] for _,n in polygon)
        if key not in outside or facing > outside[key][0]:
            outside[key] = facing, polygon
    skin = [polygon for _,polygon in outside.values()]
    for polygon in skin:
        door.face([(inside(p), tuple(-a for a in n), (0.0809, 0.7505))
                   for p, n in polygon[::-1]], None, 1)
    for count, a, b in mesh_edges(skin).values():
        pa,pb = before_inset(a),before_inset(b)
        cut_edge = any(abs(seam(pa)) < .003 and abs(seam(pb)) < .003 for seam in DOOR_SEAMS)
        if count == 1:
            wall = [b,a,inside(a),inside(b)]
            door.flat(wall, SURFACES[6])
            if cut_edge:
                jamb = [pa, pb, inside(pb), inside(pa)]
                body.flat(jamb, TRIM)
                body.flat(jamb[::-1], TRIM)


CAB_SCALE = (1.17, 0.90, 1.04)


def fit_cabin(point):
    return tuple(value*scale+offset for value,scale,offset in zip(point,CAB_SCALE,(48,1,20)))


def stock_face(mesh, face, model, fit, scale):
    positions, normals, uvs, _ = model
    mesh.face([(fit(positions[i]), unit(tuple(n/s for n,s in zip(normals[i],scale))), uvs[i])
               for i in (face[0],face[2],face[1])], None, 1)


def badge(body):
    glyphs = {
        "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
        "I": ("111", "010", "010", "010", "010", "010", "111"),
        "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
        "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
        "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    }

    def pos(column, row, depth):
        y, z = 43 + 0.79*column, 136.4 + 0.71*row
        return fit_cabin((82.55+0.91*(z-136.5)-depth, y, z))

    # Build the raised faces and extrude the exposed edges, including counters.
    start = 0
    for letter in "SIERRA":
        glyph = glyphs[letter]
        filled = {(start+x, y) for y, line in enumerate(reversed(glyph))
                  for x, cell in enumerate(line) if cell == "1"}
        for x, y in sorted(filled):
            outline = [(x, y), (x, y+1), (x+1, y+1), (x+1, y)]
            front = [pos(a, b, 0.57) for a, b in outline]
            body.flat(front, (244, 345))
            for edge, neighbor in enumerate(((x-1,y), (x,y+1), (x+1,y), (x,y-1))):
                if neighbor not in filled:
                    end = (edge+1) % 4
                    body.flat([front[end], front[edge], pos(*outline[edge], -0.20),
                               pos(*outline[end], -0.20)], METAL)
        start += len(glyph[0])+2


def switch_bezel(body):
    def face(y, z):
        return fit_cabin((77.83+0.105*(z-131.5), y, z))

    body.flat([face(-9.4, 128.35), face(-9.4, 134.65), face(9.4, 134.65),
               face(9.4, 128.35)], TRIM)


def connected_faces(points, faces, seeds, feature):
    groups = [tuple(p for p, _ in face) for face in faces]
    found, selected = set(), set()
    seeds = set(seeds)
    for _, group in face_groups(points, groups):
        matches = seeds.intersection(p for face in group for p in groups[face])
        if matches:
            found.update(matches)
            selected.update(group)
    if found != seeds:
        raise ValueError(f"Could not isolate the original SIERRA {feature}")
    return selected


def cargo_bed(body, tailgate):
    # Fill the threshold up to the lowered tailgate while leaving the rear
    # opening clear all the way between its two corner posts.
    left, right = BED_LEFT, BED_RIGHT
    rear, front = BED_REAR, BED_FRONT
    back, edge = BED_ENTRY
    body.face([((x, y, BED_DECK), (0, 0, 1), BED_UV)
               for x, y in ((rear, left), (front, left), (front, right), (rear, right))], None, 1)
    body.flat([(back, left, BED_DECK-4), (back, right, BED_DECK-4),
               (back, right, BED_DECK), (back, left, BED_DECK)][::-1], TRIM)
    body.flat([(edge, left, BED_DECK), (back, left, BED_DECK),
               (back, right, BED_DECK), (edge, right, BED_DECK)][::-1], TRIM)
    for y, step in ((left, 1), (right, -1)):
        # The inner skin seals the deck on both sides behind the wheel tubs.
        face = [(rear, y, BED_DECK-.3), (front, y, BED_DECK-.3),
                (front, y, 171.4), (rear, y, 173.7)]
        body.flat(face[::-1] if step > 0 else face, TRIM)
    body.flat([(front, left, BED_DECK), (front, left, 175.7),
               (front, right, 175.7), (front, right, BED_DECK)], TRIM)
    # The donor mesh has an inside face. Give its landing area a consistent
    # bed-liner surface and keep it short of the door's perimeter.
    face = [(TAILGATE_INNER_FACE, -88.8, 121.0), (TAILGATE_INNER_FACE, 90.2, 121.0),
            (TAILGATE_INNER_FACE, 90.2, 173.5), (TAILGATE_INNER_FACE, -88.8, 173.5)]
    tailgate.flat(face, TRIM)


# Original windshield's lower edge from center to the start of its corner radius.
WINDSHIELD_FOOT = ((190.40,1,178.41), (189.68,22.40,178.45), (187.83,40.57,178.09),
                   (185.14,56.77,177.58), (182.07,69.73,176.94))


def fit_wiper(body, positions, faces, pivot):
    anchors = [inset_windshield(point) for point in WINDSHIELD_FOOT]

    def fit(point):
        x,y,z = point
        width = abs(y-1)+1
        for (xa,ya,za),(xb,yb,zb) in zip(anchors,anchors[1:]):
            if width <= yb:
                fraction = (width-ya)/(yb-ya)
                base_x = xa+(xb-xa)*fraction
                base_z = za+(zb-za)*fraction
                advance = (x-pivot[0])*.8+.8
                height = .85*max(0,-advance)+.65+.58*(z-169.1)
                return base_x+advance,y,base_z+height
        raise ValueError("The fitted wiper extends past the windshield")

    for a,b,c in faces:
        body.flat([fit(fit_cabin(positions[i])) for i in (a,c,b)], None, 1, WIPER_UV)
    x,y,z = fit(pivot)
    body.cushion((x+1.35,y,z-.8), (3.4,5.2,2.8), TRIM, .48)


def fit_stock_cabin(body, model):
    positions, _, _, sections = model
    stripe = next(faces for material,faces in sections if material == 1)
    groups = dict(face_groups(positions, stripe))
    for seed in (0, 4, 66, 76, 91, 1479, 1485):
        for i in groups[seed]:
            face = stripe[i]
            if seed == 66 and (i in DASH_PILLAR_FACES or
                               not all(55 < positions[v][0] and positions[v][2]<165 for v in face)):
                continue
            stock_face(body, face, model, fit_cabin, CAB_SCALE)
    body.cushion((7,1,105), (35,146,16), CLOTH, 4)
    body.cushion((-8,1,141), (11,150,76), VINYL, 3, -0.06)
    badge(body)
    switch_bezel(body)
    return stripe, groups


def fit_stock_parts(parts, badger):
    body = parts["body"]
    model = badger["SM_CarPickup_Body"]
    positions = model[0]
    stripe, groups = fit_stock_cabin(body, model)
    for arm,blade,pivot in ((68,1105,(171,-4.5,170.0)), (15,105,(166.7,59.4,169.8))):
        fit_wiper(body, positions, (stripe[i] for seed in (arm,blade) for i in groups[seed]), pivot)
    # Native Badger bed ribs and their original UVs over the SIERRA's molded tubs.
    deck_scale = (221/194.1, 183/206.24, 1.35)
    def fit_deck(point):
        x,y,z = point
        return (BED_REAR+.35+(x+256.9)*deck_scale[0], 1+y*deck_scale[1], BED_DECK+(z-83.82)*deck_scale[2])

    deck = [face for face in stripe if all(-257.01 < positions[v][0] < -62.7
            and abs(positions[v][1]) < 103.2 and 83.79 < positions[v][2] < 84.74 for v in face)
            and any(positions[v][2]>83.86 for v in face)]
    if len(deck) < 90:
        raise ValueError("Could not find the Badger's cargo deck and ribs")
    for face in deck:
        stock_face(body, face, model, fit_deck, deck_scale)
    fit_stock_door_trim(parts, badger)


def fit_stock_door_trim(parts, badger):
    for side, key in ((-1,"left"),(1,"right")):
        model = badger["SM_Car_Badger_Door"+key.title()]
        vertices, _, _, sections = model
        stripe = next(faces for material,faces in sections if material == 1)
        groups = dict(face_groups(vertices,stripe))
        def fit_trim(point):
            x,y,z = point
            return (159+0.92*x, side*97+0.72*y, 148+z)
        for seed in (2,108 if side < 0 else 106):
            for i in groups[seed]:
                stock_face(parts[key], stripe[i], model, fit_trim, (0.92,0.72,1))


def fuel_filler(body, position=FUEL_CAP):
    x, y, z = position
    angles = [tau*i/12 for i in range(12)]
    body.flat([(x+7.3*cos(a), y-0.5, z+7.3*sin(a)) for a in angles], METAL)
    body.flat([(x+4.6*cos(a), y-0.7, z+4.6*sin(a)) for a in angles], TRIM)


def rear_lamp_bands(stock_body):
    vertices, _, texcoords, sections = stock_body
    for surface, slot, low, high in (
        (REAR_BLINK_SURFACE, 6, 131.1, 137.0),
        (REAR_REVERSE_SURFACE, 5, REAR_REVERSE_Z-2.6, REAR_REVERSE_Z+2.6),
        (REAR_BRAKE_SURFACE, 4, 147.3, 169.4),
    ):
        faces = next(faces for material, faces in sections if material == slot)
        uv = texcoords[min((vertex for face in faces for vertex in face), key=lambda i: vertices[i][0])]
        yield surface, low, high, uv


def fit_rear_lamp(body, polygon, bands):
    # Use the imported housing itself as the lens. Clipping it into material
    # bands keeps each colored surface flush with the rounded rear corner.
    for surface, low, high, uv in bands:
        if len(polygon) < 3:
            return
        polygon, trim = split(polygon, lambda p: p[2]-low)
        body.face(trim, TRIM)
        if len(polygon) < 3:
            return
        polygon, lens = split(polygon, lambda p: p[2]-high)
        body.face([(p, n, uv) for p, n in lens], None, surface)
    body.face(polygon, TRIM)


def back_rear_lamps(body):
    for side in (-1, 1):
        # Close the inboard end of the lower lens where it meets the gate.
        face = [(-249.5, .715+side*y, z) for y, z in
                ((89.5, 129.7), (103.2, 129.7), (104.2, 133.5),
                 (104.4, 144.5), (90.5, 147.4), (89.5, 143.5))]
        body.flat(face if side < 0 else face[::-1], TRIM)


def build_toolbox(body, lid, metal):
    for center, size in TOOLBOX_WALLS:
        body.cushion(center, size, metal, .35, surface=METAL_SURFACE)
    x, y, z = TOOLBOX_PIVOT
    length, width, height = TOOLBOX_LID_SIZE
    lid.cushion((x-length/2, y, z+height/2), (length, width, height), metal, 1.2,
                surface=METAL_SURFACE)
    for side in (-1, 1):
        lid.cushion((x-length, y+side*77, z+1.4), (1.7, 10.5, 4.8), TRIM, .5)


def clear_toolbox_opening(polygon):
    # The original rails pass through the toolbox cavity. Keep the visible
    # portions outside it, including triangles that cross its walls.
    cavity = ((-87, -25.5), (-95.5, 96.8), (164.5, 191.5))
    if any(max(values) <= low or min(values) >= high
           for values,(low,high) in zip(zip(*(point for point,_ in polygon)), cavity)):
        yield polygon
        return
    for axis,(low,high) in enumerate(cavity):
        for plane in (lambda p: p[axis]-low, lambda p: high-p[axis]):
            polygon, exterior = split(polygon, plane)
            if len(exterior) >= 3:
                yield exterior
            if len(polygon) < 3:
                return


def read_parts(path, badger, model_prefix="", metal=METAL):
    parts = {key: Mesh() for key in ("body", "windshield", "toolbox", *HINGES)}
    body = parts["body"]
    lamp_bands = tuple(rear_lamp_bands(badger["SM_CarPickup_Body"]))
    skins = {"left": [], "right": [], "hood": []}
    source = nullcontext(path) if path.is_dir() else ZipFile(path)
    with source as opened:
        archive = opened if path.is_dir() else ZipPath(opened, at=model_prefix)
        removed_badge = badge_face_keys(archive)
        for number, swatch in SURFACES.items():
            points, normals, faces = obj_mesh(archive, number)
            converted = list(map(convert, points))
            bonnet = hood_faces(converted, faces) if number == 6 else set()
            guard = connected_faces(converted, faces, GUARD_VERTEX_IDS[number],
                                    "front guard") if number in GUARD_VERTEX_IDS else set()
            lamps = connected_faces(converted, faces, REAR_HOUSING_VERTEX_IDS[number],
                                    "rear lamps") if number in REAR_HOUSING_VERTEX_IDS else set()
            for i, tri in enumerate(faces):
                if i in guard:
                    continue
                source_points = [points[p] for p, _ in tri]
                if number in (0, 3) and wheel_face(source_points):
                    continue
                if number == 7 and all(10 < y < 98 and z > 58 for _, y, z in source_points):
                    continue
                polygon = [(converted[p], normals[n]) for p, n in tri]
                if number in (0, 22, 23) and all(319 < x < 327 and abs(y-1) < 16 and 128 < z < 139
                                              for (x,y,z),_ in polygon) and face_key(p for p,_ in polygon) in removed_badge:
                    continue
                if number in (0, 4, 5) and all(
                        -88 < x < -24 and 161 < z < 196 and abs(y-.65) < 105 for (x,y,z), _ in polygon):
                    continue
                if i in lamps:
                    if number in (0, 6):
                        fit_rear_lamp(body, polygon, lamp_bands)
                    else:
                        body.face(polygon, TRIM)
                    continue
                metal_trim = number in (0, 11) and all(
                    (x < -246 and 91 <= z < 114)
                    or (-238 < x < -95 and 91 < abs(y-.715) < 98 and 171.5 < z < 182.1)
                    for (x,y,z), _ in polygon)
                if metal_trim:
                    body.face(polygon, metal, METAL_SURFACE)
                    continue
                if number in (12, 20) and all(
                        302 < x < 316 and abs(y) > 53 and 118 < z < 151 for (x, y, z), _ in polygon):
                    # Use the outward faces of the two-sided source lenses.
                    if number == 12:
                        surface = 3 if all(z > 135 for (_, _, z), _ in polygon) else 4
                        lamp_uv = (0.547852, 0.961426) if surface == 3 else (0.567383, 0.961914)
                        parts["body"].face([(p, n, lamp_uv) for p, n in polygon], None, surface)
                    continue
                if any(point[2] > 249 for point, _ in polygon):
                    continue
                # Remove the model's dummy engine and blanking panels from the service volume.
                if number in (2, 3) and all(157 < x < 295 and abs(y) < 70 and z > 82
                                            for (x, y, z), _ in polygon):
                    continue
                if i in bonnet:
                    a,b,c = (p for p,_ in polygon)
                    if cross(tuple(y-x for x,y in zip(a,b)), tuple(y-x for x,y in zip(a,c)))[2] > 0:
                        skins["hood"].append(polygon)
                    continue
                if number in (2, 3, 6, 7) and all(
                        x < -244 and abs(y-0.5) < 92 and z >= 118 for (x, y, z), _ in polygon):
                    parts["tailgate"].face(polygon, swatch)
                    continue
                if number in (6,9) and all(-195 < x < -82 and 62 < abs(y) < 97 and 124 < z < 157
                                           for (x,y,z),_ in polygon):
                    parts["body"].face([(p,n,BED_UV) for p,n in polygon],None,1)
                    continue
                side = -1 if sum(point[1] for point, _ in polygon) < 0 else 1
                key = "left" if side == -1 else "right"
                mirror = number in (3, 7, 12, 13) and all(
                    145 < x < 170 and abs(y) > 92 and 164 < z < 188 for (x, y, z), _ in polygon)
                handle = number in (3, 7) and all(
                    50 < x < 72 and abs(y) > 103 and 145 < z < 156 for (x, y, z), _ in polygon)
                if mirror or handle:
                    parts[key].face([(door_inset(p), n) for p, n in polygon], swatch)
                    continue
                if number in (0, 3, 6, 7, 11, 12) and all(y*side > 70 for (_, y, _), _ in polygon):
                    door, remainder = cut_door(polygon, side)
                    if door:
                        # Small shut lines remain around all four sides of the panel.
                        inset = [(door_inset(p), n) for p, n in door]
                        parts[key].face(inset, swatch)
                        if number == 6:
                            skins[key].append(inset)
                        for fragment in remainder:
                            parts["body"].face(fragment, swatch)
                        continue
                for exterior in clear_toolbox_opening(polygon):
                    body.face(exterior, swatch)
        add_glass(parts, archive)
    engine_bay(parts["body"])
    back_rear_lamps(body)
    cargo_bed(body, parts["tailgate"])
    build_toolbox(body, parts["toolbox"], metal)
    finish_dash_surround(parts["body"])
    cabin_floor(body)
    for side in (-1, 1):
        parts["body"].cushion((SPOILER_MOUNT[0], side*95.5+1, 174.7), (27, 5.7, 1.2), TRIM, 0.35)
    fuel_filler(parts["body"])
    for side, key in ((-1, "left"), (1, "right")):
        enclose_door(parts[key], parts["body"], side, skins[key])
    enclose_hood(parts["hood"], skins["hood"])
    fit_stock_parts(parts, badger)
    return parts
