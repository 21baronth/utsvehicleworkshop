"""SIERRA '99 dimensions in the shared chassis coordinates (centimeters)."""
from pathlib import Path

import AngularBody

BODY_FILE = Path(__file__).resolve().parent / "assets" / "gmt800_body.json"
BODY_HASH = "9e5b63ec140124b25624695f6a09d22235bae67b8c9546703877607b68b7202d"
HINGES = {
    **AngularBody.HINGES,
    "left": (133.7, -87.8, 104), "right": (133.7, 87.8, 104),
    "windshield": (113.1, 0, 154.33),
}
WINDSHIELD_PITCH = -45.5
FUEL_CAP = (-74.3, -92.3, 106.8)
TOWBALL = AngularBody.TOWBALL
EXHAUST_OUTLETS = AngularBody.EXHAUST_OUTLETS
REAR_LAMPS = {
    signal: tuple((tag, (x-.35, y, z)) for tag, (x, y, z) in mounts)
    for signal, mounts in AngularBody.REAR_LAMPS.items()
}
TOOLBOX_LID_BOX = AngularBody.TOOLBOX_LID_BOX
WINDOW_BOXES = (
    ((0, 0, .3), (53.5, 140, 4)),
    ((11.0, -71.3, .3), (31.5, 14, 4)), ((11.0, 71.3, .3), (31.5, 14, 4)),
)
SHOVEL_SOCKET = AngularBody.SHOVEL_SOCKET
SHOVEL_MOUNT = AngularBody.SHOVEL_MOUNT
SHOVEL_ROTATION = AngularBody.SHOVEL_ROTATION
SOCKETS = {
    **AngularBody.SOCKETS,
    "socDoorLeft": HINGES["left"], "socDoorRight": HINGES["right"],
    "socWindshield": HINGES["windshield"], "socRoofSlot1": (73.5, 0, 189.3),
    "socBumperFront": (290.5, 0, 82.0), "socCarLabel": (281.3, 0, 112.2),
    **{name: (x, y+(-1.2 if y < 0 else 1.2), z) for name, (x, y, z) in AngularBody.HOLDER_SOCKETS.items()},
}
COMPONENTS = {
    **AngularBody.COMPONENTS, "childGasTank": FUEL_CAP,
    "spotHeadlightL": (278.6, -68.3, 120.5), "spotHeadlightR": (278.6, 68.3, 120.5),
}
CAB_SIDE_BOXES = tuple(box for side in (-1, 1) for box in (
    ((-6.85, side*85.95, 87.4), (58.5, 7.2, 49.2)),
    AngularBody.raked_box((-6.85, side*87.8, 110.8), (-6.85, side*82.5, 130.5), 58.1, 4.4),
    AngularBody.raked_box((-7.15, side*83, 129.3), (-7.15, side*81.9, 135.6), 57.7, 3.2),
    AngularBody.raked_box((-3.5, side*81.32, 135.4), (-1.5, side*69.85, 175.8), 40.7, 2.4),
    AngularBody.rear_pillar_box(side),
    AngularBody.raked_box((19.8, side*82.7, 129.8), (19.4, side*69.3, 179.8), 4.8, 3.4),
    ((-5.5, side*69.7, 177.4), (53.0, 3.8, 4.8)),
    ((134.95, side*81.8, 94.7), (2.2, 9.4, 64.5)),
    AngularBody.raked_box((137.4, side*81.2, 129.4), (87.2, side*68.2, 180.6), 6.1, 4.8),
    ((55, side*86.2, 52.6), (125.0, 16.0, 6.8)),
))
HOOD_LANDING_BOXES = (
    ((261.1, 0, 129.3), (25.3, 137, 4.6)),
    *(((262.0, side*78, 128.2), (24.0, 18.2, 4.0)) for side in (-1, 1)),
    *(((271.3, side*69.5, 127.4), (7.4, 34.0, 5.2)) for side in (-1, 1)),
    *(((x, side*85.3, z), (54, 3.4, 2.5))
      for side in (-1, 1) for x,z in ((167.0, 128.4), (221.0, 129.2))),
)

BODY_BOXES = (
    *(box for box in AngularBody.BODY_BOXES
      if box[0][0] < 250 and box not in (*AngularBody.ROOF_BOXES, *AngularBody.CAB_SIDE_BOXES)),
    *CAB_SIDE_BOXES,
    *HOOD_LANDING_BOXES,
    ((30.2, 0, 184.0), (120.0, 129.0, 6.5)),
    ((31.0, 0, 181.2), (130.0, 139.0, 5.1)),
    ((274.0, 0, 80.5), (23.6, 177.7, 17.4)),
    ((270.9, 0, 92), (25.7, 178.6, 5.5)),
    ((274.3, 0, 110.7), (9.5, 108.8, 40.9)),
    *(((273.4, side*68.3, 112.4), (10.8, 36.4, 29.7)) for side in (-1, 1)),
    *(((261.5, side*82.5, 107.8), (10.4, 9.2, 34.0)) for side in (-1, 1)),
)


def panel_boxes(part):
    if part == "hood":
        shapes = [((x, 0, z), (length, width, height))
                  for x, z, length, width, height in (
                      (154,133.1,28,162,8), (187,135.1,38,165,8.4),
                      (224,135.1,36,163,8.4), (254.6,135.9,25.6,148,6.2),
                      (158,139.3,28,72,7.6), (190,143.4,36,80,7.0),
                      (227,146.1,38,80,7.0), (255.5,143.5,19,76,6.8),
                  )]
        return AngularBody.local_boxes(shapes, HINGES[part])
    if part == "tailgate":
        return AngularBody.local_boxes([AngularBody.TAILGATE_BOX], HINGES[part])
    side = -1 if part == "left" else 1
    shapes = [((78.9, side*84.5, 94.9), (109.6, 13.8, 69.2)),
              ((116.9, side*101.8, 137.6), (16.6, 23.5, 15.3))]
    for z, front in ((136, 136), (148, 124), (160, 112), (172, 100)):
        y = side*(81.4-.28*(z-135.3))
        shapes.append((((24+front)/2, y, z), (front-24, 3.6, 13.5), (0, 0, -15.6*side)))
    return AngularBody.local_boxes(shapes, HINGES[part])
