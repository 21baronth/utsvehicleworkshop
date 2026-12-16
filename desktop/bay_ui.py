"""Windows engine bay editor. Placement changes are staged until Apply."""
from copy import deepcopy
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog
import engine_bay as bay

class BayEditor:
    def __init__(self,app):
        self.app=app
        self.cache={}
        self.source=bay.source(app.groups,app.orig,app.settings())
        self.edit=deepcopy(app.engine_bay)
        self.mounts={n:[app.positions[n][:],app.rotations[n][:]] for n in bay.BAY}
        self.selected=0
        self.win=w=tk.Toplevel(app.root)
        w.title('Edit engine bay · overhead ↑ / side →')
        w.transient(app.root)
        w.geometry('%dx%d'%(min(1300,w.winfo_screenwidth()-30),min(795,w.winfo_screenheight()-70)))
        form=ttk.Frame(w,padding=8);form.pack(side='right',fill='y')
        def label(t):ttk.Label(form,text=t,foreground='#ffbc73').pack(anchor='w')
        def button(f,title,fn):
            ttk.Button(f,text=title,command=lambda:app.guard(fn)).pack(side='left',expand=True,fill='x')
        def row(parent=form):
            f=ttk.Frame(parent);f.pack(fill='x',pady=3)
            return f
        def combo(f,options,value):
            v=ttk.Combobox(f,values=options,state='readonly',width=15)
            v.set(value);v.pack(side='left',fill='x',expand=True)
            v.bind('<<ComboboxSelected>>',lambda e:app.guard(self.change))
            return v
        def check(f,title,on=False):
            v=tk.BooleanVar(value=on)
            ttk.Checkbutton(f,text=title,variable=v,command=lambda:app.guard(self.change)).pack(side='left',padx=3)
            return v
        label('Compartment / mount template')
        choices=row()
        self.mode=combo(choices,bay.MODES,self.edit.get('mode','Generated'))
        self.donor=combo(choices,list(bay.BASES),self.edit.get('donor',app.bay_name))
        self.options=row()
        button(self.options,'Import OBJ',self.import_obj)
        self.axis=combo(self.options,bay.AXES,bay.AXES[self.edit.get('axis',0)])
        self.flip=check(self.options,'Flip',self.edit.get('flip',False))
        self.lining=check(row(),'Fill gaps on donor or OBJ',self.edit.get('lining',False))
        self.trim=check(row(),'Trim donor around mounts',self.edit.get('trim',False))
        self.fields={}
        def triple(k,title):
            label(title)
            self.fields[k]=v=tk.StringVar()
            ttk.Entry(form,textvariable=v).pack(fill='x',pady=2)
        triple('center','Floor center · X Y Z (cm)')
        triple('size','Length / width / height (cm)')
        fit=row()
        button(fit,'Refit bay',lambda:self.refresh(refit=True))
        button(fit,'Fit all mounts',lambda:self.refresh(load=True))
        self.parts=[]
        buttons=row()
        for i,name in enumerate(bay.NAMES):
            b=ttk.Label(buttons,text=name,padding=7,cursor='hand2')
            b.pack(side='left',fill='x',expand=True,padx=2)
            b.bind('<ButtonRelease-1>',lambda e,j=i:app.guard(lambda:self.place(e,j)))
            self.parts.append(b)
        triple('pos','Socket X Y Z (cm)')
        triple('rot','Pitch / yaw / roll (°)')
        self.snap=check(row(),'Snap to mount or surface',True)
        ttk.Label(form,wraplength=300,text='Fit all mounts replaces all three positions and angles. Engine choice only changes the preview.').pack(anchor='w')
        actions=row()
        button(actions,'Remove shell',self.remove)
        button(actions,'Preview',self.refresh)
        actions=row()
        button(actions,'Cancel',w.destroy);button(actions,'Apply',self.apply)
        self.note=tk.StringVar()
        ttk.Label(form,textvariable=self.note,foreground='#95e7d4',wraplength=305).pack(anchor='w')
        left=ttk.Frame(w,padding=8);left.pack(fill='both',expand=True)
        tools=row(left)
        self.side=check(tools,'Side view')
        self.engine=combo(tools,['VRUM','SATAMA'],'VRUM')
        self.show=[check(tools,n,True) for n in bay.NAMES]
        switches=row(left)
        self.features={k:check(switches,title,self.edit.get(k,True)) for k,title in (
            ('adaptive','Adaptive bay'),('bayFloor','Generated floor'),('fenders','Inner fenders'),('wells','Wheel housings'),
            ('supports','Firewall + support'),('hoodSeal','Hood seal'))}
        dims=row(left)
        ttk.Label(dims,text='Tire radius / width / clearance (cm)').pack(side='left')
        self.tire=tk.StringVar(value='  '.join(map(str,self.edit.get('tire',[39,24,2]))))
        ttk.Entry(dims,textvariable=self.tire,width=22).pack(side='left',padx=6)
        self.history=[];self.future=[];self.initial=None;self.present=None
        self.rotating=tk.BooleanVar(value=False)
        bar=row(left)
        for flag,title in ((False,'Move'),(True,'Rotate')):
            ttk.Radiobutton(bar,text=title,value=flag,variable=self.rotating,command=self.mode_labels).pack(side='left',padx=4)
        ttk.Label(bar,text='Step (cm / °)').pack(side='left',padx=4)
        self.step=ttk.Combobox(bar,values=('0.1','1','5','15','45','90'),state='readonly',width=5)
        self.step.set('1');self.step.pack(side='left',padx=4)
        self.step.bind('<<ComboboxSelected>>',lambda e:self.cv.focus_set())
        button(bar,'Undo',lambda:self.recall(False))
        button(bar,'Redo',lambda:self.recall(True))
        button(bar,'Revert part',self.revert)
        self.jog=[]
        bar=row(left)
        for i in range(3):
            for d in (-1,1):
                b=ttk.Button(bar,width=8,command=lambda i=i,d=d:app.guard(lambda:self.nudge(i,d)))
                b.pack(side='left',fill='x',expand=True)
                self.jog.append(b)
        self.hint=ttk.Label(left,foreground='#95e7d4')
        self.hint.pack(anchor='w')
        w.bind('<KeyPress>',self.key)
        self.report=tk.StringVar()
        ttk.Label(left,textvariable=self.report,foreground='#ffbc73',wraplength=770).pack(side='bottom',anchor='w')
        self.cv=tk.Canvas(left,bg='#10171c',highlightthickness=0,cursor='crosshair')
        self.cv.pack(fill='both',expand=True)
        self.cv.bind('<Configure>',lambda e:self.draw())
        self.cv.bind('<Button-1>',lambda e:app.guard(lambda:self.place(e,self.selected)))
        self.data=None
        try:self.refresh()
        except Exception:
            w.destroy()
            raise
        w.grab_set()
        self.cv.focus_set()

    def mode_labels(self):
        turn=self.rotating.get()
        axes=['Pitch','Yaw','Roll'] if turn else ['X','Y','Z']
        for i,b in enumerate(self.jog):b.config(text=axes[i//2]+(' +' if i%2 else ' −'))
        text='← → Yaw · ↑ ↓ Pitch · PgUp/Dn Roll' if turn else ('← → X · ↑ ↓ Z · PgUp/Dn Y' if self.side.get() else '← → Y · ↑ ↓ X · PgUp/Dn Z')
        self.hint.config(text=text+' · R switches mode · Shift ×10 · Home reverts part')
        self.cv.focus_set()

    def key(self,e):
        k=e.keysym.lower()
        if isinstance(e.widget,(ttk.Combobox,ttk.Entry,tk.Entry)):
            if k=='return':self.app.guard(self.refresh);return 'break'
            return
        x,y,z=(1,0,2) if self.rotating.get() or not self.side.get() else (0,2,1)
        directions={'left':(x,-1),'right':(x,1),'up':(y,1),'down':(y,-1),'prior':(z,1),'next':(z,-1)}
        if e.state&4 and k in ('y','z'):self.app.guard(lambda:self.recall(k=='y' or bool(e.state&1)))
        elif e.state&4:return
        elif k=='r':self.rotating.set(not self.rotating.get());self.mode_labels()
        elif k=='home':self.app.guard(self.revert)
        elif k in directions:self.app.guard(lambda:self.nudge(*directions[k],large=bool(e.state&1)))
        else:return
        return 'break'

    def nudge(self,axis,direction,large=False):
        def change(pair):
            v=pair[int(self.rotating.get())]
            v[axis]=round(v[axis]+direction*float(self.step.get())*(10 if large else 1),5)
        self.refresh(modify=change)

    def revert(self):
        def reset(pair):pair[:]=deepcopy(self.initial[1][bay.BAY[self.selected]])
        self.refresh(modify=reset)

    def recall(self,redo):
        source,dest=(self.future,self.history) if redo else (self.history,self.future)
        if not source:return
        dest.append(self.present)
        self.edit,self.mounts,self.selected=deepcopy(source.pop())
        self.mode.set(self.edit['mode']);self.donor.set(self.edit['donor'])
        self.axis.current(self.edit.get('axis',0))
        for k,v in self.features.items():v.set(self.edit.get(k,True))
        for key in ('flip','lining','trim'):getattr(self,key).set(self.edit.get(key,False))
        self.tire.set('  '.join(map(str,self.edit['tire'])))
        self.refresh(replay=True)

    def import_obj(self):
        path=filedialog.askopenfilename(parent=self.win,filetypes=[('Bay geometry','*.obj')])
        if not path:return
        p=Path(path)
        if p.stat().st_size>8000000:raise ValueError('Use an OBJ under 8 MB.')
        self.edit.update(filename=p.name,source=p.read_text(encoding='utf-8-sig',errors='replace'))
        self.mode.set('Custom OBJ')
        self.refresh()

    def change(self):
        if self.mode.get()=='Custom OBJ' and not self.edit.get('source'):
            self.note.set('Choose Import OBJ to load a separate compartment.')
            return
        self.refresh()

    def place(self,event,index):
        x=event.x_root-self.cv.winfo_rootx()
        y=event.y_root-self.cv.winfo_rooty()
        click=None
        if 0<=x<self.cv.winfo_width() and 0<=y<self.cv.winfo_height():
            click=[(x-self.left)/self.scale,(y-self.top)/self.scale]
            if event.widget is self.cv:
                for i,(_,a,b) in enumerate(self.data['pins']):
                    if ((click[0]-a)**2+(click[1]-b)**2)*self.scale**2<144:
                        click=None;index=i;break
        self.refresh(index=index,click=click)

    def refresh(self,index=None,modify=None,replay=False,**kw):
        from studio import fmt,vec
        if self.data and not replay:
            def read(k,v):
                text=self.fields[k].get()
                return v if text==fmt(v) else vec(text,3)
            for k in ('center','size'):self.edit[k]=read(k,self.edit[k])
            pair=self.mounts[bay.BAY[self.selected]]
            pair[:]=[read(k,v) for k,v in zip(('pos','rot'),pair)]
            if modify:modify(pair)
        self.edit.update({k:v.get() for k,v in self.features.items()},tire=vec(self.tire.get(),3))
        self.edit.update(mode=self.mode.get(),donor=self.donor.get(),axis=self.axis.current(),
                         flip=self.flip.get(),lining=self.lining.get(),trim=self.trim.get())
        if index is None:index=self.selected
        r=bay.editor(self.app.files,*self.source,self.edit,self.mounts,index,self.side.get(),
                     cache=self.cache,vehicle=self.app.settings(),snap=self.snap.get(),engine=self.engine.get(),show=[v.get() for v in self.show],**kw)
        self.selected=index
        self.data=r;self.mounts=r['mounts']
        snapshot=deepcopy((self.edit,self.mounts,self.selected))
        if not self.initial:self.initial=snapshot
        if not replay and self.present and self.present[:2]!=snapshot[:2]:
            self.history.append(self.present);self.history=self.history[-50:];self.future.clear()
        self.present=snapshot
        self.mode_labels()
        for k in ('center','size'):self.fields[k].set(fmt(self.edit[k]))
        for k,v in zip(('pos','rot'),self.mounts[bay.BAY[index]]):self.fields[k].set(fmt(v))
        for j,b in enumerate(self.parts):b.configure(background='#86582d' if index==j else '#304753')
        self.report.set(r['report'])
        self.note.set(str(r['count'])+' triangles · '+self.edit.get('filename','')+'\n'+r['note'])
        self.draw()

    def draw(self):
        c=self.cv;w,h=c.winfo_width(),c.winfo_height()
        if not self.data or w<5:return
        # Keep at most the two projections of the latest clearance result.
        views=self.cache['views']
        if getattr(self,'canvas_views',None) is not views or self.canvas_size!=(w,h):
            c.delete('all')
            self.canvas_views=views
            self.canvas_size=(w,h)
            self.drawn=set()
        c.delete('marks')
        layer_tag='side' if self.side.get() else 'top'
        c.itemconfigure('top' if self.side.get() else 'side',state='hidden')
        self.scale=k=min(w/920,h/560)
        self.left=a=(w-920*k)/2;self.top=b=(h-560*k)/2
        def points(v):return [t*k+(b if i%2 else a) for i,t in enumerate(v)]
        if layer_tag in self.drawn:
            c.itemconfigure(layer_tag,state='normal')
        else:
            for layer,_,col,pts in self.data['rows']:
                c.create_polygon(*points(pts),fill=col,outline='#1e3035' if layer==1 else '',tags=layer_tag)
            self.drawn.add(layer_tag)
        c.create_rectangle(*points(self.data['rect']),outline='#61e3d2',dash=(6,4),tags='marks')
        for point in self.data['hits']:
            x,y=points(point)
            c.create_oval(x-2,y-2,x+2,y+2,fill='#ff4747',outline='',tags='marks')
        x,y=points(self.data['ring'])
        c.create_oval(x-15*k,y-15*k,x+15*k,y+15*k,outline='#ffbc64',width=2,tags='marks')
        for i,(name,x,y) in enumerate(self.data['pins']):
            x,y=points((x,y))
            color='#ffbd73' if i==self.selected else '#e8f6ff'
            c.create_oval(x-5,y-5,x+5,y+5,fill=color,tags='marks')
            c.create_text(x+9,y-9,anchor='w',text=name,fill=color,font=('Segoe UI',10,'bold'),tags='marks')

    def apply(self):
        self.refresh()
        if self.edit['mode']!='Custom OBJ':
            self.edit.pop('source',None);self.edit.pop('filename',None)
        for key,(pos,angles) in self.mounts.items():
            self.app.positions[key]=pos;self.app.rotations[key]=angles
        self.app.socket_read()
        self.commit(self.edit)

    def remove(self):self.commit({})

    def commit(self,edit):
        self.app.engine_bay=edit
        self.app.update()
        self.win.destroy()
