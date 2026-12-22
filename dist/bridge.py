import sys,types
tk=types.ModuleType('tkinter')
tk.ttk=tk.filedialog=tk.messagebox=None
sys.modules['tkinter']=tk
from studio import *
import inspection, driver_pose
from types import SimpleNamespace
from js import stockRead,stockLength
class Stock:
 def __enter__(self):self.pos=0;return self
 def __exit__(self,*a):pass
 def seek(self,n,w=0):self.pos=(0,self.pos,stockLength())[w]+n
 def read(self,n):
  if n<0 or self.pos<0 or self.pos+n>stockLength():raise ValueError('Bad stock PAK offset')
  v=bytes(stockRead(self.pos,n).to_py());self.pos+=n;return v
oldopen=Path.open
def patched(self,*a,**kw):
 if self.name==STOCK:return Stock()
 return oldopen(self,*a,**kw)
Path.open=patched
palette=['#dc8844','#547984','#78878a','#ffefce','#e9913a','#e7ddd4','#d64e32','#495960','#afbabf']
files=None
session=None
scene_id=0
cut_body=None
cabin_source=None
bay_source=None
bay_cache={}
route_cache={}
tire_source=None
def preview_json(args):
 global tire_source,holder_manager,builder
 if 'builder' in args:
  from panel_editor import Editor
  op=args['builder']
  if op['op']=='close':
   builder=None
   return '{}'
  if op['op']=='open':
   _,_,settings,groups=cabin_source
   builder=Editor(files,groups,session.orig,settings,ANCHOR,bool(materials.image(session)))
  return json.dumps(builder.action(op))
 if 'holderEdit' in args:
  import holders
  op=args['holderEdit']
  if op['op']=='open':
   _,_,_,groups=cabin_source
   holder_manager=holders.Manager(files,groups,session.orig,op.pop('settings'),ANCHOR)
  return json.dumps(holder_manager.action(op))
 if 'tirePose' in args:
  if tire_source is None:tire_source=tire_fit.preview_source(files,*session.tire_inputs)
  return json.dumps(tire_fit.preview(tire_source,*args['tirePose']))
 if 'socketItem' in args:
  if cabin_source is None:return 'null'
  _,_,s,groups=cabin_source
  name=args['socketItem']
  if name not in s['sockets']:return 'null'
  settings=dict(rotations=args.get('rotations',{}),fuelCap=s.get('fuelCap','Hamster'),uprightHolders=s.get('uprightHolders'))
  return json.dumps(socket_preview.model(files,groups,session.orig,ANCHOR,settings,name,args.get('engine','VRUM')))
 if 'seatView' in args:
  if cabin_source is None:raise ValueError('Wait for the body to load.')
  body,layout,settings=cabin_source[:3]
  if 'points' in args:settings=dict(settings,sockets={**settings['sockets'],**args['points']})
  return json.dumps(placement.cabin_scene(files,body,layout,settings,driver_view=args.get('driverView',False)))
 if 'engineBay' in args:
  if bay_source is None:raise ValueError('Load the body first.')
  return json.dumps(engine_bay.editor(files,*bay_source[:2],vehicle=bay_source[2],cache=bay_cache,**args['engineBay']))
 if 'interior' in args:
  if cabin_source is None:raise ValueError('Load the body first.')
  return json.dumps(interior.editor(cabin_source[0],files,cabin_source[1],vehicle=cabin_source[2],groups=cabin_source[3],**args['interior']))
 if cut_body is None:raise ValueError('Wait for the body to load.')
 if 'route' in args:
  from smart_cut import build
  return json.dumps(build(cut_body,args['route'],preview=True,cache=route_cache))
 if args.pop('seams',False):
  from fitting import detect_seams
  return json.dumps(detect_seams(cut_body,args['part'],args['outline']))
 path=[]
 return json.dumps(dict(scene=preview_cut(cut_body,path=path,**args),path=path))
def run(state,build=False):
 global files,cut_body,cabin_source,bay_source,session,scene_id,tire_source
 car=state['car']
 if files is None:files=stock_assets(Path('paks')/STOCK)
 if session is None:
  orig={};positions={};coll=[]
  for part in PARTS:
   name=mesh_label(car,part);p=package(files,name)[1]
   orig[part]=body_triangles(p,name)
   if part=='Body':
    positions={k:list(read_vector(p,d,'RelativeLocation')) for k,_,d in sockets(p) if read_vector(p,d,'RelativeLocation') and not k.startswith('Wheel')}
    coll=boxes(p)
  positions['socFuelCap']=fuel_mount(package(files,'CAR_Hamster')[1])
  session=SimpleNamespace(cache={},orig=orig,positions=positions,coll=coll,texture_on=SimpleNamespace(get=lambda:True))
 obj=session
 orig,positions,coll=obj.orig,obj.positions,obj.coll
 revisions=state.get('revisions')
 if revisions is None or revisions!=getattr(obj,'revisions',None):
  obj.cache.clear()
  obj._prepared=None
  obj.revisions=revisions
 obj.image=state.get('skin',False)
 s=state['settings']
 disabled=inactive_doors(s)
 if not s.get('sockets'):s['sockets']=deepcopy(positions)
 s['sockets'].setdefault('socFuelCap',positions['socFuelCap'][:])
 inspection.validate_points(s)
 if s.get('collision') is None:s['collision']=deepcopy(coll)
 s['skin']='skin.png' if state.get('skin', False) else ''
 axes={}
 for part,item in state['parts'].items():
  if part not in PARTS or item['ext'] not in ('obj','glb','fbx'):raise ValueError('Invalid part')
  item['path']=part+'.'+item['ext']
  if item.pop('initialAxis',False):
   axes[part]=item['axis']=materials.initial_axis(obj,item,part)
 result=None
 if state.get('materialPart'):
  key=state['materialPart']
  if 'materialDraft' in state:state['parts'][key]['materials']=state['materialDraft']
  return json.dumps(dict(materialView=materials.manager(obj,state['parts'][key],key)))
 action=state.get('objectAction')
 if action=='open':return json.dumps(dict(manager=object_view(obj,state['parts'])))
 if action:
  note=manage_objects(obj,files,state['parts'],s,positions,action)
  result=dict(parts=state['parts'],settings=s,note=note)
 elif state.get('assemble'):
  note=assemble(state['parts'],s,orig,files,ANCHOR,positions,state['assemble'],state.get('detect',True),state.get('archClearance',True))
  result=dict(parts=state['parts'],settings=s,note=note)
 change=state.get('frameChange')
 if change:
  note=placement.frame_change(files,s,state['parts'],**change)
  disabled=inactive_doors(s)
  result=dict(parts=state['parts'],settings=s,note=note)
 editing=state.get('tracing')
 if editing and build:raise ValueError('Apply or cancel the cut before exporting.')
 preview_settings=s
 if editing:
  preview_settings=dict(s,fit={k:v for k,v in s.get('fit',{}).items() if k!=editing})
 groups,separated=prepare_geometry(obj,files,state["parts"],preview_settings)
 if state.get('fitArches'):
  if editing:raise ValueError('Finish the cut before fitting the arches.')
  note=wheel_arch.fit_current(groups,files,state['parts'],s,state.get('archClearance',True))
  groups,separated=prepare_geometry(obj,files,state['parts'],s)
  result=dict(parts=state['parts'],settings=s,note=note)
 if change and change.get('base') or state.get('placeSocket'):
  cabin_fit.sync(files,groups,cabin_layout(groups,s),s)
  key=state.get('placeSocket','all')
  targets=placement.suggestions(files,positions,orig,groups,separated,state['parts'],s,ANCHOR,key)
  if change and state['parts']:targets={k:v for k,v in targets.items() if k in BAY}
  s['sockets'].update(targets)
  groups,separated=prepare_geometry(obj,files,state['parts'],s)
 if state.get('hingeMode'):
  mode=state['hingeMode']
  if mode not in ('dropGate','rearHinges') or editing:raise ValueError('Finish the cut before changing hinges.')
  refit=mode=='dropGate' and bool(state.get('liftHatch'))
  s[mode]=False if refit else not s.get(mode,False)
  change_hinges(groups,orig,s,separated,mode,refit)
  groups,separated=prepare_geometry(obj,files,state['parts'],s)
  result=dict(parts=state['parts'],settings=s,note='Hinge layout updated')
 motion=swings(s,groups)
 if state.get('collisionEdit'):
  part=state['collisionEdit']
  doc=vc.open_document(files,car,state['uid'],groups,materials.export_settings(obj,s),part)
  return json.dumps(dict(cw=vc.edit_data(doc,s.get('previousCollision' if state.get('reviewPrevious') else 'collisionParts',{}).get(part))))
 op=state.pop('panelAction',None)
 proposal=None
 if getattr(obj,'checked',None) is not groups:
  obj.checked=groups
  obj.contacts={}
  obj.note=''
 if state.get('checkClearance'):
  obj.contacts={}
  patched=panel_builder.clearance_meshes(groups,orig,s)
  obj.note=clearance_note(clearance(patched,orig,s['sockets'],ANCHOR,rotated,disabled,obj.contacts,motion))
 interior_settings=s.get('interior',{})
 notes=fit_checks.messages(obj.fit_report,interior_settings)
 cargo=obj.fit_report.get('cargo') and not interior_settings.get('trunk')
 if op:
  part=op['part']
  if part not in PARTS[1:-1] or 'Body' not in state['parts']:raise ValueError('Import a body first')
  if part in state['parts'] or part in (separated or {}):raise ValueError('Panel already separate. Inspect it in Move.')
  body=groups['Body']
  if op['action']=='suggest':
   if s.get('fit',{}).get(part):
    raise ValueError('Panel already separate or fitted. Inspect it in Move.')
   proposal=suggest(body,cut_plane(part,op))
   if part=='Hood' and op.get('rearHood'):proposal['rearHood']=True
  else:
   spec=op['spec']
   fit_cut(body,part,spec,s['sockets'][ANCHOR[part]],op.get('auto'))
   old=s.get('fit',{}).get(part,{})
   if part=='DoorTrunk' and 'outline' not in old:
    spec['fitHinge']=True
    spec.setdefault('originalPivot',s['sockets'][ANCHOR[part]][:])
   if spec.get('mountPivot'):spec['pivot']=old['pivot']
   else:s['sockets'][ANCHOR[part]]=spec['pivot'][:]
   s.setdefault('fit',{})[part]=spec
   state['tracing']=False
   data=json.loads(run(state))
   data['approved']=spec
   return json.dumps(data)
 reset_shovel=(state.get('placeSocket') in ('all',shovel.NAME) and 'DoorTrunk' not in disabled
                and shovel.NAME not in placement.omitted_sockets(s))
 shovel.sync(files,groups,s,reset_shovel)
 if build or state.get('inspectFit'):
  if editing:raise ValueError('Apply or cancel the cut before inspecting the vehicle.')
  cabin_fit.sync(files,groups,cabin_layout(groups,s),s)
  report=inspection.inspect(files,groups,orig,s,ANCHOR,rotated,obj,state.get('previewEngine'))
  if not build and state.get('planClearance'):
   import clearance_fit
   report['repairs']=clearance_fit.plans(files,groups,orig,s,ANCHOR,rotated,state['parts'],separated,
                                        report['issues'],state.get('previewEngine'))
  if not build or (report['issues'] and report['issues']!=state.get('reviewedFit')):
   return json.dumps(dict(inspection=report))
  export(files,car,state['uid'],groups,materials.export_settings(obj,s),Path('output.pak'),Path('paks'))
  return '{}'
 tire_source=None
 obj.tire_inputs=(groups,orig,s)
 bay_cache.clear()
 bay_source=(*engine_bay.source(groups,orig,s),s)
 layout=cabin_layout(groups,s)
 camera=cabin_fit.sync(files,groups,layout,s)
 cabin_source=(groups.get("Body",orig["Body"]),layout,s,groups)
 cut_body=groups.get('Body') if editing or proposal else None
 if cut_body is None:route_cache.clear()
 view_key=(state.get('preview'),state.get('frameTab'),bool(editing or proposal),scene_inputs(s,state.get('preview'),state.get('previewEngine','VRUM')))
 if getattr(obj,'rendered',None) is groups and obj.view_key==view_key and state.get('displayedScene')==scene_id:
  scene=None
 else:
  visible,frame=preview_parts(obj,files,state['parts'],groups,s,separated,state.get('preview','Auto'),state.get('frameTab'),state.get('tracing') or proposal,state.get('previewEngine','VRUM'))
  scene=[['#489e9c',face,'Chassis'] for face in frame]
  obj.preview_map=obj.material_plan.image if obj.material_plan else materials.source.read_image(Path('skin.png').read_bytes()) if obj.image else None
  obj.preview_maps={}
  for part,mesh in visible.items():
   off=s['sockets'][ANCHOR[part]] if part in ANCHOR else [0]*3
   for k,tris in mesh.items():
    tex=obj.preview_map if k==99 else materials.native_map(files,k) if obj.material_plan else None
    if tex is not None:obj.preview_maps[k]=tex
    for tri in tris:
     if tex is not None:col='#bbbbbb'
     elif k in (96,97,98):col=native_color(files,k,tri)
     else:col=k if isinstance(k,str) else palette[k]
     scene.append([col,[[round(x+y,3) for x,y in zip(t[0],off)] for t in tri],part]+([[t[2] for t in tri],k] if tex is not None else []))
  obj.rendered=groups
  obj.view_key=view_key
  obj.reference=len(frame)
  scene_id+=1
 auto={};custom={}
 if not state.get('socketTab'):
  auto=preview_boxes(groups,s,files)
  custom=vc.overlay({k:v for k,v in s.get('collisionParts',{}).items() if k not in disabled})
  for key in custom:auto.pop(key,None)
 return json.dumps(dict(fitWarnings=inspection.quick(files,groups,orig,s,ANCHOR,obj,layout),
  zones=inspection.zones(files,groups,s),rig=driver_pose.frames() if state.get('requestRig') else None,
  tires=tire_fit.specification(files,s) if files.tires else None,steps=placement.steps(s,ANCHOR,include_omitted=True),
  optionalSockets={k:placement.GUIDE[k][0] for k in placement.OPTIONAL if k in s['sockets']},
  shovelFrame=s.get('shovelFrame'),shovelRotation=s.get('rotations',{}).get(shovel.NAME),
  axes=axes,materialNotes=obj.material_plan.notes if obj.material_plan else [],custom=custom,contact=obj.note,contacts=obj.contacts,notes=notes,cargo=cargo,proposal=proposal,assembly=result,scene=scene,sceneId=scene_id,reference=obj.reference,fitted=list(groups),splitDoors=[k for k in SIDE_DOORS if k in (separated or {})],automatic=auto,cabinInfo=dict(layout,camera=camera),cabinFrame=s['cabinFrame'],motion={k:v for k,v in motion.items() if k not in disabled},layouts=files.layouts,choices={p:choices(p) for p in PARTS[1:-1]},sockets=s['sockets'],collision=s['collision']))
