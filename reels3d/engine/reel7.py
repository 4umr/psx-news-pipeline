"""Reel 7: Pakki tip? Abdullah rides one real PSX share up and down; numbers and Roman Urdu captions on top."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import reel5 as M; from reel5 import *
def L_(c,s,size,col,x,y,z=1,maxw=900): m=tx(s,size,col,maxw); put(c,m,x+m.width*z/2,y,z)
FPS=12; NF=int(END*FPS)-1; LN=T['lines']; A0=[l['t0'] for l in LN]; D2=[a for a,b,w in LN[6]['words'] if w=='ایک'][0]-.06
CUT=[0]+[a-.04 for a in A0[1:7]]+[D2]+[a-.04 for a in A0[7:]]; CLOSE=(5,10); YL=(255,214,110)
PX=[36.70,40.37,44.41,48.85,53.74,59.11,65.02,58.52,64.37,70.81,74.28,81.71,88.08,96.89,106.58,116.61,128.27,141.10,155.21,170.73,187.80,206.58,227.24,249.96,274.96,302.46,272.21,244.99,220.49,198.44,178.60,160.74,144.67,130.20,120.85,108.77,97.89,88.10,79.29,71.36,64.22,58.67,64.54,65.30,60.47,56.76,51.09,56.20,51.38,47.22,48.88]
def KT(t,*k):
    if t<=k[0][0]: return k[0][1]
    for (a,p),(b,q) in zip(k,k[1:]):
        if t<=b: return p+(q-p)*S((t-a)/(b-a))
    return k[-1][1]
def price(i): a=int(min(len(PX)-2,max(0,i))); return PX[a]+(PX[a+1]-PX[a])*min(1,max(0,i-a))
def day(s,t): return {0:lambda:KT(t,(1.75,25),(4.5,50)),2:lambda:KT(t,(A0[2]+1.9,0),(A0[2]+3.6,24),(A0[2]+4.3,25)),3:lambda:KT(t,(CUT[3],7),(CUT[3]+2.3,25)),6:lambda:KT(t,(A0[6]+.35,25),(D2-.25,41))}[s]()
CAPT=[(.12,'Ek tip'),(.96,'Rs 1 lakh'),(1.95,'Aur 5 hafte baad'),(3.11,'sirf Rs 16,000 bache'),(5.15,'Yaar!'),(5.71,'Group mein pakki khabar aayi hai'),(7.43,'Yeh share urne wala hai!'),(9.17,'Yeh share?'),(9.83,'October mein Rs 37 ka tha'),(11.8,'Aur ab'),(12.43,'Rs 302!'),
(14.13,'Dekha?'),(14.48,'5 hafton mein 8 guna!'),(16.24,'Main ne bhi le liya'),(17.61,'Acha'),(18.0,'Aur jis ne Rs 37 par liya tha'),(19.79,'wo ab kis ko bechega?'),(21.31,'Kis ko?'),(21.62,'Mujhe?'),(22.55,'Phir qeemat giri'),(23.32,'16 din, lagataar'),
(25.59,'Ek din to poori market mein'),(27.34,'sirf 1,600 shares bike'),(29.17,'Main bechna chahta tha'),(30.94,'lekin kharidaar hi nahi tha!'),(32.94,'Arif Habib ki report mein'),(34.11,'aise 21 shares dekhe gaye'),(36.33,'In mein se 18'),(37.68,'apni oonchi qeemat se'),(39.51,'40% ya us se zyada gir chuke thay'),
(42.67,'To agli tip aaye'),(43.93,'to kya karun?'),(44.82,'3 sawal poocho'),(45.62,'Company kama rahi hai'),(46.81,'ya nuqsan mein hai?'),(47.95,'Khabar PSX ki website par hai?'),(50.07,'Aur roz kitne shares bikte hain?'),(52.49,'Jawab na mile'),(53.36,'to paisa jeb mein rakho'),(55.25,'Tip nahi'),(55.77,'company dekh kar kharido'),
(57.71,'Aap ko kabhi pakki tip mili?'),(59.06,'Comment mein batayein'),(59.99,'Community ka link bio mein hai')]
def cap(c,t):
    k=[q for q in CAPT if q[0]<=t+.02]; n=max([l['n'] for l in LN if l['t0']-.1<=t] or [0])
    if not k or t>LN[n]['t1']+.3 or t<A0[n]: return
    a,s=k[-1]; m=tx(s,64,WH,930); z=.93+.07*pop(t,a,.16); put(c,box(m.width+70,122,34,G,WH,5),W/2,1540+37,z); put(c,m,W/2,1540,z)
def head(c,t,a,s,y=265,col=WH): put(c,card(900,136,G,GO,((s,74,col,68),)),W/2,y+35,pop(t,a,.18))
def tag(c,t,v,col,top,a,x=262,y=560,w=420): put(c,card(w,232,WH,col,((top,46,INK,58),(v,112,col,154)),9),x,y,pop(t,a) if a>0 else 1)
SRC1='PSX par ek asal share ka roz ka closing price, 8 Oct se 18 Dec 2026.|Naam jaan boojh kar nahi likha.'
def over(c,t,s):
    if s==0:
        i=day(0,t); v=100000*price(i)/302.46; put(c,card(980,170,RD,WH,(('PAKKI TIP?',128,WH,86),),9,54),W/2,300,1 if t>.12 else .94+.5*t)
        bad=i>25.5; tag(c,t,'Rs 1 lakh' if i<=25 else f'Rs {round(v/1000)*1000:,.0f}' if i<50 else 'Rs 16,000',RD if bad else G2,'Lagaye' if not bad else 'Bache',0,258,540,440)
        if t>4.35: src(c,SRC1,1660)
    elif s==1: head(c,t,CUT[1]+.05,'Group mein aayi "pakki khabar"')
    elif s==2:
        i=day(2,t); src(c,SRC1,172); 
        if t>9.83: tag(c,t,f'Rs {price(i):,.0f}',G2,'8 October' if i<.2 else '13 November' if i>24.9 else 'October se November',9.86,W/2,420,560)
        if t>13.35: pass
    elif s==3:
        i=day(3,t); tag(c,t,f'Rs {price(i):,.0f}',G2,'Share ki qeemat',0,262,560)
        if t>15.4: put(c,card(420,150,GO,G,(('8 GUNA',100,INK,78),),9),262,800,pop(t,15.45))
    elif s==4:
        if t>18.0: put(c,card(470,240,WH,G2,(('Us ne liya',52,INK,62),('Rs 37',112,G2,158)),9),282,440,pop(t,18.55))
        if t>19.79: put(c,card(470,240,WH,RD,(('Bechega',52,INK,62),('Rs 302',112,RD,158)),9),798,440,pop(t,19.85))
    elif s==5 and t>21.6: put(c,card(620,220,RD,WH,(('MUJHE?!',150,WH,112),),9,54),W/2,330,pop(t,21.63,.14))
    elif s==6:
        i=day(6,t); d=min(16,max(0,math.floor(i-25+.02))); tag(c,t,f'Rs {price(i):,.0f}',RD if i>25.2 else G2,'Share ki qeemat',0,262,560)
        if t>23.32: put(c,card(420,150,RD,WH,((f'{d} din neeche',72,WH,78),),8),262,800,pop(t,23.35)*(1+.05*max(0,1-abs(t-25.4)/.2)))
    elif s==7:
        src(c,'PSX, 17 November 2026: poore din mein 1,571 shares ka sauda.',172)
        if t>27.3: put(c,card(820,330,WH,RD,(('Us din bikne wale shares',58,INK,80),('1,571',190,RD,215)),10,54),W/2,460,pop(t,27.38))
    elif s==8:
        if t>31.2: put(c,card(900,250,WH,RD,(('Bechne wale zyada',66,INK,76),('Kharidaar bohat kam',84,RD,176)),9),W/2,400,pop(t,31.25))
    elif s==9:
        src(c,'Source: Arif Habib Ltd ki research, PSX data 18 Dec 2026 tak.',172)
        if t>34.9:
            v=pop(t,34.95); put(c,box(900,450,50,CR,G,7),W/2,470+35,v)
            if v>.95:
                put(c,tx('Tezi ke baad 21 shares dekhe gaye',50,INK,820),W/2,300); d=ImageDraw.Draw(c); k0=36.95
                for i in range(21):
                    x=162+(i%7)*126; y=380+(i//7)*84; r_=t>k0+.09*i and i<18; z=pop(t,34.95+.03*i,.2)*(1+.25*max(0,1-abs(t-k0-.09*i-.06)/.1)*(i<18)); h=33*z
                    d.rounded_rectangle([x-50*z,y-h,x+50*z,y+h],14,fill=(RD if r_ else (164,190,166))+(255,))
                    if r_: d.polygon([(x-15,y-9),(x+15,y-9),(x,y+15)],fill=WH+(255,))
                if t>39.4: put(c,tx('18 shares 40% ya us se zyada gire',56,RD,840),W/2,645,pop(t,39.5))
    elif s==11:
        head(c,t,44.85,'3 sawal poocho')
        for k,(a,s_) in enumerate(((45.62,'Company kama rahi hai?'),(47.95,'Khabar PSX ki website par hai?'),(50.1,'Roz kitne shares bikte hain?'))):
            v=pop(t,a); y=430+122*k
            if v>0: put(c,box(960,106,32,WH,G,6),W/2,y+35,v); put(c,box(76,76,38,GO,GO,1,0,False),122,y+35,v); put(c,tx(str(k+1),58,INK),122,y,v); (L_(c,s_,54,INK,182,y,1,800) if v>.9 else None)
    elif s==12:
        if t<55.2: put(c,card(900,260,WH,G,(('Jawab nahi?',84,RD,84),('Paisa jeb mein.',96,G2,188)),9),W/2,410,pop(t,53.4) if t>53.36 else 0)
        else:
            put(c,card(820,170,WH,RD,(('TIP',120,RD,86),),9),W/2,330,pop(t,55.25)); 
            if t>55.58: ImageDraw.Draw(c).line([W/2-190,322,W/2-190+380*S((t-55.58)/.2),322],fill=RD+(255,),width=16)
            if t>55.77: put(c,card(960,220,G,GO,(('COMPANY DEKHO',116,YL,112),),9,54),W/2,560,pop(t,55.82))
    elif s==13:
        if t<59.95: put(c,card(960,280,G,GO,(('Aap ko kabhi',84,WH,86),('pakki tip mili?',110,YL,196)),9,54),W/2,430,pop(t,57.75))
        else:
            v=pop(t,60.05); put(c,box(900,420,54,CR,G,8),W/2,480+35,v); lg=LOGO.resize((int(LOGO.width*.62),int(LOGO.height*.62)),Image.LANCZOS); put(c,lg,240,400,v); put(c,tx('Pakistan Investors',68,G,600),640,400,v); b=1+.03*math.sin((t-61)*7) if t>61 else 1
            put(c,card(560,136,G2,G2,(('Link in bio',82,WH,68),),0,68),W/2,592+35,pop(t,60.9)*b)
def frame(t):
    s=max(k for k,a in enumerate(CUT) if a<=t+1e-6); q=t-CUT[s]; cl=s in CLOSE; z=(1.4 if cl else 1.02)*(1+.010*min(q,8)); im=BLUR if cl else SOFT
    w,h=1296/(1.2*z),2304/(1.2*z); x=648-w/2; y=min(2304-h,max(0,1740-1480*h/1920)); c=im.crop((int(x),int(y),int(x+w),int(y+h))).resize((W,H),Image.BILINEAR).convert('RGBA')
    p=f'{FR}{min(int(t*FPS+1e-6),NF):04d}.png'
    if os.path.exists(p): f=Image.open(p).convert('RGBA'); f=f if f.size==(W,H) else f.resize((W,H),Image.LANCZOS); c.paste(f,(0,0),f)
    if s in(0,6) and 1.75<(t if s==0 else 9)<4.5 or s==6 and A0[6]+.4<t<D2-.3: j=5*math.sin(t*47); c=c.transform((W,H),Image.AFFINE,(.98,0,11+j,0,.98,19+4*math.sin(t*39)),Image.BILINEAR)      # the fall shakes the camera a little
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
