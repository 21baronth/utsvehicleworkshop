"""Vehicle Book v1 data format. Standard library only. Safe to copy into a PAK builder."""
import json
import re

ROOT = 'UnderTheSandREDUX/Content/'
DIRECTORY = ROOT + 'VehicleBook/'
MAX_BYTES = 4096
IDENTIFIER = re.compile(r'[a-z0-9][a-z0-9_-]*(?:\.[a-z0-9][a-z0-9_-]*)+')
CLASS_PATH = re.compile(r'/Game/(?:[a-zA-Z0-9_-]+/)+([a-zA-Z0-9_-]+)\.\1_C')


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _label(value, limit, field):
    _check(isinstance(value, str) and 1 <= len(value) <= limit and value.strip() == value
           and value.isprintable(), f'{field} must be 1 to {limit} printable characters')
    return value


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _check(key not in result, f'Duplicate key {key}')
        result[key] = value
    return result


def parse_registration(path, data):
    """Validate JSON and return the normalized record plus its cooked asset stem."""
    _check(0 < len(data) <= MAX_BYTES, 'Registration exceeds 4096 bytes or is empty')
    try:
        obj = json.loads(data.decode('utf-8-sig'), object_pairs_hook=_unique)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError('Expected a short UTF-8 JSON object') from exc
    _check(type(obj) is dict and type(obj.get('schema')) is int and obj['schema'] == 1,
           'Expected schema 1')
    _check(obj.keys() <= {'schema','id','name','author','version','spawn','discoverable'},
           'Unknown registration field')
    uid = _label(obj.get('id'), 64, 'id')
    _check(IDENTIFIER.fullmatch(uid) and path == DIRECTORY + uid + '.json',
           'Use a lowercase creator.model id and a matching filename')
    _label(obj.get('name'), 40, 'name')
    for key, limit in [('author', 36), ('version', 16)]:
        if key in obj:
            _label(obj[key], limit, key)
    spawn = obj.get('spawn')
    _check(type(spawn) is dict and spawn.keys() <= {'class','profile','distance_cm'},
           'Expected a spawn object with class, profile and optional distance_cm')
    profile = spawn.get('profile')
    _check(profile in ('vehicle', 'trailer'), 'Expected vehicle or trailer profile')
    cls = _label(spawn.get('class'), 240, 'spawn.class')
    _check(CLASS_PATH.fullmatch(cls), 'Expected /Game/folder/Asset.Asset_C')
    distance = spawn.setdefault('distance_cm', 950)
    _check(type(distance) is int and 950 <= distance <= 2000,
           'distance_cm must be an integer between 950 and 2000')
    eligible = obj.setdefault('discoverable', profile == 'vehicle')
    _check(type(eligible) is bool and not (eligible and profile == 'trailer'),
           'discoverable must be boolean and trailers cannot be discovered')
    return obj, ROOT + cls[6:].split('.')[0]


def native_entries(record):
    """Compile a normalized v1 registration into a uniquely named runtime table."""
    from native_table import make_table
    spawn = record['spawn']
    mode = 'trailer' if spawn['profile'] == 'trailer' else (
        'vehicle' if record['discoverable'] else 'spawnonly')
    credit = '  /  '.join(record[k] for k in ('author', 'version') if k in record)
    return make_table('VB' + record['id'].encode('ascii').hex(), {
        'Schema': '1', 'Title': record['name'], 'Credit': credit,
        'Class': spawn['class'], 'Mode': mode, 'Distance': str(spawn['distance_cm'])})


def register_vehicle(entries, *, uid, name, class_path, author=None, version=None,
                     profile='vehicle', distance_cm=950, discoverable=None):
    """Add one v1 entry to a path -> bytes map immediately before packing."""
    obj = {'schema': 1, 'id': uid, 'name': name,
           'spawn': {'profile': profile, 'class': class_path, 'distance_cm': distance_cm}}
    for field, value in [('author', author), ('version', version), ('discoverable', discoverable)]:
        if value is not None:
            obj[field] = value
    path = DIRECTORY + uid + '.json'
    data = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    record, stem = parse_registration(path, data)
    _check(path not in entries, 'Registration id already used')
    for suffix in ('.uasset', '.uexp'):
        _check(stem + suffix in entries, 'Missing vehicle in this PAK: ' + stem + suffix)
    native = native_entries(record)
    _check(entries.keys().isdisjoint(native), 'Registration asset already used')
    entries.update(native)
    entries[path] = data
    return path


def register_workshop(entries, uid, settings):
    """Always emit the legacy JSON and native table for a Workshop vehicle."""
    _check(re.fullmatch(r'VW[A-Z0-9]{6,16}', uid), 'Invalid Workshop vehicle id')
    metadata = settings.get('vehicleBook', {})
    _check(isinstance(metadata, dict), 'Invalid Vehicle Book options')
    def text(key):
        value = metadata.get(key, '')
        _check(isinstance(value, str), 'Invalid Vehicle Book ' + key)
        return value.strip()
    badge = (settings.get('interior') or {}).get('name')
    title = text('name') or ' '.join(str(badge or '').split())[:40].strip() or uid
    return register_vehicle(entries, uid='workshop.' + uid.lower(), name=title,
        class_path=f'/Game/_CARS/{uid}/CAR_{uid}.CAR_{uid}_C',
        author=text('author') or None, version=text('version') or None,
        distance_cm=metadata.get('distance_cm', 950),
        discoverable=metadata.get('discoverable', True))



if __name__ == '__main__':
    from pathlib import Path
    import argparse
    ap = argparse.ArgumentParser(description="Check Vehicle Book registration JSON before packing")
    ap.add_argument('files', nargs='+', type=Path)
    ap.add_argument('--emit', type=Path, help='Write JSON and cooked registration under a PAK staging root')
    args = ap.parse_args()
    for f in args.files:
        try:
            with f.open('rb') as stream:
                raw = stream.read(MAX_BYTES + 1)
                entry, asset = parse_registration(DIRECTORY + f.name, raw)
            files = {DIRECTORY + f.name: raw, **native_entries(entry)}
            if args.emit:
                for name, data in files.items():
                    dest = args.emit / name
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    dest.write_bytes(data)
            print(f"Valid {entry['id']} ({entry['spawn']['profile']}). Include these five entries")
            print(*files, asset + '.uasset', asset + '.uexp', sep='\n')
        except (OSError, ValueError) as exc:
            ap.error(f'{f.name} - {exc}')
