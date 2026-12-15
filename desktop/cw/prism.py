"""Editable side-profile triangles. Only the exporter splits the longest edge."""
import base64
import hashlib
import math
import struct
from .prism_data import PRISM, LAYOUTS


def vertices(left,right,height):
    return [[x,y,z] for x,z in ((-left,0),(right,0),(0,height)) for y in (-50,50)]


def triangle(points,width,depth=0.):
    """Make a triangular prism from three X,Z points in any winding order."""
    if len(points)!=3 or not all(len(p)==2 and all(math.isfinite(x) and abs(x)<1e6 for x in p) for p in points):
        raise ValueError('Click three points on the side profile.')
    if not .5<=width<=10000 or not math.isfinite(depth):
        raise ValueError('Enter a width from 0.5 to 10000 cm.')
    a,b,c=max(((points[i-2],points[i-1],points[i]) for i in range(3)),key=lambda t:math.dist(t[0],t[1]))
    if (b[0]-a[0])*(c[1]-a[1])<(b[1]-a[1])*(c[0]-a[0]):a,b=b,a
    length=math.dist(a,b)
    if length<1:raise ValueError('Draw a larger triangle.')
    x,z=(b[0]-a[0])/length,(b[1]-a[1])/length
    left=(c[0]-a[0])*x+(c[1]-a[1])*z
    right=length-left
    height=(c[1]-a[1])*x-(c[0]-a[0])*z
    if min(left,right)<.05 or height<.5:
        raise ValueError('Choose three distinct corners with more separation.')
    return dict(kind='Convex',label='Triangle',triangle=True,raw='',
                center=[a[0]+left*x,depth,a[1]+left*z],
                rotation=[math.degrees(math.atan2(z,x)),0.,0.],
                size=[length,width,height],scale=[1.,width/100,1.],
                vertices=vertices(left,right,height),mass=False,mode='QueryAndPhysics')


def expand(shapes):
    """Two complementary right prisms have a shared origin at the altitude foot."""
    result=[]
    for shape in shapes:
        if not shape.get('triangle'):
            result.append(shape)
            continue
        pts=shape['vertices']
        if shape['kind']!='Convex' or shape.get('raw') or shape.get('_cooked') or len(pts)!=6:
            raise ValueError('Invalid triangular prism.')
        left,right,height=-pts[0][0],pts[2][0],pts[4][2]
        if pts!=vertices(left,right,height) or not all(.049<=v<1e6 for v in (left,right,height)):
            raise ValueError('Invalid triangle corners.')
        sx,sy,sz=shape['scale']
        for sign,run in ((-1,left),(1,right)):
            dims=[run*sx/100,sy,height*sz/100]
            if not all(.0001<=v<=10000 for v in dims):raise ValueError('Triangle dimensions are out of range.')
            part=dict(shape,scale=dims,vertices=unit(sign),_cooked=streams(sign))
            del part['triangle']
            result.append(part)
    if len(result)>1000:raise ValueError('Limit of 1000 shapes. Each triangle uses two convex pieces.')
    return result


def unit(sign):
    return [[x,y,z] for x,z in ((0,0),(100*sign,0),(0,100)) for y in (-50,50)]


def streams(sign):
    return PRISM if sign==1 else dict(normal=PRISM['mirrored'],mirrored=PRISM['normal'])


def portable_append(bulk,additions,expected):
    """Only reuse verified stream boundaries on a byte-identical stock container."""
    lengths=LAYOUTS.get(hashlib.sha256(bulk).hexdigest())
    if lengths is None:return None
    for s in additions:
        if not any(s['vertices']==unit(sign) and s['_cooked']==streams(sign) for sign in (-1,1)):
            return None
    endian,n,m,t=struct.unpack_from('<BIII',bulk)
    if endian!=1 or n!=expected or m!=expected or list(map(len,lengths))!=[n,m]:
        raise ValueError('Unexpected stock physics container.')
    output=bytearray(struct.pack('<BIII',1,n+len(additions),m+len(additions),t))
    at=13
    for sizes,key in zip(lengths,('normal','mirrored')):
        end=at+sum(sizes)
        output.extend(bulk[at:end])
        for s in additions:
            output.append(1)
            output.extend(base64.b64decode(s['_cooked'][key],validate=True))
        at=end
    output.extend(bulk[at:])
    return bytes(output)



def face_prism(face,width):
    """Orient a wedge in the actual plane of an exposed mesh triangle."""
    a,b,c=max(((face[i-2],face[i-1],face[i]) for i in range(3)),key=lambda t:math.dist(t[0],t[1]))
    length=math.dist(a,b)
    if length<1:return None
    x=[(v-u)/length for u,v in zip(a,b)]
    left=sum((v-u)*t for u,v,t in zip(a,c,x))
    foot=[u+left*t for u,t in zip(a,x)]
    height=math.dist(foot,c)
    if min(left,length-left)<.1 or height<max(.5,width*.5):return None
    z=[(v-u)/height for u,v in zip(foot,c)]
    y=[z[(i+1)%3]*x[(i+2)%3]-z[(i+2)%3]*x[(i+1)%3] for i in range(3)]
    # Avoid the pitch singularity in UE rotator serialization.
    if abs(x[2])>.99999:return None
    angles=[math.degrees(t) for t in (math.asin(x[2]),math.atan2(x[1],x[0]),math.atan2(-y[2],z[2]))]
    shape=triangle([[0,0],[length,0],[left,height]],width)
    shape.update(center=foot,rotation=angles,generated='surface-fit')
    return shape


def tapered_faces(faces,layer,u,v,du,dv,thickness):
    """Use whole exposed faces only. Keep coplanar rectangular pairs together."""
    groups={}
    for key,hit in layer.items():groups.setdefault(hit[4],[]).append(key)
    edges={}
    planar={}
    for i,keys in groups.items():
        f=faces[i]
        for p,q in zip(f,(f[1],f[2],f[0])):
            edge=tuple(sorted((tuple(p),tuple(q))))
            j=edges.get(edge)
            if j is not None:
                a,b=layer[keys[0]][1:3]
                s,t=layer[groups[j][0]][1:3]
                if (a-s)**2+(b-t)**2<.01:
                    planar.setdefault(i,set()).add(j)
                    planar.setdefault(j,set()).add(i)
            edges[edge]=i
    def area(i):
        p,q,r=faces[i]
        return abs((p[u]-q[u])*(r[v]-q[v])-(p[v]-q[v])*(r[u]-q[u]))*.5
    for i,keys in groups.items():
        if len(keys)<4:continue
        projected=area(i)
        if len(keys)*du*dv<.76*projected:continue
        # Do not turn rectangular quads or tessellated flat panels into many hulls.
        nearby=planar.get(i,set())
        if len(nearby)>1:continue
        if nearby:
            j=next(iter(nearby))
            if len(planar[j])>1:continue
            points=[p for k in (i,j) for p in faces[k]]
            rectangle=math.prod(max(p[k] for p in points)-min(p[k] for p in points) for k in (u,v))
            if projected+area(j)>.8*rectangle:continue
        shape=face_prism(faces[i],thickness)
        if shape is None:continue
        a,b=layer[keys[0]][1:3]
        for k in keys:del layer[k]
        yield len(keys)*du*dv*math.sqrt(1+a*a+b*b),shape
