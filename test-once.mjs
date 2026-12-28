// 28 Dec 2026 test runner (test-render.yml): renders one Framo job's spec WITHOUT reporting back (no callback, no upload,
// no message to anyone). The spec is read with RENDERER_KEY and never printed. Output goes to out/ (run artifact).
//   TEST_MODE=tts    -> speak spec.voiceover.lines with lib/tts.py (+ a raw edge-tts probe per line), out/voice.wav
//   TEST_MODE=render -> full template render + voice-over, out/test.mp4, plus a per-second speech-level table
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
process.argv[2] = '--once-import';
const { renderFile } = await import('./server.mjs');
const KEY = process.env.RENDERER_KEY || ''; const ID = process.env.TEST_JOB || ''; const MODE = process.env.TEST_MODE || 'tts';
const note = (t, m) => console.log('::notice title=' + t + '::' + String(m).replace(/\n/g, ' ').slice(0, 900));
fs.mkdirSync('out', { recursive: true });
let base = '', spec = null;
for (const b of ['https://framoai.online', 'https://framo-app-bm7.pages.dev']) {
  try { const r = await fetch(b + '/api/render/spec?job=' + encodeURIComponent(ID), { headers: { authorization: 'Bearer ' + KEY }, signal: AbortSignal.timeout(30e3) });
    if (r.ok) { spec = (await r.json()).spec; base = b; break; } console.log('spec', b, 'HTTP', r.status); } catch (e) { console.log('spec', b, e.message); }
}
if (!spec) { console.log('::error title=test::spec not readable'); process.exit(1); }
let ov = {}; try { ov = process.env.TEST_OVERRIDE ? JSON.parse(Buffer.from(process.env.TEST_OVERRIDE, 'base64').toString('utf8')) : {}; } catch (e) { console.log('::error title=test::bad override ' + e.message); process.exit(1); }
const vo0 = spec.voiceover || {};
if (ov.voiceover) spec.voiceover = { ...vo0, ...ov.voiceover }; for (const k of Object.keys(ov)) if (k !== 'voiceover') spec[k] = ov[k];
// MF: one voice line per card (same rule as the worker after 28 Dec) when the override asks for it
if (ov.mfPerCard && spec.mf && Array.isArray(spec.mf.slides)) {
  const dd = spec.template === 'mf_compare' ? 7.0 : 6.5; let S = 0; const slots = [];
  for (const s of spec.mf.slides) { const d = Number(s.dur) || dd; slots.push({ at: S, end: S + d - 0.2 }); S += d; }
  spec.voiceover = { ...(spec.voiceover || {}), slots, lines: Array.isArray(ov.mfLines) && ov.mfLines.length === slots.length ? ov.mfLines : spec.mf.slides.map((s, i) => {
    const vals = (s.lines || []).map((l) => (Array.isArray(l) ? l.map((x) => (Array.isArray(x) ? x[0] : x)).join(' ') : String(l))).join(', ');
    return ((i === 0 ? (spec.mf.phone || '') + '. ' : '') + (s.title || '') + (vals ? ': ' + vals : '') + '.').replace(/\s+/g, ' ').trim(); }) };
  note('mf slides', spec.mf.slides.length + ' cards; voice lines ' + spec.voiceover.lines.length);
}
const vo = spec.voiceover || {};
note('test spec', `template ${spec.template}; voice ${vo.voiceName || '?'} rate ${vo.rate || '?'} pitch ${vo.pitch || '?'} lang ${vo.lang || '?'}; ${(vo.lines || []).length} lines, ${(vo.slots || []).length} slots`);
if (MODE === 'tts') {
  // raw probe: each line exactly as Framo sent it (no clean-up), to see what made edge-tts fail
  fs.writeFileSync('out/probe.py', `import asyncio, json, sys, unicodedata, edge_tts
cfg = json.load(open(sys.argv[1]))
async def one(t):
    c = edge_tts.Communicate(t, cfg['voiceName'], rate=cfg['rate'] or '+0%', pitch=cfg['pitch'] or '+0Hz')
    n = 0
    async for ch in c.stream():
        if ch.get('type') == 'audio': n += len(ch.get('data') or b'')
    return n
for i, t in enumerate(cfg['lines']):
    odd = sorted({'U+%04X %s' % (ord(ch), unicodedata.name(ch, '?')) for ch in t if unicodedata.category(ch) in ('Cf', 'Cc', 'Co', 'Cn')})
    try:
        n = asyncio.run(asyncio.wait_for(one(t), 40)); r = 'OK %d bytes' % n
    except Exception as e:
        r = 'FAIL %s: %s' % (type(e).__name__, str(e)[:200])
    print('::notice title=raw edge line %d::%d chars; special chars %s; %s' % (i + 1, len(t), odd or 'none', r), flush=True)
`);
  fs.writeFileSync('out/tts.json', JSON.stringify({ lines: vo.lines || [], lang: vo.lang || 'ur', voiceName: vo.voiceName || 'ur-PK-AsadNeural', rate: vo.rate || '', pitch: vo.pitch || '', piper: vo.piper || '' }));
  spawnSync('python3', ['out/probe.py', 'out/tts.json'], { stdio: 'inherit', timeout: 6 * 60e3 });
  const r = spawnSync('python3', ['templates/lib/tts.py', 'out/tts.json', 'out/voice.wav'], { stdio: ['ignore', 'pipe', 'inherit'], timeout: 7 * 60e3, encoding: 'utf8' });
  const so = String(r.stdout || ''); for (const l of so.split('\n')) if (l) console.log(l);
  const m = so.match(/TTS_OK engine=(\S+) voice=(\S+)/); note('VOICE USED', m ? m[1] + ' ' + m[2] : 'none (' + (so.match(/TTS_FAIL.*/) || ['?'])[0] + ')');
  fs.rmSync('out/tts.json', { force: true });   // lines stay out of the public artifact list? (artifacts need sign-in anyway)
  process.exit(0);
}
const extra = { assetUrl: base + '/api/render/asset?job=' + encodeURIComponent(ID), ttsUrl: base + '/api/render/tts?job=' + encodeURIComponent(ID), layoutUrl: base + '/api/render/layout?job=' + encodeURIComponent(ID) };
spec.previewOnly = false;
const out = path.resolve('out/test.mp4');
await renderFile(spec, out, () => {}, extra);
note('VOICE USED', extra.voiceNote || '(none recorded)');
const pr = spawnSync(process.env.FFPROBE || 'ffprobe', ['-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height', '-of', 'compact', out], { encoding: 'utf8' });
note('output', String(pr.stdout).trim().replace(/\n/g, ' | '));
// speech band (300-3400 Hz) level per second: voice shows as a clear rise over the music-only parts
const lv = spawnSync(process.env.FFMPEG || 'ffmpeg', ['-v', 'error', '-i', out, '-af', 'highpass=f=300,lowpass=f=3400,asetnsamples=n=48000,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=out/levels.txt', '-f', 'null', '-'], { encoding: 'utf8' });
const rms = (fs.existsSync('out/levels.txt') ? fs.readFileSync('out/levels.txt', 'utf8') : '').match(/RMS_level=(-?[\d.inf]+)/g) || [];
note('speech level per second (dB)', rms.map((x) => Math.round(parseFloat(x.split('=')[1]))).join(' '));
process.exit(0);
