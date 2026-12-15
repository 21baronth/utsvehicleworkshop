let layouts,donors,trace=null,placement=null
const hinges=['','socDoorLeft','socDoorRight','socDoorLeft_Rear','socDoorRight_Rear','socHood','socTrunkDoor']
const bayKeys=['socEngine','socAccum','socRadiator']
function frameUI(s){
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
 button(controls,s.named?'Named OBJ split on / wheels omitted':'Split named OBJ doors / omit wheels',()=>{s.named=!s.named;render();run()})
 if(s.named)button(controls,s.align?'Wheel alignment on / disable':'Align to named OBJ wheel centers',()=>{s.align=!s.align;render();run()})
 label(s.align&&s.named?'Wheel alignment overrides shell size on the imported body. Check collision and hinge clearance.':'Stock body dimensions before import scaling. Check fitted collision in Boxes. Check wheel and panel clearance.')
}
function fitUI(s){
 const name=parts[part],pivot=hinges[part],choices=['Current',...donors[name]]
 s.fit||={}
 let spec=s.fit[name]||{}
 select('Panel',labels.slice(1,7),part-1,i=>{part=i+1;trace=null;render();run()})
 select('Stock mesh',choices,choices.indexOf(spec.source||'Current'),(_,source)=>{
  trace=null;s.fit[name]=source==='Current'?{}:{source};render();run()
 })
 for(let [k,t] of [['size','Size XYZ (%)'],['angles','Pitch / yaw / roll'],['shift','Local offset XYZ (cm)']])
  numbers(t,spec[k]||Array(3).fill(k==='size'?100:0),v=>{spec[k]=v;s.fit[name]=spec;run()})
 numbers('Hinge XYZ (cm)',s.sockets[pivot],()=>run())
 if(!trace){
  markers=[[s.sockets[pivot],null,true]]
  label('Drag the gold hinge to move the panel. Use side and top views for precise placement.')
  button(controls,'Trace on imported body',()=>{
   if(!state.parts.Body)return status('Import a body first.')
   trace=[];yaw=part===6?-Math.PI/2:0;pitch=part===5?Math.PI/2:0;zoom=1;render();run()
  })
 }else{
  label('Click 3 to 32 points around a convex panel. Position the hinge before tracing.')
  numbers('Inward reach from hinge (cm)',[trace.depth||25],([v])=>trace.depth=v)
  button(controls,'Undo point',()=>{trace.pop();draw()})
  button(controls,'Finish outline',()=>{
   if(trace.length<3)return status('Mark at least three points.')
   s.fit[name]={outline:trace,depth:trace.depth??25,pivot:s.sockets[pivot].slice()};trace=null;render();run()
  },'gold')
  button(controls,'Cancel trace',()=>{trace=null;render();run()})
 }
 button(controls,'Reset panel',()=>{delete s.fit[name];trace=null;render();run()})
}
function scaleView(){return Math.min(canvas.clientWidth/730,canvas.clientHeight/520)*zoom}
canvas.onpointerdown=e=>{
 canvas.setPointerCapture(e.pointerId)
 if(trace){
  const x=(e.offsetX-canvas.clientWidth/2)/scaleView(),y=(canvas.clientHeight*.52-e.offsetY)/scaleView()
  if(trace.length<32)trace.push([part===6?x:x-30,part===5?y:y+98])
  draw();return
 }
 drag=[e.clientX,e.clientY]
 let i=projected.findIndex(([x,y])=>Math.hypot(x-e.offsetX,y-e.offsetY)<11)
 if(i>=0&&(tab===5||tab===1)){
  if(tab===1)pick(i)
  placement=tab===5?hinges[part]:Object.keys(state.settings.sockets)[i]
 }else if(i>=0&&tab===2)pick(i)
}
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null;if(placement){placement=null;render();run()}}
canvas.onpointermove=e=>{
 if(!drag)return
 let dx=e.clientX-drag[0],dy=drag[1]-e.clientY
 if(placement){
  const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.sin(pitch)
  const v=state.settings.sockets[placement]
  ;[a*dx+b*c*dy,-b*dx+a*c*dy,Math.cos(pitch)*dy].forEach((x,i)=>v[i]+=x/scaleView())
 }else{yaw+=dx*.008;pitch=Math.max(-1.55,Math.min(1.57,pitch-dy*.008))}
 drag=[e.clientX,e.clientY];draw()
}
