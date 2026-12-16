"""A rear bus cover shares the hood slot and must leave the front and the hatch alone."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from studio import ANCHOR,rotated,fit_cut,preview_cut
from fitting import fit_parts
from panels import cut_plane,suggest
from motion import swings,angle
from workshop import bounds

def sheet(x):
    def vertex(y,z):
        return (x,y,z),(-1,0,0),((y+50)/100,z/100)
    a,b,c,d=[vertex(y,z) for y,z in ((-50,0),(-50,100),(50,100),(50,0))]
    return [(a,b,c),(c,d,a)]

body={99:sheet(-240)+sheet(180),1:sheet(-210)}
outline=[[-40,20],[40,20],[40,50],[-40,50]]
assert cut_plane('Hood',{})=='Hood'
assert cut_plane('DoorTrunk',{'rearHood':True})=='DoorTrunk'
assert suggest(body,'RearHood')['pivot'][0]==-240
assert swings({},{}).get('Hood')==(0,60)
for follow in (True,False):
    for only_faces in (True,False):
        orig=[123,0,92]
        surface={'include':[[v[0] for v in sheet(-240)[0]]]} if only_faces else {}
        points=[] if only_faces else outline
        item=dict(outline=points,pivot=orig[:],rearHood=True,follow=follow,depth=6,
                  surface=surface,thickness=1.5,gap=0 if only_faces else .2)
        preview=preview_cut(body,'RearHood',points,orig,6,False,item['gap'],follow,surface)
        assert {round(p[0]) for c,f in preview if c=='#39f6c4' for p in f}=={-240}
        fit_cut(body,'Hood',item,orig,False)
        assert item['originalPivot']==orig
        s=dict(fit={'Hood':item},dropGate=True,sockets={'socHood':item['pivot'][:],'socTrunkDoor':[-240,0,0]})
        def build(settings):
            groups={'Body':body}
            fit_parts(None,{},groups,settings,ANCHOR,rotated)
            assert set(groups)=={'Body','Hood'} and set(groups['Hood'])=={99}
            # Following the exterior may subdivide faces behind the panel.
            # The full inner wall and the full opposite end must remain.
            def area(wall,x):
                total=0
                for tri in wall:
                    if all(v[0][0]==x for v in tri):
                        (_,y,z),(_,u,v),(_,r,t)=[p[0] for p in tri]
                        total+=abs((u-y)*(t-z)-(v-z)*(r-y))/2
                return total
            assert abs(area(groups['Body'][1],-210)-10000)<1e-6
            assert abs(area(groups['Body'][99],180)-10000)<1e-6
            return groups
        groups=build(s)
        assert build(json.loads(json.dumps(s)))==groups
        hinge=s['sockets']['socHood']
        assert -240<=hinge[0]<=-238 and abs(hinge[2]-(100 if only_faces else 49.8))<.001
        spec=swings(s,groups)
        assert spec['DoorTrunk']==(0,90) and spec['Hood']==(0,-98)
        verts=[v[0] for tri in groups['Hood'][99] for v in tri]
        assert all(-240.01<=p[0]+hinge[0]<=-238.49 for p in verts)
        end=angle('Hood',100,spec)
        opened=bounds(rotated(v,end) for v in verts)
        assert opened[0][0]<-25 and opened[2][1]>0
print('Rear hood, independent tailgate, face edits, inward reach, gap and saved hinge passed')
