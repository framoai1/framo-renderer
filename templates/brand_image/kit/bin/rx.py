# FL / MB image variant (crossfade slideshow).  usage: python3 rx.py <sheet.png 1280x13600> <out.mp4> <fl|mb>
# env DUR=27 (default) or 25.  Timings come from timing.py.
import sys,subprocess,os,tempfile,shutil
K=os.environ.get('KIT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF=os.environ.get('FF') or '/workspace/bin/ffmpeg'
if not os.path.exists(FF): FF=shutil.which('ffmpeg') or FF
DUR=float(os.environ.get('DUR','27'))
sheet,out,mode=sys.argv[1],sys.argv[2],sys.argv[3]
pl=subprocess.run(['python3',K+'/bin/timing.py',mode,str(int(DUR)),'tim'],capture_output=True,text=True,check=True).stdout.strip()
MUS=os.environ.get('MUS') or '%s/media/mus%d.wav'%(K,int(DUR))
P=[tuple(map(float,x.split(':'))) for x in pl.split(',')]
N=len(P)+1;d=[]
for k in range(N):
    start=0 if k==0 else P[k-1][0]
    end=DUR if k==N-1 else P[k][0]+P[k][1]
    d.append(end-start)
td=tempfile.mkdtemp(prefix='rx_')
for k in range(N): subprocess.run([FF,'-y','-v','error','-i',sheet,'-vf','crop=1280:1600:0:%d,scale=1080:1350:flags=lanczos'%(k*1600),td+'/s%d.png'%k],check=True)
args=[FF,'-y','-v','warning']
for k in range(N): args+=['-loop','1','-framerate','30','-t','%.3f'%d[k],'-i',td+'/s%d.png'%k]
args+=['-i',MUS]
f=['[%d:v]setsar=1,format=yuv420p,fps=30[s%d]'%(k,k) for k in range(N)]
prev='s0'
for k in range(1,N):
    T,dd=P[k-1]
    f.append('[%s][s%d]xfade=transition=fade:duration=%.2f:offset=%.3f[x%d]'%(prev,k,dd,T,k));prev='x%d'%k
f.append('[%s]trim=duration=%g[v]'%(prev,DUR))
args+=['-filter_complex',';'.join(f),'-map','[v]','-map','%d:a'%N,'-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-t','%g'%DUR,'-movflags','+faststart','-threads','2',out]
r=subprocess.run(args,capture_output=True,text=True);print(r.stderr[-1500:]);r.check_returncode();shutil.rmtree(td);print('done',out)
