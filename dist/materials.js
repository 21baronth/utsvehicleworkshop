// Material edits stay in the dialog until Apply. Stable source face indices
// keep overrides attached when a panel is separated or the model is refitted.
let materialNotes=[]
function readMaps(files){
 if(!files.length)return Promise.resolve([])
 return new Promise((resolve,reject)=>{
  const w=new Worker('./worker.js?v=0.30.0')
  w.onerror=e=>{w.terminate();reject(Error(e.message))}
  w.onmessage=({data})=>{w.terminate();data.error?reject(Error(data.error)):resolve(data.entries)}
  w.postMessage({companions:files})
 })
}
function requestMaterials(key,draft){
 if(busy)return status('Wait for the current preview to finish.')
 run(false,null,null,false,null,null,null,{materialPart:key,materialDraft:draft})
}
function openMaterials(key,{faces,objects,options,colors,notes,links,issues},working){
 const item=state.parts[key],draft=structuredClone(working||item.materials||{})
 dialog.classList.add('omDialog')
 if(!dialog.open)dialog.addEventListener('close',()=>{dialog.classList.remove('omDialog');$('#modal').replaceChildren()},{once:true})
 modal('<h2>Material Manager</h2><div id="mm"><div><canvas width="840" height="490"></canvas><p>Click a surface · Shift to toggle · Drag to orbit · Right drag to pan · Scroll to zoom</p><div id="mmCheck"></div></div><div id="mmEdit"><div id="mmPick"></div><label>Pick by<select id="mmScope"><option value="slots">Source material</option><option value="objects">Object</option><option value="faces">Face</option></select></label><select id="mmList"></select><label>Assign<select id="mmMode"></select></label><button id="mmSet">Assign to selection</button><button id="mmMaps">Add MTL, images or ZIP</button><div id="mmColors"></div><p>Enable a color to replace automatic maps in that region. Face assignments override objects, then source materials.</p><button id="mmApply" class="gold">Apply materials</button><button id="mmCancel">Cancel</button></div></div>')
 const c=$('#mm canvas'),g=c.getContext('2d'),scope=$('#mmScope'),list=$('#mmList'),mode=$('#mmMode')
 for(const [value,name] of Object.entries(options))mode.add(new Option(name,value))
 const groups={slots:new Map(),objects:new Map(),faces:new Map()}
 faces.forEach(([o,m],i)=>{for(let [k,v] of [['objects',o],['slots',m]]){if(!groups[k].has(v))groups[k].set(v,[]);groups[k].get(v).push(i)}})
 const selected=new Set()
 let az=-.64,el=.38,zoom=1,dx=0,dy=0,drag,projected
 function id(i){return scope.value==='faces'?String(i):faces[i][scope.value==='objects'?0:1]}
 const motion=motionFrames(drawMesh)
 dialog.addEventListener('close',motion.cancel,{once:true})
 let movingFaces
 function drawMesh(fast=false){
  const a=Math.cos(az),b=Math.sin(az),e=Math.cos(el),f=Math.sin(el)
  const project=([x,y,z])=>[420+dx+viewSign()*zoom*600*(a*x-b*y),245+dy-zoom*600*(e*z+f*(b*x+a*y)),e*(b*x+a*y)-f*z]
  if(fast){
   // Skip the per-face sort and thousands of canvas paths during camera input.
   movingFaces??=faces.map(([o,m,t],i)=>{
    const entry=draft.faces?.[i]||draft.objects?.[o]||draft.slots?.[m]||''
    const region=entry.slice(6)
    const color=selected.has(i)?'#51e1bf':entry.startsWith('color:')?(draft.colors?.[region]||colors[region]):entry?'#b17b45':'#72828a'
    return [color,t]
   })
   projected=null
   g.clearRect(0,0,c.width,c.height)
   solid(c.width,c.height,zoom*600,project,{},movingFaces,g,true,[dx,dy,az,el])
   return
  }
  motion.cancel()
  movingFaces=null
  projected=faces.map(([o,m,t],i)=>{
   const p=t.map(project)
   return [p[0][2]+p[1][2]+p[2][2],i,p]
  }).sort((a,b)=>b[0]-a[0])
  g.clearRect(0,0,c.width,c.height)
  for(const [,i,[p,q,r]] of projected){
   const [o,m]=faces[i],active=selected.has(i)
   const entry=draft.faces?.[i]||draft.objects?.[o]||draft.slots?.[m]||''
   const region=entry.slice(6)
   const shade=78+Math.floor(32*Math.abs(Math.sin(p[2]+q[2]+r[2])))
   g.fillStyle=active?'#51e1bf':entry.startsWith('color:')?(draft.colors?.[region]||colors[region]):entry?'#b17b45':'rgb('+shade+','+(shade+16)+','+(shade+22)+')'
   g.strokeStyle=active?'#22786e':'#243037';g.lineWidth=.6
   g.beginPath();g.moveTo(...p);g.lineTo(...q);g.lineTo(...r);g.closePath();g.fill();g.stroke()
  }
 }
 function refresh(){
  const i=selected.values().next().value
  let count=selected.size+' / '+faces.length+' faces'
  if(i!=null){
   const [o,m]=faces[i]
   list.value=id(i)
   mode.value=draft[scope.value]?.[id(i)]||''
   count+=' · '+objects[o]+' / '+m+' · '+(options[draft.faces?.[i]||draft.objects?.[o]||draft.slots?.[m]]||links[m]||'Automatic')
  }
  $('#mmPick').textContent=count
  $('#mmSet').disabled=!selected.size
  drawMesh()
 }
 function pick(ids,add=false){
  if(!add)selected.clear()
  const remove=add&&ids.every(i=>selected.has(i))
  for(const i of ids)remove?selected.delete(i):selected.add(i)
  refresh()
 }
 function scopeChange(){
  list.replaceChildren()
  list.hidden=scope.value==='faces'
  for(const [v,ids] of groups[scope.value])list.add(new Option((scope.value==='objects'?objects[v]:v)+' · '+ids.length,v))
  pick(groups[scope.value].get(list.value)||[])
 }
 list.onchange=()=>pick(groups[scope.value].get(list.value))
 scope.onchange=scopeChange
 c.oncontextmenu=e=>e.preventDefault()
 c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,az,el,dx,dy,e.button]}
 c.onpointermove=e=>{
  if(!drag)return
  const x=e.clientX-drag[0],y=e.clientY-drag[1]
  if(drag[6]){dx=drag[4]+x*c.width/c.clientWidth;dy=drag[5]+y*c.height/c.clientHeight}
  else{az=drag[2]+viewSign()*x*.009;el=drag[3]+y*.009}
  motion.queue()
 }
 c.onpointercancel=()=>{drag=null}
 c.onpointerup=e=>{
  const d=drag;drag=null
  if(!d||d[6]||Math.hypot(e.clientX-d[0],e.clientY-d[1])>4)return
  if(!projected)drawMesh()
  const x=e.offsetX*c.width/c.clientWidth,y=e.offsetY*c.height/c.clientHeight
  let closest=Infinity,hit
  for(const [,i,[[a,b,z],[u,v,w],[s,t,h]]] of projected){
   const det=(u-a)*(t-b)-(v-b)*(s-a)
   if(Math.abs(det)<1e-7)continue
   const l=((x-a)*(t-b)-(y-b)*(s-a))/det,r=((y-b)*(u-a)-(x-a)*(v-b))/det
   const depth=z+l*(w-z)+r*(h-z)
   if(l>=0&&r>=0&&l+r<=1&&depth<closest){closest=depth;hit=i}
  }
  if(hit!=null)pick(groups[scope.value].get(id(hit))||[hit],e.ctrlKey||e.shiftKey)
 }
 c.onwheel=e=>{e.preventDefault();zoom=Math.min(12,Math.max(.2,zoom*Math.exp(-e.deltaY*.001)));motion.queue()}
 $('#mmSet').onclick=()=>{
  const assignments=new Map(Object.entries(draft[scope.value]||{}))
  for(const i of selected)mode.value?assignments.set(id(i),mode.value):assignments.delete(id(i))
  draft[scope.value]=Object.fromEntries(assignments)
  refresh()
 }
 for(const [name,initial] of Object.entries(colors)){
  const row=label(name,$('#mmColors')),check=document.createElement('input'),color=document.createElement('input')
  check.type='checkbox';check.checked=!!draft.colors?.[name]
  color.type='color';color.value=draft.colors?.[name]||initial
  row.prepend(check);row.append(color)
  check.onchange=()=>{draft.colors??={};if(check.checked)draft.colors[name]=color.value;else delete draft.colors[name];drawMesh()}
  color.oninput=()=>{check.checked=true;check.onchange()}
 }
 const tests=$('#mmCheck')
 for(const n of notes)label(n,tests)
 for(const [name,ids] of Object.entries(issues))button(tests,name+' · '+ids.length,()=>{scope.value='faces';scopeChange();pick(ids)})
 if(!tests.childElementCount)label('No missing maps, UV or winding warnings detected.',tests)
 $('#mmCancel').onclick=()=>dialog.close()
 $('#mmMaps').onclick=()=>file('.mtl,.png,.jpg,.jpeg,.zip',async files=>{
  try{
   const incoming=await readMaps(files)
   draft.files=Array.from(new Map([...(draft.files||[]),...incoming]))
   requestMaterials(key,draft)
  }catch(e){label(e.message,tests)}
 },true)
 $('#mmApply').onclick=()=>{item.materials=draft;dialog.close();render();run()}
 scopeChange()
}
