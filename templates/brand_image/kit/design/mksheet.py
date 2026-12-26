import sys,gzip,base64,urllib.parse
src,dst=sys.argv[1],sys.argv[2]
t=open(src).read()
a=t.index('st(CUR);Promise.all(')
b=t.index('</script>',a)
SH=('function SH(){var c=document.getElementById("c");document.documentElement.style.cssText="margin:0;width:1280px;height:auto;overflow:visible";'
 'document.body.style.cssText="margin:0;width:1280px;height:13600px;overflow:visible;background:#061427";c.style.top="0px";var cs=[c];'
 'for(var k=1;k<8;k++){var n=c.cloneNode(true);document.body.appendChild(n);cs.push(n)}'
 'cs.forEach(function(e,k){e.querySelectorAll("[data-g]").forEach(function(x){var v=+x.dataset.g<=k&&!(x.dataset.h&&k>=+x.dataset.h);x.style.visibility=v?"visible":"hidden"});'
 'e.querySelectorAll("[data-s]").forEach(function(x){x.classList.toggle("on",+x.dataset.s<=k)})});'
 'ld().then(function(){setTimeout(function(){window.SHEET=true;document.title="SHEET READY"},800)})}'
 'document.title="loading";Promise.all([document.fonts.ready,ld()]).then(()=>{fit();window.READY=true;SH()})')
t=t[:a]+SH+t[b:]
open(dst+'.html','w').write(t)
Z=base64.b64encode(gzip.compress(t.encode(),9,mtime=0)).decode()
js="(async()=>{const b=atob('%s');const u=Uint8Array.from(b,c=>c.charCodeAt(0));const s=new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'));const t=await new Response(s).text();document.open();document.write(t);document.close()})()"%Z
u='data:text/html;charset=utf-8,'+urllib.parse.quote('<script>'+js+'</script>',safe="()=>{};,'.:/")
open(dst+'.u2','w').write(u);print(dst,len(t),len(u))
