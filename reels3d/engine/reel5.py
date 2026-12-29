"""Reel 5: edit of the three-friends argument (full scenes from the drawing machines, numbers and Roman Urdu captions on top)."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import reel1 as K, txt; from reel1 import *
FPS=15; FR=os.environ['REEL_B']+'fr/'; SRC=(112,84,44)
CUT=[0,5.99,12.2,13.12,16.04,20.4,26.06,26.84,32.4,37.2]
CAPT=[(.12,'Yaar! Sona le lo, sona!'),(1.85,'10 saal pehle ka Rs 1 lakh'),(3.74,'aaj Rs 7 lakh 70 hazar!'),(6.05,'Acha? Aur pichle 5 saal?'),(7.58,'Sona, 3 lakh 20 hazar'),(9.75,'Aur shares?'),(10.52,'3 lakh 80 hazar!'),(12.24,'5 saal kis ne poocha?'),(13.22,'Chalo, 1 saal ka batao'),(14.75,'Pichle saal kitna kamaya?'),(16.02,''),(16.42,'Woh...'),(17.05,'18 hazar ka nuqsan'),(18.6,'Mera bhi. 2 hazar ka'),(20.45,'Aur main ne hukumat ko'),(22.1,'udhaar diya, T-bills mein'),(23.8,'12 hazar ka faida!'),(26.12,'To phir jeeta kaun?'),(26.87,'Koi aik nahi'),(27.95,'Har baar jeetne wala badal jata hai'),(29.93,'Is liye sara paisa'),(31.13,'aik jagah mat rakho'),(32.42,'Aur jo paisa 1 saal mein chahiye'),(34.84,'woh sone ya shares mein'),(36.15,'bilkul nahi!'),(37.25,'Ab aap batayein'),(37.93,'Aap kis ki team mein hain?'),(39.53,'Comment karein'),(40.18,'Community ka link bio mein hai')]
@functools.lru_cache(None)
def tx(s,size,col,maxw=2000): return txt.fitline(s,size,col,maxw,'r')
@functools.lru_cache(None)
def card(w,h,fill,edge,rows,ew=7,r=40):      # rows: (text, size, colour, y)
    g=box(w,h,r,fill,edge,ew).copy()
    for s,z,c,y in rows: m=tx(s,z,c,w-50); g.paste(m,(int(30+w/2-m.width/2),int(20+y-m.height/2)),m)
    return g
@functools.lru_cache(None)
def ic(n,z):
    if n in('gold','coin','bad','no','yes'): return icon(n,z)
    s=4; k=z*s/100; im=Image.new('RGBA',(z*s,z*s)); d=ImageDraw.Draw(im)
    if n=='psx':
        for x,a,b,l,u in ((14,56,84,48,90),(41,36,66,28,74),(68,12,46,4,56)): d.rounded_rectangle([(x+7.5)*k,l*k,(x+11.5)*k,u*k],2*k,fill=G2); d.rounded_rectangle([x*k,a*k,(x+19)*k,b*k],4*k,fill=G2)
    else:
        b=(48,98,132); d.polygon([(50*k,8*k),(94*k,36*k),(6*k,36*k)],fill=b); [d.rectangle([x*k,42*k,(x+10)*k,76*k],fill=b) for x in (14,35,55,76)]; d.rounded_rectangle([6*k,80*k,94*k,91*k],2*k,fill=b)
    return im.resize((z,z),Image.LANCZOS)
def cap(c,t):
    k=[q for q in CAPT if q[0]<=t]
    if not k or t>42.35 or not k[-1][1]: return
    a,s=k[-1]; m=tx(s,62,WH,900); z=.93+.07*pop(t,a,.16); put(c,box(m.width+70,118,34,G,WH,5),W/2,1452+37,z); put(c,m,W/2,1452,z)
def src(c,s,y=172):
    L=s.split('|'); g=strip(max(text(q,26,SRC,'m').width for q in L)+44,34*len(L)+16); c.paste(g,(int(W/2-g.width/2),int(y-25)),g)
    for i,q in enumerate(L): put(c,text(q,26,SRC,'m'),W/2,y+33*i)
@functools.lru_cache(None)
def strip(w,h): g=Image.new('RGBA',(w,h)); ImageDraw.Draw(g).rounded_rectangle([0,0,w-1,h-1],16,fill=CR+(205,)); return g
Z=[1.0,1.0,1.42,1.2,1.0,1.02,1.4,1.05,1.05,1.0]
def head(c,t,a,s,y=300): v=pop(t,a); put(c,card(780,132,G,GO,((s,68,WH,66),)),W/2,y+35,v)
def frame(t):
    i=max(k for k,a in enumerate(CUT) if a<=t+1e-6); q=t-CUT[i]; z=Z[i]*(1+.012*q); im=SOFT if i not in(2,6) else BLUR
    w,h=1296/(1.2*z),2304/(1.2*z); x=648-w/2; y=min(2304-h,max(0,1740-1480*h/1920)); c=im.crop((int(x),int(y),int(x+w),int(y+h))).resize((W,H),Image.BILINEAR).convert('RGBA')
    p=f'{FR}{min(int(t*FPS+1e-6),NF):04d}.png'
    if os.path.exists(p): f=Image.open(p).convert('RGBA'); f=f if f.size==(W,H) else f.resize((W,H),Image.LANCZOS); c.paste(f,(0,0),f)
    note='24 Dec 2026 tak, tax se pehle. Sona: 24k tola, local rate.|Shares: KSE-100 with dividends. T-bills: 3-month, rolled over.'
    if i==0:
        if t<1.95: v=1-S((t-1.75)/.18); put(c,card(980,300,G,GO,(('Sona, shares',112,WH,95),('ya T-bills?',112,(255,214,110),212)),9,54),W/2,410,v*(1+.012*math.sin(t*5)))
        else:
            head(c,t,1.95,'Rs 1 lakh, 10 saal pehle'); u=S((t-4.0)/1.25); n=1+6.7*u; v=pop(t,2.6)*(1+.10*max(0,1-abs(t-5.3)/.2)); m=tx(f'Rs {n:.1f} lakh',178,RD if 0 else (150,94,6)); put(c,card(900,250,WH,GO,((f'Rs {n:.1f} lakh',176,(176,112,10),122),),9,50),W/2,535,v); src(c,note)
    elif i==1:
        head(c,t,6.6,'Rs 1 lakh, 5 saal pehle'); (src(c,note) if t>6.7 else None); win=t>11.3
        for a,x_,nm,vl,col in ((8.15,282,'Sona','3.2 lakh',(176,112,10)),(10.52,798,'Shares','3.8 lakh',G2)): v=pop(t,a); b=win and nm=='Shares'; put(c,card(470,232,WH,(GO if b else (205,200,186)),((nm,58,INK,58),(vl,108,col,150)),12 if b else 6),x_,520,v*(1.05 if b else 1))
        v=pop(t,11.3); put(c,ic('yes',104),1000,405,v)
    elif i==3: head(c,t,13.55,'Rs 1 lakh, 1 saal pehle',300)
    elif i==4:
        head(c,t,0,'Rs 1 lakh, 1 saal pehle'); src(c,note)
        for a,x_,nm,vl in ((17.1,282,'Sona','- 18,000'),(19.5,798,'Shares','- 2,000')): v=pop(t,a); put(c,card(470,232,WH,RD,((nm,58,INK,58),(vl,104,RD,150)),8),x_,520,v,3*math.sin(t*20)*max(0,1-(t-a)/.5) if t>a else 0)
    elif i==5:
        head(c,t,0,'Rs 1 lakh, 1 saal pehle'); src(c,note)
        if t<22.6:
            for x_,nm,vl in ((282,'Sona','- 18,000'),(798,'Shares','- 2,000')): put(c,card(470,232,WH,RD,((nm,58,INK,58),(vl,104,RD,150)),8),x_,520,1-S((t-22.4)/.18))
        else: v=pop(t,22.8); up=t>23.8; put(c,card(720,262,WH,G2,(('T-bills',62,INK,62),('+ 12,000' if up else 'Rs 1,00,000',136 if up else 112,G2 if up else INK,168)),10),W/2,545,v*(1+.10*max(0,1-abs(t-23.9)/.18)))
    elif i==7:
        o=S((t-30.0)/.22)
        if o<1:
            for k,(a,yr,n,nm,col) in enumerate(((27.35,'10 saal','gold','Sona',(176,112,10)),(28.0,'5 saal','psx','Shares',G2),(28.65,'1 saal','tb','T-bills',(48,98,132)))):
                v=pop(t,a); y=325+176*k
                if v>0: X=W/2-1100*o; put(c,box(900,156,40,CR,col,7),X,y+35,v); put(c,tx(yr,72,INK),X-270,y,v); put(c,ic(n,112),X+30,y,v); put(c,tx(nm,72,col),X+265,y,v)
            src(c,note)
        if t>30.05:
            u=S((t-31.1)/.5)
            if u<=0: put(c,card(420,330,INK,GO,(('Sara',88,WH,110),('paisa',88,WH,214)),8,50),W/2,500,pop(t,30.1))
            for k,(n,nm,col) in enumerate((('gold','Sona',(176,112,10)),('psx','Shares',G2),('tb','T-bills',(48,98,132)))):
                if u>0: X=W/2+(k-1)*336*(u+.06*math.sin(math.pi*u)); put(c,box(306,330,44,WH,col,8),X,500+35,1); put(c,ic(n,150),X,430); put(c,tx(nm,60,col),X,588)
    elif i==8:
        head(c,t,32.95,'1 saal mein chahiye?')
        for k,(n,nm,col) in enumerate((('gold','Sona',(176,112,10)),('psx','Shares',G2))):
            v=pop(t,34.95+.5*k); X=330+420*k; put(c,box(350,330,44,WH,RD if t>36.15 else col,8),X,535+35,v); put(c,ic(n,150),X,465,v); put(c,tx(nm,62,col),X,625,v); put(c,ic('no',130),X+150,410,pop(t,36.15+.08*k))
        if t>33.4: src(c,'2010 se ab tak, 1 saal rakhne par dono har 4 mein se 1 baar nuqsan mein rahe.|KSE-100 with dividends, sona world price in rupees')
    elif i==9:
        o=S((t-40.15)/.2)
        for a,x_,nm,col in ((38.5,205,'Team Sona',(176,112,10)),(38.9,540,'Team T-bills',(48,98,132)),(39.28,875,'Team Shares',G2)): v=pop(t,a)*(1-o); put(c,card(318,150,WH,col,((nm,56,col,75),),8),x_,650,v,2*math.sin(t*4+x_))
        if t<40.3: head(c,t,37.9,'Aap kis ki team mein?',400)
        v=pop(t,40.25); 
        if v>0:
            put(c,box(900,420,54,CR,G,8),W/2,480+35,v); lg=LOGO.resize((int(LOGO.width*.62),int(LOGO.height*.62)),Image.LANCZOS); put(c,lg,240,400,v); put(c,tx('Pakistan Investors',68,G,600),640,400,v); b=1+.03*math.sin((t-40.9)*7) if t>40.9 else 1
            put(c,card(560,136,G2,G2,(('Link in bio',82,WH,68),),0,68),W/2,592+35,pop(t,41.1)*b)
    cap(c,t); return c
NF=int(END*FPS)-1
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; r=(len(ts)+6)//7; s=Image.new('RGB',(300*7,534*r))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((296,526),Image.LANCZOS),(300*(k%7),534*(k//7)))
        s.save(B+'still.png')
    else:
        p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n; pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
