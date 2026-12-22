/* DazaiDesktop 3.7 — الشخصية الحيّة: حركة رأس خفيفة مع الكلام، تنفّس، فتح/إغلاق فم
   متزامن مع الصوت، تضييق عينين وقت الفرح، حركة «يكتب» أثناء التوليد، ونَودّة خفيفة
   لما يخلص دور المستخدم. تعمل في الصفحة الرئيسية وفي الشخصية العائمة (/float)
   بدون تعديل ui.html. الحركات كلها transform/opacity فقط وتُحترم prefers-reduced-motion.
   3.8: إحداثيات فم وعينين لكل ملمح من الملامح الثلاثة الجديدة (يفكر/مندهش/يضحك)
   وتحضير الصور مسبقًا لتبديل فوري بلا وميض. */
(function(){
  'use strict';

  var IS_FLOAT = !!window.__DAZAI_FLOAT__;
  var doc = document;
  var VERSION = '3.7.0';

  var reduce = false;
  try {
    reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  } catch(e){}

  var st = {
    speaking: false,
    boundarySeen: false,
    fallbackT: null,
    fallbackEndT: null,
    safetyT: null,
    typing: false,
    typingIdleT: null,
    cadenceT: null,
    nodT: null,
    speakSeq: 0,
    audioEndT: null
  };

  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function $(id){ return doc.getElementById(id); }
  function frameId(){ return IS_FLOAT ? 'floatFrame' : 'mascotFrame'; }
  function frameEl(){ return $(frameId()); }
  function imgEl(){ return $(IS_FLOAT ? 'floatChar' : 'mascot'); }
  function mouthEl(){
    var f = frameEl();
    return f ? f.querySelector('.dd37-mouth') : null;
  }

  // ---------------------------------------------------------------- أنماط الحركة
  (function injectStyle(){
    var style = doc.createElement('style');
    style.id = 'dd37Style';
    style.textContent = [
      '.dd37-frame{position:relative;display:inline-flex;align-items:center;justify-content:center;line-height:0;transform-origin:50% 84%;will-change:transform}',
      '.mascotWrap .dd37-frame{width:auto;height:auto;max-width:100%;max-height:100%}',
      '.mascotWrap .dd37-frame>img{width:auto;height:auto;max-width:100%;max-height:126px;object-fit:contain;display:block}',
      '#floatStage .dd37-frame{width:96px;height:96px}',
      '#floatStage .dd37-frame>img{width:96px;height:96px;object-fit:cover;display:block}',
      '.dd37-frame[data-face="face"]{--m-x:52%;--m-y:61%;--m-w:11%;--m-h:3.7%;--e-lx:33%;--e-rx:62%;--e-y:39.5%;--e-w:8.5%}',
      '.dd37-frame[data-face="wide"]{--m-x:82%;--m-y:79.5%;--m-w:5%;--m-h:1.8%;--e-lx:79.2%;--e-rx:84%;--e-y:70.5%;--e-w:2.6%}',
      '.dd37-frame[data-face="think"]{--m-x:49%;--m-y:58.5%;--m-w:9%;--m-h:3.2%;--e-lx:27.5%;--e-rx:56.5%;--e-y:36%;--e-w:8.5%;--e-ly:41.5%;--e-ry:32.5%}',
      '.dd37-frame[data-face="surprised"]{--m-x:48.5%;--m-y:59.5%;--m-w:9%;--m-h:6.5%;--e-lx:28.5%;--e-rx:57.5%;--e-y:38.5%;--e-w:10%;--e-ly:42.5%;--e-ry:34.5%}',
      '.dd37-frame[data-face="laugh"]{--m-x:48.5%;--m-y:59.5%;--m-w:19%;--m-h:10%;--e-lx:29%;--e-rx:57%;--e-y:36%;--e-w:9.5%;--e-ly:39.5%;--e-ry:32%}',
      '.dd37-mouth{position:absolute;left:var(--m-x,52%);top:var(--m-y,61%);width:var(--m-w,11%);height:var(--m-h,3.7%);margin-left:calc(var(--m-w,11%) / -2);margin-top:calc(var(--m-h,3.7%) / -2);border-radius:50%;background:#0a0f0c;box-shadow:0 0 0 .5px rgba(10,15,12,.35);opacity:0;transform:scaleY(.25) scaleX(.82);transform-origin:50% 42%;pointer-events:none;transition:opacity .12s linear}',
      '.dd37-eyes{position:absolute;inset:0;pointer-events:none;opacity:0;transition:opacity .12s linear}',
      '.dd37-eye{position:absolute;display:block;width:var(--e-w,8.5%);height:calc(var(--e-w,8.5%) * .5);top:var(--e-y,39.5%);border-top:2px solid #0b110e;border-radius:50% 50% 0 0 / 100% 100% 0 0;transform:translate(-50%,-50%)}',
      '.dd37-eye-l{left:var(--e-lx,33%);top:var(--e-ly,var(--e-y,39.5%))}',
      '.dd37-eye-r{left:var(--e-rx,62%);top:var(--e-ry,var(--e-y,39.5%))}',
      /* كلام: ميلان وتمايل خفيف للرأس + تنفّس بسيط (transform فقط) */
      '.dd37-frame.speaking{animation:dd37Bob 1.15s ease-in-out infinite}',
      '@keyframes dd37Bob{0%,100%{transform:translateY(0) rotate(0deg) scale(1)}25%{transform:translateY(-1.4px) rotate(-1.1deg) scale(1.012)}50%{transform:translateY(.6px) rotate(.4deg) scale(1.02)}75%{transform:translateY(-1px) rotate(1.2deg) scale(1.012)}}',
      '.dd37-frame.speaking .dd37-mouth{opacity:.92;animation:dd37MouthA .15s steps(1,end) infinite}',
      '.dd37-frame.speaking .dd37-mouth.cad-b{animation-name:dd37MouthB;animation-duration:.16s}',
      '.dd37-frame.speaking .dd37-mouth.cad-c{animation-name:dd37MouthC;animation-duration:.13s}',
      '@keyframes dd37MouthA{0%,49%{transform:scaleY(.25) scaleX(.82)}50%,100%{transform:scaleY(1) scaleX(1)}}',
      '@keyframes dd37MouthB{0%,34%{transform:scaleY(1) scaleX(1)}35%,74%{transform:scaleY(.22) scaleX(.8)}75%,100%{transform:scaleY(.68) scaleX(.92)}}',
      '@keyframes dd37MouthC{0%,45%{transform:scaleY(.28) scaleX(.8)}46%,68%{transform:scaleY(.95) scaleX(1)}69%,100%{transform:scaleY(.42) scaleX(.86)}}',
      '.dd37-frame.squint .dd37-eyes{opacity:.88}',
      /* توليد نص: حركة رأس خفيفة أوضح من التنفّس وأهدأ من الكلام */
      '.dd37-frame.typing{animation:dd37Type 1.35s ease-in-out infinite}',
      '@keyframes dd37Type{0%,100%{transform:translateY(0) rotate(0deg)}28%{transform:translateY(-1.2px) rotate(-.8deg)}58%{transform:translateY(.5px) rotate(.7deg)}82%{transform:translateY(-.6px) rotate(-.3deg)}}',
      /* نَودّة قصيرة لما يخلص دور المستخدم */
      '.dd37-frame.nod{animation:dd37Nod .42s ease-out 1}',
      '@keyframes dd37Nod{0%{transform:translateY(0) rotate(0deg)}34%{transform:translateY(3px) rotate(.6deg)}68%{transform:translateY(-.8px) rotate(-.3deg)}100%{transform:translateY(0) rotate(0deg)}}',
      '@media (prefers-reduced-motion: reduce){.dd37-frame,.dd37-mouth,.dd37-eyes{animation:none!important;transition:none!important}.dd37-mouth,.dd37-eyes{opacity:0!important}}'
    ].join('\n');
    (doc.head || doc.documentElement).appendChild(style);
  })();

  // ---------------------------------------------------------------- بناء طبقة الشخصية
  function faceKind(img){
    var src = (img && img.getAttribute && img.getAttribute('src')) || '';
    if (src.indexOf('mascot_happy') !== -1) return 'wide';
    if (src.indexOf('mascot_think') !== -1) return 'think';
    if (src.indexOf('mascot_surprised') !== -1) return 'surprised';
    if (src.indexOf('mascot_laugh') !== -1) return 'laugh';
    return 'face';
  }
  function syncFace(frame, img){
    frame.setAttribute('data-face', faceKind(img));
  }
  function buildFrame(img, host){
    if (!img || !host) return null;
    if (img.dataset && img.dataset.dd37 === '1') {
      var old = img.parentNode;
      return old && old.classList && old.classList.contains('dd37-frame') ? old : null;
    }
    var frame = ce('div', 'dd37-frame');
    frame.id = img.id === 'floatChar' ? 'floatFrame' : 'mascotFrame';
    frame.appendChild(img);
    host.appendChild(frame);
    frame.appendChild(ce('div', 'dd37-mouth'));
    var eyes = ce('div', 'dd37-eyes');
    eyes.appendChild(ce('span', 'dd37-eye dd37-eye-l'));
    eyes.appendChild(ce('span', 'dd37-eye dd37-eye-r'));
    frame.appendChild(eyes);
    try { img.dataset.dd37 = '1'; } catch(e){}
    syncFace(frame, img);
    try {
      if (window.MutationObserver) {
        new MutationObserver(function(){ syncFace(frame, img); })
          .observe(img, {attributes: true, attributeFilter: ['src']});
      }
    } catch(e){}
    try {
      img.addEventListener('animationend', function(ev){
        if (ev && ev.animationName === 'dd37Nod') frame.classList.remove('nod');
      });
    } catch(e){}
    frame.addEventListener && frame.addEventListener('animationend', function(ev){
      if (ev && ev.animationName === 'dd37Nod') frame.classList.remove('nod');
    });
    return frame;
  }
  function wrapMain(){
    if (IS_FLOAT) return;
    var img = $('mascot');
    var wrap = img && img.closest ? img.closest('.mascotWrap') : (img && img.parentNode);
    if (!img || !wrap || img.dataset.dd37 === '1') return;
    buildFrame(img, wrap);
  }
  function wrapFloat(){
    if (!IS_FLOAT) return;
    var img = $('floatChar');
    var stage = $('floatStage');
    if (!img || !stage || img.dataset.dd37 === '1') return;
    buildFrame(img, stage);
  }

  // ---------------------------------------------------------------- تحديث الحالة على العنصر
  function apply(){
    var f = frameEl();
    if (!f) return;
    var speaking = st.speaking && !reduce;
    f.classList.toggle('speaking', speaking);
    f.classList.toggle('typing', (!speaking) && st.typing && !reduce);
    var img = imgEl();
    var happy = img ? /happy/i.test(img.getAttribute('src') || '') : false;
    f.classList.toggle('squint', speaking && happy);
  }

  // ---------------------------------------------------------------- الكلام (حدود حقيقية ثم مؤقت احتياطي)
  function estimateMs(text){
    var n = String(text || '').replace(/\s+/g, ' ').trim().length;
    return Math.min(20000, Math.max(1400, 1500 + n * 85));
  }
  function clearT(t){ if (t) clearTimeout(t); return null; }
  function clearSpeakingTimers(){
    st.fallbackT = clearT(st.fallbackT);
    st.fallbackEndT = clearT(st.fallbackEndT);
    st.safetyT = clearT(st.safetyT);
  }
  function startCadence(){
    var mouth = mouthEl();
    if (!mouth) return;
    var names = ['cad-a', 'cad-b', 'cad-c'];
    function step(){
      if (!st.speaking) return;
      var pick = names[Math.floor(Math.random() * names.length)];
      mouth.className = 'dd37-mouth ' + pick;
      st.cadenceT = setTimeout(step, 520 + Math.random() * 720);
    }
    step();
  }
  function stopCadence(){
    st.cadenceT = clearT(st.cadenceT);
    var mouth = mouthEl();
    if (mouth) mouth.className = 'dd37-mouth';
  }
  function startSpeaking(text, hasRealBoundary){
    st.speakSeq++;
    st.speaking = true;
    st.boundarySeen = !!hasRealBoundary;
    clearSpeakingTimers();
    stopCadence();
    startCadence();
    apply();
    var est = estimateMs(text);
    if (!hasRealBoundary) {
      // المؤقت الاحتياطي: يطابق طول النص لو ما وصلت أحداث بداية/نهاية حقيقية
      st.fallbackT = setTimeout(function(){
        if (!st.boundarySeen && st.speaking) {
          st.fallbackEndT = setTimeout(stopSpeaking, est);
        }
      }, 500);
    }
    st.safetyT = setTimeout(stopSpeaking, hasRealBoundary ? 90000 : est + 3500);
  }
  function stopSpeaking(){
    var was = st.speaking;
    st.speaking = false;
    st.boundarySeen = false;
    clearSpeakingTimers();
    stopCadence();
    st.audioEndT = clearT(st.audioEndT);
    apply();
    if (was && !reduce) {
      // هدوء الرأس بعد الكلام
      var f = frameEl();
      if (f) {
        f.classList.remove('nod');
      }
    }
  }
  function boundaryStart(){
    if (!st.speaking) return;
    st.boundarySeen = true;
    st.fallbackT = clearT(st.fallbackT);
    st.fallbackEndT = clearT(st.fallbackEndT);
    st.safetyT = clearT(st.safetyT);
    st.safetyT = setTimeout(stopSpeaking, 90000);
    apply();
  }

  function hookSpeech(){
    try {
      var synth = window.speechSynthesis;
      if (synth && typeof synth.speak === 'function' && !synth.__dd37Hooked) {
        var origSpeak = synth.speak.bind(synth);
        synth.speak = function(utter){
          var text = '';
          try { text = (utter && utter.text) || ''; } catch(e){}
          startSpeaking(text, false);
          try {
            if (utter && typeof utter.addEventListener === 'function') {
              utter.addEventListener('start', function(){ boundaryStart(); });
              utter.addEventListener('end', function(){ stopSpeaking(); });
              utter.addEventListener('error', function(){ stopSpeaking(); });
            } else if (utter && 'onstart' in utter) {
              var prevStart = utter.onstart;
              utter.onstart = function(ev){ boundaryStart(); if (typeof prevStart === 'function') prevStart.call(this, ev); };
              var prevEnd = utter.onend;
              utter.onend = function(ev){ stopSpeaking(); if (typeof prevEnd === 'function') prevEnd.call(this, ev); };
              var prevErr = utter.onerror;
              utter.onerror = function(ev){ stopSpeaking(); if (typeof prevErr === 'function') prevErr.call(this, ev); };
            }
          } catch(e){}
          try { return origSpeak(utter); }
          catch(e){ stopSpeaking(); }
        };
        try {
          if (typeof synth.cancel === 'function') {
            var origCancel = synth.cancel.bind(synth);
            synth.cancel = function(){
              stopSpeaking();
              return origCancel();
            };
          }
        } catch(e){}
        synth.__dd37Hooked = true;
      }
    } catch(e){}

    // احتياطي أخير: إذا نودي window.speak بدون أي حدث TTS حقيقي (مثلاً speechSynthesis غير متوفر)
    try {
      var origWindowSpeak = window.speak;
      if (typeof origWindowSpeak === 'function' && !origWindowSpeak.__dd37Hooked) {
        var wrapped = function(text){
          var seqBefore = st.speakSeq;
          var res = origWindowSpeak.apply(this, arguments);
          setTimeout(function(){
            if (st.speakSeq === seqBefore && !st.speaking && !reduce) {
              startSpeaking(String(text || ''), false);
            }
          }, 320);
          return res;
        };
        wrapped.__dd37Hooked = true;
        window.speak = wrapped;
      }
    } catch(e){}

    // عناصر صوت حقيقية (رد صوتي على شكل ملف/تدفّق صوت): أحداث play/ended/pause
    try {
      doc.addEventListener('play', function(ev){
        var el = ev && ev.target;
        if (!el || !el.tagName) return;
        var tag = String(el.tagName).toUpperCase();
        if (tag !== 'AUDIO' && tag !== 'VIDEO') return;
        var dur = 0;
        try { dur = (isFinite(el.duration) && el.duration > 0) ? el.duration * 1000 : 0; } catch(e){}
        startSpeaking('', true);
        st.safetyT = clearT(st.safetyT);
        st.safetyT = setTimeout(stopSpeaking, dur ? (dur + 2500) : 30000);
      }, true);
      function mediaStop(ev){
        var el = ev && ev.target;
        if (!el || !el.tagName) return;
        var tag = String(el.tagName).toUpperCase();
        if (tag !== 'AUDIO' && tag !== 'VIDEO') return;
        stopSpeaking();
      }
      doc.addEventListener('ended', mediaStop, true);
      doc.addEventListener('pause', mediaStop, true);
      doc.addEventListener('error', mediaStop, true);
    } catch(e){}
  }

  // ---------------------------------------------------------------- الكتابة والنَودّة
  function typingOn(){
    if (st.typingIdleT) { clearTimeout(st.typingIdleT); st.typingIdleT = null; }
    if (!st.typing) { st.typing = true; apply(); }
    st.typingIdleT = setTimeout(typingOff, 45000);
  }
  function typingOff(){
    if (st.typingIdleT) { clearTimeout(st.typingIdleT); st.typingIdleT = null; }
    if (st.typing) { st.typing = false; apply(); }
  }
  function nod(){
    if (reduce) return;
    var f = frameEl();
    if (!f) return;
    f.classList.remove('nod');
    // إعادة تشغيل الحركة
    try { void f.offsetWidth; } catch(e){}
    f.classList.add('nod');
    if (st.nodT) clearTimeout(st.nodT);
    st.nodT = setTimeout(function(){
      st.nodT = null;
      var ff = frameEl();
      if (ff) ff.classList.remove('nod');
    }, 480);
  }

  // ---------------------------------------------------------------- ربط أحداث الصفحة الرئيسية
  function handle37(ev){
    if (!ev || !ev.type) return;
    if (ev.type === 'live_state') {
      var s = ev.state || '';
      if (s === 'thinking' || s === 'writing' || s === 'tool') typingOn();
      else if (s === 'done' || s === 'idle' || s === 'error' || s === 'listening' || s === 'followup' || s === 'approval') typingOff();
      if (s === 'error') stopSpeaking();
      return;
    }
    if (ev.type === 'activity') {
      var stg = ev.stage || '';
      if (stg === 'thinking' || stg === 'tool' || stg === 'result' || stg === 'run') typingOn();
      else if (stg === 'error') typingOff();
      return;
    }
    if (ev.type === 'reply_done' || ev.type === 'approval_needed') {
      typingOff();
      return;
    }
    if (ev.type === 'voice_command') {
      nod();
      typingOn();
      return;
    }
  }
  function hookMainEvents(){
    if (IS_FLOAT) return;
    try {
      var prevHandle = window.handleEvent;
      window.handleEvent = function(ev){
        try { handle37(ev); } catch(e){}
        if (typeof prevHandle === 'function') return prevHandle.apply(this, arguments);
      };
    } catch(e){}
    try {
      var prevSend = window.sendChat;
      if (typeof prevSend === 'function' && !prevSend.__dd37Hooked) {
        var wrappedSend = function(){
          nod();
          typingOn();
          var r = prevSend.apply(this, arguments);
          if (r && typeof r.then === 'function') {
            r.then(function(){ typingOff(); }, function(){ typingOff(); });
          }
          return r;
        };
        wrappedSend.__dd37Hooked = true;
        window.sendChat = wrappedSend;
      }
    } catch(e){}
    try {
      var prevDecide = window.decide;
      if (typeof prevDecide === 'function' && !prevDecide.__dd37Hooked) {
        var wrappedDecide = function(){
          nod();
          typingOn();
          var r = prevDecide.apply(this, arguments);
          if (r && typeof r.then === 'function') {
            r.then(function(){ typingOff(); }, function(){ typingOff(); });
          }
          return r;
        };
        wrappedDecide.__dd37Hooked = true;
        window.decide = wrappedDecide;
      }
    } catch(e){}
    try {
      var prevApply = window.applyReply;
      if (typeof prevApply === 'function' && !prevApply.__dd37Hooked) {
        var wrappedApply = function(d){
          d = d || {};
          if (d.pending && d.pending.length) typingOff();
          else if (d.reply || d.error) typingOff();
          return prevApply.apply(this, arguments);
        };
        wrappedApply.__dd37Hooked = true;
        window.applyReply = wrappedApply;
      }
    } catch(e){}
  }

  // ---------------------------------------------------------------- مراقبة فقاعة الشخصية العائمة
  function observeFloat(){
    if (!IS_FLOAT) return;
    var b = $('floatBubble');
    if (!b || b.dataset.dd37Obs === '1') return;
    try { b.dataset.dd37Obs = '1'; } catch(e){}
    var prev = '';
    function readState(){
      var cl = b.className || '';
      var m = cl.match(/(?:^|\s)dd36-(thinking|writing|tool|done|error|listening|followup|approval|idle)(?:\s|$)/);
      return m ? m[1] : '';
    }
    function check(){
      var s = readState();
      if (s === 'thinking' || s === 'writing' || s === 'tool') {
        if (prev === 'listening' || prev === 'followup') nod();
        typingOn();
      } else if (s === 'done' || s === 'error' || s === 'listening' || s === 'followup' || s === 'approval') {
        typingOff();
      }
      prev = s;
    }
    try {
      if (window.MutationObserver) {
        new MutationObserver(check).observe(b, {attributes: true, attributeFilter: ['class'], childList: true, subtree: true, characterData: true});
      }
    } catch(e){}
    check();
  }
  function hookFloatFetch(){
    if (!IS_FLOAT) return;
    try {
      var origFetch = window.fetch;
      if (typeof origFetch === 'function' && !origFetch.__dd37Hooked) {
        var wrappedFetch = function(input, init){
          var url = typeof input === 'string' ? input : ((input && input.url) || '');
          var method = String((init && init.method) || 'GET').toUpperCase();
          if (method === 'POST' && url.indexOf('/api/voice_command') !== -1) {
            nod();
            typingOn();
          }
          return origFetch.apply(this, arguments);
        };
        wrappedFetch.__dd37Hooked = true;
        window.fetch = wrappedFetch;
      }
    } catch(e){}
  }

  // ---------------------------------------------------------------- تحميل الملامح مسبقًا (تبديل فوري بلا وميض)
  (function preloadFaces(){
    try {
      ['mascot_happy.jpg', 'mascot_sad.jpg', 'mascot_cry.jpg', 'mascot_angry.jpg',
       'mascot_think.jpg', 'mascot_surprised.jpg', 'mascot_laugh.jpg'].forEach(function(name){
        var im = new Image();
        im.src = '/assets/' + name;
      });
    } catch(e){}
  })();

  // ---------------------------------------------------------------- الإقلاع
  function boot(){
    if (IS_FLOAT) {
      wrapFloat();
      observeFloat();
      hookFloatFetch();
    } else {
      wrapMain();
      hookMainEvents();
      // الشخصية قد تُبنى بعد تحميل الحالة
      setTimeout(wrapMain, 600);
    }
    hookSpeech();
    apply();
  }

  // تحديث احترام تقليل الحركة لو تغيّر الإعداد أثناء التشغيل
  try {
    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
      if (mq && mq.addEventListener) {
        mq.addEventListener('change', function(ev){
          reduce = !!ev.matches;
          apply();
        });
      }
    }
  } catch(e){}

  window.DD37 = {
    version: VERSION,
    speechStart: function(text){ startSpeaking(String(text || ''), false); },
    speechEnd: stopSpeaking,
    typingStart: typingOn,
    typingStop: typingOff,
    nod: nod,
    isSpeaking: function(){ return st.speaking; },
    isTyping: function(){ return st.typing; },
    prefersReducedMotion: function(){ return reduce; }
  };

  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
