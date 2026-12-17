// Workspace chrome is independent of project data and never goes into the PAK.
const glyphs={
 undo:'M9 5 3 11l6 6M4 11h11q6 0 6 7',redo:'m15 5 6 6-6 6m5-6H9q-6 0-6 7',
 folder:'M3 18V5h7l2 3h9v3M3 19l3-8h16l-3 8Z',
 save:'M4 3h13l4 4v14H3V3Zm3 0v6h9V3M7 21v-8h10v8',
 export:'M12 16V3m-5 5 5-5 5 5M3 14v6h18v-6',
 left:'M3 4h18v16H3ZM9 4v16',right:'M3 4h18v16H3Zm12 0v16',
 layers:'m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5',
 socket:'M4 12a8 8 0 1 0 16 0 8 8 0 1 0-16 0ZM2 12h5m10 0h5M12 2v5m0 10v5',
 cube:'m12 2 9 5v10l-9 5-9-5V7Zm0 20V12L3 7m9 5 9-5',
 tune:'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h4m4 0h10M7 4h4v4H7ZM14 10h4v4h-4ZM7 16h4v4H7Z',
 frame:'M7 5h10M7 19h10M8 5v14m8-14v14M3 2h3v6H3Zm15 0h3v6h-3ZM3 16h3v6H3Zm15 0h3v6h-3Z',
 cut:'M3 6a3 3 0 1 0 6 0 3 3 0 1 0-6 0Zm0 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0ZM8 8l13 12M8 16 21 4',
 play:'M6 3v18l15-9Z',add:'M12 5v14M5 12h14',
 engine:'M6 9h3l2-3h6v3h2v9H8l-2-3Zm13 2 3-1v7l-3-1M2 9v7m0-4h4m4-9h7m-4 0v3',
 wheel:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0Zm1-1q9-5 18 0M3 12q7 0 8 10m2 0q1-10 8-10m-10 0h2',
 trunk:'M3 10h18v10H3ZM3 10l3-6h12l3 6m-11 4h4',
 expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',grid:'M3 3h18v18H3ZM9 3v18m6-18v18M3 9h18M3 15h18',
 help:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0ZM9 9a3 3 0 1 1 5 2l-2 2v1m0 3h.1',
 car:'M3 17v-6l3-6h12l3 6v6Zm0-6h18M6 14h2m8 0h2M5 17v2m14-2v2',
 door:'M4 20V10l6-6h10v16Zm0-9h16m-6 4h3',
 glass:'M2 17 5 6q7-2 14 0l3 11q-10-2-20 0ZM9 12l4-4m0 4 2-2',
 hood:'M3 17 6 6h12l3 11q-9 3-18 0Zm5-3 1-4m7 4-1-4'
}
function icon(el,name){
 el.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="'+glyphs[name]+'"/></svg>')
}
document.querySelectorAll('[data-icon]').forEach(el=>icon(el,el.dataset.icon))
function inspectorGroup(title){
 const heading=document.createElement('h4')
 heading.textContent=title
 controls.append(heading)
}
function showInspector(){
 document.body.classList.remove('focus','rightClosed')
 $('#focusView').setAttribute('aria-pressed','false')
 $('#rightToggle').setAttribute('aria-pressed','false')
}
let lastTool=''
function updateWorkspace(){
 const key=tab+'-'+part
 if(lastTool!==key)controls.scrollTop=0
 lastTool=key
 document.querySelectorAll('nav button').forEach((el,i)=>{
  icon(el,['layers','socket','cube','tune','frame','cut','play'][i])
  el.setAttribute('aria-pressed',i===tab)
 })
 document.querySelectorAll('#parts button').forEach(el=>{
  const i=labels.indexOf(el.textContent)
  icon(el,['car','door','door','door','door','hood','trunk','glass'][i])
  el.setAttribute('aria-pressed',i===part)
  el.title=el.classList.contains('attached')?'Fitted component':'Template component'
 })
 $('#context').textContent=tab?['','Mounting points','Collision shapes','Vehicle tuning','Chassis & axles','Panel fitting','Articulation'][tab]:labels[part]
 $('#viewKind').textContent=!assets.stock?'Reference':assembledView()&&!trace?preview.value+' · Stock equipment':'Viewport'
 $('#connection').textContent=assets.stock?'Game PAK loaded':'Local workspace'
 $('#connection').classList.toggle('loaded',!!assets.stock)
 $('#materialsLaunch').disabled=!assets.stock||!state.parts[parts[part]]||parts[part]==='Windshield'
 $('#objectsLaunch').disabled=!assets.stock||!state.parts.Body
 $('#objectsLaunch').title=$('#objectsLaunch').disabled?'Load a game PAK and import a body first':'Assign source objects to vehicle parts'
 $('#collisionLaunch').title=$('#collisionHint').textContent
}
function setupPanel(load){
 const intro=document.createElement('div')
 intro.className='setup'
 intro.innerHTML='<h3>Start a build</h3><p>Choose the original game archive from <b>Content/Paks</b>. Your files stay on this computer.</p><code>UnderTheSandREDUX-WindowsNoEditor.pak</code>'
 controls.prepend(intro);intro.append(load)
 icon(load,'folder')
 const steps=document.createElement('div')
 steps.className='steps'
 steps.innerHTML='<div><b>Import a model</b><p>OBJ, GLB, binary FBX or ZIP. Select MTL and images with your model.</p></div><div><b>Fit the parts</b><p>Align the body and assign panels in Object Manager.</p></div><div><b>Check & export</b><p>Preview movement and collision before building your PAK.</p></div>'
 controls.append(steps)
 button(controls,'Open existing project',()=>$('#open').click())
}
function setupImport(){
 const panel=document.createElement('div')
 panel.className='setup'
 panel.innerHTML='<h3>Import the body</h3><p>Choose a model with its MTL, PNG, JPEG or texture ZIP. For Blender scenes, export GLB or use the Windows editor.</p>'
 button(panel,'Choose model',()=>$('#importer').click(),'gold')
 controls.append(panel)
}
$('#materialsLaunch').onclick=()=>requestMaterials(parts[part])
$('#objectsLaunch').onclick=()=>{
 if(trace)return status('Apply or cancel the cut first.')
 run(false,null,null,false,null,'open')
}
let editorInversion=null
function syncCamera(){
 const assembled=assembledView()&&assets.stock&&!trace
 if(assembled&&editorInversion===null){
  editorInversion=viewInverted
  viewInverted=true
 }else if(!assembled&&editorInversion!==null){
  viewInverted=editorInversion
  editorInversion=null
 }
 $('#invertView').classList.toggle('active',viewInverted)
 $('#invertView').setAttribute('aria-pressed',String(viewInverted))
 const dirs={iso:[-.62,.33],side:[0,0],front:[-Math.PI/2,0],top:[0,Math.PI/2]}
 for(const el of document.querySelectorAll('[data-view]')){
  const [y,p]=dirs[el.dataset.view]
  el.classList.toggle('active',Math.abs(yaw-y)+Math.abs(pitch-p)<.001)
 }
 $('#gridToggle').classList.toggle('active',gridVisible)
}
$('#gridToggle').onclick=()=>{gridVisible=!gridVisible;draw()}
for(const side of ['left','right']){
 const toggle=$('#'+side+'Toggle')
 toggle.onclick=()=>{
  document.body.classList.remove('focus')
  $('#focusView').setAttribute('aria-pressed','false')
  toggle.setAttribute('aria-pressed',document.body.classList.toggle(side+'Closed'))
 }
}
$('#focusView').onclick=()=>$('#focusView').setAttribute('aria-pressed',document.body.classList.toggle('focus'))
document.addEventListener('keydown',e=>{
 if(e.target.closest('input,select,textarea,dialog,[contenteditable]')||dialog.open||trace||document.body.classList.contains('editing')||e.ctrlKey||e.altKey||e.metaKey)return
 if(e.key.toLowerCase()==='f'&&!e.repeat)$('#focusView').click()
 if(e.key==='Escape'&&document.body.classList.contains('focus'))$('#focusView').click()
})
