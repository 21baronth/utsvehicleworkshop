"""Usage: python tests/workspace_controls.py <original game PAK> [body OBJ]."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import Studio,stock_assets,package,compile_car,placement,rotated,ANCHOR,change_hinges,tk,fd,read_vector,sockets
from assembly import hinge
from fitting import BASES,BAY,fit_parts,face_key
from motion import angle
from bay_ui import BayEditor

def test_hatch():
    # The highest point belongs to the spoiler on the rear of this deck.
    corners=[(-210,-60,124),(-210,60,124),(-120,60,112),(-120,-60,112)]
    box=[(-210,-120),(-60,60),(112,124)]
    pivot=hinge('DoorTrunk',box,iter(corners))
    assert pivot==[-120,0,112]
    for step in (10,50,100):
        assert rotated((-90,0,12),angle('DoorTrunk',step))[2]>12
    assert hinge('DoorTrunk',box)[0]==-120
    mesh={0:[tuple((v,(0,0,1),(0,0)) for v in corners[:3])]}
    s=dict(sockets=dict(socTrunkDoor=[0,0,0]),dropGate=True)
    change_hinges({},dict(DoorTrunk=mesh),s,None,'dropGate')
    s['dropGate']=False
    change_hinges({},dict(DoorTrunk=mesh),s,None,'dropGate')
    assert 'DoorTrunk' not in s['fit'] and s['sockets']['socTrunkDoor']==[0,0,0]
    # A surface-only cut can start with the stock socket behind the entire lid.
    flap=mesh[0][0]
    rest=tuple(((0,y,z),(0,0,1),(0,0)) for y,z in ((0,20),(60,20),(60,70)))
    s['sockets']['socTrunkDoor']=[-270,0,186]
    s['fit']['DoorTrunk']=dict(pivot=[-270,0,186],outline=[],fitHinge=True,
                               surface=dict(include=[face_key(v[0] for v in flap)]))
    for _ in range(2):
        groups={'Body':{0:[flap,rest]}}
        fit_parts(None,{},groups,s,ANCHOR,rotated)
        assert s['sockets']['socTrunkDoor'][0]==-120
        assert max(v[0][0] for t in groups['DoorTrunk'][0] for v in t)<=0

def active_sockets(files,label):
    from Build_SIERRA import EXPORT_RECORD_SIZE,export_bytes,property_list,unpack
    pkg=package(files,label)[1]
    mesh=export_bytes(pkg,label)
    props,end=property_list(pkg,mesh)
    array=props['Sockets']
    # Empty lists have many byte matches. Check the native array at its
    # actual offset for these cooked meshes, including count zero.
    assert mesh[end+42:end+42+array.end-array.value]==mesh[array.value:array.end]
    names={start:name for name,start,_ in sockets(pkg)}
    count=unpack('i',mesh,array.value)[0]
    result=set()
    for ref in unpack(f'{count}i',mesh,array.value+4):
        record=pkg.export_offset+(ref-1)*EXPORT_RECORD_SIZE
        result.add(names[unpack('q',pkg.header,record+36)[0]-len(pkg.header)])
    assert len(result)==count
    return result

def test_optional_points(a,files):
    a.tabs.select(1)
    a.socket.set('socHolder2');a.socket_read()
    a.omit_point.invoke()
    assert 'socHolder2' not in a.socket['values'] and a.socket.get()=='socHolder3'
    assert not a.optional_points['socHolder2'].get()
    a.project_step(False)
    assert 'socHolder2' in a.socket['values']
    a.project_step(True)
    assert 'socHolder2' not in a.socket['values']
    a.holder_button.invoke()
    assert set(a.settings()['omittedSockets'])==set(placement.HOLDERS)
    a.positions['socHolder2']=[-75,11,82]
    a.auto_place(True)
    assert a.positions['socHolder2']==[-75,11,82]
    a.include_points(['socSpoiler'],False)
    a.holder_button.invoke()
    assert a.settings()['omittedSockets']==['socSpoiler']
    assert a.positions['socHolder2']==[-75,11,82]
    a.include_points(placement.OPTIONAL,True)
    assert 'omittedSockets' not in a.settings()
    a.socket.set('socShovel');a.socket_read()
    assert a.shovel_toggle.instate(['!disabled']) and a.rot.instate(['!disabled'])
    a.set(a.loc,'-215 -64 110');a.set(a.rot,'90 4 85');a.socket_apply()
    a.shovel_toggle.invoke()
    assert 'socShovel' not in a.socket['values']
    a.shovel_toggle.invoke()
    assert a.positions['socShovel']==[-215,-64,110] and a.rotations['socShovel']==[90,4,85]
    a.socket.set('socShovel');a.socket_read()
    a.auto_place(False)
    assert a.positions['socShovel']!=[-215,-64,110]
    a.project_step(False)
    assert a.positions['socShovel']==[-215,-64,110]
    a.tabs.select(0);a.reset()

def test_shovel(files,lid):
    from math import isclose
    from shovel import sync
    s={'sockets':{'socTrunkDoor':[-205,0,110]}}
    sync(files,{},s)
    assert s['sockets']['socShovel'][0]<-205
    s['sockets']['socShovel']=[-215,-64,110]
    s['rotations']['socShovel']=[90,4,85]
    s['sockets']['socTrunkDoor'][0]-=15
    sync(files,{},s)
    assert s['sockets']['socShovel']==[-230,-64,110]
    omitted=deepcopy(s)
    omitted['omittedSockets']=['socShovel']
    omitted['sockets']['socTrunkDoor'][0]+=20
    sync(files,{},omitted)
    assert omitted['sockets']['socShovel']==s['sockets']['socShovel']
    flat={'sockets':{'socTrunkDoor':[0,0,0]}}
    deck={0:[tuple((p,(0,0,1),(0,0)) for p in ((-90,-80,3),(-90,80,3),(0,80,3)))]}
    sync(files,{'DoorTrunk':deck},flat)
    assert flat['sockets']['socShovel'][2]>3 and flat['rotations']['socShovel']==[0,0,90]
    for mode in (False,True):
        s['dropGate']=mode
        out=compile_car(files,'Hamster','VWTEST028',{'DoorTrunk':lid},s)
        p=package(out,'SM_Car_VWTEST028_DoorTrunk')[1]
        data,=[data for key,_,data in sockets(p) if key=='socShovel']
        assert read_vector(p,data,'RelativeLocation')==(-10,-64,0)
        assert read_vector(p,data,'RelativeRotation','Rotator')==(90,4,85)
        assert all(isclose(v,.9,abs_tol=1e-5) for v in read_vector(p,data,'RelativeScale'))
        assert not any('Shovel' in path for path in out)


def test_dispatch(files,lid):
    stock=active_sockets(files,'SM_Car_Hamster_Body')
    assert set(placement.BODY_OPTIONAL)<=stock
    panel=active_sockets(files,'SM_Car_Hamster_DoorTrunk')
    assert 'socShovel' in panel and 'socShovel' not in stock
    for omit in (['socHolder3'],list(placement.OPTIONAL)):
        settings=dict(omittedSockets=omit+['socDriver','WheelFL','socEngine'],doorCount=2,
                      sockets=dict(socBedbox=[-60,0,125]))
        out=compile_car(files,'Hamster','VWTEST025',{'Bedbox':lid},settings)
        assert active_sockets(out,'SM_Car_VWTEST025_Body')==(
            stock.union({'socBedbox'})-set(omit)-{'socDoorLeft_Rear','socDoorRight_Rear'})
        remaining=panel-set(omit).intersection({'socShovel'})
        if set(placement.HOLDERS)<=set(omit):remaining-=set(placement.HOLDERS)
        assert active_sockets(out,'SM_Car_VWTEST025_DoorTrunk')==remaining
        assert active_sockets(out,'SM_Car_VWTEST025_Bedbox')==panel-{'socShovel'}-set(placement.HOLDERS)
    for count in (0,2,4):
        for off in (['Hood'],['DoorTrunk'],['Hood','DoorTrunk']):
            for groups in ({},{'Bedbox':lid}):
                s=dict(sockets=dict(socBedbox=[-60,0,125]),disabledPanels=off,doorCount=count)
                out=compile_car(files,'Hamster','VWTEST025',groups,s)
                assert package(out,'CAR_VWTEST025')[1]
                assert ('socShovel' in active_sockets(out,'SM_Car_VWTEST025_DoorTrunk'))==('DoorTrunk' not in off)

class HiddenDialog(tk.Toplevel):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.withdraw()
    def grab_set(self):pass

def test_workspace(stock,model=None):
    files=stock_assets(stock)
    root=tk.Tk()
    root.withdraw()
    with patch.object(Studio,'guard',lambda self,fn:fn()),patch.object(tk,'Toplevel',HiddenDialog):
        try:
            a=Studio(root,files,stock.parent)
            root.update()
            test_shovel(files,a.orig['DoorTrunk'])
            test_dispatch(files,a.orig['DoorTrunk'])
            test_optional_points(a,files)
            from standalone import tune
            from Handling import wheel_templates, property_list
            from mesh import export_bytes, unpack
            from tire_fit import FIRM_SPRINGS, EXTRA_DAMPING
            def suspension():
                car = package(files, 'CAR_Hamster')[1]
                tune(car, a.settings())
                values = {}
                for corner, label in wheel_templates(car).items():
                    data = export_bytes(car, label)
                    fields = property_list(car, data)[0]
                    values[corner] = tuple(round(unpack('f', data, fields[k].value)[0], 3)
                                           for k in ('SpringStrength', 'ShockAbsorption'))
                return values
            original = suspension()
            a.set_suspension(EXTRA_DAMPING)
            assert set(suspension().values()) == {(150., 9.45)}
            a.set_suspension(FIRM_SPRINGS)
            assert set(suspension().values()) == {(180., 5.6)}
            a.link_damping.set(False)
            a.link_shocks()
            a.set(a.rear_damping, 50)
            a.update()
            split = suspension()
            assert split['FL'] == split['FR'] == (180., 5.6)
            assert split['RL'] == split['RR'] == (180., 3.5)
            a.set_suspension({})
            assert suspension() == original
            a.project_step(False)
            assert suspension() == split
            a.project_step(True)
            assert suspension() == original
            # Profile selection is a preview. Commit all handling fields as
            # one edit, then read the patched front and rear templates.
            current=deepcopy(a.settings())
            a.handling.choice.set('Heavy cargo')
            a.handling.preview()
            assert a.settings()==current
            a.handling.button.invoke()
            cargo=suspension()
            assert cargo['FL']==cargo['FR']==(187.5,8.05)
            assert cargo['RL']==cargo['RR']==(187.5,9.45)
            a.project_step(False)
            assert a.settings()==current
            a.project_step(True)
            assert suspension()==cargo
            for name,item in a.handling.profiles.items():
                a.handling.choice.set(name)
                a.handling.preview()
                a.handling.button.invoke()
                s=a.settings()
                assert a.handling.choice.get()==name
                assert all(s[key]==value for key,value in item['values'].items())
                assert s.get('rearDamping')==item['values'].get('rearDamping')
                assert all(s[k]==current[k] for k in ('Mass','drive','Wheelbase','Track','Height','AxleShift','tireFit','tireStop'))
            a.handling.choice.set('Stock handling')
            a.handling.preview()
            a.handling.button.invoke()
            assert a.settings()==current
            for base in BASES:
                a.vehicle_base.set(base);a.change_vehicle_base()
                assert a.settings()['vehicleBase']==base and a.generated['Body']
                assert compile_car(files,'Hamster','VWTEST025',a.groups,a.settings())
                if 'DoorTrunk' in a.groups:
                    vertices=[v[0] for ts in a.groups['DoorTrunk'].values() for tri in ts for v in tri]
                    assert not a.settings()['dropGate']
                    assert sum(rotated(v,angle('DoorTrunk',100))[2]-v[2] for v in vertices)>0,base
            a.vehicle_base.set('Pickup');a.change_vehicle_base()
            if model:
                a.lift_hatch()
                a.vehicle_base.set('Hamster');a.change_vehicle_base()
                assert 'DoorTrunk' not in a.fit
                with patch.object(fd,'askopenfilename',return_value=str(model)):a.load()
                for value in (True,False):
                    a.hinge_modes['dropGate'].set(value)
                    a.switch_hinges('dropGate')
                    assert 'DoorTrunk' not in a.ranges
            old=a.generated['Body']
            a.collisionParts['Body']={'shapes':[]}
            a.base.set('Sparrow');a.base_read();a.apply_frame()
            assert a.generated['Body']!=old and a.detail.get()=='Surface'
            assert a.placement_settings['previousCollision']['Body']=={'shapes':[]} and not a.collisionParts
            a.tabs.select(1);root.update()
            a.socket.set('socDriver');a.socket_read()
            assert a.cabin_view
            a.socket_step(1);assert a.cabin_view
            a.socket_step(1);a.socket_step(1);assert not a.cabin_view
            a.auto_place(True)
            a.socket.set('socEngine');a.socket_read()
            dlg=BayEditor(a)
            def key(k,flags=0):dlg.key(SimpleNamespace(keysym=k,state=flags,widget=dlg.cv))
            for i,n in enumerate(BAY):
                dlg.refresh(index=i)
                original=deepcopy(dlg.mounts[n])
                dlg.rotating.set(False)
                key('Up');key('r');key('Right');key('Up',1);key('Prior')
                changed=deepcopy(dlg.mounts[n])
                assert round(changed[0][0]-original[0][0],4)==1
                assert [round(x-y,4) for x,y in zip(changed[1],original[1])]==[10,1,1]
                key('Home');assert dlg.mounts[n]==original
                key('z',4);assert dlg.mounts[n]==changed
                key('y',4);assert dlg.mounts[n]==original
                key('z',4)
            dlg.apply()
            s=a.settings()
            out=compile_car(files,'Hamster','VWTEST025',a.groups,s)
            p=package(out,'SM_Car_VWTEST025_Body')[1]
            read={n:read_vector(p,d,'RelativeRotation','Rotator') for n,_,d in sockets(p) if n in BAY}
            for n in BAY:assert all(abs(x-y)<.0001 for x,y in zip(s['rotations'][n],read[n]))
            a.tabs.select(7);root.update()
            a.lift_hatch()
            assert not a.settings()['dropGate']
            assert a.opening['DoorTrunk'].get()==100
            a.enabled_panels['DoorTrunk'].set(False);a.panel_enabled('DoorTrunk')
            assert 'DoorTrunk' not in a.groups and 'DoorTrunk' not in a.ranges
            assert ANCHOR['DoorTrunk'] not in a.socket['values']
            assert 'socShovel' not in a.socket['values'] and a.shovel_toggle.instate(['disabled'])
            a.project_step(False)
            assert 'DoorTrunk' in a.ranges
            a.project_step(True)
            assert 'DoorTrunk' not in a.ranges
        finally:root.destroy()

if __name__=='__main__':
    test_hatch()
    test_workspace(*[Path(a).resolve() for a in sys.argv[1:]])
    print('Base selection, collision refit, sockets, rotation export, panel undo and lid dispatch passed')
