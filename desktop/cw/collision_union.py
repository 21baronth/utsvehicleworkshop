"""Shape-preserving compound union of collision boxes, without voxel expansion."""
import copy
import math
import numpy as np
from .mesh_fill import condense_grid

def union_boxes(shapes):
    from .collision_core import quaternion,rotate
    enabled=sum(s['mode']!='NoCollision' for s in shapes)
    if enabled<2:raise ValueError('At least two enabled collision shapes are needed to merge.')
    groups={}
    for index,s in enumerate(shapes):
        if s['kind']=='Box' and s['mode']!='NoCollision':
            # Different orientations or collision modes stay distinct. A compound
            # union can retain overlapping members without enlarging its volume.
            key=(tuple(s['rotation']),s['mode'],bool(s['mass']))
            groups.setdefault(key,[]).append((index,s))
    replacements={};removed=set()
    for (rotation,mode,mass),members in groups.items():
        if len(members)<2:continue
        q=quaternion(rotation);inverse=(-q[0],-q[1],-q[2],q[3]);bounds=[]
        for _,s in members:
            center=np.array(rotate(s['center'],inverse));half=np.array(s['size'])/2
            bounds.append((center-half,center+half))
        # Face coordinates are exact input boundaries, not a fixed-size voxel
        # grid. Every compressed cell is wholly inside or outside each box.
        axes=[np.unique([bound[side][i] for bound in bounds for side in (0,1)]) for i in range(3)]
        dims=tuple(len(axis)-1 for axis in axes)
        if math.prod(dims)<=160000:
            grid=np.zeros(dims,dtype=bool)
            for lo,hi in bounds:
                start=[int(np.searchsorted(axes[i],lo[i])) for i in range(3)]
                end=[int(np.searchsorted(axes[i],hi[i])) for i in range(3)]
                grid[tuple(slice(a,b) for a,b in zip(start,end))]=True
            cells,_=condense_grid(grid)
            merged=[(np.array([axes[i][a[i]] for i in range(3)]),np.array([axes[i][b[i]] for i in range(3)])) for a,b in cells]
        else:
            # Large coordinate sets use exact pairwise merging, never a coarser
            # grid or a bounding envelope which would seal cabin openings.
            merged=[(a.copy(),b.copy()) for a,b in bounds]
        changed=True
        while changed:
            changed=False
            for i in range(len(merged)):
                if changed:break
                a,b=merged[i]
                for j in range(i+1,len(merged)):
                    c,d=merged[j];lo=np.minimum(a,c);hi=np.maximum(b,d)
                    contained=(np.all(a<=c) and np.all(b>=d)) or (np.all(c<=a) and np.all(d>=b))
                    identical_axes=[axis for axis in range(3) if a[axis]==c[axis] and b[axis]==d[axis]]
                    touching=False
                    if len(identical_axes)>=2:
                        axis=next((k for k in range(3) if k not in identical_axes),0)
                        touching=max(a[axis],c[axis])<=min(b[axis],d[axis])
                    if contained or touching:
                        merged[i]=(lo,hi);merged.pop(j);changed=True;break
        # Keep original geometry and properties if condensation cannot reduce
        # count. Arbitrary rotated hulls and disconnected pieces are never lost.
        if len(merged)>=len(members):continue
        created=[]
        for lo,hi in merged:
            created.append({'kind':'Box','label':f'Merged union {len(created)+1}','raw':'','center':list(rotate((lo+hi)/2,q)),'size':(hi-lo).tolist(),'rotation':list(rotation),'scale':[1,1,1],'mode':mode,'mass':mass,'vertices':[]})
        first=members[0][0];replacements[first]=created;removed.update(index for index,_ in members)
    result=[]
    for index,s in enumerate(shapes):
        if index in replacements:result.extend(replacements[index])
        elif index not in removed:result.append(copy.deepcopy(s))
    return result,enabled
