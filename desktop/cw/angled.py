"""Tight one-axis oriented bounds in component coordinates (Unreal centimetres)."""
from math import atan2, cos, degrees, pi, sin, prod
from .collision_core import shape_points

def hull(points):
    pts=sorted(set(points))
    def chain(seq):
        out=[]
        for p in seq:
            while len(out)>1:
                a,b=out[-2:]
                if (b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]):break
                out.pop()
            out.append(p)
        return out[:-1]
    return chain(pts)+chain(reversed(pts)) or pts

def fit(points,minimum=2.0):
    """Search projected hull edges, retaining all vertices in the fitted box."""
    points=list(points)
    if not points:raise ValueError('No geometry available for the angled box.')
    spans=[(min(c),max(c)) for c in zip(*points)]
    center=[(a+b)/2 for a,b in spans]
    size=[max(b-a,minimum) for a,b in spans]
    original=best=prod(size)
    result=[center,size,[0.,0.,0.]]
    for axis,(i,j) in enumerate(((0,2),(0,1),(1,2))):
        outline=hull((p[i],p[j]) for p in points)
        angles=set()
        for a,b in zip(outline,outline[1:]+outline[:1]):
            angle=(atan2(b[1]-a[1],b[0]-a[0])+pi/4)%(pi/2)-pi/4
            angles.add(round(angle,8))
        # Bound work on high-resolution curved meshes.
        for angle in sorted(angles)[::max(1,(len(angles)+127)//128)]:
            c,s=cos(angle),sin(angle)
            u=[x*c+y*s for x,y in outline]
            v=[y*c-x*s for x,y in outline]
            dims=size[:]
            dims[i]=max(minimum,max(u)-min(u))
            dims[j]=max(minimum,max(v)-min(v))
            if prod(dims)>=best*(1-1e-7):continue
            best=prod(dims)
            x,y=(max(u)+min(u))/2,(max(v)+min(v))/2
            pos=center[:]
            pos[i],pos[j]=x*c-y*s,x*s+y*c
            rot=[0.,0.,0.]
            rot[axis]=degrees(angle)*(-1 if axis==2 else 1)
            result=[pos,dims,rot]
    return result,best/original

def angled_box(shapes,indices,vertices=None):
    indices=sorted(set(indices))
    if vertices is None and len(indices)<2:
        raise ValueError('Select at least two steps, or fit the entire mesh.')
    if any(not 0<=i<len(shapes) for i in indices):raise ValueError('Invalid selection')
    selected=[shapes[i] for i in indices]
    if any(s['kind']!='Box' or s.get('locked') or s['mode']=='NoCollision' for s in selected):
        raise ValueError('Only unlocked, active boxes can be replaced.')
    flags={(s['mode'],bool(s['mass'])) for s in selected}
    if len(flags)>1:raise ValueError('Choose boxes with matching collision mode and mass settings.')
    mode,mass=next(iter(flags),('QueryAndPhysics',False))
    points=vertices if vertices is not None else [p for s in selected for p in shape_points(s)]
    (center,size,rotation),_=fit(points,2.0 if vertices is not None else 0.01)
    if not any(rotation) and vertices is None:
        raise ValueError('No slope found. Select only the steps along one slope, or fit the mesh.')
    box=dict(kind='Box',label='Slope fit',raw='',center=center,size=size,rotation=rotation,
             scale=[1,1,1],mode=mode,mass=mass,vertices=[],generated='slope')
    result=[s for i,s in enumerate(shapes) if i not in indices]+[box]
    if len(result)>1000:raise ValueError('Maximum 1000 collision shapes')
    return result

def panel_box(faces):
    """Use a single box only if the projected panel has no substantial openings."""
    from .collision_core import rotate,quaternion
    box,ratio=fit({tuple(p) for face in faces for p in face})
    center,size,angles=box
    thin,i,j=sorted(range(3),key=size.__getitem__)
    if ratio>=.70 or size[thin]>=.28*size[i] or not any(angles):return None
    q=quaternion(angles)
    inverse=(-q[0],-q[1],-q[2],q[3])
    def project(p):
        v=rotate([a-b for a,b in zip(p,center)],inverse)
        return v[i]/size[i]+.5,v[j]/size[j]+.5
    n=20
    missed={(a,b) for a in range(n) for b in range(n)}
    for face in faces:
        (x,y),(u,v),(w,h)=map(project,face)
        u-=x;v-=y;w-=x;h-=y
        det=u*h-v*w
        if abs(det)<1e-12:continue
        for a in range(max(0,int(n*(x+min(0,u,w)))),min(n,int(n*(x+max(0,u,w)))+1)):
            for b in range(max(0,int(n*(y+min(0,v,h)))),min(n,int(n*(y+max(0,v,h)))+1)):
                if (a,b) not in missed:continue
                dx=(a+.5)/n-x;dy=(b+.5)/n-y
                m=(dx*h-dy*w)/det;t=(dy*u-dx*v)/det
                if min(m,t,1-m-t)>=-1e-7:missed.remove((a,b))
        if not missed:break
    if len(missed)>.12*n*n or any(1<a<n-2 and 1<b<n-2 for a,b in missed):return None
    return box
