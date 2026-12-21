"""Desktop workspace layout, independent from mesh and project state."""
import math
import tkinter as tk
from tkinter import ttk

PANEL='#1b1e22'
ACCENT='#ffad58'
MUTED='#adb5be'
TOOLS=('Parts','Sockets','Collision','Tune','Build','Frame','Fit','Move')
PART_NAMES=('Body','Front left door','Front right door','Rear left door','Rear right door','Hood','Hatch','Windshield')

def theme():
    style=ttk.Style()
    style.theme_use('clam')
    style.configure('.',background=PANEL,foreground='#eff1f3',font=('Segoe UI',10),
                    borderwidth=0,bordercolor='#3b4149',lightcolor=PANEL,darkcolor=PANEL,focuscolor='#59636b')
    style.configure('TButton',background='#2a2f35',padding=(8,5),anchor='center')
    style.map('TButton',background=[('active','#3c444d')],foreground=[('disabled','#87919b')])
    style.configure('Nav.TButton',background=PANEL,anchor='w',padding=(10,5),foreground='#ccd2db')
    style.configure('Chosen.TButton',background='#433326',foreground=ACCENT,anchor='w',padding=(10,5))
    style.map('Chosen.TButton',background=[('active','#523d29')])
    style.configure('Build.TButton',background=ACCENT,foreground='#291e10',font=('Segoe UI',10,'bold'))
    style.map('Build.TButton',background=[('active','#ffc88c')])
    style.configure('Caption.TLabel',foreground=MUTED,font=('Segoe UI',9,'bold'))
    style.configure('TEntry',fieldbackground='#12161a',insertcolor='white',padding=4)
    style.configure('TCombobox',padding=4,arrowcolor=MUTED)
    style.map('TCombobox',fieldbackground=[('readonly','#282d33')],foreground=[('readonly','white')])
    style.map('TCheckbutton',background=[('active','#33383d')])
    style.configure('Treeview',background='#161a1d',fieldbackground='#161a1d',rowheight=25)
    style.map('Treeview',background=[('selected','#305955')],foreground=[('selected','white')])
    style.configure('Treeview.Heading',background='#282e35')
    style.configure('Vertical.TScrollbar',troughcolor=PANEL,background='#414850',arrowsize=11)
    style.layout('Inspector.TNotebook.Tab',[])
    style.configure('Inspector.TNotebook',tabmargins=0,borderwidth=0)

def action(parent,text,fn,style='TButton',**options):
    b=ttk.Button(parent,text=text,style=style,**options,command=fn)
    return b

def workspace(app,root,parts):
    theme()
    root.minsize(980,650)
    app.banner=head=ttk.Frame(root,padding=(15,10))
    head.pack(fill='x')
    mark=tk.Canvas(head,width=40,height=32,bg=PANEL,highlightthickness=0)
    mark.pack(side='left',padx=(0,10))
    for x in (0,11):mark.create_polygon(x,28,x+13,5,x+20,5,x+7,28,fill=ACCENT)
    mark.create_polygon(22,28,30,14,38,28,fill=ACCENT)
    logo=ttk.Frame(head);logo.pack(side='left')
    ttk.Label(logo,text="Baron's Vehicle Workshop",font=('Segoe UI',14,'bold')).pack(anchor='w')
    ttk.Label(logo,text='UNDER THE SAND EDITION',foreground=ACCENT,font=('Segoe UI',8,'bold')).pack(anchor='w')
    app.project_actions=actions=ttk.Frame(head);actions.pack(side='right')
    for name,fn in [('Undo edit',lambda:app.project_step(False)),('Redo edit',lambda:app.project_step(True)),
                    ('Open',app.open_project),('Save project',app.save_project),('Export PAK',app.export)]:
        action(actions,name,lambda f=fn:app.guard(f),'Build.TButton' if name=='Export PAK' else 'TButton').pack(side='left',padx=3)
    app.workspace=area=ttk.Frame(root)
    area.pack(fill='both',expand=True)
    nav=ttk.Frame(area,padding=(10,5));nav.pack(fill='x')
    action(nav,'Components',lambda:toggle(app,'library'),width=13).pack(side='left')
    action(nav,'Inspector',lambda:toggle(app,'inspector'),width=13).pack(side='right')
    bar=ttk.Frame(nav);bar.pack()
    app.tool_buttons={}
    for i in (0,1,2,3,5,6,7,4):
        b=action(bar,TOOLS[i],lambda n=i:select_tool(app,n),'Nav.TButton',width=8)
        b.pack(side='left',padx=1)
        app.tool_buttons[i]=b
    app.library=library=ttk.Frame(area,padding=(12,9))
    library.pack(side='left',fill='y')
    ttk.Label(library,text='VEHICLE BASE',style='Caption.TLabel').pack(anchor='w')
    app.inspector=right=ttk.Frame(area,width=335)
    right.pack(side='right',fill='y')
    right.pack_propagate(False)
    ttk.Label(right,text='INSPECTOR',style='Caption.TLabel').pack(anchor='w',padx=14,pady=(10,0))
    app.context=ttk.Label(right,font=('Segoe UI',14,'bold'))
    app.context.pack(anchor='w',padx=14,pady=(1,6))
    app.scroll=cv=tk.Canvas(right,bg=PANEL,highlightthickness=0)
    scrollbar=ttk.Scrollbar(right,command=cv.yview)
    scrollbar.pack(side='right',fill='y')
    cv.configure(yscrollcommand=scrollbar.set);cv.pack(fill='both',expand=True)
    inner=ttk.Frame(cv,padding=(4,0))
    window=cv.create_window(0,0,window=inner,anchor='nw')
    cv.bind('<Configure>',lambda e:cv.itemconfigure(window,width=e.width))
    inner.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
    def scroll(e):
        if str(e.widget).startswith(str(inner)) and cv.winfo_height()<inner.winfo_height():
            cv.yview_scroll(-int(e.delta/120),'units')
    root.bind('<MouseWheel>',scroll,add='+')
    app.footer=footer=ttk.Frame(area)
    footer.pack(side='bottom',fill='x')
    def guide():
        import quick_guide
        quick_guide.show(root)
    app.guide_button=action(footer,'Quick guide   F1',lambda:app.guard(guide))
    app.guide_button.pack(side='right',padx=6,pady=3)
    root.bind('<F1>',lambda event:app.guide_button.invoke())
    app.status=ttk.Label(footer,foreground=MUTED,padding=(12,6))
    app.status.pack(side='left',fill='x',expand=True)
    app.viewport=ttk.Frame(area);app.viewport.pack(fill='both',expand=True)
    return inner

def components(app,parts):
    library=app.library
    ttk.Label(library,text='COMPONENTS',style='Caption.TLabel').pack(anchor='w',pady=(12,5))
    app.component_buttons={}
    def choose(key):
        select_tool(app,0)
        app.part.set(key);app.select()
    for key,name in zip(parts,PART_NAMES):
        b=action(library,name,lambda k=key:app.guard(lambda:choose(k)),'Nav.TButton',width=21)
        b.pack(fill='x')
        app.component_buttons[key]=b
    def load():
        if app.trace is not None:raise ValueError('Apply or cancel the cut before importing.')
        select_tool(app,0)
        app.load()
    action(library,'+  Import model or ZIP',lambda:app.guard(load)).pack(fill='x',pady=8)
    ttk.Label(library,text='WORKSHOPS',style='Caption.TLabel').pack(anchor='w',pady=5)
    for title,fn in [('Object Manager',app.open_objects),('Edit engine bay',app.edit_engine_bay),
                     ('Edit interior',lambda:app.edit_interior('cabin')),('Add trunk lining',lambda:app.edit_interior('trunk')),
                     ('Panel Builder',app.edit_panels),('Collision Workshop',app.launch_collision)]:
        b=action(library,title,lambda f=fn:app.guard(f),'Nav.TButton')
        b.pack(fill='x')
        if title=='Collision Workshop':app.collision_launch=b

def toggle(app,name):
    pane=getattr(app,name)
    if pane.winfo_manager():pane.pack_forget()
    else:pane.pack(before=app.footer,side='left' if name=='library' else 'right',fill='y')

def select_tool(app,index):
    if not app.inspector.winfo_manager():toggle(app,'inspector')
    app.tabs.select(index)

def sync(app,disabled):
    tab=app.tabs.index('current')
    part=app.part.get()
    for i,b in app.tool_buttons.items():b.configure(style='Chosen.TButton' if i==tab else 'Nav.TButton')
    for (key,b),name in zip(app.component_buttons.items(),PART_NAMES):
        active=key in app.parts or key in app.named_parts or key in app.fit
        b.configure(text=('●   ' if active else '○   ')+name,state='disabled' if key in disabled else 'normal',
                    style='Chosen.TButton' if key==part else 'Nav.TButton')
        if tab==0 and key==part:app.context.configure(text=name)
    if tab:app.context.configure(text=TOOLS[tab])
    # Only scroll through controls on the active page.
    page=app.tabs.nametowidget(app.tabs.select())
    def resize():
        if app.tabs.winfo_exists() and app.tabs.select()==str(page):
            app.tabs.configure(height=page.winfo_reqheight()+5)
    if page.winfo_reqheight()<5:app.root.after_idle(resize)
    else:resize()

def cameras(app,parent):
    row=ttk.Frame(parent,padding=5);row.pack(side='bottom',fill='x')
    group=ttk.Frame(row);group.pack()
    def view(yaw,pitch):
        if app.tabs.index('current')==1 and app.cabin_view:app.socket_camera('orbit')
        if app.socket_center is None:app.zoom=1
        app.angle=yaw;app.pitch=pitch;app.pan_x=app.pan_y=0;app.draw()
    for title,yaw,pitch in [('3D',-.62,.33),('Side',0,0),('Front',-math.pi/2,0),('Top',0,math.pi/2)]:
        action(group,title,lambda a=yaw,b=pitch:view(a,b),width=6).pack(side='left',padx=2)
    app.view_inverted=tk.BooleanVar(value=False)
    ttk.Checkbutton(group,text='View inverted',variable=app.view_inverted,command=app.draw).pack(side='left',padx=5)
    app.grid_visible=tk.BooleanVar(value=True)
    ttk.Checkbutton(group,text='Grid',variable=app.grid_visible,command=app.draw).pack(side='left',padx=7)
