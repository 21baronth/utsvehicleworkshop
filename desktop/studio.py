import vehicle_collision as vc
import placement
import shovel
import cabin_fit
import socket_preview
import game_preview
import inspection
import wheel_arch
import tire_fit
from standalone import *
from motion import DETAIL,SWING,angle,swings
from fitting import BAY,choices,fit_parts,chassis,SIDE_DOORS,DOOR_STATES,DOOR_PRESETS,door_modes
from formats import model,objread
from assembly import assemble,panel_side,hinge,mesh_box
from object_manager import catalog
from panels import cut_plane,projection,sample,suggest,estimate,clearance,clearance_note
from itertools import product
from copy import deepcopy
PARTS=['Body','DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight','Hood','DoorTrunk','Windshield']
ANCHOR=dict(zip(PARTS[1:],['socDoorLeft','socDoorRight','socDoorLeft_Rear','socDoorRight_Rear','socHood','socTrunkDoor','socWindshield']))
ANCHOR['Bedbox']='socBedbox'

def change_hinges(groups,orig,s,separated,mode,refit=False):
    # Rebase the closed geometry exactly once per user action. Subsequent
    # socket edits stay manual and do not drift on save/reload.
    keys={'dropGate':['DoorTrunk'],'rearHinges':['DoorRearLeft','DoorRearRight']}[mode]
    for key in keys:
        if key in inactive_doors(s):continue
        socket=ANCHOR[key]
        old=s['sockets'][socket]
        fit=s.setdefault('fit',{})
        history=s.setdefault('hingeHistory',{})
        old_spec=deepcopy(fit.get(key))
        previous=history.pop(key,None)
        # A direction switch is reversible, including absence of a fitted panel.
        # Preserve manual changes made after the previous switch.
        if not refit and previous and previous['enabled']!=s[mode] and previous['after']==[old,old_spec]:
            s['sockets'][socket],saved=previous['before']
            if saved is None:fit.pop(key,None)
            else:fit[key]=saved
            continue
        mesh=groups.get(key,orig[key])
        vertices=[tuple(a+b for a,b in zip(v[0],old)) for tris in mesh.values() for tri in tris for v in tri]
        pivot=hinge(key,bounds(vertices),vertices,s)
        spec=s.setdefault('fit',{}).get(key,{})
        if key in (separated or {}) and not spec.get('source') and 'outline' not in spec:
            # A named panel is stored in body space. Transform the change
            # in origin through the user's existing size and rotation.
            delta=[(a-b)*k/100 for a,b,k in zip(pivot,old,spec.get('size',[100]*3))]
            motion=rotated(delta,spec.get('angles',[0]*3))
            if spec:
                spec['shift']=[x+a-b+c for x,a,b,c in zip(spec.get('shift',[0]*3),old,pivot,motion)]
        else:
            spec=s['fit'].setdefault(key,{})
            if not spec or (not s[mode] and set(spec)=={'shift'} and not previous):
                spec['hingeOnly']=True
            spec['shift']=[x+a-b for x,a,b in zip(spec.get('shift',[0]*3),old,pivot)]
        s['sockets'][socket]=pivot
        if not refit:history[key]=dict(enabled=s[mode],before=[old,old_spec],after=deepcopy([pivot,fit.get(key)]))

def vec(text,n):
    v=list(map(float,text.replace(',',' ').split()))
    if len(v)!=n or any(not math.isfinite(x) or abs(x)>5000 for x in v):raise ValueError('Enter '+str(n)+' finite coordinates')
    return v
def fmt(v):return '   '.join('%g'%round(x,4) for x in v)
def rotated(v,r):
    x,y,z=v
    for i,angle in enumerate(r):
        c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
        if i==0:x,z=x*c-z*s,x*s+z*c
        if i==1:x,y=x*c-y*s,x*s+y*c
        if i==2:y,z=y*c+z*s,-y*s+z*c
    return x,y,z
def fit_cut(body,part,item,previous,auto):
    plane=cut_plane(part,item)
    if plane=='RearHood':
        # A manual trace starts with the donor's front socket. Never use that
        # position for inward reach, even if the user drew all points by hand.
        item.setdefault('originalPivot',previous[:])
        item['fitHinge']=True
        item.pop('mountPivot',None)
        auto=True
    if auto and item['outline']:
        item['pivot'],_=estimate(body,plane,item['outline'])
        item.setdefault('originalPivot',previous[:])

def preview_cut(body,part,outline,pivot,depth,auto,gap=0,follow=False,surface=None,path=None):
    """Clip the source skin with the export algorithm without changing project data."""
    from fitting import cut
    if (auto or part=='RearHood') and outline:pivot,_=estimate(body,part,outline)
    rest,patch=cut(body,part,outline,pivot,depth,gap,follow,surface=surface,path=path)
    scene=[]
    for mesh,color,offset in ((rest,'#82959f',(0,0,0)),(patch,'#39f6c4',pivot)):
        for tris in mesh.values():
            for tri in tris:
                scene.append((color,[tuple(a+b for a,b in zip(p,offset)) for p,n,uv in tri]))
    return scene

import interior,engine_bay,fit_checks,materials
def prepare_geometry(obj,files,parts,s):
    """Retain one fitted model. Snapshot mutable editor controls, never the triangle arrays."""
    inputs=(parts,bool((obj.image or any('materials' in i for i in parts.values())) and obj.texture_on.get()),s.get('skin'),
            {k:s.get(k) for k in ('vehicleBase','fitSurface','autoCollision','disabledPanels','dropGate','rearHinges','autoBacking','named','align','shell','fit','doorCount','doorModes','builtPanels','Wheelbase','Track','Height','AxleShift')},
            {k:s['sockets'].get(k) for k in ANCHOR.values()})
    prev=getattr(obj,'_prepared',None)
    if prev and prev[0] is obj.orig and prev[1]==inputs and all(
            obj.cache.get(path) is rows for path,rows in prev[2].items()):
        return prev[3],prev[4]
    materials.prepare(obj,files,parts,s.get('skin'))
    separated={} if s.get('named') or parts.get('Body',{}).get('objects') else None
    groups={part:Studio.geometry(obj,part,item,separated) for part,item in parts.items()}
    backed=[]
    fit_parts(files,obj.orig,groups,s,ANCHOR,rotated,separated,backed)
    placement.stock_geometry(files,obj.orig,groups,separated,parts,s,ANCHOR,rotated)
    if 'Body' in parts and s.get('autoCollision')=='Surface':
        # Frame scaling and alternate chassis can create donor panels which
        # aren't present in the imported preview. Only fit actual components.
        active=set(parts)|set(separated or {})|{k for k,v in s.get('fit',{}).items() if v and not v.get('hingeOnly')}
        groups={k:mesh for k,mesh in groups.items() if k in active}
    report={}
    if 'Body' in parts:
        custom=set(parts)|set(separated or {})|set(s.get('fit',{}))
        report=fit_checks.inspect_fit(groups,obj.orig,s,ANCHOR,custom,inactive_doors(s))
    obj.fit_report=dict(report,backed=backed)
    sources={item['path']:obj.cache[item['path']] for item in parts.values()}
    obj._prepared=(obj.orig,deepcopy(inputs),sources,groups,separated)
    return groups,separated


def scene_inputs(s,view=None,engine="VRUM"):
    keys=['frame','holders','shell','sealCuts','innerFaces','WheelTravel','MaxSteeringAngle','Wheelbase','Track','Height','AxleShift','tireFit','tireStop','dropGate','interior','engineBay','fuelCap']
    keys.append('builtPanels')
    if view in game_preview.VIEWS:
        return {**{k:s.get(k) for k in [*keys,'rotations','sockets','cabin']},'previewEngine':engine}
    if s.get('engineBay'):keys+=['rotations']
    return {**{k:s.get(k) for k in keys},'mounts':{k:v for k,v in s.get('sockets',{}).items() if k in ANCHOR.values() or k=='socFuelCap' or k in BAY and s.get('engineBay')}}


def preview_parts(obj,files,parts,groups,s,separated,view,frame_tab=False,tracing=False,engine='VRUM'):
    assembled=view in game_preview.VIEWS and not tracing
    visible,frame=raw_parts(obj,files,parts,groups,s,separated,'Full build' if assembled else view,frame_tab,tracing)
    if not tracing and view!='Chassis only' and ('Body' in visible or 'Body' not in parts and view=='Auto'):
        plain=visible
        visible=interior.decorate(visible,obj.orig['Body'],s,files,panels=groups)
        visible=engine_bay.decorate(files,visible,obj.orig['Body'],s,plain)
        # Preview the closed child actor without baking it into cuts or collision.
        show_stock = assembled or view=='Full build' or (view=='Auto' and 'Body' not in parts and not frame_tab)
        if 'Body' in visible and show_stock and 'socFuelCap' in s.get('sockets',{}):
            body=visible['Body']
            visible={**visible,'Body':{**body,0:[*body.get(0,()),*preview_fuel_cap(files,s)]}}
    if not tracing:visible=panel_builder.decorate(visible,s,groups)
    if assembled:visible=game_preview.assemble(files,visible,groups,s,view,engine)
    return visible,frame

def raw_parts(obj,files,parts,groups,s,separated,view,frame_tab=False,tracing=False):
    """Return visible meshes and a separate reference layer. Never edit export groups."""
    if tracing:return {'Body':groups.get('Body',obj.orig['Body'])},[]
    if view=='Full build' or (view=='Auto' and 'Body' not in parts and not frame_tab):
        return {k:v for k,v in {**obj.orig,**groups}.items() if k not in inactive_doors(s)},[]
    frame=[] if view=='Custom only' else chassis(files,s)
    if view=='Chassis only':return {},frame
    visible=set(parts)|{k for k,v in s.get('fit',{}).items() if v and not v.get('hingeOnly')}|set(separated or {})
    if 'Body' not in parts and s.get('vehicleBase','Hamster')!='Hamster':visible.update(groups)
    visible.difference_update(inactive_doors(s))
    # Older paint-replacement and additive projects mix original and
    # imported faces in one slot. Refit the import without the template.
    if 'Body' in parts and parts['Body']['mode']!=1:
        split={} if s.get('named') or parts.get('Body',{}).get('objects') else None
        clean={k:Studio.geometry(obj,k,item,split,clean=True) for k,item in parts.items()}
        fit_parts(files,obj.orig,clean,s,ANCHOR,rotated,split)
        placement.stock_geometry(files,obj.orig,clean,split,parts,s,ANCHOR,rotated)
        groups=clean
    return {k:g for k,g in groups.items() if k in visible},frame

def object_view(obj,parts):
    if 'Body' not in parts:raise ValueError('Import a body first.')
    item=parts['Body']
    return catalog(obj,item).view(item)

def manage_objects(obj,files,parts,s,initial,draft):
    body=parts['Body']
    source=catalog(obj,body)
    source.validate(draft)
    previous=body.get('objects',{}).get('roles',{})
    changed={i for i in previous.keys()|draft['roles'].keys() if previous.get(i)!=draft['roles'].get(i)}
    affected=set()
    for i in changed:
        role=draft['roles'].get(i)
        auto=source.rows[int(i)][0][2]
        auto=panel_side(auto,source.rows[int(i)][1],body['axis'],body.get('sideCenter',0))
        affected.update((previous.get(i,auto),role or auto))
        if role in inactive_doors(s):raise ValueError('Enable this panel in Move or choose its side door in Frame first.')
        if role in ANCHOR and (role in parts or any(k in s.get('fit',{}).get(role,{}) for k in ('source','outline'))):
            raise ValueError(role+' already has a separate import, donor or cut. Clear it before assigning objects.')
    if 'Bedbox' not in draft['roles'].values():s['sockets'].pop('socBedbox',None)
    body['objects']=draft
    s['named']=True
    if not body.get('assembled') and not any('outline' in v for v in s.get('fit',{}).values()):
        assemble(parts,s,obj.orig,files,ANCHOR,initial,'Preserve')
    else:
        _,split=prepare_geometry(obj,files,parts,s)
        length,width=s.get('shell',[100,100])
        factors=[1,1,1] if s.get('align') else [length/100,width/100,1]
        for key in affected.intersection(ANCHOR):
            if key in split and key not in parts and not s.get('fit',{}).get(key,{}).get('source'):
                box=[[v*f for v in pair] for pair,f in zip(mesh_box(split[key]),factors)]
                vertices=([x*f for x,f in zip(v[0],factors)] for tris in split[key].values() for tri in tris for v in tri)
                s['sockets'][ANCHOR[key]]=hinge(key,box,vertices,s)
    prepare_geometry(obj,files,parts,s)
    return 'Object Manager · %d assigned · %d locked'%(len(draft['roles']),len(draft['locks']))

class Studio(App):
    def __init__(self,r,files,paks=PAKS):
        self.paks=paks
        self.files=files;self.root=r;self.angle=-.62;self.pitch=.33;self.zoom=1;self.scene=[];self.ref=[];self.faces=False
        self.socket_center=None
        self.socket_focus=None
        self.right_orbit=False
        self.open_cabin=None
        self.route_cache={}
        self.skin='';self.image=None;self.engine_bay={};self.interior={};self.collisionParts={};self.parts={};self.cache={};self.ghost=tk.BooleanVar(value=False)
        r.geometry('1260x790');r.title("Baron's Vehicle Workshop - Under the Sand Edition | 0.31.0")
        import workspace
        left=workspace.workspace(self,r,PARTS)
        r=self.viewport
        def label(parent,t):ttk.Label(parent,text=t,foreground='#ddb078').pack(anchor='w',pady=(7,3))
        def button(parent,t,fn,style='TButton'):ttk.Button(parent,text=t,style=style,command=lambda:self.guard(fn)).pack(fill='x',pady=3)
        def combo(parent,options,fn):
            w=ttk.Combobox(parent,state='readonly',values=options,width=32);w.pack(fill='x',pady=3)
            if options:w.current(0)
            w.bind('<<ComboboxSelected>>',lambda e:self.guard(fn));return w
        def entry(parent,t):
            w=ttk.Entry(parent);w.pack(fill='x',pady=2);self.set(w,t);return w
        self.car=tk.StringVar(value='Hamster')  # Stable cooked runtime template
        self.vehicle_base=combo(self.library,list(files.layouts),self.change_vehicle_base)
        self.vehicle_base.configure(width=19)
        workspace.components(self,PARTS)
        self.tabs=ttk.Notebook(left,style='Inspector.TNotebook');self.tabs.pack(fill='both',expand=True,pady=7)
        a,b,c,d,e=[ttk.Frame(self.tabs,padding=8) for _ in range(5)]
        for frame,t in zip((a,b,c,d,e),('Parts','Sockets','Collision','Tune','Build')):self.tabs.add(frame,text=t)
        self.part=combo(a,PARTS,self.select)
        tools=ttk.Frame(a);tools.pack(fill='x',pady=4)
        label(a,'Orientation')
        self.axis=combo(a,['Z up   /   '+x for x in ['+X','-Y','-X','+Y']]+['Y up   /   '+x for x in ['+X','+Z','-X','-Z']]+['Y up / +Z mirrored (veh)'],lambda:None)
        self.mode=combo(a,['Replace paint','Replace whole part','Add geometry'],lambda:None)
        label(a,'Scale XYZ (%)');self.scale=entry(a,'100 100 100')
        label(a,'Offset XYZ (cm)');self.offset=entry(a,'0 0 0')
        self.flip=tk.BooleanVar()
        ttk.Checkbutton(a,text='Reverse winding',variable=self.flip).pack(anchor='w')
        button(a,'Apply part',self.apply);button(a,'Restore selected part',self.restore)
        button(a,'Save selected template OBJ',self.save)
        button(a,'Material Manager',self.material_manager)
        button(a,'Load shared UV texture (PNG / JPG)',self.image_load)
        self.isolate=tk.BooleanVar()
        self.texture_on=tk.BooleanVar(value=True)
        ttk.Checkbutton(a,text='Apply texture maps and colors',variable=self.texture_on,command=self.refresh).pack(anchor='w')
        ttk.Checkbutton(a,text='Show selected part only',variable=self.isolate,command=self.refresh).pack(anchor='w')
        button(a,'Side doors and cabin → Frame',lambda:self.tabs.select(5))
        self.socket_tip=ttk.Label(b,wraplength=280,foreground='#ffbf74')
        self.socket_tip.pack(fill='x',pady=(4,6))
        self.socket=combo(b,[],self.socket_read)
        row=ttk.Frame(b);row.pack(fill='x')
        for name,step in [('Previous',-1),('Next',1)]:
            ttk.Button(row,text=name,command=lambda d=step:self.guard(lambda:self.socket_step(d))).pack(side='left',fill='x',expand=True)
        self.omit_point=ttk.Button(b,text='Omit this point',command=lambda:self.guard(
            lambda:self.include_points([self.socket.get()],False)))
        self.omit_point.pack(fill='x')
        row=ttk.Frame(b);row.pack(fill='x')
        self.socket_views={}
        for mode,title in [('seat','Cabin view'),('exterior','Exterior view'),('orbit','Orbit point')]:
            parent=b if mode=='orbit' else row
            control=ttk.Button(parent,text=title,command=lambda key=mode:self.socket_camera(key))
            control.pack(side='top' if parent is b else 'left',fill='x',expand=True)
            self.socket_views[mode]=control
        self.show_item=tk.BooleanVar(value=True)
        row=ttk.Frame(b);row.pack(fill='x',pady=3)
        self.item_toggle=ttk.Checkbutton(row,text='Show item preview',variable=self.show_item,command=self.draw)
        self.item_toggle.pack(side='left')
        self.frame_item=ttk.Button(row,text='Frame item',command=self.frame_socket_item)
        self.frame_item.pack(side='right')
        self.item_note=ttk.Label(b,wraplength=275,foreground='#8ae6d0')
        self.item_note.pack(fill='x')
        self.preview_engine=combo(b,['VRUM','SATAMA'],lambda:self.refresh() if self.preview.get() in game_preview.VIEWS else self.draw())
        self.preview_engine.pack_forget()
        from holder_ui import edit_holders
        button(b,'Holder Manager',lambda:edit_holders(self),'Build.TButton')
        from inspection_ui import FitTools
        self.fit_tools=FitTools(self,b)
        button(b,'Auto-place this point',lambda:self.auto_place(False),'Build.TButton')
        button(b,'Fit driver, wheel and cassette',lambda:self.auto_place('cabin'))
        button(b,'Auto-place all enabled points',lambda:self.auto_place(True))
        label(b,'Location XYZ (cm)');self.loc=entry(b,'')
        label(b,'Pitch / yaw / roll (degrees)');self.rot=entry(b,'')
        button(b,'Move socket',self.socket_apply)
        button(b,'Restore original location',self.socket_reset)
        options=ttk.LabelFrame(b,text='Optional points',padding=7)
        options.pack(fill='x',pady=6)
        ttk.Label(options,wraplength=260,text='Unchecked points are skipped during placement and left out of the PAK. Positions are kept in the project.').pack(fill='x')
        self.holder_button=ttk.Button(options,command=lambda:self.guard(lambda:self.include_points(
            placement.HOLDERS,all(n in self.off_mounts for n in placement.HOLDERS))))
        self.holder_button.pack(fill='x',pady=5)
        grid=ttk.Frame(options);grid.pack(fill='x')
        self.optional_points={}
        self.holder_checks=[]
        for i,name in enumerate(placement.OPTIONAL):
            var=self.optional_points[name]=tk.BooleanVar(value=True)
            check=ttk.Checkbutton(grid,text=placement.GUIDE[name][0],variable=var,
                command=lambda n=name,v=var:self.guard(lambda:self.include_points([n],v.get()))
                )
            check.grid(row=i//2,column=i%2,sticky='w',padx=3,pady=2)
            if name in placement.HOLDERS:self.holder_checks.append(check)
            if name==shovel.NAME:self.shovel_toggle=check
        ttk.Label(options,text='Shovel requires a main hatch or tailgate.',wraplength=260).pack(fill='x')
        label(b,'Fuel cap donor  /  socFuelCap')
        self.fuel_cap=combo(b,['Hamster · round cap','Pickup · hinged door'],self.refresh)
        label(b,'Use Full build to see the closed cap.\nCenter it on the left-side opening.\nThe recess must be part of the body.')
        label(b,'The gold marker shows the active socket.\nWheel positions follow Tune settings.')
        label(c,'Automatic collision / fitted parts')
        self.detail=combo(c,list(DETAIL),self.refresh)
        self.cpart=combo(c,PARTS,self.collision_status)
        button(c,'Open Collision Workshop',self.edit_collision,'Build.TButton')
        button(c,'Rebuild collision from model',self.rebuild_profile)
        self.cstatus=ttk.Button(c,command=self.reset_collision)
        self.cstatus.pack(fill='x')
        self.oldcollision=ttk.Button(c,text='Review previous shapes',command=lambda:self.guard(lambda:self.edit_collision(True)))
        self.oldcollision.pack(fill='x')
        self.manual=c=ttk.Frame(c)
        c.pack(fill='x')
        label(c,'Manual body boxes')
        self.box=combo(c,[],self.box_read)
        self.bfields=[]
        for t in ('Center XYZ (cm)','Dimensions XYZ (cm)','Pitch / yaw / roll (degrees)'):
            label(c,t);self.bfields.append(entry(c,''))
        button(c,'Update box',self.box_apply);button(c,'New box',self.box_new);button(c,'Delete selected box',self.box_delete)
        self.allboxes=tk.BooleanVar(value=True)
        ttk.Checkbutton(c,text='Show all boxes',variable=self.allboxes,command=self.refresh).pack(anchor='w')
        label(c,'Gold = manual   /   Teal = automatic')
        self.drive=combo(d,['Default','AWD','FWD','RWD'],lambda:None)
        self.tune={}
        for k,t in zip(['Wheelbase','Track','Height','AxleShift','SpringStrength','ShockAbsorption','WheelTravel','BrakePressure','MaxSteeringAngle','Torque','GearSpeed','Mass'],['Wheelbase change (cm)','Track change (cm)','Wheel height change (cm)','Axle shift X (cm)','Spring strength (%)','Front damping (%)','Wheel travel (%)','Brake pressure (%)','Steering angle (%)','Gear torque (%)','Gear speeds (%)','Mass override (%)']):
            row=ttk.Frame(d);row.pack(fill='x',pady=2);ttk.Label(row,text=t).pack(side='left')
            w=ttk.Entry(row,width=8);w.pack(side='right');self.set(w,'0' if len(self.tune)<4 else '100');self.tune[k]=w
        self.link_damping=tk.BooleanVar(value=True)
        row=ttk.Frame(d);row.pack(fill='x')
        ttk.Checkbutton(row,text='Link rear damping',variable=self.link_damping,
                        command=lambda:self.guard(self.link_shocks)).pack(side='left')
        self.rear_damping=ttk.Entry(row,width=8)
        self.rear_damping.pack(side='right')
        from tune_profiles import HandlingProfiles
        self.handling=HandlingProfiles(d,self)
        self.handling.pack(before=self.drive,fill='x',pady=(0,8))
        ttk.Label(d,text='Drivetrain',foreground='#ddb078').pack(before=self.drive,anchor='w')
        ttk.Label(row,text='Rear % ').pack(side='right')
        row=ttk.Frame(d);row.pack(fill='x',pady=4)
        for title,values in [('Extra damping',tire_fit.EXTRA_DAMPING),('Firm springs',tire_fit.FIRM_SPRINGS),('Stock',{})]:
            ttk.Button(row,text=title,command=lambda v=values:self.guard(lambda:self.set_suspension(v))).pack(side='left',expand=True,fill='x')
        ttk.Label(d,text='Spring / damping presets (%) · Extra 100/135 · Firm 120/80 · Stock 100/100. Each links both axles.',wraplength=280).pack(anchor='w')
        button(d,'Update wheel markers',self.refresh)
        label(d,'Standard UTS engine attachment.')
        label(e,'Permanent vehicle ID');self.uid=entry(e,'VW'+uuid.uuid4().hex[:10].upper())
        button(e,'Generate fresh ID',lambda:self.set(self.uid,'VW'+uuid.uuid4().hex[:10].upper()))
        label(e,'Export target')
        self.profile=combo(e,['Clean game','Installed mods','UTTAF + Vehicle Book'],self.export_target)
        self.target_hint=ttk.Label(e,wraplength=272)
        self.target_hint.pack(anchor='w',pady=4)
        self.key=combo(e,['F7','F6','F8','F5','F9','F4','F3'],lambda:None)
        self.export_target()
        label(e,'Vehicle Book · automatic registration')
        ttk.Label(e,text='Optional listing details. A blank name uses the dash name or vehicle ID.',wraplength=272).pack(anchor='w')
        self.book_fields={}
        for name,title in [('name','Display name'),('author','Author'),('version','Mod version'),('distance_cm','Spawn distance (950–2000 cm)')]:
            label(e,title)
            self.book_fields[name]=entry(e,'950' if name=='distance_cm' else '')
        self.book_discovery=tk.BooleanVar(value=True)
        ttk.Checkbutton(e,text='Allow Add to Discovered',variable=self.book_discovery,command=self.checkpoint).pack(anchor='w',pady=5)
        button(e,'Save project',self.save_project);button(e,'Open project',self.open_project)
        rig=ttk.Frame(self.tabs,padding=7);self.tabs.add(rig,text='Frame')
        label(rig,'Side doors / cabin')
        self.doors=combo(rig,DOOR_LABELS,self.choose_door_layout)
        self.door_controls={}
        self.door_config={}
        for key,title in zip(SIDE_DOORS,('Front left','Front right','Rear left','Rear right')):
            row=ttk.Frame(rig);row.pack(fill='x',pady=2)
            ttk.Label(row,text=title,width=13).pack(side='left')
            field=combo(row,[m.title() for m in DOOR_STATES],self.change_door)
            field.configure(width=13)
            self.door_controls[key]=field
        ttk.Label(rig,text='Fixed joins the closed panel to the body. Removed leaves the opening empty. Set it back to Functional to edit.',wraplength=275).pack(anchor='w',pady=4)
        self.cabin=combo(rig,CABIN_LABELS,self.update)
        self.cabin_note=ttk.Label(rig,wraplength=285)
        self.cabin_note.pack(anchor='w')
        label(rig,'Chassis layout / two axles')
        self.base=combo(rig,list(files.layouts),self.base_read)
        label(rig,'Shell length / width (cm)')
        self.span=entry(rig,'')
        label(rig,'Wheelbase / track (cm)')
        self.spacing=entry(rig,'')
        button(rig,'Apply dimensions',self.apply_frame)
        self.arch_clearance=tk.BooleanVar(value=True)
        ttk.Checkbutton(rig,text='Estimate track and height',variable=self.arch_clearance).pack(anchor='w')
        button(rig,'Fit wheel arches',self.fit_arch_form,'Build.TButton')
        label(rig,'Engine bay / three mounting points')
        self.bay=combo(rig,list(files.layouts),lambda:None)
        button(rig,'Load mounts into Sockets',self.apply_bay)
        self.named=tk.BooleanVar()
        self.split_control=ttk.Checkbutton(rig,text='Split named parts / omit wheels',variable=self.named,command=self.refresh)
        self.split_control.pack(anchor='w')
        self.align=tk.BooleanVar()
        ttk.Checkbutton(rig,text='Align to named wheel centers',variable=self.align,command=self.refresh).pack(anchor='w')

        panel=ttk.Frame(self.tabs,padding=7);self.tabs.add(panel,text='Fit')
        self.panel=combo(panel,PARTS[1:-1],self.read_panel)
        self.rear_hood=tk.BooleanVar()
        self.hood_control=ttk.Checkbutton(panel,text='Rear engine cover (top hinge)',variable=self.rear_hood,command=self.hood_changed)
        self.source=combo(panel,[],lambda:None)
        self.fitfields=[]
        for t,v in [('Size XYZ (%)','100 100 100'),('Pitch / yaw / roll','0 0 0'),('Local offset XYZ','0 0 0')]:
            label(panel,t);self.fitfields.append(entry(panel,v))
        button(panel,'Apply panel',self.apply_panel)
        button(panel,'Mirror adjustments to opposite door',self.mirror_door)
        button(panel,'Reset panel',self.reset_panel)
        self.whole=tk.BooleanVar(value=True)
        ttk.Checkbutton(panel,text='Whole panel · automatic depth',variable=self.whole,
                        command=self.depth_mode).pack(anchor='w')
        label(panel,'Manual inward reach (cm)')
        self.depth=entry(panel,'25')
        row=ttk.Frame(panel);row.pack(fill='x')
        row.columnconfigure((0,1),weight=1,uniform='cut')
        for index,(title,fn) in enumerate([('Suggest cut',self.suggest_cut),('Trace',self.trace_start),
                                           ('Apply cut',self.trace_done),('Cancel',self.cancel_trace)]):
            ttk.Button(row,text=title,command=lambda f=fn:self.guard(f),
                       style='Build.TButton' if index==2 else 'TButton').grid(
                           row=index//2,column=index%2,sticky='ew',padx=1,pady=1)
        self.lining=tk.BooleanVar()
        ttk.Checkbutton(panel,text='Force 1.5 cm lining (auto in Move)',variable=self.lining).pack(anchor='w')
        ttk.Label(panel,text='Right-drag to orbit. Mark corners on both sides of a fold. Click an edge to insert a point.',
                  foreground='#ddb078',wraplength=272).pack(anchor='w',pady=5)
        motion=ttk.Frame(self.tabs,padding=8);self.tabs.add(motion,text='Move')
        self.sliders={};self.opening={};self.readouts={};self.play_id=None
        self.enabled_panels={}
        for k,title in [('Hood','Include hood'),('DoorTrunk','Include hatch / tailgate')]:
            var=self.enabled_panels[k]=tk.BooleanVar(value=True)
            ttk.Checkbutton(motion,text=title,variable=var,command=lambda k=k:self.panel_enabled(k)).pack(anchor='w')
        label(motion,'Opening direction keeps the panel attached.')
        self.contacts={}
        self.auto_back=tk.BooleanVar(value=True)
        self.seal_cuts=tk.BooleanVar(value=True)
        self.inner_faces=tk.BooleanVar(value=True)
        self.overlay=tk.BooleanVar()
        ttk.Checkbutton(motion,text='Auto-back single-sided panels',variable=self.auto_back,command=self.refresh).pack(anchor='w')
        ttk.Checkbutton(motion,text='Seal cut edges',variable=self.seal_cuts,command=self.refresh).pack(anchor='w')
        ttk.Checkbutton(motion,text='Back exposed cut faces',variable=self.inner_faces,command=self.refresh).pack(anchor='w')
        self.fit_notes=ttk.Label(motion,wraplength=275,foreground='#efb36a')
        self.fit_notes.pack(anchor='w')
        self.trunk_fix=ttk.Button(motion,text='Review trunk lining',command=lambda:self.edit_interior('trunk'))
        label(motion,'Preview opening / closed meshes export')
        self.hinge_modes={}
        self.motion_spec=swings({},dict(Bedbox=True))
        for key,text in [('dropGate','Drop-down tailgate'),('rearHinges','Rear-hinged back doors')]:
            self.hinge_modes[key]=tk.BooleanVar(value=False)
            ttk.Checkbutton(motion,text=text,variable=self.hinge_modes[key],
                            command=lambda k=key:self.switch_hinges(k)).pack(anchor='w')
        self.lift_button=ttk.Button(motion,text='Refit hinge to open upward',command=lambda:self.guard(self.lift_hatch))
        self.lift_button.pack(fill='x',pady=3)
        for part,title in zip(self.motion_spec,['Front left','Front right','Rear left','Rear right','Hood','Hatch','Bedbox lid']):
            line=ttk.Frame(motion);line.pack(fill='x',pady=4)
            ttk.Label(line,text=title,width=11).pack(side='left')
            self.opening[part]=tk.DoubleVar(value=0)
            self.readouts[part]=ttk.Label(line,width=6)
            self.readouts[part].pack(side='right')
            slider=ttk.Scale(line,from_=0,to=100,variable=self.opening[part],command=lambda v:self.pose(True))
            self.sliders[part]=slider
            slider.pack(fill='x',expand=True);slider.bind('<ButtonRelease-1>',lambda e:self.pose())
            slider.bind('<ButtonPress-1>',lambda e:self.stop_play())
        button(motion,'Open all',lambda:self.all_pose(100))
        button(motion,'Close all',lambda:self.all_pose(0))
        self.play_button=ttk.Button(motion,text='Play cycle',command=self.play)
        self.play_button.pack(fill='x',pady=3)
        ttk.Checkbutton(motion,text='Show collision shapes',variable=self.overlay,command=self.draw).pack(anchor='w')
        button(motion,'Check body clearance',self.check_clearance)
        self.contact=ttk.Label(motion,wraplength=275);self.contact.pack(anchor='w')
        self.jump=ttk.Button(motion,text='Next crossing',command=self.next_contact)
        ttk.Label(motion,wraplength=275,foreground='#ddb078',
                  text='Preview only. Open or close a custom trunk lid in game to save its position.').pack(anchor='w',pady=(7,3))
        self.project_past=[];self.project_future=[];self.current_edit=None;self.replaying=False
        bar=ttk.Frame(r);bar.pack(fill='x')
        self.root.bind('<KeyPress>',self.project_key,add='+')
        for field in [*self.tune.values(),self.rear_damping,self.uid,*self.book_fields.values()]:
            field.bind('<FocusOut>',lambda e:self.checkpoint(),add='+')
        for combo_field in (self.drive,self.profile,self.key):
            combo_field.bind('<<ComboboxSelected>>',lambda e:self.checkpoint(),add='+')
        self.preview=combo(bar,['Auto','Chassis only','Custom only','Full build',*game_preview.VIEWS],self.choose_preview)
        self.preview.configure(width=15);self.preview.pack_configure(side='left',padx=8)
        self.guide=ttk.Label(bar,wraplength=290);self.guide.pack(side='left')
        workspace.cameras(self,r)
        self.assembly_mode=combo(tools,['Preserve positions','Smart fit'],lambda:None)
        self.assembly_mode.configure(width=19)
        self.detect=tk.BooleanVar(value=True)
        ttk.Checkbutton(tools,text='Detect orientation',variable=self.detect).pack(anchor='w')
        ttk.Button(tools,text='Auto Assemble',command=lambda:self.guard(self.assemble_parts),style='Build.TButton').pack(fill='x',pady=3)
        self.undo_button=ttk.Button(tools,text='Undo assembly',command=lambda:self.guard(self.undo_assembly))
        self.undo_button.pack(fill='x')
        self.summary=ttk.Label(r,wraplength=730);self.summary.pack(anchor='w',padx=10)
        self.c=cv=tk.Canvas(r,bg='#21282e',highlightthickness=0);cv.pack(fill='both',expand=True)
        self.tire_controls(rig,d)
        cv.bind('<Configure>',lambda ev:self.draw())
        self.trace_tools()
        cv.bind('<MouseWheel>',self.wheel)
        self.hover_job=None
        cv.bind('<Motion>',self.hover_surface)
        cv.bind('<Leave>',self.clear_hover)
        cv.bind('<Button-1>',self.trace_click)
        cv.bind('<B1-Motion>',self.trace_move)
        cv.bind('<Button-3>',self.right_press)
        cv.bind('<B3-Motion>',lambda e:self.drag(e) if self.right_orbit else self.move_marker(e))
        cv.bind('<ButtonRelease-3>',self.right_release)
        cv.bind('<ButtonRelease-1>',self.axis_finish)
        self.tabs.bind('<<NotebookTabChanged>>',self.change_tab)
        self.tabs.update_idletasks()
        self.reset()
    def tire_controls(self,frame,tune):
        self.show_tires=tk.BooleanVar()
        self.tire_steer=tk.DoubleVar()
        self.tire_bump=tk.DoubleVar()
        self.tire_pose=self.tire_source=self.tire_job=None
        for group in (frame,tune):
            ttk.Checkbutton(group,text='Live tire clearance',variable=self.show_tires,
                            command=self.refresh).pack(anchor='w')
        self.tire_info=ttk.Label(tune,wraplength=280)
        self.tire_info.pack(anchor='w')
        ttk.Button(tune,text='Restore stock tire size and limit',
                   command=lambda:self.guard(self.stock_tires)).pack(fill='x')
        box=self.tire_box=ttk.Frame(self.c,padding=9)
        self.tire_readout=ttk.Label(box,wraplength=300)
        self.tire_readout.pack(anchor='w')
        for text,var,start in [('Steering',self.tire_steer,-100),('Droop / bump',self.tire_bump,-100)]:
            row=ttk.Frame(box);row.pack(fill='x')
            ttk.Label(row,text=text,width=14).pack(side='left')
            ttk.Scale(row,from_=start,to=100,variable=var,length=175,
                      command=self.move_tires).pack(side='left',fill='x',expand=True)
        row=ttk.Frame(box);row.pack(fill='x')
        for title,turn,load in [('Left',-100,100),('Droop',0,-100),('Reset',0,0),('Right',100,100)]:
            ttk.Button(row,text=title,command=lambda a=turn,b=load:self.tire_preset(a,b)).pack(side='left',expand=True,fill='x')
        self.tire_result=ttk.Label(box)
        self.tire_result.pack(anchor='w')

    def rear_value(self,value):
        self.link_damping.set(value is None)
        self.rear_damping.config(state='normal')
        self.set(self.rear_damping,'' if value is None else value)
        if value is None:self.rear_damping.config(state='disabled')

    def link_shocks(self):
        self.rear_value(None if self.link_damping.get() else self.tune['ShockAbsorption'].get())
        self.update()

    def set_suspension(self,values):
        self.checkpoint()
        for key in ('SpringStrength','ShockAbsorption'):
            self.set(self.tune[key],values.get(key,100))
        self.rear_value(values.get('rearDamping'))
        self.update()

    def stock_tires(self):
        self.tire_fit=None
        self.tire_stop=None
        self.update()

    def tire_preset(self,turn,load):
        self.tire_steer.set(turn);self.tire_bump.set(load)
        self.move_tires()

    def move_tires(self,*_):
        if self.tire_job is None:
            self.tire_job=self.root.after(32,self.render_tires)

    def render_tires(self,redraw=True):
        if self.tire_job is not None:self.root.after_cancel(self.tire_job)
        self.tire_job=None
        if self.tire_source is None:return
        pose=self.tire_pose=tire_fit.preview(self.tire_source,self.tire_steer.get(),self.tire_bump.get())
        load=self.tire_bump.get()
        self.tire_readout.config(text='%.1f° steering  ·  %.0f%% %s  ·  Z %.1f cm'%(
            pose['angle'],abs(load),'droop' if load<0 else 'compression',pose['z']))
        hits=pose['hits']
        self.tire_result.config(text=('Check clearance · '+'  '.join(hits)) if hits else 'No fixed body contact at this pose',
                                foreground='#ff8668' if hits else '#71e6cb')
        if redraw:self.draw()

    def sync_tires(self,tab,settings):
        self.tire_pose=self.tire_source=None
        self.tire_box.place_forget()
        self.tire_spec=None
        if tab not in (3,5) or not self.files.tires:return
        self.tire_spec=tire_fit.specification(self.files,settings)
        self.tire_info.config(text=tire_fit.summary(self.tire_spec))
        if self.show_tires.get():
            self.tire_source=tire_fit.preview_source(self.files,self.groups,self.orig,settings)
            self.tire_box.place(x=12,y=12)
            self.render_tires(False)

    def draw_tires(self,tab):
        spec=getattr(self,'tire_spec',None)
        if not spec:return
        c=self.c;proj=self.project
        radius=spec['radius']
        for i,k in enumerate(tire_fit.CORNERS):
            cx,cy,_=spec['centers'][k]
            z=spec['rest'];yaw=0;contact=[]
            if self.tire_pose:
                pose=self.tire_pose['tires'][i]
                z=pose['center'][2];yaw=math.radians(pose['yaw']);contact=pose['contact']
            col='#ff674d' if contact else '#71e6cb'
            for face in contact:
                c.create_polygon(*[proj(p)[:2] for p in face],fill=col,stipple='gray25',outline=col)
            cs,sn=math.cos(yaw),math.sin(yaw)
            rings=[]
            for h in (-spec['half'],spec['half']) if self.tire_pose else (0,):
                ring=[]
                for a in range(49):
                    u=radius*math.cos(a*math.pi/24)
                    ring.append(proj((cx+cs*u-sn*h,cy+sn*u+cs*h,z+radius*math.sin(a*math.pi/24)))[:2])
                c.create_line(*ring,fill=col,width=2 if contact else 1,dash=(4,3))
                rings.append(ring)
            if len(rings)==2:
                for j in range(0,48,6):c.create_line(rings[0][j],rings[1][j],fill=col)
            x,y,_=proj((cx,cy,z))
            c.create_oval(x-4,y-4,x+4,y+4,fill=col,outline='#142630')
            if tab==3:c.create_text(x,y-13,text=k,fill='white')

    def project_key(self,e):
        if self.trace is not None or not e.state&4 or e.widget.winfo_class() in ('TEntry','Text','Entry'):return
        if e.keysym.lower() in ('z','y'):
            self.guard(lambda:self.project_step(e.keysym.lower()=='y' or bool(e.state&1)))
            return 'break'
    def checkpoint(self):
        if self.replaying or self.trace is not None:return
        try:
            data=dict(uid=self.uid.get(),parts=self.parts,settings=self.settings(),texture=self.skin,enabled=self.texture_on.get())
        except ValueError:return
        if self.current_edit==data:return
        if self.current_edit is not None:
            self.project_past.append(self.current_edit)
            del self.project_past[:-50]
            self.project_future.clear()
        self.current_edit=deepcopy(data)
    def project_step(self,redo):
        if self.trace is not None:return self.cut_command('Redo' if redo else 'Undo')
        self.checkpoint()
        src,dest=(self.project_future,self.project_past) if redo else (self.project_past,self.project_future)
        if not src:
            self.guide.configure(text='Nothing to redo' if redo else 'Nothing to undo')
            return
        self.replaying=True
        try:
            self.clear_assembly()
            self.load_state(deepcopy(src[-1]))
            dest.append(self.current_edit)
            self.current_edit=src.pop()
        except Exception:
            self.load_state(deepcopy(self.current_edit))
            raise
        finally:self.replaying=False
    def stop_play(self):
        if self.play_id is not None:self.root.after_cancel(self.play_id)
        self.play_id=None;self.play_button.configure(text='Play cycle')
    def all_pose(self,value,playing=False):
        if not playing:self.stop_play()
        for v in self.opening.values():v.set(value)
        self.pose(playing)
    def play(self):
        import time
        if self.play_id is not None:
            self.stop_play();self.pose();return
        self.play_button.configure(text='Pause')
        start=time.monotonic()
        def tick():
            self.all_pose(50-50*math.cos((time.monotonic()-start)*math.pi/2),True)
            self.play_id=self.root.after(25,tick)
        tick()
    def lift_hatch(self):
        self.hinge_modes['dropGate'].set(False)
        self.preview.set('Full build')
        self.switch_hinges('dropGate',True)
        self.opening['DoorTrunk'].set(100);self.pose()
    def switch_hinges(self,key,refit=False):
        self.stop_play()
        for k in (('DoorTrunk',) if key=='dropGate' else ('DoorRearLeft','DoorRearRight')):self.opening[k].set(0)
        settings=self.settings()
        settings['hingeHistory']=self.placement_settings.setdefault('hingeHistory',{})
        change_hinges(self.groups,self.orig,settings,self.named_parts,key,refit)
        self.socket_read()
        self.read_panel()
        self.update()
    def pose(self,fast=False):
        if not hasattr(self,'closed'):return
        moving=self.tabs.index('current')==7
        self.transforms={}
        for part,value in self.opening.items():
            amount=value.get() if moving and self.sliders[part].instate(['!disabled']) else 0
            self.readouts[part].configure(text='%d°'%round(abs(self.motion_spec[part][1])*amount/100))
            if amount:self.transforms[part]=angle(part,amount,self.motion_spec)
        if not self.transforms:self.scene=self.closed
        else:
            self.scene=self.closed.copy()
            for name,r in self.transforms.items():
                pivot=self.positions[ANCHOR[name]]
                for i in self.ranges.get(name,()):
                    col,face=self.closed[i]
                    self.scene[i]=(col,tuple(tuple(x+y for x,y in zip(rotated(sub(v,pivot),r),pivot)) for v in face))
        self.draw(fast)
    def choose_preview(self):
        view=self.preview.get()
        if view in game_preview.VIEWS and self.trace is None:
            self.end_socket_orbit()
            self.cabin_view=False
            self.socket_labels()
        if view=='Cabin cutaway' and self.trace is None:
            self._exterior_pose=(self.angle,self.pitch,self.zoom,getattr(self,'pan_x',0),getattr(self,'pan_y',0))
            self.angle,self.pitch,self.zoom,self.pan_x,self.pan_y=1.26,1,2.1,0,0
        elif getattr(self,'_exterior_pose',None):
            self.angle,self.pitch,self.zoom,self.pan_x,self.pan_y=self._exterior_pose
            self._exterior_pose=None
        self.update()
    def change_tab(self,event):
        if self.tabs.index('current')!=1:
            self.fit_tools.stop()
            self.end_socket_orbit()
        self.scroll.yview_moveto(0)
        self.stop_play()
        self.trace=None
        self.refresh()
        if self.tabs.index('current')==1:self.socket_read()
    def right_press(self,event):
        sockets=self.tabs.index('current')==1
        self.right_orbit=self.trace is not None or sockets and self.cabin_view
        if self.right_orbit:
            if sockets:self.socket_camera('orbit')
            self.pan_start(event)
            return
        self.pick(event)
        if sockets and self.marker is None and self.socket_center is not None:
            self.right_orbit=True
            self.pan_start(event)
    def right_release(self,event):
        if self.right_orbit:
            self.right_orbit=False
            self.draw()
        elif self.tabs.index('current')==1:
            if self.marker is not None:self.finish_socket()
        else:self.refresh()
        self.marker=None
    def socket_visible(self,name):
        if name in self.off_mounts:return False
        if self.socket_center is not None:return name==self.socket.get()
        return self.socket.get() not in placement.CABIN or not name.startswith('socDoor')
    def pick(self,event):
        tab=self.tabs.index('current')
        self.marker=None
        if tab==1 and self.cabin_view:return
        if tab==6 and self.trace is None and self.panel.get():
            key=ANCHOR[self.panel.get()]
            self.marker=(event.x,event.y,key,self.positions[key][:])
            return
        if tab not in (1,2):return
        points={k:v for k,v in self.positions.items() if self.socket_visible(k)} if tab==1 else {} if 'Body' in self.collisionParts else {i:b[0] for i,b in enumerate(self.collision)}
        def dist(k):
            x,y,_=self.project(points[k])
            return math.hypot(event.x-x,event.y-y)
        if not points:return
        k=min(points,key=dist)
        if dist(k)>25:return
        if tab==1:
            if k!=self.socket.get():
                self.socket.set(k);self.socket_read()
                if self.cabin_view:return
        else:self.box.current(k);self.box_read()
        self.marker=(event.x,event.y,k,points[k][:])
    def move_marker(self,event):
        if not self.marker:return
        x,y,k,v=self.marker
        s=min(self.c.winfo_width()/770,self.c.winfo_height()/540)*self.zoom
        dx,dy=view_sign(self)*(event.x-x)/s,(y-event.y)/s
        a,b=math.cos(self.angle),math.sin(self.angle);d,e=math.cos(self.pitch),math.sin(self.pitch)
        point=[round(t+u,2) for t,u in zip(v,(a*dx+b*e*dy,-b*dx+a*e*dy,d*dy))]
        if isinstance(k,str):
            self.positions[k]=point
            if k==self.socket.get():self.set(self.loc,fmt(point))
        else:self.collision[k][0]=point;self.set(self.bfields[0],fmt(point))
        self.draw(True)
    def set(self,w,v):w.delete(0,'end');w.insert(0,str(v))
    def base_read(self):
        layout=self.files.layouts[self.base.get()]
        self.set(self.span,fmt([layout['length'],layout['width']]))
        self.set(self.spacing,fmt([layout['wheelbase'],layout['track']]))
    def load_doors(self,s):
        # A count alone is the pre-selector project format. Keep its special
        # treatment of named quarter glass until the user edits a door.
        modes=door_modes(s)
        self.door_config=modes if s.get('doorModes') else {}
        active=tuple(k for k in SIDE_DOORS if modes[k]=='functional')
        if active in DOOR_PRESETS:self.doors.current(DOOR_PRESETS.index(active))
        else:self.doors.set(f'Custom · {len(active)} functional')

    def choose_door_layout(self):
        preset=self.doors.current()
        if preset<0:return
        self.door_config={}
        if preset==5:
            modes=door_modes(dict(doorCount=0,fit=self.fit),self.separated)
            modes['DoorFrontRight']='functional'
            if 'DoorFrontLeft' in self.parts:modes['DoorFrontLeft']='fixed'
            self.door_config=modes
        self.refresh_doors()

    def change_door(self):
        modes={k:DOOR_STATES[field.current()] for k,field in self.door_controls.items()}
        self.load_doors(dict(doorModes=modes))
        self.refresh_doors()

    def refresh_doors(self):
        self.stop_play()
        self.trace=None
        for k in SIDE_DOORS:self.opening[k].set(0)
        self.update()

    def panel_enabled(self,k):
        self.stop_play()
        self.opening[k].set(0)
        self.trace=None
        self.refresh()
    def change_vehicle_base(self):
        if self.trace is not None:
            self.vehicle_base.set(self.current_edit['settings'].get('vehicleBase','Hamster'))
            raise ValueError('Finish the trace before changing base.')
        try:self.apply_frame(True)
        except Exception:
            self.vehicle_base.set(self.current_edit['settings'].get('vehicleBase','Hamster'))
            raise
    def apply_frame(self,base=False):
        key=self.vehicle_base.get() if base else self.base.get()
        dims=None if base else vec(self.span.get(),2)+vec(self.spacing.get(),2)
        s=deepcopy(self.settings())
        note=placement.frame_change(self.files,s,self.parts,key,dims,base)
        if base:
            groups,sep=prepare_geometry(self,self.files,self.parts,s)
            targets=placement.suggestions(self.files,self.initial,self.orig,groups,sep,self.parts,s,ANCHOR)
            for n,v in targets.items():
                if not self.parts or n in BAY:s['sockets'][n]=v
        self.clear_assembly()
        self.placement_settings={k:s[k] for k in ('builtPanels','fitSurface','modelCollision','previousCollision','omittedSockets','cabinFrame','shovelFrame','holders','uprightHolders','componentFit') if k in s}
        self.tire_fit=s.get("tireFit")
        self.tire_stop=s.get("tireStop")
        self.frame=key;self.shell=s['shell'];self.base.set(key);self.positions=s['sockets'];self.fit=s['fit']
        self.collisionParts=s.get('collisionParts',{})
        self.detail.set('Surface')
        self.rotations=s['rotations'];self.bay_name=s['bay'];self.bay.set(self.bay_name)
        self.load_doors(s)
        for k,v in self.enabled_panels.items():v.set(k not in s.get('disabledPanels',()))
        for k,v in self.hinge_modes.items():v.set(s.get(k,False))
        for k in ('Wheelbase','Track','Height','AxleShift'):self.set(self.tune[k],s.get(k,0))
        stock=self.files.layouts['Hamster']
        self.set(self.span,fmt([stock[k]*v/100 for k,v in zip(('length','width'),self.shell)]))
        self.set(self.spacing,fmt([stock['wheelbase']+s['Wheelbase'],stock['track']+s['Track']]))
        for v in self.opening.values():v.set(0)
        self.update();self.socket_read()
        self.summary.config(text=note+(' · Previous edits available in Collision' if s.get('previousCollision') else ''))
    def apply_bay(self):
        self.bay_name=self.bay.get()
        for n,(v,r) in self.files.layouts[self.bay_name]['bay'].items():
            self.positions[n]=v[:];self.rotations[n]=r[:]
        self.socket.set('socEngine');self.socket_read();self.tabs.select(1);self.update()
    def read_panel(self):
        self.trace=None;self.draft=False;self.vertex=None
        part=self.panel.get();item=self.fit.get(part,{})
        if not part:return
        self.rear_hood.set(part=='Hood' and bool(item.get('rearHood')))
        if part=='Hood':
            self.hood_control.pack(before=self.source,anchor='w')
            self.hood_control.state(['disabled' if 'outline' in item else '!disabled'])
        else:self.hood_control.pack_forget()
        self.whole.set(item.get('whole','outline' not in item))
        self.set_depth(item.get('depth',25));self.lining.set(bool(item.get('thickness')))
        self.source.configure(values=['Current']+choices(part))
        self.source.set(item.get('source','Current'))
        for w,k in zip(self.fitfields,('size','angles','shift')):self.set(w,fmt(item.get(k,[100 if k=='size' else 0]*3)))
        self.draw()
    def apply_panel(self):
        part=self.panel.get()
        item=self.fit.setdefault(part,{})
        item.pop('hingeOnly',None)
        if self.source.get()!='Current':
            item.clear();item['source']=self.source.get()
        else:item.pop('source',None)
        for w,k in zip(self.fitfields,('size','angles','shift')):item[k]=vec(w.get(),3)
        self.trace=None;self.update()
    def mirror_door(self):
        part=self.panel.get()
        if not part.endswith(('Left','Right')):raise ValueError('Select a side door first')
        self.apply_panel()
        opposite=part.replace('Left','Right') if part.endswith('Left') else part.replace('Right','Left')
        dest=self.fit.setdefault(opposite,{})
        for k,signs in [('size',(1,1,1)),('angles',(1,-1,-1)),('shift',(1,-1,1))]:
            dest[k]=[v*n for v,n in zip(self.fit[part][k],signs)]
        self.update()
    def clear_assembly(self):
        self.previous=None;self.undo_button.configure(state='disabled')
        self.summary.configure(text='Auto Assemble uses wheel groups or matching arches. Use Frame to refit the current shell.')
    def install_fit(self,parts,s):
        self.tire_fit=s.get("tireFit")
        self.tire_stop=s.get("tireStop")
        for k,v in self.hinge_modes.items():v.set(s.get(k,False))
        self.parts=parts;self.positions=s['sockets'];self.rotations=s['rotations'];self.fit=s['fit']
        self.named.set(s['named']);self.align.set(s['align']);self.detail.set(s['autoCollision'])
        base=self.files.layouts['Hamster']
        for k in ('Wheelbase','Track','Height','AxleShift'):self.set(self.tune[k],s.get(k,0))
        self.set(self.spacing,fmt([base['wheelbase']+s['Wheelbase'],base['track']+s['Track']]))
        self.preview.current(0);self.isolate.set(False);self.trace=None
        self.select();self.socket_read();self.read_panel()
    def open_objects(self):
        from object_ui import ObjectManager
        if self.trace is not None:raise ValueError('Apply or cancel the current cut first.')
        self.apply()
        self.object_editor=ObjectManager(self,object_view(self,self.parts))

    def apply_objects(self,draft):
        previous=deepcopy((self.parts,self.settings()))
        parts,s=deepcopy(previous)
        note=manage_objects(self,self.files,parts,s,self.initial,draft)
        try:self.install_fit(parts,s)
        except Exception:
            self.install_fit(*previous);raise
        self.previous=previous;self.undo_button.configure(state='normal')
        self.summary.configure(text=note)

    def fit_arch_form(self):
        if self.trace is not None:raise ValueError('Apply or cancel the cut first.')
        self.apply()
        previous=deepcopy((self.parts,self.settings()))
        parts,s=deepcopy(previous)
        note=wheel_arch.fit_current(self.groups,self.files,parts,s,self.arch_clearance.get())
        try:self.install_fit(parts,s)
        except Exception:
            self.install_fit(*previous)
            raise
        self.previous=previous;self.undo_button.configure(state='normal')
        self.summary.configure(text=note+' · Check Side view. Undo assembly restores the previous fit.')
        self.checkpoint()

    def assemble_parts(self):
        self.apply()
        previous=deepcopy((self.parts,self.settings()))
        parts,s=deepcopy(previous)
        mode=('Preserve','Smart')[self.assembly_mode.current()]
        note=assemble(parts,s,self.orig,self.files,ANCHOR,self.initial,mode,self.detect.get(),self.arch_clearance.get())
        try:self.install_fit(parts,s)
        except Exception:
            self.install_fit(*previous);raise
        self.previous=previous;self.undo_button.configure(state='normal')
        self.summary.configure(text=note)
    def undo_assembly(self):
        if self.previous:
            self.install_fit(*self.previous);self.clear_assembly()
    def reset_panel(self):
        part=self.panel.get()
        old=self.fit.pop(part,{})
        if 'originalPivot' in old:self.positions[ANCHOR[part]]=old['originalPivot'];self.socket_read()
        self.read_panel();self.update()
    def cancel_trace(self):
        self.read_panel();self.update()
    def trace_plane(self):
        return cut_plane(self.panel.get(),{'rearHood':self.rear_hood.get()})
    def depth_mode(self):
        state='disabled' if self.whole.get() else 'normal'
        if self.whole.get():
            try:valid=0<vec(self.depth.get(),1)[0]<=500
            except ValueError:valid=False
            if not valid:self.set(self.depth,6 if self.rear_hood.get() else 25)
        self.depth.configure(state=state)
        self.follow_toggle.configure(state=state)
        if self.trace is not None:self.draw()
    def set_depth(self,value):
        self.depth.configure(state='normal')
        self.set(self.depth,value)
        self.depth_mode()
    def hood_changed(self):
        if self.trace is not None and (self.trace or self.past or any(self.surface.get(k) for k in ('loop','include','exclude'))):
            self.rear_hood.set(not self.rear_hood.get())
            self.guide.configure(text='Cancel this trace before changing the hood surface.')
            return
        self.set_depth(6 if self.rear_hood.get() else 25)
        if self.trace is not None:
            self.skin_points.clear();self.cut_view();self.draw()
    def suggest_cut(self):
        part=self.panel.get()
        if 'Body' not in self.parts:raise ValueError('Import a body first')
        if part in self.parts or part in self.named_parts or self.fit.get(part):
            raise ValueError('This panel is already separate or fitted. Use Move to inspect it.')
        proposal=suggest(self.groups['Body'],self.trace_plane())
        self.trace_start()
        self.draft=True;self.trace=proposal['outline']
        self.set_depth(proposal['depth']);self.lining.set(True);self.draw()
    def trace_start(self):
        if self.panel.get() in self.parts or self.panel.get() in self.named_parts:raise ValueError('This panel is already separate.')
        if 'Body' not in self.parts:raise ValueError('Import a body first')
        self.draft=False;self.trace=[];self.vertex=None;self.zoom=1
        item=self.fit.get(self.panel.get(),{})
        self.set(self.gap,item.get('gap',0));self.follow.set(item.get('follow',False))
        self.surface=deepcopy(item.get('surface',dict(loop=[],include=[],exclude=[])))
        self.cut_tool.current(5 if self.surface.get('smart') else 0)
        self.smart_controls()
        self.trace=deepcopy(item.get('outline',[]));self.draft='originalPivot' in item
        self.skin_points={};self.past=[];self.future=[]
        self.cut_view();self.update();self.c.focus_set()
    def find_seams(self):
        from fitting import detect_seams
        if self.trace is None:return
        try:points=detect_seams(self.groups['Body'],self.trace_plane(),self.trace)
        except ValueError as exc:
            self.guide.configure(text=str(exc));return
        self.remember();self.trace=points;self.draw()
    def trace_tools(self):
        self.follow=tk.BooleanVar()
        self.live_cut=tk.BooleanVar(value=True)
        self.highlight=None;self.highlight_key=None
        self.axes=[];self.axis_drag=None
        self.clip_outline=None
        self.surface=dict(loop=[],include=[],exclude=[])
        self.edge_path=[]
        self.cutbar=ttk.Frame(self.workspace)
        row=ttk.Frame(self.cutbar);row.pack(fill='x')
        advanced=ttk.Frame(self.cutbar);advanced.pack(fill='x')
        surface=ttk.Frame(self.cutbar);surface.pack(fill='x')
        tools=ttk.Frame(self.cutbar);tools.pack(fill='x')
        self.cut_tool=ttk.Combobox(tools,state='readonly',width=17,values=['Outline','3D surface trace','Include face','Exclude face','Restore face','Smart Surface Cut','Select interior'])
        self.cut_tool.current(0);self.cut_tool.pack(side='left')
        self.cut_tool.bind('<<ComboboxSelected>>',lambda e:self.tool_changed())
        self.smart_bar=ttk.Frame(self.cutbar)
        ttk.Label(self.smart_bar,text='Edge snap').pack(side='left')
        self.smart_snap=ttk.Combobox(self.smart_bar,state='readonly',width=7,values=['Off','4 px','8 px','16 px'])
        self.smart_snap.current(2);self.smart_snap.pack(side='left',padx=5)
        ttk.Label(self.smart_bar,text='Seams and creases').pack(side='left')
        self.preference=ttk.Combobox(self.smart_bar,state='readonly',width=10,values=['Off','Balanced','Strong'])
        self.preference.current(1);self.preference.pack(side='left',padx=5)
        self.preference.bind('<<ComboboxSelected>>',self.smart_preference)
        ttk.Button(self.smart_bar,text='Use smaller side',command=lambda:self.clear_surface(('inside',))).pack(side='left')
        for label,fields in [('Clear 3D',('loop','sources')),('Clear faces',('include','exclude'))]:
            ttk.Button(tools,text=label,command=lambda keys=fields:self.clear_surface(keys)).pack(side='left')
        self.face_count=ttk.Label(tools);self.face_count.pack(side='left',padx=4)
        ttk.Button(surface,text='Find seams',command=self.find_seams).pack(side='left')
        self.follow_toggle=ttk.Checkbutton(surface,text='Follow surface depth',variable=self.follow,command=self.draw)
        self.follow_toggle.pack(side='left')
        ttk.Label(surface,text='Gap (cm)').pack(side='left',padx=4)
        self.gap=ttk.Entry(surface,width=6);self.gap.pack(side='left')
        self.gap.bind('<FocusOut>',lambda e:self.draw())
        self.gap.bind('<Return>',lambda e:self.draw())
        self.count_label=ttk.Label(row)
        ttk.Label(advanced,text='Snap to').pack(side='left')
        self.snap_mode=ttk.Combobox(advanced,values=['Free','Vertex','Edge','Grid 1 cm'],state='readonly',width=11)
        self.snap_mode.current(0);self.snap_mode.pack(side='left',padx=5)
        ttk.Checkbutton(advanced,text='Preview cut',variable=self.live_cut,command=self.draw).pack(side='left')
        self.depth.bind('<FocusOut>',lambda e:self.draw(),add='+')
        for name in ('Round corner','Mirror opposite cut'):
            ttk.Button(advanced,text=name,command=lambda n=name:self.cut_command(n)).pack(side='left')
        for cmd in ('Undo','Redo','Copy','Paste','Delete','Clear','Flip U','Flip V','Panel view'):
            ttk.Button(row,text=cmd,width=len(cmd)+1,command=lambda k=cmd:self.cut_command(k)).pack(side='left')
        self.count_label.pack(side='left',padx=4)
        self.root.bind('<KeyPress>',self.cut_key,add='+')
        self.c.bind('<Button-2>',self.pan_start)
        self.c.bind('<B2-Motion>',self.pan_move)
        self.c.bind('<ButtonRelease-2>',lambda e:self.draw())
    def smart_controls(self):
        self.preference.current((0,.65,1).index(self.surface.get('strength',.65)))
        if self.cut_tool.current() in (5,6):self.smart_bar.pack(fill='x')
        else:self.smart_bar.pack_forget()
    def smart_preference(self,e):
        self.remember()
        self.surface['strength']=(0,.65,1)[self.preference.current()]
        self.draw()
    def tool_changed(self):
        self.smart_controls()
        self.vertex=None
        self.draw()
        self.guide.configure(text=('Drag outline corners','Click vertices around the bend. The loop closes automatically.','Click a face to move it with the panel','Click a face to leave it on the body','Click to remove a face override','Click around the panel. Gold previews the path. The loop closes automatically.','Click inside the area to move, away from the border.')[self.cut_tool.current()]+' · Right-drag to orbit')
    def clear_surface(self,keys):
        self.remember()
        for key in keys:
            if key!='inside':self.surface[key]=[]
        if 'loop' in keys or 'inside' in keys:self.surface.pop('inside',None)
        if 'loop' in keys:self.surface.pop('smart',None)
        self.draw()
    def clear_hover(self,e=None):
        if self.hover_job is not None:self.root.after_cancel(self.hover_job)
        self.hover_job=None
        self.c.delete('face-hover')
    def smart_point(self,e,face):
        point=self.hit_point
        snap=(0,4,8,16)[self.smart_snap.current()]
        if self.cut_tool.current()==6 or not snap:return point
        projected=[self.project(v)[:2] for v in face]
        cursor=(e.x,e.y)
        n=min(range(3),key=lambda k:math.dist(projected[k],cursor))
        if math.dist(projected[n],cursor)<=snap:return face[n]
        for i,(x,y) in enumerate(projected):
            u,v=projected[i-1]
            dx,dy=u-x,v-y
            t=max(0,min(1,((e.x-x)*dx+(e.y-y)*dy)/max(1e-10,dx*dx+dy*dy)))
            d=math.dist((x+t*dx,y+t*dy),cursor)
            if d<snap:
                snap=d
                point=[a+t*(b-a) for a,b in zip(face[i],face[i-1])]
        return point
    def hover_surface(self,e):
        self.clear_hover()
        if self.trace is None or not self.cut_tool.current() or e.state&0x700:return
        def show():
            self.hover_job=None
            if self.trace is None or not self.cut_tool.current():return
            face=self.trace_coords(e,face_only=True)
            if face is None:return
            points=[self.project(p)[:2] for p in face]
            color={2:'#26ffb0',3:'#ff796a'}.get(self.cut_tool.current(),'#90dfff')
            self.c.create_polygon(points,outline=color,fill='',width=2,tags='face-hover')
            if self.cut_tool.current() in (5,6):
                point=self.smart_point(e,face)
                x,y=self.project(point)[:2]
                s=self.surface
                if self.cut_tool.current()==5 and s.get('smart') and s['loop']:
                    from smart_cut import build
                    try:
                        route=build(self.groups['Body'],dict(loop=[s['loop'][-1],point],
                            sources=[s['sources'][-1],face],strength=s.get('strength',.65)),preview=True,cache=self.route_cache)
                        self.c.create_line([self.project(v)[:2] for v in route],fill='#ffcf64',width=3,tags='face-hover')
                    except ValueError:color='#ff796a'
                self.c.create_oval(x-6,y-6,x+6,y+6,outline='white',fill=color,tags='face-hover')
            elif self.cut_tool.current()==1:
                x,y=min(points,key=lambda p:math.dist(p,(e.x,e.y)))
                self.c.create_oval(x-6,y-6,x+6,y+6,outline='white',fill='#2798e3',tags='face-hover')
        self.hover_job=self.root.after(55,show)
    def pick_surface(self,e):
        from fitting import face_key,vertex_key
        face=self.trace_coords(e,face_only=True)
        if face is None:
            self.guide.configure(text='Click a visible body triangle');return
        self.vertex=None
        tool=self.cut_tool.current()
        if tool==6:
            if len(self.surface['loop'])<3:
                self.guide.configure(text='Trace a 3D loop first');return
            self.remember();self.surface['inside']=self.hit_point
        elif tool in (1,5):
            if self.surface['loop'] and bool(self.surface.get('smart'))!=(tool==5):
                self.guide.configure(text='Clear 3D before switching trace types');return
            point=self.smart_point(e,face) if tool==5 else vertex_key(min(face,key=lambda p:math.dist(self.project(p)[:2],(e.x,e.y))))
            loop=self.surface['loop']
            if len(loop)>=128 or point in map(tuple,loop):
                self.guide.configure(text='Pick up to 128 distinct vertices. The loop closes automatically.');return
            self.remember();loop.append(point)
            self.surface.pop('inside',None)
            self.surface['smart']=tool==5
            if tool==5:self.surface.setdefault('sources',[]).append(face)
        else:
            self.remember()
            key=face_key(face)
            for field in ('include','exclude'):
                self.surface[field]=[f for f in self.surface[field] if face_key(f)!=key]
            if tool!=4:self.surface['include' if tool==2 else 'exclude'].append(key)
        self.draw()
    def pan_start(self,e):
        self.last=e.x,e.y
    def pan_move(self,e):
        x,y=self.last
        self.pan_x=getattr(self,'pan_x',0)+e.x-x
        self.pan_y=getattr(self,'pan_y',0)+e.y-y
        from depth_view import queue_motion
        self.pan_start(e);queue_motion(self.c,self.draw)
    def cut_key(self,e):
        if self.trace is None or e.widget.winfo_class() in ('TEntry','Entry','TCombobox','Text'):return
        key=e.keysym.lower()
        cmd=({'c':'Copy','v':'Paste','z':'Redo' if e.state&1 else 'Undo','y':'Redo'} if e.state&4 else
             {'backspace':'Delete','delete':'Delete','home':'Panel view'}).get(key)
        if cmd:
            self.cut_command(cmd);return 'break'
        if self.vertex is None or key not in ('up','down','left','right'):return
        self.remember()
        step=1 if e.state&1 else .1
        sign=view_sign(self)*(-1 if self.trace_plane().endswith(('Right','Trunk','RearHood')) else 1)
        self.trace[self.vertex][0]+=step*sign*((key=='right')-(key=='left'))
        self.trace[self.vertex][1]+=step*((key=='up')-(key=='down'))
        self.draw();return 'break'
    def remember(self):
        self.past.append((deepcopy(self.trace),self.vertex,self.draft,deepcopy(self.surface)))
        del self.past[:-100]
        self.future.clear()
    def cut_command(self,cmd):
        if self.trace is None:return
        self.c.focus_set()
        if cmd in ('Undo','Redo'):
            src,dest=(self.past,self.future) if cmd=='Undo' else (self.future,self.past)
            if not src:return
            dest.append((self.trace,self.vertex,self.draft,self.surface))
            self.trace,self.vertex,self.draft,self.surface=src.pop();self.smart_controls()
        elif cmd=='Copy':
            if self.trace:self.clip_outline=deepcopy(self.trace)
            self.count_label.configure(text='Copied' if self.trace else 'No points')
            return
        elif cmd=='Paste':
            if not self.clip_outline:return
            self.remember();self.trace=deepcopy(self.clip_outline);self.vertex=None
        elif cmd=='Round corner':
            n=self.vertex
            if n is None or not 3<=len(self.trace)<=124:
                self.count_label.configure(text='Select a corner (3-124 points)');return
            self.remember()
            p,a,b=self.trace[n],self.trace[n-1],self.trace[(n+1)%len(self.trace)]
            count=min(len(p),len(a),len(b))
            self.trace[n:n+1]=[[x+.25*((1-t)**2*(a[k]-x)+t*t*(b[k]-x)) for k,x in enumerate(p[:count])] for t in (0,.25,.5,.75,1)]
            self.vertex=n+2
        elif cmd=='Mirror opposite cut':
            name=self.panel.get()
            opposite=name.replace('Left','Right') if name.endswith('Left') else name.replace('Right','Left')
            outline=self.fit.get(opposite,{}).get('outline')
            if not outline or opposite==name:
                self.count_label.configure(text='Cut the opposite door first');return
            self.remember();self.trace=deepcopy(outline);self.vertex=None;self.draft=True
        elif cmd=='Delete' and self.cut_tool.current() in (1,5) and self.surface['loop']:
            self.remember();self.surface['loop'].pop()
            if self.surface.get('sources'):self.surface['sources'].pop()
            self.surface.pop('inside',None)
        elif cmd=='Delete' and self.vertex is not None:
            self.remember();self.trace.pop(self.vertex)
            self.vertex=min(self.vertex,len(self.trace)-1) if self.trace else None
        elif cmd=='Clear':
            self.remember();self.trace=[];self.vertex=None;self.surface=dict(loop=[],include=[],exclude=[])
        elif cmd=='Panel view':self.cut_view()
        elif cmd in ('Flip U','Flip V') and self.trace:
            self.remember()
            i=int(cmd=='Flip V')
            total=sum(bounds(self.trace)[i])
            for p in self.trace:p[i]=total-p[i]
        self.draw()
    def cut_view(self):
        self.pan_x=self.pan_y=0;self.zoom=1
        part=self.trace_plane()
        self.angle=math.pi/2 if part in ('DoorTrunk','RearHood') else math.pi if part.endswith('Right') else 0
        self.pitch=math.pi/2 if part=='Hood' else 0
    def surface_point(self,u,v,distance=None):
        part=self.trace_plane()
        if distance is not None and self.whole.get():
            i,j,k,sign=projection(part)
            pt=[0]*3;pt[i]=u;pt[j]=v;pt[k]=sign*distance
            return pt
        if (u,v) not in self.skin_points:
            if len(self.skin_points)>4096:self.skin_points.clear()
            i,j,k,sign=projection(part)
            pt=[0]*3;pt[i]=u;pt[j]=v
            pt[k]=sign*sample(self.groups['Body'],part,[u],[v]).get((0,0),sign*self.positions[ANCHOR[self.panel.get()]][k])
            self.skin_points[u,v]=pt
        return self.skin_points[u,v]
    def draw_axes(self,tab):
        self.axes=[]
        if self.trace is not None:return
        if tab==6 and self.panel.get():anchor=self.positions[ANCHOR[self.panel.get()]]
        elif tab==1:anchor=self.positions.get(self.socket.get())
        elif tab==2 and "Body" not in self.collisionParts and 0<=self.box.current()<len(self.collision):anchor=self.collision[self.box.current()][0]
        else:return
        if anchor is None:return
        x,y,_=self.project(anchor)
        scale=min(self.c.winfo_width()/770,self.c.winfo_height()/540)*self.zoom
        for k,color in enumerate(('#ff897b','#7ae5a4','#80baff')):
            v=list(anchor);v[k]+=1
            a,b,_=self.project(v)
            u,w=a-x,b-y
            if u*u+w*w<scale*scale*.025:continue
            X,Y=x+u*68/scale,y+w*68/scale
            self.c.create_line(x,y,X,Y,width=2,fill=color)
            self.c.create_oval(X-9,Y-9,X+9,Y+9,fill=color)
            self.c.create_text(X,Y,text='XYZ'[k],fill='#102030')
            self.axes.append((X,Y,u,w,k,anchor))
        if tab in (2,6):
            self.c.create_text(24,78,text='Drag axis to move | Shift for size | Ctrl to rotate',fill='#bfe4ff',anchor='w')
    def axis_start(self,e):
        tab=self.tabs.index('current')
        for X,Y,u,w,k,anchor in self.axes:
            if math.hypot(e.x-X,e.y-Y)>11:continue
            mode='rotate' if e.state&4 else 'scale' if e.state&1 else 'move'
            values=anchor
            if mode!='move':
                if tab==1:return False
                rotate=mode=='rotate'
                if tab==2:values=self.collision[self.box.current()][2 if rotate else 1]
                else:
                    spec=self.fit.setdefault(self.panel.get(),{})
                    values=spec.setdefault('angles' if rotate else 'size',[0 if rotate else 100]*3)
                if rotate:k=(2,0,1)[k]
            self.axis_drag=(e.x,e.y,u,w,k,values,values[k],mode)
            return True
        return False
    def axis_finish(self,e):
        if self.axis_drag:
            self.axis_drag=None
            if self.tabs.index('current')==1:
                self.socket_read(False);self.finish_socket();return
            self.refresh();self.socket_read();self.read_panel()
            if self.collision:self.box_read()
        else:self.draw()
    def trace_click(self,e):
        if self.tabs.index('current')==1 and self.cabin_view:
            if not hasattr(self,'cabin_projection'):return
            x,y,z=self.cabin_projection
            if not (x<=e.x<=x+920*z and y<=e.y<=y+560*z):return
            key=self.socket.get()
            if not placement.screen(self.positions[key],self.cabin_eye):return
            self.positions[key]=placement.cabin_point(self.positions[key],self.cabin_eye,(e.x-x)/z,(e.y-y)/z)
            self.socket_read(False);self.finish_socket();return
        if self.trace is None and self.axis_start(e):return
        self.last=e.x,e.y;self.panning=e.state&1
        if self.panning or self.trace is None or self.tabs.index('current')!=6:return
        self.c.focus_set()
        if self.cut_tool.current():return self.pick_surface(e)
        self.vertex=next((i for i,p in enumerate(self.handles) if math.dist(p,self.last)<8),None)
        self.start_drag=self.vertex is not None
        if self.vertex is None and len(self.trace)<128:
            point=self.trace_coords(e)
            if point is None:return
            index=len(self.trace);best=9
            if index>=3:
                for n,(x,y) in enumerate(self.handles):
                    a,b=self.handles[(n+1)%len(self.handles)]
                    u,v=a-x,b-y
                    t=max(0,min(1,((e.x-x)*u+(e.y-y)*v)/max(1e-10,u*u+v*v)))
                    dist=math.hypot(x+t*u-e.x,y+t*v-e.y)
                    if dist<best:best=dist;index=n+1
            self.remember();self.trace.insert(index,point);self.vertex=index
        self.draw()
    def trace_move(self,e):
        if self.tabs.index('current')==1 and self.cabin_view:return
        if self.axis_drag:
            x,y,u,w,k,values,start,mode=self.axis_drag
            value=round(start+((e.x-x)*u+(e.y-y)*w)/(u*u+w*w),2)
            values[k]=max(1,value) if mode=='scale' else value
            self.guide.configure(text=f'{mode}   {values[k]}')
            self.draw(True);return
        if self.panning:return self.pan_move(e)
        if self.trace is None:return self.drag(e)
        if self.cut_tool.current():return
        if self.vertex is not None:
            point=self.trace_coords(e)
            if point is None:return
            if self.start_drag:self.remember();self.start_drag=False
            self.trace[self.vertex]=point;self.draw(True)
    def trace_coords(self,e,face_only=False):
        # Pick the visible triangle, then keep its panel coordinates.
        part=self.panel.get()
        i,j,k,sign=projection(self.trace_plane())
        best=float('inf');point=None
        for n in self.ranges.get('Body',()):
            face=self.scene[n][1]
            a,b,c=map(self.project,face)
            if not min(a[0],b[0],c[0])<=e.x<=max(a[0],b[0],c[0]):continue
            u,v=b[0]-a[0],b[1]-a[1]
            r,s=c[0]-a[0],c[1]-a[1]
            det=u*s-v*r
            if abs(det)<1e-8:continue
            x,y=e.x-a[0],e.y-a[1]
            p,q=(x*s-y*r)/det,(y*u-x*v)/det
            if min(p,q,1-p-q)<-1e-6:continue
            z=a[2]+p*(b[2]-a[2])+q*(c[2]-a[2])
            if z<best:
                best=z
                point=[sum(t[m]*weight for t,weight in zip(face,(1-p-q,p,q))) for m in range(3)]
                nearest=face
        self.hit_point=point
        if face_only:return nearest if point is not None else None
        mode=self.snap_mode.get()
        if point is not None:
            if mode in ('Vertex','Edge'):
                best=12/(min(self.c.winfo_width()/770,self.c.winfo_height()/540)*self.zoom)
                result=point
                for n,a in enumerate(nearest):
                    v=sub(nearest[(n+1)%3],a)
                    t=0 if mode=='Vertex' else max(0,min(1,sum(x*y for x,y in zip(sub(point,a),v))/max(1e-10,sum(x*x for x in v))))
                    q=[x+t*y for x,y in zip(a,v)]
                    d=math.dist(q,point)
                    if d<best:result=q;best=d
                point=result
            uv=[math.floor(point[m]+.5) if mode=='Grid 1 cm' else point[m] for m in (i,j)]
            signed=sign*point[k]
            if mode=='Grid 1 cm':signed=math.floor(signed+.5)
            return uv+[signed] if self.whole.get() else uv
        # Outside the body, intersect the plane through the hinge.
        pivot=self.positions[ANCHOR[part]]
        base=self.project(pivot)
        def axis(m):
            v=pivot[:];v[m]+=1
            return sub(self.project(v),base)[:2]
        u,v=axis(i);r,s=axis(j)
        det=u*s-v*r
        if abs(det)<1e-6:return None
        x,y=e.x-base[0],e.y-base[1]
        uv=[pivot[i]+(x*s-y*r)/det,pivot[j]+(y*u-x*v)/det]
        return [math.floor(q+.5) for q in uv] if mode=='Grid 1 cm' else uv
    def trace_done(self):
        part=self.panel.get()
        if self.trace is None or not (self.trace or self.surface['include'] or self.surface['loop']):raise ValueError('Select a panel first')
        item=dict(self.fit[part] if 'outline' in self.fit.get(part,{}) else {},outline=self.trace,depth=vec(self.depth.get(),1)[0],pivot=self.positions[ANCHOR[part]][:])
        old=deepcopy(self.fit);key=ANCHOR[part];previous=self.positions[key][:]
        item["surface"]=deepcopy(self.surface)
        if self.trace_plane()=='RearHood':item['rearHood']=True
        fit_cut(self.groups['Body'],part,item,previous,self.draft)
        item.update(gap=vec(self.gap.get(),1)[0],follow=self.follow.get(),whole=self.whole.get())
        item['thickness']=1.5 if self.lining.get() else 0
        self.positions[key]=item['pivot'][:]
        if part=='DoorTrunk' and 'outline' not in old.get(part,{}):
            item['fitHinge']=True;item.setdefault('originalPivot',previous)
        elif item.get('mountPivot'):
            item['pivot']=old[part]['pivot'];self.positions[key]=previous
        self.fit[part]=item;self.trace=None
        try:self.update()
        except Exception:
            self.positions[key]=previous;self.fit=old;self.trace=item['outline'];self.update();raise
        self.socket_read();self.read_panel()
    def reset(self):
        self.project_past.clear();self.project_future.clear();self.current_edit=None
        self.vehicle_base.set('Hamster')
        self.placement_settings={'uprightHolders':True}
        self.tire_fit=None
        self.tire_stop=None
        self.show_tires.set(False);self.tire_steer.set(0);self.tire_bump.set(0)
        self.end_socket_orbit()
        self.cabin_view=False
        self.set(self.tune['AxleShift'],0)
        self.rear_value(None)
        for key in ('SpringStrength','ShockAbsorption'):self.set(self.tune[key],100)
        for v in self.enabled_panels.values():v.set(True)
        self.clear_assembly()
        self.preview.current(0);self.isolate.set(False)
        self.engine_bay={};self.interior={};self.collisionParts={};self.parts={};self.cache={};self.orig={};self.marker=None
        for v in self.hinge_modes.values():v.set(False)
        self.fuel_cap.current(0)
        self.load_doors({});self.cabin.current(1)
        self.stop_play();self.detail.set('Surface')
        for v in self.opening.values():v.set(0)
        self.seal_cuts.set(True);self.inner_faces.set(True);self.auto_back.set(True);self.align.set(False);self.named.set(False);self.fit={};self.trace=None;self.shell=[100,100];self.frame=self.bay_name='Hamster'
        self.rotations={n:r[:] for n,(_,r) in self.files.layouts['Hamster']['bay'].items()}
        self.base.current(0);self.bay.current(0);self.base_read()
        for part in PARTS:
            n=mesh_label(self.car.get(),part);p=package(self.files,n)[1]
            self.orig[part]=body_triangles(p,n)
            if part=='Body':
                self.positions={k:list(read_vector(p,data,'RelativeLocation')) for k,_,data in sockets(p) if read_vector(p,data,'RelativeLocation') and not k.startswith('Wheel')}
                self.initial=deepcopy(self.positions);self.collision=boxes(p)
        p=package(self.files,'CAR_'+names[self.car.get()].split('_')[2])[1]
        self.positions['socFuelCap']=fuel_mount(p)
        self.initial['socFuelCap']=self.positions['socFuelCap'][:]
        self.socket.configure(values=list(self.positions));self.socket.set('socDriver');self.part.current(0)
        self.select();self.socket_read();self.box_list(0);self.read_panel()
    def select(self):
        item=self.parts.get(self.part.get(),{})
        self.axis.current(item.get('axis',0));self.mode.current(item.get('mode',0 if self.part.get()!='Body' and self.orig[self.part.get()].get(0) else 1))
        self.flip.set(item.get('flip',False));self.set(self.scale,item.get('scale','100 100 100'));self.set(self.offset,item.get('offset','0 0 0'))
        self.update()
    def load_zip(self,path):
        import archive_import as archive
        rows=archive.scan(path)
        window=tk.Toplevel(self.root);window.title('Choose ZIP assets')
        ttk.Label(window,text='MTL and maps load automatically. Shared texture overrides automatic maps.').pack(padx=18,pady=12)
        fields={}
        for key in PARTS+['skin']:
            line=ttk.Frame(window);line.pack(fill='x',padx=16,pady=3)
            ttk.Label(line,text='Texture' if key=='skin' else key,width=18).pack(side='left')
            options=[r for r in rows if r['image']==(key=='skin')]
            choices=['']+[str(r['id'])+'  '+r['name'] for r in options]
            combo=ttk.Combobox(line,values=choices,width=64,state='readonly')
            combo.pack(side='left')
            hints=[i+1 for i,r in enumerate(options) if r['hint']==key]
            combo.current(0 if key=='skin' else hints[0] if len(hints)==1 else 1 if key=='Body' and len(options)==1 and not options[0]['hint'] else 0)
            fields[key]=(combo,options)
        def accept():
            mapping={k:items[w.current()-1]['id'] for k,(w,items) in fields.items() if w.current()>0}
            if not mapping:raise ValueError('Choose a model or texture')
            paths=archive.cache(path,mapping)
            files=materials.source.collect([path])
            parsed={path:model(path) for key,path in paths.items() if key!='skin'}
            old=deepcopy(self.parts),deepcopy(self.fit),self.skin,self.image,self.texture_on.get()
            profile=deepcopy((self.collisionParts,self.placement_settings,self.collision,self.detail.get()))
            try:
                if 'Body' in paths:self.preview.current(0);self.isolate.set(False)
                for model_path in parsed:self.invalidate_model(model_path)
                self.cache.update(parsed)
                for key,name in paths.items():
                    if key=='skin':
                        self.set_image(name);self.texture_on.set(True)
                    else:
                        self.fit.pop(key,None)
                        self.parts[key]=dict(path=name,sourceTransforms=True,materials=dict(files=files),axis=4 if name.endswith('.glb') else 0,mode=1,scale='100 100 100',offset='0 0 0',flip=False)
                        self.parts[key]['axis']=materials.initial_axis(self,self.parts[key],key)
                self.begin_profile(set(paths)-{'skin'})
                self.select();self.read_panel()
            except Exception:
                self.parts,self.fit,self.skin,self.image,enabled=old
                self.collisionParts,self.placement_settings,self.collision,detail=profile
                self.detail.set(detail);self.box_list(0)
                self.texture_on.set(enabled);self.select();self.read_panel();raise
            self.clear_assembly();window.destroy()
        ttk.Button(window,text='Import selected files',command=lambda:self.guard(accept)).pack(pady=12)
    def invalidate_model(self,path):
        self.cache.pop('_material_plan',None)
        for kind in ('groups','assembly','objects','materials'):self.cache.pop((path,kind),None)

    def load(self):
        path=fd.askopenfilename(filetypes=[('Mesh or archive','*.obj *.glb *.fbx *.blend *.zip')])
        if path:
            if path.lower().endswith('.zip'):return self.load_zip(path)
            if path.lower().endswith('.blend'):
                from blend_import import convert
                path=convert(path)
            parsed=model(path);self.invalidate_model(path)
            self.cache[path]=parsed;self.clear_assembly()
            if self.part.get()=='Body':self.mode.current(1);self.preview.current(0);self.isolate.set(False)
            self.fit.pop(self.part.get(),None);self.parts[self.part.get()]={'path':path,'sourceTransforms':True,'materials':materials.source.local(path),'axis':4 if path.lower().endswith('.glb') else self.axis.current()};self.read_panel()
            self.axis.current(materials.initial_axis(self,self.parts[self.part.get()],self.part.get()))
            self.begin_profile({self.part.get()})
            self.apply()
    def apply(self):
        part=self.part.get()
        if part in self.parts:self.parts[part].update(axis=self.axis.current(),mode=self.mode.current(),flip=self.flip.get(),scale=self.scale.get(),offset=self.offset.get())
        self.update()
    def restore(self):
        self.clear_assembly()
        part=self.part.get()
        self.parts.pop(part,None);self.fit.pop(part,None)
        if part=='Body':
            self.placement_settings.pop('builtPanels',None)
            self.placement_settings.pop('modelCollision',None)
            self.fit={k:v for k,v in self.fit.items() if 'outline' not in v}
        self.read_panel();self.select()
    def save(self):
        path=fd.asksaveasfilename(initialfile=self.part.get()+'.obj',defaultextension='.obj')
        if path:
            g=self.orig[self.part.get()]
            template(g if self.mode.current()==0 and g.get(0) else {0:sum(g.values(),[])},path)
    def material_manager(self):
        from material_ui import Editor
        if self.part.get() not in self.parts or self.part.get()=='Windshield':
            raise ValueError('Select an imported mesh. The windshield keeps its game damage material.')
        self.apply()
        return Editor(self)
    def image_load(self):
        path=fd.askopenfilename(filetypes=[('Texture','*.png *.jpg *.jpeg')])
        if path:self.set_image(path);self.texture_on.set(True);self.update()
    def set_image(self,path):
        self.cache.pop('_material_plan',None)
        self.image=None
        if path:
            from PIL import Image
            self.image=materials.source.read_image(Path(path).read_bytes())
            self._prepared=None
        self.skin=path
    def include_points(self,names,enabled):
        off=placement.omitted_sockets(self.placement_settings)
        if enabled:off.difference_update(names)
        else:off.update(names)
        omitted=[n for n in placement.OPTIONAL if n in off]
        if omitted:self.placement_settings['omittedSockets']=omitted
        else:self.placement_settings.pop('omittedSockets',None)
        # Keep hidden coordinates intact. Changing accessory visibility only
        # changes markers, so there is no need to rebuild the vehicle scene.
        self.sync_socket_options(self.settings())
        self.draw();self.checkpoint()
    def sync_socket_options(self,settings):
        off=placement.omitted_sockets(settings)
        self.off_mounts={ANCHOR[k] for k in inactive_doors(settings)} | off
        if shovel.HINGE in self.off_mounts:self.off_mounts.add(shovel.NAME)
        self.shovel_toggle.configure(state='disabled' if shovel.HINGE in self.off_mounts else 'normal')
        self.socket_steps=placement.steps(settings,ANCHOR)
        for n,var in self.optional_points.items():var.set(n not in self.off_mounts)
        if 'holders' in settings:
            self.off_mounts.update(placement.HOLDERS)
            self.holder_button.pack_forget()
            for check in self.holder_checks:check.grid_remove()
        else:
            if not self.holder_button.winfo_manager():self.holder_button.pack(fill='x',pady=5)
            for check in self.holder_checks:check.grid()
        restore=all(n in off for n in placement.HOLDERS)
        self.holder_button.configure(text='Restore all holders' if restore else 'Omit all holders')
        options=[row[0] for row in self.socket_steps]
        old=self.socket.get()
        index=self.socket.current()
        self.socket.configure(values=options)
        if old not in options:self.socket.current(max(0,min(index,len(options)-1)))
        self.socket_read(old!=self.socket.get(),redraw=False)
    def socket_step(self,delta):
        self.socket_apply()
        self.socket.current((self.socket.current()+delta)%len(self.socket['values']))
        self.socket_read()
    def end_socket_orbit(self):
        if self.socket_center is None:return
        self.angle,self.pitch,self.zoom,self.pan_x,self.pan_y=self.socket_previous
        self.socket_center=None
    def focus_socket(self):
        k=self.socket.get()
        if self.socket_center is None:
            self.socket_previous=(self.angle,self.pitch,self.zoom,getattr(self,'pan_x',0),getattr(self,'pan_y',0))
            if k in placement.CABIN:self.angle,self.pitch=-.3,.18
            self.zoom=2.6
        # Keep the pivot fixed while the marker moves. Recenter only on request or a new point.
        self.socket_center=tuple(self.positions[k])
        self.pan_x=self.pan_y=0
    def socket_camera(self,mode):
        self.fit_tools.stop()
        if mode=='orbit':self.focus_socket()
        else:self.end_socket_orbit()
        self.cabin_view=mode=='seat'
        self.socket_labels()
        self.draw()
    def socket_labels(self):
        mode='orbit' if self.socket_center is not None else 'seat' if self.cabin_view else 'exterior'
        for name,control in self.socket_views.items():
            control.configure(style='Chosen.TButton' if mode==name else 'TButton')
        self.socket_views['orbit'].configure(text='Recenter on point' if mode=='orbit' else 'Orbit point')
    def auto_place(self,all_points):
        s=self.settings()
        focus='cabin' if all_points=='cabin' else 'all' if all_points else self.socket.get()
        targets=placement.suggestions(self.files,self.initial,self.orig,self.groups,self.separated,self.parts,s,ANCHOR,focus)
        self.positions.update(targets);self.socket_cached=None
        if focus in ('all',shovel.NAME) and shovel.NAME not in self.off_mounts:
            shovel.sync(self.files,self.groups,s,reset=True)
            self.placement_settings['shovelFrame']=s['shovelFrame']
            targets[shovel.NAME]=self.positions[shovel.NAME]
        self.update();self.socket_read()
        self.status.config(text='Estimated %d point(s). Check the fit or use Undo edit.'%len(targets))
    def socket_read(self,automatic=True,redraw=True):
        if self.socket.get() not in self.positions:self.socket.set(next(iter(self.positions)))
        k=self.socket.get();self.set(self.loc,fmt(self.positions[k]))
        if k!=self.socket_focus:self.fit_tools.stop()
        self.fit_tools.labels()
        self.omit_point.configure(state='normal' if k in placement.OPTIONAL else 'disabled')
        if hasattr(self,'socket_steps'):
            options=[row[0] for row in self.socket_steps]
            if k in options:
                i=options.index(k);_,title,tip,inside=self.socket_steps[i]
                if inside:tip+=' Doors hidden. XYZ includes cabin fit.'
                self.socket_tip.config(text=f'{i+1} / {len(options)}   {title}\n{tip}')
                if self.socket_center is not None:
                    if k!=self.socket_focus:
                        self.focus_socket()
                        if self.zoom>6:self.zoom=2.6
                elif automatic:self.cabin_view=inside
                self.socket_focus=k
                self.socket_labels()
        self.rot.configure(state='normal');self.set(self.rot,fmt(self.rotations.get(k,[])))
        if k not in BAY and k!=shovel.NAME:self.rot.configure(state='disabled')
        if redraw:self.draw()
    def socket_apply(self):
        k=self.socket.get()
        moved=self.loc.get()!=fmt(self.positions[k])
        turned=(k in BAY or k==shovel.NAME) and self.rot.get()!=fmt(self.rotations[k])
        if not (moved or turned):return
        if moved:self.positions[k]=vec(self.loc.get(),3)
        if turned:self.rotations[k]=vec(self.rot.get(),3)
        self.finish_socket()
    def finish_socket(self):
        k=self.socket.get()
        if self.preview.get() in game_preview.VIEWS or k in set(ANCHOR.values())|{'socFuelCap'} or k in placement.CABIN or k in BAY and self.engine_bay:
            self.update()
        else:
            self.fit_tools.refresh(self.settings(),None)
            self.checkpoint();self.draw()
    def socket_reset(self):
        k=self.socket.get()
        if k in BAY:self.rotations[k]=self.files.layouts['Hamster']['bay'][k][1][:]
        if k==shovel.NAME:return self.auto_place(False)
        if k=='socBedbox':
            box=mesh_box(self.groups['Bedbox'])
            self.positions[k]=[v+x for v,x in zip(self.positions[k],hinge('Bedbox',box))]
        else:self.positions[k]=cabin_fit.translate(self.initial[k],self.placement_settings.get('cabinFrame',{}).get(k,cabin_fit.ZERO))
        self.socket_read();self.update()
    def box_list(self,i):
        self.box.configure(values=['Body box  %02d'%(j+1) for j in range(len(self.collision))])
        if self.collision:self.box.current(i);self.box_read()
        else:
            self.box.set('')
            for w in self.bfields:self.set(w,'')
            self.draw()
    def box_read(self):
        for w,v in zip(self.bfields,self.collision[self.box.current()]):self.set(w,fmt(v))
        self.draw()
    def box_apply(self):
        if not self.collision:raise ValueError('Add a manual box first.')
        item=[vec(w.get(),3) for w in self.bfields]
        if min(item[1])<=0:raise ValueError('Use positive dimensions')
        self.collision[self.box.current()]=item;self.draw();self.checkpoint()
    def box_new(self):self.collision.append([[0,0,90],[50,50,30],[0,0,0]]);self.box_list(len(self.collision)-1);self.checkpoint()
    def box_delete(self):
        if self.collision:self.collision.pop(self.box.current());self.box_list(0);self.checkpoint()
    def begin_profile(self,changed,importing=True):
        if not changed:return
        settings=dict(self.placement_settings,collisionParts=self.collisionParts,collision=self.collision)
        vc.new_profile(settings,changed)
        self.detail.set(settings['autoCollision'])
        self.collisionParts=settings['collisionParts']
        if 'previousCollision' in settings:self.placement_settings['previousCollision']=settings['previousCollision']
        if 'Body' in changed:
            self.placement_settings['modelCollision']=True
            if importing:
                self.fit={k:v for k,v in self.fit.items() if k in self.parts and k!='Body' and 'outline' not in v}
                self.placement_settings.pop('hingeHistory',None)
                self.placement_settings.pop('builtPanels',None)
            self.collision=settings['collision']
            self.box_list(0)
        self.files.__dict__.pop('_surface_cache',None)
        self._prepared=None
        self.generated={};self.custom_preview={}
    def rebuild_profile(self):
        if not self.parts:raise ValueError('Import a mesh first.')
        self.begin_profile(set(self.parts),False)
        self.update()
        self.status.configure(text='Surface collision rebuilt from imported geometry · Undo restores prior shapes')
    def collision_status(self):
        saved=self.collisionParts.get(self.cpart.get())
        self.oldcollision.config(state='normal' if self.cpart.get() in self.placement_settings.get('previousCollision',{}) else 'disabled')
        self.cstatus.config(text=('Reset '+str(len(saved['shapes']))+' custom shapes') if saved else 'Surface from model' if self.detail.get()=='Surface' and self.cpart.get() in self.parts else 'No custom override',state='normal' if saved else 'disabled')
        if 'Body' in self.collisionParts:self.manual.pack_forget()
        else:self.manual.pack(fill='x')

    def reset_collision(self):
        self.collisionParts.pop(self.cpart.get(),None)
        self.update()

    def launch_collision(self):
        if self.trace is not None:raise ValueError('Finish the cut first.')
        tab=self.tabs.index('current')
        if tab!=2:self.cpart.set(self.panel.get() if tab==6 else self.part.get())
        self.tabs.select(2)
        self.edit_collision()

    def edit_collision(self,previous=False):
        try:
            from cw.integrated import VehicleEditor
            import numpy
        except ImportError as err:
            raise ValueError('Install Collision Workshop dependencies with python -m pip install Pillow numpy scipy') from err
        if self.trace is not None:raise ValueError('Finish the cut first.')
        self.update()
        part=self.cpart.get()
        doc=vc.open_document(self.files,self.car.get(),self.uid.get(),self.groups,materials.export_settings(self,self.settings()),part)
        def commit(data):
            self.collisionParts[part]=data
            self.update()
        panel=tk.Frame(self.root,bg='#192932')
        def restore(event):
            if event.widget is not panel:return
            self.workspace.pack(fill='both',expand=True)
            self.project_actions.pack(side='right')
            self.c.focus_set()
            self.refresh()
        panel.bind('<Destroy>',restore)
        self.workspace.pack_forget()
        self.project_actions.pack_forget()
        panel.pack(fill='both',expand=True)
        try:return VehicleEditor(panel,doc,part,(self.placement_settings['previousCollision'] if previous else self.collisionParts).get(part),commit)
        except Exception:
            panel.destroy()
            raise

    def settings(self):
        s={k:vec(w.get(),1)[0] for k,w in self.tune.items()}
        if not 1<=s['Mass']<=500:raise ValueError('Use 1 to 500 percent for mass')
        if any(not 1<=s[k]<=400 for k in list(s)[4:] if k!='Mass'):raise ValueError('Use 1 to 400 percent')
        if any(abs(s[k])>150 for k in list(s)[:4]):raise ValueError('Wheel adjustments limited to 150 cm')
        if not self.link_damping.get():
            s['rearDamping']=vec(self.rear_damping.get(),1)[0]
            if not 1<=s['rearDamping']<=400:raise ValueError('Use 1 to 400 percent for rear damping')
        s.update({k:v.get() for k,v in self.hinge_modes.items()})
        if self.door_config:
            s['doorModes']=self.door_config.copy()
            s['doorCount']=sum(m=='functional' for m in self.door_config.values())
        else:s['doorCount']=self.doors.current()
        book={k:field.get().strip() for k,field in self.book_fields.items()}
        distance=book['distance_cm'] or '950'
        book['distance_cm']=int(distance) if distance.isascii() and distance.isdigit() and len(distance)<=4 else distance
        book['discoverable']=self.book_discovery.get()
        return dict(s,**self.placement_settings,vehicleBook=book,tireFit=self.tire_fit,tireStop=self.tire_stop,disabledPanels=[k for k,v in self.enabled_panels.items() if not v.get()],vehicleBase=self.vehicle_base.get(),fuelCap=FUEL_CAPS[self.fuel_cap.current()],sealCuts=self.seal_cuts.get(),innerFaces=self.inner_faces.get(),autoBacking=self.auto_back.get(),engineBay=self.engine_bay,interior=self.interior,cabin=CABIN_MODES[self.cabin.current()],collisionParts=self.collisionParts,autoCollision=self.detail.get(),align=self.align.get(),named=self.named.get(),fit=self.fit,rotations=self.rotations,shell=self.shell,frame=self.frame,bay=self.bay_name,drive=self.drive.get(),sockets=self.positions,collision=self.collision,skin=self.skin if self.texture_on.get() else '',key=self.key.get(),active=self.profile.current()==1,bookOnly=self.profile.current()==2)
    def geometry(self,part,item,separated=None,clean=False):
        path=item['path']
        if path not in self.cache:self.cache[path]=model(path)
        rows=self.cache[path];orig=self.orig[part];mode=item['mode'];g=defaultdict(list)
        for k,tris in orig.items():
            if not clean and (mode==2 or (mode==0 and k!=0)):g[k].extend(tris)
        assembled=item.get('assembled')
        auto=separated is not None and part=='Body' and (assembled or str(path).lower().endswith('.obj'))
        if part=='Body' and item.get('objects') and separated is not None:
            rows=catalog(self,item).routed(item['objects'])
            auto=assembled=True
        elif assembled:
            if (path,'assembly') not in self.cache:self.cache[path,'assembly']=model(path,'assembly')
            rows=self.cache[path,'assembly']
            if not auto:rows=[(mat,face,uv) for (_,mat),face,uv in rows]
        elif auto:
            if (path,'groups') not in self.cache:self.cache[path,'groups']=list(objread(Path(path),True))
            rows=self.cache[path,'groups']
        if item.get('sourceTransforms') and not assembled and str(path).lower().endswith('.fbx'):
            rows=[(mat,tri,uv) for _,mat,tri,uv in materials.sources(self,item).faces]
        box=bounds(p for k,f in flatten(orig) if k==0 or mode!=0 or not orig.get(0) for p in f)
        seq=[(str(i),points) for i,(_,points,_) in enumerate(rows)]
        flip=bool(item['flip']) != (item['axis']==8)
        geo=fit(seq,box,item['axis'],vec(item['scale'],3)+vec(item['offset'],3),flip,flat=part!='Body')
        if part=='Windshield':
            # The stock crack mask uses height for U and reversed width for V.
            # Project after fitting so both faces agree, even on UV-less OBJs.
            _,(left,right),(bottom,top)=bounds(v[0] for tris in geo.values() for tri in tris for v in tri)
            (u0,u1),(v0,v1)=bounds(v[2] for tri in orig[0] for v in tri)
            def glass_uv(p):
                return (u0+(u1-u0)*(p[2]-bottom)/max(top-bottom,1e-9),
                        v0+(v1-v0)*(right-p[1])/max(right-left,1e-9))
        plan=getattr(self,'material_plan',None)
        assignments=plan.rows.get(part) if plan else None
        for i,tri in geo.items():
            mat,_,uv=rows[int(i)];slot=slots.get(mat,0);face=tri[0]
            dest=g
            if auto:
                target,mat=mat
                if assembled:target=panel_side(target,rows[int(i)][1],item['axis'],item.get('sideCenter',0))
                if target=='Exclude':continue
                if target=='Wheel':
                    separated.setdefault('Wheel',[]).extend(v[0] for v in face);continue
                if target!='Body':dest=separated.setdefault(target,defaultdict(list))
                slot=slots.get(mat,0)
            if part=='Windshield':
                slot=0
                face=tuple((p,n,glass_uv(p)) for p,n,_ in face)
            elif assignments:
                choice,uv=assignments[int(i)]
                slot=99 if isinstance(choice,str) else choice
                panel=target if auto else part
                if panel!='Body' and (slot in (3,4,5,6) or slot==1 and panel=='Hood'):slot=0
                if uv:
                    order=(0,1,2) if flip else (0,2,1)
                    face=tuple((v[0],v[1],tuple(uv[j])) for j,v in zip(order,face))
            elif uv:
                if mat in NATIVE:
                    slot=NATIVE[mat]
                elif self.texture_on.get() and self.image and mat not in ('glass','headlight','brake','indicator','reverse','chrome'):
                    slot=99
                order=(0,1,2) if flip else (0,2,1)
                face=tuple((v[0],v[1],tuple(uv[j])) for j,v in zip(order,face))
            if auto and target=='Windshield':slot=0
            dest[slot].append(face)
        if not any(g.values()):raise ValueError('No body left after separating named groups')
        return g
    def check_clearance(self):
        self.stop_play()
        self.preview.set('Full build')
        self.update()
        self.contacts={}
        settings=self.settings()
        patched=panel_builder.clearance_meshes(self.groups,self.orig,settings)
        hits=clearance(patched,self.orig,self.positions,ANCHOR,rotated,inactive_doors(settings),self.contacts,swings(settings,self.groups))
        self.contact.config(text=clearance_note(hits))
        if hits:
            self.contact_index=-1
            self.jump.pack(fill='x')
            self.next_contact()
        else:self.draw()
    def next_contact(self):
        self.stop_play()
        choices=[(k,a) for k,rows in self.contacts.items() for a in sorted(set(v for v,p in rows))]
        self.contact_index=(self.contact_index+1)%len(choices)
        k,a=choices[self.contact_index]
        for name,var in self.opening.items():var.set(100*a/abs(self.motion_spec[k][1]) if name==k else 0)
        self.jump.config(text=f'{fit_checks.TITLES[k]} {a:g}°  ·  Next ({self.contact_index+1}/{len(choices)})')
        self.pose()
    def update(self):
        managed=self.parts.get('Body',{}).get('objects')
        self.split_control.configure(state='disabled' if managed else 'normal',text='Split by Object Manager' if managed else 'Split named parts / omit wheels')
        settings=self.settings()
        if self.trace is not None:
            settings['fit']={k:v for k,v in self.fit.items() if k!=self.panel.get()}
        self.groups,separated=prepare_geometry(self,self.files,self.parts,settings)
        self.separated=separated
        for k,mode in door_modes(settings,separated).items():
            self.door_controls[k].current(DOOR_STATES.index(mode))
        if getattr(self,'checked_groups',None) is not self.groups:
            self.checked_groups=self.groups
            self.contacts={}
            self.jump.pack_forget()
            self.contact.config(text='')
        notes=fit_checks.messages(self.fit_report,self.interior)
        self.fit_notes.config(text='\n'.join(notes+(self.material_plan.notes[:3] if self.material_plan else [])))
        if self.fit_report.get('cargo') and not self.interior.get('trunk'):
            self.trunk_fix.pack(after=self.fit_notes,fill='x')
        else:self.trunk_fix.pack_forget()
        if self.trace is None:self.route_cache.clear()
        disabled=inactive_doors(settings)
        info=cabin_layout(self.groups,settings)
        camera=cabin_fit.sync(self.files,self.groups,info,settings)
        self.placement_settings['cabinFrame']=settings['cabinFrame']
        shovel.sync(self.files,self.groups,settings)
        if 'shovelFrame' in settings:self.placement_settings['shovelFrame']=settings['shovelFrame']
        self.sync_socket_options(settings)
        self.fit_tools.refresh(settings,info)
        for widget,options in ((self.part,PARTS),(self.cpart,PARTS),(self.panel,PARTS[1:-1])):
            values=[k for k in options if k not in disabled and k not in self.off_mounts]
            widget.configure(values=values)
            if not values:
                widget.set('');continue
            if widget.get() not in values:
                widget.current(0)
                if widget is self.part:
                    self.select();return
                if widget is self.panel:self.read_panel()
        self.lift_button.state(['disabled' if 'DoorTrunk' in disabled else '!disabled'])
        self.motion_spec=swings(settings,dict(Bedbox=True))
        for name,slider in self.sliders.items():
            slider.state(['disabled' if name in disabled or name=='Bedbox' and name not in self.groups else '!disabled'])
        text='Driver camera XYZ (cm) · '+fmt(camera)
        if info['trim']:text+=' · visors off'
        self.cabin_note.configure(text=text)
        self.named_parts=set(separated or {})-set(disabled)
        import workspace
        self.handling.sync()
        workspace.sync(self,disabled)
        if self.tabs.index('current')!=1 or not getattr(self,'generated',None):
            self.generated=preview_boxes(self.groups,settings,self.files)
            self.custom_preview=vc.overlay({k:v for k,v in self.collisionParts.items() if k not in disabled})
            for key in self.collisionParts:self.generated.pop(key,None)
        self.collision_status()
        tab=self.tabs.index('current')
        view=self.preview.get()
        if view in game_preview.VIEWS and self.trace is None:
            if getattr(self,'_editor_inversion',None) is None:
                self._editor_inversion=self.view_inverted.get()
                self.view_inverted.set(True)
        elif getattr(self,'_editor_inversion',None) is not None:
            self.view_inverted.set(self._editor_inversion)
            self._editor_inversion=None
        isolate=self.isolate.get() and tab==0 and view in ('Auto','Full build')
        view_key=(view,tab==5,self.trace is not None,self.part.get() if isolate else None,scene_inputs(settings,view,self.preview_engine.get()))
        prev=getattr(self,'_view',None)
        if prev and prev[0] is self.groups and prev[1] is self.image and prev[2]==view_key:
            self.guide.config(text=prev[3])
        else:
            self._view=None
            self._wheel_view=None
            self.ranges={};self.scene=[];self.colors={}
            visible,frame=preview_parts(self,self.files,self.parts,self.groups,settings,separated,
                                        'Full build' if isolate else view,tab==5,self.trace is not None,self.preview_engine.get())
            self.guide.config(text=self.frame+' chassis reference   /   Full build shows exported parts' if frame else view+' · Stock equipment for fit checks' if view in game_preview.VIEWS else 'Vehicle preview')
            self.reference_count=len(frame)
            self.scene.extend(('#489e9c',face) for face in frame)
            for part,mesh in visible.items():
                if isolate and part!=self.part.get():continue
                first=len(self.scene)
                offset=self.positions[ANCHOR[part]] if part in ANCHOR else [0]*3
                from depth_view import Textured
                for slot,tris in mesh.items():
                    tex=materials.image(self) if slot==99 else materials.native_map(self.files,slot) if self.material_plan else None
                    for tri in tris:
                        color=slot
                        if tex is not None:color=Textured(tex,tuple(t[2] for t in tri))
                        elif slot in (96,97,98):color=native_color(self.files,slot,tri)
                        self.scene.append((color,tuple(tuple(x+y for x,y in zip(t[0],offset)) for t in tri)))
                self.ranges[part]=range(first,len(self.scene))
            self.closed=self.scene
            self.open_cabin=None
            self._view=(self.groups,self.image,deepcopy(view_key),self.guide.cget('text'))
        count=sum(map(len,self.generated.values()))+sum(map(len,self.custom_preview.values()))
        if 'Body' not in self.collisionParts:count+=len(self.collision)
        self.status.config(text='%s   /   %d triangles    ·    %d custom parts   /   %d preview shapes'%(self.uid.get(),len(self.closed),len(self.parts),count))
        if notes:self.status.config(text='Move  /  '+'   ·   '.join(notes))
        self.sync_tires(tab,settings)
        self.pose();self.checkpoint()
    def frame_socket_item(self):
        if not self.current_item:return
        self.focus_socket()
        self.cabin_view=False
        self.zoom=self.current_item['zoom']
        self.socket_labels()
        self.draw()
    def draw_socket_item(self,project):
        c=self.c
        c.delete('socketItem')
        name=self.socket.get()
        enabled=self.show_item.get() and name in self.positions and name not in self.off_mounts
        if enabled and name=='socEngine':
            if not self.preview_engine.winfo_manager():
                self.preview_engine.pack(after=self.item_note,fill='x',pady=3)
        else:self.preview_engine.pack_forget()
        settings=dict(rotations=self.rotations,fuelCap=FUEL_CAPS[self.fuel_cap.current()],
                      uprightHolders=self.placement_settings.get('uprightHolders',False))
        item=socket_preview.model(self.files,self.groups,self.orig,ANCHOR,settings,name,self.preview_engine.get()) if enabled else None
        self.current_item=item
        self.frame_item.state(['!disabled' if item else 'disabled'])
        if not item:
            self.item_note.configure(text='No item geometry available. Use the marker.' if enabled else '')
            return
        self.item_note.configure(text=item['label'])
        pivot=self.positions[name]
        screen=[project(tuple(a+b for a,b in zip(p,pivot))) for p in item['points']]
        sides=[]
        for i,j,k in item['faces']:
            a,b,d=screen[i],screen[j],screen[k]
            if not (a and b and d):
                sides.append(None)
                continue
            sides.append((b[0]-a[0])*(d[1]-a[1])>(d[0]-a[0])*(b[1]-a[1]))
            c.create_polygon(a[:2],b[:2],d[:2],fill='#51ffe0',stipple='gray12',tags='socketItem')
        for i,j,*pair in item['edges']:
            if pair and sides[pair[0]]==sides[pair[1]]:continue
            a,b=screen[i],screen[j]
            if a and b:
                c.create_line(a[:2],b[:2],fill='#93ffed' if pair else '#4bdec9',
                              width=2 if pair else 1,tags='socketItem')
    def draw_socket_cabin(self):
        c=self.c;w=c.winfo_width();h=c.winfo_height()
        if min(w,h)<5:return
        self.axes=[]
        z=min(w/920,h/560);x=(w-920*z)/2;y=(h-560*z)/2
        self.cabin_projection=(x,y,z)
        s=self.settings()
        body=self.groups.get('Body',self.orig['Body'])
        driver_view=self.socket.get()=='socDriver'
        token=(id(body),w,h,self.interior,s['cabin'],driver_view,tuple(self.positions['socDriver']),tuple(self.positions['socSteeringWheel']))
        if getattr(self,'socket_cached',None)!=token or not c.find_withtag('cabin'):
            data=placement.cabin_scene(self.files,body,cabin_layout(self.groups,s),s,driver_view)
            self.cabin_eye=data['eye']
            c.delete('all')
            for _,color,coords in data['rows']:
                c.create_polygon([v*z+(x if i%2==0 else y) for i,v in enumerate(coords)],fill=color,tags='cabin')
            self.socket_cached=deepcopy(token)
        c.delete('pin')
        def project(p):
            pt=placement.screen(p,self.cabin_eye)
            return (x+z*pt[0],y+z*pt[1]) if pt else None
        self.draw_socket_item(project)
        k=self.socket.get()
        pt=placement.screen(self.positions[k],self.cabin_eye)
        inside=pt and 0<=pt[0]<=920 and 0<=pt[1]<=560
        if inside:
            u=x+pt[0]*z;v=y+pt[1]*z
            c.create_oval(u-7,v-7,u+7,v+7,fill='#ffb552',outline='white',tags='pin')
            c.create_text(u,v-17,text=k,fill='white',tags='pin')
        c.create_text(15,18,text='Click to place at current depth · Right-drag to orbit' if inside else 'Outside cabin view · Use Orbit point or enter XYZ',anchor='w',fill='#ffd085',tags='pin')
    def draw(self,fast=False):
        if self.tabs.index('current')==1 and getattr(self,'cabin_view',False) and hasattr(self,'groups'):
            return self.draw_socket_cabin()
        if self.trace is None:self.cutbar.pack_forget()
        elif not self.cutbar.winfo_manager():self.cutbar.pack(before=next(w for w in self.workspace.pack_slaves() if w in (self.library,self.inspector,self.footer)),fill='x')
        if not self.scene:
            self.c.delete('all');return
        key=None
        if self.trace is not None and self.live_cut.get() and (len(self.trace)>=3 or self.surface['include'] or len(self.surface['loop'])>=3):
            key=(id(self.scene),self.trace_plane(),self.draft,self.whole.get(),self.depth.get(),self.gap.get(),self.follow.get(),tuple(map(tuple,self.trace)),repr(self.surface))
        if key!=self.highlight_key:
            self.highlight=None;self.highlight_key=None;self.edge_path=[]
            if key and not fast:
                self.highlight_key=key
                try:
                    part=self.panel.get()
                    self.highlight=preview_cut(self.groups['Body'],self.trace_plane(),self.trace,self.positions[ANCHOR[part]],None if self.whole.get() else vec(self.depth.get(),1)[0],self.draft,vec(self.gap.get(),1)[0],self.follow.get(),self.surface,self.edge_path)
                    self.guide.configure(text='Teal shows the cut surface')
                except ValueError as error:self.guide.configure(text=str(error))
            else:self.guide.configure(text='Vehicle preview')
        original=self.scene
        try:
            if self.highlight:self.scene=self.highlight
            elif self.tire_pose and 'PreviewFL' in self.ranges:
                cache=getattr(self,'_wheel_view',None)
                if not cache or cache[0] is not original or cache[1] is not self.tire_pose:
                    posed=game_preview.wheel_pose(original,self.ranges,self.tire_pose,self.tire_spec['rest'])
                    self._wheel_view=(original,self.tire_pose,posed)
                self.scene=self._wheel_view[2]
            elif self.tabs.index('current')==1 and self.socket.get() in placement.CABIN:
                # Reuse the filtered render layer until the closed scene changes.
                # The original ranges still belong to collision, articulation and export.
                if self.open_cabin is None:
                    self.open_cabin=original[:self.reference_count]
                    for part,indices in self.ranges.items():
                        if part not in PARTS[1:5]:self.open_cabin.extend(original[indices.start:indices.stop])
                self.scene=self.open_cabin
            super().draw(fast)
        finally:self.scene=original
        c=self.c;proj=self.project;tab=self.tabs.index('current')
        if tab==6 and self.panel.get():
            if self.trace is None:
                x,y,_=proj(self.positions[ANCHOR[self.panel.get()]])
                c.create_oval(x-6,y-6,x+6,y+6,fill='#ffb552')
            else:
                loop=self.surface['loop']
                self.face_count.configure(text=f"{len(loop)} in 3D · +{len(self.surface['include'])} / −{len(self.surface['exclude'])} faces")
                for field,color in [('include','#26ffb0'),('exclude','#ff796a')]:
                    for f in self.surface[field]:
                        c.create_polygon([proj(p)[:2] for p in f],outline=color,fill='',width=2)
                if self.surface.get('inside') is not None:
                    x,y=proj(self.surface['inside'])[:2]
                    c.create_oval(x-6,y-6,x+6,y+6,fill='#ffcf64')
                route=self.edge_path or loop
                if len(route)>1:c.create_line([proj(p)[:2] for p in route+route[:1]],fill='#66ccff',width=2)
                for point in loop:
                    x,y=proj(point)[:2]
                    c.create_oval(x-5,y-5,x+5,y+5,fill='#66ccff')
                self.handles=[proj(self.surface_point(*point))[:2] for point in self.trace]
                self.count_label.configure(text=f'{len(self.trace)} / 128')
                pts=[n for p in self.handles for n in p]
                if len(pts)>2:c.create_line(*(pts+pts[:2]),fill='gold',width=2)
                for n,(x,y) in enumerate(self.handles):
                    r=6 if n==self.vertex else 4
                    c.create_oval(x-r,y-r,x+r,y+r,fill='#70ffe9' if n==self.vertex else 'gold')
        if tab==7:
            for name,rows in self.contacts.items():
                current=self.opening[name].get()*abs(self.motion_spec[name][1])/100
                for degrees,point in rows:
                    x,y=proj(point)[:2]
                    hot=abs(current-degrees)<=2
                    r=8 if hot else 4
                    c.create_oval(x-r,y-r,x+r,y+r,outline='#fff' if hot else '#ffbf59',
                                  fill='#fc414d' if hot else '',width=2)
        if tab in (1,2):c.create_text(24,55,text='Right-drag a marker to move it in the view plane',anchor='w',fill='#8fcece')
        if tab==1:
            if self.fit_tools.mode:self.fit_tools.draw()
            else:self.draw_socket_item(proj)
            for name,v in self.positions.items():
                if not self.socket_visible(name):continue
                x,y,_=proj(v);chosen=name==self.socket.get();t='#ffbb54' if chosen else '#69c6bd'
                c.create_oval(x-4,y-4,x+4,y+4,fill=t)
                if chosen:c.create_text(x,y-16,text=name,fill=t)
        if tab==2 or (tab==7 and self.overlay.get()):
            for name,items in self.generated.items():
                pivot=self.positions[ANCHOR[name]] if name!='Body' else (0,0,0)
                r=self.transforms.get(name)
                for center,dim,rotation in items:
                    points=[]
                    for sign in product((-1,1),repeat=3):
                        delta=vc.rotate([a*b/2 for a,b in zip(sign,dim)],vc.quaternion(rotation))
                        v=[x+y for x,y in zip(center,delta)]
                        if r:v=rotated(v,r)
                        points.append(proj(tuple(x+y for x,y in zip(v,pivot)))[:2])
                    for i in range(8):
                        for bit in (1,2,4):
                            if not i&bit:c.create_line(*points[i],*points[i+bit],fill='#50d8cd')
            for name,items in self.custom_preview.items():
                pivot=self.positions[ANCHOR[name]] if name!='Body' else (0,0,0)
                r=self.transforms.get(name)
                for color,pts in items:
                    poly=vc.outline([tuple(proj(tuple(x+y for x,y in zip(rotated(q,r) if r else q,pivot)))[:2]) for q in pts])
                    if len(poly)>=3:c.create_polygon(poly,fill='',outline=color,width=2)
            for j,(v,dim,r) in enumerate([] if 'Body' in self.collisionParts else self.collision):
                active=j==self.box.current()
                x,y,_=proj(v)
                c.create_oval(x-4,y-4,x+4,y+4,fill='#ffbe51' if active else '#6cacaf')
                if not active and not self.allboxes.get():continue
                pts=[proj(tuple(a+b for a,b in zip(v,rotated([a*b/2 for a,b in zip(dim,sign)],r))))[:2] for sign in product((-1,1),repeat=3)]
                for i in range(8):
                    for m in [1,2,4]:
                        if not i&m:c.create_line(*pts[i],*pts[i+m],fill='#ffac3b' if active else '#56aba2',width=3 if active else 1)
        if tab in (3,5):self.draw_tires(tab)
        self.draw_axes(tab)
    def edit_engine_bay(self):
        if self.trace is not None:raise ValueError('Apply or cancel the cut first.')
        self.apply()
        from bay_ui import BayEditor
        self.bay_editor=BayEditor(self)

    def edit_panels(self):
        if self.trace is not None:raise ValueError('Apply or cancel the cut first.')
        self.stop_play()
        self.apply()
        from panel_ui import PanelWindow
        from panel_editor import Editor
        self.panel_window=PanelWindow(self,Editor(self.files,self.groups,self.orig,self.settings(),ANCHOR,
                                                 bool(materials.image(self) and self.texture_on.get())))

    def edit_interior(self,mode):
        if self.trace is not None:raise ValueError('Apply or cancel the cut first.')
        self.apply()
        from cabin_ui import CabinEditor
        self.cabin_editor=CabinEditor(self,mode)
    def save_project(self):
        self.apply();path=fd.asksaveasfilename(defaultextension='.utsvehicle')
        if path:Path(path).write_text(json.dumps(dict(car=self.car.get(),uid=self.uid.get(),parts=self.parts,settings=self.settings()),indent=2))
    def open_project(self):
        path=fd.askopenfilename(filetypes=[('Project','*.utsvehicle')])
        if not path:return
        obj=json.loads(Path(path).read_text());s=obj['settings']
        if obj['car'] not in names:
            if obj['car'] not in ('Outback','Huntress'):raise ValueError('Unknown vehicle base')
            messagebox.showinfo('Project upgrade','Imported meshes and tuning kept. Review the fit. Socket and box edits reset for the stock Hamster.')
            obj['car']='Hamster'
            self.car.set('Hamster');self.reset()
            s.update(sockets=self.positions,collision=self.collision)
        self.car.set(obj['car']);self.reset()
        self.replaying=True
        try:self.load_state(obj)
        finally:self.replaying=False
        self.current_edit=None;self.checkpoint()
    def load_state(self,obj):
        s=obj['settings']
        inspection.validate_points(s)
        self.fit_tools.stop()
        self.tire_fit=s.get("tireFit")
        self.tire_stop=s.get("tireStop")
        if self.tire_fit and self.tire_stop is None and self.files.tires:
            self.tire_stop=tire_fit.specification(self.files,s)['limit']
        self.rear_value(s.get('rearDamping'))
        self.set(self.uid,obj['uid']);self.parts=obj['parts']
        book=s.get('vehicleBook',{})
        for key,field in self.book_fields.items():
            self.set(field,book.get(key,950 if key=='distance_cm' else ''))
        self.book_discovery.set(book.get('discoverable',True))
        self.vehicle_base.set(s.get('vehicleBase','Hamster'))
        self.placement_settings={k:deepcopy(s[k]) for k in ('builtPanels','fitSurface','modelCollision','previousCollision','hingeHistory','omittedSockets','cabinFrame','shovelFrame','holders','uprightHolders','componentFit') if k in s}
        for k,v in self.enabled_panels.items():v.set(k not in s.get('disabledPanels',()))
        self.auto_back.set(s.get('autoBacking',True))
        self.seal_cuts.set(s.get('sealCuts',True))
        self.inner_faces.set(s.get('innerFaces',True))
        self.engine_bay=deepcopy(s.get('engineBay',{}))
        self.interior=deepcopy(s.get('interior',{}))
        self.collisionParts=deepcopy(s.get('collisionParts',{}))
        for k,v in self.hinge_modes.items():v.set(s.get(k,False))
        self.fuel_cap.current(FUEL_CAPS.index(s.get('fuelCap','Hamster')))
        self.load_doors(s)
        self.cabin.current(CABIN_MODES.index(s.get('cabin','stock')))
        self.detail.set(s.get('autoCollision','Stock'))
        self.rotations.pop(shovel.NAME,None)
        self.align.set(s.get('align',False));self.named.set(s.get('named',False));self.fit=s.get('fit',{});self.shell=s.get('shell',[100,100]);self.rotations.update(s.get('rotations',{}))
        self.frame=s.get('frame','Hamster');self.bay_name=s.get('bay','Hamster')
        self.base.set(self.frame);self.bay.set(self.bay_name)
        stock=self.files.layouts['Hamster']
        self.set(self.span,fmt([stock[k]*self.shell[i]/100 for i,k in enumerate(('length','width'))]))
        self.set(self.spacing,fmt([stock['wheelbase']+s.get('Wheelbase',0),stock['track']+s.get('Track',0)]))
        self.positions=s['sockets'];self.positions.setdefault('socFuelCap',self.initial['socFuelCap'][:]);self.collision=s['collision'];self.drive.set(s['drive']);self.key.set(s['key']);self.profile.current(2 if s.get('bookOnly') else int(s['active']));self.export_target()
        for k,w in self.tune.items():self.set(w,s.get(k,0 if k in ('Wheelbase','Track','Height','AxleShift') else 100))
        self.texture_on.set(obj.get('enabled',True));self.set_image(obj.get('texture',s['skin']))
        index=max(0,min(self.box.current(),len(self.collision)-1))
        self.select();self.socket_read();self.box_list(index);self.read_panel()
    def export_target(self):
        target=self.profile.current()
        self.key.configure(state='disabled' if target==2 else 'readonly')
        self.target_hint.configure(text=(
            'For a stock game. On foot, press Ctrl + the key below.',
            'Merge installed patches. Rebuild when the mod list changes. On foot, press Ctrl + the key below.',
            'Portable PAK. Requires UTTAF 2.17.1 with Vehicle Book 0.4.0. Press N on foot. No shortcut or shared Blueprint overrides.'
        )[target])
    def export(self):
        if self.trace is not None:raise ValueError('Apply or cancel the cut before exporting.')
        self.apply();uid=self.uid.get();settings=self.settings()
        paks=self.paks
        if not (paks/STOCK).exists():
            p=fd.askopenfilename(title='Select '+STOCK,filetypes=[('Stock PAK',STOCK)])
            if not p:return
            paks=Path(p).parent
        if not re.fullmatch('VW[A-Z0-9]{6,16}',uid):raise ValueError('Use VW followed by 6 to 16 uppercase letters or digits')
        if not self.fit_tools.review(exporting=True):return
        path=fd.askdirectory(title='Choose export folder outside the game Paks directory')
        if not path:return
        folder=Path(path).resolve()
        if folder.is_relative_to(paks.resolve()):raise ValueError('Export outside Paks, then install with the game closed.')
        priority=1
        if settings['active']:
            priority=90
            for item in paks.rglob('*_P.pak'):
                if workshop_archive(item,uid):continue
                m=re.search(r'_(\d+)_P.pak$',item.name)
                if m:priority=max(priority,int(m[1])+1)
        dest=folder/('UnderTheSand_Workshop_'+uid+'_'+str(priority)+'_P.pak')
        if dest.exists() and not messagebox.askyesno('Replace export?',dest.name):return
        used=export(self.files,self.car.get(),uid,self.groups,materials.export_settings(self,settings),dest,paks)
        action=('Requires UTTAF 2.17.1 with Vehicle Book 0.4.0. Restart and press N on foot.'
                if settings['bookOnly'] else 'Ctrl + '+self.key.get()+' on foot\nMerged mods: '+str(len(used)))
        messagebox.showinfo('PAK checked',dest.name+'\n'+action+'\nVehicle Book registration included.\nRuntime test required.')
if __name__=='__main__':
    root=tk.Tk();root.withdraw()
    path=PAKS/STOCK
    if not path.is_file():path=fd.askopenfilename(title='Select '+STOCK,filetypes=[('Stock PAK',STOCK)])
    if path:
        try:app=Studio(root,stock_assets(Path(path)),Path(path).parent)
        except Exception as exc:messagebox.showerror('Startup',str(exc) or type(exc).__name__);raise
        root.deiconify();root.mainloop()
