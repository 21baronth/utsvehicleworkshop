import json
from pathlib import Path
from tkinter import filedialog
from copy import deepcopy
from .editor import Editor
import vehicle_collision as vc

class VehicleEditor(Editor):
    embedded=True

    def __init__(self,root,doc,part,saved,commit):
        data=vc.edit_data(doc,saved)
        self.part=part
        super().__init__(root)
        self.commit=commit
        self.doc=doc
        self.preview_key=doc.key
        self.shapes=deepcopy(data['shapes'])
        self.saved=deepcopy(self.shapes)
        self.active=0 if self.shapes else None
        self.cache_mesh()
        self.asset_info.set(doc.key)
        self.refresh_shapes()
        self.fit()
        self.status.set('Mesh changed. Review the fit before applying.' if data['changed'] else part+(' | Blue outlines show attached shapes. Edit each component separately.' if doc.linked else ' | Apply replaces collision for this part only.'))
        self.canvas.focus_set()

    def scan(self):
        # Changing the PhysX installation must never replace the fitted vehicle.
        self.status.set('Updated game folder for native PhysX tools.')

    def load_project(self):
        path=filedialog.askopenfilename(parent=self.root,title='Load shapes from this mesh')
        if not path:return
        p=json.loads(Path(path).read_text(encoding='utf8'))
        if p.get('format')!='uts-collision-1' or p.get('asset')!=self.doc.key or p.get('fingerprint')!=self.doc.fingerprint:
            raise ValueError('Choose a Collision Workshop project for this exact asset.')
        shapes=vc.prepare(self.doc,p['shapes'])
        self.checkpoint()
        self.shapes=shapes
        self.active=0 if shapes else None
        self.refresh_shapes()

    def export(self):
        self.apply()
        self.commit(vc.project(self.doc,self.shapes))
        self.root.destroy()
