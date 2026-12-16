"""Bind Collision Workshop documents to the final, component-local cooked meshes."""
import hashlib, json, math
from copy import deepcopy
from fitting import inactive_doors
from pathlib import Path
from cw.collision_core import Document, shape_points, quaternion, rotate

PARTS=('Body','DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight','Hood','DoorTrunk','Windshield')

def new_profile(settings,changed):
    """A replacement body invalidates every collision override in its old space."""
    if not changed:return
    settings['autoCollision']='Surface'
    overrides=settings.setdefault('collisionParts',{})
    reset=set(overrides) if 'Body' in changed else set(changed).intersection(overrides)
    if reset:
        settings.setdefault('previousCollision',{}).update({k:overrides.pop(k) for k in reset})
    if 'Body' in changed:
        settings['modelCollision']=True
        settings['collision']=[]
        settings.pop('boxes',None)

class VehicleAssets:
    def __init__(self,files):
        self.files=files
        self.names=files.keys()
        self.path=Path('VehicleWorkshop.pak')
    def get(self,keys):
        return {k:self.files[k] for k in keys}

def document(out,uid,part):
    if part not in PARTS:raise ValueError('Unknown collision component')
    suffix='/SM_Car_'+uid+'_'+part+'.uasset'
    key=next(k[:-7] for k in out if k.endswith(suffix))
    doc=Document(VehicleAssets(out),key)
    if not doc.vertices or not doc.triangles:raise ValueError('Cannot read mesh for '+part)
    # Header names, socket edits and auto-box regeneration need not invalidate local shapes.
    doc.geometry=hashlib.sha256(json.dumps([doc.vertices,doc.triangles],separators=(',',':')).encode()).hexdigest()
    return doc

def prepare(doc,shapes):
    shapes=deepcopy(shapes)
    originals={(s['kind'],s['raw']):s for s in doc.original}
    for s in shapes:
        if s['kind']=='Convex' and not s.get('_cooked') and not s.get('triangle'):
            base=originals.get(('Convex',s.get('raw')))
            if not base:raise ValueError('Hull source changed. Reset this component before editing.')
            s['vertices']=base['vertices']
            s['quaternion']=base.get('quaternion',[0,0,0,1])
        elif s.get('raw') and (s['kind'],s['raw']) not in originals:
            # Old primitive tags may use different package name indices.
            s['raw']=''
    doc.validate(shapes)
    return shapes

def project(doc,shapes):
    return dict(geometry=doc.geometry,shapes=prepare(doc,shapes))

def edit_data(doc,saved):
    shapes=prepare(doc,saved['shapes']) if saved else deepcopy(doc.shapes)
    # Older projects have no provenance markers. Only recognize unchanged
    # generated primitives at the corresponding position in the original list.
    if saved and not any(s.get('generated')=='surface-fit' for s in shapes):
        for current,base in zip(shapes,doc.shapes):
            if base.get('generated')!='vehicle-auto' or current.get('generated'):continue
            if all(current.get(k)==base.get(k) for k in ('kind','raw','label','center','size','rotation','mode','mass')):
                current['generated']='vehicle-auto'
    return dict(linked=getattr(doc,'linked',[]),geometry=doc.geometry,asset=doc.key,source='VehicleWorkshop.pak',visible=doc.key,
                fingerprint=doc.fingerprint,vertices=doc.vertices,triangles=doc.triangles,
                shapes=shapes,
                changed=bool(saved and saved['geometry']!=doc.geometry))

def apply_overrides(out,uid,settings):
    for part,saved in settings.get('collisionParts',{}).items():
        if part in inactive_doors(settings):continue
        doc=document(out,uid,part)
        if saved['geometry']!=doc.geometry:
            raise ValueError(part+' geometry changed. Review and apply its Collision Workshop edits or reset that component.')
        from cw.prism import expand
        shapes=expand(prepare(doc,saved['shapes']))
        built=doc.build(shapes)
        restored=Document(VehicleAssets(built),doc.key)
        if restored.vertices!=doc.vertices or restored.triangles!=doc.triangles:
            raise ValueError('Collision edit changed the mesh on '+part)
        def signature(s):
            dims={'Box':s['size'],'Sphere':[s.get('Radius',25)],'Capsule':[s.get('Radius',25),s.get('Length',50)],'Convex':s['scale']}
            orientation=[]
            if s['kind']!='Sphere':
                # Compare orientations across equivalent Euler representations.
                q=quaternion(s['rotation'])
                orientation=[c for axis in ((1,0,0),(0,1,0)) for c in rotate(axis,q)]
            return s['kind'],s['mode'],bool(s['mass']),s['center']+dims[s['kind']]+orientation
        for kind in ('Box','Sphere','Capsule','Convex'):
            wanted=[signature(s) for s in shapes if s['kind']==kind]
            actual=[signature(s) for s in restored.shapes if s['kind']==kind]
            if len(wanted)!=len(actual) or any(a[:3]!=b[:3] or not all(math.isclose(x,y,rel_tol=1e-5,abs_tol=.0001) for x,y in zip(a[3],b[3])) for a,b in zip(wanted,actual)):
                raise ValueError('Failed collision round trip for '+part+' '+kind)
        out.update(built)

def overlay(overrides):
    # Project each shape as a silhouette, including oriented primitives and hulls.
    result={}
    for part,entry in overrides.items():
        rows=[]
        for s in entry['shapes']:
            if s['mode']=='NoCollision':continue
            color={'QueryOnly':'#76acff','PhysicsOnly':'#f4b960'}.get(s['mode'],'#62efd0')
            rows.append([color,shape_points(s)])
        result[part]=rows
    return result

def outline(points):
    pts=sorted(set(points))
    def side(seq):
        result=[]
        for p in seq:
            while len(result)>1:
                a,b=result[-2:]
                if (b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]):break
                result.pop()
            result.append(p)
        return result[:-1]
    return side(pts)+side(reversed(pts))


def open_document(files,car,uid,groups,settings,part):
    from standalone import compile_car
    if part in inactive_doors(settings):raise ValueError("Enable this door in Frame first.")
    out=compile_car(files,car,uid,groups,dict(settings,collisionParts={}))
    doc=document(out,uid,part)
    # fit_collision writes generated boxes first, followed by manual additions.
    if part in groups and (part!='Windshield' or settings.get('autoCollision')=='Surface') and settings.get('autoCollision','Stock')!='Stock':
        items=[s for s in doc.shapes if s['kind']=='Box']
        manual=len(settings.get('collision',[]))+len(settings.get('boxes',[])) if part=='Body' else 0
        for box in items[:len(items)-manual]:box['generated']='vehicle-auto'
    doc.linked=[]
    if part=='Body':
        # Reference outlines are deliberately separate from editable/exported body shapes.
        from studio import ANCHOR
        for name in PARTS[1:]:
            if name in inactive_doors(settings):continue
            override=settings.get('collisionParts',{}).get(name)
            if not override and name not in groups:continue
            pivot=settings.get('sockets',{}).get(ANCHOR[name])
            if pivot is None:continue
            others=override['shapes'] if override else document(out,uid,name).shapes
            for s in others:
                if (s['kind']=='Box' or s.get('triangle')) and s['mode']!='NoCollision':
                    doc.linked.append(dict(center=[a+b for a,b in zip(s['center'],pivot)],
                                           size=s['size'],rotation=s['rotation'],part=name,kind=s['kind'],
                                           scale=s['scale'],vertices=s.get('vertices',[])))
    return doc
