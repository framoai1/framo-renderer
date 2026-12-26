# build black/white photo-variant sheet (16 stages: 0-7 black photo, 8-15 white photo) for FL/MB stock-video test
import re,sys
src,dst=sys.argv[1],sys.argv[2]
h=open(src).read()
st=re.search(r'<img id=ph[^>]*style="([^"]*)"',h).group(1)
h=re.sub(r'<img id=ph[^>]*>','<div id=ph style="'+st+';background:#000"></div>',h,count=1)
h=h.replace('function ld(){return new Promise(r=>{var i=document.getElementById("ph");i.complete?r():(i.onload=r,i.onerror=r)})}','function ld(){return Promise.resolve()}')
h=h.replace('height:13600px','height:25600px').replace('for(var k=1;k<8;k++)','for(var k=1;k<16;k++)')
h=h.replace('cs.forEach(function(e,k){','cs.forEach(function(e,kk){var k=kk%8;if(kk>=8)e.querySelector("#ph").style.background="#fff";')
assert h.count('25600px')==1 and 'kk%8' in h
open(dst,'w').write(h)
