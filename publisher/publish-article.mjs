// Nation Frame article publisher (runs on GitHub Actions).
// Adds ONE new article to the Wix headless static site without removing anything.
// Modes: dry (build + check only, nothing sent) | live (build + check + upload full file set)
// | update / update-dry (bufnames 29 Dec: correct an article that is already live, on the same post: only its body, word count and
//   description change, plus its excerpt on the homepage and in the feed; no new post, no new cover, nothing removed).
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const SITE_ID = '63dbfa54-2677-4c58-8380-8bffddd7dc49';
const SITE = 'https://nationframe.site';
const KEY = process.env.WIX_PUBLISH_KEY || '';
const ACC = process.env.WIX_ACCOUNT_ID || '';
const MODE = (process.env.MODE || 'dry').trim();
const UPDATE = MODE === 'update' || MODE === 'update-dry';   // update-dry: build + check the correction, upload nothing
const OUT = path.resolve(process.env.OUT_DIR || 'out');
const WORK = path.resolve(process.env.WORK_DIR || 'work');
const INDEXNOW_KEY = 'd4cfa496dea92084827edd45bf5cc1f6';
const CATS = { national: 'قومی', business: 'کاروبار', world: 'بین الاقوامی', sports: 'کھیل', showbiz: 'شوبز', technology: 'ٹیکنالوجی' };
const MONTHS = ['جنوری', 'فروری', 'مارچ', 'اپریل', 'مئی', 'جون', 'جولائی', 'اگست', 'ستمبر', 'اکتوبر', 'نومبر', 'دسمبر'];
const report = { mode: MODE, ok: false, steps: [], problems: [] };
const step = (s) => { report.steps.push(s); console.log('- ' + s); };
function fail(msg) { report.problems.push(msg); throw new Error(msg); }

export const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
export function pkt(iso) { // ISO -> parts in PKT (UTC+5)
  const d = new Date(new Date(iso).getTime() + 5 * 3600e3);
  const p = (n) => String(n).padStart(2, '0');
  const h = d.getUTCHours(), h12 = ((h + 11) % 12) + 1;
  return {
    iso: `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}T${p(h)}:${p(d.getUTCMinutes())}:00+05:00`,
    day: `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}`,
    urDate: `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}، ${d.getUTCFullYear()}`,
    urDateTime: `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}، ${d.getUTCFullYear()}، ${p(h12)}:${p(d.getUTCMinutes())} ${h < 12 ? 'صبح' : 'شام'}`,
    rfc: new Date(iso).toUTCString(),
  };
}
// 26 Dec: same markup as the live articles' <figure class="cover"> (800w q_80 / 1200w q_82 webp).
export function mediaFitQ(file, w, h, q) { return `${SITE}/media/${file}/v1/fit/w_${w},h_${h},q_${q}/${file.replace(/\.[a-z0-9]+$/i, '')}.webp`; }
export function mediaFit(file, w, h) { return `${SITE}/media/${file}/v1/fit/w_${w},h_${h},q_80/${file.replace(/\.[a-z0-9]+$/i, '')}.webp`; }

// ---- article input --------------------------------------------------------
export function normArticle(a) {
  const title = String(a.title || '').trim();
  const slug = String(a.slug || '').trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 110);
  const category = String(a.category || '').trim().toLowerCase();
  if (title.length < 10) fail('title too short');
  if (slug.length < 8) fail('slug missing (English words, dashes)');
  if (!CATS[category]) fail('category must be one of ' + Object.keys(CATS).join(', '));
  let bodyHtml = String(a.bodyHtml || '').trim();
  if (!bodyHtml) {
    const lines = String(a.content || '').split(/\n+/).map((l) => l.trim()).filter(Boolean);
    bodyHtml = lines.map((l) => /^#{1,3}\s+/.test(l) ? `<h2>${esc(l.replace(/^#{1,3}\s+/, ''))}</h2>` : `<p>${esc(l.replace(/^\*\*|\*\*$/g, ''))}</p>`).join('');
  }
  if (/<script|<iframe|on\w+=/i.test(bodyHtml)) fail('body has script/iframe/event attributes');
  const words = bodyHtml.replace(/<[^>]+>/g, ' ').split(/\s+/).filter(Boolean).length;
  if (words < 150) fail('article body too short (' + words + ' words)');
  const firstP = (bodyHtml.match(/<p>([\s\S]*?)<\/p>/) || [])[1] || '';
  const excerpt = String(a.excerpt || firstP.replace(/<[^>]+>/g, '')).trim().slice(0, 300);
  const published = a.publishedISO ? new Date(a.publishedISO).toISOString() : new Date().toISOString();
  return { title, slug, category, catLabel: CATS[category], bodyHtml, words, excerpt, published, coverAlt: String(a.coverAlt || title).trim(), coverFile: String(a.coverFile || '').trim(), coverUrl: String(a.coverUrl || '').trim(), coverW: Number(a.coverWidth) || 0, coverH: Number(a.coverHeight) || 0 };
}

// ---- homepage parsing -----------------------------------------------------
export function parseHome(h) {
  const region = (name) => { const a = h.indexOf(`<!--nf:${name}-->`), b = h.indexOf(`<!--/nf:${name}-->`); if (a < 0 || b < a) fail('homepage marker missing: ' + name); return [a + `<!--nf:${name}-->`.length, b]; };
  const [la, lb] = region('lead'), [ga, gb] = region('latest'), [ta, tb] = region('ticker');
  const lead = h.slice(la, lb), grid = h.slice(ga, gb);
  const item = (html) => ({
    slug: (html.match(/href="\/post\/([^"]+)"/) || [])[1],
    file: (html.match(/\/media\/([^/"]+~mv2\.[a-z]+)\//i) || [])[1],
    alt: (html.match(/alt="([^"]*)"/) || [])[1] || '',
    cat: (html.match(/<span class="cat-label">([^<]*)<\/span>/) || [])[1] || '',
    title: (html.match(/<h[23]>([\s\S]*?)<\/h[23]>/) || [])[1] || '',
    excerpt: (html.match(/<p>([\s\S]*?)<\/p>/) || [])[1] || '',
    time: (html.match(/<time datetime="([^"]+)">([^<]*)<\/time>/) || []).slice(1),
  });
  const leadStory = (lead.match(/<article class="lead-story">[\s\S]*?<\/article>/) || [])[0];
  const sides = lead.match(/<a class="side-item"[\s\S]*?<\/div><\/div><\/a>/g) || [];
  const cards = grid.match(/<article class="card">[\s\S]*?<\/article>/g) || [];
  if (!leadStory || sides.length < 1 || cards.length < 1) fail('homepage layout not recognised');
  return { region: { la, lb, ga, gb, ta, tb }, lead: item(leadStory), sides: sides.map(item), cards, cardItems: cards.map(item), sideCount: sides.length };
}
const leadHtml = (x) => `<article class="lead-story"><a href="/post/${x.slug}"><img src="${mediaFit(x.file, 800, 800)}" alt="${x.alt}" width="800" height="450" fetchpriority="high" decoding="async"><span class="cat-label">${x.cat}</span><h2>${x.title}</h2><p>${x.excerpt}</p></a><div class="meta"><time datetime="${x.time[0]}">${x.time[1]}</time></div></article>`;
const sideHtml = (x) => `<a class="side-item" href="/post/${x.slug}"><img src="${mediaFit(x.file, 320, 320)}" alt="${x.alt}" loading="lazy" decoding="async" width="320" height="240"><div><span class="cat-label">${x.cat}</span><h3>${x.title}</h3><div class="meta"><time datetime="${x.time[0]}">${x.time[1]}</time></div></div></a>`;
const cardHtml = (x, withP = true) => `<article class="card"><a href="/post/${x.slug}"><img src="${mediaFit(x.file, 480, 480)}" alt="${x.alt}" loading="lazy" decoding="async" width="480" height="270"><div class="in"><span class="cat-label">${x.cat}</span><h3>${x.title}</h3>${withP && x.excerpt ? `<p>${x.excerpt}</p>` : ''}<div class="meta"><time datetime="${x.time[0]}">${x.time[1]}</time></div></div></a></article>`;

export function updateHome(h, art, feedDesc) {
  const H = parseHome(h);
  if (h.includes(`href="/post/${art.slug}"`)) fail('homepage already links this slug');
  const t = pkt(art.published);
  const newItem = { slug: art.slug, file: art.coverFile, alt: esc(art.coverAlt), cat: art.catLabel, title: esc(art.title), excerpt: esc(art.excerpt), time: [t.iso, t.urDate] };
  const oldLead = H.lead; const sides = [oldLead, ...H.sides];
  const moved = sides.pop(); // last side item drops into the grid
  if (!moved.excerpt) moved.excerpt = feedDesc[moved.slug] || '';
  const cards = [cardHtml(moved), ...H.cards.slice(0, H.cards.length - 1)];
  const lead = leadHtml(newItem) + `<aside class="side-list" aria-label="اہم خبریں">${sides.map(sideHtml).join('')}</aside>`;
  const r = H.region;
  let out = h.slice(0, r.la) + lead + h.slice(r.lb, r.ga) + cards.join('') + h.slice(r.gb);
  out = addTicker(out, art);
  return out;
}
export function addTicker(html, art) {
  const a = html.indexOf('<!--nf:ticker-->'), b = html.indexOf('<!--/nf:ticker-->');
  if (a < 0 || b < a) return html;
  const inner = html.slice(a + 16, b);
  const links = inner.match(/<a href="\/post\/[^"]+">[\s\S]*?<\/a>/g) || [];
  if (!links.length) return html;
  // the ticker holds the list twice (for the scroll loop); keep the same length per half
  const half = links.length % 2 === 0 && links.slice(0, links.length / 2).join('') === links.slice(links.length / 2).join('') ? links.slice(0, links.length / 2) : links;
  const lst = [`<a href="/post/${art.slug}">${esc(art.title)}</a>`, ...half.slice(0, half.length - 1)];
  const doubled = half === links ? lst : [...lst, ...lst];
  return html.slice(0, a + 16) + doubled.join('') + html.slice(b);
}

// ---- article page ---------------------------------------------------------
export function buildPost(tpl, art, home, feedDesc) {
  const oldSlug = (tpl.match(/<body data-slug="([^"]+)"/) || [])[1];
  if (!oldSlug) fail('template page has no data-slug');
  const oldTitle = (tpl.match(/<h1>([\s\S]*?)<\/h1>/) || [])[1];
  const oldDesc = (tpl.match(/<meta name="description" content="([^"]*)"/) || [])[1];
  const oldImg = (tpl.match(/<meta property="og:image" content="https:\/\/nationframe\.site\/media\/([^"]+)"/) || [])[1];
  const oldAlt = (tpl.match(/<figure class="cover"><img [^>]*alt="([^"]*)"/) || [])[1];
  const oldIso = (tpl.match(/<meta property="article:published_time" content="([^"]+)"/) || [])[1];
  const oldCat = (tpl.match(/"articleSection":"([^"]*)"/) || [])[1];
  if (!oldTitle || !oldDesc || !oldImg || !oldIso || !oldCat) fail('template page fields not found');
  const t = pkt(art.published);
  const T = esc(art.title), D = esc(art.excerpt);
  const oldCatSlug = Object.keys(CATS).find((k) => CATS[k] === oldCat);
  // head
  const hEnd = tpl.indexOf('</head>');
  let head = tpl.slice(0, hEnd);
  head = head.split(oldTitle).join(T).split(oldDesc).join(D).split(oldSlug).join(art.slug).split(oldImg).join(art.coverFile).split(oldIso).join(t.iso);
  if (oldAlt) head = head.split(`content="${oldAlt}"`).join(`content="${esc(art.coverAlt)}"`);
  head = head.replace(/"wordCount":\d+/, `"wordCount":${art.words}`).split(`"articleSection":"${oldCat}"`).join(`"articleSection":"${art.catLabel}"`)
    .split(`"name":"${oldCat}","item":"https://nationframe.site/news.html?category=${oldCatSlug}"`).join(`"name":"${art.catLabel}","item":"https://nationframe.site/news.html?category=${art.category}"`);
  // body
  let rest = tpl.slice(hEnd).replace(`<body data-slug="${oldSlug}">`, `<body data-slug="${art.slug}">`);
  rest = addTicker(rest, art);
  const aA = rest.indexOf('<article id="article"'), aB = rest.indexOf('</article>', aA) + '</article>'.length;
  const mA = rest.indexOf('<!--more-news-->'), mB = rest.indexOf('<!--/more-news-->');
  if (aA < 0 || mA < aB || mB < mA) fail('template page layout not recognised');
  const articleHtml = `<article id="article" class="article" data-prerendered="1"><a class="cat-label" href="/news.html?category=${art.category}">${art.catLabel}</a><h1>${T}</h1><div class="meta"><time datetime="${t.iso}">${t.urDateTime}</time></div><figure class="cover"><img srcset="${mediaFitQ(art.coverFile, 800, 1200, 80)} 800w, ${mediaFitQ(art.coverFile, 1200, 1800, 82)} 1200w" sizes="(max-width: 860px) 100vw, 1200px" decoding="async" src="${mediaFitQ(art.coverFile, 1200, 1800, 82)}" alt="${esc(art.coverAlt)}" width="800" height="${art.coverW && art.coverH ? Math.round(800 * art.coverH / art.coverW) : 533}" fetchpriority="high"></figure><div class="body" id="body">${art.bodyHtml}</div></article>`;
  const all = [home.lead, ...home.sides, ...home.cardItems];
  const prev = home.lead;
  const related = all.filter((x) => x.cat === art.catLabel).slice(0, 4);
  const rel = (related.length >= 2 ? related : all.slice(0, 4)).map((x) => cardHtml({ ...x, excerpt: '' }, false)).join('');
  const latest = all.slice(0, 5).map((x) => `<li><a href="/post/${x.slug}"><span>${x.title}</span><time datetime="${x.time[0]}">${x.time[1]}</time></a></li>`).join('');
  const more = `<!--more-news--><div id="more-news" class="more-news" data-prerendered="1"><nav class="post-nav" aria-label="پچھلی اور اگلی خبر"><a class="pn prev" href="/post/${prev.slug}"><img src="${mediaFit(prev.file, 200, 200)}" alt="" loading="lazy" decoding="async" width="84" height="56"><span class="pn-txt"><span class="pn-label"><span class="arr">&rarr;</span> پچھلی خبر</span><span class="pn-title">${prev.title}</span></span></a></nav><section class="related"><h2 class="section-title">متعلقہ خبریں</h2><div class="related-grid">${rel}</div></section><section class="latest-mini"><h2 class="section-title">تازہ ترین خبریں</h2><ul class="latest-list">${latest}</ul></section></div>`;
  rest = rest.slice(0, aA) + articleHtml + rest.slice(aB, mA) + more + rest.slice(mB);
  const page = head + rest;
  // the old article may be linked as "previous news", but never in the head or the article itself
  const core = head + rest.slice(0, rest.indexOf('<!--more-news-->')).replace(/<!--nf:ticker-->[\s\S]*?<!--\/nf:ticker-->/, '');
  if (core.includes(oldSlug)) fail('old slug still inside new page head/article');
  if (core.includes(oldTitle)) fail('old title still inside new page head/article');
  if (!page.includes(`<link rel="canonical" href="${SITE}/post/${art.slug}">`)) fail('canonical not set');
  return page;
}

// ---- update an existing article page (mode=update) -----------------------------
export function updatePost(page, art) {
  const bA = page.indexOf('<div class="body" id="body">'); const bB = bA < 0 ? -1 : page.indexOf('</div></article>', bA);
  if (bA < 0 || bB < 0) fail('article body not found on the live page');
  const oldBody = page.slice(bA + '<div class="body" id="body">'.length, bB);
  let out = page.slice(0, bA) + '<div class="body" id="body">' + art.bodyHtml + page.slice(bB);
  out = out.replace(/"wordCount":\d+/, `"wordCount":${art.words}`);
  const oldDesc = (page.match(/<meta name="description" content="([^"]*)"/) || [])[1];
  if (oldDesc && art.excerpt && oldDesc !== esc(art.excerpt)) out = out.split(`content="${oldDesc}"`).join(`content="${esc(art.excerpt)}"`).split(`"description":"${oldDesc}"`).join(`"description":"${esc(art.excerpt)}"`);
  return { page: out, oldDesc: oldDesc || '', changed: oldBody !== art.bodyHtml };
}
export function liveBody(page) { const a = page.indexOf('<div class="body" id="body">'); const b = a < 0 ? -1 : page.indexOf('</div></article>', a); return a < 0 || b < 0 ? '' : page.slice(a + '<div class="body" id="body">'.length, b); }
export function replaceExcerpt(src, oldDesc, art) {
  if (!oldDesc || !art.excerpt || oldDesc === esc(art.excerpt)) return src;
  return src.split(oldDesc).join(esc(art.excerpt));
}

// ---- xml files --------------------------------------------------------------
export function updateFeed(x, art) {
  const t = pkt(art.published), u = `${SITE}/post/${art.slug}`;
  if (x.includes(`<link>${u}</link>`)) fail('feed already has this article');
  const item = `<item><title>${esc(art.title)}</title><link>${u}</link><guid isPermaLink="true">${u}</guid><pubDate>${t.rfc}</pubDate><description>${esc(art.excerpt)}</description><media:content url="https://static.wixstatic.com/media/${art.coverFile}" medium="image"/></item>`;
  const i = x.indexOf('<item>'); if (i < 0) fail('feed has no items');
  return x.slice(0, i).replace(/<lastBuildDate>[^<]*<\/lastBuildDate>/, `<lastBuildDate>${t.rfc}</lastBuildDate>`) + item + x.slice(i);
}
export function updateNewsSitemap(x, art) {
  const t = pkt(art.published), u = `${SITE}/post/${art.slug}`;
  if (x.includes(`<loc>${u}</loc>`)) fail('news sitemap already has this article');
  const e = `<url><loc>${u}</loc><news:news><news:publication><news:name>Nation Frame News</news:name><news:language>ur</news:language></news:publication><news:publication_date>${t.iso}</news:publication_date><news:title>${esc(art.title)}</news:title></news:news></url>\n`;
  const i = x.indexOf('<url>'); if (i < 0) { const j = x.indexOf('</urlset>'); return x.slice(0, j) + e + x.slice(j); }
  return x.slice(0, i) + e + x.slice(i);
}
export function updateSiteSitemap(x, art) {
  const t = pkt(art.published), u = `${SITE}/post/${art.slug}`;
  if (x.includes(`<loc>${u}</loc>`)) fail('site sitemap already has this article');
  const e = `<url><loc>${u}</loc><lastmod>${t.day}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority><image:image><image:loc>https://static.wixstatic.com/media/${art.coverFile}</image:loc><image:title>${esc(art.title)}</image:title></image:image></url>\n`;
  const i = x.indexOf(`<url><loc>${SITE}/post/`);
  let out = i >= 0 ? x.slice(0, i) + e + x.slice(i) : x.replace('</urlset>', e + '</urlset>');
  return out.replace(/(<url><loc>https:\/\/nationframe\.site\/(?:news\.html)?<\/loc><lastmod>)[^<]*/g, '$1' + t.day);
}
export function updateIndexSitemap(x, art) { const d = pkt(art.published).day; return x.replace(/<lastmod>[^<]*<\/lastmod>/g, `<lastmod>${d}</lastmod>`); }

// ---- Wix calls ----------------------------------------------------------------
async function wix(method, url, body, extra = {}) {
  const r = await fetch(url, { method, headers: { authorization: KEY, 'wix-account-id': ACC, ...(body && !extra.raw ? { 'content-type': 'application/json' } : {}), ...(extra.headers || {}) }, body: body ? (extra.raw ? body : JSON.stringify(body)) : undefined });
  const txt = await r.text(); let data; try { data = JSON.parse(txt); } catch { data = txt; }
  return { status: r.status, data };
}
async function importCover(url, alt) {
  const r = await fetch('https://www.wixapis.com/site-media/v1/files/import', { method: 'POST', headers: { authorization: KEY, 'wix-site-id': SITE_ID, 'content-type': 'application/json' }, body: JSON.stringify({ url, mimeType: 'image/jpeg', displayName: alt.slice(0, 60) + '.jpg' }) });
  const d = await r.json().catch(() => ({}));
  const id = d && d.file && d.file.id; if (r.status !== 200 || !id) fail('cover import failed: ' + r.status + ' ' + JSON.stringify(d).slice(0, 200));
  return id;
}

// ---- main ---------------------------------------------------------------------
export async function main() {
  fs.mkdirSync(OUT, { recursive: true }); fs.mkdirSync(WORK, { recursive: true });
  try {
    if (!KEY || !ACC) fail('WIX_PUBLISH_KEY / WIX_ACCOUNT_ID secrets missing');
    let raw = process.env.ARTICLE_JSON || '';
    if (!raw && process.env.ARTICLE_B64) raw = Buffer.from(process.env.ARTICLE_B64, 'base64').toString('utf8');
    if (!raw && process.env.ARTICLE_FILE) raw = fs.readFileSync(process.env.ARTICLE_FILE, 'utf8');
    if (!raw && process.env.ARTICLE_URL) { const r = await fetch(process.env.ARTICLE_URL, { headers: { 'x-cron-secret': process.env.CRON_SECRET || '' } }); if (r.status !== 200) fail('article fetch ' + r.status); raw = await r.text(); }
    if (!raw) fail('no article given');
    const art = normArticle(JSON.parse(raw)); report.slug = art.slug; report.url = `${SITE}/post/${art.slug}`;
    step(`article: ${art.slug} (${art.words} words, ${art.category})`);

    // 1. current file list
    const L = await wix('GET', `https://www.wixapis.com/headless-business-setup/v1/headless-business/${SITE_ID}/files`);
    if (L.status !== 200 || !L.data.files) fail('file list failed: ' + L.status);
    const list = L.data.files.filter((f) => f.path !== 'wix.config.json');
    step(`site has ${list.length} files (revision ${L.data.revision})`);
    const exists = list.some((f) => f.path === `post/${art.slug}/index.html`);
    if (!UPDATE && exists) fail('an article with this slug already exists');
    if (UPDATE && !exists) fail('update: the live article post/' + art.slug + ' was not found (nothing changed)');

    // 2. full copy of the current site
    const zip = path.join(WORK, 'current.zip'), dir = path.join(WORK, 'site');
    execFileSync('curl', ['-sSL', '--fail', '-o', zip, '-H', `Authorization: ${KEY}`, '-H', `wix-account-id: ${ACC}`, `https://www.wix.com/_api/wixstro-deployments/v1/instant-sites/${SITE_ID}/download.zip`]);
    fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
    execFileSync('unzip', ['-q', zip, '-d', dir]);
    fs.copyFileSync(zip, path.join(OUT, 'site-before.zip'));
    const missing = list.filter((f) => { const p = path.join(dir, f.path); return !fs.existsSync(p) || fs.statSync(p).size !== f.size; });
    if (missing.length) fail(`downloaded copy does not match the live file list (${missing.length} differ, e.g. ${missing.slice(0, 3).map((f) => f.path).join(', ')})`);
    step('downloaded full copy, every file matches the live list');
    const rd = (p) => fs.readFileSync(path.join(dir, p), 'utf8');

    let changed;
    if (UPDATE) {
      const up = updatePost(rd(`post/${art.slug}/index.html`), art);
      if (!up.changed && !up.oldDesc) fail('update: nothing to change');
      changed = { [`post/${art.slug}/index.html`]: up.page };
      for (const p of ['index.html', 'feed.xml', 'news.html']) { if (!fs.existsSync(path.join(dir, p))) continue; const src = rd(p); const nx = replaceExcerpt(src, up.oldDesc, art); if (nx !== src) changed[p] = nx; }
      step('update: body ' + (up.changed ? 'replaced' : 'same') + ', files: ' + Object.keys(changed).join(', '));
    } else {
    // 3. cover image
    if (!art.coverFile) { if (!art.coverUrl) fail('no cover image'); art.coverFile = MODE === 'live' ? await importCover(art.coverUrl, art.coverAlt) : '502a78_dryrun00000000000000000000000~mv2.jpg'; }
    if (!/^[\w-]+~mv2\.(jpe?g|png|webp)$/i.test(art.coverFile)) fail('cover file id looks wrong: ' + art.coverFile);
    step('cover: ' + art.coverFile);

    // 4. build changed files
    const homeSrc = rd('index.html'), home = parseHome(homeSrc);
    const feedSrc = rd('feed.xml'); const feedDesc = {};
    for (const m of feedSrc.matchAll(/<link>https:\/\/nationframe\.site\/post\/([^<]+)<\/link>[\s\S]*?<description>([\s\S]*?)<\/description>/g)) feedDesc[m[1]] = m[2];
    const tplPath = `post/${home.lead.slug}/index.html`;
    if (!fs.existsSync(path.join(dir, tplPath))) fail('template page missing: ' + tplPath);
    changed = {
      [`post/${art.slug}/index.html`]: buildPost(rd(tplPath), art, home, feedDesc),
      'index.html': updateHome(homeSrc, art, feedDesc),
      'feed.xml': updateFeed(feedSrc, art),
      'sitemap-news.xml': updateNewsSitemap(rd('sitemap-news.xml'), art),
      'sitemap-site.xml': updateSiteSitemap(rd('sitemap-site.xml'), art),
      'sitemap-index.xml': updateIndexSitemap(rd('sitemap-index.xml'), art),
    };
    }
    // 5. safety checks
    for (const [p, s] of Object.entries(changed)) {
      const before = fs.existsSync(path.join(dir, p)) ? fs.statSync(path.join(dir, p)).size : 0;
      const after = Buffer.byteLength(s);
      if (before && after < before * 0.9) fail(`${p} would shrink too much (${before} -> ${after})`);
      if (p.endsWith('.xml') && !/^<\?xml/.test(s)) fail(p + ' is not valid xml start');
      if (p.endsWith('.html') && !/<\/html>\s*$/.test(s)) fail(p + ' is cut off');
      report.steps.push(`${p}: ${before} -> ${after} bytes`);
    }
    for (const k of ['adsense', 'google-site-verification', 'nf:ticker', 'nf:lead', 'nf:latest', 'nf:wx', 'nf:jobs']) if (!UPDATE && homeSrc.includes(k) && !changed['index.html'].includes(k)) fail('homepage lost ' + k);
    fs.mkdirSync(path.join(OUT, 'changed'), { recursive: true });
    for (const [p, s] of Object.entries(changed)) { const f = path.join(OUT, 'changed', p); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, s); }
    for (const [p, s] of Object.entries(changed)) { const f = path.join(dir, p); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, s); }
    const allPaths = [...new Set([...list.map((f) => f.path), ...Object.keys(changed)])];
    const lost = list.filter((f) => !fs.existsSync(path.join(dir, f.path)));
    if (lost.length) fail('files would be lost: ' + lost.length);
    step(`ready: ${allPaths.length} files (was ${list.length}), nothing removed`);

    if (MODE !== 'live' && MODE !== 'update') { report.ok = true; step('dry run: nothing was sent to the website'); return; }

    // 6. upload the full set (merge done above)
    const cfg = allPaths.map((p) => `form = "files=@${path.join(dir, p).replace(/"/g, '\\"')};filename=${p.replace(/"/g, '\\"')}"`).join('\n');
    fs.writeFileSync(path.join(WORK, 'curl.cfg'), cfg);
    const res = execFileSync('curl', ['-sS', '-X', 'POST', '-K', path.join(WORK, 'curl.cfg'), '-H', `Authorization: ${KEY}`, '-H', `wix-account-id: ${ACC}`, '-w', '\n%{http_code}', `https://www.wixapis.com/headless-business-setup/v1/headless-business/${SITE_ID}/drop?campaign=mcp&agent=framo-publisher`], { maxBuffer: 1e7 }).toString();
    const code = res.trim().split('\n').pop();
    if (code !== '200') fail('upload failed: HTTP ' + code + ' ' + res.slice(0, 200));
    step('uploaded to Wix');
    // 7. check the live page
    let live = false;
    for (let i = 0; i < 18 && !live; i++) { await new Promise((r) => setTimeout(r, 10000)); const r = await fetch(report.url + '?v=' + Date.now()); const t = r.status === 200 ? await r.text() : ''; live = t.includes(esc(art.title).slice(0, 40)) && (!UPDATE || liveBody(t) === art.bodyHtml); }
    if (!live) fail(UPDATE ? 'uploaded, but the corrected text did not show on the live page within 3 minutes' : 'uploaded, but the article page did not open within 3 minutes');
    const L2 = await wix('GET', `https://www.wixapis.com/headless-business-setup/v1/headless-business/${SITE_ID}/files`);
    const n2 = (L2.data.files || []).length; if (n2 < list.length) fail(`after upload the site has fewer files (${n2} < ${list.length})`);
    step('live page opens; site now has ' + n2 + ' files');
    const ix = await fetch(`https://api.indexnow.org/indexnow?url=${encodeURIComponent(report.url)}&key=${INDEXNOW_KEY}`);
    step('IndexNow: HTTP ' + ix.status);
    report.ok = true;
  } catch (e) {
    if (!report.problems.includes(e.message)) report.problems.push(String(e.message || e));
  } finally {
    fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
    if (process.env.CALLBACK_URL) { try { await fetch(process.env.CALLBACK_URL, { method: 'POST', headers: { 'content-type': 'application/json', 'x-cron-secret': process.env.CRON_SECRET || '' }, body: JSON.stringify({ requestId: process.env.REQUEST_ID || '', ...report }) }); } catch {} }
    if (!report.ok) process.exitCode = 1;
  }
}
if (process.argv[1] && process.argv[1].endsWith('publish-article.mjs')) main();
