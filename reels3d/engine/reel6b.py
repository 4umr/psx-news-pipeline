"""Reel 6, new opening: what Rs 1 lakh left at home missed last year, with the topic on screen from the first frame."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from reel5 import *
FPS=12; NH=int(END*FPS)-1; C1=T['lines'][1]['t0']-.06
CAPH=[(.05,'Agar pichle saal aap ke Rs 1 lakh'),(2.62,'ghar mein pare rahe'),(3.62,'to aap ne taqreeban'),(4.83,'Rs 12,000 chhor diye'),(6.35,'Itna munafa T-bill ne diya'),(8.80,'Lekin T-bill hai kya?'),(10.44,'Aur aap ise kaise kharid sakte hain?')]
def frame(t):
    two=t>=C1; q=t-(C1 if two else 0); z=1.02*(1+.012*q); w,h=1296/(1.2*z),2304/(1.2*z); x=648-w/2; y=min(2304-h,max(0,1740-1480*h/1920)); c=SOFT.crop((int(x),int(y),int(x+w),int(y+h))).resize((W,H),Image.BILINEAR).convert('RGBA')
    p=f'{FR}{min(int(t*FPS+1e-6),NH):04d}.png'
    if os.path.exists(p): f=Image.open(p).convert('RGBA'); f=f if f.size==(W,H) else f.resize((W,H),Image.LANCZOS); c.paste(f,(0,0),f)
    if not two:
        k=1+.05*max(0,1-abs(t-5.0)/.25)
        put(c,card(400,112,GO,G,(('T-BILLS',80,INK,56),),7,34),W/2,222); put(c,card(980,226,G,GO,(('Pichle saal aap ne taqreeban',56,WH,60),('Rs 12,000 chhor diye?',88,(255,214,110),150)),9,46),W/2,407,k)
        for a,x_,nm,vl,col in ((2.55,282,'Ghar mein rakhe','Rs 1,00,000',RD),(6.35,798,'T-bill mein','Rs 1,11,700',G2)): put(c,card(484,186,WH,col,((nm,50,INK,50),(vl,84,col,126)),8),x_,628,pop(t,a))
        src(c,'Rs 1 lakh, 1 saal (24 Dec 2026 tak), 3 mahine ke T-bills, tax se pehle.',118)
    else:
        put(c,card(640,170,GO,G,(('T-BILLS',118,INK,85),),9,50),W/2,330,pop(q,-.05)); v=pop(t,8.95); put(c,card(980,150,G,GO,(('Kya hain?',86,WH,75),),8,44),W/2,545,v)
        put(c,card(980,150,G,GO,(('Kaise kharidein?',86,WH,75),),8,44),W/2,725,pop(t,10.5)); 
    s=[q_ for q_ in CAPH if q_[0]<=t]
    if s and t<END-.15: a,s_=s[-1]; m=tx(s_,62,WH,920); z=.93+.07*pop(t,a,.16); put(c,box(m.width+70,118,34,G,WH,5),W/2,1540+37,z); put(c,m,W/2,1540,z)
    return c
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; s=Image.new('RGB',(300*len(ts),534))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((296,526),Image.LANCZOS),(300*k,0))
        s.save(B+'still.png')
    else:
        p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n; pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','18','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p:02d}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
