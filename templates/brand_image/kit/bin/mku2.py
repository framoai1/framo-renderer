# make a .u2 data-URL loader for any html (same format as mksheet.py). usage: python3 mku2.py <in.html> <out.u2>
import sys,gzip,base64,urllib.parse
t=open(sys.argv[1]).read()
Z=base64.b64encode(gzip.compress(t.encode(),9,mtime=0)).decode()
js="(async()=>{const b=atob('%s');const u=Uint8Array.from(b,c=>c.charCodeAt(0));const s=new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'));const t=await new Response(s).text();document.open();document.write(t);document.close()})()"%Z
u='data:text/html;charset=utf-8,'+urllib.parse.quote('<script>'+js+'</script>',safe="()=>{};,'.:/")
open(sys.argv[2],'w').write(u);print(sys.argv[2],len(u))
