"""Tk front end for the shared holder editor."""
import tkinter as tk
from tkinter import ttk
import holders

LABELS = dict(zip(holders.OWNERS,('Body','Front left door','Front right door','Rear left door','Rear right door','Hatch')))


def edit_holders(app):
    from studio import ANCHOR
    if app.trace is not None:raise ValueError('Finish the cut before editing holders.')
    app.apply()
    manager=holders.Manager(app.files,app.groups,app.orig,app.settings(),ANCHOR)
    win=tk.Toplevel(app.root)
    win.title('Holder Manager')
    win.transient(app.root)
    win.bind('<Escape>',lambda e:win.destroy())
    win.grab_set()
    frame=ttk.Frame(win,padding=12)
    frame.pack(fill='both',expand=True)
    left=ttk.Frame(frame)
    left.grid(row=0,column=0,sticky='nsew',padx=(0,14))
    right=ttk.Frame(frame)
    right.grid(row=0,column=1,sticky='new')
    buttons=ttk.Frame(frame)
    buttons.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(10,0))
    ttk.Label(left,text='Holder Manager',font=('Segoe UI',16,'bold')).pack(anchor='w')
    views=ttk.Frame(left)
    views.pack(fill='x',pady=6)
    scale=min(1,(win.winfo_screenwidth()-460)/800,(win.winfo_screenheight()-310)/450)
    scale=1 if scale>=1 else .5
    canvas=tk.Canvas(left,width=int(800*scale),height=int(450*scale),bg='#111c21',highlightthickness=0,cursor='crosshair')
    canvas.pack()
    ttk.Label(left,text='Drag a numbered mount or click to place it. Top shows both sides. Install cans separately in game.',
              wraplength=int(780*scale)).pack(anchor='w',pady=7)
    note=tk.Text(left,bg='#1b2227',fg='#ffc27b',height=4,width=42,wrap='word',relief='flat',font=('Segoe UI',10))
    note.pack(fill='x')
    snap=tk.BooleanVar(win,True)
    draft={}
    def message(text):
        note.configure(state='normal')
        note.delete('1.0','end')
        note.insert('end',text)
        note.configure(state='disabled')
    def action(op,value=None,**kwargs):
        try:
            data=manager.action(dict(op=op,value=value,**kwargs))
        except (ValueError,IndexError) as e:
            message(str(e))
            return
        draft.update(data)
        draw(data)
    def push(parent,title,command,enabled=True,gold=False):
        b=ttk.Button(parent,text=title,command=command,style='Build.TButton' if gold else 'TButton')
        b.pack(side='left',expand=True,fill='x',padx=2,pady=3)
        if not enabled:b.state(['disabled'])
    def row():
        f=ttk.Frame(right)
        f.pack(fill='x')
        return f
    def choice(parent,title,options,current,callback,labels=None,width=13):
        f=ttk.Frame(parent)
        f.pack(side='left',expand=True,fill='x',padx=2,pady=2)
        ttk.Label(f,text=title).pack(anchor='w')
        el=ttk.Combobox(f,state='readonly',values=labels or options,width=width)
        el.pack(fill='x')
        if current in options:el.current(options.index(current))
        if callback:el.bind('<<ComboboxSelected>>',lambda e:callback(options[el.current()]))
        return el
    def vector(label,values,op,lock=False):
        ttk.Label(right,text=label).pack(anchor='w',pady=(5,0))
        f=row()
        fields=[]
        def commit(event=None):
            try:v=[x if f'{x:.3f}'==w.get() else float(w.get()) for x,w in zip(values,fields)]
            except ValueError:return message('Enter three numbers.')
            action(op,v)
        for j,x in enumerate(values):
            el=ttk.Entry(f,width=9)
            el.insert(0,f'{x:.3f}')
            el.pack(side='left',padx=2,expand=True,fill='x')
            el.bind('<Return>',commit)
            if lock and j!=1:el.state(['disabled'])
            fields.append(el)
        push(f,'Set',commit)
    def toggle(text,flag,op):
        var=tk.BooleanVar(win,flag)
        ttk.Checkbutton(right,text=text,variable=var,command=lambda:action(op,var.get())).pack(anchor='w',pady=3)
    def save():
        app.checkpoint()
        app.placement_settings['holders']=manager.rows
        app.clear_assembly()
        app.update()
        win.destroy()
    def draw(d):
        for f in (views,right,buttons):
            for w in f.winfo_children():w.destroy()
        rows=d['rows']
        for v in ('Left','Right','Front','Rear','Top'):
            push(views,v,lambda v=v:action('view',v),gold=d['view']==v)
        canvas.delete('all')
        def image(data):
            im=tk.PhotoImage(master=win,data=data)
            return im if scale==1 else im.subsample(2,2)
        canvas.images=[image(d['background'])]
        canvas.create_image(0,0,image=canvas.images[0],anchor='nw')
        for i,x,y,key in d['marks']:
            x,y=x*scale,y*scale
            canvas.images.append(image(d['images'][key]))
            canvas.create_image(x,y,image=canvas.images[-1])
            canvas.create_oval(x-10,y-10,x+10,y+10,outline='',fill='#ffb452' if i==d['index'] else '#7fefdb')
            canvas.create_text(x,y,text=str(i+1),fill='#0c2426',font=('Segoe UI',9,'bold'))
        f=row()
        choice(f,'Count',list(range(11)),len(rows),lambda n:action('count',n,preset=preset.get()),width=5)
        preset=choice(f,'Layout',holders.PRESETS,d['preset'],None,width=11)
        push(f,'Arrange all',lambda:action('layout',len(rows),preset=preset.get()),bool(rows))
        if rows:
            r=rows[d['index']]
            choice(row(),'Selected holder',list(range(len(rows))),d['index'],lambda n:action('select',n),
                   [f"#{i+1} · {x['side']} · {x['kind']} · {LABELS[x['part']]}" for i,x in enumerate(rows)])
            f=row()
            choice(f,'Mount on',d['owners'],r['part'],lambda v:action('owner',v),[LABELS[p] for p in d['owners']],17)
            choice(f,'Orientation',[*holders.SIDES,'Custom'],r['side'],lambda v:action('side',v))
            choice(row(),'Can preview',holders.KINDS,r['kind'],lambda v:action('kind',v))
            toggle('Empty bracket',r.get('empty',False),'empty')
            vector('Vehicle X / Y / Z (cm)',d['position'],'pos')
            toggle('Keep upright',r['upright'],'upright')
            vector('Pitch / yaw / roll (degrees)',r['rot'],'rot',r['upright'])
            ttk.Checkbutton(right,text='Snap on side-view placement',variable=snap).pack(anchor='w',pady=5)
            f=row()
            push(f,'Snap to surface',lambda:action('snap'))
            push(f,'Mirror',lambda:action('mirror'),len(rows)<10)
            push(f,'Remove',lambda:action('remove'))
            f=row()
            push(f,'Distribute evenly',lambda:action('distribute'))
            push(f,'Straighten all',lambda:action('straighten'))
        message('Check clearance before export. Arrange all replaces the current layout.' if d['issues'] is None
                else '\n'.join(d['issues']) or 'No conflicts found in sampled checks. Confirm the fit in game.')
        push(buttons,'Undo',lambda:action('undo'),d['undo'])
        push(buttons,'Redo',lambda:action('redo'),d['redo'])
        push(buttons,'Check clearance',lambda:action('check'))
        push(buttons,'Cancel',win.destroy)
        push(buttons,'Apply holders',lambda:app.guard(save),gold=True)
    def down(e):
        canvas.start=next((i for i,x,y,_ in draft['marks'] if (e.x-x*scale)**2+(e.y-y*scale)**2<14**2),None)
    def release(e):
        if not draft['rows']:return
        if not draft['marks']:return message('Choose a mount and set its orientation to this side first.')
        i=canvas.start
        if i is not None and any(n==i and (e.x-x*scale)**2+(e.y-y*scale)**2<5**2 for n,x,y,_ in draft['marks']):
            action('select',i)
        else:action('move',[e.x/scale,e.y/scale],snap=snap.get(),index=draft['index'] if i is None else i)
    canvas.bind('<Button-1>',down)
    canvas.bind('<ButtonRelease-1>',release)
    action('open')
    app.root.wait_window(win)
