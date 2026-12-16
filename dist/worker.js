const loaded=new Map()
let py,stock,reader=new FileReaderSync()
self.stockLength=()=>stock.size
self.stockRead=(start,n)=>new Uint8Array(reader.readAsArrayBuffer(stock.slice(start,start+n)))
const runtime='https://cdn.jsdelivr.net/pyodide/v0.29.4/full/'
async function boot(){
 importScripts(runtime+'pyodide.js')
 const p=await loadPyodide({indexURL:runtime})
 const zip=await fetch('./Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.26.3.zip')
 p.unpackArchive(await zip.arrayBuffer(),'zip')
 p.FS.mkdir('paks')
 p.runPython(await (await fetch('./bridge.py?v=0.26.3')).text())
 return p
}
onmessage=async({data:{state,assets,build,archive,mapping,cutId,previewCut}})=>{
 try{
  if(!py)py=await boot()
  const fs=py.FS,write=(name,file)=>fs.writeFile(name,new Uint8Array(reader.readAsArrayBuffer(file)))
  if(cutId){
   py.globals.set('cut_json',JSON.stringify(previewCut))
   postMessage({cutId,seams:previewCut.seams,highlight:JSON.parse(py.runPython('preview_json(json.loads(cut_json))'))})
   return
  }
  if(archive){
   write('import.zip',archive)
   let rows=JSON.parse(py.runPython("import archive_import as archive_tools\njson.dumps(archive_tools.scan('import.zip'))"))
   postMessage({rows});return
  }
  if(mapping){
   py.globals.set('selection',JSON.stringify(mapping))
   const result=py.runPython("list(archive_tools.selected('import.zip',json.loads(selection)))")
   try{postMessage({extracted:result.toJs()})}finally{result.destroy()}
   return
  }
  stock=assets.stock
  if(!stock)throw Error('Select the original game PAK first.')
  function sync(name,path){
   const revision=state.revisions?.[name]
   if(revision&&loaded.get(path)===revision)return
   write(path,assets[name]);loaded.set(path,revision)
  }
  if(state.skin){await py.loadPackage('pillow');sync('skin','skin.png')}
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
  if(build)result.pak=fs.readFile('output.pak')
  postMessage(result,build?[result.pak.buffer]:[])
 }catch(e){postMessage({cutId,error:String(e).split('\n').filter(Boolean).slice(-2).join(' ')})}
}
