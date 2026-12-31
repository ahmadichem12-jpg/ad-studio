/* Studio-webbappen (G Studio-layout): meny med brand-väljare till vänster, arbetsyta i mitten, Claude till höger.
   Rutter: #hq | #lab/video/<TAGG>/<KOD> (AI Editing) | #todo | #produce[/static/<TAGG>/<KOD>|/steps|/voices]
           #swaps/(library|mine|characters|rooms) | #brand/(catalog|personas|knowledge...) | #keys | #settings | #knowledge/... */
let T = {}, LANG = localStorage.lang || 'sv', ME = null, SETTINGS = null, TOKEN = localStorage.studio_token || '';
let BRANDS = [], SHOPS = [], SHOP = localStorage.shop || '', BRAND = localStorage.brand || '', BATCHES = { video: [], static: [] }, JOBS = { kors_nu: [], senaste: [] };
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const t = (k, vars = {}) => { let v = k.split('.').reduce((o, p) => (o || {})[p], T); if (v === undefined) v = k; return String(v).replace(/\{(\w+)\}/g, (_, n) => vars[n] ?? ''); };
const toast = m => { const d = document.createElement('div'); d.className = 'toast'; d.textContent = m; document.body.appendChild(d); setTimeout(() => d.remove(), 2600); };
const fmt = s => s ? s.replace('T', ' ').slice(0, 16) : '';

async function api(path, opts = {}) {
  const h = { ...(opts.headers || {}) };
  if (TOKEN) h.Authorization = 'Bearer ' + TOKEN;
  if (opts.body && !(opts.body instanceof FormData)) { h['Content-Type'] = 'application/json'; opts.body = JSON.stringify(opts.body); }
  const r = await fetch(path, { ...opts, headers: h });
  if (r.status === 401) { const tk = prompt(t('token_prompt')); if (tk) { TOKEN = tk.trim(); localStorage.studio_token = TOKEN; document.cookie = 'studio_token=' + TOKEN + ';path=/;SameSite=Lax'; return api(path, opts); } throw new Error('401'); }
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch { } toast('⚠ ' + m); throw new Error(m); }
  return r.json();
}
const mediaUrl = (lab, kod, p) => `/media/${lab}/${kod}/${p}` + (TOKEN ? `?token=${encodeURIComponent(TOKEN)}` : '');
const brandImg = (tagg, kind, f) => `/media-brand/${tagg}/${kind}/${encodeURIComponent(f)}` + (TOKEN ? `?token=${encodeURIComponent(TOKEN)}` : '');

async function loadLang() { T = await api('/api/i18n/' + LANG); $('#lang').value = LANG; $$('[data-i18n]').forEach(e => e.textContent = t(e.dataset.i18n)); $('#csend').textContent = t('send'); $('#ctext').placeholder = t('claude_placeholder'); }
$('#lang').onchange = async e => { LANG = e.target.value; localStorage.lang = LANG; await loadLang(); route(); };

/* ---------- brand & meny ---------- */
/* Brand (SHOP, t.ex. norwik) -> produkt (BRAND = taggen, t.ex. P007) -> batch. Tom BRAND = alla produkter i brandet. */
const curBrand = () => BRANDS.find(b => b.tagg === BRAND) || null;
const curShop = () => SHOPS.find(s => s.id === SHOP) || null;
const shopOf = tagg => SHOPS.find(s => s.produkter.includes(tagg)) || null;
const shopTags = () => { const s = curShop(); return s ? s.produkter : BRANDS.map(b => b.tagg); };
const inBrand = b => BRAND ? b.tagg === BRAND : !SHOP || shopTags().includes(b.tagg);
const prodName = tagg => { const b = BRANDS.find(x => x.tagg === tagg); return tagg + (b && b.produkt ? ' · ' + b.produkt : ''); };
const batchNr = b => +(b.kod.match(/-batch(\d+)/) || [])[1] || 0;
const initials = s => (s || '?').replace(/[^a-zA-Z0-9åäöÅÄÖ]/g, '').slice(0, 2).toUpperCase();
function pick(shop, tagg) {
  BRAND = tagg || ''; SHOP = tagg ? (shopOf(tagg) || { id: '' }).id : shop || '';
  localStorage.brand = BRAND; localStorage.shop = SHOP; brandCard(); nav(); statusBar();
}
/* Knappar för att välja produkt när en sida behöver exakt en. */
const productPick = () => `<div class="card"><div class="muted" style="margin-bottom:10px">${t('pick_product_first')}</div><div class="row">${shopTags().map(x => `<button data-pickprod="${esc(x)}">${esc(prodName(x))}</button>`).join('')}${SHOP ? `<a href="#keys/product"><button>＋ ${t('new_product')}</button></a>` : ''}</div></div>`;
document.addEventListener('click', e => { const x = e.target.closest('[data-pickprod]'); if (x) { pick('', x.dataset.pickprod); route(); } });
function brandCard() {
  const b = curBrand(), s = curShop(), namn = s ? s.namn : b ? b.tagg : t('all_brands');
  $('#brandcard').innerHTML = `<div class="av" style="background:${s || b ? hue(s ? s.id : b.tagg) : '#444'}">${s || b ? initials(namn) : '∗'}</div><div><div class="nm">${esc(namn)}</div><div class="tg">${b ? esc(prodName(b.tagg)) : s ? `${s.produkter.length} ${t('products_n')}` : SHOPS.length + ' brands'}</div></div><span class="caret">⌄</span>`;
  $('#brandcard').onclick = e => {
    if ($('.brandmenu')) { $('.brandmenu').remove(); return; }
    const m = document.createElement('div'); m.className = 'brandmenu';
    const antal = x => x.batcher.video + x.batcher.static;
    const av = (bg, txt) => `<span style="background:${bg};width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;color:#fff;flex:none">${txt}</span>`;
    const prod = x => `<a class="prod" data-p="${esc(x.tagg)}">${esc(prodName(x.tagg))}<small>${antal(x)}</small></a>`;
    const utan = BRANDS.filter(x => !shopOf(x.tagg));
    m.innerHTML = `<a data-s="">${av('#444', '∗')}${t('all_brands')}</a>` +
      SHOPS.map(x => { const ps = BRANDS.filter(b => x.produkter.includes(b.tagg)); return `<a data-s="${esc(x.id)}">${av(hue(x.id), esc(initials(x.namn)))}<b>${esc(x.namn)}</b><small>${ps.reduce((n, b) => n + antal(b), 0)}</small></a>${ps.map(prod).join('')}<a class="prod add" data-np="${esc(x.id)}">＋ ${t('new_product')}</a>`; }).join('') +
      (utan.length ? `<div class="sec" style="padding:8px 12px 2px;margin:0">${t('no_brand')}</div>${utan.map(prod).join('')}` : '') +
      `<a data-new="1">＋ ${t('new_brand')}</a>`;
    $('#brandcard').appendChild(m); e.stopPropagation();
    m.querySelectorAll('a').forEach(a => a.onclick = ev => {
      ev.stopPropagation(); m.remove(); const d = a.dataset;
      if (d.new) { location.hash = '#keys/new'; return; }
      if (d.np) { pick(d.np, ''); if (location.hash === '#keys/product') route(); else location.hash = '#keys/product'; return; }
      pick(d.s, d.p);
      if (/^#(lab\/video|produce\/(static|edit))\/.+\/|^#keys\/(new|product)/.test(location.hash)) location.hash = '#hq'; else route();
    });
  };
}
document.addEventListener('click', () => { const m = $('.brandmenu'); if (m) m.remove(); });
function hue(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h} 55% 42%)`; }

function nav() {
  const h = location.hash || '#hq';
  const todo = todoCount();
  const items = [
    ['#hq', '⌂', t('nav.hq')], ['#lab/video', '✎', t('nav.editing')], ['#todo', '☑', t('nav.todo'), todo], ['grp:produce', '▣', t('nav.produce')], ['#produce/create', '', 'Create', 0, 1], ['#produce/edit', '', 'Edit', 0, 1], ['#produce/review', '', 'Review', 0, 1], ['#produce/translations', '', 'Translations', 0, 1], ['#produce/publish', '', 'Publish', 0, 1],
    ['grp:swaps', '⇄', 'Swaps'], ['#swaps/library', '', 'Library', 0, 1], ['#swaps/mine', '', 'Mine', 0, 1], ['#swaps/characters', '', 'Characters', 0, 1], ['#swaps/rooms', '', 'Rooms', 0, 1],
    ['grp:brand', '◆', 'Brand'], ['#brand/catalog', '', 'Catalog', 0, 1], ['#brand/personas', '', 'Personas', 0, 1], ['#knowledge', '', t('knowledge'), 0, 1],
    ['#keys', '⚿', t('nav.keys')]];
  $('#nav').innerHTML = items.map(([href, ic, label, n, sub]) => href.startsWith('grp:') ? `<a class="grp"><span class="ic">${ic}</span>${label}<span class="caret">⌄</span></a>` :
    `<a href="${href}" class="${sub ? 'sub' : ''} ${h.startsWith(href) || (href === '#hq' && h === '#') ? 'active' : ''}"><span class="ic">${ic}</span>${label}${n ? `<span class="count">${n}</span>` : ''}</a>`).join('');
  $('#bellcount').textContent = todo || '';
}
function todoCount() { return BATCHES.video.concat(BATCHES.static).filter(inBrand).reduce((n, b) => n + b.oppna_anteckningar + (b.publicering && b.publicering.status === 'queued' ? 1 : 0), 0); }

async function refreshData() {
  const [shops, brands, v, s, j] = await Promise.all([api('/api/shops'), api('/api/brands'), api('/api/batches?lab=video&max_antal=500'), api('/api/batches?lab=static&max_antal=500'), api('/api/jobs')]);
  SHOPS = shops; BRANDS = brands; BATCHES = { video: v, static: s }; JOBS = j;
  if (BRAND && !BRANDS.find(b => b.tagg === BRAND)) BRAND = '';
  if (BRAND) SHOP = (shopOf(BRAND) || { id: '' }).id;
  else if (!curShop()) SHOP = SHOPS.length === 1 && localStorage.shop === undefined ? SHOPS[0].id : '';
  brandCard(); nav(); statusBar();
}
function statusBar() {
  const running = JOBS.kors_nu.filter(j => !j.kod || inBrand({ tagg: j.kod.split('-')[0] }));
  const queued = BATCHES.video.concat(BATCHES.static).filter(b => inBrand(b) && b.publicering && b.publicering.status === 'queued');
  const n = running.length + queued.length;
  $('#jobbar .dot').className = 'dot' + (JOBS.kors_nu.length ? ' on' : '');
  $('#jobtext').textContent = JOBS.kors_nu.length ? `${JOBS.kors_nu.length} ${t('running')}` : '';
  $('#statusbar').innerHTML = n ? `<span>${n} ${t('in_progress_brand')}</span>` +
    running.map(j => `<span class="chipjob"><span class="dot on" style="width:7px;height:7px;border-radius:50%;background:var(--ok)"></span>${esc(j.namn)} · ${esc(j.kod || '')}<span class="x" data-stopjob="${j.id}">✕ ${t('cancel')}</span></span>`).join('') +
    queued.map(b => `<span class="chipjob">🚀 ${t('awaiting_publish')}: ${b.kod}<span class="x" data-cancelpub="${b.lab}/${b.kod}">✕ ${t('cancel')}</span></span>`).join('') : '';
  $$('[data-stopjob]').forEach(x => x.onclick = async () => { await api(`/api/jobs/${x.dataset.stopjob}/stop`, { method: 'POST' }); refreshData(); });
  $$('[data-cancelpub]').forEach(x => x.onclick = async () => { await api(`/api/batches/${x.dataset.cancelpub}/publish/cancel`, { method: 'POST' }); await refreshData(); route(); });
}
function crumb(parts) { $('#crumb').innerHTML = parts.map((p, i) => (i ? '<span class="sep">/</span>' : '') + (i === parts.length - 1 ? `<b>${esc(p)}</b>` : `<span>${esc(p)}</span>`)).join('') + '<span class="help" title="?">?</span>'; }
const brandLabel = () => { const s = curShop(); return [s && s.namn, BRAND && prodName(BRAND)].filter(Boolean).join(' / ') || t('all_brands'); };

/* ---------- Headquarters ---------- */
async function hqView() {
  crumb([t('nav.hq'), brandLabel()]); document.body.classList.add('nolist');
  const bs = BATCHES.video.concat(BATCHES.static).filter(inBrand);
  const tasks = await api('/api/tasks').catch(() => []);
  const b = curBrand();
  const cnt = s => bs.filter(x => x.status === s).length;
  $('#content').innerHTML = `<div class="row top"><div><h2>${esc(curShop() ? curShop().namn : b ? b.tagg : t('all_brands'))} <span class="muted">${b && curShop() ? esc(prodName(b.tagg)) : ''}</span></h2><span class="muted">${t('hq_sub')}</span></div><div class="row">${SHOP ? `<a href="#keys/product"><button>＋ ${t('new_product')}</button></a>` : `<a href="#keys/new"><button>＋ ${t('new_brand')}</button></a>`}<button class="primary" id="hq_new">＋ ${t('new_batch')}</button>${b ? `<a href="#knowledge/products/${b.tagg}"><button>${t('brand_profile')}</button></a>` : ''}</div></div>
  <div class="kpi">${[['batches', bs.length], ['open_notes', bs.reduce((n, x) => n + x.oppna_anteckningar, 0)], ['status.review', cnt('review')], ['status.approved', cnt('approved')], ['status.published', cnt('published') + cnt('queued')]].map(([k, n]) => `<div class="card"><div class="n">${n}</div><div class="muted">${t(k)}</div></div>`).join('')}</div>
  ${BRAND ? '' : `<div class="grid3" style="margin-top:14px">${shopTags().map(prodCard).join('') || `<div class="card muted">${t('no_products')}</div>`}</div>`}
  <div class="grid2" style="margin-top:14px"><div class="card"><h3>${t('latest_batches')}</h3>${bs.slice(0, 8).map(x => `<div class="note"><a href="${x.lab === 'video' ? '#lab/video' : '#produce/static'}/${x.tagg}/${x.kod}"><b>${x.kod}</b></a> ${x.namn ? '· ' + esc(x.namn) : ''} <span class="badge ${x.status}">${t('status.' + x.status)}</span> <span class="muted">${x.lab} · ${fmt(x.andrad)}</span></div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}</div>
  <div class="card"><h3>${t('latest_tasks')}</h3>${tasks.slice(0, 8).map(x => `<div class="note"><b>${esc(x.uppgift.slice(0, 80))}</b> <span class="badge">${x.status}</span> <span class="muted">${fmt(x.start)} ${x.kod || ''}</span></div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}</div></div>`;
  $('#hq_new').onclick = () => newBatchForm('video');
  $$('[data-newin]').forEach(x => x.onclick = () => newBatchForm('video', x.dataset.newin));
}
/* En produkt med alla sina batcher i nummerordning. */
function prodCard(tagg) {
  const bs = BATCHES.video.concat(BATCHES.static).filter(x => x.tagg === tagg).sort((a, b) => batchNr(a) - batchNr(b) || a.kod.localeCompare(b.kod));
  const s = SHOP ? null : shopOf(tagg);
  return `<div class="card"><div class="row" style="justify-content:space-between"><h3 style="margin:0">${esc(prodName(tagg))}</h3><button class="icon" data-newin="${esc(tagg)}" title="${t('new_batch')}">＋</button></div>${s ? `<div class="muted">${esc(s.namn)}</div>` : ''}
    ${bs.map(x => `<div class="note"><a href="${x.lab === 'video' ? '#lab/video' : '#produce/static'}/${x.tagg}/${x.kod}"><b>${esc(x.kod.slice(tagg.length + 1).replace(/^batch(\d+)/, 'Batch $1'))}</b></a> ${x.namn ? '· ' + esc(x.namn) : ''} <span class="badge ${x.status}">${t('status.' + x.status)}</span></div>`).join('') || `<div class="muted" style="margin-top:8px">${t('no_batches')}</div>`}</div>`;
}

/* ---------- batch-lista (AI Editing / Producera) ---------- */
function batchList(lab) {
  const cur = location.hash.split('/')[3];
  const bs = BATCHES[lab].filter(inBrand);
  const review = bs.filter(b => b.oppna_anteckningar || (b.status === 'review'));
  const rest = bs.filter(b => !review.includes(b));
  const item = b => { const vs = Object.keys(b.varianter); const g = b.godkanda.length; return `<a href="${lab === 'video' ? '#lab/video' : '#produce/static'}/${b.tagg}/${b.kod}" class="bitem ${b.kod === cur ? 'active' : ''}"><span class="st ${b.jobb_kors ? 'run' : b.oppna_anteckningar ? 'warn' : vs.length && g === vs.length ? 'ok' : ''}"></span><b>${b.kod}</b>${b.namn ? `<small>${esc(b.namn)}</small>` : ''}<small>${vs.length} ${lab === 'video' ? t('hooks') : t('statics')} · ${g}/${vs.length} ${t('approved_short')}${b.oppna_anteckningar ? ` · ${b.oppna_anteckningar} 📝` : ''}</small></a>`; };
  const grupp = BRAND ? rest.map(item).join('') : shopTags().map(x => { const g = rest.filter(b => b.tagg === x).sort((a, b) => batchNr(a) - batchNr(b)); return `<div class="row" style="justify-content:space-between;margin-top:12px;flex-wrap:nowrap"><b style="font-size:13px">${esc(prodName(x))}</b><button class="icon" data-newin="${esc(x)}" title="${t('new_batch')}">＋</button></div>${g.map(item).join('')}`; }).join('');
  $('#list').innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:8px"><span class="sec" style="margin:0">${t('to_review')}</span><button class="icon" id="newb" title="${t('new_batch')}">＋</button></div>${review.map(item).join('') || `<div class="muted" style="padding:6px 10px;font-size:13px">${t('nothing_here')}</div>`}
    <div class="sec" style="margin-top:18px">${t('open_now')}</div>${grupp || `<div class="muted" style="padding:6px 10px;font-size:13px">${t('nothing_here')}</div>`}`;
  $('#newb').onclick = () => newBatchForm(lab);
  $$('#list [data-newin]').forEach(x => x.onclick = () => newBatchForm(lab, x.dataset.newin));
}
function newBatchForm(lab, tagg0) {
  document.body.classList.remove('nolist'); batchList(lab);
  const tagg1 = tagg0 || BRAND || (shopTags().length === 1 ? shopTags()[0] : '');
  $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>${t('new_batch')} · ${t(lab + '_lab')}</h3>
   <label class="l">${t('product_and_batch')}</label><div class="row" style="margin-bottom:8px">${shopTags().map(x => `<button class="pill ${x === tagg1 ? 'on' : ''}" data-fill="${esc(x)}">${esc(prodName(x))}</button>`).join('')}</div><input id="nb_tag" value="${esc(tagg1)}" placeholder="P009 / P009 batch 2"><label class="l">${t('name_optional')}</label><input id="nb_name" placeholder="t.ex. UGC-hooks vinter">
   <label class="l">${t('brief')}</label><textarea id="nb_brief" placeholder="${t('brief_placeholder')}"></textarea><div class="row" style="margin-top:10px"><button class="primary" id="nb_go">${t('create')}</button></div></div>`;
  $$('[data-fill]').forEach(x => x.onclick = () => { $('#nb_tag').value = x.dataset.fill; $$('[data-fill]').forEach(y => y.classList.toggle('on', y === x)); });
  $('#nb_go').onclick = async () => {
    const tagg = $('#nb_tag').value.trim(); if (!tagg) return;
    const nb = await api('/api/batches', { method: 'POST', body: { tagg, kod: '', lab, brief: $('#nb_brief').value } });
    if (nb.fanns) toast(t('batch_opened', { kod: nb.kod }));
    else if ($('#nb_name').value.trim()) await api(`/api/batches/${lab}/${nb.kod}/name`, { method: 'PUT', body: { namn: $('#nb_name').value.trim() } });
    await refreshData(); location.hash = `${lab === 'video' ? '#lab/video' : '#produce/static'}/${nb.tagg}/${nb.kod}`;
  };
}

/* ---------- batchvy ---------- */
let B = null, SEL = {}, VAR = null, TAB = 'stage', OV = { safe: false, feed: false, reels: false }, COMPARE = null;
async function batchView(lab, kod) {
  B = await api(`/api/batches/${lab}/${kod}`);
  const vs = Object.keys(B.varianter);
  if (!VAR || !vs.includes(VAR)) VAR = vs[0] || null;
  const c = $('#content');
  const openNotes = B.anteckningar.filter(n => n.status === 'open').length;
  const allApproved = vs.length && vs.every(v => B.godkanda[v]);
  const pub = B.publicering, name = (B.extra['namn.txt'] || '').trim();
  crumb([lab === 'video' ? t('nav.editing') : t('nav.produce'), brandLabel(), kod + (name ? ' · ' + name : '')]);
  c.innerHTML = `<div class="vpills">${vs.map(v => `<span class="vpill ${v === VAR ? 'on' : ''}" data-v="${v}"><span class="d ${B.godkanda[v] ? 'ok' : ''}"></span><b>${v}</b>${B.godkanda[v] ? `<span class="g">${t('approved_short')} ✓</span>` : `<span class="muted" style="font-size:12px">${B.varianter[v].length} v</span>`}</span>`).join('')}
      ${!vs.length ? `<span class="muted">${t('no_exports', { kod })}</span>` : ''}</div>
    <div class="vtools">
      ${lab === 'video' ? `<button id="original">👁 ${t('original')}</button><button id="translate">🌍 Translate</button>` : ''}
      <button id="rename">✎ ${t('name')}</button><button id="upload">⬆ ${t('upload_short')}</button>
      <button id="donotes" ${openNotes ? '' : 'disabled'}>✨ ${t('do_notes_short')} (${openNotes})</button>
      ${pub && pub.status === 'done' ? `<span class="badge published">🚀 ${t('published')}</span>` : pub && pub.status === 'queued' ? `<span class="badge queued">🚀 ${t('awaiting_publish')}</span>` : `<button id="publish" ${allApproved ? '' : 'disabled'} class="${allApproved ? 'primary' : ''}">🚀 ${t('publish_short')}</button>`}
      <button id="delete" class="danger">🗑 ${t('delete_short')}</button>
    </div>
    <div class="tabs">${[['stage', t('preview')], ['files', t('files')], ['laget', 'LÄGET'], ['jobs', t('jobs')]].map(([x, l]) => `<a href="javascript:void(0)" data-tab="${x}" class="${TAB === x ? 'active' : ''}">${l}</a>`).join('')}</div>
    <div id="tab"></div>`;
  c.querySelectorAll('[data-v]').forEach(p => p.onclick = () => { VAR = p.dataset.v; COMPARE = null; TAB = 'stage'; batchView(lab, kod); });
  c.querySelectorAll('[data-tab]').forEach(a => a.onclick = () => { TAB = a.dataset.tab; renderTab(lab, kod); });
  $('#upload').onclick = () => uploadDialog(lab, kod);
  $('#rename').onclick = async () => { const n = prompt(t('name'), name); if (n === null) return; await api(`/api/batches/${lab}/${kod}/name`, { method: 'PUT', body: { namn: n } }); await refreshData(); batchView(lab, kod); };
  $('#donotes').onclick = async () => { let r = await api(`/api/batches/${lab}/${kod}/apply-notes`, { method: 'POST', body: {} }); if (r.status === 'kräver godkännande') { if (confirm(t('cost_confirm', { cost: r.uppskattning || r.kostnad }))) r = await api(`/api/batches/${lab}/${kod}/apply-notes`, { method: 'POST', body: { godkann_kostnad: true } }); else return; } claudeSys(`${t('task')} ${r.id || r.status}: ${t('doing_notes', { kod })}`); if (r.id) watchTask(r.id); };
  if ($('#publish')) $('#publish').onclick = async () => { const r = await api(`/api/batches/${lab}/${kod}/publish`, { method: 'POST' }); toast(r.status); await refreshData(); batchView(lab, kod); };
  $('#delete').onclick = async () => { if (confirm(t('confirm_delete'))) { await api(`/api/batches/${lab}/${kod}`, { method: 'DELETE' }); await refreshData(); location.hash = lab === 'video' ? '#lab/video' : '#produce'; } };
  if ($('#translate')) $('#translate').onclick = () => { const l = prompt(t('translate_to')); if (l) runStep(lab, kod, 'oversatt', [l], true); };
  if ($('#original')) $('#original').onclick = () => { const raw = B.filer.filter(f => /^raw\/.*\.(mp4|mov|webm)$/i.test(f.fil)); if (!raw.length) return toast(t('no_raw')); $('#tab').innerHTML = `<div class="card"><h3>${t('original')} · raw/</h3><div class="compare">${raw.slice(0, 4).map(f => `<div><video src="${mediaUrl(lab, kod, f.fil)}" controls style="width:100%;border-radius:10px;background:#000"></video><div class="muted" style="font-size:12px">${esc(f.fil)}</div></div>`).join('')}</div></div>`; };
  renderTab(lab, kod);
  claudeCtx();
}
async function runStep(lab, kod, steg, argument, cost) {
  let r = await api(`/api/batches/${lab}/${kod}/produktion`, { method: 'POST', body: { steg, argument } });
  if (r.status === 'kräver godkännande') { if (!confirm(t('cost_confirm', { cost: r.uppskattning || r.kostnad }))) return; r = await api(`/api/batches/${lab}/${kod}/produktion`, { method: 'POST', body: { steg, argument, godkann_kostnad: true } }); }
  toast(`${steg}: ${r.status}`); await refreshData();
  if (r.jobb_id) { TAB = 'jobs'; renderTab(lab, kod); }
}
function renderTab(lab, kod) { $$('[data-tab]').forEach(a => a.classList.toggle('active', a.dataset.tab === TAB)); ({ stage: stageTab, files: filesTab, laget: lagetTab, jobs: jobsTab })[TAB](lab, kod); }

function stageTab(lab, kod) {
  if (!VAR) { $('#tab').innerHTML = `<div class="card"><div class="muted">${t('no_exports', { kod })}</div><div class="row" style="margin-top:10px">${lab === 'video' ? `<button data-step="plan">${t('plan')}</button><button data-step="bygg" class="primary">${t('build')}</button>` : `<button data-step="static_generera" data-cost="1" class="primary">${t('generate')}</button>`}<button id="askclaude">✦ ${t('ask_claude_edit')}</button></div></div>`; $$('[data-step]').forEach(b => b.onclick = () => runStep(lab, kod, b.dataset.step, [], !!b.dataset.cost)); $('#askclaude').onclick = () => { $('#ctext').value = t('claude_edit_prompt', { kod }); $('#ctext').focus(); }; return; }
  const versions = B.varianter[VAR];
  const sel = SEL[VAR] || versions[versions.length - 1].fil;
  const ver = versions.find(x => x.fil === sel);
  const appr = B.godkanda[VAR], isAppr = appr && appr.fil === sel;
  const notes = B.anteckningar.filter(n => n.fil === sel);
  const isVideo = lab === 'video';
  const changes = (() => { try { return JSON.parse(B.extra['changes.json'] || '{}')[VAR] || {}; } catch { return {}; } })();
  const player = (file, extraCls = '') => `<div class="player ${isVideo ? '' : 'static'} ${isAppr && file === sel ? 'appr' : ''} ${extraCls}" data-file="${file}">
      ${isVideo ? `<video src="${mediaUrl(lab, kod, 'Exports/' + file)}" playsinline preload="metadata"></video>` : `<img src="${mediaUrl(lab, kod, 'Exports/' + file)}">`}
      <div class="ov safe" style="display:${OV.safe ? 'block' : 'none'}"></div><div class="ov feed" style="display:${OV.feed ? 'block' : 'none'}"></div>
      <div class="ov reels" style="display:${OV.reels ? 'block' : 'none'}"><div class="r"><div>♡<br><small>12k</small></div><div>💬<br><small>84</small></div><div>➤</div><div>⋯</div></div><div class="b"><div class="u">${esc(brandLabel())}</div><div>${esc(B.extra['brief.md'] ? B.extra['brief.md'].split('\n')[0].slice(0, 60) : '…')}</div><div class="cta">Shop now ›</div></div></div>
      <div class="tag"><b>${VAR} · v${file.match(/_v(\d+)\./)[1]}</b>${B.godkanda[VAR] && B.godkanda[VAR].fil === file ? `<span class="g">${t('approved_short')} ✓</span>` : ''}</div>
      <a class="exp" href="${mediaUrl(lab, kod, 'Exports/' + file)}" target="_blank" title="${t('open_full')}">⤢</a>
      ${!isVideo && file === sel ? notes.filter(n => n.x != null).map(n => `<div class="pin ${n.status}" style="left:${n.x * 100}%;top:${n.y * 100}%" title="${esc(n.text)}">${n.status === 'open' ? '!' : '✓'}</div>`).join('') : ''}</div>`;
  $('#tab').innerHTML = `<div class="vhead"><span class="ttl">${VAR} · v${ver.version} <span class="muted" style="font-weight:400">${ver.storlek_kb} kB · ${fmt(ver.andrad)}</span></span>
      <select class="vsel" style="width:auto">${versions.map(x => `<option value="${x.fil}" ${x.fil === sel ? 'selected' : ''}>v${x.version}</option>`).join('')}</select>
      ${versions.length > 1 ? `<button id="cmp" class="${COMPARE ? 'pill on' : ''}">${t('compare')}</button>` : ''}
      ${isAppr ? `<span class="ok">✓ ${t('approved_short')}</span><button id="appr" class="icon">${t('undo')}</button>` : `<button id="appr" class="primary">✓ ${t('approve_short')}</button>`}
      ${B.jobb.running ? `<span class="muted">⏳ ${esc(B.jobb.jobb.namn)}</span><button id="stopjob" class="icon">${t('cancel')}</button>` : ''}
      ${isVideo ? `<button data-step="bygg">▶ ${t('build_short')}</button><button data-step="granska" data-cost="1">👁 ${t('review_short')}</button><button id="voice">🎙</button>` : `<button data-step="static_generera" data-cost="1">🎨 ${t('generate')}</button><button data-step="static_qa" data-cost="1">QA</button>`}</div>
    ${changes[ver.version] ? `<div class="muted" style="font-size:12px;margin:-4px 0 10px">${t('why_version', { n: ver.version })} ${esc(changes[ver.version])}</div>` : ''}
    <div class="stage">
      <div>${COMPARE ? `<div class="compare">${player(sel)}${player(COMPARE, 'cmpB')}</div>` : player(sel)}
        ${isVideo ? `<div class="pctl"><button class="pill" id="fprev">◀ ${t('frame')}</button><span class="time" id="ptime">0:00.00 / 0:00.00 · ${t('frame')} 0</span><button class="pill" id="fnext">${t('frame')} ▶</button><span class="muted">${t('show')}</span><button class="pill ${OV.safe ? 'on' : ''}" data-ov="safe">Safe zone</button><button class="pill ${OV.feed ? 'on' : ''}" data-ov="feed">Feed 4:5</button><button class="pill ${OV.reels ? 'on' : ''}" data-ov="reels">Reels UI</button></div><div class="timeline"></div>` : ''}
      </div>
      <div><div class="card"><h3>${t('notes')} <span class="muted" style="font-weight:400" id="pos">· ${isVideo ? '0.0' + t('seconds') : t('click_to_place')}</span></h3>
        <div class="row"><input class="ntext" placeholder="${t('note_placeholder')}"><button class="nadd primary">${t('add')}</button></div>
        <div class="notes">${notes.map(n => `<div class="note ${n.status}"><div class="meta">${isVideo ? n.sekund.toFixed(1) + 's' : n.x != null ? `x ${n.x.toFixed(2)} y ${n.y.toFixed(2)}` : ''} · ${esc(n.av)} · ${fmt(n.tid)}</div>
          <div class="${n.text.startsWith('[FAIL]') ? 'qa-FAIL' : n.text.startsWith('[WARN]') ? 'qa-WARN' : ''}">${esc(n.text)}</div>
          ${(n.svar || []).map(s => `<div class="svar">${esc(s.av)}: ${esc(s.text)}</div>`).join('')}
          <div class="row" style="margin-top:4px"><button data-n="${n.id}" data-act="${n.status === 'open' ? 'done' : 'open'}" class="icon" style="font-size:11px">${n.status === 'open' ? '✓ ' + t('mark_done') : t('reopen')}</button><button data-n="${n.id}" data-act="reply" class="icon" style="font-size:11px">${t('reply')}</button>${isVideo ? `<button data-seek="${n.sekund}" class="icon" style="font-size:11px">▶ ${n.sekund.toFixed(1)}s</button>` : ''}</div></div>`).join('') || `<div class="muted" style="font-size:13px">${t('no_notes')}</div>`}</div></div>
        ${isAppr ? `<div class="muted" style="font-size:12px">${t('approved_by')} ${esc(appr.av)} ${fmt(appr.tid)}</div>` : ''}</div>
    </div>`;
  let pos = { sekund: 0, x: null, y: null };
  const el = $('#tab'), media = el.querySelector('.player:not(.cmpB) video, .player:not(.cmpB) img');
  if (isVideo) {
    const fps = 30, tl = el.querySelector('.timeline'), tm = $('#ptime');
    const mmss = s => `${Math.floor(s / 60)}:${(s % 60).toFixed(2).padStart(5, '0')}`;
    const upd = () => { pos.sekund = media.currentTime; tm.textContent = `${mmss(media.currentTime)} / ${mmss(media.duration || 0)} · ${t('frame')} ${Math.round(media.currentTime * fps)}`; $('#pos').textContent = `· ${media.currentTime.toFixed(1)}${t('seconds')}`; };
    media.addEventListener('loadedmetadata', () => { upd(); tl.innerHTML = notes.map(n => `<div class="m ${n.status} ${n.av === 'QA' ? 'qa' : ''}" style="left:${n.sekund / media.duration * 100}%" title="${esc(n.text)}" data-seek="${n.sekund}"></div>`).join(''); tl.querySelectorAll('.m').forEach(m => m.onclick = () => { media.currentTime = +m.dataset.seek; }); });
    media.addEventListener('timeupdate', upd);
    media.onclick = () => media.paused ? media.play() : media.pause();
    $('#fprev').onclick = () => { media.pause(); media.currentTime = Math.max(0, media.currentTime - 1 / fps); };
    $('#fnext').onclick = () => { media.pause(); media.currentTime = Math.min(media.duration || 0, media.currentTime + 1 / fps); };
    el.querySelectorAll('[data-seek]').forEach(b => b.onclick = () => { media.currentTime = +b.dataset.seek; media.pause(); });
    el.querySelectorAll('[data-ov]').forEach(b => b.onclick = () => { OV[b.dataset.ov] = !OV[b.dataset.ov]; stageTab(lab, kod); });
    const other = el.querySelector('.cmpB video'); if (other) { media.addEventListener('play', () => { other.currentTime = media.currentTime; other.play(); }); media.addEventListener('pause', () => other.pause()); media.addEventListener('seeked', () => { other.currentTime = media.currentTime; }); }
  } else {
    el.querySelector('.player').onclick = e => { const r = media.getBoundingClientRect(); pos.x = +((e.clientX - r.left) / r.width).toFixed(3); pos.y = +((e.clientY - r.top) / r.height).toFixed(3); $('#pos').textContent = `· x ${pos.x} y ${pos.y}`; };
  }
  el.querySelector('.vsel').onchange = e => { SEL[VAR] = e.target.value; COMPARE = null; stageTab(lab, kod); };
  if ($('#cmp')) $('#cmp').onclick = () => { COMPARE = COMPARE ? null : (versions.find(x => x.fil !== sel) || {}).fil; stageTab(lab, kod); };
  $('#appr').onclick = async () => { await api(`/api/batches/${lab}/${kod}/approve`, { method: 'POST', body: { fil: sel, godkand: !isAppr } }); await refreshData(); batchView(lab, kod); };
  if ($('#stopjob')) $('#stopjob').onclick = async () => { await api(`/api/jobs/${B.jobb.jobb.id}/stop`, { method: 'POST' }); await refreshData(); batchView(lab, kod); };
  if ($('#voice')) $('#voice').onclick = () => voiceDialog(lab, kod);
  el.querySelectorAll('[data-step]').forEach(b => b.onclick = () => runStep(lab, kod, b.dataset.step, [], !!b.dataset.cost));
  el.querySelector('.nadd').onclick = async () => { const txt = el.querySelector('.ntext').value.trim(); if (!txt) return; await api(`/api/batches/${lab}/${kod}/notes`, { method: 'POST', body: { fil: sel, text: txt, ...pos } }); await refreshData(); batchView(lab, kod); };
  el.querySelector('.ntext').onkeydown = e => { if (e.key === 'Enter') el.querySelector('.nadd').click(); };
  el.querySelectorAll('[data-n]').forEach(b => b.onclick = async () => { const act = b.dataset.act; const body = act === 'reply' ? { svar: prompt(t('reply')) || '' } : { status: act }; if (act === 'reply' && !body.svar) return; await api(`/api/batches/${lab}/${kod}/notes/${b.dataset.n}`, { method: 'PATCH', body }); await refreshData(); batchView(lab, kod); });
}

/* ---------- övriga flikar i batchvyn ---------- */
async function filesTab(lab, kod) {
  const main = lab === 'video' ? 'edit.json' : 'job.json';
  const f = await api(`/api/batches/${lab}/${kod}/file?fil=${main}`).catch(() => ({ innehall: '' }));
  $('#tab').innerHTML = `<div class="grid2"><div class="card"><h3 id="fname">${main}</h3><textarea class="code" id="editor">${esc(f.innehall)}</textarea><div class="row" style="margin-top:8px"><button class="primary" id="savef">${t('save')}</button><select id="otherf" style="width:auto"><option value="">…</option>${B.filer.filter(x => /\.(json|md|txt|srt)$/.test(x.fil) && x.fil !== main).map(x => `<option>${x.fil}</option>`).join('')}</select><button id="docs">${t('docs')}</button></div></div>
    <div class="card"><h3>${t('files')}</h3><table>${B.filer.map(x => `<tr><td>${/\.(jpg|jpeg|png|mp4|mov|mp3|wav)$/i.test(x.fil) ? `<a href="${mediaUrl(lab, kod, x.fil)}" target="_blank">${x.fil}</a>` : x.fil}</td><td class="muted">${x.kb} kB</td><td class="muted">${fmt(x.andrad)}</td></tr>`).join('')}</table></div></div>`;
  let cur = main;
  $('#savef').onclick = async () => { await api(`/api/batches/${lab}/${kod}/file`, { method: 'PUT', body: { fil: cur, innehall: $('#editor').value } }); toast(t('saved')); };
  $('#otherf').onchange = async e => { if (!e.target.value) return; cur = e.target.value; const r = await api(`/api/batches/${lab}/${kod}/file?fil=${encodeURIComponent(cur)}`); $('#editor').value = r.innehall; $('#fname').textContent = cur; };
  $('#docs').onclick = () => { $('#ctext').value = t('claude_docs_prompt', { fil: main }); $('#ctext').focus(); };
}
function lagetTab() { $('#tab').innerHTML = `<pre>${esc(B.laget)}</pre>${B.extra['brief.md'] ? `<div class="card"><h3>${t('brief')}</h3><pre>${esc(B.extra['brief.md'])}</pre></div>` : ''}`; }
async function jobsTab(lab, kod) {
  const j = await api(`/api/jobs?kod=${kod}`), steg = await api('/api/steg');
  $('#tab').innerHTML = `<div class="grid2"><div class="card"><h3>${t('jobs')}</h3>${j.senaste.map(x => `<div class="note"><b>${esc(x.namn)}</b> <span class="badge">${x.status}</span> <span class="muted">${fmt(x.start)}</span> <a href="javascript:void(0)" data-log="${x.id}">${t('log')}</a> ${x.status === 'körs' ? `<a href="javascript:void(0)" data-stop="${x.id}">${t('stop')}</a>` : ''}</div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}<pre id="joblog"></pre></div>
   <div class="card"><h3>${t('steps')}</h3><select id="stepsel">${Object.entries(steg).filter(([k, s]) => s.lab === lab).map(([k, s]) => `<option value="${k}">${k} · ${s.kostnad}</option>`).join('')}</select><div class="muted" id="stepdesc" style="margin:6px 0"></div><label class="l">${t('argument')}</label><textarea id="steparg"></textarea><div class="row" style="margin-top:8px"><button class="primary" id="steprun">${t('run')}</button></div></div></div>`;
  const showLog = async id => { const r = await api(`/api/jobs/${id}?rader=80`); $('#joblog').textContent = r.logg; if (r.status === 'körs') setTimeout(() => showLog(id), 2000); else { await refreshData(); } };
  $$('[data-log]').forEach(a => a.onclick = () => showLog(a.dataset.log));
  $$('[data-stop]').forEach(a => a.onclick = async () => { await api(`/api/jobs/${a.dataset.stop}/stop`, { method: 'POST' }); jobsTab(lab, kod); });
  const upd = () => { $('#stepdesc').textContent = steg[$('#stepsel').value].vad; }; $('#stepsel').onchange = upd; upd();
  $('#steprun').onclick = () => runStep(lab, kod, $('#stepsel').value, $('#steparg').value.split('\n').map(s => s.trim()).filter(Boolean), steg[$('#stepsel').value].kostnad !== 'gratis');
  if (j.kors_nu.find(x => x.kod === kod)) showLog(j.kors_nu.find(x => x.kod === kod).id);
}
function uploadDialog(lab, kod, mapp) {
  const inp = document.createElement('input'); inp.type = 'file'; inp.multiple = true;
  inp.onchange = async () => { const fd = new FormData(); fd.append('mapp', mapp || (lab === 'video' ? 'raw' : 'photos')); [...inp.files].forEach(f => fd.append('files', f)); toast('⬆ …'); const r = await api(`/api/batches/${lab}/${kod}/upload`, { method: 'POST', body: fd }); toast(r.filer.join(', ')); batchView(lab, kod); };
  inp.click();
}
async function voiceDialog(lab, kod) {
  const vs = await api('/api/voices').catch(() => []);
  $('#tab').innerHTML = `<div class="card" style="max-width:640px"><h3>${t('voice')}</h3><label class="l">${t('pick_voice')}</label><input id="v_id" list="vlist" placeholder="röst-id eller karaktär"><datalist id="vlist">${vs.filter(v => v.id).map(v => `<option value="${v.id}">${esc(v.namn)}</option>`).join('')}</datalist>
    <label class="l">${t('text')}</label><textarea id="v_text"></textarea><label class="l">${t('filename')}</label><input id="v_name" placeholder="hookA"><div class="row" style="margin-top:8px"><button class="primary" id="v_go">${t('run')}</button></div></div>`;
  $('#v_go').onclick = () => runStep(lab, kod, 'rost', [$('#v_id').value, $('#v_text').value, $('#v_name').value], true);
}

/* ---------- Att göra ---------- */
async function todoView() {
  crumb([t('nav.todo'), brandLabel()]); document.body.classList.add('nolist');
  const bs = BATCHES.video.concat(BATCHES.static).filter(inBrand);
  const withNotes = bs.filter(b => b.oppna_anteckningar);
  const queued = bs.filter(b => b.publicering && b.publicering.status === 'queued');
  const toApprove = bs.filter(b => Object.keys(b.varianter).length && b.godkanda.length < Object.keys(b.varianter).length && !b.oppna_anteckningar);
  const tasks = (await api('/api/tasks').catch(() => [])).filter(x => x.status === 'körs' || x.status === 'startar');
  const link = b => `${b.lab === 'video' ? '#lab/video' : '#produce/static'}/${b.tagg}/${b.kod}`;
  $('#content').innerHTML = `<h2>${t('nav.todo')}</h2>
    <div class="card"><h3>📝 ${t('todo_notes')} (${withNotes.length})</h3>${withNotes.map(b => `<div class="note"><a href="${link(b)}"><b>${b.kod}</b></a> ${esc(b.namn || '')} · ${b.oppna_anteckningar} ${t('open_notes').toLowerCase()} <button class="icon" data-dn="${b.lab}/${b.kod}">✨ ${t('do_notes_short')}</button></div>`).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
    <div class="card"><h3>✓ ${t('todo_approve')} (${toApprove.length})</h3>${toApprove.map(b => `<div class="note"><a href="${link(b)}"><b>${b.kod}</b></a> ${esc(b.namn || '')} · ${b.godkanda.length}/${Object.keys(b.varianter).length} ${t('approved_short')}</div>`).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
    <div class="card"><h3>🚀 ${t('awaiting_publish')} (${queued.length})</h3>${queued.map(b => `<div class="note"><a href="${link(b)}"><b>${b.kod}</b></a> <span class="muted">${fmt(b.publicering.tid)}</span> <button class="icon" data-cp="${b.lab}/${b.kod}">✕ ${t('cancel')}</button></div>`).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
    <div class="card"><h3>✦ ${t('tasks_running')} (${tasks.length})</h3>${tasks.map(x => `<div class="note"><b>${esc(x.uppgift.slice(0, 90))}</b> <span class="muted">${fmt(x.start)} ${x.kod || ''}</span> <button class="icon" data-ts="${x.id}">${t('stop')}</button></div>`).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>`;
  $$('[data-dn]').forEach(b => b.onclick = async () => { const r = await api(`/api/batches/${b.dataset.dn}/apply-notes`, { method: 'POST', body: {} }); if (r.status === 'kräver godkännande') { if (!confirm(t('cost_confirm', { cost: r.uppskattning || r.kostnad }))) return; await api(`/api/batches/${b.dataset.dn}/apply-notes`, { method: 'POST', body: { godkann_kostnad: true } }); } toast(t('started')); if (r.id) watchTask(r.id); });
  $$('[data-cp]').forEach(b => b.onclick = async () => { await api(`/api/batches/${b.dataset.cp}/publish/cancel`, { method: 'POST' }); await refreshData(); todoView(); });
  $$('[data-ts]').forEach(b => b.onclick = async () => { await api(`/api/tasks/${b.dataset.ts}/stop`, { method: 'POST' }); todoView(); });
}

/* ---------- Producera (Static Lab + steg + röster) ---------- */
async function produceView(a, b, c) {
  if (a === 'static' && c) { crumb([t('nav.produce'), brandLabel(), c]); document.body.classList.remove('nolist'); batchList('static'); return batchView('static', c); }
  document.body.classList.remove('nolist'); batchList('static');
  crumb([t('nav.produce'), brandLabel()]);
  const steg = await api('/api/steg');
  const groups = { video: [], static: [] }; Object.entries(steg).forEach(([k, s]) => (groups[s.lab] || groups.video).push([k, s]));
  $('#content').innerHTML = `<h2>${t('nav.produce')}</h2><div class="muted" style="margin-bottom:14px">${t('produce_sub')}</div>
    <div class="grid2"><div class="card"><h3>🎨 ${t('static_lab')}</h3><div class="muted">${t('static_lab_sub')}</div><div class="row" style="margin-top:10px"><button class="primary" id="newstatic">＋ ${t('new_batch')}</button></div></div>
    <div class="card"><h3>🎬 ${t('video_lab')}</h3><div class="muted">${t('video_lab_sub')}</div><div class="row" style="margin-top:10px"><a href="#lab/video"><button>${t('nav.editing')} →</button></a></div></div></div>
    <div class="card"><h3>${t('steps')}</h3><table><tr><th>${t('step')}</th><th>${t('cost')}</th><th></th></tr>${['video', 'static'].map(l => `<tr><td colspan="3" class="muted" style="font-size:11px;text-transform:uppercase;letter-spacing:.06em">${t(l + '_lab')}</td></tr>` + groups[l].map(([k, s]) => `<tr><td><b>${k}</b><br><span class="muted" style="font-size:12px">${esc(s.vad)}</span></td><td><span class="badge ${s.kostnad === 'gratis' ? 'ok' : 'warn'}">${s.kostnad}</span></td><td></td></tr>`).join('')).join('')}</table></div>`;
  $('#newstatic').onclick = () => newBatchForm('static');
}

/* ---------- Swaps ---------- */
async function swapsView(part) {
  document.body.classList.add('nolist');
  crumb(['Swaps', { library: 'Library', mine: 'Mine', characters: 'Characters', rooms: 'Rooms' }[part] || 'Library', brandLabel()]);
  if (part === 'characters' || part === 'rooms') return cardsView(part);
  const all = (await api('/api/swaps' + (BRAND ? '?tagg=' + BRAND : ''))).filter(inBrand);
  const items = part === 'mine' ? all.filter(x => x.godkand) : all;
  $('#content').innerHTML = `<div class="row top"><div><h2>${part === 'mine' ? 'Mine' : 'Library'}</h2><span class="muted">${part === 'mine' ? t('swaps_mine_sub') : t('swaps_library_sub')}</span></div><div class="row"><button class="primary" id="newswap">⇄ ${t('new_swap')}</button></div></div>
    <div class="gallery">${items.map(x => `<a class="g" href="#lab/video/${x.tagg}/${x.kod}"><video src="/media/video/${x.kod}/Exports/${x.fil}${TOKEN ? '?token=' + encodeURIComponent(TOKEN) : ''}" muted preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()"></video><div class="cap"><b>${x.kod} · ${x.variant} v${x.version}</b>${x.godkand ? '✓ ' + t('approved_short') + ' · ' : ''}${fmt(x.andrad)}</div></a>`).join('') || `<div class="muted">${t('nothing_yet')}</div>`}</div>`;
  $('#newswap').onclick = () => { location.hash = '#produce/create'; };
}
function newSwapForm() {
  const b = curBrand();
  $('#content').innerHTML = `<div class="card" style="max-width:700px"><h3>⇄ ${t('new_swap')}</h3><div class="muted" style="margin-bottom:10px">${t('swap_sub')}</div>
    <label class="l">${t('tag')}</label><input id="sw_tag" value="${b ? b.tagg : ''}" placeholder="P007">
    <label class="l">${t('swap_source')}</label><input id="sw_url" placeholder="https://www.tiktok.com/… · https://www.facebook.com/ads/library/… · eller ladda upp nedan">
    <div class="row" style="margin:8px 0"><button id="sw_file">⬆ ${t('upload_video')}</button><span class="muted" id="sw_fname"></span></div>
    <label class="l">${t('swap_wish')}</label><textarea id="sw_text" placeholder="${t('swap_wish_placeholder')}"></textarea>
    <div class="row" style="margin-top:10px"><button class="primary" id="sw_go">${t('create_and_ask')}</button></div></div>`;
  let file = null;
  $('#sw_file').onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'video/*,image/*'; inp.onchange = () => { file = inp.files[0]; $('#sw_fname').textContent = file.name; }; inp.click(); };
  $('#sw_go').onclick = async () => {
    const tagg = $('#sw_tag').value.trim(); if (!tagg) return;
    const url = $('#sw_url').value.trim(), wish = $('#sw_text').value.trim();
    const nb = await api('/api/batches', { method: 'POST', body: { tagg, kod: '', lab: 'video', brief: `# Format swap\n\nOriginal: ${url || (file ? 'reference/' + file.name : '–')}\n\n${wish}` } });
    if (!nb.fanns) await api(`/api/batches/video/${nb.kod}/name`, { method: 'PUT', body: { namn: 'Swap: ' + (wish.slice(0, 40) || url.slice(0, 40)) } });
    if (file) { const fd = new FormData(); fd.append('mapp', 'reference'); fd.append('files', file); await api(`/api/batches/video/${nb.kod}/upload`, { method: 'POST', body: fd }); }
    await refreshData(); location.hash = `#lab/video/${nb.tagg}/${nb.kod}`;
    setTimeout(() => sendToClaude(t('swap_prompt', { kod: nb.kod, url: url || ('reference/' + (file ? file.name : '')), wish })), 400);
  };
}

/* ---------- kort: Characters, Rooms, Personas, Catalog ---------- */
async function cardsView(kind) {
  const b = curBrand();
  const titles = { characters: 'Characters', rooms: 'Rooms', personas: 'Personas', catalog: 'Catalog' };
  if (!b) { $('#content').innerHTML = `<h2>${titles[kind]}</h2>${productPick()}`; return; }
  const cards = await api(`/api/brands/${b.tagg}/${kind}`);
  const fields = { characters: ['ålder', 'kön', 'utseende', 'kläder', 'röst'], rooms: ['plats', 'ljus', 'tid på dygnet', 'detaljer'], personas: ['ålder', 'livssituation', 'problem', 'awareness', 'invändningar'], catalog: ['pris', 'erbjudande', 'färg', 'mått', 'länk'] }[kind];
  $('#content').innerHTML = `<div class="row top"><div><h2>${titles[kind]} <span class="muted">${b.tagg}</span></h2><span class="muted">${t('cards_sub_' + kind)}</span></div><button class="primary" id="addcard">＋ ${t('new_card')}</button></div>
    <div class="grid3">${cards.map((c, i) => `<div class="kcard"><div class="img">${c.bilder[0] ? `<img src="${brandImg(b.tagg, kind, c.bilder[0])}">` : '🖼'}</div><div class="body"><b>${esc(c.namn)}</b><p>${esc(c.beskrivning)}</p><div class="row"><button class="icon" data-edit="${i}">✎</button><button class="icon" data-img="${i}">⬆</button><button class="icon" data-use="${i}">✦</button><button class="icon danger" data-del="${i}">🗑</button></div></div></div>`).join('')}</div>
    ${!cards.length ? `<div class="muted" style="margin-top:10px">${t('nothing_yet')}</div>` : ''}`;
  const save = async () => { await api(`/api/brands/${b.tagg}/${kind}`, { method: 'PUT', body: { kort: cards } }); cardsView(kind); };
  const edit = i => {
    const c = cards[i] || { id: '', namn: '', beskrivning: '', bilder: [], falt: {} };
    $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>${i == null ? t('new_card') : esc(c.namn)}</h3><label class="l">${t('name')}</label><input id="k_name" value="${esc(c.namn)}"><label class="l">${t('description')}</label><textarea id="k_desc">${esc(c.beskrivning)}</textarea>
      ${fields.map(f => `<label class="l">${f}</label><input data-f="${f}" value="${esc(c.falt[f] || '')}">`).join('')}
      ${c.bilder.length ? `<label class="l">${t('images')}</label><div class="row">${c.bilder.map(im => `<img src="${brandImg(b.tagg, kind, im)}" style="width:70px;height:70px;object-fit:cover;border-radius:8px">`).join('')}</div>` : ''}
      <div class="row" style="margin-top:12px"><button class="primary" id="k_save">${t('save')}</button><button id="k_cancel">${t('cancel')}</button></div></div>`;
    $('#k_save').onclick = () => { c.namn = $('#k_name').value; c.beskrivning = $('#k_desc').value; c.falt = {}; $$('[data-f]').forEach(x => { if (x.value) c.falt[x.dataset.f] = x.value; }); if (i == null) cards.push(c); save(); };
    $('#k_cancel').onclick = () => cardsView(kind);
  };
  $('#addcard').onclick = () => edit(null);
  $$('[data-edit]').forEach(x => x.onclick = () => edit(+x.dataset.edit));
  $$('[data-del]').forEach(x => x.onclick = () => { if (confirm(t('confirm_delete_card'))) { cards.splice(+x.dataset.del, 1); save(); } });
  $$('[data-img]').forEach(x => x.onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*'; inp.multiple = true; inp.onchange = async () => { const fd = new FormData(); [...inp.files].forEach(f => fd.append('files', f)); const r = await api(`/api/brands/${b.tagg}/${kind}/upload`, { method: 'POST', body: fd }); cards[+x.dataset.img].bilder.push(...r.filer); save(); }; inp.click(); });
  $$('[data-use]').forEach(x => x.onclick = () => { const c = cards[+x.dataset.use]; $('#ctext').value = t('use_card_prompt', { kind: titles[kind], name: c.namn }); $('#ctext').focus(); });
}

/* ---------- Nycklar och brands ---------- */
async function keysView(sub) {
  crumb([t('nav.keys')]); document.body.classList.add('nolist');
  const s = await api('/api/settings'); SETTINGS = s;
  if (sub === 'new') {
    $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>＋ ${t('new_brand')}</h3><label class="l">${t('brand_name')}</label><input id="b_name" placeholder="Norwik">
      <div class="row" style="margin-top:12px"><button class="primary" id="b_go">${t('create')}</button></div><div class="muted" style="margin-top:8px;font-size:12px">${t('new_brand_help')}</div></div>`;
    $('#b_go').onclick = async () => {
      const namn = $('#b_name').value.trim(); if (!namn) { $('#b_name').focus(); return; }
      const nytt = await api('/api/shops', { method: 'POST', body: { namn } });
      await refreshData(); pick(nytt.id, ''); location.hash = '#keys/product';
    };
    return;
  }
  if (sub === 'product') {
    const s0 = curShop();
    if (!s0) { $('#content').innerHTML = `<div class="card"><div class="muted" style="margin-bottom:10px">${t('pick_brand_first')}</div><a href="#keys/new"><button class="primary">＋ ${t('new_brand')}</button></a></div>`; return; }
    $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>＋ ${t('new_product')} · ${esc(s0.namn)}</h3><label class="l">${t('product_code')}</label><input id="p_tag" placeholder="P009"><label class="l">${t('product_name')}</label><input id="p_name">
      <div class="row" style="margin-top:12px"><button class="primary" id="p_go">${t('create')}</button></div><div class="muted" style="margin-top:8px;font-size:12px">${t('new_product_help')}</div></div>`;
    $('#p_go').onclick = async () => {
      const tagg = $('#p_tag').value.trim(); if (!tagg) { $('#p_tag').focus(); return; }
      await api(`/api/shops/${encodeURIComponent(s0.id)}/products`, { method: 'POST', body: { tagg, produkt: $('#p_name').value.trim() } });
      await refreshData(); pick(s0.id, ''); location.hash = '#hq';
    };
    return;
  }
  const mcpUrl = s.bas_url.replace(/\/$/, '') + '/mcp';
  $('#content').innerHTML = `<h2>${t('nav.keys')}</h2><div class="grid2">
    <div class="card"><h3>${t('keys')}</h3><table>${Object.entries(s.nycklar).map(([k, v]) => `<tr><td>${v.namn}<br><span class="muted" style="font-size:11px">${k}</span></td><td><span class="badge ${v.satt ? 'approved' : ''}">${v.satt ? t('key_set') : t('key_missing')}</span></td><td><input data-k="${k}" type="password" placeholder="${t('key_value')}"></td><td><button data-ks="${k}">${t('save')}</button></td></tr>`).join('')}</table><div class="muted" style="font-size:12px;margin-top:8px">${t('keys_help')}</div></div>
    <div class="card"><h3>Brands</h3><table>${BRANDS.map(b => `<tr><td><span style="background:${hue(b.tagg)};width:22px;height:22px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:10px;color:#fff;margin-right:6px">${initials(b.namn)}</span><b>${esc((shopOf(b.tagg) || { namn: t('no_brand') }).namn)}</b> <span class="muted">${esc(prodName(b.tagg))}</span></td><td class="muted">${b.batcher.video} video · ${b.batcher.static} static</td><td>${b.profil ? `<a href="#knowledge/products/${b.tagg}">${t('brand_profile')}</a>` : `<a href="#knowledge/products/${b.tagg}">${t('create_profile')}</a>`}</td></tr>`).join('')}</table><div class="row" style="margin-top:10px"><a href="#keys/new"><button class="primary">＋ ${t('new_brand')}</button></a></div></div>
    <div class="card"><h3>${t('credits')}</h3><pre id="credits">…</pre></div>
    <div class="card"><h3>${t('mcp')}</h3><div class="muted">${t('mcp_help_short')}</div><pre>${mcpUrl}?token=&lt;din token&gt;</pre><div class="row"><a href="#settings"><button>${t('settings')} →</button></a></div></div></div>`;
  $$('[data-ks]').forEach(b => b.onclick = async () => { await api('/api/keys', { method: 'PUT', body: { namn: b.dataset.ks, varde: document.querySelector(`[data-k="${b.dataset.ks}"]`).value } }); toast(t('saved')); keysView(); creditLines(); });
  api('/api/credits').then(c => { $('#credits').textContent = JSON.stringify(c.leverantorer, null, 1); });
}
async function creditLines() {
  try {
    const c = await api('/api/credits');
    const lines = Object.entries(c.leverantorer).filter(([k, v]) => v && typeof v === 'object' && !v.fel && (v.credits != null || v.tecken_kvar != null || v.saldo != null || v.balance != null || v.plan || v.info)).map(([k, v]) => { const n = v.credits ?? v.tecken_kvar ?? v.saldo ?? v.balance; const unit = v.credits != null ? 'credits' : v.tecken_kvar != null ? t('chars') : ''; return `<div><b>${{ elevenlabs: 'ElevenLabs', kie: 'Kie', anthropic: 'Anthropic', gemini: 'Gemini', openai: 'OpenAI' }[k] || k}</b> – ${n != null ? Math.round(n).toLocaleString() + ' ' + unit : (v.plan || v.info ? '✓' : '–')}</div>`; });
    $('#creditlines').innerHTML = lines.join('');
  } catch { }
}

/* ---------- Inställningar ---------- */
async function settingsView() {
  crumb([t('settings')]); document.body.classList.add('nolist');
  const s = await api('/api/settings'); SETTINGS = s;
  const provs = s.leverantorer;
  $('#content').innerHTML = `<h2>${t('settings')}</h2><div class="grid2">
   <div class="card"><h3>${t('studio')}</h3><label class="l">${t('studio_name')}</label><input id="s_name" value="${esc(s.studio_namn)}"><label class="l">${t('base_url')}</label><input id="s_url" value="${esc(s.bas_url)}">
     <label class="l">${t('language')}</label><select id="s_lang">${['sv', 'en', 'no', 'da'].map(l => `<option ${s.sprak === l ? 'selected' : ''}>${l}</option>`).join('')}</select>
     <label class="l">${t('captions')}</label><div class="row"><select id="s_capstyle" style="width:auto">${['box', 'outline', 'red', 'none'].map(x => `<option ${s.captions.style === x ? 'selected' : ''}>${x}</option>`).join('')}</select><input id="s_capsize" type="number" value="${s.captions.size}" style="width:80px"><input id="s_capy" type="number" step="0.01" value="${s.captions.y}" style="width:90px"></div>
     <label class="l">${t('webhook')}</label><input id="s_webhook" value="${esc(s.publicering.webhook)}"><label class="l">${t('notion_db')}</label><input id="s_notion" value="${esc(s.publicering.notion_database_id)}">
     <div class="row" style="margin-top:10px"><button class="primary" id="s_save">${t('save')}</button></div></div>
   <div class="card"><h3>${t('models')}</h3><table>${Object.entries(s.modeller).map(([f, m]) => `<tr><td>${t('functions.' + f)}</td><td><select data-f="${f}" class="mprov">${['auto', ...Object.keys(provs)].filter(p => p === 'auto' || provs[p].funktioner.includes(f)).map(p => `<option ${m.provider === p ? 'selected' : ''} value="${p}">${p}${provs[p] && !provs[p].klar ? ' (' + t('key_missing') + ')' : ''}</option>`).join('')}</select></td><td><input data-f="${f}" class="mmodel" value="${esc(m.model)}" placeholder="modell"></td></tr>`).join('')}</table><div class="row" style="margin-top:10px"><button class="primary" id="m_save">${t('save')}</button></div></div>
  </div>`;
  $('#s_save').onclick = async () => { await api('/api/settings', { method: 'PUT', body: { studio_namn: $('#s_name').value, bas_url: $('#s_url').value, sprak: $('#s_lang').value, captions: { ...s.captions, style: $('#s_capstyle').value, size: +$('#s_capsize').value, y: +$('#s_capy').value }, publicering: { webhook: $('#s_webhook').value, notion_database_id: $('#s_notion').value } } }); toast(t('saved')); $('#brandname').textContent = $('#s_name').value; $('#logo_g').textContent = ($('#s_name').value[0] || 'S').toUpperCase(); };
  $('#m_save').onclick = async () => { const m = {}; $$('.mprov').forEach(sel => { m[sel.dataset.f] = { provider: sel.value, model: document.querySelector(`.mmodel[data-f="${sel.dataset.f}"]`).value }; }); await api('/api/settings', { method: 'PUT', body: { modeller: m } }); toast(t('saved')); };
}

/* ---------- kunskap (regler, skills, produkter, research, guld) ---------- */
async function knowledgeView() {
  const k = await api('/api/knowledge');
  const part = location.hash.split('/')[1] || 'rules';
  document.body.classList.remove('nolist');
  crumb([t('knowledge'), t(part === 'gold' ? 'gold' : part)]);
  $('#list').innerHTML = `<input id="ksearch" placeholder="${t('search_knowledge')}"><div style="margin-top:8px">${[['rules', t('rules')], ['skills', t('skills')], ['products', t('products')], ['research', t('research')], ['gold', t('gold')]].map(([p, l]) => `<a href="#knowledge/${p}" class="bitem ${part === p ? 'active' : ''}"><b>${l}</b></a>`).join('')}</div>`;
  $('#ksearch').onchange = async e => { const r = await api('/api/knowledge/search?ord=' + encodeURIComponent(e.target.value)); $('#content').innerHTML = r.map(h => `<div class="card"><h3>${esc(h.kalla)} · ${esc(h.avsnitt)}</h3><pre>${esc(h.text)}</pre></div>`).join('') || `<div class="muted">${t('nothing_here')}</div>`; };
  const c = $('#content');
  const editor = (title, text, onsave, extra = '') => { c.innerHTML = `<div class="card"><div class="row top"><h3 style="margin:0">${esc(title)}</h3>${extra}</div><textarea class="code" id="ked">${esc(text)}</textarea><div class="row" style="margin-top:8px"><button class="primary" id="ksave">${t('save')}</button></div></div>`; $('#ksave').onclick = async () => { await onsave($('#ked').value); toast(t('saved')); refreshData(); }; };
  if (part === 'rules') {
    const which = location.hash.split('/')[2] || 'annonsregler';
    const r = await api('/api/knowledge/rules/' + which);
    editor('regler/' + which + '.md', r.text, txt => api('/api/knowledge/rules/' + which, { method: 'PUT', body: { text: txt } }),
      `<select style="width:auto" onchange="location.hash='#knowledge/rules/'+this.value">${(k.regler || []).map(x => `<option ${x === which ? 'selected' : ''}>${x}</option>`).join('')}</select>`);
  } else if (part === 'skills') {
    const name = location.hash.split('/')[2];
    if (!name) { c.innerHTML = k.skills.map(s => `<div class="card"><h3><a href="#knowledge/skills/${s.namn}">${s.namn}</a></h3><div class="muted">${esc(s.beskrivning)}</div>${s.referenser.length ? `<div class="muted" style="font-size:12px">references/: ${s.referenser.map(r => `<a href="#knowledge/skills/${s.namn}/references/${r}">${r}</a>`).join(', ')}</div>` : ''}</div>`).join('') + `<div class="card"><button id="newskill">＋ skill</button></div>`; $('#newskill').onclick = () => { const n = prompt('namn'); if (n) location.hash = '#knowledge/skills/' + n; }; }
    else { const fil = location.hash.split('/').slice(3).join('/') || 'SKILL.md'; const r = await api(`/api/knowledge/skills/${name}?fil=${fil}`); editor(`skills/${name}/${fil}`, r.text.startsWith('(') ? `---\nname: ${name}\ndescription: ""\n---\n\n# ${name}\n` : r.text, txt => api(`/api/knowledge/skills/${name}?fil=${fil}`, { method: 'PUT', body: { text: txt } })); }
  } else if (part === 'products') {
    const tag = location.hash.split('/')[2];
    if (!tag) { c.innerHTML = `<div class="card">${k.produkter.map(p => `<div class="note"><a href="#knowledge/products/${p.tagg}">${p.tagg}</a> · ${esc(p.titel)} <span class="muted">(${p.fil}.md)</span></div>`).join('') || ''}<div class="row" style="margin-top:10px"><a href="#keys/new"><button>＋ ${t('new_brand')}</button></a></div></div>`; }
    else { const r = await api('/api/knowledge/products/' + tag); const ex = k.produkter.find(p => p.tagg === tag); const brand = ex ? ex.fil.split('-').slice(1).join('-') : ''; editor(`produkter/${tag}${brand ? '-' + brand : ''}.md`, r.text.startsWith('(') ? r.text.split('\n').slice(2).join('\n') : r.text, txt => api('/api/knowledge/products/' + tag, { method: 'PUT', body: { brand: brand || (prompt(t('brand_name')) || 'brand'), text: txt } })); }
  } else if (part === 'research') {
    const tag = location.hash.split('/')[2], fil = location.hash.split('/').slice(3).join('/');
    if (!tag) { c.innerHTML = `<div class="card">${BRANDS.map(p => `<div class="note"><a href="#knowledge/research/${p.tagg}">${p.tagg}</a> · ${esc(p.namn)}</div>`).join('')}</div>`; }
    else if (!fil) { const r = await api('/api/knowledge/research/' + tag); c.innerHTML = `<div class="card"><h3>research/${tag}</h3>${r.filer.filter(f => /\.(md|txt|json)$/.test(f)).map(f => `<div class="note"><a href="#knowledge/research/${f}">${f}</a></div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}<div class="row" style="margin-top:10px"><button id="newr">＋ voc.md</button></div></div>`; $('#newr').onclick = () => location.hash = `#knowledge/research/${tag}/voc.md`; }
    else { const r = await api(`/api/knowledge/research/${tag}?fil=${encodeURIComponent(fil)}`); editor('research/' + fil, r.text.startsWith('(') ? '' : r.text, txt => api('/api/knowledge/research/' + tag, { method: 'PUT', body: { fil: fil.replace(tag + '/', ''), text: txt } })); }
  } else if (part === 'gold') {
    const r = await api('/api/knowledge/gold'); c.innerHTML = `<div class="card"><pre>${esc(r.text || (r.filer || []).join('\n'))}</pre></div>`;
  }
}

/* ---------- Claude-panelen ---------- */
let CTHREAD = localStorage.cthread || '', CWATCH = null;
const cstore = () => JSON.parse(localStorage.cmsgs || '{}');
function claudeSys(text) { const m = cstore(); (m[CTHREAD || '_'] = m[CTHREAD || '_'] || []).push({ who: 'sys', text }); localStorage.cmsgs = JSON.stringify(m); renderClaude(); }
function claudeCtx() { const [root, a, b, c] = location.hash.split('/'); $('#cctx').textContent = c ? `${t('context')}: ${c}` : BRAND || SHOP ? `${t('context')}: ${brandLabel()}` : ''; }
async function renderClaude() {
  const ts = await api('/api/tasks').catch(() => []);
  const sel = $('#cthread');
  sel.innerHTML = `<option value="">${t('new_thread')}</option>` + ts.map(x => `<option value="${x.id}" ${x.id === CTHREAD ? 'selected' : ''}>${esc(x.uppgift.slice(0, 60))}${x.status === 'körs' ? ' ⏳' : ''}</option>`).join('');
  const msgs = cstore()[CTHREAD || '_'] || [];
  const box = $('#cmsgs');
  box.innerHTML = msgs.map(m => `<div class="msg ${m.who}">${m.who === 'ai' ? md(m.text) : esc(m.text)}${m.tools ? `<div class="tools">${esc(m.tools)}</div>` : ''}</div>`).join('') || `<div class="msg sys">${t('claude_intro')}</div>`;
  box.scrollTop = box.scrollHeight;
}
const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>').replace(/(https?:\/\/[^\s)]+)/g, '<a href="$1" target="_blank">$1</a>');
$('#cthread').onchange = e => { CTHREAD = e.target.value; localStorage.cthread = CTHREAD; renderClaude(); if (CTHREAD) watchTask(CTHREAD); };
$('#cnew').onclick = () => { CTHREAD = ''; localStorage.cthread = ''; const m = cstore(); delete m._; localStorage.cmsgs = JSON.stringify(m); renderClaude(); };
$('#csend').onclick = () => sendToClaude($('#ctext').value.trim());
$('#ctext').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('#csend').click(); } };
$('#cattach').onclick = () => { const [root, a, b, c] = location.hash.split('/'); if (!c) return toast(t('open_batch_first')); const lab = root === '#produce' ? 'static' : 'video'; uploadDialog(lab, c); };
async function sendToClaude(text) {
  if (!text) return;
  const [root, a, b, c] = location.hash.split('/');
  const lab = root === '#produce' ? 'static' : 'video';
  const m = cstore(); const key = CTHREAD || '_';
  (m[key] = m[key] || []).push({ who: 'me', text }); localStorage.cmsgs = JSON.stringify(m);
  $('#ctext').value = ''; renderClaude();
  const body = { uppgift: (!c && (BRAND || SHOP) ? `[Brand ${[SHOP, BRAND || shopTags().join(', ')].filter(Boolean).join(': ')}] ` : '') + text, kod: c || '', lab, modell: (SETTINGS && SETTINGS.modeller.agent.model) || 'opus', godkann_kostnad: $('#ccost').checked, fortsatt: CTHREAD };
  const r = await api('/api/tasks', { method: 'POST', body });
  if (!CTHREAD) { const mm = cstore(); mm[r.id] = mm._ || []; delete mm._; localStorage.cmsgs = JSON.stringify(mm); CTHREAD = r.id; localStorage.cthread = r.id; }
  $('#ccost').checked = false;
  renderClaude(); watchTask(r.id);
}
function watchTask(id) {
  if (CWATCH) clearTimeout(CWATCH);
  const poll = async () => {
    const r = await api(`/api/tasks/${id}`).catch(() => null); if (!r) return;
    const m = cstore(); const arr = m[id] = m[id] || [];
    const last = arr[arr.length - 1];
    if (r.status === 'körs' || r.status === 'startar') {
      const txt = `⏳ ${t('working')}… ${(r.verktyg || []).slice(-3).join('\n')}`;
      if (last && last.who === 'wait') last.text = txt; else arr.push({ who: 'wait', text: txt });
      localStorage.cmsgs = JSON.stringify(m); if (CTHREAD === id) renderClaude();
      CWATCH = setTimeout(poll, 2500);
    } else {
      if (last && last.who === 'wait') arr.pop();
      if (!arr.some(x => x.done === r.slut)) arr.push({ who: 'ai', text: r.svar || (r.status === 'fel' ? '⚠ ' + (r.fel || r.status) : r.status), tools: (r.verktyg || []).length ? `${(r.verktyg || []).length} ${t('tools').toLowerCase()}` : '', done: r.slut });
      localStorage.cmsgs = JSON.stringify(m); if (CTHREAD === id) renderClaude(); refreshData().then(() => { const [root, a, b, c] = location.hash.split('/'); if (c) route(); });
    }
  };
  poll();
}
document.body.classList.toggle('noclaude', localStorage.noclaude === '1');
$('#toggleclaude').onclick = () => { if (window.innerWidth <= 1100) document.body.classList.toggle('showclaude'); else { document.body.classList.toggle('noclaude'); localStorage.noclaude = document.body.classList.contains('noclaude') ? '1' : '0'; } };
$('#togglelist').onclick = () => document.body.classList.toggle('nolist');

/* ---------- routing ---------- */
async function route() {
  nav(); claudeCtx();
  const [root, a, b, c] = location.hash.split('/');
  try {
    if (root === '#hq' || root === '' || root === '#') return hqView();
    if (root === '#todo') return todoView();
    if (root === '#produce') return produceView(a, b, c);
    if (root === '#swaps') return swapsView(a || 'library');
    if (root === '#brand') { document.body.classList.add('nolist'); crumb(['Brand', a === 'personas' ? 'Personas' : 'Catalog', brandLabel()]); return cardsView(a === 'personas' ? 'personas' : 'catalog'); }
    if (root === '#keys') return keysView(a);
    if (root === '#knowledge') return knowledgeView();
    if (root === '#settings') return settingsView();
    document.body.classList.remove('nolist');
    batchList('video'); crumb([t('nav.editing'), brandLabel()]);
    if (c && location.hash.split('/')[4] === 'flera') return fleraView(c, location.hash.split('/')[5]);
    if (c && location.hash.split('/')[4] === 'swap') return swapView(c, location.hash.split('/')[5]);
    if (c) return batchView('video', c);
    $('#content').innerHTML = `<div class="card"><h3>${t('nav.editing')}</h3><div class="muted">${t('editing_empty')}</div><div class="row" style="margin-top:10px"><button class="primary" id="e_new">＋ ${t('new_batch')}</button><button id="e_swap">⇄ ${t('new_swap')}</button></div></div>`;
    $('#e_new').onclick = () => newBatchForm('video'); $('#e_swap').onclick = () => { location.hash = '#produce/create'; };
  } catch (e) { console.error(e); }
}
window.addEventListener('hashchange', () => { VAR = null; COMPARE = null; TAB = 'stage'; route(); });
(async () => {
  if (TOKEN) document.cookie = 'studio_token=' + TOKEN + ';path=/;SameSite=Lax';
  await loadLang();
  try { ME = await api('/api/me'); $('#brandname').textContent = ME.namn || 'Studio'; $('#logo_g').textContent = (ME.namn || 'S')[0].toUpperCase(); $('#loggedin').textContent = `${t('logged_in')}: ${ME.login} (${ME.role})`; } catch { }
  await refreshData(); creditLines(); renderClaude();
  if (!location.hash) location.hash = '#hq';
  route();
  setInterval(async () => { await refreshData(); }, 6000);
  setInterval(creditLines, 60000);
  if (CTHREAD) watchTask(CTHREAD);
})();
