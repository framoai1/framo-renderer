#!/usr/bin/env python3
# MV / WL / FL / MB image video - the FINAL daily kit (MV/WL/MB Dec 25, FL Dec 26 FINAL Design Kit, kit/ = exact copy).
# Same steps as README_DAILY: spec -> bgen/flgen/mbgen sheet HTML -> sheet PNG (headless Chrome, lib/sheetshot.mjs)
# -> render_rv.sh (MV/WL, hard cuts) or rx.py (FL/MB, crossfades) -> reencode.sh. 1080x1350, 30 fps, 27.0 s.
#
# usage: python3 build.py job.json out.mp4
# job.json = { "brand": "mv"|"wl"|"fl"|"mb",
#   "text": { "question": ["What Costs Nothing", "But Means Everything?"], "answer": "A Kind Compliment!",
#             "answer2": "Say What You Love About Them.", "heading": ["Give", "Daily Compliments"],   # [plain, highlighted]
#             "tip1": ["Notice The Little Things", "Then Say It Out Loud"], "tip2": ["Praise Them In Public", "Let Others Hear It Too"],
#             "highlight": "Kind Words Keep Love Warm.", "last": "Never Stop Telling Them Why.", "badge": "KIND WORDS" },
#   "photoId": "3760694",           # Pexels photo id (topic photo), or
#   "photoFile": "/abs/photo.jpg",  # a downloaded topic photo (used instead of the Pexels id)
#   "photoPos": "50% 30%", "series": 39, "showNumber": false }
import json, os, re, subprocess, sys, tempfile, shutil, base64
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.environ.get('BRAND_KIT') or HERE + '/kit'
FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
job = json.load(open(sys.argv[1], encoding='utf-8')); OUT = os.path.abspath(sys.argv[2])
ALIAS = {'motivation vibe': 'mv', 'motivationvibe': 'mv', 'wealthloop': 'wl', 'wealth loop': 'wl', 'factloop': 'fl', 'fact loop': 'fl', 'mindbond': 'mb', 'mind bond': 'mb'}
B = str(job.get('brandKey') or job.get('brand') or 'mv').strip().lower(); B = ALIAS.get(B, B)
assert B in ('mv', 'wl', 'fl', 'mb'), 'brand must be mv, wl, fl or mb (or the brand name)'
T = job.get('text') or {}
SMALL = {'a', 'an', 'the', 'and', 'or', 'of', 'to', 'in', 'on', 'at', 'for', 'by'}
def tc(s):   # Title Case (owner rule); keeps ALL CAPS words and words after the first as is when they are small words? no: every word capitalised
    s = re.sub(r'[\\{}<>]', '', str(s or '')).strip()
    return ' '.join(w if (w.isupper() and len(w) > 1) else (w[:1].upper() + w[1:]) for w in s.split(' '))
def up(s): return re.sub(r'[\\{}<>]', '', str(s or '')).strip().upper()
q = [tc(x) for x in (T.get('question') or ['', ''])][:2]
while len(q) < 2: q.append('')
h = T.get('heading') or ['', '']
if isinstance(h, str): w = h.split(); h = [' '.join(w[:1]), ' '.join(w[1:])]
h = [tc(h[0]), tc(h[1] if len(h) > 1 else '')]
t1 = [tc(x) for x in (T.get('tip1') or ['', ''])][:2]; t2 = [tc(x) for x in (T.get('tip2') or ['', ''])][:2]
F = dict(answ=tc(T.get('answer')), ans2=tc(T.get('answer2')), hi=tc(T.get('highlight')), last=tc(T.get('last')), badge=up(T.get('badge') or ''))
n = int(job.get('series') or 1)
pf0 = job.get('photoFile'); pid = re.sub(r'\D', '', str(job.get('photoId') or ''))
# 27 Dec brandphoto: every video needs its own topic photo; the kit's sample couple (3760694) is never a fallback
if (job.get('requirePhoto') and not pid and not (pf0 and os.path.exists(pf0))) or (job.get('requirePhoto') and pid == '3760694' and not (pf0 and os.path.exists(pf0))):
    sys.exit('BRAND_ERR no topic photo (the kit sample photo is never used)')
pid = pid or '3760694'   # placeholder only: a photoFile replaces it in the sheet below
pos = str(job.get('photoPos') or ('50% 40%' if B == 'fl' else '50% 30%'))
W = tempfile.mkdtemp(prefix='brand_'); spec = W + '/spec.py'; R = repr
if B in ('mv', 'wl'):
    hl = 'CY' if B == 'mv' else 'GOLD'
    head = '%s+" <span style=color:%%s>%s</span>"%%%s' % (R(h[0]), h[1].replace('"', ''), hl)
    if B == 'mv':
        pre = "SRC='mkmv_fl2.py';MARK=\"c=dict(k='mv_fl_2'\";LOGOF='logo_url_mv.txt'\n"
        extra = "pill='LOVE TIP',fl1='NEW LOVE TIPS DAILY',r1=('&#9829;',%s,%s),r2=('&#9829;',%s,%s),handle='@MotivationVibe',foot='Follow For Daily Love Tips'" % (R(t1[0]), R(t1[1]), R(t2[0]), R(t2[1]))
    else:
        pre = "SRC='mkwl_fl2.py';MARK=\"c=dict(k='wl_fl_1'\";LOGOF='logo_url_wl.txt'\n"
        extra = ("img='top:0;left:0;width:1280px;height:880px;-webkit-mask-image:linear-gradient(#000 78%%,transparent);',"
                 "bicon='<svg width=58 height=58 viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#061427\" stroke-width=\"3.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 17l6-6 4 4 8-8\"/><path d=\"M15 7h6v6\"/></svg>',"
                 "pill='MONEY TIP',fl1='NEW MONEY TIPS DAILY',r1=('1',%s,%s),r2=('2',%s,%s),handle='@WealthLoop',foot='Follow For Daily Money Tips'") % (R(t1[0]), R(t1[1]), R(t2[0]), R(t2[1]))
    s = (pre + f"PID={R(pid)};POS={R(pos)};OUT='all';OUTDIR={R(W + '/sheet')}\n"
         f"c=dict(k='{B}1',n={n},id=PID,pos=POS,{extra},badge={R(F['badge'] or 'DAILY TIP')},q={R(q)},ans='',answ={R(F['answ'])},ans2={R(F['ans2'])},head={head},hi={R(F['hi'])},last={R(F['last'])})\n"
         f"LOOP=['So Never Forget','To <span style=color:%s>{h[1]}</span>'%{hl},'Every Day...']\n")
    gen = KIT + '/bin/bgen.py'; html = W + '/sheet/all.html'; panels = 17
elif B == 'fl':
    head = '%s+" "+S+%s+E' % (R(h[0]), R(h[1]))
    s = (f"c=dict(k='fl1',n={n},id={R(pid)},pos={R(pos)},q={R(q)},ans='',answ={R(F['answ'])},ans2={R(F['ans2'])},head={head},"
         f"r1=('1',{R(t1[0])},{R(t1[1])}),r2=('2',{R(t2[0])},{R(t2[1])}),hi={R(F['hi'])},last={R(F['last'])})\n")
    gen = KIT + '/bin/flgen.py'; html = W + '/sheet/sheet.html'; panels = 8
else:
    head = '%s+" <span style=color:%%s>%s</span>"%%CY' % (R(h[0]), h[1].replace('"', ''))
    s = (f"PID={R(pid)}\nc=dict(k='mb1',n={n},pill='DEEP QUOTE',badge={R(F['badge'] or 'DEEP QUOTE')},fl1='NEW DEEP QUOTES DAILY',q={R(q)},ans='',answ={R(F['answ'])},ans2={R(F['ans2'])},"
         f"head={head},r1=('&#9829;',{R(t1[0])},{R(t1[1])}),r2=('&#9829;',{R(t2[0])},{R(t2[1])}),hi={R(F['hi'])},last={R(F['last'])})\n")
    gen = KIT + '/bin/mbgen.py'; html = W + '/sheet/sheet.html'; panels = 8
open(spec, 'w', encoding='utf-8').write(s)
env = dict(os.environ, KIT=KIT, FF=shutil.which(FF) or FF, FP=shutil.which(FP) or FP, DUR='27')
subprocess.run(['python3', gen, spec, W + '/sheet'], check=True, env=env, cwd=W)
t = open(html, encoding='utf-8').read()
# Framo: no series numbers unless asked ("LOVE TIP #39" -> "LOVE TIP")
if not job.get('showNumber'): t = re.sub(r'(>[A-Z][A-Z &]*?) #\d+(</div>)', r'\1\2', t)
# topic photo given as a file: embed it in place of the Pexels link
pf = job.get('photoFile')
if pf and os.path.exists(pf):
    raw_b = open(pf, 'rb').read()
    mime = 'image/png' if raw_b[:4] == b'\x89PNG' else 'image/webp' if raw_b[8:12] == b'WEBP' else 'image/jpeg'
    data = 'data:%s;base64,%s' % (mime, base64.b64encode(raw_b).decode())
    t = re.sub(r'https://images\.pexels\.com/photos/\d+/pexels-photo-\d+\.jpeg(\?[^"\')\s]*)?', data, t)
# 29 Dec photofix (owner: FL #43 had a big EMPTY blue circle on the answer card that overlapped the question). Applied to
# every brand and to a newer Drive kit too (its own design files may still draw the slot): before the text is fitted, a
# round slot with no text / picture inside the answer row is removed and the answer gets its width; after fitting, the
# answer row is moved below the question (20 px gap) and the second answer below it; if that would leave the card, the
# question / answer text is made a little smaller until everything fits inside the card. Never overlaps.
NOLAP = r"""
function __slotfix(){try{document.querySelectorAll('[data-g="2"]').forEach(function(a){if(a.classList.contains('ctr'))return;
 a.querySelectorAll('div').forEach(function(d){var r=getComputedStyle(d).borderTopLeftRadius,w=d.offsetWidth,round=/%$/.test(r)?parseFloat(r)>=45:parseFloat(r)>=w*0.45;
  if(round&&w>=80&&!d.textContent.replace(/\s|&nbsp;/g,'')&&!d.querySelector('img,svg,video,canvas')&&!/url\(/.test(getComputedStyle(d).backgroundImage)){d.remove();
   a.querySelectorAll('.fit').forEach(function(f){f.dataset.w=Math.max(+f.dataset.w||0,1040)})}})})}catch(e){}}
function __own(x){for(var k=x.firstChild;k;k=k.nextSibling)if(k.nodeType===3&&k.nodeValue.trim())return true;return false}
function __bx(e){var t=1e9,b=-1e9,n=0;e.querySelectorAll('*').forEach(function(x){if(x.children.length&&!__own(x)&&x.tagName.toLowerCase()!=='svg')return;var s=x.getBoundingClientRect();if(s.width&&s.height){n++;t=Math.min(t,s.top);b=Math.max(b,s.bottom)}});
 if(!n){var r=e.getBoundingClientRect();t=r.top;b=r.bottom}return{t:t,b:b}}
function __nolap(){try{var q=document.querySelector('.ctr[data-g="1"]'),a=null,a2=document.querySelector('.ctr[data-g="2"]'),pn=null;
 document.querySelectorAll('[data-g="2"]').forEach(function(e){if(!a&&!e.classList.contains('ctr'))a=e});
 document.querySelectorAll('[data-g="1"]').forEach(function(e){if(!pn&&!e.classList.contains('ctr')&&e.offsetHeight>300)pn=e});
 if(!q||!a)return;var lim=pn?pn.getBoundingClientRect().bottom-18:1400,aT=parseFloat(a.style.top)||0,a2T=a2?parseFloat(a2.style.top)||0:0;
 for(var i=0;i<16;i++){a.style.top=aT+'px';if(a2)a2.style.top=a2T+'px';
  var Q=__bx(q),A=__bx(a),d=Math.max(0,Q.b+20-A.t);if(d)a.style.top=(aT+d)+'px';
  if(a2){var A1=__bx(a),B=__bx(a2);if(B.t<A1.b+12)a2.style.top=(a2T+(A1.b+12-B.t))+'px'}
  if(__bx(a2||a).b<=lim)break;
  q.querySelectorAll('.fit').forEach(function(f){var z=parseFloat(getComputedStyle(f).fontSize);if(z>46)f.style.fontSize=(z-4)+'px'});
  a.querySelectorAll('*').forEach(function(f){if(f.children.length)return;var z=parseFloat(getComputedStyle(f).fontSize);if(z>60)f.style.fontSize=(z-8)+'px'});
  if(a2)a2.querySelectorAll('*').forEach(function(f){if(f.children.length)return;var z=parseFloat(getComputedStyle(f).fontSize);if(z>28)f.style.fontSize=(z-2)+'px'})}
 document.documentElement.dataset.nolap='1'}catch(e){}}
var __fit0=fit;fit=function(){__slotfix();__fit0();__nolap()};
"""
if 'function fit(' in t and '__nolap' not in t:
    k = t.rfind('</script>')
    if k > 0: t = t[:k] + NOLAP + t[k:]
open(html, 'w', encoding='utf-8').write(t)
png = W + '/sheet.png'
if os.environ.get('TEST_SHEET'): shutil.copy(os.environ['TEST_SHEET'], png)   # local test without Chrome
else: subprocess.run(['node', os.path.abspath(HERE + '/../lib/sheetshot.mjs'), html, png, str(panels), '150'], check=True, env=env)
raw = W + '/raw.mp4'
if B in ('mv', 'wl'): subprocess.run(['bash', KIT + '/bin/render_rv.sh', png, raw, B], check=True, env=env)
else: subprocess.run(['python3', KIT + '/bin/rx.py', png, raw, B], check=True, env=env)
subprocess.run(['bash', KIT + '/bin/reencode.sh', raw, OUT], check=True, env=env)
if os.environ.get('KEEP') != '1': shutil.rmtree(W, ignore_errors=True)
print('BRAND_OK', B, OUT)
