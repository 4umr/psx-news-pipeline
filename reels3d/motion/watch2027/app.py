import json,subprocess,numpy as np,soundfile as sf
W=json.load(open('wj.json')); T=json.load(open('time0.json')); TE=1.1
subprocess.run(['ffmpeg','-y','-v','error','-i','joinbio-Algieba-ur.wav','-af',f'atempo={TE}','-ar','48000','-ac','1','jv.wav'])
v,s=sf.read('voice0.wav'); j,_=sf.read('jv.wav'); q=np.where(np.abs(j)>.02)[0]; a=max(0,q[0]-600); j=j[a:q[-1]+4000]
rms=lambda x:np.sqrt(np.mean(x[np.abs(x)>.01]**2)); j=j*rms(v)/rms(j); off=len(v)/s+.12; sf.write('voice.wav',np.concatenate([v,np.zeros(int(.12*s)),np.clip(j,-.95,.95)]),s)
RO='aur hamari community join karni hai? link bio mein hai'.split(); print([w[2] for w in W]); assert len(W)==len(RO),(len(W),len(RO))
f=lambda t:round(t/TE-a/s+off,3)
T['lines'].append([[r,max(f(0),f(w[0])),f(w[1])] for r,w in zip(RO,W)]); T['dur']=off+len(j)/s+.7; json.dump(T,open('time.json','w')); print(T['lines'][-1],T['dur'])
