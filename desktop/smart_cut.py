"""Route panel borders on a temporary triangulation. Never edit the source OBJ."""
from collections import defaultdict
from heapq import heappush,heappop
from math import dist,hypot,inf
from workshop import sub,cross,unit
from fitting import face_key,vertex_key,surface_loop


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def edge(a,b):
    return (a,b) if a<b else (b,a)


def weights(point,tri):
    a,b,c=tri
    u,v,w=sub(b,a),sub(c,a),sub(point,a)
    n=cross(u,v)
    norm=dot(n,n)
    if norm<1e-12 or abs(dot(n,w))>.002*norm**.5:return
    s=dot(cross(w,v),n)/norm
    t=dot(cross(u,w),n)/norm
    bary=(1-s-t,s,t)
    if min(bary)>=-1e-6:return bary


def mix(vertices,bary):
    # Interpolate the source UVs separately for each side of a texture seam.
    pos,normal,uv=[tuple(sum(a*b for a,b in zip(bary,values)) for values in zip(*field))
                   for field in zip(*vertices)]
    return pos,unit(normal),uv


class Mesh:
    def __init__(self,body):
        self.tris={}
        self.links=defaultdict(set)
        self.index=0
        self.origins=defaultdict(set)
        for slot,faces in body.items():
            for tri in faces:
                key=face_key(v[0] for v in tri)
                self.add(slot,tri,key)

    def fork(self):
        # Hover paths insert temporary points. Share the index, copying affected
        # adjacency sets only when an edge is split.
        other=Mesh({})
        other.tris=self.tris.copy()
        other.links=self.links.copy()
        other.origins=self.origins.copy()
        other.index=self.index
        other.shared=self
        return other

    def writable(self,table,key):
        items=table[key]
        if hasattr(self,'shared'):
            original=self.shared.links if table is self.links else self.shared.origins
            if items is original.get(key):
                table[key]=items=items.copy()
        return items

    def add(self,slot,tri,origin):
        i=self.index
        self.index+=1
        points=tuple(vertex_key(v[0]) for v in tri)
        self.tris[i]=(slot,tri,origin,points)
        self.writable(self.origins,origin).add(i)
        for p in points:self.writable(self.links,p).add(i)

    def split(self,i,p,bary):
        slot,tri,origin,points=self.tris.pop(i)
        self.writable(self.origins,origin).remove(i)
        for v in set(points):self.writable(self.links,v).remove(i)
        v=mix(tri,bary)
        # Use a common position on welded edges even across UV duplicates.
        v=(p,v[1],v[2])
        for j in range(3):
            if bary[j]>1e-8:self.add(slot,(tri[j-2],tri[j-1],v),origin)

    def divide(self,side,p):
        a,b=side
        t=dist(a,p)/dist(a,b)
        for i in sorted(self.links[a]&self.links[b]):
            vs=self.tris[i][3]
            if len(set(vs))==3:
                self.split(i,p,tuple(1-t if v==a else t if v==b else 0 for v in vs))

    def insert(self,point,face):
        origin=face_key(face)
        for i in sorted(self.origins.get(origin,())):
            vs=self.tris[i][3]
            for v in vs:
                if dist(v,point)<.003:return v
            for j,a in enumerate(vs):
                b=vs[j-1]
                u=sub(b,a)
                if dot(u,u)<1e-8:continue
                t=dot(sub(point,a),u)/dot(u,u)
                q=vertex_key(x+t*y for x,y in zip(a,u))
                if 0<t<1 and dist(q,point)<.002:
                    self.divide(edge(a,b),q)
                    return q
            bary=weights(point,vs)
            if bary:
                p=vertex_key(point)
                self.split(i,p,bary)
                return p
        raise ValueError('Surface changed. Clear the 3D trace and pick the panel again.')

    def feature(self,a,b):
        owners=self.links[a]&self.links[b]
        if len(owners)!=2:return True
        normals=[]
        seams=set()
        for i in owners:
            slot,tri,origin,vs=self.tris[i]
            x,y,z=vs
            normals.append(unit(cross(sub(y,x),sub(z,x))))
            seams.add((slot,tuple(tri[vs.index(a)][2]),tuple(tri[vs.index(b)][2])))
        return len(seams)>1 or abs(dot(*normals))<.945

    def route(self,start,end,blocked,strength):
        # Add candidate edge crossings nearest the requested chord. Traversal
        # within a face can go directly between crossings, bypassing diagonals.
        direction=sub(end,start)
        length=dot(direction,direction)
        if length<.0001:raise ValueError('Pick distinct points.')
        samples={}
        crossing={}
        def sample(a,b):
            side=edge(a,b)
            if side not in samples:
                u=sub(b,a)
                w=sub(start,a)
                den=dot(u,u)*length-dot(u,direction)**2
                q=None
                if den>1e-9:
                    t=(dot(w,u)*length-dot(w,direction)*dot(u,direction))/den
                    if 0<t<1:
                        v=vertex_key(x+t*y for x,y in zip(a,u))
                        if min(dist(a,v),dist(b,v))>.005 and v not in self.links:
                            q=v
                            crossing[v]=side
                samples[side]=q
            return samples[side]
        def incident(p):
            if p in crossing:
                a,b=crossing[p]
                return self.links[a]&self.links[b]
            return self.links[p]
        todo=[(0,0,start)]
        cost={start:0}
        prev={}
        discount=.38*strength
        while todo:
            _,g,p=heappop(todo)
            if g>cost[p]:continue
            if p==end:
                route=[end]
                while route[-1]!=start:route.append(prev[route[-1]])
                route.reverse()
                for v in route:
                    if v in crossing:self.divide(crossing[v],v)
                return route
            for i in sorted(incident(p)):
                vs=self.tris[i][3]
                if len(set(vs))<3:continue
                for q in (*vs,*(sample(a,vs[j-1]) for j,a in enumerate(vs))):
                    if q is None or q==p or q in blocked:continue
                    feature=p in vs and q in vs and discount and self.feature(p,q)
                    step=g+dist(p,q)*(1-discount if feature else 1)
                    if step+1e-9>=cost.get(q,inf):continue
                    cost[q]=step
                    prev[q]=p
                    heappush(todo,(step+(1-discount)*dist(q,end),step,q))
        raise ValueError('No connected path. Pick a closer point or use Include face for detached trim.')


def build(body,surface,preview=False,cache=None):
    loop=surface['loop']
    faces=surface.get('sources',[])
    if not (2 if preview else 3)<=len(loop)<=128 or len(faces)!=len(loop):
        raise ValueError('Pick 3–128 points on the surface.')
    if preview and cache is not None:
        if cache.get('body') is not body:
            cache.update(mesh=Mesh(body),body=body)
        mesh=cache['mesh'].fork()
    else:
        mesh=Mesh(body)
    picks=[mesh.insert(p,f) for p,f in zip(loop,faces)]
    if len(set(picks))!=len(picks):raise ValueError('Pick distinct points. The loop closes automatically.')
    strength=max(0,min(1,surface.get('strength',.65)))
    path=[picks[0]]
    for a,b in zip(picks,picks[1:]+([] if preview else picks[:1])):
        chain=mesh.route(a,b,(set(picks)|set(path))-{a,b},strength)
        path.extend(chain[1:])
    if preview:return path
    path.pop()
    for a,b in zip(path,path[1:]+path[:1]):
        if not mesh.links[a]&mesh.links[b]:
            raise ValueError('The cut crosses itself. Undo the last point and adjust the loop.')
    parents=defaultdict(set)
    refined=defaultdict(list)
    for slot,tri,origin,vs in mesh.tris.values():
        refined[slot].append(tri)
        parents[origin].add(tuple(sorted(vs)))
    seed=surface.get('inside')
    region,_=surface_loop({f for keys in parents.values() for f in keys},path,seed=seed,exact=True)
    return refined,region,path,parents
