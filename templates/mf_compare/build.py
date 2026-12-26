#!/usr/bin/env python3
# Mobile Frame comparison video - FINAL design "18 Dec 2026 Moto Fix" as built for MF Dec 26 #1 (mf_dec26/build).
# assets/gen.py = that exact gen.py with only the phone-specific strings turned into job fields; base_fix.png,
# outro.mp4 (last 4 s of the reference), header.ass, DM Sans, music (MF Sound 4) and the card SFX are the kit files.
# usage: python3 build.py job.json out.mp4
# job.json = { "mf": { "nameA": "Honor X9e S", "nameB": "Infinix Note 60 Pro", "pill": "X9e S VS Note 60 Pro",
#     "divider": "X9e S Vs Note 60 Pro · Price & Specs", "winner": "A", "winnerLine": "Winner: Honor X9e S", "scoreLine": "5 Wins Vs 4 Wins",
#     "slides": [ {"title": "Price In Pakistan", "kind": "L|R|T|V", "left": ["Rs 134,999", "8GB / 256GB"], "right": [...], "dur": 7.0}, ...,
#                 {"title": "Final Verdict", "kind": "V", "dur": 6.0} ] },
#   "imageA": "/abs/phoneA.png", "imageB": "/abs/phoneB.png" }    # official images, transparent PNG best (white bg is keyed out)
import json, os, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); A = HERE + '/assets'; FONTS = os.path.abspath(HERE + '/../fonts')
FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
job = json.load(open(sys.argv[1], encoding='utf-8')); OUT = os.path.abspath(sys.argv[2])
for _k in ('imageA', 'imageB'):   # 27 Dec render #19: paths are made absolute before os.chdir below
    if job.get(_k): job[_k] = os.path.abspath(job[_k])
W = tempfile.mkdtemp(prefix='mfc_'); os.chdir(W)
def ff(*a): subprocess.run([FF, '-v', 'error', '-y', *a], check=True)
mf = job['mf']
for s in mf['slides']:
    s['title'] = str(s['title'])[:40]
    for k in ('left', 'right'):
        if s.get(k): s[k] = [str(x)[:22] for x in s[k]][:3]
json.dump(mf, open(W + '/mf.json', 'w', encoding='utf-8'), ensure_ascii=False)
env = dict(os.environ, MF_JOB=W + '/mf.json', MF_FONTS=FONTS)
r = subprocess.run(['python3', A + '/gen.py'], env=env, cwd=W, capture_output=True, text=True)
if r.returncode: raise SystemExit('gen failed: ' + r.stderr[-600:])
T = json.load(open(W + '/timing.json')); END = T['END']; TOT = END + 4.0
# phone pictures -> 426x490 transparent cut-outs for the two panels (72:366 and 579:366)
def phone(src, dst):
    if src and os.path.exists(src):
        alpha = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=pix_fmt', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.strip()
        key = '' if any(x in alpha for x in ('rgba', 'ya', 'bgra', 'argb', 'pal8')) else 'colorkey=0xFFFFFF:0.07:0.05,'
        ff('-i', src, '-vf', f'format=rgba,{key}scale=426:490:force_original_aspect_ratio=decrease:flags=lanczos,pad=426:490:(ow-iw)/2:(oh-ih)/2:color=0x00000000,format=rgba', '-frames:v', '1', dst)
    else: ff('-f', 'lavfi', '-i', 'color=c=0x00000000:s=426x490,format=rgba', '-frames:v', '1', dst)
phone(job.get('imageA'), W + '/phA.png'); phone(job.get('imageB'), W + '/phB.png')
ff('-loop', '1', '-framerate', '30', '-t', str(END), '-i', A + '/base_fix.png', '-i', W + '/phA.png', '-i', W + '/phB.png', '-filter_complex',
   f"[0][1]overlay=72:366[a];[a][2]overlay=579:366,subtitles={W}/main.ass:fontsdir={FONTS},format=yuv420p[v]", '-map', '[v]', '-r', '30', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', W + '/main.mp4')
# audio (render.sh): MF Sound 4 looped with a 2 s crossfade, card SFX on every slide change, bell on every highlight
L = float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', A + '/music.m4a'], capture_output=True, text=True).stdout.strip() or 75)
cut = min(71.0, L - 4.0)
fl = T['starts'][1:]; hl = T['hl']; n1, n2 = len(fl), len(hl)
f = (f"[0:a]atrim=0:{cut},asetpts=PTS-STARTPTS[x0];[2:a]atrim=start=8,asetpts=PTS-STARTPTS[x1];[x0][x1]acrossfade=d=2:c1=tri:c2=tri,volume=0.22,afade=t=in:d=0.6,"
     f"apad=whole_dur={TOT},atrim=0:{TOT},afade=t=out:st={TOT-2}:d=2,aresample=48000[m];")
f += "[1:a]volume=0.5,asplit=%d%s;" % (n1, ''.join('[s%d]' % i for i in range(n1)))
f += "aevalsrc='0.55*sin(2*PI*1760*t)*exp(-26*t)+0.3*sin(2*PI*2640*t)*exp(-34*t)|0.55*sin(2*PI*1760*t)*exp(-26*t)+0.3*sin(2*PI*2640*t)*exp(-34*t)':s=48000:d=0.4,asplit=%d%s;" % (n2, ''.join('[k%d]' % i for i in range(n2)))
for i, t in enumerate(fl): f += "[s%d]adelay=%d:all=1[d%d];" % (i, round(t * 1000), i)
for i, t in enumerate(hl): f += "[k%d]adelay=%d:all=1[e%d];" % (i, round(t * 1000), i)
f += "[m]" + ''.join('[d%d]' % i for i in range(n1)) + ''.join('[e%d]' % i for i in range(n2)) + "amix=inputs=%d:duration=first:normalize=0[out]" % (1 + n1 + n2)
open(W + '/af.txt', 'w').write(f)
ff('-i', A + '/music.m4a', '-i', A + '/NF_sfx_card.wav', '-i', A + '/music.m4a', '-filter_complex_script', W + '/af.txt', '-map', '[out]', '-ar', '48000', '-ac', '2', W + '/audio.wav')
open(W + '/list.txt', 'w').write(f"file '{W}/main.mp4'\nfile '{A}/outro.mp4'\n")
ff('-f', 'concat', '-safe', '0', '-i', W + '/list.txt', '-i', W + '/audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT)
if os.environ.get('KEEP') != '1': shutil.rmtree(W, ignore_errors=True)
print('MF_COMPARE_OK', OUT, round(TOT, 1))
