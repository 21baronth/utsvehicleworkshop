let receiveBay=()=>{}
$('#editBay').onclick=()=>openBay()
function openBay(){
 if(trace)return status('Apply or cancel your cut first.')
 if(!assets.stock||busy||!worker||!state.settings.sockets)return status('Load the original PAK and wait for preview.')
 const s=state.settings, draft={edit:structuredClone(s.engineBay||{}),mounts:{},selected:0}
 draft.edit.donor??=s.bay||'Hamster'
 for(const n of bayKeys)draft.mounts[n]=[s.sockets[n].slice(),(s.rotations?.[n]||layouts.Hamster.bay[n][1]).slice()]
 const m=modal(`<div class="cabTitle"><b>Edit engine bay</b> · <span id="bayView">Overhead · front ↑</span></div>
 <div id="cabGrid"><div><canvas width="920" height="560"></canvas>
 <div id="bayShow"><label><input id="baySide" type="checkbox">Side view</label>
 <select id="engineModel" aria-label="Preview engine"><option>VRUM</option><option>SATAMA</option></select>
 ${['Engine','Battery','Radiator'].map((k,i)=>'<label><input type="checkbox" id="power'+i+'" checked>'+k+'</label>').join('')}</div>
 <div id="bayReport"></div><p id="bayNote"></p>
 </div><div id="cabForm">
 <label>Compartment<select id="bayMode"></select></label>
 <label>Donor geometry or mount template<select id="bayDonor"></select></label>
 <div id="bayObj" hidden><input id="bayFile" type="file" accept=".obj"><span id="bayFilename"></span><select id="bayAxis"></select>
 <label><input id="bayFlip" type="checkbox">Reverse faces</label></div>
 <label id="bayFill"><input id="bayLining" type="checkbox">Fill gaps with generated lining</label>
 <label id="bayCut"><input id="bayTrim" type="checkbox">Trim donor around mounts</label>
 <label><input id="adaptive" type="checkbox">Adaptive bay</label>
 <label><input id="fenders" type="checkbox">Fit inner fenders to body</label>
 <label><input id="wells" type="checkbox">Steering and suspension housings</label>
 <label><input id="supports" type="checkbox">Firewall and radiator support</label>
 <label><input id="hoodSeal" type="checkbox">Seal hood perimeter</label>
 <div id="bayDims"></div>
 <div class="bayRow"><button id="bayRefit">Refit bay</button><button id="bayLoad">Fit all mounts</button></div>
 <div class="bayRow" id="bayParts"></div><div id="bayPose"></div>
 <label><input type="checkbox" id="baySnap" checked>Snap to mount or bay surface</label>
 <p>Dimensions in cm. Fit all mounts replaces all three socket positions and angles. Engine choice only changes the preview.</p>
 </div></div>
 <div id="cabActions"><button id="bayCancel">Cancel</button><button id="bayRemove">Remove shell</button><button id="bayPreview">Preview</button><button class="gold" id="bayApply">Apply</button></div>`)
 dialog.classList.add('cabDialog')
 const cv=m.querySelector('canvas'),ctx=cv.getContext('2d'),note=$('#bayNote')
 let wait=false,save=false,drag=null,result
 const edit=draft.edit
 function request(extra={},apply=false){
  if(wait)return
  if(edit.mode==='Custom OBJ'&&!edit.source){note.textContent='Choose an engine bay OBJ.';return}
  if(m.querySelector('input[type=number]:invalid')){note.textContent='Fill all XYZ fields.';return}
  save=apply;wait=true
  for(const el of m.querySelectorAll('button,input,select'))el.disabled=true
  draft.engine=$('#engineModel').value
  draft.show=[0,1,2].map(i=>$('#power'+i).checked)
  draft.snap=$('#baySnap').checked;draft.side=$('#baySide').checked
  worker.postMessage({cutId:'engineBay',previewCut:{engineBay:{...draft,...extra}}})
 }
 function triple(parent,title,v){
  const row=document.createElement('div');row.className='row';label(title,parent).append(row)
  v.forEach((n,i)=>{
   const input=document.createElement('input');input.type='number';input.step='any';input.required=true
   input.value=+n.toFixed(4);input.oninput=()=>{if(input.validity.valid)v[i]=input.valueAsNumber}
   row.append(input)
  })
 }
 function pose(){
  const el=$('#bayPose');el.replaceChildren()
  const [pos,rot]=draft.mounts[result.keys[draft.selected]]
  triple(el,'Socket X / Y / Z',pos);triple(el,'Pitch / yaw / roll (°)',rot)
  Array.from($('#bayParts').children).forEach((b,i)=>b.classList.toggle('active',i===draft.selected))
 }
 function menus(){
  $('#bayObj').hidden=edit.mode!=='Custom OBJ'
  $('#bayCut').hidden=edit.mode!=='Stock donor'
  $('#bayFill').hidden=edit.mode==='Generated'
  $('#bayFilename').textContent=edit.filename||''
 }
 function init(r){
  for(const [id,items,k] of [['bayMode',r.modes,'mode'],['bayDonor',r.donors,'donor'],['bayAxis',r.axes,'axis']]){
   const sel=$('#'+id)
   items.forEach(t=>sel.add(new Option(t)))
   sel.selectedIndex=k==='axis'?(edit.axis||0):items.indexOf(edit[k])
   sel.onchange=()=>{edit[k]=k==='axis'?sel.selectedIndex:sel.value;menus();request()}
  }
  for(const [id,k] of [['bayLining','lining'],['bayFlip','flip'],['bayTrim','trim']]){
   const el=$('#'+id);el.checked=!!edit[k];el.onchange=()=>{edit[k]=el.checked;request()}
  }
  for(const key of ['adaptive','fenders','wells','supports','hoodSeal']){
   const input=$('#'+key)
   input.checked=edit[key]!==false
   input.onchange=()=>{edit[key]=input.checked;request()}
  }
  $('#bayFile').onchange=async e=>{
   const f=e.target.files[0];if(!f)return
   if(f.size>8000000||!f.name.toLowerCase().endsWith('.obj')){note.textContent='Use an OBJ under 8 MB.';return}
   edit.source=await f.text();edit.filename=f.name;menus();request()
  }
  r.pins.forEach(([name],i)=>{
   const b=button($('#bayParts'),name,()=>{draft.selected=i;pose();request()})
   b.draggable=true;b.ondragstart=e=>{drag=i;e.dataTransfer.setData('text/plain',name)}
   b.ondragend=()=>drag=null
  })
  for(const a of $('#bayShow').querySelectorAll('select,input'))a.onchange=()=>request()
  menus()
 }
 function place(e,i){
  if(wait||!result)return
  const b=cv.getBoundingClientRect()
  draft.selected=i
  request({click:[(e.clientX-b.left)*920/b.width,(e.clientY-b.top)*560/b.height]})
 }
 cv.onclick=e=>place(e,draft.selected)
 cv.ondragover=e=>e.preventDefault()
 cv.ondrop=e=>{e.preventDefault();if(drag!==null)place(e,drag);drag=null}
 receiveBay=({highlight:r,error})=>{
  wait=false
  for(const el of m.querySelectorAll('button,input,select'))el.disabled=false
  if(error){note.textContent=error;return}
  Object.assign(edit,r.edit);draft.mounts=r.mounts
  if(save){
   if(edit.mode!=='Custom OBJ'){delete edit.source;delete edit.filename}
   s.engineBay=edit;s.rotations??={}
   for(const [k,[p,a]] of Object.entries(r.mounts)){s.sockets[k]=p;s.rotations[k]=a}
   dialog.close();run();return
  }
  if(!result)init(r)
  result=r
  const dims=$('#bayDims');dims.replaceChildren()
  triple(dims,'Floor center · X / Y / Z',edit.center);triple(dims,'Length / width / height',edit.size);triple(dims,'Tire radius / width / clearance (cm)',edit.tire);pose()
  $('#bayView').textContent=(draft.side?'Side · front →':'Overhead · front ↑')+' · '+r.count+' bay triangles'
  note.textContent=r.note
  $('#bayReport').textContent=r.report
  ctx.fillStyle='#10171c';ctx.fillRect(0,0,920,560)
  for(const [layer,,col,pts] of r.rows){
   ctx.beginPath()
   for(let i=0;i<pts.length;i+=2)ctx.lineTo(pts[i],pts[i+1])
   ctx.closePath();ctx.fillStyle=col;ctx.fill()
   ctx.strokeStyle=layer===2?'#10171c40':'#10171c26';ctx.lineWidth=.65;ctx.stroke()
  }
  const [x,y,u,v]=r.rect;ctx.strokeStyle='#61e3d2';ctx.lineWidth=1.5;ctx.setLineDash([6,4]);ctx.strokeRect(x,y,u-x,v-y);ctx.setLineDash([])
  ctx.fillStyle='#ff4747';for(const [x,y] of r.hits){ctx.beginPath();ctx.arc(x,y,2.7,0,2*Math.PI);ctx.fill()}
  ctx.strokeStyle='#ffbc64';ctx.beginPath();ctx.arc(...r.ring,15,0,2*Math.PI);ctx.stroke()
  r.pins.forEach(([name,x,y],i)=>{
   ctx.fillStyle=i===draft.selected?'#ffbd73':'#e8f6ff';ctx.beginPath();ctx.arc(x,y,6,0,2*Math.PI);ctx.fill()
   ctx.font='bold 15px system-ui';ctx.strokeStyle='#081016';ctx.lineWidth=4;ctx.strokeText(name,x+10,y-8);ctx.fillText(name,x+10,y-8)
  })
 }
 $('#bayCancel').onclick=()=>dialog.close()
 $('#bayRemove').onclick=()=>{delete s.engineBay;dialog.close();run()}
 $('#bayRefit').onclick=()=>request({refit:true})
 $('#bayLoad').onclick=()=>request({load:true})
 $('#bayPreview').onclick=()=>request()
 $('#bayApply').onclick=()=>request({},true)
 dialog.addEventListener('close',()=>{dialog.classList.remove('cabDialog');receiveBay=()=>{}},{once:true})
 request()
}
