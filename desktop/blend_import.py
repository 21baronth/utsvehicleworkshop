"""Convert a user-selected .blend with the user's local Blender in background mode."""
import hashlib,os,shutil,subprocess,tempfile
from pathlib import Path

def executable():
    # Never search the imported model directory or run a program named by a project.
    options=[os.environ.get('UTS_BLENDER')]
    options+=sorted((Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Blender Foundation').glob('Blender */blender.exe'),reverse=True)
    steam=Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Steam/steamapps/common/Blender/blender.exe'
    options.append(steam)
    options.append(shutil.which('blender.exe',path=os.environ.get('PATH','')))
    for value in options:
        if value and Path(value).is_absolute() and Path(value).is_file():return str(value)
    raise ValueError('Install Blender or set UTS_BLENDER to its full executable path. You can also export GLB in Blender and import it here.')

def convert(path):
    source=Path(path).resolve(strict=True)
    if source.suffix.lower()!='.blend':raise ValueError('Choose a Blender project')
    cache=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'UTSVehicleWorkshop'/'Imported'
    cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        out=Path(folder)/'vehicle.glb'
        command=[executable(),'--background','--factory-startup','--disable-autoexec',
                 '--python-exit-code','1','--python',str(Path(__file__).resolve()),'--',str(source),str(out)]
        result=subprocess.run(command,cwd=folder,timeout=180,capture_output=True,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode or not out.exists():
            raise ValueError('Blender could not convert this scene. Check its version and visible meshes, or export GLB manually.')
        if out.stat().st_size>128*1024*1024:raise ValueError('Converted GLB exceeds 128 MiB')
        dest=cache/(hashlib.sha256(out.read_bytes()).hexdigest()+'.glb')
        out.replace(dest)
        return str(dest)

if __name__=='__main__':
    import bpy,sys
    src,dst=sys.argv[sys.argv.index('--')+1:]
    bpy.ops.wm.open_mainfile(filepath=src,load_ui=False,use_scripts=False)
    bpy.ops.export_scene.gltf(filepath=dst,export_format='GLB',export_yup=True,
                              export_apply=True,use_visible=True,export_animations=False)
