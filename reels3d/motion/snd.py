import json,subprocess,numpy as np,soundfile as sf
J=json.load(open('time.json')); st=json.load(open('st.json')); SR=48000; v,_=sf.read('voice.wav'); END=J['dur']+.55; N=int(END*SR); v=np.pad(v,(0,max(0,N-len(v))))[:N]; m=np.zeros(N); fx=np.zeros(N); rng=np.random.default_rng(3); L=J['lines']; at=lambda i,k=0:L[i][k][1]
def add(d,t,y,g=1.):
    i=int(t*SR)
    if 0<=i<N: n=min(len(y),N-i); d[i:i+n]+=y[:n]*g
T=lambda d:np.arange(int(d*SR))/SR
lp=lambda x,n:np.convolve(x,np.ones(n)/n,'same')
def kick(): t=T(.28); return np.sin(2*np.pi*(48*t+11*(1-np.exp(-t*28))))*np.exp(-t*13)
def hat(d=.05): t=T(d); x=rng.normal(size=len(t)); return (x-lp(x,6))*np.exp(-t*90)
def clap(): t=T(.16); x=rng.normal(size=len(t)); return (lp(x,3)-lp(x,30))*np.exp(-t*26)
def pl(f,d=.5): t=T(d); return sum(np.sin(2*np.pi*f*k*t)/k**1.6*np.exp(-t*(6+3*k)) for k in(1,2,3,4))*np.minimum(1,t/.004)
def bass(f,d): t=T(d); return np.tanh(1.6*np.sin(2*np.pi*f*t))*np.exp(-t*3)*np.minimum(1,t/.006)
def whoosh(d=.42): n=int(d*SR); x=rng.normal(size=n); k=np.sin(np.pi*np.arange(n)/n)**2.4; return lp(x,14)*k
def boom(): t=T(.7); return np.sin(2*np.pi*(38*t+9*(1-np.exp(-t*18))))*np.exp(-t*6)+.25*lp(rng.normal(size=len(t)),40)*np.exp(-t*12)*3
def coin(): t=T(.35); return (np.sin(2*np.pi*1975*t)*np.exp(-t*16)+np.sin(2*np.pi*2637*t)*np.exp(-t*12)*(t>.06))*.5
def tick(): t=T(.03); return np.sin(2*np.pi*1500*t)*np.exp(-t*160)
def engine(d=1.5): t=T(d); f=38+46*np.minimum(1,t/.55)-22*np.clip((t-.7)/.8,0,1); p=2*np.pi*np.cumsum(f)/SR; x=np.sign(np.sin(p))*.5+np.sin(2*p)+.6*rng.normal(size=len(t))*(np.sin(p)>.3); return lp(x,18)*np.minimum(1,t/.05)*np.minimum(1,(d-t)/.6)
B=60/112; q0,q1=st[6],st[7]; ch=[(110,(220,261.6,329.6)),(87.3,(174.6,220,261.6)),(130.8,(261.6,329.6,392)),(98,(196,246.9,293.7))]
k=0
while k*B/2<END-.6:
    t=k*B/2; b,c=ch[(k//16)%4]; quiet=q0<=t<q1-.02
    if not quiet:
        if k%4==0: add(m,t,kick(),.95)
        if k%8==4: add(m,t,clap(),.7)
        if k%2==1: add(m,t,hat(),.30)
        if k%8 in(0,3,6): add(m,t,bass(b/2 if b>100 else b,.38),.42)
        if k%8 in(0,2,3,5,6): add(m,t,pl(c[(k*5)%3]*(2 if k%3 else 1)),.20)
    if k%16==0 and not quiet:
        p=T(8*B); add(m,t,sum(np.sin(2*np.pi*f*p)+.4*np.sin(2*np.pi*f*2.003*p) for f in c)*np.minimum(1,p/.4)*np.minimum(1,(8*B-p)/.5),.05)
    k+=1
for i,t in enumerate(st[1:12]): add(fx,t-.14,whoosh(),1.5)
S=at(2,2); add(fx,S-.02,boom(),1.1); add(fx,at(7,5)-.02,boom(),.6); add(fx,at(10,3)-.02,boom(),.6)
for i in range(5): add(fx,st[1]+.14+i*.13,pl(440*1.12**i,.25),.45)
for s in(2,3,4,5): [add(fx,st[s]+.28+i*.028,tick(),.32) for i in range(10)]
p=T(1.3); add(fx,st[4]+.74,(lp(rng.normal(size=len(p)),9)-lp(rng.normal(size=len(p)),60))*np.minimum(1,p/.1)*np.minimum(1,(1.3-p)/.25)*(1+.4*np.sin(2*np.pi*9*p)),.55)
p=T(1.7); add(fx,st[3]+.02,lp(np.tanh(3*np.sin(2*np.pi*np.cumsum(62+30*np.minimum(1,p/.5))/SR)),24)*np.minimum(1,p/.15)*np.minimum(1,(1.7-p)/.8),.22)
for t in(at(13,4),at(16)): [add(fx,t+j*.07,coin(),.35) for j in range(3)]
t=T(q1-q0-.1); add(fx,q0+.05,lp(rng.normal(size=len(t)),10)*(t/t[-1])**2*1.0+.35*np.sin(2*np.pi*np.cumsum(180+500*(t/t[-1])**2)/SR)*(t/t[-1])**1.5,.7)
for j in range(int((q1-q0)/.36)): add(fx,q0+.1+j*.36,kick(),.8)
add(fx,q1,boom(),1.2); add(fx,q1+.05,engine(),.42); a=at(21,4)-.25; [add(fx,a+j*.065,coin(),.30) for j in range(14)]
for i in(23,24): [add(fx,at(i)+j*.07,pl((520*.93**j if i==23 else 392*1.09**j),.16),.32) for j in range(10)]
for i in range(5): add(fx,st[9]+.15+i*.09,pl(330*1.1**i,.2),.4)
add(fx,at(26),pl(784,.6),.5); add(fx,at(30,2),boom(),.5); add(fx,at(30,3),coin(),.7); add(fx,at(30,3),boom(),.5); add(fx,at(33),pl(660,.4),.5)
e=np.sqrt(np.maximum(lp(v**2,4800),0)); m*=(1-.5*np.clip(e/.06,0,1))*np.minimum(1,(END-np.arange(N)/SR)/.9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-13.5/20); fx*=vr*.95/np.percentile(np.abs(fx[np.abs(fx)>1e-4]),99.5)
o=v+m+np.tanh(fx); o=np.tanh(o*1.05)/1.05; o*=.92/np.abs(o).max(); sf.write('mix.wav',np.stack([o,o],1),SR); print('voice/music dB',round(20*np.log10(vr/np.sqrt(np.mean(m**2))),1),END)
