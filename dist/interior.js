// A draft lives only in this dialog. The same Python projector drives both editions.
let receiveInterior=()=>{}
$('#editCabin').onclick=()=>openInterior('cabin')
$('#addTrunk').onclick=()=>openInterior('trunk')
function openInterior(mode){
 if(trace)return status('Apply or cancel your cut first.')
 if(busy||!worker||!assets.stock||!state.settings.sockets)return status('Load the original PAK and wait for the preview.')
 const trunk=mode==='trunk',edit=structuredClone(state.settings.interior||{})
 const m=modal(`<div class="cabTitle"><b>${trunk?'Trunk lining':'Edit interior'}</b> · <span id="cabView">${trunk?'Overhead cutaway · front ↑':'Fixed view between seats'}</span></div>
 <div id="cabGrid"><div><canvas width="920" height="560"></canvas>
 ${trunk?'<p id="cabCargo" role="status"></p>':''}<p id="cabNote"></p></div><div id="cabForm"></div></div>
 <div id="cabActions"><button id="cabCancel">Cancel</button><button id="cabRemove"></button>
 <button id="cabPreview">Preview</button><button class="gold" id="cabApply">Apply</button></div>`)
 dialog.classList.add('cabDialog')
 const cv=m.querySelector('canvas'),ctx=cv.getContext('2d'),form=$('#cabForm'),note=$('#cabNote')
 let selected='Radio',result,wait=false,apply=false,field={},drag=null
 edit.mounts??={}
 let trunk_view='Overhead',show_lid=true
 function request(click=null,save=false,refit=false){
  if(wait)return
  apply=save;wait=true
  if(trunk)form.inert=true
  $('#cabApply').disabled=true
  worker.postMessage({cutId:'interior',previewCut:{interior:{mode,edit,selected,click,trunk_view,refit,show_lid,
   snap:$('#cabSnap')?.checked??true,guide:!!$('#cabGuide')?.checked}}})
 }
 function commit(){
  state.settings.interior=edit
  dialog.close();run()
 }
 function coords(e){
  const b=cv.getBoundingClientRect()
  return [(e.clientX-b.left)*920/b.width,(e.clientY-b.top)*560/b.height]
 }
 function place(e,key){
  if(wait||trunk||!result||!read())return
  if(key)selected=key
  request(coords(e))
 }
 if(!trunk){
  cv.ondragover=e=>e.preventDefault()
  cv.ondrop=e=>{e.preventDefault();if(drag)place(e,drag);drag=null}
  cv.onclick=e=>place(e)
 }
 function triple(key,title,v){
  const row=document.createElement('div')
  row.className='row';label(title,form).append(row)
  field[key]=v.map(n=>{
   const a=document.createElement('input')
   a.type='number';a.step='any';a.value=n;row.append(a)
   a.oninput=()=>row.dataset.dirty='1'
   return a
  })
 }
 function readOptions(){
  const surface=$('#cabSurface').value
  trunk_view=$('#cabProjection').value
  show_lid=$('#cabShowLid').checked
  const cargoX=$('#cabCargoX').valueAsNumber,cargoY=$('#cabCargoY').valueAsNumber
  if(![cargoX,cargoY].every(Number.isFinite))throw Error('Enter X and Y offsets in cm.')
  Object.assign(edit.trunk,{cargoArea:$('#cabArea').value,cargoX,cargoY,reuseFloor:$('#cabReuse').checked,
   floorOnly:surface==='Floor only',omitFloor:surface==='Walls only',
   rearWall:$('#cabRear').value,adaptive:$('#cabAdaptive').checked,wells:$('#cabWells').checked})
 }
 function read(){
  try{
   for(const [key,inputs] of Object.entries(field)){
    if(!inputs[0].parentNode.dataset.dirty)continue
    const v=inputs.map(a=>a.valueAsNumber)
    if(!v.every(Number.isFinite))throw Error('Fill all three fields in each row.')
    if(key==='pos')edit.mounts[result.key]=v
    else if(trunk)edit.trunk[key]=v
    else edit[key]=v
   }
   if(trunk)readOptions()
   else edit.name=$('#cabName').value.trim().toUpperCase()
   return true
  }catch(e){note.textContent=e.message;return false}
 }
 function formUI(r){
  const snap=$('#cabSnap')?.checked??true,guide=$('#cabGuide')?.checked,scroll=form.scrollTop
  field={};form.replaceChildren()
  function check(id,title,on){
   const box=document.createElement('input')
   box.type='checkbox';box.id=id;box.checked=on;label(title,form).prepend(box)
  }
  if(trunk){
   const t=edit.trunk
   $('#cabView').textContent=trunk_view+' · '+r.count+' triangles'
   const refresh=()=>{if(!wait&&read())request()}
   function menu(id,title,items,value){
    const el=document.createElement('select');el.id=id
    for(const name of items)el.add(new Option(name))
    el.value=value;el.onchange=refresh;label(title,form).append(el)
   }
   menu('cabProjection','View',['Overhead','Side','Rear opening'],trunk_view)
   check('cabShowLid','Show closed lid',show_lid)
   $('#cabShowLid').disabled=trunk_view==='Overhead'
   triple('center','Floor center · X / Y / Z (cm)',edit.trunk.center)
   triple('size','Length / width / height (cm)',edit.trunk.size)
   menu('cabSurface','Lining',['Floor and walls','Floor only','Walls only'],t.floorOnly?'Floor only':t.omitFloor?'Walls only':'Floor and walls')
   menu('cabRear','Rear wall',['Auto','Full','Low sill','Open'],t.rearWall||'Auto')
   $('#cabRear').disabled=!!t.floorOnly
   check('cabAdaptive','Fit to body and closed lids',t.adaptive!==false)
   check('cabWells','Clear rear wheel wells',t.wells!==false)
   check('cabReuse','Reuse existing floor when detected',t.reuseFloor??(t.adaptive!==false))
   for(const input of form.querySelectorAll('input[type=checkbox]'))input.onchange=refresh
   button(form,'Refit to rear body',()=>{if(!wait&&read())request(null,false,true)})
   const headline=document.createElement('strong')
   headline.textContent='Test cargo · preview only'
   headline.className='cargoTitle';form.append(headline)
   menu('cabArea','Compartment',['Main bed','Bedbox'],r.cargo.area)
   triple('cargoSize','Length / width / height (cm)',r.cargo.size)
   const offsets=document.createElement('div')
   offsets.className='cargoOffsets'
   label('Offset from center · X forward / Y right (cm)',form).append(offsets)
   for(const axis of ['X','Y']){
    const input=document.createElement('input')
    input.type='number';input.step='any';input.id='cabCargo'+axis;input.value=t['cargo'+axis]??0
    input.setAttribute('aria-label','Cargo '+axis+' offset')
    offsets.append(input)
   }
   for(const input of [...field.cargoSize,...offsets.children])input.onkeydown=e=>{
    if(e.key==='Enter'){e.preventDefault();refresh()}
   }
   const turn=button(form,'Swap length and height',()=>{
    if(wait||!read())return
    const [l,w,h]=edit.trunk.cargoSize||r.cargo.size
    edit.trunk.cargoSize=[h,w,l];request()
   })
   turn.id='cabTurn'
   const status=$('#cabCargo')
   status.textContent=r.cargo.message
   status.classList.toggle('warning',r.cargo.warning)
   form.scrollTop=scroll
   return
  }
  const grid=document.createElement('div')
  grid.id='cabList';form.append(grid)
  for(const key of r.parts){
   const b=button(grid,(edit.mounts[key]?'● ':'')+key,()=>{
    if(!wait&&read()){selected=key;request()}
   },key===selected?'active':'')
   b.draggable=true
   b.ondragstart=e=>{drag=key;e.dataTransfer.setData('text/plain',key)}
   b.ondragend=()=>drag=null
  }
  triple('pos',selected+' · X / Y / Z (cm)',r.pos)
  check('cabSnap','Snap near factory mount',snap)
  check('cabGuide','Use factory depth plane instead of mesh',guide)
  const name=document.createElement('input')
  name.id='cabName';name.maxLength=24;name.placeholder='CAMARO IROC-Z';name.value=edit.name||''
  label('Raised dash name · A–Z, 0–9, . and -',form).append(name)
  triple('letter','Height / relief (cm) / tilt (°)',edit.letter||[4,.5,0])
  triple('eye','Editor camera · X / Y / Z (cm)',edit.eye||r.camera)
  form.scrollTop=scroll
 }
 receiveInterior=({highlight:r,error})=>{
  wait=false;form.inert=false;$('#cabApply').disabled=false
  if(error){note.textContent=error;return}
  Object.assign(edit,r.edit)
  const newRisk=trunk&&r.cargo.warning&&JSON.stringify(result?.cargo)!==JSON.stringify(r.cargo)
  if(apply&&!newRisk)return commit()
  result=r;r.key=selected;formUI(r)
  if(apply&&newRisk)$('#cabCargo').textContent+=' Apply again to keep this setup.'
  ctx.fillStyle='#10171c';ctx.fillRect(0,0,920,560)
  for(const [,col,pts] of r.rows){
   ctx.beginPath()
   for(let i=0;i<pts.length;i+=2)ctx.lineTo(pts[i],pts[i+1])
   ctx.closePath();ctx.fillStyle=col;ctx.fill()
   ctx.strokeStyle=trunk&&col==='#41928b'?'#74dfca':'#10171c33';ctx.lineWidth=.65;ctx.stroke()
  }
  for(const [col,pts] of r.lines||[]){
   ctx.beginPath()
   for(let i=0;i<pts.length;i+=2)ctx.lineTo(pts[i],pts[i+1])
   ctx.strokeStyle=col;ctx.lineWidth=2;ctx.stroke()
  }
  if(!trunk){
   if(selected!=='Dash name'||!edit.name){ctx.strokeStyle='#ffc371';ctx.lineWidth=2;ctx.beginPath();ctx.arc(...r.origin,13,0,2*Math.PI);ctx.stroke()}
   for(const [key,x,y,placed] of r.pins){
    if(key==='Dash name'&&edit.name)continue
    const focus=selected===key
    ctx.fillStyle=focus?'#ffb452':placed?'#47edc4':'#c2d2db'
    ctx.beginPath();ctx.arc(x,y,focus?7:5,0,2*Math.PI);ctx.fill();ctx.strokeStyle='#13212a';ctx.stroke()
    if(focus){
     ctx.font='bold 16px system-ui';const w=ctx.measureText(key).width+22
     const a=Math.max(0,Math.min(920-w,x+12)),b=Math.max(0,Math.min(530,y-32))
     ctx.fillStyle='#111b22';ctx.fillRect(a,b,w,30);ctx.fillStyle='#ffbe75';ctx.fillText(key,a+10,b+21)
    }
   }
  }
  note.textContent=r.note||(trunk?'Teal shows the fixed lining. Collision is edited separately.':'Drag a game part onto the body or select it and click. Gold ring = factory mount. Teal = placed. Markers show component pivots.')
 }
 $('#cabCancel').onclick=()=>dialog.close()
 $('#cabRemove').textContent=trunk?'Remove lining':'Reset part'
 $('#cabRemove').onclick=()=>{
  if(wait||!result)return
  if(trunk){delete edit.trunk;commit();return}
  if(!read())return
  delete edit.mounts[selected]
  if(selected==='Dash name')delete edit.name
  request()
 }
 $('#cabPreview').onclick=()=>{if(result&&read())request()}
 $('#cabApply').onclick=()=>{if(result&&read())request(null,true)}
 dialog.addEventListener('close',()=>{dialog.classList.remove('cabDialog');receiveInterior=()=>{}},{once:true})
 request()
}
