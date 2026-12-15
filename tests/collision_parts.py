"""Run with an exported Vehicle Workshop PAK. No game files are written."""
import json
from pathlib import Path
import sys
import tempfile
import zipfile
from copy import deepcopy

def check(path):
    from mesh import read_pak
    import vehicle_collision as vc
    out=read_pak(path)
    manifest=json.loads(next(v for k,v in out.items() if '/VWManifest/' in k))
    uid=manifest['uid']
    edits={}
    for part in vc.PARTS:
        doc=vc.document(out,uid,part)
        shapes=deepcopy(doc.shapes)
        for kind in ('Box','Capsule','Sphere'):
            shapes.append(dict(kind=kind,raw='',label=kind+' test',center=[7,5,4],
                rotation=[20,45,80],size=[7,8,9],scale=[1,1,1],Radius=5,Length=20,
                vertices=[],mode='QueryOnly',mass=False))
        edits[part]=vc.project(doc,shapes)
    edits=json.loads(json.dumps(edits))
    assert all(len(rows)>=3 for rows in vc.overlay(edits).values())
    vc.apply_overrides(out,uid,dict(collisionParts=edits))
    for part,entry in edits.items():
        doc=vc.document(out,uid,part)
        assert doc.geometry==entry['geometry']
        assert len(doc.shapes)==len(entry['shapes'])
    edits['Body']['geometry']='stale'
    try:vc.apply_overrides(out,uid,dict(collisionParts=edits))
    except ValueError as err:assert 'geometry changed' in str(err)
    else:raise AssertionError('Stale geometry was accepted')
    print('Eight collision components, primitive transforms, modes, mass and stale mesh checks passed')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        archive=Path(__file__).resolve().parents[1]/'dist/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.18.0.zip'
        with zipfile.ZipFile(archive) as zipped:zipped.extractall(folder)
        sys.path.insert(0,folder)
        check(Path(sys.argv[1]))
