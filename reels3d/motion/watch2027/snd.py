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
B=60/112; q0,q1=st[9],st[10]; ch=[(110,(220,261.6,329.6)),(87.3,(174.6,220,261.6)),(130.8,(261.6,329.6,392)),(98,(196,246.9,293.7))]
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
for i,t in enumerate(st[1:14]): add(fx,t-.14,whoosh(),1.5)
def marker(): p=T(.42); return (lp(rng.normal(size=len(p)),5)-lp(rng.normal(size=len(p)),40))*np.sin(np.pi*p/.42)
def low(): p=T(.55); return np.sin(2*np.pi*(150*p-55*p*p))*np.exp(-p*6)*.9
add(fx,.16,boom(),.8); [add(fx,.05+j*.11,pl(330*1.18**j,.25),.5) for j in range(4)]
add(fx,at(1,5)-.2,lp(np.tanh(3*np.sin(2*np.pi*np.cumsum(62+30*np.minimum(1,T(1.0)/.5))/SR)),24)*np.minimum(1,T(1.0)/.15)*np.minimum(1,(1.0-T(1.0))/.5),.2)
[add(fx,at(2)+j*.09,tick(),.3) for j in range(20)]; [add(fx,at(3)+.25+j*.05,coin(),.16) for j in range(14)]
[add(fx,st[4]+.35+j*.13,pl(330*1.12**j,.2),.4) for j in range(5)]
for a,b in((6,7),(9,10),(12,13),(15,16),(18,20)):
    add(fx,at(a)-.05,boom(),.45); [add(fx,at(a)+j*.045,tick(),.25) for j in range(14)]; add(fx,at(a)+.4,marker(),.8); add(fx,at(b)-.1,low(),.55)
p=T(max(.3,q1-q0-.1)); add(fx,q0+.05,(.35*np.sin(2*np.pi*np.cumsum(180+500*(p/p[-1])**2)/SR)+.6*lp(rng.normal(size=len(p)),10))*(p/p[-1])**1.7,.7); add(fx,q1,boom(),1.0)
[add(fx,at(19,8)+j*.035,coin(),.16) for j in range(14)]; add(fx,at(21,3),marker(),.8); [add(fx,st[11]+.2+j*.1,tick(),.4) for j in range(5)]; add(fx,at(22,7),pl(660,.4),.5)
add(fx,at(23,6)-.1,boom(),.6); add(fx,at(23,6),coin(),.6)
e=np.sqrt(np.maximum(lp(v**2,4800),0)); m*=(1-.5*np.clip(e/.06,0,1))*np.minimum(1,(END-np.arange(N)/SR)/.9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-13.5/20); fx*=vr*.95/np.percentile(np.abs(fx[np.abs(fx)>1e-4]),99.5)
o=v+m+np.tanh(fx); o=np.tanh(o*1.05)/1.05; o*=.92/np.abs(o).max(); sf.write('mix.wav',np.stack([o,o],1),SR); print('voice/music dB',round(20*np.log10(vr/np.sqrt(np.mean(m**2))),1),END)
