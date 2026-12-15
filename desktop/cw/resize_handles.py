"""Local-axis resizing shared by mouse handles and geometry checks."""
import copy, math
from .collision_core import quaternion,rotate

def geometry(shape):
    kind=shape['kind'];q=quaternion(shape['rotation'])
    axes=[rotate(tuple(int(i==k) for i in range(3)),q) for k in range(3)]
    offset=[0,0,0]
    if kind=='Box':half=[v/2 for v in shape['size']]
    elif kind=='Convex':
        lo=[min(v[k] for v in shape['vertices'])*shape['scale'][k] for k in range(3)]
        hi=[max(v[k] for v in shape['vertices'])*shape['scale'][k] for k in range(3)]
        half=[(b-a)/2 for a,b in zip(lo,hi)];offset=rotate([(a+b)/2 for a,b in zip(lo,hi)],q)
    else:half=[shape['Radius']]*3
    if kind=='Capsule':half[2]+=shape['Length']/2
    return [a+b for a,b in zip(shape['center'],offset)],axes,half

def resized(source,axis,delta,uniform=False):
    result=copy.deepcopy(source);center,_,half=geometry(source)
    factor=max(.01,(half[axis]+delta)/max(half[axis],.001))
    if source['kind']=='Box':
        result['size']=[max(.1,v*factor) if uniform or k==axis else v for k,v in enumerate(source['size'])]
    elif source['kind']=='Convex':
        result['scale']=[max(.001,v*factor) if uniform or k==axis else v for k,v in enumerate(source['scale'])]
        updated,_,_=geometry(result)
        result['center']=[v+a-b for v,a,b in zip(result['center'],center,updated)]
    elif source['kind']=='Sphere':result['Radius']=max(.1,source['Radius']+delta)
    elif uniform:
        result['Radius']=max(.1,source['Radius']*factor);result['Length']=max(.1,source['Length']*factor)
    elif axis==2:result['Length']=max(.1,source['Length']+2*delta)
    else:result['Radius']=max(.1,source['Radius']+delta)
    return result


def adjust_box(source,handle,dx,dy,yaw,pitch,zoom,snap=False):
    from .collision_core import euler
    result=copy.deepcopy(source)
    if handle>=6:
        k=handle-6
        value=source['rotation'][k]+dx*.5
        result['rotation'][k]=5*round(value/5) if snap else value
        return result
    k=handle//2
    sign=1 if handle%2 else -1
    center,axes,_=geometry(source)
    old=[sign*v*source['size'][k] for v in axes[k]]
    cy,sy=math.cos(yaw),math.sin(yaw)
    cp,sp=math.cos(pitch),math.sin(pitch)
    right=(-sy,cy,0)
    up=(-cy*sp,-sy*sp,cp)
    # Keep the other end fixed and preserve the hidden depth component.
    x,y=[sum(a*b for a,b in zip(old,v)) for v in (right,up)]
    u,v=x+dx/zoom,y-dy/zoom
    length=math.hypot(u,v)
    if length<.1:return result
    if snap:
        angle=math.radians(round(math.degrees(math.atan2(v,u))/5)*5)
        u,v=length*math.cos(angle),length*math.sin(angle)
    new=[a+(u-x)*b+(v-y)*c for a,b,c in zip(old,right,up)]
    size=math.hypot(*new)
    result['size'][k]=size
    result['center']=[c+(b-a)/2 for c,a,b in zip(center,old,new)]
    # Shortest arc aligns the selected local axis without rolling the panel.
    a=[sign*t for t in axes[k]]
    b=[t/size for t in new]
    arc=[a[i-2]*b[i-1]-a[i-1]*b[i-2] for i in range(3)]+[1+sum(i*j for i,j in zip(a,b))]
    norm=math.hypot(*arc)
    if norm<1e-9:arc=[*axes[(k+1)%3],0]
    else:arc=[t/norm for t in arc]
    x,y,z,w=arc
    i,j,h,t=quaternion(source['rotation'])
    result['rotation']=euler((w*i+x*t+y*h-z*j,w*j+y*t+z*i-x*h,w*h+z*t+x*j-y*i,w*t-x*i-y*j-z*h))
    return result
