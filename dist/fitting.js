let layouts,donors,trace=null,placement=null
const hinges=['','socDoorLeft','socDoorRight','socDoorLeft_Rear','socDoorRight_Rear','socHood','socTrunkDoor']
const bayKeys=['socEngine','socAccum','socRadiator']
function frameUI(s){
 assemblyUI()
 const stock=layouts.Hamster, keys=Object.keys(layouts)
 label('Teal chassis is a fitting guide. Full build shows exported parts.')
 const shell=s.shell||[100,100]
 let dims=[stock.length*shell[0]/100,stock.width*shell[1]/100,stock.wheelbase+(s.Wheelbase||0),stock.track+(s.Track||0)]
 function change(d,key){
  if(d.some(n=>n<=0)||Math.abs(d[2]-stock.wheelbase)>150||Math.abs(d[3]-stock.track)>150){status('Use positive sizes and wheel changes within 150 cm.');render();return}
  let next=[100*d[0]/stock.length,100*d[1]/stock.width]
  if(Object.values(s.fit||{}).some(v=>v.outline)&&next.some((n,i)=>Math.abs(n-shell[i])>.001)){status('Reset traced panels before resizing the shell.');render();return}
  for(let v of Object.values(s.sockets))for(let i=0;i<2;i++)v[i]*=next[i]/shell[i]
  Object.assign(s,{shell:next,frame:key,Wheelbase:d[2]-stock.wheelbase,Track:d[3]-stock.track})
  render();run()
 }
 select('Chassis layout / two axles',keys,keys.indexOf(s.frame||'Hamster'),(_,k)=>{let a=layouts[k];change([a.length,a.width,a.wheelbase,a.track],k)})
 ;['Shell length','Shell width','Wheelbase','Track width'].forEach((t,i)=>numbers(t+' (cm)',[dims[i]],([x])=>{dims[i]=x;change(dims,s.frame)}))
 select('Engine bay mounts',keys,keys.indexOf(s.bay||'Hamster'),(_,k)=>{
  s.bay=k;s.rotations||={}
  for(let [n,[v,r]] of Object.entries(layouts[k].bay)){s.sockets[n]=v.slice();s.rotations[n]=r.slice()}
  render();run()
 })
 for(let [j,n] of bayKeys.entries())button(controls,['Engine','Battery','Radiator'][j]+' / move and rotate',()=>{tab=1;pick(Object.keys(s.sockets).indexOf(n))})
 markers=bayKeys.map(n=>[s.sockets[n],null,true])
 for(let sign of [-1,1])for(let side of [-1,1])markers.push([[-29.315+sign*dims[2]/2,side*dims[3]/2,45.18+(s.Height||0)],null,false])
 button(controls,s.named?'Named mesh split on / wheels omitted':'Split named parts / omit wheels',()=>{s.named=!s.named;render();run()})
 if(s.named)button(controls,s.align?'Wheel alignment on / disable':'Align to named wheel centers',()=>{s.align=!s.align;render();run()})
 label(s.align&&s.named?'Wheel alignment overrides shell size on the imported body. Check collision and hinge clearance.':'Stock body dimensions before import scaling. Check fitted collision in Boxes. Check wheel and panel clearance.')
}
let corner=null
function startOutline(draft){
 trace=draft?.outline?.map(p=>p.slice())||[]
 trace.auto=!!draft
 trace.depth=draft?.depth??25
 trace.thickness=draft?.thickness??0
 historyBack=[];historyNext=[];chosen=-1;cutView()
}
function fitUI(s){
 const name=parts[part],pivot=hinges[part],choices=['Current',...donors[name]]
 s.fit||={}
 let spec=s.fit[name]||{}
 select('Panel',labels.slice(1,7),part-1,i=>{part=i+1;trace=null;render();run()})
 if(!trace){
 if(state.parts.Body&&!state.parts[name])button(controls,'Suggest cut',()=>{
  if(!busy)run(false,null,{action:'suggest',part:name})
 },'gold')
 select('Stock mesh',choices,choices.indexOf(spec.source||'Current'),(_,source)=>{
  trace=null;s.fit[name]=source==='Current'?{}:{source};render();run()
 })
 for(let [k,t] of [['size','Size XYZ (%)'],['angles','Pitch / yaw / roll'],['shift','Local offset XYZ (cm)']])
  numbers(t,spec[k]||Array(3).fill(k==='size'?100:0),v=>{spec[k]=v;s.fit[name]=spec;run()})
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
   startOutline(spec.outline?spec:null);trace.auto=!!spec.originalPivot;render();run()
  })
 }else{
  label('Click to add, click an edge to insert, drag to adjust. Right-drag to orbit, Shift-drag to pan. Arrows nudge the selected point.')
  label('').id='pointCount'
  for(const group of [['Undo','Redo','Delete'],['Copy','Paste','Clear'],['Flip U','Flip V','Panel view']]){
   const row=document.createElement('div');row.className='row';controls.append(row)
   for(const cmd of group)button(row,cmd,()=>cutCommand(cmd))
  }
  numbers('Interior lining (cm, 0 disables)',[trace.thickness],([v])=>trace.thickness=v)
  numbers('Inward reach from hinge (cm)',[trace.depth||25],([v])=>trace.depth=v)

  button(controls,'Apply cut',()=>{
   if(trace.length<3)return status('Mark at least three points.')
   if(!busy)run(false,null,{action:'apply',part:name,auto:trace.auto,spec:{
    ...(spec.outline?spec:{}),outline:Array.from(trace),depth:trace.depth,thickness:trace.thickness,pivot:s.sockets[pivot].slice()}})

  },'gold')
  button(controls,'Cancel trace',()=>{trace=null;render();run()})
 }
 if(!trace)button(controls,'Reset panel',()=>{if(spec.originalPivot)s.sockets[pivot]=spec.originalPivot.slice();delete s.fit[name];trace=null;render();run()})
}
function scaleView(){return Math.min(canvas.clientWidth/730,canvas.clientHeight/520)*zoom}
let historyBack=[],historyNext=[],clipOutline,chosen=-1,panMode=false
let handles=[],projectCut,bodyCache,cutFaces=[],sampled=new Map()
function cutView(){
 yaw=part===6?Math.PI/2:[2,4].includes(part)?Math.PI:0
 pitch=part===5?Math.PI/2:0;zoom=1;panX=panY=0
}
function snapshot(){return {points:trace.map(p=>p.slice()),chosen}}
function remember(old=snapshot()){
 historyBack.push(old);if(historyBack.length>100)historyBack.shift()
 historyNext=[];updateCount()
}
function updateCount(){
 const count=$('#pointCount')
 if(count&&trace)count.textContent=trace.length+' / 128 points'+(chosen>=0?' | Selected '+(chosen+1):'')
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
  trace.splice(0,trace.length,...item.points);chosen=item.chosen
 }else if(cmd==='Paste'){
  if(!clipOutline)return status('Copy an outline first.')
  remember();trace.splice(0,trace.length,...clipOutline.map(p=>p.slice()));chosen=-1
 }else if(cmd==='Delete'){
  if(chosen<0)return status('Click a point to select it.')
  remember();trace.splice(chosen,1);chosen=Math.min(chosen,trace.length-1)
 }else if(cmd==='Clear'){
  if(trace.length){remember();trace.length=0;chosen=-1}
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
  const sign=[2,4,6].includes(part)?-1:1
  trace[chosen][0]+=delta[0]*sign*(e.shiftKey?1:.1)
  trace[chosen][1]+=delta[1]*(e.shiftKey?1:.1);draw()
 }
})
// Intersect an orthographic ray with a triangle mesh, keeping the nearest surface.
function hit(faces,x,y,i,j,k,sign){
 let best=-Infinity,result
 for(const [a,b,c] of faces){
  if(x<Math.min(a[i],b[i],c[i])||x>Math.max(a[i],b[i],c[i])||
     y<Math.min(a[j],b[j],c[j])||y>Math.max(a[j],b[j],c[j]))continue
  const u=b[i]-a[i],v=b[j]-a[j],r=c[i]-a[i],s=c[j]-a[j],det=u*s-v*r
  if(Math.abs(det)<1e-8)continue
  const p=((x-a[i])*s-(y-a[j])*r)/det,q=((y-a[j])*u-(x-a[i])*v)/det
  if(Math.min(p,q,1-p-q)<-1e-6)continue
  const z=a[k]+p*(b[k]-a[k])+q*(c[k]-a[k])
  if(sign*z>best){best=sign*z;result=z}
 }
 return result
}
function cutAxes(){return part===5?[0,1,2,1]:part===6?[1,2,0,-1]:[0,2,1,part%2?-1:1]}
function cutSurface(u,v){
 const [i,j,k,sign]=cutAxes(),key=[part,u,v].join(',')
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
 handles=trace.map(([u,v])=>proj(cutSurface(u,v)))
 path(handles,'#ffc45a26','#ffc45a')
 handles.forEach(([x,y],i)=>{
  ctx.beginPath();ctx.arc(x,y,i===chosen?6:4,0,7)
  ctx.fillStyle=i===chosen?'#70ffe9':'gold';ctx.fill();ctx.strokeStyle='#14202a';ctx.stroke()
 })
 updateCount()
}
function outlinePoint(e){
 const [i,j,k]=cutAxes(),x=e.offsetX,y=e.offsetY
 const z=hit(cutFaces.map(f=>f.map(projectCut)),x,y,0,1,2,-1)
 const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.sin(pitch),d=Math.cos(pitch)
 const U=(x-canvas.clientWidth/2-panX)/scaleView(),V=(canvas.clientHeight*.52+panY-y)/scaleView()
 const world=[U*a+V*b*c-30,-U*b+V*a*c,V*d+98],ray=[b*d,a*d,-c]
 const plane=state.settings.sockets[hinges[part]][k]
 if(z==null&&Math.abs(ray[k])<.04)return null
 const depth=z??((plane-world[k])/ray[k])
 return [world[i]+depth*ray[i],world[j]+depth*ray[j]]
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
let moveStart
canvas.oncontextmenu=e=>e.preventDefault()
canvas.onpointerdown=e=>{
 canvas.setPointerCapture(e.pointerId)
 panMode=e.button===1||e.shiftKey
 if(panMode||e.button===2||e.altKey){drag=[e.clientX,e.clientY];return}
 if(trace){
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
  if(tab===1)pick(i)
  placement=tab===5?hinges[part]:Object.keys(state.settings.sockets)[i]
 }else if(i>=0&&tab===2)pick(i)
}
canvas.onpointerup=canvas.onpointercancel=()=>{moveStart=null;corner=null;drag=null;if(placement){placement=null;render();run()}}
canvas.onpointermove=e=>{
 if(trace&&corner!=null&&corner>=0){const q=outlinePoint(e)
  if(q){if(moveStart){remember(moveStart);moveStart=null}trace[corner]=q;draw()}
  return}
 if(!drag)return
 let dx=e.clientX-drag[0],dy=drag[1]-e.clientY
 if(panMode){panX+=dx;panY-=dy}
 else if(placement){
  const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.sin(pitch)
  const v=state.settings.sockets[placement]
  ;[a*dx+b*c*dy,-b*dx+a*c*dy,Math.cos(pitch)*dy].forEach((x,i)=>v[i]+=x/scaleView())
 }else{yaw+=dx*.008;pitch=Math.max(-1.55,Math.min(1.57,pitch-dy*.008))}
 drag=[e.clientX,e.clientY];draw()
}
