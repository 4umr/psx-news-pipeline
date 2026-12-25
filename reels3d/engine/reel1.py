import json,math,sys,glob,subprocess,os,functools
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
B=os.environ.get('REEL_B','/tmp/claude-0/s/835112288022/scratchpad/b3d/'); A='/home/user/psx-news-pipeline/assets/'; W,H,F=1080,1920,30
T=json.load(open(B+'time.json')); LN={l['n']:l for l in T['lines']}; END=T['end']
G,G2,CR,GO,RD,INK,WH=(14,70,50),(26,138,74),(253,248,236),(232,166,34),(200,55,47),(24,40,34),(255,255,255)
import txt; from roman import R
S=lambda v:0. if v<=0 else 1. if v>=1 else v*v*(3-2*v)
def pop(t,a,d=.28):               # 0 -> overshoot -> 1
    v=(t-a)/d
    return 0 if v<=0 else 1 if v>=1 else 1+2.2*(v-1)**3+1.2*(v-1)**2
@functools.lru_cache(None)
def font(k,s): return ImageFont.truetype(A+'fonts/'+{'ur':'NotoNastaliqUrdu.ttf','b':'InterDisplay-Bold.otf','m':'Inter-SemiBold.otf'}[k],s,layout_engine=ImageFont.Layout.RAQM)
@functools.lru_cache(None)
def text(s,size,col,k='ur',stroke=0,sc=(255,255,255)):
    if k=='ur': return txt.line(R[s],int(size*.80),col,'r')
    f=font(k,size); kw=dict(direction='rtl',language='ur') if k=='ur' else {}; d=ImageDraw.Draw(Image.new('L',(4,4))); b=d.textbbox((0,0),s,font=f,stroke_width=stroke,**kw); im=Image.new('RGBA',(int(b[2]-b[0])+8,int(b[3]-b[1])+8)); ImageDraw.Draw(im).text((4-b[0],4-b[1]),s,font=f,fill=col+(255,),stroke_width=stroke,stroke_fill=sc+(255,),**kw); return im
def fit(s,size,col,maxw,k='ur',**q):
    if k=='ur': return txt.fitline(R[s],int(size*.80),col,maxw,'r')
    im=text(s,size,col,k,**q)
    return im if im.width<=maxw else im.resize((maxw,int(im.height*maxw/im.width)),Image.LANCZOS)
def put(c,im,x,y,z=1.,rot=0,a=1.):
    if z<=.01 or a<=.01: return
    if z!=1: im=im.resize((max(1,int(im.width*z)),max(1,int(im.height*z))),Image.LANCZOS)
    if rot: im=im.rotate(rot,Image.BICUBIC,expand=True)
    if a<1: im=im.copy(); im.putalpha(im.getchannel('A').point(lambda v:int(v*a)))
    c.alpha_composite(im,(0,0)) if False else c.paste(im,(int(x-im.width/2),int(y-im.height/2)),im)
@functools.lru_cache(None)
def box(w,h,r=36,fill=CR,edge=G,ew=6,tail=0,sh=True):
    s=2; im=Image.new('RGBA',((w+60)*s,(h+110)*s)); d=ImageDraw.Draw(im); X,Y=30*s,20*s
    def shape(q,f):
        d.rounded_rectangle([X+q,Y+q,X+w*s-q,Y+h*s-q],max(4,r*s-q),fill=f)
        if tail: m=X+w*s*(.5+.28*tail); d.polygon([(m-26*s+q,Y+h*s-q-4),(m+26*s-q,Y+h*s-q-4),(m+tail*26*s,Y+h*s+46*s-q*1.8)],fill=f)
    if sh:
        z=Image.new('RGBA',im.size); ImageDraw.Draw(z).rounded_rectangle([X,Y+12*s,X+w*s,Y+h*s+12*s],r*s,fill=(60,40,10,70)); im.alpha_composite(z.filter(ImageFilter.GaussianBlur(12*s)))
    shape(0,edge+(255,)); shape(ew*s,fill+(255,)); return im.resize((w+60,h+110),Image.LANCZOS)
@functools.lru_cache(None)
def icon(n,z=150):
    s=4; k=z*s/100; im=Image.new('RGBA',(z*s,z*s)); d=ImageDraw.Draw(im); P=lambda *a:[(x*k,y*k) for x,y in a]
    if n=='gold':
        for x,y in ((8,56),(50,56),(29,28)): d.polygon(P((x+9,y),(x+33,y),(x+42,y+27),(x,y+27)),fill=(244,190,60)); d.polygon(P((x+9,y),(x+33,y),(x+31,y+7),(x+11,y+7)),fill=(255,224,130)); d.line(P((x+9,y),(x+33,y),(x+42,y+27),(x,y+27),(x+9,y)),fill=(150,98,10),width=int(2.4*k),joint='curve')
    if n=='plot': d.polygon(P((4,84),(26,58),(96,58),(78,84)),fill=(126,190,96)); d.line(P((4,84),(26,58),(96,58),(78,84),(4,84)),fill=(50,104,50),width=int(2.6*k),joint='curve'); d.rectangle([47*k,34*k,52*k,74*k],fill=(130,84,46)); d.rounded_rectangle([24*k,12*k,76*k,40*k],5*k,fill=(214,74,60),outline=(130,34,28),width=int(2.4*k)); f=font('b',int(15*k)); d.text((50*k,26*k),'SALE',font=f,fill=WH,anchor='mm')
    if n=='up':
        for i,h in enumerate((20,34,50)): d.rounded_rectangle([(12+24*i)*k,(88-h)*k,(28+24*i)*k,88*k],4*k,fill=(120,200,120) if i<2 else (30,140,76))
        d.line(P((8,52),(34,34),(52,40),(86,12)),fill=G+(255,),width=int(7*k),joint='curve'); d.polygon(P((92,5),(88,30),(68,12)),fill=G+(255,))
    if n=='clock': d.ellipse([6*k,6*k,94*k,94*k],fill=WH,outline=GO+(255,),width=int(9*k)); d.line(P((50,50),(50,24)),fill=G+(255,),width=int(7*k)); d.line(P((50,50),(69,60)),fill=G+(255,),width=int(7*k)); d.ellipse([45*k,45*k,55*k,55*k],fill=RD+(255,))
    if n in('coin','bad'):
        o,i,e=((244,190,60),(255,220,120),(176,118,16)) if n=='coin' else ((214,66,56),(238,110,98),(130,28,24)); d.ellipse([4*k,4*k,96*k,96*k],fill=e); d.ellipse([9*k,7*k,91*k,89*k],fill=o); d.ellipse([19*k,17*k,81*k,79*k],outline=i,width=int(4*k))
        if n=='coin': d.text((50*k,48*k),'Rs',font=font('b',int(34*k)),fill=e,anchor='mm')
        else: d.line(P((50,28),(50,58)),fill=WH,width=int(9*k)); d.polygon(P((31,50),(69,50),(50,72)),fill=WH)
    if n=='yes': d.ellipse([4*k,4*k,96*k,96*k],fill=G2+(255,)); d.line(P((27,52),(44,68),(74,34)),fill=WH,width=int(11*k),joint='curve')
    if n=='no': d.ellipse([4*k,4*k,96*k,96*k],fill=RD+(255,)); d.line(P((32,32),(68,68)),fill=WH,width=int(11*k)); d.line(P((68,32),(32,68)),fill=WH,width=int(11*k))
    if n=='safe': d.polygon(P((50,4),(90,18),(86,58),(50,96),(14,58),(10,18)),fill=GO+(255,)); d.polygon(P((50,14),(80,25),(77,54),(50,83),(23,54),(20,25)),fill=(255,226,140)); d.text((50*k,46*k),'6',font=font('b',int(44*k)),fill=G,anchor='mm')
    if n=='send': d.polygon(P((4,46),(96,6),(66,92),(46,62)),fill=WH); d.polygon(P((96,6),(46,62),(50,88),(60,70)),fill=(200,226,212)); d.line(P((4,46),(96,6),(66,92),(46,62),(4,46)),fill=G+(255,),width=int(4*k),joint='curve')
    if n=='bill': d.rounded_rectangle([16*k,6*k,84*k,94*k],5*k,fill=WH,outline=INK,width=int(3*k)); d.rectangle([16*k,6*k,84*k,26*k],fill=RD); [d.rounded_rectangle([26*k,(36+13*i)*k,(74 if i%2 else 62)*k,(41+13*i)*k],2*k,fill=(170,170,160)) for i in range(4)]
    return im.resize((z,z),Image.LANCZOS)
SET=Image.open(B+'set.png').convert('RGB').resize((1296,2304),Image.LANCZOS); SOFT=SET.filter(ImageFilter.GaussianBlur(5)); BLUR=SET.filter(ImageFilter.GaussianBlur(22))
def bg(t,z=1.,dx=0,blur=1):
    im=(BLUR if blur==2 else SOFT); w,h=int(1080*1.12/z),int(1920*1.12/z); x=int(648-w/2+dx); y=int(1190-h/2); return im.crop((x,y,x+w,y+h)).resize((W,H),Image.BILINEAR).convert('RGBA')
CL={}
for p in sorted([q for q in glob.glob(B+'clips2/*.png') if not q.endswith('_s.png')]): n,f=os.path.basename(p)[:-4].rsplit('_',1); CL.setdefault(n,{})[int(f)]=p
@functools.lru_cache(400)
def spr(p,h):
    im=Image.open(p).convert('RGBA'); return im.resize((int(im.width*h/im.height),h),Image.LANCZOS)
def who(c,n,t,x,foot,h,sx=1.,fall='Ilearner'):
    d=CL.get(n) or CL.get(fall) or next(iter(CL.values())); f=int((t-LN[int(n[1:])]['t0'])*12) if n[0]=='L' else int(t*12)%24; f=min(max(0,f),max(d)); 
    while f not in d and f>0: f-=1
    f=f if f in d else min(d); im=spr(d[f],int(h*1.111)); sh=shadow(int(h*.42)); c.paste(sh,(int(x-sh.width/2),int(foot-sh.height*.55)),sh); c.paste(im,(int(x-im.width*.48),int(foot-im.height*.968)),im)
@functools.lru_cache(None)
def shadow(w):
    im=Image.new('RGBA',(int(w*1.4),int(w*.42))); ImageDraw.Draw(im).ellipse([w*.2,w*.1,w*1.2,w*.30],fill=(96,62,20,120)); return im.filter(ImageFilter.GaussianBlur(w*.045))
CAP=[(.25,'یار! میرے پاس کچھ پیسے ہیں'),(1.8,'انویسٹ کہاں کروں؟'),(3.28,'ابو کہتے ہیں، سونا لو'),(4.4,'چچا کہتے ہیں، پلاٹ لو'),(5.52,'اور کزن کہتا ہے'),(6.4,'یہ شیئر ڈبل ہو جائے گا!'),(7.62,'رکو، رکو!'),(8.15,'پہلا سوال یہ نہیں'),(9.07,'کہ پیسہ کہاں لگانا ہے'),(10.44,'پہلا سوال یہ ہے'),(11.56,'کہ پیسہ واپس کب چاہیے؟'),(13.25,'کب؟'),(13.6,'اس سے کیا فرق پڑتا ہے؟'),(14.88,'بہت فرق پڑتا ہے'),(16.,'پچھلے انیس سال میں'),(16.97,'جس نے اسٹاک مارکیٹ میں'),(18.08,'صرف ایک سال کے لیے پیسہ رکھا'),(19.79,'اسے چار میں سے ایک بار نقصان ہوا'),(21.43,'اور جس نے پانچ سال رکھا؟'),(23.03,'دس میں سے صرف ایک بار'),(24.19,'لیکن اگر مارکیٹ گر گئی'),(25.73,'اور اسی وقت گھر میں'),(27.11,'پیسوں کی ضرورت پڑ گئی، تو؟'),(28.6,'بالکل صحیح!'),(29.31,'اس لیے پہلے'),(30.,'چھ مہینے کا خرچہ الگ رکھو'),(31.79,'جو پیسہ جلدی چاہیے'),(32.85,'اسے شیئرز میں مت ڈالو'),(34.08,'اور جو پانچ سال نہیں چاہیے'),(35.45,'صرف اس سے شیئرز شروع کرو'),(37.36,'اور میرے کزن والا شیئر؟'),(39.4,'کزن کو، یہ ویڈیو بھیج دو!'),(41.09,'تو بتائیں'),(41.54,'آپ کو پیسہ واپس کب چاہیے؟'),(43.07,'کمنٹ کریں')]
def caption(c,t,y=1470):
    k=[q for q in CAP if q[0]<=t]
    if not k or t>43.95: return
    a,s=k[-1]; im=fit(s,68,WH,920); w,h=im.width+76,124; z=.92+.08*pop(t,a,.18); put(c,box(w,h,34,G,(255,255,255),5),W/2,y+37,z); put(c,im,W/2,y,z)
def bubble(c,t,a,x,y,s,ic,rot,fill=WH,col=G,tail=1,w=430,h=190):
    z=pop(t,a)
    if z<=0: return
    r=rot+1.2*math.sin(t*2.2+a); g=Image.new('RGBA',(w+60,h+110)); g.alpha_composite(box(w,h,46,fill,G,7,tail)); m=fit(s,74,col,w-220); g.paste(m,(int(30+w*.64-m.width/2),int(20+h/2-m.height/2)),m); q=icon(ic,130); g.paste(q,(58,int(20+h/2-65)),q); put(c,g,x,y,z,r)
def panel(c,t,a,x,y,w,h,**k): z=pop(t,a,.32); put(c,box(w,h,44,**k),x,y+25,z); return z
def frame(t):
    i=max([l['n'] for l in T['lines'] if l['t0']-.10<=t] or [0]); L=LN[i]; q=t-L['t0']+.10; ease=1-(1-S(q/.35)); z=1.05-.05*ease+.018*q/4
    if i==0:
        c=bg(t,z*1.05); put(c,box(900,250,60,G,GO,8),W/2,415,1.); put(c,fit('پیسہ کہاں لگاؤں؟',118,WH,800),W/2,378,1+.02*math.sin(t*4))
        who(c,'L0',t,W/2-20,1610,1060)
        for k,(x,y,r) in enumerate(((150,700,14),(930,690,-12),(110,980,-10),(965,1000,12))): put(c,text('?',150,(RD,GO,G2,RD)[k],'b',7),x,y+14*math.sin(t*3+k),pop(t,.5+.28*k),r)
    elif i==1:
        c=bg(t,z*1.05); who(c,'L1',t,W/2-20,1610,1010); bubble(c,t,3.80,282,430,'سونا','gold',5,tail=1); bubble(c,t,4.98,800,330,'پلاٹ','plot',-4,tail=-1); bubble(c,t,6.42,W/2+175,585,'ڈبل!','up',-3,(255,240,196),RD,tail=-1,w=470)
    elif i==2:
        c=bg(t,z,30); s=S((t-7.45)/.35); who(c,'Ilearner',t,300-20*s,1590,800); who(c,'L2',t,W+420-(W+420-735)*(s+.05*math.sin(min(1,s)*math.pi)),1610,1010)
        if t<10.35:
            v=pop(t,8.5); put(c,box(620,230,56,WH,G,8),W/2,405,v); put(c,text('کہاں؟',128,G),W/2,366,v); u=S((t-9.75)/.25)
            if u>0: d=ImageDraw.Draw(c); d.line([(270,430),(270+540*u,430-100*u)],fill=RD,width=20)
        else: v=pop(t,12.42,.3); put(c,icon('clock',190),250,385,pop(t,10.6)); put(c,box(560,270,60,GO,G,8),650,410,v); put(c,text('کب؟',160,G),650,365,v*(1+.03*math.sin(t*7)))
    elif i==3: c=bg(t,z*1.3,-40,2); who(c,'L3',t,W/2-30,2010,1560); caption(c,t); return c
    elif i==4:
        c=bg(t,z*1.1,60,2); who(c,'L4',t,300,1635,690); x0,y0=W/2,555; panel(c,t,15.9,x0,y0,1000,730,fill=CR,edge=G,ew=8)
        if t>16.05:
            put(c,fit('KSE-100 میں پیسہ کتنے سال رکھا؟',58,G,860),x0,258)
            for a,y,num,n,sz,bad,tb,ta in ((18.2,390,'1',4,140,1,20.5,20.2),(21.9,655,'5',10,68,7,23.55,23.1)):
                v=pop(t,a)
                if v<=0: continue
                put(c,box(206,150,36,G,G,0,sh=False),172,y+45,v); put(c,text(num,76,WH,'b'),112,y+10,v); put(c,text('سال',62,WH),196,y+12,v)
                for k in range(n): X=(340+k*165) if n==4 else 322+k*73; b=k==bad and t>=tb; put(c,icon('bad' if b else 'coin',sz),X+(28 if n==4 else 12),y+12,pop(t,a+.1+.05*k)*(1+.28*max(0,1-abs(t-tb-.12)/.12) if b else 1))
                m=pop(t,ta); put(c,fit('4 میں سے 1 بار نقصان' if n==4 else '10 میں سے صرف 1 بار نقصان',72,RD,740),650,y+138,m)
            put(c,text('KSE-100, Dec 2007 to Dec 2026, price only. About 1 in 4 and 1 in 10',27,(96,104,98),'m'),x0,872)
    elif i==5:
        c=bg(t,z*1.1,-60,2); d=ImageDraw.Draw(c); P=[(60,300),(180,250),(290,310),(400,270),(520,400),(640,380),(760,560),(880,600),(1010,800)]; u=S((t-24.3)/1.4)*(len(P)-1); pts=P[:int(u)+1]
        if u<len(P)-1: a,b=P[int(u)],P[int(u)+1]; f=u-int(u); pts=pts+[(a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f)]
        if len(pts)>1: d.line(pts,fill=WH,width=34,joint='curve'); d.line(pts,fill=RD,width=20,joint='curve'); x,y=pts[-1]; d.ellipse([x-24,y-24,x+24,y+24],fill=RD,outline=WH,width=7)
        who(c,'L5',t,W/2-40,1620,1040); v=pop(t,26.75); put(c,icon('bill',230),905,1010-90*(1-min(1,v)),v,-9+2*math.sin(t*3)); 
        if t>26.9: put(c,box(270,110,30,RD,WH,5),895,1200,pop(t,26.95)); put(c,text('خرچہ',58,WH),895,1158,pop(t,26.95))
    elif i==6:
        c=bg(t,z*1.1,60,2); who(c,'L6',t,800,1625,740)
        for k,(a,ic,s,col) in enumerate(((29.95,'safe','چھ مہینے کا خرچہ الگ',G),(31.9,'no','جلدی چاہیے؟ شیئرز نہیں',RD),(34.3,'yes','پانچ سال بعد؟ تب شیئرز',G2))):
            v=pop(t,a,.32); y=300+222*k; sl=(1-S((t-a)/.3))*260
            if v>0: put(c,box(980,196,44,CR,col,8),W/2+sl,y+35,1); put(c,icon(ic,132),142+sl,y,v); put(c,fit(s,72,INK,760),625+sl,y,1)
    elif i==7: c=bg(t,z*1.1,0,2); who(c,'Igirl',t,850,1600,800,fall='L5'); who(c,'L7',t,380,1640,1080)
    elif i==8:
        c=bg(t,z*1.3,40,2); who(c,'L8',t,W/2-30,1960,1520); u=S((t-39.9)/1.0); put(c,icon('send',210),240+640*u,560-230*math.sin(u*math.pi)-120*u,pop(t,39.7),-12*u)
    else:
        c=bg(t,z,0); who(c,'Ilearner',t,215,1560,800); who(c,'Igirl',t+.7,875,1560,770,fall='L5'); who(c,'L9' if t<43.8 else 'Ihost',t,W/2,1625,960)
        v=pop(t,41.6); put(c,box(960,220,54,G,GO,8),W/2,365,v); put(c,fit('پیسہ واپس کب چاہیے؟',92,WH,840),W/2,328,v)
        for k,n in enumerate(('1','3','5+')): g=box(280,130,60,WH,G,7).copy(); m=txt.line(n+' saal',58,RD if k==0 else G,'r'); g.paste(m,(int(170-m.width/2),int(85-m.height/2)),m); put(c,g,210+330*k,595,pop(t,42.1+.18*k))
    caption(c,t)
    e=S((t-43.95)/.35)
    if e>0:
        o=Image.new('RGBA',(W,H),CR+(255,)); lg=LOGO; put(o,lg,W/2,600); put(o,text('PAKISTAN INVESTORS',74,G,'b'),W/2,850); put(o,fit('سوال آپ کے، تحقیق ہماری۔',84,G2,900),W/2,1010); put(o,box(640,120,60,G,G,0,sh=False),W/2,1235); put(o,text('@pakistaninvestor',52,WH,'m'),W/2,1200); put(o,fit('صرف معلومات کے لیے، سرمایہ کاری کا مشورہ نہیں',42,(96,104,98),860),W/2,1400); c=Image.blend(c.convert('RGBA'),o,e)
    return c
LOGO=Image.open(A+'logo-mark.png').convert('RGBA'); LOGO.putalpha(Image.fromarray(np.where(np.asarray(LOGO)[...,:3].min(axis=2)>236,0,np.asarray(LOGO)[...,3]).astype('uint8'))); LOGO=LOGO.resize((int(LOGO.width*300/LOGO.height),300),Image.LANCZOS)
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2].split(',')]; s=Image.new('RGB',(360*len(ts),640))
        for k,t in enumerate(ts): s.paste(frame(t).convert('RGB').resize((360,640),Image.LANCZOS),(360*k,0))
        s.save(B+'still.png')
    else:
        p,n=int(sys.argv[1]),int(sys.argv[2]); N=int(END*F); a,b=N*p//n,N*(p+1)//n; pr=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p',f'{B}part{p}.mp4'],stdin=subprocess.PIPE)
        for f in range(a,b): pr.stdin.write(frame(f/F).convert('RGB').tobytes())
        pr.stdin.close(); pr.wait()
