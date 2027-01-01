#!/usr/bin/env python3
"""NF Reel FINAL red progress border: overlay-layer generator (stdlib only).

1 Jan 2027 (owner): the box edge starts PLAIN (light, not red). The red line grows along the border in ONE direction
only, continuously, over the WHOLE reel: it never resets, never restarts and never goes back. It carries on from the
main photo box onto the end-card box at the same point, and the whole edge is red exactly on the LAST frame.
(Before: the whole edge was already faint red from frame 0, so the moving line hardly showed, it was full at 27 s and
the end card then jumped to a separate, already-full ring.)

Writes raw RGBA frame streams (one file per layer) into $OUTD:
  ring_main.rgba   frames 0 .. SPLIT-1   (box around the main news clip)
  ring_end.rgba    frames SPLIT .. TOTAL-1 (box on the end card; continues the same progress)
progress(n) = n / (TOTAL - 1): 0 on the first frame, exactly 1 on the last frame, strictly increasing.
All settings via env.  Encode with:  ffmpeg -f rawvideo -pix_fmt rgba -s WxH -r 30 -i ring_main.rgba -c:v ffv1 ring_main.mkv
"""
import bisect, math, os
E = os.environ.get
def hx(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def rect(s): return tuple(float(v) for v in s.split(','))
BASE = hx(E('RING', '#d32f2f')); HI = hx(E('HILITE', '#ef6b6b')); TRACK = hx(E('TRACK', '#eef1f6'))
TRACK_A = float(E('TRACK_A', '0.92'))
T = float(E('THICK', '6')); TIP = float(E('TIP', '140'))
TOTAL = int(E('TOTAL', '900')); SPLIT = int(E('SPLIT', '810'))
MAIN = rect(E('MAIN', '540,526,450,374,18')); END = rect(E('END', '540,570,320,280,18'))
PILL = None if E('PILL', '540,836,88.5,36.5,8').lower() == 'none' else rect(E('PILL', '540,836,88.5,36.5,8'))
OUTD = E('OUTD', 'build'); M = 14


def progress(n):   # the ONLY clock of the line: monotonic, 0 at frame 0, 1.0 at the last frame
    return min(1.0, max(0.0, n / float(TOTAL - 1)))


def box(r): cx, cy, a, b, _ = r; return (int(cx - a - M), int(cy - b - M), int(2 * a + 2 * M), int(2 * b + 2 * M))
def sdf(px, py, cx, cy, a, b, r):
    qx = abs(px - cx) - (a - r); qy = abs(py - cy) - (b - r)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0.0) - r
def arcpos(px, py, cx, cy, hx_, hy, r):
    # distance along border, clockwise, starting at TOP-LEFT end of the top edge
    a = hx_ - r; b = hy - r; rr = r - T / 2; C = math.pi * rr / 2; dx = px - cx; dy = py - cy; qx = abs(dx) - a; qy = abs(dy) - b
    if qx > 0 and qy > 0:
        if dx > 0 and dy < 0: return 2 * a + rr * (math.atan2(dy + b, dx - a) + math.pi / 2)
        if dx > 0 and dy > 0: return 2 * a + C + 2 * b + rr * math.atan2(dy - b, dx - a)
        if dx < 0 and dy > 0: return 4 * a + 2 * C + 2 * b + rr * (math.atan2(dy - b, dx + a) - math.pi / 2)
        th = math.atan2(dy + b, dx + a); th = th - 2 * math.pi if th > 0 else th
        return 4 * a + 3 * C + 4 * b + rr * (th + math.pi)
    if qx > qy: return 2 * a + C + (dy + b) if dx > 0 else 4 * a + 3 * C + 2 * b + (b - dy)
    return dx + a if dy < 0 else 2 * a + 2 * C + 2 * b + (a - dx)
def total(a, b, r): return 4 * (a - r) + 4 * (b - r) + 2 * math.pi * (r - T / 2)
def cl(v): return 0.0 if v < 0 else (1.0 if v > 1 else v)


def points(bx, rc, pill):
    bx0, by0, bw, bh = bx; pts = []
    for y in range(bh):
        for x in range(bw):
            X = bx0 + x + .5; Y = by0 + y + .5; d = sdf(X, Y, *rc)
            if d > 12 or d < -T - 6: continue
            pm = 1.0
            if pill:
                pm = cl(sdf(X, Y, *pill) + .5)
                if pm <= 0: continue
            pts.append((arcpos(X, Y, *rc), (y * bw + x) * 4, d, cl(.5 - d) * cl(d + T + .5), pm))
    pts.sort(key=lambda p: p[0])
    return pts


def pixel(head, s, d, rc, pm):
    """RGBA of one border pixel for a line whose front is at `head` (px along the border)."""
    fill = cl(head - s + .5); ds = head - s
    I = (1 - ds / TIP) ** 2 if 0 <= ds < TIP else 0.0
    red = [BASE[c] + (HI[c] - BASE[c]) * I for c in range(3)]
    col = [TRACK[c] + (red[c] - TRACK[c]) * fill for c in range(3)]
    ar = rc * (TRACK_A + (1 - TRACK_A) * fill)          # plain light track where the line has not reached yet
    if d > 0: g = min(1.0, fill * .30 * math.exp(-d / 3) + I * math.exp(-d / 6))   # red glow only where it IS red
    elif d < -T: g = (.15 * fill + .75 * I) * math.exp(-(-T - d) / 2.5)
    else: g = 0.0
    gc = [min(255, c + (h - c) * I) for c, h in zip((min(255, BASE[0] + 12), min(255, BASE[1] + 20), BASE[2]), HI)]
    ga = g * (1 - ar); A = ar + ga
    if A <= .002: return (0, 0, 0, 0)
    return (int((col[0] * ar + gc[0] * ga) / A + .5), int((col[1] * ar + gc[1] * ga) / A + .5), int((col[2] * ar + gc[2] * ga) / A + .5), int(min(1, A * pm) * 255 + .5))


class Layer:
    """Keeps one frame buffer and repaints only the pixels whose state changed (the red front moves forward only)."""
    def __init__(self, bx, rc, pill):
        self.bw, self.bh = bx[2], bx[3]; self.pts = points(bx, rc, pill); self.keys = [p[0] for p in self.pts]
        self.L = total(*rc[2:]); self.buf = bytearray(self.bw * self.bh * 4); self.head = None
    def paint(self, lo, hi, head):
        i0 = bisect.bisect_left(self.keys, lo); i1 = bisect.bisect_right(self.keys, hi)
        b = self.buf
        for (s, i, d, rc, pm) in self.pts[i0:i1]: b[i:i + 4] = bytes(pixel(head, s, d, rc, pm))
    def frame(self, p):
        head = self.L * p if p < 1 else self.L + TIP + 2   # last frame: the whole edge red, highlight gone
        if self.head is None: self.paint(-1e9, 1e9, head)
        else:
            assert head >= self.head, 'the red line must never go back'
            self.paint(self.head - TIP - 2, head + 2, head)
        self.head = head; return self.buf


def main():
    os.makedirs(OUTD, exist_ok=True)
    MB = box(MAIN); EB = box(END)
    lm = Layer(MB, MAIN, None); le = Layer(EB, END, PILL)
    with open(OUTD + '/ring_main.rgba', 'wb') as f:
        for n in range(SPLIT): f.write(lm.frame(progress(n)))
    with open(OUTD + '/ring_end.rgba', 'wb') as f:
        for n in range(SPLIT, TOTAL): f.write(le.frame(progress(n)))
    open(OUTD + '/geometry.env', 'w').write(f"MB={MB[0]} {MB[1]} {MB[2]} {MB[3]}\nEB={EB[0]} {EB[1]} {EB[2]} {EB[3]}\n")
    print('GEN_OK', MB, EB, round(lm.L), round(le.L), 'frames', SPLIT, TOTAL - SPLIT)


if __name__ == '__main__':
    main()
