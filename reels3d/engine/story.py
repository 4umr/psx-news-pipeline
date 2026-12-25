import sys; import reel1 as K; from reel1 import *; import txt
O='/home/user/psx-news-pipeline/out/reel/stories/'; os.makedirs(O,exist_ok=True); SS=2
def arch(w,h,col):
    im=Image.new('RGBA',(w*SS,h*SS)); d=ImageDraw.Draw(im); r=w*SS//2; d.pieslice([0,0,2*r,2*r],180,360,fill=col+(255,)); d.rectangle([0,r,w*SS,h*SS],fill=col+(255,)); return im.resize((w,h),Image.LANCZOS)
def bg0():
    y=np.linspace(0,1,H)[:,None,None]; a=np.array([253,248,236])*(1-y)+np.array([243,226,190])*y; im=Image.fromarray(np.broadcast_to(a,(H,W,3)).astype('uint8')).convert('RGBA'); d=ImageDraw.Draw(im)
    for x,h in ((30,150),(130,240),(870,300),(970,420)): d.rounded_rectangle([x,1250-h,x+66,1250],16,fill=(214,226,196,255))
    return im
def fig(c,who,x,foot,h):
    im=Image.open(B+f'por_{who}_final.png').convert('RGBA'); im=im.crop(im.getbbox()); im=im.resize((int(im.width*h/im.height),h),Image.LANCZOS); al=im.getchannel('A'); sh=Image.new('RGBA',im.size,(30,40,20,0)); sh.putalpha(al.point(lambda v:int(v*.28))); s2=Image.new('RGBA',(im.width+120,im.height+120)); s2.paste(sh,(60,60)); s2=s2.filter(ImageFilter.GaussianBlur(22)); c.alpha_composite(s2,(int(x-im.width/2)-60+18,max(0,foot-h-60+22))) ; c.paste(im,(int(x-im.width/2),foot-h),im)
def L(c,s,x,y,z,col,mw=900): put(c,txt.fitline(s,z,col,mw,'r'),x,y)
def head(c):
    lg=LOGO.resize((int(LOGO.width*92/LOGO.height),92),Image.LANCZOS); t=txt.line('PAKISTAN INVESTORS',42,G,'r'); w=lg.width+22+t.width; put(c,lg,W/2-w/2+lg.width/2,215); put(c,t,W/2+w/2-t.width/2,215)
def one(who,name,col,fn):
    c=bg0(); a=arch(800,960,col); c.alpha_composite(a,(140,330)); r=arch(850,985,GO if col==G else G); m=Image.new('RGBA',(W,H)); m.alpha_composite(r,(115,305)); c=Image.alpha_composite(Image.alpha_composite(bg0(),m),Image.new('RGBA',(W,H))); c.alpha_composite(a,(140,330)); fig(c,who,W/2+10,1330,960)
    d=ImageDraw.Draw(c); d.rounded_rectangle([0,1240,W,H+60],70,fill=G); d.rectangle([0,1310,W,1310+0],fill=G); d.rounded_rectangle([W/2-70,1300,W/2+70,1310],5,fill=GO); L(c,name,W/2,1420,170,WH); L(c,'Financial Expert',W/2,1560,68,(255,214,110)); L(c,'@pakistaninvestor',W/2,1665,40,(214,230,220)); head(c); c.convert('RGB').save(O+fn)
def two(fn):
    c=bg0(); m=arch(990,940,GO); c.alpha_composite(m,(45,375)); c.alpha_composite(arch(940,915,G),(70,400)); fig(c,'learner',300,1330,745); fig(c,'host',765,1330,815)
    d=ImageDraw.Draw(c); d.rounded_rectangle([0,1240,W,H+60],70,fill=G); d.rounded_rectangle([W/2-3,1320,W/2+3,1560],3,fill=GO)
    for x,n in ((285,'Abdullah'),(795,'Umer')): L(c,n,x,1390,96,WH,440); L(c,'Financial Expert',x,1500,48,(255,214,110),440)
    L(c,'@pakistaninvestor',W/2,1665,40,(214,230,220)); head(c); c.convert('RGB').save(O+fn)
one('host','Umer',GO,'story-umer.png'); one('learner','Abdullah',G,'story-abdullah.png'); two('story-both.png')
s=Image.new('RGB',(1640,960),(255,255,255)); [s.paste(Image.open(O+f).resize((540,960),Image.LANCZOS),(550*i,0)) for i,f in enumerate(('story-umer.png','story-abdullah.png','story-both.png'))]; s.save(B+'st.png')
