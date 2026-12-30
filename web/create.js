/* Producera: Create (Swap video), Review, Translations, Publish, swap-vyn + generering i Characters/Rooms/Catalog.
   Laddas efter app.js och ersätter produceView och cardsView där. */
let MODELS = null;
async function models() { if (!MODELS) MODELS = await api('/api/gen/models'); return MODELS; }
const usd = cr => (cr * 0.005).toFixed(2);
const sel = (id, opts, cur, blank) => `<select id="${id}">${blank ? `<option value="">${blank}</option>` : ''}${opts.map(o => `<option value="${esc(o[0])}" ${o[0] === cur ? 'selected' : ''}>${esc(o[1])}</option>`).join('')}</select>`;
const badgeSt = s => `<span class="badge ${{ godkand: 'approved', att_granska: 'review', avbojd: 'bad', kors: 'run', fel: 'bad', utkast: 'review', genereras: 'run', 'godkänd': 'approved' }[s] || ''}">${t('st.' + s) === 'st.' + s ? s : t('st.' + s)}</span>`;
async function pollJob(id, onLine, onDone) {
  const r = await api(`/api/jobs/${id}?rader=12`).catch(() => null);
  if (!r) return;
  onLine && onLine(r);
  if (r.status === 'körs' || r.status === 'startar') setTimeout(() => pollJob(id, onLine, onDone), 2500); else { await refreshData(); onDone && onDone(r); }
}

/* ---------- Producera (meny) ---------- */
async function produceView(a, b, c) {
  if (a === 'static' && c) { crumb([t('nav.produce'), brandLabel(), c]); document.body.classList.remove('nolist'); batchList('static'); return batchView('static', c); }
  if (a === 'edit') { document.body.classList.remove('nolist'); batchList('video'); crumb([t('nav.produce'), 'Edit', brandLabel()]); if (c) return batchView('video', c); return editHome(); }
  document.body.classList.add('nolist');
  if (a === 'review') return reviewView();
  if (a === 'translations') return translationsView();
  if (a === 'publish') return publishView();
  if (a === 'static') { document.body.classList.remove('nolist'); batchList('static'); crumb([t('nav.produce'), t('static_lab'), brandLabel()]); $('#content').innerHTML = `<div class="card"><h3>🎨 ${t('static_lab')}</h3><div class="muted">${t('static_lab_sub')}</div><div class="row" style="margin-top:10px"><button class="primary" id="newstatic">＋ ${t('new_batch')}</button></div></div>`; $('#newstatic').onclick = () => newBatchForm('static'); return; }
  return createView(b || 'swapvideo');
}
function editHome() {
  $('#content').innerHTML = `<div class="row top"><div><h2>Edit</h2><span class="muted">${t('edit_sub')}</span></div><div class="row"><button class="primary" id="e_new">＋ ${t('new_edit')}</button></div></div>
    <div class="card"><div class="muted">${t('edit_pick')}</div></div>`;
  $('#e_new').onclick = () => newBatchForm('video');
}

/* ---------- Create ---------- */
let CR = { del: 'en', src: 'library', file: null, lib: '', url: '', start: 0, slut: 0, modell: 'bytedance/seedance-2-mini', sek: 4, val: { karaktar: '', rum: '', produkter: [] } };
async function createView(tab) {
  crumb([t('nav.produce'), 'Create', brandLabel()]);
  const b = curBrand();
  const tabs = [['swapvideo', t('cr.swap_video')], ['swapstatic', t('cr.swap_static')], ['staticbrief', t('cr.static_brief')], ['videobrief', t('cr.video_brief')]];
  const head = `<div class="row top"><div><h2>Create</h2><span class="muted">${t('cr.sub')}</span></div></div>
    <div class="tabs">${tabs.map(([k, l]) => `<a href="#produce/create/${k}" class="${k === tab ? 'active' : ''}">${l}</a>`).join('')}</div>`;
  if (tab === 'staticbrief') { $('#content').innerHTML = head; const w = document.createElement('div'); $('#content').appendChild(w); const h = $('#content'); newBatchForm('static'); h.insertAdjacentHTML('afterbegin', head); return; }
  if (tab === 'videobrief') { newBatchForm('video'); $('#content').insertAdjacentHTML('afterbegin', head); return; }
  if (tab === 'swapstatic') { $('#content').innerHTML = head + `<div class="card"><h3>${t('cr.swap_static')}</h3><div class="muted">${t('cr.swap_static_sub')}</div><div class="row" style="margin-top:10px"><button class="primary" id="ss_go">＋ ${t('new_batch')}</button></div></div>`; $('#ss_go').onclick = () => newBatchForm('static'); return; }
  if (!b) { $('#content').innerHTML = head + `<div class="card muted">${t('pick_brand_first')}</div>`; return; }
  const [m, lib, chars, rooms, cat, swaps] = await Promise.all([models(), api('/api/swaps?tagg=' + b.tagg), api(`/api/brands/${b.tagg}/characters`), api(`/api/brands/${b.tagg}/rooms`), api(`/api/brands/${b.tagg}/catalog`), api('/api/swaps/list?tagg=' + b.tagg).then(x => x.filter(s => !s.flera))]);
  const hela = await api('/api/flera/list?tagg=' + b.tagg), flera = CR.del === 'flera';
  const est = await api(`/api/gen/estimate?modell=${encodeURIComponent(CR.modell)}&sekunder=${CR.sek}`);
  $('#content').innerHTML = head + `
  <div class="cr">
   <div class="step"><div class="n">1</div><div class="bd"><h3>${t('cr.s1')}</h3>
    <div class="row pills" style="margin-bottom:8px">${[['en', t('fl.one')], ['flera', t('fl.many')]].map(([k, l]) => `<button class="pill ${CR.del === k ? 'on' : ''}" data-del="${k}">${l}</button>`).join('')}<span class="muted">${flera ? t('fl.many_help') : ''}</span></div>
    <div class="row pills">${[['library', t('cr.src_library')], ['file', t('cr.src_file')], ['url', t('cr.src_url')]].map(([k, l]) => `<button class="pill ${CR.src === k ? 'on' : ''}" data-src="${k}">${l}</button>`).join('')}</div>
    <div id="srcbox" style="margin-top:8px">
     ${CR.src === 'library' ? (lib.length ? `<div class="gallery small">${lib.slice(0, 24).map(x => `<a class="g ${CR.lib === `library:${x.kod}/Exports/${x.fil}` ? 'on' : ''}" data-lib="library:${x.kod}/Exports/${x.fil}"><video src="${mediaUrl('video', x.kod, 'Exports/' + x.fil)}" muted preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()"></video><div class="cap"><b>${x.kod} ${x.variant}</b>${x.godkand ? '✓' : ''}</div></a>`).join('')}</div>` : `<div class="muted">${t('cr.no_library')}</div>`) : ''}
     ${CR.src === 'file' ? `<div class="row"><button id="cr_file">⬆ ${t('upload_video')}</button><span class="muted" id="cr_fname">${CR.file ? esc(CR.file.name) : ''}</span></div>` : ''}
     ${CR.src === 'url' ? `<input id="cr_url" value="${esc(CR.url)}" placeholder="https://www.tiktok.com/@…/video/… · Instagram · YouTube · direktlänk .mp4">` : ''}
    </div>
    <div class="row ${flera ? 'hide' : ''}" style="margin-top:8px"><label class="l" style="margin:0">${t('cr.from_s')}</label><input id="cr_start" type="number" step="0.5" min="0" value="${CR.start}" style="width:80px"><label class="l" style="margin:0">${t('cr.to_s')}</label><input id="cr_slut" type="number" step="0.5" min="0" value="${CR.slut || ''}" placeholder="auto" style="width:80px"><span class="muted">${t('cr.len_help')}</span></div>
   </div></div>
   <div class="step"><div class="n">2</div><div class="bd"><h3>${t('cr.s2')}</h3>
    <textarea id="cr_wish" placeholder="${t('cr.wish_ph')}">${esc(CR.wish || '')}</textarea>
    <div class="row pills" style="margin-top:6px">${[t('cr.q1'), t('cr.q2'), t('cr.q3')].map(q => `<button class="pill" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
    <div class="grid3" style="margin-top:10px">
      <div><label class="l">${t('cr.person')}</label>${sel('cr_kar', chars.map(c => [c.id, c.namn + (c.falt && c.falt.status === 'godkänd' ? ' ✓' : '')]), CR.val.karaktar, t('cr.keep'))}</div>
      <div><label class="l">${t('cr.env')}</label>${sel('cr_rum', rooms.map(c => [c.id, c.namn]), CR.val.rum, t('cr.keep'))}</div>
      <div><label class="l">${t('cr.product')}</label>${sel('cr_prod', cat.map(c => [c.id, c.namn]), CR.val.produkter[0] || '', cat.length ? t('cr.all_products') : t('cr.no_products'))}</div>
    </div>
    <div class="muted" style="font-size:12px;margin-top:6px">${t('cr.product_note')} <a href="#swaps/characters">Characters</a> · <a href="#swaps/rooms">Rooms</a> · <a href="#brand/catalog">Catalog</a></div>
   </div></div>
   <div class="step"><div class="n">3</div><div class="bd"><h3>${t('cr.s3')}</h3><div class="muted">${t('cr.s3_sub')}</div>
    ${hela.length ? `<div class="gallery small" style="margin-top:8px">${hela.slice(0, 12).map(s => `<a class="g" href="#lab/video/${s.tagg}/${s.kod}/flera/${s.id}">${s.har_resultat ? `<video src="${mediaUrl('video', s.kod, 'flera/' + s.id + '/result.mp4')}" muted preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()"></video>` : `<img src="${mediaUrl('video', s.kod, 'flera/' + s.id + '/' + s.bild)}">`}<div class="cap"><b>▦ ${esc(s.namn)}</b>${badgeSt(s.status)}</div></a>`).join('')}</div>` : ''}
    ${swaps.length ? `<div class="gallery small" style="margin-top:8px">${swaps.slice(0, 12).map(s => `<a class="g" href="#lab/video/${s.tagg}/${s.kod}/swap/${s.id}">${s.har_resultat ? `<video src="${mediaUrl('video', s.kod, 'swaps/' + s.id + '/result.mp4')}" muted preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()"></video>` : s.har_startbild ? `<img src="${mediaUrl('video', s.kod, 'swaps/' + s.id + '/startbild.png')}">` : `<div class="ph">⇄</div>`}<div class="cap"><b>${esc(s.namn || s.onskan || s.id)}</b>${badgeSt(s.status)}</div></a>`).join('')}</div>` : ''}
   </div></div>
  </div>
  <div class="crbar"><span class="muted" id="cr_clip">${CR.src === 'file' ? (CR.file ? CR.file.name : '–') : CR.src === 'url' ? (CR.url || '–') : (CR.lib ? CR.lib.replace('library:', '') : '–')}</span>
    ${sel('cr_model', m.video.map(v => [v.id, v.namn + ' · 720p' + (v.rek ? ' · ' + t('cr.recommended') : '')]), CR.modell)}
    <span class="${flera ? 'hide' : ''}">${sel('cr_sek', [[4, 'Test · 4 s'], [5, '5 s'], [6, '6 s'], [8, '8 s'], [10, '10 s'], [12, '12 s'], [15, '15 s']].map(([a, b]) => [String(a), b]), String(CR.sek))}</span>
    <span class="price ${flera ? 'hide' : ''}" title="${t('cr.price_help')}">≈ ${est.credits} credits · $${est.usd}</span>
    <button class="primary" id="cr_go">${flera ? t('fl.find') : t('cr.go')}</button></div>`;
  $$('[data-del]').forEach(x => x.onclick = () => { CR.wish = $('#cr_wish').value; CR.del = x.dataset.del; createView(tab); });
  $$('[data-src]').forEach(x => x.onclick = () => { CR.src = x.dataset.src; createView(tab); });
  $$('[data-lib]').forEach(x => x.onclick = () => { CR.lib = x.dataset.lib; $$('[data-lib]').forEach(y => y.classList.toggle('on', y === x)); $('#cr_clip').textContent = CR.lib.replace('library:', ''); });
  $$('[data-q]').forEach(x => x.onclick = () => { $('#cr_wish').value = ($('#cr_wish').value ? $('#cr_wish').value + ' ' : '') + x.dataset.q; });
  if ($('#cr_file')) $('#cr_file').onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'video/*'; inp.onchange = () => { CR.file = inp.files[0]; $('#cr_fname').textContent = CR.file.name; $('#cr_clip').textContent = CR.file.name; }; inp.click(); };
  if ($('#cr_url')) $('#cr_url').oninput = () => { CR.url = $('#cr_url').value.trim(); $('#cr_clip').textContent = CR.url; };
  const re = async () => { CR.modell = $('#cr_model').value; CR.sek = +$('#cr_sek').value; CR.wish = $('#cr_wish').value; const e = await api(`/api/gen/estimate?modell=${encodeURIComponent(CR.modell)}&sekunder=${CR.sek}`); $('.price').textContent = `≈ ${e.credits} credits · $${e.usd}`; };
  $('#cr_model').onchange = re; $('#cr_sek').onchange = re;
  $('#cr_go').onclick = async () => {
    CR.wish = $('#cr_wish').value.trim(); CR.start = +$('#cr_start').value || 0; CR.slut = +$('#cr_slut').value || 0; CR.modell = $('#cr_model').value; CR.sek = +$('#cr_sek').value;
    CR.val = { karaktar: $('#cr_kar').value, rum: $('#cr_rum').value, produkter: $('#cr_prod').value ? [$('#cr_prod').value] : [] };
    const fd = new FormData(); fd.append('tagg', b.tagg); fd.append('onskan', CR.wish); fd.append('start', CR.start); fd.append('slut', CR.slut); fd.append('val', JSON.stringify(CR.val)); fd.append('modell', CR.modell); fd.append('sekunder', CR.sek);
    if (CR.src === 'file') { if (!CR.file) return toast(t('cr.need_clip')); fd.append('file', CR.file); } else if (CR.src === 'url') { if (!CR.url) return toast(t('cr.need_clip')); fd.append('lank', CR.url); } else { if (!CR.lib) return toast(t('cr.need_clip')); fd.append('lank', CR.lib); }
    $('#cr_go').disabled = true; $('#cr_go').textContent = flera ? t('fl.finding') : t('cr.cutting');
    try {
      if (flera) {
        const m = await api('/api/flera/new', { method: 'POST', body: fd });
        await refreshData(); CR.file = null; CR.lib = ''; CR.url = '';
        location.hash = `#lab/video/${m.tagg}/${m.kod}/flera/${m.id}`;
        return;
      }
      const s = await api('/api/swaps/new', { method: 'POST', body: fd });
      await api(`/api/swaps/${s.kod}/${s.id}/tolka`, { method: 'POST' });
      await refreshData(); CR.file = null; CR.lib = ''; CR.url = '';
      location.hash = `#lab/video/${s.tagg}/${s.kod}/swap/${s.id}`;
    } catch (e) { $('#cr_go').disabled = false; $('#cr_go').textContent = flera ? t('fl.find') : t('cr.go'); }
  };
}

/* ---------- Flera delar: hela videon, välj scener ---------- */
let FL = { id: '', valda: null, per: {} };
async function fleraView(kod, mid) {
  document.body.classList.add('nolist');
  const m = await api(`/api/flera/${kod}/${mid}`);
  const tagg = m.tagg, [mod, chars, rooms, cat] = await Promise.all([models(), api(`/api/brands/${tagg}/characters`), api(`/api/brands/${tagg}/rooms`), api(`/api/brands/${tagg}/catalog`)]);
  crumb([t('nav.produce'), 'Create', kod, m.namn]);
  if (FL.id === mid && FL.behall) { m.onskan = FL.behall.wish; m.val = FL.behall.val; m.modell = FL.behall.modell; const per = {}; m.scener.forEach((s, i) => { const o = FL.behall.per[s.fran + '-' + s.till]; if (o !== undefined) per[i] = o; }); FL = { id: mid, valda: new Set(m.scener.map((s, i) => FL.behall.scener.has(s.fran + '-' + s.till) ? i : -1).filter(i => i >= 0)), per }; }
  if (FL.id !== mid || !FL.valda) FL = { id: mid, valda: new Set(m.scener.map((s, i) => s.swap ? i : -1).filter(i => i >= 0)), per: {} };
  const running = m.jobb, med = f => mediaUrl('video', kod, `flera/${mid}/${f}`), sek = x => x.toFixed(1).replace(/\.0$/, '') + ' s';
  const harSwap = m.scener.some(s => s.swap), klara = m.scener.filter(s => s.klar).length, utanPlan = m.scener.some(s => s.swap && !s.klar && !s.swapinfo.plan_ok), kvar = m.scener.some(s => s.swap && !s.klar);
  const tile = (s, i) => `<div class="fl ${FL.valda.has(i) ? 'on' : ''} ${s.for_lang ? 'lang' : ''}" data-scen="${i}">
      <div class="im">${s.klar ? `<video src="${mediaUrl('video', kod, `swaps/${s.swap}/result.mp4`)}" muted loop preload="metadata" onmouseenter="this.play()" onmouseleave="this.pause()"></video>` : `<img src="${med(s.bild)}">`}<span class="nr">${s.nr}</span>${FL.valda.has(i) ? '<span class="ck">✓</span>' : ''}</div>
      <div class="cap"><b>${sek(s.start)} – ${sek(s.slut)}</b><span class="muted">${sek(s.langd)}${s.klar ? ` · ${t('fl.done')}` : s.pris ? ` · ≈ ${s.pris} cr` : ''}</span>${s.for_lang ? `<span class="warn">${t('fl.too_long')}</span>` : ''}${s.swapinfo && s.swapinfo.status === 'fel' ? `<span class="warn">⚠ ${esc((s.swapinfo.fel || '').slice(0, 90))}</span>` : ''}</div>
      ${s.klar ? '' : `<div class="tl"><button data-dela="${i}" title="${t('fl.split_help')}">✂ ${t('fl.split')}</button>${i < m.scener.length - 1 ? `<button data-ihop="${i}" title="${t('fl.merge_help')}">⇤⇥ ${t('fl.merge')}</button>` : ''}</div>`}</div>`;
  const planrad = s => { const p = s.swapinfo.plan || {}, q = s.swapinfo.qa; const r = (k, o) => o && o.byts ? `<span><b>${k}:</b> ${esc(o.till)}</span>` : ''; return `<div class="flplan"><b>${t('fl.scene')} ${s.nr}</b><div>${r(t('cr.person'), p.person)}${r(t('cr.env'), p.miljo)}${r(t('cr.product'), p.produkt)}${Object.keys(p).length ? '' : `<span class="muted">${t('fl.no_plan')}</span>`}${q && q.poang != null ? `<span class="muted">QA ${q.poang}/10 ${esc(q.kommentar || '')}</span>` : ''}</div>${badgeSt(s.swapinfo.status)}<a href="#lab/video/${tagg}/${kod}/swap/${s.swap}"><button>${s.klar ? t('fl.redo') : t('fl.edit')}</button></a></div>`; };
  $('#content').innerHTML = `<div class="row top"><div><h2>▦ ${esc(m.namn)} ${badgeSt(m.status)}</h2><span class="muted">${kod} · ${sek(m.langd)} · ${m.bredd}×${m.hojd} · ${m.scener.length} ${t('fl.scenes')}</span></div><div class="row"><a href="#produce/create"><button>＋ ${t('cr.new')}</button></a><button class="danger" id="fl_del">🗑</button></div></div>
   ${m.fel ? `<div class="card warn">⚠ ${esc(m.fel)}</div>` : ''}
   <div class="flgrid"><div class="card"><h3>${t('sw.original')}</h3><video id="fl_org" src="${med('source.mp4')}" controls playsinline></video></div>
    <div class="card ${m.status === 'godkand' ? 'appr' : ''}"><h3>${t('fl.result')}</h3>${m.har_resultat ? `<video src="${med('result.mp4')}${med('').includes('?') ? '&' : '?'}v=${encodeURIComponent(m.andrad)}" controls playsinline></video><div class="row" style="margin-top:8px"><button class="primary" data-st="godkand">✓ ${t('sw.approve')}</button><button data-st="avbojd">${t('sw.reject')}</button><button id="fl_satt">↻ ${t('fl.reassemble')}</button></div>` : `<div class="ph">${running ? '⏳ ' + t('working') : t('sw.not_yet')}</div>`}</div></div>
   <div class="card"><h3>1 · ${t('fl.s1')}</h3><div class="muted">${t('fl.s1_sub')}</div><div class="fltiles">${m.scener.map(tile).join('')}</div></div>
   <div class="card"><h3>2 · ${t('cr.s2')}</h3><textarea id="fl_wish" rows="2" placeholder="${t('cr.wish_ph')}">${esc(m.onskan)}</textarea>
    <div class="grid3" style="margin-top:10px"><div><label class="l">${t('cr.person')}</label>${sel('fl_kar', chars.map(c => [c.id, c.namn]), m.val.karaktar, t('cr.keep'))}</div><div><label class="l">${t('cr.env')}</label>${sel('fl_rum', rooms.map(c => [c.id, c.namn]), m.val.rum, t('cr.keep'))}</div><div><label class="l">${t('cr.product')}</label>${sel('fl_prod', cat.map(c => [c.id, c.namn]), m.val.produkter[0] || '', cat.length ? t('cr.all_products') : t('cr.no_products'))}</div></div>
    <details style="margin-top:8px" ${m.scener.some(s => s.onskan) ? 'open' : ''}><summary class="muted">${t('fl.per_scene')}</summary><div id="fl_per"></div></details></div>
   ${harSwap ? `<div class="card"><h3>3 · ${t('sw.plan')}</h3>${m.scener.filter(s => s.swap).map(planrad).join('')}</div>` : ''}
   <pre id="sw_log" class="${running ? '' : 'hide'}"></pre>
   <div class="crbar">${sel('fl_model', mod.video.map(v => [v.id, v.namn + ' · 720p' + (v.rek ? ' · ' + t('cr.recommended') : '')]), m.modell)}<span class="price" id="fl_pris"></span>
    <button class="${harSwap ? '' : 'primary'}" id="fl_plan" ${running ? 'disabled' : ''}>${harSwap ? t('fl.update_plan') : t('fl.make_plan')}</button>
    ${kvar && !utanPlan ? `<button class="primary" id="fl_kor" ${running ? 'disabled' : ''}>▶ ${t('fl.run')} · ≈ ${m.kostnad.kvar} credits · $${m.kostnad.kvar_usd}</button>` : ''}</div>`;
  const post = (steg, body = {}) => api(`/api/flera/${kod}/${mid}/${steg}`, { method: 'POST', body });
  const jobb = r => { if (!r.jobb_id) { toast(r.status); return; } const l = $('#sw_log'); l.classList.remove('hide'); $$('.crbar button').forEach(b => b.disabled = true); pollJob(r.jobb_id, x => { if ($('#sw_log')) $('#sw_log').textContent = x.logg; }, () => { if (location.hash.endsWith(`/flera/${mid}`)) fleraView(kod, mid); }); };
  const visa = () => {
    const v = [...FL.valda].sort((a, b) => a - b), nya = v.filter(i => !m.scener[i].klar), sum = nya.reduce((a, i) => a + (m.scener[i].pris || 0), 0);
    $('#fl_pris').textContent = v.length ? `${v.length} ${t('fl.chosen')} · ≈ ${sum.toFixed(1).replace(/\.0$/, '')} credits · $${usd(sum)}${m.kostnad.verklig ? ` · ${t('sw.real')}: ${m.kostnad.verklig}` : ''}` : t('fl.pick');
    $('#fl_per').innerHTML = v.map(i => `<label class="l">${t('fl.scene')} ${i + 1}</label><input data-per="${i}" value="${esc(FL.per[i] ?? m.scener[i].onskan)}" placeholder="${t('fl.same')}">`).join('');
    $$('[data-per]').forEach(x => x.oninput = () => { FL.per[x.dataset.per] = x.value; });
  };
  visa();
  $$('.fl .im').forEach(x => x.onclick = () => { const e = x.parentElement, i = +e.dataset.scen, s = m.scener[i]; if (s.for_lang) return toast(t('fl.too_long')); if (s.klar) return; FL.valda.has(i) ? FL.valda.delete(i) : FL.valda.add(i); e.classList.toggle('on', FL.valda.has(i)); const c = x.querySelector('.ck'); c ? c.remove() : x.insertAdjacentHTML('beforeend', '<span class="ck">✓</span>'); $('#fl_org').currentTime = s.start + 0.05; visa(); });
  const form = () => ({ onskan: $('#fl_wish').value.trim(), modell: $('#fl_model').value, val: { karaktar: $('#fl_kar').value, rum: $('#fl_rum').value, produkter: $('#fl_prod').value ? [$('#fl_prod').value] : [] } });
  const byt = async (steg, body) => { try { const r = await post(steg, body); if (r.status === 'upptagen') return toast(r.status); const key = i => m.scener[i].fran + '-' + m.scener[i].till, f = form(); FL.behall = { scener: new Set([...FL.valda].map(key)), per: Object.fromEntries(Object.entries(FL.per).map(([i, v]) => [key(i), v])), wish: f.onskan, val: f.val, modell: f.modell }; fleraView(kod, mid); } catch { } };
  $$('[data-dela]').forEach(x => x.onclick = () => { const s = m.scener[+x.dataset.dela], v = prompt(t('fl.split_at', { a: s.start, b: s.slut }), ((s.start + s.slut) / 2).toFixed(1)); if (v) byt('dela', { vid: parseFloat(v.replace(',', '.')) || 0 }); });
  $$('[data-ihop]').forEach(x => x.onclick = () => byt('ihop', { nr: +x.dataset.ihop }));
  $('#fl_plan').onclick = async () => {
    if (!FL.valda.size) return toast(t('fl.pick'));
    $('#fl_plan').disabled = true; $('#fl_plan').textContent = t('cr.cutting');
    const per = {}; $$('[data-per]').forEach(x => { per[x.dataset.per] = x.value.trim(); });
    try {
      const r = await post('valj', { scener: [...FL.valda], onskan_per_scen: per, ...form() });
      if (r.status === 'upptagen') { toast(r.status); return fleraView(kod, mid); }
      jobb(await post('tolka'));
    } catch { fleraView(kod, mid); }
  };
  if ($('#fl_kor')) $('#fl_kor').onclick = async () => {
    const k = (await post('kor')).kostnad; if (!k) return toast(t('working'));
    if (confirm(t('fl.confirm', { n: m.scener.filter(s => s.swap && !s.klar).length, credits: k.kvar, usd: k.kvar_usd }))) jobb(await post('kor', { godkann_kostnad: true }));
  };
  if ($('#fl_satt')) $('#fl_satt').onclick = async () => jobb(await post('satt'));
  $$('[data-st]').forEach(x => x.onclick = async () => { await post('status', { status: x.dataset.st }); toast(t('saved')); fleraView(kod, mid); });
  $('#fl_del').onclick = async () => { if (!confirm(t('fl.confirm_delete'))) return; await api(`/api/flera/${kod}/${mid}`, { method: 'DELETE' }); location.hash = '#produce/create'; };
  if (running) jobb({ jobb_id: running.id });
}

/* ---------- swap-vyn (plan, kör, resultat) ---------- */
async function swapView(kod, sid) {
  document.body.classList.remove('nolist'); batchList('video');
  const s = await api(`/api/swaps/${kod}/${sid}`);
  const m = await models();
  crumb([t('nav.produce'), 'Create', kod, s.namn || sid]);
  const p = s.plan || {}, q = s.qa, running = s.jobb;
  const med = f => { const u = mediaUrl('video', kod, `swaps/${sid}/${f}`); return u + (u.includes('?') ? '&' : '?') + 'v=' + encodeURIComponent(s.andrad || ''); };
  const card = (k, title, obj) => `<div class="pc ${obj && obj.byts ? 'on' : ''}"><div class="ttl">${title} ${obj ? (obj.byts ? `<span class="badge approved">${t('sw.changes')}</span>` : `<span class="badge">${t('sw.stays')}</span>`) : ''}</div><textarea data-plan="${k}" rows="2">${esc(obj ? obj.till : '')}</textarea></div>`;
  $('#content').innerHTML = `<div class="row top"><div><h2>⇄ ${esc(s.namn || s.onskan || sid)} ${badgeSt(s.status)}</h2><span class="muted">${kod} · ${s.kalla.typ}: ${esc(s.kalla.lank || '')} · ${s.kalla.start}s–${s.kalla.slut}s · ${s.kalla.bredd}×${s.kalla.hojd} (${s.aspect})</span></div>
     <div class="row">${s.flera ? `<a href="#lab/video/${s.tagg}/${kod}/flera/${s.flera.id}"><button class="primary">← ${t('fl.back')}</button></a>` : ''}<a href="#produce/create"><button>＋ ${t('cr.new')}</button></a>${s.flera ? '' : '<button class="danger" id="sw_del">🗑</button>'}</div></div>
   <div class="swgrid">
    <div class="card"><h3>${t('sw.original')}</h3><video src="${med('clip.mp4')}" controls muted playsinline></video></div>
    <div class="card"><h3>${t('sw.startimage')}</h3>${s.steg.startbild ? `<img src="${med('startbild.png')}">` : `<div class="ph">${t('sw.not_yet')}</div>`}</div>
    <div class="card ${s.status === 'godkand' ? 'appr' : ''}"><h3>${t('sw.result')}</h3>${s.steg.video ? `<video src="${med('result.mp4')}" controls playsinline></video>` : `<div class="ph">${running ? '⏳ ' + t('working') : t('sw.not_yet')}</div>`}
      ${q ? `<div class="qa"><b>QA ${q.poang != null ? q.poang + '/10' : ''}</b> ${esc(q.kommentar || '')}${(q.fel || []).length ? `<ul>${q.fel.map(f => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}</div>` : ''}
      ${s.steg.video ? `<div class="row" style="margin-top:8px"><button class="primary" data-st="godkand">✓ ${t('sw.approve')}</button><button data-st="avbojd">${t('sw.reject')}</button><button id="sw_redo">↻ ${t('sw.redo')}</button><button id="sw_still" title="${t('sw.still_help')}">🖼 ${t('sw.still')}</button><a href="#lab/video/${s.tagg}/${kod}"><button>${t('sw.to_edit')}</button></a></div>` : ''}</div>
   </div>
   <div class="card"><h3>${t('sw.plan')} <span class="muted">${s.status === 'ny' ? t('sw.interpreting') : ''}</span></h3>
     <label class="l">${t('cr.s2')}</label><textarea id="sw_wish" rows="2">${esc(s.onskan)}</textarea>
     <div class="plancards">${card('person', t('cr.person'), p.person)}${card('miljo', t('cr.env'), p.miljo)}${card('produkt', t('cr.product'), p.produkt)}
       <div class="pc"><div class="ttl">${t('sw.stays_title')}</div><textarea data-plan="star_kvar" rows="2">${esc(p.star_kvar || '')}</textarea></div></div>
     <details style="margin-top:8px"><summary class="muted">${t('sw.prompts')}</summary><label class="l">prompt_startbild</label><textarea data-plan="prompt_startbild" rows="4">${esc(p.prompt_startbild || '')}</textarea><label class="l">prompt_video</label><textarea data-plan="prompt_video" rows="4">${esc(p.prompt_video || '')}</textarea></details>
     ${s.analys && s.analys.shot ? `<details style="margin-top:8px"><summary class="muted">${t('sw.analysis')}</summary><pre>${esc(JSON.stringify(s.analys, null, 1))}</pre></details>` : ''}
     <div class="row" style="margin-top:10px;flex-wrap:wrap">${sel('sw_model', m.video.map(v => [v.id, v.namn + ' · 720p']), s.modell)}${sel('sw_sek', (s.flera ? [s.sekunder] : [4, 5, 6, 8, 10, 12, 15]).map(x => [String(x), x + ' s']), String(s.sekunder))}
       <span class="price">≈ ${s.kostnad.uppskattad} credits · $${usd(s.kostnad.uppskattad)}${s.kostnad.verklig ? ` · ${t('sw.real')}: ${s.kostnad.verklig} credits` : ''}</span>
       <button id="sw_save">${t('save')}</button><button id="sw_tolka">${t('sw.interpret_again')}</button><button class="primary" id="sw_run" ${running ? 'disabled' : ''}>▶ ${t('sw.run')} · $${usd(s.kostnad.uppskattad)}</button></div>
     <pre id="sw_log" class="${running ? '' : 'hide'}"></pre></div>`;
  const collect = () => { const plan = {}; $$('[data-plan]').forEach(x => { const k = x.dataset.plan; if (['person', 'miljo', 'produkt'].includes(k)) plan[k] = { byts: !!x.value.trim() && !(p[k] && !p[k].byts && x.value === p[k].till), till: x.value }; else plan[k] = x.value; }); return { onskan: $('#sw_wish').value, modell: $('#sw_model').value, sekunder: +$('#sw_sek').value, plan }; };
  const save = async () => { await api(`/api/swaps/${kod}/${sid}`, { method: 'PUT', body: collect() }); };
  $('#sw_save').onclick = async () => { await save(); toast(t('saved')); swapView(kod, sid); };
  $('#sw_model').onchange = $('#sw_sek').onchange = async () => { await save(); swapView(kod, sid); };
  $('#sw_tolka').onclick = async () => { await save(); const r = await api(`/api/swaps/${kod}/${sid}/tolka`, { method: 'POST' }); if (r.jobb_id) watchSwapJob(kod, sid, r.jobb_id); };
  $('#sw_run').onclick = async () => {
    await save();
    const r0 = await api(`/api/swaps/${kod}/${sid}/kor`, { method: 'POST', body: { godkann_kostnad: false } });
    const k = r0.kostnad || {};
    if (!confirm(t('sw.confirm', { credits: k.credits, usd: k.usd }))) return;
    const r = await api(`/api/swaps/${kod}/${sid}/kor`, { method: 'POST', body: { godkann_kostnad: true } });
    if (r.jobb_id) watchSwapJob(kod, sid, r.jobb_id); else toast(r.status);
  };
  if ($('#sw_still')) $('#sw_still').onclick = async () => {
    if (!confirm(t('sw.still_confirm'))) return;
    $('#sw_still').disabled = true; toast(t('working'));
    try { const r = await api(`/api/swaps/${kod}/${sid}/stillbild`, { method: 'POST', body: { zoom: 0.03 } }); toast(t('saved')); if (r.jobb_id) pollJob(r.jobb_id, () => {}, () => { if (location.hash.endsWith(`/swap/${sid}`)) swapView(kod, sid); }); else swapView(kod, sid); }
    catch (e) { toast(e.message || String(e)); $('#sw_still').disabled = false; }
  };
  $('#sw_redo').onclick && ($('#sw_redo').onclick = () => $('#sw_run').click());
  $$('[data-st]').forEach(x => x.onclick = async () => { await api(`/api/swaps/${kod}/${sid}/status`, { method: 'POST', body: { status: x.dataset.st } }); toast(t('saved')); swapView(kod, sid); });
  if ($('#sw_del')) $('#sw_del').onclick = async () => { if (!confirm(t('sw.confirm_delete'))) return; await api(`/api/swaps/${kod}/${sid}`, { method: 'DELETE' }); location.hash = '#produce/create'; };
  if (running) watchSwapJob(kod, sid, running.id);
}
function watchSwapJob(kod, sid, jid) {
  const lg = $('#sw_log'); if (lg) { lg.classList.remove('hide'); } const run = $('#sw_run'); if (run) run.disabled = true;
  pollJob(jid, r => { const l = $('#sw_log'); if (l) l.textContent = r.logg; }, () => { if (location.hash.endsWith(`/swap/${sid}`)) swapView(kod, sid); });
}

/* ---------- Review ---------- */
let RV = { typ: 'alla', st: 'att_granska' };
async function reviewView() {
  crumb([t('nav.produce'), 'Review', brandLabel()]);
  const items = await api('/api/review' + (BRAND ? '?tagg=' + BRAND : ''));
  const typer = [['alla', t('rv.all')], ['swap', t('rv.swaps')], ['flera', t('fl.whole')], ['characters', 'Characters'], ['rooms', 'Rooms'], ['catalog', 'Catalog']];
  const sts = [['att_granska', t('rv.to_review')], ['godkand', t('rv.approved')], ['avbojd', t('rv.rejected')]];
  const norm = x => x.status === 'fel' ? 'att_granska' : x.status;
  const list = items.filter(x => (RV.typ === 'alla' || x.typ === RV.typ) && norm(x) === RV.st);
  const done = items.filter(x => norm(x) !== 'att_granska').length;
  $('#content').innerHTML = `<div class="row top"><div><h2>Review</h2><span class="muted">${t('rv.sub')}</span></div><div class="muted">${t('rv.progress', { n: done, tot: items.length })}</div></div>
   <div class="row" style="gap:18px;flex-wrap:wrap"><div><span class="sec">${t('rv.type')}</span><div class="row pills">${typer.map(([k, l]) => `<button class="pill ${RV.typ === k ? 'on' : ''}" data-typ="${k}">${l}</button>`).join('')}</div></div>
   <div><span class="sec">${t('status_u')}</span><div class="row pills">${sts.map(([k, l]) => `<button class="pill ${RV.st === k ? 'on' : ''}" data-st="${k}">${l}</button>`).join('')}</div></div></div>
   <div class="grid3" style="margin-top:14px">${list.map(x => x.typ === 'flera' ? `<div class="kcard"><div class="img v"><video src="${mediaUrl('video', x.kod, 'flera/' + x.id + '/result.mp4')}" controls playsinline></video></div><div class="body"><b>▦ ${esc(x.namn)}</b><p>${x.kod} · ${x.antal_valda}/${x.antal_scener} ${t('fl.scenes')}</p>
      <div class="row"><button class="primary" data-fl="${x.kod}/${x.id}/godkand">✓</button><button data-fl="${x.kod}/${x.id}/avbojd">✕</button><a href="#lab/video/${x.tagg}/${x.kod}/flera/${x.id}"><button>${t('open')}</button></a></div></div></div>`
    : x.typ === 'swap' ? `<div class="kcard"><div class="img v">${x.har_resultat ? `<video src="${mediaUrl('video', x.kod, 'swaps/' + x.id + '/result.mp4')}" controls muted playsinline></video>` : '⇄'}</div><div class="body"><b>⇄ ${esc(x.namn || x.onskan || x.id)}</b><p>${x.kod}${x.qa && x.qa.poang != null ? ` · QA ${x.qa.poang}/10 · ${esc(x.qa.kommentar || '')}` : ''}${x.status === 'fel' ? ' · ⚠ ' + esc(x.fel || 'fel') : ''}</p>
      <div class="row"><button class="primary" data-sw="${x.kod}/${x.id}/godkand">✓</button><button data-sw="${x.kod}/${x.id}/avbojd">✕</button><a href="${x.lank.replace(/^https?:\/\/[^#]+/, '')}"><button>${t('open')}</button></a></div></div></div>`
    : `<div class="kcard"><div class="img">${x.bild ? `<img src="${brandImg(x.tagg, x.typ, x.bild)}">` : '🖼'}</div><div class="body"><b>${esc(x.namn)}</b><p>${x.typ} · ${x.tagg}${x.status === 'fel' ? ' · ⚠ ' + esc(x.fel || '') : ''}</p>
      <div class="row"><button class="primary" data-card="${x.tagg}/${x.typ}/${x.id}/godkänd">✓</button><button data-card="${x.tagg}/${x.typ}/${x.id}/avböjd">✕</button><a href="#${x.typ === 'catalog' ? 'brand/catalog' : 'swaps/' + x.typ}"><button>${t('open')}</button></a></div></div></div>`).join('') || `<div class="muted">${t('nothing_here')}</div>`}</div>`;
  $$('[data-typ]').forEach(x => x.onclick = () => { RV.typ = x.dataset.typ; reviewView(); });
  $$('[data-st]').forEach(x => x.onclick = () => { RV.st = x.dataset.st; reviewView(); });
  $$('[data-sw]').forEach(x => x.onclick = async () => { const [kod, sid, st] = x.dataset.sw.split('/'); await api(`/api/swaps/${kod}/${sid}/status`, { method: 'POST', body: { status: st } }); reviewView(); });
  $$('[data-fl]').forEach(x => x.onclick = async () => { const [kod, id, st] = x.dataset.fl.split('/'); await api(`/api/flera/${kod}/${id}/status`, { method: 'POST', body: { status: st } }); reviewView(); });
  $$('[data-card]').forEach(x => x.onclick = async () => { const [tagg, kind, id, st] = x.dataset.card.split('/'); await api(`/api/brands/${tagg}/${kind}/${id}/status`, { method: 'POST', body: { status: st, falt: kind === 'catalog' ? 'produktark' : 'status' } }); reviewView(); });
}

/* ---------- Translations ---------- */
async function translationsView() {
  crumb([t('nav.produce'), 'Translations', brandLabel()]);
  const bs = BATCHES.video.filter(inBrand).filter(b => Object.keys(b.varianter).length);
  const langs = [['no', 'Norsk'], ['da', 'Dansk'], ['fi', 'Suomi'], ['de', 'Deutsch'], ['en', 'English'], ['sv', 'Svenska'], ['nl', 'Nederlands'], ['fr', 'Français']];
  const vs = await api('/api/voices').catch(() => []);
  $('#content').innerHTML = `<div class="row top"><div><h2>Translations</h2><span class="muted">${t('tr.sub')}</span></div></div>
  <div class="cr">
   <div class="step"><div class="n">1</div><div class="bd"><h3>${t('tr.s1')}</h3>${sel('tr_batch', bs.map(b => [b.kod, `${b.kod}${b.namn ? ' · ' + b.namn : ''} (${Object.keys(b.varianter).length} ${t('hooks')}, ${b.godkanda.length} ${t('approved_short')})`]), '', t('tr.pick'))}</div></div>
   <div class="step"><div class="n">2</div><div class="bd"><h3>${t('tr.s2')}</h3><div class="row pills">${langs.map(([k, l]) => `<button class="pill" data-lang="${k}">${l}</button>`).join('')}</div><div class="muted" style="font-size:12px;margin-top:6px">${t('tr.multi')}</div>
     <label class="l">${t('voice')}</label><input id="tr_voice" list="trv" placeholder="${t('tr.voice_ph')}"><datalist id="trv">${vs.filter(v => v.id).map(v => `<option value="${v.id}">${esc(v.namn)}</option>`).join('')}</datalist>
     <div class="muted" style="font-size:12px">${t('tr.cost')}</div></div></div>
   <div class="step"><div class="n">3</div><div class="bd"><h3>${t('tr.s3')}</h3><div class="row"><button class="primary" id="tr_go">${t('translate')}</button></div><pre id="tr_log"></pre>
     <div class="muted" style="margin-top:8px">${t('tr.done_where')}</div>
     ${bs.filter(b => /-[a-z]{2}$/.test(b.kod)).map(b => `<div class="note"><a href="#lab/video/${b.tagg}/${b.kod}"><b>${b.kod}</b></a> <span class="badge ${b.status}">${t('status.' + b.status)}</span></div>`).join('')}</div></div></div>`;
  const picked = new Set();
  $$('[data-lang]').forEach(x => x.onclick = () => { x.classList.toggle('on'); x.classList.contains('on') ? picked.add(x.dataset.lang) : picked.delete(x.dataset.lang); });
  $('#tr_go').onclick = async () => {
    const kod = $('#tr_batch').value; if (!kod || !picked.size) return toast(t('tr.need'));
    if (!confirm(t('cost_confirm', { cost: t('tr.cost') }))) return;
    const log = $('#tr_log'); $('#tr_go').disabled = true;
    for (const l of picked) {
      log.textContent += `\n== ${l}\n`;
      const r = await api(`/api/batches/video/${kod}/produktion`, { method: 'POST', body: { steg: 'oversatt', argument: [l, $('#tr_voice').value].filter(Boolean), godkann_kostnad: true } });
      if (!r.jobb_id) { log.textContent += r.status + '\n'; continue; }
      await new Promise(res => pollJob(r.jobb_id, j => { log.textContent = log.textContent.split('\n== ')[0] + '\n== ' + l + '\n' + j.logg; }, res));
    }
    $('#tr_go').disabled = false; await refreshData(); translationsView();
  };
}

/* ---------- Publish ---------- */
async function publishView() {
  crumb([t('nav.produce'), 'Publish', brandLabel()]);
  const bs = BATCHES.video.concat(BATCHES.static).filter(inBrand);
  const ready = bs.filter(b => b.status === 'approved'), queued = bs.filter(b => b.publicering && b.publicering.status === 'queued'), pub = bs.filter(b => b.status === 'published');
  const row = (b, btn) => `<div class="note row" style="justify-content:space-between"><div><a href="${b.lab === 'video' ? '#lab/video' : '#produce/static'}/${b.tagg}/${b.kod}"><b>${b.kod}</b></a> ${b.namn ? '· ' + esc(b.namn) : ''} <span class="muted">${Object.keys(b.varianter).map(v => `${v} ${b.godkanda.find(g => g.variant === v) ? '✓' : ''}`).join(' · ')}</span></div><div class="row">${btn}</div></div>`;
  $('#content').innerHTML = `<div class="row top"><div><h2>Publish</h2><span class="muted">${t('pb.sub')}</span></div></div>
   <div class="card"><h3>${t('pb.ready')}</h3>${ready.map(b => row(b, `<button class="primary" data-pub="${b.lab}/${b.kod}">🚀 ${t('pb.publish')}</button>`)).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
   <div class="card"><h3>${t('pb.queue')}</h3>${queued.map(b => row(b, `<button data-cancel="${b.lab}/${b.kod}">✕ ${t('cancel')}</button>`)).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
   <div class="card"><h3>${t('pb.published')}</h3>${pub.map(b => row(b, '')).join('') || `<span class="muted">${t('nothing_here')}</span>`}</div>
   <div class="muted" style="font-size:12px">${t('pb.where')} <a href="#settings">${t('settings')}</a></div>`;
  $$('[data-pub]').forEach(x => x.onclick = async () => { await api(`/api/batches/${x.dataset.pub}/publish`, { method: 'POST' }); await refreshData(); publishView(); });
  $$('[data-cancel]').forEach(x => x.onclick = async () => { await api(`/api/batches/${x.dataset.cancel}/publish/cancel`, { method: 'POST' }); await refreshData(); publishView(); });
}

/* ---------- kort med generering: Characters, Rooms, Catalog, Personas ---------- */
async function cardsView(kind) {
  const b = curBrand();
  const titles = { characters: 'Characters', rooms: 'Rooms', personas: 'Personas', catalog: 'Catalog' };
  if (!b) { $('#content').innerHTML = `<h2>${titles[kind]}</h2><div class="card muted">${t('pick_brand_first')}</div>`; return; }
  const cards = await api(`/api/brands/${b.tagg}/${kind}`);
  const fields = { characters: ['ålder', 'kläder', 'röst'], rooms: ['plats', 'ljus', 'tid på dygnet', 'detaljer'], personas: ['ålder', 'livssituation', 'problem', 'awareness', 'invändningar'], catalog: ['pris', 'före_pris', 'färg', 'mått', 'länk'] }[kind];
  const est = (await models()).bild[0];
  const price2k = est.pris_2k.credits, usd2k = est.pris_2k.usd.toFixed(2);
  const apiB = (path, body) => api(`/api/brands/${b.tagg}/${path}`, { method: 'POST', body });
  const gen = async (path, body, cr) => { if (!confirm(t('cost_confirm', { cost: `≈ ${cr} credits ($${usd(cr)})` }))) return; const r = await apiB(path, { ...body, godkann_kostnad: true }); toast(r.status); if (r.jobb_id) pollJob(r.jobb_id, null, () => cardsView(kind)); cardsView(kind); };
  const top = { characters: `<div class="card"><h3>${t('ch.new')}</h3><div class="muted">${t('ch.new_sub')}</div><div class="grid2" style="margin-top:8px"><div><label class="l">${t('name_optional')}</label><input id="g_name" placeholder="Randi"><label class="l">${t('description')}</label><textarea id="g_desc" placeholder="${t('ch.desc_ph')}"></textarea></div>
      <div><label class="l">${t('ch.refs')}</label><div class="row"><button id="g_refs">⬆ ${t('images')}</button><span class="muted" id="g_refn"></span></div><div class="muted" style="font-size:12px;margin-top:8px">${t('ch.help')}</div></div></div>
      <div class="row" style="margin-top:8px"><button class="primary" id="g_go">✦ ${t('ch.generate')} ($${usd(price2k + 4)})</button><a href="#swaps/characters/voices"><button>🎙 ${t('ch.voicebank')}</button></a></div></div>`,
    rooms: `<div class="card"><h3>${t('rm.add')}</h3><div class="grid3"><div><b>${t('rm.photos')}</b><div class="muted">${t('rm.photos_sub')}</div><button id="r_up" style="margin-top:6px">⬆ ${t('images')}</button></div>
      <div><b>${t('rm.frame')}</b><div class="muted">${t('rm.frame_sub')}</div><div class="row" style="margin-top:6px">${sel('r_batch', BATCHES.video.filter(inBrand).map(x => [x.kod, x.kod]), '', t('tr.pick'))}<input id="r_file" placeholder="Exports/… eller raw/…" style="width:150px"><input id="r_sec" type="number" step="0.5" value="1" style="width:70px"><button id="r_frame">${t('add')}</button></div></div>
      <div><b>${t('rm.generate')}</b><div class="muted">${t('rm.generate_sub')}</div><input id="r_desc" placeholder="${t('rm.desc_ph')}" style="margin-top:6px"><button id="r_gen" style="margin-top:6px">✦ ${t('generate')} ($${usd2k})</button></div></div></div>`,
    catalog: `<div class="card"><h3>${t('ct.import')}</h3><div class="muted">${t('ct.import_sub')}</div><div class="row" style="margin-top:8px"><input id="c_url" placeholder="https://din-butik.se/products/…" style="flex:1"><button class="primary" id="c_imp">⬇ ${t('ct.import_btn')}</button></div>
      <div class="muted" style="font-size:12px;margin-top:6px">${t('ct.sheet_help')}</div></div>`,
    personas: `<div class="card"><h3>Personas</h3><div class="muted">${t('ps.sub')}</div><div class="row" style="margin-top:8px"><button class="primary" id="p_gen">✦ ${t('ps.generate')}</button></div></div>` }[kind];
  const st = c => (c.falt || {}).status || '';
  $('#content').innerHTML = `<div class="row top"><div><h2>${titles[kind]} <span class="muted">${cards.length} · ${b.tagg}</span></h2><span class="muted">${t('cards_sub_' + kind)}</span></div><button id="addcard">＋ ${t('new_card')}</button></div>${top}
    <div class="grid3">${cards.map((c, i) => `<div class="kcard ${st(c) === 'godkänd' ? 'ok' : ''}"><div class="img ${kind === 'characters' || kind === 'catalog' ? 'wide' : ''}">${c.bilder[0] ? `<img src="${brandImg(b.tagg, kind, c.bilder[0])}">` : st(c) === 'genereras' ? '⏳' : '🖼'}</div><div class="body"><b>${esc(c.namn || '(namn)')} ${st(c) ? badgeSt(st(c)) : ''}${(c.falt || {}).röst_id ? ' 🎙' : ''}</b><p>${esc(c.beskrivning)}${(c.falt || {}).fel ? ' ⚠ ' + esc(c.falt.fel) : ''}</p>
      ${c.bilder.length > 1 ? `<div class="row thumbs">${c.bilder.slice(1, 6).map(im => `<img src="${brandImg(b.tagg, kind, im)}">`).join('')}</div>` : ''}
      <div class="row">${st(c) === 'utkast' ? `<button class="primary" data-ok="${i}">✓ ${t('sw.approve')}</button>` : ''}
        ${kind === 'characters' ? `<button data-regen="${i}" title="${t('ch.regen')}">↻</button><button data-voice="${i}" title="${t('ch.voice')}">🎙</button>` : ''}
        ${kind === 'rooms' && !c.bilder.length ? `<button data-rgen="${i}">✦</button>` : ''}
        ${kind === 'catalog' ? `<button data-sheet="${i}" title="${t('ct.sheet')}">▦ ${t('ct.sheet')}</button><button data-asroom="${i}" title="${t('ct.as_room')}">⌂</button>` : ''}
        <button class="icon" data-edit="${i}">✎</button><button class="icon" data-img="${i}">⬆</button><button class="icon" data-use="${i}">✦</button><button class="icon danger" data-del="${i}">🗑</button></div>
      <div class="voices" id="voices_${i}"></div></div></div>`).join('')}</div>
    ${!cards.length ? `<div class="muted" style="margin-top:10px">${t('nothing_yet')}</div>` : ''}`;
  const save = async () => { await api(`/api/brands/${b.tagg}/${kind}`, { method: 'PUT', body: { kort: cards } }); cardsView(kind); };
  const edit = i => {
    const c = cards[i] || { id: '', namn: '', beskrivning: '', bilder: [], falt: {} };
    $('#content').innerHTML = `<div class="card" style="max-width:640px"><h3>${i == null ? t('new_card') : esc(c.namn)}</h3><label class="l">${t('name')}</label><input id="k_name" value="${esc(c.namn)}"><label class="l">${t('description')}</label><textarea id="k_desc">${esc(c.beskrivning)}</textarea>
      ${fields.map(f => `<label class="l">${f}</label><input data-f="${f}" value="${esc(c.falt[f] || '')}">`).join('')}
      ${c.bilder.length ? `<label class="l">${t('images')}</label><div class="row thumbs">${c.bilder.map(im => `<span style="position:relative"><img src="${brandImg(b.tagg, kind, im)}" style="width:70px;height:70px"><a class="x" data-rmimg="${esc(im)}">✕</a></span>`).join('')}</div>` : ''}
      <div class="row" style="margin-top:12px"><button class="primary" id="k_save">${t('save')}</button><button id="k_cancel">${t('cancel')}</button></div></div>`;
    $$('[data-rmimg]').forEach(x => x.onclick = () => { c.bilder = c.bilder.filter(im => im !== x.dataset.rmimg); x.parentElement.remove(); });
    $('#k_save').onclick = () => { c.namn = $('#k_name').value; c.beskrivning = $('#k_desc').value; const keep = { ...c.falt }; fields.forEach(f => delete keep[f]); c.falt = keep; $$('[data-f]').forEach(x => { if (x.value) c.falt[x.dataset.f] = x.value; }); if (i == null) cards.push(c); save(); };
    $('#k_cancel').onclick = () => cardsView(kind);
  };
  $('#addcard').onclick = () => edit(null);
  $$('[data-edit]').forEach(x => x.onclick = () => edit(+x.dataset.edit));
  $$('[data-del]').forEach(x => x.onclick = () => { if (confirm(t('confirm_delete_card'))) { cards.splice(+x.dataset.del, 1); save(); } });
  $$('[data-img]').forEach(x => x.onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*'; inp.multiple = true; inp.onchange = async () => { const fd = new FormData(); [...inp.files].forEach(f => fd.append('files', f)); const r = await api(`/api/brands/${b.tagg}/${kind}/upload`, { method: 'POST', body: fd }); cards[+x.dataset.img].bilder.push(...r.filer); save(); }; inp.click(); });
  $$('[data-use]').forEach(x => x.onclick = () => { const c = cards[+x.dataset.use]; $('#ctext').value = t('use_card_prompt', { kind: titles[kind], name: c.namn }); $('#ctext').focus(); });
  $$('[data-ok]').forEach(x => x.onclick = async () => { const c = cards[+x.dataset.ok]; await apiB(`${kind}/${c.id}/status`, { status: 'godkänd' }); cardsView(kind); });
  if (kind === 'characters') {
    let refs = [];
    $('#g_refs').onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*'; inp.multiple = true; inp.onchange = () => { refs = [...inp.files]; $('#g_refn').textContent = refs.map(f => f.name).join(', '); }; inp.click(); };
    $('#g_go').onclick = async () => {
      const desc = $('#g_desc').value.trim(); if (!desc) return toast(t('ch.need_desc'));
      if (!confirm(t('cost_confirm', { cost: `≈ ${price2k + 4} credits ($${usd(price2k + 4)})` }))) return;
      const r0 = await apiB('characters/generate', { namn: $('#g_name').value.trim(), beskrivning: desc, godkann_kostnad: false });
      let id = '';
      if (refs.length) { const nc = await api(`/api/brands/${b.tagg}/characters`); const fd = new FormData(); refs.forEach(f => fd.append('files', f)); const up = await api(`/api/brands/${b.tagg}/characters/upload`, { method: 'POST', body: fd }); const c = { id: 'cha' + Math.random().toString(36).slice(2, 8), namn: $('#g_name').value.trim(), beskrivning: desc, bilder: up.filer, falt: { status: 'genereras' } }; nc.push(c); await api(`/api/brands/${b.tagg}/characters`, { method: 'PUT', body: { kort: nc } }); id = c.id; }
      const r = await apiB('characters/generate', { id, namn: $('#g_name').value.trim(), beskrivning: desc, godkann_kostnad: true });
      toast(r.status); if (r.jobb_id) pollJob(r.jobb_id, null, () => cardsView(kind)); cardsView(kind);
    };
    $$('[data-regen]').forEach(x => x.onclick = () => gen('characters/generate', { id: cards[+x.dataset.regen].id }, price2k + 4));
    $$('[data-voice]').forEach(x => x.onclick = () => voicesPanel(b.tagg, cards[+x.dataset.voice], +x.dataset.voice));
    cards.forEach((c, i) => { if ((c.falt || {}).röstbeskrivning && !(c.falt || {}).röst_id) api(`/api/brands/${b.tagg}/characters/${c.id}/voices`).then(v => { if (v.forslag.length) voicesPanel(b.tagg, c, i, v); }); });
  }
  if (kind === 'rooms') {
    $('#r_up').onclick = () => { const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*'; inp.multiple = true; inp.onchange = async () => { const fd = new FormData(); [...inp.files].forEach(f => fd.append('files', f)); const r = await api(`/api/brands/${b.tagg}/rooms/upload`, { method: 'POST', body: fd }); r.filer.forEach(f => cards.push({ id: 'roo' + Math.random().toString(36).slice(2, 8), namn: f.replace(/\.[^.]+$/, ''), beskrivning: '', bilder: [f], falt: { status: 'godkänd' } })); save(); }; inp.click(); };
    $('#r_frame').onclick = async () => { const kod = $('#r_batch').value, fil = $('#r_file').value.trim(); if (!kod || !fil) return toast(t('rm.need')); await apiB('rooms/frame', { kod, fil, sekund: +$('#r_sec').value }); cardsView(kind); };
    $('#r_gen').onclick = () => { const d = $('#r_desc').value.trim(); if (!d) return toast(t('rm.need_desc')); gen('rooms/generate', { namn: d.slice(0, 40), beskrivning: d }, price2k); };
    $$('[data-rgen]').forEach(x => x.onclick = () => gen('rooms/generate', { id: cards[+x.dataset.rgen].id }, price2k));
  }
  if (kind === 'catalog') {
    $('#c_imp').onclick = async () => { const url = $('#c_url').value.trim(); if (!url.startsWith('http')) return toast('URL?'); const r = await apiB('catalog/import', { url }); toast(r.status); if (r.jobb_id) pollJob(r.jobb_id, null, () => { refreshData(); cardsView(kind); }); cardsView(kind); };
    $$('[data-sheet]').forEach(x => x.onclick = () => gen(`catalog/${cards[+x.dataset.sheet].id}/sheet`, {}, price2k));
    $$('[data-asroom]').forEach(x => x.onclick = async () => { const c = cards[+x.dataset.asroom]; const im = prompt(t('ct.which_image', { list: c.bilder.map((f, j) => `${j + 1}: ${f}`).join('\n') }), '1'); const f = c.bilder[(+im || 1) - 1]; if (!f) return; const rooms = await api(`/api/brands/${b.tagg}/rooms`); rooms.push({ id: 'roo' + Math.random().toString(36).slice(2, 8), namn: `${c.namn} (produktbild ${im})`, beskrivning: t('ct.room_from_product'), bilder: [], falt: { status: 'godkänd', källa: `catalog/${f}` } }); await fetch(brandImg(b.tagg, 'catalog', f)).then(r => r.blob()).then(async bl => { const fd = new FormData(); fd.append('files', new File([bl], f)); const up = await api(`/api/brands/${b.tagg}/rooms/upload`, { method: 'POST', body: fd }); rooms[rooms.length - 1].bilder = up.filer; }); await api(`/api/brands/${b.tagg}/rooms`, { method: 'PUT', body: { kort: rooms } }); toast(t('saved')); });
  }
  if (kind === 'personas') $('#p_gen').onclick = () => { $('#ctext').value = t('ps.prompt', { tagg: b.tagg }); $('#ctext').focus(); };
}
async function voicesPanel(tagg, c, i, v) {
  const box = document.getElementById('voices_' + i); if (!box) return;
  v = v || await api(`/api/brands/${tagg}/characters/${c.id}/voices`);
  const run = async extra => { const r = await api(`/api/brands/${tagg}/characters/${c.id}/voices`, { method: 'POST', body: { extra } }); toast(r.status); box.innerHTML = `<div class="muted">⏳ ${t('ch.voice_wait')}</div>`; if (r.jobb_id) pollJob(r.jobb_id, null, async () => voicesPanel(tagg, c, i)); };
  if (!v.forslag.length) { box.innerHTML = `<div class="row" style="margin-top:6px"><button class="primary" id="v_go_${i}">🎙 ${t('ch.voice_suggest')}</button></div>`; $('#v_go_' + i).onclick = () => run(''); return; }
  box.innerHTML = `<div class="muted" style="font-size:12px;margin-top:6px">${t('ch.voice_pick')}</div>${v.forslag.map(f => `<div class="row" style="margin-top:4px"><b>${f.bokstav}</b><audio controls src="${brandImg(tagg, 'characters', f.fil)}" style="height:28px;flex:1"></audio><button class="primary" data-pick="${f.generated_voice_id}">${t('ch.choose')}</button></div>`).join('')}
    <div class="row" style="margin-top:6px"><input id="v_extra_${i}" placeholder="${t('ch.voice_extra_ph')}" style="flex:1"><button id="v_more_${i}">↻ ${t('ch.voice_more')}</button></div>`;
  box.querySelectorAll('[data-pick]').forEach(x => x.onclick = async () => { const r = await api(`/api/brands/${tagg}/characters/${c.id}/voice-pick`, { method: 'POST', body: { generated_voice_id: x.dataset.pick } }); toast(`🎙 ${r.roster}`); cardsView('characters'); });
  $('#v_more_' + i).onclick = () => run($('#v_extra_' + i).value);
}
