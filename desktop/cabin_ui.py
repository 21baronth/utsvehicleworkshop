"""Desktop controls for the shared cabin and cargo editor."""
import tkinter as tk
from tkinter import ttk
from copy import deepcopy
from interior import editor,BADGE
from fitting import cabin_layout

class CabinEditor:
    def __init__(self,app,mode):
        self.app=app
        self.mode=mode
        self.draft=deepcopy(app.interior)
        self.body=app.groups.get('Body',app.orig['Body'])
        self.layout=cabin_layout(app.groups,app.settings())
        self.selected='Radio'
        self.trunk=mode=='trunk'
        self.win=w=tk.Toplevel(app.root)
        w.title('Trunk lining · front ↑' if self.trunk else 'Edit interior · fixed view between seats')
        w.transient(app.root)
        w.geometry('%dx%d'%(min(1260,w.winfo_screenwidth()-45),min(730,w.winfo_screenheight()-75)))
        side=ttk.Frame(w,padding=10);side.pack(side='right',fill='y')
        stage=ttk.Frame(w)
        stage.pack(side='left',fill='both',expand=True)
        self.cv=tk.Canvas(stage,bg='#10171c',highlightthickness=0,height=1,width=1)
        self.cv.pack(fill='both',expand=True)
        self.cv.bind('<Configure>',lambda e:self.draw())
        self.fields={}
        self.snap=tk.BooleanVar(value=True)
        self.guide=tk.BooleanVar()
        self.surface=tk.StringVar(value='Floor and walls')
        self.wall=tk.StringVar(value='Auto')
        self.trunk_view=tk.StringVar(value='Overhead')
        self.show_lid=tk.BooleanVar(value=True)
        self.adaptive=tk.BooleanVar()
        self.wells=tk.BooleanVar()
        self.reuse=tk.BooleanVar()
        self.area=tk.StringVar()
        self.offset=tk.StringVar()
        self.name=tk.StringVar(value=self.draft.get('name',''))
        self.title=tk.StringVar()
        self.note=tk.StringVar()
        self.data=None
        self.refresh()
        def triple(key,caption):
            opts={'textvariable':caption} if isinstance(caption,tk.StringVar) else {'text':caption}
            ttk.Label(side,**opts).pack(anchor='w',pady=(6,1))
            var=self.fields[key]=tk.StringVar()
            ttk.Entry(side,textvariable=var,width=39).pack(fill='x')
        def button(parent,title,fn):
            return ttk.Button(parent,text=title,command=lambda:app.guard(fn))
        if self.trunk:
            self.view_title=ttk.Label(side,foreground='#ffbd73')
            self.view_title.pack()
            views=ttk.Frame(side);views.pack(fill='x',pady=6)
            for view in ('Overhead','Side','Rear opening'):
                ttk.Radiobutton(views,text=view,variable=self.trunk_view,value=view,
                                command=lambda:app.guard(self.preview)).pack(side='left',padx=3)
            self.lid_toggle=ttk.Checkbutton(side,text='Show closed lid',variable=self.show_lid,
                                             command=lambda:app.guard(self.preview))
            self.lid_toggle.pack(anchor='w')
            triple('center','Floor center · X Y Z (cm)')
            triple('size','Length / width / height (cm)')
            for title,var,items in [('Lining',self.surface,('Floor and walls','Floor only','Walls only')),
                                    ('Rear wall',self.wall,('Auto','Full','Low sill','Open'))]:
                ttk.Label(side,text=title).pack(anchor='w',pady=(7,1))
                menu=ttk.Combobox(side,state='readonly',textvariable=var,values=items)
                menu.pack(fill='x')
                menu.bind('<<ComboboxSelected>>',lambda e:app.guard(self.preview))
                if var is self.wall:self.rear_menu=menu
            for title,var in [('Fit to body and closed lids',self.adaptive),('Clear rear wheel wells',self.wells),
                              ('Reuse existing floor when detected',self.reuse)]:
                ttk.Checkbutton(side,text=title,variable=var,command=lambda:app.guard(self.preview)).pack(anchor='w',pady=3)
            button(side,'Refit to rear body',self.refit).pack(fill='x')
            test=ttk.Frame(stage,padding=8)
            test.pack(side='bottom',fill='x',before=self.cv)
            ttk.Label(test,text='Test cargo · preview only').grid(row=0,column=0,sticky='w')
            area=ttk.Combobox(test,state='readonly',textvariable=self.area,values=('Main bed','Bedbox'),width=14)
            area.grid(row=1,column=0,sticky='ew',padx=(0,6))
            area.bind('<<ComboboxSelected>>',lambda e:app.guard(self.preview))
            self.fields['cargoSize']=tk.StringVar()
            for i,(title,var,width) in enumerate([('Length / width / height (cm)',self.fields['cargoSize'],23),
                                                   ('X / Y offset (cm)',self.offset,14)],1):
                ttk.Label(test,text=title).grid(row=0,column=i,sticky='w')
                entry=ttk.Entry(test,textvariable=var,width=width)
                entry.grid(row=1,column=i,sticky='ew',padx=(0,6))
                entry.bind('<Return>',lambda e:app.guard(self.preview))
            button(test,'Swap length and height',self.turn_cargo).grid(row=1,column=3)
            self.clearance=ttk.Label(test,wraplength=570)
            self.clearance.grid(row=2,column=0,columnspan=4,sticky='w',pady=(6,0))
        else:
            grid=ttk.Frame(side);grid.pack(fill='x')
            self.parts={}
            for i,key in enumerate(self.data['parts']):
                b=ttk.Label(grid,padding=6,width=18,cursor='hand2')
                b.grid(row=i//2,column=i%2,padx=2,pady=2,sticky='ew')
                b.bind('<ButtonRelease-1>',lambda e,k=key:app.guard(lambda:self.drop(e,k)))
                self.parts[key]=b
            self.cv.bind('<Button-1>',lambda e:app.guard(lambda:self.drop(e,self.selected)))
            triple('pos',self.title)
            ttk.Checkbutton(side,text='Snap near factory mount',variable=self.snap).pack(anchor='w')
            ttk.Checkbutton(side,text='Use factory depth plane',variable=self.guide).pack(anchor='w')
            ttk.Label(side,text='Raised dash name · A–Z, 0–9, hyphen, dot').pack(anchor='w')
            ttk.Entry(side,textvariable=self.name).pack(fill='x')
            triple('letter','Height / relief (cm) / tilt (°)')
            triple('eye','Editor camera · X Y Z (cm)')
        self.populate()
        actions=ttk.Frame(side);actions.pack(side='bottom',fill='x')
        ttk.Label(side,textvariable=self.note,wraplength=290,foreground='#8bdaca').pack(anchor='w',pady=6)
        for i,(title,fn) in enumerate([('Remove lining' if self.trunk else 'Reset part',self.remove),
                                      ('Preview',self.preview),('Cancel',w.destroy),('Apply',self.apply)]):
            actions.columnconfigure(i%2,weight=1)
            button(actions,title,fn).grid(row=i//2,column=i%2,padx=2,pady=3,sticky='ew')
        w.grab_set()

    def turn_cargo(self):
        from studio import fmt,vec
        length,width,height=vec(self.fields['cargoSize'].get(),3)
        self.fields['cargoSize'].set(fmt([height,width,length]))
        self.preview()

    def refit(self):
        self.read_options()
        self.refresh(refit=True)

    def remove(self):
        if self.trunk:
            self.draft.pop('trunk',None)
            self.commit()
        else:
            self.read()
            self.draft['mounts'].pop(self.selected,None)
            if self.selected==BADGE:self.draft.pop('name',None);self.name.set('')
            self.refresh()

    def read_options(self):
        from studio import vec
        x,y=vec(self.offset.get(),2)
        self.draft['trunk'].update(floorOnly=self.surface.get()=='Floor only',omitFloor=self.surface.get()=='Walls only',
                                   reuseFloor=self.reuse.get(),cargoArea=self.area.get(),cargoX=x,cargoY=y,
                                   cargoSize=vec(self.fields['cargoSize'].get(),3),rearWall=self.wall.get(),adaptive=self.adaptive.get(),wells=self.wells.get())

    def read(self):
        from studio import vec
        if self.trunk:self.read_options()
        else:self.draft['name']=self.name.get().strip().upper()
        for key,var in self.fields.items():
            if key=='cargoSize':continue
            value=vec(var.get(),3)
            if key=='pos':
                if value!=self.data['pos']:self.draft['mounts'][self.selected]=value
            elif self.trunk:self.draft['trunk'][key]=value
            else:self.draft[key]=value

    def populate(self):
        from studio import fmt
        r=self.data
        if self.trunk:
            self.adaptive.set(self.draft['trunk'].get('adaptive',True))
            self.wells.set(self.draft['trunk'].get('wells',True))
            t=self.draft['trunk']
            self.view_title.configure(text=self.trunk_view.get()+' · '+str(r['count'])+' triangles')
            self.lid_toggle.configure(state='disabled' if self.trunk_view.get()=='Overhead' else 'normal')
            self.surface.set('Floor only' if t.get('floorOnly') else 'Walls only' if t.get('omitFloor') else 'Floor and walls')
            self.wall.set(t.get('rearWall','Auto'))
            self.rear_menu.configure(state='disabled' if t.get('floorOnly') else 'readonly')
            self.reuse.set(t.get('reuseFloor',self.adaptive.get()))
            result=r['cargo']
            self.area.set(result['area'])
            self.offset.set(fmt([t.get('cargoX',0),t.get('cargoY',0)]))
            self.clearance.configure(text=result['message'],foreground='#ffb878' if result['warning'] else '#8deda2')
            for key,var in self.fields.items():var.set(fmt(t.get(key,result['size'])))
        else:
            self.title.set(self.selected+' · X Y Z (cm)')
            self.fields['pos'].set(fmt(r['pos']))
            self.fields['eye'].set(fmt(self.draft.get('eye',r['camera'])))
            self.fields['letter'].set(fmt(self.draft.get('letter',[4,.5,0])))
            for key,b in self.parts.items():
                b.configure(text=('● ' if key in self.draft['mounts'] else '')+key,
                            background='#86582d' if key==self.selected else '#304753')

    def drop(self,event,key):
        self.read()
        x=event.x_root-self.cv.winfo_rootx()
        y=event.y_root-self.cv.winfo_rooty()
        point=None
        if 0<=x<self.cv.winfo_width() and 0<=y<self.cv.winfo_height():
            point=[(x-self.left)/self.scale,(y-self.top)/self.scale]
        self.refresh(point,key)

    def refresh(self,click=None,key=None,refit=False):
        key=key or self.selected
        self.data=editor(self.body,self.app.files,self.layout,self.draft,self.mode,key,click,self.snap.get(),self.guide.get(),self.app.settings(),
                         groups=self.app.groups,trunk_view=self.trunk_view.get(),refit=refit,show_lid=self.show_lid.get())
        self.selected=key
        self.note.set(self.data['note'] or ('Teal shows the fixed lining. Geometry above the rim is hidden. Check in Move. Use Surface collision for cargo support.' if self.trunk else
            'Drag a part or select and click. Markers show pivots. Gold ring = factory mount. Teal = placed.'))
        if self.fields:self.populate()
        self.draw()

    def draw(self):
        if not self.data:return
        c=self.cv;c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        if w<5:return
        self.scale=k=min(w/920,h/560)
        self.left=a=(w-920*k)/2;self.top=b=(h-560*k)/2
        for _,col,pts in self.data['rows']:
            c.create_polygon(*[v*k+(b if i%2 else a) for i,v in enumerate(pts)],fill=col,
                             outline='#74dfca' if self.trunk and col=='#41928b' else '')
        if self.trunk:
            for color,pts in self.data['lines']:
                c.create_line(*[v*k+(b if i%2 else a) for i,v in enumerate(pts)],fill=color,width=2)
            return
        x,y=self.data['origin'];x=a+x*k;y=b+y*k
        if self.selected!=BADGE or not self.draft.get('name'):c.create_oval(x-13*k,y-13*k,x+13*k,y+13*k,outline='#ffbe75',width=2)
        for key,x,y,placed in self.data['pins']:
            if key==BADGE and self.draft.get('name'):continue
            x=a+x*k;y=b+y*k
            focus=key==self.selected
            r=(7 if focus else 5)*k
            c.create_oval(x-r,y-r,x+r,y+r,fill='#ffb452' if focus else '#47edc4' if placed else '#c2d2db')
            if focus:c.create_text(x+12,y-15,text=key,anchor='w',fill='#ffbf75',font=('Segoe UI',11,'bold'))

    def preview(self):
        self.read()
        self.refresh()

    def apply(self):
        previous=self.data.get('cargo')
        self.preview()
        if self.trunk and self.data['cargo']['warning'] and previous!=self.data['cargo']:
            self.clearance.configure(text=self.data['cargo']['message']+' Apply again to keep this setup.')
            return
        self.commit()

    def commit(self):
        self.app.interior=self.draft
        self.app.update()
        self.win.destroy()
