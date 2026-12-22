// GitHub Actions entry: renders one spec, uploads the mp4 to Framo, then reports status.
// Env: SPEC_B64 (base64 JSON {jobId, callbackUrl, uploadUrl, spec}), RENDERER_KEY (repo secret).
// 22 Dec: every network call has a timeout and the whole run has a hard limit, so a job can never hang.
import fs from 'node:fs';
process.argv[2] = '--once-import';   // keep server.mjs from starting its HTTP server
const { renderFile } = await import('./server.mjs');
const job = JSON.parse(Buffer.from(process.env.SPEC_B64 || '', 'base64').toString('utf8'));
const KEY = process.env.RENDERER_KEY || '';
const HARD = setTimeout(async () => { console.log('hard timeout'); await status({ status: 'failed', progress: 0, error: 'render timed out' }); process.exit(1); }, 38 * 60e3);
const post = (url, body, type, ms = 60e3) => fetch(url, { method: 'POST', headers: { 'content-type': type, authorization: 'Bearer ' + KEY }, body, signal: AbortSignal.timeout(ms) }).catch((e) => { console.log('post failed', url.split('?')[0], e.message); return null; });
const status = (s) => job.callbackUrl ? post(job.callbackUrl, JSON.stringify({ jobId: job.jobId, ...s }), 'application/json', 20e3) : null;
try {
  console.log('job', job.jobId);
  await status({ status: 'rendering', progress: 1 });
  const out = 'out/' + job.jobId + '.mp4'; fs.mkdirSync('out', { recursive: true });
  await renderFile(job.spec, out, () => {}, { ttsUrl: job.ttsUrl, assetUrl: job.assetUrl, layoutUrl: job.layoutUrl });
  console.log('rendered', fs.statSync(out).size, 'bytes');
  const r = await post(job.uploadUrl, fs.readFileSync(out), 'video/mp4', 120e3);
  if (!r || !r.ok) throw new Error('upload failed ' + (r && r.status));
  const j = await r.json().catch(() => ({}));
  console.log('uploaded');
  await status({ status: 'done', progress: 100, resultUrl: j.url });
} catch (e) { console.log('failed', e.message); await status({ status: 'failed', progress: 0, error: String(e.message || e).slice(0, 300) }); clearTimeout(HARD); process.exit(1); }
clearTimeout(HARD); process.exit(0);
