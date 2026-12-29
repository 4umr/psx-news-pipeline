"""Voice, a quiet beat 16 dB under it, and small sounds on the scene changes -> mix.wav. Helpers come from the 2027 reel."""
import json,re,numpy as np,soundfile as sf
src=open(__import__('sys').argv[1]).read(); L=json.load(open('time.json')); st=json.load(open('st.json')); SR=48000; v,_=sf.read('voice.wav'); END=L['dur']+.6; N=int(END*SR); v=np.pad(v,(0,max(0,N-len(v))))[:N]; m=np.zeros(N); fx=np.zeros(N); rng=np.random.default_rng(5); L=L['lines']
exec(src[src.index('def add('):src.index('B=60/')])
B=60/104; ch=[(130.8,(261.6,329.6,392)),(98,(196,246.9,293.7)),(110,(220,261.6,329.6)),(87.3,(174.6,220,261.6))]; k=0
while k*B/2<END-.5:
    t=k*B/2; b,c=ch[(k//8)%4]; drop=st[4]-.45<t<st[4]-.02 or st[1]-.4<t<st[1]-.02
    if not drop:
        if k%4==0: add(m,t,kick(),.9)
        if k%8==4: add(m,t,clap(),.45)
        if k%2: add(m,t,hat(),.22)
        if k%4 in(0,3): add(m,t,bass(b/2 if b>100 else b,.36),.4)
        if k%8 in(0,3,5,6): add(m,t,pl(c[(k*3)%3]*2),.2)
    k+=1
for t in st[1:]: add(fx,t-.12,whoosh(),1.0)
for i in (4,6,10): add(fx,L[i][0]-.03,boom(),.55); [add(fx,L[i][0]+j*.07,pl(523*1.19**j,.3),.4) for j in range(3)]
low=lambda:(lambda p:np.sin(2*np.pi*(150*p-55*p*p))*np.exp(-p*6)*.9)(T(.55))
for i in (8,9): add(fx,L[i][0]+.1,low(),.6)
for i in range(4): add(fx,L[20][0]+i*.2,pl(440 if i<3 else 220,.25),.45)
[add(fx,L[23][0]+1.2+j*.07,tick(),.3) for j in range(26)]; [add(fx,-.0+j*.08,pl(392*1.2**j,.25),.4) for j in range(3)]
act=np.abs(v)>.02; rm=lambda x:np.sqrt(np.mean(x**2)); vr=rm(v[act]); m*=vr*10**(-16/20)/rm(m); fx*=vr*10**(-4/20)/max(.05,np.abs(fx).max())*1.3
o=v+m+fx; o[-int(.4*SR):]*=np.linspace(1,0,int(.4*SR)); o*=.89/np.abs(o).max(); sf.write('mix.wav',np.stack([o,o],1),SR); print('ok',round(END,2))
