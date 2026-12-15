"""Stable source triangle membership shared by the two editors."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from formats import model
from workshop import bounds,orient

ROLES=dict(Body='Body',DoorFrontLeft='Front left door',DoorFrontRight='Front right door',
           DoorRearLeft='Rear left door',DoorRearRight='Rear right door',Hood='Hood',
           DoorTrunk='Hatch / tailgate',Bedbox='Bedbox lid',Windshield='Windshield',Interior='Interior · fixed',
           Trim='Trim · fixed',Wheel='Wheel reference',Exclude='Exclude from export')

def catalog(obj,item):
    path=item['path']
    key=(path,'objects')
    if key not in obj.cache:obj.cache[key]=Catalog(path)
    return obj.cache[key]

class Catalog:
    def __init__(self,path):
        self.digest=sha256(Path(path).read_bytes()).hexdigest()
        self.rows=model(path,'objects')
        parent=list(range(len(self.rows)))
        def root(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]]
                i=parent[i]
            return i
        # Weld shared edges across material and UV seams, never across objects.
        edges={}
        for i,((group,_,_,_),tri,_) in enumerate(self.rows):
            pts=[tuple(round(v,6) for v in p) for p in tri]
            for a,b in zip(pts,pts[1:]+pts[:1]):
                if a==b:continue
                other=edges.setdefault((group,min(a,b),max(a,b)),i)
                x,y=root(other),root(i)
                parent[max(x,y)]=min(x,y)
        self.ids=[str(root(i)) for i in range(len(parent))]
        self.keys=set(self.ids)

    def validate(self,draft):
        if draft['hash']!=self.digest:raise ValueError('Body file changed. Restore the original file or import a new body.')
        roles=draft['roles']
        if not set(draft['locks'])<=roles.keys()<=self.keys or not set(roles.values())<=ROLES.keys():
            raise ValueError('Invalid source object assignments.')

    def routed(self,draft):
        self.validate(draft)
        def target(i,auto):
            role=draft['roles'].get(i)
            if role is None:return auto
            if role in ('Trim','Interior'):return 'Body'
            # Explicit side assignments take priority over geometric inference.
            return '!'+role if role.startswith('Door') else role
        return [((target(i,auto),mat),tri,uv) for i,((_,_,auto,mat),tri,uv) in zip(self.ids,self.rows)]

    def view(self,item):
        from assembly import center,converted,orientation,panel_side,span
        draft=item.get('objects',dict(hash=self.digest,roles={},locks=[]))
        self.validate(draft)
        pts=defaultdict(list)
        for (_,_,role,_),tri,_ in self.rows:pts[role].extend(tri)
        raw={k:bounds(v) for k,v in pts.items()}
        box=bounds(p for v in pts.values() for p in v)
        raw.setdefault('Body',box)
        dims=span(raw['Body'])
        axis=item['axis'] if item.get('assembled') else orientation(raw,8 if dims[2]>dims[0] else item['axis'])
        mid=item.get('sideCenter',center(converted(raw['Body'],axis))[1])
        box=converted(box,axis)
        origin=center(box)
        scale=560/max(max(span(box)),1e-8)
        objects={};pieces={};faces=[]
        for i,((group,name,role,_),tri,_) in zip(self.ids,self.rows):
            if i not in pieces:
                objects.setdefault(group,dict(name=name,ids=[]))['ids'].append(i)
                pieces[i]=dict(auto=panel_side(role,tri,axis,mid),count=0)
            pieces[i]['count']+=1
            faces.append([i,[[(v-o)*scale for v,o in zip(orient(p,axis),origin)] for p in tri]])
        return dict(objects=list(objects.values()),pieces=pieces,faces=faces,draft=draft,labels=ROLES)
