"""Shared Panel Builder transaction for Tk and the Pyodide worker."""
from copy import deepcopy
from collections import defaultdict
from math import dist,isfinite
from panel_builder import (MODES, OWNERS, SLOTS, ZERO, add, sub, mul, dot, project,
                           geometry, sheets, inactive_doors)

def blank(i):
    return dict(name='Panel '+str(i),owner='Body',mode='Fill outline',points=[],material='Lining',
                depth=10.,thickness=0.,reach=8.,tile=0.,angle=0.,u=0.,v=0.,double=True,cap=True,
                flip=False,collision=False,visible=True)

def pick(tris,axes,xy,scale,snap):
    """Nearest visible triangle, or an edge/vertex within a screen-space radius at an opening."""
    x,y=xy
    best=float('inf')
    hit=None
    candidates=[]
    radius=10/scale
    for tri in tris:
        vs=[project(p,axes) for p in tri]
        if (max(v[0] for v in vs)<x-radius or min(v[0] for v in vs)>x+radius or
            max(v[1] for v in vs)<y-radius or min(v[1] for v in vs)>y+radius):continue
        (i,j,z),(u,v,h),(a,b,d)=vs
        u-=i;v-=j;a-=i;b-=j
        det=u*b-a*v
        if abs(det)>1e-9:
            l=((x-i)*b-(y-j)*a)/det
            m=((y-j)*u-(x-i)*v)/det
            w=z*(1-l-m)+h*l+d*m
            if min(l,m,1-l-m)>=-1e-7 and w<best:
                hit=add(tri[0],add(mul(sub(tri[1],tri[0]),l),mul(sub(tri[2],tri[0]),m)))
                best=w
        if snap=='Surface':continue
        for k,(i,j,z) in enumerate(vs):
            u,v,w=vs[k-1]
            if snap in ('Auto','Vertex') and dist((i,j),xy)<=radius:
                candidates.append((0,dist((i,j),xy),z,tri[k]))
            if snap in ('Auto','Edge'):
                dx,dy=u-i,v-j
                f=max(0,min(1,((x-i)*dx+(y-j)*dy)/max(1e-12,dx*dx+dy*dy)))
                gap=dist((i+dx*f,j+dy*f),xy)
                if gap<=radius:
                    candidates.append((1,gap,z+f*(w-z),add(tri[k],mul(sub(tri[k-1],tri[k]),f))))
    choices=[c for c in candidates if c[2]<=best+radius]
    if choices:return min(choices)[-1]
    if hit is not None and snap in ('Surface','Auto'):return hit
    raise ValueError('No target here. Zoom in, change snapping or enter XYZ.')

def openings(tris):
    """Weld split UVs and backfaces. Offer simple closed boundaries only."""
    seen=set()
    count=defaultdict(int)
    vertices={}
    for tri in tris:
        ids=[tuple(round(q,3) for q in p) for p in tri]
        key=tuple(sorted(ids))
        if key in seen or len(set(ids))!=3:continue
        seen.add(key)
        vertices.update(zip(ids,tri))
        for a,b in zip(ids,ids[1:]+ids[:1]):count[tuple(sorted((a,b)))]+=1
    adj=defaultdict(set)
    for (a,b),n in count.items():
        if n==1:
            adj[a].add(b)
            adj[b].add(a)
    visited=set()
    result=[]
    for start in adj:
        if start in visited or len(adj[start])!=2:continue
        loop=[start]
        prev=None
        p=start
        while p not in visited and len(adj[p])==2:
            visited.add(p)
            prev,p=p,min(adj[p]-{prev})
            if p==start:
                if 3<=len(loop)<=128:
                    path=[vertices[x] for x in loop]
                    try:sheets(dict(blank(1),points=path),{})
                    except ValueError:break
                    result.append((sum(dist(a,b) for a,b in zip(path,path[1:]+path[:1])),path))
                break
            loop.append(p)
    return sorted(result,reverse=True)

def pick_loop(loops,axes,xy,scale):
    """Offer the nearest highlighted rim, breaking screen-space ties by depth."""
    x,y=xy
    hits=[]
    for k,(_,path) in enumerate(loops):
        pts=[project(p,axes) for p in path]
        for (u,v,z),(i,j,h) in zip(pts,pts[1:]+pts[:1]):
            a,b=i-u,j-v
            t=max(0,min(1,((x-u)*a+(y-v)*b)/max(1e-12,a*a+b*b)))
            gap=scale*dist((u+t*a,v+t*b),xy)
            if gap<=12:hits.append((gap,z+t*(h-z),k))
    if not hits:raise ValueError('Click a highlighted edge or choose an opening from the list.')
    return min(hits)[-1]

class Editor:
    def __init__(self,files,groups,orig,settings,anchors,texture):
        import interior,engine_bay
        self.source=groups if 'Body' in groups else {**orig,**groups}
        self.disabled=inactive_doors(settings)
        self.owners={k:v for k,v in OWNERS.items() if k in self.source and k not in self.disabled}
        self.offsets={k:settings['sockets'].get(socket,ZERO) for k,socket in anchors.items()}
        self.offsets['Body']=ZERO
        self.texture=texture
        visible=interior.decorate(self.source,orig['Body'],settings,files,panels=groups)
        visible=engine_bay.decorate(files,visible,orig['Body'],settings,self.source)
        self.base={k:[tuple(add(v[0],self.offsets[k]) for v in t) for ts in mesh.values() for t in ts]
                   for k,mesh in visible.items() if k in self.owners}
        self.items=deepcopy(settings.get('builtPanels',[]))
        self.overrides=list(settings.get('collisionParts',{}))
        for item in self.items:
            item['points']=[add(p,self.offsets.get(item['owner'],ZERO)) for p in item['points']]
        self.original=[self.local(p) for p in self.items]
        if not self.items:self.items=[blank(1)]
        self.index=0
        self.point=-1
        self.past=[]
        self.future=[]
        self.clip=None
        self.loops=[]
        self.loop=-1
        self.cache={}

    def local(self,p):
        return dict(p,points=[sub(v,self.offsets.get(p['owner'],ZERO)) for v in p['points']])

    def faces(self,p):
        if p['owner'] not in self.owners:raise ValueError('Choose an available attachment or hide this panel.')
        if p['material']=='Project texture' and not self.texture:raise ValueError('Load a project texture first.')
        key=repr(p)
        if key not in self.cache:
            offset=self.offsets[p['owner']]
            tris=geometry(self.local(p),self.source[p['owner']])
            if len(self.cache)>100:self.cache.clear()
            self.cache[key]=[tuple(add(v[0],offset) for v in t) for t in tris[::2 if p['double'] else 1]]
        return self.cache[key]

    def frame(self):
        selected=self.items[self.index]
        overlay=[]
        errors=[]
        for i,p in enumerate(self.items):
            if not p['visible'] or not p['points'] or p['owner'] in self.disabled:continue
            try:
                color='#50d9b8' if i==self.index else '#ec9f57'
                overlay.extend((color,t) for t in self.faces(p))
            except ValueError as exc:errors.append(p['name']+' · '+str(exc))
        return dict(panel=selected,index=self.index,point=self.point,overlay=overlay,
                    names=[('' if p['visible'] and p['owner'] not in self.disabled else 'Off · ')+p['name'] for p in self.items],
                    undo=bool(self.past),redo=bool(self.future),paste=bool(self.clip),
                    message=errors[0] if errors else 'Click a blue edge to select a gap. Review the bright outline before filling.' if self.loops else MODES[selected['mode']],invalid=bool(errors),
                    opening=self.loops[self.loop][1] if self.loops else [],loop=self.loop,
                    openings=[f'{i+1} · {size:.1f} cm · {len(path)} pts' for i,(size,path) in enumerate(self.loops)])

    def action(self,op):
        cmd=op['op']
        p=self.items[self.index]
        pts=p['points']
        if cmd=='open':
            return dict(self.frame(),base=self.base,modes=list(MODES),owners=self.owners,materials=list(SLOTS))
        if cmd=='apply':
            for item in self.items:
                if item['points'] and item['visible'] and item['owner'] not in self.disabled:self.faces(item)
            saved=[self.local(item) for item in self.items if item['points']]
            def active(items,key):
                return [{k:v for k,v in p.items() if k!='name'} for p in items if p['owner']==key and p['visible']]
            review=[k for k in self.overrides if active(self.original,k)!=active(saved,k)]
            return dict(saved=saved,review=review)
        if cmd=='pick' and self.loops and op.get('index',-1)<0:
            self.loop=pick_loop(self.loops,op['axes'],op['xy'],op['scale'])
            return self.frame()
        old=deepcopy(self.items),self.index,self.point
        if cmd in ('undo','redo'):
            src,dest=(self.past,self.future) if cmd=='undo' else (self.future,self.past)
            if src:
                dest.append(old)
                self.items,self.index,self.point=src.pop()
        elif cmd=='select':
            self.index=op['index']
            self.point=-1
        elif cmd=='point':self.point=op['index']
        elif cmd=='copy':self.clip=deepcopy(p)
        elif cmd in ('new','paste','duplicate','mirror','fill'):
            if cmd=='new':q=blank(len(self.items)+1)
            elif cmd=='fill':
                if not self.loops:raise ValueError('Find an opening first.')
                q=dict(blank(len(self.items)+1),owner=p['owner'],points=list(self.loops[self.loop][1]))
            else:
                q=deepcopy(self.clip if cmd=='paste' else p)
                q['name']+=' mirror' if cmd=='mirror' else ' copy'
                if cmd=='mirror':
                    q['points']=[(x,-y,z) for x,y,z in q['points']]
                    q['reflected']=not q.get('reflected')
                    part=q['owner']
                    other=part.replace('Left','Right') if 'Left' in part else part.replace('Right','Left')
                    if other in self.owners:q['owner']=other
            if not pts and cmd=='fill':self.items[self.index]=q
            else:
                self.index=len(self.items)
                self.items.append(q)
            self.point=-1
        elif cmd=='delete':
            self.items.pop(self.index)
            if not self.items:self.items.append(blank(1))
            self.index=min(self.index,len(self.items)-1)
            self.point=-1
        elif cmd=='set':
            for key,value in op['values'].items():
                if key not in p or key in ('points','reflected'):continue
                if isinstance(p[key],(float,int)) and not isinstance(p[key],bool) and not isfinite(value):
                    raise ValueError('Enter a finite number.')
                p[key]=value
        elif cmd=='remove':
            if self.point>=0:
                pts.pop(self.point)
                self.point=min(self.point,len(pts)-1)
        elif cmd in ('xyz','pick'):
            index=op.get('index',-1)
            if cmd=='pick':
                def targets():
                    for k,faces in self.base.items():
                        if not op['bodyOnly'] or k=='Body':yield from faces
                    for item in self.items:
                        if item is p or not item['visible'] or (op['bodyOnly'] and item['owner']!='Body'):continue
                        try:yield from self.faces(item)
                        except ValueError:continue
                point=pick(targets(),op['axes'],op['xy'],op['scale'],op['snap'])
            else:point=tuple(op['xyz'])
            if len(point)!=3 or not all(isfinite(x) and abs(x)<=50000 for x in point):
                raise ValueError('Enter three valid coordinates in cm.')
            if index<0:
                if len(pts)>={'Box':2,'Bridge edges':4}.get(p['mode'],128):
                    raise ValueError('This outline is complete. Move a handle or start a new panel.')
                pts.append(point)
                self.point=len(pts)-1
            else:pts[index]=point;self.point=index
        elif cmd=='find':
            if self.loops:
                self.loops=[];self.loop=-1
                return self.frame()
            k=p['owner']
            faces=list(self.base.get(k,[]))
            for item in self.items:
                if item['owner']==k and item['visible'] and item['points']:
                    try:faces.extend(self.faces(item))
                    except ValueError:pass
            self.loops=openings(faces)
            self.loop=0 if self.loops else -1
            if not self.loops:return dict(self.frame(),message='No simple closed boundaries here. Trace the gap manually.')
            return dict(self.frame(),boundaries=[points for _,points in self.loops])
        elif cmd=='loop':self.loop=op['index']
        else:raise ValueError('Unknown Panel Builder command.')
        if cmd not in ('undo','redo','select','point') and self.items!=old[0]:
            self.past.append(old)
            del self.past[:-60]
            self.future.clear()
        if cmd in ('undo','redo','delete','select','new','fill','mirror','paste','duplicate','pick','xyz','remove') or 'owner' in op.get('values',{}):
            self.loops=[];self.loop=-1
        return self.frame()
