"""The game's shovel mounts to the moving main hatch, not the car body."""
from math import isfinite
from struct import pack_into

from assembly import mesh_box
from Build_SIERRA import sockets, read_vector, property_list, remove_mesh_sockets
from fitting import package

NAME = 'socShovel'
HINGE = 'socTrunkDoor'
MESH = 'SM_Car_Hamster_DoorTrunk'


def stock(files):
    if not hasattr(files, 'shovel_mount'):
        pkg = package(files, MESH)[1]
        data = next(d for name, _, d in sockets(pkg) if name == NAME)
        files.shovel_mount = (read_vector(pkg, data, 'RelativeLocation'),
                              read_vector(pkg, data, 'RelativeRotation', 'Rotator'),
                              read_vector(pkg, data, 'RelativeScale') or (1, 1, 1))
    return files.shovel_mount


def estimate(files, panel):
    """Hatch-local transform, cached with the same closed mesh as the editor."""
    loc, rot, scale = stock(files)
    if not panel:
        return loc, rot
    cached = getattr(files, 'shovel_estimate', None)
    if cached and cached[0] is panel:
        return cached[1]
    (rear, front), (left, right), (low, high) = mesh_box(panel)
    # The long shovel runs along local +Z from its end pivot. Center it
    # across Y, outside the rear skin of a gate or above a flat deck.
    y = (left + right) / 2 - 75 * scale[2]
    clearance = 7 * scale[1] + 1
    if high - low >= front - rear:
        result = ((rear - clearance, y, (low + high) / 2), (90, 0, 90))
    else:
        result = (((rear + front) / 2, y, high + clearance), (0, 0, 90))
    files.shovel_estimate = panel, result
    return result


def sync(files, groups, settings, reset=False):
    """Keep the editor marker in vehicle space as the panel is moved or refitted."""
    points = settings['sockets']
    if HINGE not in points:
        return
    omitted = NAME in settings.get('omittedSockets', ()) or 'DoorTrunk' in settings.get('disabledPanels', ())
    local, angles = estimate(files, groups.get('DoorTrunk'))
    target = [round(a + b, 5) for a, b in zip(points[HINGE], local)]
    rotations = settings.setdefault('rotations', {})
    previous = settings.get('shovelFrame')
    if omitted:
        previous = None  # Freeze the saved placement while the mount is off.
    if reset or NAME not in points:
        points[NAME] = target[:]
    elif previous and previous[0] != target:
        # Preserve a hand-positioned offset, including after reopening a project.
        points[NAME] = [v + (a - b) for v, a, b in zip(points[NAME], target, previous[0])]
    if reset or NAME not in rotations or (previous and rotations[NAME] == previous[1]):
        rotations[NAME] = list(angles)
    settings['shovelFrame'] = [target, list(angles)]


def apply(pkg, settings, omit):
    """Edit the existing socket in place. Never change the shared shovel item."""
    if omit:
        if remove_mesh_sockets(pkg, MESH, {NAME}) != {NAME}:
            raise ValueError('Missing shovel attachment on the main hatch')
        return
    points = settings.get('sockets', {})
    if NAME not in points:
        return  # A pre-socket project compiled directly keeps the donor transform.
    if HINGE not in points:
        raise ValueError('The shovel needs a main hatch or tailgate hinge')
    local = [a - b for a, b in zip(points[NAME], points[HINGE])]
    angles = settings.get('rotations', {}).get(NAME)
    start, data = next((start, d) for name, start, d in sockets(pkg) if name == NAME)
    tags = property_list(pkg, data)[0]
    for key, values in [('RelativeLocation', local), ('RelativeRotation', angles)]:
        if values is None:
            continue
        if len(values) != 3 or not all(isfinite(v) for v in values):
            raise ValueError('Use three finite values for the shovel position and rotation')
        pack_into('<fff', pkg.exports, start + tags[key].value, *values)
