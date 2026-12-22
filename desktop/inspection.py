"""Vehicle-local interaction guides and inspection, shared by Windows and Pyodide."""
from math import dist, isfinite, sqrt
from assembly import mesh_box
from Build_SIERRA import read_vector
from cw.collision_core import quaternion, rotate, shape_points
from fitting import BAY, cabin_layout, inactive_doors
from workshop import export_bytes, package
import cabin_fit as cf
import mount_fit
import placement

FUEL = 'socFuelCap'
GLASS = 'socWindshield'
CHECKS = ['Socket positions', 'Driver and controls', 'Entry, exit and fuel access',
          'Windshield fit', 'Panel movement and equipment spacing']


def validate_points(s):
    for key, point in s.get('sockets', {}).items():
        if (not isinstance(point, (tuple, list)) or len(point) != 3 or
                any(type(n) not in (int, float) or not isfinite(n) for n in point)):
            raise ValueError('Invalid XYZ coordinates for '+key+'. Restore three finite numbers.')


def excess(point, box):
    return max(max(a-x, x-b, 0) for x, (a,b) in zip(point, box))


def zones(files, groups, s):
    """Read the real interaction sizes. Positions use the same function as compile_car."""
    car = package(files, 'CAR_Hamster')[1]
    pins = s['sockets']
    driver = pins[cf.DRIVER]
    from fitting import right_entry
    moves = mount_fit.access(car, groups, s, driver, cf.stock(files)[cf.DRIVER])
    result = []
    for name, label, color in [('boxEnterLeft','Enter','#65e8c1'),
                               ('boxExitLeft','Exit','#ffc066'),
                               ('arrExitPosition','Landing','#82c6ff')]:
        data = export_bytes(car, name+'_GEN_VARIABLE')
        center = moves.get(name) or read_vector(car, data, 'RelativeLocation')
        if name == 'arrExitPosition':
            # Arrow has no collision shape. The ring marks its actual ground position.
            result.append(dict(label=label, center=center, color=color, radius=26))
            continue
        extent = read_vector(car, data, 'BoxExtent') or (32,32,32)
        scale = read_vector(car, data, 'RelativeScale3D') or (1,1,1)
        result.append(dict(label=label, center=center, color=color, right=right_entry(s),
                           half=[abs(x*y) for x,y in zip(extent, scale)]))
    if FUEL in pins:
        result.append(dict(label='Fuel clearance', center=pins[FUEL], color='#e2a5ff',
                           half=[14 if s.get('fuelCap')=='Pickup' else 12,5,12]))
    return result


def quick(files, groups, orig, s, anchors, cache=None, layout=None):
    """Cheap checks while editing. Cache mesh bounds separately from moving sockets."""
    pins = s['sockets']
    body = groups.get('Body', orig['Body'])
    if cache is not None and getattr(cache,'_fit_body',None) is body:
        box = cache._fit_bounds
    else:
        box = mesh_box(body)
        if cache is not None:
            cache._fit_body, cache._fit_bounds = body, box
    issues = []
    for key, title, _, _ in placement.steps(s, anchors):
        # The shovel is local to its moving parent.
        if key == placement.shovel.NAME:
            continue
        gap = excess(pins[key], box)
        if gap > (10 if key in placement.CABIN else 22):
            issues.append([key, f'{title} is {gap:.0f} cm outside the body bounds. Check XYZ or auto-place it.'])
    if cf.DRIVER in pins and cf.WHEEL in pins:
        gap = dist(cf.steering(pins[cf.DRIVER]), pins[cf.WHEEL])
        if gap > 23:
            issues.append([cf.DRIVER, f'Steering is {gap:.0f} cm from the expected grip. Fit the driver and wheel together.'])
    if cf.TAPE in pins:
        refs = cf.stock(files)
        if layout is None:layout = cabin_layout(groups,s)
        tape = cf.fitted(refs, body, layout, s, focus=cf.TAPE)[cf.TAPE]
        if dist(pins[cf.TAPE],tape)>12 and not any(k==cf.TAPE for k,_ in issues):
            issues.append([cf.TAPE, 'Cassette is away from the radio slot. Auto-place it after fitting the radio.'])
    return issues


def collision_tests(files, groups, s):
    """Query-enabled body geometry only. A custom Collision Workshop document replaces the auto layer."""
    from standalone import preview_boxes, boxes
    from cw.prism import expand
    custom = s.get('collisionParts',{}).get('Body')
    if custom is None:
        generated = preview_boxes(groups,s,files)
        if 'Body' in generated:
            shapes = generated['Body']+s.get('collision',[])+s.get('boxes',[])
        elif 'collision' in s:
            shapes = s['collision']
        else:
            shapes = boxes(package(files,'SM_Car_Hamster_Body')[1])
        return [dict(kind='Box',center=c,size=size,rotation=rot) for c,size,rot in shapes]
    return [v for v in expand(custom['shapes']) if v.get('mode') not in ('NoCollision','PhysicsOnly')]


def inside(point, shape):
    delta = [a-b for a,b in zip(point, shape['center'])]
    q = quaternion(shape['rotation'])
    x,y,z = rotate(delta,(-q[0],-q[1],-q[2],q[3]))
    kind = shape['kind']
    if kind == 'Box':
        return all(abs(v)<a*.5 for v,a in zip((x,y,z),shape['size']))
    if kind in ('Capsule','Sphere'):
        height = shape['Length']/2 if kind=='Capsule' else 0
        return x*x+y*y+max(0,abs(z)-height)**2 < shape['Radius']**2
    # For cooked convexes use a conservative silhouette bound.
    return all(min(row)<v<max(row) for v,row in zip(point,zip(*shape_points(shape))))


def access_checks(areas, shapes, pins, camera=None):
    issues = []
    for area in areas:
        x,y,z = center = area['center']
        label = area['label']
        def blocked(points):
            return any(inside(p,shape) for p in points for shape in shapes)
        if label=='Fuel clearance':
            sign = 1 if y>0 else -1
            if blocked((x,y+sign*t,z) for t in range(0,25,2)):
                issues.append([FUEL, 'Body collision may cover the fuel cap. Clear the approach in Collision.'])
        elif label=='Landing':
            if blocked((x+u,y+v,z+h) for h in (35,85,135) for u,v in ((0,0),(20,0),(-20,0),(0,20),(0,-20))):
                issues.append([cf.DRIVER, 'The landing area may intersect body collision. Check the exit path.'])
        elif label=='Enter':
            # Sample the normal side approach through the open door.
            side=1 if area.get('right') else -1
            if blocked((x,y+side*t,z+5) for t in range(0,82,3)):
                issues.append([cf.DRIVER, 'Body collision may block the seat. Check the open doorway in Collision.'])
        elif label=='Exit':
            start = camera or cf.translate(pins[cf.DRIVER],(10,-46,125))
            if blocked([a+(b-a)*i/20 for a,b in zip(start,center)] for i in range(1,19)):
                issues.append([cf.DRIVER, 'Collision may hide the exit target from the driver. Check the driver’s doorway.'])
    return issues


def glass_check(body, pane, pivot):
    if not any(pane.values()):
        return 'No windshield faces. Assign the front pane or restore the donor glass.'
    box = mesh_box(pane)
    if excess((0,0,0),box)>18:
        return 'Windshield pivot is remote from its pane. Check the front glass assignment.'
    world = [[a+v,b+v] for (a,b),v in zip(box,pivot)]
    if world[0][1]-world[0][0] > .55*(mesh_box(body)[0][1]-mesh_box(body)[0][0]):
        return 'Windshield spans much of the vehicle. Separate fixed panes from the removable glass.'
    # Test proximity to actual body triangles, not only the overall vehicle bounds.
    # A pane inside a giant empty volume can still be floating.
    from workshop import sub, cross
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b))
    def near(p,a,b,c):
        for start,end in ((a,b),(b,c),(c,a)):
            line = sub(end,start)
            t = min(1,max(0,dot(sub(p,start),line)/max(1e-10,dot(line,line))))
            if dist(p,[v+t*d for v,d in zip(start,line)])<=10:
                return True
        normal = cross(sub(b,a),sub(c,a))
        n = dot(normal,normal)
        return (n>1e-10 and abs(dot(normal,sub(p,a)))<=10*sqrt(n) and
                all(dot(normal,cross(sub(v,u),sub(p,u)))>=0 for u,v in ((a,b),(b,c),(c,a))))
    vertices = list(dict.fromkeys(tuple(cf.translate(v[0],pivot)) for fs in pane.values() for f in fs for v in f))
    samples = vertices[::max(1,(len(vertices)+31)//32)]
    samples += [fn(vertices,key=lambda v:v[i]) for fn in (min,max) for i in range(3)]
    for faces in body.values():
        for f in faces:
            a,b,c = (v[0] for v in f)
            if any(max(row)<lo-10 or min(row)>hi+10 for row,(lo,hi) in zip(zip(a,b,c),world)):
                continue
            if any(near(p,a,b,c) for p in samples):
                return
    return 'Windshield may float clear of the body. Align the pane with the front opening.'


def equipment_checks(files, s, engine):
    """Test the same rotated game meshes that the preview mounts on each socket."""
    import engine_bay as bay
    if engine not in ('VRUM','SATAMA'):engine = 'VRUM'
    items = []
    templates = files.layouts['Hamster']['bay']
    for key, name in zip(BAY,(engine,'Battery','Radiator')):
        center = s['sockets'].get(key)
        if center is None:continue
        ref, angles = templates[key]
        rot = s.get('rotations',{}).get(key,angles)
        mesh = bay.triangles(bay.component(files,name,(center,rot)))
        offset = [v-u for v,u in zip(center,ref)]
        original = dist(rot,angles)<.01
        for other,pos,triangles,old,shift in items:
            # Factory equipment can intentionally share geometry (e.g. a hose).
            if original and old and dist(offset,shift)<.01:continue
            if dist(center,pos)<5 or bay.crossings(triangles,mesh):
                yield [key,f'{other} and {name.lower()} preview meshes overlap. Check Edit engine bay.']
        items.append((name,center,mesh,original,offset))


def inspect(files, groups, orig, s, anchors, rotate_panel, cache=None, engine='VRUM'):
    from panels import clearance
    from motion import swings, SWING
    from Build_SIERRA import sockets
    validate_points(s)
    pins = s['sockets']
    body = groups.get('Body',orig['Body'])
    layout = cabin_layout(groups,s)
    issues = quick(files,groups,orig,s,anchors,cache,layout)
    areas = zones(files,groups,s)
    disabled = inactive_doors(s)
    if 'Body' in groups:
        if layout.get('roof'):
            guess = cf.fitted(cf.stock(files),body,layout,s,focus=cf.DRIVER)[cf.DRIVER]
            if dist(guess,pins[cf.DRIVER])>28 and dist(guess,cf.stock(files)[cf.DRIVER])>2:
                issues.append([cf.DRIVER,'Driver may miss the seat cushion. Inspect the seated pose and refit the cabin.'])
        if FUEL in pins:
            from panels import sample
            x,y,z = pins[FUEL]
            side = 'DoorFrontLeft' if y<=0 else 'DoorFrontRight'
            skin = sample(body,side,[x],[z]).get((0,0))
            if skin is not None and abs(skin-abs(y))>12:
                issues.append([FUEL,'Fuel cap is away from the outer skin. Check its depth in side view.'])
    eye = cf.eye(cf.stock(files),pins[cf.DRIVER],layout)
    issues.extend(access_checks(areas,collision_tests(files,groups,s),pins,eye))
    if GLASS in pins and 'Windshield' not in disabled:
        note = glass_check(body,groups.get('Windshield',orig['Windshield']),pins[GLASS])
        if note:issues.append([GLASS,note])
    issues.extend(equipment_checks(files,s,engine))
    motion = swings(s,groups)
    if 'Body' not in groups:
        stock = package(files,'SM_Car_Hamster_Body')[1]
        points = {k:read_vector(stock,data,'RelativeLocation') for k,_,data in sockets(stock)}
        motion = {part:spec for part,spec in motion.items() if part in groups or
                  spec!=SWING.get(part) or not points.get(anchors[part]) or
                  dist(pins.get(anchors[part],points[anchors[part]]),points[anchors[part]])>.01}
    from panel_builder import clearance_meshes
    if s.get('builtPanels') and 'Body' not in groups:
        motion=swings(s,groups)
    hits = clearance(clearance_meshes(groups,orig,s),orig,pins,anchors,rotate_panel,disabled,None,motion) if motion else {}
    for part, angle in hits.items():
        key = anchors[part]
        title = placement.GUIDE.get(key,(part,))[0]
        issues.append([key,f'{title} may cross the body at {angle:g}°. Check its swing in Move.'])
    checks=CHECKS
    if s.get('holders'):
        from holders import Manager
        checks=[*CHECKS,'Holder clearance']
        notes=Manager(files,groups,orig,s,anchors).check()
        if notes:
            more=f' (+{len(notes)-1} more)' if len(notes)>1 else ''
            issues.append(['holders','Holder Manager · '+notes[0]+more])
    return dict(issues=issues,checks=checks,zones=areas)
