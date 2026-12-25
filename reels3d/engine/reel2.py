import os,sys; os.environ.setdefault('REEL_B','/tmp/claude-0/s/835112288022/scratchpad/b3d/r2/')
import reel1 as K; from reel1 import *
K.CAP[:]=[(.25,'یار! ایک ہی شیئر'),(1.17,'ایک ہی ڈیویڈنڈ'),(1.95,'پھر مجھے پیسے کم کیوں ملے؟'),(3.74,'کیونکہ تم، نان فائلر ہو'),(5.7,'تو؟ اس سے کیا ہوتا ہے؟'),(7.2,'دیکھو'),(7.84,'دس ہزار روپے کے ڈیویڈنڈ پر'),(9.58,'فائلر کا ٹیکس کٹتا ہے'),(10.76,'پندرہ سو روپے'),(11.5,'اور نان فائلر کا؟'),(12.6,'تین ہزار!'),(13.75,'پورا ڈبل'),(14.99,'تین ہزار؟'),(15.6,'یہ تو میری بریانی کے پیسے تھے!'),(17.44,'لیکن اگر کسی کی آمدنی ہی کم ہو؟'),(19.4,'وہ فائلر کیوں بنے؟'),(20.75,'ٹیکس صفر بنتا ہو'),(21.85,'تب بھی ریٹرن فائل ہو سکتی ہے'),(23.4,'بس، وقت پر کرو!'),(24.68,'کیونکہ لیٹ فائلر کی فیس'),(26.2,'ایک ہزار سے بڑھ کر'),(27.18,'پچیس ہزار ہو گئی ہے'),(28.95,'پچیس ہزار؟'),(29.75,'اتنے کی تو میری بائیک ہے!'),(31.22,'بائیک چھوڑو!'),(32.05,'پہلے چیک کرو'),(32.8,'تمہارا نام فائلر لسٹ میں ہے؟'),(34.53,'تو بتائیں'),(35.,'آپ فائلر ہیں، یا نان فائلر؟'),(36.66,'کمنٹ کریں')]
E0=37.65
@functools.lru_cache(None)
def pic(n,z):
    s=4; k=z*s/100; im=Image.new('RGBA',(z*s,z*s)); d=ImageDraw.Draw(im); R=lambda *a:[v*k for v in a]; P=lambda *a:[(x*k,y*k) for x,y in a]
    if n=='biryani':
        d.ellipse(R(4,52,96,86),fill=(226,232,230),outline=(120,140,134),width=int(2*k)); d.ellipse(R(12,54,88,78),fill=(250,252,250)); d.pieslice(R(16,24,84,94),180,360,fill=(240,176,60)); rng=np.random.default_rng(4)
        for i in range(90):
            x,y=rng.uniform(20,80),rng.uniform(28,58)
            if ((x-50)/33)**2+((y-59)/33)**2<1: a=rng.uniform(0,3.14); d.line(P((x,y),(x+4.5*math.cos(a),y+4.5*math.sin(a))),fill=((255,238,200),(255,206,90),(226,120,40))[i%3],width=int(1.7*k))
        d.ellipse(R(38,30,64,48),fill=(150,78,38)); d.ellipse(R(42,32,56,40),fill=(186,106,58)); d.line(P((62,38),(76,28)),fill=(250,240,220),width=int(4*k)); d.ellipse(R(73,23,81,31),fill=(250,240,220)); [d.ellipse(R(x,y,x+5,y+3),fill=(60,140,60)) for x,y in ((30,42),(66,50),(48,52))]
        for x in (34,50,66): d.line(P((x,20),(x-3,14),(x+3,9),(x,3)),fill=(255,255,255),width=int(2.4*k),joint='curve')
    if n=='bike':
        for x in (22,78): d.ellipse(R(x-17,50,x+17,84),outline=INK,width=int(6*k)); d.ellipse(R(x-4,63,x+4,71),fill=(150,156,152))
        d.line(P((22,67),(40,48),(62,48),(78,67)),fill=RD,width=int(6*k),joint='curve'); d.line(P((78,67),(68,30)),fill=(120,126,122),width=int(5*k)); d.line(P((60,27),(74,31)),fill=INK,width=int(5*k)); d.rounded_rectangle(R(44,34,66,49),6*k,fill=RD); d.rounded_rectangle(R(18,36,46,44),4*k,fill=INK); d.rounded_rectangle(R(38,52,60,70),4*k,fill=(130,138,134)); d.line(P((44,70),(12,74)),fill=(170,176,172),width=int(5*k)); d.ellipse(R(68,30,78,41),fill=(255,226,120),outline=INK,width=int(2*k))
    if n=='list':
        d.rounded_rectangle(R(12,6,80,94),6*k,fill=WH,outline=G,width=int(3.5*k)); d.rounded_rectangle(R(12,6,80,24),6*k,fill=G); [(d.ellipse(R(20,34+15*i,29,43+15*i),fill=G2),d.rounded_rectangle(R(36,36+15*i,70,41+15*i),2*k,fill=(176,186,180))) for i in range(4)]
        d.line(P((78,78),(95,95)),fill=GO,width=int(8*k)); d.ellipse(R(48,48,84,84),fill=(228,244,250),outline=GO,width=int(5*k)); f=font('b',int(24*k)); d.text((66*k,66*k),'?',font=f,fill=RD,anchor='mm')
    return im.resize((z,z),Image.LANCZOS)
def tag(c,s,x,y,w,h,fill,edge,col,size,z=1,rot=0,k='ur'):
    g=Image.new('RGBA',(w+60,h+110)); g.alpha_composite(box(w,h,36,fill,edge,7)); m=fit(s,size,col,w-60,k); g.paste(m,(int(30+w/2-m.width/2),int(20+h/2-m.height/2)),m); put(c,g,x,y+35,z,rot)
@functools.lru_cache(None)
def slip(name,num,col):
    g=Image.new('RGBA',(470,330)); g.alpha_composite(box(410,220,34,WH,col,8)); m=text(name,60,INK); g.paste(m,(int(235-m.width/2),int(80-m.height/2)),m); m=text(num,88,col,'b'); g.paste(m,(int(235-m.width/2),int(172-m.height/2)),m); return g
def coins(c,t,y,a,ta,red):
    for j in range(10):
        X=338+j*70; v=pop(t,a+.04*j); put(c,icon('coin',66),X,y,v); q=S((t-ta-.06*j)/.15)
        if q>0 and j<red:
            b=icon('bad',66).copy()
            if red-j<1: b=b.crop((0,0,33,66)); X-=16
            put(c,b,X,y,1,0,q)
def frame(t):
    i=max([l['n'] for l in T['lines'] if l['t0']-.10<=t] or [0]); L=LN[i]; q=t-L['t0']+.10; ease=S(q/.35); z=1.05-.05*ease+.018*q/4
    if i==0:
        c=bg(t,z*1.05); tag(c,'ڈیویڈنڈ کم کیوں ملا؟',W/2,340,930,220,G,GO,WH,112,1+.012*math.sin(t*4))
        who(c,'L0',t,W/2-20,1640,920); a=1+.03*math.sin(t*3.2); put(c,slip('دوست کو','Rs 8,500',G2),285,650,.98,4); put(c,slip('مجھے','Rs 7,000',RD),800,650,a,-4)
    elif i==1:
        c=bg(t,z,30); s=S((t-3.55)/.35); who(c,'Ilearner',t,300-20*s,1590,800); who(c,'L1',t,1500-765*(s+.05*math.sin(min(1,s)*math.pi)),1610,1010); v=(t-4.25)/.16
        if v>0: tag(c,'نان فائلر',W/2,400,700,230,WH,RD,RD,150,1.7-.7*S(v),-6)
    elif i==2: c=bg(t,z*1.3,-40,2); who(c,'L2',t,W/2-30,2010,1500)
    elif i==3:
        c=bg(t,z*1.1,60,2); who(c,'L3',t,300,1635,690); panel(c,t,7.75,W/2,555,1000,730,fill=CR,edge=G,ew=8)
        if t>7.95:
            put(c,fit('10,000 روپے ڈیویڈنڈ پر ٹیکس',66,G,840),W/2,262)
            for nm,y,col,a,ta,red,tx_,left in (('فائلر',365,G2,9.5,10.75,1.5,'Rs 1,500 tax','8,500 ملے'),('نان فائلر',640,RD,11.8,12.55,3,'Rs 3,000 tax','7,000 ملے')):
                v=pop(t,a)
                if v>0: tag(c,nm,172,y+14,236,120,col,col,WH,62,v); coins(c,t,y,a+.1,ta,red); put(c,text(tx_,60,RD,'b'),510,y+112,pop(t,ta)); put(c,text(left,62,G),860,y+112,pop(t,ta+.25))
            v=pop(t,13.75)
            if v>0: tag(c,'ڈبل!',740,1010,330,170,GO,G,G,116,v*(1+.04*math.sin(t*9)),-6)
            put(c,text('FBR rate card, tax year 2027: 15% and 30%, ordinary company dividend',25,(96,104,98),'m'),W/2,878)
    elif i==4: c=bg(t,z*1.1,0,2); who(c,'L4',t,W/2-20,1640,1060); u=S((t-16.75)/.7); put(c,pic('biryani',330),770+500*u,520-190*u,pop(t,15.55),14*u); m=pop(t,15.05); tag(c,'Rs 3,000',330,470,440,150,WH,RD,RD,84,m,5,'b')
    elif i==5: c=bg(t,z*1.1,-60,2); who(c,'L5',t,W/2-40,1620,1040); bubble(c,t,18.2,330,430,'آمدنی کم؟','coin',4,tail=1,w=520); bubble(c,t,19.4,770,640-40,'پھر کیوں؟','no',-4,(255,240,196),RD,tail=-1,w=500)
    elif i==6:
        c=bg(t,z*1.1,60,2); who(c,'L6',t,800,1625,740); hot=t>=27.15; s3=('لیٹ فیس: 25,000 روپے' if hot else 'لیٹ فیس: 1,000 روپے')
        for k,(a,ic,s,col) in enumerate(((20.8,'yes','ٹیکس صفر؟ پھر بھی ریٹرن',G2),(23.35,'clock','وقت پر فائل کرو',G),(25.0,'no',s3,RD))):
            v=pop(t,a,.32); y=300+222*k; sl=(1-S((t-a)/.3))*260; b=1+(.07*max(0,1-abs(t-27.3)/.18) if k==2 else 0)
            if v>0: put(c,box(980,196,44,CR,col,8),W/2+sl,y+35,b); put(c,icon(ic,132),142+sl,y,v); put(c,fit(s,76,RD if k==2 and hot else INK,760),625+sl,y,b)
    elif i==7: c=bg(t,z*1.1,0,2); who(c,'L7',t,W/2-20,1640,1060); tag(c,'Rs 25,000',320,400,520,170,WH,RD,RD,96,pop(t,29.0),4,'b'); v=pop(t,30.35); put(c,pic('bike',360),790+(1-min(1,v))*300,560,min(1,v),3*math.sin(t*22)*(t<30.9))
    elif i==8: c=bg(t,z*1.2,40,2); who(c,'L8',t,W/2-150,1800,1290); put(c,pic('list',360),850,560,pop(t,32.1),-5+2*math.sin(t*3))
    else:
        c=bg(t,z,0); who(c,'Ilearner',t,215,1560,800); who(c,'Igirl',t+.7,875,1560,770); who(c,'L9' if t<37.5 else 'Ihost',t,W/2,1625,960)
        tag(c,'آپ کون ہیں؟',W/2,365,820,210,G,GO,WH,110,pop(t,34.7)); tag(c,'فائلر',285,590,400,150,WH,G2,G2,84,pop(t,35.4)); tag(c,'نان فائلر',800,590,400,150,WH,RD,RD,84,pop(t,36.05))
    caption(c,t) if t<E0 else None
    e=S((t-E0)/.35)
    if e>0:
        o=Image.new('RGBA',(W,H),CR+(255,)); put(o,LOGO,W/2,600); put(o,text('PAKISTAN INVESTORS',74,G,'b'),W/2,850); put(o,fit('سوال آپ کے، تحقیق ہماری۔',84,G2,900),W/2,1010); put(o,box(640,120,60,G,G,0,sh=False),W/2,1235); put(o,text('@pakistaninvestor',52,WH,'m'),W/2,1200); put(o,fit('صرف معلومات کے لیے، ٹیکس کا مشورہ نہیں',46,(96,104,98),860),W/2,1400); c=Image.blend(c.convert('RGBA'),o,e)
    return c
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; s=Image.new('RGB',(360*len(ts),640))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((360,640),Image.LANCZOS),(360*k,0))
        s.save(B+sys.argv[3])
    else:
        p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n; pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
