"""Compute an editable fit in the existing part, hinge and tuning controls."""
from collections import defaultdict
from math import isfinite
from formats import model
from workshop import bounds,orient
from fitting import BAY
import wheel_arch

def center(box):
    return [(a+b)/2 for a,b in box]

def span(box):
    return [b-a for a,b in box]

def mesh_box(groups):
    return bounds(v[0] for ts in groups.values() for t in ts for v in t)

def converted(box,axis):
    return bounds(orient(p,axis) for p in zip(*box))

def orientation(raw,default):
    # Test axis conventions against the long axis, wheel height and panel names.
    def score(axis):
        box=converted(raw['Body'],axis)
        length,width,height=span(box)
        if min(length,width,height)<1e-7:return -1e6
        cx,cy,cz=center(box)
        value=3*min(2,length/max(width,height))+.1*(axis==default)
        for key,b in raw.items():
            x,y,z=center(converted(b,axis))
            if key=='Wheel':value+=10*(cz-z)/height
            elif key=='DoorTrunk':value+=6*(cx-x)/length
            elif key in ('Hood','Windshield'):value+=4*(x-cx)/length
            elif key.startswith('Door'):
                value+=((cy-y) if key.endswith('Left') else (y-cy))/width
                value+=((x-cx) if 'Front' in key else (cx-x))/length
        return value
    return max(range(9),key=score)

def panel_side(name,tri,axis,mid):
    if name.startswith("!"):return name[1:]
    # Some exporters give both pieces of side glass the same name.
    if name.startswith('Door') and name.endswith(('Left','Right')):
        y=sum(orient(v,axis)[1] for v in tri)/3
        return name[:9 if name.startswith('DoorFront') else 8]+('Left' if y<mid else 'Right')
    return name

def wheel_centers(points):
    if not points:return []
    x,y,_=center(bounds(points))
    result=[]
    for front in (False,True):
        for right in (False,True):
            part=[p for p in points if (p[0]>x)==front and (p[1]>y)==right]
            if len(part)<6:return []
            result.append(center(bounds(part)))
    return result

def hinge(key,box,vertices=None,settings=None):
    x,y,z=center(box)
    settings=settings or {}
    if key=='Bedbox':return [box[0][1],y,box[2][1]]
    if key=='DoorTrunk' and settings.get('dropGate'):return [x,y,box[2][0]]
    if key=='Hood':return [box[0][0],y,box[2][1]]
    if key=='DoorTrunk':
        top=box[2][1]
        # Front is +X. A raised spoiler or rear lip must never become the
        # hinge of a horizontal deck lid, even if it is the highest point.
        length=box[0][1]-box[0][0];height=top-box[2][0]
        x=box[0][1]
        if vertices is not None:
            pts=list(vertices)
            if length>max(8,height*.65):
                top=max((p[2] for p in pts if p[0]>=x-max(1,length*.05)),default=top)
            else:
                # Upright hatch, hinged across the roof line.
                x=max((p[0] for p in pts if p[2]>=top-max(.1,height*.025)),default=x)
        return [x,y,top]
    if key=='Windshield':return [x,y,z]
    # Mirrors can extend well past the door skin.
    inner=box[1][1 if key.endswith('Left') else 0]
    return [box[0][0 if key.startswith('DoorRear') and settings.get('rearHinges') else 1],inner+.42*(y-inner),z]

def assemble(parts,s,orig,files,anchors,initial,mode,detect=True,arch_clearance=True):
    if 'Body' not in parts:raise ValueError('Import a body before Auto Assemble.')
    if mode not in ('Preserve','Smart'):raise ValueError('Unknown assembly mode')
    if any('outline' in v for v in s.get('fit',{}).values()):
        raise ValueError('Keep this traced project or reset its outlines before assembling.')
    from object_manager import Catalog
    rows={k:Catalog(v['path']).routed(v['objects']) if k=='Body' and v.get('objects')
          else model(v['path'],'assembly') for k,v in parts.items()}
    points=defaultdict(list)
    for (name,_),tri,_ in rows['Body']:
        if name!='Exclude':points[name.lstrip('!')].extend(tri)
    if not points['Body']:raise ValueError('No body group found. Check the part assignments.')
    raw={k:bounds(v) for k,v in points.items()}
    item=parts['Body']
    default=8 if span(raw['Body'])[2]>span(raw['Body'])[0] else item['axis']
    axis=orientation(raw,default) if detect else item['axis']
    body=converted(raw['Body'],axis)
    mid=center(body)[1]
    points.clear()
    for (key,_),tri,_ in rows['Body']:
        if key!='Exclude':points[panel_side(key,tri,axis,mid)].extend(tri)
    raw={k:bounds(v) for k,v in points.items()}
    item['sideCenter']=mid
    length,width,height=span(body)
    if min(length,width,height)<1e-7:raise ValueError('Body must have three dimensions.')
    stock=files.layouts['Hamster']
    shell=s.get('shell',[100,100])
    factor=[shell[0]/100,shell[1]/100,1]
    scale=stock['length']*factor[0]/length
    target=stock['center'][:]
    target[2]+=s.get('Height',0)
    wheels=wheel_centers([orient(p,axis) for p in points.get('Wheel',[])])
    notes=[]
    if wheels:
        wb=(wheels[2][0]+wheels[3][0]-wheels[0][0]-wheels[1][0])*scale/2
        track=(wheels[1][1]+wheels[3][1]-wheels[0][1]-wheels[2][1])*scale/2
        if not (.27*length*scale<wb<length*scale and .35*width*scale<track<1.6*width*scale):
            wheels=[]
    # A spare grouped with road wheels can distort an entire axle's bounds.
    suspect=wheels and max(c[2] for c in wheels)-min(c[2] for c in wheels)>.035*length
    if wheels:
        origin=[sum(c)/4 for c in zip(*wheels)]
    else:
        origin=center(body)
        target[:2]=[0,0]
        target[2]=mesh_box(orig['Body'])[2][0]+height*scale/2
    def body_triangles():
        for (key,_),tri,_ in rows['Body']:
            if key.lstrip('!')=='Body':
                yield tuple(tuple((a-b)*scale+c for a,b,c in zip(orient(v,axis),origin,target)) for v in tri)
    if wheels and not suspect:
        s['AxleShift']=0
        s.pop('tireFit',None)
        s.pop('tireStop',None)
        for key,value,base in [('Wheelbase',wb,'wheelbase'),('Track',track,'track')]:
            delta=value-stock[base]
            s[key]=round(max(-150,min(150,delta)),5)
            if abs(delta)>150:notes.append(key+' limited to chassis range')
        notes.append('Wheelbase %.1f cm, track %.1f cm'%(stock['wheelbase']+s['Wheelbase'],stock['track']+s['Track']))
        if arch_clearance and getattr(files,'tires',None):
            # Respect good named wheel centers and fit the stock tire to them.
            import tire_fit
            old_z=target[2]
            target[2]=stock['center'][2]
            tris=list(body_triangles())
            pair=wheel_arch.detect(tris)
            try:
                if not pair:raise ValueError('No clear pair of wheel arches')
                tire_scale,_,fit_height=tire_fit.solve(tris,pair,files,s,keep_track=True)
            except ValueError:
                target[2]=old_z
                if track<2*files.tires['radius']:
                    notes.insert(0,'Wheel track narrower than one stock tire diameter. Increase shell length in Frame before assembling to reduce rollover risk')
                notes.append('Check tire clearance or use Fit wheel arches in Frame')
            else:
                s.update(tireFit=tire_scale,Height=fit_height,
                         tireStop=tire_fit.fitted_stop(files,s,fit_height))
                notes.append('Tire radius %.1f cm · suspension fitted'%(tire_scale*files.tires['radius']))
    else:
        # Do not bake a previous wheel height into the body again.
        if wheels:
            target[2]=stock['center'][2]
        try:
            note=wheel_arch.fit(body_triangles(),files,s,arch_clearance)
        except ValueError as exc:
            target[2]+=s.get('Height',0)
            notes.append('Kept chassis spacing. '+('Check named wheel groups. ' if wheels else '')+str(exc))
        else:
            if wheels:
                notes=['Uneven wheel groups · used fenders']
            notes.append(note)
    def world(box):
        return [[(v-o)*scale+t for v in pair] for pair,o,t in zip(box,origin,target)]
    def configure(key,source,dest,pivot):
        ref=mesh_box(orig[key])
        dims=span(source)
        size=[100*d/(r*f) for d,r,f in zip(span(dest),span(ref),factor)]
        shift=[(a-p)/f-b for a,p,f,b in zip(center(dest),pivot,factor,center(ref))]
        for i,d in enumerate(dims):
            if d<1e-9:size[i]=100
        if not all(isfinite(x) and abs(x)<=5000 for x in size+shift):
            raise ValueError(key+' is outside the fit range. Check units or try Smart fit.')
        fmt=lambda a:' '.join('%.10g'%x for x in a)
        parts[key].update(axis=axis,mode=1,scale=fmt(size),offset=fmt(shift),assembled=True)
    full=bounds(v for _,tri,_ in rows['Body'] for v in tri)
    full=converted(full,axis)
    configure('Body',full,world(full),[0]*3)
    dest=world(body)
    ref=mesh_box(orig['Body'])
    def mapped(pt):
        return [a+(v-lo)*(b-a)/(hi-lo) for v,(a,b),(lo,hi) in zip(pt,dest,ref)]
    spec=s.setdefault('fit',{})
    panels=[]
    for key,socket in anchors.items():
        if spec.get(key,{}).get('source') and key not in parts:continue
        if key not in parts and key not in raw:continue
        if key in parts:
            source=bounds(orient(p,axis) for _,tri,_ in rows[key] for p in tri)
            box=world(source)
            if mode=='Smart':
                # Prefer the matching group in the shell over a stock estimate.
                if key in raw:box=world(converted(raw[key],axis))
                else:
                    local=mesh_box(orig[key])
                    template=bounds(mapped([v+h for v,h in zip(p,initial[socket])]) for p in zip(*local))
                    # Preserve already seated parts. Snap loose pieces to the
                    # expected opening, then refine their exterior contact plane.
                    if any(abs(a-b)>max(12,d*.32) for a,b,d in zip(center(box),center(template),span(template))) or any(
                        a>1.6*b or a<.55*b for a,b in zip(span(box),span(template)) if b>10):
                        box=[list(pair) for pair in template]
                        dim=2 if key=='Hood' else 0 if key=='DoorTrunk' else 1
                        end=0 if key.endswith('Left') or key=='DoorTrunk' else 1
                        edge=box[dim][end]
                        close=[]
                        for v in points['Body']:
                            q=[(x-o)*scale+t for x,o,t in zip(orient(v,axis),origin,target)]
                            if all(lo-6<=x<=hi+6 for i,(x,(lo,hi)) in enumerate(zip(q,box)) if i!=dim) and abs(q[dim]-edge)<12:
                                close.append(q[dim])
                        if close:
                            delta=sorted(close)[len(close)//2]-edge
                            box[dim]=[x+delta for x in box[dim]]
                        notes.append(key+' estimated')
        else:box=world(converted(raw[key],axis))
        vertices=None
        if key=='DoorTrunk' and key not in parts:
            vertices=([t+(v-o)*scale for t,v,o in zip(target,orient(p,axis),origin)] for p in points[key])
        pivot=hinge(key,box,vertices,s)
        s['sockets'][socket]=pivot
        if key in parts:configure(key,source,box,pivot)
        spec.pop(key,None)
        panels.append(key)
    if mode=='Smart':
        layout=files.layouts[s.get('bay') or 'Hamster']
        bay=layout['bay']
        for name in BAY:
            mount=bay[name][0]
            s['sockets'][name]=[c+(v-o)*ratio for c,v,o,ratio in zip(center(dest)[:2]+[target[2]],mount,layout['center'],
                [span(dest)[0]/layout['length'],span(dest)[1]/layout['width'],1])]
            s.setdefault('rotations',{})[name]=bay[name][1][:]
        notes.append('Bay mounts estimated')
    s.update(named=True,align=False,autoCollision='Balanced' if s.get('autoCollision','Stock')=='Stock' else s['autoCollision'])
    if not panels:notes.append('No named panels. Use Fit to trace them')
    if detect and not any(k in raw for k in ('Hood','DoorTrunk','DoorFrontLeft','DoorFrontRight')):
        notes.append('Check facing direction')
    return '%s · %d panels · '%(mode,len(panels))+' · '.join(notes)
