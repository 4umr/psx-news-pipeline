import pandas as pd, reel1 as K; from reel1 import *
W,H=K.W,K.H=1080,1350; import txt; O='/home/user/psx-news-pipeline/out/reel/swipe-1-roman/'; os.makedirs(O,exist_ok=True)
d=pd.read_csv(B+'kse.csv'); d.columns=['d','c'][:len(d.columns)] if len(d.columns)==2 else d.columns; s=pd.Series(d.iloc[:,1].values,pd.to_datetime(d.iloc[:,0])); s=s[s.index>='2007-12-01']; m=s.groupby(s.index.to_period('M')).last(); R={}
for y in (1,2,3,5,7): r=(m.shift(-12*y)/m-1).dropna(); R[y]=(int((r<0).sum()),len(r),r.min(),r.median()); print(y,R[y][:2],f'{(r<0).mean():.1%} worst {r.min():.0%} median {r.median():.0%}')
assert R[1][:2]==(58,217) and R[5][:2]==(17,169) and R[7][0]==0
SRC='KSE-100 month ends, Dec 2007 to 24 Dec 2026. Index only, dividends not included.'
def base(n,blur=5,dark=0):
    im=SET.filter(ImageFilter.GaussianBlur(blur)).crop((60,620,1236,2090)).resize((W,H),Image.LANCZOS).convert('RGBA')
    if n<6: put(im,box(150,64,32,WH,G,4,sh=False),105,108); put(im,text(f'{n}/6',34,G,'b'),105,73)
    put(im,text('@pakistaninvestor',34,G,'m'),W-190,72); return im
def ch(c,name,f,x,foot,h):
    im=spr(CL[name][f],int(h*1.111)); sh=shadow(int(h*.42)); c.paste(sh,(int(x-sh.width/2),int(foot-sh.height*.55)),sh); c.paste(im,(int(x-im.width*.48),int(foot-im.height*.968)),im)
def T(c,s,x,y,size,col=INK,mw=940,k='r'): put(c,txt.fitline(s,size,col,mw,'r') if k!='m' else fit(s,size,col,mw,'m'),x,y)
def card(c,x,y,w,h,fill=CR,edge=G,ew=8): put(c,box(w,h,44,fill,edge,ew),x,y+35)
def save(c,n): c.convert('RGB').save(f'{O}slide-{n}.png')
# 1 cover
c=base(1); card(c,W/2,330,960,350,G,GO); T(c,'1 saal ya 5 saal?',W/2,275,108,WH,860); T(c,'PSX ka 19 saal ka record dekho',W/2,415,54,(255,226,140),840); ch(c,'L3',8,330,1275,690); ch(c,'L2',50,725,1285,740); a=Image.new('RGBA',(400,400)); q=ImageDraw.Draw(a); q.ellipse([10,10,390,390],fill=G+(255,),outline=GO+(255,),width=18); q.line([(160,110),(250,200),(160,290)],fill=WH,width=40,joint='curve'); put(c,a.resize((112,112),Image.LANCZOS),1000,1235); save(c,1)
# 2
c=base(2); card(c,W/2,500,980,690); T(c,'Agar paisa sirf 1 saal rakha?',W/2,250,64,G,880)
for j in range(4): put(c,icon('bad' if j==2 else 'coin',190),210+j*220,440)
T(c,'4 mein se 1 baar nuqsan',W/2,640,76,RD,880); T(c,'217 mein se 58 baar',W/2,765,50,INK); ch(c,'L4',60,250,1290,410); card(c,690,1060,660,230,WH,G,6); T(c,'Humne 19 saal ka',690,1015,54,G,580); T(c,'har mahina check kiya',690,1102,54,G,580); save(c,2)
# 3
c=base(3); card(c,W/2,500,980,690); T(c,'Agar 5 saal rakha?',W/2,250,72,G)
for j in range(10): put(c,icon('bad' if j==7 else 'coin',150),200+(j%5)*170,400 if j<5 else 555)
T(c,'10 mein se 1 baar nuqsan',W/2,695,74,RD,880); T(c,'169 mein se 17 baar',W/2,790,48,INK); ch(c,'L7',12,830,1290,410); card(c,390,1060,660,200,WH,G,6); T(c,'Waqt ne risk kam kiya!',390,1060,58,G,590); save(c,3)
# 4
c=base(4); card(c,W/2,655,980,1010); T(c,'Zyada waqt, kam nuqsan',W/2,245,74,G,880); T(c,'100 mein se kitni baar nuqsan hua?',W/2,350,46,INK,880); dr=ImageDraw.Draw(c); y0=985
for j,y in enumerate((1,2,3,5,7)):
    p=R[y][0]/R[y][1]; x=175+j*182; h=int(p/.27*420); col=(RD,(226,112,52),GO,(126,170,70),G2)[j]
    if h: dr.rounded_rectangle([x-58,y0-h,x+58,y0],14,fill=col)
    T(c,str(round(p*100)),x,y0-h-48,78,col); T(c,f'{y} saal',x,y0+58,50,INK)
dr=ImageDraw.Draw(c); dr.line([(100,y0),(980,y0)],fill=INK,width=5); T(c,SRC,W/2,1112,23,(96,104,98),900,'m'); T(c,'Yeh purana record hai, guarantee nahi',W/2,1255,48,G,960); save(c,4)
# 5
c=base(5); card(c,W/2,255,980,180,G,GO); T(c,'Lekin risk khatam nahi hota',W/2,255,68,WH,880); card(c,290,540,470,310,WH,RD); T(c,'1 saal mein worst',290,460,46,INK,410); T(c,f'{R[1][2]*100:.0f}%',290,590,124,RD); card(c,790,540,470,310,WH,RD); T(c,'5 saal mein worst',790,460,46,INK,410); T(c,f'{R[5][2]*100:.0f}%',790,590,124,RD)
ch(c,'L5',30,235,1295,520); card(c,705,985,690,400,CR,G,6); T(c,'Yeh poore KSE-100 ka record hai,',705,875,46,INK,630); T(c,'ek share ka nahi.',705,960,66,RD,610); T(c,'Ek share is se kahin',705,1055,48,INK,610); T(c,'zyada gir sakta hai.',705,1120,48,INK,610); save(c,5)
# 6
c=base(6)
for k,(ic,q,col) in enumerate((('safe','6 mahine ka kharcha alag rakho',G),('no','Jaldi chahiye? Shares mein nahi',RD),('yes','5 saal hain? Shares shuru karo',G2))): y=205+190*k; card(c,W/2,y,980,168,CR,col); put(c,icon(ic,116),140,y); T(c,q,615,y,54,INK,790)
ch(c,'Ilearner',5,225,1150,430); ch(c,'Ihost',5,W/2,1160,455); ch(c,'Igirl',5,855,1150,425); card(c,W/2,1215,980,118,G,GO,6); T(c,'Save karo, aur dost ko bhejo',W/2,1215,58,WH,880); T(c,'Sirf maloomat ke liye. Investment advice nahi.',W/2,1312,32,INK,900); save(c,6)
sh=Image.new('RGB',(1630,1350)); 
for n in range(6): sh.paste(Image.open(f'{O}slide-{n+1}.png').resize((536,670),Image.LANCZOS),((n%3)*545,(n//3)*680))
sh.save(B+'sw.png')
