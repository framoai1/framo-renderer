#!/usr/bin/env python3
# Voice-over for any finished Framo video (27 Dec 2026 owner: "Plz add urdu news voice over"; only when asked).
# usage: python3 voiceover.py in.mp4 voice.wav slots.json out.mp4
#   slots.json = [{"at": 0.6, "end": 7.2}, {"at": 7.6, "end": 12.2}, ...]   one slot per narration line (scene timing)
# The narration comes as ONE recording with a pause between lines. The pauses are found (silencedetect); when the
# number of spoken pieces matches the slots, each piece starts at its own slot (sped up to 1.25x at most to fit),
# so the anchor reads each card while it is on screen. Otherwise the whole narration starts at the first slot.
# The video's own music bed is ducked under the voice (sidechain compressor) and comes back between lines.
import json, re, subprocess, sys, os
FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
src, voice, slots_f, out = sys.argv[1:5]
slots = [s for s in json.load(open(slots_f)) if isinstance(s, dict)]
def dur(f):
    try: return float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=40).stdout.strip() or 0)
    except Exception: return 0.0
VD, ND = dur(src), dur(voice)
if ND < 0.5: raise SystemExit('voice-over audio is empty')

def speech_pieces(f, total):
    err = subprocess.run([FF, '-hide_banner', '-nostats', '-i', f, '-af', 'silencedetect=n=-34dB:d=0.42', '-f', 'null', '-'], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]; en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    pieces = []; cur = 0.0
    for i, s in enumerate(st):
        if s - cur > 0.25: pieces.append((cur, s))
        cur = en[i] if i < len(en) else total
    if total - cur > 0.25: pieces.append((cur, total))
    return pieces

# 28 Dec sync fix (owner: the voice read each card before it appeared): tts.py's exact per-line marks are used
# first; silence detection only when they are missing. Each line starts LEAD s after its slide appears.
LEAD = float(os.environ.get('VO_LEAD', '0.4'))
pieces = []
try:
    pieces = [(float(m['start']), float(m['end'])) for m in json.load(open(voice + '.json'))['lines']]
except Exception:
    pieces = []
if not pieces or len(pieces) != len(slots):
    pieces = speech_pieces(voice, ND)
fc = []; labels = []
if slots and len(pieces) == len(slots):
    for i, ((a, b), s) in enumerate(zip(pieces, slots)):
        room = max(0.8, float(s.get('end', s['at'] + 4)) - float(s['at']) - LEAD - 0.15); ln = b - a
        tempo = min(1.25, max(1.0, ln / room))
        d = int(max(0, float(s['at']) + LEAD) * 1000)
        fc.append(f"[1:a]atrim={max(0, a - 0.05):.3f}:{b + 0.08:.3f},asetpts=PTS-STARTPTS,atempo={tempo:.3f},adelay={d}|{d}[p{i}]"); labels.append(f'[p{i}]')
    fc.append(''.join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,aformat=sample_rates=48000:channel_layouts=stereo[vo]")
    mode = f'synced {len(labels)} lines'
else:
    first = float(slots[0]['at']) if slots else 0.5; last = float(slots[-1].get('end', VD - 0.5)) if slots else VD - 0.5
    room = max(1.0, min(last, VD - 0.3) - first); tempo = min(1.25, max(1.0, ND / room)); d = int(first * 1000)
    fc.append(f"[1:a]atempo={tempo:.3f},adelay={d}|{d},aformat=sample_rates=48000:channel_layouts=stereo[vo]")
    mode = f'one piece (found {len(pieces)} pieces for {len(slots)} lines)'
# 28 Dec voicefix (owner: news-anchor voice, clear and firm): light compression evens the anchor's level, a limiter
# keeps peaks clean; the music is still ducked under the voice below (sidechain).
VCHAIN = "highpass=f=80,lowpass=f=12000,acompressor=threshold=0.125:ratio=3:attack=6:release=160:makeup=1.4,volume=1.3,alimiter=limit=0.92"
# 28 Dec mfvo: the voice is padded with silence for the whole video length (a FINITE pad_dur, not whole_dur), so the
# sidechain never ends early: before, the music stopped dead the moment the last voice line ended.
fc.append(f"[vo]{VCHAIN},apad=pad_dur={VD + 1:.2f},asplit=2[vk][vm]")
fc.append("[0:a]aformat=sample_rates=48000:channel_layouts=stereo[bed]")
fc.append("[bed][vk]sidechaincompress=threshold=0.015:ratio=12:attack=20:release=450:makeup=1[duck]")
# fix 28 Dec: on the runners' ffmpeg 6.1 the old "apad=whole_dur,atrim" tail never ended (python3 timeout after 3 min,
# runs #41-43). Now: plain apad + output -t, -nostdin, a 75 s cap, and a simple mix (no ducking) if the first try fails.
fc.append("[duck][vm]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95,apad[a]")
def mix(graph, tag):
    subprocess.run([FF, '-nostdin', '-v', 'error', '-y', '-i', src, '-i', voice, '-filter_complex', ';'.join(graph), '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', f'{VD:.2f}', '-movflags', '+faststart', out], check=True, stdin=subprocess.DEVNULL, timeout=75)
    print('VOICEOVER_OK', mode, tag)
try:
    mix(fc, 'ducked')
except Exception as e:
    sys.stderr.write('voiceover ducked mix failed: ' + str(e)[:150] + '\n')
    simple = [x for x in fc if not x.startswith('[vo]' + VCHAIN[:8]) and not x.startswith('[0:a]') and not x.startswith('[bed]') and not x.startswith('[duck]')]
    simple.append(f"[vo]{VCHAIN}[vk]")
    simple.append("[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.35[bed]")
    simple.append("[bed][vk]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95,apad[a]")
    mix(simple, 'simple')
