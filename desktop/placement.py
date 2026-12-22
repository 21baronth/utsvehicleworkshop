"""Vehicle donor layouts and the shared socket placement workflow."""
from copy import deepcopy
from math import isfinite,cos,sin,radians
from fitting import BASES,choices,transform,body_triangles,package,mesh_info,sockets,read_vector,inactive_doors,fixed_doors,weld_doors
from assembly import mesh_box,hinge
from panels import sample
import interior
import cabin_fit
import shovel
from fitting import cabin_layout

GLASS_MODELS={k:'SM_Item_Windshield_'+k for k in ('Bear','Cobra','Sparrow','Wrangel')}
GLASS_MODELS['Farmer']='SM_CarFarmer_Windshield'
CABIN=cabin_fit.POINTS
GUIDE={
 'socDriver':('Driver','Use the seated body guide. This pivot is offset from the seat. The entry, exit and camera follow it.'),
 'socSteeringWheel':('Steering wheel','Auto-place uses the current driver and the stock hand pose.'),
 'socCassette':('Cassette','Auto-place restores the tape offset from the radio in Edit interior.'),
 'socWindshield':('Windshield','Fit the front glass. Distant side and rear panes in the same imported group stay on the body.'),
 'socEngine':('Engine','Center over the engine cradle. Check the hood in Edit engine bay.'),
 'socAccum':('Battery','Place on the battery tray, clear of the front tire.'),
 'socRadiator':('Radiator','Place behind the grille, clear of the engine and hood.'),
 'socHood':('Hood','Place on the back edge of the hood near the windshield.'),
 'socDoorLeft':('Front left door','Place on the front edge of the left door, near its lower hinge.'),
 'socDoorRight':('Front right door','Match the left hinge on the right side.'),
 'socDoorLeft_Rear':('Rear left door','Align with the left rear door hinge edge.'),
 'socDoorRight_Rear':('Rear right door','Align with the right rear door hinge edge.'),
 'socTrunkDoor':('Hatch','Place at the upper edge of the rear opening.'),
 shovel.NAME:('Shovel','Mount on the closed hatch or tailgate. The shovel moves with it. Check the blade and handle clearance.'),
 'socBedbox':('Bedbox lid','Use the upper edge nearest the cab.'),
 'socFuelCap':('Fuel opening','Place the cap just outside the left skin. Check any manual collision boxes around the latch.'),
 'socBumperFront':('Front bumper','Center at the front bumper attachment.'),
 'socOrnament':('Ornament','Place on the centerline near the nose.'),
 'socCarLabel':('Vehicle badge','Align with the front badge on the grille.'),
 'socRoofSlot1':('Roof mount','Center on the roof above the cabin.'),
 'socSpoiler':('Spoiler','Check the rear deck height and hatch clearance.'),
 **{'socHolder'+('' if i==1 else str(i)):('Cargo holder '+str(i),'Place in a free cargo position. Check clearance with the hatch open.') for i in range(1,5)}}

# Only accessory mounts can be omitted here. Functional sockets stay under
# their own controls (e.g. door count, panel selection and the bedbox lid).
HOLDERS=('socHolder','socHolder2','socHolder3','socHolder4')
BODY_OPTIONAL=(*HOLDERS,'socRoofSlot1','socSpoiler','socOrnament','socCarLabel','socBumperFront')

OPTIONAL=(*BODY_OPTIONAL,shovel.NAME)

def omitted_sockets(s):
    return set(OPTIONAL).intersection(s.get('omittedSockets',[]))

def steps(s,anchors,include_omitted=False):
    off={anchors[k] for k in inactive_doors(s)}
    if shovel.HINGE in off:off.add(shovel.NAME)
    if 'holders' in s:off.update(HOLDERS)
    if not include_omitted:off.update(omitted_sockets(s))
    result=[]
    for name in dict.fromkeys([*GUIDE,*s['sockets']]):
        if name in off or name not in s['sockets']:continue
        title,text=GUIDE.get(name,(name,'Align the marker with its mounting surface.'))
        if name.endswith('_Rear'):
            text='Use the rear edge for a rear-hinged access door.' if s.get('rearHinges') else 'Use the front edge of the rear door.'
        if name=='socHood' and s.get('fit',{}).get('Hood',{}).get('rearHood'):
            title,text='Rear engine cover','Place the hood hinge across the top of the rear opening.'
        if name=='socTrunkDoor' and s.get('dropGate'):title,text='Tailgate','Use the lower edge where the tailgate meets the floor.'
        result.append((name,title,text,name in CABIN))
    return result

def donor(files,key):
    if key not in BASES:raise ValueError('Unknown vehicle base')
    cache=files.__dict__.setdefault('base_models',{})
    if key not in cache:
        from standalone import NATIVE
        label=BASES[key];pkg=package(files.library,label)[1]
        pos={n:list(read_vector(pkg,d,'RelativeLocation')) for n,_,d in sockets(pkg) if read_vector(pkg,d,'RelativeLocation')}
        mats=mesh_info(pkg,label)[4];body={}
        for slot,faces in body_triangles(pkg,label).items():
            mat=mats[slot].lower()
            i=NATIVE.get(mat,1 if 'glass' in mat else 98 if 'metal' in mat else 0)
            body.setdefault(i,[]).extend(faces)
        cache[key]=(body,pos)
    return cache[key]

def stock_lift_origin(files,key):
    # These donor meshes use a bottom or side attachment in their own class.
    # Rebase both the local mesh and its socket for the default upward hatch.
    if key not in ('Pickup','Farmer','Bear','Wrangel'):return [0,0,0]
    panel=files.panel(key,'DoorTrunk')
    pts=[v[0] for ts in panel.values() for tri in ts for v in tri]
    return hinge('DoorTrunk',mesh_box(panel),pts)

def stock_geometry(files,orig,groups,separated,parts,s,anchors,rotate):
    _donor_panels(files,orig,groups,separated,parts,s,anchors,rotate)
    weld_doors(groups,orig,s,anchors,'Body' in parts)

def _donor_panels(files,orig,groups,separated,parts,s,anchors,rotate):
    """The donor changes the actual mesh, while the cooked class remains Hamster-compatible."""
    key=s.get('vehicleBase','Hamster')
    if key=='Hamster':
        if s.get('fitSurface') and 'Body' not in groups:groups['Body']=orig['Body']
        return
    shell,_=donor(files,key)
    base=files.layouts[key];stock=files.layouts['Hamster']
    length,width=s.get('shell',[100,100])
    size=[length*stock['length']/base['length']/100,width*stock['width']/base['width']/100,1]
    if 'Body' not in parts:
        shift=[a-b*k for a,b,k in zip(stock['center'],base['center'],size)]
        groups['Body']=transform(shell,size,[0]*3,shift,rotate)
    for part in anchors:
        if part in parts or part in (separated or {}) or (part in inactive_doors(s) and part not in fixed_doors(s)) or part=='Bedbox':continue
        spec=s.get('fit',{}).get(part,{})
        if spec.get('source') or 'outline' in spec:continue
        if part=='Windshield':
            label=GLASS_MODELS.get(key)
            if not label:continue
            triangles=body_triangles(package(files.library,label)[1],label)
            raw={0:[t for tris in triangles.values() for t in tris]}
            if key in ('Farmer','Wrangel'):
                raw=transform(raw,[1,1,1],[-64 if key=='Farmer' else -63,0,0],[0]*3,rotate)
        elif key in choices(part):raw=files.panel(key,part)
        else:continue
        if part=='DoorTrunk':
            delta=stock_lift_origin(files,key)
            if any(delta):raw=transform(raw,[1]*3,[0]*3,[-v for v in delta],rotate)
        scale=[k*a/100 for k,a in zip(size,spec.get('size',[100]*3))]
        groups[part]=transform(raw,scale,spec.get('angles',[0]*3),spec.get('shift',[0]*3),rotate)

def frame_change(files,s,parts,key,dims=None,base=False):
    layout=files.layouts[key];stock=files.layouts['Hamster']
    length,width,wb,track=dims or [layout[k] for k in ('length','width','wheelbase','track')]
    delta=[wb-stock['wheelbase'],track-stock['track']]
    if min(length,width,wb,track)<=0 or max(map(abs,delta))>150 or not all(map(isfinite,(length,width,wb,track))):
        raise ValueError('Use positive sizes and wheel changes within 150 cm.')
    size=[100*length/stock['length'],100*width/stock['width']]
    old=s.get('shell',[100,100])
    traced=any('outline' in v for v in s.get('fit',{}).values())
    if traced and any(abs(a-b)>.001 for a,b in zip(old,size)):
        if base:size=old[:]  # Keep cut vertices in their original coordinates.
        else:raise ValueError('Reset traced panels before resizing the shell.')
    for name,v in s['sockets'].items():
        if name==shovel.NAME:continue  # Reposition from the fitted hatch once it is rebuilt.
        for j in range(2):v[j]*=size[j]/old[j]
    if base or key!=s.get('frame','Hamster'):
        s['AxleShift']=0
        s.pop('tireFit',None)
        s.pop('tireStop',None)
    s.update(shell=size,frame=key,Wheelbase=delta[0],Track=delta[1],autoCollision='Surface',fitSurface=True)
    if base and not parts:
        for k,v in list(s.get('fit',{}).items()):
            if v.get('hingeOnly'):s['fit'].pop(k)
    s.pop('hingeHistory',None)
    if base:
        s.update(vehicleBase=key,bay=key)
        if not parts and not traced:
            s.pop('doorModes',None)
            s.update(doorCount=4 if key=='Hamster' else 0 if key=='Cobra' else 2,
                     dropGate=False,rearHinges=False,
                     disabledPanels=['DoorTrunk'] if key=='Cobra' else [])
        for name,(_,rotation) in layout['bay'].items():s.setdefault('rotations',{})[name]=rotation[:]
    # Keep hand-edited layouts recoverable without overlaying the old hull on a new shell.
    if s.get('collisionParts'):
        s.setdefault('previousCollision',{}).update(s['collisionParts'])
        s['collisionParts']={}
    return 'Surface refitted'+(' · retained shell size for traced cuts' if traced and base else '')

def suggestions(files,initial,orig,groups,sep,parts,s,anchors,focus=None):
    key=s.get('frame','Hamster')
    body=groups.get('Body',orig['Body'])
    raw,pos=donor(files,key)
    source=mesh_box(raw);target=mesh_box(body)
    def map_point(point):
        return [c+(x-a)*(d-c)/max(.001,b-a) for x,(a,b),(c,d) in zip(point,source,target)]
    defaults={k:map_point(pos[k]) if k in pos else list(v) for k,v in initial.items()}
    def cabin_targets():
        return cabin_fit.fitted(cabin_fit.stock(files),body,cabin_layout(groups,s),s,defaults.get('socDriver'),focus)
    if focus in CABIN or focus=='cabin':
        return {k:[round(n,4) for n in v] for k,v in cabin_targets().items() if k in s['sockets']}
    if 'socTrunkDoor' in pos and not s.get('fit',{}).get('DoorTrunk',{}).get('source'):
        defaults['socTrunkDoor']=map_point([a+b for a,b in zip(pos['socTrunkDoor'],stock_lift_origin(files,key))])
    if key!='Hamster':
        ham=mesh_box(orig['Body'])
        for k in defaults.keys()-pos.keys():
            defaults[k]=[c+(x-a)*(d-c)/max(.001,b-a) for x,(a,b),(c,d) in zip(initial[k],ham,target)]
    for part,name in anchors.items():
        if part not in groups:continue
        if part=='Windshield' and part in (sep or {}):
            # The prepared group contains the removable front pane only.
            box=mesh_box(groups[part])
            defaults[name]=[v+(a+b)/2 for v,(a,b) in zip(s['sockets'][name],box)]
        elif part=='DoorTrunk' and s.get('fit',{}).get(part,{}).get('shift'):
            # A rebased panel already contains the compensating local offset.
            defaults[name]=s['sockets'][name][:]
        elif part in (sep or {}) and part not in parts and not s.get('fit',{}).get(part,{}).get('source'):
            off=s['sockets'][name]
            vertices=[tuple(x+y for x,y in zip(v[0],off)) for ts in groups[part].values() for tri in ts for v in tri]
            from workshop import bounds
            box=bounds(vertices)
            defaults[name]=hinge(part,box,vertices,s)
        elif 'outline' in s.get('fit',{}).get(part,{}):
            spec=s['fit'][part]
            defaults[name]=spec.get('mountPivot',spec['pivot'])[:]
    bay=s.get('engineBay')
    if bay and bay.get('center'):
        import engine_bay
        for n,(point,_) in engine_bay.fitted(files,bay).items():defaults[n]=point
    if 'Body' in parts or key!='Hamster':
        # Probe the outer skin instead of leaving trim suspended at the bounding box.
        for name,panel,i,j,k,sign in [('socFuelCap','DoorFrontLeft',0,2,1,-1),('socRoofSlot1','Hood',0,1,2,1),('socOrnament','Hood',0,1,2,1)]:
            if name not in defaults:continue
            v=defaults[name]
            hit=sample(body,panel,[v[i]],[v[j]]).get((0,0))
            if hit is not None:v[k]=sign*hit
    if focus in (None,'all'):defaults.update(cabin_targets())
    return {n:[round(x,4) for x in defaults[n]] for n,_,_,_ in steps(s,anchors)
            if n in defaults and focus in (None,'all',n)}

def cabin_scene(files,body,layout,s,driver_view=False):
    edit=deepcopy(s.get('interior',{}))
    # The driver's pivot lies below the dash. Pull back the same seat camera so it fits.
    driver=s['sockets'].get('socDriver',[-42,0,52])
    if driver_view:
        edit['eye']=[driver[0]-65,0,round(max(173-layout['drop'],driver[2]+91),1)]
    else:
        edit['eye']=cabin_fit.eye(cabin_fit.stock(files),driver,layout)
    # Cut away the rear wall and seat backs in this view only. A short cab
    # would otherwise hide every marker behind the truck bed.
    cutoff=driver[0]-8
    visible={k:[tri for tri in tris if max(v[0][0] for v in tri)>cutoff] for k,tris in body.items()}
    if not any(visible.values()):visible=body
    data=interior.editor(visible,files,layout,edit,vehicle=s)
    return dict(rows=data['rows'],eye=edit.get('eye',data['camera']))

def screen(pos,eye):
    x,y,z=[a-b for a,b in zip(pos,eye)]
    c=cos(radians(35));s=sin(radians(35));d=x*c-z*s
    if d<=4:return None
    return [460+390*y/d,280-390*(x*s+z*c)/d,d]

def cabin_point(pos,eye,u,v):
    p=screen(pos,eye)
    if not p:raise ValueError('Use Exterior to move the point in front of the camera.')
    c=cos(radians(35));s=sin(radians(35));d=p[2];a=(u-460)/390;b=(v-280)/390
    return [round(x+y*d,3) for x,y in zip(eye,(c-b*s,a,-s-b*c))]
