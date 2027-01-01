import math, sys, json
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
J = json.load(open(os.environ['MF_JOB'], encoding='utf-8'))
from ttf import Font
FB = Font(os.environ['MF_FONTS'] + '/DMSans-Bold.ttf')

PHONE_FULL = J['phone']
PHONE_SHORT = J['short']

def tc(s):
    s = max(0, s); cs = int(round(s * 100)); h = cs // 360000; cs %= 360000; m = cs // 6000; cs %= 6000
    return '%d:%02d:%02d.%02d' % (h, m, cs // 100, cs % 100)
def f(v): return '%d' % round(v)
def rr(x, y, w, h, r):
    k = 0.5523 * r; X = x + w; Y = y + h
    return ' '.join(['m', f(x + r), f(y), 'l', f(X - r), f(y), 'b', f(X - r + k), f(y), f(X), f(y + r - k), f(X), f(y + r),
                     'l', f(X), f(Y - r), 'b', f(X), f(Y - r + k), f(X - r + k), f(Y), f(X - r), f(Y),
                     'l', f(x + r), f(Y), 'b', f(x + r - k), f(Y), f(x), f(Y - r + k), f(x), f(Y - r),
                     'l', f(x), f(y + r), 'b', f(x), f(y + r - k), f(x + r - k), f(y), f(x + r), f(y)])
def col(r, g, b): return '&H%02X%02X%02X&' % (b, g, r)
RED = col(226, 28, 46); YEL = col(253, 209, 63); DARK = col(21, 16, 41); WHT = col(255, 255, 255)
DOTG = col(95, 105, 140); DOTY = col(251, 207, 59); PROG = col(228, 31, 56); DIVT = col(245, 247, 252)

ev = []
def shape(a, b, c, path, layer=2, extra=''):
    ev.append('Dialogue: %d,%s,%s,B,,0,0,0,,{\\an7\\pos(0,0)\\bord0\\shad0\\1c%s%s\\p1}%s{\\p0}' % (layer, tc(a), tc(b), c, extra, path))
def text(a, b, x, y, t, fs, c, an=5, layer=5, extra=''):
    ev.append('Dialogue: %d,%s,%s,B,,0,0,0,,{\\an%d\\pos(%.1f,%.1f)\\fs%.1f\\bord0\\shad0\\1c%s%s}%s' % (layer, tc(a), tc(b), an, x, y, fs * 1.302, c, extra, t))

# ---------------- slides ----------------
# each line: list of (text, highlighted)
H = lambda t: (t, True)
P = lambda t: (t, False)
SL = [(x['title'], [[(t, bool(h)) for t, h in ln] for ln in x['lines']], float(x['dur']), x.get('img', 'both'), 0.0 if i == 0 else 0.9) for i, x in enumerate(J['slides'])]
NS = len(SL)
starts = []; t = 0
for s in SL: starts.append(t); t += s[2]
END = t
OUTRO = 6.0
TOTAL = END + OUTRO

TFS = 62; LFS = 46
def title(a, b, t):
    w = FB.width(t, TFS); W = w + 2 * 28 + 28; x = 540 - W / 2
    assert W < 1000, (t, W)
    F = '\\fad(150,0)'
    shape(a, b, RED, rr(x, 972, W, 102, 12), layer=3, extra=F)
    shape(a, b, YEL, rr(x + 14, 984, W - 28, 78, 8), layer=4, extra=F)
    text(a, b, 540, 1023, t, TFS, DARK, layer=5, extra=F)

GAP = 15; PAD = 12
def line(a, b, y, segs):
    ws = [FB.width(t, LFS) + (2 * PAD if hl else 0) for t, hl in segs]
    tot = sum(ws) + GAP * (len(segs) - 1)
    assert tot < 960, (segs, tot)
    x = 540 - tot / 2
    F = '\\fad(200,0)'
    for (t, hl), w in zip(segs, ws):
        if hl:
            shape(a, b, YEL, rr(x, y, w, 64, 8), layer=3, extra=F)
            text(a, b, x + w / 2, y + 33, t, LFS, DARK, layer=5, extra=F)
        else:
            text(a, b, x + w / 2, y + 33, t, LFS, WHT, layer=5, extra=F)
        x += w + GAP
    return tot

def dots(a, b, act):
    xs = []; x = 0
    for i in range(NS):
        w = 47 if i == act else 13; xs.append((x, w)); x += w + 16
    tot = x - 16; ox = 540 - tot / 2
    for i, (x, w) in enumerate(xs):
        shape(a, b, DOTY if i == act else DOTG, rr(ox + x, 1350, w, 13, 6.5), layer=3)

maxw = 0
for i, (ttl, lines, dur, img, dl) in enumerate(SL):
    a = starts[i]; b = a + dur
    title(a, b, ttl); dots(a, b, i)
    y = 1090
    for ln in lines:
        maxw = max(maxw, line(a + dl, b, y, ln)); y += 76

# ---------------- progress border around the image panel ----------------
PX, PY, PW, PH, PR = 60, 216, 960, 730, 24
def path_pts(off, step=3.0):
    # clockwise from top-left (after corner), offset 'off' inward
    x0, y0, x1, y1 = PX + off, PY + off, PX + PW - off, PY + PH - off
    r = max(1, PR - off)
    pts = []
    def lineseg(ax, ay, bx, by):
        L = math.hypot(bx - ax, by - ay); n = max(1, int(L / step))
        for k in range(n): pts.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
    def arc(cx, cy, a0, a1):
        L = abs(a1 - a0) * r; n = max(2, int(L / step))
        for k in range(n):
            an = a0 + (a1 - a0) * k / n; pts.append((cx + r * math.cos(an), cy + r * math.sin(an)))
    lineseg(x0 + r, y0, x1 - r, y0); arc(x1 - r, y0 + r, -math.pi / 2, 0)
    lineseg(x1, y0 + r, x1, y1 - r); arc(x1 - r, y1 - r, 0, math.pi / 2)
    lineseg(x1 - r, y1, x0 + r, y1); arc(x0 + r, y1 - r, math.pi / 2, math.pi)
    lineseg(x0, y1 - r, x0, y0 + r); arc(x0 + r, y0 + r, math.pi, 1.5 * math.pi)
    pts.append(pts[0])
    return pts
# 1 Jan 2027 (owner): the red line is ONE continuous progress over the whole review - it starts at 0 on the first frame,
# grows a little every frame in one direction only (never resets, never restarts, never goes back) and closes the whole
# border exactly on the last frame of the review (END). Before it jumped 1/NS at each slide change and then stood still.
# The border path is kept as corner vertices (straight edges = 2 points) so one frame's band stays small.
def verts(off):
    x0, y0, x1, y1 = PX + off, PY + off, PX + PW - off, PY + PH - off; r = max(1, PR - off); out = []
    def arc(cx, cy, a0, a1, n=8):
        for k in range(n + 1): an = a0 + (a1 - a0) * k / n; out.append((cx + r * math.cos(an), cy + r * math.sin(an)))
    out.append((x0 + r, y0)); out.append((x1 - r, y0)); arc(x1 - r, y0 + r, -math.pi / 2, 0)
    out.append((x1, y1 - r)); arc(x1 - r, y1 - r, 0, math.pi / 2)
    out.append((x0 + r, y1)); arc(x0 + r, y1 - r, math.pi / 2, math.pi)
    out.append((x0, y0 + r)); arc(x0 + r, y0 + r, math.pi, 1.5 * math.pi)
    d = [0.0]
    for i in range(1, len(out)): d.append(d[-1] + math.hypot(out[i][0] - out[i - 1][0], out[i][1] - out[i - 1][1]))
    return out, d
def cut(V, frac):
    pts, d = V; s = d[-1] * max(0.0, min(1.0, frac)); res = [pts[0]]
    for i in range(1, len(pts)):
        if d[i] <= s: res.append(pts[i]); continue
        u = (s - d[i - 1]) / ((d[i] - d[i - 1]) or 1); res.append((pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u)); break
    return res
OUT_V = verts(0); IN_V = verts(7); GO_V = verts(-5); GI_V = verts(16)
def band(frac, A, Bn):
    pts = cut(A, frac) + cut(Bn, frac)[::-1]
    return 'm %s %s l ' % (f(pts[0][0]), f(pts[0][1])) + ' '.join('%s %s' % (f(x), f(y)) for x, y in pts[1:])
def prog(a, b, frac):
    if frac <= 0: return
    shape(a, b, PROG, band(frac, GO_V, GI_V), layer=6, extra='\\1a&H90&\\blur7')
    shape(a, b, PROG, band(frac, OUT_V, IN_V), layer=7)
FPS = 30
def progress(k, nfr): return min(1.0, k / float(max(1, nfr - 1)))   # frame k of nfr: 0 at the first, 1.0 at the last
NFR = int(round(END * FPS))
for k in range(NFR):
    prog(k / FPS, (k + 1) / FPS, progress(k, NFR))

# ---------------- header pill + divider (whole video incl. outro) ----------------
pw = FB.width(PHONE_SHORT, 31); PWD = pw + 56; px = 1019 - PWD
shape(0, TOTAL, RED, rr(px, 84, PWD, 64, 12), layer=3)
text(0, TOTAL, px + PWD / 2, 117, PHONE_SHORT, 31, WHT)
text(0, TOTAL, 60, 1478, PHONE_SHORT + ' \u00b7 Price & Specs', 37, DIVT, an=4)

hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: B,DM Sans,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
open('main.ass', 'w').write(hdr + '\n'.join(ev) + '\n')
json.dump({'starts': starts, 'end': END, 'total': TOTAL, 'imgs': [s[3] for s in SL], 'durs': [s[2] for s in SL]}, open('timing.json', 'w'))
print('END', END, 'TOTAL', TOTAL, 'events', len(ev), 'maxline', round(maxw))
