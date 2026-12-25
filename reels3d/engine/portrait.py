import sys,math; sys.path.insert(0,'/home/user/psx-news-pipeline/out/characters')
import act, cast as C, bpy
who,mode=sys.argv[1],sys.argv[2]; UP=(-.25,.25,0); OUT=(.75,0,-.1); DN=(1.3,0,0); big=mode=='final'
W,H=(1080,1240) if big else (380,436); C.clear(); cam=C.stage(W,H,20 if big else 8); sc=bpy.context.scene; sc.render.film_transparent=True; bpy.data.objects.remove(bpy.data.objects['room']); r=act.load(who); C.aim(cam,(0,-8.6,2.7),(0,0,2.42)); cam.data.lens=88
mo=r['mouth']; parts=[o for o in act.tree(mo) if o.type=='MESH']; base={o.name:[v.co.copy() for v in o.data.vertices] for o in parts}
if not big: print('mouth',mo.type,[(o.name,tuple(round(x,3) for x in o.dimensions)) for o in parts],tuple(mo.scale))
def smile(a):
    ref=max(abs(c.x) for c in base[parts[0].name]) or 1; zr=max(abs(c.z) for c in base[parts[0].name]) or 1
    for o in parts:
        for v,c in zip(o.data.vertices,base[o.name]): v.co=c; v.co.z=c.z+a*zr*(c.x/ref)**2*(1 if o is parts[0] else 1)
        o.data.update()
V=[(1.2,.34,1.7,-.16,UP),(2.2,.34,1.7,-.16,UP),(2.2,.5,1.5,.14,DN),(3.2,.26,2.0,-.12,UP)] if not big else [{'host':(1.25,.36,1.65,-.14,UP),'learner':(1.3,.38,1.65,-.12,UP)}[who]]
for k,(s,m,w,yaw,arm) in enumerate(V):
    smile(s); act.pose(r,0,mouth=m,wide=w,yaw=yaw,pitch=-.02,roll=.04 if who=='host' else -.04,look=(0,0),brow=.45 if who=='host' else .9,blink=False,raised=True,arm=arm,arml=(0,0,0),squash=0,bob=0); sc.render.filepath=f'por_{who}_{"final" if big else k}.png'; bpy.ops.render.render(write_still=True)
