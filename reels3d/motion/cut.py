import json,numpy as np,soundfile as sf,subprocess
x,sr=sf.read('voice/honda-Algieba-ur.wav'); x=x if x.ndim==1 else x.mean(1); W=json.load(open('voice/honda-Algieba-ur.json'))
h=int(.01*sr); e=np.sqrt(np.convolve(x**2,np.ones(3*h)/(3*h),'same'))[::h]; q=e<.012
keep=np.ones(len(e),bool); i=0
while i<len(e):
    if q[i]:
        j=i
        while j<len(e) and q[j]: j+=1
        if j-i>24: keep[i+9:j-11]=False      # a silence longer than 0.24 s becomes 0.20 s
        i=j
    else: i+=1
K=np.repeat(keep,h)[:len(x)]; K=np.pad(K,(0,len(x)-len(K)),constant_values=True); y=x[K].copy()
cum=np.concatenate([[0],np.cumsum(K)])/sr; TE=1.10
f=lambda t:round(float(cum[min(int(t*sr),len(x))]/TE+.25),3)
sf.write('t.wav',y,sr); subprocess.run(['ffmpeg','-y','-v','error','-i','t.wav','-af',f'adelay=0,atempo={TE},adelay=250:all=1,loudnorm=I=-15:TP=-1.5','-ar','48000','-ac','1','voice.wav'])
R="""jis company ke joote aap ne zaroor pehne hon ge
das saal pehle us ke share mein ek lakh lagate
to aaj bachte sirf untees hazaar
yeh paanch naam har ghar mein hain
lekin in mein se ek ne ek lakh ke che lakh bana diye
kis ne?
number paanch Bata
ek lakh ke reh gaye untees hazaar
number chaar Honda ki gaariyan
City Civic
ek lakh ke iktalees hazaar
number teen Nestle
MilkPak # wali company
das saal baad sirf ek lakh bees hazaar
number do Abbott
dawaiyon wali company
derh lakh
aur number one?
andaza lagayein #
yeh bhi Honda hai!
lekin gaari nahi motor cycle!
ek lakh ke taqreeban che lakh!
naam ek companiyan do
gaariyon wali ka munafa gira
aur bike wali ka kai guna barh gaya
aur poori market?
teen lakh saath hazaar
yani paanch mein se chaar mashhoor naam
market se peeche reh gaye
to yaad rakhein
mashhoor naam nahi munafa dekhein
ab aap batayein
aap ke ghar ka sab se mashhoor brand kaunsa hai
comment karein
agla number usi ka nikalein ge"""
L=[l.split() for l in R.split('\n')]; n=sum(map(len,L)); print(n,len(W)); assert n==len(W)
out=[];k=0
for l in L:
    ws=[]
    for w in l:
        if w!='#': ws.append([w,f(W[k][0]),f(W[k][1])])
        k+=1
    out.append(ws)
# a held breath before the reveal
G0,GAP=out[19][0][1]-.12,.85
v,s2=sf.read('voice.wav'); i=int(G0*s2); sf.write('voice.wav',np.concatenate([v[:i],np.zeros(int(GAP*s2)),v[i:]]),s2)
for l in out[19:]:
    for w in l: w[1]=round(w[1]+GAP,3); w[2]=round(w[2]+GAP,3)
d=float(subprocess.check_output('ffprobe -v error -show_entries format=duration -of csv=p=0 voice.wav',shell=True)); json.dump({'lines':out,'dur':d},open('time.json','w'))
print(d); print('\n'.join(f"{i} {l[0][1]} {' '.join(w[0] for w in l)}" for i,l in enumerate(out)))
