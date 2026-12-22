"""Pass one or more exported Camaro two-door PAKs after the stock archive."""
import json,sys
from pathlib import Path
from struct import unpack_from
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from standalone import (stock_assets,package,export_bytes,property_list,read_vector,
    compile_car,read_pak,DOOR_SOCKETS,sockets,ROOT,body_triangles,mesh_label)
from fitting import (inactive_doors,cabin_layout,fit_parts,door_modes,weld_doors,
    SIDE_DOORS,DOOR_STATES,right_entry)
from itertools import product
from placement import steps
from studio import ANCHOR,rotated


def check(out,uid,count):
    active=tuple(range(count)) if isinstance(count,int) else tuple(count)
    car=package(out,'CAR_'+uid)[1]
    data=export_bytes(car,'ExecuteUbergraph_CAR_'+uid)
    # Run the cooked sequence dispatch up to each of the six stock factory blocks.
    stack=[]
    pc=15
    for _ in range(6):
        if pc==40:break
        op,target=unpack_from('<BI',data,3103+pc+8)
        if op==6:
            pc=target
            break
        assert op==76
        stack.append(target)
        pc+=5
    assert [pc,*reversed(stack)]==[40+414*i for i in (*active,4,5)]
    name='SM_Car_'+uid+'_Body'
    body=package(out,name)[1]
    mesh=export_bytes(body,name)
    tag=property_list(body,mesh)[0]['Sockets']
    names={pos:key for key,pos,_ in sockets(body)}
    live=set()
    for i in range(unpack_from('<i',mesh,tag.value)[0]):
        ref=unpack_from('<i',mesh,tag.value+4+i*4)[0]
        pos=unpack_from('<q',body.header,body.export_offset+(ref-1)*104+36)[0]-len(body.header)
        live.add(names[pos])
    assert set(DOOR_SOCKETS.values())&live=={DOOR_SOCKETS[SIDE_DOORS[i]] for i in active}
    assert {'socWindshield','socTrunkDoor','socHood','WheelFL','WheelRR'}<=live
    return car


def verify_modes():
    # Test each of 3^4 combinations with four distinct textured panels.
    def vertex(x,z):return ((x,-90,z),(0,-1,0),(x/10,z/10))
    tri=(vertex(0,0),vertex(10,0),vertex(0,10))
    panes={k:{1:[tri]} for k in SIDE_DOORS}
    pins={ANCHOR[k]:[i,-90,2] for i,k in enumerate(SIDE_DOORS)}
    for states in product(DOOR_STATES,repeat=4):
        modes=dict(zip(SIDE_DOORS,states))
        s=dict(doorModes=modes,sockets=pins,autoBacking=False)
        assert door_modes(s)==modes
        enabled={k for k in SIDE_DOORS if modes[k]=='functional'}
        assert right_entry(s)==('DoorFrontRight' in enabled and 'DoorFrontLeft' not in enabled)
        assert {r[0] for r in steps(s,ANCHOR)}=={ANCHOR[k] for k in enabled}
        groups={'Body':{0:[tri]}}
        fit_parts(None,{},groups,s,ANCHOR,rotated,panes)
        weld_doors(groups,{},s,ANCHOR,True)
        assert set(groups)==enabled|{'Body'}
        assert groups['Body'].get(1,[])==[tri]*states.count('fixed')
        assert all(panes[k]=={1:[tri]} for k in SIDE_DOORS)
    # A traced opening stays open when its skin is removed and fills when fixed.
    side=SIDE_DOORS[0]
    pins[ANCHOR[side]]=[2,-90,2]
    outline=dict(outline=[[2,2],[4,2],[4,4],[2,4]],pivot=pins[ANCHOR[side]])
    for mode,expected in [('removed',46),('fixed',50),('functional',46)]:
        s=dict(doorModes={side:mode},sockets=pins,fit={side:outline},autoBacking=False)
        groups={'Body':{99:[tri]}}
        fit_parts(None,{},groups,s,ANCHOR,rotated)
        weld_doors(groups,{},s,ANCHOR,True)
        assert (side in groups)==(mode=='functional')
        area=0
        for t in groups['Body'][99]:
            a,b,c=[v[0] for v in t]
            area+=abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))/2
            for (x,y,z),n,(u,v) in t:
                assert abs(u*10-x)<1e-6 and abs(v*10-z)<1e-6
        assert abs(area-expected)<1e-6
    for bad in (True,[],{'Hood':'fixed'},{side:'false'},{side:None}):
        try:inactive_doors(dict(doorModes=bad))
        except ValueError:continue
        raise AssertionError(bad)


def verify(files):
    verify_modes()
    def counts(archive,uid,part):
        name=mesh_label('Hamster',part).replace('Hamster',uid)
        mesh=body_triangles(package(archive,name)[1],name)
        return {slot:len(tris) for slot,tris in mesh.items()}
    for i,part in enumerate(SIDE_DOORS):
        built=compile_car(files,'Hamster','VWTEST015',{},dict(doorModes={part:'fixed'}))
        check(built,'VWTEST015',[j for j in range(4) if j!=i])
        expected=counts(files,'Hamster','Body')
        for slot,n in counts(files,'Hamster',part).items():expected[slot]=expected.get(slot,0)+n
        assert counts(built,'VWTEST015','Body')==expected
    for flags in product([False,True],repeat=4):
        modes={k:'functional' if flag else 'removed' for k,flag in zip(SIDE_DOORS,flags)}
        built=compile_car(files,'Hamster','VWTEST015',{},dict(doorModes=modes))
        car=check(built,'VWTEST015',tuple(i for i,flag in enumerate(flags) if flag))
        if flags[1] and not flags[0]:
            for key in ['boxEnterLeft','boxExitLeft','arrExitPosition']:
                assert read_vector(car,export_bytes(car,key+'_GEN_VARIABLE'),'RelativeLocation')[1]>0
    print('81 door configurations, cut skin UVs and 16 cooked factory/socket combinations passed')
    for count in range(5):
        built=compile_car(files,'Hamster','VWTEST015',{},dict(doorCount=count))
        check(built,'VWTEST015',count)
    for bad in (-1,5,2.5,True):
        try:inactive_doors(dict(doorCount=bad))
        except ValueError:continue
        raise AssertionError(bad)
    assert not inactive_doors({}) and not cabin_layout({}, {})['trim']
    triangle=tuple((p,(0,0,1),(0,0)) for p in [(0,0,150),(10,5,150),(0,5,150)])
    groups={'Body':{0:[triangle]}}
    fit_parts(files,{},groups,dict(doorCount=2),ANCHOR,rotated,{'DoorRearLeft':{1:[triangle]}})
    assert 'DoorRearLeft' not in groups and groups['Body'][1]==[triangle]
    print('All door counts, mounts, legacy defaults and fixed side glass passed')


def check_coupe(path):
    out=read_pak(path)
    manifest=json.loads(next(v for k,v in out.items() if k.startswith(ROOT+'VWManifest/')))
    s=manifest['settings']
    assert s['doorCount']==2 and s['cabin']=='minimal'
    car=check(out,manifest['uid'],2)
    for name in ('childSunVisorLeft','childSunVisorRight','meshGearStick','meshHandbrake','armInside','actorScaleSpeedometer'):
        data=export_bytes(car,name+'_GEN_VARIABLE')
        tags=property_list(car,data)[0]
        if name.startswith('child'):
            for k in ('ChildActorClass','ChildActorTemplate'):assert unpack_from('<i',data,tags[k].value)==(0,)
        elif name.startswith('mesh'):assert data[tags['bVisible'].start+24]==0
        elif name=='armInside':assert 137<read_vector(car,data,'RelativeLocation')[2]<139
        else:assert 110<read_vector(car,data,'RelativeLocation')[2]<113
    print(path.name,'coupe door dispatch, live sockets and fitted controls passed')


if __name__=='__main__':
    verify(stock_assets(Path(sys.argv[1])))
    for path in sys.argv[2:]:check_coupe(Path(path))
