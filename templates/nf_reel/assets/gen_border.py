#!/usr/bin/env python3
"""NF Reel FINAL red progress border: overlay-layer generator (stdlib only).
Writes raw RGBA overlay streams into $OUTD:
  ring_main_prog.rgba  frames 0..ARRIVE  (progress border around main photo)
  ring_xf.rgba         XF frames         (main ring fading out + end ring fading in)
  ring_end_full.rgba   1 frame           (full static border on end card, looped)
All settings via env (see README.md)."""
import math,os,sys
E=os.environ.get
def hx(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16) for i in (0,2,4))
def rect(s): return tuple(float(v) for v in s.split(','))
BASE=hx(E('RING','#d32f2f')); HI=hx(E('HILITE','#ef6b6b'))
T=float(E('THICK','6')); FAINT=float(E('FAINT','0.22')); TIP=float(E('TIP','140'))
START=int(E('START','16')); ARRIVE=int(E('ARRIVE','809')); XF=int(E('XF','14'))
MAIN=rect(E('MAIN','540,526,450,374,18')); END=rect(E('END','540,570,320,280,18'))
PILL=None if E('PILL','540,836,88.5,36.5,8').lower()=='none' else rect(E('PILL','540,836,88.5,36.5,8'))
OUTD=E('OUTD','build'); M=14
AV=[0.0124,0.0484,0.1047,0.1753,0.2608,0.3539,0.4502,0.5477,0.6464,0.7405,0.8236,0.8949,0.9516,0.9871]
def box(r): cx,cy,a,b,_=r; return (int(cx-a-M),int(cy-b-M),int(2*a+2*M),int(2*b+2*M))
def sdf(px,py,cx,cy,a,b,r):
    qx=abs(px-cx)-(a-r); qy=abs(py-cy)-(b-r)
    return math.hypot(max(qx,0),max(qy,0))+min(max(qx,qy),0.0)-r
def arcpos(px,py,cx,cy,hx_,hy,r):
    # distance along border, clockwise, starting at TOP-LEFT end of the top edge
    a=hx_-r; b=hy-r; rr=r-T/2; C=math.pi*rr/2; dx=px-cx; dy=py-cy; qx=abs(dx)-a; qy=abs(dy)-b
    if qx>0 and qy>0:
        if dx>0 and dy<0: return 2*a+rr*(math.atan2(dy+b,dx-a)+math.pi/2)
        if dx>0 and dy>0: return 2*a+C+2*b+rr*math.atan2(dy-b,dx-a)
        if dx<0 and dy>0: return 4*a+2*C+2*b+rr*(math.atan2(dy-b,dx+a)-math.pi/2)
        th=math.atan2(dy+b,dx+a); th=th-2*math.pi if th>0 else th
        return 4*a+3*C+4*b+rr*(th+math.pi)
    if qx>qy: return 2*a+C+(dy+b) if dx>0 else 4*a+3*C+2*b+(b-dy)
    return dx+a if dy<0 else 2*a+2*C+2*b+(a-dx)
def total(a,b,r): return 4*(a-r)+4*(b-r)+2*math.pi*(r-T/2)
def cl(v): return 0.0 if v<0 else (1.0 if v>1 else v)
def points(bx,rc,pill):
    bx0,by0,bw,bh=bx; pts=[]
    for y in range(bh):
        for x in range(bw):
            X=bx0+x+.5;Y=by0+y+.5;d=sdf(X,Y,*rc)
            if d>12 or d<-T-6: continue
            pm=1.0
            if pill:
                pm=cl(sdf(X,Y,*pill)+.5)
                if pm<=0: continue
            pts.append(((y*bw+x)*4,d,arcpos(X,Y,*rc),cl(.5-d)*cl(d+T+.5),pm))
    return pts
def frame(bx,pts,L,frac,tip,amul=1.0):
    bw,bh=bx[2],bx[3]; buf=bytearray(bw*bh*4); head=L*frac
    for (i,d,s,rc,pm) in pts:
        fill=cl(head-s+.5); ds=head-s
        I=(1-ds/TIP)**2*tip if 0<=ds<TIP else 0.0
        R=BASE[0]+(HI[0]-BASE[0])*I;G=BASE[1]+(HI[1]-BASE[1])*I;B=BASE[2]+(HI[2]-BASE[2])*I
        ar=rc*(FAINT+(1-FAINT)*fill)
        if d>0: g=min(1.0,fill*.30*math.exp(-d/3)+I*math.exp(-d/6))
        elif d<-T: g=(.15*fill+.75*I)*math.exp(-(-T-d)/2.5)
        else: g=0.0
        gR,gG,gB=[min(255,c+(h-c)*I) for c,h in zip((min(255,BASE[0]+12),min(255,BASE[1]+20),BASE[2]),HI)]
        ga=g*(1-ar);A=ar+ga
        if A<=.002: continue
        buf[i]=int((R*ar+gR*ga)/A+.5);buf[i+1]=int((G*ar+gG*ga)/A+.5);buf[i+2]=int((B*ar+gB*ga)/A+.5)
        buf[i+3]=int(min(1,A*pm*amul)*255+.5)
    return buf
def merge(dst,src):  # src over dst, same size
    for i in range(0,len(src),4):
        a=src[i+3]
        if a==0: continue
        b=dst[i+3]/255; s=a/255; o=s+b*(1-s)
        for c in range(3): dst[i+c]=int((src[i+c]*s+dst[i+c]*b*(1-s))/o+.5)
        dst[i+3]=int(o*255+.5)
os.makedirs(OUTD,exist_ok=True)
MB=box(MAIN); EB=box(END); LM=total(*MAIN[2:]); LE=total(*END[2:])
pm_=points(MB,MAIN,None); pe_=points(EB,END,PILL)
# union box for crossfade layer = main box (end box must lie inside it)
assert EB[0]>=MB[0] and EB[1]>=MB[1] and EB[0]+EB[2]<=MB[0]+MB[2] and EB[1]+EB[3]<=MB[1]+MB[3], 'END box must sit inside MAIN box'
endfull=frame(EB,pe_,LE,1.0001,0.0)
open(OUTD+'/ring_end_full.rgba','wb').write(endfull)
if XF>0:
  with open(OUTD+'/ring_xf.rgba','wb') as f:
    ox,oy=EB[0]-MB[0],EB[1]-MB[1]
    for k in range(XF):
        av=AV[k] if XF==14 else (k+1)/(XF+1)
        buf=frame(MB,pm_,LM,1.0001,.6*(1-(k+1)/XF),1-av)
        eb=frame(EB,pe_,LE,1.0001,0.0,av); big=bytearray(MB[2]*MB[3]*4)
        for y in range(EB[3]):
            j=((oy+y)*MB[2]+ox)*4; big[j:j+EB[2]*4]=eb[y*EB[2]*4:(y+1)*EB[2]*4]
        merge(buf,big); f.write(buf)
with open(OUTD+'/ring_main_prog.rgba','wb') as f:
    for fr in range(ARRIVE+1):
        if fr<=START: f.write(frame(MB,pm_,LM,0.0,0.0))
        else:
            p=(fr-START)/(ARRIVE-START); f.write(frame(MB,pm_,LM,p,1.0 if p<1 else .6))
open(OUTD+'/geometry.env','w').write(f"MB={MB[0]} {MB[1]} {MB[2]} {MB[3]}\nEB={EB[0]} {EB[1]} {EB[2]} {EB[3]}\n")
print('GEN_OK',MB,EB,round(LM),round(LE))
