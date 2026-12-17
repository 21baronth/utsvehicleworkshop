// Read only the slices requested by the PAK parser, even for multi-GB archives.
const runtime = 'https://cdn.jsdelivr.net/pyodide/v0.29.4/full/';
let ready, serial = 0;
async function init() {
  importScripts(runtime + 'pyodide.js');
  const py = await loadPyodide({indexURL:runtime});
  const response=await fetch('../../Barons-Vehicle-Workshop-Under-the-Sand-Edition-Windows-0.28.0.zip');
  if(!response.ok)throw Error('Cannot load the vehicle editor package');
  py.unpackArchive(await response.arrayBuffer(),'zip');
  py.runPython('from cw.reader import run, json');
  return py;
}
onmessage = async ({data:{action, data}}) => {
  try {
    const py = await (ready ||= init().catch(error => {ready=null; throw error}));
    if (action === 'index') {
      const dir = '/game' + serial++;
      py.FS.mkdir(dir);
      const blobs = data.files.map((file,i) => ({name:i+'.pak',data:file}));
      py.FS.mount(py.FS.filesystems.WORKERFS, {blobs}, dir);
      data = {paths:blobs.map(b=>dir+'/'+b.name)};
    }
    if (action==='merge'||(action==='fill'&&data.method==='volume')) await py.loadPackage('numpy');
    py.globals.set('payload',JSON.stringify([action,data]));
    const result = JSON.parse(py.runPython('json.dumps(run(*json.loads(payload)),allow_nan=False)'));
    if (action === 'export') {
      result.bytes=py.FS.readFile('/patch.pak');
      py.FS.unlink('/patch.pak');
    }
    postMessage({result},result.bytes?[result.bytes.buffer]:[]);
  } catch(error) {
    console.error(error);
    postMessage({error:error.message.split('\n').filter(Boolean).at(-1)});
  }
};
