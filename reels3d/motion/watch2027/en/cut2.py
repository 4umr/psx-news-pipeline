import json,numpy as np,soundfile as sf,subprocess
x,sr=sf.read('watch2027en-Algieba-en.wav'); x=x if x.ndim==1 else x.mean(1); W=json.load(open('w.json'))
h=int(.01*sr); e=np.sqrt(np.convolve(x**2,np.ones(3*h)/(3*h),'same'))[::h]; q=e<.012; keep=np.ones(len(e),bool); i=0
while i<len(e):
    if q[i]:
        j=i
        while j<len(e) and q[j]: j+=1
        if j-i>20: keep[i+7:j-9]=False
        i=j
    else: i+=1
K=np.repeat(keep,h)[:len(x)]; K=np.pad(K,(0,len(x)-len(K)),constant_values=True); y=x[K]; cum=np.concatenate([[0],np.cumsum(K)])/sr; TE=1.08; f=lambda t:round(float(cum[min(int(t*sr),len(x))]/TE+.2),3)
sf.write('t.wav',y,sr); subprocess.run(['ffmpeg','-y','-v','error','-i','t.wav','-af',f'atempo={TE},adelay=200:all=1,loudnorm=I=-15:TP=-1.5','-ar','48000','-ac','1','voice.wav'])
R="""Why watch these 5 companies in 2027?
One makes electricity, and is now moving into cars.
One saw its quarterly profit jump 74%.
And one paid Rs~14 # in cash, on every Rs~100!
This ranking is not our opinion. Whoever paid more dividend ranks higher.
Number 5, Engro # Fertilizers.
From July to September, its share of the urea market rose from 32% # to 38%.
The risk? Compared to its profit, it is the most expensive of the five.
Number 4, Hub Power.
It makes electricity, and now it is building a plant for BYD cars.
The risk? If the plant is late, so is the money.
Number 3, Attock # Petroleum. It runs petrol pumps.
Quarterly profit, up 74%!
The risk? Expensive petrol helped. If petrol gets cheaper, profit could fall too.
Number 2, Indus Motor. They make Toyota.
Car sales, up 34%.
The risk? Used car imports grew 5 times, in just one quarter.
And number 1? It pulls oil out of the ground.
Pakistan Oilfields! # Profit up 51%.
And in one year, about Rs~14 # cash on every Rs~100.
The risk? If oil gets cheaper, profit and dividend can both drop.
Remember, this is not a buy list. It is a watch list.
Who is your number 1? Tell us in the comments.
Want to join our community? The link is in bio."""
L=[l.split() for l in R.split('\n')]; assert sum(map(len,L))==len(W),(sum(map(len,L)),len(W)); out=[];k=0
for l in L:
    ws=[]
    for w in l:
        if w!='#': ws.append([w.replace('~',' '),f(W[k][0]),f(W[k][1])])
        k+=1
    out.append(ws)
G0,GAP=out[18][0][1]-.1,.7; v,s2=sf.read('voice.wav'); i=int(G0*s2); sf.write('voice.wav',np.concatenate([v[:i],np.zeros(int(GAP*s2)),v[i:]]),s2)
for l in out[18:]:
    for w in l: w[1]=round(w[1]+GAP,3); w[2]=round(w[2]+GAP,3)
d=len(v)/s2+GAP+.9; json.dump({'lines':out,'dur':d},open('time.json','w')); print(round(d,1),[l[0][1] for l in out])
