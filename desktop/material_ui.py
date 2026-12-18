"""Windows Material Manager. Editing uses a private project draft."""
from collections import defaultdict
from copy import deepcopy
from math import sin,cos
import tkinter as tk
from tkinter import ttk,filedialog,colorchooser
from depth_view import cancel_motion,manager_layer
from object_ui import ObjectManager
from workshop import view_sign
import materials

class Editor:
    down=ObjectManager.down
    move=ObjectManager.move
    zoom=ObjectManager.zoom
    def __init__(self,app):
        self.app=app
        self.part=app.part.get()
        self.item=app.parts[self.part]
        self.draft=deepcopy(self.item.get('materials',{}))
        self.yaw=-.64;self.pitch=.38;self.dx=self.dy=0;self.scale=1
        win=self.win=tk.Toplevel(app.root)
        win.transient(app.root)
        win.title('Material Manager · '+self.part)
        win.geometry('%dx%d'%(min(1180,win.winfo_screenwidth()-50),min(700,win.winfo_screenheight()-90)))
        side=ttk.Frame(win,padding=12)
        side.pack(side='right',fill='y')
        self.note=tk.StringVar()
        ttk.Label(side,textvariable=self.note,wraplength=300,foreground='#7ce3cb').pack(fill='x',pady=6)
        def field(label,values=()):
            ttk.Label(side,text=label).pack(anchor='w',pady=(6,2))
            cb=ttk.Combobox(side,values=values,width=37,state='readonly')
            cb.pack(fill='x')
            return cb
        self.scope=field('Pick by',('Source material','Object','Face'))
        self.scope.current(0)
        self.scope.bind('<<ComboboxSelected>>',lambda e:self.change_scope())
        self.list=field('Selection')
        self.list.bind('<<ComboboxSelected>>',lambda e:self.pick(self.keys[self.list.current()]))
        self.mode=field('Assign')
        def button(name,fn):
            ttk.Button(side,text=name,command=lambda:app.guard(fn)).pack(fill='x',pady=4)
        button('Assign to selection',self.assign)
        button('Add MTL, images or ZIP',self.add)
        self.checks={};self.swatches={}
        for key,color in materials.COLORS.items():
            row=ttk.Frame(side);row.pack(fill='x',pady=2)
            value=self.draft.get('colors',{}).get(key)
            self.checks[key]=tk.BooleanVar(value=bool(value))
            ttk.Checkbutton(row,text=key,variable=self.checks[key],command=lambda k=key:self.tint(k)).pack(side='left')
            self.swatches[key]=tk.Button(row,bg=value or color,width=12,command=lambda k=key:self.choose(k))
            self.swatches[key].pack(side='right')
        ttk.Label(side,wraplength=295,text='Enable a color to replace automatic maps in that region. Face assignments override objects, then source materials.').pack(pady=8)
        button('Apply materials',self.apply)
        button('Cancel',win.destroy)
        self.check=ttk.Frame(win)
        self.check.pack(side='bottom',fill='x',padx=8,pady=4)
        ttk.Label(win,text='Click a surface · Ctrl or Shift to toggle · Drag to orbit · Right drag to pan · Scroll to zoom').pack(side='bottom')
        cv=self.cv=tk.Canvas(win,bg='#111a20',highlightthickness=0)
        cv.pack(fill='both',expand=True,padx=8,pady=8)
        for b in ('1','3'):
            cv.bind('<ButtonPress-'+b+'>',self.down)
            cv.bind('<B'+b+'-Motion>',self.move)
        cv.bind('<ButtonRelease-1>',self.up)
        cv.bind('<MouseWheel>',self.zoom)
        cv.bind('<Configure>',lambda e:self.draw())
        self.reload()
        win.grab_set()

    def reload(self):
        data=materials.manager(self.app,dict(self.item,materials=self.draft),self.part)
        self.data=data
        self.options=list(data['options'])
        self.mode.configure(values=list(data['options'].values()))
        self.groups={'slots':defaultdict(list),'objects':defaultdict(list)}
        for i,(o,m,tri) in enumerate(data['faces']):
            self.groups['slots'][m].append(i)
            self.groups['objects'][o].append(i)
        for widget in self.check.winfo_children():widget.destroy()
        if data['notes']:ttk.Label(self.check,text=' · '.join(data['notes']),wraplength=700).pack(anchor='w')
        row=ttk.Frame(self.check);row.pack(fill='x')
        for i,(title,ids) in enumerate(data['issues'].items()):
            ttk.Button(row,text=title+' · '+str(len(ids)),command=lambda v=ids:self.issue(v)).grid(row=i//2,column=i%2,padx=3)
        self.change_scope()

    def add(self):
        paths=filedialog.askopenfilenames(parent=self.win,filetypes=[('Material files','*.mtl *.png *.jpg *.jpeg *.zip')])
        if not paths:return
        files=dict(self.draft.get('files',[]))
        files.update(materials.source.collect(paths))
        self.draft['files']=list(map(list,files.items()))
        self.reload()

    def tint(self,k):
        colors=self.draft.setdefault('colors',{})
        if self.checks[k].get():colors[k]=self.swatches[k]['bg']
        else:colors.pop(k,None)
        self.draw()

    def choose(self,k):
        color=colorchooser.askcolor(self.swatches[k]['bg'],parent=self.win)[1]
        if color:
            self.swatches[k].configure(bg=color)
            self.checks[k].set(True)
            self.tint(k)

    def issue(self,ids):
        self.scope.current(2);self.change_scope()
        self.selected=set(ids);self.refresh()

    def change_scope(self):
        self.level=('slots','objects','faces')[self.scope.current()]
        self.keys=list(self.groups.get(self.level,{}))
        self.list.configure(values=[(self.data['objects'][v] if self.level=='objects' else v)+' · '+str(len(self.groups[self.level][v])) for v in self.keys])
        self.list.set('')
        self.selected=set()
        if self.keys:self.pick(self.keys[0])
        else:self.refresh()

    def key(self,i):
        return str(i) if self.level=='faces' else self.data['faces'][i][int(self.level=='slots')]

    def pick(self,key,add=False):
        ids={int(key)} if self.level=='faces' else set(self.groups[self.level][key])
        if not add:self.selected=ids
        elif ids<=self.selected:self.selected-=ids
        else:self.selected.update(ids)
        self.refresh()

    def refresh(self):
        text=str(len(self.selected))+' / '+str(len(self.data['faces']))+' faces'
        value=''
        if self.selected:
            i=min(self.selected)
            o,m,_=self.data['faces'][i]
            text+=' · '+self.data['objects'][o]+' / '+m
            if self.keys:self.list.current(self.keys.index(self.key(i)))
            value=self.draft.get(self.level,{}).get(self.key(i),'')
            if not value:text+=' · '+(self.data['links'].get(m) or 'Automatic')
        self.mode.current(self.options.index(value) if value in self.options else 0)
        self.note.set(text)
        self.draw()

    def assign(self):
        value=self.options[self.mode.current()]
        dest=self.draft.setdefault(self.level,{})
        for i in self.selected:
            if value:dest[self.key(i)]=value
            else:dest.pop(self.key(i),None)
        self.refresh()

    def apply(self):
        previous=self.item.get('materials')
        self.item['materials']=self.draft
        try:self.app.update()
        except Exception:
            if previous is None:self.item.pop('materials',None)
            else:self.item['materials']=previous
            raise
        self.win.destroy()

    def up(self,e):
        if self.moved:return
        best=float('inf');hit=None
        for i,(_,_,tri) in enumerate(self.data['faces']):
            p,q,r=map(self.project,tri)
            u,v=q[0]-p[0],q[1]-p[1]
            w,h=r[0]-p[0],r[1]-p[1]
            d=u*h-v*w
            if not d:continue
            a=((e.x-p[0])*h-(e.y-p[1])*w)/d
            b=((e.y-p[1])*u-(e.x-p[0])*v)/d
            if min(a,b)<0 or a+b>1:continue
            z=p[2]*(1-a-b)+a*q[2]+b*r[2]
            if z<=best:hit=i;best=z
        if hit is not None:self.pick(self.key(hit),e.state&5)

    def draw(self,fast=False):
        if not fast:cancel_motion(self.cv)
        w,h=self.cv.winfo_width(),self.cv.winfo_height()
        if min(w,h)<5 or not hasattr(self,'selected'):return
        c,s=cos(self.yaw),sin(self.yaw)
        a,b=cos(self.pitch),sin(self.pitch)
        k=min(w*.74,h*1.23)*self.scale
        horizontal=view_sign(self.app)
        def project(p):
            x,y,z=p
            return (w/2+self.dx+horizontal*k*(c*x-s*y),h/2+self.dy-k*(a*z+b*(s*x+c*y)),a*(s*x+c*y)-b*z)
        self.project=project
        def color(i,o,m):
            if i in self.selected:return '#56f4bf'
            mode=self.draft.get('faces',{}).get(str(i)) or self.draft.get('objects',{}).get(o) or self.draft.get('slots',{}).get(m)
            if mode and mode.startswith('color:'):
                return self.draft.get('colors',{}).get(mode[6:],materials.COLORS[mode[6:]])
            return '#ce8740' if mode else '#8597a1'
        scene=[(color(i,o,m),tri) for i,(o,m,tri) in enumerate(self.data['faces'])]
        self.image=manager_layer(self.cv,scene,project,w,h,fast)
        self.cv.delete('all');self.cv.create_image(0,0,image=self.image,anchor='nw')
