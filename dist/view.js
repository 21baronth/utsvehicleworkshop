let gridVisible=true,panX=0,panY=0,viewInverted=false
function viewSign(){return viewInverted?-1:1}
const $=s=>document.querySelector(s),canvas=$('canvas'),ctx=canvas.getContext('2d')
let yaw=-.62,pitch=.33,zoom=1,wire=false,scene=[],markers=[],projected=[]
function reference(){
 let out=[],put=(c,...f)=>out.push([c,f])
 function box(c,x,y,z,l,w,h){
 let q=[];for(let i=0;i<8;i++)q.push([x+(i&1?1:-1)*l/2,y+(i&2?1:-1)*w/2,z+(i&4?1:-1)*h/2])
 for(let f of [[0,1,3,2],[4,5,7,6],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])put(c,...f.map(i=>q[i]))}
 const body='#f59a45',trim='#26323a',metal='#c2c9c5',glass='#466778'
 box(body,-18,0,85,502,192,68);box(trim,-18,0,51,505,194,10)
 box(body,-67,0,122,395,190,11);box('#e6dbba',-92,0,181,295,166,8)
 box(trim,-92,0,177,294,165,3)
 for(const x of [-205,-100,6])box(trim,x,0,195,6,158,5)
 for(const y of [-73,73]){
  for(const x of [-205,6])box(trim,x,y,189,12,7,10)
  box(trim,-100,y,198,246,7,7)
 }
 box(body,171,0,120,122,176,6)
 for(const side of [-1,1])box('#ffb863',171,side*75,123,115,3,2)
 for(let s of [-1,1]){
 let y=94*s,Y=78*s
 put(glass,[-257,y,126],[-235,Y,177],[50,Y,177],[110,y,126])
 for(let [x,t] of [[-258,-235],[-156,-156],[-47,-47],[111,50]])put(body,[x-4,y+s*.5,126],[t-4,Y+s*.5,178],[t+4,Y+s*.5,178],[x+4,y+s*.5,126])
 for(let x of [-153,-42,90]){
 box(trim,x,y*1.03,88,1,2,62);box(trim,x+19,y*1.04,108,21,3,5)}
 box(trim,-16,y*1.04,67,479,3,6)
 box('#e4d3ad',-16,s*97,102,493,2,6)
 box('#b64d27',-16,s*97,96,493,2,5)
 box(trim,-18,s*103,50,192,15,6)
 box(trim,79,s*104,123,7,27,6)
 box(trim,79,s*118,131,13,21,16)
 box(metal,72,s*118,131,2,17,12)
 box(trim,-70,s*96,125,323,4,5)
 box(trim,-46,s*97,145,8,3,40)
 for(const x of [-176,139]){
  for(let i=0;i<10;i++){
   const p=(r,j)=>[x+r*Math.cos(j*Math.PI/10),s*108,47+r*Math.sin(j*Math.PI/10)]
   put(trim,p(51,i),p(58,i),p(58,i+1),p(51,i+1))
   put('#455059',p(58,i),p(58,i+1),[p(58,i+1)[0],s*96,p(58,i+1)[2]],[p(58,i)[0],s*96,p(58,i)[2]])
  }
 }
 box('#ffe7b2',235,s*65,97,6,48,22);box('#e59231',235,s*84,76,7,15,9)
 box('#aa473c',-271,s*70,93,8,41,21)
 for(let x of [-176,139]){
 for(let i=0;i<12;i++){
  let t=i*Math.PI/6
  box(trim,x+19*Math.cos(t),s*109,46+19*Math.sin(t),5,1,5)
 }
 for(let [r,dist,col] of [[48,103,'#181d22'],[42,104,'#282f35'],[37,105,'#20262a'],[29,106,metal],[26,107,trim],[24,108,'#c0b99f'],[13,109,trim],[8,110,metal]]){
 let ring=[];for(let i=0;i<24;i++){let t=i*Math.PI/12;ring.push([x+r*Math.cos(t),s*dist,46+r*Math.sin(t)])}
 put(col,...ring)
 if(r==48)ring.forEach((p,i)=>{let n=ring[(i+1)%24];put('#262d32',p,n,[n[0],s*71,n[2]],[p[0],s*71,p[2]])})}
 }}
 put(glass,[110,-94,126],[110,94,126],[50,78,177],[50,-78,177])
 put(glass,[-257,-94,126],[-235,-78,177],[-235,78,177],[-257,94,126])
 box(trim,235,0,96,8,86,33)
 for(let z of [84,90,96,102,108])box('#849092',240,0,z,3,78,2)
 box(metal,243,0,96,3,15,10)
 for(let side of [-1,1]){
  box(trim,236,side*65,97,6,49,28)
  for(let y of [55,76]){
   box('#f9e7af',240,side*y,97,4,18,19)
   box('#fff5dc',243,side*y,101,2,16,7)
  }
  box(trim,246,side*66,59,12,10,26)
  box('#ff9a27',241,side*78,76,5,21,8)
 }
 box(trim,235,0,58,21,198,16);box(metal,246,0,61,3,189,5)
 box(trim,-273,0,58,20,198,15);box('#e5d5ae',247,0,58,3,39,13)
 return out
}
// The 2D canvas still owns the grid, hit targets and overlays. Resolve opaque
// surfaces in a separate orthographic depth buffer, including the convex
// starter polygons and double-sided imported faces.
const surface=document.createElement('canvas'),surfaceCtx=surface.getContext('2d')
let depth,frame,lastSurface,glassDepth
// Coalesce high-rate input. Keep every face and the same camera coordinates,
// but spend fewer pixels on motion. One settled frame restores supersampling.
function motionFrames(paint){
 let pending=null,settle=null
 function cancel(){
  if(pending!==null)cancelAnimationFrame(pending)
  clearTimeout(settle)
  pending=settle=null
 }
 function now(){
  cancel()
  paint(true)
  settle=setTimeout(()=>{settle=null;paint(false)},140)
 }
 function queue(){
  clearTimeout(settle)
  if(pending===null)pending=requestAnimationFrame(now)
 }
 return {queue,now,cancel}
}
const viewportMotion=motionFrames(draw)
const drawInteractive=viewportMotion.now
let viewportMaps={}
function triangle(a,b,c,color,scale,uv,light,diffuseAtlas,pane){
 const width=surface.width,height=surface.height
 const x=a[0]*scale,y=a[1]*scale
 const bx=b[0]*scale-x,by=b[1]*scale-y,cx=c[0]*scale-x,cy=c[1]*scale-y
 const det=bx*cy-by*cx
 if(Math.abs(det)<1e-10)return
 const left=Math.max(0,Math.ceil(x+Math.min(0,bx,cx)-.500001))
 const right=Math.min(width-1,Math.floor(x+Math.max(0,bx,cx)-.499999))
 const top=Math.max(0,Math.ceil(y+Math.min(0,by,cy)-.500001))
 const bottom=Math.min(height-1,Math.floor(y+Math.max(0,by,cy)-.499999))
 if(left>right||top>bottom)return
 const du=cy/det,dv=-by/det,dz=b[2]-a[2],ez=c[2]-a[2]
 // Restrict large triangles to their covered scanline instead of the entire bounding box.
 const narrow=(right-left)*(bottom-top)>512
 const red=color>>16,green=color>>8&255,blue=color&255,pixels=frame.data
 for(let row=top;row<=bottom;row++){
  const dy=row+.5-y
  let first=left,last=right
  if(narrow){
   const ab=by&&dy*bx/by,ac=cy&&dy*cx/cy,bc=cy!==by?bx+(dy-by)*(cx-bx)/(cy-by):bx
   let lo=Infinity,hi=-Infinity
   if(by&&dy*(dy-by)<=0){lo=hi=ab}
   if(cy&&dy*(dy-cy)<=0){lo=Math.min(lo,ac);hi=Math.max(hi,ac)}
   if(cy!==by&&(dy-by)*(dy-cy)<=0){lo=Math.min(lo,bc);hi=Math.max(hi,bc)}
   if(hi>=lo){first=Math.max(left,Math.floor(x+lo-1));last=Math.min(right,Math.ceil(x+hi))}
  }
  const dx=first+.5-x
  let u=dx*du-dy*cx/det,v=dx*dv+dy*bx/det,index=row*width+first
  for(let col=first;col<=last;col++,index++,u+=du,v+=dv){
   if(u< -1e-8||v< -1e-8||u+v>1.00000001)continue
   const z=a[2]+u*dz+v*ez
   if(z>depth[index])continue
   if(pane){if(z<pane[index])pane[index]=z;continue}
   depth[index]=z
   const i=index*4
   if(uv&&diffuseAtlas){
    const {w,h,rgb}=diffuseAtlas
    const s=uv[0][0]*(1-u-v)+uv[1][0]*u+uv[2][0]*v
    const t=uv[0][1]*(1-u-v)+uv[1][1]*u+uv[2][1]*v
    const k=3*(((Math.floor(t*h)%h+h)%h)*w+(Math.floor(s*w)%w+w)%w)
    pixels[i]=rgb[k]*light;pixels[i+1]=rgb[k+1]*light;pixels[i+2]=rgb[k+2]*light
   }else{pixels[i]=red;pixels[i+1]=green;pixels[i+2]=blue}
   pixels[i+3]=255
  }
 }
}
function solid(W,H,s,proj,poses,source=null,target=ctx,fast=false,camera=null){
 const scale=fast?Math.min(1,Math.sqrt(360000/(W*H))):Math.min(2,Math.sqrt(4500000/(W*H)))
 const w=Math.ceil(W*scale),h=Math.ceil(H*scale)
 // A marker or control overlay can change without changing the projected vehicle.
 const geometry=source||highlight||scene
 const key=[geometry,W,H,s,scale,viewInverted,viewportMaps,...(camera||[panX,panY,yaw,pitch,socketOrbit?.center])]
 if(assembledView())for(const m of markers)if(m[5])key.push(m[5].yaw,...m[5].center)
 if(tab===6)for(const k of Object.keys(motionSpec)){
  key.push(travel[k]||0)
  if(travel[k])key.push(...state.settings.sockets[motionSocket(k)])
 }
 if(lastSurface&&key.length===lastSurface.length&&key.every((v,i)=>v===lastSurface[i])){
  target.drawImage(surface,0,0,w/scale,h/scale)
  return
 }
 lastSurface=null
 if(!frame||surface.width!==w||surface.height!==h){
  surface.width=w;surface.height=h
  frame=surfaceCtx.createImageData(w,h);depth=new Float64Array(w*h);glassDepth=null
 }
 let glass=null
 frame.data.fill(0);depth.fill(Infinity)
 // The chassis guide belongs behind the model regardless of camera angle.
 for(const guide of [true,false]){
  let drawn=false
  for(const [color,face,key,uv,mapKey] of geometry){
   if((key==='Chassis')!==guide)continue
   drawn=true
   const p=face.map(v=>proj(poses[key]?poses[key](v):v))
   const [u,v,w]=p,dx=v[0]-u[0],dy=v[1]-u[1],dz=v[2]-u[2],ex=w[0]-u[0],ey=w[1]-u[1],ez=w[2]-u[2]
   const nx=(dy*ez-dz*ey)*s,ny=(dz*ex-dx*ez)*s,nz=dx*ey-dy*ex
   const light=.68+.29*Math.abs((.25*nx+.91*ny+.3*nz)/(Math.hypot(nx,ny,nz)||1))
   const rgb=color==='preview-glass'?0x83b9ca:parseInt(color.slice(1),16)
   const shaded=((rgb>>16)*light<<16)|(((rgb>>8)&255)*light<<8)|((rgb&255)*light|0)
   const pane=color==='preview-glass'?(glass??=(glassDepth??=new Float64Array(depth.length)).fill(Infinity)):null
   for(let i=2;i<p.length;i++)triangle(u,p[i-1],p[i],shaded,scale,uv,light,viewportMaps[mapKey],pane)
  }
  if(guide&&drawn)depth.fill(Infinity)
 }
 // Tint once, even for double-sided or overlapping windows. Opaque depth wins in front.
 if(glass){
  const pixels=frame.data
  for(let i=0;i<glass.length;i++)if(glass[i]<depth[i]){
   const j=i*4,opaque=pixels[j+3],f=opaque ? .72 : 0
   pixels[j]=pixels[j]*f+131*(1-f);pixels[j+1]=pixels[j+1]*f+185*(1-f);pixels[j+2]=pixels[j+2]*f+202*(1-f)
   pixels[j+3]=opaque||94
  }
 }
 surfaceCtx.putImageData(frame,0,0)
 lastSurface=key
 target.drawImage(surface,0,0,w/scale,h/scale)
}
function draw(interactive=false){
// ResizeObserver and requestAnimationFrame pass non-boolean callback arguments.
const fast=interactive===true
if(!fast)viewportMotion.cancel()
syncCamera()
let W=canvas.clientWidth,H=canvas.clientHeight
if(!W||!H)return
let D=Math.min(2,devicePixelRatio),s=Math.min(W/730,H/520)*zoom
const cw=Math.floor(W*D),ch=Math.floor(H*D)
if(canvas.width!==cw||canvas.height!==ch){canvas.width=cw;canvas.height=ch}
ctx.setTransform(D,0,0,D,0,0);ctx.clearRect(0,0,W,H);ctx.globalAlpha=1;ctx.setLineDash([])
if(tab===1&&seatActive)return drawSeat(W,H)
let a=Math.cos(yaw),b=Math.sin(yaw),e=Math.sin(pitch),d=Math.cos(pitch)
const [cx,cy,cz]=socketOrbit?.center||[-30,0,98]
function proj([x,y,z]){x-=cx;y-=cy;z-=cz;let t=x*b+y*a;return [W/2+panX+viewSign()*s*(x*a-y*b),H*.52+panY-s*(z*d+t*e),t*d-z*e]}
function path(ps,fill,edge){ctx.beginPath();ps.forEach(([x,y])=>ctx.lineTo(x,y));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill()}if(edge){ctx.strokeStyle=edge;ctx.stroke()}}
ctx.lineWidth=.65
if(gridVisible)for(let i=-1200;i<=1200;i+=50)for(let f of [[[i,-1200,0],[i,1200,0]],[[-1200,i,0],[1200,i,0]]])path(f.map(proj),null,i%250?'#ffffff0d':'#ffffff20')
let shadow=Array.from({length:48},(_,i)=>proj([Math.cos(i*Math.PI/24)*295-20,Math.sin(i*Math.PI/24)*142,0]));path(shadow,'#0004')
const poses=Object.fromEntries(Object.keys(motionSpec).map(k=>[k,hingeTransform(k)]))
if(assembledView()&&tireSpec)for(const marker of markers){
 const tire=marker[5]
 if(!tire)continue
 const [x,y,z]=tire.center,theta=tire.yaw*Math.PI/180,c=Math.cos(theta),d=Math.sin(theta),dz=z-tireSpec.rest
 if(tire.key.endsWith('L'))poses['PreviewAxle'+tire.key[0]]=([a,b,h])=>[a,b,h+dz]
 poses['Preview'+tire.key]=([a,b,h])=>[x+c*(a-x)-d*(b-y),y+d*(a-x)+c*(b-y),h+dz]
}
scheduleHighlight()
const geometry=socketGeometry(highlight||scene)
if(!wire)solid(W,H,s,proj,poses,geometry,ctx,fast)
else for(const [,face,key] of socketGeometry(scene))path(face.map(v=>proj(poses[key]?poses[key](v):v)),null,'#a0c4cd99')
if(typeof trace!=='undefined'&&trace){
 drawOutline(proj,path)
}else if(typeof bodyCache!=='undefined'&&bodyCache){bodyCache=null;cutFaces=[];sampled.clear()}
$('.hint').textContent=trace?'Right drag to orbit | Shift drag to pan | Wheel to zoom':(tab===2||tab===5)?'Drag axis to move | Shift: size | Ctrl: rotate':tab===1?'Drag to orbit | Drag a marker or axis to move it':'Drag to orbit | Shift drag to pan | Wheel to zoom'
drawCollision(proj,path,poses)
drawContacts(proj)
if(tab===1){
 if(fitView)drawFitView(proj,s)
 else drawItemPreview(proj)
}
projected=markers.map(([v,dim,selected,rotation,radius,tire],i)=>{
 if(markers[i].hidden)return [NaN,NaN]
 let [x,y]=proj(v),col=selected?'#ffb552':'#67d8c7'
 if(radius){
  const angle=(tire?.yaw||0)*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle)
  if(tire?.contact.length){
   col='#ff674d'
   for(const tri of tire.contact)path(tri.map(proj),'#ff674d35','#ff674dbb')
  }
  ctx.save();ctx.setLineDash([4,3]);ctx.lineWidth=tire?.contact.length?2:1.2
  const rings=(tire?[-tire.half,tire.half]:[0]).map(h=>{
   const ring=Array.from({length:49},(_,i)=>{
    const a=i*Math.PI/24,u=radius*Math.cos(a)
    return proj([v[0]+c*u-s*h,v[1]+s*u+c*h,v[2]+radius*Math.sin(a)])
   })
   path(ring,null,col)
   return ring
  })
  ctx.setLineDash([])
  if(tire)for(let i=0;i<48;i+=6)path([rings[0][i],rings[1][i]],null,col)
  ctx.restore()
 }
 if(dim){let points=Array.from({length:8},(_,i)=>proj(boxVertex(v,dim,i,rotation)));for(let i=0;i<8;i++)for(let j of [1,2,4])if(!(i&j))path([points[i],points[i+j]],null,col)}
 ctx.fillStyle=col;ctx.beginPath();ctx.arc(x,y,selected?6:3,0,7);ctx.fill();return [x,y]})
drawAxes(proj)
}
let drag
canvas.onwheel=e=>{e.preventDefault();if(tab===1&&seatActive)return;zoom=Math.max(.3,Math.min(socketOrbit?64:6,zoom*Math.exp(-e.deltaY*.001)));viewportMotion.queue()}
document.querySelectorAll('[data-view]').forEach(el=>el.onclick=()=>{if(tab===1&&seatActive)socketCamera('orbit');panX=panY=0;[yaw,pitch]=({iso:[-.62,.33],side:[0,0],front:[-Math.PI/2,0],top:[0,Math.PI/2]})[el.dataset.view];if(!socketOrbit)zoom=1;draw()})
$('#invertView').onclick=()=>{viewInverted=!viewInverted;draw()}
$('#wire').onclick=e=>{wire=!wire;e.currentTarget.classList.toggle('active',wire);draw()}
scene=reference();window.addEventListener('DOMContentLoaded',()=>new ResizeObserver(draw).observe(canvas))
