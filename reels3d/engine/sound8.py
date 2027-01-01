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
T_=json.load(open(B+'time.json'))['lines']; A=[l['t0'] for l in T_]; w=lambda n,i:T_[n]['words'][i][0]
def ding(f=1318.5): q=np.arange(int(.9*SR))/SR; return (np.sin(2*np.pi*f*q)+.5*np.sin(2*np.pi*f*1.5*q))*np.exp(-q*6)
for k,t in enumerate((.1,w(0,5),w(0,6),w(0,8),w(0,9),w(1,11),A[2]+.1,w(2,3),A[3]+.05,w(6,3),A[7]+.45,w(7,8),w(9,1),w(10,3),w(10,8),A[11]+.05,w(11,9))): add(fx,t,popn(430+45*(k%4)),.5)
for a in A[1:]: add(fx,a-.10,whoosh(.26),.55)
for i in range(20): add(fx,A[1]+.31+.085*i+.18,popn(300+22*i),.30)          # the tower grows
for i in range(5): add(fx,w(6,3)+.08+.13*i,thud(),.55)                       # cement sacks land
for i in range(26): add(fx,w(2,6)-.05+1.3*i/26,popn(640-9*i),.24)             # coins turn red
for i in range(14): add(fx,A[3]+.9+.9*i/14,popn(420+18*i),.22)               # and green again
for i in range(2): add(fx,A[5]+.2+.2*i,popn(520),.25)
for i in range(27): add(fx,A[7]+1.5+1.3*i/27,popn(640-9*i),.26)
c=w(9,6); add(fx,c-.05,whoosh(.30),1.); [add(fx,c+.55+.05*i,thud(),.9) for i in range(4)]
c=w(10,10); add(fx,c-.05,whoosh(.26),.8); add(fx,c+.85,thud(),.9); add(fx,c+1.1,ding(1046.5),.35); add(fx,w(11,9)+.7,ding(),.5)
e=np.sqrt(np.convolve(v**2,np.ones(4800)/4800,'same')); duck=1-.55*np.clip(e/.08,0,1); m*=np.minimum(1,(END-np.arange(N)/SR)/1.2)
db=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-9); vr=np.sqrt(np.mean(v[np.abs(v)>.01]**2)); m*=vr/np.sqrt(np.mean(m**2))*10**(-23/20); fx*=vr*.30/np.abs(fx).max(); out=v+m*duck+fx; out*=.89/np.abs(out).max(); sf.write(B+'mix.wav',out,SR); print('voice',round(db(v),1),'music',round(db(m*duck),1),'fx',round(db(fx),1))
