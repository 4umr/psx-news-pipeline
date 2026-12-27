import * as T from 'three';import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';import {TTFLoader} from 'three/addons/loaders/TTFLoader.js';import {Font} from 'three/addons/loaders/FontLoader.js';import {TextGeometry} from 'three/addons/geometries/TextGeometry.js';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import * as P from './props.js';const {M,me,bx,cy,GOLD,WH,INK,RED,GRN}=P,$=q=>document.getElementById(q);
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),E=x=>{x=cl(x);return 1-Math.pow(1-x,3)},IO=x=>{x=cl(x);return x*x*(3-2*x)},pop=(t,a,d=.42)=>{const x=cl((t-a)/d);if(x<=0)return 0;const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)},mix=(a,b,k)=>a+(b-a)*k,rnd=i=>{const x=Math.sin(i*127.1+3.7)*43758.5453;return x-Math.floor(x)};
const R=new T.WebGLRenderer({canvas:$('c'),antialias:true,preserveDrawingBuffer:true});R.setPixelRatio(1);R.setSize(1080,1920,false);R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;R.toneMapping=T.NoToneMapping;
const S=new T.Scene(),C=new T.PerspectiveCamera(30,9/16,.1,100);S.environment=new T.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;S.environmentIntensity=.55;
S.add(new T.HemisphereLight(0xffffff,0x7f9488,.55));const sun=new T.DirectionalLight(0xfff4e0,2.15);sun.position.set(-5,11,8);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.radius=6;sun.shadow.bias=-.0006;sun.shadow.normalBias=.03;Object.assign(sun.shadow.camera,{left:-7,right:7,top:10,bottom:-4});S.add(sun);const rim=new T.DirectionalLight(0xffffff,1.1);rim.position.set(6,5,-6);S.add(rim);
const floorM=new T.MeshStandardMaterial({color:0x14533f,roughness:1,envMapIntensity:.0});const fl=me(new T.CircleGeometry(60,48),floorM);fl.rotation.x=-Math.PI/2;fl.castShadow=false;S.add(fl);
const cv=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'));const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t};
const J=await(await fetch('time.json')).json(),L=J.lines,at=i=>L[i][0][1],w_=(i,k)=>L[i][k][1],END=J.dur+.55;
await Promise.all(['BC','LF','LX'].map(f=>document.fonts.load(`50px ${f}`)));
const font=new Font(await new TTFLoader().loadAsync('BarlowCondensed-ExtraBold.ttf'));
const T3=(s,size,m,dep=.35)=>{const g=new TextGeometry(s,{font,size,depth:dep,curveSegments:10,bevelEnabled:true,bevelSize:size*.018,bevelThickness:size*.03,bevelSegments:4});g.computeBoundingBox();const b=g.boundingBox;g.translate(-(b.max.x+b.min.x)/2,-b.min.y,-dep/2);return me(g,m)};
const noteT=cv(512,256,g=>{g.fillStyle='#3f9d68';g.fillRect(0,0,512,256);g.strokeStyle='#d8efdf';g.lineWidth=8;g.strokeRect(14,14,484,228);g.fillStyle='#2b7d50';g.beginPath();g.ellipse(256,128,90,84,0,0,7);g.fill();g.fillStyle='#e9f7ed';g.font='70px BC';g.textAlign='center';g.fillText('5000',90,90);g.fillText('5000',420,215)});
const milkT=cv(512,512,g=>{g.fillStyle='#fff';g.fillRect(0,0,512,512);g.fillStyle='#1d6fb8';g.fillRect(0,330,512,182);g.beginPath();g.ellipse(256,335,330,60,0,0,7);g.fill();g.fillStyle='#1d6fb8';g.font='170px BC';g.textAlign='center';g.fillText('DOODH',256,215);g.fillStyle='#fff';g.font='64px LX';g.fillText('1 litre',256,440)});
const medT=cv(1024,256,g=>{g.fillStyle='#fff';g.fillRect(0,0,1024,256);for(const x of[0,512]){g.fillStyle='#d8352b';g.fillRect(x+60,98,130,46);g.fillRect(x+102,56,46,130);g.fillStyle='#17211d';g.font='112px BC';g.textAlign='left';g.fillText('DAWA',x+225,160)}});
// ---- segments
const st=[0,at(3)-.1,at(6)-.12,at(8)-.12,at(11)-.12,at(14)-.12,at(17)-.1,at(19)-.06,at(22)-.12,at(25)-.12,at(29)-.12,at(31)-.12,END+1];
const BG=[0x1b4f7f,0x0f4635,0x1b4f7f,0x8a2a22,0x1a6bab,0xb8631f,0x0b1512,0x0f5a3e,0x123c30,0x14392f,0x0f4635,0x14553f].map(c=>new T.Color(c));
const G=st.slice(0,12).map(()=>{const g=new T.Group();S.add(g);return g});
const pod=(g,x,z,r=1.9,h=.42,c=0xf4f4ee)=>{cy(r,r,h,M(c,.6),x,h/2,z,g,72);cy(r+.03,r+.03,.09,GOLD,x,h-.13,z,g,72)};
const numeral=(g,s,c)=>{const o=T3(s,3.15,M(c,.45),.5);o.position.set(0,.02,-3.1);g.add(o);return o};
function stack(g,n,x,z,cols,ry=0){const a=new T.Group();a.position.set(x,0,z);a.rotation.y=ry;g.add(a);const b=[];for(let i=0;i<n;i++){const k=P.bundle(noteT);const c=i%cols;k.x0=(c-(cols-1)/2)*1.12;k.y0=Math.floor(i/cols)*.215;k.ry=(rnd(i)-.5)*.12;k.position.set(k.x0,k.y0,0);k.rotation.y=k.ry;a.add(k);b.push(k)}return b}
// n0 bundles at start; from tr they fly away (down to n1) or drop in (up to n1)
function run(b,t,ta,n0,n1,tr){b.forEach((k,i)=>{k.visible=true;k.scale.setScalar(1);k.position.set(k.x0,k.y0,0);k.rotation.set(0,k.ry,0);
 if(i<n0){const d=ta+i*.028,q=cl((t-d)/.26);k.position.y=k.y0+(1-q*q)*4*(q<1?1:0);k.visible=t>d;if(i>=n1){const s=t-tr-(n0-1-i)*.03;if(s>0){k.position.x=k.x0+(rnd(i+9)-.5)*9*s;k.position.y=k.y0+(5.5+3*rnd(i))*s-9*s*s;k.position.z=(1.5+2.5*rnd(i+3))*s;k.rotation.set(s*7*rnd(i+1),s*6,s*8*rnd(i+5));k.visible=s<1.25}}}
 else if(i<n1){const d=tr+(i-n0)*Math.min(.05,.9/(n1-n0)),q=cl((t-d)/.22);k.visible=t>d;k.position.y=k.y0+(1-q*q)*5}else k.visible=false;
 if(i===Math.ceil(n1)-1&&n1%1){const s=IO((t-tr)/.3);k.scale.x=mix(1,n1%1,s)}})}
const A={};
// 0 hook: a giant shoe stamps on the money
{const g=G[0];A.s0=P.shoe();A.s0.scale.setScalar(1.3);g.add(A.s0);A.b0=stack(g,10,0,.3,2);A.q0=T3('?',.01,GOLD);A.q0.position.set(0,1.35,1.2);g.add(A.q0)}
// 1 five boxes
{const g=G[1];A.bx=[0,1,2,3,4].map(i=>{const m=P.mystery(i==2?0x8a5a08:0x1c6b51,i==2?GOLD:WH);m.scale.setScalar(i==2?.98:.72);const q=T3(i==2?'?':'?',1.05,i==2?WH:GOLD,.12);q.position.set(0,.42,.9);m.in.add(q);m.home=[[-1.62,0,-1.2],[1.62,0,-1.2],[0,0,1.3],[-1.62,1.42,-1.3],[1.62,1.42,-1.3]][i];m.position.set(...m.home);g.add(m);return m});}
const B=(i,s,c,o,sc,y=.42,n=10)=>{const g=G[i];pod(g,0,-.7,2.05);numeral(g,s,c);const h=new T.Group();h.position.set(0,y,-.7);h.scale.setScalar(sc);h.add(o);g.add(h);return h};
A.h2=B(2,'5',0x3f86bf,P.shoe(),1.02);A.b2=stack(G[2],10,0,2.35,2,.12);
A.car=P.car();A.h3=B(3,'4',0xb8453b,A.car,.92);A.b3=stack(G[3],10,0,2.35,2,-.12);
A.milk=P.milk(milkT);A.h4=B(4,'3',0x4a94d0,A.milk,.92);A.milk.position.x=-.45;A.b4=stack(G[4],12,0,2.35,2,.12);
A.med=P.med(medT);A.h5=B(5,'2',0xd98a45,A.med,.98);A.b5=stack(G[5],15,0,2.45,3,0);
{const g=G[6];A.mb=P.mystery(0x10231c,GOLD);A.mb.scale.setScalar(1.35);const q=T3('?',1.15,GOLD,.14);q.position.set(0,.36,.92);A.mb.in.add(q);g.add(A.mb);A.sp=new T.SpotLight(0xffd98a,140,20,.42,.6);A.sp.position.set(0,9,5);A.sp.target.position.set(0,1,0);g.add(A.sp,A.sp.target)}
A.bike=P.bike();A.h7=new T.Group();A.h7.scale.setScalar(1.12);A.h7.position.set(0,.42,1.35);A.h7.add(A.bike);{const g=G[7];pod(g,0,1.35,2.15);g.add(A.h7);A.b7=stack(g,60,0,-1.5,4);A.sh=[...Array(14)].map((_,i)=>{const k=bx(.7,.1,.5,i%2?GOLD:M(0x10231c),0,0,0,g);return k})}
{const g=G[8];const X=(e,x0,c,mx)=>e.map((v,i)=>{const o=bx(.17,1,.42,M(c,.45),x0+i*.225,0,0,g,.03);o.h=Math.max(.05,v/170.2*3.35);return o});
 A.p1=X([43,45.5,27,4.8,12.6,17.6,1.8,16.3,19,22.6],-2.38,0xe2483c);A.p2=X([36.3,45.1,31,24.8,29,45,40.3,78.2,122.9,170.2],.34,0x37c07a);A.mc=P.car();A.mc.scale.setScalar(.42);A.mb2=P.bike();A.mb2.scale.setScalar(.5);g.add(A.mc,A.mb2)}
{const g=G[9];A.m=[[.29,0x5f9ccc],[.41,0xe2483c],[1.2,0x5aa7e0],[1.5,0xe58a3c],[6,0x37c07a]].map(([v,c],i)=>{const o=bx(.72,1,.72,M(c,.45),-2.04+i*1.02,0,0,g,.04);o.h=v*.68;o.v=v;return o});A.ln=bx(5.5,.07,.9,GOLD,0,3.59*.68,0,g,.02)}
{const g=G[10];A.big=T3('MUNAFA',1.06,GOLD,.4);A.nam=T3('NAAM',1.3,WH,.4);g.add(A.big,A.nam);A.cr=[.62,-.62].map(r=>{const k=bx(3.7,.2,.2,RED,0,0,0,g,.05);k.rz=r*.42;return k});A.chk=stack(g,18,0,1.6,3)}
const GL=new GLTFLoader(),ld=async n=>{const o=(await GL.loadAsync(n+'.glb')).scene;o.traverse(q=>{if(q.isMesh){q.castShadow=q.receiveShadow=true;q.frustumCulled=false}});return o};
[A.um,A.ab]=await Promise.all([ld('host'),ld('learner')]);{const g=G[11];A.hu=new T.Group();A.ha=new T.Group();for(const[h,o]of[[A.hu,A.um],[A.ha,A.ab]]){const b=new T.Box3().setFromObject(o),s=3.5/(b.max.y-b.min.y),c=b.getCenter(new T.Vector3());o.scale.multiplyScalar(s);o.position.set(-c.x*s,-b.min.y*s,-c.z*s);h.add(o);g.add(h)}A.lb=P.mystery(0x1c6b51,GOLD);A.lb.scale.setScalar(.62);const q=T3('?',1.05,WH,.12);q.position.set(0,.42,.9);A.lb.in.add(q);g.add(A.lb)}
const CF=[...Array(150)].map((_,i)=>{const o=me(new T.PlaneGeometry(.13,.2),new T.MeshStandardMaterial({color:[0xf0b02e,0xffffff,0x37c07a,0xe2483c][i%4],side:2,roughness:.6}));o.castShadow=false;S.add(o);return o});
const COIN=[...Array(5)].map((_,i)=>{const g=new T.Group();const c=cy(.3,.3,.08,GOLD,0,0,0,g);c.rotation.x=Math.PI/2;const t=T3('Rs',.24,M(0x9a6a10),.03);t.position.set(0,-.09,.045);g.add(t);S.add(g);return g});
// ---- text
const bar=$('bar');for(let i=0;i<12;i++)bar.innerHTML+='<i><b></b></i>';
const fmt=n=>{n=Math.round(n/1000)*1000;return n>=1e5?`${Math.floor(n/1e5)},${String(Math.floor(n%1e5/1000)).padStart(2,'0')},000`:`${n/1000},000`};
const KEY=new Set('lakh hazaar untees iktalees bees saath derh che teen paanch ek Bata Honda City Civic Nestle MilkPak Abbott munafa Munafa market motor cycle! bike number one? gira barh guna peeche kaunsa comment'.split(' '));
const seg=t=>{let i=0;while(st[i+1]<=t)i++;return Math.min(i,11)};
function txt(id,s,o,y,x=0,sc=1,c){const e=$(id);if(e.dataset.s!==s){e.dataset.s=s;e.innerHTML=s}e.style.opacity=o;if(y!=null)e.style.top=y+'px';e.style.transform=`translateX(${x}px) scale(${sc})`;if(c)e.style.color=c}
const pj=new T.Vector3();function lab(s,x,y,z,o=1,c='#fff',f=44){pj.set(x,y,z).project(C);return `<div class=lb style="left:${(pj.x+1)*540}px;top:${(1-pj.y)*960}px;opacity:${o};color:${c};font-size:${f}px">${s}</div>`}
const HD=[['Rs 1 lakh lagate...','10 saal pehle'],['5 mashhoor naam','1 ne paisa taqreeban 6 guna kiya'],['Bata','Joote'],['Honda','Gaariyan'],['Nestle','MilkPak wali company'],['Abbott','Dawaiyon wali company'],['Number one?','Andaza lagayein'],['Honda!','Motor cycle'],['Honda vs Honda','Fi share munafa, 2017 se 2026'],['Poori market','Rs 1 lakh, 10 saal baad'],['Yaad rakhein',''],['Aap ka brand?','Comment karein, number hum nikalein ge']];
const CAM=[[0,4.6,18.8,1.9,112],[0,5.2,18.5,1.4,60],[0,5.8,19.5,1.5,172],[0,5.8,19.5,1.5,172],[0,5.8,19.5,1.5,172],[0,5.8,19.5,1.5,172],[0,3.4,17,1.5,90],[0,5.0,19.5,1.9,250],[0,3.9,19.5,1.9,170],[0,4.2,19.5,2.2,205],[0,4,18.5,1.9,110],[0,3.6,17,1.8,60]];
const NUM={2:[at(7),w_(7,5),29000],3:[at(10),w_(10,3),41000],4:[at(13),w_(13,4),120000],5:[at(16)-.5,at(16),150000],7:[at(21),w_(21,4),600000]};
window.END=END;window.st=st;window.draw=t=>{const i=seg(t),q=t-st[i],go=E(q/.42),bgk=IO(q/.3);
 const bg=i?BG[i-1].clone().lerp(BG[i],bgk):BG[0].clone();S.background=bg;floorM.color.copy(bg).multiplyScalar(1.0);S.fog=new T.Fog(bg,21,38);
 G.forEach((g,k)=>{g.visible=k===i||(k===i-1&&q<.3);g.position.x=k===i?(i?(1-go)*(i%2?9:-9):0):(IO(q/.3))*(i%2?-10:10)});
 const c=CAM[i];let sh=0;const hit=(a,p=.2)=>{const d=t-a;if(d>0&&d<.4)sh+=p*Math.exp(-d*11)*Math.sin(d*70)};
 // actions
 if(i===0){const a=w_(2,2),d=cl((t-a+.16)/.16),up=1.72+.12*Math.sin(t*2.6);A.s0.position.set(0,t<a?mix(up,.55,d*d):.55+.35*Math.exp(-(t-a)*7)*Math.abs(Math.sin((t-a)*13)),.2);A.s0.rotation.set(0,-.5+.12*Math.sin(t*1.4),t<a?.12*(1-d):0);A.b0.forEach((k,j)=>{const s=t-a;k.position.set(k.x0,k.y0,0);k.rotation.set(0,k.ry,0);k.visible=true;if(s>0){if(j<3)k.position.y=j*.215*(j>1?1:.0),k.position.x=(j-1)*1.12,k.position.z=1.35,k.position.y=0;else{k.position.x+=(rnd(j)-.5)*11*s;k.position.y+=(6+3*rnd(j+2))*s-9*s*s;k.position.z+=3*s*rnd(j+4);k.rotation.set(s*7,s*5,s*6*rnd(j));k.visible=s<1.3}}});hit(a,.42);const p=pop(t,.0,.01);A.q0.scale.setScalar(t<a?p:Math.max(.001,1-(t-a)*5));A.q0.rotation.y=.5*Math.sin(t*2)}
 if(i===1)A.bx.forEach((m,j)=>{const p=pop(t,st[1]+.12+j*.13,.4);m.scale.setScalar(Math.max(.001,p)*(j==2?.98:.72));const hot=j==2?cl((t-w_(4,5))/.3):0;m.position.y=m.home[1]+hot*(.28+.2*Math.abs(Math.sin(t*5)));m.rotation.y=(j%2?.25:-.25)*(j==2?0:1)+.12*Math.sin(t*1.6+j)+hot*.35*Math.sin(t*4)});
 const spin=(h,a=-.55)=>{h.rotation.y=a+.28*Math.sin((t-st[i])*1.15);h.position.y=.42+(1-Math.min(1,E((t-st[i]-.1)/.35)))*3};
 if(i===2){spin(A.h2);run(A.b2,t,st[2]+.25,10,2.9,w_(7,5));hit(w_(7,5),.2)}
 if(i===3){spin(A.h3,-.5);A.car.w.forEach(w=>w.rotation.z=-cl(q/.5)*9);A.h3.position.x=(1-E(q/.6))*7;A.h3.position.y=.42;run(A.b3,t,st[3]+.25,10,4.1,w_(10,3));hit(w_(10,3),.2)}
 if(i===4){spin(A.h4,-.3);A.milk.fill.scale.y=Math.max(.02,IO((q-.5)/1.4));A.milk.fill.position.y=.03+.475*A.milk.fill.scale.y;run(A.b4,t,st[4]+.25,10,12,w_(13,4))}
 if(i===5){spin(A.h5,0);A.med.caps.forEach((k,j)=>{const s=cl((q-.35-j*.05)/.4);k.position.y=k.y0+(1-s*s)*4.5;k.visible=s>0});run(A.b5,t,st[5]+.25,10,15,at(16))}
 if(i===6){const k=cl(q/2.1);A.mb.rotation.y=.35*Math.sin(t*2);A.mb.in.rotation.z=.035*k*Math.sin(t*34);A.mb.scale.setScalar(1.35*(1+.05*k*Math.abs(Math.sin(t*9))));}
 sun.intensity=i===6?mix(2.15,.35,bgk):i===7?mix(.35,2.15,cl(q/.2)):2.15;S.environmentIntensity=i===6?.2:.42;
 if(i===7){G[7].position.x=0;A.h7.position.x=(1-E(q/.55))*-6.5;A.h7.rotation.y=-.35+.2*Math.sin(q*1.1)+(1-E(q/.7))*-.4;A.bike.rotation.z=.32*Math.max(0,1-q/.9)*Math.min(1,q*6);A.bike.w.forEach(w=>w.rotation.z=-E(q/1)*16);run(A.b7,t,st[7]+1.0,10,60,w_(21,4)-.25);A.sh.forEach((k,j)=>{const s=q;k.visible=s<1.1;k.position.set((rnd(j)-.5)*12*s,1.2+(4+5*rnd(j+1))*s-8*s*s,1+3*s*rnd(j+7));k.rotation.set(s*6,s*5,s*7)});hit(st[7]+.02,.3);hit(w_(21,4),.25)}
 if(i===8){const f=(a,s)=>a.forEach((o,j)=>{const p=E((t-s-j*.07)/.3);o.scale.y=Math.max(.001,o.h*p);o.position.y=o.scale.y/2;o.visible=p>0});const a=at(23),b=at(24)+.1;f(A.p1,a);f(A.p2,b);const on=(o,ar,s,sc)=>{const k=cl((t-s)/.93)*9,j=Math.floor(k),n=Math.min(9,j+1),u=k-j;o.position.set(mix(ar[j].position.x,ar[n].position.x,u),mix(ar[j].h,ar[n].h,IO(u))+.02,0);o.rotation.y=-.25;o.scale.setScalar(sc*Math.max(.001,pop(t,s-.25,.3)));o.position.x-=.3*cl(k/9)};on(A.mc,A.p1,a,.36);on(A.mb2,A.p2,b,.34)}
 if(i===9){A.m.forEach((o,j)=>{const p=pop(t,st[9]+.15+j*.09,.45);o.scale.y=Math.max(.001,o.h*p);o.position.y=o.scale.y/2});const p=E((t-at(26))/.4);A.ln.scale.x=Math.max(.001,p);const d=t-at(27);A.m.forEach((o,j)=>{o.position.z=0;if(j<4&&d>0)o.position.x=-2.04+j*1.02+.05*Math.exp(-d*3)*Math.sin(d*40);})}
 if(i===10){const a=at(30),b=w_(30,3);A.nam.position.set(0,2.8,-.4);A.nam.scale.setScalar(Math.max(.001,pop(t,st[10]+.1)));A.nam.rotation.y=.1*Math.sin(t*2);A.cr.forEach((k,j)=>{k.position.set(0,3.42,.1);k.rotation.z=k.rz;k.scale.x=Math.max(.001,E((t-w_(30,2)-j*.09)/.14))});A.big.position.set(0,1.32,-.2);A.big.scale.setScalar(Math.max(.001,pop(t,b)));run(A.chk,t,b,9,18,b+.3);hit(b,.2)}
 if(i===11){for(const[h,x,d,r]of[[A.hu,-1.22,0,.3],[A.ha,1.22,.12,-.3]]){const p=pop(t,st[11]+.08+d,.45);h.position.set(x,0,-.5);h.scale.set(1,Math.max(.001,p),1);h.rotation.set(0,r+.1*Math.sin(t*2.2+x),.025*Math.sin(t*4.4+x));h.position.y=.05*Math.abs(Math.sin(t*4.4+x))}A.lb.position.set(0,.05+.1*Math.abs(Math.sin(t*4)),1.7);A.lb.rotation.y=.4*Math.sin(t*2);A.lb.scale.setScalar(.62*Math.max(.001,pop(t,st[11]+.35)))}
 const zo=1-.045*cl(q/4);C.position.set(c[0]+sh*.6+.25*Math.sin(t*.5),c[1]+sh,c[2]*zo);C.lookAt(sh*.3,c[3],0);C.setViewOffset(1080,1920,0,c[4],1080,1920);C.updateMatrixWorld();
 const cf=w_(21,4);CF.forEach((o,j)=>{const s=t-(j%2?st[7]:cf)-.05;o.visible=i===7&&s>0;if(o.visible){o.position.set((rnd(j)-.5)*7+Math.sin(s*3+j)*.25,7.5+rnd(j+3)*4-s*(2.6+1.6*rnd(j+5)),(rnd(j+8)-.4)*5);o.rotation.set(s*5+j,s*4,j)}});
 COIN.forEach((g,j)=>{g.visible=![6,7,8,9].includes(i);const s=j%2?1:-1;g.position.set(s*(1.95+.35*rnd(j)),.95+j*.95+.16*Math.sin(t*1.7+j*2),-2.4+1.1*rnd(j+4));if(i===11||i===1||i===10)g.position.z=-3.4;g.rotation.y=t*1.5+j;g.scale.setScalar(.8)});
 R.render(S,C);
 // overlay
 [...bar.children].forEach((e,k)=>e.firstChild.style.width=100*cl((t-st[k])/(st[k+1]-st[k]>9?END-st[k]:st[k+1]-st[k]))+'%');
 let[h1,h2]=HD[i];if(i===0&&t>w_(2,2)){h1='Bachte sirf...';h2='10 saal baad'}const a=i?E((q-.08)/.3):1;const hs=h1.length>13?128:158;$('h1').style.fontSize=hs+'px';
 txt('h1',h1,a,170,0,mix(.86,1,a),i===7||i===6?'#ffd25e':'#fff');txt('h2',h2,a,170+hs*.94+14);
 let ns='',nl='',no=0,nx=1,nc='#fff',ny=1192;
 if(i===0){const k=w_(2,3);if(t<w_(2,2)){ns='Rs 1,00,000';no=1}else{const u=E((t-k+.25)/.5);ns='Rs '+fmt(mix(1e5,29000,u));no=1;nc='#ff8a7d';nx=1+.18*Math.exp(-Math.max(0,t-k)*6)*(t>k?1:0)}nl='';}
 if(NUM[i]){const[x,k,v]=NUM[i];const u=E((t-k+.2)/.6);ns='Rs '+fmt(mix(1e5,v,u));no=E((t-st[i]-.35)/.25);nc=t<k-.2?'#fff':v<1e5?'#ff9c90':v>3.6e5?'#ffd25e':'#fff';nx=t>k?1+.2*Math.exp(-(t-k)*6):1;nl=t<k-.2?'10 saal pehle lagaye':i===7?'10 saal baad, taqreeban':'10 saal baad'}
 if(i===6){ns='';}
 txt('num',ns,no,ny,0,nx,nc);txt('numl',nl,no,ny+216);
 let l='';if(i===8){const o1=cl((t-at(23)-.7)/.2),o2=cl((t-at(24)-.85)/.2);l+=lab('GAARIYAN',-1.37,-.32,.3,1,'#ffb0a6',56)+lab('BIKES',1.35,-.32,.3,1,'#9ff0c4',56)+lab('Rs 43',-2.3,1.3,0,cl((t-at(23)-.1)/.2),'#fff',48)+lab('Rs 23',-.42,1.55,0,o1,'#ff9c90',64)+lab('Rs 36',-.42+.84,1.25,0,cl((t-at(24)-.2)/.2),'#fff',48)+lab('Rs 170',1.12,2.75,0,o2,'#9ff0c4',84)}
 if(i===9){const nm=['BATA','HONDA<br>CARS','NESTLE','ABBOTT','HONDA<br>BIKES'];A.m.forEach((o,j)=>{const p=cl((t-st[9]-.4-j*.09)/.2);l+=lab(nm[j],o.position.x,-.36,.4,p,'#fff',44)+lab(['29k','41k','1.2 lakh','1.5 lakh','6 lakh'][j],o.position.x,o.scale.y+.24,.3,p,j<4?'#ffb0a6':'#ffd25e',50)});l+=lab('KSE-100: 3.6 lakh',-.95,3.59*.68+.36,.4,cl((t-at(26)-.2)/.2),'#ffd25e',72)}
 if(i===10)l+='';$('lbs').innerHTML=l;
 let li=-1;L.forEach((x,k)=>{if(t>=x[0][1]-.12)li=k});let ch='';if(li>=0&&t<L[li][L[li].length-1][2]+.7)L[li].forEach(([w,s])=>{const o=cl((t-s+.08)/.12);const k=KEY.has(w)||KEY.has(w.replace(/[!?]/g,''));ch+=`<span style="opacity:${mix(.28,1,o)};color:${k?'#ffd25e':'#fff'};transform:translateY(${(1-o)*8}px)">${w}</span>`});$('cap').innerHTML=ch;
 $('src').innerHTML=i===8?'EPS: PSX results. Honda Atlas Cars (HCAR), Atlas Honda (ATLH), FY17 to FY26':(i>=2&&i<=5)||i===7||i===9||i===0?'Dec 2016 se 24 Dec 2026, dividend samait, tax se pehle. Hum in shares ke malik ho sakte hain.':'Sirf maloomat ke liye, investment advice nahi';
};window.ready=1;
