/* DazaiDesktop 3.4 — قائمة الأوامر السريعة داخل المحادثة: اكتب «/» في مربع الكتابة
   أو اضغط زر «/» بجانب زر الإرسال، فتفتح لوحة داكنة مستديرة فوق المربع فيها أوامر
   سريعة بأيقونات خطية وعناوين عربية. تنقّل بالأسهم واختيار بـEnter وإغلاق بـEsc،
   وتصفية أثناء الكتابة بعد «/». تُحمَّل بعد ui_extra.js وui_v33.js ولا تعدّل ui.html. */
(function(){
  'use strict';

  var S = window.S;
  if (!S) return;

  var doc = document;
  var boxEl = doc.getElementById('box');
  var composer = doc.querySelector('.composer');
  var sendBtn = doc.getElementById('sendBtn');
  if (!boxEl || !composer) return;

  // حالة القائمة والأوضاع النشطة
  var st = S.slash = {
    open: false,
    query: '',
    items: [],
    active: 0,
    thinking: false,
    draw: false,
    research: false,
    learn: false
  };
  var BASE_PLACEHOLDER = 'اكتب أمرك هنا... أو اكتب / للأوامر';

  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }

  // ---------------------------------------------------------------- أيقونات خطية
  var ICONS = {
    pen: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M14 6l4 4"/></svg>',
    bulb: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0-4 10.5V17h8v-3.5A6 6 0 0 0 12 3z"/><path d="M9.5 20h5"/><path d="M12 8v4"/></svg>',
    compass: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>',
    book: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    github: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 19c-4.3 1.4-4.3-2.5-6-3"/><path d="M15 21v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/><path d="M9 19c0 .4 0 .9 0 2"/></svg>',
    camera: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h3l2-2h6l2 2h3v12H4z"/><circle cx="12" cy="13" r="3.5"/></svg>',
    clock: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    eye: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
    pulse: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h4l2-6 4 12 2-6h6"/></svg>'
  };

  // ---------------------------------------------------------------- الأوامر
  var COMMANDS = [
    { id: 'draw', label: 'ارسم', hint: 'يرسم بالفأرة في الرسام — وش تبغى أرسم؟', alias: '/draw', icon: 'pen',
      keys: 'ارسم رسم draw paint' },
    { id: 'think', label: 'تفكير عميق', hint: 'يفكّر خطوة بخطوة قبل الرد', alias: '/think', icon: 'bulb',
      keys: 'تفكير عميق think deep reasoning' },
    { id: 'research', label: 'البحث التفصيلي', hint: 'خطة بحث متعددة الخطوات', alias: '/research', icon: 'compass',
      keys: 'البحث التفصيلي بحث research deep' },
    { id: 'learn', label: 'تعلّم', hint: 'احفظ معلومة عنك في الذاكرة', alias: '/learn', icon: 'book',
      keys: 'تعلم تعلّم learn teach memory' },
    { id: 'skill', label: 'مهارة', hint: 'شغّل مهارة محفوظة أو علّم مهارة جديدة (اكتب /مهارة ثم اسم المهارة)', alias: '/مهارة', icon: 'bulb',
      keys: 'مهارة مهارات skill skills /مهارة' },
    { id: 'github', label: 'GitHub', hint: 'اربط حساب GitHub', alias: '/github', icon: 'github',
      keys: 'github جيت هاب git' },
    { id: 'shot', label: 'لقطة شاشة', hint: 'التقاط صورة للشاشة', alias: '/shot', icon: 'camera',
      keys: 'لقطة شاشة تصوير screenshot shot' },
    { id: 'summary', label: 'تلخيص الجلسة', hint: 'ملخص تغييرات الملفات آخر ساعة', alias: '/summary', icon: 'clock',
      keys: 'تلخيص الجلسة ملخص summary session' },
    { id: 'screen', label: 'قراءة الشاشة', hint: 'يشرح وش ظاهر في الشاشة', alias: '/screen', icon: 'eye',
      keys: 'قراءة الشاشة screen vision' },
    { id: 'status', label: 'حالة الجهاز', hint: 'معالج وذاكرة وقرص وبطارية', alias: '/status', icon: 'pulse',
      keys: 'حالة الجهاز status system' }
  ];

  // ---------------------------------------------------------------- أنماط
  var style = doc.createElement('style');
  style.textContent = [
    '.composer{position:relative}',
    '.slashBtn{height:44px;width:44px;min-width:44px;padding:0;border-radius:11px;font-size:17px;font-weight:700;line-height:1;display:inline-flex;align-items:center;justify-content:center;color:var(--muted)}',
    '.slashBtn:hover,.slashBtn.on{border-color:var(--accent);color:var(--accent);background:var(--panel2)}',
    '.slashPanel{position:absolute;z-index:70;bottom:calc(100% + 8px);left:0;right:0;max-width:560px;margin:0 auto;background:#0a1410;border:1px solid #22443a;border-radius:16px;box-shadow:0 18px 48px rgba(0,0,0,.55);padding:8px;color:#e8f3ec;overflow:hidden}',
    '.slashPanel[hidden]{display:none}',
    '.slashHead{font-size:11px;color:#7fa090;padding:4px 10px 6px;letter-spacing:.2px;display:flex;justify-content:space-between;align-items:center}',
    '.slashList{max-height:300px;overflow:auto;display:flex;flex-direction:column;gap:2px}',
    '.slashItem{display:flex;align-items:center;gap:10px;width:100%;text-align:right;background:transparent;border:0;border-radius:12px;padding:9px 10px;color:#e8f3ec;cursor:pointer;font-family:inherit}',
    '.slashItem:hover,.slashItem.on{background:#123024}',
    '.slashIcon{width:30px;height:30px;flex:none;border-radius:9px;background:#0f2119;border:1px solid #1e3c30;display:inline-flex;align-items:center;justify-content:center;color:#5ad7a6}',
    '.slashIcon svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}',
    '.slashMeta{flex:1;min-width:0;display:flex;flex-direction:column;gap:1px}',
    '.slashLabel{font-size:13.5px;font-weight:600;color:#e8f3ec}',
    '.slashHint{font-size:11px;color:#84a394;line-height:1.5}',
    '.slashCmd{font-size:11px;color:#6f8f80;direction:ltr;font-family:Consolas,"Courier New",monospace;flex:none}',
    '.slashEmpty{font-size:12px;color:#84a394;padding:12px 10px;text-align:center}',
    '.slashFoot{font-size:10.5px;color:#6f8f80;padding:7px 10px 2px;border-top:1px solid #1a3329;margin-top:6px}',
    '.slashModes{display:flex;flex-wrap:wrap;gap:6px}',
    '.slashModes[hidden]{display:none}',
    '.slashChip{display:inline-flex;align-items:center;gap:6px;font-size:12px;background:#0f2119;border:1px solid var(--accent);color:var(--ink);border-radius:99px;padding:3px 10px;line-height:1.6}',
    '.slashChip .fx-orb{width:9px;height:9px}',
    '.slashChip button{border:0;background:transparent;padding:0 2px;font-size:13px;color:var(--muted);line-height:1;box-shadow:none}',
    '@media (prefers-reduced-motion: reduce){.slashChip .fx-orb{animation:none}}'
  ].join('\n');
  doc.head.appendChild(style);

  // ---------------------------------------------------------------- عناصر الواجهة
  var slashBtn = ce('button', 'slashBtn', '/');
  slashBtn.id = 'slashBtn';
  slashBtn.type = 'button';
  slashBtn.title = 'أوامر سريعة (/)';
  slashBtn.setAttribute('aria-label', 'أوامر سريعة');
  if (sendBtn && sendBtn.parentNode) sendBtn.parentNode.insertBefore(slashBtn, sendBtn);
  else composer.appendChild(slashBtn);

  var modesBar = ce('div', 'slashModes');
  modesBar.id = 'slashModes';
  modesBar.hidden = true;
  var rowEl = composer.querySelector('.composerRow');
  if (rowEl && rowEl.parentNode) rowEl.parentNode.insertBefore(modesBar, rowEl);
  else composer.insertBefore(modesBar, composer.firstChild);

  var panel = ce('div', 'slashPanel');
  panel.id = 'slashPanel';
  panel.hidden = true;
  panel.setAttribute('role', 'listbox');
  panel.setAttribute('aria-label', 'أوامر سريعة');
  var head = ce('div', 'slashHead');
  head.appendChild(ce('span', '', 'أوامر سريعة'));
  head.appendChild(ce('span', '', 'اكتب / للأوامر'));
  panel.appendChild(head);
  var listEl = ce('div', 'slashList');
  listEl.id = 'slashList';
  panel.appendChild(listEl);
  panel.appendChild(ce('div', 'slashFoot', '↑ ↓ للتنقل · Enter للاختيار · Esc للإغلاق'));
  composer.appendChild(panel);

  // ---------------------------------------------------------------- تصفية وعرض
  function norm(s){
    return String(s == null ? '' : s).toLowerCase()
      .replace(/[\u064B-\u0652\u0640]/g, '')
      .replace(/[\u0623\u0625\u0622]/g, '\u0627')
      .replace(/\u0649/g, '\u064A')
      .replace(/\u0629/g, '\u0647')
      .replace(/\s+/g, ' ').trim();
  }

  function filtered(query){
    var q = norm(query);
    if (!q) return COMMANDS.slice();
    return COMMANDS.filter(function(c){
      return norm(c.label + ' ' + c.keys + ' ' + c.alias).indexOf(q) !== -1;
    });
  }

  function setActive(i){
    st.active = i;
    var rows = listEl.querySelectorAll('.slashItem');
    for (var k = 0; k < rows.length; k++) {
      var on = k === i;
      rows[k].classList.toggle('on', on);
      rows[k].setAttribute('aria-selected', on ? 'true' : 'false');
    }
    if (rows[i] && rows[i].scrollIntoView) {
      try { rows[i].scrollIntoView({block: 'nearest'}); } catch(e) {}
    }
  }

  function renderPanel(){
    st.items = filtered(st.query);
    listEl.innerHTML = '';
    if (!st.items.length) {
      listEl.appendChild(ce('div', 'slashEmpty', 'لا أوامر مطابقة'));
      st.active = -1;
      return;
    }
    if (st.active < 0 || st.active >= st.items.length) st.active = 0;
    st.items.forEach(function(c, idx){
      var item = ce('button', 'slashItem');
      item.type = 'button';
      item.setAttribute('role', 'option');
      item.setAttribute('aria-selected', idx === st.active ? 'true' : 'false');
      item.dataset.id = c.id;
      if (idx === st.active) item.classList.add('on');
      var ic = ce('span', 'slashIcon');
      ic.innerHTML = ICONS[c.icon] || ICONS.clock;
      item.appendChild(ic);
      var meta = ce('span', 'slashMeta');
      meta.appendChild(ce('span', 'slashLabel', c.label));
      meta.appendChild(ce('span', 'slashHint', c.hint));
      item.appendChild(meta);
      item.appendChild(ce('span', 'slashCmd', c.alias));
      item.addEventListener('mouseenter', function(){ setActive(idx); });
      item.addEventListener('click', function(e){ e.preventDefault(); choose(c); });
      listEl.appendChild(item);
    });
    setActive(st.active);
  }

  function openPanel(query){
    st.open = true;
    st.query = query || '';
    st.active = 0;
    renderPanel();
    panel.hidden = false;
    slashBtn.classList.add('on');
  }

  function closePanel(){
    st.open = false;
    st.query = '';
    st.items = [];
    st.active = 0;
    panel.hidden = true;
    slashBtn.classList.remove('on');
  }

  function moveActive(delta){
    if (!st.items.length) return;
    var n = st.items.length;
    setActive(((st.active < 0 ? 0 : st.active) + delta + n) % n);
  }

  function pickActive(){
    if (!st.items.length) { closePanel(); return; }
    var c = st.items[st.active < 0 ? 0 : st.active];
    if (c) choose(c);
  }

  function stripSlashToken(){
    var v = boxEl.value || '';
    if (/(^|\s)\/[^\s]*\s*$/.test(v)) {
      boxEl.value = v.replace(/(^|\s)\/[^\s]*\s*$/, '$1').replace(/\s+$/, '');
    }
  }

  // ---------------------------------------------------------------- الأوضاع
  function renderModes(){
    modesBar.innerHTML = '';
    var chips = [];
    if (st.thinking) {
      var t = ce('span', 'slashChip');
      t.dataset.mode = 'think';
      t.appendChild(ce('span', 'fx-orb'));
      t.appendChild(doc.createTextNode('تفكير عميق'));
      var tx = ce('button', '', '×');
      tx.type = 'button';
      tx.setAttribute('aria-label', 'إلغاء تفكير عميق');
      tx.onclick = function(){ setMode('think', false); };
      t.appendChild(tx);
      chips.push(t);
    }
    if (st.draw) {
      var d = ce('span', 'slashChip', 'ارسم — وش تبغى أرسم؟');
      d.dataset.mode = 'draw';
      var dx = ce('button', '', '×');
      dx.type = 'button';
      dx.setAttribute('aria-label', 'إلغاء وضع الرسم');
      dx.onclick = function(){ setMode('draw', false); };
      d.appendChild(dx);
      chips.push(d);
    }
    if (st.research) {
      var r = ce('span', 'slashChip', 'البحث التفصيلي — وش تبغى أبحث عنه؟');
      r.dataset.mode = 'research';
      var rx = ce('button', '', '×');
      rx.type = 'button';
      rx.setAttribute('aria-label', 'إلغاء البحث التفصيلي');
      rx.onclick = function(){ setMode('research', false); };
      r.appendChild(rx);
      chips.push(r);
    }
    if (st.learn) {
      var l = ce('span', 'slashChip', 'تعلّم — ماذا أتعلم عنك؟');
      l.dataset.mode = 'learn';
      var lx = ce('button', '', '×');
      lx.type = 'button';
      lx.setAttribute('aria-label', 'إلغاء وضع التعلّم');
      lx.onclick = function(){ setMode('learn', false); };
      l.appendChild(lx);
      chips.push(l);
    }
    chips.forEach(function(ch){ modesBar.appendChild(ch); });
    modesBar.hidden = chips.length === 0;
    var ph = BASE_PLACEHOLDER;
    if (st.learn) ph = 'ماذا أتعلم عنك؟';
    else if (st.draw) ph = 'وش تبغى أرسم؟';
    else if (st.research) ph = 'وش تبغى أبحث عنه؟';
    boxEl.setAttribute('placeholder', ph);
  }

  function setMode(mode, on){
    on = !!on;
    if (mode === 'think') {
      st.thinking = on;
      if (typeof window.toast === 'function') {
        window.toast(on ? 'وضع التفكير العميق مفعّل' : 'وضع التفكير العميق متوقف');
      }
    } else {
      if (on) { st.draw = false; st.research = false; st.learn = false; }
      if (mode === 'draw') st.draw = on;
      else if (mode === 'research') st.research = on;
      else if (mode === 'learn') st.learn = on;
    }
    renderModes();
    try { boxEl.focus(); } catch(e) {}
  }

  function toggleThinking(){
    setMode('think', !st.thinking);
    return 'keep';
  }

  // ---------------------------------------------------------------- GitHub
  async function openGithubCard(){
    var data = null;
    try {
      var r = await fetch('/api/connectors');
      data = await r.json();
      if (data && Array.isArray(data.connectors)) S.connectors = data.connectors;
    } catch(e) {}
    var c = null;
    (S.connectors || []).forEach(function(x){ if (x && x.id === 'github') c = x; });
    if (!c) {
      if (typeof window.addMsg === 'function') window.addMsg('system', 'ما لقيت GitHub في قائمة الربط.');
      return;
    }
    if (c.connected) {
      if (typeof window.addMsg === 'function') window.addMsg('note', 'GitHub مربوط بالفعل — فتحت لك بطاقته في قسم «الربط».');
      try {
        if (typeof window.openConnectorCard === 'function') window.openConnectorCard('github');
        else if (typeof window.switchTab === 'function') window.switchTab('connectors');
      } catch(e) {}
      return;
    }
    try { if (typeof window.switchTab === 'function') window.switchTab('chat'); } catch(e) {}
    if (typeof window.handleEvent === 'function') {
      window.handleEvent({
        type: 'connect_suggest',
        connector: c.id,
        name: c.name,
        letter: c.letter,
        color: c.color,
        description: c.description,
        fields: c.fields,
        reason: 'اربط GitHub عشان أقدر أقرأ مستودعاتك وتنبيهاتك وأشتغل عليها.'
      });
    }
  }

  // ---------------------------------------------------------------- تنفيذ الأمر
  function choose(c){
    if (!c) return;
    stripSlashToken();
    closePanel();
    if (c.id === 'draw') { setMode('draw', true); return; }
    if (c.id === 'think') { toggleThinking(); return; }
    if (c.id === 'research') { setMode('research', true); return; }
    if (c.id === 'learn') { setMode('learn', true); return; }
    if (c.id === 'skill') {
      if (typeof window.DD39OpenSkill === 'function') { window.DD39OpenSkill(); return; }
      boxEl.value = '/مهارة ';
      try { boxEl.focus(); } catch(e) {}
      return;
    }
    if (c.id === 'github') { openGithubCard(); return; }
    if (c.id === 'shot') { if (typeof window.quickTool === 'function') window.quickTool('screenshot', {}); return; }
    if (c.id === 'summary') { if (typeof window.quickTool === 'function') window.quickTool('session_summary', {minutes: 60}); return; }
    if (c.id === 'screen') { if (typeof window.quickTool === 'function') window.quickTool('read_screen', {question: ''}); return; }
    if (c.id === 'status') { if (typeof window.quickTool === 'function') window.quickTool('system_status', {}); return; }
    closePanel();
  }

  // ---------------------------------------------------------------- فتح/إغلاق وتصفية
  function updateFromInput(){
    var v = boxEl.value || '';
    var pos = typeof boxEl.selectionStart === 'number' ? boxEl.selectionStart : v.length;
    var before = v.slice(0, pos);
    var m = before.match(/(^|\s)\/([^\s\/]*)$/);
    if (m) {
      var fresh = !st.open || st.query !== m[2];
      if (fresh) { st.query = m[2]; st.active = 0; renderPanel(); }
      if (!st.open) {
        st.open = true;
        panel.hidden = false;
        slashBtn.classList.add('on');
      }
    } else if (st.open) {
      closePanel();
    }
  }

  boxEl.addEventListener('input', updateFromInput);
  boxEl.addEventListener('click', function(){ if (st.open) updateFromInput(); });

  slashBtn.addEventListener('click', function(e){
    e.preventDefault();
    if (st.open) { closePanel(); }
    else {
      openPanel('');
      try { boxEl.focus(); } catch(e2) {}
    }
  });

  // النقر داخل اللوحة لا يسحب التركيز من مربع الكتابة
  panel.addEventListener('mousedown', function(e){ e.preventDefault(); });

  doc.addEventListener('click', function(e){
    if (!st.open) return;
    if (panel.contains(e.target) || e.target === slashBtn || slashBtn.contains(e.target) || e.target === boxEl) return;
    closePanel();
  });

  // لوحة المفاتيح: الأسهم وEnter وEsc أثناء عمل القائمة (قبل مستمعي الصفحة)
  doc.addEventListener('keydown', function(e){
    if (e.key === 'Escape' && st.open) {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      closePanel();
      return;
    }
    if (e.target !== boxEl || !st.open) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      moveActive(1);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      moveActive(-1);
    } else if (e.key === 'Tab' && st.items.length) {
      e.preventDefault();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
      pickActive();
    } else if (e.key === 'Enter' && !e.shiftKey) {
      if (st.items.length) {
        e.preventDefault();
        if (e.stopImmediatePropagation) e.stopImmediatePropagation();
        pickActive();
      } else {
        closePanel();
      }
    }
  }, true);

  // ---------------------------------------------------------------- تمرير الأوضاع للخادم
  var origPost = window.post;
  if (typeof origPost === 'function') {
    window.post = async function(path, body){
      if (path === '/api/reset' && st) {
        st.draw = false;
        st.research = false;
        st.learn = false;
        closePanel();
        renderModes();
      }
      if (path === '/api/chat' && st) {
        var b = body || {};
        if (st.learn) {
          var txt = (b.text || '').trim();
          setMode('learn', false);
          if (!txt) {
            return {reply: '', pending: [], error: 'اكتب المعلومة اللي تبغى أحفظها.'};
          }
          var mres = await origPost('/api/memory', {action: 'add', text: txt});
          if (mres && mres.ok) {
            return {
              reply: 'حفظت في الذاكرة: ' + txt,
              pending: [],
              expression: 'happy',
              activity: [
                {stage: 'run', text: 'حفظ في الذاكرة'},
                {stage: 'result', text: 'النتيجة: تم الحفظ'}
              ]
            };
          }
          return {reply: '', pending: [], error: (mres && mres.error) || 'ما قدرت أحفظ في الذاكرة.'};
        }
        var modes = [];
        if (st.thinking) modes.push('thinking');
        if (st.draw) modes.push('draw');
        if (st.research) modes.push('research');
        if (st.draw) setMode('draw', false);
        if (st.research) setMode('research', false);
        var nb = {};
        for (var k in b) {
          if (Object.prototype.hasOwnProperty.call(b, k)) nb[k] = b[k];
        }
        nb.mode = modes.join(',');
        return origPost(path, nb);
      }
      return origPost(path, body);
    };
  }

  // تحديث سطر «حول» لرقم النسخة
  var aboutEl = doc.getElementById('aboutText');
  if (aboutEl) {
    aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 4.2');
  }

  // تهيئة أولية: الفكرة الثابتة والوضع الافتراضي
  if ((boxEl.getAttribute('placeholder') || '').indexOf('اكتب / للأوامر') === -1) {
    boxEl.setAttribute('placeholder', BASE_PLACEHOLDER);
  }
  renderModes();
})();
