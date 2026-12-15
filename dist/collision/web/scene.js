import * as T from './vendor/three.module.min.js';
import {ConvexGeometry} from './vendor/ConvexGeometry.js';
import {pickup} from './model.js';
const V=T.Vector3, colors=[0xff766e,0x70e1ac,0x73afff];
const axes=[new V(1,0,0),new V(0,1,0),new V(0,0,1)];
const rad=Math.PI/180;
function rotation([p,y,r]){
  return new T.Quaternion().setFromEuler(new T.Euler(-r*rad,-p*rad,y*rad,'ZYX'));
}
function dispose(group){
  group.traverse(o=>{o.geometry?.dispose();o.material?.dispose()});group.clear();
}
export function scene(host,api){
  const root=host.getRootNode();
  const renderer=new T.WebGLRenderer({alpha:true,antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));host.append(renderer.domElement);
  const camera=new T.OrthographicCamera(-1,1,1,-1,.1,100000);
  camera.up.set(0,0,1);
  const world=new T.Scene(),linked=new T.Group(),collisions=new T.Group(),model=new T.Group(),handles=new T.Group();
  const grid=new T.GridHelper(8000,160,0x65778b,0x536477);
  grid.rotation.x=Math.PI/2;grid.material.transparent=true;grid.material.opacity=.32;grid.material.depthWrite=false;
  const light=new T.DirectionalLight(0xfff5e1,2.1);light.position.set(3,-4,7);
  const rim=new T.DirectionalLight(0xcce1ff,1.1);rim.position.set(-4,3,4);
  world.add(linked,model,collisions,handles,grid,light,rim,new T.HemisphereLight(0xe1eeff,0x837b75,1.65));
  const target=new V(),ray=new T.Raycaster(),bounds=new T.Box3(),picks=[],grips=[];
  let yaw=-0.98,pitch=.41,zoom=1,width=1,height=1,drag=null,scheduled=false;
  const display={linked:true,model:true,wire:false,grid:true,all:true,disabled:false,opacity:80};
  function render(){
    if(scheduled)return;scheduled=true;requestAnimationFrame(()=>{
      scheduled=false;renderer.render(world,camera);
      const c=new V(0,0,0).project(camera);
      root.querySelector('#axis').innerHTML='<svg width="80" height="80">'+axes.map((v,i)=>{
        const p=v.clone().project(camera),x=(p.x-c.x)*width/zoom*24,y=-(p.y-c.y)*height/zoom*24;
        const col='#'+colors[i].toString(16);
        if(Math.hypot(x,y)<7)return '';
        return '<path stroke="'+col+'" stroke-width="2" d="M40 40l'+x/2+' '+y/2+'"/><text fill="'+col+'" font-size="11" font-weight="bold" x="'+(37+x*.69)+'" y="'+(44+y*.69)+'">'+'XYZ'[i]+'</text>';
      }).join('')+'</svg>';
    });
  }
  function placeGrip(h){
    h.scale.setScalar(9/zoom);
    const offset=h.userData.offset;
    if(offset){
      const screen=offset.clone().applyQuaternion(camera.quaternion.clone().invert());
      h.visible=Math.hypot(screen.x,screen.y)*zoom>=10;
    }
  }
  function update(){
    const cp=Math.cos(pitch);
    camera.position.set(cp*Math.cos(yaw),cp*Math.sin(yaw),Math.sin(pitch)).multiplyScalar(40000).add(target);
    camera.lookAt(target);camera.left=-width/2;camera.right=width/2;camera.top=height/2;camera.bottom=-height/2;
    camera.zoom=zoom;camera.updateProjectionMatrix();camera.updateMatrixWorld();
    if(triangle)triangleGuide();
    for(const h of grips)placeGrip(h);
    render();
  }
  function fit(){
    bounds.setFromObject(model);
    if(bounds.isEmpty())bounds.setFromObject(collisions);
    if(bounds.isEmpty())bounds.set(new V(-200,-90,0),new V(200,90,180));
    bounds.getCenter(target);grid.position.z=bounds.min.z-1;
    const size=bounds.getSize(new V());zoom=Math.min(width*.81/Math.max(size.x,size.y,1),height*.67/Math.max(size.z,size.length()*.6,1));
    update();
  }
  const angles=root.getElementById('angles');
  const triangleButton=root.getElementById('drawTriangle');
  const outline=document.createElementNS('http://www.w3.org/2000/svg','svg');
  outline.setAttribute('class','triangleGuide');host.append(outline);
  let triangle=null;
  function triangleGuide(cursor){
    if(!triangle)return;
    const pts=triangle.points.map(p=>[...p]);
    if(cursor)pts.push(cursor);
    const pixels=pts.map(([x,z])=>{
      const pt=new V(x,0,z).project(camera);
      return [(1+pt.x)*width/2,(1-pt.y)*height/2];
    });
    outline.innerHTML='<polygon points="'+pixels.map(p=>p.join(',')).join(' ')+'" stroke="#ff675a" stroke-width="2" fill="#ff675a33"/>'+
      pixels.map(([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="4" fill="#ffbc71"/>').join('');
  }
  function armTriangle(options){
    look('side');angles.hidden=true;triangle={points:[],...options};
    triangleButton.classList.add('on');host.style.cursor='crosshair';host.focus();
  }
  function disarm(){
    triangle=null;outline.replaceChildren();triangleButton.classList.remove('on');
    angles.hidden=!canAngle();host.style.cursor='grab';
  }
  function canAngle(){
    const s=api.parts()[api.selected()];
    return s?.kind==='Box'&&!s.locked&&!triangle;
  }
  function look(which){
    disarm();
    [yaw,pitch]=({orbit:[-0.98,.41],side:[-Math.PI/2,0],front:[0,0],top:[-Math.PI/2,Math.PI/2-.00001]})[which];
    root.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('on',b.dataset.view===which));update();
  }
  function settings(){
    linked.visible=display.linked&&display.all;
    grid.visible=display.grid; model.visible=display.model;
    model.traverse(o=>{if(o.isMesh){o.material.wireframe=display.wire;o.material.opacity=display.opacity/100;o.material.transparent=display.opacity<100;o.material.needsUpdate=true}});
    redraw();
  }
  function load(data){
    dispose(model);dispose(linked);
    for(const box of data.linked||[]){
      const geometry=box.kind==='Convex'?new ConvexGeometry(box.vertices.map(v=>new V(...v))).scale(...box.scale):new T.BoxGeometry(...box.size);
      const lines=new T.LineSegments(new T.EdgesGeometry(geometry),new T.LineBasicMaterial({color:0x7abfff,transparent:true,opacity:.68,depthTest:false,depthWrite:false}));
      geometry.dispose();
      lines.position.fromArray(box.center);lines.quaternion.copy(rotation(box.rotation));linked.add(lines);
    }
    if(data.demo)model.add(pickup());
    else if(data.vertices.length){
      const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(data.vertices.flat(),3));geo.setIndex(data.triangles.flat());
      geo.computeVertexNormals();
      const normal=geo.attributes.normal, colors=[];
      const palette=[0xdc8858,0xa872bb,0x599fcb,0xe0ae65,0x73bdac,0x8090a3].map(c=>new T.Color(c));
      for(let i=0;i<normal.count;i++){
        const n=[normal.getX(i),normal.getY(i),normal.getZ(i)],a=n.map(Math.abs),j=a.indexOf(Math.max(...a));
        colors.push(...palette[j*2+(n[j]<0?1:0)].toArray());
      }
      geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
      model.add(new T.Mesh(geo,new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,flatShading:true})));
    }
    display.opacity=data.demo?100:35;display.model=true;display.all=true;display.wire=false;settings();look('orbit');fit();
  }
  function redraw(onlySelected=false){
    if(onlySelected){
      const old=collisions.children.find(group=>group.userData.index===api.selected());
      if(old){dispose(old);collisions.remove(old)}
      const idx=picks.findIndex(item=>item.userData.index===api.selected());
      if(idx!==-1)picks.splice(idx,1);
    }else{
      dispose(collisions);picks.length=0;
    }
    angles.hidden=!canAngle();
    dispose(handles);grips.length=0;
    api.parts().forEach((s,i)=>{
      const selected=i===api.selected();
      if(onlySelected&&!selected)return;
      if(!selected&&(!display.all||s.locked||(!display.disabled&&s.mode==='NoCollision')))return;
      let geo;
      if(s.kind==='Box')geo=new T.BoxGeometry(...s.size);
      else if(s.kind==='Sphere')geo=new T.SphereGeometry(s.Radius,16,10);
      else if(s.kind==='Capsule')geo=new T.CapsuleGeometry(s.Radius,s.Length,5,14).rotateX(Math.PI/2);
      else if(s.vertices.length>=4)geo=new ConvexGeometry(s.vertices.map(v=>new V(...v))).scale(...s.scale);
      else return;
      const col=selected?0xffc15c:s.mode==='NoCollision'?0x87909b:0x7ef3d1;
      const group=new T.Group();group.userData.index=i;group.position.fromArray(s.center);group.quaternion.copy(rotation(s.rotation));collisions.add(group);
      const mesh=new T.Mesh(geo,new T.MeshBasicMaterial({color:col,transparent:true,opacity:selected&&!s.locked?.13:0,side:T.DoubleSide,depthWrite:false,depthTest:false}));
      group.add(mesh);mesh.userData.index=i;
      if(!s.locked)picks.push(mesh);
      const edge=new T.LineSegments(new T.EdgesGeometry(geo,1),new T.LineBasicMaterial({color:col,transparent:true,opacity:selected?1:.70,depthTest:false,depthWrite:false}));
      edge.renderOrder=selected?6:4;group.add(edge);
      if(selected&&!s.locked){
        geo.computeBoundingBox();const center=geo.boundingBox.getCenter(new V()),size=geo.boundingBox.getSize(new V());
        axes.forEach((v,k)=>{
          for(const sign of [-1,1]){
            const h=new T.Mesh(s.kind==='Box'?new T.SphereGeometry(.62,12,8):new T.BoxGeometry(1,1,1),new T.MeshBasicMaterial({color:colors[k],depthTest:false,transparent:true}));
            h.position.copy(center).addScaledVector(v,size.getComponent(k)*.5*sign).applyQuaternion(group.quaternion).add(group.position);
            h.userData={axis:k,sign};
            if(s.kind==='Box')h.userData.offset=h.position.clone().sub(group.position);
            h.renderOrder=10;placeGrip(h);grips.push(h);handles.add(h);
          }
        });
      }
    });
    world.updateMatrixWorld(true);render();
  }
  function focus(){
    const s=api.parts()[api.selected()];if(!s)return;
    target.fromArray(s.center);
    if(s.kind==='Convex'&&s.vertices.length){
      const local=new T.Box3().setFromPoints(s.vertices.map(v=>new V(...v))).getCenter(new V());
      target.add(local.multiply(new V(...s.scale)).applyQuaternion(rotation(s.rotation)));
    }
    update();
  }
  function cast(e){
    const rect=host.getBoundingClientRect();
    ray.setFromCamera(new T.Vector2(2*(e.clientX-rect.left)/width-1,1-2*(e.clientY-rect.top)/height),camera);
    const handle=ray.intersectObjects(grips.filter(h=>h.visible),false)[0]?.object;
    const hits=ray.intersectObjects(picks,false);
    const part=(hits.find(hit=>hit.object.userData.index===api.selected())||hits[0])?.object.userData.index;
    return {handle,part,point:ray.ray.intersectPlane(new T.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new V()),target),new V()).toArray()};
  }
  function delta(x,y){
    return new V(x/zoom,-y/zoom,0).applyQuaternion(camera.quaternion);
  }
  function axisMotion(v,x,y){
    const u=v.clone().applyQuaternion(camera.quaternion.clone().invert());
    const length=Math.hypot(u.x,u.y);
    return {amount:(x*u.x-y*u.y)/(zoom*Math.max(.05,length**2)),score:length<.18?-1:Math.abs(x*u.x-y*u.y)/length};
  }
  host.onpointerdown=e=>{
    if(e.button>2||drag||api.busy())return;
    if(triangle&&e.button===0){
      const [x,,z]=cast(e).point;
      triangle.points.push([x,z]);
      triangleGuide();
      if(triangle.points.length===3){
        const input=triangle;
        disarm();api.triangle(input);
      }
      return;
    }
    const angle=e.target.dataset.angle;
    host.focus();host.setPointerCapture(e.pointerId);
    const {handle,part,point}=cast(e),kind=e.button!==0?'pan':angle!=null?'angle':handle?'resize':part!=null?'move':'orbit';
    if(kind==='move'&&part!==api.selected())api.select(part);
    drag={x:e.clientX,y:e.clientY,kind,angle:Number(angle),ctrl:e.ctrlKey,point,part,handle:handle?.userData,yaw,pitch,target:target.clone(),original:structuredClone(api.parts()[api.selected()]),before:api.parts().slice()};
  };
  host.oncontextmenu=e=>e.preventDefault();
  host.onpointermove=e=>{
    if(!drag){
      if(triangle){
        const [x,,z]=cast(e).point;triangleGuide([x,z]);return;
      }

      const {handle,part}=cast(e);host.style.cursor=handle?'nwse-resize':part!=null?'move':'grab';return;
    }
    const d=drag,x=e.clientX-d.x,y=e.clientY-d.y;
    if(!d.moved&&Math.hypot(x,y)<3)return;d.moved=true;
    if(d.kind==='orbit'){
      yaw=d.yaw-x*.008;pitch=Math.max(-1.56,Math.min(1.56,d.pitch+y*.008));
      root.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('on',b.dataset.view==='orbit'));update();return;
    }
    if(d.kind==='pan'){target.copy(d.target).sub(delta(x,y));update();return}
    const s=structuredClone(d.original);
    if(d.kind==='move'){
      let move=delta(x,y);
      if(e.shiftKey){
        const values=axes.map(v=>axisMotion(v,x,y));
        d.lock??=values.map(v=>v.score).indexOf(Math.max(...values.map(v=>v.score)));
        move=axes[d.lock].clone().multiplyScalar(values[d.lock].amount);
      }else d.lock=null;
      s.center=new V(...s.center).add(move).toArray();
    }else if(d.kind==='angle'){
      const value=s.rotation[d.angle]+x*.5;
      s.rotation[d.angle]=e.shiftKey?5*Math.round(value/5):value;
    }else if(s.kind==='Box'&&!d.ctrl){
      const {axis:k,sign}=d.handle,q=rotation(s.rotation);
      const old=axes[k].clone().applyQuaternion(q).multiplyScalar(sign*s.size[k]);
      const tip=old.clone().add(delta(x,y)).applyQuaternion(camera.quaternion.clone().invert());
      const length=Math.hypot(tip.x,tip.y);
      if(length<.1)return;
      if(e.shiftKey){
        const a=Math.round(Math.atan2(tip.y,tip.x)/(5*rad))*5*rad;
        tip.set(length*Math.cos(a),length*Math.sin(a),tip.z);
      }
      tip.applyQuaternion(camera.quaternion);
      s.center=new V(...s.center).addScaledVector(tip,.5).addScaledVector(old,-.5).toArray();
      s.size[k]=tip.length();
      q.premultiply(new T.Quaternion().setFromUnitVectors(old.normalize(),tip.normalize()));
      const a=new T.Euler().setFromQuaternion(q,'ZYX');
      s.rotation=[-a.y/rad,a.z/rad,-a.x/rad];
    }else{
      const {axis:k,sign}=d.handle;
      const v=axes[k].clone().applyQuaternion(rotation(s.rotation));
      const {amount,score}=axisMotion(v,x,y);if(score<0)return;
      const step=amount*sign;
      if(s.kind==='Box'){
        const ratio=Math.max(.01,1+2*step/s.size[k]);
        s.size=s.size.map((n,j)=>Math.max(.1,n*(k===j||e.shiftKey?ratio:1)));
      }else if(s.kind==='Convex'){
        const bb=new T.Box3().setFromPoints(s.vertices.map(v=>new V(...v)));
        const size=bb.getSize(new V()).getComponent(k)*s.scale[k],old=new V(...s.scale);
        s.scale=s.scale.map((n,j)=>Math.max(.001,n*(k===j||e.shiftKey?Math.max(.01,1+2*step/Math.max(.01,size)):1)));
        const offset=bb.getCenter(new V()).multiply(old.sub(new V(...s.scale))).applyQuaternion(rotation(s.rotation));
        s.center=offset.add(new V(...s.center)).toArray();
      }else if(s.kind==='Capsule'&&e.shiftKey){
        const ratio=Math.max(.01,1+step/(s.Radius+(k===2?s.Length/2:0)));s.Radius*=ratio;s.Length*=ratio;
      }else if(s.kind==='Capsule'&&k===2)s.Length=Math.max(.1,s.Length+2*step);
      else s.Radius=Math.max(.1,s.Radius+step);
    }
    api.live(s);
    if(d.kind==='move'){
      const group=collisions.children.find(o=>o.userData.index===api.selected());
      const offset=new V(...s.center).sub(group.position);
      for(const h of grips)h.position.add(offset);
      group.position.fromArray(s.center);group.updateMatrixWorld();handles.updateMatrixWorld();render();
    }else redraw(true);
  };
  function finish(e,cancel=false){
    if(!drag)return;
    const d=drag;drag=null;
    if(['move','resize','angle'].includes(d.kind)){
      if(d.moved)api.finish(d.before,cancel);
      else if(!cancel)focus();
    }else if(!cancel&&!d.moved&&e.button===2)api.context(e,d.part,d.point);
    if(e.pointerId>=0&&host.hasPointerCapture(e.pointerId))host.releasePointerCapture(e.pointerId);
  }
  host.onpointerup=e=>finish(e);host.onpointercancel=e=>finish(e,true);
  host.onwheel=e=>{
    e.preventDefault();if(drag)return;
    const before=cast(e).point;zoom=Math.min(80,Math.max(.005,zoom*Math.exp(-e.deltaY*.001)));update();
    target.add(new V(...before).sub(new V(...cast(e).point)));update();
  };
  new ResizeObserver(()=>{
    if(!host.clientWidth||!host.clientHeight)return;
    const first=width===1;width=host.clientWidth;height=host.clientHeight;
    renderer.setSize(width,height,false);if(first)fit();else update();
  }).observe(host);
  return {load,redraw,fit,focus,look,armTriangle,display,settings,center:()=>target.toArray(),dragging:()=>!!drag,cancel:()=>{disarm();finish({pointerId:-1},true)}};
}
