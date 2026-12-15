"""Conservative triangle voxelization, exterior flood fill, and exact box merging.

Only the generated collision approximation uses voxels; source mesh is untouched.
"""
from collections import deque
import math
from itertools import permutations
import numpy as np

class FillCancelled(Exception):pass

def generate_compact_collision(vertices,triangles,cell_size=10.,max_boxes=512,cancel=None,progress=None,existing_shapes=(),target_boxes=24,slopes=True):
    """Explicit compact mode trades voxel resolution for a bounded box count.

    A zero target keeps the requested grid and only performs exact consolidation.
    """
    if not isinstance(target_boxes,int) or not 0<=target_boxes<=512:raise ValueError('Box budget must be an integer from 0 to 512.')
    if target_boxes==0:return generate_collision(vertices,triangles,cell_size,max_boxes,cancel,progress,existing_shapes)
    if not math.isfinite(cell_size) or not 0<cell_size<=10000:raise ValueError('Cell size must be positive and at most 10000 cm.')
    target=min(target_boxes,max_boxes);current=cell_size;initial_count=None
    for attempt in range(12):
        if cancel is not None and cancel.is_set():raise FillCancelled()
        def report(text):
            if progress:progress(f'{current:g} cm grid · target {target} boxes · {text}')
        # Permit a provisional exact cover above the final budget. Nothing is
        # applied until the target is satisfied; never drop leftover shapes.
        boxes,stats=generate_collision(vertices,triangles,current,500000,cancel,report,existing_shapes,slopes)
        if initial_count is None:initial_count=stats['boxes_before_condensing']
        if len(boxes)<=target:
            for box in boxes:box['fill_cell_size']=current
            stats.update(requested_cell_size=cell_size,initial_boxes=initial_count,target_boxes=target,coarsened=current>cell_size)
            return boxes,stats
        current=round(current*1.4,6)
        if current>10000:break
    raise ValueError('Cannot meet the compact box budget. Raise the budget or choose 0 for exact-grid condensation. Nothing was added.')

def condense_grid(occupied,check=lambda:None,progress=lambda text:None):
    """Exact union cover: try all growth orders, expand, discard redundant boxes.

    Overlap between new boxes is permitted, but no empty/excluded cell is added.
    """
    points=np.argwhere(occupied);dims=occupied.shape;best=None;baseline=0
    def region(a,b):return tuple(slice(int(x),int(y)) for x,y in zip(a,b))
    for trial,order in enumerate(permutations((2,1,0))):
        check();progress(f'Condensing collision boxes · layout {trial+1} / 6…')
        remaining=occupied.copy();boxes=[]
        # Vary both traversal and growth to avoid preferring long narrow strips.
        sorted_points=points if trial==0 else points[np.lexsort(tuple(points[:,axis] for axis in order))]
        for index,a in enumerate(sorted_points):
            if index%2048==0:check()
            if not remaining[tuple(a)]:continue
            b=a+1
            for axis in order:
                while b[axis]<dims[axis]:
                    lower=a.copy();upper=b.copy();lower[axis]=b[axis];upper[axis]+=1
                    if not remaining[region(lower,upper)].all():break
                    b[axis]+=1
            remaining[region(a,b)]=False;boxes.append((a.copy(),b.copy()))
        if trial==0:baseline=len(boxes)
        if best is None or len(boxes)<len(best):best=boxes.copy()
        expanded=[];seen=set()
        for a,b in boxes:
            check();a=a.copy();b=b.copy()
            for axis in order:
                while a[axis]>0:
                    lower=a.copy();upper=b.copy();lower[axis]-=1;upper[axis]=a[axis]
                    if not occupied[region(lower,upper)].all():break
                    a[axis]-=1
                while b[axis]<dims[axis]:
                    lower=a.copy();upper=b.copy();lower[axis]=b[axis];upper[axis]+=1
                    if not occupied[region(lower,upper)].all():break
                    b[axis]+=1
            key=tuple(a)+tuple(b)
            if key not in seen:seen.add(key);expanded.append((a,b))
        counts=np.zeros(occupied.shape,dtype=np.int32)
        for a,b in expanded:counts[region(a,b)]+=1
        retained=[]
        for a,b in sorted(expanded,key=lambda box:int(np.prod(box[1]-box[0]))):
            check();view=counts[region(a,b)]
            if (view>1).all():view-=1
            else:retained.append((a,b))
        if len(retained)<len(best):best=retained
        if len(best)<=1:break
    return best or [],baseline

def slope_pieces(v,tri,occupied,lo,hi,cell,check):
    """Fit broad sloping faces before the grid cover. Leave gaps and flat runs alone."""
    from .collision_core import quaternion,rotate
    faces=v[tri]
    normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
    lengths=np.linalg.norm(normals,axis=1)
    normals/=np.maximum(lengths[:,None],1e-12)
    groups={}
    # Collect nearly coplanar triangles regardless of winding. The least
    # significant normal component identifies the axis spanning the slope.
    for axis,(i,j,k) in enumerate(((0,2,1),(0,1,2),(1,2,0))):
        valid=(np.abs(normals[:,k])<.06)&(np.minimum(abs(normals[:,i]),abs(normals[:,j]))>.08)
        for idx in np.flatnonzero(valid):
            angle=math.atan2(-normals[idx,i],normals[idx,j])
            angle=(angle+math.pi/2)%math.pi-math.pi/2
            x,y=faces[idx,0,[i,j]]-lo[[i,j]]
            offset=y*math.cos(angle)-x*math.sin(angle)
            key=(axis,round(math.degrees(angle)),round(offset/(cell*.35)))
            groups.setdefault(key,[]).append((idx,angle,lengths[idx]/2))
    result=[]
    ranked=sorted(groups.items(),key=lambda g:-sum(t[2] for t in g[1]))
    for (axis,_,_),items in ranked[:96]:
        check()
        area=sum(t[2] for t in items)
        if area<4*cell**2:break
        angle=sum(t[1]*t[2] for t in items)/area
        rotation=[0.,0.,0.]
        rotation[axis]=math.degrees(angle)*(-1 if axis==2 else 1)
        q=quaternion(rotation)
        basis=np.array([rotate(a,q) for a in np.eye(3)]).T
        points=faces[[t[0] for t in items]].reshape(-1,3)
        local=points@basis
        low,high=local.min(0),local.max(0)
        thickness=(2,1,2)[axis]
        run=(0,0,1)[axis]
        span=(1,2,0)[axis]
        dims=high-low
        if dims[thickness]>.7*cell or dims[run]<3*cell:continue
        if area<.72*dims[run]*dims[span]:continue
        # Require a real change in elevation, not a slightly skewed flat panel.
        if dims[run]*min(abs(math.sin(angle)),abs(math.cos(angle)))<.95*cell:continue
        start=np.maximum(0,np.floor((points.min(0)-lo)/cell).astype(int)-1)
        stop=np.minimum(occupied.shape,np.ceil((points.max(0)-lo)/cell).astype(int)+1)
        cells=np.argwhere(occupied[tuple(map(slice,start,stop))])+start
        if len(cells)<3:continue
        lower=lo+cells*cell
        upper=np.minimum(hi,lower+cell)
        flat=hi-lo<cell*1e-8
        lower[:,flat]=lo[flat]-cell/2
        upper[:,flat]=hi[flat]+cell/2
        centers=((lower+upper)/2)@basis
        radius=((upper-lower)/2)@np.abs(basis)
        select=(centers[:,thickness]+radius[:,thickness]>=low[thickness]-1e-6)&(centers[:,thickness]-radius[:,thickness]<=high[thickness]+1e-6)
        for d in (run,span):
            select&=(centers[:,d]>=low[d]-1e-6)&(centers[:,d]<=high[d]+1e-6)
        if select.sum()<3:continue
        # Sample the proposed patch for holes, including cells already covered
        # by existing collision. Do not bridge windows or disconnected islands.
        steps=np.maximum(1,np.ceil(dims/cell*1.5).astype(int))
        samples=np.indices((steps[run],steps[span])).reshape(2,-1).T
        plane=np.tile((low+high)/2,(len(samples),1))
        for n,d in enumerate((run,span)):
            plane[:,d]=low[d]+(samples[:,n]+.5)*dims[d]/steps[d]
        ids=np.floor((plane@basis.T-lo)/cell).astype(int)
        ids=np.clip(ids,0,np.array(occupied.shape)-1)
        if not occupied[tuple(ids.T)].all():continue
        # Enclose every removed cell corner in the new oriented frame.
        a=(centers[select]-radius[select]).min(0)
        b=(centers[select]+radius[select]).max(0)
        if (b-a)[thickness]>.75*(b-a)[run]:continue
        occupied[tuple(cells[select].T)]=False
        result.append(dict(kind='Box',label=f'Slope fill {len(result)+1}',raw='',
            center=(((a+b)/2)@basis.T).tolist(),size=(b-a).tolist(),rotation=rotation,
            scale=[1,1,1],mode='QueryAndPhysics',mass=False,vertices=[],generated='wireframe-fill'))
    return result

def generate_collision(vertices, triangles, cell_size=10., max_boxes=512, cancel=None, progress=None, existing_shapes=(), slopes=False):
    def check():
        if cancel is not None and cancel.is_set():raise FillCancelled()
    def report(message):
        check()
        if progress:progress(message)
    if not math.isfinite(cell_size) or not 0<cell_size<=10000:raise ValueError('Cell size must be positive and at most 10000 cm.')
    v=np.asarray(vertices,dtype=float);tri=np.asarray(triangles,dtype=np.int64)
    if v.ndim!=2 or v.shape[1]!=3 or not len(v) or not np.isfinite(v).all():raise ValueError('A finite 3D mesh is required.')
    if tri.ndim!=2 or tri.shape[1]!=3 or not len(tri) or tri.min()<0 or tri.max()>=len(v):raise ValueError('A valid triangle mesh is required.')
    # Base bounds on referenced vertices, not unused cooked vertices.
    used=v[np.unique(tri)];lo=used.min(axis=0);hi=used.max(axis=0)
    dims=np.maximum(1,np.ceil((hi-lo)/cell_size).astype(int))
    if int(np.prod(dims+2))>500000 or max(dims)>256:raise ValueError('Resolution is too fine (limit: 500,000 cells / 256 per axis). Increase cell size.')
    origin=lo-cell_size;shape=tuple((dims+2).tolist());surface=np.zeros(shape,dtype=bool)
    half=cell_size/2;epsilon=cell_size*1e-8;degenerate=0
    report('Finding cells intersected by mesh triangles…')
    for number,indices in enumerate(tri):
        if number%128==0:report(f'Voxelizing triangle {number+1:,} / {len(tri):,}…')
        t=v[indices];edges=np.roll(t,-1,axis=0)-t;normal=np.cross(edges[0],edges[1])
        if np.linalg.norm(normal)<1e-12:degenerate+=1;continue
        low=np.maximum(1,np.floor((t.min(axis=0)-origin-epsilon)/cell_size).astype(int))
        high=np.minimum(dims,np.floor((t.max(axis=0)-origin+epsilon)/cell_size).astype(int))
        if np.any(low>high):continue
        cells=np.indices(tuple(high-low+1)).reshape(3,-1).T+low
        cells=cells[~surface[tuple(cells.T)]]
        if not len(cells):continue
        centers=origin+(cells+.5)*cell_size
        # Separating axis theorem: 3 box normals (bounded above), triangle
        # normal, and 9 edge/box-axis cross products. This avoids filling
        # every cell in a sloping triangle's bounding box.
        axes=[normal]+[np.cross(edge,axis) for edge in edges for axis in np.eye(3)]
        inside=np.ones(len(cells),dtype=bool)
        for axis in axes:
            length=np.linalg.norm(axis)
            if length<1e-12:continue
            axis=axis/length;p=t@axis;c=centers@axis;r=half*np.abs(axis).sum()
            inside &= (c+r>=p.min()-epsilon)&(c-r<=p.max()+epsilon)
            if not inside.any():break
        surface[tuple(cells[inside].T)]=True
    if not surface.any():raise ValueError('No non-degenerate mesh surface found.')
    report('Flood-filling exterior air; retaining enclosed volume…')
    # A guaranteed empty padding layer connects every exterior boundary cell.
    sx,sy,sz=shape;flat=surface.ravel();outside=np.zeros(flat.size,dtype=bool);outside[0]=True;queue=deque([0]);iterations=0
    while queue:
        i=queue.popleft();x=i//(sy*sz);y=(i//sz)%sy;z=i%sz
        neighbors=[]
        if x:neighbors.append(i-sy*sz)
        if x+1<sx:neighbors.append(i+sy*sz)
        if y:neighbors.append(i-sz)
        if y+1<sy:neighbors.append(i+sz)
        if z:neighbors.append(i-1)
        if z+1<sz:neighbors.append(i+1)
        for j in neighbors:
            if not flat[j] and not outside[j]:outside[j]=True;queue.append(j)
        iterations+=1
        if iterations%4096==0:check()
    occupied=(~outside.reshape(shape))[1:-1,1:-1,1:-1]
    surface_count=int(surface.sum());interior_count=int(occupied.sum())-surface_count
    report('Skipping cells already covered by enabled collision boxes…')
    skipped=0
    if existing_shapes:
        from .collision_core import quaternion,rotate
        cells=np.argwhere(occupied)
        lower=lo+cells*cell_size;upper=np.minimum(hi,lower+cell_size)
        for axis in range(3):
            if hi[axis]-lo[axis]<epsilon:lower[:,axis]=lo[axis]-half;upper[:,axis]=hi[axis]+half
        centers=(lower+upper)/2;extents=(upper-lower)/2
        covered=np.zeros(len(cells),dtype=bool)
        for box in existing_shapes:
            check()
            if box['kind']!='Box' or box.get('mode')=='NoCollision':continue
            q=quaternion(box['rotation'])
            # Columns are the box's local axes in mesh coordinates. Transform
            # each cell's center and projected half-extents into box space.
            rotation=np.array([rotate(axis,q) for axis in np.eye(3)]).T
            if slopes and box.get('generated')=='wireframe-fill' and any(box['rotation']):
                # A thin fitted panel can be narrower than the sampling grid.
                if np.all(np.abs((used-np.asarray(box['center']))@rotation)<=np.asarray(box['size'])/2+1e-4):
                    covered[:]=True
                    break
            local=(centers-np.asarray(box['center']))@rotation
            radius=extents@np.abs(rotation)
            # Cooked UE properties are float32. Allow their rounding error so
            # reimporting an exported fill does not recreate boundary boxes.
            tolerance=np.maximum(epsilon,2*np.finfo(np.float32).eps*(np.abs(box['center'])+np.asarray(box['size'])+1))
            covered |= np.all(np.abs(local)+radius<=np.asarray(box['size'])/2+tolerance,axis=1)
        skipped=int(covered.sum());occupied[tuple(cells[covered].T)]=False
    boxes=[]
    if slopes and occupied.any():
        report('Fitting angled boxes to sloping surfaces…')
        from .angled import panel_box
        panel=panel_box(v[tri].tolist()) if not skipped and len(tri)<=12000 else None
        if panel:
            center,size,rotation=panel
            boxes=[dict(kind='Box',label='Slope fill 1',raw='',center=center,size=size,rotation=rotation,
                        scale=[1,1,1],mode='QueryAndPhysics',mass=False,vertices=[],generated='wireframe-fill')]
            occupied[:]=False
        else:boxes=slope_pieces(v,tri,occupied,lo,hi,cell_size,check)
    angled=len(boxes)
    grid_boxes,baseline=condense_grid(occupied,check,report)
    baseline+=angled
    if len(grid_boxes)>max_boxes:raise ValueError(f'Fill needs {len(grid_boxes)} boxes after condensation (limit {max_boxes}). Increase cell size and try again; nothing was added.')
    for start,end in grid_boxes:
        lower=lo+start*cell_size
        upper=np.minimum(hi,lo+end*cell_size)
        # A zero-thickness surface still needs physical thickness to collide.
        for axis in range(3):
            if hi[axis]-lo[axis]<epsilon:lower[axis]=lo[axis]-half;upper[axis]=hi[axis]+half
        size=upper-lower
        if (size<=0).any():continue
        boxes.append({'kind':'Box','label':f'Wireframe fill {len(boxes)+1}','raw':'','center':((lower+upper)/2).tolist(),'size':size.tolist(),'rotation':[0,0,0],'scale':[1,1,1],'mode':'QueryAndPhysics','mass':False,'vertices':[],'generated':'wireframe-fill'})
        if len(boxes)>max_boxes:raise ValueError(f'Fill needs more than {max_boxes} boxes. Increase cell size and try again; nothing was added.')
    check()
    return boxes,{'angled':angled,'surface_cells':surface_count,'interior_cells':interior_count,'covered_cells':skipped,'boxes':len(boxes),'boxes_before_condensing':baseline,'cell_size':cell_size,'grid':dims.tolist(),'degenerate_triangles':degenerate}
