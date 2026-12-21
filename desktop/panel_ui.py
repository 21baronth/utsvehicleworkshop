"""Panel Builder window. Geometry, picking and undo are shared with the browser."""
import tkinter as tk
from tkinter import ttk, messagebox
from math import sin, cos, pi, hypot
from workshop import view_sign
from depth_view import manager_layer, queue_motion, cancel_motion
from panel_builder import dot

class PanelWindow:
    def __init__(self,app,editor):
        self.app,self.editor=app,editor
        win=self.win=tk.Toplevel(app.root)
        win.title('Panel Builder')
        win.transient(app.root)
        win.geometry('%dx%d'%(min(1340,win.winfo_screenwidth()-55),min(810,win.winfo_screenheight()-100)))
        win.columnconfigure(0,weight=1)
        win.rowconfigure(0,weight=1)
        left=ttk.Frame(win)
        left.grid(row=0,column=0,sticky='nsew',padx=10,pady=10)
        left.columnconfigure(0,weight=1)
        left.rowconfigure(1,weight=1)
        self.data=editor.action(dict(op='open'))
        self.vars={}
        self.fields={}
        self.buttons={}
        self.drag=None
        self.boundaries=[]
        self.initial=True
        self.note=tk.StringVar()
        self.stats=tk.StringVar()
        self.body=tk.BooleanVar()
        def row(parent):
            frame=ttk.Frame(parent)
            frame.pack(fill='x',pady=3)
            return frame
        def button(parent,text,op):
            def fn():
                self.commit_entry()
                if isinstance(op,str):self.send(op)
                else:op()
            w=ttk.Button(parent,text=text,width=max(4,len(text)+1),command=fn)
            w.pack(side='left',fill='x',expand=True,padx=1)
            if isinstance(op,str):self.buttons[op]=w
            return w
        def combo(parent,values,callback):
            w=ttk.Combobox(parent,width=11,values=values,state='readonly')
            w.pack(side='left',expand=True,fill='x',padx=2)
            if values:w.current(0)
            w.bind('<<ComboboxSelected>>',lambda e:callback(w.current()))
            return w
        def check(parent,k,title):
            v=self.vars[k]=tk.BooleanVar()
            self.fields[k]=ttk.Checkbutton(parent,text=title,variable=v,command=lambda:self.change(k))
            self.fields[k].pack(side='left',padx=3)
        def numbers(parent,pairs):
            r=row(parent)
            for k,title in pairs:
                wrap=ttk.Frame(r)
                wrap.pack(side='left',expand=True,fill='x',padx=2)
                ttk.Label(wrap,text=title).pack(anchor='w')
                v=self.vars[k]=tk.StringVar(value='0')
                entry=self.fields[k]=ttk.Entry(wrap,textvariable=v,width=8)
                entry.pack(fill='x')
                if k not in 'xyz':
                    for event in ('<Return>','<FocusOut>'):
                        entry.bind(event,lambda e,key=k:self.change(key))
        tools=ttk.Frame(left)
        tools.grid(row=0,column=0,sticky='ew',pady=(0,6))
        button(tools,'Undo','undo')
        button(tools,'Redo','redo')
        for name,y,t in [('3D',-.72,.43),('Top',0,pi/2),('Rear',pi/2,0)]:
            button(tools,name,lambda a=y,b=t:self.home(a,b))
        ttk.Checkbutton(tools,text='Hide moving parts',variable=self.body,command=self.refresh).pack(side='left')
        ttk.Label(tools,text='Snap').pack(side='left',padx=3)
        self.snap=combo(tools,['Auto','Vertex','Edge','Surface'],lambda _:None)
        cv=self.cv=tk.Canvas(left,width=450,height=300,bg='#111a20',highlightthickness=0)
        cv.grid(row=1,column=0,sticky='nsew')
        for i in (1,3):
            cv.bind('<ButtonPress-%s>'%i,self.down)
            cv.bind('<B%s-Motion>'%i,self.move)
            cv.bind('<ButtonRelease-%s>'%i,self.up)
        cv.bind('<Configure>',self.resize)
        cv.bind('<MouseWheel>',self.wheel)
        lower=ttk.Frame(left)
        lower.grid(row=2,column=0,sticky='ew',pady=6)
        ttk.Label(lower,textvariable=self.note,foreground='#ffc27b',wraplength=620).pack(anchor='w')
        ttk.Label(lower,text='Click to add · Drag a point to move · Drag to orbit · Right drag to pan · Scroll to zoom').pack(anchor='w')
        r=row(lower)
        button(r,'Find openings','find')
        self.loops=combo(r,[],lambda i:self.send('loop',index=i))
        button(r,'Frame',self.frame_selection)
        button(r,'Fill selected','fill')
        ttk.Label(lower,text='Review each opening. Leave windows and wheel arches open.').pack(anchor='w')
        side=ttk.Frame(win)
        side.grid(row=0,column=1,sticky='nsew',padx=8,pady=7)
        scroll=ttk.Scrollbar(side)
        scroll.pack(side='right',fill='y')
        sc=tk.Canvas(side,width=365,highlightthickness=0,yscrollcommand=scroll.set)
        sc.pack(fill='both',expand=True)
        scroll.configure(command=sc.yview)
        form=ttk.Frame(sc)
        pane=sc.create_window(0,0,anchor='nw',window=form)
        form.bind('<Configure>',lambda e:sc.configure(scrollregion=sc.bbox('all')))
        sc.bind('<Configure>',lambda e:sc.itemconfigure(pane,width=e.width))
        def scroll_form(e):
            if str(e.widget).startswith(str(form)) and sc.winfo_height()<form.winfo_height():
                sc.yview_scroll(-int(e.delta/120),'units')
        win.bind('<MouseWheel>',scroll_form,add='+')
        r=row(form)
        self.list=combo(r,[],lambda i:self.send('select',index=i))
        button(r,'+ New','new')
        button(r,'Delete','delete')
        r=row(form)
        for name in ('Copy','Paste','Duplicate','Mirror'):button(r,name,name.lower())
        numbers(form,[('name','Panel name')])
        self.owners=list(self.data['owners'])
        for k,title,values in [('mode','Mode',self.data['modes']),('owner','Attach to',list(self.data['owners'].values()))]:
            r=row(form)
            ttk.Label(r,text=title,width=13).pack(side='left')
            self.fields[k]=combo(r,values,lambda i,key=k:self.change(key))
        r=row(form)
        check(r,'visible','Include in preview and PAK')
        check(r,'collision','Collision')
        ttk.Label(form,text='Points · X / Y / Z in cm').pack(anchor='w',pady=(8,1))
        r=row(form)
        self.points=combo(r,[],lambda i:self.send('point',index=i))
        button(r,'Remove point','remove')
        numbers(form,[(k,k.upper()) for k in 'xyz'])
        r=row(form)
        self.setpoint=button(r,'Move point',lambda:self.xyz(True))
        button(r,'Add XYZ',lambda:self.xyz(False))
        numbers(form,[('thickness','Thickness'),('depth','Depth'),('reach','Reach')])
        r=row(form)
        check(r,'double','Double-sided')
        check(r,'flip','Flip faces')
        check(r,'cap','End cap')
        r=row(form)
        ttk.Label(r,text='Material',width=13).pack(side='left')
        self.fields['material']=combo(r,self.data['materials'],lambda i:self.change('material'))
        ttk.Label(form,text='Automatic UV projection · tile 0 fits the panel').pack(anchor='w')
        numbers(form,[('tile','Tile cm'),('angle','Angle °'),('u','U offset'),('v','V offset')])
        bottom=ttk.Frame(win)
        bottom.grid(row=1,column=0,columnspan=2,sticky='ew',padx=12,pady=8)
        ttk.Label(bottom,textvariable=self.stats).pack(side='left',padx=10)
        button(bottom,'Cancel',self.close)
        button(bottom,'Apply panels','apply')
        win.protocol('WM_DELETE_WINDOW',self.close)
        win.bind('<Escape>',lambda e:self.close())
        for key,op in [('Control-z','undo'),('Control-y','redo'),('Control-Shift-Z','redo'),
                       ('Control-c','copy'),('Control-v','paste'),('Control-d','duplicate'),('Delete','remove')]:
            win.bind('<'+key+'>',lambda e,cmd=op:self.send(cmd) if e.widget.winfo_class()!='TEntry' else None)
        self.refresh()
        win.grab_set()

    def commit_entry(self):
        active=self.win.focus_get()
        for k,w in self.fields.items():
            if active is w and k in self.data['panel'] and w.winfo_class()=='TEntry':
                self.change(k)
                break

    def close(self):
        cancel_motion(self.cv)
        self.win.destroy()
        self.app.panel_window=None

    def send(self,op,**args):
        try:
            data=self.editor.action(dict(op=op,**args))
            if op=='apply':
                review=data['review']
                if review and not messagebox.askyesno('Collision edits','Move prior collision edits for '+', '.join(review)+
                        ' to Review previous so the new mesh uses its fitted collision?',parent=self.win):return
                app=self.app
                app.checkpoint()
                previous=app.placement_settings.copy()
                old=app.collisionParts.copy()
                try:
                    if review:
                        app.placement_settings['previousCollision']={**previous.get('previousCollision',{}),
                            **{k:app.collisionParts.pop(k) for k in review}}
                    app.placement_settings['builtPanels']=data['saved']
                    app.generated={}
                    app.update()
                except Exception:
                    app.placement_settings=previous
                    app.collisionParts=old
                    app.update()
                    raise
                self.close()
                return
            self.data=data
            self.refresh()
        except Exception as exc:
            self.note.set(str(exc))
            self.draw()

    def change(self,k):
        if not self.win.winfo_exists():return
        if k=='owner':value=self.owners[self.fields[k].current()]
        elif k in self.vars:
            value=self.vars[k].get()
            if k=='name':value=value.strip()[:64] or 'Panel'
            elif not isinstance(value,bool):
                try:value=float(value)
                except ValueError:self.note.set('Enter a number.');return
        else:value=self.fields[k].get()
        if value!=self.data['panel'][k]:self.send('set',values={k:value})

    def xyz(self,move):
        try:point=[float(self.vars[k].get()) for k in 'xyz']
        except ValueError:self.note.set('Enter X, Y and Z in cm.');return
        self.send('xyz',index=self.data['point'] if move else -1,xyz=point)

    def refresh(self):
        d=self.data
        p=d['panel']
        if 'boundaries' in d:self.boundaries=d['boundaries']
        if not d['opening']:self.boundaries=[]
        self.buttons['find'].configure(text='Stop finding' if self.boundaries else 'Find openings')
        def select(widget,items,i):
            widget.configure(values=items)
            if i<0:widget.set('')
            else:widget.current(i)
        select(self.list,d['names'],d['index'])
        select(self.points,['Point '+str(i+1) for i in range(len(p['points']))],d['point'])
        select(self.loops,d['openings'],d['loop'])
        for k,v in self.vars.items():
            if k in p:v.set(p[k])
        if d['point']>=0:
            for k,x in zip('xyz',p['points'][d['point']]):self.vars[k].set(round(x,5))
        for k in ('mode','material'):self.fields[k].set(p[k])
        self.fields['owner'].set(self.editor.owners.get(p['owner'],'Unavailable'))
        def enable(w,on):w.state(['!disabled' if on else 'disabled'])
        for k in ('undo','redo','paste'):enable(self.buttons[k],d[k])
        for k in ('cap','depth'):enable(self.fields[k],p['mode'] in ('Box','Extrude'))
        for k in ('angle','u','v','tile'):enable(self.fields[k],p['material'] in ('Project texture','Street atlas','Farm atlas'))
        enable(self.fields['reach'],p['mode']=='Follow surface')
        enable(self.buttons['fill'],d['opening'])
        enable(self.buttons['apply'],not d['invalid'])
        enable(self.buttons['remove'],d['point']>=0)
        enable(self.setpoint,d['point']>=0)
        self.note.set(d['message'])
        self.stats.set('%d points · %d preview triangles'%(len(p['points']),len(d['overlay'])))
        self.scene=[('#71838c' if k=='Body' else '#987d5e',t) for k,ts in self.editor.base.items()
                    if k=='Body' or not self.body.get() for t in ts]+d['overlay']
        self.draw()

    def resize(self,event):
        if self.initial and event.width>10:
            self.initial=False
            self.home(-.72,.43)
        else:self.draw()

    def frame(self,points):
        lo,hi=[tuple(map(fn,zip(*points))) for fn in (min,max)]
        self.center=tuple((a+b)/2 for a,b in zip(lo,hi))
        self.zoom=.7*min(self.cv.winfo_width(),self.cv.winfo_height()*1.5)/max(5,*[b-a for a,b in zip(lo,hi)])
        self.dx=self.dy=0
        self.draw()

    def home(self,yaw,pitch):
        self.yaw,self.pitch=yaw,pitch
        self.frame([p for t in self.editor.base['Body'] for p in t])

    def frame_selection(self):
        pts=self.data['opening'] or self.data['panel']['points']
        if pts:self.frame(pts)

    def draw(self,fast=False):
        if self.initial:return
        cv=self.cv
        if not fast:cancel_motion(cv)
        w,h=cv.winfo_width(),cv.winfo_height()
        s,c,b,a=sin(self.yaw),cos(self.yaw),sin(self.pitch),cos(self.pitch)
        sign=view_sign(self.app)
        self.axes=((sign*c,-sign*s,0),(-b*s,-b*c,-a),(a*s,a*c,-b))
        u,v,z=self.axes
        self.origin=(w/2+self.dx-self.zoom*dot(self.center,u),h/2+self.dy-self.zoom*dot(self.center,v))
        def proj(p):
            return (self.origin[0]+self.zoom*dot(p,u),self.origin[1]+self.zoom*dot(p,v),dot(p,z))
        self.project=proj
        cv.delete('all')
        self.photo=manager_layer(cv,self.scene,proj,w,h,fast)
        cv.create_image(0,0,image=self.photo,anchor='nw')
        def line(points,color):
            if len(points)>1:
                path=points+[points[0]] if len(points)>2 else points
                cv.create_line(*(q for p in path for q in proj(p)[:2]),width=2,fill=color)
        if not fast:
            for loop in self.boundaries:line(loop,'#477f93')
        line(self.data['opening'],'#51d9ff')
        pts=self.data['panel']['points']
        if self.data['panel']['mode']=='Bridge edges':
            line(pts[:2],'#ffc15e')
            line(pts[2:],'#ffc15e')
        else:line(pts,'#ffc15e')
        for i,p in enumerate(pts):
            x,y=proj(p)[:2]
            if self.drag and i==self.drag[-1] and self.moved:x,y=self.at
            color='#89fff3' if i==self.data['point'] else '#ffd164'
            cv.create_oval(x-5,y-5,x+5,y+5,fill=color)
            cv.create_text(x+10,y-10,text=i+1,fill=color)

    def down(self,e):
        self.cv.focus_set()
        handle=-1
        if e.num==1:
            for i,p in enumerate(self.data['panel']['points']):
                x,y=self.project(p)[:2]
                if hypot(x-e.x,y-e.y)<9:handle=i;break
        self.drag=(e.x,e.y,self.yaw,self.pitch,self.dx,self.dy,e.num==3,handle)
        self.moved=False

    def move(self,e):
        if not self.drag:return
        x,y,yaw,pitch,dx,dy,pan,handle=self.drag
        i,j=e.x-x,e.y-y
        if not self.moved and hypot(i,j)<3:return
        self.moved=True
        self.at=e.x,e.y
        if pan:self.dx,self.dy=dx+i,dy+j
        elif handle<0:self.yaw,self.pitch=yaw+view_sign(self.app)*i*.01,pitch+j*.01
        queue_motion(self.cv,self.draw)

    def up(self,e):
        if not self.drag:return
        pan,handle=self.drag[-2:]
        self.drag=None
        if pan or self.moved and handle<0:return
        if handle>=0 and not self.moved:self.send('point',index=handle);return
        xy=[(a-b)/self.zoom for a,b in zip((e.x,e.y),self.origin)]
        self.send('pick',xy=xy,axes=self.axes,scale=self.zoom,snap=self.snap.get(),bodyOnly=self.body.get(),index=handle)

    def wheel(self,e):
        self.zoom=min(200,max(.02,self.zoom*1.15**(e.delta/120)))
        queue_motion(self.cv,self.draw)
