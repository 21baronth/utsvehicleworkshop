"""Cooked packages and the SIERRA spawn binding."""

from contextlib import contextmanager, nullcontext
import io
import os
from pathlib import Path
import re
import struct
import tempfile

from CookedEdits import CORE, ENGINE, Graph, NULL, SELF, add_imports, boolean, byte, integer, scalar, vector
from PakKit import (EXPORT_RECORD_SIZE, branch_false, context, copied, disk_string, field, final_call, jump,
                    name_hashes, op, pack, peek, raw, read_string, unpack)

# Saved vehicles resolve this package and generated class by their exact names.
VEHICLE_PATH = "/Game/_CARS/Bear/CAR_Silv"
VEHICLE_ASSET = VEHICLE_PATH.rsplit("/", 1)[-1]
SIERRA99_PATH = "/Game/_CARS/Bear/CAR_Sierra99"
SIERRA99_TAG = "SIERRA99"
BODY_LIGHTS_TAG = "SIERRABody"
WINDSHIELD_ITEM = "/Game/_ITEMS/Windshield/ITEM_Windshield"
AIRFILTER_ITEM = "/Game/_ITEMS/Airfilters/ITEM_Airfilter_Simple"
# Outdoor SIERRA bay beside the blue container, forward of the fence line.
FENCE_CLEARANCE_SHIFT = 100.0
HOME_BAY = (1506.07, -695768.40 - FENCE_CLEARANCE_SHIFT, 153.0)
SIERRA99_BAY = (2047.31, -695778.95 - FENCE_CLEARANCE_SHIFT, 153.0)
HOME_ROTATION = (0.0, -90.0, 0.0)
HOME_APPROACH = (3759.95, -696923.25, 153.0)
SIERRA99_APPROACH = (3759.95, -697323.25, 153.0)
HOME_SPAWN_RADIUS = 2000
SPAWN_CLEARANCE = 75
# Probe the center and all four corners of the wheel and chassis envelope.
GROUND_PROBE_OFFSETS = ((0, 0), (235, -82), (235, 82), (-210, -82), (-210, 82))
PRIMER_COLOR = (0.5625, 0.5625, 0.5625, 1.0)
REAR_LIGHT_COMPONENT = "SIERRARearLight"
REAR_LIGHT_COMPONENTS = "SIERRARearLightComponents"
SOFT_CLASS_FUNCTIONS = (
    ("MakeSoftClassPath", "KismetSystemLibrary"),
    ("Conv_SoftClassPathToSoftClassRef", "KismetSystemLibrary"),
    ("LoadClassAsset_Blocking", "KismetSystemLibrary"),
)


# Centimeter spacing along the truck's passenger side, from rear to front.
ACCESSORIES = (
    ("/Game/_ITEMS/Spoilers/ITEM_Spoiler_1", -230),
    ("/Game/_ITEMS/CarOrnament/ITEM_CarOrnament_1", -75),
    ("/Game/_ITEMS/CarRoof/ITEM_CarRoof_1", 65),
    ("/Game/_ITEMS/Bumpers/Front/ITEM_BumperFront_1", 230),
)

def rename_asset(package, original, replacement):
    stream = io.BytesIO(package.header)
    stream.seek(unpack("i", package.header, 45)[0])
    edits = []
    for index in range(len(package.names)):
        start = stream.tell()
        name = read_string(stream)
        stream.read(4)
        if original not in name:
            continue
        new = name.replace(original, replacement)
        record = disk_string(new) + name_hashes(new)
        edits.append((start, stream.tell(), record))
        package.names[index] = new
    for start, end, record in reversed(edits):
        if len(record) == end-start:
            package.header[start:end] = record
        else:
            package.edit_name_table(start, end, record)
    package.imports = [n.replace(original, replacement) for n in package.imports]


def export_bytes(package, name):
    _, size, start = package.export_entry(name)
    return package.exports[start:start+size]


def replace_export(package, name, payload):
    record, size, offset = package.export_entry(name)
    growth = len(payload) - size
    package.exports[offset:offset+size] = payload
    struct.pack_into("<q", package.header, record + 28, len(payload))
    for i in range(package.export_count):
        at = package.export_offset + i * EXPORT_RECORD_SIZE + 36
        absolute = unpack("q", package.header, at)[0]
        if absolute > len(package.header) + offset:
            struct.pack_into("<q", package.header, at, absolute + growth)
    struct.pack_into("<q", package.header, 169, unpack("q", package.header, 169)[0] + growth)


def patch_discovery(package):
    # This SIERRA-local callback used a stock vehicle's achievement entry.
    # World/save discovery continues to use the dynamically resolved class.
    record, _, _ = package.export_entry(f"ExecuteUbergraph_{VEHICLE_ASSET}")
    graph_ref = (record - package.export_offset) // EXPORT_RECORD_SIZE + 1
    found = export_bytes(package, "ImFound")
    stock = pack("iiBiBi", 18, 14, 0x46, graph_ref, 0x1d, 0xdea) + b"\x16\x04\x0b\x53"
    if found[24:46] != stock:
        raise ValueError("Unexpected Buffalo achievement entry")
    replace_export(package, "ImFound", found[:24] + pack("ii", 3, 3) + b"\x04\x0b\x53" + found[46:])


def patch_world_vehicle_pool(package):
    name = "ChooseCar"
    record, _, start = package.export_entry(name)
    owner = (record - package.export_offset) // EXPORT_RECORD_SIZE + 1
    class_record, _, _ = package.export_entry("BP_NewCarSpawner_C")
    class_owner = (class_record - package.export_offset) // EXPORT_RECORD_SIZE + 1
    data = export_bytes(package, name)
    script_at, buffalo_at = 1701, 3908
    library = op(0x20, raw(pack("i", package.ref("Default__KismetArrayLibrary")), 8))
    pool = op(0x01, field(package, "CarsForChoose", class_owner))
    candidate = op(0x00, field(package, "Temp_class_Variable", owner, 5))
    result = field(package, "CallFunc_Array_AddUnique_ReturnValue", owner, 6)
    result_local = op(0x00, result)

    def add_candidate(class_name):
        cls = op(0x20, raw(pack("i", package.ref(class_name)), 8))
        call = final_call(package, 0x1c, "Array_AddUnique", pool, candidate)
        return op(0x5f, candidate, cls) + op(0x0f, result, result_local,
                                               context(package, library, call, result))

    stock = add_candidate("CAR_Farmer_C")
    body = stock + op(0x4d)
    if (unpack("ii", data, script_at-8) != (2076, 2948)
            or data[buffalo_at:buffalo_at+len(body.disk)] != body.disk):
        raise ValueError("Unexpected Buffalo candidate in the world spawn list")
    class_imports = []
    candidates = []
    for path in (VEHICLE_PATH, SIERRA99_PATH):
        class_name = path.rsplit("/", 1)[1] + "_C"
        class_imports.extend((("Package", CORE, path, None),
                              ("BlueprintGeneratedClass", ENGINE, class_name, path)))
        candidates.append(class_name)
    add_imports(package, class_imports, name)
    # Run the extra entries at the Buffalo's progression tier, before the stock
    # discovery filter and random picker. Return through the existing flow stack.
    additions = stock
    for class_name in candidates:
        additions += add_candidate(class_name)
    additions += op(0x4d)
    entry = unpack("i", data, script_at-8)[0]-1
    package.extend_ubergraph(name, start+script_at, additions)
    # UE serializes every expression linearly, even when a runtime jump
    # bypasses it. Replace the entire case with valid tokens and preserve its
    # VM width so the stock jumps and flow-stack destinations stay valid.
    updated = export_bytes(package, name)
    redirect = jump(entry)
    trampoline = redirect.disk + bytes([0x0b])*(body.vm-redirect.vm)
    script_end = buffalo_at+len(body.disk)
    replacement = updated[:buffalo_at] + trampoline + updated[script_end:]
    disk_size = unpack("i", updated, script_at-4)[0]
    struct.pack_into("i", replacement, script_at-4, disk_size+len(trampoline)-len(body.disk))
    replace_export(package, name, replacement)


def linear_color(package, channels):
    return op(0x2f, raw(pack("i", package.ref("LinearColor")), 8), raw(pack("i", 16)),
              *(scalar(channel) for channel in channels), op(0x30))


def project_rear_light(graph, tag, position, color, power, radius):
    package = graph.package
    start = graph.end + graph.program.vm
    tag = graph.literal_name(tag)
    component = graph.local(REAR_LIGHT_COMPONENT)
    array = graph.local(REAR_LIGHT_COMPONENTS)
    array_field = field(package, REAR_LIGHT_COMPONENTS, graph.graph_ref)
    library = op(0x20, raw(pack("i", package.ref("Default__KismetArrayLibrary")), 8))
    light_class = op(0x20, raw(pack("i", package.ref("SpotLightComponent")), 8))
    search = op(0x0f, array_field, array, final_call(package, 0x1c, "GetComponentsByTag", light_class, tag))
    found = graph.call("Less_IntInt", integer(0), graph.on(library, "Array_Length", array))
    set_power = graph.on(component, "SetIntensity", scalar(0) if power is None else power)
    update = graph.on(library, "Array_Get", array, integer(0), component) + set_power
    if power is None:
        done = start + search.vm + 5 + found.vm + update.vm
        graph.program += search + branch_false(done, found) + update
        return

    # Create one movable spotlight per lens when it first needs to illuminate.
    transform = graph.call("MakeTransform", position, op(0x22, raw(pack("fff", -17, 180, 0))),
                           vector(1, 1, 1))
    add = final_call(package, 0x1c, "AddComponentByClass", light_class, boolean(False), transform, boolean(True))
    create = graph.store_obj(REAR_LIGHT_COMPONENT, add)
    tags = peek(package, component, field(package, "ComponentTags", package.ref("ActorComponent")))
    setup = graph.on(library, "Array_Add", tags, tag)
    setup += graph.on(component, "SetMobility", byte(2))
    setup += graph.on(component, "SetCastShadows", boolean(False))
    setup += graph.on(component, "SetLightColor", linear_color(package, color), boolean(True))
    setup += graph.on(component, "SetAttenuationRadius", scalar(radius))
    setup += graph.on(component, "SetOuterConeAngle", scalar(54))
    setup += graph.on(component, "SetInnerConeAngle", scalar(24))
    setup += set_power + final_call(package, 0x1c, "FinishAddComponent", component, boolean(False), transform)

    valid = graph.call("IsValid", component)
    active = graph.call("Greater_FloatFloat", power, scalar(0))
    missing = start + search.vm + 5 + found.vm + update.vm + 5
    done = missing + 5 + active.vm + create.vm + 5 + valid.vm + setup.vm
    graph.program += search + branch_false(missing, found) + update + jump(done)
    graph.program += branch_false(done, active) + create + branch_false(done, valid) + setup


def forward_body_lights(graph, rear_lamps, sierra99_lamps):
    package = graph.package
    package.append_names([BODY_LIGHTS_TAG])
    # Reuse the stock component search and its correctly typed array and item
    # fields. Other vehicles have no matching tag and keep the stock path.
    search = copied(package, 91530, 91584, 0x84f9-0x84c7)
    stock_tag = package.fname("BrakePadFR")
    if search.disk.count(stock_tag) != 1:
        raise ValueError("Unexpected stock component search")
    search = raw(search.disk.replace(stock_tag, package.fname(BODY_LIGHTS_TAG)), search.vm)
    select = copied(package, 91584, 91647, 0x8530-0x84f9)
    array = graph.local("CallFunc_GetComponentsByTag_ReturnValue")
    library = op(0x20, raw(pack("i", package.ref("Default__KismetArrayLibrary")), 8))
    found = graph.call("Less_IntInt", integer(0), graph.on(library, "Array_Length", array))
    component = graph.local("CallFunc_Array_Get_Item", 8)
    vehicle_mesh = op(0x01, field(package, "VehicleMesh", package.ref("VehicleSystemBase")))
    headlights = op(0x01, field(package, "HeadlightOn", graph.class_ref))
    running = graph.call("SelectFloat", scalar(1.5), scalar(0), headlights)

    def light_mounts(signal):
        for (tag, position), (_, alternate) in zip(rear_lamps[signal], sierra99_lamps[signal]):
            location = vector(*position)
            if position != alternate:
                is_99 = graph.on(SELF, "ActorHasTag", graph.literal_name(SIERRA99_TAG))
                location = graph.call("SelectVector", vector(*alternate), location, is_99)
            yield tag, location

    for start, end, first, resume, parameter in (
        (64445, 64495, 0x3612, 0x3644, "Blinklight"), (64652, 64702, 0x36e1, 0x3713, "Blinklight"),
        (84079, 84129, 0x6f40, 0x6f72, "BrakeLight"), (86326, 86388, 0x754b, 0x7581, "Headlight"),
        (106463, 106525, 0xb150, 0xb186, "BrakeLight"), (108939, 108989, 0xb85c, 0xb88e, "Backdrive"),
        (108990, 109040, 0xb88f, 0xb8c1, "Backdrive"), (109169, 109219, 0xb91a, 0xb94c, "Blinklight"),
    ):
        stock = copied(package, start, end, resume-first)
        if stock.disk[1:18] != vehicle_mesh.disk or stock.disk[36:44] != package.fname(parameter):
            raise ValueError("Unexpected stock lamp material target")
        visible = raw(stock.disk[:1] + component.disk + stock.disk[18:], stock.vm)
        if parameter == "BrakeLight":
            brake = graph.local("CallFunc_SelectFloat_ReturnValue", 2) if start == 106463 else scalar(0)
            light = graph.call("FMax", brake, running)
            visible = graph.on(component, "SetScalarParameterValueOnMaterials", graph.literal_name(parameter), light)
        if parameter == "Headlight":
            visible += graph.virtual("UpdateBrakeLight")
        redirect = jump(graph.end+graph.program.vm)
        if len(stock.disk) != stock.vm:
            redirect += vehicle_mesh
        redirect += raw(b"\x0b" * (stock.vm-redirect.vm))
        if len(redirect.disk) != len(stock.disk):
            raise ValueError("Could not preserve lamp graph layout")
        package.exports[start:end] = redirect.disk
        graph.program += stock + search + branch_false(resume, found) + select + visible
        if parameter == "BrakeLight":
            # The stock brake value includes a 7.5 idle glow when the engine runs.
            power = None
            if start == 106463:
                pedal_glow = graph.call("Subtract_FloatFloat", brake, scalar(7.5))
                power = graph.call("Multiply_FloatFloat", graph.call("FClamp", pedal_glow, scalar(0), scalar(75)),
                                   scalar(3))
            for tag, position in light_mounts(parameter):
                project_rear_light(graph, tag, position, (1.0, 0.018, 0.008, 1.0), power, 425)
        if parameter == "Backdrive":
            for tag, position in light_mounts(parameter):
                project_rear_light(graph, tag, position, (1.0, 0.92, 0.8, 1.0),
                                   scalar(320) if start == 108990 else None, 575)
        graph.program += jump(resume)


def fill_factory_parts(graph):
    package = graph.package
    engine = op(0x01, field(package, "Attached_Engine", graph.class_ref))
    radiator = op(0x01, field(package, "Attached_RadiatorItem", graph.class_ref))
    gas_tank = op(0x01, field(package, "refGasTank", graph.class_ref))
    filter_actor = graph.local("CallFunc_FinishSpawningActor_ReturnValue", 3)
    spawn_transform = graph.local("CallFunc_MakeTransform_ReturnValue", 2)

    def parameter(name):
        return op(0x1f, raw(name.encode("ascii") + b"\0"))

    def fill(item, name, capacity):
        return graph.on(item, "ChangeParameterCurrent", parameter(name), integer(capacity))

    # The stock item parameter maps cap Oil at 5000 and Water at 8000.
    graph.program += graph.on(gas_tank, "ChangeFuel", integer(25000))
    graph.program += fill(engine, "Oil", 5000) + fill(radiator, "Water", 8000)
    spawn = graph.call("BeginDeferredActorSpawnFromClass", SELF, load_class(graph, AIRFILTER_ITEM),
                       spawn_transform, byte(2), NULL)
    create = graph.store_obj("CallFunc_FinishSpawningActor_ReturnValue", spawn, 3)
    finish = graph.store_obj("CallFunc_FinishSpawningActor_ReturnValue",
                             graph.call("FinishSpawningActor", filter_actor, spawn_transform), 3)
    attach = graph.on(filter_actor, "AttachItem", engine, NULL, graph.literal_name("socAirfilter"))
    valid_engine = graph.call("IsValid", engine)
    valid_filter = graph.call("IsValid", filter_actor)
    done = graph.end + graph.program.vm + 15 + valid_engine.vm + create.vm + 2*valid_filter.vm + finish.vm + attach.vm
    graph.program += branch_false(done, valid_engine) + create + branch_false(done, valid_filter)
    graph.program += finish + branch_false(done, valid_filter) + attach


def apply_factory_coat(graph):
    package = graph.package
    paint = op(0x01, field(package, "COMP_Painting", graph.class_ref))
    color = linear_color(package, PRIMER_COLOR)
    return graph.on(paint, "Init") + graph.on(paint, "LoadColor", color, scalar(0))


def attach_factory_wheels(graph):
    """Save each tire on its rim and each rim on the matching vehicle socket."""
    package = graph.package
    package.append_names(["socTire", "AttachItem"])
    local = "CallFunc_FinishSpawningActor_ReturnValue"
    wheel_mounts = (
        ("WheelRR", 94802, 0x8f58, 11, 94997, 0x8fd2, 12),
        ("WheelRL", 95636, 0x91ee, 9, 95831, 0x9268, 10),
        ("WheelFR", 96470, 0x9484, 7, 96665, 0x94fe, 8),
        ("WheelFL", 97304, 0x971a, 6, 97499, 0x9794, 4),
    )
    def redirect(offset, resume, original, padding, attach):
        # Other mods may have added graph locals or installed the same redirects.
        offset += graph.script - 45083
        current = package.exports[offset:offset+len(original.disk)]
        if current != original.disk:
            target = unpack("I", current, 1)[0] if current[:1] == b"\x06" else -1
            tail = padding.disk + bytes([0x0b])*9
            limit = graph.script + unpack("I", package.exports, graph.script-4)[0]
            if (0 <= target < graph.end and current[5:] == tail and
                    (attach + jump(resume)).disk in package.exports[graph.script:limit]):
                return
            raise ValueError(f"Unrecognized wheel attachment code at {offset}. Check installed patches.")
        entry = graph.end+graph.program.vm
        pad = jump(entry) + padding + raw(bytes([0x0b])*9)
        if (len(pad.disk), pad.vm) != (len(original.disk), original.vm):
            raise ValueError(f"Could not preserve factory callback layout at {offset}")
        package.exports[offset:offset+len(pad.disk)] = pad.disk
        graph.program += attach + jump(resume)

    # AttachItem records both the wheel and the tire socket in saved games.
    tire_slot = graph.literal_name("socTire")
    for socket, tire_at, tire_end, tire_number, wheel_at, wheel_end, wheel_number in wheel_mounts:
        tire = graph.local(local, tire_number)
        wheel = graph.local(local, wheel_number)
        wheel_slot = graph.literal_name(socket)
        redirect(tire_at, tire_end, context(package, tire, graph.virtual("SetToWheelBody", wheel)),
                 tire+wheel+tire_slot, context(package, tire, graph.virtual("AttachItem", wheel, NULL, tire_slot)))
        redirect(wheel_at, wheel_end, context(package, wheel, graph.virtual("SetToCar")),
                 wheel+wheel_slot, context(package, wheel, graph.virtual("AttachItem", SELF, NULL, wheel_slot)))


def patch_factory(package, rear_lamps, sierra99_lamps=None):
    graph = Graph(package, "Vehicle_DemoBase", 45083)
    graph.imports([("Class", CORE, name, ENGINE)
                   for name in ("LightComponentBase", "LightComponent", "LocalLightComponent")], [
        *SOFT_CLASS_FUNCTIONS, ("FMax", "KismetMathLibrary"), ("FinishAddComponent", "Actor"),
        ("SetMobility", "SceneComponent"), ("SetCastShadows", "LightComponentBase"),
        ("SetLightColor", "LightComponent"), ("SetIntensity", "LightComponent"),
        ("SetAttenuationRadius", "LocalLightComponent"), ("SetOuterConeAngle", "SpotLightComponent"),
        ("SetInnerConeAngle", "SpotLightComponent"),
        ("ActorHasTag", "Actor"), ("SelectVector", "KismetMathLibrary"),
    ])
    package.append_names(["socTire", "socAirfilter", "ChangeParameterCurrent", "LoadColor", "Init"])
    package.append_names([REAR_LIGHT_COMPONENT, REAR_LIGHT_COMPONENTS, SIERRA99_TAG,
                          *(tag for mounts in rear_lamps.values() for tag, _ in mounts)])
    attach_factory_wheels(graph)

    forward_body_lights(graph, rear_lamps, sierra99_lamps or rear_lamps)
    execute = graph.end+graph.program.vm
    graph.program += op(0x4c, raw(pack("I", execute+10))) + jump(0x8b64)
    graph.program += apply_factory_coat(graph)
    fill_factory_parts(graph)
    graph.program += op(0x4d)
    graph.finish([(REAR_LIGHT_COMPONENT, "ActorComponent", "CallFunc_AddComponentByClass_ReturnValue")],
                 component_array=REAR_LIGHT_COMPONENTS)
    return execute


def patch_primer(package):
    # The can stores and consumes Amount. Its stock use event checks Fill
    # instead, so it can exit before asking the target to apply the primer.
    name = "ExecuteUbergraph_ITEM_Primer"
    _, _, offset = package.export_entry(name)
    payload = bytearray(export_bytes(package, name))
    script = 538 - offset
    operand = 629 - offset
    stock = b"\x1fFill\0"
    replacement = b"\x1fAmount\0"
    growth = len(replacement) - len(stock)
    at = payload.index(stock, operand, 713 - offset)
    if payload[operand:at] != b"\x45" + package.fname("GetParameterCurrent"):
        raise ValueError("Unexpected primer quantity check")
    # Retarget the original branches that land after the expanded FString.
    for location, token, target in ((579, 0x06, 375), (584, 0x06, 375), (713, 0x07, 150),
                                    (735, 0x06, 375), (848, 0x07, 375)):
        branch = location - offset
        if payload[branch:branch+5] != pack("BI", token, target):
            raise ValueError("Unexpected primer control flow")
        struct.pack_into("<I", payload, branch+1, target+growth)
    sizes = unpack("ii", payload, script-8)
    struct.pack_into("<ii", payload, script-8, *(size+growth for size in sizes))
    payload[at:at+len(stock)] = replacement
    replace_export(package, name, payload)


def patch_painting(package):
    graph = Graph(package, "COMP_Painting", 1518)
    graph.imports([
        ("Class", CORE, "KismetArrayLibrary", ENGINE),
        ("KismetArrayLibrary", ENGINE, "Default__KismetArrayLibrary", ENGINE),
    ], [("GetComponentsByTag", "Actor"), ("Array_Get", "KismetArrayLibrary"),
        ("Array_Length", "KismetArrayLibrary"), ("Less_IntInt", "KismetMathLibrary")])
    array_name, body_name = "SIERRAPaintComponents", "SIERRAPaintMesh"
    package.append_names([array_name, body_name, BODY_LIGHTS_TAG])
    assign_at, end = 3446, 3519
    stock = copied(package, assign_at, end, 0x559-0x530)
    if stock.disk[:1] != b"\x5f" or package.fname("VehicleMesh") not in stock.disk:
        raise ValueError("Unexpected stock paint initialization")

    owner = graph.local("K2Node_DynamicCast_AsVehicle_Demo_Base", 2)
    painted_mesh = op(0x01, field(package, "PaintedMesh", graph.class_ref))
    mesh_class = op(0x20, raw(pack("i", package.ref("StaticMeshComponent")), 8))
    array_field = field(package, array_name, graph.graph_ref)
    array = graph.local(array_name)
    library = op(0x20, raw(pack("i", package.ref("Default__KismetArrayLibrary")), 8))

    search = graph.on(owner, "GetComponentsByTag", mesh_class, graph.literal_name(BODY_LIGHTS_TAG), result=array_field)
    search = op(0x0f, array_field, array, search)
    present = graph.call("Less_IntInt", integer(0), graph.on(library, "Array_Length", array))
    load = graph.on(library, "Array_Get", array, integer(0), graph.local(body_name))
    load += op(0x5f, painted_mesh, graph.local(body_name))
    color = op(0x01, field(package, "MyColor", graph.class_ref))
    metallic = op(0x01, field(package, "MyMetallic", graph.class_ref))
    load += graph.virtual("LoadColor", color, metallic)
    fallback = graph.end + search.vm + 5 + present.vm + load.vm + 5
    graph.program = search + branch_false(fallback, present) + load + jump(0x559)
    graph.program += stock + jump(0x559)

    # Keep the disk and VM positions of the existing event entries intact.
    filler = graph.local(body_name)
    redirect = jump(graph.end) + filler + filler + filler + filler
    if (len(redirect.disk), redirect.vm) != (len(stock.disk), stock.vm):
        raise ValueError("Could not preserve paint initialization layout")
    package.exports[assign_at:end] = redirect.disk
    graph.finish([(body_name, "ActorComponent", "CallFunc_GetOwner_ReturnValue")], component_array=array_name)


def patch_wheel_hub(package, target_path):
    graph = Graph(package, "_ITEM_WheelBody_Parent", 5575)
    target_mesh = target_path.rsplit("/", 1)[-1]
    graph.imports([("Package", CORE, target_path, None), ("StaticMesh", ENGINE, target_mesh, target_path)],
          [("ActorHasTag", "Actor"), ("SetStaticMesh", "StaticMeshComponent"),
         ("SetHiddenInGame", "SceneComponent"), ("SetRelativeScale3D", "SceneComponent"),
         ("K2_SetRelativeLocation", "SceneComponent"),
         ("SetCollisionObjectType", "PrimitiveComponent"),
         ("SetCollisionResponseToChannel", "PrimitiveComponent"),
         ("EqualEqual_ObjectObject", "KismetMathLibrary"),
         ("EqualEqual_NameName", "KismetMathLibrary"), ("BooleanOR", "KismetMathLibrary"),
         ("SelectVector", "KismetMathLibrary")])
    package.append_names([BODY_LIGHTS_TAG, "StaticMesh"])
    stock, fitted = (op(0x20, raw(pack("i", package.ref(mesh)), 8))
                     for mesh in ("SM_Item_WheelTire_1_new", target_mesh))
    parent = package.ref("_ITEM_AttachedComp_parent_C")
    mesh = op(0x01, field(package, "meshAdditionalCollision", graph.class_ref))
    car = op(0x01, field(package, "AttachedInCar", parent))
    is_sierra = graph.on(car, "ActorHasTag", graph.literal_name(BODY_LIGHTS_TAG))
    # This helper is a child of the rim mesh. Both stock rim axes pass
    # through its local origin, which stays centered as the suspension moves.
    hit = graph.local("CallFunc_K2_SetActorRelativeLocation_SweepHitResult")
    center = graph.on(mesh, "K2_SetRelativeLocation", vector(0, 0, 0), boolean(False), hit, boolean(True))
    fit = graph.on(mesh, "SetStaticMesh", fitted)
    mount_socket = op(0x01, field(package, "NowAttachedToSocket", package.ref("__ITEM_Parent_C")))
    rear = graph.call("BooleanOR", *(
        graph.call("EqualEqual_NameName", mount_socket, graph.literal_name(socket))
        for socket in ("WheelRL", "WheelRR")
    ))
    rear_scale = 68 / 59
    scale = graph.call("SelectVector", vector(rear_scale, 1, rear_scale), vector(1, 1, 1), rear)
    fit += center + graph.on(mesh, "SetRelativeScale3D", scale)
    fit += graph.on(mesh, "SetHiddenInGame", boolean(True), boolean(False))
    fit += graph.on(mesh, "SetCollisionObjectType", byte(1))
    # The controller tries the game's Interaction channel and Visibility.
    fit += graph.on(mesh, "SetCollisionResponseToChannel", byte(14), byte(2))
    fit += graph.on(mesh, "SetCollisionResponseToChannel", byte(3), byte(2))
    fit += graph.on(mesh, "SetCollisionEnabled", byte(1))
    restore = graph.on(mesh, "SetStaticMesh", stock)
    restore += graph.on(mesh, "SetRelativeScale3D", vector(1, 1, 1))
    restore += graph.on(mesh, "SetHiddenInGame", boolean(False), boolean(False))
    restore += graph.on(mesh, "SetCollisionObjectType", byte(5))
    restore += graph.on(mesh, "SetCollisionResponseToChannel", byte(14), byte(0))
    restore += graph.on(mesh, "SetCollisionResponseToChannel", byte(3), byte(0))

    mount = copied(package, 6301, 6340, 0x21d-0x1f6)
    redirect = jump(graph.end) + raw(b"\x0b" * (len(mount.disk)-5))
    if mount.vm != len(redirect.disk):
        raise ValueError("Unexpected wheel mount layout")
    package.exports[6301:6340] = redirect.disk
    graph.program = mount + branch_false(0x21d, is_sierra) + fit + jump(0x21d)

    # Tire changes refresh the auxiliary collision component on mounted rims.
    if package.exports[6020:6025] != jump(0xf).disk:
        raise ValueError("Unexpected wheel collision refresh")
    package.exports[6020:6025] = jump(graph.end+graph.program.vm).disk
    graph.program += branch_false(0xf, is_sierra) + fit + op(0x4d)

    # Restore the stock helper when the wheel is removed.
    if package.exports[9816:9821] != jump(0xb15).disk:
        raise ValueError("Unexpected wheel detach layout")
    package.exports[9816:9821] = jump(graph.end+graph.program.vm).disk
    current = peek(package, mesh, field(package, "StaticMesh", package.ref("StaticMeshComponent")))
    has_fitted_mesh = graph.call("EqualEqual_ObjectObject", current, fitted)
    graph.program += branch_false(0xb15, has_fitted_mesh) + restore
    graph.program += graph.virtual("SetAdditionalCollision") + jump(0xb15)
    graph.finish()


def load_class(graph, path):
    # Resolve the class after loading the map to avoid item/hero preload cycles.
    name = path.rsplit("/", 1)[-1]
    object_path = op(0x1f, raw(f"{path}.{name}_C".encode("ascii") + b"\0"))
    soft_path = graph.call("MakeSoftClassPath", object_path)
    soft_class = graph.call("Conv_SoftClassPathToSoftClassRef", soft_path)
    return graph.call("LoadClassAsset_Blocking", soft_class)


def patch_return_home(package):
    graph = Graph(package, "CONT_Level", 15672)
    graph.imports([], [*SOFT_CLASS_FUNCTIONS, ("EqualEqual_ObjectObject", "KismetMathLibrary"), ("K2_GetActorRotation", "Actor")])
    package.append_names(["SetEngineRunning", "TeleportVehicle"])
    stock = copied(package, 37374, 37404, 0x3f74-0x3f56)
    if len(stock.disk) != stock.vm or package.exports[37374] != 0x5f:
        raise ValueError("Unexpected Return Home player-start lookup")
    hero = graph.local("CallFunc_GetHero_AsHero")
    last = peek(package, hero, field(package, "LastCar", package.ref("BP_Hero_C")))
    truck = graph.local("CallFunc_Array_Get_Item", 20)
    has_truck = graph.call("IsValid", truck)
    was_driven = graph.call("EqualEqual_ObjectObject", truck, last)
    position, facing = (graph.local(f"CallFunc_BreakTransform_{name}") for name in ("Location", "Rotation"))
    start_class = op(0x20, raw(pack("i", package.ref("BP_GarageCarStart_C")), 8))
    marker = graph.local("CallFunc_GetActorOfClass_ReturnValue", 5)
    get_marker = graph.store_obj("CallFunc_GetActorOfClass_ReturnValue",
                                graph.call("GetActorOfClass", SELF, start_class), 5)
    valid_marker = graph.call("IsValid", marker)
    use_garage = set_hero_local(position, graph.on(marker, "K2_GetActorLocation"))
    use_garage += set_hero_local(facing, graph.on(marker, "K2_GetActorRotation"))

    # Preserve the existing discovery and cargo behavior for each class.
    founded = field(package, "Founded", package.ref("Vehicle_DemoBase_C"))
    register = op(0x14, peek(package, truck, founded), boolean(True))
    register += copied(package, 44206, 44252, 0x5434-0x5406)
    register += graph.store_obj("Temp_class_Variable", graph.call("GetObjectClass", truck))
    register += copied(package, 44275, 44413, 0x54a1-0x5447)
    prepare = register + graph.on(truck, "TeleportVehicle", position, facing)
    prepare += graph.on(truck, "SetEngineRunning", boolean(False)) + graph.on(truck, "UnlockTrunkItems")

    for path, bay in ((VEHICLE_PATH, HOME_BAY), (SIERRA99_PATH, SIERRA99_BAY)):
        graph.program += op(0x5f, truck, graph.call("GetActorOfClass", SELF, load_class(graph, path)))
        outdoor = set_hero_local(position, vector(*bay))
        outdoor += set_hero_local(facing, op(0x22, raw(pack("fff", *HOME_ROTATION))))
        prepare_at = (graph.end + graph.program.vm + 5 + has_truck.vm + outdoor.vm
                      + 10 + was_driven.vm + get_marker.vm + valid_marker.vm + use_garage.vm)
        graph.program += branch_false(prepare_at + prepare.vm, has_truck) + outdoor
        graph.program += branch_false(prepare_at, was_driven) + get_marker
        graph.program += branch_false(prepare_at, valid_marker) + use_garage + prepare
    graph.program += stock + jump(0x3f74)
    package.exports[37374:37404] = (jump(graph.end) + raw(b"\x0b" * (stock.vm-5))).disk
    graph.finish()


def patch_windshield_item(package, meshes):
    graph = Graph(package, "_ITEM_Windshield_parent", 2436)
    glass_imports = []
    for _, path in meshes:
        glass_imports.extend((("Package", CORE, path, None),
                              ("StaticMesh", ENGINE, path.rsplit("/", 1)[-1], path)))
    graph.imports(glass_imports,
                  [*SOFT_CLASS_FUNCTIONS, ("Map_Add", "BlueprintMapLibrary"), ("IsValid", "KismetSystemLibrary")])
    class_name = "CallFunc_GetObjectClass_ReturnValue"
    sierra_class = graph.local(class_name)
    actor_meshes = op(0x01, field(package, "MeshInCar", graph.class_ref))
    map_library = op(0x20, raw(pack("i", package.ref("Default__BlueprintMapLibrary")), 8))
    stock_return = 0x8ea
    # Both the stock preview and the installed item consult the same mesh map.
    # Populate the SIERRA entry when the windshield enters the world.
    if package.exports[2552:2557] != pack("BI", 0x06, stock_return):
        raise ValueError("Unexpected stock windshield initialization")
    struct.pack_into("<I", package.exports, 2553, graph.end)
    for vehicle, path in meshes:
        graph.program += graph.store_obj(class_name, load_class(graph, vehicle))
        glass = op(0x20, raw(pack("i", package.ref(path.rsplit("/", 1)[-1])), 8))
        update = graph.on(map_library, "Map_Add", actor_meshes, sierra_class, glass)
        valid = graph.call("IsValid", sierra_class)
        next_mesh = graph.end + graph.program.vm + 5 + valid.vm + update.vm
        graph.program += branch_false(next_mesh, valid) + update
    graph.program += jump(stock_return)
    graph.finish()


def set_hero_local(local, value):
    return op(0x0f, raw(local.disk[1:], local.vm-1), local, value)


def upright_yaw(graph, rotation):
    roll, pitch, yaw = (graph.local(f"CallFunc_BreakRotator_{axis}") for axis in ("Roll", "Pitch", "Yaw"))
    setup = graph.call("BreakRotator", rotation, roll, pitch, yaw)
    return setup, graph.call("MakeRotator", scalar(0), scalar(0), yaw)


def trace_spawn_ground(graph, center, facing, ignore, on_miss, *, check_height=False):
    package = graph.package
    bounds = (
        "bBlockingHit", "bInitialOverlap", "Time", "Distance", "Location", "ImpactPoint",
        "Normal", "ImpactNormal", "PhysMat", "HitActor", "HitComponent", "HitBoneName",
        "HitItem", "ElementIndex", "FaceIndex", "TraceStart", "TraceEnd",
    )
    hit = graph.local("CallFunc_SphereTraceSingleByProfile_OutHit")
    details = {name: graph.local(f"CallFunc_BreakHitResult_{name}") for name in bounds}
    x, y, z = (graph.local(f"CallFunc_BreakVector_{axis}") for axis in "XYZ")
    center_z = graph.local("CallFunc_BreakVector_Z", 2)
    highest_z = graph.local("CallFunc_FClamp_ReturnValue")
    forward = graph.call("GetForwardVector", facing)
    right = graph.call("GetRightVector", facing)
    add = lambda a, b: graph.call("Add_VectorVector", a, b)
    mul = lambda a, b: graph.call("Multiply_VectorFloat", a, scalar(b))
    red = linear_color(package, (1, 0, 0, 1))
    green = linear_color(package, (0, 1, 0, 1))
    code = raw(b"")
    if check_height:
        # Until the first hit, center_z holds the player's elevation.
        code += graph.call("BreakVector", center, x, y, center_z)
    for dx, dy in GROUND_PROBE_OFFSETS:
        anchor = add(add(center, mul(forward, dx)), mul(right, dy)) if dx or dy else center
        start, end = add(anchor, vector(0, 0, 650)), add(anchor, vector(0, 0, -1350))
        trace = graph.call("LineTraceSingleByProfile", SELF, start, end, graph.literal_name("Pawn"),
                           boolean(False), ignore, byte(0), hit, boolean(True), red, green, scalar(0))
        code += branch_false(on_miss, trace)
        code += graph.call("BreakHitResult", hit, *details.values())
        code += graph.call("BreakVector", details["ImpactPoint"], x, y, z)
        if check_height:
            # Reject overhead structures and steep drops. A corner on a roof
            # must never lift the whole car above a garage floor.
            delta = graph.call("Abs", graph.call("Subtract_FloatFloat", z, center_z))
            limit = 80 if dx or dy else 220  # cm from center or player
            code += branch_false(on_miss, graph.call("LessEqual_FloatFloat", delta, scalar(limit)))
        if not (dx or dy):
            code += set_hero_local(center_z, z)
            code += set_hero_local(highest_z, z)
        else:
            code += set_hero_local(highest_z, graph.call("FMax", highest_z, z))
    ground_xy = graph.call("Multiply_VectorVector", center, vector(1, 1, 0))
    spawn_z = graph.call("Add_FloatFloat", highest_z, scalar(SPAWN_CLEARANCE))
    return code, add(ground_xy, graph.call("MakeVector", scalar(0), scalar(0), spawn_z)), center_z


FREECAM_KEYS = ("F3", "W", "A", "S", "D", "PageUp", "PageDown", "RightShift")
FREECAM_CAMERA = "SIERRAFreecamCamera"
FREECAM_VIEW = "SIERRAFreecamPreviousView"
FREECAM_CONTROLLER = "SIERRAFreecamController"


def input_key(graph, name):
    return op(0x2f, raw(pack("i", graph.package.ref("Key")), 8), raw(pack("i", 32)),
              graph.literal_name(name), op(0x30))


def freecam_active(graph):
    return graph.call("IsValid", graph.local(FREECAM_CAMERA))


def append_freecam(graph, owned, transform_name):
    package = graph.package
    camera, previous, controller = (graph.local(name) for name in (
        FREECAM_CAMERA, FREECAM_VIEW, FREECAM_CONTROLLER))
    active = freecam_active(graph)
    get_controller = graph.store_obj(FREECAM_CONTROLLER, graph.call("GetPlayerController", SELF, integer(0)))
    valid_controller = graph.call("IsValid", controller)

    def set_view(actor):
        return graph.on(controller, "SetViewTargetWithBlend", actor, scalar(0), byte(0), scalar(0), boolean(False))

    def lock_controls(locked):
        return (graph.on(controller, "SetIgnoreMoveInput", boolean(locked))
                + graph.on(controller, "SetIgnoreLookInput", boolean(locked)))

    # Keep the player pawn and control rotation in place. The free camera is
    # a separate view target that can pass through the vehicle for screenshots.
    toggle_entry = graph.end + graph.program.vm
    graph.program += get_controller + branch_false(graph.end, valid_controller)
    close = set_view(previous) + lock_controls(False) + graph.on(camera, "K2_DestroyActor")
    close += graph.store_obj(FREECAM_CAMERA, NULL) + graph.store_obj(FREECAM_VIEW, NULL) + op(0x4d)
    open_entry = graph.end + graph.program.vm + 5 + active.vm + close.vm
    graph.program += branch_false(open_entry, active) + close
    in_car = peek(package, SELF, field(package, "ImInCar", graph.class_ref))
    graph.program += branch_false(graph.end, owned)
    driving = graph.call("IsValid", in_car)
    on_foot = graph.end + graph.program.vm + 5 + driving.vm + 1
    graph.program += branch_false(on_foot, driving) + op(0x4d)
    graph.program += graph.store_obj(FREECAM_VIEW, graph.on(controller, "GetViewTarget"))
    graph.program += branch_false(graph.end, graph.call("IsValid", previous))
    manager = peek(package, controller, field(package, "PlayerCameraManager", package.ref("PlayerController")))
    transform = graph.local(transform_name)
    placement = graph.call("MakeTransform", graph.on(manager, "GetCameraLocation"),
                           graph.on(manager, "GetCameraRotation"), vector(1, 1, 1))
    camera_class = op(0x20, raw(pack("i", package.ref("CameraActor")), 8))
    spawn = graph.call("BeginDeferredActorSpawnFromClass", SELF, camera_class, transform, byte(1), NULL)
    graph.program += set_hero_local(transform, placement) + graph.store_obj(FREECAM_CAMERA, spawn)
    graph.program += branch_false(graph.end, active)
    graph.program += graph.store_obj(FREECAM_CAMERA, graph.call("FinishSpawningActor", camera, transform))
    graph.program += branch_false(graph.end, active) + lock_controls(True) + set_view(camera) + op(0x4d)

    stock_tick = 0x522a
    tick_entry = graph.end + graph.program.vm
    graph.program += branch_false(stock_tick, active) + get_controller + branch_false(stock_tick, valid_controller)
    mouse_x = graph.local("CallFunc_GetInputAxisKeyValue_ReturnValue")
    mouse_y = graph.local("CallFunc_GetInputAxisKeyValue_ReturnValue", 2)
    roll, pitch, yaw = (graph.local(f"CallFunc_BreakRotator_{axis}") for axis in ("Roll", "Pitch", "Yaw"))
    rotation = graph.on(camera, "K2_GetActorRotation")
    graph.program += graph.on(controller, "GetInputMouseDelta", mouse_x, mouse_y)
    graph.program += graph.call("BreakRotator", rotation, roll, pitch, yaw)
    add_float = lambda a, b: graph.call("Add_FloatFloat", a, b)
    mul_float = lambda a, b: graph.call("Multiply_FloatFloat", a, b)
    angle = graph.call("FClamp", add_float(pitch, mul_float(mouse_y, scalar(0.16))), scalar(-89), scalar(89))
    angle_yaw = add_float(yaw, mul_float(mouse_x, scalar(0.16)))
    graph.program += graph.on(camera, "K2_SetActorRotation",
                              graph.call("MakeRotator", scalar(0), angle, angle_yaw), boolean(False))

    def down(key):
        return graph.on(controller, "IsInputKeyDown", input_key(graph, key))

    def axis(positive, negative):
        unit = lambda key: graph.call("SelectFloat", scalar(1), scalar(0), down(key))
        return graph.call("Subtract_FloatFloat", unit(positive), unit(negative))

    def scale(direction, amount):
        return graph.call("Multiply_VectorFloat", direction, amount)

    forward = scale(graph.on(camera, "GetActorForwardVector"), axis("W", "S"))
    right = scale(graph.on(camera, "GetActorRightVector"), axis("D", "A"))
    up = graph.call("MakeVector", scalar(0), scalar(0), axis("PageUp", "PageDown"))
    travel = graph.call("Add_VectorVector", graph.call("Add_VectorVector", forward, right), up)
    speed = graph.call("SelectFloat", scalar(1400), scalar(320), down("RightShift"))
    step = mul_float(speed, graph.local("K2Node_Event_DeltaSeconds"))
    hit = graph.local("CallFunc_SphereTraceSingleByProfile_OutHit")
    graph.program += graph.on(camera, "K2_AddActorWorldOffset", scale(travel, step), boolean(False), hit, boolean(True))
    graph.program += jump(stock_tick)
    return toggle_entry, tick_entry


def bind_freecam(package, f3_entry, tick_entry):
    # Copy the unmodified J binding, including its modifier flags.
    # The shared wrapper forwards the actual key to the dispatcher.
    name = "InputKeyDelegateBinding"
    data = export_bytes(package, name)
    entry_at, end = 908, 1319
    if (len(data) != 1331 or unpack("i", data, 16)[0] != 1286
            or unpack("i", data, 33)[0] != 3 or unpack("i", data, 53)[0] != end-86
            or data[1031:1039] != package.fname("J")
            or data[1225:1233] != package.fname("InpActEvt_J_K2Node_InputKeyEvent")[:4] + pack("i", 2)):
        raise ValueError("Unexpected Hero input binding layout")
    entries = bytearray()
    at = 1031 - entry_at
    for key in ("F3", "F6"):
        entry = data[entry_at:end]
        entry[at:at+8] = package.fname(key)
        entries.extend(entry)
    struct.pack_into("<i", data, 16, 1286+len(entries))
    struct.pack_into("<i", data, 33, 5)
    struct.pack_into("<i", data, 53, end-86+len(entries))
    data[end:end] = entries
    replace_export(package, name, data)

    for name, offset, original, target in (
        ("InpActEvt_J_K2Node_InputKeyEvent", 123, 0x1575, f3_entry),
        ("ReceiveTick", 119, 0x522a, tick_entry),
    ):
        _, _, start = package.export_entry(name)
        if package.exports[start+offset-1:start+offset+4] != b"\x1d" + pack("i", original):
            raise ValueError(f"Unexpected Hero event wrapper for {name}")
        struct.pack_into("<i", package.exports, start+offset, target)


def patch_hotkey(package, factory_entry, passenger_paths):
    hero = Graph(package, "BP_Hero", 25173)
    class_imports = []
    vehicle_paths = (VEHICLE_PATH, SIERRA99_PATH)
    for path in (*vehicle_paths, *passenger_paths):
        name = path.rsplit("/", 1)[-1] + "_C"
        class_imports.extend((("Package", CORE, path, None), ("BlueprintGeneratedClass", ENGINE, name, path)))
    hero.imports([
        *class_imports,
        ("Class", CORE, "CameraActor", ENGINE),
        ("Class", CORE, "KismetInputLibrary", ENGINE),
    ], [
        ("GetActorOfClass", "GameplayStatics"),
        ("GetPlayerPawn", "GameplayStatics"), ("GetActorForwardVector", "Actor"),
        ("GetActorRightVector", "Actor"), ("GetAttachedActors", "Actor"),
        ("Array_Add", "KismetArrayLibrary"),
        ("GetDistanceTo", "Actor"), ("LessEqual_FloatFloat", "KismetMathLibrary"),
        ("BooleanOR", "KismetMathLibrary"),
        ("Subtract_VectorVector", "KismetMathLibrary"),
        ("VSize2D", "KismetMathLibrary"), ("Multiply_VectorVector", "KismetMathLibrary"),
        ("FMax", "KismetMathLibrary"), ("Less_FloatFloat", "KismetMathLibrary"),
        ("LineTraceSingleByProfile", "KismetSystemLibrary"),
        ("BeginDeferredActorSpawnFromClass", "GameplayStatics"), ("FinishSpawningActor", "GameplayStatics"),
        ("EqualEqual_KeyKey", "KismetInputLibrary"),
        ("GetInputMouseDelta", "PlayerController"),
        ("IsInputKeyDown", "PlayerController"), ("GetCameraLocation", "PlayerCameraManager"),
        ("GetCameraRotation", "PlayerCameraManager"), ("K2_AddActorWorldOffset", "Actor"),
        ("SelectFloat", "KismetMathLibrary"),
        *SOFT_CLASS_FUNCTIONS,
    ])
    truck_name = "SIERRAActor"
    door_name = "SIERRAPassengerDoor"
    accessory_name = "SIERRAAccessory"
    transform_name = "SIERRATransform"
    base_events = "ExecuteUbergraph_Vehicle_DemoBase"
    package.append_names([truck_name, transform_name, door_name, accessory_name, "F4", "F5", "F6", "SetPhysics", base_events,
                          "SpawnPropetries", "EnterToCar", "FindAttachedCarComponent",
                          "DoInteract", "socDoorRight", "AttachItem", "socWindshield",
                          "TeleportVehicle", "UnlockTrunkItems", "GetViewTarget", *FREECAM_KEYS,
                          FREECAM_CAMERA, FREECAM_VIEW, FREECAM_CONTROLLER])
    truck, transform = (hero.local(name) for name in (truck_name, transform_name))
    owned = hero.call("EqualEqual_ObjectObject", SELF, hero.call("GetPlayerPawn", SELF, integer(0)))
    def class_object(path):
        name = path.rsplit("/", 1)[-1] + "_C"
        return op(0x20, raw(pack("i", package.ref(name)), 8))

    classes = tuple(class_object(path) for path in vehicle_paths)
    lookups = tuple(hero.store_obj(truck_name, hero.call("GetActorOfClass", SELF, cls)) for cls in classes)
    hero_location = hero.on(SELF, "K2_GetActorLocation")
    anchor = hero.local("CallFunc_K2_GetActorLocation_ReturnValue")
    ignored = hero.local("Temp_object_Variable", 3)
    library = op(0x20, raw(pack("i", package.ref("Default__KismetArrayLibrary")), 8))

    def assign_transform(value):
        return set_hero_local(transform, value)

    def deferred_item(path):
        return hero.call("BeginDeferredActorSpawnFromClass", SELF, load_class(hero, path),
                         transform, byte(2), NULL)

    return_pc = hero.end
    hero.program = op(0x4d)

    def append_spawn(class_expr, lookup, bay, approach):
        spawn = hero.call("BeginDeferredActorSpawnFromClass", SELF, class_expr, transform, byte(3), NULL)
        finish = hero.call("FinishSpawningActor", truck, transform)

        complete = hero.store_obj(truck_name, finish)
        valid_truck = hero.call("IsValid", truck)
        entry = hero.end + hero.program.vm
        hero.program += branch_false(return_pc, owned) + lookup
        existing_at = hero.end + hero.program.vm + 5 + valid_truck.vm

        # The spawn key can also lift a nearby truck left below the terrain by an older build.
        truck_pos = hero.on(truck, "K2_GetActorLocation", result=field(package, "CallFunc_K2_GetActorLocation_ReturnValue",
                                                                     hero.graph_ref))
        distance = hero.call("VSize2D", hero.call("Subtract_VectorVector", hero_location, anchor))
        nearby = hero.call("LessEqual_FloatFloat", distance, scalar(650))
        keep_yaw, truck_facing = upright_yaw(hero, hero.on(truck, "K2_GetActorRotation"))
        existing = set_hero_local(anchor, truck_pos) + branch_false(return_pc, nearby) + keep_yaw
        existing += hero.on(truck, "GetAttachedActors", ignored, boolean(True))
        existing += hero.on(library, "Array_Add", ignored, truck)
        # A missing probe on an existing truck should still allow normal entry.
        enter = hero.on(truck, "SpawnPropetries") + hero.on(truck, "EnterToCar") + op(0x4d)
        enter_at = existing_at + existing.vm + 5
        existing += jump(enter_at + enter.vm) + enter
        x, y, z = (hero.local(f"CallFunc_BreakVector_{axis}") for axis in "XYZ")
        probe_anchor = hero.local("CallFunc_Add_VectorVector_ReturnValue")
        truck_xy = hero.call("Multiply_VectorVector", anchor, vector(1, 1, 0))
        # Start at the standing player's height even if the truck has fallen far below the map.
        existing += hero.call("BreakVector", hero_location, x, y, z)
        world_z = hero.call("MakeVector", scalar(0), scalar(0), z)
        existing += set_hero_local(probe_anchor, hero.call("Add_VectorVector", truck_xy, world_z))
        probe, lifted, center_z = trace_spawn_ground(hero, probe_anchor, truck_facing, ignored, enter_at)
        existing += probe + hero.call("BreakVector", anchor, x, y, z)
        buried = hero.call("Less_FloatFloat", z, hero.call("Subtract_FloatFloat", center_z, scalar(30)))
        existing += branch_false(enter_at, buried)
        existing += hero.on(truck, "TeleportVehicle", lifted, truck_facing)
        existing += hero.on(truck, "SetPhysics", boolean(True)) + hero.on(truck, "UnlockTrunkItems") + op(0x4d)
        hero.program += branch_false(existing_at + existing.vm, valid_truck) + existing

        keep_yaw, facing = upright_yaw(hero, hero.on(SELF, "K2_GetActorRotation"))
        forward = hero.call("GetForwardVector", facing)
        direction = hero.call("Multiply_VectorFloat", forward, scalar(850))
        candidate = hero.call("Add_VectorVector", hero_location, direction)
        hero.program += keep_yaw + set_hero_local(anchor, candidate)
        def near_marker(marker):
            offset = hero.call("Subtract_VectorVector", hero_location, vector(*marker))
            distance = hero.call("VSize2D", offset)
            return hero.call("LessEqual_FloatFloat", distance, scalar(HOME_SPAWN_RADIUS))

        near_home = hero.call("BooleanOR", near_marker(bay), near_marker(approach))
        yaw = hero.local("CallFunc_BreakRotator_Yaw")
        select_bay = set_hero_local(anchor, vector(*bay)) + set_hero_local(yaw, scalar(HOME_ROTATION[1]))
        after_bay = hero.end + hero.program.vm + 5 + near_home.vm + select_bay.vm
        hero.program += branch_false(after_bay, near_home) + select_bay
        hero.program += op(0x31, ignored, op(0x32))
        probe, position, _ = trace_spawn_ground(hero, anchor, facing, ignored, return_pc)
        hero.program += probe + assign_transform(hero.call("MakeTransform", position, facing, vector(1, 1, 1)))
        hero.program += hero.store_obj(truck_name, spawn) + branch_false(return_pc, valid_truck)
        hero.program += complete + branch_false(return_pc, valid_truck)

        accessory = hero.local(accessory_name)
        valid_accessory = hero.call("IsValid", accessory)
        mesh = peek(package, accessory, field(package, "StaticMesh", package.ref("__ITEM_Parent_C")))
        finish_item = hero.store_obj(accessory_name, hero.call("FinishSpawningActor", accessory, transform))
        finish_accessory = finish_item + hero.on(mesh, "SetSimulatePhysics", boolean(True))

        # Factory equipment on a new SIERRA. Existing windshields follow the
        # stock load and detach rules and can be replaced with a generic item.
        hero.program += hero.on(truck, "SetPhysics", boolean(False))
        hero.program += hero.on(truck, base_events, integer(factory_entry)) + hero.on(truck, "SpawnPropetries")
        create_glass = hero.store_obj(accessory_name, deferred_item(WINDSHIELD_ITEM))
        attach_glass = finish_item + hero.on(accessory, "AttachItem", truck, NULL, hero.literal_name("socWindshield"))
        next_item = hero.end + hero.program.vm + create_glass.vm + 5 + valid_accessory.vm + attach_glass.vm
        hero.program += create_glass + branch_false(next_item, valid_accessory) + attach_glass
        hero.program += hero.on(truck, "SetPhysics", boolean(True))
        right = hero.call("Multiply_VectorFloat", hero.on(truck, "GetActorRightVector"), scalar(275))
        row = hero.call("Add_VectorVector", hero.on(truck, "K2_GetActorLocation"), right)
        row = hero.call("Add_VectorVector", row, vector(0, 0, 25))
        for path, offset in ACCESSORIES:
            ahead = hero.call("Multiply_VectorFloat", hero.on(truck, "GetActorForwardVector"), scalar(offset))
            location = hero.call("Add_VectorVector", row, ahead)
            placement = hero.call("MakeTransform", location, hero.on(truck, "K2_GetActorRotation"), vector(1, 1, 1))
            create = assign_transform(placement) + hero.store_obj(accessory_name, deferred_item(path))
            next_item = hero.end + hero.program.vm + create.vm + 5 + valid_accessory.vm + finish_accessory.vm
            hero.program += create + branch_false(next_item, valid_accessory) + finish_accessory
        hero.program += op(0x4d)

        return entry

    f4_entry = append_spawn(classes[0], lookups[0], HOME_BAY, HOME_APPROACH)
    f6_entry = append_spawn(classes[1], lookups[1], SIERRA99_BAY, SIERRA99_APPROACH)

    # A dedicated passenger-door control also works when the mouse ray is
    # blocked by the bodywork or the panel is swung out of view.
    passenger_entry = hero.end + hero.program.vm
    camera_is_active = freecam_active(hero)
    drive_camera_safe = passenger_entry + 5 + camera_is_active.vm + 1
    hero.program += branch_false(drive_camera_safe, camera_is_active) + op(0x4d)
    hero.program += branch_false(return_pc, owned)
    near_truck = hero.call("LessEqual_FloatFloat", hero.on(SELF, "GetDistanceTo", truck), scalar(450))
    door = hero.local(door_name)
    # Keep the two lookup results in Actor-typed fields. Distance checks
    # short-circuit when the other truck is absent.
    second = hero.local(accessory_name)
    get_second = hero.store_obj(accessory_name, hero.call("GetActorOfClass", SELF, classes[1]))
    hero.program += lookups[0] + get_second
    valid_truck = hero.call("IsValid", truck)
    valid_second = hero.call("IsValid", second)
    second_closer = hero.call("Less_FloatFloat", hero.on(SELF, "GetDistanceTo", second),
                              hero.on(SELF, "GetDistanceTo", truck))
    find = [hero.on(truck, "FindAttachedCarComponent", class_object(path), hero.literal_name("socDoorRight"), door)
            for path in passenger_paths]
    toggle = context(package, door, hero.virtual("DoInteract", NULL)) + op(0x4d)
    use_first = branch_false(return_pc, near_truck) + find[0] + toggle
    switch = hero.store_obj(truck_name, second)
    use_second = branch_false(return_pc, valid_second) + switch
    use_second += branch_false(return_pc, near_truck) + find[1] + toggle
    first_at = hero.end + hero.program.vm + 20 + valid_truck.vm + valid_second.vm + second_closer.vm
    second_at = first_at + use_first.vm
    hero.program += branch_false(second_at, valid_truck) + branch_false(first_at, valid_second)
    hero.program += branch_false(first_at, second_closer) + jump(second_at)
    hero.program += use_first + use_second

    toggle_freecam, tick_freecam = append_freecam(hero, owned, transform_name)
    dispatch = hero.end + hero.program.vm
    key = hero.local("K2Node_InputKeyEvent_Key", 2)
    is_freecam = hero.call("EqualEqual_KeyKey", key, input_key(hero, "F3"))
    hero.program += branch_false(dispatch + 5 + is_freecam.vm + 5, is_freecam) + jump(toggle_freecam)
    can_spawn = hero.end + hero.program.vm + 6 + camera_is_active.vm
    hero.program += branch_false(can_spawn, camera_is_active) + op(0x4d)
    is_99 = hero.call("EqualEqual_KeyKey", key, input_key(hero, "F6"))
    hero.program += branch_false(f4_entry, is_99) + jump(f6_entry)

    # F3, F4, and F6 share the disabled debug J wrapper. F5 reuses Eight.
    bind_freecam(package, dispatch, tick_freecam)
    _, _, binding = package.export_entry("InputKeyDelegateBinding")
    _, _, passenger = package.export_entry("InpActEvt_Eight_K2Node_InputKeyEvent")
    if (package.exports[binding+209:binding+217] != package.fname("Eight")
            or unpack("i", package.exports, passenger+123)[0] != 0x3e37):
        raise ValueError("Unexpected Hero passenger door binding")
    struct.pack_into("<i", package.exports, passenger+123, passenger_entry)
    package.exports[binding+209:binding+217] = package.fname("F5")
    package.exports[binding+1031:binding+1039] = package.fname("F4")
    qualify_private_bindings(package)
    hero.finish([
        (truck_name, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
        (door_name, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
        (accessory_name, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
        (FREECAM_CAMERA, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
        (FREECAM_VIEW, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
        (FREECAM_CONTROLLER, "PlayerController", "CallFunc_GetPlayerController_ReturnValue"),
    ], transform_local=transform_name)


def qualify_private_bindings(package):
    name = "InputKeyDelegateBinding"
    data = export_bytes(package, name)
    expected = ("F5", "F4", "F3", "F6")
    for key, at in zip(expected, (209, 1031, 1442, 1853)):
        if data[at:at+8] != package.fname(key):
            raise ValueError("Unexpected private input key binding")
        for modifier, offset in (("bShift", 16), ("bAlt", 68)):
            tag = at + offset
            if (data[tag:tag+16] != package.fname(modifier) + package.fname("BoolProperty")
                    or data[tag+16:tag+24] != bytes(8) or data[tag+24] not in (0, 1)):
                raise ValueError("Unexpected input key modifier metadata")
            data[tag+24] = 1
    replace_export(package, name, data)


SIERRA_RELEASE_PAK = re.compile(r"UnderTheSand_(?:SIERRA98|Silverado98)_v\d+\.\d+\.\d+_[12]_P\.pak", re.I)
TWEAKS_COMPAT_PAK = re.compile(
    r"UnderTheSand_BaronsUnderTheTweaksAndFixes_SIERRA_Compat_v(\d+\.\d+\.\d+)_for_v(\d+\.\d+\.\d+)_3_P\.pak",
    re.I,
)
INACTIVE_SUFFIX = ".sierra-disabled"


@contextmanager
def install_lock(pak_dir):
    path = pak_dir / ".sierra-install.lock"
    delete_on_close = getattr(os, "O_TEMPORARY", 0)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | delete_on_close)
    except FileExistsError as error:
        raise ValueError("Another SIERRA installation is updating this folder.") from error
    try:
        yield
    finally:
        os.close(descriptor)
        if not delete_on_close:
            path.unlink()


def backup_path(path, suffix):
    backup = path.with_name(path.name + suffix)
    number = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}{suffix}.{number}")
        number += 1
    return backup


def stage_compatibility(pak_dir, releases, move):
    active, inactive = set(), []
    for path in sorted(pak_dir.iterdir()):
        match = TWEAKS_COMPAT_PAK.fullmatch(path.name)
        if match:
            tweaks, sierra = match.groups()
            if sierra in releases:
                active.add(tweaks)
            else:
                move(path, backup_path(path, INACTIVE_SUFFIX))
        elif path.name.endswith(INACTIVE_SUFFIX):
            restored = path.with_name(path.name.removesuffix(INACTIVE_SUFFIX))
            match = TWEAKS_COMPAT_PAK.fullmatch(restored.name)
            if match and match[2] in releases:
                inactive.append((releases.index(match[2]), path, restored, match[1]))
    for _, path, restored, tweaks in sorted(inactive):
        main = pak_dir / f"UnderTheSand_BaronsUnderTheTweaksAndFixes_v{tweaks}_1_P.pak"
        if tweaks not in active and main.is_file():
            move(path, restored)
            active.add(tweaks)


def write_pak(path, data, install, *, compatible_releases=()):
    moved = []

    def move(source, target):
        source.rename(target)
        moved.append((source, target))

    with install_lock(path.parent) if install else nullcontext():
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data)
            if install:
                for old in path.parent.glob("*.pak"):
                    if old != path and SIERRA_RELEASE_PAK.fullmatch(old.name):
                        move(old, backup_path(old, ".backup"))
                if compatible_releases:
                    stage_compatibility(path.parent, compatible_releases, move)
            os.replace(temporary, path)
        except (OSError, ValueError):
            for source, target in reversed(moved):
                target.rename(source)
            raise
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    for source, target in moved:
        print(f"{source.name} -> {target.name}")


