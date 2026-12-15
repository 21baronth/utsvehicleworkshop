"""Guide companion. Read the stock Pickup's fixed filler pocket from a local PAK."""
import argparse
from pathlib import Path

from mesh import export_bytes, mesh_info, package, property_list
from PakKit import read_base_assets, unpack

MATERIAL = "Mat_PolygonStreetRacer_01_A"


def pickup_faces(stock):
    names = {"CAR_Pickup", "SM_CarPickup_Body"}
    files = read_base_assets(stock, {}, select=lambda k:
                             k.endswith((".uasset", ".uexp")) and Path(k).stem in names)
    car = package(files, "CAR_Pickup")[1]
    tank = export_bytes(car, "childGasTank_GEN_VARIABLE")
    tag = property_list(car, tank)[0]["RelativeLocation"]
    origin = unpack("fff", tank, tag.value)
    body = package(files, "SM_CarPickup_Body")[1]
    pos, _, uv, sections, mats = mesh_info(body, "SM_CarPickup_Body")
    local = [tuple(a-b for a,b in zip(p, origin)) for p in pos]

    # The pocket walls and neck share a material but are disconnected islands.
    def inside(x, y, z):
        return -26 < x < 3 and -4 < y < 15 and -11 < z < 11

    faces = [t for slot, group in sections if mats[slot] == MATERIAL
             for t in group if all(inside(*local[i]) for i in t)]
    rim = {local[i] for t in faces for i in t if local[i][1] < 1}
    if len(faces) != 86 or len(rim) != 4:
        raise ValueError("Unexpected Pickup mesh. Check the original game PAK and version.")
    return [tuple((local[i], uv[i]) for i in (a,c,b)) for a,b,c in faces]


def coordinates(p, sierra):
    x,y,z = p
    if not sierra:
        # Center the mouth at the origin, in centimeters. Positive Y runs inward.
        return x + 11.6373, y - 0.2604, z - 0.2204
    # Invert the guide truck's Body fit. Its rim meets the curved outer skin
    # while the stock door sits 0.65 cm deeper than in the first trial.
    game = (x - 73.9177, -89.365 if y < 1 else y - 88.9754, z + 86.0396)
    shift = (-12.1303963659, 0, -19.2814851158)
    scale = (0.988219662969, 0.988219662522, 0.988219662941)
    return tuple((a-b)/s for a,b,s in zip(game,shift,scale))


def write_obj(stock, dest, sierra=False):
    if dest.suffix.lower() != ".obj":
        raise ValueError("Choose an output filename ending in .obj")
    lines = ["o PickupRecess", "usemtl " + MATERIAL]
    for n,face in enumerate(pickup_faces(stock)):
        for p,(u,v) in face:
            lines.append("v %.5f %.5f %.5f" % coordinates(p, sierra))
            lines.append("vt %.8f %.8f" % (u, 1-v))
        lines.append("f " + " ".join(f"{i}/{i}" for i in range(3*n+1,3*n+4)))
    with dest.open("x", encoding="ascii") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="Original WindowsNoEditor.pak")
    parser.add_argument("output", type=Path, help="New, unused OBJ filename")
    parser.add_argument("--sierra", action="store_true", help="Use the guide Sierra's raw OBJ coordinates")
    args = parser.parse_args()
    try:
        write_obj(args.stock, args.output, args.sierra)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Wrote {args.output} (86 triangles, 2 connected pieces). Keep this mesh on Body.")
