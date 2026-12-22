/* DazaiDesktop 3.9 — الواجهة «مكان حي» + ذاكرة الأسلوب «أسلوبي» + صفحة المهارات.
   1) الشخصية تتنفّس وتتمايل بهدوء دائمًا مع رمشة عين خفيفة بين فترة وأخرى،
      وخلفية التطبيق تتغيّر بلطف حسب وقت اليوم (نهار/مساء/ليل)، وانتقالات ناعمة
      بين الأقسام، وأصوات أحداث خفيفة اختيارية (متوقفة افتراضيًا).
      كل الحركات transform/opacity فقط وتُحترم prefers-reduced-motion.
   2) صفحة «ما تعلّمه عن أسلوبك»: قراءة وتعديل وحذف ما تعلّمه عن لهجتك وعباراتك
      وعاداتك، وزر «تعلّم من هذه المحادثة».
   3) صفحة «المهارات»: عرض/تشغيل/إيقاف/حذف/إنشاء المهارات، وخيار «شغّل المهارة
      بموافقة واحدة»، وأمر «/مهارة» في المحادثة. تُحمَّل بعد ui_v37.js. */
(function(){
  'use strict';

  var IS_FLOAT = !!window.__DAZAI_FLOAT__;
  var doc = document;
  var S = window.S || null;

  var reduce = false;
  try {
    reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  } catch(e){}

  function motionOk(){ return !reduce; }
  function $(id){ return doc.getElementById(id); }
  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }

  // ---------------------------------------------------------------- الأنماط
  (function injectStyle(){
    var style = doc.createElement('style');
    style.id = 'dd39Style';
    style.textContent = [
      /* خلفية وقت اليوم: طبقات شفافة تتلاشى بتبديل opacity فقط */
      'body{position:relative}',
      '#app,#floatApp{position:relative;z-index:1}',
      '#dd39Daypart{position:fixed;inset:0;pointer-events:none;z-index:0;overflow:hidden}',
      '#dd39Daypart .dd39-dp{position:absolute;inset:0;opacity:0;transition:opacity 1.2s ease;will-change:opacity}',
      '.dd39-dp-day{background:radial-gradient(1100px 680px at 82% -8%,rgba(90,215,166,.12),transparent 62%),linear-gradient(180deg,rgba(70,140,110,.07),transparent 45%)}',
      '.dd39-dp-evening{background:radial-gradient(1100px 680px at 82% -8%,rgba(224,150,90,.11),transparent 62%),linear-gradient(180deg,rgba(150,90,55,.08),transparent 48%)}',
      '.dd39-dp-night{background:radial-gradient(1100px 680px at 82% -8%,rgba(85,105,190,.14),transparent 64%),linear-gradient(180deg,rgba(35,48,95,.11),transparent 52%)}',
      'body[data-daypart="day"] .dd39-dp-day{opacity:1}',
      'body[data-daypart="evening"] .dd39-dp-evening{opacity:1}',
      'body[data-daypart="night"] .dd39-dp-night{opacity:1}',

      /* الشخصية حيّة دائمًا: تنفّس وتمايل خفيف (transform فقط) ورمشة عين */
      '.dd37-frame:not(.speaking):not(.typing):not(.nod){animation:dd39Idle 5.4s ease-in-out infinite}',
      '@keyframes dd39Idle{0%,100%{transform:translateY(0) rotate(0deg) scale(1)}25%{transform:translateY(-.9px) rotate(-.55deg) scale(1.006)}50%{transform:translateY(.45px) rotate(.35deg) scale(1.011)}75%{transform:translateY(-.55px) rotate(.6deg) scale(1.005)}}',
      '.dd37-frame:not(.speaking):not(.typing).dd39-blink{animation:dd39Blink .2s ease-in-out 1}',
      '@keyframes dd39Blink{0%,100%{transform:none}45%,55%{transform:translateY(1.2px) scaleY(.962) rotate(.3deg)}}',
      '.dd37-frame.dd39-blink .dd37-eyes{opacity:.92}',
      '.dd37-frame.dd39-blink .dd37-mouth{opacity:.18}',

      /* الشخصية العائمة: انتقال ناعم للاختفاء والظهور حسب حالة النافذة الرئيسية */
      '#floatApp{transition:opacity .32s ease,transform .32s cubic-bezier(.16,1,.3,1);will-change:opacity,transform}',
      'body.dd39-float-hidden #floatApp{opacity:0;transform:translateY(10px) scale(.94);pointer-events:none}',
      'body.dd39-float-hidden #dd39Daypart{opacity:0}',

      /* انتقالات ناعمة بين الأقسام */
      '.tab.dd39-in{animation:dd39TabIn .3s cubic-bezier(.16,1,.3,1)}',
      '@keyframes dd39TabIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}',

      /* صفحتا الأسلوب والمهارات */
      '.dd39-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0}',
      '.dd39-kind{display:inline-block;font-size:10.5px;border-radius:99px;padding:1px 8px;border:1px solid var(--line);color:var(--accent);margin-left:6px;white-space:nowrap}',
      '.dd39-itemText{flex:1;min-width:0;line-height:1.75}',
      '.dd39-itemBtns{display:flex;gap:6px;flex:none}',
      '.dd39-skill{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:12px 13px;margin-bottom:9px}',
      '.dd39-skill.off{opacity:.62}',
      '.dd39-skillHead{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
      '.dd39-skillName{font-weight:700;font-size:14px;color:var(--ink)}',
      '.dd39-skillTag{font-size:10.5px;border-radius:99px;padding:2px 9px;border:1px solid var(--line);color:var(--muted);white-space:nowrap}',
      '.dd39-skillTag.on{border-color:var(--accent);color:var(--accent)}',
      '.dd39-skillMeta{font-size:12px;color:var(--muted);line-height:1.7;margin-top:4px}',
      '.dd39-skillSteps{margin:6px 0 0;padding:0 16px 0 0;font-size:12px;color:var(--muted);line-height:1.8}',
      '.dd39-skillSteps li{margin-bottom:2px}',
      '.dd39-skillBtns{display:flex;gap:6px;flex-wrap:wrap;margin-top:9px}',
      '.dd39-formGrid{display:grid;grid-template-columns:1fr 1fr;gap:8px}',
      '@media (max-width:760px){.dd39-formGrid{grid-template-columns:1fr}}',
      '.dd39-empty{font-size:12.5px;color:var(--muted);line-height:1.8;padding:8px 2px}',

      '@media (prefers-reduced-motion: reduce){',
      '  .dd37-frame:not(.speaking):not(.typing):not(.nod),.dd37-frame.dd39-blink,.tab.dd39-in{animation:none!important}',
      '  #dd39Daypart .dd39-dp{transition:none!important}',
      '  #floatApp{transition:none!important}',
      '}'
    ].join('\n');
    (doc.head || doc.documentElement).appendChild(style);
  })();

  // ---------------------------------------------------------------- خلفية وقت اليوم
  function buildDaypart(){
    if ($('dd39Daypart') || !doc.body) return;
    var wrap = ce('div');
    wrap.id = 'dd39Daypart';
    wrap.className = 'dd39-daypart';
    wrap.setAttribute('aria-hidden', 'true');
    ['day', 'evening', 'night'].forEach(function(p){
      wrap.appendChild(ce('div', 'dd39-dp dd39-dp-' + p));
    });
    doc.body.insertBefore(wrap, doc.body.firstChild);
  }
  function dayPartNow(){
    var h = new Date().getHours();
    if (h >= 6 && h < 17) return 'day';
    if (h >= 17 && h < 21) return 'evening';
    return 'night';
  }
  function updateDaypart(){
    try { if (doc.body) doc.body.setAttribute('data-daypart', dayPartNow()); } catch(e){}
  }

  // ---------------------------------------------------------------- الرمشة والتمايل
  var blinkTimer = null;
  function currentFrame(){
    return doc.querySelector('.dd37-frame');
  }
  function scheduleBlink(){
    if (blinkTimer) { clearTimeout(blinkTimer); blinkTimer = null; }
    var wait = 4200 + Math.floor(Math.random() * 5200);
    blinkTimer = setTimeout(function(){
      blinkTimer = null;
      try {
        if (motionOk()) {
          var f = currentFrame();
          if (f && !f.classList.contains('speaking') && !f.classList.contains('typing') && !f.classList.contains('nod')) {
            f.classList.add('dd39-blink');
            setTimeout(function(){ try { f.classList.remove('dd39-blink'); } catch(e){} }, 240);
          }
        }
      } catch(e){}
      scheduleBlink();
    }, wait);
  }

  // ---------------------------------------------------------------- أصوات الأحداث الخفيفة (اختيارية)
  var audio = { ctx: null };
  function soundEnabled(){
    return !!(S && S.cfg && S.cfg.sound_events === true);
  }
  function getCtx(){
    try {
      if (!audio.ctx) {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        audio.ctx = new AC();
      }
      if (audio.ctx.state === 'suspended' && audio.ctx.resume) {
        try { audio.ctx.resume(); } catch(e){}
      }
      return audio.ctx;
    } catch(e){ return null; }
  }
  function beep(freq, dur, type, gainVal, delay){
    var ctx = getCtx();
    if (!ctx) return;
    try {
      var t0 = ctx.currentTime + (delay || 0);
      var osc = ctx.createOscillator();
      var g = ctx.createGain();
      osc.type = type || 'sine';
      osc.frequency.setValueAtTime(freq, t0);
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(gainVal || 0.04, t0 + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + dur + 0.02);
    } catch(e){}
  }
  function playSound(kind){
    if (IS_FLOAT || !soundEnabled()) return;
    if (kind === 'approval') { beep(520, .09, 'sine', .05, 0); beep(680, .11, 'sine', .05, .12); }
    else if (kind === 'done') { beep(660, .08, 'triangle', .04, 0); beep(880, .10, 'triangle', .04, .09); }
    else if (kind === 'error') { beep(240, .16, 'sine', .05, 0); }
    else if (kind === 'send') { beep(420, .05, 'sine', .03, 0); }
  }

  // ---------------------------------------------------------------- صفحة «ما تعلّمه عن أسلوبك»
  function buildStylePage(){
    if (IS_FLOAT || !doc.body) return;
    var nav = $('nav');
    if (nav && !nav.querySelector('[data-tab="style"]')) {
      var btn = ce('button');
      btn.dataset.tab = 'style';
      btn.innerHTML = '<span class="navIcon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19c4-1 6-3 7-7l2-8 4 2-2 8c-1 4-3 6-8 7z"/><path d="M4 19l4-4"/></svg></span><span class="navLabel">أسلوبي</span>';
      var settingsBtn = nav.querySelector('[data-tab="settings"]');
      if (settingsBtn) nav.insertBefore(btn, settingsBtn); else nav.appendChild(btn);
      btn.onclick = function(){ window.switchTab('style'); };
    }
    var main = doc.querySelector('main');
    if (main && !$('tab-style')) {
      var sec = ce('section', 'tab');
      sec.id = 'tab-style';
      var page = ce('div');
      page.id = 'stylePage';
      var h2 = ce('h2', '', 'ما تعلّمه عن أسلوبك');
      h2.style.margin = '0';
      page.appendChild(h2);
      page.appendChild(ce('div', 'hint', 'ذاكرتي عن أسلوبك: لهجتك، عباراتك، طريقة كتابتك، مواضيعك وتفضيلاتك. تتعلّم تلقائيًا من رسائلك وتُحقن في تعليمات النظام عشان أطابق أسلوبك من أول رد — وتقدر تعدّل أو تحذف أي عنصر.'));
      var actions = ce('div', 'dd39-actions');
      var learnBtn = ce('button', 'pri small', 'تعلّم من هذه المحادثة');
      learnBtn.id = 'styleLearn';
      learnBtn.type = 'button';
      var addInput = ce('input');
      addInput.id = 'styleAdd';
      addInput.placeholder = 'أضف عنصرًا يدويًا (مثال: يفضّل الردود القصيرة)';
      addInput.style.flex = '1';
      addInput.style.minWidth = '200px';
      var addBtn = ce('button', 'small', 'إضافة');
      addBtn.id = 'styleAddBtn';
      addBtn.type = 'button';
      var clearBtn = ce('button', 'small danger', 'مسح الكل');
      clearBtn.id = 'styleClear';
      clearBtn.type = 'button';
      actions.appendChild(learnBtn);
      actions.appendChild(addInput);
      actions.appendChild(addBtn);
      actions.appendChild(clearBtn);
      page.appendChild(actions);
      var msg = ce('div', 'hint');
      msg.id = 'styleMsg';
      page.appendChild(msg);
      var list = ce('div');
      list.id = 'styleList';
      page.appendChild(list);
      sec.appendChild(page);
      var settingsSec = $('tab-settings');
      if (settingsSec && settingsSec.parentNode) settingsSec.parentNode.insertBefore(sec, settingsSec);
      else if (main.firstChild) main.insertBefore(sec, main.firstChild.nextSibling || null);
      else main.appendChild(sec);
    }
    bindStyle();
  }

  function renderStyle(items){
    var box = $('styleList');
    if (!box) return;
    box.innerHTML = '';
    if (!items || !items.length) {
      box.appendChild(ce('div', 'dd39-empty', 'ما تعلّمت شي عن أسلوبك بعد. أول ما تراسلني أتعلّم من كلامك، أو اضغط «تعلّم من هذه المحادثة».'));
      return;
    }
    items.slice().reverse().forEach(function(it){
      var row = ce('div', 'memoryItem');
      var span = ce('span', 'dd39-itemText');
      if (it.kind) span.appendChild(ce('span', 'dd39-kind', it.kind));
      span.appendChild(doc.createTextNode(it.text || ''));
      var btns = ce('span', 'dd39-itemBtns');
      var edit = ce('button', 'small', 'تعديل');
      edit.type = 'button';
      edit.onclick = async function(){
        var nv = window.prompt('عدّل العنصر:', it.text || '');
        if (nv == null) return;
        nv = nv.trim();
        if (!nv || nv === it.text) return;
        var d = await window.post('/api/style', {action: 'update', id: it.id, text: nv});
        if (d && d.items) renderStyle(d.items);
        if (d && d.error) { var m = $('styleMsg'); if (m) m.textContent = d.error; }
      };
      var del = ce('button', 'small', 'حذف');
      del.type = 'button';
      del.onclick = async function(){
        var d = await window.post('/api/style', {action: 'delete', id: it.id});
        if (d && d.items) renderStyle(d.items);
      };
      btns.appendChild(edit);
      btns.appendChild(del);
      row.appendChild(span);
      row.appendChild(btns);
      box.appendChild(row);
    });
  }

  var styleBound = false;
  function bindStyle(){
    if (styleBound) return;
    var learnBtn = $('styleLearn');
    var addBtn = $('styleAddBtn');
    var clearBtn = $('styleClear');
    if (!learnBtn || !addBtn) return;
    styleBound = true;
    var msg = $('styleMsg');
    learnBtn.onclick = async function(){
      learnBtn.disabled = true;
      if (msg) msg.textContent = 'جاري التعلّم من المحادثة...';
      try {
        var d = await window.post('/api/style', {action: 'learn_from_chat'});
        if (d && d.items) renderStyle(d.items);
        var n = (d && d.count) || 0;
        if (msg) msg.textContent = n ? ('تعلّمت ' + n + ' عنصر جديد من المحادثة ✓')
                                     : 'ما لقيت شي جديد أتعلّمه من المحادثة.';
        if (d && d.added && d.added.length && typeof window.toast === 'function') {
          window.toast('تعلّمت: ' + d.added[0].text);
        }
      } catch(e) {
        if (msg) msg.textContent = 'ما قدرت أتعلّم من المحادثة الآن.';
      }
      learnBtn.disabled = false;
    };
    addBtn.onclick = async function(){
      var inp = $('styleAdd');
      var txt = inp ? inp.value.trim() : '';
      if (!txt) return;
      var d = await window.post('/api/style', {action: 'add', text: txt});
      if (d && d.items) renderStyle(d.items);
      if (inp) inp.value = '';
      if (d && d.error && msg) msg.textContent = d.error;
    };
    clearBtn.onclick = async function(){
      if (!window.confirm('أمسح كل ما تعلّمته عن أسلوبك؟')) return;
      var d = await window.post('/api/style', {action: 'clear'});
      renderStyle((d && d.items) || []);
    };
  }

  async function loadStyle(){
    if (IS_FLOAT) return;
    try {
      var r = await fetch('/api/style');
      var d = await r.json();
      if (d && Array.isArray(d.items)) renderStyle(d.items);
    } catch(e){}
  }

  // ---------------------------------------------------------------- صفحة «المهارات»
  function buildSkillsPage(){
    if (IS_FLOAT || !doc.body) return;
    var nav = $('nav');
    if (nav && !nav.querySelector('[data-tab="skills"]')) {
      var btn = ce('button');
      btn.dataset.tab = 'skills';
      btn.innerHTML = '<span class="navIcon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 4h10l3 4-8 12L4 8z"/><path d="M4 8h16"/><path d="M9 4l3 4 3-4"/></svg></span><span class="navLabel">المهارات</span>';
      var settingsBtn = nav.querySelector('[data-tab="settings"]');
      if (settingsBtn) nav.insertBefore(btn, settingsBtn); else nav.appendChild(btn);
      btn.onclick = function(){ window.switchTab('skills'); };
    }
    var main = doc.querySelector('main');
    if (main && !$('tab-skills')) {
      var sec = ce('section', 'tab');
      sec.id = 'tab-skills';
      var page = ce('div');
      page.id = 'skillsPage';
      var h2 = ce('h2', '', 'المهارات');
      h2.style.margin = '0';
      page.appendChild(h2);
      page.appendChild(ce('div', 'hint', 'علّمني إجراءً وأحفظه كمهارة: قل «علّمك مهارة: رتّب تنزيلاتي كل يوم» أو «احفظ هذا كمهارة»، أو أنشئها هنا. لما يطابق طلبك وصف تشغيل مهارة أعرض تشغيلها بموافقة، وبعدها كل خطوة أداة تمر بموافقتها — إلا إذا فعّلت خيار الموافقة الواحدة.'));
      var singleWrap = ce('label', 'dd36-toggle');
      singleWrap.appendChild(ce('span', '', 'شغّل المهارة بموافقة واحدة (كل خطواتها بعد ضغطة واحدة)'));
      var singleInp = ce('input');
      singleInp.type = 'checkbox';
      singleInp.id = 'optSkillSingle';
      singleWrap.appendChild(singleInp);
      page.appendChild(singleWrap);
      singleInp.addEventListener('change', function(){
        var v = !!singleInp.checked;
        if (S && S.cfg) S.cfg.skill_single_approval = v;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({skill_single_approval: v})}).catch(function(){});
      });
      var msg = ce('div', 'hint');
      msg.id = 'skillsMsg';
      page.appendChild(msg);
      var list = ce('div');
      list.id = 'skillsList';
      page.appendChild(list);

      var form = ce('div', 'card');
      form.id = 'skillForm';
      form.appendChild(ce('h3', '', 'مهارة جديدة'));
      var grid = ce('div', 'dd39-formGrid');
      var nameInp = ce('input');
      nameInp.id = 'skillName';
      nameInp.placeholder = 'اسم المهارة (عربي)';
      var trigInp = ce('input');
      trigInp.id = 'skillTrigger';
      trigInp.placeholder = 'متى تُستخدم؟ (مثال: رتّب تنزيلاتي)';
      grid.appendChild(nameInp);
      grid.appendChild(trigInp);
      form.appendChild(grid);
      var stepsTa = ce('textarea');
      stepsTa.id = 'skillSteps';
      stepsTa.placeholder = 'سطر لكل خطوة: أداة: organize_downloads {"..."}   أو   نص: لخّص الملفات';
      stepsTa.style.minHeight = '84px';
      stepsTa.style.marginTop = '8px';
      form.appendChild(stepsTa);
      var schedInp = ce('input');
      schedInp.id = 'skillSchedule';
      schedInp.placeholder = 'جدولة اختيارية: كل يوم 09:00';
      schedInp.style.marginTop = '8px';
      form.appendChild(schedInp);
      var addBtn = ce('button', 'small pri', 'حفظ المهارة');
      addBtn.id = 'skillAddBtn';
      addBtn.type = 'button';
      addBtn.style.marginTop = '8px';
      form.appendChild(addBtn);
      page.appendChild(form);
      sec.appendChild(page);
      var settingsSec = $('tab-settings');
      if (settingsSec && settingsSec.parentNode) settingsSec.parentNode.insertBefore(sec, settingsSec);
      else if (main.firstChild) main.insertBefore(sec, main.firstChild.nextSibling || null);
      else main.appendChild(sec);
    }
    bindSkills();
  }

  function toolLabel(name){
    if (S && Array.isArray(S.toolCatalog)) {
      for (var i = 0; i < S.toolCatalog.length; i++) {
        if (S.toolCatalog[i].name === name) return S.toolCatalog[i].name_ar || name;
      }
    }
    return name;
  }

  function renderSkills(skills, singleApproval){
    var box = $('skillsList');
    if (!box) return;
    if (typeof singleApproval === 'boolean') {
      var si = $('optSkillSingle');
      if (si) si.checked = singleApproval;
    }
    box.innerHTML = '';
    if (!skills || !skills.length) {
      box.appendChild(ce('div', 'dd39-empty', 'ما فيه مهارات محفوظة بعد. قل «علّمك مهارة: ...» أو أنشئ واحدة من النموذج تحت.'));
      return;
    }
    skills.forEach(function(sk){
      var card = ce('div', 'dd39-skill' + (sk.enabled ? '' : ' off'));
      var head = ce('div', 'dd39-skillHead');
      head.appendChild(ce('span', 'dd39-skillName', sk.name || ''));
      head.appendChild(ce('span', 'dd39-skillTag' + (sk.enabled ? ' on' : ''), sk.enabled ? 'مفعّلة' : 'موقوفة'));
      if (sk.schedule) head.appendChild(ce('span', 'dd39-skillTag', 'جدولة: ' + sk.schedule));
      if (sk.runs) head.appendChild(ce('span', 'dd39-skillTag', 'شُغّلت ' + sk.runs + ' مرة'));
      card.appendChild(head);
      card.appendChild(ce('div', 'dd39-skillMeta', 'متى تُستخدم: ' + (sk.trigger || sk.name || '')));
      var steps = sk.steps || [];
      if (steps.length) {
        var ul = ce('ul', 'dd39-skillSteps');
        steps.forEach(function(st, i){
          var txt = st.type === 'tool'
            ? ('أداة: ' + toolLabel(st.name || '') + (st.args && Object.keys(st.args).length ? (' — ' + JSON.stringify(st.args)) : ''))
            : ('نص: ' + String(st.prompt || '').slice(0, 120));
          ul.appendChild(ce('li', '', (i + 1) + ') ' + txt));
        });
        card.appendChild(ul);
      }
      var btns = ce('div', 'dd39-skillBtns');
      var run = ce('button', 'small pri', 'تشغيل الآن');
      run.type = 'button';
      run.disabled = !sk.enabled;
      run.onclick = async function(){
        run.disabled = true;
        var res = await window.post('/api/skills', {action: 'run', name: sk.name});
        run.disabled = false;
        if (res && res.error) {
          if (typeof window.toast === 'function') window.toast(res.error);
          var m = $('skillsMsg'); if (m) m.textContent = res.error;
          return;
        }
        window.switchTab('chat');
        if (typeof window.applyReply === 'function') window.applyReply(res || {});
      };
      var tog = ce('button', 'small', sk.enabled ? 'إيقاف' : 'تفعيل');
      tog.type = 'button';
      tog.onclick = async function(){
        var d = await window.post('/api/skills', {action: 'toggle', id: sk.id, enabled: !sk.enabled});
        if (d && d.skills) renderSkills(d.skills);
      };
      var del = ce('button', 'small danger', 'حذف');
      del.type = 'button';
      del.onclick = async function(){
        if (!window.confirm('أحذف مهارة «' + (sk.name || '') + '»؟')) return;
        var d = await window.post('/api/skills', {action: 'delete', id: sk.id});
        if (d && d.skills) renderSkills(d.skills);
      };
      btns.appendChild(run); btns.appendChild(tog); btns.appendChild(del);
      card.appendChild(btns);
      box.appendChild(card);
    });
  }

  var skillsBound = false;
  function bindSkills(){
    if (skillsBound) return;
    var addBtn = $('skillAddBtn');
    if (!addBtn) return;
    skillsBound = true;
    addBtn.onclick = async function(){
      var name = ($('skillName') || {}).value || '';
      var trig = ($('skillTrigger') || {}).value || '';
      var stepsTxt = ($('skillSteps') || {}).value || '';
      var sched = ($('skillSchedule') || {}).value || '';
      var msgEl = $('skillsMsg');
      name = name.trim();
      trig = trig.trim();
      if (!name || !trig) {
        if (msgEl) msgEl.textContent = 'اكتب اسم المهارة ومتى تُستخدم.';
        return;
      }
      var steps = stepsTxt.split(/\n+/).map(function(x){ return x.trim(); }).filter(Boolean);
      if (!steps.length) {
        if (msgEl) msgEl.textContent = 'اكتب خطوة واحدة على الأقل (أداة: ... أو نص: ...).';
        return;
      }
      addBtn.disabled = true;
      var d = await window.post('/api/skills', {action: 'save', name: name, trigger: trig,
        steps: steps, schedule: sched.trim(), enabled: true});
      addBtn.disabled = false;
      if (d && d.error) {
        if (msgEl) msgEl.textContent = d.error;
        return;
      }
      if (msgEl) msgEl.textContent = 'حفظت المهارة ✓';
      ['skillName', 'skillTrigger', 'skillSteps', 'skillSchedule'].forEach(function(id){
        var el = $(id); if (el) el.value = '';
      });
      if (d && d.skills) renderSkills(d.skills);
    };
  }

  async function loadSkills(){
    if (IS_FLOAT) return;
    try {
      var r = await fetch('/api/skills');
      var d = await r.json();
      if (d && Array.isArray(d.skills)) renderSkills(d.skills, d.single_approval);
    } catch(e){}
  }

  // ---------------------------------------------------------------- إعدادات 3.9
  function syncToggles(){
    if (IS_FLOAT) return;
    var se = $('optSoundEvents');
    if (se && S && S.cfg) se.checked = S.cfg.sound_events === true;
    var ss = $('optSkillSingle');
    if (ss && S && S.cfg) ss.checked = S.cfg.skill_single_approval === true;
  }

  function injectSettingsCard(){
    if (IS_FLOAT) return;
    var settingsTab = $('tab-settings');
    if (!settingsTab || $('dd39Card')) return;
    var card = ce('div', 'card');
    card.id = 'dd39Card';
    card.appendChild(ce('h3', '', 'الأسلوب والمهارات والواجهة الحيّة'));
    var wrap = ce('label', 'dd36-toggle');
    wrap.appendChild(ce('span', '', 'أصوات أحداث خفيفة (تنبيه الموافقة والإنجاز — متوقفة افتراضيًا)'));
    var inp = ce('input');
    inp.type = 'checkbox';
    inp.id = 'optSoundEvents';
    wrap.appendChild(inp);
    card.appendChild(wrap);
    inp.addEventListener('change', function(){
      var v = !!inp.checked;
      if (S && S.cfg) S.cfg.sound_events = v;
      fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({sound_events: v})}).catch(function(){});
      if (v) playSound('done');
    });
    var row = ce('div', 'actionsRow');
    var b1 = ce('button', 'small', 'صفحة «ما تعلّمه عن أسلوبك»');
    b1.type = 'button';
    b1.onclick = function(){ window.switchTab('style'); };
    var b2 = ce('button', 'small', 'صفحة «المهارات»');
    b2.type = 'button';
    b2.onclick = function(){ window.switchTab('skills'); };
    row.appendChild(b1);
    row.appendChild(b2);
    card.appendChild(row);
    card.appendChild(ce('div', 'hint', 'الواجهة الحيّة: الشخصية تتنفّس وتتمايل بهدوء وتغمض عينيها بين فترة وأخرى، وخلفية التطبيق تتغيّر بلطف حسب وقت اليوم (نهار/مساء/ليل)، والانتقال بين الأقسام ناعم — كل الحركات transform/opacity فقط وتُحترم إعداد تقليل الحركة في ويندوز.'));
    var saveBtn = $('saveCfg');
    var anchor = saveBtn && saveBtn.closest ? saveBtn.closest('.card') : null;
    if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(card, anchor);
    else settingsTab.appendChild(card);
    syncToggles();
  }

  // ---------------------------------------------------------------- أمر «/مهارة»
  function openSkillCommand(){
    var box = $('box');
    if (!box) return;
    box.value = '/مهارة ';
    try { box.focus(); } catch(e){}
    if (typeof window.toast === 'function') window.toast('اكتب اسم المهارة بعد /مهارة وأرسل — أو اتركه فاضيًا لفتح صفحة المهارات.');
  }
  window.DD39OpenSkill = openSkillCommand;

  // ---------------------------------------------------------------- إظهار/إخفاء الشخصية العائمة
  function applyFloatVisibility(visible){
    try {
      if (!doc.body) return;
      if (visible) doc.body.classList.remove('dd39-float-hidden');
      else doc.body.classList.add('dd39-float-hidden');
    } catch(e){}
  }
  function handleFloatEvent(ev){
    if (ev && ev.type === 'float_visibility') applyFloatVisibility(ev.visible !== false);
  }
  if (IS_FLOAT && typeof window.fetch === 'function' && !window.fetch.__dd39FloatHooked) {
    var origFloatFetch = window.fetch;
    var wrappedFloatFetch = function(input, init){
      var p = origFloatFetch.apply(this, arguments);
      try {
        var url = typeof input === 'string' ? input : ((input && input.url) || '');
        if (url.indexOf('/api/poll') !== -1) {
          p = p.then(function(res){
            try {
              res.clone().json().then(function(d){
                ((d && d.events) || []).forEach(handleFloatEvent);
              }).catch(function(){});
            } catch(e){}
            return res;
          });
        }
      } catch(e){}
      return p;
    };
    wrappedFloatFetch.__dd39FloatHooked = true;
    window.fetch = wrappedFloatFetch;
  }

  if (!IS_FLOAT && typeof window.post === 'function' && !window.post.__dd39Hooked) {
    var origPost = window.post;
    var wrappedPost = async function(path, body){
      if (path === '/api/chat' && body && typeof body.text === 'string') {
        var m = body.text.trim().match(/^\/مهارة(?:\s+([\s\S]+))?$/);
        if (m) {
          var name = (m[1] || '').trim();
          if (!name) {
            try { window.switchTab('skills'); } catch(e){}
            return {reply: '', pending: [], expression: 'happy', tools: [], activity: [],
                    error: 'اختر مهارة من صفحة «المهارات» أو اكتب: /مهارة اسم المهارة'};
          }
          var res = await origPost('/api/skills', {action: 'run', name: name});
          if (res && res.error) {
            return {reply: '', pending: [], expression: 'sad', tools: [], activity: [], error: res.error};
          }
          return {reply: '', pending: (res && res.pending) || [],
                  expression: (res && res.expression) || 'thinking', tools: [],
                  activity: (res && res.activity) || []};
        }
      }
      return origPost(path, body);
    };
    wrappedPost.__dd39Hooked = true;
    window.post = wrappedPost;
  }

  // ---------------------------------------------------------------- ربط الأحداث والصفحات
  function hookMain(){
    if (IS_FLOAT) return;
    var origSwitch = window.switchTab;
    if (typeof origSwitch === 'function' && !origSwitch.__dd39Hooked) {
      var wSwitch = function(tab){
        var res = origSwitch.apply(this, arguments);
        if (motionOk()) {
          var sec = $('tab-' + tab);
          if (sec) {
            sec.classList.remove('dd39-in');
            try { void sec.offsetWidth; } catch(e){}
            sec.classList.add('dd39-in');
          }
        }
        if (tab === 'style') loadStyle();
        if (tab === 'skills') loadSkills();
        return res;
      };
      wSwitch.__dd39Hooked = true;
      window.switchTab = wSwitch;
    }
    var origHandle = window.handleEvent;
    if (typeof origHandle === 'function' && !origHandle.__dd39Hooked) {
      var wHandle = function(ev){
        try {
          if (ev && ev.type === 'approval_needed') playSound('approval');
          else if (ev && ev.type === 'live_state') {
            if (ev.state === 'done') playSound('done');
            else if (ev.state === 'error') playSound('error');
          }
        } catch(e){}
        if (typeof origHandle === 'function') return origHandle.apply(this, arguments);
      };
      wHandle.__dd39Hooked = true;
      window.handleEvent = wHandle;
    }
    var origApply = window.applyReply;
    if (typeof origApply === 'function' && !origApply.__dd39Hooked) {
      var wApply = function(d){
        var res = origApply.apply(this, arguments);
        try {
          d = d || {};
          if (d.pending && d.pending.length) playSound('approval');
          else if (d.error && !d.reply) playSound('error');
          else if (d.reply) playSound('done');
        } catch(e){}
        return res;
      };
      wApply.__dd39Hooked = true;
      window.applyReply = wApply;
    }
    var origLoad = window.loadState;
    if (typeof origLoad === 'function' && !origLoad.__dd39Hooked) {
      var wLoad = async function(){
        var r = await origLoad.apply(this, arguments);
        try {
          buildStylePage();
          buildSkillsPage();
          injectSettingsCard();
          syncToggles();
        } catch(e){}
        return r;
      };
      wLoad.__dd39Hooked = true;
      window.loadState = wLoad;
    }
    try {
      var aboutEl = $('aboutText');
      if (aboutEl) aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 3.9');
    } catch(e){}
  }

  // ---------------------------------------------------------------- الإقلاع
  function boot39(){
    buildDaypart();
    updateDaypart();
    if (IS_FLOAT) {
      // تبدأ مخفية لين ترسل النافذة الرئيسية أمر الظهور (لما تصغر/تروح للشريط/يُفتح برنامج ثاني)
      applyFloatVisibility(false);
    }
    scheduleBlink();
    try { setInterval(updateDaypart, 300000); } catch(e){}
    if (!IS_FLOAT) {
      buildStylePage();
      buildSkillsPage();
      injectSettingsCard();
      hookMain();
      syncToggles();
    }
  }

  window.DD39 = {
    version: '3.9.0',
    daypart: dayPartNow,
    openSkill: openSkillCommand,
    playSound: playSound,
    prefersReducedMotion: function(){ return reduce; }
  };

  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot39);
  else boot39();
})();
