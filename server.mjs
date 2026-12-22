// Framo reference renderer (Req #5(3)). Node 18+ and ffmpeg (with libass + libx264). No npm packages.
// Implements the Framo renderer HTTP contract:
//   POST /render        Authorization: Bearer RENDERER_KEY   body { jobId, callbackUrl, spec }  -> 202 { accepted: true }
//   GET  /jobs/:jobId   Authorization: Bearer RENDERER_KEY   -> { jobId, status, progress, resultUrl, error }
//   GET  /files/:jobId.mp4                                    -> the finished mp4 (public, unguessable 24-hex id)
// When a job changes it POSTs callbackUrl (Bearer RENDERER_KEY) with { jobId, status, progress, resultUrl, error }.
//
// Env: RENDERER_KEY (same value as in Framo), PORT (8787), RENDERER_PUBLIC_URL (https base where this server is reachable,
// e.g. a Cloudflare Tunnel / Render / Fly / VPS URL), FFMPEG (path, default "ffmpeg"), RENDERER_OUT_DIR (./out),
// RENDERER_FONTS_DIR (folder with .ttf fonts), RENDERER_SOUNDS_JSON (optional JSON file: { "<sound id>": "/path/file.m4a" }
// e.g. { "nf_news": ".../NF_news_bed.wav", "mb_fav3": ".../MB_fav3.m4a" } -- only real files you own; missing ids render silent).
//
// Quick local test without Framo:  node server.mjs --once spec.json out.mp4
import http from 'node:http';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const KEY = process.env.RENDERER_KEY || '';
const PORT = Number(process.env.PORT || 8787);
const PUBLIC = String(process.env.RENDERER_PUBLIC_URL || '').replace(/\/+$/, '');
const FFMPEG = process.env.FFMPEG || 'ffmpeg';
const OUT = path.resolve(process.env.RENDERER_OUT_DIR || './out');
const FONTS = process.env.RENDERER_FONTS_DIR || '';
let SOUNDS = {};
try { if (process.env.RENDERER_SOUNDS_JSON) SOUNDS = JSON.parse(fs.readFileSync(process.env.RENDERER_SOUNDS_JSON, 'utf8')); } catch (e) { console.error('sounds json:', e.message); }
fs.mkdirSync(OUT, { recursive: true });
const jobs = new Map();

const hex = (c, d) => (/^#[0-9a-f]{6}$/i.test(String(c || '')) ? String(c) : d);
const assColor = (c) => { const h = hex(c, '#ffffff').slice(1); return '&H00' + h.slice(4, 6) + h.slice(2, 4) + h.slice(0, 2); };
const assTime = (t) => { const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = (t % 60).toFixed(2).padStart(5, '0'); return `${h}:${String(m).padStart(2, '0')}:${s}`; };
const assText = (s) => String(s || '').replace(/[{}\\]/g, '').replace(/\r?\n/g, '\\N');

function buildAss(spec, W, H) {
  const font = (spec.design && spec.design.font) || 'Poppins';
  const fs_ = Math.round(W / 14);
  let t = 0; const lines = [];
  if (spec.title) lines.push(`Dialogue: 0,${assTime(0)},${assTime(Math.min(2.5, total(spec)))},Title,,0,0,0,,${assText(spec.title)}`);
  for (const sc of spec.scenes || []) { const d = Math.max(1, Number(sc.seconds) || 3); lines.push(`Dialogue: 0,${assTime(t)},${assTime(t + d)},Main,,0,0,0,,{\\fad(250,250)}${assText(sc.text)}`); t += d; }
  return `[Script Info]\nScriptType: v4.00+\nPlayResX: ${W}\nPlayResY: ${H}\nWrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n`
    + `Style: Main,${font},${fs_},${assColor(spec.design && spec.design.text)},&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3,2,5,80,80,80,1\n`
    + `Style: Title,${font},${Math.round(fs_ * 0.7)},${assColor(spec.design && spec.design.text)},&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3,2,8,60,60,160,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n${lines.join('\n')}\n`;
}
function total(spec) { return (spec.scenes || []).reduce((s, x) => s + Math.max(1, Number(x.seconds) || 3), 0) || 3; }

export function renderFile(spec, outFile, onProgress = () => {}) {
  return new Promise((resolve, reject) => {
    const [W, H] = String(spec.size || '1080x1920').split('x').map((n) => Math.max(240, Math.min(2160, Number(n) || 0)));
    const dur = total(spec); const ass = outFile.replace(/\.mp4$/, '.ass');
    fs.writeFileSync(ass, buildAss(spec, W || 1080, H || 1920));
    const bg = hex(spec.design && spec.design.bg, '#0b1020');
    const snd = spec.sound || {}; const vol = snd.volume != null ? Math.max(0, Math.min(1, Number(snd.volume))) : 0.6;
    const file = snd.mode !== 'mute' && snd.id && SOUNDS[snd.id] && fs.existsSync(SOUNDS[snd.id]) ? SOUNDS[snd.id] : null;
    const esc = (p) => p.replace(/\\/g, '/').replace(/:/g, '\\:').replace(/'/g, "\\'");
    const args = ['-y', '-nostdin', '-hide_banner', '-loglevel', 'error', '-progress', 'pipe:1', '-f', 'lavfi', '-i', `color=c=${bg}:s=${W}x${H}:r=${spec.fps || 30}:d=${dur}`];
    if (file) args.push('-stream_loop', '-1', '-i', file); else args.push('-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo');
    args.push('-vf', `subtitles='${esc(ass)}'` + (FONTS ? `:fontsdir='${esc(FONTS)}'` : ''), '-af', `volume=${file ? vol : 1},afade=t=out:st=${Math.max(0, dur - 1)}:d=1`,
      '-map', '0:v', '-map', '1:a', '-t', String(dur), '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', outFile);
    const p = spawn(FFMPEG, args); let errTxt = '';
    p.stdout.on('data', (b) => { const m = /out_time_ms=(\d+)/.exec(String(b)); if (m) onProgress(Math.min(99, Math.round((Number(m[1]) / 1e6 / dur) * 100))); });
    p.stderr.on('data', (b) => { errTxt += b; });
    p.on('error', reject);
    p.on('close', (code) => { try { fs.unlinkSync(ass); } catch (_) {} code === 0 ? resolve(outFile) : reject(new Error(errTxt.trim().slice(0, 300) || 'ffmpeg exit ' + code)); });
  });
}

async function notify(job) {
  const body = { jobId: job.jobId, status: job.status, progress: job.progress, resultUrl: job.resultUrl || undefined, error: job.error || undefined };
  if (!job.callbackUrl) return;
  for (let i = 0; i < 3; i++) {
    try { const r = await fetch(job.callbackUrl, { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + KEY }, body: JSON.stringify(body) }); if (r.ok) return; } catch (_) {}
    await new Promise((r) => setTimeout(r, 2000 * (i + 1)));
  }
}
async function runJob(job) {
  job.status = 'rendering'; job.progress = 1; notify(job);
  let last = 0;
  try {
    await renderFile(job.spec, path.join(OUT, job.jobId + '.mp4'), (p) => { job.progress = p; if (p - last >= 25) { last = p; notify(job); } });
    job.status = 'done'; job.progress = 100; job.resultUrl = PUBLIC + '/files/' + job.jobId + '.mp4';
  } catch (e) { job.status = 'failed'; job.error = String(e.message || e).slice(0, 200); }
  await notify(job);
}
const authed = (req) => KEY && (req.headers.authorization || '') === 'Bearer ' + KEY;
const send = (res, code, obj) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };

if (process.argv[2] === '--once') {
  const spec = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  renderFile(spec, path.resolve(process.argv[4] || 'out.mp4'), (p) => process.stdout.write('\r' + p + '%')).then((f) => console.log('\nok', f)).catch((e) => { console.error('\nfailed', e.message); process.exit(1); });
} else if (process.argv[2] !== '--once-import') {
  if (!KEY) { console.error('Set RENDERER_KEY'); process.exit(1); }
  http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    const f = /^\/files\/([a-f0-9]{24})\.mp4$/.exec(u.pathname);
    if (req.method === 'GET' && f) { const fp = path.join(OUT, f[1] + '.mp4'); if (!fs.existsSync(fp)) return send(res, 404, { error: 'not found' }); res.writeHead(200, { 'content-type': 'video/mp4' }); return fs.createReadStream(fp).pipe(res); }
    if (!authed(req)) return send(res, 401, { error: 'unauthorized' });
    const j = /^\/jobs\/([a-f0-9]{24})$/.exec(u.pathname);
    if (req.method === 'GET' && j) { const job = jobs.get(j[1]); return job ? send(res, 200, { jobId: job.jobId, status: job.status, progress: job.progress, resultUrl: job.resultUrl, error: job.error }) : send(res, 404, { error: 'unknown job' }); }
    if (req.method === 'POST' && u.pathname === '/render') {
      let raw = ''; req.on('data', (c) => { raw += c; if (raw.length > 1e6) req.destroy(); });
      req.on('end', () => {
        let b; try { b = JSON.parse(raw); } catch (_) { return send(res, 400, { error: 'bad json' }); }
        if (!/^[a-f0-9]{24}$/.test(String(b.jobId || '')) || !b.spec) return send(res, 400, { error: 'jobId and spec required' });
        if (jobs.has(b.jobId) && jobs.get(b.jobId).status !== 'failed') return send(res, 202, { accepted: true, duplicate: true });
        const job = { jobId: b.jobId, callbackUrl: b.callbackUrl, spec: b.spec, status: 'queued', progress: 0 };
        jobs.set(job.jobId, job); send(res, 202, { accepted: true }); runJob(job);
      });
      return;
    }
    send(res, 404, { error: 'not found' });
  }).listen(PORT, () => console.log('Framo renderer on :' + PORT));
}
