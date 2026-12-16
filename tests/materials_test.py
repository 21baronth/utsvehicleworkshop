"""Offline texture, atlas and selection regressions. No game files required."""
import base64,io,json,struct,sys,tempfile,unittest,zipfile
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import materials as mat
import material_sources as src
from formats import model
from depth_view import Textured,render_pixels
from fbx_uv_test import binary,channel,node

def img(color):
    buf=io.BytesIO()
    Image.new('RGB',(8,8),color).save(buf,format='PNG')
    return buf.getvalue()

def asset(path,config):
    obj=SimpleNamespace(cache={},texture_on=SimpleNamespace(get=lambda:True))
    item=dict(path=str(path),axis=0,materials=config)
    mat.prepare(obj,SimpleNamespace(atlases={97:(256,256)}),{'Body':item},None)
    return obj,item

class TestMaterials(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.obj=self.root/'example.obj'
        self.obj.write_text('''mtllib paint.mtl
o Body
v 0 0 0
v 1 0 0
v 0 1 0
v 0 0 1
vt 0.2 0.7
vt 0.9 0.2
vt 0.6 0.4
usemtl Red Paint
f 1/1 2/2 3/3
o Seat
usemtl upholstery
f 1/1 2/2 4/3
usemtl metal
f 2 4 3
''')
        (self.root/'paint.mtl').write_text('newmtl Red Paint\nmap_Kd E:\\art\\red paint.png\nnewmtl upholstery\nmap_Kd ../folder/blue.png\n')
        (self.root/'red paint.png').write_bytes(img('red'))
        (self.root/'blue.png').write_bytes(img('blue'))

    def test_links_atlas_and_scope(self):
        (self.root/'unrelated.png').write_bytes(img('black'))
        config=src.local(self.obj)
        self.assertEqual(len(config['files']),3)
        obj,item=asset(self.obj,config)
        plan=obj.material_plan
        self.assertEqual(plan.notes,[])
        self.assertEqual(plan.image.size,(256,256))
        for (_,uv),expected in zip(plan.rows['Body'],[(255,0,0),(0,0,255)]):
            for a,b in uv:self.assertEqual(plan.image.getpixel((int(a*256),int(b*256))),expected)
        data=mat.manager(obj,item,'Body')
        self.assertIn(2,data['issues']['Missing or invalid UVs'])
        self.assertIn(1,data['issues']['Inconsistent winding'])
        config.update(objects={'1':'game:98'},slots={'red paint':'game:3'},faces={'2':'color:Interior'},colors={'Interior':'#112233'})
        plan=asset(self.obj,config)[0].material_plan
        self.assertEqual([r[0] for r in plan.rows['Body']],[3,98,'#112233'])
        u,v=plan.rows['Body'][2][1][0]
        self.assertEqual(plan.image.getpixel((int(256*u),int(256*v))),(17,34,51))

    def test_nested_zip_and_missing(self):
        inner=io.BytesIO()
        with zipfile.ZipFile(inner,'w') as z:
            z.writestr('tex/blue.png',img('blue'))
            z.writestr('../red paint.png',img('red'))
        p=self.root/'multi.zip'
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('model/paint.mtl',(self.root/'paint.mtl').read_bytes())
            z.writestr('more.zip',inner.getvalue())
        cfg=dict(files=src.collect([p]))
        specs,images,notes=src.discover(self.obj,cfg)
        self.assertEqual(len(images),1)
        self.assertIn('missing red paint.png',' '.join(notes))
        self.assertIsNone(specs['red paint']['id'])
        self.assertIn(specs['upholstery']['id'],images)

    def test_glb_uv_channel_transform_and_embedded_maps(self):
        pixels=img('red')
        blob=struct.pack('<9f6B2x',0,0,0,1,0,0,0,1,0,0,0,255,0,0,255)+pixels
        blob+=bytes(-len(blob)%4)
        doc=dict(asset=dict(version='2.0'),nodes=[dict(mesh=0)],scenes=[dict(nodes=[0])],
          buffers=[dict(byteLength=len(blob))],bufferViews=[dict(buffer=0,byteLength=36),dict(buffer=0,byteLength=6,byteOffset=36),
             dict(buffer=0,byteLength=len(pixels),byteOffset=44)],
          accessors=[dict(bufferView=0,count=3,type='VEC3',componentType=5126),
             dict(bufferView=1,count=3,type='VEC2',componentType=5121,normalized=True)],
          meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,TEXCOORD_1=1),material=i) for i in range(2)])],
          materials=[dict(name='same',pbrMetallicRoughness=dict(baseColorTexture=dict(index=i,texCoord=1,
             extensions=dict(KHR_texture_transform=dict(scale=[.5,.5],offset=[.1,.2]))))) for i in range(2)],
          textures=[dict(source=i) for i in range(2)],
          images=[dict(bufferView=2,mimeType='image/png'),dict(uri='data:image/png;base64,'+base64.b64encode(img('blue')).decode())])
        meta=json.dumps(doc).encode()
        meta+=b' '*(-len(meta)%4)
        path=self.root/'embedded.glb'
        path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')+meta+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
        rows=model(path)
        self.assertNotEqual(rows[0][0],rows[1][0])
        self.assertEqual(rows[0][2],((.1,.2),(.6,.2),(.1,.7)))
        self.assertEqual(len(src.discover(path,{})[1]),2)
        self.assertEqual(asset(path,{})[0].material_plan.image.size,(256,256))

    def test_fbx_embedded_per_polygon(self):
        path=self.root/'embedded.fbx'
        layer=node('LayerElementMaterial',0,children=[
            node('MappingInformationType','ByPolygon'),node('Materials',('i',(0,1)))])
        uv=channel(0,'ByPolygonVertex',(0,0,1,0,1,1,0,0,1,1,0,1))
        path.write_bytes(binary([uv,layer],7500,[
            node('Model',2,'Body','Mesh'),node('Material',3,'paint',''),node('Material',4,'window',''),
            node('Texture',5,'tex',''),node('Video',6,'red.png','Clip',children=[node('Content',img('red'))])],
            [node('C','OO',1,2),node('C','OO',3,2),node('C','OO',4,2),
             node('C','OO',6,5),node('C','OP',5,3,'DiffuseColor')]))
        self.assertEqual([m for m,_,_ in model(path)],['paint','window'])
        plan=asset(path,{})[0].material_plan
        self.assertEqual(plan.image.getpixel((0,0)),(255,0,0))
        self.assertEqual(plan.rows['Body'][1][0],1)

    def test_winding_and_repeated_coordinates(self):
        a,b,c,d=(0,0,0),(1,0,0),(0,1,0),(0,0,1)
        inward=SimpleNamespace(faces=[('a','paint',tri,None) for tri in ((a,b,c),(a,d,b),(a,c,d),(b,d,c))])
        self.assertEqual(mat.inspect(inward)['Inward closed shell'],list(range(4)))
        groups={'Body':[('a',((-.25,.5),(1.25,.5),(.75,.7))),('b',((0,0),(1,1),(0,1)))]}
        image=mat.atlas({'a':Image.new('RGB',(4,4),'red'),'b':Image.new('RGB',(4,4),'blue')},groups,256)
        for u,v in groups['Body'][0][1]:self.assertEqual(image.getpixel((int(256*u),int(256*v))),(255,0,0))

    def test_interpolated_view(self):
        image=Image.new('RGB',(2,1),'blue')
        image.putpixel((0,0),(255,0,0))
        color=Textured(image,((0,1),(0,0),(1,0)))
        data=render_pixels([(color,((0,8,0),(0,0,0),(8,0,0)))],lambda p:p,8,8)
        self.assertGreater(data[0],100)
        self.assertGreater(data[6*4+2],100)

if __name__=='__main__':unittest.main()
