"""Run python tests/cargo_clearance_test.py without a game installation."""
from pathlib import Path
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from cargo_trim import fit, sheets, strip, collision_boxes, closures, cutaway
from cargo_clearance import deck_height, supports, panel_limit, faces, inspect
from standalone import automatic_boxes


def sheet(z,lo=-55,hi=55):
    return list(strip((lo,-42,z),(hi,-42,z),(hi,42,z),(lo,42,z)))


def box(x,l,z,h):
    return [[x,0,z],[l,80,h],[0,0,0]]


t=dict(center=[0,0,30],size=[100,80,30],floorOnly=True,wells=False)
deck={0:sheet(39)+sheet(40,-9,9)+sheet(100)}
plan=fit(deck,t,None)
assert plan['reuse'] and plan['floor']==40 and not list(sheets(plan,t))
manual=dict(t,reuseFloor=False)
other=fit(deck,manual,None)
assert not other['reuse'] and list(sheets(other,manual))
assert deck_height({1:sheet(40)},t['center'],t['size']) is None
assert deck_height({0:sheet(40,-55,-3)+sheet(40,3,55)},t['center'],t['size']) is None
assert deck_height({0:sheet(40,0,55)},t['center'],t['size']) is None
assert deck_height({0:sheet(100)},t['center'],t['size']) is None
assert not fit(deck,dict(t,center=[0,0,51]),None)['reuse']

# Reuse flat auto contacts, leave hand-authored contacts untouched, and
# fill just the open portion. Retain support if only the mesh has a deck.
generated=[box(-30,40,40,4)]
custom=[box(35,30,39,3)]
original=deepcopy(custom)
covered=supports(plan,generated,custom)
assert custom==original and generated[0][0][2]==38
assert collision_boxes(plan,t,covered)==[box(5,30,38.5,3)]
assert not collision_boxes(plan,t,supports(plan,[box(0,100,38,4)]))
assert collision_boxes(plan,t,[])==[box(0,100,38.5,3)]
files=SimpleNamespace(layouts={'Hamster':dict(center=(0,0,15),wheelbase=180,track=160)})
settings=dict(interior=dict(trunk=t),collision=custom,autoCollision='Surface')
with patch('standalone.generate',return_value={'Body':[box(-30,40,40,4)]}):
    _,extra=automatic_boxes({'Body':deck},settings,files)
    assert extra==[box(5,30,38.5,3)] and custom==original

# A vertical edge clears the sample when shut but crosses it during travel.
closed,limit,angle=panel_limit(faces([box(0,2,15,4)]),(0,0,10),90,(-12,-8,-3,3),0)
assert closed is None and 0<angle<90 and 0<limit<25
assert panel_limit(faces([box(0,2,15,4)]),(0,0,10),90,(-12,-8,45,50),0)==(None,None,None)
settings.update(sockets={'socBedbox':[0,0,60]})
groups={'Body':deck,'Bedbox':{0:sheet(0,-40,0)}}
lids=closures(groups,settings)
def test(**opts):
    return inspect(deck,groups,files,settings,dict(t,**opts),plan,lids)

with patch('standalone.automatic_boxes',return_value=({'Body':[box(0,100,38,4)],'Bedbox':[box(-20,40,0,4)]},[])):
    large=test(cargoSize=[12,15,20])
    assert large['area']=='Bedbox' and large['usable']==18 and large['clearance']==-2 and large['warning']
    small=test(cargoSize=[20,15,12])
    assert not small['warning'] and small['clearance']==6
    assert test(cargoSize=[20,15,17.5])['warning']
    assert test(cargoX=-20)['warning'] and 'beyond the compartment' in test(cargoY=120)['message']
    assert not test(cargoY=-20,cargoSize=[15,12,10])['warning']
    with patch('standalone.automatic_boxes',return_value=({'Body':[box(0,100,38,4),box(-28,3,50,20)],'Bedbox':[box(-20,40,0,4)]},[])):
        assert 'overlaps fixed' in test(cargoSize=[20,15,12])['message']
    for view in ('Side','Overhead','Rear opening'):
        assert cutaway(deck,t,plan,None,lids,view,False,large)['lines'][-1][0]=='#ff7868'
    for invalid in (dict(cargoX=float('nan')),dict(cargoSize=[20,0,15]),dict(cargoArea='Cabin')):
        try:test(**invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
assert inspect(deck,{},files,{},dict(t,cargoArea='Bedbox'),plan,{})['warning']
print('Deck detection, partial support, manual contacts, cargo dimensions and moving lid checks passed')
