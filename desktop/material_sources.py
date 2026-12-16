"""Resolve diffuse maps using embedded bytes and an explicit, bounded file list.
No material reference is ever opened as a path, a URL or a script.
"""
from pathlib import Path
import base64, hashlib, io, json, re, struct, zipfile
import archive_import as archive
from formats import fbx_tree,fbx_names,glb_names

LIMIT=64*1024*1024
def clean(name):
    return name.strip().strip('"').replace('\\','/')

def leaf(name):
    return clean(name).split('/')[-1]

def collect(paths):
    out=[]
    remaining=LIMIT
    for path in paths:
        p=Path(path)
        if p.suffix.lower()=='.zip':
            entries=archive.companions(p,remaining)
        elif p.suffix.lower() in archive.IMAGES+('.mtl',):
            if p.stat().st_size>remaining:raise ValueError('Material files exceed 64 MiB')
            entries=[(p.name,p.read_bytes())]
        else:continue
        for name,data in entries:
            remaining-=len(data)
            if remaining<0:raise ValueError('Material files exceed 64 MiB')
            out.append([name,base64.b64encode(data).decode('ascii')])
    return out

def local(path):
    """Limit automatic discovery to siblings and common texture directories."""
    p=Path(path)
    if p.suffix.lower()=='.glb':return {}
    paths=[]
    root=p.parent.resolve()
    for d in dict.fromkeys([p.parent,p.parent/'textures',p.parent/'Textures',p.parent/'maps']):
        if not d.is_dir() or d.is_symlink() or not d.resolve().is_relative_to(root):continue
        for f in d.iterdir():
            if f in paths or f.is_symlink() or not f.is_file() or f.stat().st_size>LIMIT:continue
            if (f.suffix.lower() in archive.IMAGES+('.mtl',) or
                f.suffix.lower()=='.zip' and re.search('colou?r|texture|diffuse|skin|albedo',f.name,re.I)):
                paths.append(f)
    # Keep unrelated pictures and other projects' material libraries out of saves.
    wanted=set()
    if p.suffix.lower()=='.obj':
        refs=libraries(p)
        names={leaf(n).casefold() for n in refs}
        names.update(leaf(part).casefold() for n in refs for part in n.split())
        if not names:names.add(p.stem.casefold()+'.mtl')
        for f in paths:
            if f.suffix.lower()=='.mtl' and f.name.casefold() in names:
                wanted.add(f.name.casefold())
                wanted.update(leaf(m['ref']).casefold() for m in dict(mtl_maps(f.read_bytes())).values() if 'ref' in m)
    elif p.suffix.lower()=='.fbx':
        wanted.update(leaf(m['ref']).casefold() for m in fbx_maps(p).values() if 'ref' in m and 'bytes' not in m)
    files=[]
    for f in paths:
        if f.suffix.lower()!='.zip' and f.name.casefold() not in wanted:continue
        if not wanted:continue
        try:files.extend(row for row in collect([f]) if leaf(row[0]).casefold() in wanted and row not in files)
        except (ValueError,OSError,zipfile.BadZipFile):continue
        if len(files)>128 or sum(len(x[1]) for x in files)>LIMIT*4//3:return dict(notice='Add required textures manually. Folder exceeds the automatic import limit.')
    return dict(files=files) if files else {}

def diffuse(value):
    rgb=[min(1,max(0,float(x))) for x in value[:3]]
    return '#'+''.join('%02x'%round(255*(12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055)) for x in rgb)

def libraries(path):
    return [line.split(None,1)[1].strip() for line in path.read_text('utf-8-sig','replace').splitlines()
            if line.lstrip().lower().startswith('mtllib ') and len(line.split())>1]

def mtl_maps(data):
    current=None
    for line in data.decode('utf-8-sig','replace').splitlines():
        w=line.split('#')[0].split()
        if len(w)<2:continue
        key=w[0].lower()
        if key=='newmtl':
            current={}
            yield ' '.join(w[1:]).lower(),current
        elif current is not None:
            if key=='map_kd':
                # Strip Map options but retain whitespace in filenames.
                j=1
                while j<len(w)-1 and w[j].startswith('-'):
                    opt=w[j].lower();j+=1
                    if opt in ('-s','-o','-t'):
                        for _ in range(3):
                            if j>=len(w)-1:break
                            try:float(w[j])
                            except ValueError:break
                            j+=1
                    else:j+=2 if opt=='-mm' else 1
                current['ref']=clean(' '.join(w[j:]))
            if key=='kd' and len(w)>3:
                try:current['color']=diffuse(w[1:4])
                except ValueError:pass

def fbx_maps(path):
    tree=fbx_tree(path)
    names=dict(fbx_names(tree))
    entries={m[0]:dict(fields) for kind,obj in tree['Objects'] if kind in ('Material','Texture','Video') for m,fields in [obj]}
    links=[c for k,c in tree.get('Connections',[]) if k=='C' and len(c)>=3]
    video={c[2]:c[1] for c in links if c[0]=='OO' and c[1] in entries and c[2] in entries}
    result={name:{} for name in names.values()}
    for mid,name in names.items():
        for key,p in entries[mid].get('Properties70',[]):
            if key=='P' and len(p)>=7 and p[0]=='DiffuseColor':
                result[name]['color']=diffuse(p[4:7])
    for c in links:
        if c[2] not in names or c[1] not in entries:continue
        if len(c)>3 and not re.search(r'diffuse|base.?color|albedo',c[3],re.I):continue
        src=entries[c[1]]
        src={**src,**entries.get(video.get(c[1]),{})}
        ref=src.get('RelativeFilename') or src.get('FileName') or src.get('Filename')
        m=result[names[c[2]]]
        if ref:m['ref']=ref
        if src.get('Content'):
            blob=src['Content']
            m['bytes']=blob if isinstance(blob,bytes) else base64.b64decode(blob)
    return result

def glb_maps(path):
    data=path.read_bytes()
    n=struct.unpack_from('<I',data,12)[0]
    g=json.loads(data[20:20+n])
    result={};loaded={}
    for name,m in zip(glb_names(g),g.get('materials',[])):
        mat=result[name]={}
        p=m.get('pbrMetallicRoughness',{})
        if 'baseColorFactor' in p:mat['color']=diffuse(p['baseColorFactor'])
        if 'baseColorTexture' not in p:continue
        t=g['textures'][p['baseColorTexture']['index']]
        idx=t.get('source')
        if idx is None:
            mat['ref']='unsupported GLB image extension'
            continue
        img=g['images'][idx]
        if idx not in loaded:
            uri=img.get('uri','')
            if 'bufferView' in img:
                view=g['bufferViews'][img['bufferView']]
                start=28+n+view.get('byteOffset',0)
                if view.get('buffer',0)!=0:raise ValueError('GLB images must use the embedded buffer')
                loaded[idx]=data[start:start+view['byteLength']]
            elif uri.startswith('data:image/') and ';base64,' in uri:
                loaded[idx]=base64.b64decode(uri.split(',',1)[1])
        if idx in loaded:
            mat['bytes']=loaded[idx];mat['ref']=img.get('name') or 'Embedded '+str(idx+1)
        else:mat['ref']=img.get('uri','Missing image')
    return result

def read_image(blob):
    try:from PIL import Image
    except ImportError as exc:raise RuntimeError('Install texture support with python -m pip install -U Pillow') from exc
    with Image.open(io.BytesIO(blob),formats=['PNG','JPEG']) as im:
        if im.width*im.height>16777216:raise ValueError('Texture exceeds 16 megapixels')
        im.thumbnail((2048,2048))
        return im.convert('RGB')

def discover(path,config):
    path=Path(path)
    textures={};specs={};notes=[];lookup={};libs={}
    budget=LIMIT
    if len(config.get('files',[]))>1000 or sum(len(b64) for _,b64 in config.get('files',[]))>LIMIT*4//3+3000:
        raise ValueError('Material files exceed the 64 MiB limit')
    if config.get('notice'):notes.append(config['notice'])
    def add(name,blob):
        nonlocal budget
        key='tex:'+hashlib.sha256(blob).hexdigest()[:24]
        if key not in textures:
            if len(textures)>=64 or len(blob)>budget:raise ValueError('Use at most 64 textures and 64 MiB per mesh')
            budget-=len(blob)
            try:im=read_image(blob)
            except (OSError,ValueError,OverflowError) as e:
                notes.append('Unreadable PNG/JPEG · '+leaf(name))
                return
            if sum(img.width*img.height for _,img in textures.values())+im.width*im.height>32*1024*1024:
                raise ValueError('Reduce total texture resolution to 32 megapixels per part')
            textures[key]=(leaf(name),im)
        return key
    def match(table,ref):
        ref=clean(ref).lower()
        plain=leaf(ref)
        choices={k:v for k,v in table.items() if leaf(k)==plain}
        exact={k:v for k,v in choices.items() if k==ref or k.endswith('/'+ref.lstrip('./'))}
        if len(exact)==1:return next(iter(exact.values()))
        if len(choices)==1:return next(iter(choices.values()))
        if len(choices)>1:notes.append('Ambiguous filename · '+plain)
    for name,b64 in config.get('files',[]):
        if len(b64)>LIMIT*4//3+4:raise ValueError('Oversized material file')
        blob=base64.b64decode(b64,validate=True)
        key=clean(name).lower()
        if key.endswith('.mtl'):libs[key]=blob
        elif key.endswith(archive.IMAGES):lookup[key]=add(name,blob)
    ext=path.suffix.lower()
    if ext=='.fbx':specs=fbx_maps(path)
    elif ext=='.glb':specs=glb_maps(path)
    elif ext=='.obj':
        refs=libraries(path)
        if not refs and len(libs)==1:refs=list(libs)
        for ref in refs:
            data=match(libs,ref)
            if data is None and ' ' in ref:
                refs.extend(ref.split())
                continue
            if data is None:notes.append('Missing MTL · '+leaf(ref));continue
            specs.update(mtl_maps(data))
    for mat,m in specs.items():
        if 'bytes' in m:m['id']=add(m.get('ref',mat),m.pop('bytes'))
        elif 'ref' in m:m['id']=match(lookup,m['ref'])
        if m.get('ref') and not m.get('id'):notes.append(mat+' · missing '+leaf(m['ref']))
    return specs,textures,list(dict.fromkeys(notes))
