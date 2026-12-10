/* Studio-webbappen (G Studio-layout): meny med brand-väljare till vänster, arbetsyta i mitten, Claude till höger.
   Rutter: #hq | #lab/video/<TAGG>/<KOD> (AI Editing) | #todo | #produce[/static/<TAGG>/<KOD>|/steps|/voices]
           #swaps/(library|mine|characters|rooms) | #brand/(catalog|personas|knowledge...) | #keys | #settings | #knowledge/... */
let T = {}, LANG = localStorage.lang || 'sv', ME = null, SETTINGS = null, TOKEN = localStorage.studio_token || '';
let BRANDS = [], BRAND = localStorage.brand || '', BATCHES = { video: [], static: [] }, JOBS = { kors_nu: [], senaste: [] };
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
const curBrand = () => BRANDS.find(b => b.tagg === BRAND) || null;
const inBrand = b => !BRAND || b.tagg === BRAND;
const initials = s => (s || '?').replace(/[^a-zA-Z0-9åäöÅÄÖ]/g, '').slice(0, 2).toUpperCase();
function brandCard() {
  const b = curBrand();
  $('#brandcard').innerHTML = `<div class="av" style="background:${b ? hue(b.tagg) : '#444'}">${b ? initials(b.namn) : '∗'}</div><div><div class="nm">${b ? esc(b.namn) : t('all_brands')}</div><div class="tg">${b ? esc(b.tagg) : BRANDS.length + ' brands'}</div></div><span class="caret">⌄</span>`;
  $('#brandcard').onclick = e => {
    if ($('.brandmenu')) { $('.brandmenu').remove(); return; }
    const m = document.createElement('div'); m.className = 'brandmenu';
    m.innerHTML = `<a data-b=""><span class="av" style="background:#444;width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px">∗</span>${t('all_brands')}</a>` +
      BRANDS.map(x => `<a data-b="${x.tagg}"><span style="background:${hue(x.tagg)};width:26px;height:26px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;color:#fff">${initials(x.namn)}</span>${esc(x.namn)}<small>${x.tagg} · ${x.batcher.video + x.batcher.static}</small></a>`).join('') +
      `<a data-new="1">＋ ${t('new_brand')}</a>`;
    $('#brandcard').appendChild(m); e.stopPropagation();
    m.querySelectorAll('a').forEach(a => a.onclick = ev => { ev.stopPropagation(); m.remove(); if (a.dataset.new) { location.hash = '#keys/new'; return; } BRAND = a.dataset.b; localStorage.brand = BRAND; brandCard(); route(); });
  };
}
document.addEventListener('click', () => { const m = $('.brandmenu'); if (m) m.remove(); });
function hue(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h} 55% 42%)`; }

function nav() {
  const h = location.hash || '#hq';
  const todo = todoCount();
  const items = [
    ['#hq', '⌂', t('nav.hq')], ['#lab/video', '✎', t('nav.editing')], ['#todo', '☑', t('nav.todo'), todo], ['#produce', '▣', t('nav.produce')],
    ['grp:swaps', '⇄', 'Swaps'], ['#swaps/library', '', 'Library', 0, 1], ['#swaps/mine', '', 'Mine', 0, 1], ['#swaps/characters', '', 'Characters', 0, 1], ['#swaps/rooms', '', 'Rooms', 0, 1],
    ['grp:brand', '◆', 'Brand'], ['#brand/catalog', '', 'Catalog', 0, 1], ['#brand/personas', '', 'Personas', 0, 1], ['#knowledge', '', t('knowledge'), 0, 1],
    ['#keys', '⚿', t('nav.keys')]];
  $('#nav').innerHTML = items.map(([href, ic, label, n, sub]) => href.startsWith('grp:') ? `<a class="grp"><span class="ic">${ic}</span>${label}<span class="caret">⌄</span></a>` :
    `<a href="${href}" class="${sub ? 'sub' : ''} ${h.startsWith(href) || (href === '#hq' && h === '#') ? 'active' : ''}"><span class="ic">${ic}</span>${label}${n ? `<span class="count">${n}</span>` : ''}</a>`).join('');
  $('#bellcount').textContent = todo || '';
}
function todoCount() { return BATCHES.video.concat(BATCHES.static).filter(inBrand).reduce((n, b) => n + b.oppna_anteckningar + (b.publicering && b.publicering.status === 'queued' ? 1 : 0), 0); }

async function refreshData() {
  const [brands, v, s, j] = await Promise.all([api('/api/brands'), api('/api/batches?lab=video&max_antal=500'), api('/api/batches?lab=static&max_antal=500'), api('/api/jobs')]);
  BRANDS = brands; BATCHES = { video: v, static: s }; JOBS = j;
  if (BRAND && !BRANDS.find(b => b.tagg === BRAND)) BRAND = '';
  brandCard(); nav(); statusBar();
}
function statusBar() {
  const running = JOBS.kors_nu.filter(j => !BRAND || (j.kod || '').startsWith(BRAND + '-'));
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
const brandLabel = () => { const b = curBrand(); return b ? `${b.tagg} ${b.namn}` : t('all_brands'); };

/* ---------- Headquarters ---------- */
async function hqView() {
  crumb([t('nav.hq'), brandLabel()]); document.body.classList.add('nolist');
  const bs = BATCHES.video.concat(BATCHES.static).filter(inBrand);
  const tasks = await api('/api/tasks').catch(() => []);
  const b = curBrand();
  const cnt = s => bs.filter(x => x.status === s).length;
  $('#content').innerHTML = `<div class="row top"><div><h2>${b ? esc(b.namn) : t('all_brands')} <span class="muted">${b ? b.tagg : ''}</span></h2><span class="muted">${t('hq_sub')}</span></div><div class="row"><button class="primary" id="hq_new">＋ ${t('new_batch')}</button>${b ? `<a href="#knowledge/products/${b.tagg}"><button>${t('brand_profile')}</button></a>` : ''}</div></div>
  <div class="kpi">${[['batches', bs.length], ['open_notes', bs.reduce((n, x) => n + x.oppna_anteckningar, 0)], ['status.review', cnt('review')], ['status.approved', cnt('approved')], ['status.published', cnt('published') + cnt('queued')]].map(([k, n]) => `<div class="card"><div class="n">${n}</div><div class="muted">${t(k)}</div></div>`).join('')}</div>
  <div class="grid2" style="margin-top:14px"><div class="card"><h3>${t('latest_batches')}</h3>${bs.slice(0, 8).map(x => `<div class="note"><a href="${x.lab === 'video' ? '#lab/video' : '#produce/static'}/${x.tagg}/${x.kod}"><b>${x.kod}</b></a> ${x.namn ? '· ' + esc(x.namn) : ''} <span class="badge ${x.status}">${t('status.' + x.status)}</span> <span class="muted">${x.lab} · ${fmt(x.andrad)}</span></div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}</div>
  <div class="card"><h3>${t('latest_tasks')}</h3>${tasks.slice(0, 8).map(x => `<div class="note"><b>${esc(x.uppgift.slice(0, 80))}</b> <span class="badge">${x.status}</span> <span class="muted">${fmt(x.start)} ${x.kod || ''}</span></div>`).join('') || `<span class="muted">${t('nothing_yet')}</span>`}</div></div>`;
  $('#hq_new').onclick = () => newBatchForm('video');
}

/* ---------- batch-lista (AI Editing / Producera) ---------- */
function batchList(lab) {
  const cur = location.hash.split('/')[3];
  const bs = BATCHES[lab].filter(inBrand);
  const review = bs.filter(b => b.oppna_anteckningar || (b.status === 'review'));
  const rest = bs.filter(b => !review.includes(b));
  const item = b => { const vs = Object.keys(b.varianter); const g = b.godkanda.length; return `<a href="${lab === 'video' ? '#lab/video' : '#produce/static'}/${b.tagg}/${b.kod}" class="bitem ${b.kod === cur ? 'active' : ''}"><span class="st ${b.jobb_kors ? 'run' : b.oppna_anteckningar ? 'warn' : vs.length && g === vs.length ? 'ok' : ''}"></span><b>${b.kod}</b>${b.namn ? `<small>${esc(b.namn)}</small>` : ''}<small>${vs.length} ${lab === 'video' ? t('hooks') : t('statics')} · ${g}/${vs.length} ${t('approved_short')}${b.oppna_anteckningar ? ` · ${b.oppna_anteckningar} 📝` : ''}${BRAND ? '' : ' · ' + b.tagg}</small></a>`; };
  $('#list').innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:8px"><span class="sec" style="margin:0">${t('to_review')}</span><button class="icon" id="newb" title="${t('new_batch')}">＋</button></div>${review.map(item).join('') || `<div class="muted" style="padding:6px 10px;font-size:13px">${t('nothing_here')}</div>`}
    <div class="sec" style="margin-top:18px">${t('open_now')}</div>${rest.map(item).join('') || `<div class="muted" style="padding:6px 10px;font-size:13px">${t('nothing_here')}</div>`}`;
  $('#newb').onclick = () => newBatchForm(lab);
}
function newBatchForm(lab) {
  const b = curBrand();
  $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>${t('new_batch')} · ${t(lab + '_lab')}</h3>
   <label class="l">${t('tag')}</label><input id="nb_tag" value="${b ? b.tagg : ''}" placeholder="P007"><label class="l">${t('name_optional')}</label><input id="nb_name" placeholder="t.ex. UGC-hooks vinter">
   <label class="l">${t('brief')}</label><textarea id="nb_brief" placeholder="${t('brief_placeholder')}"></textarea><div class="row" style="margin-top:10px"><button class="primary" id="nb_go">${t('create')}</button></div></div>`;
  $('#nb_go').onclick = async () => {
    const tagg = $('#nb_tag').value.trim(); if (!tagg) return;
    const nb = await api('/api/batches', { method: 'POST', body: { tagg, kod: '', lab, brief: $('#nb_brief').value } });
    if ($('#nb_name').value.trim()) await api(`/api/batches/${lab}/${nb.kod}/name`, { method: 'PUT', body: { namn: $('#nb_name').value.trim() } });
    await refreshData(); location.hash = `${lab === 'video' ? '#lab/video' : '#produce/static'}/${tagg}/${nb.kod}`;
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
