/* Studio-webbappen: ren JS, hash-routing. #lab/video/<TAGG>/<KOD> | #lab/static/... | #knowledge | #settings | #jobs */
let T = {}, LANG = localStorage.lang || 'sv', ME = null, SETTINGS = null, TOKEN = localStorage.studio_token || '';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const t = (k, vars = {}) => { let v = k.split('.').reduce((o, p) => (o || {})[p], T); if (v === undefined) v = k; return String(v).replace(/\{(\w+)\}/g, (_, n) => vars[n] ?? ''); };
const toast = m => { const d = document.createElement('div'); d.className = 'toast'; d.textContent = m; document.body.appendChild(d); setTimeout(() => d.remove(), 2500); };

async function api(path, opts = {}) {
  const h = { ...(opts.headers || {}) };
  if (TOKEN) h.Authorization = 'Bearer ' + TOKEN;
  if (opts.body && !(opts.body instanceof FormData)) { h['Content-Type'] = 'application/json'; opts.body = JSON.stringify(opts.body); }
  const r = await fetch(path, { ...opts, headers: h });
  if (r.status === 401) { const tk = prompt(t('token_prompt')); if (tk) { TOKEN = tk; localStorage.studio_token = tk; document.cookie = 'studio_token=' + tk + ';path=/;SameSite=Lax'; return api(path, opts); } throw new Error('401'); }
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch {} toast('⚠ ' + m); throw new Error(m); }
  return r.json();
}
const mediaUrl = (lab, kod, p) => `/media/${lab}/${kod}/${p}` + (TOKEN ? `?token=${encodeURIComponent(TOKEN)}` : '');

async function loadLang() { T = await api('/api/i18n/' + LANG); $('#lang').value = LANG; }
$('#lang').onchange = async e => { LANG = e.target.value; localStorage.lang = LANG; await loadLang(); route(); };

function nav() {
  const r = location.hash.split('/')[0] || '#lab';
  const items = [['#lab/video', t('video_lab')], ['#lab/static', t('static_lab')], ['#knowledge', t('knowledge')], ['#jobs', t('jobs')], ['#settings', t('settings')]];
  $('#nav').innerHTML = items.map(([h, l]) => `<a href="${h}" class="${location.hash.startsWith(h) ? 'active' : ''}">${l}</a>`).join('');
}

async function pollJobs() {
  try {
    const j = await api('/api/jobs');
    const n = j.kors_nu.length;
    $('#jobbar .dot').className = 'dot' + (n ? ' on' : '');
    $('#jobtext').textContent = n ? `${n} ${t('running')}: ${j.kors_nu.map(x => x.namn).join(', ')}` : t('nothing_running');
  } catch {}
}

/* ---------- lab ---------- */
async function sidebar(lab) {
  const bs = await api(`/api/batches?lab=${lab}`);
  const q = ($('#side input') || {}).value || '';
  const groups = {};
  bs.filter(b => !q || b.kod.toLowerCase().includes(q.toLowerCase())).forEach(b => (groups[b.tagg] = groups[b.tagg] || []).push(b));
  const cur = location.hash.split('/')[3];
  $('#side').innerHTML = `<input placeholder="${t('search')}" value="${esc(q)}"><div class="row" style="margin:8px 0"><button id="newb">${t('new_batch')}</button></div><div class="list">` +
    Object.keys(groups).sort().map(tag => `<div class="tagh">${tag}</div>` + groups[tag].map(b =>
      `<a href="#lab/${lab}/${b.tagg}/${b.kod}" class="${b.kod === cur ? 'active' : ''}">${b.kod} ${b.jobb_kors ? '⏳' : ''}<small><span class="badge ${b.status}">${t('status.' + b.status)}</span> ${Object.keys(b.varianter).join(' ')}${b.oppna_anteckningar ? ' · ' + b.oppna_anteckningar + ' 📝' : ''}</small></a>`).join('')).join('') + '</div>';
  $('#side input').oninput = () => sidebar(lab);
  $('#newb').onclick = () => newBatchForm(lab);
}

function newBatchForm(lab) {
  $('#content').innerHTML = `<div class="card"><h3>${t('new_batch')} · ${t(lab + '_lab')}</h3>
   <label class="l">${t('tag')}</label><input id="nb_tag" placeholder="P007"><label class="l">Kod (valfri)</label><input id="nb_kod" placeholder="P007-batch1">
   <label class="l">${t('brief')}</label><textarea id="nb_brief"></textarea><div class="row" style="margin-top:10px"><button class="primary" id="nb_go">${t('create')}</button></div></div>`;
  $('#nb_go').onclick = async () => { const b = await api('/api/batches', { method: 'POST', body: { tagg: $('#nb_tag').value.trim(), kod: $('#nb_kod').value.trim(), lab, brief: $('#nb_brief').value } }); location.hash = `#lab/${lab}/${b.kod.split('-batch')[0]}/${b.kod}`; };
}

let B = null, SEL = {}, TAB = 'variants';
async function batchView(lab, kod) {
  B = await api(`/api/batches/${lab}/${kod}`);
  const c = $('#content');
  const openNotes = B.anteckningar.filter(n => n.status === 'open').length;
  const allApproved = Object.keys(B.varianter).length && Object.keys(B.varianter).every(v => B.godkanda[v]);
  const pub = B.publicering;
  c.innerHTML = `<div class="row top"><div><h2>${B.kod} <span class="badge ${B.status}">${t('status.' + B.status)}</span></h2><span class="muted">${B.tagg} · ${lab}${B.jobb.running ? ' · ⏳ ' + esc(B.jobb.jobb.namn) : ''}</span></div>
    <div class="row">
      ${lab === 'video' ? `<button data-step="plan">${t('plan')}</button><button data-step="bygg" class="primary">${t('build')}</button><button id="voice">${t('voice')}</button><button data-step="granska" data-cost="1">${t('review')}</button><button id="translate">${t('translate')}</button>` :
        `<button data-step="static_generera" data-cost="1" class="primary">${t('generate')}</button><button data-step="static_qa" data-cost="1">${t('qa')}</button>`}
      <button id="upload">${t('upload')}</button>
      <button id="donotes" ${openNotes ? '' : 'disabled'}>${t('do_notes')} (${openNotes})</button>
      ${pub && pub.status === 'done' ? `<span class="badge published">${t('published')}</span>` : `<button id="publish" ${allApproved ? '' : 'disabled'}>${t('publish')}</button>`}
      <button id="delete" class="danger">${t('delete_batch')}</button>
    </div></div>
    <div class="tabs">${['variants', 'files', 'laget', 'jobs'].map(x => `<a href="javascript:void(0)" data-tab="${x}" class="${TAB === x ? 'active' : ''}">${t(x === 'variants' ? 'variants' : x === 'files' ? 'files' : x === 'laget' ? 'laget' : 'jobs')}</a>`).join('')}</div>
    <div id="tab"></div>`;
  c.querySelectorAll('[data-tab]').forEach(a => a.onclick = () => { TAB = a.dataset.tab; renderTab(lab, kod); });
  c.querySelectorAll('[data-step]').forEach(b => b.onclick = () => runStep(lab, kod, b.dataset.step, [], !!b.dataset.cost));
  $('#upload').onclick = () => uploadDialog(lab, kod);
  $('#donotes').onclick = async () => { let r = await api(`/api/batches/${lab}/${kod}/apply-notes`, { method: 'POST', body: {} }); if (r.status === 'kräver godkännande') { if (confirm(t('cost_confirm', { cost: r.uppskattning || r.kostnad }))) r = await api(`/api/batches/${lab}/${kod}/apply-notes`, { method: 'POST', body: { godkann_kostnad: true } }); else return; } toast(t('task') + ' ' + (r.id || r.status)); location.hash = '#jobs'; };
  if ($('#publish')) $('#publish').onclick = async () => { const r = await api(`/api/batches/${lab}/${kod}/publish`, { method: 'POST' }); toast(r.status); batchView(lab, kod); };
  $('#delete').onclick = async () => { if (confirm(t('confirm_delete'))) { await api(`/api/batches/${lab}/${kod}`, { method: 'DELETE' }); location.hash = '#lab/' + lab; } };
  if ($('#translate')) $('#translate').onclick = () => { const l = prompt(t('translate_to')); if (l) runStep(lab, kod, 'oversatt', [l], true); };
  if ($('#voice')) $('#voice').onclick = () => voiceDialog(lab, kod);
  renderTab(lab, kod);
}

async function runStep(lab, kod, steg, argument, cost) {
  let r = await api(`/api/batches/${lab}/${kod}/produktion`, { method: 'POST', body: { steg, argument } });
  if (r.status === 'kräver godkännande') {
    if (!confirm(t('cost_confirm', { cost: r.uppskattning || r.kostnad }))) return;
    r = await api(`/api/batches/${lab}/${kod}/produktion`, { method: 'POST', body: { steg, argument, godkann_kostnad: true } });
  }
  toast(`${steg}: ${r.status}`);
  if (r.jobb_id) { TAB = 'jobs'; renderTab(lab, kod); }
}

function renderTab(lab, kod) {
  document.querySelectorAll('[data-tab]').forEach(a => a.classList.toggle('active', a.dataset.tab === TAB));
  ({ variants: variantsTab, files: filesTab, laget: lagetTab, jobs: jobsTab })[TAB](lab, kod);
}

function variantsTab(lab, kod) {
  const vs = Object.keys(B.varianter);
  if (!vs.length) { $('#tab').innerHTML = `<div class="card muted">${t('no_exports', { kod })}</div>`; return; }
  $('#tab').innerHTML = `<div class="variants">${vs.map(v => `<div class="card variant ${lab}" id="var_${v}"></div>`).join('')}</div>`;
  vs.forEach(v => renderVariant(lab, kod, v));
}

function renderVariant(lab, kod, v) {
  const versions = B.varianter[v];
  const sel = SEL[v] || versions[versions.length - 1].fil;
  const ver = versions.find(x => x.fil === sel);
  const appr = B.godkanda[v];
  const notes = B.anteckningar.filter(n => n.fil === sel);
  const isVideo = lab === 'video';
  const el = $('#var_' + v);
  const changes = (() => { try { return JSON.parse(B.extra['changes.json'] || '{}')[v] || {}; } catch { return {}; } })();
  el.innerHTML = `<div class="row top"><h3 style="margin:0">${v} <span class="muted">v${ver.version} · ${ver.storlek_kb} kB</span></h3>
     <div class="row"><select class="vsel">${versions.map(x => `<option value="${x.fil}" ${x.fil === sel ? 'selected' : ''}>v${x.version}</option>`).join('')}</select>
     <button class="appr ${appr && appr.fil === sel ? 'primary' : ''}">${appr && appr.fil === sel ? t('unapprove') : t('approve')}</button></div></div>
     ${changes[ver.version] ? `<div class="muted" style="font-size:12px;margin-bottom:6px">${t('why_version', { n: ver.version })} ${esc(changes[ver.version])}</div>` : ''}
     <div class="media">${isVideo ? `<video src="${mediaUrl(lab, kod, 'Exports/' + sel)}" controls playsinline></video>` : `<img src="${mediaUrl(lab, kod, 'Exports/' + sel)}">`}
       ${!isVideo ? notes.filter(n => n.x != null).map(n => `<div class="pin ${n.status}" style="left:${n.x * 100}%;top:${n.y * 100}%" title="${esc(n.text)}">${n.status === 'open' ? '!' : '✓'}</div>`).join('') : ''}</div>
     ${isVideo ? `<div class="timeline"></div>` : ''}
     ${appr && appr.fil === sel ? `<div class="muted" style="font-size:12px">${t('approved_by')} ${esc(appr.av)} ${appr.tid}</div>` : ''}
     <div class="row" style="margin-top:8px"><span class="muted" id="pos_${v}">${t('add_note')} 0${t('seconds')}</span></div>
     <div class="row"><input class="ntext" placeholder="${t('note_placeholder')}"><button class="nadd">${t('add')}</button></div>
     <div class="notes">${notes.map(n => `<div class="note ${n.status}"><div class="meta">${isVideo ? n.sekund.toFixed(1) + 's' : n.x != null ? `x ${n.x.toFixed(2)} y ${n.y.toFixed(2)}` : ''} · ${esc(n.av)} · ${n.tid}</div>
        <div class="${n.text.startsWith('[FAIL]') ? 'qa-FAIL' : n.text.startsWith('[WARN]') ? 'qa-WARN' : ''}">${esc(n.text)}</div>
        ${(n.svar || []).map(s => `<div class="svar">${esc(s.av)}: ${esc(s.text)}</div>`).join('')}
        <div class="row" style="margin-top:4px"><button data-n="${n.id}" data-act="${n.status === 'open' ? 'done' : 'open'}" style="font-size:11px;padding:2px 8px">${n.status === 'open' ? t('mark_done') : t('reopen')}</button>
        <button data-n="${n.id}" data-act="reply" style="font-size:11px;padding:2px 8px">${t('reply')}</button>${isVideo ? `<button data-seek="${n.sekund}" style="font-size:11px;padding:2px 8px">▶ ${n.sekund.toFixed(1)}s</button>` : ''}</div></div>`).join('')}</div>`;
  let pos = { sekund: 0, x: null, y: null };
  const media = el.querySelector('video,img');
  if (isVideo) {
    const tl = el.querySelector('.timeline');
    media.addEventListener('loadedmetadata', () => { tl.innerHTML = notes.map(n => `<div class="m ${n.status} ${n.av === 'QA' ? 'qa' : ''}" style="left:${n.sekund / media.duration * 100}%" title="${esc(n.text)}" data-seek="${n.sekund}"></div>`).join(''); tl.querySelectorAll('.m').forEach(m => m.onclick = () => { media.currentTime = +m.dataset.seek; }); });
    media.addEventListener('timeupdate', () => { pos.sekund = media.currentTime; $('#pos_' + v).textContent = `${t('add_note')} ${media.currentTime.toFixed(1)}${t('seconds')}`; });
    el.querySelectorAll('[data-seek]').forEach(b => b.onclick = () => { media.currentTime = +b.dataset.seek; media.pause(); });
  } else {
    el.querySelector('.media').onclick = e => { const r = media.getBoundingClientRect(); pos.x = +((e.clientX - r.left) / r.width).toFixed(3); pos.y = +((e.clientY - r.top) / r.height).toFixed(3); $('#pos_' + v).textContent = `${t('add_note')} x ${pos.x} y ${pos.y}`; };
  }
  el.querySelector('.vsel').onchange = e => { SEL[v] = e.target.value; renderVariant(lab, kod, v); };
  el.querySelector('.appr').onclick = async () => { await api(`/api/batches/${lab}/${kod}/approve`, { method: 'POST', body: { fil: sel, godkand: !(appr && appr.fil === sel) } }); batchView(lab, kod); };
  el.querySelector('.nadd').onclick = async () => { const txt = el.querySelector('.ntext').value.trim(); if (!txt) return; await api(`/api/batches/${lab}/${kod}/notes`, { method: 'POST', body: { fil: sel, text: txt, ...pos } }); batchView(lab, kod); };
  el.querySelectorAll('[data-n]').forEach(b => b.onclick = async () => {
    const act = b.dataset.act; const body = act === 'reply' ? { svar: prompt(t('reply')) || '' } : { status: act };
    if (act === 'reply' && !body.svar) return;
    await api(`/api/batches/${lab}/${kod}/notes/${b.dataset.n}`, { method: 'PATCH', body }); batchView(lab, kod);
  });
}

async function filesTab(lab, kod) {
  const main = lab === 'video' ? 'edit.json' : 'job.json';
  const f = await api(`/api/batches/${lab}/${kod}/file?fil=${main}`).catch(() => ({ innehall: '' }));
  $('#tab').innerHTML = `<div class="grid2"><div class="card"><h3>${main}</h3><textarea class="code" id="editor">${esc(f.innehall)}</textarea><div class="row" style="margin-top:8px"><button class="primary" id="savef">${t('save')}</button><select id="otherf"><option value="">…</option>${B.filer.filter(x => /\.(json|md|txt|srt)$/.test(x.fil) && x.fil !== main).map(x => `<option>${x.fil}</option>`).join('')}</select></div></div>
    <div class="card"><h3>${t('files')}</h3><table>${B.filer.map(x => `<tr><td>${/\.(jpg|jpeg|png|mp4|mov|mp3|wav)$/i.test(x.fil) ? `<a href="${mediaUrl(lab, kod, x.fil)}" target="_blank">${x.fil}</a>` : x.fil}</td><td class="muted">${x.kb} kB</td><td class="muted">${x.andrad}</td></tr>`).join('')}</table></div></div>`;
  let cur = main;
  $('#savef').onclick = async () => { await api(`/api/batches/${lab}/${kod}/file`, { method: 'PUT', body: { fil: cur, innehall: $('#editor').value } }); toast(t('saved')); };
  $('#otherf').onchange = async e => { if (!e.target.value) return; cur = e.target.value; const r = await api(`/api/batches/${lab}/${kod}/file?fil=${encodeURIComponent(cur)}`); $('#editor').value = r.innehall; $('#tab h3').textContent = cur; };
}

function lagetTab() { $('#tab').innerHTML = `<pre>${esc(B.laget)}</pre>${B.extra['brief.md'] ? `<div class="card"><h3>${t('brief')}</h3><pre>${esc(B.extra['brief.md'])}</pre></div>` : ''}`; }

async function jobsTab(lab, kod) {
  const j = await api(`/api/jobs?kod=${kod}`);
  const steg = await api('/api/steg');
  $('#tab').innerHTML = `<div class="grid2"><div class="card"><h3>${t('jobs')}</h3>${j.senaste.map(x => `<div class="note"><b>${esc(x.namn)}</b> <span class="badge">${x.status}</span> <span class="muted">${x.start}</span> <a href="javascript:void(0)" data-log="${x.id}">${t('log')}</a> ${x.status === 'körs' ? `<a href="javascript:void(0)" data-stop="${x.id}">${t('stop')}</a>` : ''}</div>`).join('') || '<span class="muted">–</span>'}<pre id="joblog"></pre></div>
   <div class="card"><h3>${t('steps')}</h3><select id="stepsel">${Object.entries(steg).filter(([k, s]) => s.lab === lab).map(([k, s]) => `<option value="${k}">${k} · ${s.kostnad}</option>`).join('')}</select><div class="muted" id="stepdesc" style="margin:6px 0"></div><label class="l">${t('argument')}</label><textarea id="steparg"></textarea><div class="row" style="margin-top:8px"><button class="primary" id="steprun">${t('run')}</button></div></div></div>`;
  const showLog = async id => { const r = await api(`/api/jobs/${id}?rader=80`); $('#joblog').textContent = r.logg; if (r.status === 'körs') setTimeout(() => showLog(id), 2000); else batchView(lab, kod).then(() => { TAB = 'jobs'; }); };
  document.querySelectorAll('[data-log]').forEach(a => a.onclick = () => showLog(a.dataset.log));
  document.querySelectorAll('[data-stop]').forEach(a => a.onclick = async () => { await api(`/api/jobs/${a.dataset.stop}/stop`, { method: 'POST' }); jobsTab(lab, kod); });
  const upd = () => { $('#stepdesc').textContent = steg[$('#stepsel').value].vad; }; $('#stepsel').onchange = upd; upd();
  $('#steprun').onclick = () => runStep(lab, kod, $('#stepsel').value, $('#steparg').value.split('\n').map(s => s.trim()).filter(Boolean), steg[$('#stepsel').value].kostnad !== 'gratis');
  if (j.kors_nu.find(x => x.kod === kod)) showLog(j.kors_nu.find(x => x.kod === kod).id);
}

function uploadDialog(lab, kod) {
  const inp = document.createElement('input'); inp.type = 'file'; inp.multiple = true;
  inp.onchange = async () => { const fd = new FormData(); fd.append('mapp', lab === 'video' ? 'raw' : 'photos'); [...inp.files].forEach(f => fd.append('files', f)); toast('⬆ …'); const r = await api(`/api/batches/${lab}/${kod}/upload`, { method: 'POST', body: fd }); toast(r.filer.join(', ')); batchView(lab, kod); };
  inp.click();
}

async function voiceDialog(lab, kod) {
  const vs = await api('/api/voices').catch(() => []);
  $('#tab').innerHTML = `<div class="card"><h3>${t('voice')}</h3><label class="l">${t('pick_voice')}</label><input id="v_id" list="vlist" placeholder="röst-id eller karaktär"><datalist id="vlist">${vs.filter(v => v.id).map(v => `<option value="${v.id}">${esc(v.namn)}</option>`).join('')}</datalist>
    <label class="l">${t('text')}</label><textarea id="v_text"></textarea><label class="l">${t('filename')}</label><input id="v_name" placeholder="hookA"><div class="row" style="margin-top:8px"><button class="primary" id="v_go">${t('run')}</button></div></div>`;
  $('#v_go').onclick = () => runStep(lab, kod, 'rost', [$('#v_id').value, $('#v_text').value, $('#v_name').value], true);
}

/* ---------- kunskap ---------- */
async function knowledgeView() {
  const k = await api('/api/knowledge');
  const part = location.hash.split('/')[1] || 'rules';
  $('#side').innerHTML = `<input id="ksearch" placeholder="${t('search_knowledge')}"><div class="list">${[['rules', t('rules')], ['skills', t('skills')], ['products', t('products')], ['research', t('research')], ['gold', t('gold')]].map(([p, l]) => `<a href="#knowledge/${p}" class="${part === p ? 'active' : ''}">${l}</a>`).join('')}</div>`;
  $('#ksearch').onchange = async e => { const r = await api('/api/knowledge/search?ord=' + encodeURIComponent(e.target.value)); $('#content').innerHTML = r.map(h => `<div class="card"><h3>${esc(h.kalla)} · ${esc(h.avsnitt)}</h3><pre>${esc(h.text)}</pre></div>`).join('') || '<div class="muted">–</div>'; };
  const c = $('#content');
  const editor = (title, text, onsave, extra = '') => { c.innerHTML = `<div class="card"><div class="row top"><h3 style="margin:0">${esc(title)}</h3>${extra}</div><textarea class="code" id="ked">${esc(text)}</textarea><div class="row" style="margin-top:8px"><button class="primary" id="ksave">${t('save')}</button></div></div>`; $('#ksave').onclick = async () => { await onsave($('#ked').value); toast(t('saved')); }; };
  if (part === 'rules') {
    const which = location.hash.split('/')[2] || 'annonsregler';
    const r = await api('/api/knowledge/rules/' + which);
    editor('regler/' + which + '.md', r.text, txt => api('/api/knowledge/rules/' + which, { method: 'PUT', body: { text: txt } }),
      `<select onchange="location.hash='#knowledge/rules/'+this.value">${['annonsregler', 'ljud', 'ai', 'oversattning', 'copywriting', 'statics', 'sprakgranskning', 'beslut'].map(x => `<option ${x === which ? 'selected' : ''}>${x}</option>`).join('')}</select>`);
  } else if (part === 'skills') {
    const name = location.hash.split('/')[2];
    if (!name) { c.innerHTML = k.skills.map(s => `<div class="card"><h3><a href="#knowledge/skills/${s.namn}">${s.namn}</a></h3><div class="muted">${esc(s.beskrivning)}</div>${s.referenser.length ? `<div class="muted" style="font-size:12px">references/: ${s.referenser.join(', ')}</div>` : ''}</div>`).join('') + `<div class="card"><button id="newskill">+ skill</button></div>`; $('#newskill').onclick = () => { const n = prompt('namn'); if (n) location.hash = '#knowledge/skills/' + n; }; }
    else { const fil = location.hash.split('/').slice(3).join('/') || 'SKILL.md'; const r = await api(`/api/knowledge/skills/${name}?fil=${fil}`); editor(`skills/${name}/${fil}`, r.text.startsWith('(') ? `---\nname: ${name}\ndescription: ""\n---\n\n# ${name}\n` : r.text, txt => api(`/api/knowledge/skills/${name}?fil=${fil}`, { method: 'PUT', body: { text: txt } })); }
  } else if (part === 'products') {
    const tag = location.hash.split('/')[2];
    if (!tag) { c.innerHTML = `<div class="card">${k.produkter.map(p => `<div class="note"><a href="#knowledge/products/${p.tagg}">${p.tagg}</a> · ${esc(p.titel)} <span class="muted">(${p.fil}.md)</span></div>`).join('') || ''}<div class="row" style="margin-top:10px"><button id="newp">+ ${t('products')}</button></div></div>`; $('#newp').onclick = () => { const n = prompt('tagg (t.ex. P007)'); if (n) location.hash = '#knowledge/products/' + n; }; }
    else { const r = await api('/api/knowledge/products/' + tag); const brand = (k.produkter.find(p => p.tagg === tag) || {}).fil; editor(`produkter/${tag}`, r.text.startsWith('(') ? r.text.split('\n').slice(2).join('\n') : r.text, txt => api('/api/knowledge/products/' + tag, { method: 'PUT', body: { brand: brand ? brand.split('-').slice(1).join('-') || 'brand' : (prompt('brand') || 'brand'), text: txt } })); }
  } else if (part === 'research') {
    const tag = location.hash.split('/')[2], fil = location.hash.split('/').slice(3).join('/');
    if (!tag) { c.innerHTML = `<div class="card">${k.produkter.map(p => `<div class="note"><a href="#knowledge/research/${p.tagg}">${p.tagg}</a></div>`).join('')}<div class="row" style="margin-top:10px"><input id="rtag" placeholder="tagg" style="width:120px"><button onclick="location.hash='#knowledge/research/'+document.getElementById('rtag').value">→</button></div></div>`; }
    else if (!fil) { const r = await api('/api/knowledge/research/' + tag); c.innerHTML = `<div class="card"><h3>research/${tag}</h3>${r.filer.map(f => `<div class="note"><a href="#knowledge/research/${f}">${f}</a></div>`).join('') || '<span class="muted">–</span>'}<div class="row" style="margin-top:10px"><button id="newr">+ voc.md</button></div></div>`; $('#newr').onclick = () => location.hash = `#knowledge/research/${tag}/voc.md`; }
    else { const r = await api(`/api/knowledge/research/${tag}?fil=${encodeURIComponent(fil)}`); editor('research/' + fil, r.text.startsWith('(') ? '' : r.text, txt => api('/api/knowledge/research/' + tag, { method: 'PUT', body: { fil: fil.replace(tag + '/', ''), text: txt } })); }
  } else if (part === 'gold') {
    const r = await api('/api/knowledge/gold'); c.innerHTML = `<div class="card"><pre>${esc(r.text || (r.filer || []).join('\n'))}</pre></div>`;
  }
}

/* ---------- jobb & uppgifter ---------- */
async function jobsView() {
  const j = await api('/api/jobs'), ts = await api('/api/tasks'), k = await api('/api/knowledge');
  $('#side').innerHTML = '';
  $('#content').innerHTML = `<div class="grid2"><div class="card"><h3>${t('run_task')}</h3><textarea id="t_text" placeholder="${t('task_placeholder')}"></textarea>
    <div class="row" style="margin-top:8px"><select id="t_skill" style="width:auto"><option value="">${t('skill')}: –</option>${k.skills.map(s => `<option>${s.namn}</option>`).join('')}</select><input id="t_kod" placeholder="KOD" style="width:160px"><select id="t_lab" style="width:auto"><option>video</option><option>static</option></select><select id="t_model" style="width:auto"><option>opus</option><option>sonnet</option><option>haiku</option></select><label><input type="checkbox" id="t_cost" style="width:auto"> ${t('approve_cost')}</label><button class="primary" id="t_go">${t('run')}</button></div></div>
    <div class="card"><h3>${t('jobs')}</h3>${j.senaste.map(x => `<div class="note"><b>${esc(x.namn)}</b> <span class="badge">${x.status}</span> <span class="muted">${x.start}</span> <a href="javascript:void(0)" data-log="${x.id}">${t('log')}</a></div>`).join('') || '–'}<pre id="joblog"></pre></div></div>
    <div class="card"><h3>${t('tasks')}</h3>${ts.map(x => `<div class="note"><b>${esc(x.uppgift.slice(0, 90))}</b> <span class="badge">${x.status}</span> <span class="muted">${x.start} · ${x.skill || ''} ${x.kod || ''}</span> <a href="javascript:void(0)" data-task="${x.id}">${t('result')}</a> ${x.status === 'körs' ? `<a href="javascript:void(0)" data-tstop="${x.id}">${t('stop')}</a>` : ''}</div>`).join('') || '–'}<pre id="tasklog"></pre></div>`;
  $('#t_go').onclick = async () => { const r = await api('/api/tasks', { method: 'POST', body: { uppgift: $('#t_text').value, skill: $('#t_skill').value, kod: $('#t_kod').value, lab: $('#t_lab').value, modell: $('#t_model').value, godkann_kostnad: $('#t_cost').checked } }); toast(r.id); jobsView(); };
  document.querySelectorAll('[data-log]').forEach(a => a.onclick = async () => { const r = await api(`/api/jobs/${a.dataset.log}?rader=120`); $('#joblog').textContent = r.logg; });
  document.querySelectorAll('[data-task]').forEach(a => a.onclick = async () => { const r = await api(`/api/tasks/${a.dataset.task}`); $('#tasklog').textContent = `${t('tools')}:\n${(r.verktyg || []).join('\n')}\n\n${t('result')}:\n${r.svar || ''}\n\n${t('log')}:\n${r.logg}`; });
  document.querySelectorAll('[data-tstop]').forEach(a => a.onclick = async () => { await api(`/api/tasks/${a.dataset.tstop}/stop`, { method: 'POST' }); jobsView(); });
}

/* ---------- inställningar ---------- */
async function settingsView() {
  const s = await api('/api/settings'); SETTINGS = s;
  $('#side').innerHTML = '';
  const provs = s.leverantorer;
  const mcpUrl = s.bas_url.replace(/\/$/, '') + '/mcp';
  $('#content').innerHTML = `<div class="grid2">
   <div class="card"><h3>${t('settings')}</h3><label class="l">${t('studio_name')}</label><input id="s_name" value="${esc(s.studio_namn)}"><label class="l">${t('base_url')}</label><input id="s_url" value="${esc(s.bas_url)}">
     <label class="l">${t('language')}</label><select id="s_lang">${['sv', 'en', 'no', 'da'].map(l => `<option ${s.sprak === l ? 'selected' : ''}>${l}</option>`).join('')}</select>
     <label class="l">${t('captions')}</label><div class="row"><select id="s_capstyle" style="width:auto">${['box', 'outline', 'red', 'none'].map(x => `<option ${s.captions.style === x ? 'selected' : ''}>${x}</option>`).join('')}</select><input id="s_capsize" type="number" value="${s.captions.size}" style="width:80px"><input id="s_capy" type="number" step="0.01" value="${s.captions.y}" style="width:90px"></div>
     <label class="l">${t('webhook')}</label><input id="s_webhook" value="${esc(s.publicering.webhook)}"><label class="l">${t('notion_db')}</label><input id="s_notion" value="${esc(s.publicering.notion_database_id)}">
     <div class="row" style="margin-top:10px"><button class="primary" id="s_save">${t('save')}</button></div></div>
   <div class="card"><h3>${t('models')}</h3><table>${Object.entries(s.modeller).map(([f, m]) => `<tr><td>${t('functions.' + f)}</td><td><select data-f="${f}" class="mprov">${['auto', ...Object.keys(provs)].filter(p => p === 'auto' || provs[p].funktioner.includes(f)).map(p => `<option ${m.provider === p ? 'selected' : ''} value="${p}">${p}${provs[p] && !provs[p].klar ? ' (nyckel saknas)' : ''}</option>`).join('')}</select></td><td><input data-f="${f}" class="mmodel" value="${esc(m.model)}" placeholder="modell"></td></tr>`).join('')}</table><div class="row" style="margin-top:10px"><button class="primary" id="m_save">${t('save')}</button></div></div>
   <div class="card"><h3>${t('keys')}</h3><table>${Object.entries(s.nycklar).map(([k, v]) => `<tr><td>${v.namn}<br><span class="muted" style="font-size:11px">${k}</span></td><td><span class="badge ${v.satt ? 'approved' : ''}">${v.satt ? t('key_set') : t('key_missing')}</span></td><td><input data-k="${k}" type="password" placeholder="${t('key_value')}"></td><td><button data-ks="${k}">${t('save')}</button></td></tr>`).join('')}</table></div>
   <div class="card"><h3>${t('credits')}</h3><pre id="credits">…</pre></div>
   <div class="card"><h3>${t('mcp')}</h3><div class="muted">${t('mcp_help', { url: mcpUrl })}</div><pre>${mcpUrl}</pre><pre>claude mcp add --transport http studio ${mcpUrl} --header "Authorization: Bearer <token>"</pre><div class="muted">stdio (lokalt): <code>python -m studio.cli mcp</code></div></div>
  </div>`;
  $('#s_save').onclick = async () => { await api('/api/settings', { method: 'PUT', body: { studio_namn: $('#s_name').value, bas_url: $('#s_url').value, sprak: $('#s_lang').value, captions: { ...s.captions, style: $('#s_capstyle').value, size: +$('#s_capsize').value, y: +$('#s_capy').value }, publicering: { webhook: $('#s_webhook').value, notion_database_id: $('#s_notion').value } } }); toast(t('saved')); $('#brand').textContent = $('#s_name').value; };
  $('#m_save').onclick = async () => { const m = {}; document.querySelectorAll('.mprov').forEach(sel => { m[sel.dataset.f] = { provider: sel.value, model: document.querySelector(`.mmodel[data-f="${sel.dataset.f}"]`).value }; }); await api('/api/settings', { method: 'PUT', body: { modeller: m } }); toast(t('saved')); };
  document.querySelectorAll('[data-ks]').forEach(b => b.onclick = async () => { await api('/api/keys', { method: 'PUT', body: { namn: b.dataset.ks, varde: document.querySelector(`[data-k="${b.dataset.ks}"]`).value } }); toast(t('saved')); settingsView(); });
  api('/api/credits').then(c => { $('#credits').textContent = JSON.stringify(c.leverantorer, null, 1); });
}

/* ---------- routing ---------- */
async function route() {
  nav();
  const [root, a, b, c] = location.hash.split('/');
  try {
    if (root === '#knowledge') return knowledgeView();
    if (root === '#settings') return settingsView();
    if (root === '#jobs') return jobsView();
    const lab = a === 'static' ? 'static' : 'video';
    await sidebar(lab);
    if (c) return batchView(lab, c);
    $('#content').innerHTML = `<div class="muted">${t(lab + '_lab')}</div>`;
  } catch (e) { console.error(e); }
}
window.addEventListener('hashchange', route);
(async () => {
  if (TOKEN) document.cookie = 'studio_token=' + TOKEN + ';path=/;SameSite=Lax';
  await loadLang();
  try { ME = await api('/api/me'); $('#brand').textContent = ME.namn || 'Studio'; } catch {}
  if (!location.hash) location.hash = '#lab/video';
  route(); pollJobs(); setInterval(pollJobs, 4000);
})();
