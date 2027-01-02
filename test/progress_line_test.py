#!/usr/bin/env python3
"""1 Jan 2027 owner rules for every red progress line (NF reel border, MF review panel, MF compare frame, custom bar):
  - the edge starts PLAIN (no red at the first frame),
  - the red line only ever moves forward (never resets / restarts / goes back), continuously,
  - the whole edge is red exactly on the last frame.
NF reel cards: 2 full lines of black text, each on a yellow strip.
usage: python3 test/progress_line_test.py      (stdlib only; ffprobe checks run when ffprobe is on PATH)"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TPL = ROOT + '/templates'
ok = 0
def check(name, cond, info=''):
    global ok
    if not cond: print('FAIL', name, info); sys.exit(1)
    ok += 1; print('PASS', name)
def load(path, name, env=None):
    old = dict(os.environ); os.environ.update(env or {})
    try:
        spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    finally: os.environ.clear(); os.environ.update(old)

# ---------------------------------------------------------------- NF reel border layer generator
G = load(TPL + '/nf_reel/assets/gen_border.py', 'gen_border')
ps = [G.progress(n) for n in range(G.TOTAL)]
check('NF progress: 0 at frame 0, exactly 1 at the last frame, strictly increasing, one clock for main + end card',
      ps[0] == 0.0 and ps[-1] == 1.0 and all(b > a for a, b in zip(ps, ps[1:])) and G.TOTAL == 900 and G.SPLIT == 810)
def red(buf):
    n = 0
    for i in range(0, len(buf), 4):
        r, g, b, a = buf[i], buf[i + 1], buf[i + 2], buf[i + 3]
        if a > 128 and r > 150 and g < 110 and b < 110: n += 1
    return n
def stroke(layer): return sum(1 for (s, i, d, rc, pm) in layer.pts if rc > 0.99 and pm > 0.99)
for nm, rc, pill, frames in (('main', G.MAIN, None, range(0, G.SPLIT)), ('end', G.END, G.PILL, range(G.SPLIT, G.TOTAL))):
    L = G.Layer(G.box(rc), rc, pill); seq = []
    for n in frames:
        buf = L.frame(G.progress(n))
        if n == frames[0] or n == frames[-1] or n % 45 == 0: seq.append((n, red(buf)))
    first, last = seq[0][1], seq[-1][1]
    if nm == 'main':
        check('NF main box: PLAIN edge on the first frame (no red pixel), light track all round', first == 0, str(seq[:3]))
        tr = L.buf  # a pixel far ahead of the front on the last main frame is the plain light track, not red
    check('NF %s box: red only grows (never resets / goes back)' % nm, all(b[1] >= a[1] for a, b in zip(seq, seq[1:])), str(seq))
    if nm == 'end':
        check('NF end box: starts where the main box stopped (about 90%, not 0 and not full)', 0.8 * stroke(L) < first < 0.97 * stroke(L), '%d/%d' % (first, stroke(L)))
        check('NF end box: the WHOLE edge is red on the last frame', last >= 0.98 * stroke(L), '%d/%d' % (last, stroke(L)))
try:
    G.Layer(G.box(G.MAIN), G.MAIN, None).frame(0.5); L2 = G.Layer(G.box(G.MAIN), G.MAIN, None); L2.frame(0.5); L2.frame(0.4); back = False
except AssertionError: back = True
check('NF generator refuses a frame whose line would go back', back)

src = open(TPL + '/nf_reel/build.py', encoding='utf-8').read()
check('NF build: end-card layer is the continuing ring_end.mkv shifted to frame 810 (no static full ring, no loop)',
      'ring_end.mkv' in src and 'ring_end.png' not in src and 'setpts=PTS-STARTPTS+{SPLIT}/(30*TB)' in src and "'-loop', '1', '-i', A + '/ring" not in src and 'stream_loop' not in src)
check('NF assets: ring_main.mkv + ring_end.mkv present, old static ring_end.png gone',
      os.path.exists(TPL + '/nf_reel/assets/ring_main.mkv') and os.path.exists(TPL + '/nf_reel/assets/ring_end.mkv') and not os.path.exists(TPL + '/nf_reel/assets/ring_end.png'))
if shutil.which('ffprobe'):
    def nfr(f): return int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_entries', 'stream=nb_read_frames,width,height', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip().split(',')[-1])
    check('NF assets: 810 main frames + 90 end frames = the whole 900-frame reel', nfr(TPL + '/nf_reel/assets/ring_main.mkv') == 810 and nfr(TPL + '/nf_reel/assets/ring_end.mkv') == 90)

# ---------------------------------------------------------------- NF reel cards: 2 lines, black text on yellow strips
check('NF cards: 2 lines per card, black text (&H00000000&) on yellow strips (design gold), one strip per line',
      "YL = GD; BK = '&H00000000&'" in src and 'S1_BOTTOM = 1211; S2_TOP = 1238' in src and 'rr(540 - w / 2 - PADX, tops[li], w + 2 * PADX, sh, 10)' in src
      and "cfg.get('cardBreaks')" in src and "E.append(shp(1, t0, t1, RD, rr(540 - tot / 2 - 24, 1094" not in src)
check('NF cards: 1 Jan text size - bold Nastaliq fs 150-182 at 105-113%, never shrunk below fs 150 (2 Jan owner: text too small)',
      'CARD_FS_MAX, CARD_FS_MIN, CARD_SC_MAX, CARD_SC_MIN, CARD_SC_FLOOR = 182, 150, 113, 105, 92' in src and "fad + '\\\\b1'" in src and 'cfs -= 4' not in src)
ns = {}
m = re.search(r"NOSTART = .*?\ndef card_words.*?\ndef card_split\(.*?\n    return \[words\[:k\], words\[k:\]\]\n", src, re.S)
exec('import re\nBIDI = re.compile("[\\u200e\\u200f\\u202a-\\u202e\\u2066-\\u2069]")\n' + m.group(0), ns)
w = 'پاک آئی ڈی پلیٹ فارم پر ملک بھر کے شہری اور بیرون ملک پاکستانی درخواست دے سکیں گے'.split()
a, b = ns['card_split'](w, 10)
check('NF cards: the worker break is used as given (owner example line)', ' '.join(a) == 'پاک آئی ڈی پلیٹ فارم پر ملک بھر کے شہری' and ' '.join(b) == 'اور بیرون ملک پاکستانی درخواست دے سکیں گے')
a, b = ns['card_split'](w)
check('NF cards: no break given -> balanced split, line 2 never opens with کے / اور / میں ...', a and b and b[0] not in ns['NOSTART'] and abs(len(a) - len(b)) <= 3, ' | '.join([' '.join(a), ' '.join(b)]))

# ---------------------------------------------------------------- MF review panel line
tmp = tempfile.mkdtemp()
json.dump({'phone': 'Xiaomi Poco M8 5G', 'short': 'Poco M8 5G', 'slides': [{'title': 'Xiaomi Poco M8 5G', 'lines': [[['Price In Pakistan:', False], ['Rs 99,999', True]]], 'dur': 6.5, 'img': 'both'},
           {'title': 'Display', 'lines': [[['6.67 Inch AMOLED', True]]], 'dur': 5, 'img': 'front'}, {'title': 'Battery', 'lines': [[['5500 mAh', True]]], 'dur': 5, 'img': 'back'}]}, open(tmp + '/mf.json', 'w'))
r = subprocess.run(['python3', TPL + '/mf_review/assets/gen.py'], cwd=tmp, env=dict(os.environ, MF_JOB=tmp + '/mf.json', MF_FONTS=TPL + '/fonts'), capture_output=True, text=True)
check('MF review gen runs', r.returncode == 0, r.stderr[-300:])
def tsec(t): h, m_, s = t.split(':'); return int(h) * 3600 + int(m_) * 60 + float(s)
def plen(path):
    pts = [tuple(map(float, p)) for p in re.findall(r'(-?\d+) (-?\d+)', path)]; half = pts[:len(pts) // 2]; tot = 0.0
    for p, q in zip(half, half[1:]): tot += ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** .5
    return tot
evs = sorted((tsec(l.split(',')[1]), tsec(l.split(',')[2]), plen(l.split('\\p1}')[1].split('{')[0])) for l in open(tmp + '/main.ass') if l.startswith('Dialogue: 7,'))
end = json.load(open(tmp + '/timing.json'))['end']
check('MF review: one band per frame from the first frame to the end, no gaps (continuous, not per-slide jumps)',
      evs[0][0] < 0.05 and abs(evs[-1][1] - end) < 0.04 and all(abs(b[0] - a[1]) < 1e-6 for a, b in zip(evs, evs[1:])) and len(evs) >= int(end * 30) - 2, '%d events' % len(evs))
check('MF review: the line only grows (never resets / goes back)', all(b[2] >= a[2] - 2 for a, b in zip(evs, evs[1:])))
full = plen(open(tmp + '/main.ass').read().split('Dialogue: 7,')[-1].split('\\p1}')[1].split('{')[0])
check('MF review: the whole panel border is red on the last frame, and far from full at the start', evs[-1][2] > 3200 and evs[0][2] < 0.02 * evs[-1][2], str((evs[0][2], evs[-1][2])))
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- MF compare frame line
cs = open(TPL + '/mf_compare/assets/gen.py', encoding='utf-8').read()
check('MF compare: red frame = one clock k/(n-1): 0 at the first frame, full exactly on the last frame (was full 0.3 s early)',
      'Ls=PER*min(1.0,k/float(max(1,n-1)))' in cs and '(END-0.3)' not in cs)

# ---------------------------------------------------------------- custom design progress bar
C = load(TPL + '/custom/build.py', 'custom_build')
scenes = [{'dur': 5.0, 'transition': 'fade', 'elements': [{'type': 'progress'}]}, {'dur': 4.0, 'transition': 'none', 'elements': [{'type': 'progress'}]}, {'dur': 6.0, 'transition': 'fade', 'elements': [{'type': 'progress'}]}]
tds, gst, TT = C.timeline(scenes); rngs = []
for i, sc in enumerate(scenes):
    E = C.Ev(); C.scene_events(E, sc, 0.0, 1080, 1920, {}, prog=(gst[i], TT))
    l = [x for x in E.lines if '\\fscx' in x][0]; v = [float(x) for x in re.findall(r'\\fscx([\d.]+)', l)]; rngs.append(v)
check('custom progress bar: ONE bar over the whole video - scene 2 starts where the global clock is, never back at 0; full at the very end',
      rngs[0][0] == 0.0 and rngs[1][0] > 30 and rngs[2][0] > rngs[1][0] and abs(rngs[-1][1] - 100.0) < 1e-6 and all(r[1] > r[0] for r in rngs), str(rngs))
print('\n%d passed, 0 failed' % ok)
