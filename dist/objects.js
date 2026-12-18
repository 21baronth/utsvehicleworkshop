// Edit a worker snapshot. The live project only changes on successful Apply.
function openObjects({objects,pieces,faces,draft,labels}){
 dialog.classList.add('omDialog')
 dialog.addEventListener('close',()=>{dialog.classList.remove('omDialog');$('#modal').replaceChildren()},{once:true})
 modal(`<h2>Object Manager</h2><div id="om"><div>
 <input id="omFind" type="search" placeholder="Find object or assignment"><div id="omTree"></div></div>
 <div><canvas width="820" height="460"></canvas>
 <div class="tools"><label><input type="checkbox" id="omPiece"> Pick connected piece</label>
 <button id="omHide">Hide</button><button id="omOnly">Isolate</button><button id="omShow">Show all</button><button id="omReset">Reset view</button></div>
 Drag to orbit · Right drag to pan · Scroll to zoom · Ctrl or Shift to add</div>
 <div id="omCount"></div><div class="tools"><select id="omRole"></select><button id="omAssign" class="active">Assign</button>
 <button id="omLock">Lock</button><button id="omUnlock">Unlock</button><button id="omAuto">Re-detect unlocked</button></div>
 <div>Hidden objects still export. Fixed objects stay on the body.</div>
 <div><div id="omNote"></div><div class="tools"><button id="omApply" class="gold">Apply objects</button><button id="omCancel">Cancel</button></div></div></div>`)
 const canvas=$('#om canvas'),ctx=canvas.getContext('2d'),tree=$('#omTree'),role=$('#omRole')
 const owners=new Map(),lines=[],hidden=new Set(),locked=new Set(draft.locks),selected=new Set()
 for(const [key,name] of Object.entries(labels))role.add(new Option(name,key))
 const effective=i=>draft.roles[i]||pieces[i].auto
 function line(parent,name,ids){
  const btn=button(parent,name,e=>pick(ids,e)),detail=document.createElement('small')
  btn.append(detail);lines.push({name,btn,detail,ids})
  return btn
 }
 for(const obj of objects){
  const group=document.createElement('div');tree.append(group)
  const btn=line(group,obj.name,obj.ids)
  let sub
  if(obj.ids.length>1){
   sub=document.createElement('details')
   sub.innerHTML='<summary>'+obj.ids.length+' connected pieces</summary>';group.append(sub)
  }
  obj.ids.forEach((id,j)=>owners.set(id,{obj,btn,sub,child:sub&&line(sub,'Piece '+(j+1),[id])}))
 }
 let yaw=.56,pitch=.34,scale=1.15,dx=0,dy=0,project,drag,visible
 const motion=motionFrames(drawObjects)
 dialog.addEventListener('close',motion.cancel,{once:true})
 function reset(){yaw=.56;pitch=.34;scale=1.15;dx=dy=0;drawObjects()}
 function drawObjects(fast=false){
  if(!fast)motion.cancel()
  const c=Math.cos(yaw),s=Math.sin(yaw),a=Math.cos(pitch),b=Math.sin(pitch)
  project=([x,y,z])=>[410+dx+viewSign()*scale*(c*x-s*y),230+dy-scale*(a*z+b*(s*x+c*y)),a*(s*x+c*y)-b*z]
  const color=i=>selected.has(i)?'#56f4bf':({Body:'#da9852',Exclude:'#5a5963',Interior:'#ab97c9',Trim:'#b7bfc5',Wheel:'#606e78',Windshield:'#7bd4e0'})[effective(i)]||'#58a3ce'
  ctx.clearRect(0,0,820,460)
  visible??=faces.filter(([i])=>!hidden.has(i)).map(([i,t])=>[color(i),t])
  solid(820,460,scale,project,{},visible,ctx,fast,[dx,dy,yaw,pitch])
 }
 function refresh(){
  const query=$('#omFind').value.toLowerCase()
  for(const {name,btn,detail,ids} of lines){
   const names=new Set(ids.map(effective)),n=ids.filter(i=>selected.has(i)).length
   const text=names.size===1?labels[effective(ids[0])]:'Mixed'
   detail.textContent=[text,ids.reduce((v,i)=>v+pieces[i].count,0)+' tris',ids.some(i=>locked.has(i))?'Locked':'',ids.some(i=>hidden.has(i))?'Hidden':'',n&&n<ids.length?'Partial':''].filter(Boolean).join(' · ')
   btn.classList.toggle('active',!!n)
   if(btn.parentNode.parentNode===tree)btn.parentNode.hidden=![name,...Array.from(names,k=>labels[k])].join(' ').toLowerCase().includes(query)
  }
  $('#omCount').textContent=selected.size+' / '+owners.size+' pieces selected · '+[...selected].reduce((v,i)=>v+pieces[i].count,0)+' triangles'
  for(const id of ['omAssign','omHide','omOnly','omLock','omUnlock'])$('#'+id).disabled=!selected.size
  visible=null
  drawObjects()
 }
 function pick(ids,e){
  const add=e.ctrlKey||e.shiftKey||e.metaKey,remove=add&&ids.every(i=>selected.has(i))
  if(!add)selected.clear()
  for(const i of ids)remove?selected.delete(i):selected.add(i)
  if(selected.size)role.value=effective(selected.values().next().value)
  $('#omNote').textContent='';refresh()
 }
 function hit(x,y,e){
  let best=Infinity,id
  for(const [i,tri] of faces){
   if(hidden.has(i))continue
   const [p,q,r]=tri.map(project),u=q[0]-p[0],v=q[1]-p[1],w=r[0]-p[0],h=r[1]-p[1],d=u*h-v*w
   if(!d)continue
   const a=((x-p[0])*h-(y-p[1])*w)/d,b=((y-p[1])*u-(x-p[0])*v)/d
   if(a<0||b<0||a+b>1)continue
   const z=p[2]*(1-a-b)+a*q[2]+b*r[2]
   if(z<=best){best=z;id=i}
  }
  if(id===undefined)return pick([],e)
  const {obj,btn,child,sub}=owners.get(id),piece=$('#omPiece').checked&&child
  $('#omFind').value=''
  if(piece)sub.open=true
  pick(piece?[id]:obj.ids,e)
  ;(piece||btn).scrollIntoView({block:'nearest'})
 }
 canvas.oncontextmenu=e=>e.preventDefault()
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,yaw,pitch,dx,dy,pan:e.button!==0}}
 canvas.onpointermove=e=>{
  if(!drag)return
  const x=e.clientX-drag.x,y=e.clientY-drag.y
  if(Math.hypot(x,y)<3&&!drag.moved)return
  drag.moved=true
  if(drag.pan){dx=drag.dx+x*820/canvas.clientWidth;dy=drag.dy+y*460/canvas.clientHeight}
  else{yaw=drag.yaw+viewSign()*x*.01;pitch=drag.pitch+y*.01}
  motion.queue()
 }
 canvas.onpointerup=e=>{
  if(drag&&!drag.moved&&!drag.pan)hit(e.offsetX*820/canvas.clientWidth,e.offsetY*460/canvas.clientHeight,e)
  drag=null
 }
 canvas.onpointercancel=()=>drag=null
 canvas.onwheel=e=>{e.preventDefault();scale=Math.max(.2,Math.min(25,scale*Math.exp(-e.deltaY*.001)));motion.queue()}
 $('#omFind').oninput=refresh
 $('#omReset').onclick=reset
 $('#omHide').onclick=()=>{selected.forEach(i=>hidden.add(i));selected.clear();refresh()}
 $('#omOnly').onclick=()=>{hidden.clear();for(const i of owners.keys())if(!selected.has(i))hidden.add(i);refresh()}
 $('#omShow').onclick=()=>{hidden.clear();refresh()}
 $('#omLock').onclick=()=>{for(const i of selected){draft.roles[i]=effective(i);locked.add(i)}refresh()}
 $('#omUnlock').onclick=()=>{selected.forEach(i=>locked.delete(i));refresh()}
 $('#omAuto').onclick=()=>{for(const i in draft.roles)if(!locked.has(i))delete draft.roles[i];refresh()}
 $('#omAssign').onclick=()=>{
  $('#omNote').textContent=[...selected].some(i=>locked.has(i))?'Locked pieces kept their assignments.':''
  for(const i of selected)if(!locked.has(i))draft.roles[i]=role.value
  refresh()
 }
 $('#omApply').onclick=()=>{
  if(busy)return
  draft.locks=[...locked];$('#omApply').disabled=true
  run(false,null,null,false,null,draft)
 }
 $('#omCancel').onclick=()=>dialog.close()
 refresh()
}
