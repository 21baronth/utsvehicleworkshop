"""Infer the two axle lines from the lower edges of the left and right fenders.
Coordinates are fitted vehicle centimeters. The detector never edits the mesh.
"""
from math import ceil, floor, isfinite, inf
from statistics import median
from collections import namedtuple

# Several nested cuts distinguish the outer lip from a single trim strip.
DEPTHS = (.955, .915, .875, .83, .785, .735, .69, .63)

Opening = namedtuple('Opening','x width top')
SCAN = 400


def profile(tris, side, limit, x0, step):
    """Bottom silhouette outside a longitudinal plane, including cut edges."""
    line = [inf]*SCAN
    for tri in tris:
        a,b,c = tri
        if max(side*a[1],side*b[1],side*c[1]) < limit:
            continue
        for (x,y,z),(u,v,w) in ((a,b),(b,c),(c,a)):
            d,e = side*y-limit,side*v-limit
            if d<0 and e<0:
                continue
            if d<0 or e<0:
                t=d/(d-e)
                if d<0:
                    x,z=x+t*(u-x),z+t*(w-z)
                else:
                    u,w=x+t*(u-x),z+t*(w-z)
            if x>u:
                x,u,z,w=u,x,w,z
            if u-x<1e-7:
                continue
            slope=(w-z)/(u-x)
            for j in range(max(0,ceil((x-x0)/step)),min(SCAN,1+floor((u-x0)/step))):
                h=z+(x0+j*step-x)*slope
                if h<line[j]:
                    line[j]=h
    # Ignore thin seams and single-sample spikes.
    return [median(line[max(0,i-2):i+3]) for i in range(SCAN)]


def openings(line, x0, step):
    # Require a crown with material on both shoulders. Sample its width at
    # several heights to handle squared fenders and unequal rocker heights.
    for i in range(10,SCAN-10):
        top=line[i]
        if not isfinite(top) or top<=line[i-1] or top<line[i+1]:
            continue
        if top<max(line[i-6:i+7]):
            continue
        l,r=i,i
        while l>max(0,i-62) and isfinite(line[l-1]):
            l-=1
        while r<min(SCAN-1,i+92) and isfinite(line[r+1]):
            r+=1
        sill=max(min(line[l:i+1]),min(line[i:r+1]))
        rise=(top-sill)/step
        if not 8<rise<62:
            continue
        midpoints=[]
        for fract in (.28,.5,.7):
            level=sill+(top-sill)*fract
            a=b=i
            while a>l and line[a-1]>=level:
                a-=1
            while b<r and line[b+1]>=level:
                b+=1
            midpoints.append((a+b)*.5)
            if fract==.5:
                width=b-a+1
                shoulders=a-l>=3 and r-b>=3
        if not shoulders or not 23<=width<=100 or not .17<rise/width<1.05:
            continue
        if max(midpoints)-min(midpoints)>.125*width:
            continue
        yield Opening(x0+step*median(midpoints),step*width,top)


def detect(tris):
    if not isinstance(tris,(tuple,list)):
        tris=list(tris)
    if not tris:
        return
    x0=y0=inf
    x1=y1=-inf
    for t in tris:
        for x,y,z in t:
            x0=min(x0,x); x1=max(x1,x)
            y0=min(y0,y); y1=max(y1,y)
    length=x1-x0
    half=min(-y0,y1)
    if not length>1 or not half>1:
        return
    step=length/SCAN
    x0+=step*.5
    matched=[]
    for fraction in DEPTHS:
        limit=half*fraction
        left,right=[list(openings(profile(tris,side,limit,x0,step),x0,step)) for side in (-1,1)]
        for a in left:
            for b in right:
                if abs(a.x-b.x)>4*step or abs(a.top-b.top)>6*step or abs(a.width-b.width)>12*step:
                    continue
                matched.append((fraction,Opening(*[(u+v)*.5 for u,v in zip(a,b)])))
    clusters=[]
    for level,o in sorted(matched,key=lambda row:row[1].x):
        if not clusters or o.x-min(v.x for v in clusters[-1].values())>6*step:
            clusters.append({})
        clusters[-1][level]=o
    result=[]
    for cluster in clusters:
        if len(cluster)<2:
            continue
        x,width,top=zip(*cluster.values())
        # Inner liners can hang below the visible lip.
        result.append(Opening(median(x),median(width),median(sorted(top)[-2:])))
    if len(result)!=2:
        return
    rear,front=result
    if not .3*length<front.x-rear.x<.86*length:
        return
    if max(o.width for o in result)>1.55*min(o.width for o in result) or abs(front.top-rear.top)>14*step:
        return
    return rear,front


def stock_mounts(files):
    # A CAR suspension component and its matching body socket have distinct
    # locations. Fit the actual axle, preserving the donor's socket offsets.
    from mesh import package,export_bytes
    from Handling import wheel_templates
    from Build_SIERRA import read_vector
    if not hasattr(files,'wheel_mounts'):
        p=package(files,'CAR_Hamster')[1]
        files.wheel_mounts={k:read_vector(p,export_bytes(p,n),'RelativeLocation')
                            for k,n in wheel_templates(p).items()}
    return files.wheel_mounts


def guide_mounts(files):
    # The suspension attaches below the nominal wheel center. Draw the same
    # ride height used by the bay sweep and arch clearance estimate.
    z=files.layouts['Hamster']['center'][2]
    return {key:(x,y,z) for key,(x,y,_) in stock_mounts(files).items()}


def fit(tris, files, settings, clearance=True):
    """Apply only after both sides and all dimensions have passed validation."""
    tris=list(tris)
    pair=detect(tris)
    if not pair:
        raise ValueError('No clear pair of arches on both sides. Check orientation, omit wheel meshes or set Frame dimensions manually.')
    rear,front=pair
    mounts=stock_mounts(files)
    fx,fy,_=mounts['FL']
    rx,_,_=mounts['RL']
    wb=front.x-rear.x
    shift=(front.x+rear.x-fx-rx)*.5
    changes=dict(AxleShift=shift,Wheelbase=wb-(fx-rx))
    note='Arch centers X (cm) · front %.1f · rear %.1f · spacing %.1f'%(front.x,rear.x,wb)
    if clearance:
        # Only a starting estimate. Allow for a suspension gap and tuck each
        # tire center slightly inboard of the outer fender. Inspect in game.
        edges=[]
        for o in pair:
            for side in (-1,1):
                edge=max((side*y for t in tris for x,y,z in t
                          if abs(x-o.x)<o.width*.85 and abs(z-o.top)<o.width*.47),default=0)
                if edge>0:
                    edges.append(edge)
        if len(edges)==4 and min(edges)>35 and max(edges)<min(edges)*1.35:
            changes['Track']=2*(median(edges)-7-abs(fy))
        if getattr(files,'tires',None):
            import tire_fit
            scale,track,height=tire_fit.solve(tris,pair,files,{**settings,**changes})
            changes.update(tireFit=scale,Track=track,Height=height,
                           tireStop=tire_fit.fitted_stop(files,settings,height))
            note+=' · %.1f cm tire radius · suspension fitted'%(scale*files.tires['radius'])
        else:
            radius=((settings.get('engineBay') or {}).get('tire') or [39])[0]
            changes['Height']=min(rear.top,front.top)-files.layouts['Hamster']['center'][2]-radius-6
            note+=' · estimated '+('track and ' if 'Track' in changes else '')+'height'
    if not all(isfinite(d) and abs(d)<=150 for d in changes.values()):
        raise ValueError('Wheel arches are outside the adjustment range. Check the body size and offset.')
    settings.update({k:round(v,4) for k,v in changes.items()})
    return note


def fit_current(groups, files, parts, s, clearance=True):
    if 'Body' not in parts or 'Body' not in groups:
        raise ValueError('Import a body before fitting wheel arches.')
    if s.get('align'):
        raise ValueError('Turn off Align to named wheel centers before fitting the arches.')
    if parts['Body'].get('mode')!=1:
        raise ValueError('Use Replace whole part to avoid detecting the donor shell.')
    return fit((tuple(v[0] for v in tri) for triangles in groups['Body'].values()
                for tri in triangles),files,s,clearance)
