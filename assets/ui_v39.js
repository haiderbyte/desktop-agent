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

      /* شاشة الترحيب (أول تشغيل) */
      '.dd39-onb{position:fixed;inset:0;z-index:90;display:flex;align-items:center;justify-content:center;padding:22px;overflow:auto;background:radial-gradient(1200px 720px at 82% -12%,rgba(90,215,166,.18),transparent 62%),linear-gradient(180deg,#07130e,#0a1c14 55%,#07130e)}',
      '.dd39-onb.hidden{display:none!important}',
      '.dd39-onbCard{width:min(880px,96%);background:linear-gradient(180deg,var(--panel),#081812);border:1px solid var(--line);border-radius:20px;padding:22px 24px 18px;box-shadow:0 22px 70px rgba(0,0,0,.48);position:relative;overflow:hidden}',
      '.dd39-onbCard::before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(520px 240px at 88% 0%,rgba(90,215,166,.10),transparent 70%)}',
      '.dd39-onbSkip{position:absolute;top:14px;left:14px;padding:6px 12px;font-size:12px;border-radius:99px;z-index:2}',
      '.dd39-onbDots{display:flex;gap:7px;justify-content:center;margin:2px 0 14px;position:relative;z-index:1}',
      '.dd39-onbDot{width:7px;height:7px;border-radius:99px;background:var(--line);transition:transform .25s ease,width .25s ease,background .25s ease}',
      '.dd39-onbDot.on{background:var(--accent);width:24px;transform:translateY(-.5px)}',
      '.dd39-onbBody{position:relative;z-index:1;min-height:330px}',
      '.dd39-onbTitle{font-size:21px;font-weight:700;margin-bottom:6px;color:var(--ink)}',
      '.dd39-onbLead{font-size:13.5px;line-height:1.85;color:var(--muted);margin:0 0 14px;max-width:62ch}',
      '.dd39-onbSplit{display:grid;grid-template-columns:230px 1fr;gap:22px;align-items:center}',
      '@media (max-width:760px){.dd39-onbSplit{grid-template-columns:1fr}}',
      '.dd39-onbStage{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;min-height:250px}',
      '.dd39-onbBubble{position:relative;background:var(--panel2);border:1px solid var(--accent);color:var(--ink);border-radius:14px;padding:9px 12px;font-size:12.5px;line-height:1.65;text-align:center;max-width:210px;box-shadow:0 8px 22px rgba(0,0,0,.22)}',
      '.dd39-onbBubble::after{content:"";position:absolute;bottom:-7px;left:50%;transform:translateX(-50%) rotate(45deg);width:12px;height:12px;background:var(--panel2);border-right:1px solid var(--accent);border-bottom:1px solid var(--accent)}',
      '.dd39-onbCharWrap{position:relative;width:190px;height:190px;display:flex;align-items:center;justify-content:center;border-radius:22px;background:radial-gradient(circle at 50% 68%,rgba(90,215,166,.16),transparent 68%),#0a1b13;border:1px solid var(--line);overflow:visible}',
      '.dd39-onbChar{width:100%;height:100%;object-fit:contain;border-radius:22px;transform-origin:center bottom;animation:dd39OnbFloat 5.2s ease-in-out infinite}',
      '@keyframes dd39OnbFloat{0%,100%{transform:translateY(0) rotate(0deg) scale(1)}30%{transform:translateY(-4px) rotate(-.8deg) scale(1.012)}62%{transform:translateY(2px) rotate(.7deg) scale(1.006)}}',
      '.dd39-onbWand{position:absolute;left:-14px;top:-8px;width:78px;height:78px;transform-origin:70% 78%;animation:dd39OnbWand 3.4s ease-in-out infinite;filter:drop-shadow(0 3px 8px rgba(0,0,0,.4))}',
      '@keyframes dd39OnbWand{0%,100%{transform:rotate(-8deg) translateY(0);opacity:.95}45%{transform:rotate(8deg) translateY(-3px);opacity:1}70%{transform:rotate(2deg) translateY(-1px);opacity:.92}}',
      '.dd39-onbSide{display:flex;flex-direction:column;gap:4px;min-width:0}',
      '.dd39-onbBadge{display:inline-flex;align-self:flex-start;margin-top:10px;font-size:11.5px;color:var(--accent);border:1px solid var(--line);background:var(--panel2);border-radius:99px;padding:4px 11px;line-height:1.6}',
      '.dd39-onbHint{font-size:12px;color:var(--muted);line-height:1.7;margin-top:7px}',
      '.dd39-onbHint a{color:var(--accent);text-decoration:underline;text-underline-offset:2px}',
      '.dd39-onbFeats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}',
      '@media (max-width:760px){.dd39-onbFeats{grid-template-columns:repeat(2,1fr)}}',
      '.dd39-onbFeat{font-size:12.5px;padding:8px 6px;border-radius:11px;text-align:center;background:var(--panel2);white-space:normal}',
      '.dd39-onbFeat.on{border-color:var(--accent);color:var(--accent);background:rgba(90,215,166,.08)}',
      '.dd39-onbFeatDesc{margin-top:10px;font-size:13px;line-height:1.85;color:var(--ink);background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;min-height:62px}',
      '.dd39-onbProvs{display:grid;grid-template-columns:repeat(2,1fr);gap:9px}',
      '@media (max-width:760px){.dd39-onbProvs{grid-template-columns:1fr}}',
      '.dd39-onbProv{display:flex;flex-direction:column;align-items:flex-start;gap:3px;text-align:right;padding:10px 11px;border-radius:12px;background:var(--panel2);white-space:normal}',
      '.dd39-onbProv strong{font-size:13px;font-weight:700}',
      '.dd39-onbProv span{font-size:11.5px;color:var(--muted)}',
      '.dd39-onbProv.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}',
      '.dd39-onbProv.on span{color:var(--accent)}',
      '.dd39-onbProvFields{margin-top:9px}',
      '.dd39-onbCheckRow{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:10px}',
      '.dd39-onbMsg{font-size:12px;line-height:1.6}',
      '.dd39-onbMsg.ok{color:var(--accent)}',
      '.dd39-onbMsg.bad{color:var(--danger)}',
      '.dd39-onb input[type="checkbox"]{width:auto;accent-color:var(--accent)}',
      '.dd39-onbCheckItem{display:flex;align-items:center;gap:9px;background:var(--panel2);border:1px solid var(--line);border-radius:11px;padding:8px 11px;margin:7px 0;font-size:12.5px;color:var(--ink);cursor:pointer}',
      '.dd39-onbCheckItem span{line-height:1.6}',
      '.dd39-onbDoneList{display:flex;flex-direction:column;gap:7px;margin-bottom:10px}',
      '.dd39-onbDoneList>div{display:flex;justify-content:space-between;gap:10px;background:var(--panel2);border:1px solid var(--line);border-radius:11px;padding:8px 11px;font-size:12.5px}',
      '.dd39-onbDoneList span{color:var(--muted)}',
      '.dd39-onbNav{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:14px;position:relative;z-index:1}',
      '.dd39-onbNav button{padding:9px 22px;border-radius:11px;font-size:13.5px}',
      '@keyframes dd39OnbIn{from{opacity:0;transform:translateY(10px) scale(.985)}to{opacity:1;transform:none}}',
      '.dd39-onbCard{animation:dd39OnbIn .34s cubic-bezier(.16,1,.3,1)}',
      '@media (prefers-reduced-motion: reduce){',
      '  .dd37-frame:not(.speaking):not(.typing):not(.nod),.dd37-frame.dd39-blink,.tab.dd39-in{animation:none!important}',
      '  #dd39Daypart .dd39-dp{transition:none!important}',
      '  #floatApp{transition:none!important}',
      '  .dd39-onbCard,.dd39-onbChar,.dd39-onbWand{animation:none!important}',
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
          maybeShowOnboarding();
        } catch(e){}
        return r;
      };
      wLoad.__dd39Hooked = true;
      window.loadState = wLoad;
    }
    try {
      var aboutEl = $('aboutText');
      if (aboutEl) aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 4.2');
    } catch(e){}
  }


  // ---------------------------------------------------------------- شاشة الترحيب (أول تشغيل)
  var ONB_WORKER_URL = 'https://dazai-chat.dzarix34.workers.dev';
  var ONB_FEATURES = [
    {name: 'الشخصية', desc: 'شخصية دزاي الحيّة تتنفّس وتتحرك وتعبّر مع الصوت، وتعيش على سطح المكتب.', bubble: 'أستطيع أن أكون شخصية حيّة ترافقك على سطح المكتب'},
    {name: 'الأدوات', desc: 'ينفّذ أوامر النظام، يفتح البرامج، يرتّب الملفات، ويتحكم بالفأرة ولوحة المفاتيح.', bubble: 'أستطيع أن أنفّذ أوامرك وأرتب ملفاتك وأفتح برامجك'},
    {name: 'الذكاء', desc: 'يتصل بـCloudflare Worker أو Cloudflare مباشر أو Gemini وGroq، ويشتغل بذكاء عربي.', bubble: 'أستطيع أن أفكر وأجيب على أسئلتك وأساعدك في أي مهمة'},
    {name: 'الرسم', desc: 'يرسم على الشاشة أشكالًا وحركات ناعمة بأوامر عربية.', bubble: 'أستطيع أن أرسم لك على الشاشة'},
    {name: 'الربط', desc: 'يتصل بتطبيقاتك مثل Gmail وGitHub وCloudflare عبر بطاقات ربط بسيطة.', bubble: 'أستطيع أن أتصل بتطبيقاتك وأنجز مهامك فيها'},
    {name: 'الصوت', desc: 'يسمعك ويجاوبك صوتيًا، ويقرأ الشاشة ويشرح لك الأخطاء.', bubble: 'أستطيع أن أسمعك وأكلّمك صوتيًا'},
    {name: 'الذاكرة والمهارات', desc: 'يتعلّم أسلوبك ويفهمك من أول مرة، ويحفظ المهارات ويعيد تشغيلها.', bubble: 'أستطيع أن أتعلّم أسلوبك وأحفظ مهاراتك وأشغّلها لك'},
    {name: 'الألعاب', desc: 'ألعاب خفيفة داخل التطبيق وقت ما تمل.', bubble: 'أستطيع أن ألعب معك ألعاب خفيفة'}
  ];
  var ONB_PROVIDERS = [
    {id: 'worker', name: 'Cloudflare Worker', desc: 'رابط جاهز بدون مفتاح'},
    {id: 'cloudflare', name: 'Cloudflare مباشر', desc: 'معرّف حساب ورمز API'},
    {id: 'gemini', name: 'Google Gemini', desc: 'مفتاح مجاني من Google'},
    {id: 'groq', name: 'Groq', desc: 'مفتاح مجاني من Groq'}
  ];
  var onbState = {open: false, step: 0, provider: 'worker', feat: 0, name: null, vals: {}};

  function onbEl(id){ return doc.getElementById(id); }
  function onbEsc(s){
    return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }
  function onbProvName(id){
    for (var i = 0; i < ONB_PROVIDERS.length; i++) if (ONB_PROVIDERS[i].id === id) return ONB_PROVIDERS[i].name;
    return id;
  }
  function onbCharStage(bubble){
    return '<div class="dd39-onbStage">'
      + '<div class="dd39-onbBubble" id="onbBubble">' + onbEsc(bubble) + '</div>'
      + '<div class="dd39-onbCharWrap">'
      + '<img class="dd39-onbChar" src="/assets/mascot_happy.jpg" alt="دزاي">'
      + '<svg class="dd39-onbWand" viewBox="0 0 64 64" aria-hidden="true">'
      + '<line x1="10" y1="54" x2="44" y2="20" stroke="#e8f3ec" stroke-width="4" stroke-linecap="round"/>'
      + '<path d="M44 20l5-5" stroke="#5ad7a6" stroke-width="6" stroke-linecap="round"/>'
      + '<circle cx="52" cy="12" r="3" fill="#5ad7a6"/>'
      + '<circle cx="40" cy="10" r="2" fill="#a8f0d4"/>'
      + '<circle cx="57" cy="27" r="2" fill="#a8f0d4"/>'
      + '</svg></div></div>';
  }
  function onbGetVal(id, fallback){
    var el = onbEl(id);
    if (el) return el.value;
    return onbState.vals[id] != null ? onbState.vals[id] : fallback;
  }
  function onbCaptureProv(){
    ['onbWorkerUrl', 'onbCfAccount', 'onbCfKey', 'onbKey'].forEach(function(id){
      var el = onbEl(id);
      if (el) onbState.vals[id] = el.value;
    });
  }
  function onbProvFieldsHtml(){
    var p = onbState.provider;
    var v = onbState.vals || {};
    if (p === 'worker') {
      var url = v.onbWorkerUrl != null ? v.onbWorkerUrl : ONB_WORKER_URL;
      return '<label for="onbWorkerUrl">رابط الـWorker</label>'
        + '<input id="onbWorkerUrl" dir="ltr" value="' + onbEsc(url) + '" placeholder="' + ONB_WORKER_URL + '">'
        + '<div class="dd39-onbHint">رابط جاهز بدون مفتاح — جاهز من أول تشغيل.</div>';
    }
    if (p === 'cloudflare') {
      return '<label for="onbCfAccount">معرّف الحساب (Account ID)</label>'
        + '<input id="onbCfAccount" dir="ltr" value="' + onbEsc(v.onbCfAccount || '') + '" placeholder="Account ID">'
        + '<label for="onbCfKey">رمز API</label>'
        + '<input id="onbCfKey" type="password" dir="ltr" value="' + onbEsc(v.onbCfKey || '') + '" placeholder="API Token">'
        + '<div class="dd39-onbHint"><a href="https://dash.cloudflare.com/profile/api-tokens" target="_blank" rel="noopener">جيب رمز Cloudflare</a> — يحتاج صلاحية Workers AI.</div>';
    }
    if (p === 'gemini') {
      return '<label for="onbKey">مفتاح Google Gemini</label>'
        + '<input id="onbKey" type="password" dir="ltr" value="' + onbEsc(v.onbKey || '') + '" placeholder="AIza...">'
        + '<div class="dd39-onbHint"><a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">جيب مفتاح Gemini المجاني</a> — يحتاج حساب Google.</div>';
    }
    return '<label for="onbKey">مفتاح Groq</label>'
      + '<input id="onbKey" type="password" dir="ltr" value="' + onbEsc(v.onbKey || '') + '" placeholder="gsk_...">'
      + '<div class="dd39-onbHint"><a href="https://console.groq.com/keys" target="_blank" rel="noopener">جيب مفتاح Groq المجاني</a> — يحتاج حساب Groq.</div>';
  }
  function onbProviderPayload(){
    var p = onbState.provider;
    var out = {provider: p, default_provider: p};
    if (p === 'worker') {
      var url = onbGetVal('onbWorkerUrl', ONB_WORKER_URL).trim() || ONB_WORKER_URL;
      out.worker = {url: url};
    } else if (p === 'cloudflare') {
      out.cloudflare = {account_id: onbGetVal('onbCfAccount', '').trim()};
      var k = onbGetVal('onbCfKey', '').trim();
      if (k) out.keys = {cloudflare: k};
    } else if (p === 'gemini') {
      var k2 = onbGetVal('onbKey', '').trim();
      if (k2) out.keys = {gemini: k2};
    } else if (p === 'groq') {
      var k3 = onbGetVal('onbKey', '').trim();
      if (k3) out.keys = {groq: k3};
    }
    return out;
  }
  async function onbCheckConnection(){
    var btn = onbEl('onbCheck');
    var msg = onbEl('onbCheckMsg');
    if (btn) btn.disabled = true;
    if (msg) { msg.textContent = 'جاري الفحص...'; msg.className = 'dd39-onbMsg'; }
    onbCaptureProv();
    try {
      await window.post('/api/config', onbProviderPayload());
      var res = await window.post('/api/provider_status', {provider: onbState.provider});
      var ok = !!(res && res.status === 'connected');
      if (msg) {
        msg.textContent = (res && res.message) ? res.message : (ok ? 'متصل وجاهز.' : 'ما قدر يتحقق — راجع الإعدادات.');
        msg.className = 'dd39-onbMsg ' + (ok ? 'ok' : 'bad');
      }
    } catch(e) {
      if (msg) { msg.textContent = 'ما قدرت أفحص الاتصال الآن.'; msg.className = 'dd39-onbMsg bad'; }
    }
    if (btn) btn.disabled = false;
  }
  function buildOnb(){
    if (onbEl('onbOverlay') || !doc.body) return;
    var o = ce('div', 'dd39-onb hidden');
    o.id = 'onbOverlay';
    o.setAttribute('dir', 'rtl');
    o.setAttribute('role', 'dialog');
    o.setAttribute('aria-modal', 'true');
    o.innerHTML = '<div class="dd39-onbCard">'
      + '<button type="button" id="onbSkip" class="dd39-onbSkip ghost">تخطي</button>'
      + '<div class="dd39-onbDots" id="onbDots"></div>'
      + '<div class="dd39-onbBody" id="onbBody"></div>'
      + '<div class="dd39-onbNav">'
      + '<button type="button" id="onbBack" class="ghost">السابق</button>'
      + '<button type="button" id="onbNext" class="pri">التالي</button>'
      + '</div></div>';
    doc.body.appendChild(o);
    onbEl('onbSkip').onclick = function(){ finishOnboarding(true); };
    onbEl('onbBack').onclick = function(){
      if (onbState.step > 0) { onbState.step -= 1; renderOnb(); }
    };
    onbEl('onbNext').onclick = onbNext;
  }
  function renderOnb(){
    var o = onbEl('onbOverlay');
    if (!o) return;
    var step = onbState.step;
    var bubbles = [
      'أهلًا! أنا دزاي، مساعدك على سطح المكتب',
      'أستطيع أن أفعل كذا',
      'أستطيع أن أكون جاهزًا من أول تشغيل',
      'أستطيع أن أشتغل بذكاء وأحترم خصوصيتك',
      'أستطيع أن نبدأ الآن'
    ];
    var dots = '';
    for (var d = 0; d < 5; d++) dots += '<span class="dd39-onbDot' + (d === step ? ' on' : '') + '"></span>';
    onbEl('onbDots').innerHTML = dots;

    var body = '';
    if (step === 0) {
      var savedName = onbState.name != null ? onbState.name : ((window.S && (window.S.name || (window.S.cfg && window.S.cfg.memory_name))) || '');
      body = '<div class="dd39-onbTitle">أهلًا بك في DazaiDesktop</div>'
        + '<p class="dd39-onbLead">مساعد سطح مكتب عربي خفيف يتكلم ويفهم وينفّذ أوامرك على ويندوز — وأنت تتحكم بكل خطوة.</p>'
        + '<div class="dd39-onbSplit">' + onbCharStage(bubbles[0])
        + '<div class="dd39-onbSide"><label for="onbName">وش اسمك؟</label>'
        + '<input id="onbName" maxlength="40" placeholder="اكتب اسمك" value="' + onbEsc(savedName) + '">'
        + '<div class="dd39-onbHint">تقدر تغيّره وقت ما تبغى من الإعدادات.</div>'
        + '<div class="dd39-onbBadge">خلّنا نجهّز كل شي بخطوات قصيرة.</div></div></div>';
    } else if (step === 1) {
      var feats = '';
      ONB_FEATURES.forEach(function(f, i){
        feats += '<button type="button" class="dd39-onbFeat' + (i === onbState.feat ? ' on' : '') + '" data-feat="' + i + '">' + f.name + '</button>';
      });
      body = '<div class="dd39-onbTitle">وش يقدر يسوي؟</div>'
        + '<div class="dd39-onbSplit">' + onbCharStage(ONB_FEATURES[onbState.feat].bubble)
        + '<div class="dd39-onbSide"><div class="dd39-onbFeats">' + feats + '</div>'
        + '<div class="dd39-onbFeatDesc" id="onbFeatDesc">' + ONB_FEATURES[onbState.feat].desc + '</div></div></div>';
    } else if (step === 2) {
      var provs = '';
      ONB_PROVIDERS.forEach(function(p){
        provs += '<button type="button" class="dd39-onbProv' + (p.id === onbState.provider ? ' on' : '') + '" data-prov="' + p.id + '">'
          + '<strong>' + p.name + '</strong><span>' + p.desc + '</span></button>';
      });
      body = '<div class="dd39-onbTitle">اختر مزوّد الذكاء</div>'
        + '<div class="dd39-onbSplit">' + onbCharStage(bubbles[2])
        + '<div class="dd39-onbSide"><div class="dd39-onbProvs">' + provs + '</div>'
        + '<div id="onbProvFields" class="dd39-onbProvFields">' + onbProvFieldsHtml() + '</div>'
        + '<div class="dd39-onbCheckRow"><button type="button" id="onbCheck">فحص الاتصال</button>'
        + '<span id="onbCheckMsg" class="dd39-onbMsg"></span></div>'
        + '<div class="dd39-onbHint">تقدر تغيّر المزوّد لاحقًا من الإعدادات.</div></div></div>';
    } else if (step === 3) {
      var cf = (window.S && window.S.cfg) || {};
      function item(id, key, def, label){
        var on = cf[key] === undefined ? def : !!cf[key];
        return '<label class="dd39-onbCheckItem"><input type="checkbox" id="' + id + '"' + (on ? ' checked' : '') + '><span>' + label + '</span></label>';
      }
      body = '<div class="dd39-onbTitle">الصلاحيات والإعدادات الافتراضية</div>'
        + '<div class="dd39-onbSplit">' + onbCharStage(bubbles[3])
        + '<div class="dd39-onbSide">'
        + item('onbSetMouse', 'allow_mouse', true, 'التحكم بالفأرة ولوحة المفاتيح')
        + item('onbSetPersona', 'persona', true, 'إظهار شخصية دزاي')
        + item('onbSetWake', 'wake_word', true, 'الاستماع لكلمة التنبيه الصوتية')
        + item('onbSetDownloads', 'downloads_watch', true, 'مراقبة مجلد التنزيلات واقتراح الترتيب')
        + item('onbSetProactive', 'proactive', false, 'اقتراحات ذكية أثناء العمل')
        + item('onbSetSound', 'sound_events', false, 'أصوات الأحداث الخفيفة')
        + '<div class="dd39-onbHint">كل أمر ينفّذه دزاي يحتاج موافقتك قبل التنفيذ، وكل بياناتك محفوظة عندك على جهازك.</div>'
        + '</div></div>';
    } else {
      var nm = onbState.name != null ? onbState.name : ((window.S && window.S.name) || '');
      body = '<div class="dd39-onbTitle">كل شيء جاهز</div>'
        + '<div class="dd39-onbSplit">' + onbCharStage(bubbles[4])
        + '<div class="dd39-onbSide"><div class="dd39-onbDoneList">'
        + '<div><span>الاسم</span><strong>' + onbEsc((nm || '').trim() || 'بدون اسم') + '</strong></div>'
        + '<div><span>المزوّد</span><strong>' + onbEsc(onbProvName(onbState.provider)) + '</strong></div>'
        + '<div><span>الخصوصية</span><strong>كل شي محفوظ عندك على جهازك</strong></div>'
        + '</div><p class="dd39-onbLead">تقدر تغيّر أي إعداد وقت ما تبغى من صفحة الإعدادات، وتطلب مني أي مهمة بأي وقت.</p></div></div>';
    }
    onbEl('onbBody').innerHTML = body;

    var back = onbEl('onbBack');
    var next = onbEl('onbNext');
    if (back) back.style.visibility = step === 0 ? 'hidden' : 'visible';
    if (next) next.textContent = step === 4 ? 'ابدأ' : 'التالي';

    if (step === 1) {
      o.querySelectorAll('[data-feat]').forEach(function(btn){
        btn.onclick = function(){
          var i = parseInt(btn.getAttribute('data-feat'), 10) || 0;
          onbState.feat = i;
          var bub = onbEl('onbBubble');
          if (bub) bub.textContent = ONB_FEATURES[i].bubble;
          var desc = onbEl('onbFeatDesc');
          if (desc) desc.textContent = ONB_FEATURES[i].desc;
          o.querySelectorAll('[data-feat]').forEach(function(b){ b.classList.toggle('on', b === btn); });
        };
      });
    } else if (step === 2) {
      o.querySelectorAll('[data-prov]').forEach(function(btn){
        btn.onclick = function(){
          onbCaptureProv();
          onbState.provider = btn.getAttribute('data-prov');
          renderOnb();
        };
      });
      var chk = onbEl('onbCheck');
      if (chk) chk.onclick = onbCheckConnection;
    }
  }
  async function onbNext(){
    var step = onbState.step;
    if (step === 0) {
      var nameEl = onbEl('onbName');
      if (nameEl) onbState.name = nameEl.value;
      onbState.step = 1;
      renderOnb();
    } else if (step === 1) {
      onbState.step = 2;
      renderOnb();
    } else if (step === 2) {
      onbCaptureProv();
      try { await window.post('/api/config', onbProviderPayload()); } catch(e){}
      onbState.step = 3;
      renderOnb();
    } else if (step === 3) {
      onbState.step = 4;
      renderOnb();
    } else {
      await finishOnboarding(false);
    }
  }
  async function finishOnboarding(skipped){
    var state = window.S || S;
    var name = onbState.name != null ? onbState.name : '';
    var flags = {
      allow_mouse: true, persona: true, wake_word: true, downloads_watch: true,
      proactive: false, sound_events: false
    };
    if (!skipped) {
      if (name && String(name).trim()) {
        try { await window.post('/api/memory', {action: 'name', name: String(name).trim()}); } catch(e){}
      }
      var ids = {allow_mouse: 'onbSetMouse', persona: 'onbSetPersona', wake_word: 'onbSetWake',
                 downloads_watch: 'onbSetDownloads', proactive: 'onbSetProactive', sound_events: 'onbSetSound'};
      Object.keys(ids).forEach(function(k){
        var el = onbEl(ids[k]);
        flags[k] = el ? !!el.checked : !!(state && state.cfg && state.cfg[k]);
      });
      var payload = onbProviderPayload();
      payload.onboarding_done = true;
      Object.keys(flags).forEach(function(k){ payload[k] = flags[k]; });
      try { await window.post('/api/config', payload); } catch(e){}
      if (state && state.cfg) {
        Object.keys(flags).forEach(function(k){ state.cfg[k] = flags[k]; });
        state.cfg.provider = onbState.provider;
        state.cfg.default_provider = onbState.provider;
        state.provider = onbState.provider;
        if (name && String(name).trim()) state.name = String(name).trim();
      }
    } else {
      try { await window.post('/api/config', {onboarding_done: true}); } catch(e){}
    }
    if (state && state.cfg) state.cfg.onboarding_done = true;
    onbState.open = false;
    var o = onbEl('onbOverlay');
    if (o) o.classList.add('hidden');
    try { if (typeof window.setupPersona === 'function') window.setupPersona(); } catch(e){}
    try { if (typeof window.fillSettings === 'function') window.fillSettings(); } catch(e){}
    try { if (typeof window.renderProviders === 'function') window.renderProviders(); } catch(e){}
    try { if (typeof window.loadModels === 'function') window.loadModels(false); } catch(e){}
    try { var box = $('box'); if (box) box.focus(); } catch(e){}
    try { if (!skipped && typeof window.toast === 'function') window.toast('أهلًا بك! دزاي جاهز لأي طلب.'); } catch(e){}
  }
  function showOnboarding(){
    if (onbState.open || IS_FLOAT) return;
    buildOnb();
    onbState.open = true;
    onbState.step = 0;
    var o = onbEl('onbOverlay');
    if (o) o.classList.remove('hidden');
    renderOnb();
  }
  function maybeShowOnboarding(){
    var state = window.S || S;
    if (!state || !state.cfg || state.locked) return;
    if (state.cfg.onboarding_done === true) return;
    showOnboarding();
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
      setTimeout(maybeShowOnboarding, 350);
    }
  }

  window.DD39 = {
    version: '4.2.0',
    daypart: dayPartNow,
    openSkill: openSkillCommand,
    playSound: playSound,
    showOnboarding: showOnboarding,
    prefersReducedMotion: function(){ return reduce; }
  };

  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot39);
  else boot39();
})();
