"""Reel 8: how many shares to hold. 100 coins = 100 test portfolios; red = down 30% or more within the year. Numbers: research/how_many."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import reel5 as M; from reel5 import *
FPS=12; NF=int(END*FPS)-1; LN=T['lines']; A0=[l['t0'] for l in LN]; E0=[l['t1'] for l in LN]; CUT=[0]+[a-.04 for a in A0[1:]]; YL=(255,214,110)
w_=lambda n,i: LN[n]['words'][i][0]
def KT(t,*k):
    if t<=k[0][0]: return k[0][1]
    for (a,p),(b,q) in zip(k,k[1:]):
        if t<=b: return p+(q-p)*S((t-a)/(b-a))
    return k[-1][1]
def reds(t):
    a=w_(2,6)-.05; b=A0[3]+.9; c=A0[5]+.15; d=A0[7]+1.5
    return KT(t,(a,0),(a+1.3,26),(b,26),(b+.9,12),(c,12),(c+.5,10),(A0[7]-.05,10),(A0[7]-.04,0),(d,0),(d+1.3,27))
CAPT=[(0,0,'Kitne shares rakhne chahiye?'),(0,5,'1, 5, ya 20?'),(0,9,'Hum ne PSX ka data dekha'),(0,15,'2012 se ab tak'),(1,0,'Asaan hai yaar!'),(1,3,'Main ne 20 shares le liye'),(1,9,'Jitne zyada, utna mehfooz!'),
(2,0,'Dekhte hain'),(2,2,'Sirf 1 share rakho'),(2,6,'to 100 mein se 26 baar'),(2,12,'1 saal ke andar'),(2,16,'paisa 30% gir gaya'),(3,0,'5 shares rakho'),(3,3,'to sirf 12 baar'),(4,0,'Aur mere 20?'),(5,0,'10 baar'),(5,2,'5 se 20 kar liye'),(5,7,'aur farq sirf 2 ka'),
(6,0,'Acha!'),(6,1,'To main 5 cement ke shares'),(6,7,'le leta hoon!'),(7,0,'Ruko'),(7,1,'5 cement ke shares?'),(7,5,'27 baar'),(7,7,'Yani 1 share jitna hi khatra'),(8,0,'Wo kyun?'),(9,0,'Kyunke ek sector ki companies'),(9,5,'aksar saath girti hain'),
(10,0,'To yaad rakho'),(10,3,'5 se 10 shares'),(10,7,'aur alag alag sector ke'),(11,0,'Aap ke paas kitne shares hain?'),(11,6,'Comment mein batayein'),(11,9,'Community ka link bio mein hai')]
CAPT=[(w_(n,i)-.02,n,s) for n,i,s in CAPT]
def cap(c,t):
    k=[q for q in CAPT if q[0]<=t+.02]
    if not k or t>E0[k[-1][1]]+.3: return
    a,n,s=k[-1]; m=tx(s,64,WH,930); z=.93+.07*pop(t,a,.16); put(c,box(m.width+70,122,34,G,WH,5),W/2,1540+37,z); put(c,m,W/2,1540,z)
def head(c,t,a,s,y=225,bg=G,col=WH,w=900): put(c,card(w,140,bg,GO if bg==G else WH,((s,88,col,70),)),W/2,y+35,pop(t,a,.18))
SRC='KSE-100 ke shares, 2012 se 2026, random chune gaye, 1 saal rakhe gaye.|Dividend shamil. Sirf wo companies jo aaj bhi listed hain.'
def count(c,t,a):
    n=round(reds(t)); v=pop(t,a)
    put(c,card(470,330,WH,RD if n else G2,(('100 mein se',56,INK,64),(f'{n} baar',138,RD if n else G2,178),('30%+ gira',56,INK,284)),10,50),790,1290,v)
def over(c,t,s):
    if s==0:
        put(c,card(980,250,G,GO,(('KITNE SHARES',112,WH,80),('RAKHNE CHAHIYE?',92,YL,186)),9,54),W/2,215,1 if t>.15 else .94+.4*t)
        if t>w_(0,9): put(c,card(640,120,WH,G,(('PSX data: 2012 se 2026',52,INK,62),),8),W/2,880,pop(t,w_(0,9)+.05))
    elif s in(1,4):
        n=20 if s==4 else min(20,max(0,int((t-CUT[1]-.35)/.085)+1)); put(c,card(430,230,WH,G2,(('Shares',54,INK,58),(str(n),138,G2,152)),9),258,420,pop(t,CUT[1]+.35) if s==1 else 1)
        if s==1 and t>w_(1,9): put(c,card(560,150,GO,G,(('"Mehfooz?"',92,INK,78),),9),330,660,pop(t,w_(1,11)))
    elif s==2:
        if t<w_(2,3)-.05: head(c,t,A0[2]+.02,'1 COIN = 1 TEST')
        else: head(c,t,w_(2,3)-.05,'SIRF 1 SHARE')
        count(c,t,w_(2,6)-.15); src(c,SRC,1700)
    elif s==3: head(c,t,A0[3]+.05,'5 SHARES'); count(c,t,A0[3]+1.78); src(c,SRC,1700)
    elif s==5: head(c,t,0,'20 SHARES'); count(c,t,A0[5]+.62); src(c,SRC,1700)
    elif s==6: head(c,t,w_(6,3),'5 CEMENT SHARES')
    elif s==7:
        head(c,t,A0[7]+.45,'5 CEMENT SHARES',bg=RD); src(c,SRC,1700)
        if t>A0[7]+1.5: count(c,t,A0[7]+1.5)
        if t>w_(7,8): put(c,card(900,140,RD,WH,(('5 CEMENT: 27   1 SHARE: 26',66,WH,70),)),W/2,260,pop(t,w_(7,8),.18))
    elif s==9: head(c,t,w_(9,1),'1 SECTOR = 1 RASSI')
    elif s==10: head(c,t,w_(10,3),'5 SE 10 SHARES',y=190); put(c,card(820,118,WH,G,(('ALAG ALAG SECTOR',72,G2,60),),8),W/2,355,pop(t,w_(10,8)))
    elif s==11:
        if t<w_(11,9)-.05: put(c,card(960,280,G,GO,(('Aap ke paas',84,WH,86),('kitne shares hain?',104,YL,196)),9,54),W/2,430,pop(t,A0[11]+.05))
        else:
            a=w_(11,9); v=pop(t,a); put(c,box(900,420,54,CR,G,8),W/2,480+35,v); lg=LOGO.resize((int(LOGO.width*.62),int(LOGO.height*.62)),Image.LANCZOS); put(c,lg,240,400,v); put(c,tx('Pakistan Investors',68,G,600),640,400,v); b=1+.03*math.sin((t-a)*7) if t>a+1 else 1
            put(c,card(560,136,G2,G2,(('Link in bio',82,WH,68),),0,68),W/2,592+35,pop(t,a+.7)*b)
def frame(t):
    s=max(k for k,a in enumerate(CUT) if a<=t+1e-6); q=t-CUT[s]; cl=s==8; z=(1.4 if cl else 1.02)*(1+.010*min(q,8)); im=BLUR if cl else SOFT
    w,h=1296/(1.2*z),2304/(1.2*z); x=648-w/2; y=min(2304-h,max(0,1740-1480*h/1920)); c=im.crop((int(x),int(y),int(x+w),int(y+h))).resize((W,H),Image.BILINEAR).convert('RGBA')
    p=f'{FR}{min(int(t*FPS+1e-6),NF):04d}.png'
    if os.path.exists(p): f=Image.open(p).convert('RGBA'); f=f if f.size==(W,H) else f.resize((W,H),Image.LANCZOS); c.paste(f,(0,0),f)
    hit=w_(9,6)+.55
    if s==9 and hit<t<hit+.35: j=7*math.sin(t*60)*(1-(t-hit)/.35); c=c.transform((W,H),Image.AFFINE,(.98,0,11+j,0,.98,19+j),Image.BILINEAR)
    over(c,t,s); cap(c,t); return c
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; r=(len(ts)+6)//7; s=Image.new('RGB',(300*7,534*r))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((296,526),Image.LANCZOS),(300*(k%7),534*(k//7)))
        s.save(B+(sys.argv[3] if len(sys.argv)>3 else 'still.png'))
    else:
        p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n
        pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','18','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p:02d}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
