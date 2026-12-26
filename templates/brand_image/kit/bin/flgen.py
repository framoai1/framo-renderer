# FactLoop sheet HTML generator (design/mkfl.py, 8 panels, panel 7 = Please Follow Us).
# usage: python3 flgen.py <spec.py> <outdir>
# writes card.html, sheet.html/.u2 (-> screenshot sheet.png 1280x13600) and bw.html/.u2 (-> bw.png 1280x25600, footage variant)
import sys,os,subprocess
KIT=os.environ.get('KIT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec=os.path.abspath(sys.argv[1]); d=os.path.abspath(sys.argv[2]); os.makedirs(d,exist_ok=True)
src=open(KIT+'/design/mkfl.py').read()
os.chdir(KIT+'/design')
exec(src)
S='<span style=color:%s>'%CY;E='</span>'
exec(open(spec).read())
c.setdefault('handle','@FactLoop'); c.setdefault('fl1','NEW FACTS DAILY')
open(d+'/card.html','w').write(card(c))
ms=open(KIT+'/design/mksheet.py').read()
exec(ms.replace("src,dst=sys.argv[1],sys.argv[2]","src,dst='%s/card.html','%s/sheet'"%(d,d)))
subprocess.run(['python3',KIT+'/bin/mkbw.py',d+'/sheet.html',d+'/bw.html'],check=True)
subprocess.run(['python3',KIT+'/bin/mku2.py',d+'/bw.html',d+'/bw.u2'],check=True)
print('ok',d)
