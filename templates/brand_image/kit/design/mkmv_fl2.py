# FactLoop "Did You Know" video stage builder (own design, Dec 7 2026)
# Pipeline same as MV: one HTML, stages via URL hash #0..#6, 1280x1600, window.READY when fonts+photo loaded.
import gzip,base64,urllib.parse
NAVY='#061427';CY='#22d3ee';OR='#ff8a1f';ICE='#a5f3fc'
P='https://images.pexels.com/photos/%s/pexels-photo-%s.jpeg?auto=compress&cs=tinysrgb&w=2000'
FONT='<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@600;800;900&display=block" rel=stylesheet>'
def logo_fl(s,u='a'):
    return ('<svg width="%d" height="%d" viewBox="0 0 120 120"><defs><linearGradient id="bg%s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b2545"/><stop offset="1" stop-color="#0e7490"/></linearGradient>'
    '<linearGradient id="lp%s" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#ff8a1f"/></linearGradient></defs>'
    '<rect width="120" height="120" rx="28" fill="url(#bg%s)"/>'
    '<path d="M60 74C50 58 25 54 25 74S50 90 60 74 95 58 95 74 70 90 60 74Z" fill="none" stroke="url(#lp%s)" stroke-width="11" stroke-linejoin="round"/>'
    '<circle cx="60" cy="34" r="11" fill="#ffb020"/><rect x="54.5" y="44" width="11" height="7" rx="2" fill="#fff"/>'
    '<path d="M60 14v-4M43 20l-3-3M77 20l3-3M38 34h-4M82 34h4" stroke="#ffb020" stroke-width="4" stroke-linecap="round"/></svg>')%(s,s,u,u,u,u)
def word_fl(px):
    return '<b style="font:900 %dpx Montserrat;letter-spacing:-1px;color:#fff">Fact<span style=color:%s>Loop</span></b>'%(px,CY)
c_old=dict(k='facts_1',n=1,id='17776224',pos='50% 50%',
  q=['How Many Hearts','Does An Octopus Have?'],ans='3',answ='Hearts!',ans2='Yes, Really. Three!',
  head='An Octopus Has <span style=color:%s>3 Hearts</span>'%CY,
  r1=('&#9829;','Two Hearts Pump Blood','To The Gills'),r2=('&#9829;','One Heart Pumps Blood','To The Whole Body'),
  hi='And Its Blood Is Blue!',last='Copper In Its Blood Turns It Blue.')
def logo(s,u='a'):
    import os
    LU=os.environ.get('LOGO_URL')
    B=None if LU else open('logos/mv_logo.b64').read()
    return ('<div style="flex:none;width:%dpx;height:%dpx;border-radius:50%%;overflow:hidden;box-shadow:0 0 0 3px #f5c542,0 8px 24px rgba(0,0,0,.5)">'
     '<img src="%s" style="width:100%%;height:100%%;object-fit:cover;transform:scale(1.07)"></div>')%(s,s,LU or 'data:image/jpeg;base64,'+B)
def BIGLOGO():
    return logo(236).replace('box-shadow:0 0 0 3px #f5c542,0 8px 24px rgba(0,0,0,.5)','box-shadow:0 0 0 7px #f5c542,0 0 0 17px rgba(34,211,238,.22),0 20px 50px rgba(0,0,0,.45)')
def word(px):
    return '<b style="font:900 %dpx Montserrat;letter-spacing:-1px;color:#fff;white-space:nowrap">Motivation <span style=color:%s>Vibe</span></b>'%(px,CY)
def ic(bg,svg,lab):
    return ('<div style="display:flex;flex-direction:column;align-items:center;gap:16px"><div style="width:176px;height:176px;border-radius:44px;background:%s;display:flex;align-items:center;justify-content:center;box-shadow:0 0 0 5px rgba(255,255,255,.9),0 18px 44px rgba(0,0,0,.5)">%s</div>'
     '<div style="font:800 30px Montserrat;color:#fff">%s</div></div>')%(bg,svg,lab)
TT='M16.6 5.8A4.3 4.3 0 0 1 15.5 3h-3.1v12.4a2.6 2.6 0 1 1-1.8-2.5V9.7a5.7 5.7 0 1 0 4.9 5.7V9a7.3 7.3 0 0 0 4.3 1.4V7.3a4.3 4.3 0 0 1-3.2-1.5z'
ICONS=(ic('#000','<svg width=104 height=104 viewBox="0 0 24 24"><path fill="#25f4ee" transform="translate(-.7 -.5)" d="%s"/><path fill="#fe2c55" transform="translate(.7 .5)" d="%s"/><path fill="#fff" d="%s"/></svg>'%(TT,TT,TT),'TikTok')
 +ic('#ff0000','<svg width=120 height=120 viewBox="0 0 24 24"><path fill="#fff" d="M9 6.8v10.4l8.6-5.2z"/></svg>','YouTube')
 +ic('#1877f2','<svg width=110 height=110 viewBox="0 0 24 24"><path fill="#fff" d="M13.5 21v-8h2.7l.4-3.2h-3.1V7.8c0-.9.3-1.5 1.6-1.5h1.7V3.5a22 22 0 0 0-2.5-.1c-2.5 0-4.2 1.5-4.2 4.3v2.3H7.4V13h2.7v8z"/></svg>','Facebook')
 +ic('linear-gradient(45deg,#feda75,#fa7e1e 30%,#d62976 55%,#962fbf 78%,#4f5bd5)','<svg width=110 height=110 viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.4" cy="6.6" r="1.1" fill="#fff" stroke="none"/></svg>','Instagram'))
def card(c,src=None):
    src=src or P%(c['id'],c['id'])
    CSS=('html,body{margin:0;width:1280px;height:1600px;overflow:hidden;background:%s}'
    '#c{position:relative;width:1280px;height:1600px;overflow:hidden;background:%s;font-family:Montserrat;color:#fff}#c>*{position:absolute}.o{inset:0}'
    '.ctr{left:70px;width:1140px;display:flex;flex-direction:column;align-items:center;text-align:center}'
    '.fit{white-space:nowrap}'
    '.row{left:140px;width:1000px;display:flex;align-items:center;gap:36px}'
    '.bub{flex:none;width:124px;height:124px;border-radius:50%%;display:flex;align-items:center;justify-content:center;font:900 82px Montserrat;color:%s;box-shadow:0 10px 30px rgba(0,0,0,.35)}'
    '.rt{font:800 52px/1.12 Montserrat;text-align:left;white-space:nowrap}.rt i{font-style:normal;color:%s;font-weight:600}'
    '.seg{flex:1;height:10px;border-radius:6px;background:rgba(255,255,255,.18)}.seg.on{background:linear-gradient(90deg,%s,%s)}')%(NAVY,NAVY,NAVY,ICE,CY,'#38bdf8')
    seg=''.join('<div class=seg data-s=%d></div>'%i for i in range(7))
    h=('<!doctype html><html><head><meta charset=utf-8>'+FONT+'<style>'+CSS+'</style></head><body><div id=c>'
    '<img id=ph src="'+src+'" style="inset:0;width:100%;height:100%;object-fit:cover;object-position:'+c['pos']+';filter:saturate(1.12) contrast(1.06)">'
    '<div class=o style="background:#0e7490;opacity:.28;mix-blend-mode:soft-light"></div>'
    '<div class=o style="background:linear-gradient(180deg,rgba(6,20,39,.88) 0%,rgba(6,20,39,.2) 12%,rgba(6,20,39,0) 26%,rgba(6,20,39,.35) 38%,rgba(6,20,39,.86) 50%,#061427 72%)"></div>'
    '<div class=o style="top:760px;background:radial-gradient(rgba(34,211,238,.13) 2px,transparent 2.5px) 0 0/34px 34px"></div>'
    # header
    '<div style="top:44px;left:60px;right:60px;display:flex;align-items:center;justify-content:space-between">'
    '<div style="display:flex;align-items:center;gap:20px">'+logo(100,'h')+word(52)+'</div>'
    '<div style="font:900 32px Montserrat;letter-spacing:3px;color:%s;background:%s;padding:14px 30px;border-radius:40px;box-shadow:0 8px 24px rgba(255,138,31,.4)">%s #%d</div></div>'%(NAVY,OR,c['pill'],c['n'])+
    # panel
    '<div data-g=1 style="top:730px;left:70px;width:1140px;height:690px;box-sizing:border-box;border-radius:44px;background:rgba(6,20,39,.80);border:2px solid rgba(34,211,238,.38);box-shadow:0 30px 80px rgba(0,0,0,.5),inset 0 0 0 10px rgba(34,211,238,.05)"></div>'
    # badge
    '<div style="top:674px;left:0;right:0;display:flex;justify-content:center"><div style="display:flex;align-items:center;gap:18px;font:900 58px Montserrat;letter-spacing:3px;color:%s;background:%s;padding:20px 46px;border-radius:24px;transform:rotate(-2deg);box-shadow:0 0 0 6px #fff,0 18px 50px rgba(255,138,31,.55)">'%(NAVY,OR)+
    '<svg width=60 height=54 viewBox="0 0 24 22"><path fill=%s d="M12 21C5 15 1 11 1 6.5A5.5 5.5 0 0 1 12 4a5.5 5.5 0 0 1 11 2.5C23 11 19 15 12 21z"/></svg>%s</div></div>'%(NAVY,c['badge'])+
    # stage 1: question
    '<div class=ctr data-g=1 data-h=3 style="top:830px"><div style="font:800 30px Montserrat;letter-spacing:8px;color:%s;margin-bottom:18px">QUICK QUESTION</div>'%CY+
    ''.join('<div class=fit data-w=1040 style="font:900 78px/1.12 Montserrat">%s</div>'%x for x in c['q'])+'</div>'
    # stage 2: answer
    '<div data-g=2 data-h=3 style="top:1062px;left:70px;width:1140px;min-height:236px;display:flex;align-items:center;justify-content:center;gap:40px">'+
    ('' if c.get('ans','') in ('','LOGO','NONE') else '<div style="width:236px;height:236px;border-radius:50%%;background:linear-gradient(135deg,%s,#0891b2);display:flex;align-items:center;justify-content:center;font:900 200px/1 Montserrat;color:%s;box-shadow:0 0 0 10px rgba(34,211,238,.22),0 20px 50px rgba(0,0,0,.45)">%s</div>'%(CY,NAVY,c['ans']))+
    '<div class=fit data-w=%d style="font:900 132px Montserrat;color:%s;transform:rotate(-3deg)">%s</div></div>'%((1040 if c.get('ans','') in ('','LOGO','NONE') else 820),OR,c['answ'])+
    '<div class=ctr data-g=2 data-h=3 style="top:1318px"><div style="font:800 44px Montserrat;color:%s">%s</div></div>'%(ICE,c['ans2'])+
    # stage 3..6: explanation
    '<div class=ctr data-h=7 data-g=3 style="top:806px"><div class=fit data-w=1040 style="font:900 66px Montserrat">%s</div></div>'%c['head']+
    '<div class=row data-h=7 data-g=3 style="top:920px"><div class=bub style="background:%s">%s</div><div class="rt fit" data-w=840>%s<br><i>%s</i></div></div>'%((CY,)+c['r1'])+
    '<div class=row data-h=7 data-g=4 style="top:1070px"><div class=bub style="background:%s">%s</div><div class="rt fit" data-w=840>%s<br><i>%s</i></div></div>'%((OR,)+c['r2'])+
    '<div data-h=7 data-g=5 style="top:1220px;left:120px;width:1040px;display:flex;justify-content:center;transform:rotate(-1.5deg)"><div class=fit data-w=1040 style="box-sizing:border-box;width:1040px;text-align:center;font:900 64px Montserrat;padding:20px 24px;border-radius:26px;background:linear-gradient(90deg,#1d4ed8,#0ea5e9 60%%,%s);box-shadow:0 14px 40px rgba(14,165,233,.45)">%s</div></div>'%(CY,c['hi'])+
    '<div class=ctr data-h=7 data-g=6 style="top:1352px"><div class=fit data-w=1040 style="font:800 42px Montserrat;color:%s">%s</div></div>'%(ICE,c['last'])+
    '<div class=ctr data-g=7 style="top:800px"><div style="font:800 30px Montserrat;letter-spacing:8px;color:%s;margin-bottom:14px">%s</div><div style="font:900 100px/1.05 Montserrat">Please <span style=color:%s>Follow</span> Us</div>'%(CY,c['fl1'],OR)+
    '<div style="margin-top:58px;display:flex;gap:46px">'+ICONS+'</div><div style="margin-top:46px;font:800 46px Montserrat;color:%s">%s</div></div>'%(ICE,c['handle'])+
    # footer
    '<div style="top:1452px;left:70px;width:1140px;display:flex;gap:12px">'+seg+'</div>'
    '<div style="top:1490px;left:70px;width:1140px;display:flex;align-items:center;justify-content:space-between">'
    '<div style="display:flex;align-items:center;gap:16px">'+logo(76,'f')+word(40)+'</div>'
    '<div style="font:800 34px Montserrat;color:%s">%s</div></div>'%(CY,c['foot'])+
    '</div><script>function H(){var h=location.hash.slice(1),p=h.split("_"),o={m:-400,b:-843}[p[1]]||0;document.getElementById("c").style.top=o+"px";return parseInt(p[0])||0}var CUR=H();'
    'function st(k){CUR=k;for(const e of document.querySelectorAll("[data-g]")){var v=+e.dataset.g<=k&&!(e.dataset.h&&k>=+e.dataset.h);e.style.visibility=v?"visible":"hidden"}'
    'for(const e of document.querySelectorAll("[data-s]"))e.classList.toggle("on",+e.dataset.s<=k);document.title=(window.READY?"stage ":"loading ")+k}'
    'function fit(){for(const e of document.querySelectorAll(".fit")){var W=+e.dataset.w,f=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>W&&f>24){f-=2;e.style.fontSize=f+"px"}}}'
    'function ld(){return Promise.all([...document.images].map(i=>new Promise(r=>{i.complete?r():(i.onload=r,i.onerror=r)})))}'
    'st(CUR);Promise.all([document.fonts.ready,ld()]).then(()=>{fit();window.READY=true;st(CUR)});addEventListener("hashchange",function(){st(H())})</script></body></html>')
    # Dec 24 (owner, final): MV is laid out EXACTLY like WL/MB. The photo starts at the very top edge of the
    # frame (no dark strip above it), same photo area as WL (top:0, height 880, mask 78%), and the header row
    # (logo + name + series badge) sits at 44 px ON the photo. render_rv.sh/stock.sh overlay the logo at y 44.
    # Old 24-Dec morning variant (photo pushed down, header 44 below it): spec ptop=70 (+ HDRY=114 when rendering).
    PT=c.get('ptop',0)
    if PT:
        IMG='top:%dpx;left:0;width:1280px;height:%dpx;-webkit-mask-image:linear-gradient(#000 80%%,transparent);'%(PT,c.get('phh',853)); c['img']=IMG
        h=h.replace('style="inset:0;width:100%;height:100%;object-fit:cover;','style="'+IMG+'object-fit:cover;',1)
        h=h.replace('<div style="top:44px;left:60px;right:60px;','<div style="top:%dpx;left:60px;right:60px;'%(44+PT),1)
    else:
        IMG=c.get('img') or 'top:0;left:0;width:1280px;height:880px;-webkit-mask-image:linear-gradient(#000 78%,transparent);'; c['img']=IMG
        h=h.replace('style="inset:0;width:100%;height:100%;object-fit:cover;','style="'+IMG+'object-fit:cover;',1)
    return h
def u2(t):  # same data-URL loader format as MV build/mv_N.u2
    Z=base64.b64encode(gzip.compress(t.encode(),9,mtime=0)).decode()
    js="(async()=>{const b=atob('%s');const u=Uint8Array.from(b,c=>c.charCodeAt(0));const s=new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'));const t=await new Response(s).text();document.open();document.write(t);document.close()})()"%Z
    return 'data:text/html;charset=utf-8,'+urllib.parse.quote('<script>'+js+'</script>',safe="()=>{};,'.:/")
c=dict(k='mv_fl_2',n=1,id='34193854',pos='50% 8%',pill='LOVE TIP',badge='REAL LOVE',fl1='NEW LOVE TIPS DAILY',
  q=['Do You Know What','Real Love Needs?'],ans='',answ='Effort!',ans2='Every Single Day.',
  head='Real Love Is <span style=color:%s>Built Daily</span>'%CY,
  r1=('&#9829;','Choose Each Other','Even On The Hard Days'),r2=('&#9829;','Listen To Understand','Not Just To Reply'),
  hi='Love Grows Where Effort Lives.',last='Small Things Done Daily Matter Most.',
  handle='@MotivationVibe',foot='Follow For Daily Love Tips')
import os
t=card(c);open(c['k']+os.environ.get('SUF','')+'.html','w').write(t);open(c['k']+os.environ.get('SUF','')+'.u2','w').write(u2(t));print(len(t))
