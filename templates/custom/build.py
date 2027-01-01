#!/usr/bin/env python3
# Framo custom design engine (27 Dec 2026, owner: "Usy jo b design ka kahy wo bana saky", for every Framo user).
# A design described in chat (or read from a reference picture) arrives as a structured spec; this builder draws it:
#   background per scene (colour / gradient / picture with slow motion / moving video), pictures and logos (ffmpeg
#   overlays with fade / slide), and every text, box, card, shape, icon and progress bar as libass vector drawing with
#   real font measuring (word wrap, auto-fit, gold highlight boxes, RTL Urdu in Noto Nastaliq), animations
#   (fade / slide / pop / typewriter), scene transitions (xfade) and the existing Framo sounds.
# The brand templates (nf_reel, mf_review, mf_compare, brand_image) are separate and untouched.
#
# usage: python3 build.py job.json out.mp4     (out.png too when job.previewOnly: one still of scene 1, no video)
# job.json = { "custom": <spec>, "files": { "<url or key>": "/abs/downloaded/file", ... }, "previewOnly": bool }
# spec = { "size": "1080x1920", "music": "news|tech|calm|none", "sfx": true,
#   "scenes": [ { "dur": 5, "transition": "fade|slide|wipe|zoom|none",
#       "bg": {"type": "color", "color": "#0b0b0b"} | {"type": "gradient", "colors": ["#111", "#333"], "angle": 90}
#             | {"type": "image"|"video", "src": "<url>", "dim": 0.35, "motion": "zoom-in|zoom-out|pan-left|pan-right"},
#       "elements": [ {"type": "text", "text": "...", "font": "Poppins", "size": 90, "color": "#fff", "x": .08, "y": .1, "w": .84, "h": .2,
#                      "align": "center", "bold": true, "box": {"color": "#000", "opacity": .6, "pad": 24, "radius": 18},
#                      "outline": {"color": "#000", "width": 3}, "shadow": true, "highlight": {"words": ["..."], "color": "#f5c542", "textColor": "#111"},
#                      "anim": {"in": "fade|slide-up|slide-down|slide-left|slide-right|pop|typewriter|none", "at": 0.3, "dur": 0.5, "out": "fade|none"}},
#                     {"type": "shape", "shape": "rect|circle|line", "x","y","w","h", "color", "opacity", "radius", "border": {"color","width"}, "anim"},
#                     {"type": "icon", "name": "star", "x","y","size", "color", "bg": {"color", "shape": "circle|rounded"}, "anim"},
#                     {"type": "image", "src": "<url>", "x","y","w","h", "radius", "border": {"color","width"}, "anim"},
#                     {"type": "card", "x","y","w","h", "color", "radius", "icon", "iconColor", "title", "text", "titleColor", "textColor", "font", "anim"},
#                     {"type": "progress", "color", "y", "h"} ] } ] }
# Positions are fractions of the frame (x, y = top-left corner). Sizes in px of the output frame.
import json, os, re, subprocess, sys, tempfile, shutil, math

HERE = os.path.dirname(os.path.abspath(__file__)); TPL = os.path.dirname(HERE)
FONTS = os.path.abspath(TPL + '/fonts'); FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
SOUNDS = {'news': TPL + '/nf_reel/assets/NF_news_bed.wav', 'tech': TPL + '/mf_review/assets/music.m4a',
          'calm': TPL + '/brand_image/kit/media/mus27.wav', 'sfx': TPL + '/nf_reel/assets/NF_sfx_card.wav'}
FPS = 30

# ---------------------------------------------------------------- spec checks (same rules as the worker's customSpecFix)
FONT_MAP = {   # spec font -> (libass family regular, family bold)
    'poppins': ('Poppins', 'Poppins SemiBold'), 'montserrat': ('Montserrat Black', 'Montserrat Black'), 'anton': ('Anton', 'Anton'),
    'merriweather': ('Merriweather Black', 'Merriweather Black'), 'dm sans': ('DM Sans Medium', 'DM Sans'), 'dmsans': ('DM Sans Medium', 'DM Sans'),
    'noto nastaliq urdu': ('Noto Nastaliq Urdu', 'Noto Nastaliq Urdu'), 'nastaliq': ('Noto Nastaliq Urdu', 'Noto Nastaliq Urdu'), 'urdu': ('Noto Nastaliq Urdu', 'Noto Nastaliq Urdu')}
ANIMS = {'fade', 'slide-up', 'slide-down', 'slide-left', 'slide-right', 'pop', 'typewriter', 'none'}
TRANS = {'fade': 'fade', 'slide': 'slideleft', 'wipe': 'wipeleft', 'zoom': 'zoomin', 'circle': 'circleopen', 'dissolve': 'dissolve', 'none': None}
UR = re.compile(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')
HEXC = re.compile(r'^#[0-9a-fA-F]{6}$')
NAMED = {'black': '#000000', 'white': '#ffffff', 'gold': '#f5c542', 'golden': '#f5c542', 'red': '#e53935', 'blue': '#1e63ff', 'neela': '#1e63ff', 'navy': '#0b1f4a',
         'green': '#22c55e', 'hara': '#22c55e', 'yellow': '#ffd400', 'peela': '#ffd400', 'orange': '#ff8a00', 'purple': '#7c3aed', 'pink': '#ec4899', 'grey': '#9ca3af',
         'gray': '#9ca3af', 'kala': '#000000', 'safaid': '#ffffff', 'safed': '#ffffff', 'laal': '#e53935', 'lal': '#e53935', 'silver': '#c0c0c0', 'teal': '#14b8a6', 'maroon': '#7f1d1d'}
def col(c, d):
    c = str(c or '').strip().lower()
    if HEXC.match(c): return c
    if re.match(r'^#[0-9a-f]{3}$', c): return '#' + ''.join(ch * 2 for ch in c[1:])
    return NAMED.get(c, d)
def num(v, d, lo, hi):
    try: v = float(v)
    except Exception: return d
    if math.isnan(v): return d
    return max(lo, min(hi, v))
def clean(s, n=400): return re.sub(r'[{}\\\r]', ' ', str(s or '')).replace('\n', ' ').strip()[:n]
def ass_c(hexc): h = col(hexc, '#ffffff')[1:]; return '&H00' + h[4:6] + h[2:4] + h[0:2] + '&'
def ass_a(opacity): return '&H%02X&' % int(round(255 * (1 - num(opacity, 1, 0, 1))))
def T_(s): s = max(0.0, s); return f"{int(s // 3600)}:{int(s // 60) % 60:02d}:{s % 60:05.2f}"

def fix_spec(sp):
    sp = dict(sp or {}); m = re.match(r'^(\d{3,4})x(\d{3,4})$', str(sp.get('size') or '1080x1920'))
    W, H = (int(m[1]), int(m[2])) if m else (1080, 1920)
    if (W, H) not in ((1080, 1920), (1080, 1080), (1920, 1080), (1080, 1350)): W, H = 1080, 1920
    sp['W'], sp['H'] = W, H
    sp['music'] = sp.get('music') if sp.get('music') in ('news', 'tech', 'calm', 'none') else 'calm'
    scenes = [s for s in (sp.get('scenes') or []) if isinstance(s, dict)][:12] or [{'elements': [{'type': 'text', 'text': 'Framo'}]}]
    tot = 0; out = []
    for s in scenes:
        s = dict(s); s['dur'] = num(s.get('dur'), 5, 1.5, 20)
        if tot + s['dur'] > 120: break
        tot += s['dur']; s['transition'] = s.get('transition') if s.get('transition') in TRANS else 'fade'
        bg = s.get('bg') if isinstance(s.get('bg'), dict) else {}
        t = bg.get('type') if bg.get('type') in ('color', 'gradient', 'image', 'video') else 'color'
        s['bg'] = {'type': t, 'color': col(bg.get('color'), '#0b0b0f'), 'colors': [col(c, '#111827') for c in (bg.get('colors') or ['#0b0b0f', '#1f2937'])][:2],
                   'angle': num(bg.get('angle'), 90, 0, 360), 'src': str(bg.get('src') or bg.get('url') or ''), 'dim': num(bg.get('dim'), 0.35 if t in ('image', 'video') else 0, 0, 0.9),
                   'motion': bg.get('motion') if bg.get('motion') in ('zoom-in', 'zoom-out', 'pan-left', 'pan-right', 'none') else 'zoom-in'}
        if len(s['bg']['colors']) < 2: s['bg']['colors'].append('#1f2937')
        s['elements'] = [e for e in (s.get('elements') or []) if isinstance(e, dict) and e.get('type') in ('text', 'shape', 'icon', 'image', 'card', 'progress', 'logo')][:40]
        out.append(s)
    sp['scenes'] = out
    return sp

# ---------------------------------------------------------------- font measuring (libass, one batch per call)
_mc = {}
def fam(font, bold, text):
    if UR.search(text or ''): return 'Noto Nastaliq Urdu'
    f = FONT_MAP.get(str(font or 'poppins').strip().lower(), FONT_MAP['poppins'])
    return f[1] if bold else f[0]
def measure(words, family):
    """ink box of each word at font size 100: {word: (width, centerXoffset, top, bottom)} (relative to the \\an5 point)"""
    need = [w for w in dict.fromkeys(words) if (w, family) not in _mc]
    for k in range(0, len(need), 40):
        chunk = need[k:k + 40]; RW, RH = 4000, 260; Hh = RH * len(chunk)
        hdr = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {RW}\nPlayResY: {Hh}\nWrapStyle: 2\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
               f"Style: M,{family},100,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        ev = ''.join(f"Dialogue: 0,0:00:00.00,0:00:01.00,M,,0,0,0,,{{\\an5\\pos({RW // 2},{RH * i + RH // 2})}}{w}\n" for i, w in enumerate(chunk))
        f = WORK + '/meas.ass'; open(f, 'w', encoding='utf-8').write(hdr + ev)
        raw = subprocess.run([FF, '-v', 'error', '-f', 'lavfi', '-i', f'color=c=black:s={RW}x{Hh}:d=0.1', '-vf', f'ass={f}:fontsdir={FONTS},format=gray', '-frames:v', '1', '-f', 'rawvideo', '-'], capture_output=True).stdout
        tbl = bytes(1 if i > 60 else 0 for i in range(256))
        for i, w in enumerate(chunk):
            xs0, xs1, ys = RW, -1, []
            for y in range(RH * i, RH * (i + 1)):
                ln = raw[y * RW:(y + 1) * RW].translate(tbl)
                a = ln.find(b'\x01')
                if a >= 0: ys.append(y - RH * i); xs0 = min(xs0, a); xs1 = max(xs1, ln.rfind(b'\x01'))
            _mc[(w, family)] = (xs1 - xs0 + 1, (xs0 + xs1) / 2 - RW // 2, min(ys) - RH // 2, max(ys) - RH // 2) if ys else (len(w) * 50, 0, -35, 35)
    return {w: _mc[(w, family)] for w in words}

_fsc = {}
def fscale(family):
    """ASS font size per visual px: libass sizes by line height, so Nastaliq / Poppins / Anton look very different at one
    \\fs. Normalised so the ink height of a reference word = 0.85 x the spec size."""
    if family not in _fsc:
        ref = 'گلگت' if family == 'Noto Nastaliq Urdu' else 'Hg'
        m = measure([ref], family)[ref]; ih = max(10, m[3] - m[2])
        # Nastaliq: گ / ک are far taller than the body of the letters, so the same rule made Urdu look ~30% smaller than English
        _fsc[family] = max(0.6, min(4.5, (115.0 if family == 'Noto Nastaliq Urdu' else 85.0) / ih))
    return _fsc[family]
def layout_text(text, family, size, maxw, rtl, hl=()):
    """greedy wrap at visual `size`. -> lines [[(word, width, cxoff)]], line widths"""
    words = clean(text, 600).split(); m = measure(words, family) if words else {}
    k = size * fscale(family) / 100.0; gap = size * (0.30 if rtl else 0.26); lines = [[]]; widths = [0]
    for w in words:
        ww = m[w][0] * k + (size * 0.44 if w in hl else 0)   # a gold box needs room on both sides
        if lines[-1] and widths[-1] + gap + ww > maxw: lines.append([]); widths.append(0)
        widths[-1] += (gap if lines[-1] else 0) + ww; lines[-1].append((w, ww, m[w][1] * k))
    return lines, widths

# ---------------------------------------------------------------- vector shapes (ASS drawing, local coords from 0,0)
def rr(w, h, r):
    r = max(0, min(r, w / 2, h / 2)); k = 0.5523 * r
    if r <= 0: return f"m 0 0 l {w:.1f} 0 l {w:.1f} {h:.1f} l 0 {h:.1f}"
    return (f"m {r:.1f} 0 l {w - r:.1f} 0 b {w - r + k:.1f} 0 {w:.1f} {r - k:.1f} {w:.1f} {r:.1f} l {w:.1f} {h - r:.1f} b {w:.1f} {h - r + k:.1f} {w - r + k:.1f} {h:.1f} {w - r:.1f} {h:.1f} "
            f"l {r:.1f} {h:.1f} b {r - k:.1f} {h:.1f} 0 {h - r + k:.1f} 0 {h - r:.1f} l 0 {r:.1f} b 0 {r - k:.1f} {r - k:.1f} 0 {r:.1f} 0")
def ellipse(w, h): return rr(w, h, min(w, h) / 2) if abs(w - h) > 1 else rr(w, w, w / 2)
# icons drawn in a 100 x 100 box
ICONS = {
    'star': 'm 50 4 l 62 38 l 98 38 l 69 60 l 80 96 l 50 74 l 20 96 l 31 60 l 2 38 l 38 38',
    'check': 'm 8 52 l 22 38 l 40 56 l 78 16 l 92 30 l 40 84',
    'play': 'm 22 10 l 88 50 l 22 90',
    'heart': 'm 50 92 b 10 62 0 44 0 28 b 0 10 14 2 27 2 b 38 2 46 9 50 18 b 54 9 62 2 73 2 b 86 2 100 10 100 28 b 100 44 90 62 50 92',
    'bolt': 'm 58 2 l 14 58 l 46 58 l 38 98 l 86 38 l 54 38 l 66 2',
    'arrow': 'm 4 40 l 60 40 l 60 18 l 96 50 l 60 82 l 60 60 l 4 60',
    'arrow-right': 'm 4 40 l 60 40 l 60 18 l 96 50 l 60 82 l 60 60 l 4 60',
    'arrow-up': 'm 40 96 l 40 40 l 18 40 l 50 4 l 82 40 l 60 40 l 60 96',
    'arrow-down': 'm 40 4 l 40 60 l 18 60 l 50 96 l 82 60 l 60 60 l 60 4',
    'location': 'm 50 98 b 30 70 14 52 14 34 b 14 14 30 2 50 2 b 70 2 86 14 86 34 b 86 52 70 70 50 98 m 50 20 b 41 20 36 26 36 34 b 36 42 41 48 50 48 b 59 48 64 42 64 34 b 64 26 59 20 50 20',
    'phone': 'm 28 2 l 72 2 b 78 2 82 6 82 12 l 82 88 b 82 94 78 98 72 98 l 28 98 b 22 98 18 94 18 88 l 18 12 b 18 6 22 2 28 2 m 26 14 l 26 80 l 74 80 l 74 14 m 44 86 l 56 86 l 56 92 l 44 92',
    'mail': 'm 4 18 l 96 18 l 96 82 l 4 82 m 12 26 l 50 56 l 88 26 l 88 74 l 12 74',
    'clock': 'm 50 2 b 76 2 98 24 98 50 b 98 76 76 98 50 98 b 24 98 2 76 2 50 b 2 24 24 2 50 2 m 50 14 b 30 14 14 30 14 50 b 14 70 30 86 50 86 b 70 86 86 70 86 50 b 86 30 70 14 50 14 m 46 24 l 54 24 l 54 48 l 72 60 l 68 67 l 46 54',
    'chart': 'm 6 92 l 94 92 l 94 98 l 6 98 m 12 56 l 28 56 l 28 86 l 12 86 m 40 36 l 56 36 l 56 86 l 40 86 m 68 12 l 84 12 l 84 86 l 68 86',
    'fire': 'm 50 98 b 22 98 10 78 14 58 b 18 40 34 32 36 10 b 50 22 56 34 54 48 b 62 42 66 34 66 26 b 82 40 90 58 86 74 b 82 90 68 98 50 98',
    'info': 'm 50 2 b 76 2 98 24 98 50 b 98 76 76 98 50 98 b 24 98 2 76 2 50 b 2 24 24 2 50 2 m 44 40 l 56 40 l 56 80 l 44 80 m 44 18 l 56 18 l 56 30 l 44 30',
    'warning': 'm 50 4 l 98 94 l 2 94 m 45 34 l 55 34 l 54 66 l 46 66 m 45 74 l 55 74 l 55 84 l 45 84',
    'user': 'm 50 6 b 62 6 70 16 70 28 b 70 40 62 50 50 50 b 38 50 30 40 30 28 b 30 16 38 6 50 6 m 10 96 b 10 70 28 58 50 58 b 72 58 90 70 90 96',
    'camera': 'm 6 28 l 30 28 l 38 14 l 62 14 l 70 28 l 94 28 l 94 86 l 6 86 m 50 38 b 36 38 28 48 28 58 b 28 68 36 78 50 78 b 64 78 72 68 72 58 b 72 48 64 38 50 38',
    'quote': 'm 8 50 b 8 26 22 12 40 10 l 40 24 b 30 26 24 34 24 44 l 42 44 l 42 88 l 8 88 m 56 50 b 56 26 70 12 88 10 l 88 24 b 78 26 72 34 72 44 l 90 44 l 90 88 l 56 88',
    'trophy': 'm 26 6 l 74 6 l 74 16 l 96 16 b 96 36 86 46 70 48 b 66 58 60 62 56 64 l 56 78 l 70 78 l 70 92 l 30 92 l 30 78 l 44 78 l 44 64 b 40 62 34 58 30 48 b 14 46 4 36 4 16 l 26 16 m 26 26 l 14 26 b 16 34 20 38 27 40 m 74 26 l 73 40 b 80 38 84 34 86 26',
    'bell': 'm 50 4 b 56 4 58 8 58 12 b 72 16 80 30 80 46 l 80 66 l 92 80 l 8 80 l 20 66 l 20 46 b 20 30 28 16 42 12 b 42 8 44 4 50 4 m 38 86 l 62 86 b 62 94 56 98 50 98 b 44 98 38 94 38 86',
    'globe': 'm 50 2 b 76 2 98 24 98 50 b 98 76 76 98 50 98 b 24 98 2 76 2 50 b 2 24 24 2 50 2 m 46 12 b 36 24 32 36 31 46 l 46 46 m 54 12 l 54 46 l 69 46 b 68 36 64 24 54 12 m 13 46 l 23 46 b 24 34 28 22 34 14 b 22 20 15 32 13 46 m 66 14 b 72 22 76 34 77 46 l 87 46 b 85 32 78 20 66 14 m 13 54 b 15 68 22 80 34 86 b 28 78 24 66 23 54 m 31 54 b 32 64 36 76 46 88 l 46 54 m 54 54 l 54 88 b 64 76 68 64 69 54 m 77 54 b 76 66 72 78 66 86 b 78 80 85 68 87 54',
    'news': 'm 6 10 l 82 10 l 82 82 b 82 90 86 94 92 94 l 14 94 b 10 94 6 90 6 86 m 16 20 l 72 20 l 72 40 l 16 40 m 16 48 l 72 48 l 72 54 l 16 54 m 16 62 l 72 62 l 72 68 l 16 68 m 16 76 l 52 76 l 52 82 l 16 82 m 86 30 l 96 30 l 96 88 b 96 92 94 94 92 94 b 88 94 86 92 86 88',
    'shield': 'm 50 2 l 90 16 b 90 56 74 82 50 98 b 26 82 10 56 10 16',
    'dollar': 'm 44 2 l 56 2 l 56 12 b 70 14 80 22 82 34 l 68 36 b 66 28 60 24 50 24 b 40 24 34 28 34 34 b 34 42 42 44 54 46 b 72 50 84 56 84 70 b 84 82 72 90 56 92 l 56 98 l 44 98 l 44 92 b 28 90 18 80 16 68 l 30 66 b 32 74 40 78 50 78 b 60 78 68 74 68 68 b 68 60 60 58 48 56 b 30 52 18 48 18 34 b 18 22 28 14 44 12',
    'mic': 'm 50 2 b 60 2 66 10 66 20 l 66 48 b 66 58 60 66 50 66 b 40 66 34 58 34 48 l 34 20 b 34 10 40 2 50 2 m 20 44 l 28 44 b 28 60 38 72 50 72 b 62 72 72 60 72 44 l 80 44 b 80 62 68 78 54 80 l 54 92 l 68 92 l 68 98 l 32 98 l 32 92 l 46 92 l 46 80 b 32 78 20 62 20 44',
    'cart': 'm 2 8 l 18 8 l 30 62 l 84 62 l 94 22 l 26 22 l 24 14 l 2 14 m 36 72 b 42 72 46 76 46 82 b 46 88 42 92 36 92 b 30 92 26 88 26 82 b 26 76 30 72 36 72 m 76 72 b 82 72 86 76 86 82 b 86 88 82 92 76 92 b 70 92 66 88 66 82 b 66 76 70 72 76 72',
    'circle': 'm 50 2 b 76 2 98 24 98 50 b 98 76 76 98 50 98 b 24 98 2 76 2 50 b 2 24 24 2 50 2',
}
ICON_ALIAS = {'tick': 'check', 'video': 'play', 'love': 'heart', 'flash': 'bolt', 'map': 'location', 'pin': 'location', 'mobile': 'phone', 'email': 'mail', 'time': 'clock',
              'graph': 'chart', 'stats': 'chart', 'hot': 'fire', 'alert': 'warning', 'person': 'user', 'photo': 'camera', 'award': 'trophy', 'world': 'globe', 'money': 'dollar',
              'price': 'dollar', 'notification': 'bell', 'security': 'shield', 'newspaper': 'news', 'shop': 'cart'}
def icon_path(name, size):
    p = ICONS.get(str(name or '').lower()) or ICONS.get(ICON_ALIAS.get(str(name or '').lower(), ''), ICONS['star']); k = size / 100.0
    return re.sub(r'-?\d+(\.\d+)?', lambda m: f"{float(m.group(0)) * k:.1f}", p)

# ---------------------------------------------------------------- ASS events per element
class Ev:
    def __init__(s): s.lines = []
    def add(s, layer, t0, t1, tags, body, style='D'): s.lines.append(f"Dialogue: {layer},{T_(t0)},{T_(t1)},{style},,0,0,0,,{{{tags}}}{body}")

def anim_tags(a, cx, cy, W, H, t_in_ms, k=0):
    """tags for one piece placed at (cx, cy) with \\an5. k = index for typewriter/stagger."""
    kind = a['in']; d = int(a['dur'] * 1000); out = 250 if a['out'] == 'fade' else 0; delay = int(k * a.get('step', 0) * 1000)
    fad = f"\\fad({max(1, min(d, 600)) if kind != 'none' else 0},{out})"
    if kind in ('slide-up', 'slide-down', 'slide-left', 'slide-right'):
        dx, dy = {'slide-up': (0, H * 0.06), 'slide-down': (0, -H * 0.06), 'slide-left': (W * 0.12, 0), 'slide-right': (-W * 0.12, 0)}[kind]
        return f"\\an5\\move({cx + dx:.1f},{cy + dy:.1f},{cx:.1f},{cy:.1f},0,{d}){fad}"
    if kind == 'pop':
        return f"\\an5\\pos({cx:.1f},{cy:.1f})\\fscx20\\fscy20\\t(0,{int(d * 0.65)},\\fscx108\\fscy108)\\t({int(d * 0.65)},{d},\\fscx100\\fscy100){fad}"
    return f"\\an5\\pos({cx:.1f},{cy:.1f}){fad}"

def fix_anim(e, scene_dur):
    a = e.get('anim') if isinstance(e.get('anim'), dict) else {}
    kind = a.get('in') if a.get('in') in ANIMS else 'fade'
    return {'in': kind, 'at': num(a.get('at'), 0.2, 0, max(0, scene_dur - 0.6)), 'dur': num(a.get('dur'), 0.5, 0.1, 2.5), 'out': a.get('out') if a.get('out') in ('fade', 'none') else 'fade'}

def draw_shape(E, layer, t0, t1, x, y, w, h, path, color, opacity, a, W, H, border=None, k=0):
    cx, cy = x + w / 2, y + h / 2
    bord = f"\\bord{num(border.get('width'), 0, 0, 30):.0f}\\3c{ass_c(border.get('color'))}" if isinstance(border, dict) and border.get('width') else '\\bord0'
    E.add(layer, t0, t1, anim_tags(a, cx, cy, W, H, 0, k) + f"{bord}\\shad0\\1c{ass_c(color)}\\1a{ass_a(opacity)}\\p1", path + '{\\p0}')

def draw_text(E, layer, t0, t1, e, a, W, H, box_default=None):
    text = clean(e.get('text'), 600)
    if not text: return None
    rtl = bool(UR.search(text)); bold = e.get('bold', True) is not False
    family = fam(e.get('font'), bold, text)
    x, y = num(e.get('x'), 0.08, 0, 0.98) * W, num(e.get('y'), 0.1, 0, 0.98) * H
    w = num(e.get('w'), 0.84, 0.05, 1) * W; w = min(w, W - x); h = num(e.get('h'), 0, 0, 1) * H
    size = num(e.get('size'), 80, 18, 400); maxl = int(num(e.get('maxLines'), 4, 1, 8))
    lh_k = 1.55 if rtl else 1.25
    hl = e.get('highlight') if isinstance(e.get('highlight'), dict) else None
    hl_words = set()
    if hl:
        for ph in (hl.get('words') or [])[:6]: hl_words.update(clean(ph, 80).split())
    padh = size * 0.22 if hl_words else 0
    while True:   # auto-fit: shrink until the text fits the width, the line limit and the box height
        lines, widths = layout_text(text, family, size, w - 2 * padh, rtl, hl_words)
        tall = len(lines) * size * lh_k
        if (len(lines) <= maxl and (not h or tall <= h) and max(widths) <= w) or size <= 20: break
        size = max(20, size * 0.92)
    lh = size * lh_k; align = e.get('align') if e.get('align') in ('left', 'right', 'center') else 'center'
    if rtl and align == 'left': align = 'right'
    total_h = len(lines) * lh; top = y + (max(0, (h - total_h) / 2) if h else 0)
    color = col(e.get('color'), '#ffffff'); hc = col((hl or {}).get('color'), '#f5c542'); htc = col((hl or {}).get('textColor'), '#111111')
    ol = e.get('outline') if isinstance(e.get('outline'), dict) else None
    deco = (f"\\bord{num(ol.get('width'), 3, 0, 20):.0f}\\3c{ass_c(ol.get('color'))}" if ol else '\\bord0') + ('\\shad3\\4c&H000000&\\4a&H60&' if e.get('shadow') else '\\shad0')
    bx = e.get('box') if isinstance(e.get('box'), dict) else box_default
    bw_all = max(widths) if widths else 0
    if bx:   # one rounded box behind the whole block
        pad = num(bx.get('pad'), size * 0.35, 0, 200); left = {'center': x + (w - bw_all) / 2, 'left': x, 'right': x + w - bw_all}[align]
        draw_shape(E, layer, t0, t1, left - pad, top - pad * 0.6, bw_all + 2 * pad, total_h + pad * 1.2, rr(bw_all + 2 * pad, total_h + pad * 1.2, num(bx.get('radius'), 16, 0, 200)),
                   bx.get('color') or '#000000', num(bx.get('opacity'), 0.7, 0, 1), a, W, H, bx.get('border'))
    k = 0; tw = a['in'] == 'typewriter'; nwords = sum(len(l) for l in lines) or 1
    if tw: a = {**a, 'in': 'fade', 'dur': 0.18, 'step': min(0.22, max(0.06, 1.6 / nwords))}
    fam_tag = f"\\fn{family}\\b0" if family not in ('DM Sans',) else f"\\fn{family}\\b1"
    gap = size * (0.30 if rtl else 0.26); fsz = size * fscale(family)
    for li, (ln, lw) in enumerate(zip(lines, widths)):
        cy = top + lh * li + lh / 2
        start = {'center': x + (w - lw) / 2, 'left': x, 'right': x + w - lw}[align]
        seq = list(reversed(ln)) if rtl else ln   # RTL: first word on the right
        cur = start; placed = []
        for (word, ww, off) in seq:
            placed.append((word, ww - (size * 0.44 if word in hl_words else 0), off, cur + ww / 2, word in hl_words)); cur += ww + gap
        # one gold box per run of neighbouring highlighted words
        g = []
        for p_ in placed + [None]:
            if p_ and p_[4]: g.append(p_); continue
            if g:
                pw = size * 0.2; x0 = g[0][3] - g[0][1] / 2 - pw; x1 = g[-1][3] + g[-1][1] / 2 + pw; bh = size * (1.3 if not rtl else 1.45)
                order = [q[0] for q in (reversed(seq) if rtl else seq)]; first = min(order.index(q[0]) for q in g)
                ts = t0 + (first * a.get('step', 0) if tw else 0)
                draw_shape(E, layer, ts, t1, x0, cy - bh / 2, x1 - x0, bh, rr(x1 - x0, bh, size * 0.12), hc, 1, a, W, H)
                g = []
        order = list(reversed(placed)) if rtl else placed   # reading order for the typewriter
        for (word, ww, off, cx, hi) in order:
            ts = t0 + (k * a.get('step', 0) if tw else 0)
            E.add(layer + 1, ts, t1, anim_tags(a, cx - off, cy, W, H, 0) + f"{fam_tag}\\fs{fsz:.0f}\\1c{ass_c(htc if hi else color)}{deco}", word)
            k += 1
    return (x, top, w, total_h)

# ---------------------------------------------------------------- whole-video timeline
def timeline(scenes):
    """tds[i] = transition after scene i, gst[i] = scene i's start on the whole video, TT = whole video length."""
    tds = [0.0 if (i == len(scenes) - 1 or TRANS[sc['transition']] is None) else min(0.6, sc['dur'] / 4) for i, sc in enumerate(scenes)]
    g, gst = 0.0, []
    for i, sc in enumerate(scenes): gst.append(g); g += sc['dur'] - tds[i]
    return tds, gst, g + tds[-1]

# ---------------------------------------------------------------- per-scene ASS
def scene_events(E, sc, S, W, H, files, prog=None):
    # prog = (this scene's start on the whole video's timeline, whole video length): the progress bar is ONE bar for
    # the whole video (1 Jan 2027, owner: it must never reset / restart per scene, and is full exactly at the end)
    d = sc['dur']; end = S + d - 0.02; overlays = []
    for i, e in enumerate(sc['elements']):
        a = fix_anim(e, d); t0 = S + a['at']; L = 2 + i * 3; typ = e['type']
        if typ == 'progress':
            yy = num(e.get('y'), 0.985, 0, 1) * H; hh = num(e.get('h'), 0.008, 0.002, 0.05) * H
            g0, TT = prog if prog else (0.0, d)
            a0 = 100.0 * min(1.0, g0 / TT); a1 = 100.0 * min(1.0, (g0 + d) / TT)   # same global clock in every scene
            E.add(L, S, S + d, f"\\an4\\pos(0,{yy:.1f})\\bord0\\shad0\\1c{ass_c(e.get('color') or '#f5c542')}\\fscx{a0:.3f}\\t(0,{int(d * 1000)},\\fscx{a1:.3f})\\p1", rr(W, hh, 0) + '{\\p0}')
            continue
        x, y = num(e.get('x'), 0.1, -0.2, 1) * W, num(e.get('y'), 0.1, -0.2, 1) * H
        w, h = num(e.get('w'), 0.3, 0.005, 1.2) * W, num(e.get('h'), 0.1, 0.002, 1.2) * H
        if typ == 'shape':
            shp = e.get('shape') if e.get('shape') in ('rect', 'circle', 'line') else 'rect'
            if shp == 'line': h = max(2, min(h, 20))
            path = ellipse(w, h) if shp == 'circle' else rr(w, h, num(e.get('radius'), 0, 0, 400))
            draw_shape(E, L, t0, end, x, y, w, h, path, e.get('color') or '#ffffff', num(e.get('opacity'), 1, 0, 1), a, W, H, e.get('border'))
        elif typ == 'icon':
            sz = num(e.get('size'), 120, 24, 600)
            bg = e.get('bg') if isinstance(e.get('bg'), dict) else None
            if bg:
                pad = sz * 0.28; bs = sz + 2 * pad
                draw_shape(E, L, t0, end, x - pad, y - pad, bs, bs, ellipse(bs, bs) if bg.get('shape') != 'rounded' else rr(bs, bs, bs * 0.25), bg.get('color') or '#f5c542', num(bg.get('opacity'), 1, 0, 1), a, W, H)
            draw_shape(E, L + 1, t0, end, x, y, sz, sz, icon_path(e.get('name'), sz), e.get('color') or '#ffffff', 1, a, W, H)
        elif typ == 'text':
            draw_text(E, L, t0, end, e, a, W, H)
        elif typ == 'card':
            draw_shape(E, L, t0, end, x, y, w, h, rr(w, h, num(e.get('radius'), 28, 0, 200)), e.get('color') or '#1f2937', num(e.get('opacity'), 0.92, 0, 1), a, W, H, e.get('border'))
            pad = min(w, h) * 0.12; ix = x + pad; tx = x + pad; tw_ = w - 2 * pad
            if e.get('icon'):
                isz = min(h - 2 * pad, w * 0.22, 150); bs = isz * 1.45
                draw_shape(E, L + 1, t0, end, ix, y + (h - bs) / 2, bs, bs, ellipse(bs, bs), e.get('iconBg') or e.get('iconColor') or '#f5c542', 0.18 if not e.get('iconBg') else 1, a, W, H)
                draw_shape(E, L + 2, t0, end, ix + (bs - isz) / 2, y + (h - isz) / 2, isz, isz, icon_path(e.get('icon'), isz), e.get('iconColor') or '#f5c542', 1, a, W, H)
                tx = ix + bs + pad * 0.8; tw_ = x + w - pad - tx
            body = clean(e.get('text'), 300); title = clean(e.get('title'), 120)
            fs = num(e.get('size'), min(h * 0.28, 70), 20, 200)
            if title and body:
                draw_text(E, L + 1, t0, end, {'text': title, 'font': e.get('font'), 'size': fs, 'color': e.get('titleColor') or '#ffffff', 'x': tx / W, 'y': (y + h * 0.10) / H, 'w': tw_ / W, 'h': h * 0.42 / H, 'align': 'left' if not UR.search(title) else 'right', 'maxLines': 1}, a, W, H)
                draw_text(E, L + 1, t0, end, {'text': body, 'font': e.get('font'), 'size': fs * (0.86 if UR.search(body) else 0.72), 'bold': False, 'color': e.get('textColor') or '#d1d5db', 'x': tx / W, 'y': (y + h * 0.50) / H, 'w': tw_ / W, 'h': h * 0.42 / H, 'align': 'left' if not UR.search(body) else 'right', 'maxLines': 2}, a, W, H)
            elif title or body:
                draw_text(E, L + 1, t0, end, {'text': title or body, 'font': e.get('font'), 'size': fs, 'color': e.get('titleColor') or e.get('textColor') or '#ffffff', 'x': tx / W, 'y': (y + h * 0.1) / H, 'w': tw_ / W, 'h': h * 0.8 / H, 'align': 'left' if not UR.search(title or body) else 'right', 'maxLines': 2}, a, W, H)
        elif typ in ('image', 'logo'):
            f = files.get(str(e.get('src') or e.get('url') or ('logo' if typ == 'logo' else '')))
            if f and os.path.exists(f):
                overlays.append({'file': f, 'x': x, 'y': y, 'w': w, 'h': h, 'radius': num(e.get('radius'), 0, 0, 400), 'fit': 'contain' if typ == 'logo' or e.get('fit') == 'contain' else 'cover', 'a': a, 'border': e.get('border')})
                if isinstance(e.get('border'), dict) and e['border'].get('width'):
                    bwid = num(e['border'].get('width'), 4, 1, 30)
                    draw_shape(E, 1, t0, end, x - bwid, y - bwid, w + 2 * bwid, h + 2 * bwid, rr(w + 2 * bwid, h + 2 * bwid, num(e.get('radius'), 0, 0, 400) + bwid), e['border'].get('color') or '#ffffff', 1, a, W, H)
    return overlays

# ---------------------------------------------------------------- background + picture overlays per scene (no text)
def ff(*a, **k): return subprocess.run([FF, '-v', 'error', '-y', *a], check=True, **k)
def dur_of(f):
    try: return float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0)
    except Exception: return 0.0
def bg_input(sc, W, H, files, d):
    b = sc['bg']; fr = int(round(d * FPS)); src = files.get(b['src']) if b['src'] else None
    dim = f",drawbox=x=0:y=0:w=iw:h=ih:color=black@{b['dim']:.2f}:t=fill" if b['dim'] > 0 else ''
    if b['type'] == 'video' and src and os.path.exists(src) and dur_of(src) > 0.5:
        st = max(0.0, min(dur_of(src) * 0.1, dur_of(src) - d)) if dur_of(src) > d + 1 else 0
        return ['-ss', f'{st:.2f}', '-stream_loop', '-1', '-i', src], f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,trim=end_frame={fr}{dim},format=yuv420p[bg]"
    if b['type'] in ('image', 'video') and src and os.path.exists(src):
        z = {'zoom-in': "z='min(1+0.10*on/{n},1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'", 'zoom-out': "z='max(1.10-0.10*on/{n},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             'pan-left': "z='1.12':x='(iw-iw/zoom)*(1-on/{n})':y='ih/2-(ih/zoom/2)'", 'pan-right': "z='1.12':x='(iw-iw/zoom)*on/{n}':y='ih/2-(ih/zoom/2)'", 'none': "z='1':x='0':y='0'"}[b['motion']].format(n=max(1, fr))
        return ['-loop', '1', '-i', src], f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},zoompan={z}:d={fr}:s={W}x{H}:fps={FPS},setsar=1,trim=end_frame={fr}{dim},format=yuv420p[bg]"
    if b['type'] == 'gradient':
        c0, c1 = b['colors']; ang = math.radians(b['angle']); dx, dy = math.cos(ang), math.sin(ang)
        x0, y0 = W / 2 - dx * W / 2, H / 2 - dy * H / 2; x1, y1 = W / 2 + dx * W / 2, H / 2 + dy * H / 2
        return ['-f', 'lavfi', '-i', f"gradients=s={W}x{H}:c0={c0}:c1={c1}:x0={x0:.0f}:y0={y0:.0f}:x1={x1:.0f}:y1={y1:.0f}:nb_colors=2:r={FPS}:d={d + 0.1:.2f}:speed=0.008"], f"[0:v]trim=end_frame={fr},setsar=1{dim},format=yuv420p[bg]"
    return ['-f', 'lavfi', '-i', f"color=c={b['color']}:s={W}x{H}:r={FPS}:d={d + 0.1:.2f}"], f"[0:v]trim=end_frame={fr},setsar=1{dim},format=yuv420p[bg]"

def prep_overlay(o, i, W, H):
    """picture -> PNG of exactly w x h (cover crop or contain), rounded corners as alpha"""
    w, h = int(o['w']) & ~1, int(o['h']) & ~1; out = f"{WORK}/ov{i}_{w}x{h}.png"
    fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}" if o['fit'] == 'cover' else f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black@0"
    r = int(min(o['radius'], w / 2, h / 2))
    if r > 0:
        a = f"if(gt(abs(X-{w}/2),{w}/2-{r})*gt(abs(Y-{h}/2),{h}/2-{r}),if(lte(pow(abs(X-{w}/2)-({w}/2-{r}),2)+pow(abs(Y-{h}/2)-({h}/2-{r}),2),{r * r}),alpha(X,Y),0),alpha(X,Y))"
        ff('-i', o['file'], '-vf', f"{fit},format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='{a}'", '-frames:v', '1', out)
    else: ff('-i', o['file'], '-vf', f"{fit},format=rgba", '-frames:v', '1', out)
    return out, w, h

def scene_clip(sc, k, W, H, files, overlays, out_file, d, only_frame=None, ass=None):
    ins, fc = bg_input(sc, W, H, files, d); cur = 'bg'; n = 1
    for i, o in enumerate(overlays):
        try: png, w, h = prep_overlay(o, f"{k}_{i}", W, H)
        except Exception as e: print('picture skipped', e); continue
        a = o['a']; at = a['at']; dd = max(0.15, a['dur']); x, y = o['x'], o['y']
        dx, dy = {'slide-up': (0, H * 0.06), 'slide-down': (0, -H * 0.06), 'slide-left': (W * 0.12, 0), 'slide-right': (-W * 0.12, 0)}.get(a['in'], (0, 0))
        ex = f"{x:.0f}+{dx:.0f}*max(0,1-(t-{at:.2f})/{dd:.2f})" if dx else f"{x:.0f}"; ey = f"{y:.0f}+{dy:.0f}*max(0,1-(t-{at:.2f})/{dd:.2f})" if dy else f"{y:.0f}"
        fade_in = f",fade=t=in:st={at:.2f}:d={dd:.2f}:alpha=1" if a['in'] != 'none' else ''
        fade_out = f",fade=t=out:st={max(0, d - 0.3):.2f}:d=0.25:alpha=1" if a['out'] == 'fade' else ''
        ins += ['-loop', '1', '-t', f'{d + 0.1:.2f}', '-i', png]
        fc += f";[{n}:v]format=rgba{fade_in}{fade_out}[o{n}];[{cur}][o{n}]overlay=x='{ex}':y='{ey}':eval=frame:enable='gte(t,{at:.2f})'[c{n}]"; cur = f"c{n}"; n += 1
    fc += f";[{cur}]" + (f"ass={ass}:fontsdir={FONTS}," if ass else '') + "format=yuv420p[v]"   # text burnt per scene: it moves with the transition
    if only_frame is not None:
        ff(*ins, '-filter_complex', fc, '-map', '[v]', '-ss', f'{only_frame:.2f}', '-frames:v', '1', out_file)
    else:
        ff(*ins, '-filter_complex', fc, '-map', '[v]', '-frames:v', str(int(round(d * FPS))), '-r', str(FPS), '-an', '-c:v', 'libx264', '-crf', '17', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', out_file)

def ass_file(E, W, H, path):
    hdr = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           "Style: D,Poppins,60,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    open(path, 'w', encoding='utf-8').write(hdr + '\n'.join(E.lines) + '\n')

def preview_time(sc):
    ends = [fix_anim(e, sc['dur'])['at'] + fix_anim(e, sc['dur'])['dur'] * (3 if fix_anim(e, sc['dur'])['in'] == 'typewriter' else 1) for e in sc['elements']] or [0.5]
    return min(sc['dur'] - 0.35, max(0.6, max(ends) + 0.25 + (1.6 if any(fix_anim(e, sc['dur'])['in'] == 'typewriter' for e in sc['elements']) else 0)))

# ---------------------------------------------------------------- main
def main():
    global WORK
    job = json.load(open(sys.argv[1], encoding='utf-8')); OUT = os.path.abspath(sys.argv[2])
    WORK = tempfile.mkdtemp(prefix='custom_')
    fc_conf = WORK + '/fonts.conf'
    open(fc_conf, 'w').write(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>{FONTS}</dir><cachedir>{WORK}/fcc</cachedir></fontconfig>')
    os.environ['FONTCONFIG_FILE'] = fc_conf
    sp = fix_spec(job.get('custom') or {}); W, H = sp['W'], sp['H']; files = job.get('files') or {}
    scenes = sp['scenes']
    if job.get('previewOnly'):   # one still of scene 1 (or previewScene)
        k = int(num(job.get('previewScene'), 0, 0, len(scenes) - 1)); sc = scenes[k]; E = Ev()
        ov = scene_events(E, sc, 0.0, W, H, files); t = preview_time(sc)
        ass_file(E, W, H, WORK + '/pv.ass'); png = OUT[:-4] + '.png' if OUT.endswith('.mp4') else OUT
        scene_clip(sc, k, W, H, files, ov, png, sc['dur'], only_frame=t, ass=WORK + '/pv.ass')
        if os.environ.get('KEEP') != '1': shutil.rmtree(WORK, ignore_errors=True)
        print('CUSTOM_PREVIEW_OK', png, 'scene', k + 1, 't', round(t, 2)); return
    # timeline: scene i starts at S_i; a transition of td seconds overlaps the end of scene i with the start of i+1
    clips, starts, S = [], [], 0.0
    tds, gst, TT = timeline(scenes)
    for i, sc in enumerate(scenes):
        starts.append(S); E = Ev(); ov = scene_events(E, sc, 0.0, W, H, files, prog=(gst[i], TT)); cf = f"{WORK}/s{i}.mp4"; af = f"{WORK}/s{i}.ass"; ass_file(E, W, H, af)
        scene_clip(sc, i, W, H, files, ov, cf, sc['dur'], ass=af); clips.append(cf); S += sc['dur'] - tds[i]
    total = S + tds[-1]
    if len(clips) == 1: base = clips[0]
    else:
        ins = sum((['-i', c] for c in clips), []); fc = []; cur = '0:v'; off = 0.0
        for i in range(1, len(clips)):
            off += scenes[i - 1]['dur'] - tds[i - 1]; tr = TRANS[scenes[i - 1]['transition']]
            if tr: fc.append(f"[{cur}][{i}:v]xfade=transition={tr}:duration={tds[i - 1]:.2f}:offset={off:.2f}[x{i}]")
            else: fc.append(f"[{cur}][{i}:v]concat=n=2:v=1:a=0[x{i}]")
            cur = f"x{i}"
        base = WORK + '/base.mp4'
        ff(*ins, '-filter_complex', ';'.join(fc), '-map', f'[{cur}]', '-r', str(FPS), '-c:v', 'libx264', '-crf', '17', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', base)
    # sound: the chosen Framo music bed (looped, faded) + the card hit at every scene start when sfx is on
    music = SOUNDS.get(sp['music']); ain = []; afc = []
    if music and os.path.exists(music): ain += ['-stream_loop', '-1', '-i', music]; afc.append(f"[1:a]volume=0.55,atrim=0:{total:.2f},afade=t=out:st={max(0, total - 1.2):.2f}:d=1.2,aformat=sample_rates=48000:channel_layouts=stereo[mus]")
    else: ain += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']; afc.append(f"[1:a]atrim=0:{total:.2f}[mus]")
    labs = ['[mus]']
    if sp.get('sfx', True) is not False and os.path.exists(SOUNDS['sfx']):
        for i, s0 in enumerate(starts[1:] if len(starts) > 1 else []):
            ain += ['-i', SOUNDS['sfx']]; dd = int(max(0, s0 - 0.35) * 1000); afc.append(f"[{2 + i}:a]volume=-4dB,adelay={dd}|{dd},aformat=sample_rates=48000:channel_layouts=stereo[s{i}]"); labs.append(f"[s{i}]")
    afc.append(''.join(labs) + f"amix=inputs={len(labs)}:normalize=0:duration=first,apad=whole_dur={total:.2f},atrim=0:{total:.2f}[a]")
    ff('-i', base, *ain, '-filter_complex', "[0:v]format=yuv420p[v];" + ';'.join(afc), '-map', '[v]', '-map', '[a]', '-t', f'{total:.2f}',
       '-c:v', 'libx264', '-preset', os.environ.get('CUSTOM_PRESET', 'medium'), '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', OUT)
    if os.environ.get('KEEP') != '1': shutil.rmtree(WORK, ignore_errors=True)
    print('CUSTOM_OK', OUT, 'scenes', len(scenes), 'seconds', round(total, 2))

if __name__ == '__main__':
    main()
