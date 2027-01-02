import numpy as np,soundfile as sf,json
import os,sys; B=os.environ['REEL_B']; SR=48000; v,_=sf.read(B+'voice.wav'); END=json.load(open(B+'time.json'))['end']; N=int(END*SR); v=np.pad(v,(0,max(0,N-len(v))))[:N]; m=np.zeros(N); fx=np.zeros(N); rng=np.random.default_rng(3)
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
T_=json.load(open(B+'time.json'))['lines']; A=[l['t0'] for l in T_]; CUTS=[a for n,a in enumerate(A) if n]+[25.53]
POP=(.1,5.2,9.86,13.35,15.45,18.55,19.85,21.63,27.38,31.25,34.95,39.5,44.85,45.62,47.95,50.1,53.4,55.25,55.82,57.75,60.05,60.9)
for k,t in enumerate(POP): add(fx,t,popn(430+45*(k%4)),.5)
for t in CUTS: add(fx,t-.10,whoosh(.26),.6)
def ding(f=1318.5): q=np.arange(int(.9*SR))/SR; return (np.sin(2*np.pi*f*q)+.5*np.sin(2*np.pi*f*1.5*q))*np.exp(-q*6)
def slide(d,f0,f1): q=np.arange(int(d*SR))/SR; f=f0*(f1/f0)**(q/d); return np.sin(2*np.pi*np.cumsum(f)/SR)*np.minimum(1,q/.05)*np.minimum(1,(d-q)/.12)
for k in range(12): add(fx,11.25+.17*k,popn(380+45*k),.28); add(fx,14.15+.18*k,popn(400+50*k),.28)      # the price climbs
for t,d in ((1.85,2.5),(22.95,2.3)): add(fx,t,slide(d,520,120),.22); [add(fx,t+.16*k,thud(),.30) for k in range(int(d/.16))]      # and falls
for t in (4.45,21.63,25.35,55.6): add(fx,t,thud(),.9)
for k in range(18): add(fx,36.98+.09*k,popn(620-14*k),.30)
for t in (55.9,60.95): add(fx,t,ding(),.5)
e=np.sqrt(np.convolve(v**2,np.ones(4800)/4800,'same')); duck=1-.55*np.clip(e/.08,0,1); m*=np.minimum(1,(END-np.arange(N)/SR)/1.2)
db=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-23/20); fx*=vr*.30/np.abs(fx).max(); out=v+m*duck+fx; out*=.89/np.abs(out).max(); sf.write(B+'mix.wav',out,SR); print('voice',round(db(v),1),'music',round(db(m*duck),1),'fx',round(db(fx),1))
