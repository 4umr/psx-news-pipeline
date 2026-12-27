import json,numpy as np,soundfile as sf,subprocess
x,sr=sf.read('watch2027-Algieba-ur.wav'); x=x if x.ndim==1 else x.mean(1); W=json.load(open('w.json'))
h=int(.01*sr); e=np.sqrt(np.convolve(x**2,np.ones(3*h)/(3*h),'same'))[::h]; q=e<.012; keep=np.ones(len(e),bool); i=0
while i<len(e):
    if q[i]:
        j=i
        while j<len(e) and q[j]: j+=1
        if j-i>20: keep[i+7:j-9]=False
        i=j
    else: i+=1
K=np.repeat(keep,h)[:len(x)]; K=np.pad(K,(0,len(x)-len(K)),constant_values=True); y=x[K]; cum=np.concatenate([[0],np.cumsum(K)])/sr; TE=1.12; f=lambda t:round(float(cum[min(int(t*sr),len(x))]/TE+.2),3)
sf.write('t.wav',y,sr); subprocess.run(['ffmpeg','-y','-v','error','-i','t.wav','-af',f'atempo={TE},adelay=200:all=1,loudnorm=I=-15:TP=-1.5','-ar','48000','-ac','1','voice.wav'])
R="""2027 # mein in 5 companiyon par nazar kyun rakhein?
ek bijli banati hai aur ab~gaariyan bhi banaye gi
ek ka munafa 3 mahine mein 74% # barh gaya
aur ek ne har Rs~100 # par Rs~14 # cash diya!
tarteeb hamari pasand ki nahi, jis ne zyada dividend diya woh upar
number 5, Engro Fertilizers khaad wali company
urea ki market mein is ka hissa 32 se barh kar 38% # ho gaya
khatra? munafe ke hisaab se in 5 mein sab se mehnga share yehi # hai
number 4, Hub Power bijli wali company
ab gaariyon ka plant bhi laga rahi hai BYD # # wala!
khatra? plant late hua to kamai bhi late
number 3, Attock Petroleum petrol pump wali company
3 mahine ka munafa 74% # zyada!
khatra? is mein mehnge petrol ka bhi haath hai, petrol sasta hua to munafa bhi gir sakta hai
number 2, Indus Motor Toyota wali
gaariyon ki sale 34% # barh gayi
khatra? bahar se purani gaariyan aa rahi hain, 3 mahine mein 5 guna zyada
aur number 1? yeh zameen se tel nikaalti hai
Pakistan Oilfields! # munafa 51% # upar
aur ek saal mein har Rs~100 # par taqreeban Rs~14 # cash
khatra? tel sasta hua to munafa aur dividend dono kam
yaad rakhein, yeh khareedne ki list nahi, nazar rakhne ki list hai
aap ki list mein number 1 kaun hai? comment karein"""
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
d=len(v)/s2+GAP; json.dump({'lines':out,'dur':d},open('time.json','w')); print(round(d,1),[l[0][1] for l in out])
