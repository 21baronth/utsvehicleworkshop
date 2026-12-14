"""UE 4.27 cooked-package and native PAK format helpers."""
from __future__ import annotations

import hashlib
import io
import struct
import zlib
from dataclasses import dataclass


MAGIC = 0x5A6F12E1
BASE_FOOTER_SIZE = 221
EXPORT_RECORD_SIZE = 104


def pack(fmt, *values):
    return struct.pack("<" + fmt, *values)


def unpack(fmt, data, offset=0):
    return struct.unpack_from("<" + fmt, data, offset)


def read(stream, fmt):
    return struct.unpack("<" + fmt, stream.read(struct.calcsize("<" + fmt)))


def read_string(stream):
    (length,) = read(stream, "i")
    if length <= 0:
        raise ValueError("Expected an ANSI package string")
    return stream.read(length).removesuffix(b"\0").decode("utf-8")


def disk_string(value):
    encoded = value.encode("utf-8") + b"\0"
    return pack("i", len(encoded)) + encoded


def read_base_assets(path, source_hashes, optional_paths=(), select=None):
    """Read verified entries and resolve soft-referenced paths in the V11 directory index."""
    with path.open("rb") as game:
        game.seek(-BASE_FOOTER_SIZE, 2)
        footer = game.read(BASE_FOOTER_SIZE)
        magic, version, index_at, index_size = unpack("IIQQ", footer, 17)
        if (magic, version, footer[16]) != (MAGIC, 11, 0):
            raise ValueError("The game archive format differs from Steam build 24481784")
        game.seek(index_at)
        index_bytes = game.read(index_size)
        if hashlib.sha1(index_bytes).digest() != footer[41:61]:
            raise ValueError("The game's package index failed its integrity check")
        index = io.BytesIO(index_bytes)
        if read_string(index) != "../../../":
            raise ValueError("Unexpected package mount point")
        index.read(12)  # Entry count and path hash seed.
        for _ in range(2):  # The path hash index precedes the full directory index.
            if read(index, "I")[0] != 1:
                raise ValueError("The game archive is missing a required directory index")
            directory_at, directory_size = read(index, "QQ")
            directory_hash = index.read(20)
        encoded = index.read(read(index, "I")[0])
        game.seek(directory_at)
        directory_bytes = game.read(directory_size)
        if hashlib.sha1(directory_bytes).digest() != directory_hash:
            raise ValueError("The game's directory index failed its integrity check")
        directory = io.BytesIO(directory_bytes)
        offsets = {}
        # A cooked import may spell a folder differently from the PAK index.
        optional_paths = tuple(optional_paths)
        folded_paths = {name.casefold() for name in optional_paths}
        alternatives = {}
        wanted = set(source_hashes) | set(optional_paths)
        for _ in range(read(directory, "I")[0]):
            folder = read_string(directory)
            for _ in range(read(directory, "I")[0]):
                name = read_string(directory)
                (entry,) = read(directory, "i")
                full_name = folder + name
                if full_name in wanted or (select is not None and select(full_name)):
                    offsets[full_name] = entry
                folded = full_name.casefold()
                if folded in folded_paths:
                    alternatives.setdefault(folded, {})[full_name] = entry
        if not source_hashes.keys() <= offsets.keys():
            raise ValueError("The required game assets are missing")
        for name in optional_paths:
            if name not in offsets:
                matches = alternatives.get(name.casefold(), {})
                if len(matches) > 1:
                    raise ValueError(f"Ambiguous package path for {name}")
                if matches:
                    offsets[name] = next(iter(matches.values()))

        assets = {}
        for name, entry in offsets.items():
            if entry < 0:
                raise ValueError(f"The game has an unexpected index entry for {name}")
            flags = unpack("I", encoded, entry)[0]
            cursor = entry + (8 if flags & 63 == 63 else 4)
            offset = unpack("I" if flags & (1 << 31) else "Q", encoded, cursor)[0]
            game.seek(offset)
            _, _, uncompressed, compression = read(game, "QQQI")
            game.read(20)
            if compression not in (0, 1):
                raise ValueError(f"Unsupported compression on {name}")
            blocks = [read(game, "QQ") for _ in range(read(game, "I")[0])] if compression else []
            if read(game, "BI")[0] != 0:
                raise ValueError(f"Unsupported archive flags on {name}")
            if blocks:
                parts = []
                for start, end in blocks:
                    game.seek(offset + start)
                    parts.append(zlib.decompress(game.read(end - start)))
                data = b"".join(parts)
            else:
                data = game.read(uncompressed)
            expected = source_hashes.get(name)
            if len(data) != uncompressed or (expected and hashlib.sha256(data).hexdigest() != expected):
                raise ValueError(f"{name} does not match Steam build 24481784")
            assets[name] = data
        return assets


def read_patch_assets(path, source_hashes):
    """Read the known uncompressed Trailer Carryover entries, with hashes."""
    with path.open("rb") as stream:
        stream.seek(-BASE_FOOTER_SIZE, 2)
        footer = stream.read(BASE_FOOTER_SIZE)
        magic, version, start, size = unpack("IIQQ", footer, 17)
        if (magic, version, footer[16]) != (MAGIC, 8, 0):
            raise ValueError(f"Unsupported Trailer Carryover archive format: {path.name}")
        stream.seek(start)
        contents = stream.read(size)
        if hashlib.sha1(contents).digest() != footer[41:61]:
            raise ValueError(f"Trailer Carryover index failed its integrity check: {path.name}")
        index = io.BytesIO(contents)
        if read_string(index) != "../../../":
            raise ValueError(f"Unexpected Trailer Carryover mount point: {path.name}")
        files = {}
        for _ in range(read(index, "i")[0]):
            name = read_string(index)
            offset, stored, uncompressed, method = read(index, "QQQI")
            digest = index.read(20)
            flags, _ = read(index, "BI")
            if name not in source_hashes:
                continue
            if method != 0 or flags or stored != uncompressed or offset+53+stored > start:
                raise ValueError(f"Unsupported Trailer Carryover asset: {name}")
            stream.seek(offset+53)
            payload = stream.read(stored)
            if hashlib.sha1(payload).digest() != digest or hashlib.sha256(payload).hexdigest() != source_hashes[name]:
                raise ValueError(f"Rebuild Trailer Carryover v0.1.0 before installing the SIERRA: {path.name}")
            files[name] = payload
        if files.keys() != source_hashes.keys():
            raise ValueError(f"Trailer Carryover is missing a required Blueprint: {path.name}")
        return files


class CookedBlueprint:
    def __init__(self, header, exports):
        self.header = bytearray(header)
        self.exports = bytearray(exports)
        self.original_header_size = len(header)
        name_count, name_offset = unpack("ii", header, 41)
        self.export_count, self.export_offset = unpack("ii", header, 57)
        import_count, import_offset = unpack("ii", header, 65)
        names = io.BytesIO(header)
        names.seek(name_offset)
        self.names = []
        for _ in range(name_count):
            self.names.append(read_string(names))
            names.read(4)
        self.imports = [
            self.names[unpack("i", header, import_offset + index * 28 + 20)[0]]
            for index in range(import_count)
        ]

    def ref(self, name):
        return -self.imports.index(name) - 1

    def fname(self, name):
        return pack("ii", self.names.index(name), 0)

    def export_entry(self, name):
        name_index = self.names.index(name)
        for index in range(self.export_count):
            record = self.export_offset + index * EXPORT_RECORD_SIZE
            label, _ = unpack("ii", self.header, record + 16)
            if label == name_index:
                size, offset = unpack("qq", self.header, record + 28)
                return record, size, offset - len(self.header)
        raise ValueError(f"Missing export {name}")

    def edit_name_table(self, start, end, record):
        delta = len(record) - (end - start)
        # Absolute header offsets after the name table in this cooked UE 4.27 summary.
        for offset in (24, 61, 69, 73, 165, 189):
            value = unpack("i", self.header, offset)[0]
            struct.pack_into("<i", self.header, offset, value + delta)
        external_bulk_offset = unpack("q", self.header, 169)[0]
        struct.pack_into("<q", self.header, 169, external_bulk_offset + delta)
        for index in range(self.export_count):
            field = self.export_offset + index * EXPORT_RECORD_SIZE + 36
            value = unpack("q", self.header, field)[0]
            struct.pack_into("<q", self.header, field, value + delta)

        self.header[start:end] = record
        self.export_offset += delta
    def append_names(self, names):
        names = [name for name in names if name not in self.names]
        if not names:
            return
        (table_end,) = unpack("i", self.header, 69)
        records = b"".join(disk_string(name) + name_hashes(name) for name in names)
        self.edit_name_table(table_end, table_end, records)
        self.names.extend(names)
        for count_field in (41, 117):
            struct.pack_into("<i", self.header, count_field, len(self.names))

    def extend_ubergraph(self, name, script_at, additions):
        record, size, start = self.export_entry(name)
        if not start <= script_at < start + size:
            raise ValueError("Unexpected Ubergraph export offset")
        vm_size, serialized_size = unpack("ii", self.exports, script_at - 8)
        script_end = script_at + serialized_size
        if self.exports[script_end - 1] != 0x53:
            raise ValueError("Unexpected end of the original Blueprint bytecode")
        growth = len(additions.disk)
        self.exports[script_end - 1:script_end - 1] = additions.disk
        struct.pack_into("<ii", self.exports, script_at - 8, vm_size + additions.vm, serialized_size + growth)
        struct.pack_into("<q", self.header, record + 28, size + growth)
        for index in range(self.export_count):
            field = self.export_offset + index * EXPORT_RECORD_SIZE + 36
            offset = unpack("q", self.header, field)[0]
            if offset > len(self.header) + start:
                struct.pack_into("<q", self.header, field, offset + growth)
        bulk_offset = unpack("q", self.header, 169)[0]
        struct.pack_into("<q", self.header, 169, bulk_offset + growth)


def name_hashes(name):
    folded = 0
    for char in name.upper().encode("ascii"):
        term = ((folded ^ char) & 0xFF) << 24
        for _ in range(8):
            term = ((term << 1) & 0xFFFFFFFF) ^ (0x04C11DB7 if term & (1 << 31) else 0)
        folded = (folded >> 8) ^ term
    return pack("HH", folded & 0xFFFF, zlib.crc32(name.encode("utf-32le")) & 0xFFFF)


@dataclass(frozen=True)
class Code:
    disk: bytes
    vm: int

    def __add__(self, other):
        return Code(self.disk + other.disk, self.vm + other.vm)


def raw(data, vm=None):
    return Code(data, len(data) if vm is None else vm)


def op(token, *args):
    code = raw(bytes([token]))
    for arg in args:
        code += arg
    return code


def copied(blueprint, start, end, vm):
    return raw(bytes(blueprint.exports[start:end]), vm)


def jump(address):
    return op(0x06, raw(pack("I", address)))


def branch_false(address, condition):
    return op(0x07, raw(pack("I", address)), condition)


def field(blueprint, name=None, owner=0, number=0):
    if name is None:
        return raw(pack("ii", 0, 0), 8)
    index = blueprint.names.index(name)
    return raw(pack("iiii", 1, index, number, owner), 8)


def peek(blueprint, source, member_field):
    return context(blueprint, source, op(0x01, member_field), member_field)


def context(blueprint, source, call, result=None):
    return op(0x19, source, raw(pack("I", call.vm)), result or field(blueprint), call)


def final_call(blueprint, token, name, *args):
    return op(token, raw(pack("i", blueprint.ref(name)), 8), *args, raw(bytes([0x16])))


def virtual_call(blueprint, name, *args):
    return op(0x45, raw(blueprint.fname(name), 12), *args, raw(bytes([0x16])))


def make_patch_pak(assets):
    """Write an uncompressed UE4 V8B PAK, which UE 4.27 can mount natively."""
    body = io.BytesIO()
    index = io.BytesIO()
    index.write(disk_string("../../../"))
    index.write(pack("i", len(assets)))
    for name, payload in assets.items():
        offset = body.tell()
        metadata = pack("QQI", len(payload), len(payload), 0)
        metadata += hashlib.sha1(payload).digest() + pack("BI", 0, 0)
        body.write(pack("Q", 0) + metadata + payload)
        index.write(disk_string(name) + pack("Q", offset) + metadata)
    index_bytes = index.getvalue()
    footer = bytes(17) + pack("IIQQ", MAGIC, 8, body.tell(), len(index_bytes))
    footer += hashlib.sha1(index_bytes).digest() + bytes(160)
    return body.getvalue() + index_bytes + footer
