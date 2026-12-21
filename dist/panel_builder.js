// The worker owns the transaction and geometry. Camera motion stays on the UI thread.
let receiveBuilder=()=>{},builderSerial=0
$('#panelLaunch').onclick=()=>{
 if(trace)return status('Finish the cut first.')
 if(busy||!worker||!assets.stock||!state.settings.sockets)return status('Load the original PAK and wait for the preview.')
 pauseMotion()
 const id='builder-'+(++builderSerial)
 const root=modal(`<div id="pb"><h2>Panel Builder</h2>
 <div class="pbMain"><div class="pbView">
 <div class="pbRow"><button data-cmd="undo">Undo</button><button data-cmd="redo">Redo</button>
 <button id="pbHome">3D</button><button id="pbTop">Top</button><button id="pbRear">Rear</button>
 <label><input type="checkbox" id="pbBody">Hide moving parts</label>
 <label>Snap <select id="pbSnap"><option>Auto</option><option>Vertex</option><option>Edge</option><option>Surface</option></select></label></div>
 <canvas width="920" height="570" tabindex="0" aria-label="Panel geometry viewport"></canvas>
 <div id="pbNote" role="status">Loading geometry…</div>
 <small>Click to add · Drag a point to move · Drag to orbit · Right drag to pan · Scroll to zoom</small>
 <div class="pbRow"><button data-cmd="find">Find openings</button><select id="pbLoops" aria-label="Boundary perimeter"></select>
 <button id="pbFrame">Frame</button><button data-cmd="fill">Fill selected</button></div>
 <small>Check windows and wheel arches before filling. Only closed, simple loops are listed.</small>
 </div><div class="pbSide">
 <div class="pbRow"><select id="pbList" aria-label="Panels"></select><button data-cmd="new">+ New</button><button data-cmd="delete">Delete</button></div>
 <div class="pbRow"><button data-cmd="copy">Copy</button><button data-cmd="paste">Paste</button><button data-cmd="duplicate">Duplicate</button><button data-cmd="mirror">Mirror</button></div>
 <label>Panel name<input id="pbName" data-key="name" maxlength="64"></label>
 <div class="pbRow"><label>Mode<select data-key="mode"></select></label><label>Attach to<select data-key="owner"></select></label></div>
 <div class="pbRow"><label><input type="checkbox" data-key="visible">Include in preview and PAK</label>
 <label><input type="checkbox" data-key="collision">Collision</label></div>
 <h4>Points · X / Y / Z in cm</h4>
 <div class="pbRow"><select id="pbPoints" aria-label="Selected point"></select><button data-cmd="remove">Remove point</button></div>
 <div class="pbRow" id="pbXYZ"></div>
 <div class="pbRow"><button id="pbSet">Move point</button><button id="pbAdd">Add XYZ</button></div>
 <h4>Geometry</h4><div class="pbRow" id="pbDimensions"></div>
 <div class="pbRow"><label><input type="checkbox" data-key="double">Double-sided</label>
 <label><input type="checkbox" data-key="flip">Flip faces</label>
 <label><input type="checkbox" data-key="cap">End cap</label></div>
 <h4>Finish</h4><label>Material<select data-key="material"></select></label>
 <div id="pbUV"><small>Automatic UV projection · tile 0 fits the panel</small>
 <div class="pbRow" id="pbMapping"></div></div>
 </div></div>
 <div class="pbRow pbFooter"><small id="pbStats"></small><button id="pbCancel">Cancel</button><button class="gold" data-cmd="apply">Apply panels</button></div></div>`)
 const q=s=>root.querySelector(s),all=s=>root.querySelectorAll(s)
 const cv=q('canvas'),ctx=cv.getContext('2d'),note=q('#pbNote')
 const inputs=(selector,names)=>Object.entries(names).map(([key,label])=>{
  const field=document.createElement('label'),input=document.createElement('input')
  field.append(label,input);q(selector).append(field)
  input.type='number';input.step='any'
  if(selector!=='#pbXYZ')input.dataset.key=key
  return input
 })
 const xyz=inputs('#pbXYZ',{x:'X',y:'Y',z:'Z'})
 inputs('#pbDimensions',{thickness:'Thickness',depth:'Depth',reach:'Reach'})
 inputs('#pbMapping',{tile:'Tile cm',angle:'Angle °',u:'U offset',v:'V offset'})
 const field=k=>q('[data-key="'+k+'"]'),cmd=k=>q('[data-cmd="'+k+'"]')
 let current,base,scene,drag,project,scale,axes,center,home,origin,zoom,dx,dy,yaw,pitch,saving=false,boundaries=[]
 const motion=motionFrames(draw)
 function send(op,params={}){
  if(saving||!dialog.open)return
  if(op==='apply'){saving=true;cmd('apply').disabled=true}
  worker.postMessage({cutId:id,previewCut:{builder:{op,...params}}})
 }
 function options(el,items,selected){
  el.replaceChildren(...items.map((v,i)=>Array.isArray(v)?new Option(v[1],v[0]):new Option(v,i)))
  el.selectedIndex=selected
 }
 function frame(points,reset=false){
  const lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
  for(const t of points)for(const p of t)for(let i=0;i<3;i++){
   lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i])
  }
  center=lo.map((x,i)=>(x+hi[i])/2)
  zoom=620/Math.max(5,...hi.map((x,i)=>x-lo[i]))
  if(reset){home={center,zoom};yaw=-.72;pitch=.43}
  dx=dy=0
 }
 function camera(y,t){({center,zoom}=home);yaw=y;pitch=t;dx=dy=0;draw()}
 function rebuild(){
  scene=[]
  for(const [part,faces] of Object.entries(base)){
   if(q('#pbBody').checked&&part!=='Body')continue
   const color=part==='Body'?'#71838c':'#987d5e'
   for(const t of faces)scene.push([color,t])
  }
  for(const t of current.overlay)scene.push(t)
  draw()
 }
 function draw(fast=false){
  if(!current)return
  if(!fast)motion.cancel()
  const c=Math.cos(yaw),s=Math.sin(yaw),a=Math.cos(pitch),b=Math.sin(pitch),sign=viewSign()
  axes=[[sign*c,-sign*s,0],[-b*s,-b*c,-a],[a*s,a*c,-b]]
  scale=zoom
  const dot=(v,p)=>v[0]*p[0]+v[1]*p[1]+v[2]*p[2]
  origin=[460+dx-scale*dot(axes[0],center),285+dy-scale*dot(axes[1],center)]
  project=p=>[origin[0]+scale*dot(axes[0],p),origin[1]+scale*dot(axes[1],p),dot(axes[2],p)]
  ctx.clearRect(0,0,920,570)
  solid(920,570,scale,project,{},scene,ctx,fast,[...origin,yaw,pitch])
  function line(pts,col,close){
   if(!pts.length)return
   ctx.beginPath()
   pts.forEach((p,i)=>{let [x,y]=project(p);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)})
   if(close)ctx.closePath()
   ctx.strokeStyle=col;ctx.lineWidth=2;ctx.stroke()
  }
  const pts=current.panel.points
  if(!fast)for(const loop of boundaries)line(loop,'#62bdd657',true)
  line(current.opening,'#51d9ff',true)
  if(current.panel.mode==='Bridge edges'){line(pts.slice(0,2),'#ffc15e');line(pts.slice(2),'#ffc15e')}
  else line(pts,'#ffc15e',pts.length>2)
  pts.forEach((p,i)=>{
   let [x,y]=project(p)
   if(drag?.handle===i&&drag.moved){x=drag.u;y=drag.v}
   ctx.fillStyle=i===current.point?'#89fff3':'#ffd164'
   ctx.beginPath();ctx.arc(x,y,5,0,2*Math.PI);ctx.fill()
   ctx.font='bold 13px sans-serif';ctx.fillText(i+1,x+7,y-6)
  })
 }
 function show(data){
  current=data
  if(data.boundaries)boundaries=data.boundaries
  if(!data.opening.length)boundaries=[]
  cmd('find').textContent=boundaries.length?'Stop finding':'Find openings'
  const p=data.panel
  if(data.base){
   base=data.base;frame(base.Body,true)
   options(field('owner'),Object.entries(data.owners),0)
   for(const [key,list] of [['mode',data.modes],['material',data.materials]])options(field(key),list.map(x=>[x,x]),0)
  }
  options(q('#pbList'),data.names,data.index)
  options(q('#pbPoints'),p.points.map((v,i)=>'Point '+(i+1)),data.point)
  options(q('#pbLoops'),data.openings,data.loop)
  for(const el of all('[data-key]')){
   const k=el.dataset.key
   if(el.type==='checkbox')el.checked=p[k]
   else if(document.activeElement!==el||el.tagName==='SELECT')el.value=p[k]
  }
  const solidMode=['Box','Extrude'].includes(p.mode)
  for(const k of ['depth','cap'])field(k).parentElement.hidden=!solidMode
  field('reach').parentElement.hidden=p.mode!=='Follow surface'
  q('#pbUV').hidden=['Lining','Metal','Paint'].includes(p.material)
  if(data.point>=0)xyz.forEach((el,i)=>el.value=+p.points[data.point][i].toFixed(5))
  q('#pbSet').disabled=cmd('remove').disabled=data.point<0
  cmd('fill').disabled=q('#pbLoops').disabled=!data.opening.length
  q('#pbFrame').disabled=!data.opening.length&&!p.points.length
  for(const k of ['undo','redo','paste'])cmd(k).disabled=!data[k]
  cmd('apply').disabled=data.invalid||saving
  note.textContent=data.message
  note.classList.toggle('pbError',data.invalid)
  q('#pbStats').textContent=p.points.length+' points · '+data.overlay.length+' preview triangles'
  rebuild()
 }
 receiveBuilder=({cutId,error,highlight:data})=>{
  if(cutId!==id||!dialog.open)return
  if(error){note.textContent=error.split('ValueError: ').pop();note.classList.add('pbError');saving=false;cmd('apply').disabled=!!current?.invalid;return}
  if(data.saved){
   const s=state.settings
   if(data.review.length&&!confirm('Move the previous collision edits for '+data.review.join(', ')+' to Review previous so the new geometry can use its fitted collision?')){
    saving=false;cmd('apply').disabled=false;return
   }
   checkpoint()
   for(const k of data.review){(s.previousCollision??={})[k]=s.collisionParts[k];delete s.collisionParts[k]}
   s.builtPanels=data.saved;forgetFit();dialog.close();render();run();return
  }
  if(data.panel)show(data)
 }
 for(const el of all('[data-key]'))el.onchange=()=>{
  const key=el.dataset.key,val=el.type==='checkbox'?el.checked:el.type==='number'?Number(el.value):el.value.trim()||'Panel'
  send('set',{values:{[key]:val}})
 }
 for(const el of all('[data-cmd]'))el.onclick=()=>send(el.dataset.cmd)
 for(const [s,op] of [['#pbList','select'],['#pbPoints','point'],['#pbLoops','loop']])q(s).onchange=e=>send(op,{index:e.target.selectedIndex})
 q('#pbSet').onclick=()=>send('xyz',{xyz:xyz.map(e=>+e.value),index:current.point})
 q('#pbAdd').onclick=()=>send('xyz',{xyz:xyz.map(e=>+e.value)})
 q('#pbCancel').onclick=()=>dialog.close()
 q('#pbHome').onclick=()=>camera(-.72,.43)
 q('#pbTop').onclick=()=>camera(0,Math.PI/2)
 q('#pbRear').onclick=()=>camera(Math.PI/2,0)
 q('#pbBody').onchange=rebuild
 q('#pbFrame').onclick=()=>{frame([current.opening.length?current.opening:current.panel.points]);draw()}
 const coords=e=>{const b=cv.getBoundingClientRect();return [(e.clientX-b.left)*920/b.width,(e.clientY-b.top)*570/b.height]}
 cv.oncontextmenu=e=>e.preventDefault()
 cv.onpointerdown=e=>{
  if(!current)return
  cv.focus({preventScroll:true})
  cv.setPointerCapture(e.pointerId)
  const [x,y]=coords(e)
  const handle=e.button===0?current.panel.points.findIndex(p=>{const [u,v]=project(p);return Math.hypot(u-x,v-y)<10}):-1
  drag={x,y,yaw,pitch,dx,dy,handle,pan:e.button!==0}
 }
 cv.onpointermove=e=>{
  if(!drag)return
  const [u,v]=coords(e),x=u-drag.x,y=v-drag.y
  if(!drag.moved&&Math.hypot(x,y)<3)return
  Object.assign(drag,{moved:true,u,v})
  if(drag.pan){dx=drag.dx+x;dy=drag.dy+y}
  else if(drag.handle<0){yaw=drag.yaw+viewSign()*x*.01;pitch=drag.pitch+y*.01}
  motion.queue()
 }
 cv.onpointerup=e=>{
  if(!drag)return
  const {handle,pan,moved}=drag;drag=null
  if(pan||moved&&handle<0)return
  if(handle>=0&&!moved)return send('point',{index:handle})
  const xy=coords(e).map((v,i)=>(v-origin[i])/scale)
  send('pick',{index:handle,xy,axes,scale,snap:q('#pbSnap').value,bodyOnly:q('#pbBody').checked})
  draw()
 }
 cv.onpointercancel=()=>{drag=null;draw()}
 cv.onwheel=e=>{e.preventDefault();zoom=Math.max(.02,Math.min(200,zoom*Math.exp(-e.deltaY*.001)));motion.queue()}
 root.onkeydown=e=>{
  if(e.target.tagName==='INPUT'&&e.target.type!=='checkbox')return
  const key=e.key.toLowerCase()
  const op=(e.ctrlKey||e.metaKey)?({c:'copy',v:'paste',d:'duplicate',z:e.shiftKey?'redo':'undo',y:'redo'})[key]:key==='delete'?'remove':null
  if(op){e.preventDefault();send(op)}
 }
 dialog.addEventListener('close',()=>{
  motion.cancel();root.onkeydown=null;receiveBuilder=()=>{}
  worker?.postMessage({cutId:id,previewCut:{builder:{op:'close'}}})
 },{once:true})
 send('open')
}
