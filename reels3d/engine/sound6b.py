"""Sound of the new opening, joined to the finished mix with Abdullah's third sentence taken out (frames 120-226 at 30 a second)."""
import os,re; H=os.environ['REEL_B']; M=os.environ['MAIN_B']
s=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'sound6.py')).read(); a=s.index("T_=json.load"); b=s.index("def ding("); c=s.index("e=np.sqrt(np.convolve")
new='''def ding(f=1318.5): q=np.arange(int(.9*SR))/SR; return (np.sin(2*np.pi*f*q)+.5*np.sin(2*np.pi*f*1.5*q))*np.exp(-q*6)
for k,t in enumerate((2.55,6.35,8.95,10.5)): add(fx,t,popn(440+50*k),.5)
add(fx,.02,thud(),.9); add(fx,4.95,thud(),.7); add(fx,7.95,ding(),.45); add(fx,8.62,whoosh(.28),.8); add(fx,END-.26,whoosh(.26),.7)
'''
s=s[:a]+new+s[c:]; s=s.replace("m*=np.minimum(1,(END-np.arange(N)/SR)/1.2)","m*=np.minimum(1,(END-np.arange(N)/SR)/.25)")
exec(s)
x,_=sf.read(M+'mix.wav'); vm,_=sf.read(M+'voice.wav'); rms=lambda y,z:np.sqrt(np.mean(y[:len(z)][np.abs(z)>.01]**2)); h=out*(rms(x,vm[:len(x)])/rms(out,v)); print('hook gain',round(rms(x,vm[:len(x)])/rms(out,v),2),'peak',round(np.abs(h).max(),2))
A_,B_=int(120/30*SR),int(226/30*SR); f=int(.03*SR); w=np.linspace(0,1,f); j=x[:A_].copy(); j[-f:]=j[-f:]*(1-w)+x[B_-f:B_]*w; n=round(END*30)*SR//30; h=np.pad(h,(0,max(0,n-len(h))))[:n]; sf.write(H+'full.wav',np.concatenate([h,j,x[B_:]]),SR); print('seconds',(n+A_+len(x)-B_)/SR)
