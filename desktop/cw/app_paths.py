"""Portable game discovery and a user-selected installation folder."""
import json,os,re
from pathlib import Path

HOME=Path(__file__).resolve().parent
SETTINGS=HOME/'settings.json'

def valid_game(path):
    return (Path(path)/'UnderTheSandREDUX/Content/Paks').is_dir()

def game_root():
    candidates=[]
    if os.environ.get('UTS_GAME_DIR'):candidates.append(Path(os.environ['UTS_GAME_DIR']))
    try:candidates.append(Path(json.loads(SETTINGS.read_text(encoding='utf-8'))['game_folder']))
    except (OSError,ValueError,KeyError):pass
    steam=[]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
            steam.append(Path(winreg.QueryValueEx(key,'SteamPath')[0]))
    except OSError:pass
    for env in ('ProgramFiles(x86)','ProgramFiles'):
        if os.environ.get(env):steam.append(Path(os.environ[env])/'Steam')
    for root in list(steam):
        try:
            text=(root/'steamapps/libraryfolders.vdf').read_text(encoding='utf-8')
            steam.extend(Path(p.replace('\\\\','\\')) for p in re.findall(r'"path"\s*"([^"]+)"',text))
        except OSError:pass
    candidates.extend(p/'steamapps/common/UNDER the SAND' for p in steam)
    candidates.extend([HOME,HOME.parent])
    return next((p for p in candidates if valid_game(p)),HOME/'game-not-selected')

def set_game(path):
    path=Path(path).resolve()
    if not valid_game(path):raise ValueError('Select the UNDER the SAND folder containing UnderTheSandREDUX/Content/Paks.')
    SETTINGS.write_text(json.dumps({'game_folder':str(path)},indent=2),encoding='utf-8')
    os.environ['UTS_GAME_DIR']=str(path)
