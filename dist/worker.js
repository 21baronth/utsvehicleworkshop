const loaded=new Map()
let py,stock,reader=new FileReaderSync()
self.stockLength=()=>stock.size
self.stockRead=(start,n)=>new Uint8Array(reader.readAsArrayBuffer(stock.slice(start,start+n)))
const runtime='https://cdn.jsdelivr.net/pyodide/v0.29.4/full/'
async function boot(){
 importScripts(runtime+'pyodide.js')
 const p=await loadPyodide({indexURL:runtime})
 const zip=await fetch('./Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.30.1-preview.zip?book=4')
 p.unpackArchive(await zip.arrayBuffer(),'zip')
 p.FS.mkdir('paks')
 p.runPython(await (await fetch('./bridge.py?v=0.30.0')).text())
 return p
}
onmessage=async({data:{state,assets,build,archive,mapping,cutId,previewCut,companions}})=>{
 try{
  if(!py)py=await boot()
  const fs=py.FS,write=(name,file)=>fs.writeFile(name,new Uint8Array(reader.readAsArrayBuffer(file)))
  if(cutId){
   py.globals.set('cut_json',JSON.stringify(previewCut))
   postMessage({cutId,seams:previewCut.seams,highlight:JSON.parse(py.runPython('preview_json(json.loads(cut_json))'))})
   return
  }
  if(companions){
   let entries=[],remaining=64*1024*1024
   for(const file of companions){
    const zip=/\.zip$/i.test(file.name)
    if(file.size>(zip?128*1024*1024:remaining))throw Error('Oversized material file')
    const path=zip?'companion.zip':'companion'+file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    if(!/^companion\.(zip|png|jpg|jpeg|mtl)$/.test(path))throw Error('Unsupported material file')
    write(path,file)
    py.globals.set('material_path',path)
    const items=JSON.parse(py.runPython('json.dumps(materials.source.collect([material_path]))'))
    fs.unlink(path)
    for(const [name,b64] of items){
     remaining-=b64.length*0.75
     if(remaining<0)throw Error('Material files exceed 64 MiB')
     entries.push([zip?name:file.name,b64])
    }
   }
   postMessage({entries});return
  }
  if(archive){
   write('import.zip',archive)
   let rows=JSON.parse(py.runPython("import archive_import as archive_tools\njson.dumps(archive_tools.scan('import.zip'))"))
   postMessage({rows});return
  }
  if(mapping){
   py.globals.set('selection',JSON.stringify(mapping))
   const result=py.runPython("list(archive_tools.selected('import.zip',json.loads(selection)))")
   try{postMessage({extracted:result.toJs(),files:JSON.parse(py.runPython("json.dumps(materials.source.collect(['import.zip']))"))})}finally{result.destroy()}
   return
  }
  stock=assets.stock
  if(!stock)throw Error('Select the original game PAK first.')
  function sync(name,path){
   const revision=state.revisions?.[name]
   if(revision&&loaded.get(path)===revision)return
   write(path,assets[name]);loaded.set(path,revision)
  }
  if(state.skin||state.materialPart||Object.values(state.parts).some(i=>i.materials))await py.loadPackage('pillow')
  if(state.skin)sync('skin','skin.png')
  for(let [name,item] of Object.entries(state.parts)){
   if(!/^[A-Za-z]+$/.test(name)||!['obj','glb','fbx'].includes(item.ext))throw Error('Invalid model')
   sync(name,name+'.'+item.ext)
  }
  if(build){
   for(let n of fs.readdir('paks'))if(n.endsWith('.pak'))fs.unlink('paks/'+n)
   if(state.settings.active)for(let f of assets.mods)if(/^[^/\\]+_P\.pak$/i.test(f.name))write('paks/'+f.name,f)
  }
  py.globals.set('request_json',JSON.stringify(state))
  let result=JSON.parse(py.runPython('run(json.loads(request_json),'+(build?'True':'False')+')'))
  if(build&&!result.inspection)result.pak=fs.readFile('output.pak')
  const buffers=result.pak?[result.pak.buffer]:[]
  if(result.scene){
   result.maps={}
   const sizes=JSON.parse(py.runPython('json.dumps({k:v.size for k,v in session.preview_maps.items()})'))
   for(const [key,[w,h]] of Object.entries(sizes)){
    py.globals.set('preview_slot',Number(key))
    const raw=py.runPython('session.preview_maps[preview_slot].tobytes()')
    try{
     const rgb=new Uint8Array(raw.toJs())
     result.maps[key]={w,h,rgb}
     buffers.push(rgb.buffer)
    }finally{raw.destroy()}
   }
  }
  postMessage(result,buffers)
 }catch(e){postMessage({cutId,error:String(e).split('\n').filter(Boolean).slice(-2).join(' ')})}
}
