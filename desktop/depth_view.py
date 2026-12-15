"""Orthographic depth-tested Tk preview. No third-party renderer required."""
import math
import struct
import zlib

PALETTE=('#da9852','#7bd4e0','#556875','#fffad0','#ff802d','#eeeeee','#dc4840','#455565','#aabbcc')

def render_pixels(scene,project,width,height,guide_count=0,step=1):
    pixels=bytearray(width*height*4)
    colors=memoryview(pixels).cast('I')
    depth=[math.inf]*(width*height)
    ceil=math.ceil
    for i,(slot,face) in enumerate(scene):
        # Chassis is a background guide, never an obstacle to a custom panel.
        if i and i==guide_count:depth=[math.inf]*(width*height)
        (x,y,z),(u,v,w),(a,b,c)=sorted(map(project,face),key=lambda p:p[1])
        x,y,u,v,a,b=(x/step-.5,y/step-.5,u/step-.5,v/step-.5,a/step-.5,b/step-.5)
        det=(u-x)*(b-y)-(v-y)*(a-x)
        if abs(det)<1e-9 or b<0 or y>=height:continue
        dx=((w-z)*(b-y)-(v-y)*(c-z))/det
        dy=((u-x)*(c-z)-(w-z)*(a-x))/det
        light=.65+.34*abs((.25*dx+.91*dy-.3*step)/(math.sqrt(dx*dx+dy*dy+step*step)))
        rgb=bytes.fromhex((slot if isinstance(slot,str) else PALETTE[slot])[1:])
        color=0xff000000|int(rgb[0]*light)|(int(rgb[1]*light)<<8)|(int(rgb[2]*light)<<16)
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
                first=max(0,ceil(left-1e-7))
                last=min(width,ceil(right+1e-7))
                value=z+dx*(first-x)+dy*(row-y)
                offset=row*width
                for index in range(offset+first,offset+last):
                    if value<=depth[index]:
                        colors[index]=color
                        depth[index]=value
                    value+=dx
    return pixels

def png(pixels,width,height):
    def block(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data))
    stride=width*4
    rows=b''.join(b'\0'+pixels[i:i+stride] for i in range(0,len(pixels),stride))
    header=struct.pack('>IIBBBBB',width,height,8,6,0,0,0)
    return (b'\x89PNG\r\n\x1a\n'+block(b'IHDR',header)+block(b'IDAT',zlib.compress(rows,1))+block(b'IEND',b''))
