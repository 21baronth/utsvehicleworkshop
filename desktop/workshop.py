from mesh import *
from SierraMesh import cross,unit
import math,tempfile,os
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox
BASE=Path(__file__).resolve().parent
names={'Hamster':'SM_Car_Hamster_Body'}
def mesh_label(car,part):
    if part=='Windshield':return 'SM_Item_Windshield_'+car
    return names[car].removesuffix('Body')+part
slots={'paint':0,'glass':1,'headlight':3,'indicator':4,'reverse':5,'brake':6}
def bounds(points):return [(min(a),max(a)) for a in zip(*points)]
def orient(p,axis):
    x,y,z=p
    if axis==8:return z,-x,y
    if axis>=4:y,z=-z,y
    for _ in range(axis%4):x,y=-y,x
    return x,y,z

def fit(faces,box,axis,values,flip,flat=False):
    sx,sy,sz,dx,dy,dz=values
    if not all(math.isfinite(v) for v in values) or min(values[:3])<=0:raise ValueError('Check scale and offset')
    b=bounds(orient(p,axis) for _,f in faces for p in f)
    if not flat and any(h-l<1e-9 for l,h in b):raise ValueError('Expected a three-dimensional shell')
    scale=[(h-l)/(d-c)*s/100 if d-c>=1e-9 else 1 for (l,h),(c,d),s in zip(box,b,values[:3])]
    shift=[(l+h-(c+d)*s)/2+t for (l,h),(c,d),s,t in zip(box,b,scale,values[3:])]
    def point(p):return tuple(x*s+t for x,s,t in zip(orient(p,axis),scale,shift))
    out=defaultdict(list)
    for mat,face in faces:
        a,b1,c=map(point,face)
        if flip:b1,c=c,b1
        n=cross(sub(b1,a),sub(c,a))
        if sum(x*x for x in n)<1e-10:continue
        n=unit(n)
        out[int(mat) if mat.isdigit() else slots.get(mat,0)].append(tuple((p,n,(.985,.985)) for p in (a,c,b1)))
    if not out:raise ValueError('No usable triangles')
    return out
def flatten(groups):return [(k,tuple(v[0] for v in tri)) for k,g in groups.items() for tri in g]
def template(groups,path):
    with open(path,'w') as stream:
        for k,f in flatten(groups):
            if k!=0:continue
            for p in reversed(f):print('v',*p,file=stream)
            print('f -3 -2 -1',file=stream)
class App:
    def refresh(self):self.guard(self.update)
    def guard(self,fn):
        try:fn()
        except Exception as e:messagebox.showerror('Vehicle Workshop',str(e) or type(e).__name__)
    def drag(self,e):
        x,y=self.last;self.last=e.x,e.y;self.angle+=(e.x-x)*.012;self.pitch=max(-1.57,min(1.57,self.pitch+(e.y-y)*.012));self.draw(True)
    def wheel(self,e):self.zoom=max(.2,min(6,self.zoom*(1.15 if e.delta>0 else 1/1.15)));self.draw()
    def draw(self,fast=False):
        c=self.c;c.delete('all');w,h=c.winfo_width(),c.winfo_height()
        s=min(w/770,h/540)*self.zoom
        a,b=math.cos(self.angle),math.sin(self.angle);d,e=math.cos(self.pitch),math.sin(self.pitch)
        def project(p):
            x,y,z=p;x+=45;z-=110;t=x*b+y*a
            return w/2+s*(x*a-y*b),h/2-s*(z*d+t*e),t*d-z*e
        self.project=project
        for i in range(-400,401,50):
            for p,q in [((i,-400,0),(i,400,0)),((-400,i,0),(400,i,0))]:c.create_line(*project(p)[:2],*project(q)[:2],fill='#233641')
        polys=[]
        step=max(1,len(self.scene)//1800) if fast else 1
        for i in range(0,len(self.scene),step):
            k,f=self.scene[i]
            pts=list(map(project,f));color=k if isinstance(k,str) else ['#da9852','#7bd4e0','#556875','#fffad0','#ff802d','#eeeeee','#dc4840','#455565','#aabbcc'][k]
            polys.append((i<getattr(self,'reference_count',0),sum(p[2] for p in pts),[x for p in pts for x in p[:2]],color))
        for _,_,pts,color in sorted(polys,reverse=True):c.create_polygon(pts,fill=color,outline='#293945')
        if self.ghost.get() and self.faces:
            for k,f in self.ref:
                if k==0:c.create_polygon([x for p in f for x in project(p)[:2]],outline='#78dbc9',fill='')
        c.create_text(24,28,text='VEHICLE  /  '+self.car.get().upper(),fill='white',anchor='w',font=('Segoe UI',15,'bold'))
        c.create_text(24,h-26,text='Drag to orbit     •     Wheel to zoom     •     Units = cm     •     Z up',anchor='w',fill='#a4c1cb')
if __name__=='__main__':
    import runpy
    runpy.run_module('studio',run_name='__main__')

