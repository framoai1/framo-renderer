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
const lum = (c) => { const h = hex(c, '#000000').slice(1); const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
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

// ---- v2 (22 Dec): colourful videos. Real image per scene (slow zoom), styled animated captions per kind
// (news / motivation / facts / mobile / promo), brand bar, voiceover (from Framo) and background music.
// Every outside fetch has a timeout and falls back (image -> colour gradient, voice -> music only), so a render never hangs.
const THEMES = {
  news:       { bg: '#0b1f4a', accent: '#d32f2f', box: '#f5c542', boxText: '#111111', music: 'nf_news', label: 'NEWS' },
  motivation: { bg: '#1a1033', accent: '#f59e0b', box: '#000000', boxText: '#ffffff', music: 'mf_sound2', label: '' },
  facts:      { bg: '#062e2e', accent: '#14b8a6', box: '#14b8a6', boxText: '#ffffff', music: 'mf_sound2', label: 'DID YOU KNOW' },
  mobile:     { bg: '#0f172a', accent: '#2563eb', box: '#2563eb', boxText: '#ffffff', music: 'mf_sound2', label: 'PRICE IN PAKISTAN' },
  promo:      { bg: '#111827', accent: '#7c3aed', box: '#7c3aed', boxText: '#ffffff', music: 'mf_sound2', label: '' },
};
const run = (args, ms = 240e3) => new Promise((resolve, reject) => {
  const p = spawn(FFMPEG, ['-y', '-nostdin', '-hide_banner', '-loglevel', 'error', ...args]); let e = '';
  const t = setTimeout(() => { try { p.kill('SIGKILL'); } catch (_) {} reject(new Error('ffmpeg timeout')); }, ms);
  p.stderr.on('data', (b) => { e += b; }); p.on('error', (x) => { clearTimeout(t); reject(x); });
  p.on('close', (c) => { clearTimeout(t); c === 0 ? resolve() : reject(new Error(e.trim().slice(-300) || 'ffmpeg exit ' + c)); });
});
async function fetchTo(url, file, ms, headers = {}) {
  try { const r = await fetch(url, { headers, signal: AbortSignal.timeout(ms) }); if (!r.ok) return false;
    const b = Buffer.from(await r.arrayBuffer()); if (b.length < 2000) return false; fs.writeFileSync(file, b); return true; } catch (_) { return false; }
}
function wavSeconds(file) { try { const b = fs.readFileSync(file); const rate = b.readUInt32LE(28); return rate ? (b.length - 44) / rate : 0; } catch (_) { return 0; } }
function wrapWords(s, n) { const w = String(s || '').split(/\s+/).filter(Boolean); const out = []; let line = ''; for (const x of w) { if ((line + ' ' + x).trim().length > n && line) { out.push(line); line = x; } else line = (line + ' ' + x).trim(); } if (line) out.push(line); return out.slice(0, 4).join('\\N'); }
function buildAss2(spec, W, H, th, times) {
  const font = (spec.design && spec.design.font) || 'Poppins SemiBold'; const fs_ = Math.round(W / 13);
  const c = (h) => assColor(h); const box = c(th.box), boxT = c(th.boxText), acc = c(th.accent);
  const st = [
    `Style: Cap,${font},${fs_},${boxT},&H000000FF,${box},&H00000000,1,0,0,0,100,100,0,0,3,${Math.round(fs_ * 0.28)},0,2,70,70,${Math.round(H * 0.2)},1`,
    `Style: Brand,${font},${Math.round(fs_ * 0.55)},&H00FFFFFF,&H000000FF,${acc},&H00000000,1,0,0,0,100,100,1,0,3,${Math.round(fs_ * 0.22)},0,8,40,40,${Math.round(H * 0.05)},1`,
    `Style: Tag,${font},${Math.round(fs_ * 0.45)},&H00FFFFFF,&H000000FF,${acc},&H00000000,1,0,0,0,100,100,2,0,3,${Math.round(fs_ * 0.18)},0,7,50,50,${Math.round(H * 0.12)},1`,
    `Style: End,${font},${Math.round(fs_ * 0.6)},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3,2,2,60,60,${Math.round(H * 0.08)},1`,
  ];
  const L = []; const T = times[times.length - 1][1];
  const brand = String(spec.brand || spec.title || '').slice(0, 30);
  if (brand) L.push(`Dialogue: 1,${assTime(0)},${assTime(T)},Brand,,0,0,0,,${assText(brand.toUpperCase())}`);
  if (th.label) L.push(`Dialogue: 1,${assTime(0.3)},${assTime(T)},Tag,,0,0,0,,{\\fad(300,0)}${th.label}`);
  (spec.scenes || []).forEach((s, i) => { const [a, b] = times[i];
    L.push(`Dialogue: 2,${assTime(a + 0.15)},${assTime(b)},Cap,,0,0,0,,{\\fad(200,150)\\fscx70\\fscy70\\t(0,250,\\fscx100\\fscy100)}${wrapWords(assText(s.text), 22)}`); });
  L.push(`Dialogue: 2,${assTime(Math.max(0, T - 2.2))},${assTime(T)},End,,0,0,0,,{\\fad(300,0)}Follow for more`);
  return `[Script Info]\nScriptType: v4.00+\nPlayResX: ${W}\nPlayResY: ${H}\nWrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n${st.join('\n')}\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n${L.join('\n')}\n`;
}
export async function renderFile(spec, outFile, onProgress = () => {}, extra = {}) {
  const [W0, H0] = String(spec.size || '1080x1920').split('x').map((n) => Math.max(240, Math.min(2160, Number(n) || 0)));
  const W = W0 || 1080, H = H0 || 1920, FPS = 30;
  const th = { ...(THEMES[spec.style] || THEMES.promo) };
  if (spec.design && hex(spec.design.bg, '') && lum(spec.design.bg) < 0.6) th.bg = spec.design.bg;
  if (spec.design && hex(spec.design.accent, '') && lum(spec.design.accent) < 0.6) th.accent = spec.design.accent; // light colours would hide the white brand text
  const tmp = outFile.replace(/\.mp4$/, '_tmp'); fs.mkdirSync(tmp, { recursive: true });
  const scenes = (spec.scenes || []).length ? spec.scenes : [{ text: spec.title || 'Framo', seconds: 4 }];
  // voiceover first: its length sets the pace
  let voice = null;
  if (spec.voice !== false && extra.ttsUrl) { const vf = path.join(tmp, 'voice.wav'); if (await fetchTo(extra.ttsUrl, vf, 240e3, { authorization: 'Bearer ' + KEY })) voice = vf; }
  let secs = scenes.map((s) => Math.max(2, Number(s.seconds) || 3)); let sum = secs.reduce((a, b) => a + b, 0);
  const want = Number(spec.seconds) || 0; if (want >= 5 && Math.abs(want - sum) > 1) { const k = want / sum; secs = secs.map((x) => x * k); sum = want; }
  const vlen = voice ? wavSeconds(voice) : 0; if (vlen > 1) { const k = (vlen + 1.5) / sum; secs = secs.map((x) => x * k); sum = secs.reduce((a, b) => a + b, 0); }
  const times = []; let t = 0; for (const s of secs) { times.push([t, t + s]); t += s; }
  // images (parallel), one per scene
  onProgress(5);
  const imgs = [];
  for (let i = 0; i < scenes.length; i++) {   // one at a time: the free image service refuses parallel calls
    const s = scenes[i]; const f = path.join(tmp, 'img' + i + '.jpg'); let ok = false;
    // long videos (owner 22 Dec: up to 10 min): at most 30 new pictures, then reuse them in turn so the render stays fast
    if (i >= 30 && imgs[i % 30]) { imgs.push(imgs[i % 30]); continue; }
    if (s.imageUrl) ok = await fetchTo(s.imageUrl, f, 30e3);
    const prompt = (s.imagePrompt || s.text || spec.topic || spec.title || 'abstract background') + ', ' + ({ news: 'news photo, photojournalism', mobile: 'smartphone product photo, studio lighting', motivation: 'cinematic inspiring scene', facts: 'vivid detailed illustration' }[spec.style] || 'cinematic') + ', vertical, no text, no watermark';
    for (let k = 0; !ok && k < 3; k++) {
      const u = 'https://image.pollinations.ai/prompt/' + encodeURIComponent(prompt.slice(0, 400)) + `?width=${W}&height=${Math.round(H * 1.08)}&nologo=true&seed=${1000 + i * 7 + k * 101}`;
      ok = await fetchTo(u, f, 40e3); if (!ok) await new Promise((r) => setTimeout(r, 2500));
    }
    imgs.push(ok ? f : (i > 0 && imgs[i - 1] ? imgs[i - 1] : null)); onProgress(5 + Math.round(30 * (i + 1) / scenes.length));
  }
  onProgress(35);
  // one clip per scene: image with slow zoom, darkened for readable text; or a colour gradient
  const clips = [];
  for (let i = 0; i < scenes.length; i++) {
    const d = secs[i], fr = Math.ceil(d * FPS), cf = path.join(tmp, 'c' + i + '.mp4');
    const look = `eq=brightness=-0.10:saturation=1.15,drawbox=x=0:y=ih*0.55:w=iw:h=ih*0.45:color=black@0.35:t=fill,format=yuv420p`;
    try {
      if (imgs[i]) await run(['-loop', '1', '-i', imgs[i], '-vf', `crop=iw:ih*0.92:0:0,scale=${W * 2}:${H * 2}:force_original_aspect_ratio=increase,crop=${W * 2}:${H * 2},zoompan=z='min(zoom+0.0009,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${fr}:s=${W}x${H}:fps=${FPS},${look}`, '-frames:v', String(fr), '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', cf]);
      else throw new Error('no image');
    } catch (_) {
      await run(['-f', 'lavfi', '-i', `gradients=s=${W}x${H}:c0=${th.bg}:c1=${th.accent}:x0=0:y0=0:x1=${W}:y1=${H}:d=${d}:r=${FPS}:speed=0.01`, '-frames:v', String(fr), '-vf', 'format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', cf])
        .catch(() => run(['-f', 'lavfi', '-i', `color=c=${th.bg}:s=${W}x${H}:r=${FPS}:d=${d}`, '-frames:v', String(fr), '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', cf]));
    }
    clips.push(cf); onProgress(35 + Math.round(40 * (i + 1) / scenes.length));
  }
  const list = path.join(tmp, 'list.txt'); fs.writeFileSync(list, clips.map((c) => `file '${path.resolve(c)}'`).join('\n'));
  const ass = path.join(tmp, 'subs.ass'); fs.writeFileSync(ass, buildAss2(spec, W, H, th, times));
  const esc = (p) => p.replace(/\\/g, '/').replace(/:/g, '\\:').replace(/'/g, "\\'");
  const snd = spec.sound || {}; const mid = (snd.mode !== 'mute' && snd.id && SOUNDS[snd.id]) ? snd.id : th.music;
  const music = snd.mode !== 'mute' && SOUNDS[mid] && fs.existsSync(SOUNDS[mid]) ? SOUNDS[mid] : null;
  const args = ['-f', 'concat', '-safe', '0', '-i', list];
  let af; const mv = voice ? 0.18 : (snd.volume != null ? Math.max(0, Math.min(1, Number(snd.volume))) : 0.6);
  if (music) args.push('-stream_loop', '-1', '-i', music); else args.push('-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo');
  if (voice) { args.push('-i', voice); af = `[1:a]volume=${music ? mv : 0},aformat=sample_rates=44100:channel_layouts=stereo[m];[2:a]adelay=400|400,aformat=sample_rates=44100:channel_layouts=stereo,volume=1.6[v];[m][v]amix=inputs=2:duration=first:dropout_transition=0,afade=t=out:st=${Math.max(0, sum - 1)}:d=1[a]`; }
  else af = `[1:a]volume=${music ? mv : 1},afade=t=out:st=${Math.max(0, sum - 1)}:d=1[a]`;
  args.push('-filter_complex', `[0:v]subtitles='${esc(ass)}'` + (FONTS ? `:fontsdir='${esc(FONTS)}'` : '') + `[vo];${af}`, '-map', '[vo]', '-map', '[a]', '-t', sum.toFixed(2),
    '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', outFile);
  await run(args, Math.max(300e3, sum * 4e3));
  onProgress(99);
  try { fs.rmSync(tmp, { recursive: true, force: true }); } catch (_) {}
  return outFile;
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
