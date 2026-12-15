import {icon,decorate} from './icons.js';
import {scene} from './scene.js?v=0.13.0';
import {starter,part} from './model.js';

export function mount(root){
decorate(root);
const $=id=>root.getElementById(id);
const escapeText=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clone=structuredClone;
const kinds=['Box','Sphere','Capsule','Convex'];
const modes=['QueryAndPhysics','PhysicsOnly','QueryOnly','NoCollision'];
const glyph=s=>['Sphere','Capsule'].includes(s.kind)?s.kind.toLowerCase():'cube';
const short=key=>key.split('/').at(-1);
const sample=()=>({demo:true,asset:'Dune pickup',visible:'Dune pickup',source:'Sample vehicle',shapes:clone(starter)});
let doc=sample(),selected=0,clipboard,undo=[],redo=[],dirty=false,working=false,worker,noticeTimer,pending;
const library=[];
const current=()=>doc.shapes[selected];
const editable=()=>current()&&!current().locked;
const enabled=s=>s.mode!=='NoCollision';
if(!document.createElement('canvas').getContext('webgl2')){
  error('This editor requires WebGL 2. Enable graphics acceleration in your browser or use the desktop editor.');
  throw Error('WebGL 2 unavailable');
}
const view=scene($('viewport'),{
  parts:()=>doc.shapes,selected:()=>selected,select,busy:()=>working,
  live(s){doc.shapes[selected]=s;syncFields()},
  finish(before,cancel){if(cancel)doc.shapes=before;else record(before,selected);refresh()},
  async triangle(input){
    try{
      const shape=await work('triangle',input,'Building triangular prism…');
      append(shape);
      notify('Triangle added · adjust depth with Y position and width with Y size');
    }catch(e){error(e.message)}
  },
  context(e,index,point){
    if(index!=null)select(index);
    menu(e,[...addOptions(point),null,['Copy part',copy,'copy',!current()||current().kind==='Convex'&&!current().triangle],['Paste here',()=>paste(point),'file',!clipboard],null,[current()?.locked?'Unlock and show':'Lock and hide',lock,'lock',!current()],['Remove',remove,'trash',!editable()]]);
  }
});
function notify(message){
  $('notice').textContent=message;clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>$('notice').textContent='',3600);
}
function modal(title,html){
  $('title').textContent=title;$('content').innerHTML=html;
  if(!$('dialog').open)$('dialog').showModal();
}
function close(){ $('dialog').close() }
$('close').onclick=close;
function error(message){modal('Could not complete action','<p>'+escapeText(message)+'</p>')}
function menu(e,options){
  const m=$('menu');m.replaceChildren();
  options.forEach(opt=>{
    if(!opt){m.append(document.createElement('hr'));return}
    const [text,run,symbol,off]=opt,b=document.createElement('button');
    b.innerHTML=icon(symbol)+escapeText(text);b.disabled=!!off;b.onclick=()=>{m.hidden=true;run()};m.append(b);
  });
  m.hidden=false;
  const rect=e.currentTarget?.getBoundingClientRect();
  const x=e.type==='pointerup'?e.clientX:rect.left,y=e.type==='pointerup'?e.clientY:rect.bottom+6;
  m.style.left=Math.max(4,Math.min(innerWidth-m.offsetWidth-5,x))+'px';
  m.style.top=Math.max(4,Math.min(innerHeight-m.offsetHeight-5,y))+'px';
}
root.addEventListener('pointerdown',e=>{if(!$('menu').contains(e.target))$('menu').hidden=true});
function record(shapes=doc.shapes,index=selected){
  undo.push({shapes:clone(shapes),index});if(undo.length>80)undo.shift();redo=[];dirty=true;
}
function history(from,to){
  if(!from.length||view.dragging())return;
  to.push({shapes:doc.shapes,index:selected});const state=from.pop();doc.shapes=state.shapes;selected=state.index;dirty=true;refresh();
}
function change(fn){
  if(!editable())return;
  record();fn(current());refresh();
}
function select(i){
  selected=i;refresh();
  const panel=$('parts'),active=panel.querySelector('.active');
  if(active){
    const dy=active.getBoundingClientRect().top-panel.getBoundingClientRect().top;
    if(dy<0||dy+active.offsetHeight>panel.clientHeight)panel.scrollTop+=dy;
  }
}
function list(){
  const parts=$('parts');parts.replaceChildren();
  const q=$('filter').value.toLowerCase();
  doc.shapes.forEach((s,i)=>{
    if(s._cleared||!s.label.toLowerCase().includes(q))return;
    const b=document.createElement('button');b.className='part'+(selected===i?' active':'')+(enabled(s)?'':' off');
    b.innerHTML=icon(glyph(s))+'<span>'+escapeText(s.label)+'</span>'+(s.locked?'<i>'+icon('lock')+'</i>':!enabled(s)?'<i>Off</i>':'');
    b.title=s.label+(s.locked?' · Locked and hidden':'');
    b.onclick=()=>{select(i);view.focus()};parts.append(b);
  });
  if(!parts.childElementCount)parts.innerHTML='<p class="sub" style="padding:8px">'+(q?'No matching parts.':'Use + to add a collision part.')+'</p>';
}
function rounded(n){return Number(n.toFixed(4))}
function dimensionFactor(s,field,j){
  if(field!=='scale'||!s.triangle)return 1;
  const axis=s.vertices.map(v=>v[j]);
  return Math.max(...axis)-Math.min(...axis);
}
function syncFields(){
  root.querySelectorAll('[data-field]').forEach(input=>{
    const field=input.dataset.field,j=input.dataset.index;
    input.value=rounded(j==null?current()[field]:current()[field][j]*dimensionFactor(current(),field,j));
  });
}
function inspector(){
  const box=$('inspector'),s=current();
  if(!s){box.innerHTML='<div class="block sub">Select a collision part to edit its position, size and physics.</div>';return}
  const group=(title,field,labels=['X','Y','Z'])=>'<div class="group"><label>'+title+'</label><div class="triple">'+labels.map((label,j)=>'<label>'+label+'<input type="number" step="any" aria-label="'+title+' '+label+'" data-field="'+field+'"'+(Array.isArray(s[field])?' data-index="'+j+'"':'')+'></label>').join('')+'</div></div>';
  let dims=s.kind==='Box'?group('Size · cm','size'):s.kind==='Convex'?group(s.triangle?'Size · cm':'Scale','scale'):group('Radius · cm','Radius',['R'])+(s.kind==='Capsule'?group('Length · cm','Length',['L']):'');
  box.innerHTML='<div class="block"><div class="row"><input class="name" aria-label="Part name" id="name" maxlength="80"><span class="pill">'+s.kind+'</span></div><button class="wide" id="lock">'+icon(s.locked?'unlock':'lock')+(s.locked?'Unlock and show':'Lock and hide')+'</button></div>'+
    '<div class="block"><h3>Transform</h3>'+group('Position · cm','center')+dims+(s.kind!=='Sphere'?group('Rotation · °','rotation',['P','Y','R']):'')+
    '<div class="group"><label>Arrow step · cm</label><input id="step" type="number" min=".01" step="any" value="'+step+'"></div></div>'+
    '<div class="block"><h3>Physics</h3><label>Collision mode<select id="mode">'+modes.map(v=>'<option value="'+v+'">'+({QueryAndPhysics:'Query and physics',PhysicsOnly:'Physics only',QueryOnly:'Query only',NoCollision:'Disabled'})[v]+'</option>').join('')+'</select></label><label class="check"><input id="mass" type="checkbox">Contributes to mass</label></div>';
  $('name').value=s.label;$('lock').onclick=lock;$('mode').value=s.mode;$('mass').checked=s.mass;
  $('step').onchange=e=>{step=Math.min(10000,Math.max(.01,Number(e.target.value)||1));e.target.value=step};
  $('name').onchange=e=>change(p=>p.label=e.target.value.trim()||p.label);
  $('mode').onchange=e=>change(p=>p.mode=e.target.value);
  $('mass').onchange=e=>change(p=>p.mass=e.target.checked);
  syncFields();
  box.querySelectorAll('[data-field]').forEach(input=>{
    input.onchange=()=>{
      const field=input.dataset.field,j=input.dataset.index,value=input.valueAsNumber;
      if(!Number.isFinite(value)||Math.abs(value)>=1e6||(!['center','rotation'].includes(field)&&value<=0)){syncFields();notify('Enter a valid value. Dimensions must be positive.');return}
      change(p=>{if(j==null)p[field]=value;else p[field][j]=value/dimensionFactor(p,field,j)});
    };
    input.onkeydown=e=>{if(e.key==='Enter')input.blur()};
  });
  if(s.locked)box.querySelectorAll('input:not(#step),select').forEach(el=>el.disabled=true);
}
let step=1;
function refresh(){
  $('vehicleName').textContent=short(doc.visible);$('source').textContent=doc.demo?'Sample vehicle · practice mode':doc.source;
  $('source').title=doc.demo?'Open a game PAK to export real collision':doc.source+' → '+doc.asset;
  $('count').textContent=doc.shapes.filter(enabled).length;
  $('stats').textContent=doc.shapes.filter(enabled).length+' active · '+doc.shapes.filter(s=>s.locked).length+' locked · cm';
  $('status').textContent=dirty?'Unsaved changes':doc.demo?'Sample loaded':'Ready';
  $('duplicate').disabled=!current()||(current()?.kind==='Convex'&&!current()?.triangle);$('remove').disabled=!editable();
  $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;
  list();inspector();view.redraw();
}
function reset(data){
  doc=data;selected=doc.shapes.findIndex(s=>!s._cleared&&enabled(s));undo=[];redo=[];dirty=false;$('filter').value='';
  view.load(doc);refresh();
}
function lock(){if(current()){record();current().locked=!current().locked;refresh()}}
function remove(){
  if(!editable())return;
  record();
  if(current().kind==='Convex'&&!current().triangle)current().mode='NoCollision';
  else doc.shapes.splice(selected,1);
  selected=doc.shapes.findIndex(s=>!s.locked&&enabled(s));refresh();
}
function newName(kind){
  let n=0;for(const s of doc.shapes){const m=s.label.match(/^(Box|Sphere|Capsule|Convex|Triangle) (\d+)$/);if(m&&m[1]===kind)n=Math.max(n,Number(m[2]))}
  return kind+' '+(n+1);
}
function append(s){
  if(doc.shapes.length>=1000)return notify('The maximum is 1,000 parts.');
  record();s.label=newName(s.triangle?'Triangle':s.kind);s.locked=false;s.raw='';delete s._cleared;delete s.generated;
  doc.shapes.push(s);$('filter').value='';select(doc.shapes.length-1);
}
function copy(){
  if(!current())return;
  if(current().kind==='Convex'&&!current().triangle)return notify('New convex hulls require the Windows editor.');
  clipboard=clone(current());notify('Copied '+clipboard.label);
}
function paste(point){if(clipboard)append({...clone(clipboard),center:point})}
function duplicate(){if(!current()||current().kind==='Convex'&&!current().triangle)return;const s=clone(current());s.center[1]+=10;append(s)}
function addOptions(point){return kinds.slice(0,3).map(k=>['Add '+k,()=>append(part(k,'',point)),k.toLowerCase()])}
$('filter').oninput=list;$('add').onclick=e=>menu(e,addOptions(view.center()));
$('remove').onclick=remove;$('duplicate').onclick=duplicate;
$('undo').onclick=()=>history(undo,redo);$('redo').onclick=()=>history(redo,undo);
$('fit').onclick=view.fit;$('focus').onclick=view.focus;
root.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>view.look(b.dataset.view));
$('display').onclick=()=>{
  const d=view.display;
  modal('Viewport display',['model','wire','grid','all','disabled','linked'].map((key,i)=>'<label class="check"><input type="checkbox" id="d-'+key+'" '+(d[key]?'checked':'')+'>'+['Vehicle model','Wireframe','Ground grid','All collision parts','Disabled parts','Attached shapes (blue)'][i]+'</label>').join('')+'<p>Vehicle opacity <span id="percent">'+d.opacity+'%</span></p><input type="range" id="opacity" min="0" max="100" value="'+d.opacity+'"><button class="wide" id="done">Done</button>');
  for(const key of ['model','wire','grid','all','disabled','linked'])$('d-'+key).onchange=e=>{d[key]=e.target.checked;view.settings()};
  $('opacity').oninput=e=>{d.opacity=Number(e.target.value);$('percent').textContent=d.opacity+'%';view.settings()};$('done').onclick=close;
};
function work(action,data,message){
  if(doc.embedded){
    data.fingerprint=null;
    if(action==='fill')data.vehicleMesh={vertices:doc.vertices,triangles:doc.triangles};
  }
  if(working)return Promise.reject(Error('A file operation is already running.'));
  working=true;$('activity').textContent=message;$('busy').hidden=false;
  worker??=new Worker(new URL('./worker.js?v=0.13.0',import.meta.url));
  return new Promise((resolve,reject)=>{
    worker.onmessage=e=>e.data.error?reject(Error(e.data.error)):resolve(e.data.result);
    worker.onerror=e=>reject(Error(e.message||'Could not start the local PAK reader. Check your internet connection.'));
    worker.postMessage({action,data});
  }).finally(()=>{working=false;$('busy').hidden=true});
}
function confirmReplace(){return !dirty||confirm('Discard unsaved changes and open another vehicle?')}
async function open(item,project=null){
  if(!confirmReplace())return;
  close();
  try{
    const result=await work('open',{path:item.path,key:item.key,project},'Reading collision and vehicle geometry…');
    reset({...result,source:item.name});
    if(result.visible!==result.asset)notify('Showing '+short(result.visible)+' · Editing '+short(result.asset));
    pending=null;
  }catch(e){error(e.message)}
}
function browse(){
  modal('Open a vehicle','<p>Select one or more stock or mod PAKs from <strong>UnderTheSandREDUX / Content / Paks</strong>. Files are read locally in this browser.</p><div class="row"><button class="wide" id="choose">'+icon('folder')+'Choose PAK files</button><button class="wide" id="chooseDir">Choose folder</button></div>'+
    (pending?'<p>Project waiting for '+escapeText(short(pending.asset))+' from its original PAK. <button id="forget">Cancel project</button></p>':'')+
    (library.length?'<p><input type="search" id="query" placeholder="Search meshes and PAKs" aria-label="Find vehicle"></p><div id="results" class="choices"></div>':'')+'<button id="sample" class="wide">Open sample pickup</button>');
  $('choose').onclick=()=>$('paks').click();$('chooseDir').onclick=()=>$('folder').click();
  $('sample').onclick=()=>{if(confirmReplace()){pending=null;close();reset(sample())}};
  if(pending)$('forget').onclick=()=>{pending=null;browse()};
  if(!library.length)return;
  function filter(){
    const q=$('query').value.trim().toLowerCase();
    const results=library.filter(item=>q?(item.name+' '+item.key).toLowerCase().includes(q):/body|chassis/i.test(item.key));
    $('results').replaceChildren();
    for(const item of (results.length||q?results:library).slice(0,150)){
      const b=document.createElement('button');b.textContent=short(item.key);
      const meta=document.createElement('small');meta.textContent=item.name;b.append(meta);
      b.title=item.key;b.onclick=()=>open(item,pending);$('results').append(b);
    }
    if(!$('results').childElementCount)$('results').textContent='No matching meshes.';
  }
  $('query').oninput=filter;filter();
}
function matchProject(){
  const name=pending.source?.split(/[\\/]/).at(-1);
  const items=library.filter(i=>i.key===pending.asset);
  return items.find(i=>i.name===name)||(items.length===1?items[0]:null);
}
async function readFiles(files){
  const valid=Array.from(files).filter(f=>/\.pak$/i.test(f.name));
  if(!valid.length)return error('Choose a .pak file or your game’s Paks folder.');
  close();
  try{
    const {archives,errors}=await work('index',{files:valid},'Indexing local PAKs · first use downloads the reader…');
    if(!archives.length)throw Error(errors[0]||'No static meshes found. Choose a vehicle or stock game PAK.');
    for(const item of archives){
      const name=valid[Number(short(item.path).split('.')[0])].name;
      for(let i=library.length-1;i>=0;i--)if(library[i].name===name)library.splice(i,1);
      for(const key of item.keys)library.push({name,key,path:item.path});
    }
    if(pending&&matchProject())return open(matchProject(),pending);
    browse();
    if(errors.length)$('content').insertAdjacentHTML('afterbegin','<p>'+errors.length+' unreadable archive(s) skipped.</p>');
  }catch(e){error(e.message)}
}
for(const id of ['paks','folder'])$(id).onchange=e=>{readFiles([...e.target.files]);e.target.value=''};
$('import').onclick=$('vehicle').onclick=browse;
$('project').onclick=()=>$('json').click();
function validateProject(p){
  if(typeof p.asset!=='string'||typeof p.source!=='string'||!['uts-collision-1','uts-collision-sample'].includes(p.format)||!Array.isArray(p.shapes)||p.shapes.length>1000)throw Error('Choose a Collision Workshop project.');
  const vector=v=>Array.isArray(v)&&v.length===3&&v.every(n=>Number.isFinite(n)&&Math.abs(n)<1e6);
  for(const s of p.shapes){
    if(!kinds.includes(s.kind)||!modes.includes(s.mode)||typeof s.label!=='string'||![s.center,s.size,s.scale,s.rotation].every(vector)||
      [...s.size,...s.scale].some(n=>n<=0)||s.kind==='Convex'&&(!Array.isArray(s.vertices)||s.vertices.length<4||!s.vertices.every(vector))||
      ['Sphere','Capsule'].includes(s.kind)&&!(s.Radius>0&&Number.isFinite(s.Radius))||s.kind==='Capsule'&&!(s.Length>0&&Number.isFinite(s.Length)))throw Error('This project has invalid collision data.');
  }
}
$('json').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';if(!file)return;
  try{
    const p=JSON.parse(await file.text());validateProject(p);
    if(doc.embedded){
      if(p.format!=='uts-collision-1'||p.asset!==doc.asset||p.fingerprint!==doc.fingerprint||p.shapes.some(s=>s._cooked))
        throw Error('Choose a browser-compatible project for this exact mesh.');
      record();doc.shapes=p.shapes;selected=p.shapes.length?0:-1;refresh();return;
    }
    if(p.format==='uts-collision-sample'){if(confirmReplace()){pending=null;reset({...sample(),shapes:p.shapes})}return}
    pending=p;const found=matchProject();if(found)open(found,p);else browse();
  }catch(ex){error(ex.message)}
};
function download(data,name){
  const link=document.createElement('a');link.download=name;link.href=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
$('save').onclick=()=>{
  const project={format:doc.demo?'uts-collision-sample':'uts-collision-1',source:doc.source,asset:doc.asset,fingerprint:doc.fingerprint,shapes:doc.shapes};
  download(JSON.stringify(project,null,2),short(doc.asset)+'.collision.json');dirty=false;refresh();notify('Project downloaded');
};
$('export').onclick=async()=>{
  if(doc.demo){browse();$('content').insertAdjacentHTML('afterbegin','<p>The sample is for practice. Choose a vehicle PAK to edit and export.</p>');return}
  if(doc.shapes.some(s=>s._cooked))return error('This project contains newly cooked hulls. Use the Windows editor for export.');
  try{
    const {bytes}=await work('export',{asset:doc.asset,fingerprint:doc.fingerprint,shapes:doc.shapes},'Building collision patch…');
    download(bytes,'UnderTheSand_Collision_'+short(doc.asset)+'_99_P.pak');notify('Patch downloaded · install beside the original PAK with the game closed.');
  }catch(e){error(e.message)}
};
$('tools').onclick=e=>menu(e,[['Generate from mesh',()=>tool('fill'),'layers',doc.demo],['Merge exact boxes',()=>tool('merge'),'cube'],['Simplify collision',()=>tool('simplify'),'tools'],null,['Delete all unlocked',()=>tool('clear'),'trash']]);
$('drawTriangle').onclick=()=>{
  view.cancel();
  let low=Infinity,high=-Infinity;
  for(const p of doc.vertices){low=Math.min(low,p[1]);high=Math.max(high,p[1])}
  modal('Draw triangular collision','<p>Click three corners in Side view to create a solid wedge. Escape cancels drawing.</p>'+
    '<label>Placement<select id="triPosition"><option>Near side (−Y)</option><option>Center</option><option>Far side (+Y)</option><option>Full component width</option></select></label>'+
    '<label>Width across Y (cm)<input id="triWidth" type="number" required min="0.5" max="10000" step="any" value="5"></label>'+
    '<button id="startTriangle" class="primary wide">Start drawing</button>');
  const field=$('triWidth'),placement=$('triPosition');
  placement.onchange=()=>{field.disabled=placement.selectedIndex===3};
  $('startTriangle').onclick=()=>{
    if(!field.reportValidity())return;
    const i=placement.selectedIndex,width=i===3?Math.max(.5,high-low):Number(field.value);
    const depth=i===0?low+width/2:i===2?high-width/2:(low+high)/2;
    close();view.armTriangle({width,depth});notify('Click three corners · Esc cancels');
  };
};
$('addStrip').onclick=()=>{
  view.cancel();
  const box=part('Box','',view.center(),[80,30,5]);
  box.mass=false;append(box);
};
$('slope').onclick=()=>{
  const rows=doc.shapes.map((s,i)=>{
    if(s.kind!=='Box'||s.locked||!enabled(s))return '';
    return '<label class="check"><input type="checkbox" value="'+i+'" '+(i===selected?'checked':'')+'>'+
      (i+1)+' · '+escapeText(s.label)+' · '+s.center.map(Math.round).join(', ')+' cm · '+s.mode+(s.mass?' + mass':'')+'</label>';
  }).join('');
  modal('Fit angled box','<p>Check the steps along one slope. The new box encloses their corners, including gaps. Match collision mode and mass. Locked shapes stay untouched.</p>'+
    '<div id="steps">'+rows+'</div><button id="fitSteps" class="wide primary">Fit checked steps</button>'+
    '<p>For a single sloping panel, fit directly to the entire mesh. Only checked boxes are replaced. Uncheck all to add a new shape.</p><button class="wide" id="fitMesh">Fit entire mesh</button>');
  async function fit(mesh){
    const indices=[...$('steps').querySelectorAll(':checked')].map(input=>Number(input.value));
    try{
      const data={shapes:doc.shapes,indices};
      if(mesh)data.vertices=doc.vertices;
      const result=await work('slope',data,'Fitting angled box…');
      close();record();doc.shapes=result.shapes;select(doc.shapes.length-1);view.focus();
      notify('Preview · P/Y/R '+current().rotation.map(x=>x.toFixed(1)+'°').join(' / ')+' · Ctrl+Z to revert');
    }catch(ex){
      let msg=$('fitError');
      if(!msg){msg=document.createElement('p');msg.id='fitError';$('content').append(msg)}
      msg.textContent=ex.message;
    }
  }
  $('fitSteps').onclick=()=>fit(false);
  $('fitMesh').onclick=()=>fit(true);
};
function generateDialog(){
  const body=doc.asset.endsWith('_Body');
  const replaceable=doc.shapes.filter(s=>(s.kind==='Box'||s.triangle)&&!s.locked&&['vehicle-auto','wireframe-fill','surface-fit'].includes(s.generated)).length;
  modal('Generate from mesh',`<label>Method<select id="method"><option value="surface">Surface · follow exterior panels</option><option value="skin">Mesh skin · exterior and interior</option><option value="volume">Volume · fill the interior</option></select></label>
    <p id="methodHelp"></p>
    <div class="fitSettings">
      <label>Shape budget<input id="limit" type="number" min="1" max="512"></label>
      <label><span id="resolution">Sample spacing (cm)</span><input type="number" min="0.5" max="100" step="0.5" id="cell"></label>
      <label id="skinRow">Thickness (cm)<input id="thickness" type="number" min="0.5" max="50" step="0.5" value="${body?5:3}"></label>
    </div>
    <label class="check" id="wedgeRow"><input type="checkbox" id="wedges">Use triangular prisms on tapered faces</label>
    <label class="check" id="slopeRow"><input type="checkbox" id="slopes" checked>Fit angled boxes on slopes</label>
    <label>Existing collision<select id="policy"><option value="auto">Replace generated shapes (${replaceable})</option><option value="boxes">Replace all unlocked boxes</option><option value="add">Add only</option><option value="all">Replace all unlocked collision</option></select></label>
    <p>Lock shapes to keep them. Replace all unlocked collision also disables original hulls. Review before applying.</p>
    <button id="perform" class="primary wide">Generate preview</button>`);
  function method(){
    const skin=$('method').value==='skin',shell=$('method').value!=='volume';
    $('wedges').checked=skin;$('thickness').value=skin?2:body?5:3;
    $('methodHelp').textContent=skin?'Thin pieces follow all sampled layers, including the cabin. Check coverage and openings. Existing collision can still block them.':shell?'Thin boxes follow slopes and leave the cabin hollow. A higher budget includes smaller surfaces.':'Fills a solid grid. Low budgets can close openings and coarsen detail.';
    $('wedgeRow').hidden=!shell;$('skinRow').hidden=!shell;$('slopeRow').hidden=shell;
    $('resolution').textContent=shell?'Spacing (cm)':'Cell size (cm)';
    $('cell').value=skin?(body?4:2):shell?(body?7.5:3):10;
    $('limit').value=skin?(body?256:64):shell?(body?96:16):24;
  }
  $('method').onchange=method;method();
  $('perform').onclick=async()=>{
    for(const id of ['limit','cell','thickness']){if($(id).closest('[hidden]'))continue;$(id).required=true;if(!$(id).reportValidity())return}
    const data={method:$('method').value,policy:$('policy').value,shapes:doc.shapes,
      triangles:$('wedges').checked,cell:Number($('cell').value),limit:Number($('limit').value),thickness:Number($('thickness').value),slopes:$('slopes').checked};
    close();
    try{
      const {shapes,stats}=await work('fill',data,'Fitting collision to the component…');
      if(JSON.stringify(shapes)!==JSON.stringify(doc.shapes)){
        record();doc.shapes=shapes;$('filter').value='';select(stats.added?stats.first:shapes.findIndex(enabled));
      }
      $('status').textContent=stats.summary;
      notify(stats.summary);
    }catch(ex){error(ex.message)}
  };
}
function tool(action){
  if(action==='fill')return generateDialog();
  const [title,info]={
    merge:['Merge exact boxes','Combine compatible boxes while preserving the occupied volume. Creating new convex hulls requires the Windows editor.'],
    simplify:['Simplify collision','Replace unlocked collision with broader boxes. Small openings may close and vehicle handling can change.'],
    clear:['Delete all unlocked','Clear editable parts so you can start from scratch. Existing cooked hulls are disabled. Locked parts stay intact.']
  }[action];
  modal(title,'<p>'+info+'</p>'+(action==='simplify'?'<label>Target boxes<input id="limit" type="number" min="1" max="256" value="12"></label>':'')+'<button id="perform" class="primary">'+title+'</button>');
  $('perform').onclick=async()=>{
    const limit=Number($('limit')?.value||12);
    if(!Number.isInteger(limit)||limit<1||limit>256)return error('Use 1–256 boxes.');
    close();
    try{
      const result=action==='clear'?doc.shapes.filter(s=>s.locked||s.kind==='Convex'&&!s._cooked&&!s.triangle).map(s=>s.locked?s:{...s,mode:'NoCollision',_cleared:true}):
        (await work(action,{shapes:doc.shapes,fingerprint:doc.fingerprint,limit},title+'…')).shapes;
      if(JSON.stringify(result)===JSON.stringify(doc.shapes))return notify('No changes needed with these settings.');
      const before=doc.shapes.filter(enabled).length;record();doc.shapes=result;select(result.findIndex(s=>!s.locked&&enabled(s)));
      notify(before+' → '+result.filter(enabled).length+' active parts · Ctrl+Z to undo');
    }catch(e){error(e.message)}
  };
};
$('help').onclick=()=>modal('Collision Workshop','<p>Start with <strong>Open PAK</strong> and choose a stock or mod vehicle file. Browser access stays local. For saved projects, select the original PAK again when prompted.</p><p>Drag empty space to orbit, right-drag to pan, and scroll to zoom. Click a part to focus. Drag it to move or drag a colored handle to resize. Hold Shift for one-axis moves or proportional resizing.</p><p>Arrows move along X and Y. Page Up and Page Down adjust Z. Shift gives a smaller step. Right-click to add or paste. F fits the vehicle. Ctrl+Z undoes a change.</p><p>Sample projects are for practice. Export PAK works on imported assets. To install a patch, close the game and move it beside the source PAK. Keep the original installed.</p><p>New PhysX convex hulls need the <a target="_blank" rel="noopener" href="https://github.com/21baronth/utscollisionworkshop">Windows editor</a>. Browser projects store the source filename. If moving to Windows, set the project’s source to the full local PAK path.</p>');
root.addEventListener('keydown',e=>{
  e.stopPropagation();
  if(e.key==='Escape'){$('menu').hidden=true;view.cancel();return}
  if(working||view.dragging()||$('dialog').open||e.target.matches('input,select,textarea'))return;
  const key=e.key.toLowerCase();
  if(e.ctrlKey||e.metaKey){
    const fn={z:()=>e.shiftKey?history(redo,undo):history(undo,redo),y:()=>history(redo,undo),s:()=>$('save').click(),d:duplicate,c:copy,v:()=>paste(view.center())}[key];
    if(fn){e.preventDefault();fn()}return;
  }
  if(key==='delete')remove();
  if(key==='f')view.fit();
  const move={arrowup:[0,1],arrowdown:[0,-1],arrowright:[1,1],arrowleft:[1,-1],pageup:[2,1],pagedown:[2,-1]}[key];
  if(move){e.preventDefault();change(s=>s.center[move[0]]+=move[1]*step*(e.shiftKey?.1:1))}
});
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
return host=>{
  clipboard=null;
  $('menu').hidden=true;
  $('notice').textContent='';
  $('component').textContent=host.label;
  $('guide').textContent=host.vehicleDoc.linked?.length?'Blue = attached parts · edit each separately':'Drag to move · Shift locks an axis · Scroll to zoom';
  $('project').textContent='Load shapes';
  $('save').textContent='Save shapes';
  $('help').onclick=()=>modal('Collision Workshop','<p>Drag a shape to move it or use its handles to resize. Shift constrains movement. Drag empty space to orbit, right-drag to pan, and scroll to zoom.</p><p>Surface fits thin boxes to the exterior. Volume fills the interior. Blue outlines are read-only boxes on attached components. Add triangle creates a solid wedge from three clicks in Side view. Size Y controls width. Add box creates a straight strip. Drag either end to change length and angle, or drag Pitch, Yaw or Roll horizontally. Shift snaps to 5°. Ctrl-drag a handle for symmetric resizing. Mesh skin samples all layers, including interior surfaces. Lock adjusted generated shapes before regenerating. Apply to vehicle replaces collision on this component. Inspect the result in Move and save your vehicle project.</p>');
  $('viewport').focus();
  reset({...host.vehicleDoc,embedded:true});
  $('vehicle').disabled=true;
  $('vehicle').onclick=null;
  $('import').textContent='Cancel';
  $('import').onclick=()=>{if(!dirty||confirm('Discard pending collision edits?')){dirty=false;host.dismiss()}};
  $('export').textContent='Apply to vehicle';
  $('export').onclick=()=>{
    if(working)return;
    try{
      validateProject({...doc,format:'uts-collision-1'});
      dirty=false;
      host.applyShapes(structuredClone(doc.shapes));
    }catch(e){error(e.message)}
  };
  if(doc.changed)error('Mesh changed. Review the fit before applying these shapes again.');
};
}
