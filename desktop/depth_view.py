"""Orthographic depth-tested Tk preview. No third-party renderer required."""
import math
import struct
import zlib

def cancel_motion(canvas):
    for attr in ('_motion_frame','_motion_finish'):
        job=getattr(canvas,attr,None)
        if job is not None:
            canvas.after_cancel(job)
            setattr(canvas,attr,None)

def queue_motion(canvas,draw):
    """Consume the latest camera once per event batch, then restore full quality."""
    if getattr(canvas,'_motion_frame',None) is not None:return
    cancel_motion(canvas)
    def finish():
        canvas._motion_finish=None
        draw()
    def paint():
        canvas._motion_frame=None
        draw(True)
        canvas._motion_finish=canvas.after(140,finish)
    canvas._motion_frame=canvas.after_idle(paint)

def motion_step(w,h):
    return max(1,math.ceil(math.sqrt(w*h/150000)))

def manager_layer(canvas,scene,project,w,h,fast):
    import tkinter as tk
    step=motion_step(w,h) if fast else 1
    width,height=(w+step-1)//step,(h+step-1)//step
    data=render_pixels(scene,project,width,height,step=step)
    image=tk.PhotoImage(master=canvas,data=png(data,width,height),format='png')
    return image.zoom(step,step) if step>1 else image

PALETTE=('#da9852','#7bd4e0','#556875','#fffad0','#ff802d','#eeeeee','#dc4840','#455565','#aabbcc')

class Textured(str):
    def __new__(cls,image,uv):
        obj=super().__new__(cls,'#bbbbbb')
        obj.image=image
        obj.uv=uv
        return obj

def render_pixels(scene,project,width,height,guide_count=0,step=1):
    pixels=bytearray(width*height*4)
    colors=memoryview(pixels).cast('I')
    depth=[math.inf]*(width*height)
    glass=None
    ceil=math.ceil
    projected={}
    palette={}
    def vertex(p):
        key=p if isinstance(p,tuple) else tuple(p)
        point=projected.get(key)
        if point is None:
            point=project(p)
            projected[key]=point
        return point
    for i,(slot,face) in enumerate(scene):
        # Chassis is a background guide, never an obstacle to a custom panel.
        if i and i==guide_count:depth=[math.inf]*(width*height)
        # Shared mesh vertices project once per camera position.
        p,q,r=face
        p,q,r=vertex(p),vertex(q),vertex(r)
        pane=slot=='preview-glass'
        if pane and glass is None:glass=[math.inf]*(width*height)
        texture=isinstance(slot,Textured)
        if texture:
            (p,uv0),(q,uv1),(r,uv2)=sorted(zip((p,q,r),slot.uv),key=lambda pair:pair[0][1])
        else:
            if p[1]>q[1]:p,q=q,p
            if q[1]>r[1]:q,r=r,q
            if p[1]>q[1]:p,q=q,p
        x,y,z=p;u,v,w=q;a,b,c=r
        x,y,u,v,a,b=(x/step-.5,y/step-.5,u/step-.5,v/step-.5,a/step-.5,b/step-.5)
        if b<0 or y>=height or ceil(y)>=ceil(b):continue
        if (x< -1e-7 and u< -1e-7 and a< -1e-7) or (x>=width and u>=width and a>=width):continue
        det=(u-x)*(b-y)-(v-y)*(a-x)
        if abs(det)<1e-9:continue
        dx=((w-z)*(b-y)-(v-y)*(c-z))/det
        dy=((u-x)*(c-z)-(w-z)*(a-x))/det
        light=.65+.34*abs((.25*dx+.91*dy-.3*step)/(math.sqrt(dx*dx+dy*dy+step*step)))
        if pane:slot='#83b9ca'
        rgb=palette.get(slot)
        if rgb is None:
            palette[slot]=rgb=bytes.fromhex((slot if isinstance(slot,str) else PALETTE[slot])[1:])
        color=0xff000000|int(rgb[0]*light)|(int(rgb[1]*light)<<8)|(int(rgb[2]*light)<<16)
        if texture:
            tex=slot.image.load();tw,th=slot.image.size
            def gradient(j,size):
                t=uv0[j]*size;d1=uv1[j]*size-t;d2=uv2[j]*size-t
                return t,(d1*(b-y)-(v-y)*d2)/det,((u-x)*d2-d1*(a-x))/det
            u0,ux,uy=gradient(0,tw);v0,vx,vy=gradient(1,th)
        slope=(a-x)/(b-y)
        for x0,y0,x1,y1 in ((x,y,u,v),(u,v,a,b)):
            start=max(0,ceil(y0))
            stop=min(height,ceil(y1))
            if start>=stop:continue
            side=(x1-x0)/(y1-y0)
            for row in range(start,stop):
                left=x+slope*(row-y)
                right=x0+side*(row-y0)
                if left>right:left,right=right,left
                first=ceil(left-1e-7) if left>0 else 0
                last=ceil(right+1e-7) if right<width else width
                if first>=last:continue
                value=z+dx*(first-x)+dy*(row-y)
                offset=row*width
                if pane:
                    for index in range(offset+first,offset+last):
                        if value<glass[index]:glass[index]=value
                        value+=dx
                    continue
                if texture:
                    tu=u0+ux*(first-x)+uy*(row-y);tv=v0+vx*(first-x)+vy*(row-y)
                    for index in range(offset+first,offset+last):
                        if value<=depth[index]:
                            red,green,blue=tex[math.floor(tu)%tw,math.floor(tv)%th]
                            colors[index]=0xff000000|int(red*light)|(int(green*light)<<8)|(int(blue*light)<<16)
                            depth[index]=value
                        tu+=ux;tv+=vx;value+=dx
                    continue
                for index in range(offset+first,offset+last):
                    if value<=depth[index]:
                        colors[index]=color
                        depth[index]=value
                    value+=dx
    if glass is not None:
        # Resolve the nearest window once against the completed opaque depth buffer.
        for i,z in enumerate(glass):
            if z>=depth[i]:continue
            j=i*4
            if pixels[j+3]:
                for offset,channel in enumerate((131,185,202)):
                    pixels[j+offset]=round(pixels[j+offset]*.72+channel*.28)
            else:colors[i]=0x5ecab983
    return pixels

def png(pixels,width,height):
    def block(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data))
    stride=width*4
    rows=b''.join(b'\0'+pixels[i:i+stride] for i in range(0,len(pixels),stride))
    header=struct.pack('>IIBBBBB',width,height,8,6,0,0,0)
    return (b'\x89PNG\r\n\x1a\n'+block(b'IHDR',header)+block(b'IDAT',zlib.compress(rows,1))+block(b'IEND',b''))
