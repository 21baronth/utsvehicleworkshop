"""Cached, direction-colored preview faces. No changes to exported geometry."""
import math
import numpy as np

LABELS=('+X','-X','+Y','-Y','+Z','-Z')
COLORS=((206,107,79),(133,74,151),(72,152,193),(203,163,62),(108,180,139),(101,111,134))

class ShadedMesh:
    def __init__(self,vertices,triangles,make_lod=True):
        self.vertices=np.asarray(vertices,dtype=float).reshape(-1,3)
        self.triangles=np.asarray(triangles,dtype=int).reshape(-1,3)
        faces=self.vertices[self.triangles]
        self.centers=faces.mean(axis=1)
        normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        lengths=np.linalg.norm(normals,axis=1)
        normals/=np.maximum(lengths[:,None],1e-12)
        axes=np.abs(normals).argmax(axis=1)
        sides=axes*2+(normals[np.arange(len(normals)),axes]<0)
        brightness=.65+.35*np.abs(normals@np.array([.35,.45,.82]))
        self.colors=[tuple(int(v*b) for v in COLORS[i]) for i,b in zip(sides,brightness)]

        self.edges=np.unique(np.sort(self.triangles[:,[0,1,1,2,2,0]].reshape(-1,2),axis=1),axis=0).tolist()
        self.lod=None
        if make_lod and len(self.triangles)>3000:
            # Navigation-only vertex clustering; full source data is untouched.
            extent=np.ptp(self.vertices,axis=0).max()
            for divisions in (64,48,32,24):
                cells=np.floor((self.vertices-self.vertices.min(axis=0))/(extent/divisions)).astype(int)
                _,inverse=np.unique(cells,axis=0,return_inverse=True)
                counts=np.bincount(inverse)
                vertices=np.column_stack([np.bincount(inverse,weights=self.vertices[:,k])/counts for k in range(3)])
                triangles=inverse[self.triangles]
                good=(triangles[:,0]!=triangles[:,1])&(triangles[:,1]!=triangles[:,2])&(triangles[:,0]!=triangles[:,2])
                triangles=triangles[good]
                _,indices=np.unique(np.sort(triangles,axis=1),axis=0,return_index=True)
                triangles=triangles[indices]
                if len(triangles)<2500:break
            self.lod=ShadedMesh(vertices,triangles,False)

    def draw(self,raster,transform,yaw,pitch,fast=False):
        if fast and self.lod is not None:
            return self.lod.draw(raster,transform,yaw,pitch)

        # Project all vertices in NumPy, not 16,000 Python calls per frame.
        ax,bx,ay,by,zy,dx,dy,width,height=transform
        v=self.vertices
        points=np.empty((len(v),2))
        points[:,0]=v[:,0]*ax+v[:,1]*bx+dx
        points[:,1]=v[:,0]*ay+v[:,1]*by+v[:,2]*zy+dy
        faces=points[self.triangles]
        lo=faces.min(axis=1);hi=faces.max(axis=1)
        a=faces[:,1]-faces[:,0];b=faces[:,2]-faces[:,0]
        area=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
        visible=(hi[:,0]>=0)&(hi[:,1]>=0)&(lo[:,0]<width)&(lo[:,1]<height)&(area>=.5)
        ids=np.flatnonzero(visible)
        direction=np.array([math.cos(pitch)*math.cos(yaw),math.cos(pitch)*math.sin(yaw),math.sin(pitch)])
        depth=self.centers@direction
        ids=ids[np.argsort(depth[ids])]
        polygons=faces[ids].reshape(-1,6).tolist()
        for i,polygon in zip(ids.tolist(),polygons):
            raster.polygon(polygon,fill=(*self.colors[i],77))
