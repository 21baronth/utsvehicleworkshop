"""Coarse, budget-driven compound boxes; deliberately sacrifices small details."""
import copy, heapq, math
from .collision_core import shape_points, quaternion, rotate

def bounds(shape):
    if shape['kind'] in ('Sphere','Capsule'):
        r=shape['Radius'];half=shape.get('Length',0)/2 if shape['kind']=='Capsule' else 0
        axis=rotate((0,0,1),quaternion(shape['rotation']))
        extent=[r+abs(v)*half for v in axis]
        return ([v-e for v,e in zip(shape['center'],extent)], [v+e for v,e in zip(shape['center'],extent)])
    points=shape_points(shape)
    return ([min(p[k] for p in points) for k in range(3)], [max(p[k] for p in points) for k in range(3)])

def simplify(shapes,target=12,cancel=None,progress=lambda text:None):
    if isinstance(target,bool) or int(target)!=target or not 1<=target<=256:raise ValueError('Target must be 1–256 active pieces.')
    def check():
        if cancel is not None and cancel.is_set():raise ValueError('Cancelled')
    check()
    active=[s for s in shapes if s['mode']!='NoCollision'];before=len(active)
    groups={(s['mode'],s['mass']) for s in active}
    limit=max(int(target),len(groups))
    if before<=limit:return copy.deepcopy(shapes),dict(before=before,after=before,target=target,groups=len(groups))
    nodes={i:dict(lo=lo,hi=hi,group=(s['mode'],s['mass'])) for i,s in enumerate(active) for lo,hi in [bounds(s)]}
    heap=[];nextid=len(nodes)
    def volume(lo,hi):return math.prod(b-a for a,b in zip(lo,hi))
    def pair(i,j):
        a,b=nodes[i],nodes[j]
        if a['group']!=b['group']:return
        lo=[min(x,y) for x,y in zip(a['lo'],b['lo'])];hi=[max(x,y) for x,y in zip(a['hi'],b['hi'])]
        overlap=math.prod(max(0,min(x,y)-max(u,v)) for x,y,u,v in zip(a['hi'],b['hi'],a['lo'],b['lo']))
        added=max(0,volume(lo,hi)-volume(a['lo'],a['hi'])-volume(b['lo'],b['hi'])+overlap)
        # Prefer the least added empty space; break ties toward compact pieces.
        heapq.heappush(heap,(added,volume(lo,hi),i,j,lo,hi))
    for i in nodes:
        check()
        for j in range(i+1,len(nodes)):pair(i,j)
    while len(nodes)>limit:
        check()
        _,_,i,j,lo,hi=heapq.heappop(heap)
        if i not in nodes or j not in nodes:continue
        group=nodes.pop(i)['group'];del nodes[j]
        nodes[nextid]=dict(lo=lo,hi=hi,group=group)
        for k in list(nodes):
            if k!=nextid:pair(k,nextid)
        nextid+=1
        progress(f'Simplifying: {len(nodes)} active pieces → target {limit}')
    # Original cooked hull slots must remain in order for native data indexing.
    result=[]
    for s in shapes:
        if s['mode']=='NoCollision' or s['kind']=='Convex':
            s=copy.deepcopy(s);s['mode']='NoCollision';result.append(s)
    for i,n in enumerate(nodes.values()):
        lo,hi=n['lo'],n['hi']
        result.append(dict(kind='Box',label=f'Simplified box {i+1}',raw='',center=[(a+b)/2 for a,b in zip(lo,hi)],size=[max(.001,b-a) for a,b in zip(lo,hi)],rotation=[0,0,0],scale=[1,1,1],vertices=[],mode=n['group'][0],mass=n['group'][1],simplified=True))
    return result,dict(before=before,after=len(nodes),target=target,groups=len(groups))
