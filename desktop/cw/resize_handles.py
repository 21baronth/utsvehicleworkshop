"""Local-axis resizing shared by mouse handles and geometry checks."""
import copy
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
