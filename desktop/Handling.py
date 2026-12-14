"""Tune the SIERRA's cooked vehicle defaults using its Buffalo donor values."""

from dataclasses import dataclass
from math import hypot, isfinite
import struct

from PakKit import EXPORT_RECORD_SIZE, unpack
from VehicleEdits import export_bytes, replace_export


STEERING_FACTORS = (1.00, 0.98, 0.88, 0.82)
CENTER_OF_MASS_DROP = 5.0  # cm, with the donor's fore/aft load distribution
AXLE_FACTORS = {"F": (0.94, 1.08), "R": (0.90, 1.06)}
CORNER_NAMES = {"FL": "FrontLeft", "FR": "FrontRight", "RL": "RearLeft", "RR": "RearRight"}
WHEEL_CLASSES = ("Vehicle_Wheel_C", "Vehicle_Wheel")

WHEEL_SUSPENSION_FIELDS = ("SpringStrength", "ShockAbsorption")
TAG_INFO = {"StructProperty": 24, "BoolProperty": 1, "ByteProperty": 8,
            "EnumProperty": 8, "ArrayProperty": 8, "SetProperty": 8, "MapProperty": 16}
RICH_CURVE_KEY = struct.Struct("<BBB6f")


@dataclass(frozen=True)
class Tag:
    name: str
    kind: str
    subtype: str
    start: int
    value: int
    end: int


def name_at(package, data, offset):
    index, number = unpack("ii", data, offset)
    if not 0 <= index < len(package.names) or number < 0:
        raise ValueError("Invalid cooked handling property name")
    name = package.names[index]
    return f"{name}_{number - 1}" if number else name


def property_at(package, data, start, limit):
    name = name_at(package, data, start)
    if name == "None":
        return None
    kind = name_at(package, data, start + 8)
    size, index = unpack("ii", data, start + 16)
    info = start + 24
    guid_at = info + TAG_INFO.get(kind, 0)
    has_guid = data[guid_at]
    value = guid_at + 1 + 16 * has_guid
    end = value + size
    if not kind.endswith("Property") or min(size, index) < 0 or has_guid > 1 or end > limit:
        raise ValueError(f"Invalid cooked handling property {name}")
    subtype = name_at(package, data, info) if kind in ("StructProperty", "ArrayProperty") else ""
    return Tag(name, kind, subtype, start, value, end)


def property_list(package, data, start=0, limit=None):
    limit = len(data) if limit is None else limit
    fields = {}
    while start + 8 <= limit:
        tag = property_at(package, data, start, limit)
        if tag is None:
            return fields, start
        if tag.name in fields:
            raise ValueError(f"Ambiguous cooked handling property {tag.name}")
        fields[tag.name] = tag
        start = tag.end
    raise ValueError("Missing cooked handling property terminator")


def typed(tags, name, kind, subtype=""):
    tag = tags.get(name)
    if tag is None or (tag.kind, tag.subtype) != (kind, subtype):
        raise ValueError(f"Unexpected cooked layout for {name}")
    return tag


def tune_steering(package, data, curve):
    runtime, _ = property_list(package, data, curve.value, curve.end)
    external = runtime.get("ExternalCurve")
    if external and (external.kind != "ObjectProperty" or external.end - external.value != 4
                     or unpack("i", data, external.value)[0]):
        raise ValueError("The Buffalo steering curve uses an external asset")
    editor = typed(runtime, "EditorCurveData", "StructProperty", "RichCurve")
    rich, _ = property_list(package, data, editor.value, editor.end)
    keys = typed(rich, "Keys", "ArrayProperty", "StructProperty")
    count = unpack("i", data, keys.value)[0]
    inner = property_at(package, data, keys.value + 4, keys.end)
    if (count != len(STEERING_FACTORS) or inner is None
            or (inner.kind, inner.subtype) != ("StructProperty", "RichCurveKey")
            or inner.end != keys.end or inner.end - inner.value != count * RICH_CURVE_KEY.size):
        raise ValueError("Unexpected Buffalo steering key layout")

    stock = list(RICH_CURVE_KEY.iter_unpack(data[inner.value:inner.end]))
    speeds = [key[3] for key in stock]
    values = [key[4] for key in stock]
    if (any(a >= b for a, b in zip(speeds, speeds[1:]))
            or any(not isfinite(v) for key in stock for v in key[3:])
            or any(not 0 < v <= 1.001 for v in values)
            or any(key[0] > 2 or key[2] > 3 for key in stock)):
        raise ValueError("Unexpected Buffalo steering curve values")

    # Keep the stock speed knots and interpolation modes. Scale the cubic
    # handles per segment so the revised curve stays smooth between the knots.
    adjusted = [value * factor for value, factor in zip(values, STEERING_FACTORS)]
    for i, key in enumerate(stock):
        mode, tangent_mode, weight_mode, speed, _, arrive, arrive_weight, leave, leave_weight = key
        tangents = []
        for j, tangent, weight, flag in ((i-1, arrive, arrive_weight, 1), (i+1, leave, leave_weight, 2)):
            if 0 <= j < count:
                old_delta = values[j] - values[i]
                ratio = (adjusted[j] - adjusted[i]) / old_delta if abs(old_delta) > 1e-5 else 0.0
                original = tangent
                tangent *= ratio
                if weight_mode & flag:
                    weight *= hypot(1, tangent) / hypot(1, original)
            tangents.extend((tangent, weight))
        RICH_CURVE_KEY.pack_into(data, inner.value + i * RICH_CURVE_KEY.size,
                                 mode, tangent_mode, weight_mode, speed, adjusted[i], *tangents)
    return ", ".join(f"{a:.3f}->{b:.3f}" for a, b in zip(values, adjusted))


def tune_vehicle_defaults(package, data):
    fields, _ = property_list(package, data)
    center = typed(fields, "CenterOfMass", "StructProperty", "Vector")
    if center.end - center.value != 12:
        raise ValueError("Unexpected Buffalo center-of-mass layout")
    x, y, z = unpack("fff", data, center.value)
    if not all(isfinite(v) for v in (x, y, z)) or z <= CENTER_OF_MASS_DROP:
        raise ValueError("Unexpected Buffalo center of mass")
    curve = typed(fields, "SteeringCurve", "StructProperty", "RuntimeFloatCurve")
    steering = tune_steering(package, data, curve)
    struct.pack_into("<f", data, center.value + 8, z - CENTER_OF_MASS_DROP)
    return f"SIERRA steering gains {steering}. Center of mass lowered {CENTER_OF_MASS_DROP:g} cm."


def wheel_templates(package):
    names = {}
    for i in range(package.export_count):
        record = package.export_offset + EXPORT_RECORD_SIZE * i
        class_ref = unpack("i", package.header, record)[0]
        if class_ref >= 0 or package.imports[-class_ref - 1] not in WHEEL_CLASSES:
            continue
        name = name_at(package, package.header, record + 16)
        label = name.casefold().removesuffix("_gen_variable").replace("_", "")
        matching = [corner for corner, long_name in CORNER_NAMES.items()
                    if label.endswith((f"wheel{corner.casefold()}", long_name.casefold(), f"{long_name.casefold()}wheel"))]
        if len(matching) == 1:
            corner = matching[0]
            if corner in names or name not in package.names:
                raise ValueError(f"Ambiguous wheel template for {corner}")
            names[corner] = name
    if names.keys() != CORNER_NAMES.keys():
        raise ValueError("could not identify all four Buffalo wheel templates")
    return names


def tune_wheels(package):
    """Tune the explicit Buffalo wheel overrides as one operation."""
    revisions = {}
    try:
        for corner, name in wheel_templates(package).items():
            data = export_bytes(package, name)
            fields, _ = property_list(package, data)
            for setting, factor in zip(WHEEL_SUSPENSION_FIELDS, AXLE_FACTORS[corner[0]]):
                tag = fields.get(setting)
                if tag is None or tag.kind != "FloatProperty" or tag.end - tag.value != 4:
                    raise ValueError(f"unexpected {corner} {setting} layout")
                value = unpack("f", data, tag.value)[0]
                if not isfinite(value) or value <= 0:
                    raise ValueError(f"invalid {corner} {setting} value")
                struct.pack_into("<f", data, tag.value, value * factor)
            revisions[name] = data
    except (ValueError, IndexError, struct.error) as error:
        return f"SIERRA suspension kept at Buffalo settings: {error}."
    for name, data in revisions.items():
        replace_export(package, name, data)
    return "SIERRA suspension applied. Springs front -6%, rear -10%. Damping front +8%, rear +6%."
