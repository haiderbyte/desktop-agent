/* DazaiDesktop 4.0 — «مشاريعي» (فهرس مشاريع المستخدم وقراءة ملفاتها) وسلسلة المزوّدين البدلاء.
   1) صفحة «مشاريعي»: اختيار مجلد المشاريع وفحصه، وعرض المشاريع بالمسار واللغة وآخر تعديل.
   2) بطاقة إعدادات «مشاريعي» لاختيار المجلد وفحصه.
   3) بطاقة إعدادات «المزوّدون البدلاء»: حتى 3 بدلاء بترتيب الأولوية، إضافة/تعديل/إعادة ترتيب/حذف،
      وزر «فحص الاتصال» لكل مزوّد، مع خيار Cloudflare Worker خاص لرابط ثانٍ.
   تُحمَّل بعد ui_v39.js. */
(function(){
  'use strict';
  if (window.__DAZAI_FLOAT__) return;
  var doc = document;
  var S = window.S || null;

  function $(id){ return doc.getElementById(id); }
  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function setMsg(el, text, ok){
    if (!el) return;
    el.textContent = text || '';
    el.style.color = ok === true ? 'var(--accent)' : (ok === false ? 'var(--danger)' : '');
  }
  function fmtDate(ts){
    try {
      if (!ts) return '';
      var d = new Date(ts * 1000);
      var p = function(n){ return (n < 10 ? '0' : '') + n; };
      return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
    } catch(e){ return ''; }
  }

  var SLOT_AR = {1: 'الأول', 2: 'الثاني', 3: 'الثالث', 4: 'الرابع'};
  var FB_PROVIDERS = [
    {id: 'worker', name: 'Cloudflare Worker خاص (رابط خاص أو Worker ثانٍ)', needsUrl: true, needsAuth: true},
    {id: 'cloudflare', name: 'Cloudflare Workers AI (مباشر)', needsAccount: true},
    {id: 'gemini', name: 'Google Gemini'},
    {id: 'groq', name: 'Groq'},
    {id: 'openrouter', name: 'OpenRouter'},
    {id: 'openai', name: 'OpenAI'},
    {id: 'anthropic', name: 'Anthropic Claude'},
    {id: 'custom', name: 'مزوّد خاص (OpenAI-compatible)', needsUrl: true},
    {id: 'ollama', name: 'Ollama (محلي)', needsUrl: true},
    {id: 'lmstudio', name: 'LM Studio (محلي)', needsUrl: true}
  ];

  // ---------------------------------------------------------------- الأنماط
  (function injectStyle(){
    if ($('dd40Style')) return;
    var style = doc.createElement('style');
    style.id = 'dd40Style';
    style.textContent = [
      '.dd40-proj{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:12px 13px;margin-bottom:9px}',
      '.dd40-projHead{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
      '.dd40-projName{font-weight:700;font-size:14px;color:var(--ink)}',
      '.dd40-tag{font-size:10.5px;border-radius:99px;padding:2px 9px;border:1px solid var(--line);color:var(--muted);white-space:nowrap}',
      '.dd40-tag.on{border-color:var(--accent);color:var(--accent)}',
      '.dd40-projMeta{font-size:12px;color:var(--muted);line-height:1.75;margin-top:5px;word-break:break-word}',
      '.dd40-projPath{font-size:11.5px;color:var(--muted);direction:ltr;text-align:left;word-break:break-all;margin-top:4px}',
      '.dd40-projBtns{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}',
      '.dd40-empty{font-size:12.5px;color:var(--muted);line-height:1.8;padding:8px 2px}',
      '.dd40-fb{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:11px 12px;margin-bottom:8px}',
      '.dd40-fb.off{opacity:.62}',
      '.dd40-fbHead{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
      '.dd40-fbSlot{font-size:11px;border-radius:99px;padding:2px 9px;border:1px solid var(--accent);color:var(--accent);white-space:nowrap}',
      '.dd40-fbName{font-weight:700;font-size:13.5px;color:var(--ink)}',
      '.dd40-fbMeta{font-size:12px;color:var(--muted);line-height:1.7;margin-top:4px;word-break:break-word}',
      '.dd40-fbBtns{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}',
      '.dd40-fbMsg{font-size:12px;margin-top:4px}',
      '.dd40-chain{font-size:12px;color:var(--muted);line-height:1.8;background:var(--panel2);border:1px solid var(--line);border-radius:11px;padding:8px 11px;margin:8px 0}',
      '.dd40-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}',
      '@media (max-width:760px){.dd40-grid{grid-template-columns:1fr}}',
      '.dd40-form{margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}',
      '.dd40-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px}',
      '.dd40-step{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:99px;border:1px solid var(--line);font-size:11px;color:var(--muted)}',
      '.dd40-step.on{border-color:var(--accent);color:var(--accent)}'
    ].join('\n');
    (doc.head || doc.documentElement).appendChild(style);
  })();

  // ---------------------------------------------------------------- صفحة «مشاريعي»
  function buildProjectsPage(){
    if (!doc.body) return;
    var nav = $('nav');
    if (nav && !nav.querySelector('[data-tab="projects"]')) {
      var btn = ce('button');
      btn.dataset.tab = 'projects';
      btn.innerHTML = '<span class="navIcon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg></span><span class="navLabel">مشاريعي</span>';
      var settingsBtn = nav.querySelector('[data-tab="settings"]');
      if (settingsBtn) nav.insertBefore(btn, settingsBtn); else nav.appendChild(btn);
      btn.onclick = function(){ window.switchTab('projects'); };
    }
    var main = doc.querySelector('main');
    if (main && !$('tab-projects')) {
      var sec = ce('section', 'tab');
      sec.id = 'tab-projects';
      var page = ce('div');
      page.id = 'projectsPage';
      var h2 = ce('h2', '', 'مشاريعي');
      h2.style.margin = '0';
      page.appendChild(h2);
      page.appendChild(ce('div', 'hint', 'حدّد مجلد مشاريعك (مثل Documents\\GitHub) وأفحصه مرة — التطبيق يكتشف مشاريعك ويسجّل لغتها وآخر تعديل وملخص وصفها، ويعرفها المساعد في المحادثة (اقرأ ملفات مشروعي) ويقدر يبني لك مشروعًا جديدًا بهيكل جاهز.'));

      var rootCard = ce('div', 'card');
      rootCard.appendChild(ce('h3', '', 'مجلد المشاريع'));
      var row = ce('div', 'row');
      var inp = ce('input');
      inp.id = 'dd40RootInput';
      inp.placeholder = 'C:\\Users\\...\\Documents\\GitHub';
      inp.style.direction = 'ltr';
      inp.style.textAlign = 'left';
      var scanBtn = ce('button', 'small pri', 'حفظ وفحص المجلد');
      scanBtn.id = 'dd40ScanBtn';
      scanBtn.type = 'button';
      row.appendChild(inp);
      row.appendChild(scanBtn);
      rootCard.appendChild(row);
      var msg = ce('div', 'hint');
      msg.id = 'dd40ProjectsMsg';
      rootCard.appendChild(msg);
      page.appendChild(rootCard);

      var list = ce('div');
      list.id = 'dd40ProjectsList';
      page.appendChild(list);

      sec.appendChild(page);
      var settingsSec = $('tab-settings');
      if (settingsSec && settingsSec.parentNode) settingsSec.parentNode.insertBefore(sec, settingsSec);
      else main.appendChild(sec);
    }
    bindProjects();
  }

  var projectsBound = false;
  function bindProjects(){
    if (projectsBound) return;
    var btn = $('dd40ScanBtn');
    if (!btn) return;
    projectsBound = true;
    btn.onclick = function(){ scanProjects($('dd40RootInput') ? $('dd40RootInput').value.trim() : ''); };
  }

  function renderProjects(data){
    var list = $('dd40ProjectsList');
    var inp = $('dd40RootInput');
    if (inp && data && data.root != null) inp.value = data.root || '';
    if (!list) return;
    list.innerHTML = '';
    var projects = (data && data.projects) || [];
    if (!projects.length) {
      var m = ce('div', 'dd40-empty',
        'ما فيه مشاريع في الفهرس بعد. اكتب مسار مجلد مشاريعك فوق واضغط «حفظ وفحص المجلد».');
      list.appendChild(m);
      return;
    }
    projects.forEach(function(p){
      var card = ce('div', 'dd40-proj');
      var head = ce('div', 'dd40-projHead');
      head.appendChild(ce('span', 'dd40-projName', p.name || 'مشروع'));
      (p.languages || []).slice(0, 3).forEach(function(l){
        head.appendChild(ce('span', 'dd40-tag on', l));
      });
      (p.frameworks || []).slice(0, 3).forEach(function(f){
        head.appendChild(ce('span', 'dd40-tag', f));
      });
      if (p.source === 'scaffold') head.appendChild(ce('span', 'dd40-tag', 'أُنشئ بالمساعد'));
      card.appendChild(head);
      var when = fmtDate(p.last_modified);
      var metaBits = [];
      if (when) metaBits.push('آخر تعديل ' + when);
      if (typeof p.files_count === 'number') metaBits.push(p.files_count + ' ملف');
      if (p.key_files && p.key_files.length) metaBits.push('ملفات مهمة: ' + p.key_files.slice(0, 5).join('، '));
      card.appendChild(ce('div', 'dd40-projMeta', metaBits.join(' — ')));
      card.appendChild(ce('div', 'dd40-projPath', p.path || ''));
      if (p.readme) card.appendChild(ce('div', 'dd40-projMeta', p.readme));
      var btns = ce('div', 'dd40-projBtns');
      var readBtn = ce('button', 'small', 'اسأل عن ملفاته');
      readBtn.type = 'button';
      readBtn.onclick = function(){
        var box = $('box');
        if (box) { box.value = 'اقرأ لي ملفات مشروع ' + (p.name || '') + ' ولخّصها لي'; }
        window.switchTab('chat');
        if (box) { try { box.focus(); } catch(e){} }
      };
      var delBtn = ce('button', 'small danger', 'حذف من الفهرس');
      delBtn.type = 'button';
      delBtn.onclick = async function(){
        if (!window.confirm('أحذف «' + (p.name || '') + '» من فهرس المشاريع؟ (الملفات ما تنحذف)')) return;
        var d = await window.post('/api/projects', {action: 'delete', id: p.id});
        if (d && d.projects) renderProjects({projects: d.projects, root: (S && S.cfg && S.cfg.projects_dir) || ''});
      };
      btns.appendChild(readBtn);
      btns.appendChild(delBtn);
      card.appendChild(btns);
      list.appendChild(card);
    });
  }

  async function loadProjects(){
    try {
      var r = await fetch('/api/projects');
      var d = await r.json();
      if (d && !d.locked) renderProjects(d);
    } catch(e){}
  }

  async function scanProjects(root){
    var msg = $('dd40ProjectsMsg');
    setMsg(msg, 'جاري فحص المجلد...');
    var d = await window.post('/api/projects', {action: 'scan', root: root || ''});
    if (d && d.ok) {
      if (S && S.cfg) S.cfg.projects_dir = d.root || '';
      renderProjects(d);
      var sMsg = $('dd40SetMsg');
      if (sMsg) setMsg(sMsg, 'لقيت ' + (d.count || 0) + ' مشروع وحفظت الفهرس.', true);
      setMsg(msg, 'لقيت ' + (d.count || 0) + ' مشروع وحفظت الفهرس مشفّرًا.', true);
    } else {
      var err = (d && (d.error || d.message)) || 'ما قدرت أفحص المجلد. تأكد من المسار.';
      setMsg(msg, err, false);
      var sMsg2 = $('dd40SetMsg');
      if (sMsg2) setMsg(sMsg2, err, false);
    }
  }

  // ---------------------------------------------------------------- بطاقات الإعدادات
  function injectSettingsCards(){
    var settingsTab = $('tab-settings');
    if (!settingsTab) return;
    var saveBtn = $('saveCfg');
    var anchor = saveBtn && saveBtn.closest ? saveBtn.closest('.card') : null;
    var parent = (anchor && anchor.parentNode) ? anchor.parentNode : settingsTab;

    if (!$('dd40ProjectsCard')) {
      var card = ce('div', 'card');
      card.id = 'dd40ProjectsCard';
      card.appendChild(ce('h3', '', 'مشاريعي'));
      card.appendChild(ce('div', 'hint', 'اختر مجلد مشاريعك ليفحصه التطبيق ويكتشف مشاريعك (الاسم، اللغة، آخر تعديل، ملخص الوصف) ويعرفها المساعد. الفهرس يُحفظ مشفّرًا على جهازك فقط.'));
      var row = ce('div', 'row');
      var inp = ce('input');
      inp.id = 'dd40SetRoot';
      inp.placeholder = 'C:\\Users\\...\\Documents\\GitHub';
      inp.style.direction = 'ltr';
      inp.style.textAlign = 'left';
      var b = ce('button', 'small pri', 'حفظ وفحص');
      b.id = 'dd40SetScan';
      b.type = 'button';
      row.appendChild(inp);
      row.appendChild(b);
      card.appendChild(row);
      var row2 = ce('div', 'row');
      var openBtn = ce('button', 'small', 'فتح صفحة «مشاريعي»');
      openBtn.type = 'button';
      openBtn.onclick = function(){ window.switchTab('projects'); };
      row2.appendChild(openBtn);
      var count = ce('span', 'smallText');
      count.id = 'dd40ProjectsCount';
      row2.appendChild(count);
      card.appendChild(row2);
      var smsg = ce('div', 'hint');
      smsg.id = 'dd40SetMsg';
      card.appendChild(smsg);
      parent.insertBefore(card, anchor || null);
      b.onclick = function(){ scanProjects(inp ? inp.value.trim() : ''); };
    }

    if (!$('dd40FallbackCard')) {
      var fcard = ce('div', 'card');
      fcard.id = 'dd40FallbackCard';
      fcard.appendChild(ce('h3', '', 'المزوّدون البدلاء (سلسلة التحويل التلقائي)'));
      fcard.appendChild(ce('div', 'hint', 'أضف حتى 3 مزوّدين بدلاء بترتيب الأولوية بعد المزوّد الأساسي. إذا فشل الطلب (الشبكة، المهلة، المفتاح 401/403، الحد 429، أو 5xx) يتحوّل التطبيق تلقائيًا للمزوّد التالي ويكمل نفس المهمة ويخبرك في المحادثة «حوّلت للمزوّد الثاني تلقائيًا». مفاتيح البدلاء تُحفظ مشفّرة ولا تظهر مرة ثانية.'));
      var chainLine = ce('div', 'dd40-chain');
      chainLine.id = 'dd40ChainLine';
      fcard.appendChild(chainLine);
      var list = ce('div');
      list.id = 'dd40FallbackList';
      fcard.appendChild(list);

      var form = ce('div', 'dd40-form');
      form.id = 'dd40FbForm';
      form.appendChild(ce('div', 'smallText', 'إضافة مزوّد بديل'));
      var grid = ce('div', 'dd40-grid');
      var sel = ce('select');
      sel.id = 'dd40FbProvider';
      FB_PROVIDERS.forEach(function(p){
        var o = ce('option', '', p.name);
        o.value = p.id;
        sel.appendChild(o);
      });
      grid.appendChild(sel);
      var modelInp = ce('input');
      modelInp.id = 'dd40FbModel';
      modelInp.placeholder = 'اسم النموذج';
      modelInp.style.direction = 'ltr';
      grid.appendChild(modelInp);
      form.appendChild(grid);
      var urlWrap = ce('div');
      urlWrap.id = 'dd40FbUrlWrap';
      urlWrap.appendChild(ce('label', '', 'رابط الـWorker أو المزوّد الخاص'));
      var urlInp = ce('input');
      urlInp.id = 'dd40FbUrl';
      urlInp.placeholder = 'https://your-worker.workers.dev/v1';
      urlInp.style.direction = 'ltr';
      urlWrap.appendChild(urlInp);
      var authWrap = ce('div');
      authWrap.id = 'dd40FbAuthWrap';
      authWrap.appendChild(ce('label', '', 'نوع هيدر المفتاح'));
      var authSel = ce('select');
      authSel.id = 'dd40FbAuth';
      var oa = ce('option', '', 'Authorization: Bearer'); oa.value = 'bearer'; authSel.appendChild(oa);
      var ob = ce('option', '', 'x-api-key'); ob.value = 'x-api-key'; authSel.appendChild(ob);
      authWrap.appendChild(authSel);
      urlWrap.appendChild(authWrap);
      form.appendChild(urlWrap);
      var accWrap = ce('div');
      accWrap.id = 'dd40FbAccWrap';
      accWrap.appendChild(ce('label', '', 'معرّف حساب Cloudflare (اختياري — وإلا يُستخدم المحفوظ)'));
      var accInp = ce('input');
      accInp.id = 'dd40FbAccount';
      accInp.placeholder = 'Account ID';
      accInp.style.direction = 'ltr';
      accWrap.appendChild(accInp);
      form.appendChild(accWrap);
      var keyWrap = ce('div');
      keyWrap.appendChild(ce('label', '', 'المفتاح/التوكن (يُحفظ مشفّرًا — اتركه فارغًا للإبقاء على المحفوظ)'));
      var keyInp = ce('input');
      keyInp.id = 'dd40FbKey';
      keyInp.type = 'password';
      keyInp.autocomplete = 'off';
      keyInp.placeholder = 'الصق المفتاح هنا';
      keyWrap.appendChild(keyInp);
      form.appendChild(keyWrap);
      var row = ce('div', 'row');
      var saveB = ce('button', 'small pri', 'حفظ المزوّد البديل');
      saveB.id = 'dd40FbSave';
      saveB.type = 'button';
      var checkB = ce('button', 'small', 'فحص الاتصال قبل الحفظ');
      checkB.id = 'dd40FbCheck';
      checkB.type = 'button';
      var cancelB = ce('button', 'small', 'تفريغ الحقول');
      cancelB.id = 'dd40FbCancel';
      cancelB.type = 'button';
      row.appendChild(saveB);
      row.appendChild(checkB);
      row.appendChild(cancelB);
      form.appendChild(row);
      var fmsg = ce('div', 'hint');
      fmsg.id = 'dd40FbMsg';
      form.appendChild(fmsg);
      fcard.appendChild(form);
      parent.insertBefore(fcard, anchor || null);

      sel.addEventListener('change', function(){
        if (sel.value && sel.value.indexOf('fb:') === 0) {
          var wid = sel.value.slice(3);
          var saved = (fbState.fallbacks || []).filter(function(f){ return f.id === wid; })[0];
          if (saved) {
            if ($('dd40FbUrl')) $('dd40FbUrl').value = saved.url || '';
            if ($('dd40FbModel')) $('dd40FbModel').value = saved.model || '';
            if ($('dd40FbAuth')) $('dd40FbAuth').value = saved.auth_mode || 'bearer';
          }
          sel.value = 'worker';
        }
        updateFbFormFields();
      });
      saveB.onclick = saveFallback;
      checkB.onclick = checkFallbackForm;
      cancelB.onclick = resetFallbackForm;
    }
    syncProjectSettings();
  }

  function syncProjectSettings(){
    if (!S || !S.cfg) return;
    var a = $('dd40SetRoot');
    var b = $('dd40RootInput');
    var root = S.cfg.projects_dir || '';
    if (a && !a.value) a.value = root;
    if (b && !b.value) b.value = root;
    var count = $('dd40ProjectsCount');
    if (count) {
      var n = (S.projects_count != null) ? S.projects_count : 0;
      count.textContent = n ? ('المشاريع المحفوظة: ' + n) : '';
    }
  }

  // ---------------------------------------------------------------- المزوّدون البدلاء
  var fbState = {fallbacks: [], chain: [], max: 3, editingId: ''};

  function updateFbFormFields(){
    var sel = $('dd40FbProvider');
    var prov = sel ? sel.value : 'worker';
    var urlWrap = $('dd40FbUrlWrap');
    var accWrap = $('dd40FbAccWrap');
    var authWrap = $('dd40FbAuthWrap');
    var meta = FB_PROVIDERS.filter(function(p){ return p.id === prov; })[0] || {};
    if (urlWrap) urlWrap.classList.toggle('hidden', !(meta.needsUrl || meta.needsAuth));
    if (accWrap) accWrap.classList.toggle('hidden', !meta.needsAccount);
    if (authWrap) authWrap.classList.toggle('hidden', !meta.needsAuth);
  }

  function resetFallbackForm(){
    fbState.editingId = '';
    var ids = ['dd40FbModel', 'dd40FbUrl', 'dd40FbKey', 'dd40FbAccount'];
    ids.forEach(function(id){ var el = $(id); if (el) el.value = ''; });
    var sel = $('dd40FbProvider');
    if (sel) sel.value = 'worker';
    var auth = $('dd40FbAuth');
    if (auth) auth.value = 'bearer';
    updateFbFormFields();
    var b = $('dd40FbSave');
    if (b) b.textContent = 'حفظ المزوّد البديل';
    setMsg($('dd40FbMsg'), '');
  }

  function fillFallbackForm(entry){
    if (!entry) return;
    fbState.editingId = entry.id || '';
    var sel = $('dd40FbProvider');
    if (sel) sel.value = entry.provider || 'worker';
    if ($('dd40FbModel')) $('dd40FbModel').value = entry.model || '';
    if ($('dd40FbUrl')) $('dd40FbUrl').value = entry.url || '';
    if ($('dd40FbAccount')) $('dd40FbAccount').value = entry.account_id || '';
    if ($('dd40FbAuth')) $('dd40FbAuth').value = entry.auth_mode || 'bearer';
    if ($('dd40FbKey')) $('dd40FbKey').value = '';
    updateFbFormFields();
    var b = $('dd40FbSave');
    if (b) b.textContent = 'حفظ التعديل';
    setMsg($('dd40FbMsg'), entry.has_key ? 'المفتاح محفوظ مشفّرًا — اتركه فارغًا أو اكتب مفتاحًا جديدًا.' : '');
  }

  function fallbackFormPayload(){
    var provVal = ($('dd40FbProvider') || {}).value || 'worker';
    if (provVal.indexOf('fb:') === 0) provVal = 'worker';
    var payload = {
      provider: provVal,
      model: (($('dd40FbModel') || {}).value || '').trim(),
      url: (($('dd40FbUrl') || {}).value || '').trim(),
      auth_mode: ($('dd40FbAuth') || {}).value || 'bearer',
      account_id: (($('dd40FbAccount') || {}).value || '').trim()
    };
    var key = (($('dd40FbKey') || {}).value || '').trim();
    if (key) payload.key = key;
    if (fbState.editingId) payload.id = fbState.editingId;
    return payload;
  }

  function renderChainLine(chain){
    var el = $('dd40ChainLine');
    if (!el) return;
    var items = (chain || []).map(function(c){
      var nm = c.provider_name || c.provider || '';
      var m = c.model ? (' / ' + c.model) : '';
      return (SLOT_AR[c.slot] || c.slot) + ': ' + nm + m;
    });
    el.textContent = items.length ? ('السلسلة الحالية: ' + items.join('  ←  ')) : 'السلسلة: المزوّد الأساسي فقط';
  }

  function refreshWorkerOptions(){
    var sel = $('dd40FbProvider');
    if (!sel) return;
    var current = sel.value;
    Array.prototype.slice.call(sel.querySelectorAll('option')).forEach(function(o){
      if (o.value.indexOf('fb:') === 0) o.parentNode.removeChild(o);
    });
    (fbState.fallbacks || []).forEach(function(fb){
      if (fb.provider !== 'worker' || !fb.url) return;
      var host = fb.url;
      try { host = fb.url.replace(/^https?:\/\//, '').split('/')[0]; } catch(e){}
      var o = ce('option', '', 'Cloudflare Worker — ' + host + ' (رابط ثانٍ)');
      o.value = 'fb:' + fb.id;
      sel.appendChild(o);
    });
    if (current && Array.prototype.some.call(sel.options, function(o){ return o.value === current; })) {
      sel.value = current;
    }
  }

  function renderFallbackList(){
    var box = $('dd40FallbackList');
    renderChainLine(fbState.chain);
    refreshWorkerOptions();
    if (!box) return;
    box.innerHTML = '';
    var fbs = fbState.fallbacks || [];
    if (!fbs.length) {
      box.appendChild(ce('div', 'dd40-empty', 'ما فيه مزوّدون بدلاء بعد. أضف واحدًا من تحت (مثلاً Worker ثانٍ برابط مختلف أو Gemini/Groq).'));
      return;
    }
    fbs.forEach(function(fb, idx){
      var card = ce('div', 'dd40-fb' + (fb.enabled === false ? ' off' : ''));
      var head = ce('div', 'dd40-fbHead');
      head.appendChild(ce('span', 'dd40-fbSlot', 'البديل ' + (SLOT_AR[fb.slot || (idx + 2)] || (idx + 2))));
      head.appendChild(ce('span', 'dd40-fbName', fb.label || fb.provider_name || fb.provider));
      head.appendChild(ce('span', 'dd40-tag' + (fb.ready ? ' on' : ''), fb.ready ? 'جاهز' : 'ناقص الإعداد'));
      if (fb.has_key) head.appendChild(ce('span', 'dd40-tag', 'المفتاح محفوظ'));
      card.appendChild(head);
      var bits = [];
      if (fb.model) bits.push('النموذج: ' + fb.model);
      if (fb.url) bits.push('الرابط: ' + fb.url);
      if (fb.account_id) bits.push('الحساب: ' + fb.account_id);
      if (bits.length) card.appendChild(ce('div', 'dd40-fbMeta', bits.join(' — ')));
      var btns = ce('div', 'dd40-fbBtns');
      var up = ce('button', 'small', 'أعلى');
      up.type = 'button';
      up.disabled = idx === 0;
      up.onclick = function(){ moveFallback(fb.id, 'up'); };
      var down = ce('button', 'small', 'أسفل');
      down.type = 'button';
      down.disabled = idx === fbs.length - 1;
      down.onclick = function(){ moveFallback(fb.id, 'down'); };
      var chk = ce('button', 'small pri', 'فحص الاتصال');
      chk.type = 'button';
      chk.onclick = function(){ checkFallbackEntry(fb.id, chk); };
      var ed = ce('button', 'small', 'تعديل');
      ed.type = 'button';
      ed.onclick = function(){ fillFallbackForm(fb); };
      var del = ce('button', 'small danger', 'حذف');
      del.type = 'button';
      del.onclick = async function(){
        if (!window.confirm('أحذف المزوّد البديل «' + (fb.label || fb.provider_name || '') + '»؟')) return;
        var d = await window.post('/api/fallbacks', {action: 'delete', id: fb.id});
        applyFallbacksResponse(d);
      };
      btns.appendChild(up); btns.appendChild(down); btns.appendChild(chk);
      btns.appendChild(ed); btns.appendChild(del);
      card.appendChild(btns);
      var msg = ce('div', 'dd40-fbMsg');
      msg.id = 'dd40FbMsg_' + fb.id;
      card.appendChild(msg);
      box.appendChild(card);
    });
  }

  function applyFallbacksResponse(d){
    if (!d) return;
    if (d.fallbacks) fbState.fallbacks = d.fallbacks;
    if (d.chain) fbState.chain = d.chain;
    if (d.max) fbState.max = d.max;
    renderFallbackList();
  }

  async function refreshFallbacks(){
    try {
      var r = await fetch('/api/fallbacks');
      var d = await r.json();
      if (d && !d.locked) applyFallbacksResponse(d);
    } catch(e){}
  }

  async function saveFallback(){
    var msg = $('dd40FbMsg');
    var payload = fallbackFormPayload();
    payload.action = 'save';
    setMsg(msg, 'جاري الحفظ...');
    var d = await window.post('/api/fallbacks', payload);
    if (d && d.ok) {
      applyFallbacksResponse(d);
      resetFallbackForm();
      setMsg(msg, 'تم حفظ المزوّد البديل.', true);
    } else {
      setMsg(msg, (d && d.error) || 'ما قدرت أحفظ المزوّد البديل.', false);
    }
  }

  async function moveFallback(id, direction){
    var d = await window.post('/api/fallbacks', {action: 'move', id: id, direction: direction});
    applyFallbacksResponse(d);
  }

  async function checkFallbackEntry(id, btn){
    var msg = $('dd40FbMsg_' + id);
    if (btn) btn.disabled = true;
    setMsg(msg, 'جاري فحص الاتصال...');
    var d = await window.post('/api/fallbacks', {action: 'check', id: id});
    if (btn) btn.disabled = false;
    if (d) {
      var stMap = {connected: 'متصل', wrong_token: 'المفتاح غير صحيح', no_token: 'ما فيه مفتاح',
                   no_url: 'ما فيه رابط', no_account_id: 'ما فيه معرّف حساب', wrong_account: 'معرّف الحساب غلط',
                   wrong_url: 'الرابط غلط', model_unavailable: 'النموذج غير متاح',
                   worker_rejected: 'الـWorker رفض الطلب', no_connection: 'ما فيه اتصال',
                   error: 'فيه مشكلة', unknown: 'غير معروف'};
      var label = stMap[d.status] || d.status || 'غير معروف';
      setMsg(msg, 'الحالة: ' + label + (d.message ? ' — ' + d.message : ''), d.status === 'connected');
    }
  }

  async function checkFallbackForm(){
    var msg = $('dd40FbMsg');
    var payload = fallbackFormPayload();
    payload.action = 'check';
    setMsg(msg, 'جاري فحص الاتصال...');
    var d = await window.post('/api/fallbacks', payload);
    if (d) {
      var stMap = {connected: 'متصل', wrong_token: 'المفتاح غير صحيح', no_token: 'ما فيه مفتاح',
                   no_url: 'ما فيه رابط', no_account_id: 'ما فيه معرّف حساب', wrong_account: 'معرّف الحساب غلط',
                   wrong_url: 'الرابط غلط', model_unavailable: 'النموذج غير متاح',
                   worker_rejected: 'الـWorker رفض الطلب', no_connection: 'ما فيه اتصال',
                   error: 'فيه مشكلة', unknown: 'غير معروف'};
      var label = stMap[d.status] || d.status || 'غير معروف';
      setMsg(msg, 'الحالة: ' + label + (d.message ? ' — ' + d.message : ''), d.status === 'connected');
    }
  }

  // ---------------------------------------------------------------- الربط والأحداث
  function hookMain(){
    var origSwitch = window.switchTab;
    if (typeof origSwitch === 'function' && !origSwitch.__dd40Hooked) {
      var wSwitch = function(tab){
        var res = origSwitch.apply(this, arguments);
        if (tab === 'projects') loadProjects();
        if (tab === 'settings') refreshFallbacks();
        return res;
      };
      wSwitch.__dd40Hooked = true;
      window.switchTab = wSwitch;
    }
    var origLoad = window.loadState;
    if (typeof origLoad === 'function' && !origLoad.__dd40Hooked) {
      var wLoad = async function(){
        var r = await origLoad.apply(this, arguments);
        try {
          buildProjectsPage();
          injectSettingsCards();
          syncProjectSettings();
          refreshFallbacks();
          var st = $('tab-' + ((S && S.tab) || 'chat'));
          if (S && S.tab === 'projects') loadProjects();
        } catch(e){}
        return r;
      };
      wLoad.__dd40Hooked = true;
      window.loadState = wLoad;
    }
    try {
      var aboutEl = $('aboutText');
      if (aboutEl) aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 4.2');
    } catch(e){}
  }

  function boot40(){
    injectStyle();
    hookMain();
  }
  boot40();
  window.DD40 = {
    version: '4.2.0',
    loadProjects: loadProjects,
    refreshFallbacks: refreshFallbacks,
    scanProjects: scanProjects
  };
})();
