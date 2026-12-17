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
 checkpoint()
 // Marker-only changes are local. The next full preview or export receives all edits.
 if(n==='socDriver'){run();return}
 if(n==='socSteeringWheel'){clearSeat();render();return}
 else if(hinges.includes(n)||n==='socFuelCap'||n==='socBedbox'||bayKeys.includes(n)&&state.settings.engineBay)run()
 else draw()
}
let socketOptions={}
function optionalPoints(s,name){
 const options=Object.keys(socketOptions)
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
 if(name==='socEngine')select('Preview engine',['VRUM','SATAMA'],guideEngine==='VRUM'?0:1,(_,value)=>{guideEngine=value;render()})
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
 itemPreviewUI(name,s)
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
 if(bayKeys.includes(name)){
  numbers('Pitch / yaw / roll (degrees)',s.rotations?.[name]||layouts.Hamster.bay[name][1].slice(),v=>{
   s.rotations??={}
   s.rotations[name]=v
   render();finishSocket()
  })
  button(controls,'Edit engine bay',openBay)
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
 render();finishSocket()
}
let socketFrame
function drawSocket(){
 if(!socketFrame)socketFrame=requestAnimationFrame(()=>{socketFrame=null;draw()})
}
