// Preview pose is intentionally separate from the saved project and worker state.
let contactNote='',travel={},customCollision={},automatic={},motionSpec={},animation=null
function pauseMotion(){
 if(animation!==null)cancelAnimationFrame(animation)
 animation=null
 const b=$('#cycle');if(b)b.textContent='Play cycle'
}
function setTravel(amount,playing=false){
 for(let key of Object.keys(motionSpec)){
  travel[key]=amount
  let slider=$('#swing'+key)
  if(slider){slider.value=amount;slider.nextElementSibling.textContent=Math.round(Math.abs(motionSpec[key][1])*amount/100)+'°'}
 }
 if(playing)drawInteractive()
 else draw()
}
let contacts={},contactIndex=0,fitNotes=[],cargoAlert=false
function crossings(){
 return Object.entries(contacts).flatMap(([key,rows])=>
  [...new Set(rows.map(([angle])=>angle))].sort((a,b)=>a-b).map(a=>[key,a]))
}
function nextCrossing(refresh=true){
 pauseMotion()
 const items=crossings()
 contactIndex=(contactIndex+1)%items.length
 const [key,degrees]=items[contactIndex]
 travel={[key]:degrees*100/Math.abs(motionSpec[key][1])}
 if(refresh)render()
}
function drawContacts(proj){
 if(tab!==6)return
 ctx.save()
 ctx.lineWidth=2
 for(const [key,rows] of Object.entries(contacts)){
  const current=(travel[key]||0)*Math.abs(motionSpec[key][1])/100
  for(const [degrees,point] of rows){
   const [x,y]=proj(point),hot=Math.abs(current-degrees)<=2
   ctx.beginPath();ctx.arc(x,y,hot?8:4,0,2*Math.PI)
   if(hot){ctx.fillStyle='#fc414d';ctx.fill()}
   ctx.strokeStyle=hot?'#fff':'#ffbf59';ctx.stroke()
  }
 }
 ctx.restore()
}
function motionSocket(key){return key==='Bedbox'?'socBedbox':hinges[parts.indexOf(key)]}
function motionLabel(key){
 if(key==='Bedbox')return 'Bedbox lid'
 if(key==='DoorTrunk'&&state.settings.dropGate)return 'Tailgate'
 return labels[parts.indexOf(key)]
}
function motionUI(){
 for(const [key,title] of [['Hood','Include hood'],['DoorTrunk','Include hatch / tailgate']]){
  const toggle=document.createElement('input')
  toggle.type='checkbox';toggle.checked=enabledPart(parts.indexOf(key))
  toggle.onchange=()=>{
   pauseMotion();travel[key]=0
   const off=new Set(state.settings.disabledPanels||[])
   if(toggle.checked)off.delete(key);else off.add(key)
   state.settings.disabledPanels=[...off]
   run()
  }
  label(' '+title).prepend(toggle)
 }
 label('Opening direction keeps the panel attached. Set individual doors in Frame.')
 for(const [key,title] of [['dropGate','Drop-down tailgate'],['rearHinges','Rear-hinged back doors']]){
  const input=document.createElement('input')
  input.type='checkbox';input.checked=!!state.settings[key]
  input.disabled=key==='dropGate'?!enabledPart(6):!(enabledPart(3)||enabledPart(4))
  input.onchange=()=>{
   input.checked=!!state.settings[key]
   if(busy)return status('Wait for the current preview to finish.')
   pauseMotion();run(false,null,null,false,null,null,key)
  }
  label(' '+title).prepend(input)
 }
 if(enabledPart(6))button(controls,'Refit hinge to open upward',()=>{
  if(busy)return status('Wait for the current preview to finish.')
  pauseMotion();preview.value='Full build'
  run(false,null,null,false,null,null,'dropGate',{liftHatch:true})
 })
 if(!motionSpec.Bedbox)label('Assign a separate Bedbox lid in Object Manager to add a second trunk door.')
 const toggle=document.createElement('input')
 toggle.type='checkbox';toggle.checked=state.settings.autoBacking!==false
 toggle.onchange=()=>{pauseMotion();state.settings.autoBacking=toggle.checked;run()}
 label(' Auto-back single-sided panels').prepend(toggle)
 for(const [key,title] of [['sealCuts','Seal cut edges'],['innerFaces','Back exposed cut faces']]){
  const box=document.createElement('input')
  box.type='checkbox';box.checked=state.settings[key]!==false
  box.onchange=()=>{pauseMotion();state.settings[key]=box.checked;run()}
  label(' '+title).prepend(box)
 }
 for(const note of fitNotes)label(note)
 if(cargoAlert)button(controls,'Review trunk lining',()=>{pauseMotion();openInterior('trunk')},'gold')
 label('Preview opening · closed meshes export')
 for(let [key,[axis,end]] of Object.entries(motionSpec)){
  let row=label(motionLabel(key)),slider=document.createElement('input'),read=document.createElement('output')
  row.className='swing';slider.id='swing'+key;slider.type='range';slider.min=0;slider.max=100
  slider.value=travel[key]||0
  read.textContent=Math.round(Math.abs(end)*slider.value/100)+'°'
  slider.oninput=()=>{pauseMotion();travel[key]=+slider.value;read.textContent=Math.round(Math.abs(end)*slider.value/100)+'°';viewportMotion.queue()}
  row.append(slider,read)
 }
 button(controls,'Open all',()=>{pauseMotion();setTravel(100)})
 button(controls,'Close all',()=>{pauseMotion();setTravel(0)})
 let play=button(controls,animation===null?'Play cycle':'Pause',()=>{
  if(animation!==null){pauseMotion();return}
  let start=performance.now()
  play.textContent='Pause'
  function tick(now){
   setTravel(50-50*Math.cos((now-start)*Math.PI/2000),true)
   animation=requestAnimationFrame(tick)
  }
  animation=requestAnimationFrame(tick)
 },'gold')
 play.id='cycle'
 button(controls,overlay?'Hide collision boxes':'Show collision boxes',()=>{overlay=!overlay;render()})
 button(controls,'Check body clearance',()=>{pauseMotion();preview.value='Full build';run(false,null,null,true)})
 if(contactNote)label(contactNote)
 const items=crossings()
 if(items.length){
  const [key,degrees]=items[contactIndex]
  button(controls,motionLabel(key)+' '+degrees+'° · Next ('+(contactIndex+1)+'/'+items.length+')',()=>nextCrossing(),'gold')
  label('Gold rings mark sampled crossings. Red marks contact near the current angle.')
 }
 label('Preview only. Open or close a custom trunk lid in game to save its position.')
}
let overlay=false
function hingeTransform(key){
 if(tab!==6||!travel[key]||!motionSpec[key])return v=>v
 const [axis,end]=motionSpec[key],a=end*travel[key]*Math.PI/18000,c=Math.cos(a),s=Math.sin(a)
 const [X,Y,Z]=state.settings.sockets[motionSocket(key)]
 return ([x,y,z])=>axis===1?[X+(x-X)*c-(y-Y)*s,Y+(x-X)*s+(y-Y)*c,z]:[X+(x-X)*c-(z-Z)*s,y,Z+(x-X)*s+(z-Z)*c]
}
function drawCollision(proj,path,poses){
 if(tab!==2&&!(tab===6&&overlay))return
 for(const [key,items] of Object.entries(customCollision)){
  const pivot=key==='Body'?[0,0,0]:state.settings.sockets[motionSocket(key)]
  for(const [color,vertices] of items){
   const pts=vertices.map(v=>{
    const p=v.map((x,i)=>x+pivot[i])
    return proj(poses[key]?poses[key](p):p)
   }).sort((a,b)=>a[0]-b[0]||a[1]-b[1])
   function side(points){
    const h=[]
    for(const p of points){
     while(h.length>1){
      const a=h.at(-2),b=h.at(-1)
      if((b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]))break
      h.pop()
     }
     h.push(p)
    }
    return h.slice(0,-1)
   }
   if(pts.length>2)path([...side(pts),...side(pts.reverse())],null,color)
  }
 }
 for(let [key,items] of Object.entries(automatic)){
  let pivot=key==='Body'?[0,0,0]:state.settings.sockets[motionSocket(key)]
  for(let [v,d,r] of items){
   const points=Array.from({length:8},(_,i)=>{
    const local=boxVertex(v,d,i,r).map((x,j)=>x+pivot[j])
    return proj(poses[key]?poses[key](local):local)
   })
   for(let i=0;i<8;i++)for(let j of [1,2,4])if(!(i&j))path([points[i],points[i+j]],null,'#54e2d5')
  }
 }
}
function boxVertex(v,dim,i,rotation=[0,0,0]){
 let [x,y,z]=dim.map((d,j)=>d*(i&1<<j?.5:-.5))
 const [p,a,r]=rotation.map(n=>n*Math.PI/180)
 ;[y,z]=[y*Math.cos(r)+z*Math.sin(r),-y*Math.sin(r)+z*Math.cos(r)]
 ;[x,z]=[x*Math.cos(p)-z*Math.sin(p),x*Math.sin(p)+z*Math.cos(p)]
 ;[x,y]=[x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a)]
 return [x+v[0],y+v[1],z+v[2]]
}
