"""Shared source-face assignments, validation and padded diffuse atlas."""
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
import math,re
import material_sources as source
from formats import model
from standalone import NATIVE
from workshop import orient,slots,bounds

GAME={0:'Vehicle paint',1:'Glass',3:'Headlights',4:'Indicators',5:'Reverse lamps',6:'Brake lamps',
      96:'Street Racer UV',97:'Farm UV',98:'Metal'}
COLORS={'Body':'#ce7134','Interior':'#423c3b','Trim':'#586570'}

def sources(obj,item):
    p=item['path'];config=item.get('materials',{})
    key=(p,'materials')
    old=obj.cache.get(key)
    files=config.get('files',[])
    if old and old[0]==files:return old[1]
    specs,images,notes=source.discover(p,config)
    # The normal and named parsers preserve the order of triangles and corners.
    try:rows=model(p,'objects')
    except ValueError:
        if not str(p).lower().endswith('.fbx'):raise
        rows=model(p,'surfaces')
    ids={};faces=[];labels={}
    for (group,label,part,mat),tri,uv in rows:
        index=ids.setdefault(group,str(len(ids)))
        labels[index]=label
        if mat=='glass' and mat not in specs:
            mat=next((k for k in ('window','windows') if k in specs),mat)
        faces.append((index,mat,tri,uv))
    result=SimpleNamespace(specs=specs,images=images,notes=notes,faces=faces,labels=labels)
    obj.cache[key]=(files,result)
    return result

def initial_axis(obj,item,part):
    if part!='Body':return item['axis']
    src=sources(obj,item)
    x,y,z=[hi-lo for lo,hi in bounds(p for _,_,tri,_ in src.faces for p in tri)]
    return 8 if z>max(x,y) else item['axis']

def healthy(uv):
    return uv and all(math.isfinite(t) and abs(t)<1e6 for pt in uv for t in pt)

def inspect(src):
    """Compare directed edges and signed volume of closed connected shells."""
    issues=defaultdict(list);edges=defaultdict(list);vol=[];parent=[]
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for i,(group,mat,tri,uv) in enumerate(src.faces):
        parent.append(i)
        if not healthy(uv):issues['Missing or invalid UVs'].append(i)
        else:
            (x,y),(u,v),(a,b)=uv
            if len(set(uv))==1:issues['Single-point UVs · check palette'].append(i)
            elif abs((u-x)*(b-y)-(v-y)*(a-x))<1e-12:issues['Collapsed UVs'].append(i)
            if any(t<-.0001 or t>1.0001 for pt in uv for t in pt):issues['Repeating UVs'].append(i)
        a,b,c=tri
        vol.append(sum(a[j]*(b[j-2]*c[j-1]-b[j-1]*c[j-2]) for j in range(3)))
        for p,q in ((a,b),(b,c),(c,a)):
            if p==q:continue
            e=edges[group,min(p,q),max(p,q)]
            if e:parent[root(i)]=root(e[0][0])
            e.append((i,p<q))
    open_set=set();wrong=set();total=defaultdict(float)
    for e in edges.values():
        if len(e)!=2:open_set.add(root(e[0][0]))
        elif e[0][1]==e[1][1]:
            wrong.update(i for i,_ in e)
            open_set.add(root(e[0][0]))
    for i,v in enumerate(vol):total[root(i)]+=v
    for i in range(len(vol)):
        if i in wrong:issues['Inconsistent winding'].append(i)
        elif root(i) not in open_set and total[root(i)]< -1e-10:issues['Inward closed shell'].append(i)
    return issues

def manager(obj,item,part):
    src=sources(obj,item)
    points=[[orient(p,item['axis']) for p in tri] for _,_,tri,_ in src.faces]
    box=bounds(p for tri in points for p in tri)
    scale=1/max(1e-9,max(h-l for l,h in box))
    center=[(h+l)/2 for l,h in box]
    faces=[[g,m,[[round((v-c)*scale,6) for v,c in zip(p,center)] for p in tri]]
           for (g,m,_,_),tri in zip(src.faces,points)]
    options={'':'Inherit','auto':'Original material'}
    options.update({'game:'+str(k):v for k,v in GAME.items() if k not in
                    ({1,3,4,5,6} if part=='Hood' else {3,4,5,6} if part!='Body' else set())})
    options.update({'color:'+k:k+' color' for k in COLORS})
    options.update({k:'Map · '+n+'  '+str(im.width)+'×'+str(im.height) for k,(n,im) in src.images.items()})
    links={m:options.get(s.get('id'),s.get('color','')) for m,s in src.specs.items()}
    notes=src.notes[:]
    cfg=item.get('materials',{})
    for scope in ('slots','objects','faces'):
        if any(v.startswith('tex:') and v not in options for v in cfg.get(scope,{}).values()):
            notes.append('Assigned map missing · relink or reassign the affected '+scope)
    return dict(faces=faces,objects=src.labels,options=options,colors=COLORS,links=links,issues=inspect(src),notes=notes)

def region(label,material):
    text=label+' '+material
    if re.search('interior|seat|dash|carpet|cabin|upholster|steering',text,re.I):return 'Interior'
    if re.search('trim|bumper|grille|chrome|mirror|handle|rubber',text,re.I):return 'Trim'
    return 'Body'

def atlas(textures,rows,side):
    """Deduplicate by content. Solid swatches use a narrow strip. Align tiles to DXT blocks."""
    from PIL import Image
    used={};pieces={}
    for mapping in rows.values():
        for key,uv in mapping:
            if isinstance(key,str):used.setdefault(key,[]).append(uv)
    if not used:return None
    maps=sorted(k for k in used if not k.startswith('#'))
    colors=sorted(set(used)-set(maps))
    if len(maps)==1 and not colors:
        return textures[maps[0]]
    if len(colors)>256:raise ValueError('Use up to 256 distinct solid colors')
    image=Image.new('RGB',(side,side))
    strip=32*math.ceil(len(colors)/(side//32))
    for j,key in enumerate(colors):
        x=(j*32)%side;y=side-strip+(j*32//side)*32
        image.paste(key,(x,y,x+32,y+32))
        pieces[key]=((x+16)/side,(y+16)/side,0,0)
    columns=math.ceil(math.sqrt(len(maps))) or 1
    width=side//(4*columns)*4
    height=(side-strip)//(4*max(1,math.ceil(len(maps)/columns)))*4
    for j,key in enumerate(maps):
        image_src=textures[key]
        x=j%columns*width+8;y=j//columns*height+8
        # Fold whole UV islands by an integer translation per face. Keep
        # boundary crossings continuous by repeating the tile when necessary.
        repeat=[1,1]
        for uv in used[key]:
            for a in range(2):
                lo,hi=min(p[a] for p in uv),max(p[a] for p in uv)
                repeat[a]=max(repeat[a],math.ceil(hi-math.floor(lo)))
        if max(repeat)>16:raise ValueError('UV repetition exceeds 16 tiles on one triangle. Reduce its UV scale before packing multiple maps.')
        w=(width-16)//repeat[0];h=(height-16)//repeat[1]
        if min(w,h)<1:raise ValueError('Reduce the number of textures')
        tile=image_src.resize((w,h),Image.Resampling.LANCZOS)
        for u in range(repeat[0]):
            for v in range(repeat[1]):image.paste(tile,(x+u*w,y+v*h))
        right=x+repeat[0]*w;bottom=y+repeat[1]*h
        for left in (True,False):
            a=x if left else right-1
            image.paste(image.crop((a,y,a+1,bottom)).resize((8,bottom-y)),(x-8 if left else right,y))
            b=y if left else bottom-1
            image.paste(image.crop((x-8,b,right+8,b+1)).resize((right-x+16,8)),(x-8,y-8 if left else bottom))
        pieces[key]=(x/side,y/side,w/side,h/side)
    for mapping in rows.values():
        for i,(key,uv) in enumerate(mapping):
            if key not in pieces:continue
            x,y,w,h=pieces[key]
            a,b=[math.floor(min(v[j] for v in uv)) for j in (0,1)]
            mapping[i]=(key,tuple((x+(u-a)*w,y+(v-b)*h) for u,v in uv))
    return image

def prepare(obj,files,parts,shared):
    maps={};rows={};notes=[];missing=set()
    managed=any('materials' in item for item in parts.values())
    if not managed:
        obj.material_plan=None
        return
    enabled=obj.texture_on.get()
    # Moving a socket or refitting a panel doesn't change color or source UVs.
    signature=(enabled,shared,[(name,item['path'],item.get('materials'),item.get('objects',{}).get('roles')) for name,item in parts.items()])
    cached=obj.cache.get('_material_plan')
    if cached and cached[0]==signature:
        obj.material_plan=cached[1]
        return
    if enabled and shared:
        maps['shared']=source.read_image(Path(shared).read_bytes())
    for part,item in parts.items():
        if part=='Windshield':continue
        if 'materials' not in item and 'shared' not in maps:
            continue
        src=sources(obj,item)
        cfg=item.get('materials',{})
        if 'materials' in item:notes.extend(src.notes)
        maps.update({k:t[1] for k,t in src.images.items()})
        guesses=[k for k,(n,_) in src.images.items() if not re.search('normal|rough|occlusion|metallic|specular|height',n,re.I)]
        fallback=guesses[0] if len(guesses)==1 and not any(m.get('id') for m in src.specs.values()) else None
        roles=item.get('objects',{}).get('roles',{})
        if roles:
            from object_manager import catalog
            pieces=catalog(obj,item).ids
        result=rows[part]=[]
        region_cache={}
        for i,(g,m,tri,uv) in enumerate(src.faces):
            mode=cfg.get('faces',{}).get(str(i)) or cfg.get('objects',{}).get(g) or cfg.get('slots',{}).get(m)
            uv=uv if healthy(uv) else None
            native=NATIVE.get(m,slots.get(m))
            if m in ('window','windows','glass','window_black','window black'):native=1
            if m=='chrome':native=98
            slot=native or 0
            spec=src.specs.get(m,{}) if 'materials' in item else {}
            if mode and mode.startswith('game:'):
                slot=int(mode[5:])
                if slot not in GAME:raise ValueError('Unknown game material')
            elif enabled:
                if mode and mode.startswith('color:'):
                    r=mode[6:];slot=cfg.get('colors',{}).get(r,COLORS[r])
                elif mode and mode.startswith('tex:'):slot=mode
                elif m not in NATIVE and not native:
                    r=roles.get(pieces[i]) if roles else None
                    if r not in COLORS:
                        if (g,m) not in region_cache:region_cache[g,m]=region(src.labels[g],m)
                        r=region_cache[g,m]
                    color=cfg.get('colors',{}).get(r) if not mode else None
                    slot=color or ('shared' if shared and not mode else None) or spec.get('id') or (fallback if 'ref' not in spec else None) or spec.get('color') or 0
                if isinstance(slot,str):
                    if re.fullmatch('#[0-9a-fA-F]{6}',slot):uv=((.5,.5),)*3
                    elif slot not in maps or not uv:
                        missing.add(m);slot=0
            result.append((slot,uv))
    if missing:notes.append('Missing texture or UVs · '+', '.join(sorted(missing)))
    size=getattr(files,'atlases',{}).get(97,(2048,))[0]
    im=atlas(maps,rows,size)
    obj.material_plan=SimpleNamespace(rows=rows,image=im,notes=list(dict.fromkeys(notes)))
    from copy import deepcopy
    obj.cache['_material_plan']=(deepcopy(signature),obj.material_plan)

def native_map(files,slot):
    """Decode once on first use. Keep the original cooked assets for export."""
    if slot not in (96,97) or slot not in files.atlases:return None
    if not hasattr(files,'native_maps'):files.native_maps={}
    if slot not in files.native_maps:
        from PIL import Image
        w,h,blob,offset=files.atlases[slot]
        try:
            image=Image.frombytes('RGBA',(w,h),blob[offset:offset+w*h//2],'bcn',1)
            image.thumbnail((2048,2048))
            files.native_maps[slot]=image.convert('RGB')
        except (OSError,ValueError):
            files.native_maps[slot]=None
    return files.native_maps[slot]

def image(obj):
    plan=getattr(obj,'material_plan',None)
    return plan.image if plan else obj.image

def export_settings(obj,s):
    plan=getattr(obj,'material_plan',None)
    return dict(s,skin=plan.image) if plan else s
