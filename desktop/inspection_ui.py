"""Tk controls for the shared fit inspection and temporary viewport guides."""
import math
from time import monotonic
import tkinter as tk
from tkinter import ttk
from itertools import product
import cabin_fit
import inspection
import driver_pose


class FitTools:
    def __init__(self, app, parent):
        self.app = app
        self.mode = None
        self.timer = None
        self.step = 0
        self.link = tk.BooleanVar(value=True)
        self.zones = []
        self.warnings = []
        frame = ttk.LabelFrame(parent, text='Fit inspection', padding=6)
        frame.pack(fill='x', pady=4)
        row = ttk.Frame(frame)
        row.pack(fill='x')
        for key, title in [('zones','Access zones'),('driver','Driver pose')]:
            ttk.Button(row,text=title,command=lambda k=key:self.show(k)).pack(side='left',expand=True,fill='x')
        self.play = ttk.Button(frame,text='Play steering sweep',command=self.animate)
        self.toggle = ttk.Checkbutton(frame,text='Move wheel with driver',variable=self.link,command=self.link_changed)
        self.toggle.pack(anchor='w')
        self.note = ttk.Label(frame,foreground='#ffbf77',wraplength=262)
        self.note.pack(fill='x')
        ttk.Button(frame,text='Inspect fit',command=lambda:app.guard(self.review)).pack(fill='x')

    def link_changed(self):
        app = self.app
        app.placement_settings.setdefault('cabinFrame',{})['linkWheel'] = self.link.get()
        app.checkpoint()

    def refresh(self, settings, layout):
        app = self.app
        from studio import ANCHOR
        self.link.set(settings.get('cabinFrame',{}).get('linkWheel', True))
        self.warnings = inspection.quick(app.files,app.groups,app.orig,settings,ANCHOR,app,layout)
        self.zones = inspection.zones(app.files,app.groups,settings)
        self.labels()

    def labels(self):
        rows = [v for k,v in self.warnings if k==self.app.socket.get()]
        if not rows and self.warnings:
            rows.append(f'{len(self.warnings)} socket warning(s). Inspect to review.')
        if self.mode=='driver':
            rows.insert(0,'Measured joints · Estimated ±36° sweep\nOrange marks the wheel mount.')
        elif self.mode=='zones':
            rows.insert(0,'Entry and exit boxes · Landing point\nEstimated fuel clearance · Drag to orbit')
        self.note.configure(text='\n'.join(rows[:2]))

    def stop(self):
        if self.timer is not None:
            self.app.c.after_cancel(self.timer)
        self.timer = None
        self.step = 0
        self.mode = None
        self.app.item_toggle.state(['!disabled'])
        self.play.configure(text='Play steering sweep')
        self.play.pack_forget()
        self.labels()

    def show(self, mode):
        app = self.app
        active = self.mode==mode
        self.stop()
        if active:
            app.end_socket_orbit()
            app.socket_read()
            return
        if mode=='driver' and app.socket.get() not in ('socDriver','socSteeringWheel'):
            app.socket.set('socDriver')
            app.socket_read(redraw=False)
        app.focus_socket()
        app.cabin_view = False
        self.mode = mode
        if mode=='driver':
            app.socket_center = cabin_fit.translate(app.positions['socDriver'],(35,-45,70))
            app.angle,app.pitch,app.zoom = -.52,.28,2.8
            self.play.pack(before=self.toggle,fill='x')
        else:
            app.socket_center = (-30,0,100)
            app.angle,app.pitch,app.zoom = -.32,.43,.93
        app.item_note.configure(text='X-ray overlay · click the active view to close')
        app.item_toggle.state(['disabled'])
        app.frame_item.state(['disabled'])
        self.labels()
        app.socket_labels()
        app.draw()

    def animate(self):
        if self.timer is not None:
            self.app.c.after_cancel(self.timer)
            self.timer = None
            self.step = 0
            self.play.configure(text='Play steering sweep')
            self.draw()
            return
        start = monotonic()
        self.play.configure(text='Center and pause')
        def tick():
            if self.mode!='driver' or self.app.tabs.index('current')!=1 or self.app.cabin_view:
                self.stop()
                return
            self.step = round(12*math.sin((monotonic()-start)*1.65))
            self.draw()
            self.timer = self.app.c.after(65,tick)
        tick()

    def draw(self):
        app = self.app
        c = app.c
        c.delete('fit_overlay')
        project = app.project
        scale = min(c.winfo_width()/770,c.winfo_height()/540)*app.zoom
        def line(points,color,width=1.7,**kw):
            c.create_line([project(p)[:2] for p in points],fill=color,width=width,
                          tags='fit_overlay',capstyle='round',**kw)
        if self.mode=='zones':
            line([v['center'] for v in self.zones[:3]],'#d5e2ee',dash=(4,5))
            for area in self.zones:
                center = area['center']
                color = area['color']
                if 'half' in area:
                    pts = [cabin_fit.translate(center,[u*v for u,v in zip(area['half'],sign)])
                           for sign in product((-1,1),repeat=3)]
                    for i in range(8):
                        for m in (1,2,4):
                            if not i&m:line((pts[i],pts[i+m]),color)
                else:
                    r = area['radius']
                    line([cabin_fit.translate(center,(r*math.cos(t*math.pi/20),r*math.sin(t*math.pi/20),0))
                          for t in range(41)],color,2)
                x,y,_ = project(center)
                y += 17 if area['label']=='Enter' else -19
                text = c.create_text(x,y,text=area['label'],font=('Segoe UI',9,'bold'),fill=color,tags='fit_overlay')
                a,b,d,e = c.bbox(text)
                rect = c.create_rectangle(a-5,b-2,d+5,e+2,outline='',fill='#111e26',tags='fit_overlay')
                c.tag_lower(rect,text)
        elif self.mode=='driver':
            frames = driver_pose.frames()
            frame = frames[12+self.step]
            wheel = app.positions['socSteeringWheel']
            ring = [cabin_fit.translate(p,wheel) for p in frames[12]['ring']]
            line(ring+ring[:1],'#ffab52',max(2,scale*2))
            bones = []
            for segments,base in [(frame['body'],app.positions['socDriver']),(frame['wheel'],wheel)]:
                for a,b,w,color in segments:
                    p,q = (cabin_fit.translate(v,base) for v in (a,b))
                    bones.append((project(p)[2]+project(q)[2],p,q,w,color))
            for _,p,q,w,color in sorted(bones,key=lambda a:-a[0]):
                line((p,q),'#0b1727',w*scale+2)
                line((p,q),color,w*scale)

    def jump(self,key):
        app = self.app
        self.stop()
        if key=='holders':
            from holder_ui import edit_holders
            return edit_holders(app)
        app.tabs.select(1)
        app.socket.set(key)
        app.socket_read()
        app.scroll.yview_moveto(0)
        if key in ('socDriver','socSteeringWheel'):
            self.show('driver')
        elif key=='socFuelCap':
            self.show('zones')
        else:
            app.socket_camera('orbit')

    def review(self, exporting=False):
        from studio import ANCHOR, rotated
        app = self.app
        if app.trace is not None:
            raise ValueError('Apply or cancel the cut before inspecting the vehicle.')
        if not exporting:
            app.apply()
        report = inspection.inspect(app.files,app.groups,app.orig,app.settings(),ANCHOR,rotated,app,app.preview_engine.get())
        issues = report['issues']
        if exporting and not issues:
            return True
        win = tk.Toplevel(app.root)
        win.title('Fit inspection')
        win.transient(app.root)
        f = ttk.Frame(win,padding=16)
        f.pack(fill='both',expand=True)
        title = f'{len(issues)} possible fit issues' if issues else 'No issues found in the sampled checks'
        ttk.Label(f,text=title,font=('Segoe UI',14,'bold'),
                  foreground='#ffb975' if issues else '#6ae5c3').pack(anchor='w')
        ttk.Label(f,text='  ·  '.join(report['checks']),wraplength=570).pack(anchor='w',pady=7)
        accepted = False
        def choose(key):
            win.destroy()
            app.guard(lambda:self.jump(key))
        if issues:
            listbox = tk.Listbox(f,width=78,height=min(10,len(issues)),font=('Segoe UI',10),
                                 bg='#16232b',fg='#f1e5d6',selectbackground='#755437',
                                 activestyle='none',highlightthickness=0,exportselection=False)
            listbox.pack(fill='both',expand=True)
            for _,note in issues:listbox.insert('end',note)
            listbox.selection_set(0)
            def jump(event=None):
                choose(issues[listbox.curselection()[0]][0])
            listbox.bind('<Double-Button-1>',jump)
            listbox.bind('<Return>',jump)
        ttk.Label(f,text='Access and motion checks are estimates. Verify movement in game.').pack(anchor='w',pady=10)
        row = ttk.Frame(f)
        row.pack(fill='x')
        if issues:ttk.Button(row,text='Inspect selected point',command=jump).pack(side='left')
        def repair():
            win.destroy()
            app.guard(lambda:self.review_repairs(issues))
        if any(k in ('socDoorLeft','socDoorRight','socTrunkDoor','socRadiator') for k,_ in issues):
            ttk.Button(row,text='Review clearance fixes',command=repair).pack(side='left',padx=4)
        def approve():
            nonlocal accepted
            accepted = True
            win.destroy()
        if exporting:
            ttk.Button(row,text='Export with warnings',command=approve,style='Build.TButton').pack(side='right')
        ttk.Button(row,text='Back to editor',command=win.destroy).pack(side='right',padx=5)
        win.bind('<Escape>',lambda event:win.destroy())
        win.grab_set()
        app.root.wait_window(win)
        return accepted


    def review_repairs(self,issues):
        from copy import deepcopy
        from studio import ANCHOR,rotated
        import clearance_fit
        app = self.app
        s = deepcopy(app.settings())
        plans = clearance_fit.plans(app.files,app.groups,app.orig,s,ANCHOR,rotated,
                                    app.parts,app.separated,issues,app.preview_engine.get())
        win = tk.Toplevel(app.root)
        win.title('Clearance fixes')
        win.transient(app.root)
        f = ttk.Frame(win,padding=16)
        f.pack(fill='both',expand=True)
        note = ('Choose the adjustments to apply together. Inspect again before exporting. Undo restores the previous fit.'
                if plans else 'No clear fit found without changing protected geometry. Check the mounts and panel swing manually.')
        ttk.Label(f,text=note,wraplength=540).pack(anchor='w',pady=6)
        choices = []
        for plan in plans:
            use = tk.BooleanVar(win,value=True)
            choices.append(use)
            ttk.Checkbutton(f,text=plan['title'],variable=use).pack(anchor='w',pady=(8,2))
            ttk.Label(f,text=plan['note'],wraplength=510).pack(anchor='w',padx=24)
        def commit():
            selected = [p for p,var in zip(plans,choices) if var.get()]
            win.destroy()
            if not selected:return
            app.checkpoint()
            clearance_fit.apply(s,selected)
            app.positions = s['sockets']
            app.fit = s['fit']
            app.engine_bay = s['engineBay']
            app.hinge_modes['dropGate'].set(s['dropGate'])
            if 'hingeHistory' in s:app.placement_settings['hingeHistory'] = s['hingeHistory']
            app.read_panel()
            app.update()
            app.socket_read()
        if plans:
            ttk.Button(f,text='Apply selected fixes',style='Build.TButton',
                       command=lambda:app.guard(commit)).pack(side='right',pady=(16,0))
        ttk.Button(f,text='Cancel',command=win.destroy).pack(side='right',padx=5,pady=(16,0))
        win.bind('<Escape>',lambda event:win.destroy())
        win.grab_set()
        app.root.wait_window(win)
