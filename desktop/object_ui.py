"""Source object and connected piece editor for the desktop Workshop."""
from copy import deepcopy
from math import sin,cos
from workshop import view_sign
import tkinter as tk
from tkinter import ttk
from depth_view import queue_motion,cancel_motion,manager_layer

class ObjectManager:
    def __init__(self,app,data):
        self.app=app
        win=self.win=tk.Toplevel(app.root)
        win.title('Object Manager')
        win.transient(app.root)
        win.geometry('%dx%d'%(min(1230,win.winfo_screenwidth()-50),min(730,win.winfo_screenheight()-100)))
        self.data=data
        self.draft=deepcopy(data['draft'])
        self.locked=set(self.draft['locks'])
        self.hidden=set()
        self.labels=data['labels']
        self.piece=tk.BooleanVar()
        self.search=tk.StringVar()
        self.note=tk.StringVar()
        self.count=tk.StringVar()
        self.owners={};self.ids={}
        win.columnconfigure(1,weight=1);win.rowconfigure(1,weight=1)
        ttk.Entry(win,textvariable=self.search).grid(row=0,column=0,sticky='ew',padx=10,pady=10)
        ttk.Label(win,text='Find by name or role   ·   Ctrl to select several   ·   Drag to orbit   ·   Right drag to pan   ·   Scroll to zoom').grid(row=0,column=1)
        left=ttk.Frame(win)
        left.grid(row=1,column=0,sticky='nsew',padx=10)
        tree=self.tree=ttk.Treeview(left,columns=('role','faces'),selectmode='extended')
        bar=ttk.Scrollbar(left,command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
        for key,name,width in [('#0','Source object',215),('role','Assignment',160),('faces','Tris',50)]:
            tree.heading(key,text=name);tree.column(key,width=width,minwidth=40)
        for n,obj in enumerate(data['objects']):
            parent='obj'+str(n)
            tree.insert('','end',parent,text=obj['name'])
            self.ids[parent]=obj['ids']
            for j,i in enumerate(obj['ids']):
                self.owners[i]=parent
                if len(obj['ids'])>1:
                    tree.insert(parent,'end',i,text='Piece '+str(j+1))
                    self.ids[i]=[i]
        tree.bind('<<TreeviewSelect>>',self.selection)
        self.search.trace_add('write',lambda *_:self.filter())
        cv=self.cv=tk.Canvas(win,width=580,height=330,bg='#111a20',highlightthickness=0)
        cv.grid(row=1,column=1,sticky='nsew',padx=(0,10))
        cv.bind('<Configure>',lambda e:self.draw())
        for n in (1,3):
            cv.bind('<ButtonPress-%d>'%n,self.down)
            cv.bind('<B%d-Motion>'%n,self.move)
        cv.bind('<ButtonRelease-1>',self.up)
        cv.bind('<MouseWheel>',self.zoom)
        ttk.Label(win,textvariable=self.count).grid(row=2,column=0)
        tools=ttk.Frame(win);tools.grid(row=2,column=1,pady=6)
        ttk.Checkbutton(tools,text='Pick connected piece',variable=self.piece).pack(side='left')
        def buttons(frame,actions):
            for name,fn in actions:
                ttk.Button(frame,text=name,command=fn).pack(side='left',padx=2)
        buttons(tools,[('Hide',self.hide),('Isolate',self.isolate),('Show all',self.show),('Reset view',self.reset)])
        row=ttk.Frame(win);row.grid(row=3,columnspan=2,pady=5)
        self.role=ttk.Combobox(row,state='readonly',values=list(self.labels.values()),width=25)
        self.role.pack(side='left',padx=5);self.role.current(0)
        buttons(row,[('Assign',self.assign),('Lock',self.lock),('Unlock',self.unlock),('Re-detect unlocked',self.auto),
                     ('Apply objects',self.apply),('Cancel',win.destroy)])
        ttk.Label(win,textvariable=self.note,wraplength=900).grid(row=4,columnspan=2,pady=6)
        self.note.set('Hidden objects still export. Fixed objects stay on the body.')
        self.reset();self.refresh()
        win.grab_set()

    def effective(self,i):
        return self.draft['roles'].get(i,self.data['pieces'][i]['auto'])

    def selected(self):
        return {i for row in self.tree.selection() for i in self.ids[row]}

    def selection(self,event=None):
        chosen=self.selected()
        if chosen:self.role.set(self.labels[self.effective(min(chosen))])
        self.count.set('%d / %d pieces selected · %d triangles'%(len(chosen),len(self.owners),
                       sum(self.data['pieces'][i]['count'] for i in chosen)))
        self.draw()

    def filter(self):
        query=self.search.get().lower()
        for n,obj in enumerate(self.data['objects']):
            key='obj'+str(n)
            if query in (obj['name']+' '+' '.join(self.labels[self.effective(i)] for i in obj['ids'])).lower():
                self.tree.move(key,'','end')
            else:self.tree.detach(key)

    def refresh(self):
        for key,ids in self.ids.items():
            roles={self.effective(i) for i in ids}
            name=self.labels[roles.pop()] if len(roles)==1 else 'Mixed'
            if self.locked.intersection(ids):name+=' · lock'
            if self.hidden.intersection(ids):name+=' · hidden'
            self.tree.item(key,values=(name,sum(self.data['pieces'][i]['count'] for i in ids)))
        self.filter();self.selection()

    def hide(self):
        self.hidden.update(self.selected());self.tree.selection_set(());self.refresh()

    def isolate(self):
        if self.selected():self.hidden=set(self.owners)-self.selected();self.refresh()

    def show(self):
        self.hidden.clear();self.refresh()

    def assign(self):
        chosen=self.selected()
        self.note.set('Locked pieces kept their assignments.' if chosen & self.locked else '')
        for i in chosen-self.locked:self.draft['roles'][i]=list(self.labels)[self.role.current()]
        self.refresh()

    def lock(self):
        for i in self.selected():
            self.draft['roles'][i]=self.effective(i)
            self.locked.add(i)
        self.refresh()

    def unlock(self):
        self.locked.difference_update(self.selected());self.refresh()

    def auto(self):
        self.draft['roles']={i:self.effective(i) for i in self.locked}
        self.refresh()

    def apply(self):
        self.draft['locks']=sorted(self.locked)
        try:self.app.apply_objects(self.draft)
        except Exception as e:
            self.note.set(str(e));return
        self.win.destroy()

    def reset(self):
        self.yaw=.56;self.pitch=.34;self.scale=1;self.dx=self.dy=0;self.draw()

    def zoom(self,e):
        self.scale=max(.2,min(25,self.scale*1.15**(e.delta/120)))
        queue_motion(self.cv,self.draw)

    def down(self,e):
        self.drag=(e.x,e.y,self.yaw,self.pitch,self.dx,self.dy,e.num==3)
        self.moved=False

    def move(self,e):
        x,y,yaw,pitch,dx,dy,pan=self.drag
        u=e.x-x;v=e.y-y
        if abs(u)+abs(v)<3 and not self.moved:return
        self.moved=True
        if pan:self.dx=dx+u;self.dy=dy+v
        else:self.yaw=yaw+view_sign(self.app)*u*.01;self.pitch=pitch+v*.01
        queue_motion(self.cv,self.draw)

    def up(self,e):
        if self.moved:return
        best=float('inf');hit=None
        for i,tri in self.data['faces']:
            if i in self.hidden:continue
            p,q,r=map(self.project,tri)
            u,v=q[0]-p[0],q[1]-p[1]
            w,h=r[0]-p[0],r[1]-p[1]
            d=u*h-v*w
            if not d:continue
            a=((e.x-p[0])*h-(e.y-p[1])*w)/d
            b=((e.y-p[1])*u-(e.x-p[0])*v)/d
            if a<0 or b<0 or a+b>1:continue
            z=p[2]*(1-a-b)+a*q[2]+b*r[2]
            if z<=best:hit=i;best=z
        if hit is None:self.tree.selection_set(());return
        self.search.set('')
        key=hit if self.piece.get() and hit in self.ids else self.owners[hit]
        if e.state&5:self.tree.selection_toggle(key)
        else:self.tree.selection_set(key)
        self.tree.see(key)

    def draw(self,fast=False):
        if not fast:cancel_motion(self.cv)
        width,height=self.cv.winfo_width(),self.cv.winfo_height()
        if min(width,height)<5:return
        c,s=cos(self.yaw),sin(self.yaw)
        a,b=cos(self.pitch),sin(self.pitch)
        k=min(width/700,height/400)*self.scale
        horizontal=view_sign(self.app)
        def project(p):
            x,y,z=p
            return (width/2+self.dx+horizontal*k*(c*x-s*y),height/2+self.dy-k*(a*z+b*(s*x+c*y)),a*(s*x+c*y)-b*z)
        self.project=project
        chosen=self.selected()
        colors=dict(Body='#da9852',Exclude='#5a5963',Interior='#ab97c9',Trim='#b7bfc5',Wheel='#606e78',Windshield='#7bd4e0')
        palette={i:'#56f4bf' if i in chosen else colors.get(self.effective(i),'#58a3ce') for i in self.owners}
        scene=[(palette[i],tri) for i,tri in self.data['faces'] if i not in self.hidden]
        self.image=manager_layer(self.cv,scene,project,width,height,fast)
        self.cv.delete('all');self.cv.create_image(0,0,image=self.image,anchor='nw')
