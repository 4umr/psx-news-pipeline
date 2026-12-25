import json,subprocess,numpy as np,librosa,soundfile as sf
SR=48000; D='vo2/filer-'
src={'a':'Fenrir-a','h':'Algieba-h','g':'Sulafat-g'}; X={}; W={}
for k,f in src.items():
    X[k],_=librosa.load(D+f+'.wav',sr=SR); W[k]=json.load(open(D+f+'.json'))
    f0=librosa.pyin(librosa.resample(X[k],orig_sr=SR,target_sr=16000),fmin=70,fmax=420,sr=16000)[0]; print(k,'pitch',round(float(np.nanmedian(f0))))
def quiet(k,a,b):      # middle of the quietest stretch between two times
    x=X[k]; h=480; e=[np.sqrt(np.mean(x[i:i+2400]**2)) for i in range(int(a*SR),int(b*SR)-2400,h)]; return a+(int(np.argmin(e))*h+1200)/SR
def cut(k,a,b):       # middle of the longest silence between two times
    x=X[k]; h=480; e=np.array([np.sqrt(np.mean(x[i:i+960]**2)) for i in range(int(a*SR),int(b*SR)-960,h)])<.012; best=(0,0); i=0
    while i<len(e):
        j=i
        while j<len(e) and e[j]: j+=1
        if j-i>best[0]: best=(j-i,i)
        i=j+1
    print('silence',k,round(best[0]*h/SR,2)); return a+(best[1]+best[0]/2)*h/SR
a1,a2,a3=cut('a',3.3,4.6),cut('a',5.6,7.0),cut('a',9.0,10.5); h1,h2,h3=cut('h',1.5,3.2),cut('h',10.1,11.6),cut('h',19.6,20.9); g1=cut('g',3.1,4.2); E={k:len(X[k])/SR for k in X}
L=[('a',0,a1),('h',0,h1),('a',a1,a2),('h',h1,h2),('a',a2,a3),('g',0,g1),('h',h2,h3),('a',a3,E['a']),('g',g1,E['g']),('h',h3,E['h'])]
gap=[.10,.24,.14,.18,.12,.18,.18,.12,.12,.26]; T=0.15; out=[]; mix=np.zeros(int(SR*60)); 
for n,((k,s,e),g) in enumerate(zip(L,gap)):
    x=X[k][int(s*SR):int(e*SR)].copy(); h=480; env=np.array([np.sqrt(np.mean(x[i:i+960]**2)) for i in range(0,len(x),h)]); q=env<.010
    keep=np.ones(len(x),bool); i=0; first=True
    while i<len(q):
        if q[i]:
            j=i
            while j<len(q) and q[j]: j+=1
            mx=0 if (i==0 or j==len(q)) else .24; m=.05
            if (j-i)*h/SR>mx+2*m:
                keep[int(i*h+(m+mx/2)*SR):min(len(x),int(j*h-(m+mx/2)*SR))]=False
            i=j
        else: i+=1
    cum=np.cumsum(keep)/SR; y=x[keep]; sp=1.07; pit=1.0; sf.write('r2/t.wav',y,SR)
    subprocess.run(['ffmpeg','-y','-v','error','-i','r2/t.wav','-af',f'asetrate={int(SR*pit)},aresample={SR},atempo={sp/pit:.4f}','r2/t2.wav'],check=True); y,_=sf.read('r2/t2.wav'); y=y/np.percentile(np.abs(y),99.5)*.62
    ff=int(.012*SR); y[:ff]*=np.linspace(0,1,ff); y[-ff:]*=np.linspace(1,0,ff); T+=g; mp=lambda t:float(cum[min(len(cum)-1,max(0,int((t-s)*SR)))])/sp
    w=[(round(T+mp(a),2),round(T+mp(b),2),t) for a,b,t,_ in W[k] if s-.15<=(a+b)/2<e]; mix[int(T*SR):int(T*SR)+len(y)]+=y; out.append({'n':n,'who':k,'t0':round(T,3),'t1':round(T+len(y)/SR,3),'words':w}); print(n,k,round(T,2),round(T+len(y)/SR,2),' '.join(f'{t}@{a}' for a,b,t in w)); T+=len(y)/SR
sf.write('r2/voice.wav',mix[:int((T+1.9)*SR)],SR); json.dump({'end':round(T+1.8,2),'lines':out},open('r2/time.json','w'),ensure_ascii=False); print('total',round(T+1.8,2))
