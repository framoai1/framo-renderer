#!/usr/bin/env python3
# Mobile Frame review video - FINAL review design (Galaxy A17 v3 approved 15 Dec, kit of 24 Dec "Poco M8 5G").
# assets/gen.py = the kit's gen.py with only phone name + slides read from the job; base.png, DM Sans, music S1,
# card SFX and the outro (6 s of the approved reference video, pill + divider patched from base.png) are kit files.
# usage: python3 build.py job.json out.mp4
# job.json = { "mf": { "phone": "Xiaomi Poco M8 5G", "short": "Poco M8 5G",
#     "slides": [ {"title": "Xiaomi Poco M8 5G", "lines": [[["Price In Pakistan:", false], ["Rs 99,999", true]]], "dur": 6.5, "img": "both"}, ... ] },
#   "front": "/abs/front.png", "back": "/abs/back.png" }     # official images, transparent PNG best (white bg is keyed out)
import json, os, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); A = HERE + '/assets'; FONTS = os.path.abspath(HERE + '/../fonts')
FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
job = json.load(open(sys.argv[1], encoding='utf-8')); OUT = os.path.abspath(sys.argv[2])
for _k in ('front', 'back'):   # 27 Dec render #19: paths are made absolute before os.chdir below
    if job.get(_k): job[_k] = os.path.abspath(job[_k])
W = tempfile.mkdtemp(prefix='mfr_'); os.chdir(W)
def ff(*a): subprocess.run([FF, '-v', 'error', '-y', *a], check=True)
mf = job['mf']
json.dump(mf, open(W + '/mf.json', 'w', encoding='utf-8'), ensure_ascii=False)
r = subprocess.run(['python3', A + '/gen.py'], env=dict(os.environ, MF_JOB=W + '/mf.json', MF_FONTS=FONTS), cwd=W, capture_output=True, text=True)
if r.returncode: raise SystemExit('gen failed (a title or line is too long for the design?): ' + r.stderr[-500:])
T = json.load(open(W + '/timing.json')); st = T['starts']; du = T['durs']; im = T['imgs']; END = T['end']; TOT = T['total']
sys.path.insert(0, os.path.abspath(HERE + '/../lib')); import phonefit   # 28 Dec mfzoom
fr = job.get('front') if job.get('front') and os.path.exists(job.get('front')) else None
bk = job.get('back') if job.get('back') and os.path.exists(job.get('back')) else None
import hashlib
def _md5(f):
    with open(f, 'rb') as h: return hashlib.md5(h.read()).hexdigest()
# 28 Dec mfzoom: the same picture under two links (front + back) counts as ONE picture (card 1 showed it twice)
same = bool(fr and bk and (os.path.realpath(fr) == os.path.realpath(bk) or _md5(fr) == _md5(bk) or phonefit.same_picture(fr, bk)))   # mfzoom2: also the same photo at another size/link
one_pic = not (fr and bk)
fr = fr or bk; bk = bk or fr
if one_pic: same = True   # mfzoom3: only ONE picture given -> card 1 shows it once (was the same photo twice)
print('::notice title=PHONEFIT::one picture given=%s same=%s' % (one_pic, same), flush=True)
if not fr: raise SystemExit('no phone image')
# 28 Dec mfzoom (owner): the phone fills the white box top to bottom with a small even margin. White box in base.png =
# x 60..1019, y 216..945; phone area = BOX_X..BOX_X+BOX_W, BOX_Y..BOX_Y+BOX_H (PAD inside the box on every side).
# Each picture is trimmed to the phone's own outline first (its white margins were what left the empty space).
PAD = 24; BOX_X, BOX_Y, BOX_W, BOX_H = 60 + PAD + 16, 216 + PAD, 960 - 2 * (PAD + 16), 730 - 2 * PAD
f1, fw, fh, _ = phonefit.fit(fr, BOX_W, BOX_H, W + '/front_fit.png', W, tag='front')
b1, bw, bh, _ = (f1, fw, fh, 0) if same else phonefit.fit(bk, BOX_W, BOX_H, W + '/back_fit.png', W, tag='back')
phonefit.canvas([(f1, fw, fh)], BOX_W, BOX_H, W + '/front.png'); phonefit.canvas([(b1, bw, bh)], BOX_W, BOX_H, W + '/back.png')
if same:   # one picture (often already front + back in one photo): the 'both' card shows it once, large
    phonefit.canvas([(f1, fw, fh)], BOX_W, BOX_H, W + '/both.png')
else:      # back + front side by side, each as tall as the box allows inside half the width
    hw = (BOX_W - 16) // 2
    b2, bw2, bh2, _ = phonefit.fit(bk, hw, BOX_H, W + '/back_half.png', W, tag='backh')
    f2, fw2, fh2, _ = phonefit.fit(fr, hw, BOX_H, W + '/front_half.png', W, tag='fronth')
    phonefit.canvas([(b2, bw2, bh2), (f2, fw2, fh2)], BOX_W, BOX_H, W + '/both.png')
def en(name):
    iv = ['between(t,%.3f,%.3f)' % (st[i], st[i] + du[i] - 0.001) for i in range(len(st)) if im[i] == name]
    return '+'.join(iv) if iv else '0'
fc = ("[1:v]format=rgba[b1];[2:v]format=rgba[b2];[3:v]format=rgba[b3];"
      "[0:v][b1]overlay=%d:%d:enable='%s'[v1];[v1][b2]overlay=%d:%d:enable='%s'[v2];[v2][b3]overlay=%d:%d:enable='%s',format=yuv420p,setsar=1[main];" % (BOX_X, BOX_Y, en('both'), BOX_X, BOX_Y, en('back'), BOX_X, BOX_Y, en('front')) +
      "[5:v]split=2[p0][p1];[p0]crop=262:94:779:69[pc];[p1]crop=537:62:39:1449[dc];"
      "[4:v]setpts=PTS-STARTPTS,fps=30[o0];[o0][pc]overlay=779:69[o1];[o1][dc]overlay=39:1449,format=yuv420p,setsar=1[out2];"
      f"[main][out2]concat=n=2:v=1:a=0,subtitles={W}/main.ass:fontsdir={FONTS}[v]")
ff('-loop', '1', '-framerate', '30', '-t', str(END), '-i', A + '/base.png', '-loop', '1', '-framerate', '30', '-t', str(END), '-i', W + '/both.png',
   '-loop', '1', '-framerate', '30', '-t', str(END), '-i', W + '/back.png', '-loop', '1', '-framerate', '30', '-t', str(END), '-i', W + '/front.png',
   '-t', '6', '-i', A + '/outro_ref.mp4', '-loop', '1', '-framerate', '30', '-t', '6', '-i', A + '/base.png',
   '-filter_complex', fc, '-map', '[v]', '-r', '30', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', W + '/video.mp4')
fl = st[1:]; n = len(fl)
af = "[0:a]atrim=0:%.2f,asetpts=PTS-STARTPTS,apad=whole_dur=%.2f,afade=t=in:d=0.5,afade=t=out:st=%.2f:d=3,aresample=48000[m];" % (TOT, TOT, TOT - 5)
af += "[1:a]aresample=48000,volume=0.5,asplit=%d%s;" % (n, ''.join('[s%d]' % i for i in range(n)))
for i, t in enumerate(fl): af += "[s%d]adelay=%d:all=1[d%d];" % (i, round(t * 1000), i)
af += "[m]" + ''.join('[d%d]' % i for i in range(n)) + "amix=inputs=%d:duration=first:normalize=0[out]" % (n + 1)
ff('-i', A + '/music.m4a', '-i', A + '/NF_sfx_card.wav', '-filter_complex', af, '-map', '[out]', '-ar', '48000', '-ac', '2', W + '/audio.wav')
ff('-i', W + '/video.mp4', '-i', W + '/audio.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT)
if os.environ.get('KEEP') != '1': shutil.rmtree(W, ignore_errors=True)
print('MF_REVIEW_OK', OUT, TOT)
