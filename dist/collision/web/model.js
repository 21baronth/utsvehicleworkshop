import * as T from './vendor/three.module.min.js';

export function part(kind,label,center,size=[50,50,50]){
  return {kind,label,center,size,rotation:[0,0,0],scale:[1,1,1],mode:'QueryAndPhysics',mass:true,Radius:25,Length:50,vertices:[],raw:''};
}
export const starter = [
  ['Cab', [27,0,133],[170,184,99]],
  ['Hood', [169,0,94],[118,181,44]],
  ['Chassis', [0,0,60],[461,173,48]],
  ['Truck bed', [-143,0,86],[165,182,15]],
  ['Left rail',[-143,-89,108],[169,8,42]],
  ['Right rail',[-143,89,108],[169,8,42]],
  ['Tailgate',[-225,0,107],[9,184,44]],
  ['Front bumper',[234,0,56],[17,193,22]],
  ['Rear bumper',[-237,0,57],[18,190,20]],
].map(args=>part('Box',...args));

// Original practice model, expressed in centimetres with Z up.
export function pickup(){
  const root=new T.Group();
  const paint=0xc96832, body=0xdf8042,trim=0x303840,metal=0x89979d,dark=0x20252b,glass=0x314d5b;
  function mesh(geo,color,x,y,z){
    const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,roughness:.78,flatShading:true,side:T.DoubleSide}));
    m.position.set(x,y,z);root.add(m);return m;
  }
  const box=(color,x,y,z,l,w,h)=>mesh(new T.BoxGeometry(l,w,h),color,x,y,z);
  function tire(c,x,y,z,r,w,n=24){
    const m=mesh(new T.CylinderGeometry(r,r,w,n),c,x,y,z);return m;
  }
  function section(profile,width,c,y=0){
    const s=new T.Shape(profile.map(p=>new T.Vector2(...p)));
    const g=new T.ExtrudeGeometry(s,{depth:width,bevelEnabled:false});
    g.rotateX(Math.PI/2);return mesh(g,c,0,y+width/2,0);
  }
  box(dark,0,0,49,452,143,24);
  box(paint,0,0,77,455,173,37);
  box(body,26,0,96,169,182,40);
  section([[-56,112],[112,112],[73,176],[62,181],[-47,181]],175,glass);
  section([[-51,176],[77,176],[69,184],[-46,184]],185,body);
  section([[108,87],[230,87],[230,109],[218,116],[108,118]],181,body);
  box(paint,171,0,118,104,135,3);
  box(trim,-143,0,94,161,166,5);
  for(let y=-72;y<=72;y+=16)box(0x495059,-143,y,97,155,6,2);
  box(paint,-224,0,108,9,182,43);
  box(trim,-230,0,116,3,28,6);
  for(const sign of [-1,1]){
    const y=sign*89;
    box(body,-143,y,108,170,10,43);box(trim,-143,y,130,172,12,3);
    box(trim,24,y,52,161,12,7);
    section([[-56,114],[-42,114],[-36,178],[-48,178]],7,paint,y);
    section([[98,114],[114,114],[76,178],[64,178]],7,body,y);
    box(paint,-6,y,146,8,6,62);
    box(body,29,y,114,160,7,5);
    box(trim,25,y,85,156,6,3);
    for(const x of [-42,5,97])box(trim,x,sign*91.4,84,1,1,54);
    for(const x of [17,-32])box(dark,x,sign*93,106,15,3,4);
    box(trim,87,sign*97,126,6,23,5);box(dark,84,sign*109,131,12,20,15);
    box(0xd53929,-228,sign*79,104,6,19,32);
    for(const x of [-151,154]){
      box(paint,x,y,86,96,13,21);
      for(const k of [-1,1])box(paint,x+k*43,y,67,16,14,35);
      tire(dark,x,sign*85,38,38,28);
      tire(0x161a1f,x,sign*99,38,31,3);
      tire(metal,x,sign*101,38,22,5,16);
      tire(trim,x,sign*104,38,14,4,12);
      tire(0xbac4c5,x,sign*107,38,7,4,8);
      for(let k=0;k<8;k++){
        const a=k*Math.PI/4;tire(0x343a41,x+17*Math.sin(a),sign*104,38+17*Math.cos(a),2.7,2,6);
      }
      for(let k=0;k<20;k++){
        const a=k*Math.PI/10;
        box(0x292e32,x+37*Math.sin(a),sign*86,38+37*Math.cos(a),8,28,3).rotation.y=a;
      }
    }
  }
  box(trim,230,0,89,6,174,34);
  for(let z=79;z<=102;z+=6)box(metal,234,0,z,4,99,2);
  for(const y of [-69,69]){
    box(0xf9e7b1,234,y,94,5,31,15);
    box(0xff9e37,234,y,81,5,31,6);
  }
  for(const x of [-237,234]){box(trim,x,0,58,17,192,21);box(metal,x,0,68,18,193,4)}
  return root;
}
