"""Sampling checks in vehicle centimetres. No editor or game dependencies."""
from statistics import median
from panels import bounds, projection, sample
from interior import suggest
from motion import SWING

TITLES=dict(zip(SWING,('Left door','Right door','Left rear door','Right rear door','Hood','Hatch')))

TITLES['Bedbox']='Bedbox lid'

def grid(lo,hi,n=11):
    return [lo+(hi-lo)*(i+.5)/n for i in range(n)]

def spans(mesh):
    return bounds(v[0] for tris in mesh.values() for face in tris for v in face)

def skin_axis(mesh,part):
    # A liftback may be nearly horizontal. Use its larger projected area.
    if not any(mesh.values()):return
    box=spans(mesh)
    if part=='DoorTrunk' and box[0][1]-box[0][0]>box[2][1]-box[2][0]:part='Hood'
    if part=='Bedbox':part='Hood'
    i,j,_,_=projection(part)
    low={}
    high=sample(mesh,part,grid(*box[i]),grid(*box[j]),low)
    # Exclude doors with an inner skin, even if the window is open.
    if not high or sum(high[k]-low[k]>.05 for k in high)>.12*len(high):return
    # Weld positions across UV seams. Closed solids and coincident reverse
    # faces have no free rim, even on a paper-thin sheet.
    edges=set()
    for tris in mesh.values():
        for t in tris:
            p=[tuple(round(x,4) for x in v[0]) for v in t]
            for a,b in zip(p,p[1:]+p[:1]):
                if a!=b:edges.symmetric_difference_update([tuple(sorted((a,b)))])
    if edges:return part

def cargo_open(body):
    # Look down through the cargo footprint with the hatch removed. A ray
    # reaching the bottom skin below the proposed floor also counts as open.
    cargo=suggest(body)
    x,y,z=cargo['center']
    l,w,h=cargo['size']
    depths=sample(body,'Hood',grid(x-l*.43,x+l*.43),grid(y-w*.43,y+w*.43))
    return sum(v>=z-8 for v in depths.values())<.72*121

def stock_fit(body,mesh,part,pivot):
    if not any(mesh.values()):return
    i,j,k,sign=projection(part)
    box=spans(mesh)
    us,vs=grid(*box[i]),grid(*box[j])
    panel=sample(mesh,part,us,vs)
    shell=sample(body,part,[u+pivot[i] for u in us],[v+pivot[j] for v in vs])
    # Only compare to the near side. A ray through an actual cut can hit
    # the opposite door or floor many centimetres behind the expected skin.
    gaps=[panel[p]+sign*pivot[k]-shell[p] for p in panel.keys() & shell.keys()]
    close=[d for d in gaps if abs(d)<45]
    if len(panel)<6:return
    title='Stock '+TITLES[part].lower()
    if len(close)>=len(panel)*.45:
        gap=median(close)
        if gap>5:return f'{title} may float {gap:.0f} cm above the body.'
        return f'{title} may overlap the imported body.'
    if len(gaps)<.15*len(panel):return f'{title} may sit outside the body.'

def inspect_fit(groups,orig,s,anchors,custom,disabled):
    body=groups['Body']
    warnings=[]
    for key in SWING:
        if key not in orig or anchors[key] not in s['sockets']:continue
        if key in disabled or key in custom and not s.get('fit',{}).get(key,{}).get('source'):continue
        note=stock_fit(body,groups.get(key,orig[key]),key,s['sockets'][anchors[key]])
        if note:warnings.append(note)
    return dict(cargo=cargo_open(body),warnings=warnings)

def messages(report,interior):
    rows=[]
    if report.get('backed'):rows.append('Auto backing (1.5 cm) on '+', '.join(TITLES[k] for k in report['backed']))
    if report.get('cargo') and not interior.get('trunk'):
        rows.append('Possible exposed undercarriage. Add trunk lining to cover the cargo floor.')
    return rows+report.get('warnings',[])
