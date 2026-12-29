#!/usr/bin/env python3
# Framo WhatsApp voice reply (rendervoice, 29 Dec 2026). Run by .github/workflows/wa-voice.yml.
# 1) GET textUrl (Bearer RENDERER_KEY) -> {text, voice, rate, lang}
# 2) edge-tts (ur-PK-AsadNeural by default) -> mp3 (temporary only)
# 3) ffmpeg -> OGG container + Opus codec, mono, 48 kHz, 48 kb/s (spec bitrate, never below 32k), -application voip,
#    light high-pass + loudness normalisation for a clear voice (bufnames item 11; plain encode if the filter fails)
# 4) ffprobe check (ogg / opus / 1 channel / 48000 Hz), then POST the bytes to callbackUrl as audio/ogg
# Any failure -> POST {"status":"failed","error":...} as JSON; Framo then sends NO voice note (never MP3, never Google speech).
# env: SPEC_B64, RENDERER_KEY, FRAMO_HOSTS (optional extra allowed hosts, comma separated), FFMPEG, FFPROBE
import asyncio, base64, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

FF = os.environ.get('FFMPEG', 'ffmpeg'); FP = os.environ.get('FFPROBE', 'ffprobe')
KEY = os.environ.get('RENDERER_KEY', '').strip()
HOSTS = {'framoai.online', 'framo-app-bm7.pages.dev'} | {h.strip().lower() for h in os.environ.get('FRAMO_HOSTS', '').split(',') if h.strip()}
TRIES = 4
_CTRL = re.compile('[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u0000-\u0008\u000b\u000c\u000e-\u001f]')


def gh(level, title, msg):
    if os.environ.get('GITHUB_ACTIONS'):
        print(f'::{level} title={title}::' + str(msg).replace('\n', ' ')[:900], flush=True)


def host_ok(url):
    """RENDERER_KEY only ever goes to Framo's own https hosts"""
    u = urllib.parse.urlparse(url or '')
    h = (u.hostname or '').lower()
    return u.scheme == 'https' and any(h == x or h.endswith('.' + x) for x in HOSTS)


def http(url, data=None, ctype=None, timeout=30):
    req = urllib.request.Request(url, data=data, method='POST' if data is not None else 'GET')
    req.add_header('authorization', 'Bearer ' + KEY); req.add_header('user-agent', 'framo-renderer-wa-voice')
    if ctype: req.add_header('content-type', ctype)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def post(url, data, ctype):
    last = ''
    for k in range(3):
        try:
            st, body = http(url, data, ctype, timeout=60)
            print('callback', st, body[:200], flush=True); return True
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code} {e.read()[:200]!r}'
            if 400 <= e.code < 500: break   # refused (wrong format / already handled): don't hammer
        except Exception as e:
            last = type(e).__name__ + ': ' + str(e)[:150]
        print('callback try', k + 1, 'failed:', last, flush=True); time.sleep(3 * (k + 1))
    gh('error', 'wa-voice callback failed', last); return False


def fail(cb, why):
    gh('error', 'wa-voice failed', why); print('FAIL', why, flush=True)
    if cb: post(cb, json.dumps({'status': 'failed', 'error': str(why)[:300]}).encode(), 'application/json')
    sys.exit(2)


_URL = re.compile(r'https?://\S+|www\.\S+|\S+@\S+\.\S+', re.I)
_EMOJI = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]')


def clean(t):
    t = _CTRL.sub('', str(t or ''))
    t = _URL.sub(' ', t); t = _EMOJI.sub(' ', t); t = re.sub('<[^>]{0,300}>', ' ', t)
    t = t.replace('&', ' اور ' if re.search('[\u0600-\u06ff]', t) else ' and ').replace('<', ' ').replace('>', ' ')
    t = re.sub('[\u2022|*_#~`\\[\\]{}\\\\^=+]+', ' ', t)
    return re.sub('\\s+', ' ', t).strip()


def probe(f):
    try:
        out = subprocess.run([FP, '-v', 'error', '-show_entries', 'format=format_name,duration:stream=codec_name,channels,sample_rate', '-of', 'json', f], capture_output=True, text=True, timeout=30).stdout
        j = json.loads(out or '{}'); s = (j.get('streams') or [{}])[0]; fm = j.get('format') or {}
        return {'format': fm.get('format_name', ''), 'dur': float(fm.get('duration') or 0), 'codec': s.get('codec_name', ''), 'ch': int(s.get('channels') or 0), 'rate': int(s.get('sample_rate') or 0)}
    except Exception as e:
        return {'error': str(e)[:120]}


def main():
    try:
        job = json.loads(base64.b64decode(os.environ.get('SPEC_B64', '')).decode('utf-8'))
    except Exception as e:
        print('bad job input', e); sys.exit(2)
    cb = job.get('callbackUrl', ''); tu = job.get('textUrl', '')
    if not host_ok(cb) or not host_ok(tu):
        print('refused: callback/text URL is not a Framo host', flush=True); sys.exit(2)
    if not KEY: fail(cb, 'RENDERER_KEY secret missing')
    try:
        _, body = http(tu, timeout=30); spec = json.loads(body)
    except Exception as e:
        fail(cb, 'text not read: ' + str(e)[:150])
    text = clean(spec.get('text', '')); voice = spec.get('voice') or 'ur-PK-AsadNeural'; rate = spec.get('rate') or '+10%'; pitch = spec.get('pitch') or '+2Hz'; volume = spec.get('volume') or '+10%'
    br = str(spec.get('bitrate') or '48k'); br = br if re.fullmatch(r'(3[2-9]|[4-9]\d|1[0-2]\d)k', br) else '48k'   # >= 32k (low bitrate sounds muddy)   # bufnames 29 Dec: more energy (was -4%, flat)
    if len(text) < 2: fail(cb, 'empty text')
    try:
        import edge_tts
    except Exception as e:
        fail(cb, 'edge-tts not installed: ' + str(e)[:100])
    tmp = tempfile.mkdtemp(); mp3 = os.path.join(tmp, 'v.mp3'); ogg = os.path.join(tmp, 'v.ogg'); last = ''
    for k in range(TRIES):
        try:
            async def go():
                await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume).save(mp3)
            asyncio.run(asyncio.wait_for(go(), timeout=35))
            if os.path.exists(mp3) and os.path.getsize(mp3) > 2000: break
            last = 'empty audio'
        except Exception as e:
            last = (type(e).__name__ + ': ' + str(e))[:150]
        print(f'edge try {k + 1} {voice}: {last}', flush=True); time.sleep(2 * (k + 1))
    else:
        fail(cb, 'edge-tts: ' + last)
    # WhatsApp voice-note bubble: OGG container + Opus, mono, 48 kHz (never MP3)
    try:
        enc = ['-c:a', 'libopus', '-b:a', br, '-ac', '1', '-ar', '48000', '-application', 'voip', '-f', 'ogg', ogg]
        try:
            subprocess.run([FF, '-v', 'error', '-y', '-i', mp3, '-vn', '-map_metadata', '-1', '-af', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11'] + enc, check=True, timeout=90)
        except Exception as e1:
            print('filtered encode failed, plain encode:', str(e1)[:120], flush=True)
            subprocess.run([FF, '-v', 'error', '-y', '-i', mp3, '-vn', '-map_metadata', '-1'] + enc, check=True, timeout=90)
    except Exception as e:
        fail(cb, 'ffmpeg opus: ' + str(e)[:150])
    p = probe(ogg); print('probe', p, flush=True)
    if not (p.get('codec') == 'opus' and 'ogg' in p.get('format', '') and p.get('ch') == 1 and p.get('rate') == 48000 and p.get('dur', 0) > 0.5):
        fail(cb, 'output is not OGG/Opus mono 48 kHz: ' + json.dumps(p))
    with open(ogg, 'rb') as f:
        data = f.read()
    if data[:4] != b'OggS' or b'OpusHead' not in data[:200]: fail(cb, 'not an Ogg/Opus file')
    print(f'OK {voice} {len(data)} bytes {p["dur"]:.1f} s', flush=True)
    if not post(cb, data, 'audio/ogg'): sys.exit(3)


if __name__ == '__main__':
    main()
