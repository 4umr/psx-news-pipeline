"""Reel 6: T-bills from start to finish. Three friends act it out; chapters, numbers and Roman Urdu captions on top."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import reel5 as M; from reel5 import *
FPS=12; NF=int(END*FPS)-1; BL=(48,98,132); NEW=os.environ.get('NEW_OPENING')=='1'; SH0=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18,19,20,21,22,23,24]
A0=[l['t0'] for l in T['lines']]; CUT=[max(0,A0[n]-.04) if n else 0 for n in SH0]
CLOSE=(2,5,7,9,11,14,18,21); FT={2:2000,5:2000,7:1980,9:2000,11:2000,14:1980,18:1990,21:1980}
CAPT=[(.12,'Yaar, mere paas Rs 1 lakh hain'),(2.62,'Risk nahi lena'),(3.92,'Lekin ghar mein pare pare'),(5.88,'inki qeemat kam ho rahi hai'),(7.45,'Kya karun?'),(8.55,'Hukumat ko udhaar de do!'),(10.42,'Hukumat ko?'),(11.05,'Main?'),(12.32,'Ji! Mujhe paise chahiyen'),
(14.53,'Isi ko T-bill kehte hain'),(16.0,'yani Treasury Bill'),(18.0,'Hukumat ka kharch'),(19.15,'aamdani se zyada hota hai'),(20.95,'To thore waqt ke liye udhaar leti hai'),(23.28,'Banks se bhi'),(24.42,'aur aap se bhi'),(25.82,'Aur mujhe kya milega?'),
(27.12,'Aaj taqreeban Rs 88,602 do'),(30.2,'Ek saal baad poore Rs 1 lakh lo'),(32.84,'Yehi farq aap ka munafa hai'),(35.42,'Ek saal?'),(36.45,'Is se kam waqt nahi?'),(37.88,'Hai na!'),(38.35,'Pakistan mein 4 T-bills hain'),(40.48,'1 mahina'),(41.58,'3 mahine'),(42.62,'6 mahine'),(43.68,'aur 12 mahine'),(44.72,'Is se lamba udhaar'),(46.68,'PIB kehlata hai'),
(48.45,'Aur rate kaun tay karta hai?'),(50.53,'Neelami!'),(51.12,'State Bank har 2 hafte baad'),(53.48,'budh ko neelami karta hai'),(54.94,'Jo sasta udhaar de'),(56.52,'hukumat pehle usi se leti hai'),(58.38,'23 December ko, ek hi din mein'),(60.9,'Rs 1,150 arab uthaye'),(63.28,'To main kaise kharidun?'),
(64.94,'Sirf Rs 5,000 se shuru kar sakte ho'),(68.0,'State Bank ki website'),(69.74,'InvestPak par account banao'),(71.8,'ya apne bank se kaho'),(73.15,'Raqam likho'),(74.44,'aur non-competitive boli chuno'),(77.0,'Yani jo rate neelami mein tay ho'),(79.48,'wohi aap ka'),
(81.1,'Ab kaam ki baat'),(82.2,'T-bill ka rate'),(83.28,'maeeshat ka thermometer hai'),(84.95,'Rate upar jaye to'),(86.4,'mehngai aur sood barhne ka dar'),(89.15,'Rate neeche aaye to'),(90.58,'qarza sasta'),(91.45,'aur companiyon ke liye aasani'),(93.38,'Aur shares ka is se kya taluq?'),
(96.42,'Hum ne 20 saal ka data dekha'),(98.62,'Jab rate gir rahe thay'),(100.3,'agle 6 mahine mein market'),(101.95,'19 mein se 19 baar upar gayi'),(104.42,'Aur jab rate barh rahe thay'),(105.84,'aur market kamzor thi'),(107.4,'to shares 12 mein se sirf 4 baar'),(110.0,'T-bills se jeete'),(111.56,'Aur abhi?'),(112.96,'Abhi rate barh rahe hain'),(114.38,'To sab bech kar T-bills le lun?'),
(117.78,'Nahi!'),(118.55,'2006 se ab tak Rs 1 lakh'),(121.4,'T-bills mein 9.8 lakh bana'),(124.0,'aur shares mein 17 lakh'),(126.52,'Dono ka kaam alag hai'),(128.0,'Jo paisa 1-2 saal mein chahiye'),(130.65,'ya achay mauqe ke intezar mein hai'),(133.03,'wo T-bills mein'),(134.4,'Aur lambe arse ka paisa'),(136.5,'shares mein'),(137.9,'Aur koi nuqsan?'),
(139.8,'3 baatein yaad rakho'),(141.0,'Munafe par tax katta hai'),(143.5,'Mehngai munafe ka bara hissa kha jati hai'),(146.92,'Aur waqt se pehle becho'),(148.86,'to qeemat kam mil sakti hai'),(150.76,'Aur agar sood se bachna hai'),(152.82,'to hukumat ke Ijarah Sukuk dekho'),(155.88,'Wah!'),(156.75,'Aaj se hukumat meri qarzdaar hai!'),
(160.2,'Agli neelami 6 January ko hai'),(162.32,'Video save kar lein'),(163.7,'Community ka link bio mein hai')]
if NEW: CAPT=[q for q in CAPT if not 3.9<q[0]<7.4]
CH=((0,'Shuru'),(14.53,'T-bill kya hai?'),(27.12,'Kitna milta hai?'),(37.88,'4 qismein'),(50.53,'Neelami'),(64.94,'Kaise kharidein?'),(81.1,'Rate kya batata hai?'),(96.42,'T-bills aur shares'),(126.52,'Portfolio mein kaam'),(139.8,'3 baatein yaad rakho'),(155.88,'Aakhir'))
def bar(c,t):
    d=ImageDraw.Draw(c); n=len(CH); x0,x1=60,1020; g=8; w=(x1-x0-g*(n-1))/n
    for k,(a,_) in enumerate(CH):
        b=CH[k+1][0] if k<n-1 else END; u=max(0,min(1,(t-a)/(b-a))); x=x0+k*(w+g); d.rounded_rectangle([x,112,x+w,122],5,fill=(206,184,138,255))
        if u>.02: d.rounded_rectangle([x,112,x+max(10,w*u),122],5,fill=G+(255,))
def cap(c,t):
    k=[q for q in CAPT if q[0]<=t]; n=max([l['n'] for l in T['lines'] if l['t0']-.1<=t] or [0])
    if not k or t>T['lines'][n]['t1']+.35: return
    a,s=k[-1]; m=tx(s,62,WH,920); z=.93+.07*pop(t,a,.16); put(c,box(m.width+70,118,34,G,WH,5),W/2,1540+37,z); put(c,m,W/2,1540,z)
def chapter(c,t,k,y=250): a,s=CH[k]; put(c,card(880,128,G,GO,((s,70,WH,64),)),W/2,y+35,pop(t,a+.05))
def L_(c,s,size,col,x,y,z=1,maxw=900):            # left-aligned text
    m=tx(s,size,col,maxw); put(c,m,x+m.width*z/2,y,z)
@functools.lru_cache(None)
def cal(day,mon,z):
    g=box(z,z,34,WH,G,7).copy(); d=ImageDraw.Draw(g); d.rounded_rectangle([30,20,30+z,20+int(z*.32)],34,fill=RD); d.rectangle([30,20+int(z*.18),30+z,20+int(z*.32)],fill=RD); d.rounded_rectangle([30,20,30+z,20+z],34,outline=G,width=7)
    for s,k,c_,y in ((mon,.20,WH,.17),(day,.50,INK,.65)): m=tx(s,int(z*k),c_,z-24); g.paste(m,(int(30+z/2-m.width/2),int(20+z*y-m.height/2)),m)
    return g
def dots(c,x,y,n,good,t,a,dt,cols):
    d=ImageDraw.Draw(c); per=10 if n>12 else 6
    for i in range(n):
        v=pop(t,a+dt*i,.2)
        if v<=0: continue
        r=15*v; px=x+(i%per)*38; py=y+(i//per)*36; d.ellipse([px-r,py-r,px+r,py+r],fill=(cols[0] if i<good else cols[1])+(255,))
RATES=((40.48,'1 mahina','12.25%',242),(41.58,'3 mahine','12.47%',246),(42.62,'6 mahine','12.69%',251),(43.68,'12 mahine','12.90%',255))
def over(c,t,s):
    n=SH0[s]
    if n==0:
        if NEW: put(c,card(900,150,G,GO,(('Rs 1 lakh kahan rakhein?',72,WH,75),)),W/2,390,pop(t,.1) if t<4 else 1)
        elif t<2.45: v=1-S((t-2.27)/.16); put(c,card(980,330,G,GO,(('T-BILLS',150,(255,214,110),112),('shuru se aakhir tak, asaan alfaaz mein',52,WH,248)),9,54),W/2,440,v*(1+.010*math.sin(t*5)))
        elif t>5.88: put(c,card(820,240,WH,RD,(('Mehngai, saalana',56,INK,62),('9.7%',128,RD,160)),8),W/2,430,pop(t,5.95)); src(c,'Mehngai (CPI), November 2026')
    elif n==4:
        chapter(c,t,1)
        if 18.0<t<23.3:
            o=1-S((t-23.1)/.18); v=pop(t,18.05)*o; put(c,box(900,300,40,CR,G,6),W/2,560+35,v)
            if v>.95:
                for a,y,nm,w,col in ((18.2,500,'Kharch',560,RD),(19.55,620,'Aamdani',400,G2)):
                    u=S((t-a)/.6); L_(c,nm,52,INK,130,y); d=ImageDraw.Draw(c); u>.02 and d.rounded_rectangle([385,y-34,385+w*u,y+34],14,fill=col+(255,))
        if t>=23.28:
            put(c,card(400,150,G,GO,(('HUKUMAT',66,WH,74),)),W/2,500,pop(t,23.3)); d=ImageDraw.Draw(c)
            for a,x,nm in ((23.3,280,'Banks'),(24.42,800,'Aap')):
                put(c,card(330,140,WH,BL if x<500 else G2,((nm,66,INK,70),)),x,720,pop(t,a)); u=S((t-a-.15)/.35)
                if u>.05: x1,y1,x2,y2=x,632,540+(-70 if x<500 else 70),572; xe,ye=x1+(x2-x1)*u,y1+(y2-y1)*u; d.line([x1,y1,xe,ye],fill=G+(255,),width=10); d.ellipse([xe-14,ye-14,xe+14,ye+14],fill=GO+(255,))
    elif n==6:
        chapter(c,t,2,262); src(c,'12 mahine ka T-bill, SBP neelami 23 Dec 2026 ke rate par, tax se pehle.')
        put(c,card(470,240,WH,RD,(('Aaj do',56,INK,62),('Rs 88,602',98,RD,160)),8),282,540,pop(t,28.2)); put(c,card(470,240,WH,G2,(('1 saal baad lo',56,INK,62),('Rs 1,00,000',90,G2,160)),8),798,540,pop(t,30.8))
        if t>32.84: u=S((t-32.9)/.9); put(c,card(760,190,G2,GO,((f'+ Rs {11398*u:,.0f} munafa',84,WH,95),),8,50),W/2,795,pop(t,32.86)*(1+.08*max(0,1-abs(t-33.9)/.2)))
    elif n==8:
        chapter(c,t,3,262); d=ImageDraw.Draw(c)
        if t<46.6:
            src(c,'Saalana rate, SBP neelami 23 Dec 2026, tax se pehle.')
            for k,(a,nm,r_,h) in enumerate(RATES):
                v=pop(t,a)
                if v>0: x=168+248*k; hh=int(h*min(1.06,v)); d.rounded_rectangle([x-84,642-hh,x+84,642],18,fill=(G2 if k<3 else GO)+(255,)); put(c,tx(r_,50,WH,160),x,642-hh+42,min(1,v)); put(c,card(226,86,WH,G,((nm,40,INK,43),),5,24),x,722,v)
        else: put(c,card(900,330,CR,G,(('1 saal tak: T-bill',72,G2,95),('Us se lamba: PIB',72,BL,190),('(Pakistan Investment Bond)',44,INK,272)),8),W/2,560,pop(t,46.65))
    elif n==10:
        chapter(c,t,4)
        if t<54.9:
            put(c,cal('Budh','HAR 2 HAFTE',340),W/2,570,pop(t,51.4))
        elif t<58.38:
            v=pop(t,54.95); put(c,box(900,372,40,CR,G,6),W/2,540+35,v)
            if v>.95:
                put(c,tx('Misaal: kaun kitne rate par udhaar dega?',44,SRC,840),W/2,398)
                for k,(nm,r_,ok) in enumerate((('Bank A','12.80%',1),('Bank B','12.90%',1),('Bank C','13.10%',0))): y=480+88*k; L_(c,nm,58,INK,140,y); put(c,tx(r_,62,INK),600,y); put(c,ic('yes' if ok else 'no',76),890,y,pop(t,56.5+.35*k))
        else: src(c,'SBP neelami, 23 Dec 2026'); put(c,cal('23','DECEMBER',210),225,560,pop(t,58.42)); u=.05+.95*S((t-59.75)/1.9); put(c,card(640,250,WH,G2,(('Ek din mein',54,INK,62),(f'Rs {1150*u:,.0f} arab',100,G2,165)),9),690,560,pop(t,59.7))
    elif n==12:
        chapter(c,t,5,262); src(c,'State Bank: InvestPak portal aur app')
        rows=((64.98,'Kam se kam Rs 5,000'),(68.05,'InvestPak account, ya apna bank'),(73.15,'Raqam aur muddat likho'),(74.95,'Non-competitive boli chuno'))
        for k,(a,s_) in enumerate(rows):
            v=pop(t,a); y=392+100*k
            if v>0: put(c,box(900,90,30,WH,G,5),W/2,y+35,v); put(c,box(68,68,34,GO,GO,1,0,False),142,y+35-0,v); put(c,tx(str(k+1),50,INK),142,y,v); (L_(c,s_,54,INK,210,y,1,740) if v>.9 else None)
    elif n==13:
        chapter(c,t,6)
        if t>82.6:
            v=pop(t,82.65); put(c,box(940,350,44,CR,G,6),W/2,570+35,v)
            if v>.95:
                d=ImageDraw.Draw(c); lv=.5+.42*S((t-85)/.9)-.80*S((t-89.2)/1.0); col=RD if lv>.62 else G2 if lv<.38 else GO; x=165; d.rounded_rectangle([x-24,420,x+24,690],24,fill=WH+(255,),outline=INK+(255,),width=6); d.ellipse([x-46,646,x+46,738],fill=col+(255,),outline=INK+(255,),width=6); d.rounded_rectangle([x-12,672-230*lv,x+12,690],12,fill=col+(255,))
                if t<84.95: put(c,tx('T-bill ka rate =',62,INK,690),600,535); put(c,tx('maeeshat ka thermometer',62,G2,690),600,620)
                for a,y,h1,h2,q in ((84.95,480,'Rate upar','Mehngai aur sood barhne ka dar',RD),(89.15,645,'Rate neeche','Qarza sasta, companiyon ko aasani',G2)):
                    if t>a: z=pop(t,a); put(c,tx(h1,66,q,640),600,y-32,z); put(c,tx(h2,46,INK,690),600,y+34,z)
    elif n==15:
        chapter(c,t,7,262); src(c,'Hamari research, 2006 se 2026. Shares: KSE-100 with dividends.')
        for a,x,h1,h2,num,col,nn,g_,ta in ((98.62,282,'Rate gir rahe thay','6 mahine mein market upar','19 / 19',G2,19,19,101.95),(104.42,798,'Rate barhe, market girti','shares T-bills se jeete','4 / 12',RD,12,4,108.2)):
            v=pop(t,a); put(c,card(490,384,WH,col,((h1,48,INK,48),(num if t>ta else '?',112,col,146),(h2 if t>ta else ' ',42,INK,234)),8),x,565,v)
            if t>ta: dots(c,x-(171 if nn>12 else 95),634,nn,g_,t,ta,.05,(G2,(214,150,142)))
    elif n==16 and t>112.9: put(c,card(840,240,WH,RD,(('12 mahine ka T-bill',54,INK,62),('12.90%',120,RD,160)),8),W/2,430,pop(t,112.98)); src(c,'SBP neelami, 23 Dec 2026. Policy rate 12%.')
    elif n==19:
        src(c,'Jan 2006 se Dec 2026, tax se pehle. Shares: KSE-100 with dividends.|Guzra hua record hai, aage ki guarantee nahi.'); d=ImageDraw.Draw(c)
        put(c,card(820,120,G,GO,(('2006 ka Rs 1 lakh, aaj',64,WH,60),)),W/2,322,pop(t,118.6))
        for a,x,nm,val,h,col in ((121.45,330,'T-bills',9.8,158,BL),(124.05,750,'Shares',17.1,276,G2)):
            u=S((t-a)/.9)
            if u>.02: d.rounded_rectangle([x-150,672-h*u,x+150,672],22,fill=col+(255,)); put(c,tx(f'{val*u:.1f} lakh',70,WH,280),x,672-h*u+58 if h*u>100 else 647); put(c,tx(nm,58,INK),x,706)
    elif n==20:
        chapter(c,t,8)
        for a,x,nm,l1,l2,col,b in ((128.0,282,'T-bills','1-2 saal ka paisa','Mauqe ka intezar',BL,130.7),(134.42,798,'Shares','Lambe arse','ka paisa',G2,134.42)): put(c,card(480,400,WH,col,((nm,84,col,85),(l1,50,INK,205),(l2 if t>b else ' ',50,INK,290)),9),x,600,pop(t,a))
        for a,x,n_ in ((133.03,282,'yes'),(136.5,798,'yes')): put(c,ic(n_,100),x+200,415,pop(t,a))
    elif n==22:
        if t<150.72:
            chapter(c,t,9)
            for k,(a,s_) in enumerate(((141.02,'Munafe par tax katta hai'),(143.52,'Mehngai (9.7%) bara hissa kha jaye'),(146.95,'Jaldi becho to qeemat kam mil sakti hai'))):
                v=pop(t,a); y=430+132*k; put(c,box(940,116,34,WH,RD,6),W/2,y+35,v); put(c,ic('bad',82),128,y,v); (L_(c,s_,52,INK,190,y,1,770) if v>.9 else None)
        else: put(c,card(880,128,G,GO,(('Sood se bachna hai?',70,WH,64),)),W/2,285,pop(t,150.8)); put(c,card(900,320,WH,G2,(('GOP Ijarah Sukuk',88,G2,100),('Hukumat ka Islami option',52,INK,195),('Rs 5,000 se',52,INK,262)),9),W/2,570,pop(t,152.85))
    elif n==24:
        if t<162.3: put(c,cal('6','JANUARY',330),W/2,600,pop(t,160.5)); put(c,card(700,124,G,GO,(('Agli neelami',72,WH,62),)),W/2,320,pop(t,160.25))
        elif t<163.7: put(c,card(820,230,GO,G,(('SAVE KAR LEIN',104,INK,115),),9,50),W/2,560,pop(t,162.35))
        else:
            v=pop(t,163.75); put(c,box(900,420,54,CR,G,8),W/2,480+35,v); lg=LOGO.resize((int(LOGO.width*.62),int(LOGO.height*.62)),Image.LANCZOS); put(c,lg,240,400,v); put(c,tx('Pakistan Investors',68,G,600),640,400,v); b=1+.03*math.sin((t-164.6)*7) if t>164.6 else 1
            put(c,card(560,136,G2,G2,(('Link in bio',82,WH,68),),0,68),W/2,592+35,pop(t,164.4)*b)
def frame(t):
    s=max(k for k,a in enumerate(CUT) if a<=t+1e-6); q=t-CUT[s]; cl=SH0[s] in CLOSE; z=(1.4 if cl else 1.02)*(1+.010*min(q,8)); im=BLUR if cl else SOFT
    w,h=1296/(1.2*z),2304/(1.2*z); x=648-w/2; y=min(2304-h,max(0,1740-1480*h/1920)); c=im.crop((int(x),int(y),int(x+w),int(y+h))).resize((W,H),Image.BILINEAR).convert('RGBA')
    p=f'{FR}{min(int(t*FPS+1e-6),NF):04d}.png'
    if os.path.exists(p): f=Image.open(p).convert('RGBA'); f=f if f.size==(W,H) else f.resize((W,H),Image.LANCZOS); c.paste(f,(0,0),f)
    if NEW and 7.3<t<CUT[1]: c=c.crop((120,345,120+880,345+1564)).resize((W,H),Image.LANCZOS)      # closer after the cut
    bar(c,t); over(c,t,s); cap(c,t); return c
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; r=(len(ts)+6)//7; s=Image.new('RGB',(300*7,534*r))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((296,526),Image.LANCZOS),(300*(k%7),534*(k//7)))
        s.save(B+(sys.argv[3] if len(sys.argv)>3 else 'still.png'))
    else:
        if sys.argv[1]=='range': a,b,p=map(int,sys.argv[2:5])
        else: p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n
        pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','18','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p:02d}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
