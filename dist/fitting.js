let layouts,donors,trace=null,placement=null
const hinges=['','socDoorLeft','socDoorRight','socDoorLeft_Rear','socDoorRight_Rear','socHood','socTrunkDoor','socWindshield']
const bayKeys=['socEngine','socAccum','socRadiator']
let archClearance=true,tireSpec=null,liveTires=false,tireTurn=0,tireLoad=0
let poseRequest=0,poseTimer
function wheelMarkers(s){
 if(!tireSpec)return
 const spec=tireSpec
 const fmt=n=>n.toFixed(1)
 const box=document.createElement('input')
 box.type='checkbox';box.checked=liveTires
 box.onchange=()=>{liveTires=box.checked;render()}
 label('Live tire clearance').prepend(box)
 label((s.tireFit?'Fitted':'Stock')+' · R '+fmt(spec.radius)+' × '+fmt(spec.half*2)+' cm wide · hub Z '+[spec.droop,spec.rest,spec.limit].map(fmt).join(' / ')+' cm (droop / rest / stop)')
 function guides(pose){
  markers=markers.filter(m=>!m[4])
  for(const k of ['FL','FR','RL','RR']){
   const [x,y]=spec.centers[k]
   const t=pose?.tires.find(p=>p.key===k)
   markers.push([t?.center||[x,y,spec.rest],null,false,null,spec.radius,t&&{...t,half:spec.half}])
  }
 }
 guides()
 if(liveTires){
  function slide(name,min,value,change){
   const l=label(name),w=document.createElement('input')
   w.type='range';w.min=min;w.max=100;w.step=1;w.value=value;w.setAttribute('aria-label',name)
   w.oninput=()=>{change(+w.value);request()}
   l.append(w)
   return w
  }
  const steer=slide('Steering',-100,tireTurn,v=>tireTurn=v)
  const bump=slide('Droop / compression',-100,tireLoad,v=>tireLoad=v)
  const row=document.createElement('div')
  row.style.display='flex';row.style.gap='6px'
  controls.append(row)
  for(const [name,value] of [['Left lock',-100],['Reset',0],['Right lock',100]]){
   button(row,name,()=>{steer.value=tireTurn=value;bump.value=tireLoad=value?100:0;request()})
  }
  button(row,'Droop',()=>{steer.value=tireTurn=0;bump.value=tireLoad=-100;request()})
  const loadLabel=()=>Math.abs(tireLoad)+'% '+(tireLoad<0?'droop':'compression')
  const out=label('');out.id='tireReadout'
  function request(){
   const id=++poseRequest
   clearTimeout(poseTimer)
   out.textContent=fmt(spec.angle*tireTurn/100)+'° · '+loadLabel()+' · checking…'
   poseTimer=setTimeout(()=>{
    if(worker&&id===poseRequest&&out.isConnected)worker.postMessage({cutId:'tires-'+id,previewCut:{tirePose:[tireTurn,tireLoad]}})
   },36)
  }
  out.receive=data=>{
   if(data.error){out.textContent=data.error;return}
   const p=data.highlight
   guides(p)
   out.textContent=fmt(p.angle)+'° · '+loadLabel()+' · Z '+fmt(p.z)+' cm · '+(p.hits.length?'Check clearance · '+p.hits.join(' '):'No fixed body contact at this pose')
   out.style.color=p.hits.length?'#ff8668':'#71e6cb'
   draw()
  }
  request()
 }
 if(tab===3&&s.tireFit)button(controls,'Restore stock tire size and limit',()=>{delete s.tireFit;delete s.tireStop;run()})
}
function receiveTires(data){
 if(data.cutId==='tires-'+poseRequest)$('#tireReadout')?.receive(data)
}
function frameUI(s){
 layoutUI(s)
 const stock=layouts.Hamster, keys=Object.keys(layouts)
 if(state.parts.Body){
  const box=document.createElement('input')
  box.type='checkbox';box.checked=archClearance
  box.onchange=()=>archClearance=box.checked
  label('Estimate track and height').prepend(box)
  button(controls,'Fit wheel arches',()=>{
   if(busy)return status('Wait for the preview to finish.')
   if(trace)return status('Apply or cancel the cut first.')
   run(false,null,null,false,null,null,null,{fitArches:true})
  },'gold')
  label('With estimates enabled, fits stock tires and limits compression to clear the arches. Check both locks with Live tire clearance.')
 }
 markers=bayKeys.map(n=>[s.sockets[n],null,true])
 wheelMarkers(s)
 assemblyUI()
 label('Teal chassis is a fitting guide. Full build shows exported parts.')
 const shell=s.shell||[100,100]
 let dims=[stock.length*shell[0]/100,stock.width*shell[1]/100,stock.wheelbase+(s.Wheelbase||0),stock.track+(s.Track||0)]
 function change(d,key){chooseFrame(key||'Hamster',d)}
 select('Chassis layout / two axles',keys,keys.indexOf(s.frame||'Hamster'),(_,k)=>{let a=layouts[k];change([a.length,a.width,a.wheelbase,a.track],k)})
 ;['Shell length','Shell width','Wheelbase','Track width'].forEach((t,i)=>numbers(t+' (cm)',[dims[i]],([x])=>{dims[i]=x;change(dims,s.frame)}))
 button(controls,'Edit engine bay',()=>openBay())
 select('Engine bay mounts',keys,keys.indexOf(s.bay||'Hamster'),(_,k)=>{
  s.bay=k;s.rotations||={}
  for(let [n,[v,r]] of Object.entries(layouts[k].bay)){s.sockets[n]=v.slice();s.rotations[n]=r.slice()}
  render();run()
 })
 for(let [j,n] of bayKeys.entries())button(controls,['Engine','Battery','Radiator'][j]+' / move and rotate',()=>{tab=1;pick(socketKeys(s).indexOf(n))})
 if(state.parts.Body?.objects)label('Split by Object Manager')
 else button(controls,s.named?'Named mesh split on / wheels omitted':'Split named parts / omit wheels',()=>{s.named=!s.named;render();run()})
 if(s.named)button(controls,s.align?'Wheel alignment on / disable':'Align to named wheel centers',()=>{s.align=!s.align;render();run()})
 label(s.align&&s.named?'Wheel alignment overrides shell size on the imported body. Check collision and hinge clearance.':'Stock body dimensions before import scaling. Check fitted collision in Boxes. Check wheel and panel clearance.')
}
let seamRequest=null,edgePath=[],cutTool=0
const cutTools=['Outline','3D surface trace','Include face','Exclude face','Restore face','Smart Surface Cut','Select interior']
function surfaceReady(){
 return trace&&(trace.length===0||trace.length>=3)&&(!trace.surface.loop.length||trace.surface.loop.length>=3)&&
   (trace.length||trace.surface.loop.length||trace.surface.include.length)
}
const pickGuide=document.createElementNS('http://www.w3.org/2000/svg','svg')
pickGuide.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none'
canvas.after(pickGuide)
let hoverTimer,hoverId=0,smartSnap=8
function clearPick(){
 hoverId++;clearTimeout(hoverTimer);pickGuide.replaceChildren()
}
function surfaceHit(x,y){
 let face
 hit(cutFaces.map(f=>f.map(projectCut)),x,y,0,1,2,-1,n=>face=cutFaces[n])
 if(!face)return {}
 const screen=face.map(projectCut),[a,b,c]=screen
 const distance=([u,v])=>Math.hypot(x-u,y-v)
 const nearest=screen.reduce((k,v,i)=>distance(v)<distance(screen[k])?i:k,0)
 if(cutTool!==5&&cutTool!==6)return {face,point:face[nearest]}
 const u=b[0]-a[0],v=b[1]-a[1],r=c[0]-a[0],s=c[1]-a[1],det=u*s-v*r
 const p=((x-a[0])*s-(y-a[1])*r)/det,q=((y-a[1])*u-(x-a[0])*v)/det
 let point=face[0].map((w,i)=>w*(1-p-q)+p*face[1][i]+q*face[2][i])
 if(cutTool===5&&smartSnap){
  if(distance(screen[nearest])<=smartSnap)return {face,point:face[nearest]}
  let best=smartSnap
  screen.forEach(([a,b],i)=>{
   const j=(i+1)%3,dx=screen[j][0]-a,dy=screen[j][1]-b
   const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy)))
   const d=distance([a+t*dx,b+t*dy])
   if(d<best){best=d;point=face[i].map((w,k)=>w+t*(face[j][k]-w))}
  })
 }
 return {face,point}
}
function hoverRoute(data){
 if(-data.cutId!==hoverId||!trace||cutTool!==5||!pickGuide.childElementCount)return
 if(data.error){pickGuide.querySelector('circle')?.setAttribute('fill','#ff796a');return}
 const line=document.createElementNS(pickGuide.namespaceURI,'polyline')
 line.setAttribute('points',data.highlight.map(p=>projectCut(p).slice(0,2).join(',')).join(' '))
 line.setAttribute('fill','none');line.setAttribute('stroke','#ffcf64');line.setAttribute('stroke-width',3)
 pickGuide.prepend(line)
}
canvas.addEventListener('pointerleave',clearPick)
canvas.addEventListener('pointermove',e=>{
 clearPick()
 if(e.buttons||!trace||!cutTool||busy)return
 const x=e.offsetX,y=e.offsetY
 hoverTimer=setTimeout(()=>{
  if(!trace||!cutTool||busy)return
  const {face,point}=surfaceHit(x,y)
  if(!face)return
  const [u,v]=projectCut(point)
  const color=cutTool===3?'#ff796a':cutTool===2?'#26ffb0':'#90dfff'
  const points=face.map(p=>projectCut(p).slice(0,2).join(',')).join(' ')
  pickGuide.innerHTML='<polygon points="'+points+'" stroke="'+color+'" stroke-width="2" fill="'+color+'" fill-opacity=".2"/>'+
   ([1,5,6].includes(cutTool)?'<circle cx="'+u+'" cy="'+v+'" r="6" stroke="white" fill="#2798e3"/>':'')
  const s=trace.surface
  if(cutTool===5&&s.smart&&s.loop.length&&worker){
   const route={loop:[s.loop.at(-1),point],sources:[s.sources.at(-1),face],strength:s.strength}
   worker.postMessage({cutId:-hoverId,previewCut:{route}})
  }
 },55)
})
function pickSurface(e){
 if(busy)return
 const {face,point}=surfaceHit(e.offsetX,e.offsetY)
 if(!face)return status('Click a visible body triangle.')
 const s=trace.surface
 if(cutTool===6){
  if(s.loop.length<3)return status('Trace a 3D loop first.')
  remember();s.inside=point
 }else if(cutTool===1||cutTool===5){
  if(s.loop.length&&!!s.smart!==(cutTool===5))return status('Clear 3D before switching trace types.')
  if(s.loop.length>=128)return status('Maximum 128 surface vertices.')
  if(s.loop.some(p=>p.every((v,k)=>v===point[k])))return status('Loop closes automatically. Use Undo to remove the last point.')
  remember();s.loop.push(point.slice());delete s.inside
  s.smart=cutTool===5
  if(s.smart)(s.sources??=[]).push(face)
 }else{
  const key=JSON.stringify(face.slice().sort())
  remember()
  for(const field of ['include','exclude']){
   s[field]=s[field].filter(f=>JSON.stringify(f.slice().sort())!==key)
  }
  if(cutTool!==4)s[cutTool===2?'include':'exclude'].push(structuredClone(face))
 }
 chosen=-1;draw()
}
let showHighlight=true,highlight=null,highlightId=0,highlightKey='',highlightScene,highlightTimer
function scheduleHighlight(){
 clearPick()
 const spec=surfaceReady()&&showHighlight&&!wire?{
  part:tracePart(),gap:trace.gap,follow:trace.follow,surface:trace.surface,outline:Array.from(trace),pivot:state.settings.sockets[hinges[part]],depth:trace.whole?null:trace.depth,auto:trace.auto
 }:null
 const key=spec?JSON.stringify(spec):''
 if(key===highlightKey&&(!key||highlightScene===scene))return
 if(!key&&$('#status').textContent==='Teal shows the cut surface.')status('')
 clearTimeout(highlightTimer);highlightKey=key;highlight=null;edgePath=[];highlightScene=key?scene:null
 const cutId=++highlightId
 if(key)highlightTimer=setTimeout(()=>{
  if(!busy&&worker&&trace)worker.postMessage({cutId,previewCut:spec})
 },180)
}
function receiveHighlight(data){
 if(data.cutId<0)return hoverRoute(data)
 if(data.cutId!==highlightId||busy||!trace)return
 if(data.error)return status(data.error)
 if(data.seams){
  if(seamRequest!==JSON.stringify([part,trace]))return status('Outline changed. Find seams again.')
  remember();trace.splice(0,trace.length,...data.highlight);chosen=-1
  status('Seams adjusted. Check the outline or use Undo.');draw();return
 }
 highlight=data.highlight.scene;edgePath=data.highlight.path
 status('Teal shows the cut surface.');draw()
}
let snapMode='Free',corner=null
function snapCut(point,face,i,j){
 const [,,k,sign]=cutAxes()
 const uv=p=>trace.whole&&face?[p[i],p[j],sign*p[k]]:[p[i],p[j]]
 if(snapMode==='Grid 1 cm')return uv(point).map(Math.round)
 if(!face||snapMode==='Free')return uv(point)
 let best=12/scaleView(),result=point
 for(let h=0;h<3;h++){
  const a=face[h],b=face[(h+1)%3],v=b.map((x,k)=>x-a[k])
  const dot=(u,w)=>u.reduce((s,x,k)=>s+x*w[k],0)
  const t=snapMode==='Vertex'?0:Math.max(0,Math.min(1,dot(point.map((x,k)=>x-a[k]),v)/Math.max(1e-10,dot(v,v))))
  const q=a.map((x,k)=>x+t*v[k]),d=Math.hypot(...q.map((x,k)=>x-point[k]))
  if(d<best){best=d;result=q}
 }
 return uv(result)
}
function tracePart(){return part===5&&trace?.rearHood?'RearHood':parts[part]}
function startOutline(draft){
 trace=draft?.outline?.map(p=>p.slice())||[]
 trace.rearHood=part===5&&!!draft?.rearHood
 trace.surface=structuredClone(draft?.surface||{loop:[],include:[],exclude:[]})
 cutTool=trace.surface.smart?5:0;edgePath=[]
 trace.auto=!!draft
 trace.whole=draft?.whole??!draft?.outline
 trace.depth=draft?.depth??25;trace.gap=draft?.gap??0;trace.follow=draft?.follow??false
 trace.thickness=draft?.thickness??0
 historyBack=[];historyNext=[];chosen=-1;cutView()
}
function fitUI(s){
 if(![1,2,3,4,5,6].some(enabledPart)){label('Enable a hood or hatch in Move, or a side door in Frame.');return}
 const name=parts[part],pivot=hinges[part],choices=['Current',...donors[name]]
 s.fit||={}
 let spec=s.fit[name]||{}
 const available=[1,2,3,4,5,6].filter(enabledPart)
 select('Panel',available.map(i=>labels[i]),available.indexOf(part),i=>{part=available[i];trace=null;render();run()})
 if(!trace){
 let rearHood=!!spec.rearHood
 if(part===5&&state.parts.Body&&!state.parts[name]){
  if(!spec.outline)select('Hood surface',['Top hood','Rear engine cover'],0,n=>{rearHood=!!n})
  else if(rearHood)label('Rear engine cover · top hinge. Reset panel to change surface.')
 }
 if(state.parts.Body&&!state.parts[name])button(controls,'Suggest cut',()=>{
  if(!busy)run(false,null,{action:'suggest',part:name,rearHood})
 },'gold')
 select('Stock mesh',choices,choices.indexOf(spec.source||'Current'),(_,source)=>{
  trace=null;s.fit[name]=source==='Current'?{}:{source};render();run()
 })
 for(let [k,t] of [['size','Size XYZ (%)'],['angles','Pitch / yaw / roll'],['shift','Local offset XYZ (cm)']])
  numbers(t,spec[k]||Array(3).fill(k==='size'?100:0),v=>{delete spec.hingeOnly;spec[k]=v;s.fit[name]=spec;run()})
 if(part<=4)button(controls,'Mirror adjustments to opposite door',()=>{
  const other=parts[part%2?part+1:part-1],dest=s.fit[other]||={}
  for(const [key,signs] of Object.entries({size:[1,1,1],angles:[1,-1,-1],shift:[1,-1,1]}))
   dest[key]=(spec[key]||Array(3).fill(key==='size'?100:0)).map((v,i)=>v*signs[i])
  render();run()
 })
 numbers('Hinge XYZ (cm)',s.sockets[pivot],()=>run())
  markers=[[s.sockets[pivot],null,true]]
  label('Drag the gold hinge to move the panel. Use side and top views for precise placement.')
  button(controls,spec.outline?'Edit cut':'Trace on imported body',()=>{
   if(!state.parts.Body)return status('Import a body first.')
   startOutline(spec.outline?spec:rearHood?{rearHood,depth:6}:null);trace.auto=rearHood||!!spec.originalPivot;render();run()
  })
 }else{
  if(part===5&&!spec.outline)select('Hood surface',['Top hood','Rear engine cover'],Number(trace.rearHood),n=>{
   if(trace.length||historyBack.length||trace.surface.loop.length||trace.surface.include.length||trace.surface.exclude.length){
    render();return status('Cancel this trace before changing the hood surface.')
   }
   startOutline(n?{rearHood:true,depth:6}:null);render()
  })
  if(trace.rearHood)label('Trace between the rear lights. The cover lifts from its upper edge using the Hood socket.')
  select('Cut tool',cutTools,cutTool,n=>{cutTool=n;chosen=-1;render()})
  label(['Click to add points. Drag a corner to adjust.','Click vertices in order around the bend. The loop closes along mesh edges and selects the smaller patch.','Click a triangle to move it with the panel.','Click a triangle to keep it on the body.','Click a triangle to remove its override.','Click around the panel in order. Gold previews the next path. The loop closes automatically. Use Select interior to choose a side.','Click inside the area that should move. Click away from the border.'][cutTool]+' Right-drag to orbit. Shift-drag to pan.')
  if(!cutTool||trace.length){
   select('Cut depth',['Whole panel · automatic','Manual from hinge','Manual from surface'],trace.whole?0:trace.follow?2:1,n=>{
    trace.whole=n===0;trace.follow=n===2;render()
   })
   if(trace.whole)label('Orbit and mark corners on both sides of a fold. Check the teal selection before applying.')
   if(!trace.whole)numbers('Inward reach (cm)',[trace.depth||25],([v])=>{trace.depth=v;draw()})
  }
  if(cutTool===5){
   select('Edge snap',['Off','4 px','8 px','16 px'],[0,4,8,16].indexOf(smartSnap),i=>smartSnap=[0,4,8,16][i])
   const weights=[0,.65,1]
   select('Prefer seams and creases',['Off','Balanced','Strong'],weights.indexOf(trace.surface.strength??.65),i=>{remember();trace.surface.strength=weights[i];draw()})
  }
  if(cutTool===6)button(controls,'Use smaller side',()=>{remember();delete trace.surface.inside;draw()})
  const reset=document.createElement('div');reset.className='row';controls.append(reset)
  for(const [label,fields] of [['Clear 3D',['loop','sources']],['Clear faces',['include','exclude']]])
   button(reset,label,()=>{remember();for(const f of fields)trace.surface[f]=[];if(fields.includes('loop')){delete trace.surface.inside;delete trace.surface.smart}draw()})
  const snapChoices=['Free','Vertex','Edge','Grid 1 cm']
  if(!cutTool)select('Snap to',snapChoices,snapChoices.indexOf(snapMode),(_,v)=>snapMode=v)
  label('').id='pointCount'
  for(const group of [['Undo','Redo','Delete'],['Copy','Paste','Clear'],['Flip U','Flip V','Panel view']]){
   const row=document.createElement('div');row.className='row';controls.append(row)
   for(const cmd of group)button(row,cmd,()=>cutCommand(cmd))
  }
  button(controls,showHighlight?'Preview cut: on':'Preview cut: off',()=>{showHighlight=!showHighlight;render()})
  button(controls,'Round corner',()=>cutCommand('Round'))
  if(part<=4&&s.fit[parts[part%2?part+1:part-1]]?.outline)
   button(controls,'Mirror opposite cut',()=>cutCommand('Mirror'))
  numbers('Lining (cm, 0 uses Move setting)',[trace.thickness],([v])=>trace.thickness=v)
  button(controls,'Find seams',()=>{
   if(!worker||busy||trace.length<3)return status('Wait for the preview and mark at least three points.')
   clearTimeout(highlightTimer)
   seamRequest=JSON.stringify([part,trace])
   worker.postMessage({cutId:++highlightId,previewCut:{seams:true,part:tracePart(),outline:Array.from(trace)}})
  })
  numbers('Panel gap (0 to 5 cm)',[trace.gap],([v])=>{trace.gap=v;draw()})

  button(controls,'Apply cut',()=>{
   if(!surfaceReady())return status('Finish or clear incomplete outlines and select a panel.')
   if(!busy)run(false,null,{action:'apply',part:name,auto:trace.auto,spec:{
    ...(spec.outline?spec:{}),...(trace.rearHood?{rearHood:true}:{}),surface:trace.surface,outline:Array.from(trace),gap:trace.gap,follow:trace.follow,whole:trace.whole,depth:trace.depth,thickness:trace.thickness,pivot:s.sockets[pivot].slice()}})

  },'gold')
  button(controls,'Cancel trace',()=>{trace=null;render();run()})
 }
 if(!trace)button(controls,'Reset panel',()=>{if(spec.originalPivot)s.sockets[pivot]=spec.originalPivot.slice();delete s.fit[name];trace=null;render();run()})
}
function scaleView(){return Math.min(canvas.clientWidth/730,canvas.clientHeight/520)*zoom}
let historyBack=[],historyNext=[],clipOutline,chosen=-1,panMode=false
let handles=[],projectCut,bodyCache,cutFaces=[],sampled=new Map()
function cutView(){
 yaw=part===6||trace?.rearHood?Math.PI/2:[2,4].includes(part)?Math.PI:0
 pitch=part===5&&!trace?.rearHood?Math.PI/2:0;zoom=1;panX=panY=0
}
function snapshot(){return {surface:structuredClone(trace.surface),points:trace.map(p=>p.slice()),chosen,auto:trace.auto}}
function remember(old=snapshot()){
 historyBack.push(old);if(historyBack.length>100)historyBack.shift()
 historyNext=[];updateCount()
}
function updateCount(){
 const count=$('#pointCount')
 if(count&&trace)count.textContent=trace.length+' outline · '+trace.surface.loop.length+' in 3D · +'+trace.surface.include.length+' / −'+trace.surface.exclude.length+' faces'
}
function cutCommand(cmd){
 if(!trace)return
 status('')
 if(cmd==='Copy'){
  if(!trace.length)return
  clipOutline=snapshot().points;status('Copied '+trace.length+' points.');return
 }
 if(cmd==='Undo'||cmd==='Redo'){
  const [from,to]=cmd==='Undo'?[historyBack,historyNext]:[historyNext,historyBack]
  if(!from.length)return
  to.push(snapshot());const item=from.pop()
  trace.splice(0,trace.length,...item.points);chosen=item.chosen;trace.auto=item.auto;trace.surface=item.surface
 }else if(cmd==='Paste'){
  if(!clipOutline)return status('Copy an outline first.')
  remember();trace.splice(0,trace.length,...clipOutline.map(p=>p.slice()));chosen=-1
 }else if(cmd==='Mirror'){
  const other=state.settings.fit[parts[part%2?part+1:part-1]]
  remember();trace.splice(0,trace.length,...other.outline.map(p=>p.slice()));chosen=-1;trace.auto=true
 }else if(cmd==='Round'){
  if(chosen<0||trace.length<3||trace.length>124)return status('Select a corner with 3 to 124 points in the outline.')
  const p=trace[chosen],a=trace[(chosen+trace.length-1)%trace.length],b=trace[(chosen+1)%trace.length]
  const count=Math.min(p.length,a.length,b.length)
  const curve=[0,.25,.5,.75,1].map(t=>p.slice(0,count).map((x,k)=>x+.25*((1-t)**2*(a[k]-x)+t*t*(b[k]-x))))
  remember();trace.splice(chosen,1,...curve);chosen+=2
 }else if(cmd==='Delete'&&[1,5].includes(cutTool)&&trace.surface.loop.length){
  remember();trace.surface.loop.pop();trace.surface.sources?.pop();delete trace.surface.inside
 }else if(cmd==='Delete'){
  if(chosen<0)return status('Click a point to select it.')
  remember();trace.splice(chosen,1);chosen=Math.min(chosen,trace.length-1)
 }else if(cmd==='Clear'){
  remember();trace.length=0;chosen=-1;trace.surface={loop:[],include:[],exclude:[]}
 }else if(cmd==='Panel view')cutView()
 else if(cmd==='Flip U'||cmd==='Flip V'){
  if(!trace.length)return
  remember();const i=cmd==='Flip V'?1:0,values=trace.map(p=>p[i]),sum=Math.min(...values)+Math.max(...values)
  trace.forEach(p=>p[i]=sum-p[i])
 }
 draw()
}
window.addEventListener('keydown',e=>{
 if(!trace||dialog.open||e.target.closest('input,select,textarea,[contenteditable]'))return
 const key=e.key.toLowerCase()
 const cmd=e.ctrlKey||e.metaKey?({c:'Copy',v:'Paste',z:e.shiftKey?'Redo':'Undo',y:'Redo'})[key]:({delete:'Delete',backspace:'Delete',home:'Panel view'})[key]
 if(cmd){e.preventDefault();cutCommand(cmd);return}
 const delta={arrowup:[0,1],arrowdown:[0,-1],arrowleft:[-1,0],arrowright:[1,0]}[key]
 if(delta&&chosen>=0){
  e.preventDefault();remember()
  const sign=viewSign()*([2,4,6].includes(part)||trace.rearHood?-1:1)
  trace[chosen][0]+=delta[0]*sign*(e.shiftKey?1:.1)
  trace[chosen][1]+=delta[1]*(e.shiftKey?1:.1);draw()
 }
})
// Intersect an orthographic ray with a triangle mesh, keeping the nearest surface.
function hit(faces,x,y,i,j,k,sign,selectFace){
 let best=-Infinity,result
 for(const [index,[a,b,c]] of faces.entries()){
  if(x<Math.min(a[i],b[i],c[i])||x>Math.max(a[i],b[i],c[i])||
     y<Math.min(a[j],b[j],c[j])||y>Math.max(a[j],b[j],c[j]))continue
  const u=b[i]-a[i],v=b[j]-a[j],r=c[i]-a[i],s=c[j]-a[j],det=u*s-v*r
  if(Math.abs(det)<1e-8)continue
  const p=((x-a[i])*s-(y-a[j])*r)/det,q=((y-a[j])*u-(x-a[i])*v)/det
  if(Math.min(p,q,1-p-q)<-1e-6)continue
  const z=a[k]+p*(b[k]-a[k])+q*(c[k]-a[k])
  if(sign*z>best){best=sign*z;result=z;selectFace?.(index)}
 }
 return result
}
function cutAxes(){return part===6||trace?.rearHood?[1,2,0,-1]:part===5?[0,1,2,1]:[0,2,1,part%2?-1:1]}
function cutSurface(u,v,distance){
 const [i,j,k,sign]=cutAxes(),key=[tracePart(),u,v].join(',')
 if(trace.whole&&distance!=null){
  const point=[]
  point[i]=u;point[j]=v;point[k]=sign*distance
  return point
 }
 if(!sampled.has(key)){
  if(sampled.size>4096)sampled.clear()
  const point=[]
  point[i]=u;point[j]=v
  point[k]=hit(cutFaces,u,v,i,j,k,sign)??state.settings.sockets[hinges[part]][k]
  sampled.set(key,point)
 }
 return sampled.get(key)
}
function drawOutline(proj,path){
 projectCut=proj
 if(bodyCache!==scene){
  bodyCache=scene;sampled.clear();cutFaces=scene.filter(f=>f[2]==='Body').map(f=>f[1])
 }
 handles=trace.map(p=>proj(cutSurface(...p)))
 path(handles,cutTool?null:'#ffc45a26','#ffc45a')
 const s=trace.surface
 for(const [faces,color] of [[s.include,'#26ffb0'],[s.exclude,'#ff796a']]){
  for(const f of faces)path(f.map(proj),color+'28',color)
 }
 if(s.inside){
  const [x,y]=proj(s.inside);ctx.beginPath();ctx.arc(x,y,6,0,7);ctx.fillStyle='#ffcf64';ctx.fill();ctx.stroke()
 }
 const route=edgePath.length?edgePath:s.loop
 if(route.length>1){ctx.save();ctx.lineWidth=2;path(route.map(proj),null,'#66ccff');ctx.restore()}
 for(const p of s.loop){
  const [x,y]=proj(p);ctx.beginPath();ctx.arc(x,y,5,0,7);ctx.fillStyle='#66ccff';ctx.fill()
 }
 handles.forEach(([x,y],i)=>{
  ctx.beginPath();ctx.arc(x,y,i===chosen?6:4,0,7)
  ctx.fillStyle=i===chosen?'#70ffe9':'gold';ctx.fill();ctx.strokeStyle='#14202a';ctx.stroke()
 })
 updateCount()
}
function outlinePoint(e){
 const [i,j,k]=cutAxes(),x=e.offsetX,y=e.offsetY
 let face
 const z=hit(cutFaces.map(f=>f.map(projectCut)),x,y,0,1,2,-1,n=>face=cutFaces[n])
 const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.sin(pitch),d=Math.cos(pitch)
 const U=viewSign()*(x-canvas.clientWidth/2-panX)/scaleView(),V=(canvas.clientHeight*.52+panY-y)/scaleView()
 const world=[U*a+V*b*c-30,-U*b+V*a*c,V*d+98],ray=[b*d,a*d,-c]
 const plane=state.settings.sockets[hinges[part]][k]
 if(z==null&&Math.abs(ray[k])<.04)return null
 const depth=z??((plane-world[k])/ray[k])
 return snapCut(world.map((x,n)=>x+depth*ray[n]),face,i,j)
}
function insertAt(x,y){
 let best=9,index=trace.length
 if(handles.length>=3)handles.forEach(([a,b],n)=>{
  const [c,d]=handles[(n+1)%handles.length],u=c-a,v=d-b
  const t=Math.max(0,Math.min(1,((x-a)*u+(y-b)*v)/(u*u+v*v)))
  const dist=Math.hypot(x-a-t*u,y-b-t*v)
  if(dist<best){best=dist;index=n+1}
 })
 return index
}
let axes=[],movingAxis
function drawAxes(proj){
 axes=[]
 if(trace||![1,2,5].includes(tab))return
 const anchor=markers.find(m=>m[2])?.[0]
 if(!anchor)return
 const [x,y]=proj(anchor)
 for(let k=0;k<3;k++){
  const v=anchor.slice();v[k]+=1
  const [a,b]=proj(v),u=a-x,w=b-y,d=u*u+w*w
  if(d<scaleView()**2*.025)continue
  const X=x+u*68/scaleView(),Y=y+w*68/scaleView()
  const color=['#ff897b','#7ae5a4','#80baff'][k]
  ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(X,Y);ctx.strokeStyle=color;ctx.lineWidth=2;ctx.stroke()
  ctx.beginPath();ctx.arc(X,Y,9,0,7);ctx.fillStyle=color;ctx.fill()
  ctx.fillStyle='#102030';ctx.font='bold 12px system-ui';ctx.textAlign='center';ctx.fillText('XYZ'[k],X,Y+4)
  axes.push({k,X,Y,u,w,d,anchor})
 }
}
function startAxis(e){
 const axis=axes.find(h=>Math.hypot(h.X-e.offsetX,h.Y-e.offsetY)<11)
 if(!axis||busy)return false
 const {k,anchor}=axis
 const mode=e.ctrlKey?'rotate':e.shiftKey?'scale':'move'
 let index=k,values=anchor
 if(mode!=='move'){
  if(tab===1)return false
  if(mode==='rotate')index=[2,0,1][k]
  if(tab===2)values=state.settings.collision[selected][mode==='rotate'?2:1]
  else{
   const fit=state.settings.fit[parts[part]]??={}
   delete fit.hingeOnly
   values=mode==='rotate'?(fit.angles??=[0,0,0]):(fit.size??=[100,100,100])
  }
 }
 movingAxis={...axis,mode,index,values,start:values[index],x:e.clientX,y:e.clientY}
 return true
}
function moveAxis(e){
 const {u,w,d,x,y,values,start,index,mode}=movingAxis
 const delta=((e.clientX-x)*u+(e.clientY-y)*w)/d
 const next=Math.round((start+delta)*100)/100
 values[index]=mode==='scale'?Math.max(1,next):next
 status('XYZ'[movingAxis.k]+' '+mode+'  '+values[index]+(mode==='rotate'?' deg':mode==='scale'&&tab===5?' %':' cm'))
 if(tab===1)drawSocket();else draw()
}
let moveStart
canvas.oncontextmenu=e=>e.preventDefault()
canvas.onpointerdown=e=>{
 if(tab===1&&seatActive){
  if(e.button!==2)return placeSeat(e)
  socketCamera('orbit')
 }
 canvas.setPointerCapture(e.pointerId)
 if(e.button===0&&!trace&&startAxis(e))return
 panMode=e.button===1||e.shiftKey
 if(panMode||e.button===2||e.altKey){drag=[e.clientX,e.clientY];return}
 if(trace){
  if(cutTool)return pickSurface(e)
  chosen=handles.findIndex(([x,y])=>Math.hypot(x-e.offsetX,y-e.offsetY)<8)
  if(chosen<0){
   const q=outlinePoint(e)
   if(!q||trace.length>=128)return status('Use Panel view or remove a point.')
   remember();chosen=insertAt(e.offsetX,e.offsetY);trace.splice(chosen,0,q)
  }else moveStart=snapshot()
  corner=chosen;draw();return
 }
 drag=[e.clientX,e.clientY]
 let i=projected.findIndex(([x,y])=>Math.hypot(x-e.offsetX,y-e.offsetY)<11)
 if(i>=0&&(tab===5||tab===1)){
  if(tab===1){pick(i);if(seatActive){drag=null;return}}
  placement=tab===5?hinges[part]:socketKeys(state.settings)[i]
 }else if(i>=0&&tab===2)pick(i)
}
canvas.onpointerup=canvas.onpointercancel=()=>{
 if(movingAxis){movingAxis=null;if(tab===1)finishSocket();else{render();run()}return}
 moveStart=null;corner=null;drag=null;if(placement){placement=null;if(tab===1)finishSocket();else{render();run()}}}
canvas.onpointermove=e=>{
 if(movingAxis)return moveAxis(e)
 if(trace&&corner!=null&&corner>=0){const q=outlinePoint(e)
  if(q){if(moveStart){remember(moveStart);moveStart=null}trace[corner]=q;draw()}
  return}
 if(!drag)return
 let dx=e.clientX-drag[0],dy=drag[1]-e.clientY
 if(panMode){panX+=dx;panY-=dy}
 else if(placement){
  const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.sin(pitch)
  const v=state.settings.sockets[placement]
  dx*=viewSign()
  ;[a*dx+b*c*dy,-b*dx+a*c*dy,Math.cos(pitch)*dy].forEach((x,i)=>v[i]+=x/scaleView())
 }else{yaw+=viewSign()*dx*.008;pitch=Math.max(-1.55,Math.min(1.57,pitch-dy*.008))}
 drag=[e.clientX,e.clientY]
 if(placement&&!panMode){if(tab===1)drawSocket();else draw()}
 else viewportMotion.queue()
}
