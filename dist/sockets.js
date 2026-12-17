// The fixed-seat view uses the same projection and clipped triangles as Edit interior.
let socketSteps=[],socketFocus=null,seatActive=false,seatCache=null,seatPending=false,seatTransform
// The orbit center is a snapshot. Moving a pin must not move the camera with it.
let socketOrbit=null,socketInside=false
const openCabins=new WeakMap()
function socketGeometry(source){
 if(tab!==1||!socketInside)return source
 if(!openCabins.has(source)){
  const doors=new Set(parts.slice(1,5))
  openCabins.set(source,source.filter(row=>!doors.has(row[2])))
 }
 return openCabins.get(source)
}
function endSocketOrbit(){
 if(!socketOrbit)return
 [yaw,pitch,zoom,panX,panY]=socketOrbit.previous
 socketOrbit=null
}
function focusSocket(point){
 if(!socketOrbit){
  socketOrbit={previous:[yaw,pitch,zoom,panX,panY]}
  if(socketInside){yaw=-.3;pitch=.18}
  zoom=2.6
 }
 socketOrbit.center=point.slice()
 panX=panY=0
}
function socketCamera(mode){
 stopFitView()
 if(mode==='orbit')focusSocket(state.settings.sockets[socketFocus])
 else endSocketOrbit()
 seatActive=mode==='seat'
 render()
}
let seatRevision=0
const seatViews=new Map()
function clearSeat(){seatRevision++;seatViews.clear();seatCache=null;seatPending=false;seatTransform=null}
function chooseFrame(key,dims=null,base=false){
 if(!assets.stock||busy||trace){render();return status('Wait for the preview and finish any open cut first.')}
 pauseMotion()
 run(false,null,null,false,null,null,null,{frameChange:{key,dims,base}})
}
function finishSocket(){
 const n=socketFocus
 if(!n)return
 // Record linked changes as a single edit when the worker returns.
 run(false,null,null,false,null,null,null,{socketEdit:true})
}
let socketOptions={}
function optionalPoints(s,name){
 const options=Object.keys(socketOptions).filter(n=>!s.holders||!n.startsWith('socHolder'))
 if(!options.length)return
 const off=new Set(s.omittedSockets||[])
 function include(names,on){
  if(busy){render();return status('Wait for the preview first.')}
  for(const k of names)on?off.delete(k):off.add(k)
  s.omittedSockets=options.filter(k=>off.has(k))
  if(!s.omittedSockets.length)delete s.omittedSockets
  const keys=socketKeys(s),index=keys.indexOf(name)
  selected=index<0?Math.min(selected,keys.length-1):index
  checkpoint();render()
 }
 const box=document.createElement('fieldset');box.className='socketOptions'
 const legend=document.createElement('legend');legend.textContent='Optional points'
 box.append(legend)
 label('Unchecked points are skipped during placement and left out of the PAK. Positions are kept in the project.',box)
 const holders=options.filter(k=>k.startsWith('socHolder'))
 if(holders.length){
  const restore=holders.every(k=>off.has(k))
  button(box,restore?'Restore all holders':'Omit all holders',()=>include(holders,restore))
 }
 const grid=document.createElement('div');box.append(grid)
 for(const k of options){
  const row=label(socketOptions[k],grid)
  const check=document.createElement('input')
  check.type='checkbox';check.checked=!off.has(k)
  if(k==='socShovel'&&s.disabledPanels?.includes('DoorTrunk')){
   check.disabled=true;check.checked=false
   row.textContent='Shovel (requires hatch)'
  }
  check.onchange=()=>include([k],check.checked)
  row.prepend(check)
 }
 controls.append(box)
 if(options.includes(name)){
  const omit=button(controls,'Omit this point',()=>include([name],false))
  controls.querySelector('.socketRow').after(omit)
 }
}
// Keep guides in socket-local coordinates. A drag changes only the translation.
let showItem=true,guideEngine='VRUM',guideRequest=0,guideKey=null,socketItem=null,itemNote,frameItemButton,itemReady=false
function resetItemPreview(){
 guideRequest++
 itemReady=false
 guideKey=null
 socketItem=null
}
function receiveItemPreview(data){
 if(data.cutId!=='socketItem-'+guideRequest)return
 socketItem=data.highlight||null
 itemReady=true
 describeItem()
 if(tab===1&&showItem)drawSocket()
}
function describeItem(){
 if(frameItemButton)frameItemButton.disabled=!socketItem
 if(itemNote)itemNote.textContent=socketItem?socketItem.label:!worker?'Choose the game PAK to preview this item.':itemReady?'No item geometry available. Use the marker.':'Loading item…'
}
function frameItem(){
 if(!socketItem)return
 focusSocket(state.settings.sockets[socketFocus])
 seatActive=false
 zoom=socketItem.zoom
 render()
}
function itemPreviewUI(name,s){
 const check=document.createElement('input')
 check.type='checkbox'
 check.checked=showItem
 check.onchange=()=>{showItem=check.checked;render()}
 const row=document.createElement('div');row.className='socketRow itemGuide';controls.append(row)
 const toggle=label('Show item preview',row)
 toggle.prepend(check)
 if(!showItem)return
 frameItemButton=button(row,'Frame item',frameItem)
 itemNote=label('')
 itemNote.style.color='#8ae6d0'
 if(name==='socEngine')select('Preview engine',['VRUM','SATAMA'],guideEngine==='VRUM'?0:1,(_,value)=>{guideEngine=value;assembledView()?run():render()})
 const key=JSON.stringify([name,s.rotations?.[name],s.fuelCap,guideEngine])
 if(key===guideKey||!worker)return describeItem()
 guideKey=key
 socketItem=null
 itemReady=false
 describeItem()
 worker.postMessage({cutId:'socketItem-'+(++guideRequest),previewCut:{socketItem:name,rotations:s.rotations,engine:guideEngine}})
}
function drawItemPreview(project){
 if(!showItem||!socketItem)return
 const pivot=state.settings.sockets[socketFocus]
 if(!pivot)return
 const screen=socketItem.points.map(p=>project(p.map((v,i)=>v+pivot[i])))
 ctx.save()
 ctx.beginPath()
 // Consistent winding makes the translucent fill uniform where triangles overlap.
 const sides=socketItem.faces.map(([i,j,k])=>{
  const a=screen[i],b=screen[j],c=screen[k]
  if(!a||!b||!c)return null
  const front=(b[0]-a[0])*(c[1]-a[1])>(c[0]-a[0])*(b[1]-a[1])
  const [u,v]=front?[b,c]:[c,b]
  ctx.moveTo(a[0],a[1]);ctx.lineTo(u[0],u[1]);ctx.lineTo(v[0],v[1]);ctx.closePath()
  return front
 })
 ctx.fillStyle='#51ffe032';ctx.fill()
 for(const silhouette of [false,true]){
  ctx.beginPath()
  for(const [i,j,left,right] of socketItem.edges){
   if((left!==undefined)!==silhouette||silhouette&&sides[left]===sides[right])continue
   const a=screen[i],b=screen[j]
   if(a&&b){ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1])}
  }
  ctx.strokeStyle=silhouette?'#93ffed':'#4bdec9ce';ctx.lineWidth=silhouette?1.8:1;ctx.stroke()
 }
 ctx.restore()
}


function socketUI(s){
 const keys=socketKeys(s)
 selected=Math.max(0,Math.min(selected,keys.length-1))
 const name=keys[selected]
 if(!name)return
 const [,title,tip,inside]=socketSteps.find(row=>row[0]===name)||[name,name,'Align the marker with the attachment.',false]
 socketInside=inside
 if(socketFocus!==name){
  stopFitView()
  if(socketOrbit){focusSocket(s.sockets[name]);if(zoom>6)zoom=2.6}
  else seatActive=inside
  socketFocus=name
 }
 const guide=document.createElement('div')
 guide.className='socketGuide'
 const h=document.createElement('strong')
 h.textContent=(selected+1)+' / '+keys.length+'   ·   '+title
 const line=document.createElement('div')
 line.textContent=tip
 guide.append(h,line)
 controls.append(guide)
 button(controls,'Holder Manager',openHolders,'gold')
 select('Mounting point',keys,selected,pick)
 const pair=document.createElement('div');pair.className='socketRow';controls.append(pair)
 button(pair,'Previous',()=>pick((selected+keys.length-1)%keys.length))
 button(pair,selected===keys.length-1?'Start over':'Next',()=>pick((selected+1)%keys.length),'active')
 const views=document.createElement('div');views.className='socketRow';controls.append(views)
 function cameraButton(parent,title,mode,active){
  const b=button(parent,title,()=>socketCamera(mode),active?'active':'')
  b.setAttribute('aria-pressed',String(active))
 }
 cameraButton(views,'Cabin view','seat',seatActive)
 cameraButton(views,'Exterior view','exterior',!seatActive&&!socketOrbit)
 cameraButton(controls,socketOrbit?'Recenter on point':'Orbit point','orbit',!!socketOrbit)
 fitTools(name,s)
 if(!fitView)itemPreviewUI(name,s)
 if(inside)label('Doors hidden. XYZ includes cabin fit and matches the exported PAK.')
 if(socketOrbit)label('Drag to orbit · Shift-drag to pan · Scroll to zoom. Drag the point or its axes to move it.')
 const auto=key=>{
  if(busy)return status('Wait for the preview first.')
  run(false,null,null,false,null,null,null,{placeSocket:key})
 }
 button(controls,'Auto-place this point',()=>auto(name),'gold')
 if(inside)button(controls,'Fit driver, wheel and cassette',()=>auto('cabin'))
 button(controls,'Auto-place all enabled points',()=>auto('all'))
 numbers('Location XYZ (cm)',s.sockets[name],finishSocket)
 if(name==='socFuelCap'){
  select('Fuel cap donor',['Hamster · round cap','Pickup · hinged door'],s.fuelCap==='Pickup'?1:0,i=>{s.fuelCap=i?'Pickup':'Hamster';run()})
  label('Check Full build. The filler recess stays on the body.')
 }
 if(bayKeys.includes(name)||name==='socShovel'){
  numbers('Pitch / yaw / roll (degrees)',s.rotations?.[name]||layouts.Hamster.bay[name][1].slice(),v=>{
   s.rotations??={}
   s.rotations[name]=v
   finishSocket()
  })
  if(bayKeys.includes(name))button(controls,'Edit engine bay',openBay)
 }
 label('Auto-place estimates positions. Review the result or use Undo.')
 optionalPoints(s,name)
 markers=keys.map((k,i)=>[s.sockets[k],null,i===selected])
 // Keep indices aligned with the step selector when omitting pins from picking.
 markers.forEach((pin,i)=>{pin.hidden=i!==selected&&(!!socketOrbit||inside&&keys[i].startsWith('socDoor'))})
 const driverView=name==='socDriver'
 seatCache=seatViews.get(driverView)
 if(seatActive&&!seatCache&&!seatPending&&worker){
  seatPending={driverView,rev:seatRevision}
  worker.postMessage({cutId:'seatView-'+seatRevision,previewCut:{seatView:true,driverView,points:{socDriver:s.sockets.socDriver,socSteeringWheel:s.sockets.socSteeringWheel}}})
 }
}
function receiveSeat(data){
 if(!seatPending||data.cutId!=='seatView-'+seatRevision)return
 const {driverView}=seatPending
 seatPending=false
 if(data.error){if(tab===1&&seatActive){seatActive=false;status(data.error);render()}return}
 const image=document.createElement('canvas')
 image.width=920;image.height=560
 const g=image.getContext('2d')
 g.fillStyle='#10171c';g.fillRect(0,0,920,560)
 for(const [,color,pts] of data.highlight.rows){
  g.beginPath()
  for(let i=0;i<pts.length;i+=2)g.lineTo(pts[i],pts[i+1])
  g.closePath();g.fillStyle=color;g.fill()
 }
 seatViews.set(driverView,{image,eye:data.highlight.eye})
 if(tab===1&&seatActive){seatCache=seatViews.get(socketFocus==='socDriver');if(seatCache)draw();else render()}
}
const seatC=Math.cos(35*Math.PI/180),seatS=Math.sin(35*Math.PI/180)
function drawSeat(w,h){
 axes=[];projected=[];seatTransform=null
 if(!seatCache){$('.hint').textContent='Preparing seat view…';return}
 const {image,eye}=seatCache
 const z=Math.min(w/920,h/560),x=(w-z*920)/2,y=(h-z*560)/2
 ctx.drawImage(image,x,y,920*z,560*z)
 ctx.save()
 ctx.beginPath();ctx.rect(x,y,920*z,560*z);ctx.clip()
 drawItemPreview(point=>{
  const [a,b,c]=point.map((v,i)=>v-eye[i]),depth=a*seatC-c*seatS
  return depth>4?[x+z*(460+390*b/depth),y+z*(280-390*(a*seatS+c*seatC)/depth)]:null
 })
 ctx.restore()
 const [a,b,c]=state.settings.sockets[socketFocus].map((v,i)=>v-eye[i]),depth=a*seatC-c*seatS
 const u=460+390*b/depth,v=280-390*(a*seatS+c*seatC)/depth
 if(depth>4)seatTransform={x,y,z,depth}
 const inside=depth>4&&u>=0&&u<=920&&v>=0&&v<=560
 $('.hint').textContent=inside?'Click to place at current depth · Right-drag to orbit':'Outside cabin view · Use Orbit point or enter XYZ'
 if(!inside)return
 ctx.save()
 ctx.translate(x+u*z,y+v*z)
 ctx.fillStyle='#ffb552';ctx.strokeStyle='#fff';ctx.lineWidth=1.5
 ctx.beginPath();ctx.arc(0,0,7,0,Math.PI*2);ctx.fill();ctx.stroke()
 ctx.font='bold 13px system-ui';ctx.textAlign='center'
 const label=socketSteps.find(row=>row[0]===socketFocus)?.[1]||socketFocus
 const pad=ctx.measureText(label).width/2+7
 ctx.fillStyle='#10171c';ctx.fillRect(-pad,-38,pad*2,23)
 ctx.fillStyle='#ffc474';ctx.fillText(label,0,-22);ctx.restore()
}
function placeSeat(e){
 if(e.button!==0||!seatCache||!seatTransform)return
 const {x,y,z,depth}=seatTransform
 const u=(e.offsetX-x)/z,v=(e.offsetY-y)/z
 if(u<0||u>920||v<0||v>560)return
 const a=(u-460)/390,b=(v-280)/390
 state.settings.sockets[socketFocus]=[seatC-b*seatS,a,-seatS-b*seatC].map((t,i)=>+(seatCache.eye[i]+depth*t).toFixed(3))
 finishSocket()
}
let socketFrame
function drawSocket(){
 if(!socketFrame)socketFrame=requestAnimationFrame(()=>{socketFrame=null;draw()})
}

// The fit layers are screen overlays only. They never enter project geometry.
let fitWarnings=[],fitZones=[],fitView='',driverFrames=null,driverTimer=0,poseStep=0,poseRunning=false
function stopFitView(){
 clearInterval(driverTimer);driverTimer=0;fitView='';poseRunning=false
}
function inspectFit(){
 if(!assets.stock||busy||trace)return status('Choose the original game PAK, finish cuts and wait for the preview first.')
 run(false,null,null,false,null,null,null,{inspectFit:true})
}
function showFitReport(report,building){
 const m=modal('<h2>Fit inspection</h2>')
 if(report.repairs)return showClearanceFixes(m,report.repairs)
 const issues=report.issues
 const summary=document.createElement('strong')
 summary.textContent=issues.length?issues.length+' possible fit issues':'No issues found in the sampled checks'
 summary.style.color=issues.length?'#ffb769':'#6ae5c3'
 m.append(summary)
 label(report.checks.join(' · '),m)
 for(const [key,note] of issues){
  button(m,note,()=>{
   dialog.close()
   if(key==='holders')return openHolders()
   showInspector();tab=1;selected=Math.max(0,socketKeys(state.settings).indexOf(key));socketFocus=null
   render();controls.scrollTop=0
   if(key==='socDriver'||key==='socSteeringWheel')openFitView('driver')
   else if(key==='socFuelCap')openFitView('zones')
   else socketCamera('orbit')
  },'fitProblem')
 }
 label('Select a warning to inspect the point. Access and panel checks sample the geometry. Verify movement in game.',m)
 if(issues.some(([k])=>['socDoorLeft','socDoorRight','socTrunkDoor','socRadiator'].includes(k))){
  button(m,'Review clearance fixes',()=>{
   dialog.close()
   run(false,null,null,false,null,null,null,{inspectFit:true,planClearance:true})
  },'gold')
 }
 if(building)button(m,'Export with warnings',()=>{
  dialog.close();run(true,null,null,false,null,null,null,{reviewedFit:issues})
 },'gold')
 button(m,'Back to editor',()=>dialog.close())
}
function showClearanceFixes(m,plans){
 label(plans.length?'Choose the adjustments to apply together. Inspect again before exporting. Undo restores the previous fit.':'No clear fit found without changing protected geometry. Check the mounts and panel swing manually.',m)
 const choices=plans.map(plan=>{
  const row=label(plan.title,m),box=document.createElement('input')
  box.type='checkbox';box.checked=true;row.prepend(box)
  const detail=document.createElement('div')
  detail.textContent=plan.note
  m.append(detail)
  return box
 })
 if(plans.length)button(m,'Apply selected fixes',()=>{
  const selected=plans.filter((_,i)=>choices[i].checked)
  dialog.close()
  if(!selected.length)return
  checkpoint()
  const s=state.settings
  for(const {change} of selected){
   Object.assign(s.sockets,change.sockets)
   if(change.fit)Object.assign(s.fit??={},change.fit)
   if(change.dropGate){s.dropGate=true;delete s.hingeHistory?.DoorTrunk}
   if(change.engineBay)s.engineBay=change.engineBay
  }
  // The worker moves the shovel with the hatch. Record both as one edit.
  pauseMotion();travel={};forgetFit();run(false,null,null,false,null,null,null,{socketEdit:true})
 },'gold')
 button(m,'Cancel',()=>dialog.close())
}
function openFitView(mode){
 const active=fitView===mode
 stopFitView()
 if(active){endSocketOrbit();seatActive=socketInside;render();return}
 if(mode==='driver'&&!driverFrames)return status('Wait for the vehicle preview.')
 const pins=state.settings.sockets
 const driver=mode==='driver'
 if(driver&&socketFocus!=='socDriver'&&socketFocus!=='socSteeringWheel'){
  selected=socketKeys(state.settings).indexOf('socDriver')
  render()
 }
 seatActive=false
 fitView=mode
 focusSocket(driver?pins.socDriver.map((v,i)=>v+[35,-45,70][i]):[-30,0,100])
 yaw=driver?-.52:-.32;pitch=driver ? .28 : .43;zoom=driver?2.8:.93
 poseStep=0
 render()
}
function animatePose(){
 if(poseRunning){
  clearInterval(driverTimer);driverTimer=0;poseRunning=false;poseStep=0
 }else{
  poseRunning=true
  const start=performance.now()
  driverTimer=setInterval(()=>{
   if(!poseRunning||fitView!=='driver'||tab!==1||seatActive){stopFitView();return}
   if(document.hidden||dialog.open)return
   poseStep=Math.round(12*Math.sin((performance.now()-start)*.00165))
   draw()
  },65)
 }
 render()
}
function fitTools(name,s){
 const box=document.createElement('fieldset')
 box.className='fitTools';controls.append(box)
 const heading=document.createElement('legend');heading.textContent='Fit inspection';box.append(heading)
 const row=document.createElement('div');row.className='socketRow';box.append(row)
 for(const [label,mode] of [['Access zones','zones'],['Driver pose','driver']]){
  const b=button(row,label,()=>openFitView(mode),fitView===mode?'active':'')
  b.setAttribute('aria-pressed',String(fitView===mode))
 }
 if(fitView==='driver'){
  button(box,poseRunning?'Center and pause':'Play steering sweep',animatePose)
  label('X-ray of seated joints · Estimated steering ±36° · Orange shows the wheel mount.',box)
 }else if(fitView==='zones')label('Entry and exit boxes · Landing point · Estimated fuel clearance. Drag to orbit.',box)
 if(name==='socDriver'||name==='socSteeringWheel'){
  const line=label('Move wheel with driver',box),toggle=document.createElement('input')
  toggle.type='checkbox';toggle.checked=s.cabinFrame?.linkWheel!==false
  toggle.onchange=()=>{(s.cabinFrame??={}).linkWheel=toggle.checked;checkpoint()}
  line.prepend(toggle)
 }
 const issues=fitWarnings.filter(([k])=>k===name)
 if(issues.length)label(issues[0][1],box).className='fitWarn'
 button(box,'Inspect fit',inspectFit)
 if(fitWarnings.length)label(fitWarnings.length+' socket warning(s) · Inspect to review',box).className='fitWarn'
}
function drawFitView(project,scale){
 ctx.save()
 const pins=state.settings.sockets
 function path(points,col,width=1.6){
  ctx.lineWidth=width;ctx.strokeStyle=col;ctx.beginPath()
  points.forEach(p=>ctx.lineTo(...project(p).slice(0,2)));ctx.stroke()
 }
 function offset(p,v){return p.map((x,i)=>x+v[i])}
 if(fitView==='zones'){
  const centers=[]
  for(const zone of fitZones){
   const {color,half,radius,label}=zone
   const c=label==='Fuel clearance'?pins.socFuelCap:zone.center
   centers.push(c)
   if(half){
    const pts=Array.from({length:8},(_,i)=>offset(c,half.map((x,j)=>i&(1<<j)?x:-x)))
    for(const a of [1,2,4])for(let i=0;i<8;i++)if(!(i&a))path([pts[i],pts[i+a]],color)
   }else path(Array.from({length:41},(_,i)=>offset(c,[radius*Math.cos(i*Math.PI/20),radius*Math.sin(i*Math.PI/20),0])),color,2)
   let [x,y]=project(c)
   y+=label==='Enter'?20:-17
   ctx.font='bold 12px system-ui';ctx.textAlign='center'
   const w=ctx.measureText(label).width+16
   ctx.fillStyle='#101921ed';ctx.fillRect(x-w/2,y-15,w,22)
   ctx.fillStyle=color;ctx.fillText(label,x,y)
  }
  ctx.setLineDash([4,5]);path(centers.slice(0,3),'#ffffffac')
 }else if(driverFrames){
  const frame=driverFrames[poseStep+12]
  const ring=driverFrames[12].ring.map(p=>offset(p,pins.socSteeringWheel))
  path([...ring,ring[0]],'#ffab52',Math.max(2,scale*2))
  ctx.lineCap='round'
  const bones=[]
  for(const [lines,base] of [[frame.body,pins.socDriver],[frame.wheel,pins.socSteeringWheel]]){
   for(const [a,b,w,col] of lines){
    const p=offset(a,base),q=offset(b,base)
    bones.push([project(p)[2]+project(q)[2],p,q,w,col])
   }
  }
  for(const [,a,b,w,col] of bones.sort((a,b)=>b[0]-a[0])){
   path([a,b],'#0b1727da',w*scale+2);path([a,b],col,w*scale)
  }
 }
 ctx.restore()
}

// Edits live in the worker until Apply. Discard replies from a closed dialog.
let holderId=0,holderBusy=false,holderSnap=true
function openHolders(){
 if(!worker||busy||trace)return status('Finish the cut and wait for the preview first.')
 modal('<h2>Holder Manager</h2><div id="holders"><div id="holderNote">Reading vehicle surfaces…</div></div>')
 holderBusy=false
 editHolders('open',null,{settings:state.settings})
}
function editHolders(op,value,extra={}){
 if(holderBusy)return
 holderBusy=true
 $('#holders').inert=true
 worker.postMessage({cutId:'holders-'+(++holderId),previewCut:{holderEdit:{op,value,...extra}}})
}
function receiveHolders(data){
 if(data.cutId!=='holders-'+holderId||!dialog.open||!$('#holders'))return
 const root=$('#holders')
 holderBusy=false;root.inert=false
 if(data.error){$('#holderNote').textContent=data.error;return}
 const d=data.highlight,r=d.rows[d.index]
 root.innerHTML='<div class="holderGrid"><div class="holderView"><div id="holderViews" class="holderRow"></div><canvas width="800" height="450" id="holderCanvas"></canvas><p>Drag a numbered mount or click the surface to move it. Top shows both sides. Preview cans are installed separately in game.</p><div id="holderNote" role="status"></div></div><div id="holderFields"></div></div><div id="holderFooter" class="holderRow"></div>'
 const fields=$('#holderFields'),footer=$('#holderFooter'),note=$('#holderNote')
 function row(){
  const q=document.createElement('div');q.className='holderRow';fields.append(q);return q
 }
 function choice(parent,title,options,current,fn,labels=options){
  const box=label(title,parent),el=document.createElement('select')
  for(let i=0;i<options.length;i++)el.add(new Option(labels[i],options[i]))
  el.value=current;el.onchange=()=>fn(el.value);box.append(el)
  return el
 }
 function toggle(title,checked,fn){
  const box=label(title,fields),el=document.createElement('input')
  el.type='checkbox';el.checked=checked;el.onchange=()=>fn(el.checked);box.prepend(el)
 }
 function vector(title,v,op){
  label(title,fields)
  const group=row(),inputs=v.map((n,i)=>{
   const el=document.createElement('input')
   el.type='number';el.step='any';el.value=Number(n.toFixed(3))
   el.setAttribute('aria-label',(op==='pos'?['X','Y','Z']:['Pitch','Yaw','Roll'])[i])
   el.disabled=op==='rot'&&r.upright&&i!==1
   el.onkeydown=e=>{if(e.key==='Enter')submit()}
   group.append(el);return el
  })
  const submit=()=>{
   if(inputs.some(el=>!Number.isFinite(el.valueAsNumber)))return void(note.textContent='Enter three numbers.')
   editHolders(op,inputs.map((el,i)=>Number(v[i].toFixed(3))===el.valueAsNumber?v[i]:el.valueAsNumber))
  }
  button(group,'Set',submit).setAttribute('aria-label','Set '+(op==='pos'?'position':'rotation'))
 }
 for(const v of ['Left','Right','Front','Rear','Top'])button($('#holderViews'),v,()=>editHolders('view',v),d.view===v?'active':'')
 const c=$('#holderCanvas'),ctx=c.getContext('2d')
 const load=src=>{let im=new Image();im.src='data:image/png;base64,'+src;return im}
 const bg=load(d.background),icons=Object.fromEntries(Object.entries(d.images).map(([k,v])=>[k,load(v)]))
 Promise.all([bg,...Object.values(icons)].map(im=>im.decode())).then(()=>{
  ctx.drawImage(bg,0,0)
  for(const [i,x,y,key] of d.marks){
   const im=icons[key]
   ctx.drawImage(im,x-im.width/2,y-im.height/2)
   ctx.beginPath();ctx.arc(x,y,10,0,Math.PI*2);ctx.fillStyle=i===d.index?'#ffb452':'#7fefdb';ctx.fill()
   ctx.fillStyle='#0c2426';ctx.font='bold 12px system-ui';ctx.textAlign='center';ctx.fillText(i+1,x,y+4)
  }
 })
 function point(e){const b=c.getBoundingClientRect();return [(e.clientX-b.left)*800/b.width,(e.clientY-b.top)*450/b.height]}
 let start
 c.onpointerdown=e=>{if(r){c.setPointerCapture(e.pointerId);start=point(e)}}
 c.onpointerup=e=>{
  if(!start)return
  if(!d.marks.length){start=null;note.textContent='Choose a mount and set its orientation to this side first.';return}
  const [x,y]=point(e),hit=d.marks.find(([,u,v])=>Math.hypot(start[0]-u,start[1]-v)<14)
  start=null
  if(hit&&Math.hypot(x-hit[1],y-hit[2])<5)return editHolders('select',hit[0])
  editHolders('move',[x,y],{snap:holderSnap,index:hit?.[0]??d.index})
 }
 const layouts=row()
 choice(layouts,'Count',Array.from({length:11},(_,i)=>i),d.rows.length,v=>editHolders('count',+v,{preset:profile.value}))
 const profile=choice(layouts,'Layout',['Pickup','Car','Van','Camper','Truck'],d.preset,()=>{})
 button(layouts,'Arrange all',()=>editHolders('layout',d.rows.length,{preset:profile.value})).disabled=!r
 if(r){
  choice(fields,'Selected holder',d.rows.map((_,i)=>i),d.index,v=>editHolders('select',+v),
    d.rows.map((x,i)=>'#'+(i+1)+' · '+x.side+' · '+x.kind+' · '+(labels[parts.indexOf(x.part)]||x.part)))
  const pair=row()
  choice(pair,'Mount on',d.owners,r.part,v=>editHolders('owner',v),d.owners.map(k=>labels[parts.indexOf(k)]))
  choice(pair,'Orientation',['Left','Right','Front','Rear','Custom'],r.side,v=>editHolders('side',v))
  choice(fields,'Can preview',['Gasoline','Oil','Water'],r.kind,v=>editHolders('kind',v))
  toggle('Empty bracket',!!r.empty,v=>editHolders('empty',v))
  vector('Vehicle X / Y / Z (cm)',d.position,'pos')
  toggle('Keep upright',r.upright,v=>editHolders('upright',v))
  vector('Pitch / yaw / roll (degrees)',r.rot,'rot')
  toggle('Snap on side-view placement',holderSnap,v=>holderSnap=v)
  const tools=row()
  for(const [text,op] of [['Snap to surface','snap'],['Mirror','mirror'],['Remove','remove']])button(tools,text,()=>editHolders(op)).disabled=op==='mirror'&&d.rows.length>=10
  const actions=row()
  button(actions,'Distribute evenly',()=>editHolders('distribute'))
  button(actions,'Straighten all',()=>editHolders('straighten'))
 }
 note.textContent=d.issues===null?'Check clearance before export. Arrange all replaces the current layout.':d.issues.join('\n')||'No conflicts found in sampled checks. Confirm the fit in game.'
 button(footer,'Undo',()=>editHolders('undo')).disabled=!d.undo
 button(footer,'Redo',()=>editHolders('redo')).disabled=!d.redo
 button(footer,'Check clearance',()=>editHolders('check'))
 button(footer,'Cancel',()=>dialog.close())
 button(footer,'Apply holders',()=>{
  checkpoint();state.settings.holders=d.rows;dialog.close()
  socketFocus=null;forgetFit();run(false,null,null,false,null,null,null,{socketEdit:true})
 },'gold')
}
