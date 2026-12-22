const parts=['Body','DoorFrontLeft','DoorFrontRight','DoorRearLeft','DoorRearRight','Hood','DoorTrunk','Windshield'],labels=['Body','Front left door','Front right door','Rear left door','Rear right door','Hood','Hatch','Windshield'],tabs=['Parts','Sockets','Collision','Tune','Frame','Fit','Move'],dialog=$('dialog'),controls=$('#controls'),id=()=> 'VW'+crypto.randomUUID().replaceAll('-','').slice(0,10).toUpperCase()
let fitted=[]
const preview=$('#preview')
const assembledView=()=>['Game preview','Cabin cutaway'].includes(preview.value)
let exteriorPose=null
preview.onchange=()=>{
 if(!assets.stock)return
 if(assembledView()&&!trace){
  endSocketOrbit();seatActive=false
  if(wire)$('#wire').click()
 }
 if(preview.value==='Cabin cutaway'&&!trace){
  exteriorPose=[yaw,pitch,zoom,panX,panY]
  yaw=1.26;pitch=1;zoom=2.1;panX=panY=0
 }else if(exteriorPose){
  [yaw,pitch,zoom,panX,panY]=exteriorPose;exteriorPose=null
 }
 run()
}
let state={uid:id(),car:'Hamster',parts:{},settings:{doorCount:4,uprightHolders:true,cabin:'minimal',autoCollision:'Surface',key:'F7',drive:'Default',active:false}},assets={mods:[]},tab=0,part=0,selected=0,worker,busy=false,pending=false
function status(t){$('#status').textContent=t}
function file(accept,cb,multiple=false){let f=$('#file');f.value='';f.accept=accept;f.multiple=multiple;f.onchange=()=>{if(f.files.length)cb(multiple?[...f.files]:f.files[0])};f.click()}
function button(parent,t,fn,cls=''){let b=document.createElement('button');b.textContent=t;b.onclick=fn;b.className=cls;parent.append(b);return b}
function label(t,parent=controls){let l=document.createElement('label');l.textContent=t;parent.append(l);return l}
function select(t,options,i,cb,parent=controls){let el=document.createElement('select');for(let o of options)el.add(new Option(o));el.selectedIndex=i;el.onchange=()=>cb(el.selectedIndex,el.value);el.setAttribute('aria-label',t);label(t,parent).append(el)}
function numbers(t,v,cb){
 const row=document.createElement('div'),triple=v.length===3
 if(triple)row.className='row'
 const axes=/pitch/i.test(t)?['Pitch','Yaw','Roll']:['X','Y','Z']
 v.forEach((n,i)=>{
  const input=document.createElement('input')
  input.type='number';input.step='any';input.value=+Number(n).toFixed(3)
  input.setAttribute('aria-label',triple?t+' '+axes[i]:t)
  input.onchange=()=>{
   if(Number.isFinite(input.valueAsNumber)){v[i]=input.valueAsNumber;cb(v)}
   else input.value=v[i]
  }
  if(triple){
   const field=document.createElement('label')
   field.className='axisField';field.title=axes[i];field.textContent=axes[i]
   field.append(input);row.append(field)
  }else row.append(input)
 })
 if(triple){
  const group=document.createElement('fieldset'),legend=document.createElement('legend')
  legend.textContent=t
  group.append(legend,row);controls.append(group)
 }else label(t).append(row)
}
function download(name,data){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data]));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)}
function modal(html){$('#modal').innerHTML=html;if(!dialog.open)dialog.showModal();return $('#modal')}
// Keep immutable File references separate from lightweight project snapshots.
const undoStack=[],redoStack=[],mediaKeys=[...parts,'skin']
let present=null
function checkpoint(){
 if(trace)return
 // Visiting Fit or Sockets may initialize empty maps. That is not an edit.
 const data=JSON.stringify(state,(k,v)=>['fit','rotations'].includes(k)&&v&&!Object.keys(v).length?undefined:v),media=mediaKeys.map(k=>assets[k])
 if(present?.data===data&&media.every((f,i)=>f===present.media[i]))return
 if(present){
  undoStack.push(present)
  if(undoStack.length>50)undoStack.shift()
  redoStack.length=0
 }
 present={data,media}
}
function resetHistory(){
 present=null;undoStack.length=redoStack.length=0
}
function historyStep(redo){
 if(trace)return cutCommand(redo?'Redo':'Undo')
 if(busy)return status('Wait for the preview to finish.')
 checkpoint()
 const [src,dest]=redo?[redoStack,undoStack]:[undoStack,redoStack]
 if(!src.length)return status(redo?'Nothing to redo.':'Nothing to undo.')
 dest.push(present);present=src.pop()
 state=JSON.parse(present.data)
 mediaKeys.forEach((k,i)=>{if(present.media[i])assets[k]=present.media[i];else delete assets[k]})
 forgetFit();pauseMotion();travel={};contactNote=''
 render();if(assets.stock)run()
}
$('#undoProject').onclick=()=>historyStep(false)
$('#redoProject').onclick=()=>historyStep(true)
document.addEventListener('change',()=>{if(!busy&&(!assets.stock||state.settings.sockets))checkpoint()})
window.addEventListener('keydown',e=>{
 if(document.body.classList.contains('editing'))return
 if(trace||dialog.open||!(e.ctrlKey||e.metaKey)||e.target.closest('input,textarea,[contenteditable]'))return
 const k=e.key.toLowerCase()
 if(k==='y'||k==='z'){e.preventDefault();historyStep(k==='y'||e.shiftKey)}
})
function setStock(f){
 clearSeat();resetItemPreview();socketSteps=[];socketOptions={};socketFocus=null;layouts=null;tireSpec=null;liveTires=false
 resetHistory()
 pauseMotion();travel={};automatic={};motionSpec={};contacts={};fitNotes=[];cargoAlert=false;contactNote=''
 if(worker)worker.terminate()
 worker=null;busy=false;pending=false;$('#build').disabled=false;assets.stock=f
}
let beforeFit=null,fitNote='',fitMode='Preserve',detect=true
function forgetFit(){beforeFit=null;fitNote=''}
function assemblyUI(){
 if(!state.parts.Body||!assets.stock)return
 select('Auto Assemble',['Preserve positions','Smart fit'],fitMode==='Smart'?1:0,i=>{fitMode=i?'Smart':'Preserve';render()})
 label('Uses named wheels first, then matching wheel arches. Refit an existing build in Frame.')
 label(fitMode==='Smart'?'Estimate loose parts and engine mounts.':'Keep shared coordinates and proportions.')
 button(controls,detect?'Orientation · automatic':'Orientation · use Body setting',()=>{detect=!detect;render()})
 button(controls,'Auto Assemble',()=>{
  if(busy)return status('Wait for the current preview to finish.')
  trace=null;preview.selectedIndex=0;run(false,fitMode)
 },'gold')
 if(beforeFit)button(controls,'Undo assembly',()=>{
  if(busy)return status('Wait for the current preview to finish.')
  Object.assign(state,beforeFit);forgetFit();render();run()
 })
 if(fitNote)label(fitNote)
}
function freshCollision(changed,importing=true){
 if(!changed.length)return
 const s=state.settings,body=changed.includes('Body')
 s.autoCollision='Surface'
 for(const [k,saved] of Object.entries(s.collisionParts||{})){
  if(body||changed.includes(k)){
   ;(s.previousCollision??={})[k]=saved
   delete s.collisionParts[k]
  }
 }
 if(body){
  s.modelCollision=true
  s.collision=[]
  delete s.boxes
  if(importing){
   for(const [k,spec] of Object.entries(s.fit||{})){
    if(k==='Body'||!state.parts[k]||spec.outline)delete s.fit[k]
   }
   delete s.hingeHistory
   delete s.builtPanels
  }
 }
 automatic={};customCollision={};collisionIndex=body?0:parts.indexOf(changed[0]);selected=0
}
let collisionIndex=0
let queuedCollision=false,collisionUI
async function loadCollisionUI(){
 const space=$('#collisionSpace')
 const root=space.shadowRoot||space.attachShadow({mode:'open'})
 const [{mount},response]=await Promise.all([import('./collision/web/app.js?v=0.31.0'),fetch('./collision/workspace.html?v=0.31.0')])
 if(!response.ok)throw Error('Could not load collision tools')
 root.innerHTML=await response.text()
 const css=document.createElement('link')
 css.rel='stylesheet'
 css.href='./collision/web/style.css?v=0.31.0'
 await new Promise((resolve,reject)=>{
  css.onload=resolve
  css.onerror=()=>reject(Error('Could not load collision styles'))
  root.prepend(css)
 })
 return mount(root)
}
async function collisionEditor(data,key){
 const space=$('#collisionSpace')
 const dismiss=()=>{
  space.hidden=true
  document.body.classList.remove('editing')
  $('#modeLabel').hidden=true
  status('')
  render()
  requestAnimationFrame(draw)
 }
 document.body.classList.add('editing')
 space.hidden=false
 $('#modeLabel').hidden=false
 try{
  collisionUI??=await loadCollisionUI()
  collisionUI({vehicleDoc:data,label:labels[parts.indexOf(key)],dismiss,applyShapes(shapes){
   ;(state.settings.collisionParts??={})[key]={geometry:data.geometry,shapes}
   dismiss()
   run()
  }})
 }catch(e){dismiss();status(e.message)}
}
function launchCollision(reviewPrevious=false){
 reviewPrevious=reviewPrevious===true
 if(trace)return status('Apply or cancel the cut before editing collision.')
 if(busy){queuedCollision=true;return status('Opening collision after the preview finishes…')}
 if(tab!==2)collisionIndex=part
 tab=2
 selected=0
 render()
 if(assets.stock)run(false,null,null,false,parts[collisionIndex],null,null,{reviewPrevious})
 else status('Choose the original game PAK to start editing collision.')
}
$('#collisionLaunch').onclick=launchCollision
// File identity survives undo and distinguishes replacements with the same filename.
const mediaIds=new WeakMap()
let lastMediaId=0,displayedScene=0
function mediaId(f){
 if(!mediaIds.has(f))mediaIds.set(f,++lastMediaId)
 return mediaIds.get(f)
}
function run(build=false,assemble=null,panelAction=null,checkClearance=false,collisionEdit=null,objectAction=null,hingeMode=null,extra={}){
 if(state.settings.sockets&&!extra.socketEdit)checkpoint()
 if(!assets.stock)return status('Choose the original WindowsNoEditor PAK to preview fitted parts.')
 if(busy){pending=true;return status('Updating preview. Retry export once the preview is ready.')}
 busy=true;$('#build').disabled=true;status(build||extra.inspectFit?'Checking sockets, access, glass and moving panels…':'Preparing local preview…')
 if(!worker){displayedScene=0;worker=new Worker('./worker.js?v=0.31.0')}
 const finish=()=>{busy=false;$('#build').disabled=false;if(pending){pending=false;run()}else if(queuedCollision){queuedCollision=false;launchCollision()}}
 worker.onerror=e=>{status(e.message||'Worker unavailable. Try the desktop edition.');worker.terminate();worker=null;finish()}
 let uid=state.uid
 let priorExport=new RegExp('^UnderTheSand_Workshop_'+uid+'_\\d+_P\\.pak$','i')
 let priority=state.settings.active?Math.max(90,...assets.mods.filter(f=>!priorExport.test(f.name)).map(f=>Number(f.name.match(/_(\d+)_P\.pak$/i)?.[1]||0)+1)):1
 worker.onmessage=({data})=>{
 if(String(data.cutId).startsWith('holders-')){receiveHolders(data);return}
 if(String(data.cutId).startsWith('socketItem-')){receiveItemPreview(data);return}
 if(String(data.cutId).startsWith('seatView-')){receiveSeat(data);return}
 if(String(data.cutId).startsWith('tires-')){receiveTires(data);return}
 if(data.cutId==='engineBay'){receiveBay(data);return}
 if(data.cutId==='interior'){receiveInterior(data);return}
 if(String(data.cutId).startsWith('builder-')){receiveBuilder(data);return}
 if(data.cutId){receiveHighlight(data);return}
 if(data.error){
  if(extra.frameChange)$('#car').value=state.settings.vehicleBase||'Hamster'
  status(data.error)
  if(objectAction&&dialog.open&&$('#omNote')){$('#omNote').textContent=data.error;$('#omApply').disabled=false}
 }
 else if(data.materialView&&!pending){status('');openMaterials(extra.materialPart,data.materialView,extra.materialDraft)}
 else if(data.manager&&!pending){status('');openObjects(data.manager)}
 else if(data.inspection&&!pending){status('');showFitReport(data.inspection,build)}
 else if(data.pak){download('UnderTheSand_Workshop_'+uid+'_'+priority+'_P.pak',data.pak);status(state.settings.bookOnly?'Portable PAK checked. Install with UTTAF 2.17.1 + Vehicle Book 0.4.0. Restart and press N on foot.':'Archive checked. Vehicle Book registration included. Test spawn with Ctrl + '+state.settings.key+' on foot.')}
 else if(data.cw&&!pending){status("");collisionEditor(data.cw,collisionEdit)}
 else if(!pending){
 if(panelAction&&(tab!==5||parts[part]!==panelAction.part)){finish();run();return}
 if(data.proposal)startOutline({...data.proposal,whole:true})
 if(data.approved){state.settings.fit[panelAction.part]=data.approved;trace=null}
 tireSpec=data.tires
 if(!data.assembly&&tireSpec&&state.settings.tireFit)state.settings.tireStop??=tireSpec.limit
 if(data.assembly){
  if(objectAction)dialog.close()
  beforeFit=extra.frameChange||hingeMode?null:structuredClone({parts:state.parts,settings:state.settings})
  let {parts:items,settings,note}=data.assembly
  for(let item of Object.values(items))delete item.path
  state.parts=items;state.settings=settings;fitNote=note
 }
 if(JSON.stringify(cabinInfo)!==JSON.stringify(data.cabinInfo))clearSeat()
 cabinInfo=data.cabinInfo;state.settings.cabinFrame=data.cabinFrame;contactNote=data.contact||''
 fitNotes=data.notes||[];cargoAlert=data.cargo;contacts=data.contacts||{}
 if(checkClearance){contactIndex=-1;if(Object.keys(contacts).length)nextCrossing(false)}
 if(data.axes)for(const [key,axis] of Object.entries(data.axes)){
  const item=state.parts[key]
  if(item?.initialAxis){item.axis=axis;delete item.initialAxis}
 }
 if(data.scene){resetItemPreview();viewportMaps=data.maps||{};materialNotes=data.materialNotes||[];scene=data.scene;displayedScene=data.sceneId}
 if(data.scene||extra.placeSocket||['socDriver','socSteeringWheel','socCassette'].some(k=>JSON.stringify(state.settings.sockets?.[k])!==JSON.stringify(data.sockets[k])))clearSeat()
 socketSteps=data.steps;socketOptions=data.optionalSockets
 fitWarnings=data.fitWarnings||[];fitZones=data.zones||[]
 if(data.rig)driverFrames=data.rig
 if(data.shovelFrame){
  state.settings.shovelFrame=data.shovelFrame
  state.settings.rotations??={}
  state.settings.rotations.socShovel=data.shovelRotation
 }
 if(hingeMode||extra.frameChange)travel=extra.liftHatch?{DoorTrunk:100}:{}
 splitDoors=data.splitDoors||[];fitted=data.fitted;automatic=data.automatic;customCollision=data.custom;motionSpec=data.motion;layouts=data.layouts;donors=data.choices;Object.assign(state.settings,{sockets:data.sockets,collision:data.collision});$('#info').textContent=scene.length.toLocaleString()+' triangles'+(data.reference?' · '+(state.settings.frame||'Hamster')+' chassis':'');status('');render()
 if(extra.frameChange)status(data.assembly.note+(state.settings.previousCollision?' · Review prior shapes in Collision':''))
 if(extra.fitArches)status(data.assembly.note)
 if(extra.placeSocket)status('Estimated socket placement · Check the fit or use Undo')
 }
 finish()}
 const revisions=Object.fromEntries(mediaKeys.filter(k=>assets[k]).map(k=>[k,mediaId(assets[k])]))
 worker.postMessage({state:{...state,...extra,reviewedFit:extra.reviewedFit,inspectFit:!!extra.inspectFit,requestRig:!driverFrames,socketTab:tab===1,revisions,displayedScene,hingeMode,objectAction,collisionEdit,checkClearance,panelAction,assemble,detect,archClearance,tracing:trace?parts[part]:false,preview:preview.value,previewEngine:guideEngine,frameTab:tab===4},assets,build})
}
function pick(i){selected=i;render()}
let cabinInfo
const sideDoors=parts.slice(1,5),doorStates=['functional','fixed','removed']
const doorPresets=['0 · No side doors','1 · Front left','2 · Front pair','3 · Front pair + rear left','4 · Both pairs','1 · Front right']
let splitDoors=[]
function defaultDoorMode(s,key,count){
 if(parts.indexOf(key)<=count)return 'functional'
 return splitDoors.includes(key)||s.fit?.[key]?.outline?'fixed':'removed'
}
function doorMode(s,key){return s.doorModes?.[key]??defaultDoorMode(s,key,s.doorCount??4)}
function enabledPart(i){
 return i>=1&&i<=4?doorMode(state.settings,parts[i])==='functional':!state.settings.disabledPanels?.includes(parts[i])
}
function setDoorLayout(s,modes,count){
 if(modes){
  s.doorModes=modes
  s.doorCount=sideDoors.filter(k=>modes[k]==='functional').length
 }else{
  delete s.doorModes
  s.doorCount=count
 }
 pauseMotion()
 for(const k of sideDoors)delete travel[k]
 render();run()
}
function sideDoorUI(s){
 const current=Object.fromEntries(sideDoors.map(k=>[k,doorMode(s,k)]))
 const active=sideDoors.filter(k=>current[k]==='functional')
 const right=active.length===1&&active[0]===sideDoors[1]
 const preset=right?5:active.every((k,i)=>k===sideDoors[i])?active.length:6
 const items=[...doorPresets]
 if(preset===6)items.push('Custom · '+active.length+' functional')
 select('Side doors',items,preset,i=>{
  if(i<5)return setDoorLayout(s,null,i)
  if(i===5){
   const modes=Object.fromEntries(sideDoors.map(k=>[k,defaultDoorMode(s,k,0)]))
   modes.DoorFrontRight='functional'
   if(state.parts.DoorFrontLeft)modes.DoorFrontLeft='fixed'
   setDoorLayout(s,modes)
  }
 })
 for(const k of sideDoors){
  select(labels[parts.indexOf(k)],['Functional','Fixed','Removed'],doorStates.indexOf(current[k]),
   i=>setDoorLayout(s,{...current,[k]:doorStates[i]}))
  controls.lastElementChild.classList.add('doorMode')
 }
 label('Fixed joins the closed panel to the body. Removed leaves the opening empty. Set it back to Functional to edit.')
}
function socketKeys(s){
 const order=socketSteps.map(x=>x[0])
 const off=new Set((s.omittedSockets||[]).filter(n=>Object.hasOwn(socketOptions,n)))
 return [...new Set([...order,...Object.keys(s.sockets)])].filter(n=>s.sockets[n]&&!(s.holders&&n.startsWith('socHolder'))&&!off.has(n)&&enabledPart(hinges.indexOf(n==='socShovel'?'socTrunkDoor':n)))
}
function layoutUI(s){
 const modes=['fit','minimal','stock']
 sideDoorUI(s)
 select('Cabin',['Fit controls to roof','Fit and hide trim','Original game placement'],modes.indexOf(s.cabin||'stock'),i=>{
  s.cabin=modes[i];cabinInfo=null;render();run()
 })
 if(state.parts.Body&&cabinInfo&&s.cabin&&s.cabin!=='stock'){
  const {trim}=cabinInfo
  label(('Driver camera XYZ (cm) · '+cabinInfo.camera.map(v=>v.toFixed(1)).join(' / '))+(trim?' · visors off':'')+(s.cabin==='minimal'?' · unplaced shifter and handbrake hidden':''))
 }
}
let handlingProfiles
fetch('./tune-profiles.json?v=0.31.0').then(response=>{
 if(!response.ok)throw Error('Missing handling profiles')
 return response.json()
}).then(data=>{handlingProfiles=data}).catch(()=>{handlingProfiles=null}).finally(()=>{if(tab===3)render()})

function profileControls(s){
 if(!handlingProfiles){
  label(handlingProfiles===null?'Handling profiles unavailable. You can still tune manually.':'Loading handling profiles…')
  return ()=>{}
 }
 const fields=['SpringStrength','ShockAbsorption','WheelTravel','BrakePressure','MaxSteeringAngle','Torque','GearSpeed']
 const choice=document.createElement('select')
 for(const name of ['Custom',...Object.keys(handlingProfiles)])choice.add(new Option(name))
 choice.options[0].disabled=true
 label('Handling profile').append(choice)
 const note=label('')
 note.style.whiteSpace='pre-line'
 const apply=button(controls,'Apply profile',()=>{
  if(busy)return status('Wait for the current preview to finish.')
  const values=handlingProfiles[choice.value].values
  checkpoint()
  for(const key of fields)s[key]=values[key]
  if(values.rearDamping==null)delete s.rearDamping
  else s.rearDamping=values.rearDamping
  render()
  if(assets.stock)run()
 },'gold')
 label('Keeps wheel fit, mass and drivetrain. Check Live tire clearance after applying.')
 let active
 function previewProfile(){
  const profile=handlingProfiles[choice.value]
  apply.disabled=!profile||choice.value===active
  if(!profile){note.textContent='Choose a profile to preview changes to your custom settings.';return}
  const v=profile.values
  note.textContent=profile.description+'\nSprings '+v.SpringStrength+'% · Travel '+v.WheelTravel+'%\nDamping F/R '+v.ShockAbsorption+'/'+(v.rearDamping??v.ShockAbsorption)+'% · Brakes '+v.BrakePressure+'%\nSteering '+v.MaxSteeringAngle+'% · Torque '+v.Torque+'% · Shift '+v.GearSpeed+'%'
 }
 function sync(){
  active=Object.keys(handlingProfiles).find(name=>{
   const v=handlingProfiles[name].values
   return fields.every(key=>(s[key]??100)===v[key])&&(s.rearDamping??null)===(v.rearDamping??null)
  })||'Custom'
  choice.value=active
  previewProfile()
 }
 choice.onchange=previewProfile
 sync()
 return sync
}

function render(){
 if(tab!==1||!socketFocus){endSocketOrbit();stopFitView()}
 if(!enabledPart(part))part=tab===5?[1,2,3,4,5,6].find(enabledPart)??0:0
 if(!enabledPart(collisionIndex))collisionIndex=0
 const available=parts.map((_,i)=>i).filter(enabledPart)
 if(tab!==6)pauseMotion()
 let key=parts[part],p=state.parts[key],s=state.settings
 $('#title').textContent=labels[part];$('#car').value=s.vehicleBase||'Hamster';$('#car').disabled=!assets.stock||!layouts||!!trace;$('#count').textContent=available.filter(i=>fitted.includes(parts[i])||state.parts[parts[i]]||s.fit?.[parts[i]]).length+' / '+available.length
 $('#parts').replaceChildren();labels.forEach((n,i)=>enabledPart(i)&&button($('#parts'),n,()=>{showInspector();let refresh=!!trace||tab===4||tab===1;trace=null;part=i;tab=0;render();if(refresh)run()},(part===i?'active ':'')+(fitted.includes(parts[i])||state.parts[parts[i]]||s.fit?.[parts[i]]?'attached':'')))
 $('nav').replaceChildren();tabs.forEach((n,i)=>button($('nav'),n,()=>{showInspector();let refresh=!!trace||!!assets.stock&&(i===4||tab===4||tab===1);trace=null;if(i===2&&tab!==2)collisionIndex=part;tab=i;if(tab===5&&(part===0||part>6))part=available.find(i=>i>0&&i<7)??0;selected=0;if(tab===1)socketFocus=null;render();if(refresh)run()},(tab===i?'active ':'')+(i===2?'collisionTab':'')))
 const target=tab===2?collisionIndex:part
 $('#collisionHint').textContent=labels[target]+(s.collisionParts?.[parts[target]]?' · edited':' · edit shapes')
 controls.replaceChildren();markers=[];poseRequest++;clearTimeout(poseTimer)
 updateWorkspace()
 const stockButton=button(controls,assets.stock?'Change game PAK':'Choose game PAK',()=>file('.pak',f=>{setStock(f);render();run()}),'stockButton')
 if(!assets.stock){
  setupPanel(stockButton)
  if(!p&&tab!==3){checkpoint();draw();return}
 }
 if(tab===0&&assets.stock&&fitNotes.length){
  button(controls,'Review fit in Move',()=>{tab=6;render()},'gold')
  for(const note of fitNotes)label(note)
 }
 if(tab===0){
 if(!part&&assets.stock&&!p){
  setupImport()
 }
 if(!part){
  assemblyUI()
  inspectorGroup('Layout')
  layoutUI(s)
 }
 inspectorGroup('Geometry')
 const source=p?assets[key]?.name||'Restore mesh':s.fit?.[key]?.outline?'Cut from body':s.fit?.[key]?.source|| (fitted.includes(key)?'Fitted to body':'Stock geometry')
 label(source).className='sourceName'
 if(p){
 select('Orientation',['Z up / +X','Z up / −Y','Z up / −X','Z up / +Y','Y up / +X','Y up / +Z','Y up / −X','Y up / −Z','Y up / +Z mirrored (veh)'],p.axis,i=>{p.axis=i;run()})
 select('Fit mode',['Replace paint','Replace whole part','Add geometry'],p.mode,i=>{p.mode=i;run()})
 for(let [k,t] of [['scale','Scale XYZ (%)'],['offset','Offset XYZ (cm)']])numbers(t,p[k].trim().split(/\s+/).map(Number),v=>{p[k]=v.join(' ');run()})
 button(controls,p.flip?'Restore winding':'Reverse winding',()=>{p.flip=!p.flip;run()})
 button(controls,'Restore part',()=>{forgetFit();delete state.parts[key];delete assets[key];if(key==='Body'){delete s.modelCollision;delete s.builtPanels}if(s.fit){delete s.fit[key];if(!part)for(let [name,spec] of Object.entries(s.fit))if(spec.outline)delete s.fit[name]}render();run()})
 }else if(part){
  if(fitted.includes(key)&&part<7)button(controls,'Adjust panel fit',()=>$('nav').children[5].click())
  if(state.parts.Body)button(controls,'Review source objects',()=>$('#objectsLaunch').click())
  button(controls,'Import '+labels[part].toLowerCase(),()=>$('#importer').click())
 }
 inspectorGroup('Project')
 if(p&&key!=='Windshield'){
  label('Use Material Manager in Workshops to edit surfaces.')
  if(materialNotes.length)label(materialNotes.slice(0,3).join(' · '))
 }
 button(controls,state.skin?'Clear UV texture':'Add UV texture',()=>{if(state.skin){delete assets.skin;state.skin=false;render();run()}else file('.png,.jpg,.jpeg',f=>{assets.skin=f;state.skin=true;render();run()})})
 label('Vehicle ID');let u=document.createElement('input');u.value=state.uid;u.onchange=()=>{state.uid=u.value.toUpperCase();u.value=state.uid};controls.append(u);button(controls,'Generate new ID',()=>{state.uid=id();render()})
 }else if(tab===1&&s.sockets){
 socketUI(s)
 }else if(tab===2&&s.collision){
 const levels=['Stock','Light','Balanced','Detailed','Sloped','Surface']
 select('Automatic collision / fitted parts',levels,levels.indexOf(s.autoCollision||'Stock'),(_,v)=>{s.autoCollision=v;run()})
 if(s.autoCollision==='Surface')label('Thin exterior boxes · tune thickness and detail in Collision Workshop')
 label(Object.values(automatic).reduce((sum,a)=>sum+a.length,0)+' automatic boxes · teal')
 const key=parts[collisionIndex],saved=s.collisionParts?.[key]
 select('Collision component',available.map(i=>labels[i]+(s.collisionParts?.[parts[i]]?' · edited':'')),available.indexOf(collisionIndex),i=>{collisionIndex=available[i];render()})
 button(controls,'Open Collision Workshop',launchCollision,'gold')
 if(Object.keys(state.parts).length)button(controls,'Rebuild collision from model',()=>{
  freshCollision(Object.keys(state.parts),false)
  render();run()
 })
 if(s.previousCollision?.[key])button(controls,'Review previous shapes',()=>launchCollision(true))
 if(saved){
  const active=saved.shapes.filter(x=>x.mode!=='NoCollision')
  label(active.length+' active · '+active.filter(x=>x.mass).length+' contribute to mass')
  button(controls,'Reset '+labels[collisionIndex]+' collision',()=>{delete s.collisionParts[key];run()})
 }
 if(!s.collisionParts?.Body){
 let b=s.collision;selected=Math.max(0,Math.min(selected,b.length-1))
 if(b.length){
 select('Manual body boxes',b.map((_,i)=>'Box '+(i+1)),selected,pick)
 ;['Center XYZ (cm)','Size XYZ (cm)','Pitch / yaw / roll'].forEach((t,i)=>numbers(t,b[selected][i],draw))
 }else label('Add manual body boxes for extra coverage.')
 button(controls,'Add box',()=>{b.push([[0,0,90],[50,50,30],[0,0,0]]);pick(b.length-1)})
 if(b.length)button(controls,'Delete box',()=>{b.splice(selected,1);pick(0)})
 markers=b.map(([v,dim,r],i)=>[v,dim,i===selected,r])
 }
 }else if(tab===6&&layouts&&s.sockets){
 motionUI()
 if(overlay&&!s.collisionParts?.Body)markers=s.collision.map(([v,d,r])=>[v,d,false,r])
 }else if(tab===4&&layouts&&s.sockets){frameUI(s)
 }else if(tab===5&&donors&&s.sockets){fitUI(s)
 }else if(tab===3){
 const syncProfile=profileControls(s)
 let drives=['Default','FWD','RWD','AWD'];select('Drivetrain',drives,drives.indexOf(s.drive),(_,v)=>s.drive=v)
 wheelMarkers(s)
 numbers('Axle shift X (cm)',[s.AxleShift||0],([x])=>{
  if(Math.abs(x)>150){render();return status('Axle shift limited to 150 cm.')}
  s.AxleShift=x;run()
 })
 const linked=document.createElement('input')
 linked.type='checkbox';linked.checked=s.rearDamping==null
 linked.onchange=()=>{
  if(linked.checked)delete s.rearDamping
  else s.rearDamping=s.ShockAbsorption??100
  render();if(assets.stock)run()
 }
 function percent(k,t){
  numbers(t+' (%)',[s[k]??100],([v])=>{
   if(v<1||v>400){render();return status('Use 1 to 400 percent for '+t)}
   s[k]=v;syncProfile();if(assets.stock)run()
  })
 }
 function suspension(preset){
  checkpoint()
  s.SpringStrength=preset.SpringStrength??100
  s.ShockAbsorption=preset.ShockAbsorption??100
  if(preset.rearDamping==null)delete s.rearDamping
  else s.rearDamping=preset.rearDamping
  render();if(assets.stock)run()
 }
 if(tireSpec?.extraDamping){
  label('Spring / damping presets (%) · Each links both axles.')
  button(controls,'Extra damping · 100/135',()=>suspension(tireSpec.extraDamping))
  button(controls,'Firm springs · 120/80',()=>suspension(tireSpec.firmSprings))
 }
 button(controls,'Stock springs + damping',()=>suspension({}))
 percent('SpringStrength','Spring strength')
 percent('ShockAbsorption','Front damping')
 label('Link rear damping').prepend(linked)
 if(!linked.checked)percent('rearDamping','Rear damping')
 ;['Wheelbase','Track','Height','WheelTravel','BrakePressure','MaxSteeringAngle','Torque','GearSpeed','Mass'].forEach((k,i)=>numbers(k.replace(/([a-z])([A-Z])/g,'$1 $2')+(i<3?' change (cm)':' (%)'),[s[k]??(i<3?0:100)],v=>{
  if(k==='WheelTravel'&&(v[0]<1||v[0]>400)){render();return status('Use 1 to 400 percent for wheel travel')}
  s[k]=v[0];syncProfile();if(assets.stock&&(i<3||k==='WheelTravel'||k==='MaxSteeringAngle'))run()
 }))
 }
 if(assets.stock)controls.append(stockButton)
 if(!assets.stock||state.settings.sockets)checkpoint()
 draw()
}
$('#importer').onclick=()=>file('.obj,.glb,.fbx,.zip,.png,.jpg,.jpeg,.mtl',async files=>{if(files.length===1&&/\.zip$/i.test(files[0].name))return importArchive(files[0]);let models=files.filter(f=>/\.(obj|glb|fbx)$/i.test(f.name));if(models.length!==1)return status('Choose one model with its MTL, images or texture ZIP.');let f=models[0],extras;try{extras=await readMaps(files.filter(x=>x!==f))}catch(e){return status(e.message)};let k=parts[part],ext=f.name.split('.').pop().toLowerCase();if(state.settings.fit)delete state.settings.fit[k];forgetFit();if(!part)preview.selectedIndex=0;assets[k]=f;state.parts[k]={ext,sourceTransforms:true,initialAxis:true,materials:{files:extras},axis:ext==='glb'?4:0,mode:1,scale:'100 100 100',offset:'0 0 0',flip:false};freshCollision([k]);trace=null;tab=0;render();run()},true)
$('#car').onchange=e=>chooseFrame(e.target.value,null,true)
function vehicleBookOptions(parent,s){
 const data=s.vehicleBook||{},section=document.createElement('details')
 section.className='bookOptions'
 const heading=document.createElement('summary')
 heading.textContent='Vehicle Book · automatic registration'
 section.append(heading);parent.append(section)
 section.open=!!s.bookOnly
 label(s.bookOnly?'A blank name uses the dashboard name or vehicle ID.':'Optional listing details. The car also works without the book.',section)
 const fields=document.createElement('div')
 section.append(fields)
 function save(key,value){
  s.vehicleBook={...s.vehicleBook,[key]:value}
  checkpoint()
 }
 for(const [key,title,max] of [['name','Display name',40],['author','Author',36],['version','Mod version',16],['distance_cm','Spawn distance (cm)',2000]]){
  const input=document.createElement('input')
  label(title,fields).append(input)
  if(key==='distance_cm'){
   input.type='number';input.min=950;input.max=max;input.step=1;input.placeholder='950–2000'
   input.value=data[key]??950
   input.onchange=()=>{if(input.validity.valid)save(key,input.value===''?950:input.valueAsNumber)}
  }else{
   input.maxLength=max;input.value=data[key]||''
   if(key==='name')input.placeholder=s.interior?.name?.trim()||state.uid
   input.onchange=()=>save(key,input.value.trim())
  }
 }
 const allow=document.createElement('input')
 allow.type='checkbox';allow.checked=data.discoverable??true
 allow.onchange=()=>save('discoverable',allow.checked)
 label(' Allow Add to Discovered',section).prepend(allow)
 return ()=>{
  const invalid=section.querySelector('input:invalid')
  if(invalid){section.open=true;invalid.reportValidity();return false}
  return true
 }
}
$('#build').onclick=()=>{
 let s=state.settings,m=modal('<h2>Export vehicle</h2><p>Use the original game PAK. Choose UTTAF + Vehicle Book to share a car without binding a shortcut. For a Ctrl shortcut alongside other mods, select Installed mods and all active _P.pak files.</p>')
 function source(k,t,multi=false){button(m,t+((multi?assets.mods.length:assets[k])?' ✓':''),()=>file('.pak',f=>{if(k==='stock')setStock(f);else assets[k]=f;$('#build').click()},multi))}
 const enabled=parts.filter((_,i)=>enabledPart(i))
 const edited=enabled.filter(k=>s.collisionParts?.[k]).length
 button(m,'Inspect fit',()=>{dialog.close();inspectFit()})
 label('Export checks sockets, access, glass and moving panels. Review any warnings before downloading.',m)
 button(m,'Review collision · '+edited+' of '+enabled.length+' customized',()=>{dialog.close();launchCollision()},'active')
 source('stock','Stock WindowsNoEditor')
 select('Target',['Clean game','Installed mods','UTTAF + Vehicle Book'],s.bookOnly?2:+s.active,i=>{s.active=i===1;s.bookOnly=i===2;checkpoint();$('#build').click()},m)
 if(s.active)source('mods','Active patches ('+assets.mods.length+')',true)
 if(s.bookOnly)label('Press N on foot. Players need UTTAF 2.17.1 with Vehicle Book 0.4.0. This portable PAK leaves shared Blueprints and shortcut slots untouched.',m)
 else{let keys=['F7','F6','F8','F5','F9','F4','F3'];select('On foot · Ctrl +',keys,keys.indexOf(s.key),(_,v)=>s.key=v,m)}
 const bookReady=vehicleBookOptions(m,s)
 label(s.bookOnly?'Replace any older PAK with the same vehicle ID. Keep a save backup. Restart the game to refresh the list.':'Re-export older vehicles to include the wheel and windshield fixes. Existing saves are not migrated. Overrides shared player, vehicle base and windshield Blueprints. Back up your save before testing.',m)
 button(m,'Build and download PAK',()=>{if(!bookReady())return;if(!assets.stock||(s.active&&!assets.mods.length))return alert('Choose all required PAKs.');if(!/^VW[A-Z0-9]{6,16}$/.test(state.uid))return alert('Use VW followed by 6 to 16 uppercase letters or digits.');dialog.close();run(true)},'gold')
}
$('#save').onclick=async()=>{let media={};for(let k of [...parts,'skin'])if(assets[k])media[k]=await new Promise(res=>{let r=new FileReader();r.onload=()=>res([assets[k].name,r.result]);r.readAsDataURL(assets[k])});download(state.uid+'.vwproject',JSON.stringify({state,media}))}
$('#open').onclick=()=>file('.vwproject',async f=>{try{let o=JSON.parse(await f.text());if(!o.state.settings||!['Hamster','Outback','Huntress'].includes(o.state.car)||Object.keys(o.state.parts).some(k=>!parts.includes(k)))throw Error();for(let k of [...parts,'skin']){delete assets[k];if(o.media[k]){let [name,data]=o.media[k];if(!data.startsWith('data:'))throw Error();assets[k]=new File([Uint8Array.from(atob(data.split(',')[1]),c=>c.charCodeAt(0))],name)}}pauseMotion();overlay=false;travel={};automatic={};motionSpec={};splitDoors=[];fitted=[];forgetFit();preview.selectedIndex=0;resetHistory();state=o.state;if(state.car!=='Hamster'){state.car='Hamster';delete state.settings.sockets;delete state.settings.collision;alert('Project upgraded. Review mesh fit. Socket and box edits reset for the stock Hamster.')}trace=null;part=tab=selected=0;socketFocus=null;clearSeat();render();run()}catch{status('Invalid web project')}})
$('#help').onclick=()=>{
 const guide=modal(`<h2>Quick guide</h2>
  <div class="guideBooks"></div>
  <p><a href="https://github.com/21baronth/utsvehicleworkshop/releases/download/v0.31.0/Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.31.0-offline.zip" target="_blank" rel="noopener">Download the stable Windows release with both PDFs</a> to use the guides offline.</p>
  <p>Export PAK → Vehicle Book includes a listing automatically. Set a display name, author, version and spawn distance if needed. Clear Allow Add to Discovered for a spawn-only listing. Keep the vehicle ID when updating a mod. For portable cars, install UTTAF 2.17.1 and <a href="https://github.com/21baronth/uttaf/releases/tag/vehicle-book-v0.4.0" target="_blank" rel="noopener">Vehicle Book 0.4.0</a>. Restart, stand on foot and press N.</p>
  <p>Panel Builder fills gaps without cutting the body. Hide moving parts to see inside the trunk, pick points along the rim and choose Body for a stationary liner or Trunk for a moving patch. Review the result in Move. Collision is optional.</p>
  <p>Fit → Outline uses Whole panel for new cuts. Right-drag to orbit and mark the rim on both sides of a bend. On an existing cut, choose Whole panel under Cut depth and reposition the corners on the model. The teal preview shows what moves.</p>
  <p>In Tune, preview a handling profile and click Apply profile. Undo restores the previous settings. Check Live tire clearance at full steering lock and compression before testing with cargo.</p>
  <p>Edit engine bay fits a generated compartment, a game donor or a separate OBJ. Disable Generated floor if your model already has one. Fit all mounts replaces all three positions and angles. Switch preview engines and inspect red clipping marks from above and the side. Apply keeps your edits.</p>
  <p>After fitting the body, choose Add trunk lining to close gaps. Check the hatch in Move. In Sockets, uncheck individual Optional points to omit accessory mounts from the PAK. Edit interior places stock control pivots. Drag a part onto the cabin, or enter a car name and drag Dash name to the dashboard. Preview and Apply to keep changes.</p>
  <p>In Frame, choose a side-door preset or set each door to Functional, Fixed or Removed. For one working right door choose 1 · Front right. Check Full build before exporting. The camera and dashboard adjustments take effect in game.</p>
  <p>Surface follows exterior panels. In Collision Workshop, use Collision tools → Generate from mesh. Increase the box budget for more detail or use Add box and drag either end. Mesh skin also follows interior layers. Blue boxes belong to attached parts. Lock adjusted boxes before regenerating. Apply to vehicle replaces that component’s collision. Inspect the result in Move and save your project. Reset restores the current base generation settings.</p>
  <p>1. Choose the original UnderTheSandREDUX-WindowsNoEditor.pak in UnderTheSandREDUX/Content/Paks. The first preview downloads the Python browser runtime.</p>
  <p>2. Import models or a ZIP. Review suggested assignments. Use Auto Assemble to preserve shared coordinates or Smart fit for loose panels. Check your fit in Move and review unchanged stock panels in Full build. Auto shows your imported body with a teal chassis reference. Select Vehicle base on the left. Use Frame to resize it. Sockets guides you through mounting points. In Move, Refit hinge to open upward corrects an inverted trunk lid. Use Include hatch / tailgate to remove or restore it. Full build shows the panels and stock geometry included in the export. Fit selects a stock panel or traces an outline with up to 128 points on your body. Move the hinge first and click points in order. Adjust each part, sockets, collision boxes and tuning. Save your web project to retain imported files.</p>
  <p>3. Collision fits collision to custom parts. Fit → Suggest cut proposes an editable outline on a fused panel. Use Smart Surface Cut to follow folds and split triangles. Select interior chooses which side moves. Include face moves a triangle with the panel, Exclude face keeps it on the body, and Restore face removes an override. Check the teal preview, then Apply cut. Move → Check body clearance samples panel travel against the body. Export using the stock game archive. For a portable car choose UTTAF + Vehicle Book, enter the listing details and press N on foot after installing. This target requires UTTAF 2.17.1 with Vehicle Book 0.4.0. For a Ctrl shortcut with other mods use Installed mods and include all active patches. Close the game and place the output in UnderTheSandREDUX/Content/Paks.</p>
  <p>Web projects and desktop projects use separate formats. The initial illustration is a guide. Test the exported vehicle on a backup save.</p>`)
 const books=guide.querySelector('.guideBooks')
 for(const link of document.querySelectorAll('footer a[data-cover]')){
  const book=link.cloneNode(false),cover=new Image()
  cover.alt=''
  cover.src=link.dataset.cover
  book.title=link.dataset.book+' (PDF, opens in a new tab)'
  book.setAttribute('aria-label',book.title)
  book.append(cover,link.dataset.book+' ↗')
  books.append(book)
 }
 dialog.scrollTop=0
}
render()
function importArchive(f){
 if(f.size>512*1024*1024)return status('Browser ZIP limit is 512 MiB.')
 const w=new Worker('./worker.js?v=0.31.0')
 const m=modal('<h2>Import ZIP</h2><p>Scanning folders locally…</p>')
 dialog.addEventListener('close',()=>w.terminate(),{once:true})
 w.onerror=e=>{m.lastChild.textContent=e.message;w.terminate()}
 w.onmessage=({data})=>{
  if(data.error){m.lastChild.textContent=data.error;return}
  if(data.rows){
   m.lastChild.textContent=data.rows.length+' files found. MTL and color maps load automatically. Shared texture overrides automatic maps.'
   let mapping={}
   for(let [i,k] of [...parts,'skin'].entries()){
    let rows=data.rows.filter(r=>r.image===(k==='skin'))
    let hints=rows.filter(r=>r.hint===k)
    let chosen=k==='skin'?null:hints.length===1?hints[0]:(k==='Body'&&rows.length===1&&!rows[0].hint?rows[0]:null)
    if(chosen)mapping[k]=chosen.id
    select(labels[i]||'Shared texture',['',...rows.map(r=>r.name+'  ('+Math.ceil(r.size/1024)+' KiB)')],rows.indexOf(chosen)+1,j=>{
     if(j)mapping[k]=rows[j-1].id
     else delete mapping[k]
    },m)
   }
   let note=document.createElement('p')
   button(m,'Import selected files',()=>{
    if(!Object.keys(mapping).length){note.textContent='Choose a model or texture.';return}
    note.textContent='Reading selected files…';w.postMessage({mapping})
   },'gold')
   m.append(note)
   return
  }
  forgetFit()
  for(let [k,filename,bytes] of data.extracted){
   let name=filename.split('/').pop()
   assets[k]=new File([bytes],name)
   if(k==='skin'){state.skin=true;continue}
   let ext=name.split('.').pop().toLowerCase()
   if(state.settings.fit)delete state.settings.fit[k]
   state.parts[k]={ext,sourceTransforms:true,initialAxis:true,materials:{files:data.files||[]},axis:ext==='glb'?4:0,mode:1,scale:'100 100 100',offset:'0 0 0',flip:false}
  }
  freshCollision(data.extracted.map(([k])=>k).filter(k=>k!=='skin'))
  if(data.extracted.some(([k])=>k==="Body"))preview.selectedIndex=0;trace=null;tab=0;dialog.close();render();run()
 }
 w.postMessage({archive:f})
}
