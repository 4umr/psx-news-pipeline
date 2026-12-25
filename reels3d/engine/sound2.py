import numpy as np,soundfile as sf,json
B='/tmp/claude-0/s/835112288022/scratchpad/b3d/r2/'; SR=48000; v,_=sf.read(B+'voice.wav'); END=json.load(open(B+'time.json'))['end']; N=int(END*SR); v=np.pad(v,(0,max(0,N-len(v))))[:N]; m=np.zeros(N); fx=np.zeros(N); rng=np.random.default_rng(3)
def add(dst,t,y,g=1.):
    i=int(t*SR)
    if 0<=i<N: n=min(len(y),N-i); dst[i:i+n]+=y[:n]*g
def pluck(f,d=1.1): t=np.arange(int(d*SR))/SR; return (np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t)*np.exp(-t*7)+.12*np.sin(8*np.pi*f*t)*np.exp(-t*16))*np.exp(-t*4.6)*np.minimum(1,t/.004)
def popn(f=520): t=np.arange(int(.09*SR))/SR; return np.sin(2*np.pi*(f*t+900*t*t))*np.exp(-t*38)*np.minimum(1,t/.002)
def whoosh(d=.32): n=int(d*SR); x=np.convolve(rng.normal(size=n),np.ones(24)/24,'same'); return x*np.sin(np.pi*np.arange(n)/n)**2
def thud(): t=np.arange(int(.22*SR))/SR; return np.sin(2*np.pi*(150*t-180*t*t))*np.exp(-t*16)
bt=60/96; ch=[(261.6,329.6,392.),(220.,261.6,329.6),(174.6,220.,261.6),(196.,246.9,293.7)]; k=0
while k*bt/2<END-.5:
    c=ch[(k//16)%4]; pat=[0,2,1,2,0,2,1,None]; p=pat[k%8]
    if p is not None: add(m,k*bt/2,pluck(c[p]*(2 if k%8 in(1,3,5) else 1)),.5)
    if k%8==0: add(m,k*bt/2,pluck(c[0]/2,1.8),.7)
    k+=1
for t in (7.75,9.5,10.75,11.8,13.75,15.05,15.55,18.2,19.4,20.8,23.35,25.0,29.0,30.35,32.1,34.7,35.4,36.05): add(fx,t,popn(440+60*((int(t*10))%4)),.5)
for t in (3.5,7.15,16.75,20.7,31.15): add(fx,t,whoosh(),1.4)
for t in (4.3,12.55,27.2): add(fx,t,thud(),.8)
e=np.sqrt(np.convolve(v**2,np.ones(4800)/4800,'same')); duck=1-.55*np.clip(e/.08,0,1); m*=np.minimum(1,(END-np.arange(N)/SR)/1.2)
db=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-23/20); fx*=vr*.30/np.abs(fx).max(); out=v+m*duck+fx; out*=.89/np.abs(out).max(); sf.write(B+'mix.wav',out,SR); print('voice',round(db(v),1),'music',round(db(m*duck),1),'fx',round(db(fx),1))
