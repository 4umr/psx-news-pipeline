import * as T from 'three';import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';import {M,INK,WH,GOLD,GRN,RED,me,bx,cy} from './props.js';
const L=new URLSearchParams(location.search).get('l')||'ur',U=L==='ur';
const D=[['tbill','T-bills',U?'Hukumat ko qarz':'Lending to the government',11.6],['fund','Money market funds',U?'Kam risk wale fund':'Low-risk funds',11,'+11%'],
['bank',U?'Bank savings':'Bank savings',U?'Bachat account':'Savings accounts',8.8],['us','US shares',U?'S&P 500, rupees mein':'S&P 500, in rupees',8.2],['usd','Dollar',U?'Interbank rate':'Interbank rate',-1.4],['psx','PSX',U?'KSE-100, dividend shamil':'KSE-100, with dividends',-3.9],['gold','Gold',U?'Aalmi rate, rupees mein':'World price, in rupees',-17.1],['silver','Silver',U?'Aalmi rate, rupees mein':'World price, in rupees',-39.8],['prop',U?'Ghar (asking price)':'Homes (asking price)',U?'Islamabad 3%, Lahore 7%, Karachi 15%':'Islamabad 3%, Lahore 7%, Karachi 15%',9,'3-15%*',3,15]];
const Y0=456,RH=85.5,Z=690,K=4.7,INF=9.7,h=[];const y=i=>Y0+RH*i;
const a=(s,c,t,x='')=>h.push(`<div class="a ${c}" style="${s}">${t}</div>`);
a('left:64px;top:44px;font:28px/1 LF','','PAKISTAN INVESTORS');a('right:64px;top:44px;font:28px/1 LS','','@pakistaninvestor');
a('left:61px;top:112px;font:96px/1 BC;letter-spacing:-1px','',U?'2026 MEIN PAISA<br><span style="color:#ffc93c">KAHAN BARHA?</span>':'WHERE MONEY<br><span style="color:#ffc93c">GREW IN 2026</span>');
a('left:64px;top:326px;font:35px/1 LS','',U?'8 mein se sirf 2 mehngai se aage':'Only 2 of 8 beat inflation');
h.push('<img src=a.png class=a style="right:44px;top:138px;height:312px;z-index:1"><img src=u.png class=a style="right:222px;top:116px;height:330px;z-index:1">');
const X=Z+INF*K;a(`left:${X-1.5}px;top:${Y0-8}px;height:${RH*9}px;border-left:3px dashed #d8352b;z-index:3`,'','');a(`right:${1080-X-90}px;top:412px;font:24px/1 LF;color:#d8352b;z-index:3`,'',U?'Mehngai 9.7%':'Inflation 9.7%');
a(`left:40px;width:1000px;top:${y(8)-1}px;height:${1232-y(8)+1}px;background:#eef3f0;border-top:3px solid #0c3b2e;border-radius:0 0 12px 12px;z-index:2`,'','');D.forEach(([k,n,s,v,t,lo,hi],i)=>{const m=y(i)+RH/2+(i===8?-2:0);if(i&&i<8)a(`left:64px;width:952px;top:${y(i)-1}px;height:2px;background:#e6ebe8;z-index:2`,'','');
 a(`left:172px;top:${m-29}px;z-index:4`,'n',n);a(`left:172px;top:${m+11}px;z-index:4`,'s',s);const c=lo?'#8fa79b':v<0?'#c8372f':v>INF?'#1a8a4a':'#8fa79b';
 if(lo){a(`left:${Z}px;top:${m-17}px;width:${lo*K}px;height:34px;background:${c};z-index:2`,'','');a(`left:${Z+lo*K}px;top:${m-17}px;width:${(hi-lo)*K}px;height:34px;background:repeating-linear-gradient(115deg,${c} 0 5px,#dfe8e3 5px 10px);z-index:2`,'','')}
 else a(`left:${v<0?Z+v*K:Z}px;top:${m-17}px;width:${Math.abs(v)*K}px;height:34px;background:${c};z-index:2`,'','');
 a(`right:64px;top:${m-28}px;color:${lo?'#4d6b5d':v>0&&v<INF?'#4d6b5d':c}`,'v',t||`${v>0?'+':'-'}${Math.abs(v)}%`)});
a(`left:${Z-1}px;top:${Y0}px;width:2px;height:${RH*9-10}px;background:#0c3b2e;z-index:2`,'','');
a('left:64px;top:1249px;font:20px/1.42 LS;color:#cfe3d8','',U?'31 December 2025 se, 24 December 2026 tak ka data. Tax se pehle. Mehngai: PBS, November 2026.<br>*Zameen.com, Sep-Oct 2026 tak ek saal. Plots 15-28%. Asal sauda alag ho sakta hai.<br>Source: Arif Habib, Topline (T-bills, fund, bank), Zameen.com. Baqi: hamara hisaab.':'From 31 December 2025, data up to 24 December 2026. Before tax. Inflation: PBS, November 2026.<br>*Zameen.com, one year to Sep-Oct 2026. Plots: 15-28%. Actual deals can differ.<br>Source: Arif Habib, Topline (T-bills, funds, bank), Zameen.com. The rest: our calculation.');
document.body.insertAdjacentHTML('beforeend',h.join(''));
const R=new T.WebGLRenderer({canvas:c,antialias:true,alpha:true,preserveDrawingBuffer:true});R.setPixelRatio(2);R.setSize(1080,1350,false);R.setClearColor(0,0);R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;
const S=new T.Scene(),C=new T.OrthographicCamera(0,1080,0,-1350,-2000,2000);C.position.z=500;S.environment=new T.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;S.environmentIntensity=.6;S.add(new T.HemisphereLight(0xffffff,0x9db5a8,.9));
const sun=new T.DirectionalLight(0xfff6e6,2.2);sun.position.set(-300,500,700);sun.target.position.set(108,-840,0);sun.position.add(sun.target.position);S.add(sun,sun.target);
const SIL=M(0xa9b4ba,.25,.35),DG=M(0x0f5a40,.5),TAN=M(0xf0e4cc,.6),BL=M(0x2f63b4,.4);
const ingot=(m,x,y,z,g)=>{const o=cy(.36,.5,.36,m,x,y,z,g,4);o.geometry=o.geometry.toNonIndexed();o.geometry.rotateY(Math.PI/4);o.geometry.computeVertexNormals();o.scale.set(1.35,1,.8);return o};
const bars=m=>{const g=new T.Group();ingot(m,-.5,.2,0,g);ingot(m,.5,.2,0,g);ingot(m,0,.57,0,g);return g};
const P={prop(){const g=new T.Group();bx(1.5,1,1.2,TAN,0,.5,0,g);const r=cy(.05,1.22,.75,RED,0,1.36,0,g,4);r.rotation.y=Math.PI/4;bx(.34,.62,.06,DG,.32,.31,.61,g);bx(.36,.34,.06,BL,-.35,.6,.61,g);return g},
tbill(){const g=new T.Group();bx(1.25,1.65,.1,WH,0,.83,0,g);bx(.8,.12,.04,DG,0,1.38,.06,g);for(let i=0;i<3;i++)bx(.9,.06,.03,SIL,0,1.12-i*.18,.06,g);const s=cy(.24,.24,.08,GOLD,.28,.36,.08,g);s.rotation.x=Math.PI/2;return g},
fund(){const g=new T.Group();[[-.5,3],[.12,5],[.72,7]].forEach(([x,n])=>{for(let i=0;i<n;i++)cy(.32,.32,.17,GOLD,x,.1+i*.2,0,g)});return g},
bank(){const g=new T.Group();bx(1.9,.18,1,DG,0,.09,0,g);for(let i=0;i<4;i++)cy(.12,.12,.85,TAN,-.66+i*.44,.6,.25,g);bx(1.5,.85,.4,DG,0,.6,-.2,g);bx(1.9,.16,1,DG,0,1.1,0,g);const s=new T.Shape();s.moveTo(-1,0);s.lineTo(1,0);s.lineTo(0,.55);const e=new T.ExtrudeGeometry(s,{depth:.8,bevelEnabled:false});e.translate(0,1.18,-.4);me(e,M(0x1f8a5c,.5),0,0,0,g);return g},
us(){const g=new T.Group();[.5,.85,1.2,1.65].forEach((q,i)=>bx(.36,q,.4,i%2?RED:BL,-.7+i*.47,q/2,0,g));return g},
usd(){const g=new T.Group();for(let i=0;i<3;i++){bx(1.9,.24,1,GRN,0,.14+i*.28,0,g,.03);bx(.4,.26,1.03,WH,0,.14+i*.28,0,g,.02)}return g},
psx(){const g=new T.Group();[1.5,1.15,1.3,.85].forEach((q,i)=>{bx(.32,q*.62,.32,i%2?RED:GRN,-.7+i*.47,.35+q*.45,0,g);bx(.07,q,.07,INK,-.7+i*.47,.3+q*.45,0,g)});return g},gold:()=>bars(M(0xffb81f,.24,.3,{emissive:0x6b4200,emissiveIntensity:.35})),silver:()=>bars(SIL)};
D.forEach(([k],i)=>{const g=P[k]();g.rotation.set(.3,-.5,0);if(k==='tbill')g.rotation.y=-.3;g.updateMatrixWorld(true);let b=new T.Box3().setFromObject(g),s=b.getSize(new T.Vector3()),q=Math.min(82/s.x,66/s.y);g.scale.setScalar(q);b=new T.Box3().setFromObject(g);const m=b.getCenter(new T.Vector3());g.position.set(108-m.x,-(y(i)+RH/2)-m.y,-m.z);S.add(g)});
R.render(S,C);Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode())]).then(()=>window.ready=1);
