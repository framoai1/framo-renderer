# MV / WL sheet HTML generator.  usage: python3 bgen.py <spec.py> <outdir>
# writes <outdir>/all.html + all.u2 ; screenshot it (full page, width 1280) -> <outdir>/all.png (1280x27200)
import os,sys
KIT=os.environ.get('KIT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec=os.path.abspath(sys.argv[1]); OD=os.path.abspath(sys.argv[2]) if len(sys.argv)>2 else None
G=dict(CY='',OR='',GOLD='',NAVY='',ICE='')
exec(open(spec).read(),G)
os.chdir(KIT+'/design')
if os.environ.get('LOCAL_LOGO')!='1': os.environ['LOGO_URL']=open(G['LOGOF']).read().strip()
src=open(G['SRC']).read()
exec(src[:src.index(G['MARK'])])
exec(open(spec).read())
t=card(c)
u=P%(PID,PID)
img='<img id=ph src="'+u+'" style="'+c.get('img','inset:0;width:100%;height:100%;')+'object-fit:cover;object-position:'+c['pos']+';filter:saturate(1.12) contrast(1.06)">'
soft='<div class=o style="background:#0e7490;opacity:.28;mix-blend-mode:soft-light"></div>'
assert img in t and soft in t
# stage 8: loop line (back to the hook)
loop=('<div class=ctr data-g=8 style="top:850px"><div style="font:800 30px Montserrat;letter-spacing:8px;color:%s;margin-bottom:22px">NOW YOU KNOW</div>'%CY+''.join('<div class=fit data-w=1040 style="font:900 70px/1.15 Montserrat">%s</div>'%x for x in LOOP)+'</div>')
t=t.replace('<div class=ctr data-g=7 style="top:800px">','<div class=ctr data-g=7 data-h=8 style="top:800px">')
assert 'data-g=7 data-h=8' in t
t=t.replace('</div><script>',loop+'</div><script>',1) if False else t
i=t.index('<div style="top:1452px;left:70px')  # insert before footer
t=t[:i]+loop+t[i:]
def variant(fill):
    return t.replace(img,'<div class=o style="background:%s"></div>'%fill).replace(soft,'')
pagephoto=t  # will hide everything but photo+soft
# sheet with stages 1..8 ; k = 1..8
def sheet(h,title,stages):
    a=h.index('st(CUR);Promise.all(');b=h.index('</script>',a)
    n=len(stages)
    SH=('var STG=%s;function SH(){var c=document.getElementById("c");document.documentElement.style.cssText="margin:0;width:1280px;height:auto;overflow:visible";'
     'document.body.style.cssText="margin:0;width:1280px;height:%dpx;overflow:visible;background:#061427";c.style.top="0px";var cs=[c];'
     'for(var k=1;k<%d;k++){var n=c.cloneNode(true);document.body.appendChild(n);cs.push(n)}'
     'cs.forEach(function(e,j){var k=STG[j];if(k<0){[...e.children].forEach(function(x){if(x.id!="ph"&&!(x.style.mixBlendMode))x.style.display="none"});return}'
     'e.querySelectorAll("[data-g]").forEach(function(x){var v=+x.dataset.g<=k&&!(x.dataset.h&&k>=+x.dataset.h);x.style.visibility=v?"visible":"hidden"});'
     'e.querySelectorAll("[data-s]").forEach(function(x){x.classList.toggle("on",+x.dataset.s<=k-1)})});'
     'ld().then(function(){setTimeout(function(){document.title="%s"},1200)})}'
     'document.title="loading";Promise.all([document.fonts.ready,ld()]).then(()=>{fit();SH()})')%(stages,1600*n,n,title)
    h=h[:a]+SH+h[b:]
    return h
OUTDIR=OD or OUTDIR
os.makedirs(OUTDIR,exist_ok=True);os.chdir(OUTDIR)
# combined sheet: panels 0-7 stages 1..8 over black, 8-15 over white, 16 = photo only
hc=t.replace(img,img.replace('<img id=ph','<img id=ph data-ph=1')+'<div class="o fl" style="background:#000"></div>')
a=hc.index('st(CUR);Promise.all(');b=hc.index('</script>',a)
STG=[1,2,3,4,5,6,7,8]*2+[-1]; N=len(STG)
SH=('var STG=%s;function SH(){var c=document.getElementById("c");document.documentElement.style.cssText="margin:0;width:1280px;height:auto;overflow:visible";'
 'document.body.style.cssText="margin:0;width:1280px;height:%dpx;overflow:visible;background:#061427";c.style.top="0px";var cs=[c];'
 'for(var k=1;k<%d;k++){var n=c.cloneNode(true);document.body.appendChild(n);cs.push(n)}'
 'cs.forEach(function(e,j){var k=STG[j];var f=e.querySelector(".fl");'
 'if(k<0){f.remove();[...e.children].forEach(function(x){if(x.id!="ph"&&!(x.style.mixBlendMode))x.style.display="none"});return}'
 'f.style.background=j<8?"#000":"#fff";e.querySelector("#ph").style.display="none";[...e.children].forEach(function(x){if(x.style.mixBlendMode)x.style.display="none"});'
 'e.querySelectorAll("[data-g]").forEach(function(x){var v=+x.dataset.g<=k&&!(x.dataset.h&&k>=+x.dataset.h);x.style.visibility=v?"visible":"hidden"});'
 'e.querySelectorAll("[data-s]").forEach(function(x){x.classList.toggle("on",+x.dataset.s<=k-1)})});'
 'ld().then(function(){setTimeout(function(){document.title="SHEET READY"},1500)})}'
 'document.title="loading";Promise.all([document.fonts.ready,ld()]).then(()=>{fit();SH()})')%(STG,1600*N,N)
hc=hc[:a]+SH+hc[b:]
open(OUT+'.html','w').write(hc); open(OUT+'.u2','w').write(u2(hc)); print('all',len(u2(hc)))
