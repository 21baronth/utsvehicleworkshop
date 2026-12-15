"""Pass one or more exported Camaro two-door PAKs after the stock archive."""
import json,sys
from pathlib import Path
from struct import unpack_from
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from standalone import (stock_assets,package,export_bytes,property_list,read_vector,
    compile_car,read_pak,DOOR_SOCKETS,sockets,ROOT)
from fitting import inactive_doors,cabin_layout,fit_parts
from studio import ANCHOR,rotated


def check(out,uid,count):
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
    assert [pc,*reversed(stack)]==[40+414*i for i in (*range(count),4,5)]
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
    assert set(DOOR_SOCKETS.values())&live==set(list(DOOR_SOCKETS.values())[:count])
    assert {'socWindshield','socTrunkDoor','socHood','WheelFL','WheelRR'}<=live
    return car


def verify(files):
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
