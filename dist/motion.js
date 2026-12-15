// Preview pose is intentionally separate from the saved project and worker state.
let contactNote='',travel={},customCollision={},automatic={},motionSpec={},animation=null
function pauseMotion(){
 if(animation!==null)cancelAnimationFrame(animation)
 animation=null
 const b=$('#cycle');if(b)b.textContent='Play cycle'
}
function setTravel(amount){
 for(let key of Object.keys(motionSpec)){
  travel[key]=amount
  let slider=$('#swing'+key)
  if(slider){slider.value=amount;slider.nextElementSibling.textContent=Math.round(Math.abs(motionSpec[key][1])*amount/100)+'°'}
 }
 draw()
}
function motionUI(){
 label('Preview opening · closed meshes export')
 for(let [key,[axis,end]] of Object.entries(motionSpec)){
  let row=label(labels[parts.indexOf(key)]),slider=document.createElement('input'),read=document.createElement('output')
  row.className='swing';slider.id='swing'+key;slider.type='range';slider.min=0;slider.max=100
  slider.value=travel[key]||0
  read.textContent=Math.round(Math.abs(end)*slider.value/100)+'°'
  slider.oninput=()=>{pauseMotion();travel[key]=+slider.value;read.textContent=Math.round(Math.abs(end)*slider.value/100)+'°';draw()}
  row.append(slider,read)
 }
 button(controls,'Open all',()=>{pauseMotion();setTravel(100)})
 button(controls,'Close all',()=>{pauseMotion();setTravel(0)})
 let play=button(controls,animation===null?'Play cycle':'Pause',()=>{
  if(animation!==null){pauseMotion();return}
  let start=performance.now()
  play.textContent='Pause'
  function tick(now){
   setTravel(50-50*Math.cos((now-start)*Math.PI/2000))
   animation=requestAnimationFrame(tick)
  }
  animation=requestAnimationFrame(tick)
 },'gold')
 play.id='cycle'
 button(controls,overlay?'Hide collision boxes':'Show collision boxes',()=>{overlay=!overlay;render()})
 button(controls,'Check body clearance',()=>{pauseMotion();run(false,null,null,true)})
 if(contactNote)label(contactNote)
 label('Preview only. Panels reload closed in game.')
}
let overlay=false
function hingeTransform(key){
 if(tab!==6||!travel[key]||!motionSpec[key])return v=>v
 const [axis,end]=motionSpec[key],a=end*travel[key]*Math.PI/18000,c=Math.cos(a),s=Math.sin(a)
 const [X,Y,Z]=state.settings.sockets[hinges[parts.indexOf(key)]]
 return ([x,y,z])=>axis===1?[X+(x-X)*c-(y-Y)*s,Y+(x-X)*s+(y-Y)*c,z]:[X+(x-X)*c-(z-Z)*s,y,Z+(x-X)*s+(z-Z)*c]
}
function drawCollision(proj,path,poses){
 if(tab!==2&&!(tab===6&&overlay))return
 for(const [key,items] of Object.entries(customCollision)){
  const pivot=key==='Body'?[0,0,0]:state.settings.sockets[hinges[parts.indexOf(key)]]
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
  let pivot=key==='Body'?[0,0,0]:state.settings.sockets[hinges[parts.indexOf(key)]]
  for(let [v,d] of items){
   const points=Array.from({length:8},(_,i)=>{
    const local=v.map((x,j)=>x+pivot[j]+d[j]*(i&1<<j?.5:-.5))
    return proj(poses[key]?poses[key](local):local)
   })
   for(let i=0;i<8;i++)for(let j of [1,2,4])if(!(i&j))path([points[i],points[i+j]],null,'#54e2d5')
  }
 }
}
function boxVertex(v,dim,i,rotation=[0,0,0]){
 let [x,y,z]=dim.map((d,j)=>d*(i&1<<j?.5:-.5))
 const [p,a,r]=rotation.map(n=>n*Math.PI/180)
 ;[x,z]=[x*Math.cos(p)-z*Math.sin(p),x*Math.sin(p)+z*Math.cos(p)]
 ;[x,y]=[x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a)]
 ;[y,z]=[y*Math.cos(r)+z*Math.sin(r),-y*Math.sin(r)+z*Math.cos(r)]
 return [x+v[0],y+v[1],z+v[2]]
}
