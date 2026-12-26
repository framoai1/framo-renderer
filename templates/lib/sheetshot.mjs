// Screenshot a design-kit "sheet" HTML page (1280 px wide, N panels of 1600 px) to one PNG, like the browser step in
// the daily kit (README_DAILY STEP 4). Uses the Chrome already installed on GitHub's ubuntu runners, driven over the
// DevTools protocol (Node 22 global WebSocket, no npm packages). Waits for document.title == "SHEET READY".
// usage: node sheetshot.mjs <page.html> <out.png> <panels> [timeoutSec=120]
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const [html, out, panelsArg, tArg] = process.argv.slice(2);
const N = Number(panelsArg) || 1, TMO = (Number(tArg) || 120) * 1e3, FF = process.env.FFMPEG || 'ffmpeg';
const CH = process.env.CHROME || ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'].find((c) => spawnSync('which', [c]).status === 0);
if (!CH) { console.error('no chrome'); process.exit(2); }
const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'chr_'));
const port = 9300 + Math.floor(Math.random() * 500);
const ch = spawn(CH, ['--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', '--allow-file-access-from-files',
  `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--window-size=1280,1600', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const kill = () => { try { ch.kill('SIGKILL'); } catch (_) {} };
const hard = setTimeout(() => { console.error('sheetshot timeout'); kill(); process.exit(3); }, TMO + 60e3);
try {
  let ws = null;
  for (let i = 0; i < 60 && !ws; i++) { try { const l = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); const p = l.find((x) => x.type === 'page'); if (p) ws = p.webSocketDebuggerUrl; } catch (_) {} if (!ws) await sleep(500); }
  if (!ws) throw new Error('chrome did not start');
  const sock = new WebSocket(ws); await new Promise((r, j) => { sock.onopen = r; sock.onerror = j; });
  let id = 0; const pend = new Map();
  sock.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); sock.send(JSON.stringify({ id: i, method, params })); });
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 1600, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: 'file://' + path.resolve(html) });
  const t0 = Date.now(); let title = '';
  while (Date.now() - t0 < TMO) { const r = await send('Runtime.evaluate', { expression: 'document.title', returnByValue: true }); title = r.result && r.result.result && r.result.result.value; if (title === 'SHEET READY') break; await sleep(500); }
  if (title !== 'SHEET READY') throw new Error('page never got ready (title: ' + title + '); photo, logo or Google Fonts did not load');
  await sleep(500);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'shot_')); const parts = [];
  for (let k = 0; k < N; k++) {
    const r = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: k * 1600, width: 1280, height: 1600, scale: 1 } });
    if (!r.result || !r.result.data) throw new Error('screenshot failed at panel ' + k);
    const f = path.join(dir, `p${String(k).padStart(2, '0')}.png`); fs.writeFileSync(f, Buffer.from(r.result.data, 'base64')); parts.push(f);
  }
  const args = ['-v', 'error', '-y']; parts.forEach((f) => args.push('-i', f));
  args.push('-filter_complex', parts.map((_, i) => `[${i}]scale=1280:1600,format=rgb24[p${i}]`).join(';') + ';' + parts.map((_, i) => `[p${i}]`).join('') + `vstack=inputs=${parts.length}`, out);
  if (parts.length === 1) fs.copyFileSync(parts[0], out); else { const r = spawnSync(FF, args, { stdio: 'inherit' }); if (r.status !== 0) throw new Error('vstack failed'); }
  console.log('SHEET_OK', out, N);
  sock.close(); kill(); clearTimeout(hard); process.exit(0);
} catch (e) { console.error('sheetshot:', e.message); kill(); clearTimeout(hard); process.exit(1); }
