import * as T from 'three';import {RoundedBoxGeometry as RB} from 'three/addons/geometries/RoundedBoxGeometry.js';
export const M=(c,r=.55,m=0,o={})=>new T.MeshStandardMaterial({color:c,roughness:r,metalness:m,...o});
export const INK=M(0x17211d,.5),WH=M(0xf6f6f2,.5),CH=M(0xd5dad8,.22,.85),RUB=M(0x20241f,.85),GOLD=M(0xffbe2e,.28,.12,{emissive:0x6b4200,emissiveIntensity:.35}),RED=M(0xd8352b,.32,.1),GL=M(0x223038,.12,.4),SKY=M(0x2f7fc4,.4),GRN=M(0x1f9a5b,.6);
export const me=(g,m,x=0,y=0,z=0,p)=>{const o=new T.Mesh(g,m);o.position.set(x,y,z);o.castShadow=o.receiveShadow=true;p&&p.add(o);return o};
export const bx=(w,h,d,m,x,y,z,p,r=.04)=>me(new RB(w,h,d,3,Math.min(r,w/2.1,h/2.1,d/2.1)),m,x,y,z,p);
export const cy=(a,b,h,m,x,y,z,p,s=36)=>me(new T.CylinderGeometry(a,b,h,s),m,x,y,z,p);
const ext=(pts,d,bev,m,p,crv=true)=>{const s=new T.Shape();if(crv){s.moveTo(...pts[0]);for(const q of pts.slice(1))q.length==2?s.lineTo(...q):q.length==4?s.quadraticCurveTo(...q):s.bezierCurveTo(...q)}const g=new T.ExtrudeGeometry(s,{depth:d-2*bev,bevelEnabled:true,bevelSize:bev,bevelThickness:bev,bevelSegments:6,curveSegments:24});g.translate(0,0,-(d-2*bev)/2);return me(g,m,0,0,0,p)};
const tube=(pts,r,m,p,n=40)=>me(new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(a=>new T.Vector3(...a))),n,r,12),m,0,0,0,p);
export function shoe(){const g=new T.Group();
 ext([[-1.55,.18],[1.45,.18],[1.85,.2,1.82,.42],[1.78,.52,1.6,.5],[-1.5,.5],[-1.72,.48,-1.68,.3],[-1.65,.18,-1.55,.18]],1.12,.1,WH,g);ext([[-1.5,.1],[1.45,.1],[1.7,.12,1.74,.24],[-1.62,.24],[-1.6,.1,-1.5,.1]],1.1,.05,RED,g);
 ext([[-1.5,.5],[1.62,.5],[1.8,.82,1.3,.95],[.85,1.03,.45,1.4],[.2,1.62,-.05,1.78],[-.2,1.84,-.34,1.72],[-.75,1.42,-1.18,1.62],[-1.38,1.78,-1.55,1.66],[-1.62,1.2,-1.5,.5]],.86,.14,SKY,g);
 ext([[1.32,.5],[1.68,.5],[1.8,.74,1.5,.84],[1.3,.8,1.32,.5]],.92,.14,WH,g);ext([[-1.5,.5],[-1.2,.5],[-1.2,.95,-1.48,1.05],[-1.5,.5]],.92,.14,WH,g);
 for(let i=0;i<5;i++){const x=.98-i*.215,y=1.06+i*.185;const l=bx(.1,.075,.74,WH,x,y,0,g,.03);l.rotation.z=-.7;const m=bx(.09,.06,.62,WH,x-.1,y+.085,0,g,.03);m.rotation.set(0,.32*(i%2?1:-1),-.7)}
 const op=me(new T.SphereGeometry(.5,28,18),INK,-.72,1.6,0,g);op.scale.set(1.02,.3,.72);op.rotation.z=.04;const hl=me(new T.TorusGeometry(.5,.07,12,36),WH,-.72,1.62,0,g);hl.rotation.x=Math.PI/2;hl.scale.set(1.05,.76,1);
 for(const z of[-.45,.45]){const q=tube([[-.7,.75,z],[-.1,.68,z*1.02],[.35,.95,z],[.62,1.08,z*.8]],.06,GOLD,g)}
 return g}
const wheel=(r,w,g,x,y,z)=>{const k=new T.Group();k.position.set(x,y,z);const t=me(new T.TorusGeometry(r-w*.45,w*.52,16,40),RUB,0,0,0,k);const d=cy(r*.62,r*.62,w*.8,CH,0,0,0,k);d.rotation.x=Math.PI/2;for(let i=0;i<5;i++){const s=bx(r*.16,r*1.1,w*.9,WH,0,0,0,k,.02);s.rotation.z=i*Math.PI/5}g.add(k);return k};
export function car(col=0xc9302c){const g=new T.Group(),B=M(col,.25,.25);
 ext([[-1.95,.42],[-1.98,.85],[-1.95,1.02,-1.55,1.08],[-.95,1.12],[1.0,1.02],[1.75,.95,1.92,.74],[1.98,.5,1.9,.4],[-1.95,.42]],1.5,.14,B,g);
 ext([[-1.38,1.05],[-.92,1.55,-.5,1.62],[.1,1.66,.35,1.56],[.95,1.02],[-1.38,1.05]],1.22,.12,GL,g);ext([[-.88,1.52],[-.5,1.62],[.1,1.65],[.36,1.55],[.25,1.6],[-.5,1.7],[-.88,1.52]],1.2,.09,B,g);
 for(const z of[-.655,.655]){const p=bx(.09,.6,.05,B,-.18,1.34,z,g,.02);bx(1.7,.05,.03,CH,0,.98,z*1.17,g,.01);bx(.22,.05,.05,CH,-.35,.9,z*1.19,g,.02);bx(.22,.05,.05,CH,.55,.9,z*1.19,g,.02);const h=me(new T.SphereGeometry(.15,20,14),M(0xfff6d0,.1,.1,{emissive:0xfff0b0,emissiveIntensity:.6}),1.88,.78,z*.82,g);h.scale.set(.5,.7,1.4);bx(.08,.14,.34,M(0xff3b30,.3,0,{emissive:0x900000}),-2.02,.86,z*.8,g,.03)}
 bx(.06,.16,.6,INK,2.02,.62,0,g,.02);g.w=[];for(const x of[-1.2,1.22])for(const z of[-.72,.72])g.w.push(wheel(.42,.28,g,x,.42,z));return g}
export function milk(cv){const g=new T.Group(),cg=new T.Group();g.add(cg);g.cg=cg;const F=new T.MeshStandardMaterial({map:cv,roughness:.5});const c=me(new T.BoxGeometry(1.25,1.75,1.25),[M(0x1d6fb8),M(0x1d6fb8),WH,WH,F,F],0,.88,0,cg);
 const s=new T.Shape();s.moveTo(-.625,0);s.lineTo(.625,0);s.lineTo(.1,.55);s.lineTo(-.1,.55);const r=new T.ExtrudeGeometry(s,{depth:1.25,bevelEnabled:false});r.translate(0,0,-.625);me(r,WH,0,1.755,0,cg);bx(.2,.28,1.25,M(0x1d6fb8),0,2.4,0,cg,.03);
 const gl=new T.Group();gl.position.set(1.45,0,.45);cy(.42,.34,1.15,M(0xe8f6ff,.05,0,{transparent:true,opacity:.33}),0,.58,0,gl);g.fill=cy(.38,.31,.95,WH,0,.5,0,gl);g.add(gl);g.st=cy(.055,.075,1.55,WH,1.45,.95,.45,g);g.st.geometry.translate(0,-.775,0);g.st.position.y=1.85;return g}
export function med(cv){const g=new T.Group();cy(.62,.62,1.5,M(0xc9641a,.15,0,{transparent:true,opacity:.86}),0,.78,0,g);me(new T.CylinderGeometry(.635,.635,.8,48,1,true),new T.MeshStandardMaterial({map:cv,roughness:.6}),0,.76,0,g).rotation.y=-1.42;cy(.66,.66,.36,WH,0,1.72,0,g);for(let i=0;i<24;i++){const a=i/24*6.283;bx(.05,.3,.05,WH,Math.cos(a)*.66,1.72,Math.sin(a)*.66,g,.02)}
 g.caps=[];const R=[[1.1,.5],[1.55,.1],[.95,1.0],[1.6,.75],[-1.15,.6],[-1.5,.15],[-.95,1.05],[.35,1.15],[-.3,1.25],[1.3,1.2],[-1.45,1.0],[1.32,.32,.33],[-1.28,.4,.33],[.65,1.12,.33],[1.25,.8,.33]];
 R.forEach(([x,z,y=0],i)=>{const k=new T.Group(),r=.15,m=[M([0xd8352b,0x1f9a5b,0x2f7fc4,0xf0b02e][i%4],.25),WH];for(const s of[0,1]){const h=new T.CapsuleGeometry(r-(s?.004:0),.3,8,20);const o=me(h,m[s],0,0,0,k);o.scale.y=.56;o.position.y=s?.13:-.13}k.rotation.set(Math.PI/2,0,i*1.7);k.position.set(x,.15+y*.85,z);k.y0=k.position.y;g.add(k);g.caps.push(k)});return g}
export function bike(){const g=new T.Group();g.w=[];
 for(const x of[-1.35,1.4]){const k=new T.Group();k.position.set(x,.62,0);me(new T.TorusGeometry(.53,.095,16,56),RUB,0,0,0,k);me(new T.TorusGeometry(.44,.035,12,48),CH,0,0,0,k);const h=cy(.11,.11,.26,CH,0,0,0,k);h.rotation.x=Math.PI/2;for(let i=0;i<9;i++){const s=cy(.012,.012,.9,CH,0,0,(i%2-.5)*.07,k,6);s.rotation.z=i*Math.PI/9}g.add(k);g.w.push(k);
  const f=me(new T.TorusGeometry(.68,.05,10,30,x<0?2.3:1.7),x<0?RED:CH,x,.62,0,g);f.scale.z=3.2;f.rotation.z=x<0?.75:.75}
 for(const z of[-.17,.17]){tube([[1.4,.62,z],[1.12,1.25,z],[.95,1.72,z*.8]],.045,CH,g,8);tube([[-1.35,.62,z],[-.85,1.3,z*1.1]],.05,CH,g,8);tube([[-1.35,.62,z],[-.3,.5,z]],.04,INK,g,8)}
 tube([[.95,1.6,0],[.55,.85,0],[.2,.42,0],[-.4,.45,0]],.055,RED,g);tube([[.95,1.55,0],[.1,1.25,0],[-.9,1.25,0],[-1.55,1.35,0]],.05,INK,g);
 ext([[-.12,1.22],[.72,1.28],[.95,1.4,.78,1.62],[.45,1.82,.12,1.68],[-.2,1.52,-.12,1.22]],.46,.13,RED,g);for(const z of[-.235,.235])bx(.42,.05,.02,WH,.36,1.48,z,g,.01).rotation.z=.08;
 ext([[-1.55,1.36],[-.15,1.3],[-.08,1.5,-.25,1.5],[-1.2,1.52],[-1.7,1.58,-1.55,1.36]],.42,.08,INK,g);
 bx(.5,.36,.36,CH,.02,.66,0,g,.08);for(let i=0;i<5;i++)bx(.36,.03,.34,CH,.24,.86+i*.06,0,g,.01);cy(.18,.18,.42,CH,-.12,.62,0,g).rotation.x=Math.PI/2;
 tube([[.3,.75,.2],[.42,.42,.22],[-.2,.34,.25],[-1.0,.42,.28]],.045,CH,g);const ex=cy(.085,.075,1.1,CH,-1.25,.47,.29,g);ex.rotation.z=Math.PI/2-.08;
 const hl=me(new T.SphereGeometry(.2,24,18),CH,1.12,1.55,0,g);const ln=cy(.17,.17,.05,M(0xfff6d0,.1,0,{emissive:0xffe9a0,emissiveIntensity:1.2}),1.29,1.52,0,g);ln.rotation.z=Math.PI/2+.1;
 tube([[.72,1.98,-.5],[.86,1.93,-.3],[.95,1.78,0],[.86,1.93,.3],[.72,1.98,.5]],.035,CH,g);for(const z of[-.5,.5]){const q=cy(.055,.055,.26,INK,.7,1.98,z*1.05,g);q.rotation.x=Math.PI/2;cy(.012,.012,.38,CH,.82,2.13,z*.72,g,8);me(new T.SphereGeometry(.1,16,12),INK,.82,2.35,z*.72,g).scale.x=.35}
 bx(.1,.12,.2,M(0xff3b30,.3,0,{emissive:0xa00000}),-1.86,1.28,0,g,.03);return g}
export function bundle(cv){const g=new T.Group();const n=new T.MeshStandardMaterial({map:cv,roughness:.8}),e=M(0x8fc3a2,.9);me(new T.BoxGeometry(1.02,.2,.5),[e,e,n,n,e,e],0,.1,0,g);bx(.2,.212,.512,GOLD,0,.1,0,g,.01);return g}
export function mystery(c=0x123f31,edge=GOLD){const g=new T.Group();const b=M(c,.35);g.in=new T.Group();g.add(g.in);bx(1.7,1.7,1.7,b,0,.85,0,g.in,.08);for(const x of[-.85,.85])for(const y of[0,1.7])for(const z of[-.85,.85]){bx(.24,.24,.24,edge,x,y,z,g.in,.04)}
 for(const a of[-.85,.85])for(const d of[-.85,.85]){bx(1.6,.1,.1,edge,0,.85+a,d,g.in,.02);bx(.1,.1,1.6,edge,a,.85+d,0,g.in,.02);bx(.1,1.6,.1,edge,a,.85,d,g.in,.02)}return g}
