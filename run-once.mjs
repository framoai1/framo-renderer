// GitHub Actions entry: renders one spec, uploads the mp4 to Framo, then reports status.
// Env: SPEC_B64 (base64 JSON {jobId, callbackUrl, uploadUrl, spec} or {jobId, specUrl, ...}), RENDERER_KEY (repo secret).
// 22 Dec: every network call has a timeout and the whole run has a hard limit, so a job can never hang.
import fs from 'node:fs';
process.argv[2] = '--once-import';   // keep server.mjs from starting its HTTP server
const { renderFile } = await import('./server.mjs');
const job = JSON.parse(Buffer.from(process.env.SPEC_B64 || '', 'base64').toString('utf8'));
const KEY = process.env.RENDERER_KEY || '';
// 24 Dec: Framo marks a job failed 10 min after it was created, so the runner stops at 11 min too (no wasted minutes).
const HARD = setTimeout(async () => { console.log('hard timeout'); await status({ status: 'failed', progress: 0, error: 'timeout: render took longer than 15 minutes' }); process.exit(1); }, 15 * 60e3);   // 26 Dec: templates take 3-8 min on a runner; Framo should wait 16 min (RENDER_TIMEOUT_MS=960000)
const post = (url, body, type, ms = 60e3) => fetch(url, { method: 'POST', headers: { 'content-type': type, authorization: 'Bearer ' + KEY }, body, signal: AbortSignal.timeout(ms) }).catch((e) => { console.log('post failed', url.split('?')[0], e.message); return null; });
const status = (s) => job.callbackUrl ? post(job.callbackUrl, JSON.stringify({ jobId: job.jobId, ...s }), 'application/json', 20e3) : null;
try {
  console.log('job', job.jobId);
  // security 27 Dec: the repo is public, so Framo can send only the job id + a spec link (RENDER_SPEC_BY_URL=on);
  // the spec is read here with RENDERER_KEY and never printed.
  if (!job.spec && job.specUrl) {
    const r = await fetch(job.specUrl, { headers: { authorization: 'Bearer ' + KEY }, signal: AbortSignal.timeout(30e3) }).catch((e) => { console.log('spec fetch failed', e.message); return null; });
    const j = r && r.ok ? await r.json().catch(() => null) : null;
    if (!j || !j.spec) { console.log('spec fetch failed', r ? 'HTTP ' + r.status : ''); await status({ status: 'failed', progress: 0, error: 'renderer could not read the job spec' }); process.exit(1); }
    job.spec = j.spec;
  }
  await status({ status: 'rendering', progress: 1 });
  const out = 'out/' + job.jobId + '.mp4'; fs.mkdirSync('out', { recursive: true });
  const extra = { ttsUrl: job.ttsUrl, assetUrl: job.assetUrl, layoutUrl: job.layoutUrl, uploadUrl: job.uploadUrl };
  await renderFile(job.spec, out, () => {}, extra);
  // 27 Dec: a custom design preview is one PNG (no video yet): upload it as the preview and report it as the result
  if (job.spec && job.spec.template === 'custom' && job.spec.previewOnly) {
    const png = out.replace(/\.mp4$/, '.png'); if (!fs.existsSync(png)) throw new Error('preview picture was not made');
    const pr = await post(job.uploadUrl + (job.uploadUrl.includes('?') ? '&' : '?') + 'kind=preview', fs.readFileSync(png), 'image/png', 60e3);
    if (!pr || !pr.ok) throw new Error('preview upload failed ' + (pr && pr.status));
    const pu = (await pr.json().catch(() => ({}))).url; if (!pu) throw new Error('preview upload gave no link');
    await status({ status: 'done', progress: 100, resultUrl: pu, previewUrl: pu, template: 'custom', previewStill: true });
    clearTimeout(HARD); process.exit(0);
  }
  console.log('rendered', fs.statSync(out).size, 'bytes');
  const r = await post(job.uploadUrl, fs.readFileSync(out), 'video/mp4', 120e3);
  if (!r || !r.ok) throw new Error('upload failed ' + (r && r.status));
  const j = await r.json().catch(() => ({}));
  console.log('uploaded');
  // 26 Dec: a preview still (spec.previewOnly) goes up too, so Framo can show the owner one frame before sending the video
  let previewUrl;
  const png = out.replace(/\.mp4$/, '.png');
  if (fs.existsSync(png)) { const pr = await post(job.uploadUrl + (job.uploadUrl.includes('?') ? '&' : '?') + 'kind=preview', fs.readFileSync(png), 'image/png', 60e3); if (pr && pr.ok) previewUrl = (await pr.json().catch(() => ({}))).url; }
  await status({ status: 'done', progress: 100, resultUrl: j.url, ...(previewUrl ? { previewUrl } : {}), ...(job.spec && job.spec.template ? { template: job.spec.template } : {}), ...(extra.mediaNote ? { mediaNote: extra.mediaNote } : {}), ...(extra.voiceNote ? { voiceNote: extra.voiceNote } : {}), ...(extra.clipLog ? { clipLog: extra.clipLog } : {}), ...(extra.clipSource ? { clipSource: extra.clipSource, clipTier: extra.clipTier || '' } : {}) });
} catch (e) { console.log('failed', e.message); await status({ status: 'failed', progress: 0, error: String(e.message || e).slice(0, 300) }); clearTimeout(HARD); process.exit(1); }
clearTimeout(HARD); process.exit(0);
