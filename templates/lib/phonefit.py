#!/usr/bin/env python3
# 28 Dec 2026 mfzoom (owner: "the phone leaves too much empty space above and below in the white box").
# A phone photo usually comes with its own white/transparent margin, and the old code fitted the WHOLE picture into
# the slot, so the phone itself ended up ~60% of the box height. Now: white background keyed out (as before), the
# picture trimmed to the phone's own outline (alpha bounding box), then scaled (lanczos, from the full-resolution
# source) to fill the box height with a small even margin, never cropped, never stretched.
import os, subprocess

FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')


def _ff(*a):
    subprocess.run([FF, '-v', 'error', '-y', *a], check=True)


def _dims(f):
    out = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip()
    w, h = out.split(',')[:2]
    return int(w), int(h)


def has_alpha(src):
    p = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=pix_fmt', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout
    return any(x in p for x in ('rgba', 'ya', 'bgra', 'argb', 'pal8'))


def keyed(src, dst):
    """src -> RGBA png at its own size, white background keyed out unless the file already has alpha"""
    key = '' if has_alpha(src) else 'colorkey=0xFFFFFF:0.07:0.05,'
    _ff('-i', src, '-vf', f'format=rgba,{key}format=rgba', '-frames:v', '1', dst)
    return dst


def bbox(png, thr=40):
    """bounding box of the opaque pixels (alpha > thr, a row/column needs at least 3 of them: no stray specks)"""
    w, h = _dims(png)
    raw = subprocess.run([FF, '-v', 'error', '-i', png, '-vf', 'alphaextract,format=gray', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, check=True).stdout
    if len(raw) < w * h:
        return 0, 0, w, h
    tb = bytes(255 if i > thr else 0 for i in range(256))
    m = raw[:w * h].translate(tb)
    rows = [y for y in range(h) if m.count(255, y * w, (y + 1) * w) >= 3]
    if not rows:
        return 0, 0, w, h
    y0, y1 = rows[0], rows[-1] + 1
    cols = [0] * w
    for y in range(y0, y1):
        r = m[y * w:(y + 1) * w]
        if 255 in r:
            i = r.find(255)
            while i != -1:
                cols[i] += 1
                i = r.find(255, i + 1)
    xs = [x for x in range(w) if cols[x] >= 3]
    if not xs:
        return 0, y0, w, y1
    return xs[0], y0, xs[-1] + 1, y1


def fit(src, box_w, box_h, dst, work, pad=0, tag='p'):
    """phone photo -> transparent png of the phone only, as large as fits in (box_w-2pad) x (box_h-2pad).
    Returns (dst, w, h, scale). dst is NOT padded to the box (callers place it)."""
    k = keyed(src, os.path.join(work, tag + '_key.png'))
    x0, y0, x1, y1 = bbox(k)
    m = 2   # keep 2 px of the phone's own edge
    W, H = _dims(k)
    x0, y0, x1, y1 = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m)
    cw, ch = x1 - x0, y1 - y0
    aw, ah = box_w - 2 * pad, box_h - 2 * pad
    s = min(aw / cw, ah / ch)
    tw, th = max(2, int(round(cw * s))), max(2, int(round(ch * s)))
    sharp = ',unsharp=5:5:0.5:5:5:0' if s > 1.35 else ''   # only when a small source is enlarged a lot
    _ff('-i', k, '-vf', f'crop={cw}:{ch}:{x0}:{y0},scale={tw}:{th}:flags=lanczos{sharp},format=rgba', '-frames:v', '1', dst)
    print(f'PHONEFIT {os.path.basename(src)} src {W}x{H} phone {cw}x{ch} -> {tw}x{th} (x{s:.2f}) in {box_w}x{box_h} pad {pad}', flush=True)
    return dst, tw, th, s


def canvas(parts, box_w, box_h, dst, gap=16):
    """parts = [(png, w, h), ...] placed side by side, centred in a transparent box_w x box_h canvas"""
    tot = sum(p[1] for p in parts) + gap * (len(parts) - 1)
    x = (box_w - tot) // 2
    args = ['-f', 'lavfi', '-i', f'color=c=0x00000000:s={box_w}x{box_h},format=rgba']
    for p in parts:
        args += ['-i', p[0]]
    fc = []; last = '0'
    for i, p in enumerate(parts):
        y = (box_h - p[2]) // 2
        fc.append(f'[{last}][{i + 1}]overlay={x}:{y}[c{i}]'); last = f'c{i}'; x += p[1] + gap
    fc[-1] = fc[-1].rsplit('[', 1)[0] + ',format=rgba'
    _ff(*args, '-filter_complex', ';'.join(fc), '-frames:v', '1', dst)
    return dst


def thumb(src, n=32):
    """28 Dec mfzoom2: tiny grey thumbnail (n x n raw bytes) for a 'same picture?' check."""
    try:
        r = subprocess.run([FF, '-v', 'error', '-i', src, '-vf', 'scale=%d:%d,format=gray' % (n, n), '-frames:v', '1', '-f', 'rawvideo', '-'], capture_output=True, timeout=30)
        return r.stdout if len(r.stdout) == n * n else b''
    except Exception:
        return b''


def same_picture(a, b, thr=14.0):
    """True when two files show the same picture (other size / link / compression). Mean grey difference of 32x32 thumbs."""
    ta, tb = thumb(a), thumb(b)
    if not ta or not tb: return False
    d = sum(abs(x - y) for x, y in zip(ta, tb)) / len(ta)
    print('PHONEFIT same-check diff %.1f (thr %.0f)' % (d, thr), flush=True)
    return d < thr
