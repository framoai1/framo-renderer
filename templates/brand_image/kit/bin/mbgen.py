# MindBond sheet HTML generator (design/mkmv_fl2.py card, blurred bg + masked foreground photo, panel 7 = Follow Us).
# usage: python3 mbgen.py <spec.py> <outdir>   (spec sets PID and c)
# writes card.html, sheet.html/.u2 (-> sheet.png 1280x13600) and bw.html/.u2 (-> bw.png 1280x25600, footage variant)
import os,sys,subprocess
KIT=os.environ.get('KIT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec=os.path.abspath(sys.argv[1]); d=os.path.abspath(sys.argv[2]); os.makedirs(d,exist_ok=True)
os.chdir(KIT+'/design')
src=open('mkmv_fl2.py').read()
exec(src[:src.index("c=dict(k='mv_fl_2'")])
LU='https://yt3.googleusercontent.com/zF8EOWTT4-64Zy6PSq0helgnXHPzvD1lEPbT-A963nmxr0E9bJj4Baa6PMbaYgTHtDF51KwE=s300-c-k-c0x00ffffff-no-rj'
def logo(s,u='a'):
    return ('<div style="flex:none;width:%dpx;height:%dpx;border-radius:50%%;overflow:hidden;box-shadow:0 0 0 3px #f5c542,0 8px 24px rgba(0,0,0,.5)">'
     '<img src="%s" style="width:100%%;height:100%%;object-fit:cover;transform:scale(1.07)"></div>')%(s,s,LU)
def word(px):
    return '<b style="font:900 %dpx Montserrat;letter-spacing:-1px;color:#fff;white-space:nowrap">Mind<span style=color:%s>Bond</span></b>'%(px,CY)
exec(open(spec).read())
c.update(id=PID,pos='50% 0%',handle='@MindBond',foot='Follow For Daily Deep Quotes')
c.setdefault('pill','DEEP QUOTE'); c.setdefault('fl1','NEW DEEP QUOTES DAILY')
U='https://images.pexels.com/photos/%s/pexels-photo-%s.jpeg'%(PID,PID)
c['ptop']=0; c['img']='inset:0;width:100%;height:100%;'  # Dec 24: MB keeps its own full-bleed layout (mkmv_fl2 MV default is WL-style)
t=card(c,src=U)
old='<img id=ph src="'+U+'" style="inset:0;width:100%;height:100%;object-fit:cover;object-position:'+c['pos']+';filter:saturate(1.12) contrast(1.06)">'
assert old in t
new=('<img src="'+U+'" style="inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 20%;filter:blur(28px) brightness(.55) saturate(1.1);transform:scale(1.1)">'
 '<img id=ph src="'+U+'" style="left:190px;top:-120px;width:900px;height:1350px;filter:saturate(1.12) contrast(1.06);'
 '-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 14%,#000 86%,transparent 100%);mask-image:linear-gradient(90deg,transparent 0,#000 14%,#000 86%,transparent 100%)">')
t=t.replace(old,new)
open(d+'/card.html','w').write(t)
ms=open('mksheet.py').read()
exec(ms.replace("src,dst=sys.argv[1],sys.argv[2]","src,dst='%s/card.html','%s/sheet'"%(d,d)))
subprocess.run(['python3',KIT+'/bin/mkbw.py',d+'/sheet.html',d+'/bw.html'],check=True)
subprocess.run(['python3',KIT+'/bin/mku2.py',d+'/bw.html',d+'/bw.u2'],check=True)
print('ok',d)
