"""Read the LOD0 positions, normals, and texture coordinates of the stock Badger."""

import struct

from PakKit import unpack


BADGER_MESHES = {
    "SM_CarPickup_Body": (3646, "1a96ff34547611b7a6abea61826e25614aeda5106c6ea2c9ec976cbe4915f7fc",
                         "01f54eba78b3c15cbe60a5f6010f2eb381764ac86f74af65d75c6465139e2877"),
    "SM_Car_Badger_DoorLeft": (1222, "49b8e448e1fe729b6e836a5008c3910b14803a8d11116c3a9b34db5275561729",
                             "f005403f7e07199c5ac6410e1cbb3ac095a4fa57defd4f5a6a9589ce8e0b5ca8"),
    "SM_Car_Badger_DoorRight": (1222, "57f33250345cc2152c814b6a7fadd8a05b43fb51ee1bf2680473c5b753be2604",
                              "386b508fbf73c8128d799ebccc16f515c84289cf75f525db83c15219f204d6cf"),
}
BADGER_FOLDER = "/Game/_CARS/Pickup/Meshes/"


def find_position_buffer(data):
    signature = b"\x01\x08\x0c\0\0\0"
    start = data.find(signature)
    while 0 <= start < len(data)-18:
        count, element_size, length = unpack("3I", data, start+6)
        tangents = start+18+12*count
        if (count and element_size == 12 and length == count and tangents+26 < len(data)
                and unpack("I", data, tangents+6)[0] == count):
            return start
        start = data.find(signature, start+1)
    raise ValueError("Could not identify the stock mesh position buffer")


def read_lod(package, name):
    _, size, start = package.export_entry(name)
    data = package.exports[start:start+size]
    positions_at = BADGER_MESHES[name][0] if name in BADGER_MESHES else find_position_buffer(data)
    offset = positions_at
    stride, count, element_size, length = unpack("4I", data, offset+2)
    if data[offset:offset+2] != b"\x01\x08" or (stride, element_size, length) != (12, 12, count):
        raise ValueError(f"Unexpected {name} positions")
    offset += 18
    limit = offset+12*count
    positions = tuple(struct.iter_unpack("<3f", data[offset:limit]))
    uv_count, total, full, high, element_size, length = unpack("6I", data, limit+2)
    if high or total != count or (element_size, length) != (8, count):
        raise ValueError(f"Unexpected {name} tangents")
    offset = limit+26
    limit = offset+8*count
    normals = tuple(tuple(axis/127 for axis in row[4:7]) for row in
                    struct.iter_unpack("<8b", data[offset:limit]))
    element_size, length = unpack("II", data, limit)
    if element_size != (8 if full else 4) or length != count*uv_count:
        raise ValueError(f"Unexpected {name} texture coordinates")
    offset = limit+8
    limit = offset+element_size*length
    texcoords = tuple(unpack("2f" if full else "2e", data, at)
                      for at in range(offset, limit, element_size*uv_count))
    offset = limit+2
    stride, color_count = unpack("II", data, offset)
    offset += 8
    if color_count:
        element_size, length = unpack("II", data, offset)
        if (stride, element_size, length) != (4, 4, color_count):
            raise ValueError(f"Unexpected {name} vertex colors")
        offset += 8+color_count*4
    wide, storage, size = unpack("III", data, offset)
    if wide not in (0, 1) or storage != 1:
        raise ValueError(f"Unexpected {name} index buffer")
    width = 4 if wide else 2
    faces = tuple(struct.iter_unpack("<3I" if wide else "<3H", data[offset+12:offset+12+size]))
    offset = positions_at-12
    for section_count in range(1, 16):
        start = offset-36*section_count
        sections = [unpack("9I", data, start+36*i) for i in range(section_count)]
        if unpack("I", data, start-4)[0] == section_count and sum(row[2] for row in sections)*3*width == size:
            break
    else:
        raise ValueError(f"Unexpected {name} sections")
    return positions, normals, texcoords, [(m, faces[first//3:first//3+count])
                                           for m, first, count, *_ in sections]
