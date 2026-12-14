"""Handle the vehicle spawn shortcut in the active player Blueprint."""
from struct import pack_into

from CookedEdits import Graph, NULL, SELF, boolean, byte, integer, scalar, vector
from PakKit import branch_false, field, jump, op, pack, peek, raw, unpack
from VehicleEdits import (SOFT_CLASS_FUNCTIONS, WINDSHIELD_ITEM, export_bytes, fill_factory_parts,
                          input_key, load_class, replace_export, set_hero_local,
                          trace_spawn_ground, upright_yaw)


def factory_entry(package, stock):
    """Reuse the installed factory callback, or append one to a stock-derived base."""
    name = "ExecuteUbergraph_Vehicle_DemoBase"
    data = export_bytes(package, name)
    marker = pack("BI", 6, 0x8b64)
    existing = [unpack("I", data, i-4)[0]-10 for i in range(5, len(data)-4)
                if data[i-5] == 0x4c and data[i:i+5] == marker]
    if len(existing) == 1:
        return existing[0], False
    if existing:
        raise ValueError("Ambiguous factory vehicle callback")
    script = graph_script(package, stock, 45083)
    graph = Graph(package, "Vehicle_DemoBase", script)
    graph.imports([], list(SOFT_CLASS_FUNCTIONS))
    package.append_names(["ChangeParameterCurrent", "socAirfilter"])
    graph.program = op(0x4c, raw(pack("I", graph.end+10))) + jump(0x8b64)
    fill_factory_parts(graph)
    graph.program += op(0x4d)
    graph.finish()
    return graph.end, True


def loadout_entry(package, stock):
    """Prepare the new vehicle after its stock attachment properties initialize."""
    graph = Graph(package, "Vehicle_DemoBase", graph_script(package, stock, 45083))
    graph.imports([], [("EqualEqual_BoolBool", "KismetMathLibrary"),
                       ("BooleanAND", "KismetMathLibrary")])
    package.append_names(["Fuel", "Fuel_Max", "ChangeParameterCurrent"])

    def mounted(name):
        return op(0x01, field(package, name, graph.class_ref))

    def when(condition, commands):
        next_at = graph.end + graph.program.vm + 5 + condition.vm + commands.vm
        graph.program += branch_false(next_at, condition) + commands

    tank = mounted("refGasTank")
    tank_class = package.ref("BP_CarGasTank_C")
    fuel = peek(package, tank, field(package, "Fuel", tank_class))
    capacity = peek(package, tank, field(package, "Fuel_Max", tank_class))
    half = graph.call("Divide_IntInt", capacity, integer(2))
    fuel_delta = graph.call("Subtract_IntInt", half, fuel)
    when(graph.call("IsValid", tank), graph.on(tank, "ChangeFuel", fuel_delta))

    current, empty, maximum, missing = (graph.local("CallFunc_GetParameterCurrent_" + name)
                                         for name in ("Value", "IsZero", "MaxValue",
                                                      "NotFoundThisParameter"))
    for mount, name in (("Attached_Engine", "Oil"), ("Attached_RadiatorItem", "Water"),
                        ("Attached_AccumItem", "Charge")):
        item = mounted(mount)
        parameter = op(0x1f, raw(name.encode("ascii") + b"\0"))
        measure = graph.on(item, "GetParameterCurrent", parameter,
                           current, empty, maximum, missing)
        delta = graph.call("Subtract_IntInt", maximum, current)
        fill = graph.on(item, "ChangeParameterCurrent", parameter, delta)
        has_capacity = graph.call("Less_IntInt", integer(0), maximum)
        present = graph.call("EqualEqual_BoolBool", missing, boolean(False))
        can_fill = graph.call("BooleanAND", present, has_capacity)
        valid = graph.call("IsValid", item)
        fill_at = graph.end + graph.program.vm + 5 + valid.vm + measure.vm
        done = fill_at + 5 + can_fill.vm + fill.vm
        graph.program += branch_false(done, valid) + measure
        graph.program += branch_false(done, can_fill) + fill

    graph.program += op(0x4d)
    graph.finish()
    return graph.end


def graph_script(package, stock, stock_at):
    prefix = stock.exports[stock_at:stock_at+20]
    start = package.exports.find(prefix, stock_at, stock_at+5000)
    if start < 0:
        raise ValueError("Could not match the stock Blueprint graph header")
    disk_size = unpack("i", package.exports, start-4)[0]
    if disk_size <= 0 or package.exports[start+disk_size-1] != 0x53:
        raise ValueError("Invalid Blueprint graph bytecode size")
    return start


def bind_vehicle(package, stock, vehicle, factory, loadout,
               spawn_keys=("One", "NumPadOne"), local_prefix="Vehicle"):
    graph = Graph(package, "BP_Hero", graph_script(package, stock, 25173))
    graph.imports([], [
        ("GetPlayerController", "GameplayStatics"), ("GetPlayerPawn", "GameplayStatics"),
        ("WasInputKeyJustPressed", "PlayerController"), ("IsInputKeyDown", "PlayerController"),
        ("BooleanOR", "KismetMathLibrary"), ("GetActorOfClass", "GameplayStatics"),
        ("Multiply_VectorVector", "KismetMathLibrary"), ("LineTraceSingleByProfile", "KismetSystemLibrary"),
        ("FMax", "KismetMathLibrary"), ("BeginDeferredActorSpawnFromClass", "GameplayStatics"),
        ("FinishSpawningActor", "GameplayStatics"), *SOFT_CLASS_FUNCTIONS,
    ])
    actor, item, placement = (local_prefix + name for name in
                              ("SpawnActor", "Windshield", "SpawnPlacement"))
    keys = (*spawn_keys, "LeftControl", "RightControl")
    package.append_names([actor, item, placement, *dict.fromkeys(keys), "SpawnPropetries", "SetPhysics",
                          "AttachItem", "socWindshield", "ExecuteUbergraph_Vehicle_DemoBase"])
    vehicle_actor = graph.local(actor)
    glass = graph.local(item)
    transform = graph.local(placement)
    cls = load_class(graph, vehicle)
    controller = graph.call("GetPlayerController", SELF, integer(0))

    def either_key(method, first, second):
        return graph.call("BooleanOR",
                          graph.on(controller, method, input_key(graph, first)),
                          graph.on(controller, method, input_key(graph, second)))

    original = hook_player_tick(package, graph.end)
    # Poll the controller so the shortcut also works when a HUD or inherited
    # input binding consumes the number key before it reaches the pawn.
    graph.program = branch_false(original, graph.call("IsValid", controller))
    graph.program += branch_false(original, either_key("WasInputKeyJustPressed", *keys[:2]))
    graph.program += branch_false(original, either_key("IsInputKeyDown", *keys[2:]))
    owned = graph.call("EqualEqual_ObjectObject", SELF, graph.call("GetPlayerPawn", SELF, integer(0)))
    graph.program += branch_false(original, owned)
    return_at = original
    graph.program += graph.store_obj(actor, graph.call("GetActorOfClass", SELF, cls))
    exists = graph.call("IsValid", vehicle_actor)
    next_at = graph.end + graph.program.vm + 5 + exists.vm + 5
    graph.program += branch_false(next_at, exists) + jump(return_at)

    keep_yaw, facing = upright_yaw(graph, graph.on(SELF, "K2_GetActorRotation"))
    origin = graph.on(SELF, "K2_GetActorLocation")
    forward = graph.call("GetForwardVector", facing)
    right = graph.call("GetRightVector", facing)
    anchor = graph.local("CallFunc_K2_GetActorLocation_ReturnValue")
    ahead = graph.call("Add_VectorVector", origin, graph.call("Multiply_VectorFloat", forward, scalar(950)))
    ignore = graph.local("Temp_object_Variable", 3)
    graph.program += keep_yaw + op(0x31, ignore, op(0x32))

    def place(position):
        return set_hero_local(transform, graph.call("MakeTransform", position, facing, vector(1, 1, 1)))

    spawn = graph.store_obj(actor, graph.call("BeginDeferredActorSpawnFromClass", SELF, cls, transform, byte(3), NULL))
    attempts = []
    for offset in (0, 560, -560):
        candidate = ahead if not offset else graph.call(
            "Add_VectorVector", ahead, graph.call("Multiply_VectorFloat", right, scalar(offset)))
        configure = set_hero_local(anchor, candidate)
        # If a ground probe misses, try the player's elevation and let the
        # collision-aware spawn reject any obstructed placement.
        configure += place(graph.call("Add_VectorVector", anchor, vector(0, 0, 35)))
        start = graph.end + graph.program.vm + sum(code.vm+10+exists.vm for code in attempts)
        probe, position, _ = trace_spawn_ground(graph, anchor, facing, ignore, 0)
        # The success transform includes the trace height, so its VM size
        # differs from the fallback and participates in the jump calculation.
        spawn_at = start + configure.vm + probe.vm + place(position).vm
        probe, position, _ = trace_spawn_ground(graph, anchor, facing, ignore, spawn_at)
        attempts.append(configure + probe + place(position) + spawn)

    ready = graph.end + graph.program.vm + sum(code.vm+10+exists.vm for code in attempts)
    for attempt in attempts:
        graph.program += attempt
        next_at = graph.end + graph.program.vm + 10 + exists.vm
        graph.program += branch_false(next_at, exists) + jump(ready)
    # The final candidate may also be blocked.
    graph.program += branch_false(return_at, exists)
    graph.program += graph.store_obj(actor, graph.call("FinishSpawningActor", vehicle_actor, transform))
    graph.program += branch_false(return_at, exists)
    graph.program += graph.on(vehicle_actor, "SetPhysics", boolean(False))
    graph.program += graph.on(vehicle_actor, "ExecuteUbergraph_Vehicle_DemoBase", integer(factory))
    graph.program += graph.on(vehicle_actor, "SpawnPropetries")
    graph.program += graph.on(vehicle_actor, "ExecuteUbergraph_Vehicle_DemoBase", integer(loadout))
    spawn_glass = graph.call("BeginDeferredActorSpawnFromClass", SELF, load_class(graph, WINDSHIELD_ITEM),
                             transform, byte(2), NULL)
    valid = graph.call("IsValid", glass)
    finish = graph.store_obj(item, graph.call("FinishSpawningActor", glass, transform))
    attach = graph.on(glass, "AttachItem", vehicle_actor, NULL, graph.literal_name("socWindshield"))
    graph.program += graph.store_obj(item, spawn_glass)
    done = graph.end+graph.program.vm+10+valid.vm*2+finish.vm+attach.vm
    graph.program += branch_false(done, valid) + finish + branch_false(done, valid) + attach
    graph.program += graph.on(vehicle_actor, "SetPhysics", boolean(True)) + jump(return_at)
    graph.finish([(actor, "Actor", "CallFunc_GetPlayerController_ReturnValue"),
                  (item, "Actor", "CallFunc_GetPlayerController_ReturnValue")],
                 transform_local=placement)
    return original


def hook_player_tick(package, target):
    name = "ReceiveTick"
    code = export_bytes(package, name)
    literal = 119
    if code[literal-1] != 0x1d or code[literal+4:literal+8] != b"\x16\x04\x0b\x53":
        raise ValueError("Unexpected player tick wrapper")
    existing = unpack("I", code, literal)[0]
    if not 0 < existing < target:
        raise ValueError("Player tick entry lies outside the original graph")
    pack_into("<I", code, literal, target)
    replace_export(package, name, code)
    return existing


def reserve_vehicle_chord(package, script, spawn_keys=("One", "NumPadOne")):
    """Suppress regular slot bindings for the vehicle_actor spawn keys while Ctrl is held."""
    graph = Graph(package, "CONT_Hero", script)
    graph.imports([], [("IsInputKeyDown", "PlayerController"),
                       ("BooleanOR", "KismetMathLibrary")])
    keys = ("LeftControl", "RightControl")
    package.append_names(list(keys))
    control = graph.call("BooleanOR", *(graph.on(SELF, "IsInputKeyDown", input_key(graph, key))
                                        for key in keys))
    wrappers = [f"InpActEvt_{key}_K2Node_InputKeyEvent" for key in spawn_keys]
    if wrappers[0] not in package.names:
        raise ValueError(f"Missing primary slot input wrapper for {spawn_keys[0]}")
    for label in (name for name in wrappers if name in package.names):
        code = export_bytes(package, label)
        prefix = pack("BiB", 0x46, graph.graph_ref, 0x1d)
        matches = [at+len(prefix) for at in range(len(code))
                   if code.startswith(prefix, at)
                   and code[at+len(prefix)+4:at+len(prefix)+8] == b"\x16\x04\x0b\x53"]
        if len(matches)!=1:
            raise ValueError(f"Unexpected slot input wrapper {label}")
        argument = matches[0]
        original = unpack("I", code, argument)[0]
        if not 0<original<graph.end:
            raise ValueError(f"Invalid stock slot-one event for {key}")
        target = graph.end+graph.program.vm
        pack_into("<I", code, argument, target)
        replace_export(package, label, code)
        graph.program += branch_false(original, control) + op(0x4d)
    graph.finish()

