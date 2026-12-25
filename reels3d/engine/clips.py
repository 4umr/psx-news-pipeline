import sys,json,math,os,numpy as np,wave; sys.path.insert(0,sys.argv[3])
import act, cast as C, bpy
part,parts=int(sys.argv[1]),int(sys.argv[2]); J,OUT_=sys.argv[4]+'/',sys.argv[5]+'/'; F=12; T=json.load(open(J+'time.json')); w=wave.open(J+'voice16.wav'); x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768; sr=w.getframerate()
def env(t):
    a=x[max(0,int((t-.045)*sr)):int((t+.045)*sr)]; return float(np.clip((np.sqrt(np.mean(a**2)) if len(a) else 0)/.20,0,1))**.8
S=lambda v:0 if v<=0 else 1 if v>=1 else v*v*(3-2*v)
def key(t,K):          # keyframes [(t,value)], eased
    if t<=K[0][0]: return K[0][1]
    for (a,p),(b,q) in zip(K,K[1:]):
        if t<=b:
            u=S((t-a)/(b-a)); return tuple(i+(j-i)*u for i,j in zip(p,q)) if isinstance(p,tuple) else p+(q-p)*u
    return K[-1][1]
R=(0,0,0); OUT=(.75,0,-.1); UP=(-.25,.25,0); PT=(.45,.45,0)
# per line: file, yaw keys, brow keys, arm keys, look keys, raised (seconds from the line start)
A={0:('learner',[(0,-.1),(1.2,.15),(2.6,0)],[(0,1),(1.6,.2),(2.4,-.4)],[(0,UP),(1.1,OUT),(1.9,OUT),(2.4,UP)],[(0,(0,0))]),
1:('host',[(0,-.35),(1,-.3)],[(0,.3),(1,.9)],[(0,OUT),(.6,PT)],[(0,(-.6,0))]),
2:('learner',[(0,.3),(1,.2)],[(0,.9),(1.2,-.2)],[(0,(1.3,0,0)),(.6,OUT)],[(0,(.7,0))]),
3:('host',[(0,-.1),(2,.1),(4.5,-.15),(6.5,.1),(8.5,0)],[(0,.6),(1.5,.1),(5,.6),(7,1.1)],[(0,UP),(1,OUT),(2,PT),(3.6,PT),(4.4,OUT),(5.4,UP),(6.8,UP),(7.4,PT),(8.4,OUT)],[(0,(0,0)),(1.8,(.5,1)),(3,(0,0)),(5.2,(.5,1)),(6.4,(0,0))]),
4:('learner',[(0,.2),(1,-.1),(2.4,.1)],[(0,1.3),(1.2,-.6)],[(0,UP),(.8,UP),(1.4,OUT),(2.4,(1.0,0,0))],[(0,(0,0))]),
5:('girl',[(0,-.2),(1.4,.15),(3,0)],[(0,.3),(2,.9)],[(0,(1.1,0,0)),(.8,OUT),(2,(.2,.2,0)),(3,OUT)],[(0,(0,0))]),
6:('host',[(0,.15),(2,-.1),(4.5,.1),(7,-.05)],[(0,.5),(2.2,1),(3.6,.1),(6,-.2),(7,1)],[(0,OUT),(1.4,PT),(2.4,UP),(3.4,UP),(4.4,OUT),(5.8,PT),(6.8,UP),(7.8,OUT)],[(0,(0,0))]),
7:('learner',[(0,0),(1.2,.25),(2.4,.1)],[(0,1.4),(1.4,.5)],[(0,UP),(.9,UP),(1.4,OUT)],[(0,(0,0)),(1.4,(.7,0))]),
8:('girl',[(0,-.3),(1,-.1),(2.6,.05)],[(0,-.2),(1.2,.7)],[(0,UP),(.8,(.1,.1,0)),(1.8,PT),(2.8,OUT)],[(0,(-.5,0)),(1,(0,0))]),
9:('host',[(0,0),(1.4,.08),(2.7,0)],[(0,.5),(1.5,1)],[(0,OUT),(.9,PT),(1.8,OUT),(2.6,UP)],[(0,(0,0))])}
jobs=[('L%d'%l['n'],f,l['t0']+f/F) for l in T['lines'] for f in range(int((l['t1']-l['t0']+(.25 if l['n']<9 else 0))*F)+1)]
jobs=[j for i,j in enumerate(jobs) if i%parts==part]
cur=None; W,H=560,1000
for name,f,t in jobs:
    p=f'{OUT_}{name}_{f:03d}.png'
    if os.path.exists(p): continue
    who=A[int(name[1:])][0] if name[0]=='L' else {'Ilearner':'learner','Ihost':'host','Igirl':'girl_smile'}[name]
    if who!=cur:
        C.clear(); cam=C.stage(W,H,8); sc=bpy.context.scene; sc.render.film_transparent=True; bpy.data.objects.remove(bpy.data.objects['room']); r=act.load(who); C.aim(cam,(0,-8.6,2.35),(0,0,1.72)); cam.data.lens=69.3; cam.data.shift_x=.018; cam.data.shift_y=.05; cur=who; sc.cycles.adaptive_threshold=.05
    if name[0]=='L':
        n=int(name[1:]); l=T['lines'][n]; q=f/F; _,yk,bk,ak,lk=A[n]; e=env(t); bl=(f%31) in (17,18); yaw=key(q,yk); act.pose(r,t,mouth=e,wide=.5*math.sin(t*9),yaw=yaw+.035*math.sin(t*2.3),pitch=.07*e-.03,roll=.05*math.sin(t*1.9),look=key(q,lk),brow=key(q,bk)+.25*e,blink=bl,raised=True,arm=tuple(a+.10*e*(i==0)+.05*math.sin(t*5+i) for i,a in enumerate(key(q,ak))),arml=(.05*math.sin(t*2.1),.04*math.sin(t*1.7),0),squash=.5*max(0,1-q/.25) if q<.25 else 0)
    else:
        a=2*math.pi*f/24; act.pose(r,0,mouth=.9 if who=='girl_smile' else .25,wide=.5,yaw=.10*math.sin(a),pitch=-.02+.03*math.cos(a),roll=.03*math.sin(a),brow=.3+.2*math.sin(a),blink=f in (11,),raised=who=='learner',arm=(1.25+.06*math.sin(a),0,0),arml=(.05*math.sin(a),0,0),bob=0)
    sc.render.filepath=p; bpy.ops.render.render(write_still=True); print('done',flush=True)
