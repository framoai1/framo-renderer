#!/usr/bin/env python3
# Framo voice-over speech (28 Dec 2026, owner): Microsoft edge-tts first (ur-PK-AsadNeural, male Urdu news voice;
# an English voice for English videos), each line retried with backoff and empty audio rejected; if edge-tts can't
# speak every line, the whole narration is made with the offline Piper voice (ur_PK-fasih-medium) so one video never
# mixes two voices. Lines are joined with 1 s of silence so voiceover.py can place each line on its own scene.
# usage: python3 tts.py lines.json out.wav
#   lines.json = {"lines": [...], "lang": "ur", "voiceName": "ur-PK-AsadNeural", "rate": "-4%", "piper": "ur_PK-fasih-medium"}
# env: PIPER_DIR (folder with <model>.onnx + .onnx.json, default ~/piper), FFMPEG, FFPROBE, TTS_TRIES (default 4)
# prints: TTS_OK engine=<edge-tts|piper> voice=<name> lines=<n> seconds=<s>   | exit 2 with TTS_FAIL <reason>
import asyncio, json, os, subprocess, sys, tempfile, time, wave

FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
TRIES = max(3, min(5, int(os.environ.get('TTS_TRIES', '4') or 4)))
RATE = 24000


def dur(f):
    try:
        return float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, timeout=60).stdout.strip() or 0)
    except Exception:
        return 0.0


def audio_ok(f, text):
    """reject missing / empty / near-silent files (edge-tts sometimes returns 0-byte audio)"""
    if not os.path.exists(f) or os.path.getsize(f) < 2000:
        return False
    d = dur(f)
    return d >= min(0.6, 0.05 * max(1, len(text.split())))


def to_wav(src, dst):
    subprocess.run([FF, '-v', 'error', '-y', '-i', src, '-ac', '1', '-ar', str(RATE), '-c:a', 'pcm_s16le', dst], check=True, timeout=120)


EDGE_BUDGET = float(os.environ.get('TTS_EDGE_BUDGET', '70') or 70)   # seconds for ALL edge-tts lines (fix 28 Dec: was unbounded -> python3 timeout)
EDGE_LINE_TIMEOUT = 20   # 28 Dec edgeur: long Urdu lines stream slower than English ones
import re as _re
_CTRL = _re.compile('[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u0000-\u0008\u000b\u000c\u000e-\u001f]')


def edge_text(t):
    """28 Dec edgeur: bidi/zero-width marks (the Urdu number fix adds them) and control characters make the speech
    service return no audio; speak plain text only"""
    t = _CTRL.sub('', str(t or ''))
    t = t.replace('&', ' and ' if not _re.search('[\u0600-\u06ff]', t) else ' اور ').replace('<', ' ').replace('>', ' ')
    t = _re.sub('[\u2022|*_#~`]+', ' ', t)
    return _re.sub('\\s+', ' ', t).strip()


def edge_line(text, voice, rate, out_wav, tmp, pitch='+0Hz', until=None):
    import edge_tts  # pip install -U "edge-tts>=7.3.1"
    last = ''
    text = edge_text(text) or text
    for k in range(TRIES):
        left = (until - time.time()) if until else EDGE_LINE_TIMEOUT
        if left < 3:
            return False, (last or 'edge budget used') + ' (budget)'
        mp3 = os.path.join(tmp, f'edge_{abs(hash(text)) % 10**8}_{k}.mp3')
        try:
            async def go():
                await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(mp3)
            asyncio.run(asyncio.wait_for(go(), timeout=min(EDGE_LINE_TIMEOUT, left)))
            if audio_ok(mp3, text):
                to_wav(mp3, out_wav)
                if audio_ok(out_wav, text):
                    return True, ''
            last = 'empty audio'
        except Exception as e:  # network, 403 token, no audio received ...
            last = (type(e).__name__ + ': ' + str(e))[:120]
        print(f'edge try {k + 1} {voice}: {last}', flush=True)   # visible in the Actions log
        if k < TRIES - 1:
            time.sleep(min(4, 1.0 * (2 ** k)))   # 1, 2, 4 s (short: the whole voice step has a hard budget)
    return False, last


def piper_voice(model):
    from piper import PiperVoice  # pip install -U piper-tts
    d = os.path.expanduser(os.environ.get('PIPER_DIR', '~/piper'))
    onnx = os.path.join(d, model + '.onnx')
    if not (os.path.exists(onnx) and os.path.exists(onnx + '.json')):
        raise RuntimeError('piper model missing: ' + onnx)
    return PiperVoice.load(onnx, config_path=onnx + '.json')


def piper_line(pv, text, out_wav, tmp):
    raw = os.path.join(tmp, f'piper_{abs(hash(text)) % 10**8}.wav')
    with wave.open(raw, 'wb') as w:
        if hasattr(pv, 'synthesize_wav'):      # piper-tts >= 1.3
            pv.synthesize_wav(text, w)
        else:                                  # older API
            pv.synthesize(text, w)
    if not audio_ok(raw, text):
        raise RuntimeError('piper gave empty audio')
    to_wav(raw, out_wav)


def join(parts, out):
    """line1 + 1 s silence + line2 ... (mono s16le 24 kHz). 28 Dec sync fix: also writes <out>.json with each
    line's exact start/end in the joined file, so voiceover.py places every line on its own slide."""
    sil = b'\x00\x00' * RATE
    marks = []; pos = RATE // 4
    with wave.open(out, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b'\x00\x00' * (RATE // 4))
        for i, p in enumerate(parts):
            with wave.open(p, 'rb') as r:
                n = r.getnframes(); w.writeframes(r.readframes(n))
            marks.append({'start': pos / RATE, 'end': (pos + n) / RATE}); pos += n
            gap = RATE if i < len(parts) - 1 else RATE // 2
            w.writeframes(b'\x00\x00' * gap); pos += gap
    try:
        json.dump({'lines': marks}, open(out + '.json', 'w'))
    except Exception:
        pass


def main():
    cfg = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]
    lines = [str(x).strip() for x in (cfg.get('lines') or []) if str(x or '').strip()]
    if not lines:
        sys.stderr.write('TTS_FAIL no narration lines\n'); sys.exit(2)
    lang = cfg.get('lang') or 'ur'
    voice = cfg.get('voiceName') or ('ur-PK-AsadNeural' if lang == 'ur' else 'en-US-GuyNeural')
    rate = cfg.get('rate') or '+0%'
    pitch = cfg.get('pitch') or '+0Hz'
    if not str(pitch).endswith('Hz'):
        pitch = '+0Hz'
    until = time.time() + max(EDGE_BUDGET, 25 * len(lines))   # edgeur: 5 Urdu lines need more than 70 s with retries
    tmp = tempfile.mkdtemp(prefix='tts_')
    why = []
    # 1) edge-tts, every line (one voice for the whole video)
    parts = []
    try:
        for i, t in enumerate(lines):
            p = os.path.join(tmp, f'l{i}.wav'); ok, err = edge_line(t, voice, rate, p, tmp, pitch, until)
            if not ok:
                raise RuntimeError(f'line {i + 1}: {err}')
            parts.append(p)
        join(parts, out)
        if audio_ok(out, ' '.join(lines)):
            print(f'TTS_OK engine=edge-tts voice={voice} lines={len(lines)} seconds={dur(out):.1f}'); return
        why.append('edge-tts: joined audio empty')
    except Exception as e:
        why.append('edge-tts ' + str(e)[:140])
    # 2) Piper offline voice (Urdu model)
    model = cfg.get('piper') or ''
    if model:
        try:
            pv = piper_voice(model); parts = []
            for i, t in enumerate(lines):
                p = os.path.join(tmp, f'p{i}.wav'); piper_line(pv, t, p, tmp); parts.append(p)
            join(parts, out)
            if audio_ok(out, ' '.join(lines)):
                print(f'TTS_OK engine=piper voice={model} lines={len(lines)} seconds={dur(out):.1f} (edge-tts: {why[-1][:100]})'); return
            why.append('piper: joined audio empty')
        except Exception as e:
            why.append('piper ' + (type(e).__name__ + ': ' + str(e))[:140])
    else:
        why.append('no piper voice for ' + lang)
    msg = 'TTS_FAIL ' + '; '.join(why)[:300]; print(msg); sys.stderr.write(msg + '\n'); sys.exit(2)


if __name__ == '__main__':
    main()
