"""Run with the original WindowsNoEditor PAK. No vehicle assets are needed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import ANCHOR,change_hinges,rotated
from assembly import hinge
from motion import swings,angle
from standalone import stock_assets,compile_car,package,export_bytes,property_list,body_triangles
from PakKit import unpack


def check_motion():
    box=[(-260,-250),(-70,70),(60,110)]
    opts=dict(dropGate=True,rearHinges=True)
    assert hinge('DoorTrunk',box)[2]==110
    assert hinge('DoorTrunk',box,None,opts)[2]==60
    spec=swings(opts,{'Bedbox':{}})
    assert rotated((0,0,50),angle('DoorTrunk',100,spec))[0]==-50
    assert rotated((-40,0,0),angle('Bedbox',100,spec))[2]>38
    for side,sign in [('Left',-1),('Right',1)]:
        key='DoorRear'+side
        assert hinge(key,box,None,opts)[0]==-260
        assert rotated((40,0,0),angle(key,100,spec))[1]*sign>35
    assert 'Bedbox' not in swings({},{})


def check_textures(files):
    from PIL import Image
    from tempfile import TemporaryDirectory
    from standalone import custom_atlas,native_color
    from SierraMesh import material_records
    from BadgerGeometry import read_lod
    with TemporaryDirectory() as temp:
        skin=Path(temp)/'paint.png'
        Image.new('RGB',(16,16),'#2573ab').save(skin)
        uid='VWTEST024'
        out={}
        custom_atlas(files,out,uid,skin)
        assert len(out)==5 and any(k.endswith('Skin.ubulk') for k in out)
        # A door can have paint, local atlas trim and a user skin together.
        tri=tuple((p,(0,0,1),uv) for p,uv in zip(
            [(0,0,0),(0,1,0),(1,0,0)],[(.25,.5),(.5,.5),(.25,.75)]))
        assert all(native_color(files,k,tri).startswith('#') for k in (96,97,98))
        groups={'DoorFrontLeft':{k:[tri] for k in (0,96,97,98,99)}}
        out=compile_car(files,'Hamster',uid,groups,dict(skin=skin))
        name='SM_Car_'+uid+'_DoorFrontLeft'
        mesh=package(out,name)[1]
        mats=material_records(mesh,export_bytes(mesh,name))[1]
        _,_,coords,sections=read_lod(mesh,name)
        assert set(coords)=={v[2] for v in tri}
        assert [mesh.imports[-mats[k][0]-1] for k,f in sections if f]==[
            'MAT_CarPaint','Mat_PolygonStreetRacer_01_A','Mat_PolygonFarm_01_A','MAT_Metal','MAT_'+uid+'Skin']


def check_fuel_cap(files):
    from standalone import fuel_mount,preview_fuel_cap,PICKUP_CAP_SCALE
    from Build_SIERRA import read_vector
    center=[-85.555,-89.365,86.26]
    settings=dict(sockets={'socFuelCap':center})
    for donor,mesh,faces in [(None,'BP_GasTank_Hamster_C',68),('Pickup','BP_CarGasTank_C',28)]:
        if donor:settings['fuelCap']=donor
        assert len(preview_fuel_cap(files,settings))==faces
        out=compile_car(files,'Hamster','VWTEST024',{},settings)
        assert not any('/GasTank/' in k or 'GasTankCap' in k for k in out)
        car=package(out,'CAR_VWTEST024')[1]
        data=export_bytes(car,'childGasTank_GEN_VARIABLE')
        ref=unpack('i',data,property_list(car,data)[0]['ChildActorClass'].value)[0]
        assert car.imports[-ref-1]==mesh
        expected=[-73.9177,-89.6254,86.0396] if donor else center
        assert all(abs(x-y)<1e-4 for x,y in zip(fuel_mount(car),expected))
        scale=read_vector(car,data,'RelativeScale3D')
        if donor:assert all(abs(x-y)<1e-6 for x,y in zip(scale,PICKUP_CAP_SCALE))
        else:assert scale is None
    assert center==[-85.555,-89.365,86.26]


def check_assets(stock):
    files=stock_assets(stock)
    check_textures(files)
    check_fuel_cap(files)
    name='SM_Car_Hamster_DoorTrunk'
    hatch=body_triangles(package(files,name)[1],name)
    check_saved_hatch(files,hatch)
    s=dict(sockets=dict(socTrunkDoor=[-250,0,115],socBedbox=[-60,0,125]),dropGate=True,rearHinges=True)
    change_hinges({},dict(DoorTrunk=hatch),s,None,'dropGate')
    assert [round(a+b,4) for a,b in zip(s['sockets']['socTrunkDoor'],s['fit']['DoorTrunk']['shift'])]==[-250,0,115]
    for doors in (0,2,4):
        out=compile_car(files,'Hamster','VWTEST024',dict(Bedbox=hatch),dict(s,doorCount=doors))
        body='SM_Car_VWTEST024_Body'
        p=package(out,body)[1]
        d=export_bytes(p,body)
        a=property_list(p,d)[0]['Sockets']
        assert d.count(d[a.value:a.end])==2
        assert unpack('i',d,a.end-4)[0]==p.export_count
        for item,prop,fmt,expected in [('Bedbox_VWTEST024','OpeningAngle','f',-78),
                                     ('TrunkDoor_VWTEST024','OpeningAngle','f',90),
                                     ('Door_VWTEST024RearLeft','RotationDirection','i',-1),
                                     ('Door_VWTEST024RearRight','RotationDirection','i',1)]:
            label='ITEM_Car'+item
            p=package(out,label)[1]
            data=export_bytes(p,'Default__'+label+'_C')
            tags=property_list(p,data)[0]
            assert unpack(fmt,data,tags[prop].value)[0]==expected
            if item.startswith('Bedbox'):
                for key,offset in [('ToSocket',0),('CanAttachTo_Sockets',4)]:
                    start=tags[key].value+offset
                    assert data[start:start+8]==p.fname('socBedbox')


def check_saved_hatch(files,hatch):
    from hatch_state import PARENT,MARKER,remember_hatch
    from copy import deepcopy
    uid='VWTEST024'
    private='_ITEM_Trunk_'+uid
    donor=deepcopy(files.library)
    opts=dict(sockets=dict(socTrunkDoor=[-250,0,115],socBedbox=[-60,0,125]))
    for groups,overrides,enabled in [
            ({},{},False), (dict(Bedbox=hatch),{},False),
            (dict(DoorTrunk=hatch),dict(disabledPanels=['DoorTrunk']),False),
            (dict(DoorTrunk=hatch),{},True),
            (dict(DoorTrunk=hatch,Bedbox=hatch),dict(dropGate=True),True)]:
        out=compile_car(files,'Hamster',uid,groups,dict(opts,**overrides))
        assert files.library==donor
        assert not any(Path(path).stem in {PARENT,'BP_SaveController'} for path in out)
        assert any(Path(path).stem==private for path in out)==enabled
        child=package(out,'ITEM_CarTrunkDoor_'+uid)[1]
        assert (private+'_C' in child.imports)==enabled
        assert (PARENT+'_C' in child.imports)!=enabled
        if 'Bedbox' in groups:
            lid=package(out,'ITEM_CarBedbox_'+uid)[1]
            assert PARENT+'_C' in lid.imports and private+'_C' not in lid.imports
        if enabled:
            parent=package(out,private)[1]
            script=export_bytes(parent,'ExecuteUbergraph_'+private)
            assert script.count(MARKER.encode()+b'\0')==2
            assert {'Map_Add','Map_Remove','Map_Find'}<=set(parent.imports)
            assert script[24:40]==parent.fname('IntProperty')+parent.fname('EntryPoint')
    # Refuse an unknown script before changing its names, imports or exports.
    parent=package(files.library,PARENT)[1]
    parent.exports[parent.export_entry('ExecuteUbergraph_'+PARENT)[2]+2406]^=1
    before=bytes(parent.header),bytes(parent.exports)
    try:remember_hatch(parent)
    except ValueError as err:assert 'Unsupported stock trunk timeline' in str(err)
    else:raise AssertionError('Unexpected stock script was accepted')
    assert (parent.header,parent.exports)==before


if __name__=='__main__':
    check_motion()
    check_assets(Path(sys.argv[1]))
    print('Pickup pivots, material slots, fuel caps and runtime socket tables passed')
