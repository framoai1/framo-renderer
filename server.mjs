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
  // 26 Dec 22:52: no generic "Follow for more" end card (filler captions are never content)
  return `[Script Info]\nScriptType: v4.00+\nPlayResX: ${W}\nPlayResY: ${H}\nWrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n${st.join('\n')}\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n${L.join('\n')}\n`;
}

// ---- v3 (22 Dec owner): copy a design exactly + real copyright-free pictures/footage.
// Design mode: the design frame (from a Drive design video/image or a link) is the background plate, so logo, header,
// borders, footer and follow strip stay exactly as designed. Each scene's picture/clip goes inside the design's media box,
// the old headline area is painted over and the new headline is written there (Urdu in Noto Nastaliq).
const UA = { 'user-agent': 'FramoRenderer/1.0 (https://framo-app-bm7.pages.dev)' };
async function getJson(url, ms = 20e3, opt = {}) { try { const r = await fetch(url, { ...opt, headers: { ...UA, ...(opt.headers || {}) }, signal: AbortSignal.timeout(ms) }); return r.ok ? await r.json() : null; } catch (_) { return null; } }
const shortQ = (t) => String(t || '').replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter((w) => w.length > 2).slice(0, 6).join(' ');
async function commonsImage(q, file, W) {   // Wikimedia Commons: free-licence real photos (no key needed)
  const u = 'https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=6&prop=imageinfo&iiprop=url|size|mime&iiurlwidth=' + Math.min(1600, W * 1.3 | 0) + '&gsrsearch=' + encodeURIComponent(q + ' filetype:bitmap');
  const j = await getJson(u); const pages = Object.values((j && j.query && j.query.pages) || {}).sort((a, b) => (a.index || 0) - (b.index || 0));
  // 22 Dec: skip old paintings/portraits and files whose name shares no word with the topic (a portrait showed up in a cricket news video)
  const words = String(q || '').toLowerCase().split(/\s+/).filter((w) => w.length > 3);
  for (const p of pages) { const ii = (p.imageinfo || [])[0]; const tl = String(p.title || '').toLowerCase(); if (!ii || !/jpeg|png/.test(ii.mime || '') || (ii.width || 0) < 500) continue; if (/painting|portrait|engraving|lithograph|drawing|\(\d{4}\)/.test(tl) || (words.length && !words.some((w) => tl.includes(w)))) continue; if (await fetchTo(ii.thumburl || ii.url, file, 30e3, UA)) return true; }
  return false;
}
async function commonsClip(q, file) {   // Wikimedia Commons: free-licence real video clips
  const u = 'https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrnamespace=6&gsrlimit=5&prop=videoinfo&viprop=url|size|derivatives&gsrsearch=' + encodeURIComponent(q + ' filetype:video');
  const j = await getJson(u); const pages = Object.values((j && j.query && j.query.pages) || {}).sort((a, b) => (a.index || 0) - (b.index || 0));
  for (const p of pages) { const vi = (p.videoinfo || [])[0]; if (!vi) continue; const d = (vi.derivatives || []).filter((x) => (x.height || 0) >= 360 && (x.height || 0) <= 720).sort((a, b) => (b.height || 0) - (a.height || 0))[0];
    const src = (d && d.src) || ((vi.size || 0) < 40e6 ? vi.url : null); if (src && await fetchTo(src, file, 90e3, UA)) return true; }
  return false;
}
async function capture(args) {   // ffmpeg output to a buffer (via a temp file)
  const f = path.join(OUT, 'cap_' + Math.random().toString(36).slice(2) + '.bin'); try { await run([...args, f], 60e3); return fs.readFileSync(f); } catch (_) { return null; } finally { try { fs.rmSync(f); } catch (_) {} }
}
async function designPlate(spec, extra, tmp, W, H) {
  const ds = spec.designSource; if (!ds) return null;
  const src = path.join(tmp, 'design_src'); let ok = false;
  if (ds.drive && extra.assetUrl) ok = await fetchTo(extra.assetUrl, src, 180e3, { authorization: 'Bearer ' + KEY });
  else if (ds.url && /youtu\.?be/.test(ds.url)) { try { await new Promise((res, rej) => { const p = spawn('yt-dlp', ['-f', 'mp4[height<=1080]/best[height<=1080]', '-o', src, '--no-playlist', '--max-filesize', '80M', ds.url]); const t = setTimeout(() => { try { p.kill('SIGKILL'); } catch (_) {} rej(new Error('yt-dlp timeout')); }, 120e3); p.on('close', (c) => { clearTimeout(t); c === 0 ? res() : rej(new Error('yt-dlp ' + c)); }); p.on('error', (e) => { clearTimeout(t); rej(e); }); }); ok = fs.existsSync(src); } catch (e) { console.log('design link:', e.message); } }
  else if (ds.url) ok = await fetchTo(ds.url, src, 120e3);
  if (!ok) return null;
  const plate = path.join(tmp, 'plate.png'); const small = path.join(tmp, 'plate_small.jpg');
  const vf = `scale=${W}:${H}:force_original_aspect_ratio=increase,crop=${W}:${H}`;
  let made = false;
  for (const ss of ['3', '1.5', '0']) { try { await run(['-ss', ss, '-i', src, '-frames:v', '1', '-vf', vf, plate], 60e3); made = fs.existsSync(plate); if (made) break; } catch (_) {} }
  if (!made) return null;
  await run(['-i', plate, '-vf', 'scale=540:960', '-q:v', '4', small], 30e3).catch(() => {});
  let L = null;
  if (spec.layout && typeof spec.layout === 'object') L = spec.layout;
  else if (extra.layoutUrl && fs.existsSync(small)) L = await getJson(extra.layoutUrl, 90e3, { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer ' + KEY }, body: JSON.stringify({ image: fs.readFileSync(small).toString('base64') }) });
  const lay = { mediaBox: (L && L.mediaBox) || [0.08, 0.08, 0.84, 0.38], textBox: (L && L.textBox) || [0.05, 0.52, 0.9, 0.2], boxColor: (L && L.boxColor) || '#f5c542', boxTextColor: (L && L.boxTextColor) || '#111111', textColor: (L && L.textColor) || '#ffffff', borderColor: (L && L.borderColor) || '', textAreaColor: (L && L.textAreaColor) || '' };
  if (!lay.textAreaColor) {   // sample the plate just left of the headline area
    const [tx, ty, , th] = lay.textBox; const b = await capture(['-i', plate, '-vf', `crop=1:1:${Math.max(0, Math.round(tx * W) - 4)}:${Math.round((ty + th / 2) * H)}`, '-f', 'rawvideo', '-pix_fmt', 'rgb24']);
    lay.textAreaColor = b && b.length >= 3 ? '#' + [...b.slice(0, 3)].map((x) => x.toString(16).padStart(2, '0')).join('') : '#0b1f4a';
  }
  console.log('design layout', JSON.stringify(lay));
  return { plate, lay };
}

// ---- Hissa 6 (E5+E11), 22 Dec. Mobile Frame "Price In Pakistan" card: spec.priceCard = { price: 'Rs. 54,999', label? }.
// Logo hiding on real news clips: spec.scenes[i].hideLogo = 'tl'|'tr'|'bl'|'br'|'all' covers that corner of the media box
// with a soft blur (the clip keeps its full picture, only the corner the channel logo sits in is blurred).
// The card is drawn with a box (drawbox) plus ASS text, so it works on ffmpeg builds without drawtext.
function priceCardFilter(card, W, H) {
  if (!card || !card.price) return '';
  const y = Math.round(H * 0.80);
  return `,drawbox=x=${Math.round(W * 0.08)}:y=${y}:w=${Math.round(W * 0.84)}:h=${Math.round(H * 0.11)}:color=black@0.72:t=fill`;
}
function priceCardAss(card, W, H, end, font = 'Poppins SemiBold') {
  if (!card || !card.price) return '';
  const clean = (t) => String(t || '').replace(/[{}\\]/g, '').replace(/\n/g, ' ');
  const t = (x) => { const h = Math.floor(x / 3600), m = Math.floor(x / 60) % 60, s2 = (x % 60).toFixed(2).padStart(5, '0'); return `${h}:${String(m).padStart(2, '0')}:${s2}`; };
  const y1 = Math.round(H * 0.80 + H * 0.035), y2 = Math.round(H * 0.80 + H * 0.083);
  return `Dialogue: 5,${t(0)},${t(end)},Main,,0,0,0,,{\\an5\\pos(${Math.round(W / 2)},${y1})\\fn${font}\\fs${Math.round(W / 26)}\\c&HFFFFFF&\\bord0\\shad0}${clean(card.label || 'Price In Pakistan')}\n`
    + `Dialogue: 5,${t(0)},${t(end)},Main,,0,0,0,,{\\an5\\pos(${Math.round(W / 2)},${y2})\\fn${font}\\fs${Math.round(W / 15)}\\c&H42C5F5&\\bord0\\shad0}${clean(card.price)}\n`;
}
function logoCoverFilter(corner, MW, MH, inLabel = 'm', outLabel = 'm2') {
  const c = String(corner || '').toLowerCase(); if (!c) return '';
  const bw = Math.round(MW * 0.26), bh = Math.round(MH * 0.16);
  const boxes = c === 'all' ? ['tl', 'tr', 'bl', 'br'] : [c];
  const pos = { tl: [0, 0], tr: [MW - bw, 0], bl: [0, MH - bh], br: [MW - bw, MH - bh] };
  let f = `;[${inLabel}]split=${boxes.length + 1}[b0]` + boxes.map((_, k) => `[c${k}]`).join('');
  let cur = 'b0';
  boxes.forEach((b, k) => { const [x, y] = pos[b] || pos.br; f += `;[c${k}]crop=${bw}:${bh}:${x}:${y},boxblur=18:2[bl${k}];[${cur}][bl${k}]overlay=${x}:${y}[o${k}]`; cur = 'o' + k; });
  return f + `;[${cur}]null[${outLabel}]`;
}
function buildAssDesign(spec, W, H, lay, times) {
  const ur = spec.lang === 'ur'; const font = ur ? 'Noto Nastaliq Urdu' : ((spec.design && spec.design.font) || 'Poppins SemiBold');
  const [tx, ty, tw, th] = lay.textBox; const cx = Math.round((tx + tw / 2) * W), cy = Math.round((ty + th / 2) * H);
  const fs_ = Math.round(Math.min(W / (ur ? 12 : 14), th * H / 2.6));
  const box = lay.boxColor ? assColor(lay.boxColor) : '&H00000000'; const txt = assColor(lay.boxColor ? lay.boxTextColor : lay.textColor);
  const st = `Style: Cap,${font},${fs_},${txt},&H000000FF,${box},&H00000000,1,0,0,0,100,100,0,0,${lay.boxColor ? 3 : 1},${lay.boxColor ? Math.round(fs_ * 0.22) : 3},0,5,40,40,40,1`;
  const per = Math.max(10, Math.round((tw * W) / (fs_ * (ur ? 0.45 : 0.55))));
  const L = (spec.scenes || []).map((s, i) => { const [a, b] = times[i]; return `Dialogue: 2,${assTime(a + 0.1)},${assTime(b)},Cap,,0,0,0,,{\\pos(${cx},${cy})\\fad(150,120)}${wrapWords(assText(s.text), per)}`; });
  return `[Script Info]\nScriptType: v4.00+\nPlayResX: ${W}\nPlayResY: ${H}\nWrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n${st}\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n${L.join('\n')}\n`;
}

// ---- v4 (26 Dec owner: "Framo abi tak video design sahi tarh sy nahi kr raha"). Exact brand templates.
// spec.template picks one of the owner's approved FINAL designs; each lives in templates/<name>/ as the kit's own
// builder (python3 + ffmpeg, Chrome for the MV/WL/FL/MB sheet) with the kit's own pictures, fonts and sounds:
//   nf_reel     Nation Frame reel, 1080x1920, 30 s (NF Reel Final Design Kit 23 Dec + nfkit18 border)
//   mf_review   Mobile Frame review, 1080x1920 (review final design kit 24 Dec)
//   mf_compare  Mobile Frame comparison, 1080x1920 (18 Dec Moto Fix comparison design, as built 26 Dec)
//   brand_image MV / WL / FL / MB image video, 1080x1350, 27 s (FINAL Design Kits Dec 25/26)
// The old free-form path below stays for every other request.
const TEMPLATE_DIR = path.join(path.dirname(new URL(import.meta.url).pathname), 'templates');
// 28 Dec 2026 (owner): the voice-over is spoken HERE: edge-tts (ur-PK-AsadNeural / English voice) with retries ->
// offline Piper ur_PK-fasih-medium -> the old recording from Framo (spec.voiceover.url, Gemini, only when sent) ->
// no voice (the video still goes out and Framo tells the owner). extra.voiceNote says which one was used.
export async function voiceFile(spec, tmp, extra) {
  const vo = spec.voiceover || {}; const notes = [];
  if (Array.isArray(vo.lines) && vo.lines.some((l) => String(l || '').trim())) {
    const cfgF = path.join(tmp, 'tts.json'); const wav = path.join(tmp, 'voice_tts.wav');
    fs.writeFileSync(cfgF, JSON.stringify({ lines: vo.lines, lang: vo.lang || 'ur', voiceName: vo.voiceName || '', rate: vo.rate || '', pitch: vo.pitch || '', piper: vo.piper || '' }));
    try {
      const out = await runCmd('python3', [path.join(TEMPLATE_DIR, 'lib', 'tts.py'), cfgF, wav], 6 * 60e3, { FFPROBE: process.env.FFPROBE || 'ffprobe' });
      const m = String(out).match(/TTS_OK engine=(\S+) voice=(\S+)/);
      const ew = String(out).match(/\(edge-tts: ([^\n]*)\)\s*$/m);   // 28 Dec: why edge-tts was not used (sent back to Framo + kept in the log)
      console.log('tts:', String(out).split('\n').filter((l) => /TTS_|edge try/.test(l)).join(' | ').slice(0, 600));
      if (fs.existsSync(wav) && fs.statSync(wav).size > 4000) { extra.voiceNote = ((m ? m[1] + ' ' + m[2] : 'edge-tts') + (ew ? ' (edge: ' + ew[1].slice(0, 100) + ')' : '')).slice(0, 160); return wav; }
      notes.push('speech file empty');
    } catch (e) { notes.push(String(e.message || e).replace(/^TTS_FAIL\s*/, '').slice(0, 200)); }
  }
  if (vo.url) {
    const vf = path.join(tmp, 'voice.wav');
    if (await fetchInput(vo.url, vf, extra)) { extra.voiceNote = 'gemini-backup'; return vf; }
    notes.push('backup recording did not download');
  }
  extra.voiceNote = ('none: ' + (notes.join('; ') || 'no narration')).slice(0, 160);
  console.log('voice-over skipped:', extra.voiceNote);
  return null;
}
const TEMPLATES = ['nf_reel', 'mf_review', 'mf_compare', 'brand_image', 'custom'];   // 27 Dec: custom = any design the user describes
const runCmd = (cmd, args, ms, env = {}) => new Promise((resolve, reject) => {
  const p = spawn(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, FFMPEG, ...env } }); let out = '', err = '';
  const t = setTimeout(() => { try { p.kill('SIGKILL'); } catch (_) {} reject(new Error(cmd + ' timeout')); }, ms);
  p.stdout.on('data', (b) => { out += b; }); p.stderr.on('data', (b) => { err += b; }); p.on('error', (x) => { clearTimeout(t); reject(x); });
  p.on('close', (c) => { clearTimeout(t); for (const l of String(out).split('\n')) if (/^::(notice|warning|error) /.test(l)) console.log(l);   // 28 Dec voicefix: GitHub annotations from tts.py reach the run page
    console.log(String(out).slice(-400)); c === 0 ? resolve(out) : reject(new Error((String(err).trim().split('\n').filter((l) => !/fontconfig/i.test(l)).slice(-3).join(' | ') || cmd + ' exit ' + c).slice(-300))); });
});
// download one input; Framo's own /api/render/* links get the renderer key
async function fetchInput(url, file, extra, ms = 120e3) {
  if (!url) return false;
  const own = [extra.assetUrl, extra.ttsUrl, extra.uploadUrl].filter(Boolean).some((u) => { try { return new URL(u).host === new URL(url).host; } catch (_) { return false; } });
  return fetchTo(url, file, ms, own ? { authorization: 'Bearer ' + KEY, ...UA } : UA);
}
async function ytdlp(q, file, maxSec = 600) {   // a real news video by search (YouTube may refuse runners; then Commons)
  return new Promise((res) => {
    // 27 Dec: other YouTube player clients first (runners often get the 'confirm you are not a bot' page on the default one)
    const p = spawn('yt-dlp', ['-f', 'bv*[height<=720][ext=mp4]/b[height<=720]', '--no-playlist', '--max-filesize', '60M', '--match-filter', `duration < ${maxSec}`, '--extractor-args', 'youtube:player_client=web_safari,mweb,tv', '--socket-timeout', '20', '-o', file, '--', 'ytsearch3:' + q]);
    const t = setTimeout(() => { try { p.kill('SIGKILL'); } catch (_) {} res(false); }, 150e3);
    p.on('close', () => { clearTimeout(t); res(fs.existsSync(file)); }); p.on('error', () => { clearTimeout(t); res(false); });
  });
}
// bufnames 29 Dec (owner: "real related news video from ANY platform, muted, logos cropped, inside the red border").
// Why it failed: one bare 'ytsearch3:' with web_safari/mweb/tv clients from a GitHub runner IP -> YouTube's "Sign in to
// confirm you're not a bot" page; then Wikimedia Commons (almost no news footage) -> pictures. Now: (1) the Worker's
// ranked candidates (YouTube videos of Pakistani news channels found by search on the Worker, Dailymotion, the source
// sites' og:video mp4/HLS), each tried with several yt-dlp player clients (android, ios, tv, tv_embedded, mweb, web_safari)
// and retries, only a 10-30 s section is downloaded; (2) YouTube search with channel-scoped queries, same clients;
// (3) Commons; (4) stock clips; pictures last. Every failure is logged (CLIP_TRIED) and sent back as clipLog.
const YT_CLIENTS = ['android,ios,tv', 'tv_embedded,mweb', 'web_safari,web_creator', ''];
// chunk13 31 Dec: render #93 tried 8 YouTube candidates x 4 player clients + 4 YouTube searches, every one "Sign in to confirm
// you're not a bot" (runner IP). After the FIRST such refusal YouTube is skipped for the rest of the job (unless cookies are set),
// the other sources go first, and up to spec.clipWant clips (10 s each) are collected so the box has several real shots.
const YT_COOKIES = process.env.YT_COOKIES_FILE && fs.existsSync(process.env.YT_COOKIES_FILE) ? process.env.YT_COOKIES_FILE : '';
const YT_BOT_RE = /not a bot|sign in to confirm|cookies-from-browser|HTTP Error 429/i;
let ytBlocked = false;
function ytdlpOnce(url, file, { client = '', sect = '', ms = 120e3 } = {}) {
  return new Promise((res) => {
    const args = ['-f', 'bv*[height<=720][ext=mp4]/bv*[height<=720]/b[height<=720]/b', '--no-playlist', '--max-filesize', '150M', '--retries', '3', '--fragment-retries', '3', '--extractor-retries', '2', '--socket-timeout', '20', '--force-ipv4', '--no-warnings', '--no-part'];
    if (client) args.push('--extractor-args', 'youtube:player_client=' + client);
    if (YT_COOKIES && /youtu|ytsearch/.test(url)) args.push('--cookies', YT_COOKIES);   // chunk13: optional repo secret YT_COOKIES
    if (sect) args.push('--download-sections', sect);
    args.push('-o', file, '--', url);
    let err = ''; const p = spawn('yt-dlp', args); p.stderr.on('data', (b) => { err += b; });
    const t = setTimeout(() => { try { p.kill('SIGKILL'); } catch (_) {} res({ ok: false, err: 'timeout' }); }, ms);
    p.on('close', () => { clearTimeout(t); const ok = fs.existsSync(file) && fs.statSync(file).size > 20000; res({ ok, err: ok ? '' : (err.match(/ERROR:[^\n]*/) || [err.trim().split('\n').pop() || 'no file'])[0].slice(0, 140) }); });
    p.on('error', (x) => { clearTimeout(t); res({ ok: false, err: 'yt-dlp missing: ' + x.message }); });
  });
}
const clipWindow = (dur) => { const d = Number(dur) || 0; if (!d) return { s: 8, e: 36 }; const s = Math.min(Math.max(3, Math.round(d * 0.15)), Math.max(0, d - 22)); return { s, e: Math.min(d, s + 28) }; };
// muted, a 10-30 s piece, edges cropped (channel logos sit in the corners, tickers at the bottom)
async function clipPrep(src, out, { start = 0, len = 28 } = {}) {
  try { await run(['-y', '-ss', String(start), '-i', src, '-t', String(len), '-an', '-vf', 'crop=trunc(iw*0.86/2)*2:trunc(ih*0.76/2)*2:trunc(iw*0.07/2)*2:trunc(ih*0.08/2)*2,scale=-2:720,fps=30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', out], 120e3); return fs.existsSync(out) && fs.statSync(out).size > 20000; } catch (_) { return false; }
}
async function clipFromUrl(c, tmp, i, tried, len = 28) {
  const url = c.url || c; const tag = (c.source || 'link') + (c.channel ? ' (' + c.channel + ')' : '');
  const w = clipWindow(c.dur); const raw = path.join(tmp, 'cand' + i + '.mp4'); const out = path.join(tmp, 'candc' + i + '.mp4');
  if (/youtu\.?be/.test(url) && ytBlocked && !YT_COOKIES) { tried.push(tag + ': skipped (YouTube refused this runner)'); return null; }
  if ((/\.(mp4|webm|mov|ogv)(\?|$)/i.test(url) || /^(commons|pexels|pixabay)$/.test(c.source || '')) && !/youtu|dailymotion|facebook|x\.com|twitter/.test(url)) {
    if (await fetchTo(url, raw, 90e3, UA) && await clipPrep(raw, out, { start: Math.min(w.s, 5), len })) return out;
    tried.push(tag + ': direct mp4 download failed'); return null;
  }
  if (/\.m3u8(\?|$)/i.test(url)) {
    try { await run(['-y', '-i', url, '-t', '40', '-c', 'copy', raw], 120e3); } catch (_) {}
    if (fs.existsSync(raw) && await clipPrep(raw, out, { start: 4, len: 28 })) return out;
    tried.push(tag + ': HLS stream failed'); return null;
  }
  const yt = /youtu\.?be/.test(url); let last = '';
  for (const client of (yt ? YT_CLIENTS : [''])) {
    try { fs.rmSync(raw, { force: true }); } catch (_) {}
    const r = await ytdlpOnce(url, raw, { client, sect: '*' + w.s + '-' + Math.min(w.e, w.s + Math.max(len + 4, 14)) });
    if (r.ok && await clipPrep(raw, out, { start: 0, len })) return out;
    last = (client ? client + ': ' : '') + (r.err || 'cut failed');
    if (yt && YT_BOT_RE.test(r.err || '') && !YT_COOKIES) { ytBlocked = true; break; }
    if (/not available|private|removed|copyright/i.test(r.err || '')) break;
  }
  tried.push(tag + ' ' + String(url).slice(0, 60) + ': ' + last); return null;
}
async function ytSearchClip(q, tmp, i, tried) {   // search on the runner (the Worker's candidates come first)
  if (ytBlocked && !YT_COOKIES) return null;
  for (const client of YT_CLIENTS.slice(0, 3)) {
    const raw = path.join(tmp, 'ys' + i + '.mp4'); try { fs.rmSync(raw, { force: true }); } catch (_) {}
    const r = await ytdlpOnce('ytsearch4:' + q, raw, { client, sect: '*8-36', ms: 150e3 });
    if (r.ok) { const out = path.join(tmp, 'ysc' + i + '.mp4'); if (await clipPrep(raw, out)) return out; }
    if (YT_BOT_RE.test(r.err || '') && !YT_COOKIES) { ytBlocked = true; tried.push('youtube search "' + q + '": ' + r.err); return null; }
    if (client === YT_CLIENTS[2]) tried.push('youtube search "' + q + '": ' + (r.err || 'cut failed'));
  }
  return null;
}
// 27 Dec (render #19): phone pictures. Browser User-Agent (+ Referer for GSMArena / WhatMobile, which refuse bare bots),
// a nationframe.site /media/ link also tried as the full Wix original, the file must really be an image (PNG/JPEG/WEBP/GIF
// bytes), and the next link in the list is tried when one fails.
const IMG_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36';
function imgHeaders(u) { let h = ''; try { h = new URL(u).host; } catch (_) {} return { 'user-agent': IMG_UA, accept: 'image/avif,image/webp,image/png,image/jpeg,*/*', ...(/gsmarena\.com$/.test(h) ? { referer: 'https://www.gsmarena.com/' } : /whatmobile\.com\.pk$/.test(h) ? { referer: 'https://www.whatmobile.com.pk/' } : /nationframe\.site$|wixstatic\.com$/.test(h) ? { referer: 'https://nationframe.site/' } : {}) }; }
const isImageBytes = (b) => b && b.length > 1000 && ((b[0] === 0x89 && b[1] === 0x50) || (b[0] === 0xff && b[1] === 0xd8) || (b.slice(0, 4).toString() === 'RIFF' && b.slice(8, 12).toString() === 'WEBP') || b.slice(0, 3).toString() === 'GIF');
function imageVariants(u) {
  const s = String(u || '').trim(); if (!s) return [];
  const m = s.match(/(?:^|nationframe\.site|wixstatic\.com)\/media\/([^\/?#"\s]+)/i);
  const abs = /^https?:\/\//.test(s) ? s : /^\/media\//.test(s) ? 'https://nationframe.site' + s : '';
  return [...new Set([abs, ...(m ? ['https://nationframe.site/media/' + m[1], 'https://static.wixstatic.com/media/' + m[1]] : [])].filter(Boolean))];
}
async function firstImage(urls, file, extra = {}, ms = 45e3) {
  const tried = [];
  for (const u of [...new Set(urls.flatMap(imageVariants))].slice(0, 8)) {
    try {
      const own = [extra.assetUrl, extra.ttsUrl, extra.uploadUrl].filter(Boolean).some((x) => { try { return new URL(x).host === new URL(u).host; } catch (_) { return false; } });
      const r = await fetch(u, { headers: own ? { ...imgHeaders(u), authorization: 'Bearer ' + KEY } : imgHeaders(u), signal: AbortSignal.timeout(ms) });
      if (!r.ok) { tried.push(u.slice(0, 90) + ' HTTP ' + r.status); continue; }
      const b = Buffer.from(await r.arrayBuffer());
      if (!isImageBytes(b)) { tried.push(u.slice(0, 90) + ' not an image (' + (r.headers.get('content-type') || '?') + ', ' + b.length + ' bytes)'); continue; }
      fs.writeFileSync(file, b); return { file, url: u, tried };
    } catch (e) { tried.push(u.slice(0, 90) + ' ' + String(e && e.message || e).slice(0, 40)); }
  }
  return { file: null, url: '', tried };
}
export async function brandPhoto(spec, tmp, extra = {}) {
  const pid = String(spec.photoId || '').replace(/\D/g, '');
  if (pid === '3760694' || /3760694/.test(String(spec.photoUrl || ''))) return { ok: false, error: 'kit sample photo refused (no topic photo)' };
  // 27 Dec photofix: spec.photoUrl is Framo's own copy (/api/render/asset?photo=1, RENDERER_KEY); spec.photoUrls = direct fallbacks
  if (spec.photoUrl) { const g = await firstImage([spec.photoUrl, ...(Array.isArray(spec.photoUrls) ? spec.photoUrls : [])].filter(Boolean), path.join(path.resolve(tmp), 'photo.img'), extra);
    if (g.file) return { ok: true, file: g.file }; if (pid) return { ok: true, file: null };   // Pexels id: the sheet loads it itself
    return { ok: false, error: 'topic photo did not download (' + g.tried.join(' | ').slice(0, 200) + ')' }; }
  if (pid) return { ok: true, file: null };
  if (spec.requirePhoto) return { ok: false, error: 'no topic photo in the spec' };
  return { ok: true, file: null };   // old specs (before 27 Dec) keep the old behaviour
}
// 28 Dec mfzoom (owner: the phone must fill its box and stay sharp): every candidate picture is downloaded and the
// one with the MOST pixels is used (was: the first that downloaded, often a 160x212 thumbnail that blurred when enlarged).
async function imgDims(f) {
  try { const o = await new Promise((res) => { const p = spawn(process.env.FFPROBE || 'ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f], { stdio: ['ignore', 'pipe', 'ignore'] }); let o = ''; p.stdout.on('data', (d) => { o += d; }); p.on('close', () => res(o)); p.on('error', () => res('')); });
    const [w, h] = String(o).trim().split(',').map(Number); return w > 0 && h > 0 ? { w, h } : null; } catch (_) { return null; }
}
async function bestImage(urls, file, extra = {}) {
  const list = [...new Set(urls.filter(Boolean))].slice(0, 6); const tried = []; let best = null;
  for (const [i, u] of list.entries()) {
    const g = await firstImage([u], file + '.c' + i, extra, 30e3); tried.push(...g.tried); if (!g.file) continue;
    const d = await imgDims(g.file); console.log('PHONE_CANDIDATE', d ? d.w + 'x' + d.h : '?', g.url.slice(0, 120));
    if (d && (!best || d.w * d.h > best.d.w * best.d.h)) best = { d, url: g.url, f: g.file };
    else if (!best) best = { d: d || { w: 0, h: 0 }, url: g.url, f: g.file };
  }
  if (!best) return { file: null, url: '', tried };
  fs.copyFileSync(best.f, file); console.log('PHONE_IMAGE_BEST', best.d.w + 'x' + best.d.h, best.url.slice(0, 120)); return { file, url: best.url + ' (' + best.d.w + 'x' + best.d.h + ')', tried };
}
export async function phoneImages(spec, tmp, extra = {}) {
  const f = await bestImage([spec.frontUrl, ...(spec.frontUrls || [])].filter(Boolean), path.join(path.resolve(tmp), 'front.img'), extra);
  const b = spec.backUrl ? await firstImage([spec.backUrl], path.join(path.resolve(tmp), 'back.img'), extra) : { file: null, tried: [] };
  return { front: f.file, back: b.file, used: [f.url, b.file ? 'back ok' : ''].filter(Boolean).join(' + '), tried: [...f.tried, ...b.tried] };
}
async function renderTemplate(spec, outFile, onProgress, extra) {
  // 27 Dec render #19: absolute folder (run-once passes 'out/<id>.mp4'; build.py chdirs, so relative input paths were lost)
  const T = spec.template; const tmp = path.resolve(outFile.replace(/\.mp4$/, '_in')); fs.mkdirSync(tmp, { recursive: true });
  const job = { ...spec }; const extraEnv = {}; const dl = async (u, name) => { const f = path.join(tmp, name); return (await fetchInput(u, f, extra)) ? f : null; };
  onProgress(5);
  if (T === 'nf_reel') {
    job.clipFiles = [];
    for (const [i, c] of (spec.clips || []).slice(0, 4).entries()) { const f = await dl(c.url || c, 'clip' + i + '.mp4'); if (f) job.clipFiles.push(f); }
    if (Array.isArray(spec.clipSegs)) job.clipSegs = spec.clipSegs;
    else if ((spec.clips || []).some((c) => c && c.start != null)) {   // per-clip cut points given with the clips
      job.clipSegs = (spec.clips || []).map((c, i) => (c && c.start != null ? { file: i, start: c.start, end: c.end, crop: c.crop } : null)).filter(Boolean);
    }
    // 27 Dec (render #16 showed one grey still photo): moving footage first, from every query the worker gave
    // (AI query, the English source headline, the topic words), YouTube then Wikimedia Commons; then free stock clips
    // the worker found (Pexels videos, related scenes, never a logo); only then 2-3 photos with Ken Burns moves.
    const qs = [...new Set([spec.clipQuery, ...(spec.clipQueries || [])].map((q) => String(q || '').trim()).filter(Boolean))].slice(0, 6);
    const tried = []; job.clipTried = tried;
    const want = Math.max(1, Math.min(3, Number(spec.clipWant) || 1)); const clen = Math.max(6, Math.min(28, Number(spec.clipLen) || 28));
    ytBlocked = false; const tEnd = Date.now() + 7 * 60e3; const done = () => job.clipFiles.length >= want || Date.now() > tEnd; const used = [];
    // event footage first, then related; inside a tier the sources this runner can download come before YouTube
    const tierW = { event: 0, related: 1, stock: 2 }; const ytLast = (c) => (/youtu/.test(String(c.url || '')) && !YT_COOKIES ? 1 : 0);
    const cands = (spec.clipCandidates || []).slice(0, 14).map((c, k) => ({ c, k })).sort((x, y) => ((tierW[x.c.tier] ?? 1) - (tierW[y.c.tier] ?? 1)) || (ytLast(x.c) - ytLast(y.c)) || (x.k - y.k)).map((x) => x.c);
    for (const [i, c] of cands.entries()) { if (done()) break; const f = await clipFromUrl(c, tmp, i, tried, clen); if (f) { job.clipFiles.push(f); used.push(c); } }
    if (used.length) { job.clipSource = used.map((c) => (c.source || 'video') + (c.channel ? ' ' + c.channel : '') + ': ' + String(c.title || c.url || '').slice(0, 60)).join(' + '); extra.clipSource = job.clipSource.slice(0, 160); extra.clipTier = used.some((c) => c.tier === 'event' || !c.tier) ? 'event' : used.some((c) => c.tier === 'related') ? 'related' : 'stock'; }
    for (const [i, q] of qs.slice(0, 3).entries()) { if (job.clipFiles.length || ytBlocked) break; const f = await ytSearchClip(q, tmp, i, tried); if (f) { job.clipFiles.push(f); job.clipSource = 'youtube search: ' + q; extra.clipSource = job.clipSource; extra.clipTier = 'event'; } }
    for (const [i, q] of qs.entries()) { if (job.clipFiles.length) break; const f = path.join(tmp, 'commons' + i + '.vid'); const fc = path.join(tmp, 'commonsc' + i + '.mp4'); if (await commonsClip(shortQ(q), f) && await clipPrep(f, fc, { start: 0, len: clen })) { job.clipFiles.push(fc); job.clipSource = 'commons: ' + q; extra.clipSource = job.clipSource; extra.clipTier = 'related'; } else if (i === 0) tried.push('commons "' + shortQ(q) + '": no free news clip'); }
    if (!job.clipFiles.length) for (const [i, c] of (spec.stockClips || []).slice(0, 3).entries()) { const f = await dl(c.url || c, 'stock' + i + '.mp4'); if (f) { job.clipFiles.push(f); job.clipSource = 'stock video'; extra.clipSource = 'pexels stock video'; extra.clipTier = 'stock'; } }
    if (ytBlocked) tried.unshift('youtube: refused this runner ("not a bot"), skipped after the first try' + (YT_COOKIES ? '' : ' (no YT_COOKIES secret)'));
    if (tried.length) { console.log('CLIP_TRIED ' + tried.join(' | ')); extra.clipLog = tried.slice(0, 12).join(' | ').slice(0, 900); }
    job.imageFiles = [];
    if (!job.clipFiles.length) for (const [i, u] of (spec.images || []).slice(0, 6).entries()) { const f = await dl(u, 'img' + i + '.jpg'); if (f) job.imageFiles.push(f); }
    if (!job.clipFiles.length) for (const [i, q] of qs.entries()) { if (job.imageFiles.length >= 3) break; const f = path.join(tmp, 'c' + i + '.jpg'); if (await commonsImage(shortQ(q), f, 1080)) job.imageFiles.push(f); }
    if (!job.clipFiles.length && !job.imageFiles.length) throw new Error('no related news video or picture found for the top box');
    console.log(job.clipFiles.length ? 'CLIP_SOURCE ' + job.clipFiles.length + ' clip(s) ' + job.clipSource : 'NOTE: no news video found, used ' + job.imageFiles.length + ' pictures with motion');
    extra.mediaNote = job.clipFiles.length ? '' : 'pictures';
  } else if (T === 'mf_review') {
    const got = await phoneImages(spec, tmp, extra);
    job.front = got.front; job.back = got.back;
    if (!job.front && !job.back) throw new Error('no phone image downloaded (' + got.tried.join(' | ').slice(0, 220) + ')');
    console.log('PHONE_IMAGE ' + got.used);
  } else if (T === 'mf_compare') {
    const a = await firstImage([spec.imageAUrl, ...(spec.imageAUrls || [])], path.join(tmp, 'a.img'), extra), b = await firstImage([spec.imageBUrl, ...(spec.imageBUrls || [])], path.join(tmp, 'b.img'), extra);
    job.imageA = a.file; job.imageB = b.file;
    if (!job.imageA || !job.imageB) throw new Error('both phone images are needed (imageAUrl, imageBUrl): ' + [...a.tried, ...b.tried].join(' | ').slice(0, 200));
  } else if (T === 'custom') {
    // every picture / video the design names: a link is downloaded, a search word is looked up on Wikimedia Commons
    const c = JSON.parse(JSON.stringify(spec.custom || {})); job.custom = c; job.files = {};
    const sc = (c.scenes || []).filter((x) => x && typeof x === 'object');
    const want = spec.previewOnly ? [sc[Math.min(sc.length - 1, Math.max(0, Number(spec.previewScene) || 0))]].filter(Boolean) : sc;
    let n = 0;
    const get = async (o, kind) => {
      if (!o) return; let key = String(o.src || o.url || '');
      if (!key && o.query) { key = 'q:' + String(o.query).slice(0, 80); o.src = key; }
      if (!key || job.files[key] || n >= 16) return; n++;
      const f = path.join(tmp, 'm' + n + (kind === 'video' ? '.vid' : '.img'));
      let ok = false;
      if (key.startsWith('q:')) ok = kind === 'video' ? (await commonsClip(shortQ(key.slice(2)), f)) || false : await commonsImage(shortQ(key.slice(2)), f, 1080);
      else ok = await fetchInput(key, f, extra);
      if (!ok && kind === 'video' && key.startsWith('q:')) { const g = f.replace(/\.vid$/, '.img'); if (await commonsImage(shortQ(key.slice(2)), g, 1080)) { job.files[key] = g; o.type = 'image'; return; } }
      if (ok) job.files[key] = f; else console.log('NOTE: not found', kind, key.slice(0, 80));
    };
    for (const s0 of want) {
      if (s0.bg && (s0.bg.type === 'image' || s0.bg.type === 'video')) await get(s0.bg, s0.bg.type);
      for (const e of (s0.elements || [])) if (e && (e.type === 'image' || e.type === 'logo')) await get(e, 'image');
    }
    job.previewOnly = !!spec.previewOnly; job.previewScene = Number(spec.previewScene) || 0;
  } else if (T === 'brand_image') {
    // 27 Dec brandphoto: the topic photo of THIS video (browser UA, real image bytes). A video that asked for a photo
    // never falls back to the kit's sample couple photo: no photo -> the job fails with the reason.
    const bp = await brandPhoto(spec, tmp, extra); if (bp.file) job.photoFile = bp.file;
    if (!bp.ok) throw new Error(bp.error);
    // a newer FINAL Design Kit from Drive (same daily-kit layout: bin/ design/ media/) replaces the bundled copy
    if (spec.kitUrl) { const k = await dl(spec.kitUrl, 'kit.tgz'); if (k) { const kd = path.join(tmp, 'kit'); fs.mkdirSync(kd, { recursive: true });
      try { await runCmd('tar', ['xzf', k, '-C', kd], 60e3); const root = [kd, ...fs.readdirSync(kd).map((x) => path.join(kd, x))].find((d) => fs.existsSync(path.join(d, 'bin', 'bgen.py')) && fs.existsSync(path.join(d, 'design')));
        if (root) { extraEnv.BRAND_KIT = root; console.log('using Drive kit', spec.kitName || ''); } } catch (e) { console.log('kit unpack failed, bundled kit used', e.message); } } }
  }
  onProgress(25);
  fs.writeFileSync(path.join(tmp, 'job.json'), JSON.stringify(job));
  await runCmd('python3', [path.join(TEMPLATE_DIR, T, 'build.py'), path.join(tmp, 'job.json'), outFile], 9 * 60e3, { FFPROBE: process.env.FFPROBE || 'ffprobe', ...extraEnv });
  onProgress(90);
  if (T === 'custom' && spec.previewOnly) { try { fs.rmSync(tmp, { recursive: true, force: true }); } catch (_) {} return outFile.replace(/\.mp4$/, '.png'); }   // custom preview: one still, no video yet
  // 27 Dec: voice-over only when the user asked for it (spec.voiceover); 28 Dec: spoken here (edge-tts -> Piper ->
  // Framo's backup recording), placed line by line on the scene timing, music ducked under it.
  const vf = spec.voiceover && (spec.voiceover.url || spec.voiceover.lines) ? await voiceFile(spec, tmp, extra) : null;
  if (vf) {
    fs.writeFileSync(path.join(tmp, 'slots.json'), JSON.stringify(spec.voiceover.slots || []));
    const vo = outFile.replace(/\.mp4$/, '_vo.mp4');
    await runCmd('python3', [path.join(TEMPLATE_DIR, 'lib', 'voiceover.py'), outFile, vf, path.join(tmp, 'slots.json'), vo], 3 * 60e3, { FFPROBE: process.env.FFPROBE || 'ffprobe' });
    fs.renameSync(vo, outFile);
  }
  onProgress(95);
  if (spec.previewOnly) {   // first look: one still frame of the finished design (the video itself is kept for a later 'go')
    const png = outFile.replace(/\.mp4$/, '.png');
    await run(['-ss', String(spec.previewAt != null ? spec.previewAt : (T === 'nf_reel' ? 9 : 8)), '-i', outFile, '-frames:v', '1', png], 60e3);
  }
  try { fs.rmSync(tmp, { recursive: true, force: true }); } catch (_) {}
  return outFile;
}
export async function renderFile(spec, outFile, onProgress = () => {}, extra = {}) {
  if (spec && TEMPLATES.includes(spec.template)) return renderTemplate(spec, outFile, onProgress, extra);
  // 26 Dec 22:52: an owner brand design renders ONLY through its template, never as a frozen design frame + captions
  if (spec && /^(nation\s*frame|mobile\s*frame|motivation\s*vibes?|wealth\s*loop|wealthloop|fact\s*loop|factloop|mind\s*bond|mindbond)$/i.test(String(spec.brand || '').trim()) && (spec.designSource || (spec.design && spec.design.designSource))) throw new Error('brand designs render only through their templates (no freeze-frame fallback)');
  if (spec && Array.isArray(spec.scenes) && spec.scenes.some((x) => /^\s*(aaj\s*ki\s*khaas\s*baat|share\s*kar(ein|en|o)\s*apne\s*doston\s*se|follow\s*for\s*more)\s*[.!]*\s*$/i.test(String((x && x.text) || '')))) throw new Error('generic filler captions are not video content');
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
  const D = await designPlate(spec, extra, tmp, W, H).catch((e) => { console.log('design failed', e.message); return null; });
  // images (parallel), one per scene
  onProgress(5);
  const imgs = []; const vclips = [];
  for (let i = 0; i < scenes.length; i++) {   // one at a time: the free image service refuses parallel calls
    const s = scenes[i]; const f = path.join(tmp, 'img' + i + '.jpg'); let ok = false;
    // long videos (owner 22 Dec: up to 10 min): at most 30 new pictures, then reuse them in turn so the render stays fast
    if (i >= 30 && imgs[i % 30]) { imgs.push(imgs[i % 30]); continue; }
    if (s.imageUrl) ok = await fetchTo(s.imageUrl, f, 30e3);
    const q = shortQ(s.imagePrompt || s.text || spec.topic);
    if (!ok && spec.footage && q && i < 4) { const vf2 = path.join(tmp, 'clip' + i + '.vid'); if (await commonsClip(q, vf2)) vclips[i] = vf2; }
    if (!ok && spec.footage && q) ok = await commonsImage(q, f, W);
    const prompt = (s.imagePrompt || s.text || spec.topic || spec.title || 'abstract background') + ', ' + ({ news: 'realistic documentary photo', mobile: 'smartphone product photo, studio lighting', motivation: 'cinematic inspiring scene', facts: 'vivid detailed illustration' }[spec.style] || 'cinematic') + ', vertical, no text, no watermark';
    const cleanPrompt = prompt.slice(0, 330) + ', no text, no watermark, no logo, no caption';   // 22 Dec E3: AI pictures copied agency watermarks from 'news photo' prompts
    for (let k = 0; !ok && k < 3; k++) {
      const u = 'https://image.pollinations.ai/prompt/' + encodeURIComponent(cleanPrompt) + `?width=${W}&height=${Math.round(H * 1.08)}&nologo=true&seed=${1000 + i * 7 + k * 101}`;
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
    if (D) {
      try {
        const [mx, my, mw, mh] = D.lay.mediaBox; const ins = 6; const X = Math.round(mx * W) + ins, Y = Math.round(my * H) + ins; const MW = (Math.round(mw * W) - 2 * ins) & ~1, MH = (Math.round(mh * H) - 2 * ins) & ~1;
        const [tx, ty, tw, tH] = D.lay.textBox; const ta = D.lay.textAreaColor;
        const base = `[0:v]scale=${W}:${H},drawbox=x=${Math.round(tx * W)}:y=${Math.round(ty * H)}:w=${Math.round(tw * W)}:h=${Math.round(tH * H)}:color=${ta}:t=fill[bg]`;
        let inp, med;
        if (vclips[i]) { inp = ['-stream_loop', '-1', '-i', vclips[i]]; med = `[1:v]scale=${MW}:${MH}:force_original_aspect_ratio=increase,crop=${MW}:${MH},fps=${FPS},setsar=1[m]`; }
        else if (imgs[i]) { inp = ['-loop', '1', '-i', imgs[i]]; med = `[1:v]scale=${MW * 2}:${MH * 2}:force_original_aspect_ratio=increase,crop=${MW * 2}:${MH * 2},zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${fr}:s=${MW}x${MH}:fps=${FPS},setsar=1[m]`; }
        else { inp = ['-f', 'lavfi', '-i', `color=c=${th.accent}:s=${MW}x${MH}:r=${FPS}:d=${d}`]; med = '[1:v]setsar=1[m]'; }
        const hide = (scenes[i] && scenes[i].hideLogo) || (vclips[i] && spec.hideLogo) || '';   // Hissa 6: blur the source channel's logo corner
        const lc = hide ? logoCoverFilter(hide, MW, MH, 'm', 'mm') : '';
        await run(['-loop', '1', '-i', D.plate, ...inp, '-filter_complex', `${base};${med}${lc};[bg][${lc ? 'mm' : 'm'}]overlay=${X}:${Y}:shortest=1,format=yuv420p`, '-frames:v', String(fr), '-r', String(FPS), '-an', '-c:v', 'libx264', '-preset', 'veryfast', cf], 180e3);
        clips.push(cf); onProgress(35 + Math.round(40 * (i + 1) / scenes.length)); continue;
      } catch (e) { console.log('design clip failed', e.message); }
    }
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
  const ass = path.join(tmp, 'subs.ass'); fs.writeFileSync(ass, (D ? buildAssDesign(spec, W, H, D.lay, times) : buildAss2(spec, W, H, th, times)) + priceCardAss(spec.priceCard, W, H, sum));
  const esc = (p) => p.replace(/\\/g, '/').replace(/:/g, '\\:').replace(/'/g, "\\'");
  const snd = spec.sound || {}; const mid = (snd.mode !== 'mute' && snd.id && SOUNDS[snd.id]) ? snd.id : th.music;
  const music = snd.mode !== 'mute' && SOUNDS[mid] && fs.existsSync(SOUNDS[mid]) ? SOUNDS[mid] : null;
  const args = ['-f', 'concat', '-safe', '0', '-i', list];
  let af; const mv = voice ? 0.18 : (snd.volume != null ? Math.max(0, Math.min(1, Number(snd.volume))) : 0.6);
  if (music) args.push('-stream_loop', '-1', '-i', music); else args.push('-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo');
  if (voice) { args.push('-i', voice); af = `[1:a]volume=${music ? mv : 0},aformat=sample_rates=44100:channel_layouts=stereo[m];[2:a]adelay=400|400,aformat=sample_rates=44100:channel_layouts=stereo,volume=1.6[v];[m][v]amix=inputs=2:duration=first:dropout_transition=0,afade=t=out:st=${Math.max(0, sum - 1)}:d=1[a]`; }
  else af = `[1:a]volume=${music ? mv : 1},afade=t=out:st=${Math.max(0, sum - 1)}:d=1[a]`;
  args.push('-filter_complex', `[0:v]` + priceCardFilter(spec.priceCard, W, H).replace(/^,/, '') + (spec.priceCard && spec.priceCard.price ? ',' : '') + `subtitles='${esc(ass)}'` + (FONTS ? `:fontsdir='${esc(FONTS)}'` : '') + `[vo];${af}`, '-map', '[vo]', '-map', '[a]', '-t', sum.toFixed(2),
    '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', outFile);
  await run(args, Math.max(300e3, sum * 4e3));
  const vfr = spec.voiceover && (spec.voiceover.url || spec.voiceover.lines) ? await voiceFile(spec, tmp, extra) : null;   // 27 Dec: voice-over added later to an older free-form video (revision)
  if (vfr) {
    const vf = vfr;
    fs.writeFileSync(path.join(tmp, 'slots.json'), JSON.stringify(spec.voiceover.slots || []));
    const vo = outFile.replace(/\.mp4$/, '_vo.mp4');
    await runCmd('python3', [path.join(TEMPLATE_DIR, 'lib', 'voiceover.py'), outFile, vf, path.join(tmp, 'slots.json'), vo], 3 * 60e3, { FFPROBE: process.env.FFPROBE || 'ffprobe' });
    fs.renameSync(vo, outFile);
  }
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
