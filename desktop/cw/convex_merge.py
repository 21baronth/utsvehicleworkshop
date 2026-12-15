"""Reduce overlapping boxes to cooked convex pieces, with bounded approximation."""
import copy,itertools,math,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).with_name('.vendor')))
from scipy.spatial import ConvexHull,QhullError
from .collision_core import shape_points
from .physx_bridge import request

def hull(points):
    p=np.unique(np.asarray(points,dtype=float),axis=0);h=ConvexHull(p)
    return {'points':p[h.vertices], 'planes':np.unique(np.round(h.equations,10),axis=0),'volume':float(h.volume),'center':p.mean(axis=0),'lo':p.min(axis=0),'hi':p.max(axis=0)}

def intersection_volume(a,b):
    planes=np.unique(np.round(np.vstack((a['planes'],b['planes'])),9),axis=0)
    triples=np.array(list(itertools.combinations(range(len(planes)),3)))
    mat=planes[triples,:3];rhs=-planes[triples,3];valid=np.abs(np.linalg.det(mat))>1e-8
    if not valid.any():return 0.
    points=np.linalg.solve(mat[valid],rhs[valid,:,None])[:,:,0]
    points=points[np.all(points@planes[:,:3].T+planes[:,3]<=1e-5,axis=1)]
    if len(points)<4:return 0.
    try:return float(ConvexHull(points).volume)
    except QhullError:return 0.

def distance_ok(candidate,sources,tolerance):
    # Bound cumulative drift against ORIGINAL box faces, not earlier merges.
    # Sample the entire new hull, including its surface, not only old vertices.
    spacing=max(tolerance,1.)
    dims=np.maximum(2,np.ceil((candidate['hi']-candidate['lo'])/spacing).astype(int)+1)
    if np.prod(dims)>24000:dims=np.maximum(2,np.ceil(dims*(24000/np.prod(dims))**(1/3)).astype(int))
    grids=np.meshgrid(*[np.linspace(a,b,n) for a,b,n in zip(candidate['lo'],candidate['hi'],dims)],indexing='ij')
    p=np.stack(grids,axis=-1).reshape(-1,3);planes=candidate['planes'];p=p[np.all(p@planes[:,:3].T+planes[:,3]<=1e-6,axis=1)]
    h=ConvexHull(candidate['points']);surface=candidate['points'][h.simplices].mean(axis=1)
    p=np.vstack((p,surface,candidate['points']))
    nearest=np.full(len(p),np.inf)
    for source in sources:
        planes=source['planes'];outside=np.maximum(0,(p@planes[:,:3].T+planes[:,3]).max(axis=1))
        nearest=np.minimum(nearest,outside)
    return float(nearest.max(initial=0))<=tolerance+1e-5

def performance_merge(shapes,tolerance=2.,extra_volume_percent=5.,cancel=None,progress=lambda text:None):
    if not math.isfinite(tolerance) or not 0<=tolerance<=20:raise ValueError('Surface tolerance must be between 0 and 20 cm.')
    if not math.isfinite(extra_volume_percent) or not 0<=extra_volume_percent<=25:raise ValueError('Extra volume must be between 0 and 25 percent.')
    def check():
        if cancel is not None and cancel.is_set():raise ValueError('Cancelled')
    nodes={}
    for i,s in enumerate(shapes):
        if s['kind']=='Box' and s['mode']!='NoCollision':
            h=hull(shape_points(s));h.update(members=[i],sources=[h.copy()],group=(s['mode'],s['mass']));nodes[i]=h
    original_count=sum(s['mode']!='NoCollision' for s in shapes);nextid=len(shapes);attempts=0;merges=0;rejected=set()
    while True:
        check();best=None
        ids=list(nodes)
        # Prioritize local pairs. New convex pieces replace clusters, and are
        # reconsidered against their remaining neighbors after each merge.
        pairs=[]
        for at,i in enumerate(ids):
            a=nodes[i]
            for j in ids[at+1:]:
                b=nodes[j]
                if (i,j) in rejected or a['group']!=b['group']:continue
                if np.any(np.minimum(a['hi'],b['hi'])-np.maximum(a['lo'],b['lo']) < -1e-5):continue
                pairs.append((float(np.linalg.norm(a['center']-b['center'])),i,j))
        for _,i,j in sorted(pairs):
            check();a,b=nodes[i],nodes[j];attempts+=1
            if attempts%20==0:progress(f'Finding convex unions · {merges} pairs merged · {len(nodes)} box pieces remain…')
            candidate=hull(np.vstack((a['points'],b['points'])))
            if len(candidate['points'])>200 or candidate['volume']>(a['volume']+b['volume'])*(1+extra_volume_percent/100)+1e-4:rejected.add((i,j));continue
            intersection=intersection_volume(a,b)
            union=a['volume']+b['volume']-intersection;increase=max(0,candidate['volume']-union)
            if increase>union*extra_volume_percent/100+1e-4:rejected.add((i,j));continue
            sources=a['sources']+b['sources']
            if increase>1e-4 and (tolerance==0 or not distance_ok(candidate,sources,tolerance)):rejected.add((i,j));continue
            candidate.update(members=a['members']+b['members'],sources=sources,group=a['group'])
            best=(i,j,candidate);break
        if best is None:break
        i,j,candidate=best;del nodes[i];del nodes[j];nodes[nextid]=candidate;nextid+=1;merges+=1
    clusters=[n for n in nodes.values() if len(n['members'])>1]
    if not clusters:return copy.deepcopy(shapes),{'before':original_count,'after':original_count,'hulls':0}
    progress(f'Cooking and runtime-validating {len(clusters)} merged convex pieces…');check()
    cooked=request({'vertices':[c['points'].tolist() for c in clusters]})['hulls'];check()
    removed={i for c in clusters for i in c['members']};result=[copy.deepcopy(s) for i,s in enumerate(shapes) if i not in removed]
    for i,(cluster,native) in enumerate(zip(clusters,cooked)):
        result.append({'kind':'Convex','label':f'Merged convex {i+1} ({len(cluster["members"])} boxes)','raw':'','center':[0,0,0],'rotation':[0,0,0],'scale':[1,1,1],'size':[50,50,50],'mode':cluster['group'][0],'mass':cluster['group'][1],'vertices':cluster['points'].tolist(),'_cooked':native,'merge_sources':len(cluster['members'])})
    return result,{'before':original_count,'after':sum(s['mode']!='NoCollision' for s in result),'hulls':len(clusters),'merged_boxes':len(removed),'tolerance':tolerance,'volume_percent':extra_volume_percent}
