let py,stock,reader=new FileReaderSync()
self.stockLength=()=>stock.size
self.stockRead=(start,n)=>new Uint8Array(reader.readAsArrayBuffer(stock.slice(start,start+n)))
const runtime='https://cdn.jsdelivr.net/pyodide/v0.29.4/full/'
async function boot(){
 importScripts(runtime+'pyodide.js')
 const p=await loadPyodide({indexURL:runtime})
 const zip=await fetch('./UTS_Vehicle_Workshop_0.5.1.zip')
 p.unpackArchive(await zip.arrayBuffer(),'zip')
 p.FS.mkdir('paks')
 p.runPython(await (await fetch('./bridge.py')).text())
 return p
}
onmessage=async({data:{state,assets,build,archive,mapping}})=>{
 try{
  if(!py)py=await boot()
  const fs=py.FS,write=(name,file)=>fs.writeFile(name,new Uint8Array(reader.readAsArrayBuffer(file)))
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
  if(state.skin){await py.loadPackage('pillow');write('skin.png',assets.skin)}
  for(let [name,item] of Object.entries(state.parts)){
   if(!/^[A-Za-z]+$/.test(name)||!['obj','glb','fbx'].includes(item.ext))throw Error('Invalid model')
   write(name+'.'+item.ext,assets[name])
  }
  if(build){
   for(let n of fs.readdir('paks'))if(n.endsWith('.pak'))fs.unlink('paks/'+n)
   if(state.settings.active)for(let f of assets.mods)if(/^[^/\\]+_P\.pak$/i.test(f.name))write('paks/'+f.name,f)
  }
  py.globals.set('request_json',JSON.stringify(state))
  let result=JSON.parse(py.runPython('run(json.loads(request_json),'+(build?'True':'False')+')'))
  if(build)result.pak=fs.readFile('output.pak')
  postMessage(result)
 }catch(e){postMessage({error:String(e).split('\n').filter(Boolean).slice(-2).join(' ')})}
}
