"""The approved SIERRA body mesh and its chassis-local mounting points in centimeters."""

import hashlib
import json
from math import atan2, cos, degrees, hypot, sin, tau
from pathlib import Path

from CabGeometry import (DASH_PAD_UV, Mesh, TRIM, VINYL, cabin_floor, fit_stock_cabin,
                         fuel_filler, rear_lamp_bands)
from SierraMesh import CLEAR_GLASS_UV, METAL_SURFACE, PAINT_SURFACE, SURFACES


BODY_FILE = Path(__file__).resolve().parent / "assets" / "gmt400_body.json"
BODY_HASH = "690a4c65a94293d5a8083fda78ce750b2a8bdc49f9673f6514f130640e291377"
HINGES = {
    "left": (133.7, -86.8, 104), "right": (133.7, 86.8, 104),
    "hood": (139.4, 0, 132), "tailgate": (-240, 0, 92.25),
    "toolbox": (-40.2, 0, 147.8), "windshield": (115.16, 0, 154.33),
}
WINDSHIELD_PITCH = -48.05
FUEL_CAP = (-74.3, -91.3, 106.8)
TOWBALL = (-256, 0, 57.51)
EXHAUST_OUTLETS = ((-260.2, -39, 61.8), (-260.2, 39, 61.8))
# The lid's visible top is 1.15 cm above its hinge.
TOOLBOX_LID_BOX = ((-27.9, 0, .27), (54.4, 164.8, 1.76))
TAILGATE_BOX = ((-240.2, 0, 109.3), (14.2, 159, 48.2))
BED_FLOOR = ((-140.8, 0, 94.6), (204.7, 151.1, 9.1))
ROOF_BOXES = (
    ((31.5, 0, 183.15), (123.2, 123.2, 8.7)),
    ((30.45, 0, 183.15), (109.3, 135.6, 8.7)),
    ((31.6, 0, 181.1), (133.2, 133.2, 4.6)),
    ((30.4, 0, 181.1), (118.2, 146.6, 4.6)),
)
WINDOW_BOXES = (((0, 0, 0), (54, 144, 4)),
                ((12, -74, 0), (30, 9, 4)), ((12, 74, 0), (30, 9, 4)))
HOLDER_SOCKETS = {
    "socHolder": (-6.8, -93.1, 95.2), "socHolder2": (-217, -92.4, 97.2),
    "socHolder3": (-6.8, 93.1, 95.2), "socHolder4": (-217, 92.4, 97.2),
}
SHOVEL_SOCKET = "socShovel"
SHOVEL_MOUNT = (-99.0, -74.9, 128.8)
SHOVEL_ROTATION = (-90, 90, 0)

# The spoiler's forward-most stock mesh reaches chassis X -196.1.
# One bar and two stanchions with mounting plates on each side.
BED_RAIL_PARTS = tuple((center, size, bevel, swatch) for side in (-1, 1)
                       for center, size, bevel, swatch in (
    ((-144.5, side*80.1, 144.3), (95.0, 5.8, 4.8), 1.0, "metal"),
    *(((x, side*80.1, 139.8), (5.1, 5.0, 7.0), .55, "metal") for x in (-186, -103)),
    *(((x, side*80.1, 136.9), (10.2, 8.5, 1.8), .40, "trim") for x in (-186, -103)),
))
BED_RAIL_BOXES = tuple(
    shape for center, (length, width, height), bevel, _ in BED_RAIL_PARTS
    for shape in ((center, (length - 2*bevel, width - 2*bevel, height)),
                  (center, (length, width, height - 2*bevel)))
)
SHOVEL_BRACKETS = tuple(((-95.5, y, 128.8), (3.8, 7.4, 6.4)) for y in (-48, 47))

# Keep the frame below the fitted floor pan and inboard of the tires.
UNDERCARRIAGE_PARTS = (
    *(((1, y, 52.2), (448, 9, 5.6), 1.2, "graphite") for y in (-43, 43)),
    *(((x, 0, 52), (12, 78, 5), 1.0, "trim") for x in (-205, -83, 89, 202)),
    ((79, 0, 52), (71, 64, 5), .8, "graphite"),
    ((-15, 0, 51.5), (139, 8, 7), 1, "trim"),
    ((-114, 0, 60), (44, 45, 17), 2.2, "graphite"),
)
SOCKETS = {
    "socWindshield": HINGES["windshield"], "socDoorLeft": HINGES["left"],
    "socDoorRight": HINGES["right"], "socHood": HINGES["hood"],
    "socTrunkDoor": HINGES["tailgate"],
    "socRoofSlot1": (74.58, 0, 187.5), "socSpoiler": (-225, 0, 136.2),
    "socCarLabel": (279.8, 0, 109.5), "socBumperFront": (289, 0, 79.6),
    **HOLDER_SOCKETS,
}
COMPONENTS = {
    "childGasTank": FUEL_CAP, "spotHeadlightL": (277.7, -63.5, 118),
    "spotHeadlightR": (277.7, 63.5, 118), "ItemsLocker": (-140.8, 0, 124.5),
}
REAR_LAMPS = {
    signal: tuple((f"SIERRA{signal}{side}", (x, y, z))
                  for side, y in (("L", -84.5), ("R", 84.5)))
    for signal, x, z in (("BrakeLight", -251.2, 118.7), ("Backdrive", -251.2, 104.7))
}


def raked_box(lower, upper, width, depth):
    """Fit a thin collision box along a sloped body section."""
    x, y, z = (b-a for a, b in zip(lower, upper))
    center = tuple((a+b)/2 for a, b in zip(lower, upper))
    pitch = -degrees(atan2(x, z))
    roll = degrees(atan2(y, hypot(x, z)))
    return center, (width, depth, hypot(x, y, z)), (pitch, 0, roll)


def rear_pillar_box(side):
    return raked_box((-31.2, side*81.8, 128.8), (-25.2, side*67.0, 180.9), 8.6, 5.5)


CAB_SIDE_BOXES = tuple(box for side in (-1, 1) for box in (
    # Fixed rear quarter skin, upper shoulder, beltline and side glass.
    ((-6.85, side*84.95, 87.4), (58.5, 7.2, 49.2)),
    raked_box((-6.85, side*86.8, 110.8), (-6.85, side*81.5, 130.5), 58.1, 4.4),
    raked_box((-7.15, side*83.0, 129.3), (-7.15, side*81.9, 135.6), 57.7, 3.2),
    raked_box((-3.5, side*81.32, 135.4), (-1.5, side*69.85, 175.8), 40.7, 2.4),
    # The rear and middle pillars join the quarter glass to the roof.
    rear_pillar_box(side),
    raked_box((19.8, side*82.7, 129.8), (19.4, side*70.7, 179.8), 4.8, 3.4),
    ((-6.65, side*71.1, 177.4), (54.0, 3.8, 4.8)),
    # The front jamb and windshield pillar stay at the edge of the door opening.
    ((134.95, side*81.8, 94.7), (2.2, 9.4, 64.5)),
    raked_box((137.4, side*81.2, 129.4), (91.5, side*69.7, 180.6), 6.1, 4.8),
    ((55, side*86.2, 52.6), (125.0, 16.0, 6.8)),
))

FENDER_EDGE_BOXES = tuple(((x, side*y, z), size) for side in (-1, 1)
                         for x, y, z, size in (
    # Fit the solid material ahead of and behind the arch cutouts.
    (139.85, 83.0, 79.1, (8.4, 10.4, 35.2)),
    (247.2, 83.5, 82.0, (19, 9.0, 35.0)),
    (250.85, 83.7, 114.1, (13.1, 8.4, 27.4)),
    (-214.5, 82.6, 82.8, (57.2, 9.2, 32.0)),
    (-66.0, 83.2, 79.8, (53.0, 10.4, 35.4)),
))
FRONT_CORNER_BOXES = tuple(
    ((x, side*y, z), size) for side in (-1, 1) for x, y, z, size in (
        (260.5, 81.6, 101.6, (8.5, 9.4, 24.5)),
        (263, 80.1, 117.5, (5.1, 9.4, 17)),
        (262.6, 77.2, 95, (8.1, 12.4, 9)),
    )
)

# Separate walls leave the toolbox and both doorways open. On the driver's
# bedside a break around the fuel cap keeps the stock cap interaction clear.
BODY_BOXES = (
    BED_FLOOR,
    *ROOF_BOXES,
    *BED_RAIL_BOXES,
    *SHOVEL_BRACKETS,
    ((-37.4, 0, 114.3), (6, 152.2, 37.5)),
    ((-247.4, 0, 77.4), (24.5, 174.8, 17.8)),
    ((274.1, 0, 82.5), (20.5, 175.4, 17.8)),
    ((262.7, 0, 107), (18, 156.0, 29.0)),
    ((197.5, 0, 53), (107, 124, 4)),
    *[(center, size) for center, size, _, _ in UNDERCARRIAGE_PARTS],
    ((140.1, 0, 93), (2.4, 125, 69)),
    ((-67.7, 0, 122.35), (54, 148.8, 1.7)),
    *(((x, 0, 134.3), (2, 148.8, 22.2)) for x in (-93.7, -41.7)),
    # Rear cab panel and stepped widths along the raked rear window.
    ((-35.2, 0, 112), (3.4, 162, 43)),
    *(((-35.1+.131*(z-131.5), 0, z), (2.8, width, height), (-7.46, 0, 0))
      for z, width, height in ((139, 150, 12), (150, 144, 12), (161, 138, 12), (173, 131, 14))),
    *(((x, -82, 117), (w, 13, 38)) for x, w in ((-168.5, 146), (-49, 22))),
    *(((x, -82, z), (50, 13, h)) for x,z,h in ((-71, 100, 11), (-71, 127, 18))),
    ((-141.7, 82, 117), (206.2, 13, 38)),
    *(((x, side*y, z), dims) for side in (-1,1) for x,y,z,dims in (
        (-67.7, 73.4, 134.3, (50, 2, 22.2)),
        (-141.7, 80.1, 134.3, (206.2, 11.7, 4.2)),
        (-139.5, 67.8, 106, (63.4, 21, 19.1)),
        (-243.8, 82.2, 111.9, (11.6, 11.8, 39.1)),
        (49.3, 83.3, 57.5, (174.2, 11.4, 10)),
        (191, 83.4, 113, (107, 10, 35)),
    )),
    *CAB_SIDE_BOXES,
    *FENDER_EDGE_BOXES,
    *FRONT_CORNER_BOXES,
    # Line the bed behind the fuel-filler clearance without covering its cap.
    ((-77.65, -75.8, 111.8), (36.0, 4.5, 17.4)),
    # Cowl trim and the grille and lamp faces sit proud of the inner supports.
    ((136.8, 0, 132.1), (5.2, 157.0, 3.8)),
    ((273.8, 0, 109.4), (6.0, 98.2, 30.0)),
    *(((272.8, side*63.5, 109.7), (6.1, 32.0, 29.0)) for side in (-1, 1)),
)


def local_boxes(boxes, origin):
    return [(tuple(value-offset for value,offset in zip(center,origin)), size, *rotation)
            for center, size, *rotation in boxes]


def panel_boxes(part):
    if part == "tailgate":
        return local_boxes([TAILGATE_BOX], HINGES[part])
    if part == "hood":
        shapes = [((x, 0, z), (length, width, 8.0))
                  for x,z,length,width in ((155,134.4,31,162), (189,134.3,38,164),
                                            (226,132.8,36,162), (253,130.1,23,155))]
    else:
        side = -1 if part == "left" else 1
        shapes = [((78.9, side*83.6, 94.9), (109.6, 13.6, 69.2)),
                  ((116.9, side*101.8, 137.6), (16.6, 23.5, 15.3))]
        # The door glass narrows toward the roof and rakes inward.
        for z, front in ((136, 136), (148, 125), (160, 114), (172, 103)):
            y = side*(81.396-.255*(z-135.3))
            shapes.append((((24+front)/2, y, z), (front-24, 3.6, 13.5), (0, 0, -14.3*side)))
    return local_boxes(shapes, HINGES[part])


def read_body(badger, scale, offset, metal, *, body_file=BODY_FILE, body_hash=BODY_HASH,
              fuel_cap=FUEL_CAP):
    raw = body_file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != body_hash:
        raise ValueError("The bundled SIERRA model is damaged. Re-extract the installer ZIP.")
    data = json.loads(raw)
    if set(data) != {"body", *HINGES}:
        raise ValueError("Incomplete SIERRA body")
    parts = {name: Mesh() for name in data}
    native = badger["SM_CarPickup_Body"]

    def original(p):
        return tuple((value-origin)/factor for value,origin,factor in zip(p,offset,scale))

    def sample(uv):
        return tuple(value/640 for value in uv)

    palette = {surface: (0, sample(uv)) for surface, uv in {
        "trim": TRIM, "dark": SURFACES[3], "graphite": SURFACES[4], "silver": SURFACES[23],
        "amber": SURFACES[17], "ivory": SURFACES[14], "red": SURFACES[21],
        "liner": VINYL, "rib": SURFACES[22], "pewter": SURFACES[15],
    }.items()}
    palette.update(paint=(PAINT_SURFACE, sample(SURFACES[6])),
                   metal=(METAL_SURFACE, sample(metal)), glass=(2, CLEAR_GLASS_UV),
                   headlight=(3, (.547852,.961426)), front_blink=(4, (.567383,.961914)))
    palette.update((name, (slot,uv)) for name, (slot,_,_,uv)
                   in zip(("rear_blink","reverse","brake"), rear_lamp_bands(native)))

    for part, surfaces in data.items():
        mesh = parts[part]
        for surface, (positions, triangles) in surfaces.items():
            slot, uv = palette[surface]
            points = list(map(original, positions))
            for triangle in triangles:
                corners = [points[i] for i in triangle]
                mesh.flat(corners, None, slot, uv)

    body = parts["body"]
    cabin_floor(body)
    fit_stock_cabin(body, native)
    fuel_filler(body, original(fuel_cap))
    close_dash_ends(body, original)
    add_exhaust_tips(body, original, metal)
    for center, size, bevel, finish in BED_RAIL_PARTS:
        add_chamfered_box(body, original, center, size, bevel, palette[finish])
    for center, size, bevel, finish in UNDERCARRIAGE_PARTS:
        add_chamfered_box(body, original, center, size, bevel, palette[finish])
    for center, size in SHOVEL_BRACKETS:
        add_chamfered_box(body, original, center, size, .5, palette["trim"])

    # Close the windshield base from the cabin side without wrapping trim
    # over the new glass. Keep the engine bay hollow for the service parts.
    def deck(x, width, z):
        return [(x, -width, z), (x, width, z)]

    inner = deck(118, 68, 130.6)
    outer = deck(139, 83, 130.7)
    body.flat(list(map(original, [inner[0], outer[0], outer[1], inner[1]])), None, 1, DASH_PAD_UV)
    for side in (-1,1):
        jamb = [(115, 64*side, 65), (137, 83*side, 65),
                (139, 83*side, 130.7), (118, 68*side, 130.6)]
        panel = list(map(original, jamb))
        body.flat(panel if side < 0 else panel[::-1], VINYL)
        body.flat(panel[::-1] if side < 0 else panel, TRIM)

    upper = [(139,-80,130.7), (253,-79,120), (253,79,120), (139,80,130.7)]
    lower = [(140.8,-62,55), (251,-62,55), (251,62,55), (140.8,62,55)]
    body.flat(list(map(original, lower)), TRIM)
    for i, a in enumerate(lower):
        j = (i+1)%len(lower)
        body.flat(list(map(original, [a, upper[i], upper[j], lower[j]])), TRIM)
    return parts


def add_chamfered_box(mesh, original, center, size, bevel, finish):
    x, y, z = center
    dx, dy, dz = (dimension/2 for dimension in size)
    rings = []
    for height, inset in ((-dz, bevel), (-dz+bevel, 0), (dz-bevel, 0), (dz, bevel)):
        a, b = dx-inset, dy-inset
        corners = ((-a+bevel, -b), (a-bevel, -b), (a, -b+bevel), (a, b-bevel),
                   (a-bevel, b), (-a+bevel, b), (-a, b-bevel), (-a, -b+bevel))
        rings.append([original((x+px, y+py, z+height)) for px, py in corners])
    surface, uv = finish
    mesh.loft(rings, tuple(value*640 for value in uv), surface)


def add_exhaust_tips(body, original, metal):
    for x, y, z in EXHAUST_OUTLETS:
        rings = []
        for length, radius in ((16, 4.6), (0, 4.6), (0, 3.4), (8, 3.4)):
            ring = [(x+length, y+radius*cos(i*tau/10), z+radius*sin(i*tau/10)) for i in range(10)]
            rings.append(list(map(original, ring)))
        for index, (a, b) in enumerate(zip(rings, rings[1:])):
            swatch, slot = (metal, METAL_SURFACE) if index < 2 else (TRIM, 0)
            for i in range(len(a)):
                j = (i+1) % len(a)
                body.flat([a[i], b[i], b[j], a[j]], swatch, slot)
        body.flat(rings[-1][::-1], SURFACES[4])


def close_dash_ends(body, original):
    # Follow the stock fascia at the inboard edge and tuck the extension
    # under the cowl and kick panels at each end of the dashboard.
    rows = (
        (99.8, 117.5, 61.8, 122.1, 79.0),
        (113.64, 108.7, 61.8, 116.5, 80.1),
        (122.05, 110.1, 61.8, 119.3, 80.5),
        (130.88, 118.9, 56.8, 125.4, 82.2),
    )
    for side in (-1,1):
        rings = []
        for z,inner_x,inner_y,outer_x,outer_y in rows:
            a,b = (.78+side*inner_y,.78+side*outer_y)
            ring = [(inner_x,a,z), (138,a,z), (138,b,z), (outer_x,b,z)]
            rings.append(list(map(original, ring if side > 0 else ring[::-1])))
        body.flat(rings[0][::-1], TRIM)
        body.flat(rings[-1], None, 1, DASH_PAD_UV)
        for lower,upper in zip(rings,rings[1:]):
            for i in range(len(lower)):
                j = (i+1)%len(lower)
                body.flat([lower[i],lower[j],upper[j],upper[i]], VINYL)
