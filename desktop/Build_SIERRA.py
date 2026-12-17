"""Build the SIERRA '98 and '99 PAK for UNDER the SAND Steam build 24481784."""

import argparse
import hashlib
from math import atan, cos, degrees, radians, sin
from pathlib import Path
import struct
import zipfile
import zlib

import AngularBody
import GMT800Body
from BadgerGeometry import BADGER_FOLDER, BADGER_MESHES, read_lod
from CabGeometry import (BATTERY_MOUNT, BED_BUMPER, BED_DECK, BED_ENTRY, BED_FRONT, BED_FRONT_WALL,
                         BED_LEFT, BED_REAR, BED_RIGHT, CAB_FLOOR_BOTTOM, CAB_FLOOR_SECTIONS, CAB_FLOOR_TOP,
                         CAB_SILLS, ENGINE_MOUNT, FUEL_CAP, HINGES, METAL, Mesh, RADIATOR_MOUNT,
                         SPOILER_MOUNT,
                         TAILGATE_BOX, TOOLBOX_LID_SIZE, TOOLBOX_PIVOT, TOOLBOX_WALLS, WINDSHIELD, WINDSHIELD_PITCH,
                         fit_cabin)
from CookedEdits import CORE, ENGINE, NULL, SELF, Graph, add_imports, boolean, byte, clone_owned_exports, integer, scalar, vector
from Handling import name_at, property_at, property_list, tune_vehicle_defaults, tune_wheels, typed
from PakKit import (EXPORT_RECORD_SIZE, CookedBlueprint, branch_false, copied, field, jump, make_patch_pak, op, pack, peek, raw,
                    read_base_assets, read_patch_assets, unpack)
from SierraMesh import (BADGER_GLASS_SLOT, DONOR, DOOR_GLASS_SLOTS, FARM_MATERIAL, MATERIAL_RECORD_SIZE,
                        MODEL, SURFACES, cross, material_records, patch_mesh)
from VehicleEdits import (BODY_LIGHTS_TAG, VEHICLE_ASSET, VEHICLE_PATH, SIERRA99_PATH, SIERRA99_TAG, export_bytes, patch_discovery,
                          patch_factory, patch_hotkey, patch_painting, patch_primer, patch_return_home,
                          patch_wheel_hub, patch_windshield_item, patch_world_vehicle_pool,
                          rename_asset, replace_export, write_pak)

VERSION = "0.8.14"
COMPATIBLE_RELEASES = (VERSION,)
PROJECT = "UnderTheSandREDUX"
CONTENT = f"{PROJECT}/Content"
HERO = f"{CONTENT}/_HERO/BP_Hero"
LEVEL = f"{CONTENT}/_MAPS/CONT_Level"
WORLD_VEHICLE_SPAWNER = f"{CONTENT}/_CARS/BP_NewCarSpawner"
BUFFALO = f"{CONTENT}/_CARS/Farmer/CAR_Farmer"
BADGER = f"{CONTENT}/_CARS/Pickup/CAR_Pickup"
BADGER_BODY = "SM_CarPickup_Body"
BADGER_BODY_PATH = CONTENT + BADGER_FOLDER[5:] + BADGER_BODY
SIERRA = CONTENT + VEHICLE_PATH.removeprefix("/Game")
STOCK_CHASSIS = f"{CONTENT}/_CARS/Farmer/SM_Car_Farmer_Body"
CHASSIS_MODEL = "SM_SIERRA98_Chassis"
SIERRA_CHASSIS = f"{CONTENT}/_CARS/Farmer/{CHASSIS_MODEL}"
STOCK_MESH = f"{CONTENT}/PolygonFarm/Meshes/Props/{DONOR}"
SIERRA_MESH = f"{CONTENT}/PolygonFarm/Meshes/Props/{MODEL}"
GLASS_FOLDER = "/Game/_ITEMS/Windshield"
GLASS_PARENT = CONTENT + GLASS_FOLDER[5:] + "/_ITEM_Windshield_parent"
STOCK_GLASS = "SM_CarFarmer_Windshield"
FITTED_GLASS = "SM_SIERRA_Windshield"
STOCK_GLASS_PATH = CONTENT + GLASS_FOLDER[5:] + "/Meshes/" + STOCK_GLASS
FITTED_GLASS_PATH = GLASS_FOLDER + "/Meshes/" + FITTED_GLASS
TOOLBOX_LID = "SM_SIERRA98_ToolboxLid"
TOOLBOX_LID_PATH = f"/Game/_CARS/Farmer/{TOOLBOX_LID}"
TOOLBOX_COMPONENT = "meshBox_GEN_VARIABLE"
WHEEL_TARGET = "SM_SIERRA98_RimTarget"
WHEEL_TARGET_PATH = f"/Game/_CARS/Farmer/{WHEEL_TARGET}"
WHEEL_TARGET_SIZE = (59, 78, 59)
LEGACY_EXHAUST_OUTLETS = ((-253.03, -38.61, 57.48), (-252.13, 40.13, 56.82))
GUARD_2 = f"{CONTENT}/_ITEMS/Bumpers/Front/ITEM_BumperFront_2.uasset"
BASE_VEHICLE = f"{CONTENT}/VehicleSystem/DemoAssets/Vehicle_DemoBase"
PAINT_COMPONENT = f"{CONTENT}/_EFFECTS/Painting/COMP_Painting"
PRIMER_ITEM = f"{CONTENT}/_ITEMS/PaintingCan/ITEM_Primer"
WHEEL_PARENT = f"{CONTENT}/_ITEMS/Wheels/_ITEM_WheelBody_Parent"
FUEL_FOLDER = "/Game/_CARS/_Components/GasTank"
STOCK_FUEL = "BP_CarGasTank_Round"
SIERRA_FUEL = "BP_SIERRAFuelCap"
STOCK_CAP = "SM_Car_Farmer_FuelCap"
SIERRA_CAP = "SM_SIERRAFuelCap"
PAK_NAME = f"UnderTheSand_SIERRA98_v{VERSION}_2_P.pak"
DEFAULT_GAME = Path(r"D:/SteamLibrary/steamapps/common/UNDER the SAND")
SOURCE_HASHES = {
    WORLD_VEHICLE_SPAWNER+".uasset": "c04bb46292aec4e5fb940cb0f76c5b671b0b5c43a5912d8f54ce3bd78b0656fa",
    WORLD_VEHICLE_SPAWNER+".uexp": "59e26ca8016c7a1dd5f70e3d42c3cd8ce5725ee8d949de035e2f82082f749166",
    LEVEL+".uasset": "0599bd149ccd4fca9da09ff08d214a1ade2dc98bbd296a84766829ea55659b55",
    LEVEL+".uexp": "b8a1785048f4c87c09fb897d828f8420010ec327c9a4c6d2b49f364ee31fd367",
    HERO+".uasset": "516e441119a885e9d00410bbe8f17f650ef7fdc86fc8b025c15b44a6fcdfa0f5",
    HERO+".uexp": "e7af7c1fbb75d23f47dc38cc8d88f08d355ac67a180d9da24c118ae9b8ff5650",
    BUFFALO+".uasset": "f1f01978243478ed748923a0f271438a2b78858824dbfc8e0d1090bf410b4545",
    BUFFALO+".uexp": "27e0a8ae6cd7447334600d53eac833776ce801a59b88b11a49f7d9d136fc512e",
    BADGER+".uasset": "59766bcde16307dec1e65bc8388a60435b021f6f8d2b2831587810064f6f35e7",
    BADGER+".uexp": "c88aaea82a9e641c56f17372a8ce7f881a581ff9be782d9423dcb5d9339cb907",
    STOCK_MESH+".uasset": "2b060de3331bfd63062fa53fae8696715fc0b46ee5266a36b6b80b7841e0f2f3",
    STOCK_MESH+".uexp": "26dc4e5b8cb1288f465122681cc9ed132b9e109f1b3486f92f4bea0cab9d67fe",
    STOCK_CHASSIS+".uasset": "68ed6eb557ab440fdc8a046b19ec0529e2b5db1240bc10828faffb52687e936d",
    STOCK_CHASSIS+".uexp": "ab2f692f0ed800077e4cc413c246ad00f15e65e53709e2dc7797ff23f1ae3b6d",
    BASE_VEHICLE+".uasset": "3ac6b622b3950adfc7b047f71fb64a4ff566e416c75045c7f5c00a4864da1ec1",
    BASE_VEHICLE+".uexp": "0c5e51f909db12f12e94185c760221ebf3b810850374439f626cd6badee410e5",
    PAINT_COMPONENT+".uasset": "17aa37a123d8de2c11eaf250e4d6cfb0407e48d20a91d303203fabd519797a90",
    PAINT_COMPONENT+".uexp": "c24a8bb74b043791b88d89efea5cdb0e5c02a136f107f9148b9cb38db56aaa4c",
    PRIMER_ITEM+".uasset": "8350d6843e9a5ecd0ea2e553de1965c97f1addd34719a2b62e8050e9c642b527",
    PRIMER_ITEM+".uexp": "2c6421c4f9ea7d3e159f0c034b19fcb49ab45936a83055e81baf98c603e9bfc7",
    WHEEL_PARENT+".uasset": "9e83d40720d5403a34c65174877f5e906fda6b023d0ed409f77a5a3520dc139e",
    WHEEL_PARENT+".uexp": "20c1819559d0b8eb3def164e6e33a2193ec00fc950a49bdd88d58ad3d1348452",
    f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_FUEL}.uasset": "8d7205c66e0340db8c582dc4c2b9fe1c4faac5d603293aebdd1022bbf00c1e8e",
    f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_FUEL}.uexp": "cf0b7bf8e68d3e8bf4879a5320c146496844441c784cb789250f246f641a6081",
    f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_CAP}.uasset": "9336c91f1410ade81279a6e53c4a4082b6a2580c260fc5c0d77f3629d24cc970",
    f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_CAP}.uexp": "2e1facb4d47ca669fa9e4967e4cf81c177ca8a82617624dcd9be4fa960424190",
}
SOURCE_HASHES.update({CONTENT+BADGER_FOLDER[5:]+name+extension: digest
                      for name, (_, header, export) in BADGER_MESHES.items()
                      for extension, digest in ((".uasset", header), (".uexp", export))})
SOURCE_HASHES.update({
    GLASS_PARENT+".uasset": "8c331ff239bdb457172a286bbcc1f645972a92107062d32ee3548c6b4bdae52a",
    GLASS_PARENT+".uexp": "5e8c5d4898673d7622563326b2badc77639bc127f4117f5c4c56c69b57164945",
    STOCK_GLASS_PATH+".uasset": "72d2cd1144e458d58c46f67ba8c7dc49b716adf59e362ca6cb33281cf0b8cc7d",
    STOCK_GLASS_PATH+".uexp": "3e2cc19f29800b000ea07a5993dcd5ebebab3820489a90683bc362242dd3c6eb",
})
TRAILER_HASHES = {
    LEVEL+".uasset": "73acd35cc39bfd2d709352f89d5e7aeddf9951868d51e140c1a2d5be6c1dbed1",
    LEVEL+".uexp": "0cedb3cdb1dff4b4ffecc96bbbc956b72181ba88371f3f714e8bccb2df7d6c70",
    HERO+".uasset": "cef67dbcb3cff68ce1f15ac1b2a45199a89be45fd222d2dc4ba32a8c7ad9d664",
    HERO+".uexp": "97f91d94551b7aeaaf3e5b0960d47444ab5f3613ab52803234afa893fc8fa64a",
}

DOORS = "/Game/_ITEMS/Doors"
PANEL_FOLDER = f"{DOORS}/Farmer"
PANEL_DONORS = {
    "left": (f"{DOORS}/Farmer", "ITEM_CarDoor_FarmerLeft1", "SM_Car_Farmer_DoorLeft", "Farmer"),
    "right": (f"{DOORS}/Sparrow", "ITEM_Car_Sparrow_DoorRight", "SM_Car_Sparrow_DoorRight", "Sparrow"),
    "hood": (f"{DOORS}/Farmer", "ITEM_CarHood_Farmer", "SM_Car_Farmer_Hood", "Farmer"),
    "tailgate": (f"{DOORS}/Farmer", "ITEM_CarTrunkDoor_Farmer", "SM_Car_Farmer_TrunkDoor", "Farmer"),
}
# Save games serialize the panel item classes, while the mesh names are private
# to the mod and can be renamed independently.
SAVE_PANEL_PREFIX = "ITEM_Silverado"
PANEL_NAMES = {
    key: (f"{SAVE_PANEL_PREFIX}_{part}", f"SM_SIERRA_{part}")
    for key, part in (("left", "DoorLeft"), ("right", "DoorRight"),
                      ("hood", "Hood"), ("tailgate", "Tailgate"))
}
SIERRA99_NAMES = {
    VEHICLE_ASSET: SIERRA99_PATH.rsplit("/", 1)[-1],
    MODEL: "SM_SIERRA99_Body", CHASSIS_MODEL: "SM_SIERRA99_Chassis",
    TOOLBOX_LID: "SM_SIERRA99_ToolboxLid", FITTED_GLASS: "SM_SIERRA99_Windshield",
    **{item: item.replace(SAVE_PANEL_PREFIX, "ITEM_Sierra99") for item, _ in PANEL_NAMES.values()},
    **{mesh: mesh.replace("SM_SIERRA_", "SM_SIERRA99_") for _, mesh in PANEL_NAMES.values()},
}

def sierra99_name(name):
    return "/".join((*name.split("/")[:-1], SIERRA99_NAMES[name.rsplit("/", 1)[-1]]))

PANEL_HASHES = {
    f"{DOORS}/Farmer/ITEM_CarDoor_FarmerLeft1": (
        "1853785b7d587456a65c97df54ce475209544a2039c482c875d1abf08747adb7",
        "ec55819399245b727b16550ec7fcfdaa13530da3fca2b44268fdec1051d8f8d9",
    ),
    f"{DOORS}/Sparrow/ITEM_Car_Sparrow_DoorRight": (
        "aa6112eb9d78de3ba8bed9d27ed652e3e9fbbe45aa830c8347bda4fca45a3fce",
        "f1555a6d7aa02ba87f27bcdd1b2c45ca32c7187e0e91ad56aef90c753137ed58",
    ),
    f"{DOORS}/Farmer/ITEM_CarHood_Farmer": (
        "0942a833effa452b56d8c8021b00dcc65e8fc7aa138e7043b0d5862132090fa6",
        "7e5b5b0d4fa972f84412a01933d90190d8be41983016a0a6ce40f947148fa3a0",
    ),
    f"{DOORS}/Farmer/ITEM_CarTrunkDoor_Farmer": (
        "8ddbac8cb43ec10ac46fba3fcbfb677239b70335fdc4bdd5fb591a296898f53d",
        "cf959f83fa7fd171c3ef477fe66dee3bacf6b5b9ca8f7e97f747b0f553fbc649",
    ),
    f"{DOORS}/Farmer/SM_Car_Farmer_DoorLeft": (
        "3de8998932298d26d1bfc6c710046ce9206abfd1fc632cff83549476261cb4b1",
        "21cce96e35ffcd0a869362a6bc2654eab7806d19b4d133fda68e339ab0233084",
    ),
    f"{DOORS}/Sparrow/SM_Car_Sparrow_DoorRight": (
        "c844cd336337e625625f1bb65f6d62642bd640f965d146aac92f89506d1d54ab",
        "7d99cc555396b546607d472eb73a8060a50727d39e8528b6fae0361b5e8ae001",
    ),
    f"{DOORS}/Farmer/SM_Car_Farmer_Hood": (
        "6a386a103464e4628f70912c2f62cedc41a0a9d3e7d02e937ae96a7ddb05a9f5",
        "8d7965fe479fadd08313b3b0f1c9b550466069302364f1a37c4d4b23fcc19f1a",
    ),
    f"{DOORS}/Farmer/SM_Car_Farmer_TrunkDoor": (
        "21bd64e54236f6c415aaed13c110770d25d3810a7c78897d680d6af3fb81a721",
        "42e8a406261b19613e437cfe2709eff5bc421f1e604434fa51c6d69a8788ed18",
    ),
}
SOURCE_HASHES.update({
    CONTENT + stem.removeprefix("/Game") + ext: digest
    for stem, hashes in PANEL_HASHES.items()
    for ext, digest in zip((".uasset", ".uexp"), hashes)
})

WHEELS = dict(FL=(190, -82, 40.72318), FR=(190, 82, 40.72318),
              RL=(-139.53096, -82, 38.82889), RR=(-139.53096, 82, 38.82889))

# Fit the imported shell to the Buffalo's axle positions and collision.
SHELL_SCALE = ((190+139.53096)/(236+138), 82/105, 0.85)
SHELL_OFFSET = (190-236*SHELL_SCALE[0], 0, 40-64.4*SHELL_SCALE[2])
RADIO_OFFSET = -3.0
INDOOR_CAMERA_FORWARD = 22.0  # cm along the chassis


def fit_to_buffalo(position):
    return tuple(value*scale+offset for value, scale, offset in zip(position, SHELL_SCALE, SHELL_OFFSET))


def fit_collision_box(shape, origin=None):
    center, dimensions = shape
    position = fit_to_buffalo(center)
    if origin is not None:
        position = tuple(value-offset for value, offset in zip(position, fit_to_buffalo(origin)))
    return position, tuple(value*scale for value, scale in zip(dimensions, SHELL_SCALE))


SOCKETS = {
    "socDriver": (74, 0, 69), "socSteeringWheel": (139, -65, 167),
    "socWindshield": WINDSHIELD,
    "socOrnament": (156, -12, 158), "socRoofSlot1": (105, 1, 229.3),
    "socSpoiler": SPOILER_MOUNT, "socCarLabel": (320, 0, 153),
    "socEngine": ENGINE_MOUNT, "socAccum": BATTERY_MOUNT,
    "socRadiator": RADIATOR_MOUNT, "socBumperFront": (344, 0, 111),
    "socDoorLeft": HINGES["left"], "socDoorRight": HINGES["right"],
    "socHood": HINGES["hood"], "socTrunkDoor": HINGES["tailgate"],
}
SIDE_HOLDER_SOCKETS = {"socHolder", "socHolder2", "socHolder3", "socHolder4"}


def property_tag(package, name, kind, payload, info=b""):
    return package.fname(name) + package.fname(kind) + pack("ii", len(payload), 0) + info + bytes(1) + payload


def vector_tag(package, name, xyz):
    return property_tag(package, name, "StructProperty", pack("fff", *xyz),
                        package.fname("Vector") + bytes(16))


def set_vector(package, payload, name, xyz, struct_name="Vector"):
    tag = property_tag(package, name, "StructProperty", pack("fff", *xyz),
                       package.fname(struct_name)+bytes(16))
    at = payload.index(tag[:-12])
    payload[at:at+len(tag)] = tag


def read_vector(package, payload, name, struct_name="Vector"):
    tag = vector_tag(package, name, (0, 0, 0)) if struct_name == "Vector" else property_tag(
        package, name, "StructProperty", bytes(12), package.fname(struct_name)+bytes(16))
    at = payload.find(tag[:-12])
    return unpack("3f", payload, at+len(tag)-12) if at >= 0 else None


def upsert_vector(package, payload, name, xyz, struct_name="Vector"):
    tag = property_tag(package, name, "StructProperty", pack("fff",*xyz), package.fname(struct_name)+bytes(16))
    at = payload.find(tag[:-12])
    if at >= 0:
        payload[at:at+len(tag)] = tag
    else:
        none = package.fname("None")
        tail = next((n for n in (16,12) if payload[-n:-n+8] == none), None)
        if tail is None:
            raise ValueError(f"Missing component terminator at {name}")
        payload[-tail:-tail] = tag


def clear_mesh(package, name):
    mesh_tag = package.fname("StaticMesh") + package.fname("ObjectProperty") + pack("iiB", 4, 0, 0)
    data = export_bytes(package, name)
    at = data.index(mesh_tag) + len(mesh_tag)
    struct.pack_into("<i", data, at, 0)
    replace_export(package, name, data)


def upsert_properties(package, payload, settings):
    props, terminator = property_list(package, payload)
    changes = property_list(package, settings + package.fname("None"))[0]
    for name, change in changes.items():
        old = props.get(name)
        start, end = (old.start, old.end) if old else (terminator, terminator)
        payload[start:end] = settings[change.start:change.end]
        props, terminator = property_list(package, payload)


def character_step_setting(package):
    package.append_names(["CanCharacterStepUpOn", "ByteProperty", "ECanBeCharacterBase", "ECB_Yes"])
    return property_tag(package, "CanCharacterStepUpOn", "ByteProperty", package.fname("ECB_Yes"),
                        package.fname("ECanBeCharacterBase"))


def panel_trace_settings(package, panel="right", component=None):
    package.append_names(["BodyInstance", "CollisionProfileName", "Custom", "CollisionResponses",
                          "CollisionResponse", "ResponseArray", "ResponseChannel", "Channel",
                          "Response", "ByteProperty", "ECollisionResponse", "ECR_Block", "Interaction",
                          "bUseDefaultCollision", "BoolProperty"])
    none = package.fname("None")
    profiles = [("Interaction", "ECR_Block")]
    if panel == "toolbox":
        profiles.extend((name, "ECR_Block") for name in ("Visibility", "WorldDynamic", "PhysicsBody", "Item"))
        profiles.extend((name, "ECR_Ignore") for name in
                        ("Pawn", "Vehicle", "WorldStatic", "Camera", "Destructible", "ItemAttachedToCar"))
    elif panel == "tailgate":
        profiles.extend((name, "ECR_Block") for name in ("Visibility", "Pawn", "WorldDynamic", "PhysicsBody"))
        profiles.extend((name, "ECR_Ignore") for name in ("Vehicle", "Camera"))
    elif panel in ("left", "right"):
        profiles.extend((name, "ECR_Block") for name in
                        ("Visibility", "WorldStatic", "WorldDynamic", "PhysicsBody", "Item"))
        profiles.extend((name, "ECR_Ignore") for name in
                        ("Vehicle", "Pawn", "Camera", "Destructible", "ItemAttachedToCar"))
    package.append_names(list(dict.fromkeys(value for entry in profiles for value in entry)))
    response = b"".join(property_tag(package, "Channel", "NameProperty", package.fname(name))
                        + property_tag(package, "Response", "ByteProperty", package.fname(mode),
                                       package.fname("ECollisionResponse")) + none
                        for name, mode in profiles)
    channel = property_tag(package, "ResponseArray", "StructProperty", response,
                           package.fname("ResponseChannel")+bytes(16))
    responses = property_tag(package, "ResponseArray", "ArrayProperty", pack("i", len(profiles))+channel,
                             package.fname("StructProperty")) + none
    body = property_tag(package, "CollisionProfileName", "NameProperty", package.fname("Custom"))
    body += property_tag(package, "CollisionResponses", "StructProperty", responses,
                         package.fname("CollisionResponse")+bytes(16))
    if panel in ("toolbox", "tailgate", "left", "right"):
        mode = "ECollisionEnabled::QueryAndPhysics"
        package.append_names(["bAutoWeld", "CollisionEnabled", "ECollisionEnabled", mode])
        body += property_tag(package, "bAutoWeld", "BoolProperty", b"", b"\x00")
        body += property_tag(package, "CollisionEnabled", "ByteProperty", package.fname(mode),
                             package.fname("ECollisionEnabled"))
    if panel == "toolbox":
        package.append_names(["ObjectType", "ECollisionChannel", "ECC_Vehicle", "bSimulatePhysics"])
        body += property_tag(package, "ObjectType", "ByteProperty", package.fname("ECC_Vehicle"),
                             package.fname("ECollisionChannel"))
        body += property_tag(package, "bSimulatePhysics", "BoolProperty", b"", b"\x00")
    existing = property_list(package, component)[0].get("BodyInstance") if component is not None else None
    payload = bytearray(component[existing.value:existing.end] if existing else none)
    upsert_properties(package, payload, body)
    settings = property_tag(package, "BodyInstance", "StructProperty", payload,
                            package.fname("BodyInstance")+bytes(16))
    settings += property_tag(package, "bUseDefaultCollision", "BoolProperty", b"", b"\x00")
    if panel == "tailgate":
        settings += character_step_setting(package)
    return settings


def enable_panel_trace(package, key):
    component = "StaticMesh_GEN_VARIABLE"
    data = export_bytes(package, component)
    upsert_properties(package, data, panel_trace_settings(package, key, data))
    replace_export(package, component, data)


def rename_panel(package, folder, old, new):
    rename_asset(package, old, new)
    if folder != PANEL_FOLDER:
        rename_asset(package, f"{folder}/{new}", f"{PANEL_FOLDER}/{new}")


def add_collision_boxes(package, shapes):
    package.append_names(["BoxElems", "KBoxElem", "Center", "Vector", "X", "Y", "Z",
                          "bContributeToMass", "BoolProperty", "CollisionEnabled", "ECollisionEnabled",
                          "ECollisionEnabled::QueryAndPhysics", "ByteProperty", "FloatProperty", "ArrayProperty",
                          "Rotation", "Rotator"])
    none = package.fname("None")
    body_setup = export_bytes(package, "BodySetup")
    aggregate = property_list(package, body_setup)[0].get("AggGeom")
    if aggregate is None:
        package.append_names(["AggGeom", "KAggregateGeom", "StructProperty"])
        body_setup = property_tag(package, "AggGeom", "StructProperty", none,
                                  package.fname("KAggregateGeom")+bytes(16)) + body_setup
        aggregate = property_at(package, body_setup, 0, len(body_setup))
    if aggregate.subtype != "KAggregateGeom" or body_setup[aggregate.end-8:aggregate.end] != none:
        raise ValueError("Unterminated collision aggregate")
    elements = bytearray()
    for center, dimensions, *rotation in shapes:
        elements += vector_tag(package, "Center", center)
        if rotation:
            elements += property_tag(package, "Rotation", "StructProperty", pack("fff", *rotation[0]),
                                     package.fname("Rotator")+bytes(16))
        for axis, dimension in zip(("X", "Y", "Z"), dimensions):
            elements += property_tag(package, axis, "FloatProperty", pack("f", dimension))
        elements += property_tag(package, "CollisionEnabled", "ByteProperty",
                                 package.fname("ECollisionEnabled::QueryAndPhysics"),
                                 package.fname("ECollisionEnabled"))
        elements += property_tag(package, "bContributeToMass", "BoolProperty", b"", b"\x00") + none
    at = body_setup.find(package.fname("BoxElems")+package.fname("ArrayProperty"), aggregate.value, aggregate.end)
    if at == -1:
        element = property_tag(package, "BoxElems", "StructProperty", elements,
                               package.fname("KBoxElem") + bytes(16))
        added = property_tag(package, "BoxElems", "ArrayProperty", pack("i", len(shapes))+element,
                             package.fname("StructProperty"))
        body_setup[aggregate.value:aggregate.value] = added
    else:
        array_size = unpack("i", body_setup, at+16)[0]
        count = unpack("i", body_setup, at+33)[0]
        struct_size = unpack("i", body_setup, at+53)[0]
        if array_size != struct_size+53 or body_setup[at+61:at+69] != package.fname("KBoxElem"):
            raise ValueError("Unexpected existing box array layout")
        end = at+33+array_size
        added = elements
        body_setup[end:end] = added
        struct.pack_into("<i", body_setup, at+16, array_size+len(added))
        struct.pack_into("<i", body_setup, at+33, count+len(shapes))
        struct.pack_into("<i", body_setup, at+53, struct_size+len(added))
    struct.pack_into("<i", body_setup, aggregate.start+16, aggregate.end-aggregate.value+len(added))
    replace_export(package, "BodySetup", body_setup)


def use_simple_for_traces(package):
    package.append_names(["CollisionTraceFlag", "ECollisionTraceFlag", "CTF_UseSimpleAsComplex"])
    setup = export_bytes(package, "BodySetup")
    settings = property_tag(package, "CollisionTraceFlag", "ByteProperty",
                            package.fname("CTF_UseSimpleAsComplex"), package.fname("ECollisionTraceFlag"))
    tags, terminator = property_list(package, setup)
    old = tags.get("CollisionTraceFlag")
    start, end = (old.start, old.end) if old else (terminator, terminator)
    setup[start:end] = settings
    replace_export(package, "BodySetup", setup)


def retire_panel_hulls(package):
    # Leave the number and ordering of cooked convex shapes intact. Unreal
    # associates the pre-cooked PhysX meshes with those array entries by index.
    disabled = "ECollisionEnabled::NoCollision"
    package.append_names(["CollisionEnabled", "ByteProperty", "ECollisionEnabled", disabled])
    tag = property_tag(package, "CollisionEnabled", "ByteProperty", package.fname(disabled),
                       package.fname("ECollisionEnabled"))
    data = export_bytes(package, "BodySetup")
    aggregate = property_list(package, data)[0].get("AggGeom")
    if aggregate is None:
        return
    shapes = property_list(package, data, aggregate.value, aggregate.end)[0]
    for array in sorted(shapes.values(), key=lambda prop: prop.start, reverse=True):
        if array.kind != "ArrayProperty" or array.subtype != "StructProperty":
            continue
        count = unpack("i", data, array.value)[0]
        if not count:
            continue
        inner = property_at(package, data, array.value+4, array.end)
        if inner is None or inner.end != array.end:
            raise ValueError("Unexpected stock panel hull array")
        position = inner.value
        edits = []
        for _ in range(count):
            fields, terminator = property_list(package, data, position, array.end)
            old = fields.get("CollisionEnabled")
            edits.append((old.start, old.end) if old else (terminator, terminator))
            position = terminator+8
        if position != array.end:
            raise ValueError("Unexpected stock panel hull size")
        growth = sum(len(tag)-(end-start) for start, end in edits)
        for start, end in reversed(edits):
            data[start:end] = tag
        for item in (inner, array, aggregate):
            at = item.start+16
            struct.pack_into("<i", data, at, unpack("i", data, at)[0]+growth)
    replace_export(package, "BodySetup", data)


def patch_panel_item(package, key):
    folder, old_item, old_mesh, car = PANEL_DONORS[key]
    item, mesh = PANEL_NAMES[key]
    rename_panel(package, folder, old_item, item)
    rename_panel(package, folder, old_mesh, mesh)
    rename_asset(package, f"CAR_{car}", VEHICLE_ASSET)
    rename_asset(package, f"/Game/_CARS/{car}/{VEHICLE_ASSET}", VEHICLE_PATH)
    if key == "left":
        clear_mesh(package, "meshMirror_GEN_VARIABLE")
        clear_mesh(package, "meshMirror1_GEN_VARIABLE")
    if key in ("left", "right", "tailgate"):
        enable_panel_trace(package, key)


def patch_panel_mesh(package, key, geometry, glass_material, angular=False, *, design=AngularBody,
                     shovel_sockets=()):
    _, _, old_mesh, _ = PANEL_DONORS[key]
    _, mesh = PANEL_NAMES[key]
    patch_mesh(package, geometry, old_mesh, mesh, f"{PANEL_FOLDER}/{mesh}")
    if key == "tailgate" and angular:
        remove_mesh_sockets(package, mesh, shovel_sockets)
    if key in ("left", "right"):
        set_glass_material(package, mesh, DOOR_GLASS_SLOTS[old_mesh], glass_material)
    retire_panel_hulls(package)
    if angular:
        shapes = design.panel_boxes(key)
    elif key in ("left", "right"):
        side = 1 if key == "left" else -1
        shapes = [((-52, side*1, -25), (108, 12, 45)),
                  ((-52, side*1, 5), (108, 16, 20)),
                  ((-61, side*10, 25), (90, 16, 22)),
                  ((-67, side*15, 44), (80, 14, 18)),
                  ((-73, side*23, 62), (64, 13, 19)),
                  ((-11, -side*19, 22), (25, 14, 12))]
    elif key == "hood":
        shapes = [((16, 1, -1.5), (30, 127, 10)), ((45, 1, -4.5), (30, 139, 11)),
                  ((74, 1, -9.5), (30, 144, 12)), ((103, 1, -15.5), (35, 146, 16))]
    else:
        shapes = [fit_collision_box(TAILGATE_BOX, HINGES["tailgate"])]
    add_collision_boxes(package, shapes)
    use_simple_for_traces(package)


def windshield_geometry(mesh, angular=False, *, design=AngularBody):
    if angular:
        points, normals, *rest = mesh.geometry(fit_to_buffalo, SHELL_SCALE)
        pivot = design.HINGES["windshield"]
        points = [tuple(value-origin for value,origin in zip(point,pivot)) for point in points]
    else:
        points, normals, *rest = mesh.geometry(fit_to_buffalo, SHELL_SCALE, WINDSHIELD)
    angle = radians(design.WINDSHIELD_PITCH if angular else WINDSHIELD_PITCH)
    c, s = cos(angle), sin(angle)

    def socket_space(point):
        x, y, z = point
        return c*x+s*z, y, -s*x+c*z

    return [socket_space(p) for p in points], [socket_space(n) for n in normals], *rest


def set_glass_material(package, mesh, slot, finish):
    path, kind = finish
    material = path.rsplit("/", 1)[-1]
    _, ref = add_imports(package, [("Package", CORE, path, None), (kind, ENGINE, (material, 0), path)])
    data = export_bytes(package, mesh)
    start, slots = material_records(package, data)
    if not 0 <= slot < len(slots):
        raise ValueError(f"Missing glass material slot on {mesh}")
    struct.pack_into("<i", data, start+4+MATERIAL_RECORD_SIZE*slot, ref)
    replace_export(package, mesh, data)


def patch_windshield_mesh(package, geometry, glass_material, angular=False, *, design=AngularBody):
    patch_mesh(package, geometry, STOCK_GLASS, FITTED_GLASS)
    set_glass_material(package, FITTED_GLASS, 0, glass_material)
    package.append_names(["AggGeom", "KAggregateGeom"])
    original = export_bytes(package, "BodySetup")
    aggregate = property_tag(package, "AggGeom", "StructProperty", package.fname("None"),
                             package.fname("KAggregateGeom")+bytes(16))
    replace_export(package, "BodySetup", aggregate+original)
    shapes = design.WINDOW_BOXES if angular else (
        ((0, 0, -2), (57, 119, 9)), ((-18, -61, -2), (18, 11, 8)), ((-18, 61, -2), (18, 11, 8)),
    )
    add_collision_boxes(package, shapes)
    use_simple_for_traces(package)


def fit_toolbox_collision(package, shape):
    body = export_bytes(package, "BodySetup")
    tags, terminator = property_list(package, body)
    aggregate = typed(tags, "AggGeom", "StructProperty", "KAggregateGeom")
    none = package.fname("None")
    native = terminator + len(none)
    cooked = native + 20
    bulk = cooked + 20
    flags, count, stored = unpack("III", body, bulk)
    if (unpack("I", body, native)[0] != 0 or unpack("III", body, cooked) != (1, 1, 1)
            or name_at(package, body, cooked + 12) != "PhysXPC"
            or flags != 0x48 or count != stored or bulk + 20 + stored != len(body)
            or body[bulk + 20] != 1 or body[-12:] != bytes(12)):
        raise ValueError("Unexpected Badger toolbox donor collision format.")
    body[aggregate.value:aggregate.end] = none
    struct.pack_into("<i", body, aggregate.start + 16, len(none))
    replace_export(package, "BodySetup", body)
    add_collision_boxes(package, [shape])
    use_simple_for_traces(package)

    # Preserve the native format record with empty hull and triangle arrays.
    body = export_bytes(package, "BodySetup")
    _, terminator = property_list(package, body)
    bulk = terminator + len(none) + 40
    _, _, body_start = package.export_entry("BodySetup")
    payload_offset = len(package.header) + body_start + bulk + 20
    payload = pack("BIII", 1, 0, 0, 0) + bytes(12)
    body[bulk:] = pack("IIIq", flags, len(payload), len(payload), payload_offset) + payload
    replace_export(package, "BodySetup", body)


def patch_toolbox_lid(package, geometry, metal, angular=False, *, design=AngularBody):
    patch_mesh(package, geometry, BADGER_BODY, TOOLBOX_LID, TOOLBOX_LID_PATH, metal)
    if angular:
        shape = design.TOOLBOX_LID_BOX
    else:
        x, y, z = (size*scale for size, scale in zip(TOOLBOX_LID_SIZE, SHELL_SCALE))
        clearance = 0.65*SHELL_SCALE[2]
        shape = ((-x/2, 0, (z+clearance)/2), (x, y, z-clearance))
    fit_toolbox_collision(package, shape)


def patch_wheel_query_mesh(package):
    # Use a cooked asset with a known pivot and box, even on installations
    # where the editor's BasicShapes/Cube is absent.
    mesh = Mesh()
    mesh.cushion((0, 0, 0), WHEEL_TARGET_SIZE, SURFACES[4], bevel=1)
    geometry = mesh.geometry(lambda point: point, (1, 1, 1))
    patch_mesh(package, geometry, BADGER_BODY, WHEEL_TARGET, WHEEL_TARGET_PATH)
    retire_panel_hulls(package)
    add_collision_boxes(package, [((0, 0, 0), WHEEL_TARGET_SIZE)])
    use_simple_for_traces(package)


def patch_fuel_cap(package):
    rename_asset(package, STOCK_FUEL, SIERRA_FUEL)
    rename_asset(package, STOCK_CAP, SIERRA_CAP)


def patch_fuel_mesh(package):
    rename_asset(package, STOCK_CAP, SIERRA_CAP)
    retire_panel_hulls(package)
    # The stock child actor scales this target to roughly 11 cm across.
    # Center it on the filler opening and keep enough depth for a downward aim.
    add_collision_boxes(package, [((0, 0, 3), (27, 27, 20))])
    use_simple_for_traces(package)


def patch_panel_spawn(package, toolbox_pivot):
    # Reuse the stock attachment calls, with a fourth branch for the tailgate.
    cases = (
        (6172, 6515, 6533, 6693, 0x901, 0xa18, 0xa22, 0xa9e, 0),
        (6694, 7037, 7055, 7215, 0xa9f, 0xbb6, 0xbc0, 0xc3c, 3),
        (7216, 7559, 7577, 7737, 0xc3d, 0xd54, 0xd5e, 0xdda, 2),
        (6694, 7037, 7055, 7215, 0xa9f, 0xbb6, 0xbc0, 0xc3c, 3),
    )
    graph = Graph(package, VEHICLE_ASSET, 2803)
    tailgate = PANEL_NAMES["tailgate"][0]
    tailgate_path = f"{PANEL_FOLDER}/{tailgate}"
    graph.imports([("Package", CORE, tailgate_path, None),
                   ("BlueprintGeneratedClass", ENGINE, tailgate+"_C", tailgate_path)],
                  [("K2_DestroyActor", "Actor"), ("GetComponentByClass", "Actor")])
    package.append_names(["COMP_Painting", "MyColor", "MyMetallic", "LoadColor"])
    paint_type = package.ref("COMP_Painting_C")
    paint_class = op(0x20, raw(pack("i", paint_type), 8))
    truck_paint = op(0x01, field(package, "COMP_Painting", package.ref("Vehicle_DemoBase_C")))
    color = peek(package, truck_paint, field(package, "MyColor", paint_type))
    metallic = peek(package, truck_paint, field(package, "MyMetallic", paint_type))
    right = pack("Bi", 0x20, package.ref(PANEL_NAMES["right"][0]+"_C"))
    for index, (start, check_at, attach_at, end, vm_start, vm_check, vm_attach, vm_end, number) in enumerate(cases):
        create = copied(package, start, check_at, vm_check-vm_start)
        if index == len(cases)-1:
            if create.disk.count(right) != 1:
                raise ValueError("Unexpected tailgate spawn expression")
            actor_class = pack("Bi", 0x20, package.ref(tailgate+"_C"))
            create = raw(create.disk.replace(right, actor_class), create.vm)
        attach = copied(package, attach_at, end, vm_end-vm_attach)
        allowed = graph.local("CallFunc_CanAttachCarComponent_CanAttach", number)
        actor = graph.local("CallFunc_FinishSpawningActor_ReturnValue", number)
        panel_paint = graph.on(actor, "GetComponentByClass", paint_class)
        coat = graph.on(panel_paint, "LoadColor", color, metallic)
        attach += raw(b"\x1a" + coat.disk[1:], coat.vm)
        discard = graph.on(actor, "K2_DestroyActor")
        reject = graph.end + graph.program.vm + create.vm + 5 + allowed.vm + attach.vm + 5
        graph.program += create + branch_false(reject, allowed) + attach + jump(reject+discard.vm) + discard
    graph.program += op(0x4d)
    if package.exports[7744:7749] != pack("BI", 0x06, 0x8f7):
        raise ValueError("Unexpected Buffalo panel initialization")
    struct.pack_into("<I", package.exports, 7745, graph.end)

    patch_toolbox_action(graph, toolbox_pivot)
    graph.finish()


def patch_toolbox_action(graph, toolbox_pivot):
    package = graph.package
    imports = [("ScriptStruct", CORE, "LatentActionInfo", ENGINE),
               ("Class", CORE, "PrimitiveComponent", ENGINE)]
    functions = [
        ("MoveComponentTo", "KismetSystemLibrary"), ("Less_FloatFloat", "KismetMathLibrary"),
        ("SelectFloat", "KismetMathLibrary"), ("MakeRotator", "KismetMathLibrary"),
        ("SetCollisionEnabled", "PrimitiveComponent"),
    ]
    graph.imports(imports, functions)
    # Reuse the stock Buffalo sound already imported by this Blueprint.
    # Synthesizing an import from a numbered package filename can give
    # Unreal a second linker identity for a package that is already loading.
    opening_sound = package.ref("Opening_Door")
    event = "DoInteract"
    data = export_bytes(package, event)
    entry = graph.end + graph.program.vm
    stock = pack("BiBiB", 0x46, graph.graph_ref, 0x1d, 0xd0, 0x16)
    redirect = pack("BiBiB", 0x46, graph.graph_ref, 0x1d, entry, 0x16)
    if data.count(stock) != 1:
        raise ValueError("Unexpected SIERRA interaction entry")
    replace_export(package, event, data.replace(stock, redirect))

    lid = op(0x01, field(package, "meshBox", graph.class_ref))
    clicked = graph.call("EqualEqual_ObjectObject", graph.local("K2Node_Event_ToComponent"), lid)
    relative = peek(package, lid, field(package, "RelativeRotation", package.ref("SceneComponent")))
    roll, pitch, yaw = (graph.local(f"CallFunc_BreakRotator_{axis}") for axis in ("Roll", "Pitch", "Yaw"))
    graph.program += branch_false(0xd0, clicked) + graph.call("BreakRotator", relative, roll, pitch, yaw)

    is_open = graph.call("Less_FloatFloat", pitch, scalar(-40))
    angle = graph.call("SelectFloat", scalar(0), scalar(-78), is_open)
    rotation = graph.call("MakeRotator", scalar(0), angle, scalar(0))

    location_name = "CallFunc_K2_GetComponentLocation_ReturnValue"
    position = field(package, location_name, graph.graph_ref)
    location = graph.local(location_name)
    update_location = op(0x0f, position, location, graph.on(lid, "K2_GetComponentLocation", result=position))

    def play_sound(pitch_multiplier):
        audio = op(0x20, raw(pack("i", opening_sound), 8))
        return graph.call("PlaySoundAtLocation", SELF, audio, location, op(0x22, raw(bytes(12))),
                          scalar(1), scalar(pitch_multiplier), scalar(0), NULL, NULL, NULL)

    opening = update_location + play_sound(1)
    closing = update_location + play_sound(.82)
    closed = graph.call("Less_FloatFloat", scalar(-2), pitch)
    query_only, query_and_physics = 1, 3
    graph.program += graph.on(lid, "SetCollisionEnabled", byte(query_only))
    sound_done = graph.end + graph.program.vm + 5 + closed.vm + opening.vm
    graph.program += branch_false(sound_done, closed) + opening

    def animate(callback):
        latent = op(0x2f, raw(pack("i", package.ref("LatentActionInfo")), 8),
                    raw(pack("i", 32)), op(0x5b, raw(pack("I", callback))),
                    integer(1791042097), graph.literal_name(graph.name), SELF, op(0x30))
        return graph.call("MoveComponentTo", lid, vector(*toolbox_pivot), rotation,
                          boolean(True), boolean(True), scalar(.48), boolean(True), byte(0), latent)

    # A latent resume is a separate entry. Only a fully shut lid regains a
    # solid top. The open lid keeps its interaction trace for closing.
    callback = graph.end + graph.program.vm + animate(0).vm + 1
    read_pitch = graph.call("BreakRotator", relative, roll, pitch, yaw)
    settle = closing + graph.on(lid, "SetCollisionEnabled", byte(query_and_physics))
    done = callback + read_pitch.vm + 5 + closed.vm + settle.vm
    graph.program += animate(callback) + op(0x4d)
    graph.program += read_pitch + branch_false(done, closed) + settle + op(0x4d)


def clear_stock_hulls(package):
    # The Buffalo hulls for its cab, bedsides and front fenders intrude into
    # the SIERRA's usable cabin and cover its wheel and fuel interactions.
    disabled = "ECollisionEnabled::NoCollision"
    package.append_names([disabled])
    setup = export_bytes(package, "BodySetup")
    vertices_tag = package.fname("VertexData")+package.fname("ArrayProperty")
    tag = property_tag(package, "CollisionEnabled", "ByteProperty",
                       package.fname("ECollisionEnabled::QueryAndPhysics"), package.fname("ECollisionEnabled"))
    obsolete = {
        ((-260, 8), (-102, -81), (42, 119)),
        ((-260, 8), (84, 102), (42, 119)),
        ((3, 134), (84, 102), (42, 184)),
        ((-183, -88), (-85, -58), (79, 90)),
        ((-183, -88), (59, 90), (79, 90)),
        ((33, 102), (-18, 22), (60, 94)),
        ((93, 115), (-66, -20), (97, 138)),
        ((91, 115), (-27, 19), (91, 131)),
        ((96, 138), (-88, 87), (129, 180)),
        ((119, 268), (-102, -89), (42, 117)),
        ((121, 268), (89, 102), (42, 117)),
        ((13, 83), (-74, 75), (60, 84)),
        ((4, 39), (-74, 75), (84, 144)),
        ((-14, 156), (-102, 102), (42, 60)),
        ((122, 152), (-89, 89), (67, 130)),
        ((105, 131), (-90, 89), (60, 130)),
        ((9, 113), (-86, 85), (172, 184)),
        ((-10, 22), (-86, 85), (77, 184)),
    }
    hull = setup.find(vertices_tag)
    while hull >= 0:
        points_at = hull+86
        count = unpack("i", setup, hull+33)[0]
        points_end = points_at+12*count
        points = struct.iter_unpack("<3f", setup[points_at:points_end])
        bounds = tuple((round(min(axis)), round(max(axis))) for axis in zip(*points))
        if bounds in obsolete:
            at = setup.index(tag, points_end)+len(tag)-8
            setup[at:at+8] = package.fname(disabled)
            obsolete.remove(bounds)
        hull = setup.find(vertices_tag, points_end)
    if obsolete:
        raise ValueError(f"Missing Buffalo collision hulls: {obsolete}")
    aggregate = property_list(package, setup)[0]["AggGeom"]
    boxes = property_list(package, setup, aggregate.value, aggregate.end)[0]["BoxElems"]
    underbody = property_at(package, setup, boxes.value+4, boxes.end)
    if unpack("i", setup, boxes.value)[0] != 1 or underbody is None:
        raise ValueError("Unexpected Buffalo underbody box")
    dimensions, _ = property_list(package, setup, underbody.value, underbody.end)
    # The stock full-width plate reaches beyond the cab and sits above the
    # floor. Keep its central protection below and inside the new pan.
    _, y, z = fit_to_buffalo((0, 1, CAB_FLOOR_BOTTOM))
    width = 2*min(half_width for _, _, half_width in CAB_FLOOR_SECTIONS)*SHELL_SCALE[1]
    struct.pack_into("<2f", setup, dimensions["Center"].value+4, y, z-2.6)
    struct.pack_into("<f", setup, dimensions["Y"].value, width)
    struct.pack_into("<f", setup, dimensions["Z"].value, 6.8)
    replace_export(package, "BodySetup", setup)


def sockets(package):
    if "SocketName" not in package.names:
        return
    socket_name = package.fname("SocketName")
    for index in range(package.export_count):
        record = package.export_offset + index*104
        name = package.names[unpack("i", package.header, record+16)[0]]
        if name != "StaticMeshSocket":
            continue
        size, absolute = unpack("qq", package.header, record+28)
        start = absolute-len(package.header)
        data = package.exports[start:start+size]
        if data[:8] != socket_name:
            raise ValueError("Unexpected vehicle socket layout")
        yield name_at(package, data, 25), start, data


def sync_native_sockets(mesh,array,payload):
    # UE4 also serializes the runtime socket list after the tagged properties.
    previous=mesh[array.value:array.end]
    if mesh.count(previous,array.end)!=1:
        raise ValueError("Unrecognized cooked socket table")
    start=mesh.index(previous,array.end)
    mesh[start:start+len(previous)]=payload


def remove_mesh_sockets(package, mesh_name, names):
    wanted = set(names)
    mesh = export_bytes(package, mesh_name)
    properties = property_list(package, mesh)[0]
    if not wanted or "Sockets" not in properties:
        return set()
    array = typed(properties, "Sockets", "ArrayProperty", "ObjectProperty")
    count = unpack("i", mesh, array.value)[0]
    if array.end-array.value != 4*(count+1):
        raise ValueError("Unexpected SIERRA socket array size")
    labels = {start: name for name, start, _ in sockets(package)}
    kept, removed = [], set()
    for ref, in struct.iter_unpack("<i", mesh[array.value+4:array.end]):
        if not 1 <= ref <= package.export_count:
            raise ValueError("Unexpected SIERRA socket reference")
        record = package.export_offset+(ref-1)*EXPORT_RECORD_SIZE
        start = unpack("q", package.header, record+36)[0]-len(package.header)
        name = labels.get(start)
        if name is None:
            raise ValueError("SIERRA socket array references a different export type")
        if name in wanted:
            removed.add(name)
        else:
            kept.append(ref)
    # Unreal lists sockets from this array. Keep the orphaned exports so
    # the cooked export indices and preload dependencies stay valid.
    payload = pack(f"{len(kept)+1}i", len(kept), *kept)
    if mesh_name in ('SM_Car_Hamster_Body','SM_Car_Hamster_DoorTrunk'):
        sync_native_sockets(mesh,array,payload)
    mesh[array.value:array.end] = payload
    struct.pack_into("<i", mesh, array.start+16, len(payload))
    replace_export(package, mesh_name, mesh)
    return removed


def add_shovel_socket(package, name, location, rotation, mesh_name=CHASSIS_MODEL):
    package.append_names([name])
    owner, _, _ = package.export_entry(mesh_name)
    owner_ref = (owner-package.export_offset)//EXPORT_RECORD_SIZE+1
    template, _, _ = package.export_entry("StaticMeshSocket")
    template_ref = (template-package.export_offset)//EXPORT_RECORD_SIZE+1
    socket = export_bytes(package, "StaticMeshSocket")
    socket[25:33] = package.fname(name)
    set_vector(package, socket, "RelativeLocation", location)
    upsert_vector(package, socket, "RelativeRotation", rotation, "Rotator")
    socket_ref = package.export_count+1
    number = 1+max(unpack("i", package.header, record+20)[0]
                   for record in range(package.export_offset,
                                       package.export_offset+package.export_count*EXPORT_RECORD_SIZE,
                                       EXPORT_RECORD_SIZE)
                   if package.names[unpack("i", package.header, record+16)[0]] == "StaticMeshSocket")
    clone_owned_exports(package, owner_ref, [(template_ref, ("StaticMeshSocket", number), socket)], [socket_ref])

    mesh = export_bytes(package, mesh_name)
    array = typed(property_list(package, mesh)[0], "Sockets", "ArrayProperty", "ObjectProperty")
    count = unpack("i", mesh, array.value)[0]
    if array.end-array.value != 4*(count+1):
        raise ValueError("Unexpected SIERRA socket array size")
    if mesh_name=='SM_Car_Hamster_Body':
        sync_native_sockets(mesh,array,pack("i",count+1)+mesh[array.value+4:array.end]+pack("i",socket_ref))
    mesh[array.end:array.end] = pack("i", socket_ref)
    struct.pack_into("<i", mesh, array.value, count+1)
    struct.pack_into("<i", mesh, array.start+16, array.end-array.value+4)
    replace_export(package, mesh_name, mesh)


def seat_collision_shapes():
    sx,sy,sz = SHELL_SCALE
    # The stock seat meshes use separate, slightly staggered seat centers.
    # Fit the contact plane to the visible cushion slope and taper its nose.
    pitch = atan(.06*sz/sx)
    for y,offset,top in ((-40.58,0,117.05), (42.86,2.8,117.03)):
        for start,end,width,lateral,rise in (
            (47,106,42,0,0), (104.5,111,40,0,0), (110,113.5,23,0,0),
            (52.5,104,6,23.25,1.2), (52.5,104,6,-23.25,1.2),
        ):
            middle = (start+end)/2
            x,seat_y,z = fit_to_buffalo((middle+offset,y+lateral,top+.06*(middle+offset-48)+rise))
            depth = 29*sz
            center = (x+sin(pitch)*depth/2, seat_y, z-cos(pitch)*depth/2)
            yield center, ((end-start)*sx/cos(pitch),width*sy,depth), (degrees(pitch),0,0)

        # Follow the rake of the lower back, shoulder and headrest separately.
        for x,z,depth,width,height,rake in (
            (37.7,127,12,53,27,.17), (32.6,153,13.4,51,30,.27),
            (25.2,177,10,44,19,.27),
        ):
            angle = atan(rake*sx/sz)
            yield (fit_to_buffalo((x+offset,y,z)), (depth*sx,width*sy,height*sz/cos(angle)),
                   (degrees(angle),0,0))

    # The rear bench is beveled in the render mesh. The upper box supports
    # items at the actual seating surface and the lower one fits its sides.
    yield fit_collision_box(((7,1,109), (27,138,8)))
    yield fit_collision_box(((7,1,103), (34,145,8)))
    angle = degrees(atan(.06*sx/sz))
    center,size = fit_collision_box(((-8,1,141), (10,145,69)))
    yield center,size,(angle,0,0)


def patch_chassis(package, badger, angular=False, *, design=AngularBody, shovel_sockets=None):
    rename_asset(package, "SM_Car_Farmer_Body", CHASSIS_MODEL)
    clear_stock_hulls(package)
    # Use the same bed dimensions for rendering and collision. Break the left
    # bedside into pieces around the fuel filler's interaction area.
    bed_width = BED_RIGHT-BED_LEFT
    bed_mid = (BED_REAR+BED_FRONT)/2
    bed_length = BED_FRONT-BED_REAR
    sill_start, sill_end = BED_ENTRY
    floor_z = (CAB_FLOOR_TOP+CAB_FLOOR_BOTTOM)/2
    floor_depth = CAB_FLOOR_TOP-CAB_FLOOR_BOTTOM
    cabin_floor = (
        (((rear+front)/2, 1, floor_z), (front-rear, 2*half_width, floor_depth))
        for rear, front, half_width in CAB_FLOOR_SECTIONS
    )
    cabin_shapes = (*cabin_floor, ((133, -39, 151), (16, 24, 13)))
    # Join the cabin floor to the closed passenger door and rear quarter.
    passenger_floor_edge = ((51.4099, 78, 59.21), (172.1802, 12, 5.1))
    legacy_body = (
        *TOOLBOX_WALLS, *CAB_SILLS, BED_FRONT_WALL,
        ((bed_mid, 1, BED_DECK-2.8), (bed_length, bed_width, 5.6)),
        (((sill_start+sill_end)/2, 1, BED_DECK-2.8), (sill_end-sill_start, bed_width, 5.6)),
        ((313, 1, 99), (22, 189, 27)),
        ((319, 1, 132), (12, 150, 33)),
        BED_BUMPER,
        ((-167, BED_LEFT-5.5, 147.5), (164, 11, 52)),
        ((-36.5, BED_LEFT-5.5, 147.5), (27, 11, 52)),
        ((-67.5, BED_LEFT-5.5, 121), (35, 11, 13)),
        ((-67.5, BED_LEFT-5.5, 167), (35, 11, 14)),
        (((sill_start+BED_FRONT)/2, BED_RIGHT+5.5, 147.5), (BED_FRONT-sill_start, 11, 52)),
        *(((x, 1+side*y, z), size) for side in (-1, 1) for (x,y,z), size in (
            ((236, 96, 159), (111, 13, 22)), # Fenders above the wheel arches.
            ((-174, 95, 183), (151, 9, 11)), # Bed rails.
            ((-247, 97.5, 150), (13, 16, 39)),  # Rear lamp housings.
        )),
        *(((x,y,BED_DECK+height/2),(width,27,height))
          for y in (-78,81)
          for x,width,height in ((-180,22,17),(-139,60,28.5),(-100,18,16))),
    )
    body_shapes = design.BODY_BOXES if angular else tuple(map(fit_collision_box, legacy_body))
    legacy_roof = () if angular else (((32, .8, 181), (115, 114, 7.5)),)
    add_collision_boxes(package, [*map(fit_collision_box, cabin_shapes), passenger_floor_edge, *body_shapes, *legacy_roof,
                                  *seat_collision_shapes()])
    use_simple_for_traces(package)
    socket_locations = {name: fit_to_buffalo(position) for name, position in SOCKETS.items()}
    stock_sockets = {name: data for name, _, data in sockets(badger)}
    stock_steering = read_vector(badger, stock_sockets["socSteeringWheel"], "RelativeLocation")
    steering = fit_to_buffalo(fit_cabin(stock_steering))
    stock_driver = read_vector(badger, stock_sockets["socDriver"], "RelativeLocation")
    driver = fit_to_buffalo(fit_cabin(stock_driver))
    # The stock driver animation already offsets the character to the left
    # of its socket. Compensate for how far the fitted steering moved inward.
    socket_locations.update(socSteeringWheel=steering,
                            socDriver=(driver[0], stock_driver[1] + steering[1] - stock_steering[1], driver[2]),
                            socOrnament=fit_to_buffalo(fit_cabin((91.33,0,144.98))))
    cassette_sockets = {name: data for name, _, data in sockets(badger) if name.startswith("socCassette")}
    if len(cassette_sockets) != 7:
        raise ValueError("Expected six Badger cassette holders and the radio socket")
    for name, data in cassette_sockets.items():
        point = read_vector(badger, data, "RelativeLocation")
        if name == "socCassette":
            point = (point[0]+RADIO_OFFSET, *point[1:])
        socket_locations[name] = fit_to_buffalo(fit_cabin(point))
    socket_locations.update({f"Wheel{wheel}": position for wheel, position in WHEELS.items()})
    if angular:
        socket_locations.update(design.SOCKETS)
    windshield_pitch = design.WINDSHIELD_PITCH if angular else WINDSHIELD_PITCH
    rotations = {"socWindshield": (windshield_pitch, 0, 0), "socEngine": (0, 270, 0),
                 "socAccum": (0, 270, 0)}
    changed = set()
    for socket, start, data in sockets(package):
        if socket in socket_locations:
            set_vector(package, data, "RelativeLocation", socket_locations[socket])
            if socket.startswith("socCassetteHolder"):
                stock = cassette_sockets[socket]
                set_vector(package, data, "RelativeRotation",
                           read_vector(badger, stock, "RelativeRotation", "Rotator"), "Rotator")
            if socket in rotations:
                set_vector(package, data, "RelativeRotation", rotations[socket], "Rotator")
            if socket == "socSpoiler":
                set_vector(package, data, "RelativeScale", (0.965, 0.815, 0.965))
            package.exports[start:start+len(data)] = data
            changed.add(socket)
    if changed != socket_locations.keys():
        raise ValueError("Could not align the complete SIERRA socket layout")
    if angular:
        mount_names = shovel_sockets or {design.SHOVEL_SOCKET: design.SHOVEL_ROTATION}
        for name, rotation in mount_names.items():
            add_shovel_socket(package, name, design.SHOVEL_MOUNT, rotation)
    else:
        if remove_mesh_sockets(package, CHASSIS_MODEL, SIDE_HOLDER_SOCKETS) != SIDE_HOLDER_SOCKETS:
            raise ValueError("Could not identify all SIERRA side holder sockets")


def replace_dependency(package, export, original, replacement):
    record, _, _ = package.export_entry(export)
    dep_begin, *counts = unpack("5i", package.header, record+84)
    start = unpack("i", package.header, 189)[0] + 4*dep_begin
    original_ref = package.ref(original)
    for at in range(start, start+4*sum(counts), 4):
        if unpack("i", package.header, at)[0] == original_ref:
            struct.pack_into("<i", package.header, at, package.ref(replacement))
            return
    raise ValueError(f"Missing {original} dependency for {export}")


def patch_exhaust(package, outlets):
    controller = "Vehicle_ExhaustController_GEN_VARIABLE"
    particle = "ParticleSystem1_GEN_VARIABLE"
    construction = "SimpleConstructionScript"

    def export_ref(name):
        return (package.export_entry(name)[0]-package.export_offset)//EXPORT_RECORD_SIZE+1

    def read_node(ref):
        if not 1 <= ref <= package.export_count:
            raise ValueError("Unexpected SIERRA construction node reference")
        at = package.export_offset+(ref-1)*EXPORT_RECORD_SIZE
        size, offset = unpack("qq", package.header, at+28)
        start = offset-len(package.header)
        return package.exports[start:start+size]

    def object_array(data, name):
        tag = typed(property_list(package, data)[0], name, "ArrayProperty", "ObjectProperty")
        count = unpack("i", data, tag.value)[0]
        if tag.end-tag.value != 4*(count+1):
            raise ValueError(f"Unexpected SIERRA construction array size for {name}")
        return tag, unpack(f"{count}i", data, tag.value+4)

    scs = export_bytes(package, construction)
    controller_ref, particle_ref = map(export_ref, (controller, particle))
    _, nodes = object_array(scs, "AllNodes")
    templates = {}
    for ref in nodes:
        node = read_node(ref)
        template = typed(property_list(package, node)[0], "ComponentTemplate", "ObjectProperty")
        templates[unpack("i", node, template.value)[0]] = (ref, node)
    controller_node_ref, controller_node = templates[controller_ref]
    particle_node_ref, particle_node = templates[particle_ref]
    child_array, children = object_array(controller_node, "ChildNodes")
    if children != (particle_node_ref,):
        raise ValueError("Unexpected stock exhaust component hierarchy")

    right_controller, right_particle, right_root, right_child = range(package.export_count+1, package.export_count+5)
    for name, added in (("AllNodes", (right_root, right_child)), ("RootNodes", (right_root,))):
        tag, refs = object_array(scs, name)
        payload = pack(f"{len(refs)+len(added)+1}i", len(refs)+len(added), *refs, *added)
        scs[tag.value:tag.end] = payload
        struct.pack_into("<i", scs, tag.start+16, len(payload))
    replace_export(package, construction, scs)

    controller_name, particle_name = "SIERRARightExhaust", "SIERRARightSmoke"
    package.append_names([controller_name, particle_name])
    for node, label, template_ref in ((controller_node, controller_name, right_controller),
                                       (particle_node, particle_name, right_particle)):
        tags, _ = property_list(package, node)
        variable = tags["InternalVariableName"]
        guid = tags["VariableGuid"]
        node[variable.value:variable.end] = package.fname(label)
        node[guid.value:guid.end] = hashlib.sha256(label.encode("ascii")).digest()[:16]
        struct.pack_into("<i", node, tags["ComponentTemplate"].value, template_ref)
    struct.pack_into("<i", controller_node, child_array.value+4, right_child)

    smoke = export_bytes(package, particle)
    set_vector(package, smoke, "RelativeLocation", (0, 0, 0))
    set_vector(package, smoke, "RelativeRotation", (0, 180, 0), "Rotator")
    replace_export(package, particle, smoke)
    left = export_bytes(package, controller)
    right = left.copy()
    for template, (x, y, z) in zip((left, right), outlets):
        set_vector(package, template, "RelativeLocation", (x-.4, y, z))
    replace_export(package, controller, left)
    # Each controller keeps one emitter, as on the stock vehicle.
    clone_owned_exports(package, export_ref(construction), (
        (controller_ref, controller_name+"_GEN_VARIABLE", right),
        (particle_ref, particle_name+"_GEN_VARIABLE", smoke),
        (controller_node_ref, controller_name+"Node", controller_node),
        (particle_node_ref, particle_name+"Node", particle_node),
    ), (right_root, right_child))


def patch_vehicle(package, badger, angular=False, *, design=AngularBody):
    rename_asset(package, "CAR_Farmer", VEHICLE_ASSET)
    rename_asset(package, f"/Game/_CARS/Farmer/{VEHICLE_ASSET}", VEHICLE_PATH)
    for key, old in (("left", "ITEM_CarDoor_FarmerLeft1"), ("right", "ITEM_CarTrunkDoor_Farmer"),
                     ("hood", "ITEM_CarHood_Farmer")):
        rename_asset(package, old, PANEL_NAMES[key][0])
    rename_asset(package, STOCK_FUEL, SIERRA_FUEL)
    toolbox_pivot = design.HINGES["toolbox"] if angular else fit_to_buffalo(TOOLBOX_PIVOT)
    patch_panel_spawn(package, toolbox_pivot)
    chassis = CHASSIS_MODEL
    imports = [entry for mesh, path in (
        (MODEL, f"/Game/PolygonFarm/Meshes/Props/{MODEL}"),
        (chassis, f"/Game/_CARS/Farmer/{chassis}"),
        (TOOLBOX_LID, TOOLBOX_LID_PATH),
        ("SM_TowBall", "/Game/_CARS/Trailers/Meshes/SM_TowBall"),
        ("SM_Veh_Attach_Handbrake_03", "/Game/PolygonStreetRacer/Meshes/Vehicles/SM_Veh_Attach_Handbrake_03"),
    ) for entry in (
        ("Package", CORE, path, None),
        ("StaticMesh", ENGINE, mesh, path),
    )]
    add_imports(package, imports)
    package.append_names(["NoCollision", "bUseDefaultCollision", "Tags", "ComponentTags",
                          "ArrayProperty", "NameProperty", BODY_LIGHTS_TAG])
    none = package.fname("None")

    def mesh_tag(mesh):
        return property_tag(package, "StaticMesh", "ObjectProperty", pack("i", package.ref(mesh)))

    root = export_bytes(package, "VehicleMesh")
    old_mesh = mesh_tag("SM_Car_Farmer_Body")
    if root[:len(old_mesh)] != old_mesh or root[-16:-8] != none:
        raise ValueError("Unexpected vehicle root")
    hide = property_tag(package, "bHiddenInGame", "BoolProperty", b"", b"\x01")
    upsert_properties(package, root, mesh_tag(chassis)+hide+character_step_setting(package))
    replace_export(package, "VehicleMesh", root)
    replace_dependency(package, "VehicleMesh", "SM_Car_Farmer_Body", chassis)

    shield_name = "meshShield_GEN_VARIABLE"
    shield = export_bytes(package, shield_name)
    if shield[-16:-8] != none:
        raise ValueError("Unexpected vehicle body component")
    no_collision = property_tag(package, "CollisionProfileName", "NameProperty", package.fname("NoCollision")) + none
    shell = mesh_tag(MODEL) + property_tag(package, "BodyInstance", "StructProperty", no_collision,
                                          package.fname("BodyInstance") + bytes(16))
    shell += property_tag(package, "bUseDefaultCollision", "BoolProperty", b"", b"\x00")
    shell += property_tag(package, "ComponentTags", "ArrayProperty",
                          pack("i", 1) + package.fname(BODY_LIGHTS_TAG), package.fname("NameProperty"))
    replace_export(package, shield_name, shell+shield[-16:])
    replace_dependency(package, shield_name, "SM_CarShield_Buffalo", MODEL)
    default_name = f"Default__{VEHICLE_ASSET}_C"
    default = export_bytes(package, default_name)
    handling = tune_vehicle_defaults(package, default)
    labels = [BODY_LIGHTS_TAG]
    if design is GMT800Body:
        package.append_names([SIERRA99_TAG])
        labels.append(SIERRA99_TAG)
    tags = property_tag(package, "Tags", "ArrayProperty",
                        pack("i", len(labels)) + b"".join(map(package.fname, labels)), package.fname("NameProperty"))
    replace_export(package, default_name, tags + default)

    stock_arm = read_vector(badger, export_bytes(badger, "armInside_GEN_VARIABLE"), "RelativeLocation")
    locations = {
        "armInside": fit_cabin(stock_arm),
        "boxExitLeft": (88, -150, 118),
        "boxBrokenRightDoor": (0, 0, -400),
        "childGasTank": FUEL_CAP, "childIgnition": (144, -36, 154),
        "actorScaleFuel": (149, -38, 171), "actorScaleSpeedometer": (147, -65, 178),
        "childDashboardLamps": (146, -71, 177),
        "childPedalModule": (146, -66, 109),
        "meshGearStick": (112, -20, 130),
        "childSunVisorLeft": (105, -57, 218), "childSunVisorRight": (105, 59, 218),
        "spotHeadlightL": (318, -82, 145), "spotHeadlightR": (318, 82, 145),
        "ItemsLocker": (-133, 1, 162),
    }
    for component, xyz in locations.items():
        name = component+"_GEN_VARIABLE"
        data = export_bytes(package, name)
        position = fit_to_buffalo(xyz)
        if angular:
            position = design.COMPONENTS.get(component, position)
        if component == "meshGearStick":
            data[-16:-16] = vector_tag(package, "RelativeLocation", position)
        else:
            if component == "armInside":
                position = (position[0] + INDOOR_CAMERA_FORWARD, *position[1:])
            set_vector(package, data, "RelativeLocation", position)
        if component == "childGasTank":
            set_vector(package, data, "RelativeRotation", (0, 0, -90), "Rotator")
        if component == "ItemsLocker":
            set_vector(package, data, "RelativeScale3D", (1, 1, 1))
            upsert_vector(package, data, "BoxExtent",
                          tuple(size*scale for size, scale in zip((119, 99, 36), SHELL_SCALE)))
        if component.startswith("childSunVisor"):
            if data[-12:-4] != none:
                raise ValueError("Unexpected visor attachment layout")
            data[-12:-12] = vector_tag(package, "RelativeScale3D", (0.75, 0.83, 0.75))
        replace_export(package, name, data)

    # Keep the stock collision probe and start it above the fitted roof.
    outside_arm = "armOutside_GEN_VARIABLE"
    camera = export_bytes(package, outside_arm)
    upsert_vector(package, camera, "RelativeLocation", fit_to_buffalo((108, 0, 258)))
    replace_export(package, outside_arm, camera)

    controls = {
        "actorScaleFuel": "actorScaleFuel", "actorScaleSpeedometer": "actorScaleSpeedometer",
        "childDashboardLamps": "childDashboardLamps", "childIgnition": "childIgnition",
        "childMagnitola": "childMagnitola", "childPedalModule": "childPedalModule",
        "meshGearStick": "meshGearStick", "meshAdditionaLlightButton": "meshAdditionaLlightButton",
        "meshBlinkButton": "meshBlinkButton", "meshHeadlightButton": "meshHeadlightButton",
        "meshHandbrake": "meshHandbrake", "SM_Veh_Attach_Handbrake_Slot_01": "SM_Veh_Attach_Handbrake_03",
        "childSunVisorLeft": "childSunVisorLeft", "childSunVisorRight": "childSunVisorRight",
    }
    switch_offsets = {"meshHeadlightButton": -1.65, "meshAdditionaLlightButton": -1.65,
                      "meshBlinkButton": -0.8}
    for target, source in controls.items():
        name = target+"_GEN_VARIABLE"
        data = export_bytes(package, name)
        stock = export_bytes(badger, source+"_GEN_VARIABLE")
        point = read_vector(badger, stock, "RelativeLocation")
        if target == "childMagnitola":
            point = (point[0]+RADIO_OFFSET, *point[1:])
        if target in switch_offsets:
            point = (point[0]+switch_offsets[target], *point[1:])
        location = fit_to_buffalo(fit_cabin(point))
        upsert_vector(package, data, "RelativeLocation", location)
        for tag, value, kind in (
            ("RelativeRotation", read_vector(badger, stock, "RelativeRotation", "Rotator"), "Rotator"),
            ("RelativeScale3D", read_vector(badger, stock, "RelativeScale3D"), "Vector"),
        ):
            if value is not None:
                upsert_vector(package, data, tag, value, kind)
        if target == "meshHandbrake":
            data = data.replace(mesh_tag("SM_Veh_Attach_Handbrake_01"), mesh_tag("SM_Veh_Attach_Handbrake_03"), 1)
            replace_dependency(package, name, "SM_Veh_Attach_Handbrake_01", "SM_Veh_Attach_Handbrake_03")
        replace_export(package, name, data)

    ball = "Hitch_Towball_GEN_VARIABLE"
    tow = export_bytes(package, ball)
    tow = tow.replace(mesh_tag("Hitch_Towball"), mesh_tag("SM_TowBall"), 1)
    visible = property_tag(package, "bHiddenInGame", "BoolProperty", b"", b"\x00")
    if hide not in tow:
        raise ValueError("Unexpected hidden Buffalo tow ball")
    tow = tow.replace(hide,visible,1)
    position = design.TOWBALL if angular else fit_to_buffalo((-264,0,85))
    set_vector(package,tow,"RelativeLocation",position)
    upsert_vector(package,tow,"RelativeRotation",(0,-90,0),"Rotator")
    upsert_vector(package,tow,"RelativeScale3D",(1.25,1.25,1.25))
    replace_export(package,ball,tow)
    replace_dependency(package,ball,"Hitch_Towball","SM_TowBall")
    joint = "Vehicle_Hitch_GEN_VARIABLE"
    data = export_bytes(package,joint)
    set_vector(package,data,"RelativeLocation",(0,-20.19,2.35))
    upsert_vector(package,data,"RelativeRotation",(0,90,0),"Rotator")
    replace_export(package,joint,data)

    pedal_template = "childPedalModule_GEN_VARIABLE_BP_CarPedalModule_C_CAT"
    pedals = {"GasMesh": "SM_Veh_Attach_Pedal_Long_03",
              "BrakeMesh": "SM_Veh_Attach_Pedal_Short_03", "ClutchMesh": "SM_Veh_Attach_Pedal_Short_03"}
    pedal_imports = []
    for mesh in dict.fromkeys(pedals.values()):
        path = f"/Game/_CARS/_Components/Pedals/{mesh}"
        pedal_imports.extend((("Package",CORE,path,None),("StaticMesh",ENGINE,mesh,path)))
    add_imports(package,pedal_imports,pedal_template)
    package.append_names(list(pedals))
    data = export_bytes(package,pedal_template)
    if data[:8] != package.fname("None"):
        raise ValueError("Unexpected Buffalo pedal template")
    pedal_tags = b"".join(property_tag(package,field,"ObjectProperty",pack("i",package.ref(mesh)))
                          for field,mesh in pedals.items())
    replace_export(package,pedal_template,pedal_tags+data)

    seat = "boxEnterLeft_GEN_VARIABLE"
    data = export_bytes(package, seat)
    location = fit_to_buffalo(fit_cabin((23.66,-45.18,96.5)))
    set_vector(package, data, "RelativeLocation", location)
    set_vector(package, data, "BoxExtent", (34,25,8))
    set_vector(package, data, "RelativeScale3D", (1,1,1))
    replace_export(package, seat, data)

    lid = export_bytes(package, TOOLBOX_COMPONENT)
    if lid[-16:-8] != none:
        raise ValueError("Unexpected SIERRA toolbox component")
    mesh = mesh_tag(TOOLBOX_LID) + panel_trace_settings(package, "toolbox")
    mesh += vector_tag(package, "RelativeLocation", toolbox_pivot)
    replace_export(package, TOOLBOX_COMPONENT, mesh+lid[-16:])
    replace_dependency(package, TOOLBOX_COMPONENT, "SM_Veh_Attach_Sun_Visor_01", TOOLBOX_LID)

    for component in ("meshMirror", "meshBox1",
                      *(f"SM_Veh_Attach_Filter_Box_{index:02d}" for index in range(1, 7))):
        clear_mesh(package, component+"_GEN_VARIABLE")
    patch_discovery(package)
    patch_exhaust(package, design.EXHAUST_OUTLETS if angular else LEGACY_EXHAUST_OUTLETS)
    return handling, tune_wheels(package)


def imported_asset(package, ref):
    if not -len(package.imports) <= ref < 0:
        raise ValueError("Expected an imported asset reference")
    at = unpack("i", package.header, 69)[0] + (-ref-1)*28
    kind = name_at(package, package.header, at+8)
    outer = unpack("i", package.header, at+16)[0]
    if not -len(package.imports) <= outer < 0:
        raise ValueError("The imported asset is missing its package path")
    # The package path is an FName. Its number distinguishes the three
    # cooked bumper meshes that share the same base name.
    outer_at = unpack("i", package.header, 69)[0] + (-outer-1)*28
    return name_at(package, package.header, outer_at+20), kind


def guard_metal_finish(mesh, mesh_name, overrides, item):
    _, materials = material_records(mesh, export_bytes(mesh, mesh_name))
    points, _, uvs, sections = read_lod(mesh, mesh_name)
    def area(face):
        a, b, c = (points[i] for i in face)
        normal = cross(tuple(y-x for x,y in zip(a,b)), tuple(y-x for x,y in zip(a,c)))
        return sum(value*value for value in normal)**.5

    candidates = []
    for slot, faces in sections:
        if not faces:
            continue
        ref = overrides[slot] if slot < len(overrides) else 0
        stock_ref = materials[slot][0]
        if not (ref or stock_ref):
            continue
        path, kind = imported_asset(item, ref) if ref else imported_asset(mesh, stock_ref)
        if "paint" in path.lower() or "glass" in path.lower():
            continue
        face = max(faces, key=area)
        swatch = tuple(640*sum(uvs[i][axis] for i in face)/3 for axis in range(2))
        candidates.append(("metal" in path.lower(), sum(map(area, faces)), path, kind, swatch))
    if not candidates:
        raise ValueError("No usable bumper material")
    _, _, path, kind, swatch = max(candidates)
    return (path, kind), swatch


def read_game_package(pak_path, package_path, relocated=False):
    paths = tuple(package_path+ext for ext in (".uasset", ".uexp"))
    assets = read_base_assets(pak_path, {}, paths)
    if all(path in assets for path in paths):
        return CookedBlueprint(*(assets[path] for path in paths))
    if relocated:
        # Cooked item imports can retain a package's former folder.
        names = {path.rsplit("/", 1)[-1].casefold() for path in paths}
        matches = read_base_assets(pak_path, {}, select=lambda path: (
            path.startswith(CONTENT + "/") and path.rsplit("/", 1)[-1].casefold() in names))
        pairs = {}
        for path, payload in matches.items():
            stem, ext = path.rsplit(".", 1)
            pairs.setdefault(stem, {})[ext.lower()] = payload
        complete = [pair for pair in pairs.values() if pair.keys() == {"uasset", "uexp"}]
        if len(complete) == 1:
            return CookedBlueprint(complete[0]["uasset"], complete[0]["uexp"])
        if len(complete) > 1:
            raise ValueError(f"Multiple cooked packages match {package_path}")
    raise ValueError(f"Missing package pair in the game archive for {package_path}")


def bumper_configuration(item, item_name):
    component_name = "StaticMesh_GEN_VARIABLE"
    default_name = f"Default__{item_name}_C"
    refs, materials = [], None
    for name, property_name in ((component_name, "StaticMesh"), (default_name, "MyMesh")):
        try:
            data = export_bytes(item, name)
        except ValueError:
            continue
        props, _ = property_list(item, data)
        mesh = props.get(property_name)
        if mesh and mesh.kind == "ObjectProperty" and mesh.end - mesh.value == 4:
            ref = unpack("i", data, mesh.value)[0]
            if ref < 0 and ref not in refs:
                refs.append(ref)
        values = props.get("OverrideMaterials")
        if values and values.kind == "ArrayProperty" and values.subtype == "ObjectProperty":
            count = unpack("i", data, values.value)[0]
            if count >= 0 and values.end - values.value == 4 + count*4:
                materials = unpack(f"{count}i", data, values.value+4)
    return refs, materials


def bumper_material(pak_path, item_path):
    overrides = ()
    material_owner = None
    visited = set()
    errors = []
    while item_path.casefold() not in visited:
        visited.add(item_path.casefold())
        item = read_game_package(pak_path, item_path, relocated=True)
        name = item_path.rsplit("/", 1)[-1]
        refs, materials = bumper_configuration(item, name)
        if material_owner is None and materials:
            overrides, material_owner = materials, item
        for ref in refs:
            try:
                mesh_path, kind = imported_asset(item, ref)
                if kind != "StaticMesh" or not mesh_path.startswith("/Game/"):
                    raise ValueError("Unexpected Front Bumper #2 mesh")
                mesh = read_game_package(pak_path, CONTENT + mesh_path[5:], relocated=True)
                return guard_metal_finish(mesh, item.imports[-ref-1], overrides, material_owner or item)
            except (KeyError, IndexError, ValueError, struct.error) as error:
                errors.append(str(error))

        # Mesh defaults may live on the item's parent Blueprint.
        if name + "_C" not in item.names:
            break
        record, _, _ = item.export_entry(name + "_C")
        parent = unpack("i", item.header, record + 4)[0]
        if parent >= 0:
            break
        parent_path, kind = imported_asset(item, parent)
        if kind != "BlueprintGeneratedClass" or not parent_path.startswith("/Game/"):
            break
        if "bumper" not in parent_path.casefold() and "guard" not in parent_path.casefold():
            break
        item_path = CONTENT + parent_path[5:]
    raise ValueError(errors[0] if errors else "No configured mesh was found on Front Bumper #2")


def front_guard_finish(pak_path):
    try:
        finish, swatch = bumper_material(pak_path, GUARD_2.removesuffix(".uasset"))
        print(f"Front Bumper #2 metal: {finish[0]}")
        return finish, swatch
    except (KeyError, IndexError, StopIteration, ValueError, struct.error) as error:
        print(f"Front Bumper #2 material could not be read ({error}). Using the stock metal swatch.")
        return (FARM_MATERIAL, "Material"), METAL


def shovel_item_path(path):
    folder, _, name = path.casefold().rpartition("/")
    stem, _, extension = name.rpartition(".")
    return ("/_items" in folder and extension in {"uasset", "uexp"} and
            any(part in stem for part in ("shovel", "spade")))


def shovel_mounts(tailgate, base):
    """Find the stock shovel sockets the tailgate donor may have brought with it."""
    candidates = set()
    for path in sorted(base):
        if not path.endswith(".uasset") or not shovel_item_path(path):
            continue
        stem = path[:-7]
        if stem+".uexp" not in base:
            continue
        item = CookedBlueprint(base[path], base[stem+".uexp"])
        name = f"Default__{stem.rsplit('/', 1)[1]}_C"
        if name not in item.names:
            continue
        defaults = export_bytes(item, name)
        props = property_list(item, defaults)[0]
        allowed = props.get("CanAttachTo_Sockets")
        target = props.get("ToSocket")
        if allowed and allowed.subtype == "NameProperty":
            candidates.update(name_at(item, defaults, at) for at in range(allowed.value+4, allowed.end, 8))
        if target and target.kind == "NameProperty":
            candidates.add(name_at(item, defaults, target.value))
    reserved = {*AngularBody.SOCKETS, "socTrunkDoor", "None"}
    relocated = {}
    for name, _, data in sockets(tailgate):
        if name in reserved or not (name in candidates or any(word in name.casefold() for word in ("shovel", "spade"))):
            continue
        rotation = property_list(tailgate, data)[0].get("RelativeRotation")
        relocated[name] = unpack("3f", data, rotation.value) if rotation else (0, 0, 0)
    # Preserve the orientation of native aliases already designed for a
    # vertical tailgate. The canonical socket has its own face alignment.
    mounts = {**relocated, AngularBody.SHOVEL_SOCKET: AngularBody.SHOVEL_ROTATION}
    if relocated:
        print("Moved stock shovel sockets from the SIERRA tailgate to the toolbox: "+", ".join(relocated))
    return mounts, relocated


def configure_shovel_items(base, relocated=()):
    """Advertise the SIERRA socket on any attachable shovel shipped by the game."""
    files = {}
    for path in sorted(base):
        if not path.endswith(".uasset") or not shovel_item_path(path):
            continue
        stem = path[:-len(".uasset")]
        if stem+".uexp" not in base:
            continue
        item = CookedBlueprint(base[path], base[stem+".uexp"])
        name = f"Default__{stem.rsplit('/', 1)[1]}_C"
        if name not in item.names:
            continue
        defaults = export_bytes(item, name)
        properties, _ = property_list(item, defaults)
        sockets = properties.get("CanAttachTo_Sockets")
        targets = properties.get("CanAttachToItems")
        if not sockets or not targets:
            continue
        sockets = typed(properties, "CanAttachTo_Sockets", "ArrayProperty", "NameProperty")
        targets = typed(properties, "CanAttachToItems", "ArrayProperty", "ObjectProperty")
        socket_count = unpack("i", defaults, sockets.value)[0]
        target_count = unpack("i", defaults, targets.value)[0]
        if sockets.end-sockets.value != 4+socket_count*8 or targets.end-targets.value != 4+target_count*4:
            raise ValueError(f"Unexpected attachment lists on {name}")
        item.append_names([AngularBody.SHOVEL_SOCKET, "ToSocket", "NameProperty"])
        vehicle_imports = []
        for vehicle_path in ("/Game"+BASE_VEHICLE.removeprefix(CONTENT), VEHICLE_PATH, SIERRA99_PATH):
            vehicle_name = vehicle_path.rsplit("/", 1)[-1]+"_C"
            vehicle_imports.extend((("Package", CORE, vehicle_path, None),
                                    ("BlueprintGeneratedClass", ENGINE, vehicle_name, vehicle_path)))
        vehicle_refs = add_imports(item, vehicle_imports)[1::2]
        socket_name = item.fname(AngularBody.SHOVEL_SOCKET)
        allowed_sockets = [bytes(defaults[at:at+8]) for at in range(sockets.value+4, sockets.end, 8)]
        allowed_targets = [ref for ref, in struct.iter_unpack("<i", defaults[targets.value+4:targets.end])]
        already_relocated = any(name_at(item, defaults, at) in relocated
                                for at in range(sockets.value+4, sockets.end, 8))
        if socket_name not in allowed_sockets and not already_relocated:
            allowed_sockets.append(socket_name)
        allowed_targets.extend(ref for ref in vehicle_refs if ref not in allowed_targets)
        settings = property_tag(item, "CanAttachTo_Sockets", "ArrayProperty",
                                pack("i", len(allowed_sockets))+b"".join(allowed_sockets),
                                item.fname("NameProperty"))
        settings += property_tag(item, "CanAttachToItems", "ArrayProperty",
                                 pack(f"{len(allowed_targets)+1}i", len(allowed_targets), *allowed_targets),
                                 item.fname("ObjectProperty"))
        default_socket = properties.get("ToSocket")
        if default_socket is None or defaults[default_socket.value:default_socket.end] == item.fname("None"):
            settings += property_tag(item, "ToSocket", "NameProperty", socket_name)
        upsert_properties(item, defaults, settings)
        replace_export(item, name, defaults)
        files[path], files[stem+".uexp"] = item.header, item.exports
        print(f"Enabled toolbox shovel attachment for {stem.rsplit('/', 1)[1]}.")
    return files


def build(game, destination, install=False):
    print("Building the Original GMT400-style SIERRA '98 and GMT800-style SIERRA '99.")
    pak_dir = game / PROJECT / "Content" / "Paks"
    base_pak = pak_dir / f"{PROJECT}-WindowsNoEditor.pak"
    base = read_base_assets(base_pak, SOURCE_HASHES, select=shovel_item_path)
    metal, swatch = front_guard_finish(base_pak)
    print("Toolbox audio uses the stock Buffalo door cue for both movements.")
    badger = {name: read_lod(CookedBlueprint(*(base[CONTENT+BADGER_FOLDER[5:]+name+ext]
                                              for ext in (".uasset",".uexp"))), name)
              for name in BADGER_MESHES}
    badger_body = CookedBlueprint(*(base[BADGER_BODY_PATH+ext] for ext in (".uasset", ".uexp")))
    _, materials = material_records(badger_body, export_bytes(badger_body, BADGER_BODY))
    glass_material = imported_asset(badger_body, materials[BADGER_GLASS_SLOT][0])
    folder, _, stock_tailgate_mesh, _ = PANEL_DONORS["tailgate"]
    tailgate_mesh_path = CONTENT+folder[5:]+"/"+stock_tailgate_mesh
    tailgate_mesh = CookedBlueprint(*(base[tailgate_mesh_path+ext] for ext in (".uasset", ".uexp")))
    toolbox_mounts, relocated_shovel_sockets = shovel_mounts(tailgate_mesh, base)
    trailer = pak_dir / "UnderTheSand_TrailerCarryover_v0.1.0_1_P.pak"
    if trailer.is_file():
        base.update(read_patch_assets(trailer, TRAILER_HASHES))
    factory = CookedBlueprint(base[BASE_VEHICLE+".uasset"], base[BASE_VEHICLE+".uexp"])
    factory_entry = patch_factory(factory, AngularBody.REAR_LAMPS, GMT800Body.REAR_LAMPS)
    files = {BASE_VEHICLE+".uasset": factory.header, BASE_VEHICLE+".uexp": factory.exports}
    shovel_files = configure_shovel_items(base, relocated_shovel_sockets)
    if not shovel_files:
        print("No compatible stock shovel found. The toolboxes have socShovel mounts for compatible items.")
    files.update(shovel_files)
    handling = []
    badger_vehicle = CookedBlueprint(base[BADGER+".uasset"], base[BADGER+".uexp"])

    def add(source, dest, patch, rename_for_99=False):
        asset = CookedBlueprint(base[source+".uasset"], base[source+".uexp"])
        patch(asset)
        if rename_for_99:
            for old, new in SIERRA99_NAMES.items():
                rename_asset(asset, old, new)
            dest = sierra99_name(dest)
        files[dest+".uasset"], files[dest+".uexp"] = asset.header, asset.exports

    passenger = f"{PANEL_FOLDER}/{PANEL_NAMES['right'][0]}"
    glass_maps = ((VEHICLE_PATH, FITTED_GLASS_PATH), (SIERRA99_PATH, sierra99_name(FITTED_GLASS_PATH)))
    for source, dest, patch in (
        (WORLD_VEHICLE_SPAWNER, WORLD_VEHICLE_SPAWNER, patch_world_vehicle_pool),
        (LEVEL, LEVEL, patch_return_home),
        (HERO, HERO, lambda p: patch_hotkey(p, factory_entry, (passenger, sierra99_name(passenger)))),
        (PAINT_COMPONENT, PAINT_COMPONENT, patch_painting),
        (PRIMER_ITEM, PRIMER_ITEM, patch_primer),
        (GLASS_PARENT, GLASS_PARENT, lambda p: patch_windshield_item(p, glass_maps)),
        (WHEEL_PARENT, WHEEL_PARENT, lambda p: patch_wheel_hub(p, WHEEL_TARGET_PATH)),
        (BADGER_BODY_PATH, CONTENT+WHEEL_TARGET_PATH[5:], patch_wheel_query_mesh),
        (f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_FUEL}", f"{CONTENT}{FUEL_FOLDER[5:]}/{SIERRA_FUEL}", patch_fuel_cap),
        (f"{CONTENT}{FUEL_FOLDER[5:]}/{STOCK_CAP}", f"{CONTENT}{FUEL_FOLDER[5:]}/{SIERRA_CAP}", patch_fuel_mesh),
    ):
        add(source, dest, patch)

    for design in (AngularBody, GMT800Body):
        is_99 = design is GMT800Body
        parts = AngularBody.read_body(badger, SHELL_SCALE, SHELL_OFFSET, swatch,
                                      body_file=design.BODY_FILE, body_hash=design.BODY_HASH,
                                      fuel_cap=design.FUEL_CAP)
        geometry = {}
        for part, mesh in parts.items():
            if part == "windshield":
                continue
            points, normals, *rest = mesh.geometry(fit_to_buffalo, SHELL_SCALE)
            origin = design.HINGES.get(part, (0, 0, 0))
            local = [tuple(value-shift for value, shift in zip(point, origin)) for point in points]
            geometry[part] = (local, normals, *rest)
        glass_geometry = windshield_geometry(parts["windshield"], True, design=design)

        def patch_sierra(asset):
            handling.extend(patch_vehicle(asset, badger_vehicle, True, design=design))

        for source, dest, patch in (
            (STOCK_GLASS_PATH, CONTENT+FITTED_GLASS_PATH[5:],
             lambda p: patch_windshield_mesh(p, glass_geometry, glass_material, True, design=design)),
            (BADGER_BODY_PATH, CONTENT+TOOLBOX_LID_PATH[5:],
             lambda p: patch_toolbox_lid(p, geometry["toolbox"], metal, True, design=design)),
            (BUFFALO, SIERRA, patch_sierra),
            (STOCK_CHASSIS, SIERRA_CHASSIS, lambda p: patch_chassis(
                p, badger_body, True, design=design, shovel_sockets=toolbox_mounts)),
            (BADGER_BODY_PATH, SIERRA_MESH,
             lambda p: patch_mesh(p, geometry["body"], BADGER_BODY, MODEL,
                                  f"/Game/PolygonFarm/Meshes/Props/{MODEL}", metal)),
        ):
            add(source, dest, patch, is_99)
        for key, (folder, old_item, old_mesh, _) in PANEL_DONORS.items():
            old_path = CONTENT+folder.removeprefix("/Game")
            item, mesh = PANEL_NAMES[key]
            new_path = CONTENT+PANEL_FOLDER.removeprefix("/Game")
            add(f"{old_path}/{old_item}", f"{new_path}/{item}", lambda p: patch_panel_item(p, key), is_99)
            add(f"{old_path}/{old_mesh}", f"{new_path}/{mesh}",
                lambda p: patch_panel_mesh(p, key, geometry[key], glass_material, True, design=design,
                                           shovel_sockets=relocated_shovel_sockets), is_99)

    write_pak(destination, make_patch_pak(files), install, compatible_releases=COMPATIBLE_RELEASES)
    print(*handling, sep="\n")


def collect_assets(game, output):
    """Collect the stock cooked packages needed to inspect SIERRA integration."""
    required = {path + ext: SOURCE_HASHES[path + ext]
                for path in (BASE_VEHICLE, BUFFALO, BADGER, BADGER_BODY_PATH, STOCK_CHASSIS)
                for ext in (".uasset", ".uexp")}

    def relevant(path):
        if shovel_item_path(path):
            return True
        path = path.lower()
        if not path.endswith((".uasset", ".uexp")):
            return False
        folder, name = path.rsplit("/", 1)
        if "/_items/bumpers/front" in folder or any(term in name for term in ("bumper", "frontguard")):
            return True
        if "/_items/doors" in folder:
            return name.startswith(("_item_cardoor_parent.", "item_cartrunkdoor_farmer."))
        if "/painting" in folder:
            return name.startswith(("comp_", "mat_", "mi_", "item_"))
        if name.startswith(("mat_", "mi_")) and "/_cars/" in folder:
            return any(part in name for part in ("light", "lamp", "blink", "brake", "reverse", "backdrive"))
        return (("/_items/" in folder or "/_cars/_components/" in folder)
                and name.startswith(("item_", "_item_", "bp_"))
                and (any(part in name or part in folder for part in ("engine", "radiat", "filter"))
                     or "_oil" in name))

    base_pak = game / PROJECT / "Content" / "Paks" / f"{PROJECT}-WindowsNoEditor.pak"
    assets = read_base_assets(base_pak, required, select=relevant)
    destination = output / "SIERRA_Asset_Diagnostics.zip"
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in sorted(assets.items()):
            archive.writestr(path, data)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--collect-assets", action="store_true", help="Export stock assets for SIERRA diagnostics")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    output = args.game / PROJECT / "Content" / "Paks" if args.install else args.output
    destination = output / PAK_NAME
    try:
        if args.collect_assets:
            print(f"Created {collect_assets(args.game, args.output).resolve()}")
            return
        build(args.game, destination, args.install)
    except (OSError, ValueError, struct.error, zlib.error, zipfile.BadZipFile) as error:
        parser.exit(1, f"SIERRA build failed: {error}\n")
    print(f"Built {destination.resolve()}")


if __name__ == "__main__":
    main()
