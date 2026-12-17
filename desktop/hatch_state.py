"""Persist the open state on the exported hatch, without replacing the game's save controller."""
from hashlib import sha256
from struct import pack,pack_into,unpack_from
from CookedEdits import CORE,ENGINE,Graph,integer
from PakKit import branch_false,field,jump,op,raw
from VehicleEdits import export_bytes,replace_export,set_hero_local

PARENT='_ITEM_CarTrunkDoor_parent'
MARKER='VWHatchOpen1'
# Only this stock UE4.27 hatch timeline has the entry offsets below.
SCRIPT_HASH='001d73dd28e095b1a635dd986824ace3721004dcda58345a5796846e763bf75d'

def remember_hatch(p):
    name='ExecuteUbergraph_'+PARENT
    data=export_bytes(p,name)
    at=2406
    if (len(data)<at or unpack_from('<ii',data,at-8)!=(2159,2959)
            or sha256(data[at:at+2959]).hexdigest()!=SCRIPT_HASH):
        raise ValueError('Unsupported stock trunk timeline')
    if data[24:40]!=p.fname('IntProperty')+p.fname('EntryPoint'):
        raise ValueError('Unsupported trunk graph fields')
    g=Graph(p,PARENT,p.export_entry(name)[2]+at)
    library='BlueprintMapLibrary'
    g.imports([('Class',CORE,library,ENGINE),(library,ENGINE,'Default__'+library,ENGINE)],
              [('Map_'+f,library) for f in ('Add','Find','Remove')]+[('EqualEqual_IntInt','KismetMathLibrary')])
    p.append_names(['VWOpenKey','VWOpenValue'])
    target=op(0x20,raw(pack('<i',p.ref('Default__'+library)),8))
    params=op(0x01,field(p,'Parameters_Current',p.ref('__ITEM_Parent_C')))
    opened=op(0x01,field(p,'IsOpened',g.class_ref))
    key=g.local('VWOpenKey')
    value=g.local('VWOpenValue')
    init=set_hero_local(key,op(0x1f,raw(MARKER.encode('ascii')+b'\0')))
    def mapping(fn,*args):
        return g.on(target,'Map_'+fn,params,key,*args)

    # DoInteract has already toggled IsOpened. Preserve its sound and motion branches.
    play=117
    reverse=210
    add=set_hero_local(value,integer(1))+mapping('Add',value)+jump(play)
    remove=mapping('Remove')+jump(reverse)
    decision=branch_false(reverse,opened)
    if data[2565:2587]!=decision.disk or data[5334:5339]!=pack('<Bi',0x5b,16):
        raise ValueError('Unsupported trunk interaction or load event')
    closed=g.end+init.vm+decision.vm+add.vm
    g.program=init+branch_false(closed,opened)+add+remove
    # The stock attachment starts open. Its Loaded event waits a second and then
    # toggles it closed at VM 16. Skip that toggle only for a saved open hatch.
    load=g.end+g.program.vm
    g.program+=init+branch_false(16,mapping('Find',value))
    g.program+=branch_false(16,g.call('EqualEqual_IntInt',value,integer(1)))+jump(15)
    g.finish()

    data=export_bytes(p,name)
    pack_into('<i',data,5335,load)
    # The VM counts a field reference as 8 bytes even when the disk encoding is longer.
    hook=jump(g.end).disk+b'\x0b'*(decision.vm-5)
    data[2565:2587]=hook
    pack_into('<i',data,at-4,unpack_from('<i',data,at-4)[0]+len(hook)-len(decision.disk))
    # Two graph-local properties, serialized without native struct padding.
    fields=b''
    for kind,keyname,size in [('StrProperty','VWOpenKey',16),('IntProperty','VWOpenValue',4)]:
        fields+=p.fname(kind)+p.fname(keyname)+pack('<iiiqH',1,1,size,0,0)+p.fname('None')+b'\0'
    pack_into('<i',data,20,unpack_from('<i',data,20)[0]+2)
    data[at-8:at-8]=fields
    replace_export(p,name,data)
