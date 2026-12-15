"""Browser worker entry points. Archive files stay on the read-only WORKERFS mount."""
import json
from pathlib import Path
from .collision_core import Archive, Document, merge_all_collisions
from .collision_simplify import simplify
from .part_state import protect_locked
from .PakKit import make_patch_pak

archives = {}
current = None
preview = None

def index_files(paths):
    result, errors = [], []
    for path in paths:
        try:
            arc = Archive(path)
            arc.names = set(arc.names)
            # Only candidate headers need the companion export check.
            keys = arc.meshes()
            if keys:
                archives[path] = arc
                result.append(dict(path=path, keys=keys, version=arc.version))
        except Exception as exc:
            errors.append(str(exc))
    return dict(archives=result, errors=errors)

def load_mesh(data):
    global current, preview
    arc = archives[data['path']]
    key = data['key']
    links = arc.vehicle_mesh_links() if arc.version == 8 else {}
    target = links.get(key, {}).get('collision', key)
    visible = next((k for k, link in links.items() if link['collision'] == key), key)
    doc = Document(arc, target)
    view = doc if visible == target else Document(arc, visible)
    project = data.get('project')
    if project:
        if project['fingerprint'] != doc.fingerprint or project['asset'] != doc.key:
            raise ValueError('This project needs its original, unchanged vehicle PAK.')
        doc.validate(project['shapes'])
    current, preview = doc, view
    return dict(asset=target, visible=visible, fingerprint=doc.fingerprint,
                shapes=project['shapes'] if project else doc.shapes,
                vertices=view.vertices, triangles=view.triangles)

def run(action, data):
    if action == 'index':
        return index_files(data['paths'])
    if action == 'open':
        return load_mesh(data)
    shapes = data['shapes']
    if action == 'export':
        if not current or current.fingerprint != data['fingerprint'] or current.key != data['asset']:
            raise ValueError('Reopen the source PAK for this project.')
        if any(s.get('_cooked') for s in shapes):
            raise ValueError('This project contains new PhysX hulls. Export it with the Windows editor.')
        current.validate(shapes)
        payload = make_patch_pak(current.build(shapes))
        Path('/patch.pak').write_bytes(payload)
        return {}
    if action == 'slope':
        from .angled import angled_box
        result=angled_box(shapes,data['indices'],data.get('vertices'))
    elif action == 'simplify':
        result, _ = protect_locked(simplify, shapes, data['limit'])
    elif action == 'merge':
        result, _ = protect_locked(merge_all_collisions, shapes)
    elif action == 'fill':
        from .mesh_fill import generate_compact_collision
        mesh=preview
        if data.get('vehicleMesh'):
            from types import SimpleNamespace
            mesh=SimpleNamespace(**data['vehicleMesh'])
        elif not current or data.get('fingerprint') != current.fingerprint:
            mesh=None
        if not mesh or not mesh.triangles:
            raise ValueError('Open a PAK with a visible vehicle mesh to generate boxes.')
        kept = [s for s in shapes if not (data['replace'] and not s.get('locked') and s.get('generated') == 'wireframe-fill')]
        boxes, _ = generate_compact_collision(mesh.vertices, mesh.triangles, data['cell'],
                    min(512, 1000-len(kept)), existing_shapes=kept, target_boxes=data['limit'], slopes=data.get('slopes',True))
        result = kept + boxes
    else:
        raise ValueError('Unknown tool')
    if data.get('fingerprint'):
        current.validate(result)
    return dict(shapes=result)
