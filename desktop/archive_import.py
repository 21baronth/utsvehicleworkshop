"""Index ZIP members without extracting paths supplied by an archive."""
import hashlib,io,os,re,zipfile
from pathlib import Path

LIMIT=128*1024*1024
TOTAL=256*1024*1024
MODELS=('.obj','.glb','.fbx')
IMAGES=('.jpg','.jpeg','.png')
def suggest(name):
    stem=Path(name).stem.lower()
    key=re.sub('[^a-z0-9]','',stem)
    if name.lower().endswith(IMAGES):
        return 'skin' if any(t in key for t in ('albedo','basecolor','diffuse','paint','skin','color')) else ''
    from formats import classify
    part=classify(stem)
    if part not in ('Body','Wheel'):return part
    if 'windshield' in key or 'windscreen' in key:return 'Windshield'
    if any(t in key for t in ('hatch','trunk','tailgate','bootlid')):return 'DoorTrunk'
    if 'hood' in key or 'bonnet' in key:return 'Hood'
    if 'door' in key:
        rear='rear' in key or 'back' in key
        for short,label in [('fl','FrontLeft'),('fr','FrontRight'),('rl','RearLeft'),('rr','RearRight')]:
            if key.endswith(short) or key.startswith(short+'door'):return 'Door'+label
        for side in ('Left','Right'):
            if side.lower() in key:return 'Door'+('Rear' if rear else 'Front')+side
    return 'Body' if 'body' in key or key in ('car','shell','vehicle') else ''

def index(z,inner=False,include_mtl=False):
    entries=z.infolist()
    if len(entries)>10000:raise ValueError('ZIP exceeds 10,000 entries')
    rows=[];budget=64*1024*1024
    for i,info in enumerate(entries):
        name=info.filename.replace('\\','/')
        if (info.is_dir() or info.flag_bits&1 or info.file_size>LIMIT or not info.file_size
            or name.startswith('/') or ':' in name or '..' in name.split('/')
            or '__MACOSX/' in name or name.split('/')[-1].startswith('.')
            or (info.external_attr>>16)&0o170000==0o120000
            ):continue
        if not inner and name.lower().endswith('.zip') and info.file_size<=budget:
            budget-=info.file_size
            try:
                with zipfile.ZipFile(io.BytesIO(z.read(info))) as nested:
                    for child in index(nested,True,include_mtl):
                        child['id']=f"{i}/{child['id']}"
                        child['name']=name+'/'+child['name']
                        rows.append(child)
            except (ValueError,zipfile.BadZipFile,NotImplementedError):
                pass
        if not name.lower().endswith(MODELS+IMAGES+(('.mtl',) if include_mtl else ())):continue
        rows.append(dict(id=i,name=name,size=info.file_size,image=name.lower().endswith(IMAGES),hint=suggest(name)))
    if not rows:raise ValueError('No eligible OBJ, GLB, FBX, PNG or JPG files in this ZIP (128 MiB each)')
    if len(rows)>1000:raise ValueError('More than 1,000 candidates. Use a smaller ZIP.')
    return rows

def scan(path):
    with zipfile.ZipFile(path) as z:return index(z)

def companions(path,budget=64*1024*1024):
    """Read data files only. Reuse the same filtering and nested member limits."""
    with zipfile.ZipFile(path) as z:
        entries=index(z,include_mtl=True)
        rows=[r for r in entries if r['name'].lower().endswith(IMAGES+('.mtl',))]
        if sum(r['size'] for r in rows)>budget:raise ValueError('Select up to 64 MiB of material files')
        for row in rows:yield row['name'],member(z,row)

def member(z,row):
    index_id=row['id']
    if isinstance(index_id,str):
        outer,inner=map(int,index_id.split('/'))
        with zipfile.ZipFile(io.BytesIO(z.read(z.infolist()[outer]))) as nested:
            return nested.read(nested.infolist()[inner])
    return z.read(z.infolist()[index_id])

def selected(path,mapping):
    with zipfile.ZipFile(path) as z:
        entries={r['id']:r for r in index(z)}
        chosen=[(key,entries[i]) for key,i in mapping.items()]
        if sum(r['size'] for _,r in chosen)>TOTAL:raise ValueError('Select at most 256 MiB at once')
        for key,row in chosen:
            if (key=='skin')!=row['image']:raise ValueError('Check the texture selection')
            yield key,row['name'],member(z,row)

def cache(path,mapping):
    root=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'UTSVehicleWorkshop'/'Imported'
    root.mkdir(parents=True,exist_ok=True)
    result={}
    for key,name,data in selected(path,mapping):
        dest=root/(hashlib.sha256(data).hexdigest()+Path(name).suffix.lower())
        if not dest.exists() or dest.read_bytes()!=data:dest.write_bytes(data)
        result[key]=str(dest)
    return result
