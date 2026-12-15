"""UNDER the SAND Collision Workshop — run with Python 3.11+."""
import copy, json, math, sys, traceback, threading, queue, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk
from .collision_core import Archive, Document, MODES, shape_points, merge_all_collisions
from .part_state import next_label,protect_locked

HOME=Path(__file__).resolve().parent
from .app_paths import game_root,set_game
GAME=game_root()/'UnderTheSandREDUX/Content/Paks'
BG='#101a21';PANEL='#192932';FG='#e4edf3';MUTED='#8fa5b5';ACCENT='#ffae5a'

def hull2(points):
    points=sorted(set(points))
    if len(points)<3:return points
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lower=[];upper=[]
    for p in points:
        while len(lower)>1 and cross(lower[-2],lower[-1],p)<=0:lower.pop()
        lower.append(p)
    for p in reversed(points):
        while len(upper)>1 and cross(upper[-2],upper[-1],p)<=0:upper.pop()
        upper.append(p)
    return lower[:-1]+upper[:-1]

class Editor:
    embedded=False
    def __init__(self,root):
        self.root=root
        self.drawing=False
        self.triangle_points=None
        if not self.embedded:
            root.title('UNDER the SAND · Collision Workshop');root.geometry('1440x880');root.minsize(1120,720)
        root.configure(bg=BG)
        self.doc=None;self.shapes=[];self.undo_stack=[];self.redo_stack=[];self.saved=[];self.active=None;self.catalog=[];self.visible=[];self.arcs={};self.yaw=-.65;self.pitch=.48;self.zoom=1;self.pan=[0,0];self.origin=[0,0,0];self.drag=None;self.draw_job=None;self.fields={};self.entries={};self.loading=False
        self.mesh_points=[];self.mesh_edges=[];self.collision_points=[];self.wire_image=None;self.wire_key=None
        self.focused_selection=None;self.shape_clipboard=None;self.right_moved=False;self.context_menu=None;self.resize_drag=None;self.move_drag=None;self.shape_hit_polygons=[];self.resize_handles={};self.navigation_until=0;self.detail_job=None
        from .editor_ui import build_ui
        build_ui(self)

    def guard(self,fn):
        try:return fn()
        except Exception as e:
            (HOME/'last_error.txt').write_text(traceback.format_exc(),encoding='utf-8');messagebox.showerror('Collision Workshop',str(e));self.status.set('Action failed: '+str(e))
    def dirty(self):return self.doc is not None and self.shapes!=self.saved
    def can_leave(self):return not self.dirty() or messagebox.askyesno('Unsaved changes','Discard unsaved shape changes? Save your project first to keep them.')
    def close(self):
        if self.can_leave():self.root.destroy()
    def choose_game(self):
        global GAME
        folder=filedialog.askdirectory(title='Choose your UNDER the SAND installation folder')
        if not folder:return False
        set_game(folder);GAME=game_root()/'UnderTheSandREDUX/Content/Paks'
        self.scan();return True
    def scan(self):
        if not GAME.is_dir():
            self.status.set('Choose your game folder to load vehicles')
            self.choose_game();return
        self.status.set('Reading installed PAK indexes…');self.root.update_idletasks();self.catalog=[];self.arcs={};errors=[]
        for path in sorted(GAME.glob('*.pak')):
            try:self.add_archive(path)
            except Exception as e:errors.append(path.name+': '+str(e))
        self.filter_catalog();self.status.set(f'{len(self.catalog)} mesh sources found. Choose a mesh; [mod] entries preserve that mod’s geometry.')
        if errors:messagebox.showwarning('Some archives were skipped','\n'.join(errors))
        if not self.doc:
            candidate=next((x for x in self.catalog if x[1].endswith('SM_CamperMini_Body')),None)
            if candidate:self.open_asset(*candidate)
    def add_archive(self,path):
        arc=Archive(path);self.arcs[str(arc.path)]=arc
        self.catalog=[x for x in self.catalog if x[0]!=str(arc.path)]+[(str(arc.path),n) for n in arc.meshes()]
    def import_file(self):
        path=filedialog.askopenfilename(title='Import game or mod archive',initialdir=str(GAME),filetypes=[('Game assets','*.pak *.uasset')])
        if path:self.add_archive(path);self.search.set('');self.vehicle_only.set(False);self.filter_catalog()
    def filter_catalog(self):
        query=self.search.get().lower().split();self.visible=[];self.assets_tree.delete(*self.assets_tree.get_children())
        for path,key in self.catalog:
            if self.vehicle_only.get() and not any(t in key.lower() for t in ('car','truck','vehicle','trailer','camper','wagon','sierra','van','bus')):continue
            if not all(q in (key+' '+Path(path).name).lower() for q in query):continue
            i=len(self.visible);self.visible.append((path,key));suffix=' [stock]' if self.arcs[path].version==11 else ' [mod]'
            self.assets_tree.insert('', 'end',iid=str(i),text=key.rsplit('/',1)[-1]+suffix)
        self.asset_info.set(f'{len(self.visible)} matching assets\nStock and each mod are separate sources.')
    def pick_asset(self,e=None):
        selected=self.assets_tree.selection()
        if selected:
            path,key=self.visible[int(selected[0])]
            if self.doc and str(self.doc.archive.path)==path and key in (self.doc.key,self.preview_key):return
            if self.can_leave():self.guard(lambda:self.open_asset(path,key))
    def open_asset(self,path,key):
        archive=self.arcs[path];links=archive.vehicle_mesh_links();visual_key=None;role=None
        if key in links:visual_key=key;role=links[key];key=role['collision']
        else:
            match=next(((visual,info) for visual,info in links.items() if info['collision']==key),None)
            if match:visual_key,role=match
        doc=Document(archive,key)
        if visual_key:
            visual=Document(archive,visual_key)
            # Preview/fill use the visible shell. Original asset bytes, shape
            # data and export destination remain the actual collision chassis.
            doc.vertices,doc.triangles=visual.vertices,visual.triangles
        self.preview_key=visual_key or key
        self.doc=doc;self.shapes=copy.deepcopy(doc.shapes);self.saved=copy.deepcopy(self.shapes);self.undo_stack=[];self.redo_stack=[];self.active=0 if self.shapes else None
        self.cache_mesh()
        info=key+'\n\nSource: '+Path(path).name
        if visual_key:info=f'Visible: {visual_key.rsplit("/",1)[-1]}\nCollision/export: {key.rsplit("/",1)[-1]}\nBody component: NoCollision\nBlueprint: {role["blueprint"].rsplit("/",1)[-1]}\n\nSource: {Path(path).name}'
        self.asset_info.set(info);self.refresh_shapes();self.fit();self.status.set(f'{key.rsplit("/",1)[-1]} · {len(self.shapes)} shapes · {len(doc.triangles):,} mesh triangles'+(' · visible body is collision-disabled; editing chassis' if visual_key else (' · Mesh preview unavailable' if not doc.vertices else '')))
    def cache_mesh(self):
        # UV seams duplicate positions. Weld only the preview, never exported data.
        lookup={};points=[];remap=[]
        for point in self.doc.vertices:
            point=tuple(point)
            if point not in lookup:lookup[point]=len(points);points.append(point)
            remap.append(lookup[point])
        edges=set()
        for tri in self.doc.triangles:
            a,b,c=(remap[i] for i in tri)
            for x,y in ((a,b),(b,c),(c,a)):
                if x!=y:edges.add((min(x,y),max(x,y)))
        self.mesh_points=points;self.mesh_edges=sorted(edges);self.wire_key=None
        from .shaded_view import ShadedMesh
        self.shaded_mesh=ShadedMesh(self.doc.vertices,self.doc.triangles)
    def checkpoint(self):self.undo_stack.append(copy.deepcopy(self.shapes));self.undo_stack=self.undo_stack[-100:];self.redo_stack=[]
    def slope_dialog(self):
        from .angled import angled_box
        if not self.doc:raise ValueError('Open a component first.')
        self.apply()
        dialog=tk.Toplevel(self.root)
        dialog.title('Fit angled box')
        dialog.transient(self.root.winfo_toplevel())
        panel=ttk.Frame(dialog,padding=16)
        panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Select steps on one slope with matching mode and mass. The box covers gaps.').pack(anchor='w')
        rows=tk.Listbox(panel,selectmode='multiple',exportselection=False,width=82,height=12,
            bg=BG,fg=FG,selectbackground='#86582d',selectforeground='#ffffff')
        scroll=ttk.Scrollbar(panel,command=rows.yview)
        rows.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        rows.pack(fill='both',expand=True,pady=10)
        ids=[]
        for i,s in enumerate(self.shapes):
            if s['kind']!='Box' or s.get('locked') or s['mode']=='NoCollision':continue
            coords=', '.join(str(round(x)) for x in s['center'])
            rows.insert('end',f"{i+1}   {s['label']}   {coords} cm   {s['mode']}"+(' + mass' if s['mass'] else ''))
            if i==self.active:rows.selection_set(len(ids));rows.see(len(ids))
            ids.append(i)
        def fit(mesh):
            selected=[ids[j] for j in rows.curselection()]
            try:
                shapes=angled_box(self.shapes,selected,self.doc.vertices if mesh else None)
                self.doc.validate(shapes)
            except ValueError as exc:
                messagebox.showerror('Fit angled box',str(exc),parent=dialog)
                return
            self.checkpoint()
            self.shapes=shapes
            self.active=len(shapes)-1
            dialog.destroy()
            self.refresh_shapes()
            self.focus_selected()
            angles=' / '.join(f'{x:.1f}°' for x in shapes[-1]['rotation'])
            self.status.set('Preview · P/Y/R '+angles+' · Ctrl+Z to revert')
        ttk.Button(panel,text='Fit selected steps',command=lambda:fit(False)).pack(fill='x')
        ttk.Label(panel,text='Fit the entire panel mesh to replace selected boxes. Clear selection to add a box.').pack(pady=8)
        ttk.Button(panel,text='Fit entire mesh',command=lambda:fit(True)).pack(fill='x')
        dialog.grab_set()
        return dialog

    def fill_dialog(self):
        if not self.doc or not self.doc.triangles:raise ValueError('Select an asset with a triangle mesh first.')
        self.apply()
        from .surface import GENERATED,generate_layout
        dialog=tk.Toplevel(self.root)
        dialog.title('Generate from mesh')
        dialog.transient(self.root.winfo_toplevel())
        panel=ttk.Frame(dialog,padding=16)
        panel.pack(fill='both',expand=True)
        body=self.doc.key.endswith('_Body')
        method=ttk.Combobox(panel,state='readonly',values=['Surface · follow exterior panels','Mesh skin · exterior and interior','Volume · fill the interior'])
        method.pack(fill='x')
        method.current(0)
        help_text=ttk.Label(panel,wraplength=440)
        help_text.pack(anchor='w',pady=10)
        def field(title,value):
            row=ttk.Frame(panel)
            row.pack(fill='x',pady=3)
            label=ttk.Label(row,text=title)
            label.pack(side='left')
            var=tk.StringVar(value=value)
            entry=ttk.Entry(row,textvariable=var,width=9)
            entry.pack(side='right')
            return var,label,entry
        budget,budget_label,budget_entry=field('Shape budget','96')
        spacing,spacing_label,spacing_entry=field('Sample spacing (cm)','7.5')
        depth,_,depth_entry=field('Surface thickness (cm)','5' if body else '3')
        wedges=tk.BooleanVar(value=False)
        wedge_check=ttk.Checkbutton(panel,text='Use triangular prisms on tapered faces',variable=wedges)
        wedge_check.pack(anchor='w')
        slopes=tk.BooleanVar(value=True)
        slope_check=ttk.Checkbutton(panel,text='Fit angled boxes in volume mode',variable=slopes)
        slope_check.pack(anchor='w',pady=4)
        def change(event=None):
            shell=method.current()!=2
            skin=method.current()==1
            help_text.configure(text=('Follows all sampled layers, including cabin details. Openings need empty mesh space. Inspect coverage.' if skin else 'Thin boxes follow exterior slopes. Raise the budget for smaller features.'
                if shell else 'Fill the interior. Coarse cells can close openings. Use budget 0 for exact grid merging.'))
            spacing_label.configure(text='Sample spacing (cm)' if shell else 'Cell size (cm)')
            spacing.set(('4' if body else '2') if skin else ('7.5' if body else '3') if shell else '10')
            depth.set('2' if skin else '5' if body else '3')
            wedges.set(skin)
            budget.set(('256' if body else '64') if skin else ('96' if body else '16') if shell else '24')
            depth_entry.configure(state='normal' if shell else 'disabled')
            slope_check.configure(state='disabled' if shell else 'normal')
            wedge_check.configure(state='normal' if shell else 'disabled')
        method.bind('<<ComboboxSelected>>',change)
        change()
        count=sum((s['kind']=='Box' or s.get('triangle',False)) and not s.get('locked') and s.get('generated') in GENERATED for s in self.shapes)
        policy=ttk.Combobox(panel,state='readonly',values=[f'Replace generated shapes ({count})','Replace all unlocked boxes','Add only','Replace all unlocked collision'])
        policy.pack(fill='x',pady=6)
        policy.current(0)
        ttk.Label(panel,text='Lock shapes to keep them. Replacing all collision also disables unlocked hulls.\nCheck the preview before applying. Ctrl+Z restores the old layout.').pack(anchor='w')
        message=tk.StringVar(value='')
        ttk.Label(panel,textvariable=message,wraplength=445).pack(anchor='w',pady=8)
        actions=ttk.Frame(panel)
        actions.pack(fill='x')
        cancel=threading.Event()
        messages=queue.Queue()
        def close():
            cancel.set()
            dialog.destroy()
        def start():
            try:
                opts=dict(method=('surface','skin','volume')[method.current()],policy=('auto','boxes','add','all')[policy.current()],
                          limit=int(budget.get()),cell=float(spacing.get()),thickness=float(depth.get()),slopes=slopes.get(),triangles=wedges.get())
            except ValueError:
                message.set('Enter a whole box count and numeric dimensions.')
                return
            source=self.doc
            snapshot=copy.deepcopy(self.shapes)
            button.configure(state='disabled')
            def worker():
                try:
                    result=generate_layout(source.vertices,source.triangles,snapshot,opts,cancel,
                                           lambda text:messages.put(('progress',text)))
                    messages.put(('done',result))
                except Exception as exc:messages.put(('error',str(exc)))
            def poll():
                if cancel.is_set():return
                try:
                    while True:
                        kind,data=messages.get_nowait()
                        if kind=='progress':
                            message.set(data)
                            continue
                        button.configure(state='normal')
                        if kind=='error':
                            message.set(data)
                            return
                        shapes,stats=data
                        if self.doc is not source or self.shapes!=snapshot:
                            message.set('The component changed. Close this dialog and try again.')
                            return
                        try:self.doc.validate(shapes)
                        except ValueError as exc:
                            message.set(str(exc))
                            return
                        if shapes!=snapshot:
                            self.checkpoint()
                            self.shapes=shapes
                            self.active=stats['first'] if stats['added'] else (0 if shapes else None)
                            self.refresh_shapes()
                        self.status.set(stats['summary'])
                        close()
                        return
                except queue.Empty:dialog.after(60,poll)
            threading.Thread(target=worker,daemon=True).start()
            dialog.after(60,poll)
        button=ttk.Button(actions,text='Generate preview',command=start,style='Build.TButton')
        button.pack(side='left')
        ttk.Button(actions,text='Cancel',command=close).pack(side='right')
        dialog.protocol('WM_DELETE_WINDOW',close)
        dialog.grab_set()
        return dialog
    def nudge_key(self,event):
        widget=event.widget
        if widget is self.assets_tree or widget.winfo_class() in ('Entry','TEntry','Text','Spinbox','TSpinbox','TCombobox','Listbox'):return None
        if self.root.grab_current() is not None or event.state & 0x4:return None
        # Do not reject other platform/lock state bits: they can accompany
        # navigation keys. Shift only changes the movement step.
        key=event.keysym.removeprefix('KP_')
        self.guard(lambda:self.nudge(key,bool(event.state & 0x1)))
        return 'break'
    def enable_movement(self):
        self.canvas.focus_set()
        self.status.set('Arrow keys active · Up/Down: X · Left/Right: Y · PgUp/PgDn: Z · Shift: finer step')
    def move_button(self,key):
        self.guard(lambda:self.nudge(key));self.canvas.focus_set()
    def apply_and_focus(self):
        def action():self.apply();self.canvas.focus_set()
        self.guard(action)
    def nudge(self,key,fine=False):
        if self.doc is None or self.active is None or not self.shapes:return
        if self.shapes[self.active].get('locked'):return
        moves={'Left':(1,-1),'Right':(1,1),'Up':(0,1),'Down':(0,-1),'Prior':(2,1),'Next':(2,-1)}
        if key not in moves:return
        step=float(self.nudge_step.get())
        if not math.isfinite(step) or not 0<step<100000:raise ValueError('Move step must be a positive number below 100000 cm.')
        if fine:step/=10
        # Keep edits already typed in the property panel before moving the piece.
        self.apply()
        axis,direction=moves[key];position=list(self.shapes[self.active]['center']);position[axis]+=direction*step
        if not math.isfinite(position[axis]) or abs(position[axis])>=1e6:raise ValueError('Movement exceeds the supported coordinate range.')
        self.checkpoint();self.shapes[self.active]['center']=position
        self.collision_points[self.active]=shape_points(self.shapes[self.active])
        self.populate();self.schedule_draw()
        self.status.set(f'{self.shapes[self.active]["label"]} moved {direction*step:+g} cm on {"XYZ"[axis]} · unsaved changes · Ctrl+Z to undo')
    def refresh_shapes(self):
        self.collision_points=[shape_points(s) for s in self.shapes]
        self.loading=True;self.shape_list.delete(*self.shape_list.get_children())
        for i,s in enumerate(self.shapes):
            if s.get('_cleared') and not self.show_disabled.get():continue
            self.shape_list.insert('','end',iid=str(i),text=f'{i+1:02}   {s["label"]}'+(' · disabled' if s['mode']=='NoCollision' else '')+(' · locked / hidden' if s.get('locked') else ''))
        if self.active is not None and not self.shape_list.exists(str(min(self.active,len(self.shapes)-1))):self.active=next((int(i) for i in self.shape_list.get_children()),None)
        if self.active is not None and self.shapes:
            self.active=min(self.active,len(self.shapes)-1);self.shape_list.selection_set(str(self.active));self.shape_list.see(str(self.active))
        self.parts_count.set(f"{sum(s['mode']!='NoCollision' for s in self.shapes)} active · {sum(s['mode']=='NoCollision' for s in self.shapes)} disabled")
        self.loading=False;self.populate()
        if self.selection_token()!=self.focused_selection:self.focus_selected()
        self.schedule_draw()
    def pick_shape(self,e=None):
        if self.loading:return
        selected=self.shape_list.selection()
        if selected:
            self.active=int(selected[0]);self.populate()
            if self.selection_token()!=self.focused_selection:self.focus_selected()
            self.schedule_draw()
    def populate(self):
        if self.active is None or not self.shapes:
            self.lock_button.configure(text='Lock and hide',state='disabled')
            self.edit_title.set('No selection · use + Box to start')
            for key,entry in self.entries.items():self.fields[key].set('');entry.configure(state='disabled')
            return
        s=self.shapes[self.active];self.lock_button.configure(text='Unlock and show' if s.get('locked') else 'Lock and hide',state='normal');self.mode_control.configure(state='disabled' if s.get('locked') else 'readonly');self.mass_control.configure(state='disabled' if s.get('locked') else 'normal');self.edit_title.set(s['label']+'  /  '+('Prism' if s.get('triangle') else s['kind']))
        for keys,field in [('cx cy cz','center'),('rx ry rz','rotation'),('sx sy sz','size'),('kx ky kz','scale')]:
            for k,v in zip(keys.split(),s[field]):self.fields[k].set(f'{v:.6g}')
        self.fields['radius'].set(str(s.get('Radius',25)));self.fields['length'].set(str(s.get('Length',50)));self.mode.set(s['mode']);self.mass.set(s['mass'])
        for kind,frame in self.dimension_groups.items():
            if kind in ('Position','Rotation') or (kind=='Size' and (s['kind']=='Box' or s.get('triangle'))) or (kind=='Scale' and s['kind']=='Convex' and not s.get('triangle')) or (kind=='Round' and s['kind'] in ('Sphere','Capsule')):frame.pack(fill='x',pady=(0,7))
            else:frame.pack_forget()
        enabled=set('cx cy cz'.split())
        if s['kind']!='Sphere':enabled.update('rx ry rz'.split())
        if s['kind']=='Box':enabled.update('sx sy sz'.split())
        if s.get('triangle'):
            enabled.update('sx sy sz'.split())
            for k,v in zip(('sx','sy','sz'),self.prism_dimensions(s)):self.fields[k].set(f'{v:.6g}')
        elif s['kind']=='Convex':enabled.update('kx ky kz'.split())
        if s['kind'] in ('Sphere','Capsule'):enabled.add('radius')
        if s['kind']=='Capsule':enabled.add('length')
        if s.get('locked'):enabled=set()
        for key,entry in self.entries.items():entry.configure(state='normal' if key in enabled else 'disabled')
    @staticmethod
    def prism_dimensions(s):
        return [(max(c)-min(c))*scale for c,scale in zip(zip(*s['vertices']),s['scale'])]

    def apply(self):
        if self.active is None or self.shapes[self.active].get('locked'):return
        s=copy.deepcopy(self.shapes[self.active])
        for keys,field in [('cx cy cz','center'),('rx ry rz','rotation'),('sx sy sz','size'),('kx ky kz','scale')]:
            for i,k in enumerate(keys.split()):
                if field=='size' and s.get('triangle'):
                    old=self.prism_dimensions(s)[i]
                    if self.fields[k].get()!=f'{old:.6g}':s['scale'][i]*=float(self.fields[k].get())/old
                    continue
                if str(self.entries[k].cget('state'))!='disabled' and self.fields[k].get()!=f'{s[field][i]:.6g}':s[field][i]=float(self.fields[k].get())
        for k,field,default in [('radius','Radius',25),('length','Length',50)]:
            if str(self.entries[k].cget('state'))!='disabled' and self.fields[k].get()!=str(s.get(field,default)):s[field]=float(self.fields[k].get())
        s['mode']=self.mode.get();s['mass']=self.mass.get()
        changed=copy.deepcopy(self.shapes);changed[self.active]=s;self.doc.validate(changed)
        if changed!=self.shapes:self.checkpoint();self.shapes=changed;self.refresh_shapes();self.status.set('Shape updated · unsaved changes')
    def add(self,kind,position=None):
        if not self.doc:return
        self.checkpoint();self.shapes.append({'kind':kind,'label':next_label(self.shapes,kind),'raw':'','center':list(self.origin if position is None else position),'rotation':[0,0,0],'size':[50,50,50],'scale':[1,1,1],'mode':'QueryAndPhysics','mass':True,'Radius':25,'Length':50,'vertices':[]});self.active=len(self.shapes)-1
        if position is not None:self.focused_selection=self.selection_token()
        self.refresh_shapes()
    def duplicate(self):
        if self.active is None:return
        s=self.shapes[self.active]
        if s['kind']=='Convex' and not s.get('triangle'):messagebox.showinfo('Cooked hull','Cooked convex hulls cannot be duplicated without recooking. Add a primitive shape instead.');return
        self.checkpoint();s=copy.deepcopy(s);s['label']=next_label(self.shapes,'Triangle' if s.get('triangle') else s['kind']);s.pop('locked',None);s.pop('generated',None);s['center'][1]+=10;self.shapes.append(s);self.active=len(self.shapes)-1;self.refresh_shapes()
    def remove(self):
        if self.active is None or self.shapes[self.active].get('locked'):return
        self.checkpoint()
        if self.shapes[self.active]['kind']=='Convex' and not self.shapes[self.active].get('triangle'):self.shapes[self.active]['mode']='NoCollision'
        else:self.shapes.pop(self.active)
        if not self.shapes:self.active=None
        self.refresh_shapes()
    def toggle_lock(self):
        if self.active is None:return
        self.cancel_resize();self.apply();self.checkpoint()
        shape=self.shapes[self.active];shape['locked']=not shape.get('locked',False)
        self.focused_selection=self.selection_token();self.refresh_shapes()
        self.status.set(('Locked and hidden; collision stays enabled. Select its list row to unlock.' if shape['locked'] else 'Unlocked and visible')+' · Ctrl+Z to undo')
    def delete_all(self):
        if not self.doc:return
        remaining=[]
        for shape in self.shapes:
            if shape.get('locked'):remaining.append(copy.deepcopy(shape));continue
            if shape['kind']=='Convex' and not shape.get('_cooked') and not shape.get('triangle'):
                shape=copy.deepcopy(shape);shape['mode']='NoCollision';shape['_cleared']=True;remaining.append(shape)
        if remaining==self.shapes:return
        self.doc.validate(remaining);self.checkpoint();self.shapes=remaining;self.active=None
        self.show_disabled.set(False);self.refresh_shapes();self.fit()
        self.status.set(('Unlocked collisions cleared · locked parts preserved' if any(s.get('locked') for s in remaining) else 'All collisions cleared · use + Box to start from scratch')+' · Ctrl+Z to undo')

    def merge_collisions(self,simplify=False):
        if not self.doc:return
        self.apply();source=self.doc;snapshot=copy.deepcopy(self.shapes)
        dialog=tk.Toplevel(self.root);dialog.title('Simplify collision' if simplify else 'Merge for physics performance');dialog.transient(self.root.winfo_toplevel());dialog.resizable(False,False)
        panel=ttk.Frame(dialog,padding=18);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Coarse collision with fewer pieces' if simplify else 'Combine overlapping boxes into convex pieces',font=('Segoe UI',12,'bold')).pack(anchor='w')
        ttk.Label(panel,text=('Replace active collision, including hulls, with a few broad boxes.\nLower targets remove detail and can fill cabin or cargo openings.\nUses the current collision as its outline; does not copy Bear geometry.\n\nUndo restores the original collision. Mass/handling may change.\nActual performance gains require an in-game test.' if simplify else 'Merges boxes with different rotations, then cooks real PhysX hulls.\nKeeps separate pieces where a single hull would close large openings.\nSmall changes to the surface are allowed within the settings below.\n\nFewer shapes can help physics performance, but FPS gains are not guaranteed.\nReview the preview before exporting; Ctrl+Z restores everything.'),justify='left').pack(anchor='w',pady=10)
        row=ttk.Frame(panel);row.pack(fill='x')
        ttk.Label(row,text='Target active pieces' if simplify else 'Surface tolerance (cm)').pack(side='left');tolerance=tk.StringVar(value='12' if simplify else '2');tentry=ttk.Entry(row,textvariable=tolerance,width=6);tentry.pack(side='left',padx=8)
        volume_label=ttk.Label(row,text='Extra volume per merge (%)');volume_label.pack(side='left');volume=tk.StringVar(value='5');ventry=ttk.Entry(row,textvariable=volume,width=6);ventry.pack(side='left',padx=8)
        ttk.Label(panel,text=('12 is a coarse starting point; try 8 for stronger simplification.\nDifferent collision modes and mass flags remain separate; the target\nmay be exceeded to retain those settings. Disabled hulls stay stored\nbut do not count as active pieces.' if simplify else 'Use 0 / 0 for strict convex unions. Higher values allow more simplification.\nSurface tolerance uses sampling; tiny features may be lost. Existing native\nconvex hulls, different collision modes and mass flags are preserved.'),justify='left').pack(anchor='w',pady=8)
        if simplify:volume_label.pack_forget();ventry.pack_forget()
        status=tk.StringVar(value='Ready');ttk.Label(panel,textvariable=status,wraplength=510).pack(anchor='w',pady=8)
        bar=ttk.Progressbar(panel,mode='indeterminate');bar.pack(fill='x');actions=ttk.Frame(panel);actions.pack(fill='x',pady=(12,0))
        messages=queue.Queue();cancel=threading.Event()
        def close():cancel.set();dialog.destroy()
        def start():
            try:
                tol=float(tolerance.get());extra=float(volume.get())
                if simplify and (not math.isfinite(tol) or int(tol)!=tol or not 1<=tol<=256):raise ValueError('Use a whole-number target from 1 to 256.')
                if not simplify and (not math.isfinite(tol) or not 0<=tol<=20 or not math.isfinite(extra) or not 0<=extra<=25):raise ValueError('Use tolerance 0–20 cm and extra volume 0–25%.')
            except ValueError as error:status.set(str(error));return
            button.configure(state='disabled');tentry.configure(state='disabled');ventry.configure(state='disabled');exact.configure(state='disabled');bar.start(12)
            def worker():
                try:
                    if simplify:
                        from .collision_simplify import simplify as reduce_collision
                        combined,stats=protect_locked(reduce_collision,snapshot,int(tol),cancel,lambda s:messages.put(('progress',s)))
                    else:
                        from .convex_merge import performance_merge
                        combined,stats=protect_locked(performance_merge,snapshot,tol,extra,cancel,lambda s:messages.put(('progress',s)))
                    messages.put(('done',(combined,stats)))
                except Exception as error:messages.put(('error',str(error)))
            def poll():
                if cancel.is_set():return
                try:
                    while True:
                        kind,data=messages.get_nowait()
                        if kind=='progress':status.set(data);continue
                        bar.stop()
                        if kind=='error':status.set(data);button.configure(state='normal');tentry.configure(state='normal');ventry.configure(state='normal');exact.configure(state='normal');return
                        combined,stats=data
                        if self.doc is not source or self.shapes!=snapshot:status.set('Document changed. Close and try again.');return
                        try:self.doc.validate(combined)
                        except ValueError as error:status.set(str(error));return
                        if combined==snapshot:status.set('Already at the target or minimum for separate collision settings.' if simplify else 'No convex reductions fit these limits. You can increase tolerance or extra volume.');button.configure(state='normal');tentry.configure(state='normal');ventry.configure(state='normal');exact.configure(state='normal');return
                        self.checkpoint();self.shapes=combined;self.active=next((i for i,s in enumerate(combined) if s.get('simplified' if simplify else '_cooked')),0);self.refresh_shapes();self.focus_selected();self.status.set(f'Simplified: {stats["before"]} → {stats["after"]} active pieces · Ctrl+Z to undo' if simplify else f'Physics merge: {stats["before"]} → {stats["after"]} active shapes · {stats["hulls"]} cooked convex pieces · Ctrl+Z to undo');close();return
                except queue.Empty:dialog.after(60,poll)
            threading.Thread(target=worker,daemon=True).start();dialog.after(60,poll)
        button=ttk.Button(actions,text='Simplify' if simplify else 'Merge for performance',command=start);button.pack(side='left')
        def exact_merge():close();self.guard(self.merge_collisions_exact)
        exact=ttk.Button(actions,text='Exact boxes only',command=exact_merge);exact.pack(side='left',padx=8)
        if simplify:exact.pack_forget()
        ttk.Button(actions,text='Cancel',command=close).pack(side='right');dialog.protocol('WM_DELETE_WINDOW',close);dialog.grab_set()
    def merge_collisions_exact(self):
        if not self.doc:return
        self.apply();combined,count=protect_locked(merge_all_collisions,self.shapes);self.doc.validate(combined)
        after=sum(s['mode']!='NoCollision' for s in combined)
        if combined==self.shapes:
            messagebox.showinfo('Shape-preserving merge','These shapes cannot be reduced further without changing their occupied volume. Cabin gaps, openings, rotated parts and existing hulls have been preserved.',parent=self.root);return
        if not messagebox.askyesno('Merge collision interiors',f'Condense {count} enabled shapes into {after} compound shapes?\n\nOnly the volume already inside the original shapes is kept. Cabin space, wheel openings and other gaps remain empty.\n\nCompatible boxes are combined; different orientations/modes and convex hulls are retained where needed. This is a compound collision, not one solid bounding box.\n\nCtrl+Z restores the original shapes.',parent=self.root):return
        self.checkpoint();self.shapes=combined;self.active=next((i for i,s in enumerate(combined) if s['mode']!='NoCollision'),None);self.refresh_shapes();self.focus_selected()
        self.status.set(f'Shape-preserving merge: {count} → {after} enabled shapes · openings preserved · Ctrl+Z to undo')
    def undo(self):
        if self.move_drag is not None or self.resize_drag is not None:self.cancel_resize();return
        if self.undo_stack:self.redo_stack.append(copy.deepcopy(self.shapes));self.shapes=self.undo_stack.pop();self.active=0 if self.shapes else None;self.refresh_shapes()
    def redo(self):
        if self.redo_stack:self.undo_stack.append(copy.deepcopy(self.shapes));self.shapes=self.redo_stack.pop();self.active=0 if self.shapes else None;self.refresh_shapes()
    def save(self):
        if not self.doc:return
        self.apply();path=filedialog.asksaveasfilename(initialdir=str(HOME),defaultextension='.collision.json',filetypes=[('Collision project','*.json')],initialfile=self.doc.key.rsplit('/',1)[-1]+'.collision.json')
        if path:
            data={'format':'uts-collision-1','source':str(self.doc.archive.path),'asset':self.doc.key,'fingerprint':self.doc.fingerprint,'shapes':self.shapes};Path(path).write_text(json.dumps(data,indent=2),encoding='utf-8');self.saved=copy.deepcopy(self.shapes);self.status.set('Saved project: '+path)
    def load_project(self):
        if not self.can_leave():return
        path=filedialog.askopenfilename(initialdir=str(HOME),filetypes=[('Collision project','*.json')])
        if not path:return
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        if data.get('format')!='uts-collision-1':raise ValueError('Not a Collision Workshop project')
        arc=Archive(data['source']);doc=Document(arc,data['asset'])
        if doc.fingerprint!=data['fingerprint']:raise ValueError('The source asset has changed since this project was saved. Reimport it to avoid applying stale edits.')
        if doc.key in arc.vehicle_mesh_links():raise ValueError('This older project edits a visual-only body with collision disabled in its vehicle Blueprint. Reimport the vehicle to edit its actual chassis collision. These shapes cannot be safely transferred automatically.')
        doc.validate(data['shapes']);self.arcs[str(arc.path)]=arc;self.open_asset(str(arc.path),doc.key);self.shapes=data['shapes'];self.saved=copy.deepcopy(self.shapes);self.active=0 if self.shapes else None;self.refresh_shapes()
    def export(self):
        if not self.doc:return
        self.apply();folder=HOME/'exports';folder.mkdir(exist_ok=True)
        path=filedialog.asksaveasfilename(initialdir=str(folder),defaultextension='.pak',filetypes=[('Unreal mod PAK','*.pak')],initialfile='UnderTheSand_Collision_'+self.doc.key.rsplit('/',1)[-1]+'_99_P.pak')
        if path:
            self.doc.export(path,self.shapes);self.status.set('Exported: '+path);messagebox.showinfo('Patch exported','Exported a separate collision patch.\n\n'+path+'\n\nClose the game before copying this PAK into Content/Paks. Keep the source vehicle mod installed. Remove the patch to restore its original collision.\n\nGame behavior still needs a play test.')
    def view(self,yaw,pitch):
        if self.drawing:self.cancel_resize()
        self.yaw=yaw;self.pitch=pitch;self.schedule_draw()
    def selection_token(self):return (id(self.doc),self.active) if self.doc is not None and self.active is not None else None
    def focus_selected(self):
        self.focused_selection=self.selection_token()
        if self.active is None or not 0<=self.active<len(self.shapes):return
        # Convex vertices may be far from the transform origin. Orbit their
        # actual transformed bounds, not merely the element's translation.
        points=self.collision_points[self.active]
        self.origin=[(min(p[i] for p in points)+max(p[i] for p in points))/2 for i in range(3)] if points else list(self.shapes[self.active]['center'])
        self.pan=[0,0];self.schedule_draw()
    def fit(self):
        if self.doc:
            points=self.doc.vertices or [p for s in self.shapes for p in shape_points(s)]
            if points:
                lo=[min(v[i] for v in points) for i in range(3)];hi=[max(v[i] for v in points) for i in range(3)];self.origin=[(a+b)/2 for a,b in zip(lo,hi)];self.zoom=min(max(self.canvas.winfo_width(),450),max(self.canvas.winfo_height(),400))*.75/max(max(b-a for a,b in zip(lo,hi)),1)
        self.pan=[0,0];self.schedule_draw()
    def part_at(self,x,y):
        # Include the inside of unfilled collision outlines, not just their edges.
        for index,polygon in reversed(self.shape_hit_polygons):
            inside=False;j=len(polygon)-1
            for i,(px,py) in enumerate(polygon):
                qx,qy=polygon[j]
                if (py>y)!=(qy>y) and x<(qx-px)*(y-py)/(qy-py)+px:inside=not inside
                j=i
            if inside:return index
        for item in reversed(self.canvas.find_overlapping(x-3,y-3,x+3,y+3)):
            tag=next((t for t in self.canvas.gettags(item) if t.startswith('shape:')),None)
            if tag:return int(tag.split(':')[1])
        return None
    def triangle_dialog(self):
        if not self.doc or not self.doc.vertices:raise ValueError('Open a mesh first.')
        self.cancel_resize()
        self.apply()
        dialog=tk.Toplevel(self.root)
        dialog.title('Draw triangular collision')
        dialog.transient(self.root.winfo_toplevel())
        panel=ttk.Frame(dialog,padding=16)
        panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Click three corners in Side view. Esc cancels.').pack(anchor='w')
        placement=ttk.Combobox(panel,state='readonly',values=['Near side (−Y)','Center','Far side (+Y)','Full component width'])
        placement.pack(fill='x',pady=8)
        placement.current(0)
        ttk.Label(panel,text='Width across Y (cm)').pack(anchor='w')
        field=ttk.Entry(panel)
        field.insert(0,'5')
        field.pack(fill='x',pady=6)
        placement.bind('<<ComboboxSelected>>',lambda _:field.configure(state='disabled' if placement.current()==3 else 'normal'))
        def start():
            lo,hi=min(p[1] for p in self.doc.vertices),max(p[1] for p in self.doc.vertices)
            i=placement.current()
            try:
                width=max(.5,hi-lo) if i==3 else float(field.get())
                if not .5<=width<=10000:raise ValueError()
            except ValueError:
                messagebox.showerror('Triangle','Choose a width between 0.5 and 10000 cm.',parent=dialog)
                return
            self.triangle_depth=lo+width/2 if i==0 else hi-width/2 if i==2 else (lo+hi)/2
            self.triangle_width=width
            dialog.destroy()
            self.view(-math.pi/2,0)
            self.triangle_points=[]
            self.drawing=True
            self.canvas.focus_set()
            self.canvas.configure(cursor='crosshair')
            self.status.set('Click three corners in Side view · Esc cancels')
        ttk.Button(panel,text='Start drawing',command=start).pack(fill='x')
        dialog.grab_set()
        return dialog

    def triangle_guide(self,event=None):
        if self.triangle_points is None:return
        c=self.canvas
        c.delete('slope-line')
        points=[self.project((x,0,z)) for x,z in self.triangle_points]
        if event:points.append((event.x,event.y))
        if len(points)>1:c.create_line(points+[points[0]],width=2,fill='#ff675a',tags='slope-line')
        for x,y in points:c.create_oval(x-4,y-4,x+4,y+4,fill='#ffbc71',tags='slope-line')

    def triangle_click(self,event):
        from .prism import triangle
        x,_,z=self.cursor_position(event.x,event.y)
        self.triangle_points.append([x,z])
        if len(self.triangle_points)<3:
            self.triangle_guide()
            self.status.set(f'{len(self.triangle_points)} / 3 corners · Esc cancels')
            return
        points=self.triangle_points
        self.cancel_resize()
        try:
            shape=triangle(points,self.triangle_width,self.triangle_depth)
            self.doc.validate(self.shapes+[shape])
        except ValueError as exc:
            self.status.set(str(exc))
            return
        shape['label']=next_label(self.shapes,'Triangle')
        self.checkpoint()
        self.shapes.append(shape)
        self.active=len(self.shapes)-1
        self.refresh_shapes()
        self.status.set('Triangle added · position Y sets depth, size Y adjusts width · Ctrl+Z to undo')

    def add_strip(self):
        if not self.doc:return
        self.cancel_resize()
        self.apply()
        self.add('Box')
        self.shapes[-1].update(size=[80,30,5],mass=False)
        self.refresh_shapes()
        self.status.set('Drag either end to angle the box · Shift snaps to 5° · Ctrl resizes')

    def begin_drag(self,e):
        if self.triangle_points is not None:return self.triangle_click(e)
        self.canvas.focus_set()
        hits=[]
        for axis in self.resize_handles:
            for item in self.canvas.find_withtag('resize:'+str(axis)):
                x1,y1,x2,y2=self.canvas.coords(item);distance=math.hypot(e.x-(x1+x2)/2,e.y-(y1+y2)/2)
                if axis>=6 and x1<=e.x<=x2 and y1<=e.y<=y2:hits.append((0,axis))
                elif distance<=9:hits.append((distance,axis))
        if hits and self.active is not None:
            axis=min(hits)[1];self.apply()
            self.resize_drag={'axis':axis,'ctrl':bool(e.state & 4),'start':(e.x,e.y),'vector':self.resize_handles[axis],'before':copy.deepcopy(self.shapes),'index':self.active}
            self.drag=None;self.canvas.configure(cursor='sizing');return
        index=self.part_at(e.x,e.y)
        if index is not None:
            self.apply();self.active=index;self.focused_selection=self.selection_token();self.refresh_shapes()
            self.move_drag={'index':index,'start':(e.x,e.y),'world':self.cursor_position(e.x,e.y),'before':copy.deepcopy(self.shapes),'axis':None,'moved':False}
            self.drag=None;self.canvas.configure(cursor='fleur');return
        self.drag=(e.x,e.y);self.drag_start=(e.x,e.y)
    def move_motion(self,e):
        state=self.move_drag;dx=e.x-state['start'][0];dy=e.y-state['start'][1]
        if not state['moved'] and math.hypot(dx,dy)<4:return
        state['moved']=True
        if e.state & 1:
            origin=self.project((0,0,0));vectors=[]
            for k in range(3):
                point=self.project(tuple(int(j==k) for j in range(3)))
                vectors.append((point[0]-origin[0],point[1]-origin[1]))
            if state['axis'] is None:
                available=[k for k,(vx,vy) in enumerate(vectors) if math.hypot(vx,vy)>self.zoom*.15]
                state['axis']=max(available,key=lambda k:abs(dx*vectors[k][0]+dy*vectors[k][1])/math.hypot(*vectors[k]))
            axis=state['axis'];vx,vy=vectors[axis];delta=[0.,0.,0.];delta[axis]=(dx*vx+dy*vy)/(vx*vx+vy*vy)
            message='Axis locked: '+'XYZ'[axis]
        else:
            state['axis']=None;delta=[a-b for a,b in zip(self.cursor_position(e.x,e.y),state['world'])];message='Moving in view plane'
        shape=copy.deepcopy(state['before'][state['index']]);shape['center']=[a+b for a,b in zip(shape['center'],delta)]
        if not all(math.isfinite(v) and abs(v)<1e6 for v in shape['center']):return
        self.shapes[state['index']]=shape;self.collision_points[state['index']]=shape_points(shape)
        self.populate();self.schedule_draw();self.status.set(message+' · Shift: straight axis · Esc: cancel')
    def cancel_resize(self):
        if self.drawing:
            self.triangle_points=None
            self.canvas.delete('slope-line')
            self.canvas.configure(cursor='')
            self.drawing=False
            self.status.set('Ready')
        if self.move_drag is not None:
            self.shapes=self.move_drag['before'];self.move_drag=None;self.canvas.configure(cursor='');self.refresh_shapes()
            self.status.set('Move cancelled')
        if self.resize_drag is not None:
            self.shapes=self.resize_drag['before'];self.resize_drag=None;self.canvas.configure(cursor='');self.refresh_shapes()
            self.status.set('Resize cancelled')
    def resize_motion(self,e):
        from .resize_handles import resized
        state=self.resize_drag;vx,vy=state['vector'];dx=e.x-state['start'][0];dy=e.y-state['start'][1]
        delta=(dx*vx+dy*vy)/(vx*vx+vy*vy)
        source=state['before'][state['index']]
        axis=state['axis']
        if source['kind']=='Box' and (axis>=6 or not state['ctrl']):
            from .resize_handles import adjust_box
            changed=adjust_box(source,axis,dx,dy,self.yaw,self.pitch,self.zoom,bool(e.state & 1))
        else:
            changed=resized(source,axis//2 if source['kind']=='Box' else axis,delta,bool(e.state & 1))
        proposed=list(self.shapes);proposed[state['index']]=changed
        try:self.doc.validate(proposed)
        except ValueError:return
        self.shapes=proposed;self.collision_points[state['index']]=shape_points(changed);self.populate();self.schedule_draw()
        self.status.set('Pitch / yaw / roll    '+'  /  '.join(f'{a:.1f}°' for a in changed['rotation'])+'   · Shift snaps to 5°' if source['kind']=='Box' else 'Resizing '+changed['label']+' · Shift: uniform · Esc: cancel · release to finish')
    def navigation_changed(self):
        self.navigation_until=time.perf_counter()+.16
        if self.detail_job is not None:self.root.after_cancel(self.detail_job)
        self.detail_job=self.root.after(180,self.finish_navigation)
    def finish_navigation(self):
        self.detail_job=None;self.navigation_until=0;self.schedule_draw()
    def orbit(self,e):
        if self.move_drag is not None:self.move_motion(e);return
        if self.resize_drag is not None:self.resize_motion(e);return
        if self.drag:dx=e.x-self.drag[0];dy=e.y-self.drag[1];self.yaw+=dx*.008;self.pitch=max(-math.pi/2,min(math.pi/2,self.pitch+dy*.008));self.drag=(e.x,e.y);self.navigation_changed();self.schedule_draw()
    def begin_pan(self,e):
        self.canvas.focus_set();self.drag=(e.x,e.y);self.drag_start=(e.x,e.y);self.right_moved=False
    def pan_drag(self,e):
        if self.drag and max(abs(e.x-self.drag_start[0]),abs(e.y-self.drag_start[1]))>=5:self.right_moved=True
        if self.drag and self.right_moved:self.pan[0]+=e.x-self.drag[0];self.pan[1]+=e.y-self.drag[1];self.drag=(e.x,e.y);self.navigation_changed();self.schedule_draw()
    def end_drag(self,e):
        if self.move_drag is not None:
            state=self.move_drag;before=state['before'];self.move_drag=None;self.canvas.configure(cursor='')
            if self.shapes!=before:
                self.undo_stack.append(before);self.undo_stack=self.undo_stack[-100:];self.redo_stack=[]
                self.status.set('Part moved · Ctrl+Z to undo')
            elif not state['moved']:self.focus_selected();self.schedule_draw()
            return
        if self.resize_drag is not None:
            before=self.resize_drag['before'];self.resize_drag=None;self.canvas.configure(cursor='')
            if self.shapes!=before:self.undo_stack.append(before);self.undo_stack=self.undo_stack[-100:];self.redo_stack=[]
            self.status.set('Resize finished · Ctrl+Z to undo');return
        if self.drag and abs(e.x-self.drag_start[0])+abs(e.y-self.drag_start[1])<5:
            items=self.canvas.find_overlapping(e.x-3,e.y-3,e.x+3,e.y+3)
            for item in reversed(items):
                tags=self.canvas.gettags(item);hit=next((t for t in tags if t.startswith('shape:')),None)
                if hit:self.active=int(hit.split(':')[1]);self.shape_list.selection_set(str(self.active));self.shape_list.see(str(self.active));self.populate();self.focus_selected();break
        self.drag=None
    def cursor_position(self,x,y):
        # Invert the orthographic projection on the plane through orbit focus.
        u=(x-self.canvas.winfo_width()/2-self.pan[0])/self.zoom
        v=(y-self.canvas.winfo_height()/2-self.pan[1])/self.zoom
        cy,sy=math.cos(self.yaw),math.sin(self.yaw);cp,sp=math.cos(self.pitch),math.sin(self.pitch)
        return [self.origin[0]-sy*u+sp*cy*v,self.origin[1]+cy*u+sp*sy*v,self.origin[2]-cp*v]
    def copy_part(self):
        if self.active is None:return
        self.apply();self.shape_clipboard=copy.deepcopy(self.shapes[self.active])
        self.status.set('Copied '+self.shape_clipboard['label']+' · right-click a location to paste')
    def paste_part(self,position):
        if not self.doc or self.shape_clipboard is None:return
        shape=copy.deepcopy(self.shape_clipboard);shape['raw']='';shape.pop('_cleared',None);shape.pop('generated',None)
        if shape['kind']=='Convex' and not shape.get('_cooked') and not shape.get('triangle'):
            from .physx_bridge import request
            shape['_cooked']=request({'vertices':[shape['vertices']]})['hulls'][0]
        points=shape_points(shape)
        midpoint=[(min(p[i] for p in points)+max(p[i] for p in points))/2 for i in range(3)]
        shape['center']=[c+t-m for c,t,m in zip(shape['center'],position,midpoint)]
        shape['label']=next_label(self.shapes,'Triangle' if shape.get('triangle') else shape['kind']);shape.pop('locked',None)
        self.doc.validate(self.shapes+[shape]);self.checkpoint();self.shapes.append(shape);self.active=len(self.shapes)-1
        self.focused_selection=self.selection_token();self.refresh_shapes()
        self.status.set('Pasted at pointer · depth follows orbit focus · Ctrl+Z to undo')
    def open_context_menu(self,e):
        if not self.doc:return
        self.apply();position=self.cursor_position(e.x,e.y)
        for item in reversed(self.canvas.find_overlapping(e.x-3,e.y-3,e.x+3,e.y+3)):
            hit=next((t for t in self.canvas.gettags(item) if t.startswith('shape:')),None)
            if hit:
                self.active=int(hit.split(':')[1]);self.focused_selection=self.selection_token();self.refresh_shapes();break
        if self.context_menu is not None:self.context_menu.destroy()
        menu=tk.Menu(self.root,tearoff=False);self.context_menu=menu
        for kind in ('Box','Sphere','Capsule'):
            menu.add_command(label='Add '+kind,command=lambda k=kind:self.guard(lambda:self.add(k,position)))
        menu.add_separator()
        menu.add_command(label='Copy selected part',state='normal' if self.active is not None else 'disabled',command=lambda:self.guard(self.copy_part))
        menu.add_command(label='Paste here',state='normal' if self.shape_clipboard is not None else 'disabled',command=lambda:self.guard(lambda:self.paste_part(position)))
        menu.add_command(label='Unlock and show' if self.active is not None and self.shapes[self.active].get('locked') else 'Lock and hide',state='normal' if self.active is not None else 'disabled',command=lambda:self.guard(self.toggle_lock))
        menu.add_separator();menu.add_command(label='Placement depth: orbit focus',state='disabled')
        try:menu.tk_popup(e.x_root,e.y_root)
        finally:menu.grab_release()
    def end_pan(self,e):
        clicked=self.drag is not None and not self.right_moved and max(abs(e.x-self.drag_start[0]),abs(e.y-self.drag_start[1]))<5
        self.drag=None
        if clicked:self.guard(lambda:self.open_context_menu(e))
    def wheel(self,e):
        if self.move_drag is not None or self.resize_drag is not None:return
        self.navigation_changed();self.zoom=max(.02,min(50,self.zoom*(1.15 if e.delta>0 else 1/1.15)));self.schedule_draw()
    def schedule_draw(self):
        if self.draw_job is None:self.draw_job=self.root.after(1,self.draw)
    def project(self,p):
        x,y,z=[a-b for a,b in zip(p,self.origin)];cy,sy=math.cos(self.yaw),math.sin(self.yaw);cp,sp=math.cos(self.pitch),math.sin(self.pitch);depth=cy*x+sy*y
        return (self.canvas.winfo_width()/2+(-sy*x+cy*y)*self.zoom+self.pan[0],self.canvas.winfo_height()/2+(sp*depth-cp*z)*self.zoom+self.pan[1])
    def draw(self):
        if self.draw_job is not None:self.root.after_cancel(self.draw_job);self.draw_job=None
        c=self.canvas;c.delete('all')
        if not self.doc:c.create_text(250,200,text='Import a vehicle PAK to begin',fill=FG,font=('Segoe UI',15));return
        width=max(1,c.winfo_width());height=max(1,c.winfo_height())
        # Compute camera terms once, without a Python->Tcl geometry query per vertex.
        cy,sy=math.cos(self.yaw),math.sin(self.yaw);cp,sp=math.cos(self.pitch),math.sin(self.pitch)
        zoom=self.zoom;ox,oy,oz=self.origin
        ax,bx=-sy*zoom,cy*zoom;ay,by,zy=sp*cy*zoom,sp*sy*zoom,-cp*zoom
        dx=width/2+self.pan[0]-ax*ox-bx*oy;dy=height/2+self.pan[1]-ay*ox-by*oy-zy*oz
        def project(p):
            x,y,z=p;return (ax*x+bx*y+dx,ay*x+by*y+zy*z+dy)
        # Retain the raster between shape edits/selections; camera changes alone
        # invalidate it. Thousands of mesh edges become one canvas image item.
        fast=self.fast_navigation.get() and time.perf_counter()<self.navigation_until
        key=(fast,width,height,self.yaw,self.pitch,zoom,tuple(self.origin),tuple(self.pan),self.show_mesh.get(),self.shaded.get())
        if self.wire_key!=key:
            bitmap=Image.new('RGB',(width,height),'#111d27');raster=ImageDraw.Draw(bitmap)
            ground=self.origin[2]-100
            for v in range(-1000,1001,100):
                for p1,p2 in [((v,-1000,ground),(v,1000,ground)),((-1000,v,ground),(1000,v,ground))]:raster.line((project(p1),project(p2)),fill='#1e303d')
            if self.shaded.get():self.shaded_mesh.draw(ImageDraw.Draw(bitmap,'RGBA'),(ax,bx,ay,by,zy,dx,dy,width,height),self.yaw,self.pitch,fast)
            if self.show_mesh.get():
                preview=self.shaded_mesh.lod if fast else None
                projected=[project(p) for p in (preview.vertices if preview is not None else self.mesh_points)]
                for a,b in (preview.edges if preview is not None else self.mesh_edges):raster.line((projected[a],projected[b]),fill='#344553' if self.shaded.get() else '#4a6575')
            if self.wire_image is not None and (self.wire_image.width(),self.wire_image.height())==(width,height):self.wire_image.paste(bitmap)
            else:self.wire_image=ImageTk.PhotoImage(bitmap,master=self.root)
            self.wire_key=key
        c.create_image(0,0,image=self.wire_image,anchor='nw')
        if self.shaded.get():
            from .shaded_view import COLORS, LABELS
            for i,(label,color) in enumerate(zip(LABELS,COLORS)):
                x=16+i*64;c.create_rectangle(x,height-25,x+10,height-15,fill='#%02x%02x%02x'%color,outline='');c.create_text(x+15,height-20,text=label,anchor='w',fill=FG)
        direction=(cp*cy,cp*sy,sp);side_label=('+' if direction[max(range(3),key=lambda k:abs(direction[k]))]>=0 else '-')+'XYZ'[max(range(3),key=lambda k:abs(direction[k]))]
        self.side_view.set(side_label)
        c.create_text(width-15,18,text=('Navigating · ' if fast else '')+'Viewing from '+side_label,anchor='ne',fill=FG)
        self.shape_hit_polygons=[]
        if self.show_linked.get() and self.show_all.get():
            for linked in getattr(self.doc,'linked',[]):
                outline=hull2([project(p) for p in shape_points(linked)])
                if len(outline)>=3:c.create_polygon(outline,fill='',outline='#7abfff',width=1)
        order=[i for i in range(len(self.shapes)) if i!=self.active]+([self.active] if self.active is not None else [])
        for i in order:
            if i>=len(self.shapes) or (not self.show_all.get() and i!=self.active):continue
            s=self.shapes[i]
            if s.get('locked') and i!=self.active:continue
            if s['mode']=='NoCollision' and not self.show_disabled.get() and i!=self.active:continue
            points=self.collision_points[i]
            if not points:continue
            pts=[project(p) for p in points];outline=hull2(pts);color='#ffcf6e' if i==self.active else ('#665e69' if s['mode']=='NoCollision' else ACCENT)
            locked=bool(s.get('locked'))
            tags=(('locked-preview:' if locked else 'shape:')+str(i),)
            if len(outline)>=3 and not locked:self.shape_hit_polygons.append((i,outline))
            if len(outline)>=3:c.create_polygon(*[v for p in outline for v in p],fill=color if i==self.active and not locked else '',stipple='gray12' if i==self.active and not locked else '',outline=color,width=2 if i==self.active else 1,tags=tags)
            if s['kind']=='Box' and (not fast or i==self.active):
                # One continuous path covers every box edge (three retraced),
                # avoiding twelve Tcl objects per box per frame.
                path=(0,1,3,2,0,4,5,1,5,7,3,7,6,2,6,4)
                c.create_line(*[v for j in path for v in pts[j]],fill=color,width=2 if i==self.active else 1,tags=tags)
            if i==self.active:
                if not locked:
                    x,y=project(s['center']);c.create_oval(x-4,y-4,x+4,y+4,fill=color,outline='')
                c.create_text(min(p[0] for p in pts),min(p[1] for p in pts)-15,text=s['label']+(' · locked' if locked else ''),anchor='w',fill=color,font=('Segoe UI',11,'bold'))
        for axis,color in [((100,0,0),'#ff7373'),((0,100,0),'#7be5a0'),((0,0,100),'#6baaff')]:
            start=project((0,0,0));end=project(axis);c.create_line(*start,*end,fill=color,width=2,arrow='last');c.create_text(end[0]+10,end[1],text='XYZ'[axis.index(100)],fill=color)
        self.resize_handles={}
        if self.active is not None and self.active<len(self.shapes) and not self.shapes[self.active].get('locked'):
            from .resize_handles import geometry
            center,axes,half=geometry(self.shapes[self.active]);cx,cy=project(center);placed=[]
            box=self.shapes[self.active]['kind']=='Box'
            if box:
                for i,title in enumerate(('Pitch','Yaw','Roll')):
                    x,y=58+94*i,height-49
                    c.create_rectangle(x-44,y-14,x+44,y+14,fill='#293640',outline='#e8a455',tags=('resize:'+str(6+i),))
                    c.create_text(x,y,text='↔ '+title,fill='#ffbd73')
                    self.resize_handles[6+i]=(1,0)
                c.create_text(15,height-18,anchor='w',text='Drag ends or angles   ·   Shift snaps 5°   ·   Ctrl resizes',fill=FG)
            for axis,(vector,extent,color) in enumerate(zip(axes,half,('#ff7373','#7be5a0','#6baaff'))):
                px,py=project([a+b for a,b in zip(center,vector)]);vx,vy=px-cx,py-cy;length=math.hypot(vx,vy)
                if length<self.zoom*.15:continue
                if box:
                    if length*extent<10:continue
                    for j,sign in enumerate((-1,1)):
                        handle=axis*2+j
                        x,y=cx+sign*vx*extent,cy+sign*vy*extent
                        self.resize_handles[handle]=(sign*vx,sign*vy)
                        c.create_oval(x-5,y-5,x+5,y+5,fill=color,outline='white',tags=('resize:'+str(handle),))
                    continue
                distance=max(38,extent*length+14);x,y=cx+vx/length*distance,cy+vy/length*distance
                while any(math.hypot(x-a,y-b)<24 for a,b in placed):
                    distance+=24;x,y=cx+vx/length*distance,cy+vy/length*distance
                placed.append((x,y));self.resize_handles[axis]=(vx,vy)
                c.create_line(cx,cy,x,y,fill=color,dash=(3,4))
                c.create_rectangle(x-6,y-6,x+6,y+6,fill=color,outline='#ffffff',width=2,tags=('resize:'+str(axis),))
                c.create_text(x+11,y-10,text='XYZ'[axis],anchor='w',fill=color)
        c.create_text(16,18,text=self.preview_key.rsplit('/',1)[-1],anchor='nw',fill=FG,font=('Segoe UI',13,'bold'))
        c.create_text(16,43,text=('Collision: '+self.doc.key.rsplit('/',1)[-1]+' · body collision disabled') if self.preview_key!=self.doc.key else 'Wireframe + collision outlines   |   units: centimetres',anchor='nw',fill=MUTED)

if __name__=='__main__':
    root=tk.Tk();app=Editor(root);root.mainloop()
