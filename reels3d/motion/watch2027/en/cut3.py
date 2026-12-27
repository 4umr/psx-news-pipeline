import json,numpy as np,soundfile as sf,subprocess
N='../en2/watch2027en3-Charon-en'; W=json.load(open(N+'.json')); subprocess.run(['ffmpeg','-y','-v','error','-i',N+'.wav','-ar','48000','-ac','1','n.wav']); x,sr=sf.read('n.wav')
h=int(.01*sr); e=np.sqrt(np.convolve(x**2,np.ones(3*h)/(3*h),'same'))[::h]; q=e<.012*max(.3,np.percentile(e,95)/.12); keep=np.ones(len(e),bool); i=0
while i<len(e):
    if q[i]:
        j=i
        while j<len(e) and q[j]: j+=1
        if j-i>40: keep[i+20:j-18]=False      # only pauses over 0.4 s are shortened, to 0.38 s; breaths stay
        i=j
    else: i+=1
K=np.repeat(keep,h)[:len(x)]; K=np.pad(K,(0,len(x)-len(K)),constant_values=True); cum=np.concatenate([[0],np.cumsum(K)])/sr; y=[];a=0;ed=np.flatnonzero(np.diff(K.astype(int)))+1
parts=[p for p in np.split(np.arange(len(x)),ed) if K[p[0]]]; out=np.zeros(0)
for p in parts:                                             # 12 ms cross-fades at the joins
    s=x[p].copy(); f=int(.012*sr)
    if len(out)>f and len(s)>f: out[-f:]*=np.linspace(1,0,f); s[:f]*=np.linspace(0,1,f)
    out=np.concatenate([out,s])
rm=np.sqrt(np.mean(out[np.abs(out)>.01]**2)); out=np.tanh(out*.16/rm*1.0); f=lambda t:round(float(cum[min(int(t*sr),len(x))]+.2),3); v=np.concatenate([np.zeros(int(.2*sr)),out])
R="""So why watch these 5 companies in 2027?
One makes electricity, and now it's getting into cars.
One saw its quarterly profit jump 74%.
And one paid about Rs~14 # in cash on every Rs~100.
We ranked them on just one thing: who paid the biggest dividend. # #
Number 5 is Engro Fertilizers.
From July to September, its share of the urea market went from 32% # to 38%.
The risk? For the profit it makes, it's the most expensive of the five.
Number 4, Hub Power.
It makes electricity, but it's also building a plant for BYD cars.
The risk? If the plant runs late, the money runs late too.
Number 3, Attock Petroleum, with its petrol pumps.
Quarterly profit is up 74%.
The risk? If petrol gets cheaper, that profit could shrink.
Number 2, Indus Motor. They make Toyota here in Pakistan.
Car sales are up 34%.
The risk? Used car imports grew 5 times in a single quarter.
And number 1? It pulls oil out of the ground.
Pakistan Oilfields! # Profit is up 51%.
And over the past year, it paid about Rs~14 # in cash on every Rs~100.
The risk? If oil gets cheaper, both can drop.
This is not a buy list. It's a watch list.
So who's your number 1? Tell us in the comments.
And to join our community, the link is in our bio."""
L=[l.split() for l in R.split('\n')]; assert sum(map(len,L))==len(W); o=[];k=0
for l in L:
    ws=[]
    for w in l:
        if w!='#': ws.append([w.replace('~',' '),f(W[k][0]),f(W[k][1])])
        k+=1
    o.append(ws)
G0,GAP=o[18][0][1]-.08,.35; i=int(G0*sr); v=np.concatenate([v[:i],np.zeros(int(GAP*sr)),v[i:]])
for l in o[18:]:
    for w in l: w[1]=round(w[1]+GAP,3); w[2]=round(w[2]+GAP,3)
sf.write('voice.wav',v,sr); d=len(v)/sr+.9; json.dump({'lines':o,'dur':d},open('time.json','w')); print(round(d,1),'peak',round(np.abs(v).max(),2),[l[0][1] for l in o])
