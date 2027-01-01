import math,sys,json
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
J=json.load(open(os.environ['MF_JOB'],encoding='utf-8'))
from ttf import Font
FB0=Font(os.environ['MF_FONTS']+'/DMSans-Bold.ttf')
class _FW:
  def width(self,t,fs): return FB0.width(t,fs)*0.766  # libass renders fs as asc+desc height
FB=_FW()
def tc(s):
  s=max(0,s); cs=int(round(s*100)); h=cs//360000; cs%=360000; m=cs//6000; cs%=6000
  return '%d:%02d:%02d.%02d'%(h,m,cs//100,cs%100)
def f(v): return '%d'%round(v)
def rr(x,y,w,h,r):
  k=0.5523*r; X=x+w; Y=y+h
  return ' '.join(['m',f(x+r),f(y),'l',f(X-r),f(y),'b',f(X-r+k),f(y),f(X),f(y+r-k),f(X),f(y+r),
   'l',f(X),f(Y-r),'b',f(X),f(Y-r+k),f(X-r+k),f(Y),f(X-r),f(Y),
   'l',f(x+r),f(Y),'b',f(x+r-k),f(Y),f(x),f(Y-r+k),f(x),f(Y-r),
   'l',f(x),f(y+r),'b',f(x),f(y+r-k),f(x+r-k),f(y),f(x+r),f(y)])
def circ(cx,cy,r): return rr(cx-r,cy-r,2*r,2*r,r)
def poly(pts): return 'm %s %s l '%(f(pts[0][0]),f(pts[0][1]))+' '.join('%s %s'%(f(a),f(b)) for a,b in pts[1:])
def col(r,g,b): return '&H%02X%02X%02X&'%(b,g,r)
RED=col(226,28,46); YEL=col(253,209,63); DARKT=col(21,16,41); WHT=col(251,255,254)
LOSE=col(36,51,112); LOSEB=col(85,103,149); GRN=col(33,195,92); NAME=col(228,233,248)
DIVT=col(228,232,236); BLUE=col(29,108,234); PROG=col(228,31,56); NAVY=col(12,25,75); BOLT=col(254,210,66)
DOTG=col(95,105,140); DOTY=col(251,207,59)
ev=[]
def shape(a,b,c,path,layer=2,extra=''):
  ev.append('Dialogue: %d,%s,%s,B,,0,0,0,,{\\an7\\pos(0,0)\\bord0\\shad0\\1c%s%s\\p1}%s{\\p0}'%(layer,tc(a),tc(b),c,extra,path))
def text(a,b,cx,cy,t,fs,c,style='B',layer=5,extra=''):
  ev.append('Dialogue: %d,%s,%s,%s,,0,0,0,,{\\an5\\pos(%.1f,%.1f)\\fs%s\\bord0\\shad0\\1c%s%s}%s'%(layer,tc(a),tc(b),style,cx,cy,fs,c,extra,t))

# ---------- slides ----------
T=lambda *l:list(l)
Z=54
HL=0.8
SL=[(x['title'],x['kind'],[(t,Z) for t in x['left']] if x.get('left') else None,[(t,Z) for t in x['right']] if x.get('right') else None,float(x['dur'])) for x in J['slides']]
starts=[];t=0
for s in SL: starts.append(t); t+=s[4]
END=t  # outro starts here
NS=len(SL)
LB=(54,516); RB=(564,1026); BY0,BY1=1225,1531
def tick(a,b,cx,cy):
  shape(a,b,WHT,circ(cx,cy,26.5),layer=8,extra='\\fad(150,0)')
  shape(a,b,BLUE,circ(cx,cy,22),layer=9,extra='\\fad(150,0)')
  P=[(-11,-1),(-4,6),(9,-8),(13,-4),(-4,13),(-15,3)]
  shape(a,b,WHT,poly([(cx+x,cy+y) for x,y in P]),layer=10,extra='\\fad(150,0)')
def title(a,b,t):
  w=FB.width(t,83); W=w+40+96; x=540-W/2
  shape(a,b,RED,rr(x,1032,W,97,6),layer=3,extra='\\fad(150,0)')
  shape(a,b,YEL,rr(x+48,1044,W-96,73,6),layer=4,extra='\\fad(150,0)')
  text(a,b,540,1080.5,t,83,DARKT,layer=5,extra='\\fad(150,0)')
def box(a,b,xs,kind,lines,F='\\fad(200,0)',L=3):
  x0,x1=xs; cx=(x0+x1)/2
  if kind=='win': shape(a,b,YEL,rr(x0,BY0,x1-x0,BY1-BY0,22),layer=L,extra=F); tcol=DARKT
  elif kind=='tie': shape(a,b,GRN,rr(x0,BY0,x1-x0,BY1-BY0,22),layer=L,extra=F); tcol=WHT
  else:
    shape(a,b,LOSEB,rr(x0,BY0,x1-x0,BY1-BY0,22),layer=L,extra=F)
    shape(a,b,LOSE,rr(x0+2,BY0+2,x1-x0-4,BY1-BY0-4,20),layer=L+1,extra=F); tcol=WHT
  pitch={1:0,2:66,3:60}[len(lines)]
  n=len(lines); cs=[i*pitch for i in range(n)]
  if kind=='tie':
    chip=cs[-1]+70; off=1380-(cs[0]+chip)/2
    for (t,fs),c in zip(lines,cs): text(a,b,cx,c+off,t,fs,tcol,layer=L+2,extra=F)
    cy=chip+off
    shape(a,b,WHT,rr(cx-55,cy-23,110,46,23),layer=L+2,extra=F)
    text(a,b,cx,cy,'Tie',40,GRN,layer=L+3,extra=F)
  else:
    off=1378-(cs[0]+cs[-1])/2
    for (t,fs),c in zip(lines,cs): text(a,b,cx,c+off,t,fs,tcol,layer=L+2,extra=F)
  if kind=='win': tick(a,b,x1-13.5,1231.5)
def dots(a,b,act):
  xs=[];x=0
  for i in range(NS):
    w=43 if i==act else 14; xs.append((x,w)); x+=w+14
  tot=x-14; ox=540-tot/2
  for i,(x,w) in enumerate(xs):
    shape(a,b,DOTY if i==act else DOTG,rr(ox+x,1571,w,12,6),layer=3)
hl=[]
for i,s in enumerate(SL):
  a=starts[i]; b=a+s[4]; ttl,k,Lc,Rc,_=s
  title(a,b,ttl); dots(a,b,i)
  if k=='V':
    shape(a,b,YEL,rr(90,1196,899,309,24),layer=3,extra='\\fad(200,0)')
    text(a,b,540,1316,J['winnerLine'],76,DARKT,extra='\\fad(200,0)')
    text(a,b,540,1409.5,J['scoreLine'],Z,DARKT,extra='\\fad(200,0)')
    tick(a,b,976.5,1204.5)
    # yellow rim around winning phone panel
    ev.append('Dialogue: 2,%s,%s,B,,0,0,0,,{\\an7\\pos(0,0)\\bord7\\shad0\\1a&HFF&\\3c%s\\fad(200,0)\\p1}%s{\\p0}'%(tc(a),tc(b),YEL,(rr(57,235,456,753,30) if J.get('winner','A')=='A' else rr(567,235,456,753,30))))
    continue
  text(a,b,285,1189.5,J['nameA'],Z,NAME,layer=5)
  text(a,b,795,1189.5,J['nameB'],Z,NAME,layer=5)
  h=a+HL; hl.append(h)
  kl={'L':'win','R':'lose','T':'tie'}[k]; kr={'L':'lose','R':'win','T':'tie'}[k]
  for kk,xs,ln in ((kl,LB,Lc),(kr,RB,Rc)):
    if kk=='lose': box(a,b,xs,'lose',ln)
    else:
      box(a,h+0.15,xs,'lose',ln)
      box(h,b,xs,kk,ln,F='\\fad(120,0)',L=6)
# header pill
pw=FB.width(J['pill'],38); PW=pw+48; px=1025-PW
shape(0,END,RED,rr(px,92,PW,63,31.5),layer=3)
text(0,END,px+PW/2,123.5,J['pill'],38,WHT)
# divider
dt=J['divider']
text(0,END,540,1641.0,dt,47,col(255,255,255),style='B')
shape(0,END,RED,'m 70 1640 l 150 1640 l 150 1644 l 70 1644',layer=3,extra='\\1a&H70&\\blur1.5')
shape(0,END,RED,'m 930 1640 l 1010 1640 l 1010 1644 l 930 1644',layer=3,extra='\\1a&H70&\\blur1.5')
# ---------- VS badge with pulses ----------
def badge(a,b,s):
  cx,cy=540,611.5
  shape(a,b,'&H200A05&',circ(cx,cy+6,76*s),layer=9,extra='\\1a&H90&\\blur10')
  shape(a,b,WHT,circ(cx,cy,74*s),layer=10)
  shape(a,b,RED,circ(cx,cy,70*s),layer=11)
  text(a,b,cx,cy,'VS',round(88*s,1),WHT,layer=12)
  bx,by=cx+60.5*s,cy-63*s
  shape(a,b,BOLT,circ(bx,by,28.5*s),layer=13)
  shape(a,b,NAVY,circ(bx,by,25.5*s),layer=14)
  P=[(4,-17),(-9,3),(0,3),(-4,17),(9,-3),(0,-3)]
  shape(a,b,BOLT,poly([(bx+x*s,by+y*s) for x,y in P]),layer=15)
pul=[st+0.15 if i==0 else st for i,st in enumerate(starts)]
cur=0.0; fr=1/30
for p in pul:
  if p>cur: badge(cur,p,1.0)
  for k in range(15):
    t0=p+k*fr; s=1+0.135*math.sin(math.pi*(k+0.5)/15)
    badge(t0,t0+fr,s)
  cur=p+15*fr
badge(cur,END,1.0)
# ---------- progress border ----------
R=46; L0,T0,R0,B0=13.5,13.5,1065.5,1905.5
segs=[]  # list of (kind, params, length)
def line(p,q): segs.append(('l',p,q,math.dist(p,q)))
def arc(c,a0,a1): segs.append(('a',c,(a0,a1),R*abs(a1-a0)))
line((540,T0),(R0-R,T0)); arc((R0-R,T0+R),-math.pi/2,0)
line((R0,T0+R),(R0,B0-R)); arc((R0-R,B0-R),0,math.pi/2)
line((R0-R,B0),(L0+R,B0)); arc((L0+R,B0-R),math.pi/2,math.pi)
line((L0,B0-R),(L0,T0+R)); arc((L0+R,T0+R),math.pi,1.5*math.pi)
line((L0+R,T0),(540,T0))
PER=sum(s[3] for s in segs)
def path_pts(Ls):
  pts=[]; rem=Ls
  for s in segs:
    if rem<=0: break
    use=min(rem,s[3]); rem-=use
    if s[0]=='l':
      p,q=s[1],s[2]; u=use/s[3]; tx,ty=(q[0]-p[0])/s[3],(q[1]-p[1])/s[3]
      for v in (0,u): pts.append((p[0]+(q[0]-p[0])*v,p[1]+(q[1]-p[1])*v,ty,-tx))
    else:
      c=s[1]; a0,a1=s[2]; n=max(2,int(10*use/s[3])+1); aa=a0+(a1-a0)*use/s[3]
      for j in range(n+1):
        an=a0+(aa-a0)*j/n; pts.append((c[0]+R*math.cos(an),c[1]+R*math.sin(an),math.cos(an),math.sin(an)))
  return pts
def stroke(pts,w):
  h=w/2; A=[(x+nx*h,y+ny*h) for x,y,nx,ny in pts]; Bp=[(x-nx*h,y-ny*h) for x,y,nx,ny in pts]
  return poly(A+Bp[::-1])
n=int(END*30)
for k in range(n):
  t0=k/30; Ls=PER*min(1.0,k/float(max(1,n-1)))   # 1 Jan 2027: one way only, 0 at the first frame, the whole border red exactly on the last frame
  if Ls<2: continue
  pts=path_pts(Ls)
  shape(t0,t0+1/30,PROG,stroke(pts,24),layer=1,extra='\\1a&HB0&\\blur8')
  shape(t0,t0+1/30,PROG,stroke(pts,11),layer=2)
H=open(os.path.dirname(os.path.abspath(__file__))+'/header.ass').read()
open('main.ass','w').write(H+'[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'+'\n'.join(ev)+'\n')
json.dump({'starts':starts,'END':END,'hl':hl},open('timing.json','w'))
print(len(ev),END,starts)
