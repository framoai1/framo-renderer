// chunk13 renderer smoke test: YouTube refused once then skipped; Dailymotion + Commons clips collected (up to clipWant)
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
const here = path.dirname(new URL(import.meta.url).pathname);
process.env.PATH = here + '/bin:' + process.env.PATH; process.env.FFMPEG = here + '/bin/ffmpeg'; process.env.FAKE_LOG = path.join(os.tmpdir(), 'ytdlp_calls.txt');
fs.rmSync(process.env.FAKE_LOG, { force: true });
globalThis.fetch = async (u) => ({ ok: true, status: 200, headers: new Map(), arrayBuffer: async () => new Uint8Array(40000).buffer, json: async () => ({}) });
process.argv[2] = '--once-import';
const { renderFile } = await import('../server.mjs');
const spec = { template: 'nf_reel', nf: { tag: 'x', intro: [], cards: [] }, clipQuery: 'Saudi cabinet GCC free trade', clipWant: 3, clipLen: 10,
  clipCandidates: [
    { url: 'https://www.youtube.com/watch?v=a1', source: 'youtube', channel: 'ARY News', title: 'Saudi cabinet approves GCC FTA', tier: 'event' },
    { url: 'https://www.youtube.com/watch?v=a2', source: 'youtube', channel: 'Geo', title: 'Saudi cabinet GCC FTA', tier: 'event' },
    { url: 'https://www.dailymotion.com/video/x1', source: 'dailymotion', channel: 'Dunya News', title: 'Pakistan GCC free trade', tier: 'event' },
    { url: 'https://upload.wikimedia.org/x/Riyadh.webm.720p.vp9.webm', source: 'commons', channel: 'Wikimedia Commons', title: 'Riyadh skyline', tier: 'related' },
    { url: 'https://www.dailymotion.com/video/x2', source: 'dailymotion', channel: 'ARY NEWS', title: 'Shehbaz Sharif meets MBS Riyadh', tier: 'related' }] };
const extra = {}; const out = path.join(os.tmpdir(), 'c13test', 'o.mp4'); fs.mkdirSync(path.dirname(out), { recursive: true });
try { await renderFile(spec, out, () => {}, extra); } catch (e) { /* the template build itself needs python+ffmpeg: not part of this test */ }
const calls = fs.existsSync(process.env.FAKE_LOG) ? fs.readFileSync(process.env.FAKE_LOG, 'utf8').trim().split('\n') : [];
const ytCalls = calls.filter((c) => /youtu|ytsearch/.test(c)).length;
let fail = 0; const ok = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fail++; };
ok(ytCalls <= 1, 'YouTube tried at most once, after the downloadable sources only if still needed (yt calls: ' + ytCalls + ')');
ok(/dailymotion Dunya News/.test(extra.clipSource || '') && /commons/.test(extra.clipSource || '') && /dailymotion ARY NEWS/.test(extra.clipSource || ''), '3 clips collected: ' + extra.clipSource);
ok(extra.clipTier === 'event' && !extra.mediaNote, 'tier event, no pictures note');
// second case: only YouTube candidates -> one refusal, then skipped (no 4 clients x 8 candidates)
fs.rmSync(process.env.FAKE_LOG, { force: true }); const ex2 = {};
const spec2 = { ...spec, clipWant: 1, clipCandidates: Array.from({ length: 6 }, (_, i) => ({ url: 'https://www.youtube.com/watch?v=b' + i, source: 'youtube', title: 't', tier: 'event' })) };
try { await renderFile(spec2, out, () => {}, ex2); } catch (_) {}
const c2 = fs.existsSync(process.env.FAKE_LOG) ? fs.readFileSync(process.env.FAKE_LOG, 'utf8').trim().split('\n').filter(Boolean) : [];
ok(c2.filter((c) => /youtu|ytsearch/.test(c)).length === 1, 'YouTube refused once, then skipped (calls: ' + c2.length + ')');
ok(/refused this runner/.test(ex2.clipLog || ''), 'clipLog says YouTube refused the runner');
console.log(fail ? fail + ' failed' : 'all passed'); process.exit(fail ? 1 : 0);
