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
T_=json.load(open(B+'time.json'))['lines']; CUTS=[l['t0'] for l in T_ if l['n'] and l['n']!=17]
POP=(.15,5.95,14.6,18.2,19.55,23.3,23.45,24.42,28.2,30.8,40.48,41.58,42.62,43.68,46.65,50.6,51.4,54.95,58.42,59.7,64.98,68.05,73.15,74.95,81.15,82.65,96.45,98.62,104.42,112.98,118.6,126.55,128.0,130.7,134.42,139.85,141.02,143.52,146.95,150.8,152.85,160.25,160.5,162.35,163.75,164.4)
for k,t in enumerate(POP): add(fx,t,popn(430+45*(k%4)),.5)
for t in CUTS: add(fx,t-.10,whoosh(.26),.7)
def ding(f=1318.5): q=np.arange(int(.9*SR))/SR; return (np.sin(2*np.pi*f*q)+.5*np.sin(2*np.pi*f*1.5*q))*np.exp(-q*6)
def knock(): q=np.arange(int(.30*SR))/SR; return (np.sin(2*np.pi*190*q)*np.exp(-q*24)+.6*np.sin(2*np.pi*620*q)*np.exp(-q*60)+.25*rng.normal(size=len(q))*np.exp(-q*140))
L=json.load(open(B+'time.json'))['lines'][10]
for t in (L['t0']+.05,L['t0']+.30*(L['t1']-L['t0']),L['t1']-.15): add(fx,t,knock(),1.1)      # the auction hammer
for t,g in ((33.9,.5),(56.55,.35),(56.9,.35),(61.8,.5),(103.0,.5),(125.0,.4),(133.05,.4),(136.55,.4),(156.0,.55)): add(fx,t,ding(),g)
for t in (57.25,109.6,113.0): add(fx,t,thud(),.7)
for k in range(8): add(fx,32.95+.11*k,popn(500+70*k),.26); add(fx,60.75+.13*k,popn(480+60*k),.26)
e=np.sqrt(np.convolve(v**2,np.ones(4800)/4800,'same')); duck=1-.55*np.clip(e/.08,0,1); m*=np.minimum(1,(END-np.arange(N)/SR)/1.2)
db=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-23/20); fx*=vr*.30/np.abs(fx).max(); out=v+m*duck+fx; out*=.89/np.abs(out).max(); sf.write(B+'mix.wav',out,SR); print('voice',round(db(v),1),'music',round(db(m*duck),1),'fx',round(db(fx),1))
