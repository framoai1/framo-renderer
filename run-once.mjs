// GitHub Actions entry: renders one spec, uploads the mp4 to Framo, then reports status.
// Env: SPEC_B64 (base64 JSON {jobId, callbackUrl, uploadUrl, spec}), RENDERER_KEY (repo secret).
import fs from 'node:fs';
const { renderFile } = await import('./server.mjs');
const job = JSON.parse(Buffer.from(process.env.SPEC_B64 || '', 'base64').toString('utf8'));
const KEY = process.env.RENDERER_KEY || '';
const post = (url, body, type) => fetch(url, { method: 'POST', headers: { 'content-type': type, authorization: 'Bearer ' + KEY }, body }).catch(() => null);
const status = (s) => job.callbackUrl && post(job.callbackUrl, JSON.stringify({ jobId: job.jobId, ...s }), 'application/json');
try {
  await status({ status: 'rendering', progress: 1 });
  const out = 'out/' + job.jobId + '.mp4'; fs.mkdirSync('out', { recursive: true });
  await renderFile(job.spec, out, () => {});
  const r = await post(job.uploadUrl, fs.readFileSync(out), 'video/mp4');
  if (!r || !r.ok) throw new Error('upload failed ' + (r && r.status));
  const j = await r.json().catch(() => ({}));
  await status({ status: 'done', progress: 100, resultUrl: j.url });
} catch (e) { await status({ status: 'failed', progress: 0, error: String(e.message || e).slice(0, 300) }); process.exit(1); }
process.exit(0);
