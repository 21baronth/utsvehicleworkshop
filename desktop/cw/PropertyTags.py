from dataclasses import dataclass
from .PakKit import unpack
TAG_INFO = {"StructProperty":24,"BoolProperty":1,"ByteProperty":8,"EnumProperty":8,"ArrayProperty":8,"SetProperty":8,"MapProperty":16}

@dataclass(frozen=True)
class Tag:
    name: str
    kind: str
    subtype: str
    start: int
    value: int
    end: int

def name_at(package, data, offset):
    index, number = unpack('ii', data, offset)
    if not 0 <= index < len(package.names) or number < 0:
        raise ValueError('Invalid cooked handling property name')
    name = package.names[index]
    return f'{name}_{number - 1}' if number else name

def property_at(package, data, start, limit):
    name = name_at(package, data, start)
    if name == 'None':
        return None
    kind = name_at(package, data, start + 8)
    size, index = unpack('ii', data, start + 16)
    info = start + 24
    guid_at = info + TAG_INFO.get(kind, 0)
    has_guid = data[guid_at]
    value = guid_at + 1 + 16 * has_guid
    end = value + size
    if not kind.endswith('Property') or min(size, index) < 0 or has_guid > 1 or (end > limit):
        raise ValueError(f'Invalid cooked handling property {name}')
    subtype = name_at(package, data, info) if kind in ('StructProperty', 'ArrayProperty') else ''
    return Tag(name, kind, subtype, start, value, end)

def property_list(package, data, start=0, limit=None):
    limit = len(data) if limit is None else limit
    fields = {}
    while start + 8 <= limit:
        tag = property_at(package, data, start, limit)
        if tag is None:
            return (fields, start)
        if tag.name in fields:
            raise ValueError(f'Ambiguous cooked handling property {tag.name}')
        fields[tag.name] = tag
        start = tag.end
    raise ValueError('Missing cooked handling property terminator')
