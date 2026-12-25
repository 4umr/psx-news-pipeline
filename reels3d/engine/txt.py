"""Even, baseline-true text in three styles: 'm' modern bold Urdu, 'n' classic Nastaliq with clean digits, 'r' Roman Urdu."""
import re,functools
from PIL import Image,ImageDraw,ImageFont
F='/tmp/claude-0/s/835112288022/scratchpad/b3d/'; A='/home/user/psx-news-pipeline/assets/fonts/'; RQ=ImageFont.Layout.RAQM
@functools.lru_cache(None)
def fo(k,s,w=800):
    if k=='m': f=ImageFont.truetype(F+'Vazirmatn.ttf',s,layout_engine=RQ); f.set_variation_by_axes([w]); return f
    return ImageFont.truetype({'n':A+'NotoNastaliqUrdu.ttf','r':A+'InterDisplay-Bold.otf','d':A+'InterDisplay-Bold.otf'}[k],s,layout_engine=RQ)
@functools.lru_cache(None)
def line(s,size,col,k='m',w=800):
    """-> image whose vertical middle is the visual middle of the letters (same for every line of a size)"""
    f=fo(k,size,w); H=int(size*2.6); base=int(H*(.62 if k=='n' else .5)+(size*.36 if k!='n' else size*.10))
    if k in 'rm': kw={} if k=='r' else dict(direction='rtl',language='ur'); n=int(f.getlength(s,**kw))+20; im=Image.new('RGBA',(n,H)); ImageDraw.Draw(im).text((10,base-(int(size*.05) if k=='m' else 0)),s,font=f,fill=col+(255,),anchor='ls',**kw); return im
    g=fo('d',int(size*.74)); runs=[r for r in re.split(r'([A-Za-z0-9][A-Za-z0-9,.%\-/]*)',s) if r.strip()]; W=[(r,g if re.match('[A-Za-z0-9]',r) else f) for r in runs]; gap=int(size*.24); L=[int(h.getlength(r.strip(),**({} if h is g else dict(direction='rtl',language='ur')))) for r,h in W]; n=sum(L)+gap*(len(L)-1)+40; im=Image.new('RGBA',(n,H)); d=ImageDraw.Draw(im); x=n-20
    for (r,h),l in zip(W,L):
        x-=l; kw={} if h is g else dict(direction='rtl',language='ur'); d.text((x,base-(int(size*.02) if h is g else 0)),r.strip(),font=h,fill=col+(255,),anchor='ls',stroke_width=0 if h is g else max(1,size//48),stroke_fill=col+(255,),**kw); x-=gap
    return im
def fitline(s,size,col,maxw,k='m',w=800):
    while line(s,size,col,k,w).width>maxw: size-=2
    return line(s,size,col,k,w)
