"""Edits to name tables, preload dependencies, and cooked Blueprint functions."""
import struct

from PakKit import EXPORT_RECORD_SIZE, context, field, final_call, op, pack, raw, unpack, virtual_call

CORE = "/Script/CoreUObject"
ENGINE = "/Script/Engine"
UMG = "/Script/UMG"


def add_imports(package, imports, graph_name=None):
    """Append verified UE4 import records and, for scripts, preload references."""
    def name_parts(value):
        return value if isinstance(value, tuple) else (value, 0)

    package.append_names(list(dict.fromkeys(
        name_parts(value)[0] for kind, script, name, owner in imports for value in (kind, script, name)
    )))
    header = package.header
    records = bytearray()
    added = []
    refs = []
    exact = {}
    if any(isinstance(name, tuple) for _, _, name, _ in imports):
        offset = unpack("i", header, 69)[0]
        for index, name in enumerate(package.imports):
            outer, _, number = unpack("iii", header, offset+index*28+16)
            exact[(name, number, outer)] = -index-1
    for kind, script, name, owner in imports:
        if isinstance(name, str) and name in package.imports:
            refs.append(package.ref(name))
            continue
        outer = exact[(*owner, 0)] if isinstance(owner, tuple) else package.ref(owner) if owner else 0
        label, number = name_parts(name)
        key = label, number, outer
        if key in exact:
            refs.append(exact[key])
            continue
        records += package.fname(script) + package.fname(kind) + pack("iii", outer, package.names.index(label), number)
        package.imports.append(label)
        ref = -len(package.imports)
        exact[key] = ref
        added.append(ref)
        refs.append(ref)

    deps = bytes()
    if graph_name:
        graph, _, _ = package.export_entry(graph_name)
        count, offset = unpack("ii", header, 185)
        first, size = unpack("ii", header, graph + 84)
        if first < 0 or offset + count * 4 != len(header):
            raise ValueError("Unexpected Blueprint preload layout")
        deps = pack("i" * len(added), *added)
        at = offset + (first + size) * 4
        header[at:at] = deps
        struct.pack_into("<i", header, 185, count + len(added))
        struct.pack_into("<i", header, graph + 88, size + len(added))
        for index in range(package.export_count):
            record = package.export_offset + index * EXPORT_RECORD_SIZE
            first_dep = unpack("i", header, record + 84)[0]
            if record != graph and first_dep >= first + size:
                struct.pack_into("<i", header, record + 84, first_dep + len(added))

    for index in range(package.export_count):
        at = package.export_offset + index * EXPORT_RECORD_SIZE + 36
        struct.pack_into("<q", header, at, unpack("q", header, at)[0] + len(records) + len(deps))
    for at in (61, 73, 165, 189):
        struct.pack_into("<i", header, at, unpack("i", header, at)[0] + len(records))
    struct.pack_into("<q", header, 169, unpack("q", header, 169)[0] + len(records) + len(deps))
    struct.pack_into("<i", header, 65, len(package.imports))
    header[package.export_offset:package.export_offset] = records
    package.export_offset += len(records)
    struct.pack_into("<i", header, 24, len(header))
    return refs


def clone_owned_exports(package, owner, clones, new_refs, templates=None):
    """Append owned exports and preload them before their owning export serializes."""
    def label_parts(label):
        return label if isinstance(label, tuple) else (label, 0)

    package.append_names(list(dict.fromkeys(label_parts(label)[0] for _, label, _ in clones)))
    header = package.header
    export_count = package.export_count
    depends_at = unpack("i", header, 73)[0]
    registry_at = unpack("i", header, 165)[0]
    preload_count, preload_at = unpack("ii", header, 185)
    if (depends_at != package.export_offset+export_count*EXPORT_RECORD_SIZE
            or header[depends_at:registry_at] != bytes(4*export_count)
            or registry_at+4 != preload_at or preload_at+4*preload_count != len(header)
            or package.exports[-4:] != header[:4]):
        raise ValueError("Unexpected SIERRA export package layout")

    records = [bytearray(header[at:at+EXPORT_RECORD_SIZE])
               for at in range(package.export_offset, depends_at, EXPORT_RECORD_SIZE)]
    parent = records[owner-1]
    first, serialize_before_serialize, create_before_serialize = unpack("iii", parent, 84)
    insert = first+serialize_before_serialize+create_before_serialize
    extra_preloads = bytearray(pack(f"{len(new_refs)}i", *new_refs))
    ref_map = {ref: export_count+i for i, (ref, _, _) in enumerate(clones, 1)}
    new_records, payloads = [], bytearray()
    for ref, label, payload in clones:
        if templates and ref in templates:
            # A new component type (e.g. the first socket on a door) has
            # no local export to clone. Its import IDs belong to this package.
            template, refs = templates[ref]
            record = bytearray(template)
        else:
            record = records[ref-1].copy()
            begin, *counts = unpack("5i", record, 84)
            refs = unpack(f"{sum(counts)}i", header, preload_at+4*begin)
        struct.pack_into("<i", record, 84, preload_count+len(extra_preloads)//4)
        extra_preloads.extend(pack(f"{len(refs)}i", *(ref_map.get(value, value) for value in refs)))
        outer = unpack("i", record, 12)[0]
        struct.pack_into("<i", record, 12, ref_map.get(outer, outer))
        name, number = label_parts(label)
        record[16:24] = pack("ii", package.names.index(name), number)
        offset = len(header)+len(package.exports)-4+len(payloads)
        struct.pack_into("<qq", record, 28, len(payload), offset)
        new_records.append(record)
        payloads.extend(payload)

    grow_records = len(new_records)*EXPORT_RECORD_SIZE
    grow_tables = grow_records+len(new_records)*4
    grow_header = grow_tables+len(extra_preloads)
    struct.pack_into("<i", parent, 92, create_before_serialize+len(new_refs))
    for record in records:
        begin = unpack("i", record, 84)[0]
        if begin >= insert:
            struct.pack_into("<i", record, 84, begin+len(new_refs))
    for record in (*records, *new_records):
        offset = unpack("q", record, 36)[0]
        struct.pack_into("<q", record, 36, offset+grow_header)

    preloads = header[preload_at:]
    at = insert*4
    preloads[at:at] = extra_preloads[:len(new_refs)*4]
    preloads.extend(extra_preloads[len(new_refs)*4:])
    header[package.export_offset:] = (b"".join((*records, *new_records))
                                     + bytes(4*(export_count+len(clones)))
                                     + header[registry_at:preload_at] + preloads)
    package.export_count += len(clones)
    for at, value in ((24, len(header)), (57, package.export_count), (73, depends_at+grow_records),
                      (113, package.export_count), (165, registry_at+grow_tables),
                      (185, preload_count+len(extra_preloads)//4), (189, preload_at+grow_tables)):
        struct.pack_into("<i", header, at, value)
    bulk = unpack("q", header, 169)[0]
    struct.pack_into("<q", header, 169, bulk+grow_header+len(payloads))
    package.exports[-4:-4] = payloads


class Graph:
    def __init__(self, package, asset, script):
        self.package = package
        self.name = "ExecuteUbergraph_" + asset
        self.script = script
        self.class_name = asset + "_C"
        class_record, _, _ = package.export_entry(self.class_name)
        graph_record, _, _ = package.export_entry(self.name)
        self.graph_ref = (graph_record - package.export_offset) // EXPORT_RECORD_SIZE + 1
        self.class_ref = (class_record - package.export_offset) // EXPORT_RECORD_SIZE + 1
        self.program = raw(b"")
        self.end = unpack("i", package.exports, script - 8)[0] - 1

    def imports(self, classes, functions):
        return add_imports(self.package, classes + [("Function", CORE, name, owner)
                                                   for name, owner in functions], self.name)

    def local(self, name, number=0):
        return op(0x00, field(self.package, name, self.graph_ref, number))

    def call(self, name, *args):
        return final_call(self.package, 0x68, name, *args)

    def on(self, target, name, *args, result=None):
        function = final_call(self.package, 0x1c, name, *args) if name in self.package.imports else self.virtual(name, *args)
        return context(self.package, target, function, result)

    def virtual(self, name, *args):
        return virtual_call(self.package, name, *args)

    def store_obj(self, name, value, number=0):
        return op(0x5f, self.local(name, number), value)

    def literal_name(self, name):
        return op(0x21, raw(self.package.fname(name), 12))

    def finish(self, extra_locals=(), transform_local=None, component_array=None):
        package = self.package
        package.extend_ubergraph(self.name, self.script, self.program)
        if extra_locals or transform_local or component_array:
            self.add_locals(extra_locals, transform_local, component_array)

    def add_locals(self, locals_, transform_local, component_array):
        package = self.package
        record, _, start = package.export_entry(self.name)
        # These graph UFunctions begin with the common field header and the
        # IntProperty EntryPoint as the first field. Copy the verified 51-byte
        # FObjectProperty template used for the stock graph's object locals.
        section = package.exports[start:self.script - 8]
        if section[24:40] != package.fname("IntProperty") + package.fname("EntryPoint"):
            raise ValueError("Unexpected spawn graph declaration header")
        new = b""
        if locals_:
            donor = section.find(package.fname("ObjectProperty") + package.fname(locals_[0][2]))
            if donor < 0:
                raise ValueError("Missing spawn graph local template")
            template = bytes(section[donor:donor+51])
            new = b"".join(template[:8] + package.fname(name) + template[16:47] + pack("i", package.ref(typ))
                           for name, typ, _ in locals_)
        if transform_local:
            # FStructProperty header matches the game's FTransform graph local.
            new += package.fname("StructProperty") + package.fname(transform_local)
            new += pack("iiiqH", 1, 1, 48, 2, 0) + package.fname("None") + bytes(1)
            new += pack("i", package.ref("Transform"))
        if component_array:
            name = package.fname(component_array)
            ending = package.fname("None") + bytes(1)
            # Match the stock GetComponentsByTag array and its object inner property.
            new += package.fname("ArrayProperty") + name + pack("iiiqH", 1, 1, 16, 0x8008000000, 0) + ending
            new += package.fname("ObjectProperty") + name + pack("iiiqH", 1, 1, 8, 0x80000, 0) + ending
            new += pack("i", package.ref("ActorComponent"))
        at = self.script - 8
        package.exports[at:at] = new
        count = len(locals_) + bool(transform_local) + bool(component_array)
        struct.pack_into("<i", package.exports, start + 20, unpack("i", section, 20)[0] + count)
        struct.pack_into("<q", package.header, record + 28, unpack("q", package.header, record + 28)[0] + len(new))
        struct.pack_into("<q", package.header, 169, unpack("q", package.header, 169)[0] + len(new))
        for index in range(package.export_count):
            at = package.export_offset + index * EXPORT_RECORD_SIZE + 36
            offset = unpack("q", package.header, at)[0]
            if offset > len(package.header) + start:
                struct.pack_into("<q", package.header, at, offset + len(new))


def integer(value):
    return op(0x1d, raw(pack("i", value)))


def boolean(value):
    return op(0x27 if value else 0x28)


def byte(value):
    return op(0x24, raw(bytes([value])))


def scalar(value):
    return op(0x1e, raw(pack("f", value)))


def vector(x, y, z):
    return op(0x23, raw(pack("fff", x, y, z)))


SELF = op(0x17)
NULL = op(0x2a)
