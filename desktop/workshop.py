from mesh import *
from SierraMesh import cross,unit
import math,tempfile,os
import tkinter as tk
from depth_view import queue_motion,cancel_motion,motion_step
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
def view_sign(app):
    flag=getattr(app,'view_inverted',None)
    return -1 if flag is not None and flag.get() else 1

class App:
    def refresh(self):self.guard(self.update)
    def guard(self,fn):
        try:fn()
        except Exception as e:messagebox.showerror("Baron's Vehicle Workshop - Under the Sand Edition",str(e) or type(e).__name__)
    def drag(self,e):
        x,y=self.last;self.last=e.x,e.y;self.angle+=view_sign(self)*(e.x-x)*.012;self.pitch=max(-1.57,min(1.57,self.pitch+(e.y-y)*.012))
        queue_motion(self.c,self.draw)
    def wheel(self,e):
        limit=64 if getattr(self,'socket_center',None) is not None else 6
        self.zoom=max(.2,min(limit,self.zoom*(1.15 if e.delta>0 else 1/1.15)))
        queue_motion(self.c,self.draw)
    def draw(self,fast=False):
        if not fast:cancel_motion(self.c)
        c=self.c;c.delete('all');w,h=c.winfo_width(),c.winfo_height()
        s=min(w/770,h/540)*self.zoom
        a,b=math.cos(self.angle),math.sin(self.angle);d,e=math.cos(self.pitch),math.sin(self.pitch)
        horizontal=view_sign(self)
        origin_x=w/2+getattr(self,"pan_x",0);origin_y=h/2+getattr(self,"pan_y",0)
        center=getattr(self,'socket_center',None) or (-45,0,110)
        def project(p):
            x,y,z=p;x-=center[0];y-=center[1];z-=center[2];t=x*b+y*a
            return origin_x+horizontal*s*(x*a-y*b),origin_y-s*(z*d+t*e),t*d-z*e
        self.project=project
        for i in range(-900,901,50) if not hasattr(self,'grid_visible') or self.grid_visible.get() else ():
            for p,q in [((i,-900,0),(i,900,0)),((-900,i,0),(900,i,0))]:c.create_line(*project(p)[:2],*project(q)[:2],fill='#303840' if i%250 else '#404951')
        if w<2 or h<2:return
        from depth_view import render_pixels,png
        # Reduce pixel resolution during motion, keeping every triangle.
        step=motion_step(w,h) if fast else max(1,math.ceil(math.sqrt(w*h/3200000)))
        width,height=(w+step-1)//step,(h+step-1)//step
        # Reuse the depth-tested layer for overlay-only redraws (sockets, tuning, cuts).
        view=(w,h,step,center,self.zoom,self.angle,self.pitch,horizontal,getattr(self,'pan_x',0),getattr(self,'pan_y',0),getattr(self,'reference_count',0))
        if getattr(self,'_rendered_scene',None) is not self.scene or self._rendered_view!=view:
            pixels=render_pixels(self.scene,project,width,height,getattr(self,'reference_count',0),step)
            layer=tk.PhotoImage(master=c,data=png(pixels,width,height),format='png')
            self.layer=layer.zoom(step,step) if step>1 else layer
            self._rendered_scene=self.scene
            self._rendered_view=view
        c.create_image(0,0,image=self.layer,anchor='nw')
        if self.ghost.get() and self.faces:
            for k,f in self.ref:
                if k==0:c.create_polygon([x for p in f for x in project(p)[:2]],outline='#78dbc9',fill='')
        c.create_text(24,28,text='VEHICLE  /  '+getattr(self,'vehicle_base',self.car).get().upper(),fill='white',anchor='w',font=('Segoe UI',15,'bold'))
        c.create_text(24,h-26,text='Right drag to orbit | Shift drag to pan | Wheel to zoom' if getattr(self,'trace',None) is not None else 'Drag to orbit     •     Wheel to zoom     •     Units = cm     •     Z up',anchor='w',fill='#a4c1cb')
if __name__=='__main__':
    import runpy
    runpy.run_module('studio',run_name='__main__')
