#!/usr/bin/env python3
# Nation Frame reel - FINAL design (NF Reel Final Design Kit, 23 Dec 2026 EAEU, Dec 17 settings, nfkit18 border).
# Exact port of the approved builders: gen/mkreel.py + gen/meas.py (text layout), nfkit18/scripts/build4.sh
# (main + end card), dec16_4/mkaudio.py (news bed + card SFX) and apply_border.sh (red progress border: plain edge at the start, red line grows one way to the last frame).
# Only the paths changed (everything is read from ./assets and ../fonts) and the clip step is automatic.
#
# usage: python3 build.py job.json out.mp4
# job.json = {
#   "nf": {"tag": "پاکستان | موسم",
#          "intro": [[["ملک بھر میں", false], ["بارش اور برفباری", true]], [["سے", false], ["سردی", true], ["بڑھ گئی", false]]],
#          "cards": [[[seg, gold], ...] x4],           # exactly 4 cards, every card = one complete news sentence (full detail)
#          "cardBreaks": [k1, k2, k3, k4]},           # words on line 1 of each card (2 lines, black text on yellow strips)
#   "clipFiles": ["/abs/src1.mp4", ...],               # real related news video(s), already downloaded (muted here)
#   "clipSegs": [{"file":0,"start":33,"end":36,"crop":"crop=1298:1080:280:0"}, ...]   # optional exact cut list
#   "imageFiles": [...]                                 # only if no clip could be found (fallback, slow zoom)
# }
import json, os, re, subprocess, sys, tempfile, shutil

HERE = os.path.dirname(os.path.abspath(__file__)); A = HERE + '/assets'; FONTS = os.path.abspath(HERE + '/../fonts')
FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
job = json.load(open(sys.argv[1], encoding='utf-8')); OUT = os.path.abspath(sys.argv[2])
W = tempfile.mkdtemp(prefix='nfreel_')
fc_conf = W + '/fonts.conf'
open(fc_conf, 'w').write(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>{FONTS}</dir><cachedir>{W}/fcc</cachedir></fontconfig>')
os.environ['FONTCONFIG_FILE'] = fc_conf
def ff(*a, **k): return subprocess.run([FF, '-v', 'error', '-y', *a], check=True, **k)

# ---------------------------------------------------------------- text measure (gen/meas.py)
HDR = open(A + '/example_main.ass', encoding='utf-8').read().split('[Events]')[0] + '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
_cache = {}
BOLD_TAG = '\\b1'
def measure(txt, fs, scx=100, bold=False):
    k = (txt, fs, scx, bold); bt = BOLD_TAG if bold else ''
    if k in _cache: return _cache[k]
    m = W + '/m.ass'
    open(m, 'w', encoding='utf-8').write(HDR.replace('PlayResX: 1080', 'PlayResX: 3000').replace('PlayResY: 1920', 'PlayResY: 1000') + f"Dialogue: 0,0:00:00.00,0:00:01.00,U,,0,0,0,,{{\\an5\\fs{fs}\\fscx{scx}{bt}\\pos(1500,500)}}{txt}\n")
    raw = subprocess.run([FF, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=3000x1000:d=0.1', '-vf', f'ass={m}:fontsdir={FONTS},format=gray', '-frames:v', '1', '-f', 'rawvideo', '-'], capture_output=True).stdout
    Wd = 3000; xs = []; ys = []
    for y in range(0, 1000):
        ln = raw[y * Wd:(y + 1) * Wd]
        if ln and max(ln) > 60:
            ys.append(y); a = next(i for i in range(Wd) if ln[i] > 60); b = Wd - 1 - next(i for i in range(Wd) if ln[Wd - 1 - i] > 60); xs += [a, b]
    if not xs: raise SystemExit('text did not render (font missing?): ' + txt)
    r = (min(xs), max(xs), min(ys), max(ys)); _cache[k] = r; return r

# ---------------------------------------------------------------- ASS (gen/mkreel.py)
cfg = job['nf']
ex = open(A + '/example_main.ass', encoding='utf-8').read().split('\n'); exend = open(A + '/example_end.ass', encoding='utf-8').read()
hdr = [l for l in ex if not l.startswith('Dialogue')]; dl = [l for l in ex if l.startswith('Dialogue')]
def k_(r): return 0.5523 * r
def rr(x, y, w, h, r):
    kk = k_(r); return (f"m {x+r} {y} l {x+w-r} {y} b {x+w-r+kk} {y} {x+w} {y+r-kk} {x+w} {y+r} l {x+w} {y+h-r} "
      f"b {x+w} {y+h-r+kk} {x+w-r+kk} {y+h} {x+w-r} {y+h} l {x+r} {y+h} b {x+r-kk} {y+h} {x} {y+h-r+kk} {x} {y+h-r} l {x} {y+r} b {x} {y+r-kk} {x+r-kk} {y} {x+r} {y}")
def T(s): return f"0:{int(s//60):02d}:{s%60:05.2f}"
def shp(l, t0, t1, col, path, fad): return f"Dialogue: {l},{T(t0)},{T(t1)},S,,0,0,0,,{{\\an7\\pos(0,0)\\bord0\\shad0\\1c{col}\\1a&H00&{fad}\\p1}}{path}{{\\p0}}"
def txt(l, t0, t1, x, y, fs, col, fad, scx, s): return f"Dialogue: {l},{T(t0)},{T(t1)},U,,0,0,0,,{{\\an5\\pos({x:.1f},{y:.1f})\\fs{fs}\\1c{col}{fad}\\fscx{scx}}}{s}"
WH = '&H00FFFFFF&'; NV = '&H004A1D0B&'; GD = '&H005CC3EE&'; RD = '&H003E26DF&'
clean = lambda s: re.sub(r'[{}\\\n\r]', ' ', str(s)).strip()
E = []
tag = clean(cfg['tag']); a, b, c, d = measure(tag, 88, 105); tw = b - a; tcx = (a + b) / 2 - 1500
ex_tag = measure('دنیا | سیاست', 88, 105); padx = (168 - (ex_tag[1] - ex_tag[0])) / 2
bw = tw + 2 * padx; x0 = 1017 - bw
E.append(shp(1, 0, 27, RD, rr(x0, 44, bw, 71, 8), ''))
E.append(txt(2, 0, 27, (x0 + 1017) / 2 - tcx, 84.0, 88, WH, '', 105, tag))
E.append(dl[2])  # photo light border
def layout(segs, fs, scx, gap, goldpad, cx0=540):
    ms = []
    for s, g in segs:
        a, b, c, d = measure(s, fs, scx); w = b - a; ms.append((s, g, w, (a + b) / 2 - 1500, (c + d) / 2 - 500, d - c))
    tot = sum(w + (2 * goldpad if g else 0) for s, g, w, _, _, _ in ms) + gap * (len(ms) - 1)
    R = cx0 + tot / 2; res = []
    for s, g, w, cx, cy, h in ms:
        ww = w + (2 * goldpad if g else 0); ic = R - ww / 2; res.append((s, g, w, ic, cx, cy, h)); R -= ww + gap
    return res, tot
intro = [[(clean(s), bool(g)) for s, g in line if clean(s)] for line in cfg['intro']][:2]
fs = 200
while True:
    L = [layout(line, fs, 100, 33.5, 20) for line in intro]
    if max(t for _, t in L) <= 900 or fs <= 120: break
    fs -= 5
ys = [1148.2, 1337.2]; starts = [0.57, 1.53]
for li, (res, _) in enumerate(L):
    t0 = starts[li]; fad = '\\fad(300,230)'
    for s, g, w, ic, cx, cy, h in res:
        if g: iy = ys[li] + cy; E.append(shp(2, t0, 7.27, GD, rr(ic - w / 2 - 20, iy - h / 2 - 20, w + 40, h + 40, 6), fad))
        E.append(txt(3, t0, 7.27, ic - cx, ys[li], fs, NV if g else WH, fad, 100, s))
dots = [l for l in dl if '1314' in l]
ct = [(7.53, 12.27), (12.53, 17.27), (17.53, 22.27), (22.53, 27.0)]
cards = [[(clean(s), bool(g)) for s, g in card if clean(s)] for card in cfg['cards']][:4]
assert len(cards) == 4 and len(intro) == 2, 'nf reel needs 2 intro lines and 4 cards'
# 1 Jan 2027 (owner approved as perfect): every card shows the FULL news detail in TWO lines of black text, each line on
# its own yellow strip below the video box, so a viewer gets as much of the story as possible in 30 s. The worker sends
# the card as one complete sentence plus nf.cardBreaks[i] = how many words go on line 1 (a natural Urdu break); without
# it the split is made here (balanced, line 2 never opens with a postposition / conjunction).
YL = GD; BK = '&H00000000&'
BIDI = re.compile('[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
NOSTART = set('کے کی کا میں سے نے کو پر تک اور جبکہ کہ یا'.split())
def card_words(segs): return [w for w in BIDI.sub(' ', ' '.join(s for s, _ in segs)).split() if w]
def card_split(words, k=None):
    n = len(words)
    if n < 2: return [words, []]
    if not isinstance(k, int) or not 1 <= k < n:
        best = None
        for j in range(1, n):
            sc = abs(j - (n - j)) + (20 if words[j] in NOSTART else 0)
            if best is None or sc < best[0]: best = (sc, j)
        k = best[1]
    return [words[:k], words[k:]]
def rtl(t): return '\u202b' + t + '\u202c' if re.search('[0-9\u06f0-\u06f9]', t) else t
breaks = cfg.get('cardBreaks') or []
# 2 Jan 2027 (owner: "لکھائی آپ نے بہت چھوٹی کی ہے" - match the 1 Jan reel): the card text is the SAME SIZE as the owner-approved
# 1 Jan reel ("NF Reel NEW FINAL Design - Full Detail Subtitles (1 Jan 2027)"), measured from its frames:
#   Noto Nastaliq Urdu BOLD (wght 700), font size 150-182 at 110-113% width (the 1 Jan cards measured fs 156-182 / 113%),
#   ink up to ~975 px wide, strips hugging the text (24 px each side, at most 1008 px = 36 px from the screen edge),
#   strip height = tallest line + 6 px (never under 130), line-1 strip ends at y 1211, line-2 strip starts at y 1238,
#   page dots moved down to y 1407 under the strips.
# The chunk18 port (1 Jan) had drawn the cards at fs 128 regular weight with a 840 px limit and then SHRANK long lines to
# fs ~76-100 (today's reel: ink 53-89 px high vs 107-148 px on 1 Jan). The size now never drops below CARD_FS_MIN: a long
# card is first re-broken into two balanced lines, and only if a line still cannot fit at the floor is it drawn at the
# floor with a narrower width (never smaller type) and NF_CARD_TOO_LONG is printed so the worker shortens the wording.
CARD_FS_MAX, CARD_FS_MIN, CARD_SC_MAX, CARD_SC_MIN, CARD_SC_FLOOR = 182, 150, 113, 105, 92
INK_MAX = 960; PADX = 24; STRIP_MIN_H = 130; S1_BOTTOM = 1211; S2_TOP = 1238; DOT_DY = 1407 - 1314
def fit(lines_):
    """largest Jan-1 size (fs, fscx) at which every line fits INK_MAX; None if not even at the floor"""
    for cfs_ in range(CARD_FS_MAX, CARD_FS_MIN - 1, -4):
        for csc_ in range(CARD_SC_MAX, CARD_SC_MIN - 1, -4):
            ms_ = [measure(rtl(l), cfs_, csc_, True) for l in lines_]
            if max(m[1] - m[0] for m in ms_) <= INK_MAX: return cfs_, csc_, ms_
    return None
card_lines = []; card_fit = []; too_long = []
for i, segs in enumerate(cards):
    t0, t1 = ct[i]; fad = '\\fad(370,230)' if i < 3 else '\\fad(370,0)'
    words = card_words(segs)
    lines = [' '.join(x) for x in card_split(words, breaks[i] if i < len(breaks) else None) if x]
    got = fit(lines)
    if got is None and len(words) >= 2:   # re-break: the split whose longer line is narrowest (line 2 never opens with کے / اور ...)
        best = None
        for k in range(1, len(words)):
            if words[k] in NOSTART: continue
            ls = [' '.join(words[:k]), ' '.join(words[k:])]
            wmax = max(measure(rtl(l), CARD_FS_MIN, CARD_SC_MIN, True)[1] - measure(rtl(l), CARD_FS_MIN, CARD_SC_MIN, True)[0] for l in ls)
            if best is None or wmax < best[0]: best = (wmax, ls)
        if best: lines = best[1]; got = fit(lines)
    if got is None:   # still too long: keep the floor SIZE, narrow the letters (never smaller type), flag it for the worker
        cfs = CARD_FS_MIN; csc = CARD_SC_MIN
        while csc > CARD_SC_FLOOR:
            ms = [measure(rtl(l), cfs, csc, True) for l in lines]
            if max(m[1] - m[0] for m in ms) <= INK_MAX + 40: break
            csc -= 2
        ms = [measure(rtl(l), cfs, csc, True) for l in lines]; too_long.append(i + 1)
    else: cfs, csc, ms = got
    card_lines.append(lines); card_fit.append((cfs, csc))
    sh = max(STRIP_MIN_H, max(m[3] - m[2] + 1 for m in ms) + 6)
    tops = [S1_BOTTOM - sh + 1, S2_TOP] if len(lines) == 2 else [(S1_BOTTOM + S2_TOP) / 2 - sh / 2]
    for li, (l, m) in enumerate(zip(lines, ms)):
        w = m[1] - m[0]; cx = (m[0] + m[1]) / 2 - 1500; cy = (m[2] + m[3]) / 2 - 500; y = tops[li] + sh / 2
        E.append(shp(1, t0, t1, YL, rr(540 - w / 2 - PADX, tops[li], w + 2 * PADX, sh, 10), fad))          # yellow strip
        E.append(txt(3, t0, t1, 540 - cx, y - cy, cfs, BK, fad + '\\b1', csc, rtl(l)))                   # black bold text, centred
    dy = max(DOT_DY, int(tops[-1] + sh + 16 - 1314))
    def _dots(l, dy=dy): return re.sub(r'(\d+(?:\.\d+)?) (\d+(?:\.\d+)?)', lambda mm: mm[1] + ' ' + (('%g' % (float(mm[2]) + dy)) if 1300 <= float(mm[2]) <= 1340 else mm[2]), l)
    for dline in [l for l in dots if T(ct[i][0]) in l]: hd, pth = dline.split('\\p1}', 1); E.append(hd + '\\p1}' + _dots(pth))   # dots under the strips
open(W + '/main.ass', 'w', encoding='utf-8').write('\n'.join(hdr).rstrip('\n') + '\n' + '\n'.join(E) + '\n')
e = exend.replace('دنیا | سیاست', tag); el = e.split('\n')
for j, l in enumerate(el):
    if l.startswith('Dialogue') and '\\p1}' in l and '799.5' in l:
        el[j] = re.sub(r'\\p1\}.*\{\\p0\}', '\\\\p1}' + rr(540 - bw / 2, 799.5, bw, 72, 9).replace('\\', '\\\\') + '{\\\\p0}', l)
    if l.startswith('Dialogue') and tag in l:
        el[j] = re.sub(r'\\pos\([^)]*\)', f'\\\\pos({540-tcx:.1f},845.0)', l)
open(W + '/end.ass', 'w', encoding='utf-8').write('\n'.join(el))

# ---------------------------------------------------------------- clip (904x752, 30 fps, >= 900 frames, muted)
def dur(f):
    try: return float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip())
    except Exception: return 0.0

# 2 Jan 2027 (owner): a picture / clip with blurred or plain bands baked in (letterbox bars, blur-padded news photos,
# phone videos on a blurred background) must not show those bands inside the red border: they are found by row/column
# detail (edge energy) and cut off, then the media is scaled to FILL the box (crop to fill, never letterboxed).
def band_crop(f, t=None):
    try:
        a = ['-ss', str(t)] if t is not None else []
        r = subprocess.run([FF, '-v', 'error', *a, '-i', f, '-frames:v', '1', '-vf', 'scale=160:120,format=gray', '-f', 'rawvideo', '-'], capture_output=True)
        px = r.stdout
        if len(px) < 160 * 120: return ''
        Wd, Hd = 160, 120
        row = [sum(abs(px[y * Wd + x + 1] - 2 * px[y * Wd + x] + px[y * Wd + x - 1]) for x in range(1, Wd - 1)) / Wd for y in range(Hd)]   # 2nd difference: ~0 on blur
        col = [sum(abs(px[(y + 1) * Wd + x] - 2 * px[y * Wd + x] + px[(y - 1) * Wd + x]) for y in range(1, Hd - 1)) / Hd for x in range(Wd)]
        def edges(v):
            m = sorted(v)[len(v) // 2]; lim = max(0.35, m * 0.22); a_ = 0; b_ = len(v)
            while a_ < len(v) // 3 and v[a_] < lim: a_ += 1
            while b_ > len(v) * 2 // 3 and v[b_ - 1] < lim: b_ -= 1
            return a_, b_
        y0, y1 = edges(row); x0, x1 = edges(col)
        if y0 < 0.05 * Hd: y0 = 0
        if Hd - y1 < 0.05 * Hd: y1 = Hd
        if x0 < 0.05 * Wd: x0 = 0
        if Wd - x1 < 0.05 * Wd: x1 = Wd
        if (y0, y1, x0, x1) == (0, Hd, 0, Wd): return ''
        y0 += 1 if y0 else 0; y1 -= 1 if y1 < Hd else 0; x0 += 1 if x0 else 0; x1 -= 1 if x1 < Wd else 0
        return f"crop=trunc(iw*{(x1-x0)/Wd:.4f}/2)*2:trunc(ih*{(y1-y0)/Hd:.4f}/2)*2:trunc(iw*{x0/Wd:.4f}):trunc(ih*{y0/Hd:.4f}),"
    except Exception:
        return ''
CLIP = W + '/clip.mp4'; NEED = 30.6
files = [f for f in job.get('clipFiles') or [] if os.path.exists(f) and dur(f) > 1.5]
# default logo-safe crop: channel logos/tickers sit in the corners and the bottom strip -> keep the centre 80% x 84%
DEF_CROP = os.environ.get('NF_CLIP_CROP', 'crop=trunc(iw*0.80/2)*2:trunc(ih*0.84/2)*2:trunc(iw*0.10/2)*2:trunc(ih*0.06/2)*2')
FIT = 'scale=904:752:force_original_aspect_ratio=increase:flags=lanczos,crop=904:752'
segs = []
XF = 0.25   # 27 Dec: short dissolve between news shots (was a hard cut)
if job.get('clipSegs') and files:
    for s in job['clipSegs']:
        if 0 <= int(s.get('file', 0)) < len(files): segs.append((int(s.get('file', 0)), float(s['start']), float(s['end']), s.get('crop') or DEF_CROP))
elif files:
    # cut every source into 2.5-3.5 s shots, alternate sources, skip the first 8% (intro/titles) of each one
    pos = [max(0.0, dur(f) * 0.08) for f in files]; ln = [dur(f) for f in files]; tot = 0.0; i = 0; guard = 0
    while tot - XF * max(0, len(segs) - 1) < NEED and guard < 200:
        guard += 1; k = i % len(files); i += 1
        L = 3.0 if len(files) > 1 else 4.0
        if pos[k] + L > ln[k] - 0.3: pos[k] = max(0.0, ln[k] * 0.08)
        if pos[k] + 1.0 > ln[k]: continue
        e_ = min(ln[k] - 0.3, pos[k] + L); segs.append((k, pos[k], e_, DEF_CROP)); tot += e_ - pos[k]; pos[k] = e_ + 0.5
fc = []; BANDS = {}
if segs:
    for i, (s, a_, b_, cr) in enumerate(segs):
        bc = BANDS.setdefault((s, round(a_)), band_crop(files[s], a_ + 0.5)) if cr == DEF_CROP else ''
        fc.append(f"[{s}:v]trim=start={a_}:end={b_},setpts=PTS-STARTPTS,{bc}{cr},{FIT},setsar=1,fps=30[s{i}]")
    n = len(segs); ins = sum((['-i', f] for f in files), [])
    # shots joined with a 0.25 s dissolve (offsets from the real shot lengths); plain cuts if this ffmpeg refuses it
    xf = list(fc); cur = 's0'; off = 0.0
    for i in range(1, n):
        off += (segs[i - 1][2] - segs[i - 1][1]) - XF; xf.append(f"[{cur}][s{i}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{i}]"); cur = f'x{i}'
    xf.append(f"[{cur}]tpad=stop_mode=clone:stop_duration=3,trim=end_frame=915,format=yuv420p[v]")
    fc.append(''.join(f'[s{i}]' for i in range(n)) + f"concat=n={n}:v=1:a=0,tpad=stop_mode=clone:stop_duration=3,trim=end_frame=915,format=yuv420p[v]")
    try:
        if n < 2: raise RuntimeError('one shot')
        ff(*ins, '-filter_complex', ';'.join(xf), '-map', '[v]', '-an', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', CLIP)
    except Exception:
        ff(*ins, '-filter_complex', ';'.join(fc), '-map', '[v]', '-an', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', CLIP)
else:
    imgs = [f for f in job.get('imageFiles') or [] if os.path.exists(f)]
    if not imgs: raise SystemExit('no news clip or picture for the top box')
    # 27 Dec: no news video found -> every photo moves (zoom in / pan / zoom out, never one still) and the photos
    # dissolve into each other; a single photo is shown twice with two different moves so the box never freezes.
    if len(imgs) == 1: imgs = imgs * 2
    XI = 0.6; per = (NEED + XI * (len(imgs) - 1)) / len(imgs); parts = []
    MOVES = ["z='min(1.0+0.16*on/{n},1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.14':x='(iw-iw/zoom)*on/{n}':y='(ih-ih/zoom)*0.45'",
             "z='max(1.16-0.16*on/{n},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "z='1.14':x='(iw-iw/zoom)*(1-on/{n})':y='(ih-ih/zoom)*0.55'"]
    for i, f in enumerate(imgs):
        fr = int(per * 30) + 1; p = W + f'/im{i}.mp4'; mv = MOVES[i % len(MOVES)].format(n=fr)
        bc = band_crop(f); print('NF_BANDS', os.path.basename(f), bc or 'none')
        ff('-loop', '1', '-i', f, '-vf', f"{bc}scale=1808:1504:force_original_aspect_ratio=increase,crop=1808:1504,zoompan={mv}:d={fr}:s=904x752:fps=30,setsar=1", '-frames:v', str(fr), '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-pix_fmt', 'yuv420p', p)
        parts.append(p)
    try:
        ins = sum((['-i', p] for p in parts), []); xf = []; cur = '0:v'; off = 0.0
        for i in range(1, len(parts)):
            off += per - XI; xf.append(f"[{cur}][{i}:v]xfade=transition=fade:duration={XI}:offset={off:.3f}[x{i}]"); cur = f'x{i}'
        xf.append(f"[{cur}]tpad=stop_mode=clone:stop_duration=3,trim=end_frame=915,format=yuv420p[v]")
        ff(*ins, '-filter_complex', ';'.join(xf), '-map', '[v]', '-an', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', CLIP)
    except Exception:
        open(W + '/l.txt', 'w').write(''.join(f"file '{p}'\n" for p in parts))
        ff('-f', 'concat', '-safe', '0', '-i', W + '/l.txt', '-vf', 'tpad=stop_mode=clone:stop_duration=3,trim=end_frame=915', '-an', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-pix_fmt', 'yuv420p', CLIP)

# ---------------------------------------------------------------- main + end (nfkit18/scripts/build4.sh)
ES = 810
CM = "out_color_matrix=bt601,setparams=colorspace=smpte170m:color_primaries=bt709:color_trc=bt709"
ff('-loop', '1', '-framerate', '30', '-i', A + '/tplM3_main_bigHeader.png', '-i', CLIP, '-loop', '1', '-i', A + '/maskM2.png', '-filter_complex',
   f"[1]trim=end_frame=810,setpts=PTS-STARTPTS,scale=904:752:{CM},setsar=1,tpad=stop_mode=clone:stop=810,format=yuva420p[c0];[2]format=gray,trim=end_frame=820[m];[c0][m]alphamerge[c];[0][c]overlay=88:150:shortest=1,trim=end_frame=810,ass={W}/main.ass:fontsdir={FONTS},format=yuv420p[v]",
   '-map', '[v]', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-colorspace', 'smpte170m', W + '/main.mp4')
ff('-loop', '1', '-framerate', '30', '-i', A + '/tplE2_end.png', '-i', CLIP, '-loop', '1', '-i', A + '/maskE2.png', '-filter_complex',
   f"[1]trim=start_frame={ES}:end_frame={ES+90},setpts=PTS-STARTPTS,scale=678:564:{CM},crop=644:564,setsar=1,tpad=stop_mode=clone:stop=90,format=yuva420p[c0];[2]format=gray,trim=end_frame=100[m];[c0][m]alphamerge[c];[0][c]overlay=218:288:shortest=1,trim=end_frame=90,ass={W}/end.ass:fontsdir={FONTS},format=yuv420p[v]",
   '-map', '[v]', '-r', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-colorspace', 'smpte170m', W + '/end.mp4')

# ---------------------------------------------------------------- audio (dec16_4/mkaudio.py, locked Dec 17 r3)
ts = set()
for l in open(W + '/main.ass', encoding='utf-8'):
    m = re.match(r'Dialogue: \d+,(\d+):(\d+):([\d.]+),', l)
    if m:
        s = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
        if s > 0.05: ts.add(round(s, 2))
ts = sorted(ts) + [27.0]; hits = []
for t in ts:
    if not hits or t - hits[-1] > 0.4: hits.append(t)
HIT = 0.40; delay = ts[0] % 1.0
afc = [f"[0]adelay={int(delay*1000)}|{int(delay*1000)},atrim=0:30,asetpts=PTS-STARTPTS[bed]"]; lab = ['[bed]']
for i, t in enumerate(hits):
    dd = max(0, int((t - HIT) * 1000)); afc.append(f"[1]volume=-2dB,adelay={dd}|{dd}[s{i}]"); lab.append(f'[s{i}]')
afc.append(''.join(lab) + f"amix=inputs={len(lab)}:normalize=0:duration=first,afade=t=out:st=28.5:d=1.5,apad=whole_dur=30,atrim=0:30[a]")
ff('-i', A + '/NF_news_bed.wav', '-i', A + '/NF_sfx_card.wav', '-filter_complex', ';'.join(afc), '-map', '[a]', '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', W + '/audio.wav')
ff('-i', W + '/main.mp4', '-i', W + '/end.mp4', '-i', W + '/audio.wav', '-filter_complex', "[0][1]concat=n=2:v=1[v];[2]atrim=0:30,asetpts=PTS-STARTPTS,apad=whole_dur=30[a]",
   '-map', '[v]', '-map', '[a]', '-t', '30', '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-colorspace', 'smpte170m', '-c:a', 'aac', '-b:a', '160k', W + '/pre.mp4')

# ---------------------------------------------------------------- red progress border (1 Jan 2027, owner)
# The box edge starts PLAIN (light, not red); the red line grows in ONE direction only, continuously across the whole
# reel (main box, then the same progress continues on the end-card box), never resets / restarts / goes back, and the
# whole edge is red exactly on the last frame (frame 899). assets/gen_border.py makes both layers:
#   ring_main.mkv = frames 0..809 around the main clip, ring_end.mkv = frames 810..899 around the end-card clip.
# The end layer is shifted to start at frame 810 (27 s) so its first frame lines up with the end card.
MX, MY, EX, EY, SPLIT, TOTAL = 76, 138, 206, 276, 810, 900
ff('-i', W + '/pre.mp4', '-i', A + '/ring_main.mkv', '-i', A + '/ring_end.mkv', '-filter_complex',
   f"[0:v]format=yuv444p[m0];[2:v]setpts=PTS-STARTPTS+{SPLIT}/(30*TB)[re];[m0][1:v]overlay={MX}:{MY}:eof_action=pass:enable='lt(n,{SPLIT})'[m1];[m1][re]overlay={EX}:{EY}:eof_action=repeat:enable='gte(n,{SPLIT})',format=yuv420p[out]",
   '-map', '[out]', '-map', '0:a?', '-c:a', 'copy', '-frames:v', str(TOTAL), '-c:v', 'libx264', '-preset', os.environ.get('NF_PRESET', 'medium'), '-profile:v', 'high', '-pix_fmt', 'yuv420p',
   '-b:v', '5500k', '-minrate', '5500k', '-maxrate', '5500k', '-bufsize', '11000k', '-x264-params', 'nal-hrd=cbr', '-g', '60',
   '-colorspace', 'smpte170m', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', OUT)
if os.environ.get('KEEP') != '1': shutil.rmtree(W, ignore_errors=True)
print('NF_REEL_OK', OUT, 'intro_fs', fs, 'segs', len(segs), 'card_fit', json.dumps(card_fit), 'card_lines', json.dumps(card_lines, ensure_ascii=False))
if too_long: print('NF_CARD_TOO_LONG', json.dumps(too_long))
