"""Collision Workshop layout; editing and file behavior live in editor.py."""
import math
import tkinter as tk
from tkinter import ttk
from .collision_core import MODES

BG='#101a21';PANEL='#192932';FG='#e4edf3';MUTED='#9bafbd';ACCENT='#ffae5a'

def build_ui(e):
    root=e.root
    if not getattr(e,'embedded',False):
        style=ttk.Style();style.theme_use('clam')
        style.configure('.',background=PANEL,foreground=FG,font=('Segoe UI',10),fieldbackground=BG,bordercolor='#30424f')
        style.configure('TButton',padding=(8,6));style.map('TButton',background=[('active','#2b4555')])
        style.configure('Accent.TButton',background='#217c6b',foreground='#ffffff');style.map('Accent.TButton',background=[('active','#2a9681')])
        style.configure('Danger.TButton',foreground='#f7a2a2')
        style.configure('TEntry',padding=3);style.configure('Treeview',rowheight=27,fieldbackground=BG,background=BG)
        style.map('Treeview',background=[('selected','#245c55')]);style.configure('TCombobox',fieldbackground=BG,arrowcolor=FG)
        style.map('TCombobox',fieldbackground=[('readonly',BG)],foreground=[('readonly',FG)])
        style.configure('TNotebook',background=PANEL,borderwidth=0);style.configure('TNotebook.Tab',padding=(12,7))
        style.map('TNotebook.Tab',background=[('selected','#284050')],foreground=[('selected',ACCENT)])
    def label(parent,text,color=FG,size=10,bold=False,**kw):
        return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)
    def button(parent,text,command,**kw):
        return ttk.Button(parent,text=text,command=lambda:e.guard(command),**kw)
    def tree(parent,**kw):
        frame=tk.Frame(parent,bg=PANEL);frame.pack(fill='both',expand=True)
        widget=ttk.Treeview(frame,show='tree',selectmode='browse',**kw)
        scroll=ttk.Scrollbar(frame,orient='vertical',command=widget.yview);scroll.pack(side='right',fill='y')
        widget.configure(yscrollcommand=scroll.set);widget.pack(fill='both',expand=True)
        return widget

    top=tk.Frame(root,bg=BG,padx=16,pady=5);top.pack(fill='x')
    brand=tk.Frame(top,bg=BG);brand.pack(side='left')
    label(brand,'Collision Workshop',size=18,bold=True).pack(anchor='w')
    label(brand,getattr(e,'part','UNDER the SAND'),ACCENT,10).pack(anchor='w')
    for text,cmd,sty in [('Apply to vehicle',e.export,'Build.TButton'),('Save shapes',e.save,'TButton'),('Load shapes',e.load_project,'TButton'),('Cancel',e.close,'TButton')] if getattr(e,'embedded',False) else [('Export PAK',e.export,'Accent.TButton'),('Save project',e.save,'TButton'),('Open project',e.load_project,'TButton'),('Import asset',e.import_file,'TButton')]:
        button(top,text,cmd,style=sty).pack(side='right',padx=4)

    # Reserve status space before the resizable workspace.
    e.status=tk.StringVar(value='Ready')
    tk.Label(root,textvariable=e.status,bg=BG,fg=ACCENT,anchor='w',padx=16,pady=7).pack(side='bottom',fill='x')
    main=tk.PanedWindow(root,bg=BG,sashwidth=7);main.pack(fill='both',expand=True,padx=12,pady=(0,4))
    left=tk.Frame(main,bg=PANEL,width=250);main.add(left,minsize=230,stretch='never')
    tabs=ttk.Notebook(left);tabs.pack(fill='both',expand=True,padx=8,pady=10)
    library=tk.Frame(tabs,bg=PANEL,padx=4,pady=10);tools=tk.Frame(tabs,bg=PANEL,padx=10,pady=12);source=tk.Frame(tabs,bg=PANEL,padx=10,pady=12)
    tabs.add(library,text='Vehicles');tabs.add(tools,text='Tools');tabs.add(source,text='Source')
    label(library,'Find a vehicle',bold=True).pack(anchor='w',pady=(0,5))
    e.search=tk.StringVar(value='body');ttk.Entry(library,textvariable=e.search).pack(fill='x');e.search.trace_add('write',lambda *_:e.filter_catalog())
    e.vehicle_only=tk.BooleanVar(value=True);ttk.Checkbutton(library,text='Vehicle meshes only',variable=e.vehicle_only,command=e.filter_catalog).pack(anchor='w',pady=8)
    e.assets_tree=tree(library);e.assets_tree.bind('<<TreeviewSelect>>',e.pick_asset)
    label(library,'[stock] Base game    [mod] Installed mod',MUTED,9).pack(anchor='w',pady=7)
    button(library,'Refresh vehicles',e.scan).pack(fill='x')
    for title,description,cmd in [
        ('Generate from mesh','Follow the exterior or fill the interior.',e.fill_dialog),
        ('Draw triangle','Click three corners for a solid wedge.',e.triangle_dialog),
        ('Fit angled box','Combine steps or fit a sloping panel.',e.slope_dialog),
        ('Simplify collision','Replace fine detail with fewer broad pieces.',lambda:e.merge_collisions(simplify=True)),
        ('Merge collision','Combine overlapping pieces.',e.merge_collisions)]:
        button(tools,title,cmd).pack(fill='x',pady=(0,4))
        label(tools,description,MUTED,9,wraplength=195,justify='left').pack(anchor='w',pady=(0,5))
    ttk.Separator(tools).pack(fill='x',pady=6)
    button(tools,'Delete all collisions',e.delete_all,style='Danger.TButton').pack(fill='x',pady=8)
    label(tools,'Start from scratch. Ctrl+Z restores your previous layout.',MUTED,9,wraplength=195,justify='left').pack(anchor='w')
    button(source,'Choose game folder',e.choose_game).pack(fill='x',pady=(0,12))
    e.asset_info=tk.StringVar(value='Select a vehicle.')
    info=tk.Label(source,textvariable=e.asset_info,bg=PANEL,fg=MUTED,wraplength=200,justify='left',anchor='nw');info.pack(fill='x');info.bind('<Configure>',lambda event:info.configure(wraplength=max(100,event.width)))

    middle=tk.Frame(main,bg=BG);main.add(middle,stretch='always',minsize=450)
    toolbar=tk.Frame(middle,bg=PANEL,padx=6,pady=5);toolbar.pack(fill='x')
    for text,cmd in [('Orbit',lambda:e.view(-.65,.48)),('Fit vehicle',e.fit),('Focus part',e.focus_selected)]:button(toolbar,text,cmd).pack(side='left',padx=2)
    button(toolbar,'Add box',e.add_strip).pack(side='left',padx=2)
    button(toolbar,'Redo',e.redo).pack(side='right',padx=2);button(toolbar,'Undo',e.undo).pack(side='right',padx=2)
    viewbar=tk.Frame(middle,bg=PANEL,padx=8,pady=5);viewbar.pack(fill='x')
    label(viewbar,'View').pack(side='left',padx=(0,5))
    e.side_view=tk.StringVar(value='+X')
    side=ttk.Combobox(viewbar,textvariable=e.side_view,values=['+X','-X','+Y','-Y','+Z','-Z'],state='readonly',width=3);side.pack(side='left')
    side.bind('<<ComboboxSelected>>',lambda event:e.view(*{'+X':(0,0),'-X':(math.pi,0),'+Y':(math.pi/2,0),'-Y':(-math.pi/2,0),'+Z':(0,math.pi/2),'-Z':(0,-math.pi/2)}[e.side_view.get()]))
    e.shaded=tk.BooleanVar(value=True);e.show_mesh=tk.BooleanVar(value=False);e.show_all=tk.BooleanVar(value=True);e.show_disabled=tk.BooleanVar(value=False)
    for text,var in [('Shading',e.shaded),('Wireframe',e.show_mesh)]:ttk.Checkbutton(viewbar,text=text,variable=var,command=e.schedule_draw).pack(side='left',padx=8)
    display=ttk.Menubutton(viewbar,text='Visibility');display.pack(side='right')
    menu=tk.Menu(display,tearoff=False);display.configure(menu=menu)
    e.fast_navigation=tk.BooleanVar(value=True)
    menu.add_checkbutton(label='Fast navigation (full detail when stopped)',variable=e.fast_navigation,command=e.schedule_draw)
    menu.add_separator()
    menu.add_checkbutton(label='Show all collision parts',variable=e.show_all,command=e.refresh_shapes)
    e.show_linked=tk.BooleanVar(value=True)
    menu.add_checkbutton(label='Attached shapes (blue)',variable=e.show_linked,command=e.schedule_draw)
    menu.add_checkbutton(label='Show disabled parts',variable=e.show_disabled,command=e.refresh_shapes)
    helpbar=tk.Frame(middle,bg=BG,pady=7);helpbar.pack(side='bottom',fill='x')
    label(helpbar,'Right-click to add or paste · Drag squares to resize',MUTED,9).pack()
    label(helpbar,'Drag part: move · Shift: axis lock · Empty space: orbit',MUTED,9).pack()
    e.canvas=tk.Canvas(middle,bg='#101a21',highlightthickness=0);e.canvas.pack(fill='both',expand=True)
    e.canvas.bind('<Motion>',e.triangle_guide)
    for event,cmd in [('<Configure>',lambda event:e.schedule_draw()),('<ButtonPress-1>',e.begin_drag),('<B1-Motion>',e.orbit),('<ButtonRelease-1>',e.end_drag),('<ButtonPress-3>',e.begin_pan),('<B3-Motion>',e.pan_drag),('<ButtonRelease-3>',e.end_pan),('<MouseWheel>',e.wheel)]:e.canvas.bind(event,cmd)

    right=tk.Frame(main,bg=PANEL,width=310,padx=10,pady=10);main.add(right,minsize=310,stretch='never')
    label(right,'Collision parts',size=13,bold=True).pack(anchor='w')
    e.parts_count=tk.StringVar(value='No vehicle selected');tk.Label(right,textvariable=e.parts_count,bg=PANEL,fg=MUTED,font=('Segoe UI',9)).pack(anchor='w',pady=(2,8))
    listframe=tk.Frame(right,bg=PANEL,height=120);listframe.pack(fill='x');listframe.pack_propagate(False)
    e.shape_list=tree(listframe,height=4);e.shape_list.bind('<<TreeviewSelect>>',e.pick_shape)
    addbar=tk.Frame(right,bg=PANEL);addbar.pack(fill='x',pady=7)
    for kind in ('Box','Sphere','Capsule'):button(addbar,'+ '+kind,lambda k=kind:e.add(k)).pack(side='left',fill='x',expand=True,padx=1)
    actions=tk.Frame(right,bg=PANEL);actions.pack(fill='x',pady=(0,8))
    button(actions,'Duplicate',e.duplicate).pack(side='left',fill='x',expand=True,padx=1)
    button(actions,'Remove',e.remove).pack(side='left',fill='x',expand=True,padx=1)
    e.lock_button=button(right,'Lock and hide',e.toggle_lock);e.lock_button.pack(fill='x',pady=(0,5))
    e.edit_title=tk.StringVar(value='Select a part');tk.Label(right,textvariable=e.edit_title,bg=PANEL,fg=ACCENT,font=('Segoe UI',10,'bold'),anchor='w').pack(fill='x',pady=(3,8))
    inspector=ttk.Notebook(right);inspector.pack(fill='both',expand=True)
    edit_host=tk.Frame(inspector,bg=PANEL);physics=tk.Frame(inspector,bg=PANEL,padx=7,pady=10);help=tk.Frame(inspector,bg=PANEL,padx=7,pady=10)
    inspector.add(edit_host,text='Transform');inspector.add(physics,text='Physics');inspector.add(help,text='Shortcuts')
    edit_canvas=tk.Canvas(edit_host,bg=PANEL,highlightthickness=0,width=280)
    scroll=ttk.Scrollbar(edit_host,orient='vertical',command=edit_canvas.yview);scroll.pack(side='right',fill='y')
    edit_canvas.configure(yscrollcommand=scroll.set);edit_canvas.pack(fill='both',expand=True)
    edit=tk.Frame(edit_canvas,bg=PANEL,padx=7,pady=8);window=edit_canvas.create_window(0,0,window=edit,anchor='nw')
    edit.bind('<Configure>',lambda event:edit_canvas.configure(scrollregion=edit_canvas.bbox('all')))
    edit_canvas.bind('<Configure>',lambda event:edit_canvas.itemconfigure(window,width=event.width))
    def scroll_inspector(event):
        widget=event.widget
        while widget is not None:
            if widget is edit_canvas:
                edit_canvas.yview_scroll(-int(event.delta/120),'units');return
            widget=getattr(widget,'master',None)
    root.bind('<MouseWheel>',scroll_inspector,add='+')
    e.inspector_scroll=edit_canvas
    e.form=tk.Frame(edit,bg=PANEL);e.form.pack(fill='x');e.dimension_groups={}
    for group,title,keys,names in [('Position','Position · cm',['cx','cy','cz'],['X','Y','Z']),('Rotation','Rotation · degrees',['rx','ry','rz'],['Pitch','Yaw','Roll']),('Size','Size · cm',['sx','sy','sz'],['X','Y','Z']),('Scale','Scale',['kx','ky','kz'],['X','Y','Z']),('Round','Round shape · cm',['radius','length'],['Radius','Length'])]:
        frame=tk.Frame(e.form,bg=PANEL);e.dimension_groups[group]=frame
        label(frame,title,MUTED,9).pack(anchor='w',pady=(0,3));row=tk.Frame(frame,bg=PANEL);row.pack(fill='x')
        for key,name in zip(keys,names):
            cell=tk.Frame(row,bg=PANEL);cell.pack(side='left',fill='x',expand=True,padx=(0,3))
            label(cell,name,MUTED,8).pack(anchor='w')
            var=tk.StringVar();e.fields[key]=var;entry=ttk.Entry(cell,textvariable=var,width=6);e.entries[key]=entry;entry.pack(fill='x');entry.bind('<Return>',lambda event:e.apply_and_focus())
    button(edit,'Apply changes  ↵',e.apply_and_focus,style='Accent.TButton').pack(fill='x',pady=(3,8))
    ttk.Separator(edit).pack(fill='x',pady=4)
    stepbar=tk.Frame(edit,bg=PANEL);stepbar.pack(fill='x',pady=5)
    label(stepbar,'Move step · cm',MUTED,9).pack(side='left')
    e.nudge_step=tk.StringVar(value='1');e.nudge_entry=ttk.Entry(stepbar,textvariable=e.nudge_step,width=6);e.nudge_entry.pack(side='right');e.nudge_entry.bind('<Return>',lambda event:e.canvas.focus_set())
    movebar=tk.Frame(edit,bg=PANEL);movebar.pack(fill='x');e.move_buttons={}
    for label_,key in [('-X','Down'),('+X','Up'),('-Y','Left'),('+Y','Right'),('-Z','Next'),('+Z','Prior')]:
        b=button(movebar,label_,lambda k=key:e.move_button(k),width=2);b.pack(side='left',expand=True,fill='x',padx=1);e.move_buttons[key]=b
    button(edit,'Enable arrow keys',e.enable_movement).pack(fill='x',pady=7)
    label(physics,'Collision behavior',bold=True).pack(anchor='w',pady=(0,8))
    e.mode=tk.StringVar(value='QueryAndPhysics');e.mode_control=ttk.Combobox(physics,textvariable=e.mode,values=MODES,state='readonly',width=20);e.mode_control.pack(fill='x')
    e.mass=tk.BooleanVar(value=True);e.mass_control=ttk.Checkbutton(physics,text='Contributes to mass',variable=e.mass);e.mass_control.pack(anchor='w',pady=12)
    label(physics,'Query = interaction checks\nPhysics = physical contact\nNoCollision = disabled',MUTED,9,justify='left').pack(anchor='w',pady=8)
    button(physics,'Apply changes',e.apply_and_focus,style='Accent.TButton').pack(fill='x',pady=8)
    label(help,'Drag a part to move it.\nShift: lock to one X / Y / Z axis\nEmpty-space drag: orbit camera\nRight-drag: pan · Scroll: zoom\n\nResize: drag an X / Y / Z square\nUniform size: hold Shift while dragging\nCancel resize: Esc\n\nMove: arrow keys (X / Y)\nVertical: Page Up / Page Down\nFine move: Shift + arrow\n\nCopy / paste: right-click menu\nUndo: Ctrl+Z     Redo: Ctrl+Y\nSave project: Ctrl+S\n\nNew parts use the orbit focus depth.\nApply edits before vehicle export.',MUTED,9,justify='left',wraplength=265).pack(anchor='w')
    main.paneconfigure(right,width=330)
    for widget in (e.canvas,e.shape_list,root):
        for key in ('Left','Right','Up','Down','Prior','Next','KP_Left','KP_Right','KP_Up','KP_Down','KP_Prior','KP_Next'):widget.bind('<KeyPress-'+key+'>',e.nudge_key)
    root.bind('<Escape>',lambda event:e.cancel_resize());root.bind('<Control-z>',lambda event:e.undo());root.bind('<Control-y>',lambda event:e.redo());root.bind('<Control-s>',lambda event:e.guard(e.save))
    if not e.embedded:root.protocol('WM_DELETE_WINDOW',e.close)
    if getattr(e,'embedded',False):
        tabs.hide(library);tabs.select(tools)
        # Route shortcuts to this workspace instead of the project underneath.
        def scope(widget):
            for child in widget.winfo_children():
                child.bindtags(tuple(str(root) if t==str(root.winfo_toplevel()) else t for t in child.bindtags()))
                scope(child)
        scope(root)
    else:root.after(100,lambda:e.guard(e.scan))
