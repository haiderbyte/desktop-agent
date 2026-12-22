/* DazaiDesktop 3.6 — النداء الصوتي «يا دزاي» والاستماع الدائم، حالات مباشرة على الفقاعة
   والشخصية، الشخصية العائمة، شريط النظام، وربط الأوامر الصوتية (winget/إغلاق/تلخيص اليوم).
   يعمل في الصفحة الرئيسية وفي صفحة الشخصية العائمة (/float) بدون تعديل ui.html. */
(function(){
  'use strict';

  var IS_FLOAT = !!window.__DAZAI_FLOAT__;
  var doc = document;

  var LS = window.__dazai36 = window.__dazai36 || {
    enabled: true,
    muted: false,
    name: '',
    floatWindow: false,
    transcribeReady: false,
    voiceReply: false,
    voiceSession: false,
    followupUsed: false,
    commandPending: false,
    captureMode: '',
    state: 'idle',
    lastReply: '',
    replyExpr: '',
    replyExprAt: 0,
    speechActive: false,
    useRecorderFallback: false,
    micStream: null,
    recLoopOn: false,
    loopSeq: 0,
    eventSeq: 0,
    floatPollStarted: false,
    initialCommand: '',
    lastEngineEventAt: 0
  };

  var wake = {
    rec: null,
    running: false,
    restartT: null,
    errors: 0,
    cmdRec: null,
    cmdText: '',
    cmdStart: 0,
    lastHeard: 0,
    silenceT: null,
    maxT: null,
    captureActive: false,
    mode: 'wake'
  };

  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function $(id){ return doc.getElementById(id); }
  function norm(s){
    return String(s || '')
      .replace(/[\u064B-\u0652\u0670]/g, '')
      .replace(/[إأآا]/g, 'ا')
      .replace(/ى/g, 'ي')
      .replace(/[؟?!.،,؛;:]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }
  function hasWake(text){
    var s = norm(text);
    if (!s) return false;
    if (s.indexOf('دزاي') !== -1 || s.indexOf('ديزاي') !== -1 || s.indexOf('دزى') !== -1) return true;
    if (/(^|\s)يا\s*وكيل(\s|$)/.test(s)) return true;
    return false;
  }
  function stripWake(text){
    var t = String(text || '');
    try {
      t = t.replace(/(يا\s*)?(دزاي|ديزاي|دزى)/g, ' ');
      t = t.replace(/يا\s*وكيل/g, ' ');
    } catch(e){}
    return t.replace(/\s+/g, ' ').trim();
  }

  // ---------------------------------------------------------- أنماط الحالات
  (function injectStyle(){
    var style = doc.createElement('style');
    style.textContent = [
      '.mascotWrap{position:relative}',
      '.dd36-ring{position:absolute;inset:6px;border-radius:16px;border:2px solid var(--accent,#58d7a5);opacity:0;pointer-events:none;z-index:2}',
      '.dd36-ring.on{animation:dd36Ring 1.2s ease-out infinite}',
      '@keyframes dd36Ring{0%{transform:scale(.94);opacity:.85}100%{transform:scale(1.14);opacity:0}}',
      '#bubble.dd36-listening,#floatBubble.dd36-listening{border-color:var(--accent,#58d7a5);box-shadow:0 0 0 2px rgba(88,215,165,.18)}',
      '#bubble.dd36-thinking,#floatBubble.dd36-thinking{border-color:#3d7f68}',
      '#bubble.dd36-done,#floatBubble.dd36-done{border-color:var(--accent,#58d7a5)}',
      '#bubble.dd36-error,#floatBubble.dd36-error{border-color:#b45757;color:#f3b3b3}',
      '.dd36-orb{width:10px;height:10px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#8ff5cf,#2b8f69);display:inline-block;margin-left:6px;vertical-align:middle;animation:dd36Orb 1.6s ease-in-out infinite}',
      '@keyframes dd36Orb{0%,100%{transform:scale(.85);opacity:.65}50%{transform:scale(1.15);opacity:1}}',
      '.dd36-dots{display:inline-flex;gap:3px;margin-left:4px;vertical-align:middle}',
      '.dd36-dots i{width:4px;height:4px;border-radius:50%;background:var(--accent,#58d7a5);display:inline-block;animation:dd36Dot 1s infinite}',
      '.dd36-dots i:nth-child(2){animation-delay:.15s}',
      '.dd36-dots i:nth-child(3){animation-delay:.3s}',
      '@keyframes dd36Dot{0%,60%,100%{transform:translateY(0);opacity:.5}30%{transform:translateY(-4px);opacity:1}}',
      '.dd36-sideRow{display:flex;gap:6px;margin-top:6px}',
      '.dd36-sideRow button{flex:1;font-size:11.5px;padding:5px 4px}',
      '.dd36-toggle{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:4px 0}',
      '.dd36-toggle input{width:auto}',
      '.dd36-muted{color:#f2a3a3 !important;border-color:#7a3a3a !important}',
      '.dd36Suggest{background:var(--panel,#0d231a);border:1px solid var(--accent,#58d7a5);border-radius:14px;padding:11px 12px;margin:8px 0;font-size:13px;line-height:1.7;box-shadow:0 6px 20px rgba(0,0,0,.22)}',
      '.dd36Suggest .dd36SugTitle{font-size:11.5px;color:var(--muted,#8fb3a2);margin-bottom:4px}',
      '.dd36Suggest .dd36SugText{margin-bottom:8px}',
      '.dd36Suggest .dd36SugBtns{display:flex;gap:8px}',
      '.dd36Suggest button{flex:1;border-radius:10px;padding:6px 8px;font-family:inherit;font-size:12.5px;cursor:pointer}',
      '.dd36Suggest .dd36SugOk{background:var(--accent,#58d7a5);color:#07130e;border:1px solid var(--accent,#58d7a5);font-weight:600}',
      '.dd36Suggest .dd36SugNo{background:transparent;color:var(--ink,#e9f4ee);border:1px solid var(--line,#1f4436)}',
      '@media (prefers-reduced-motion: reduce){.dd36-orb,.dd36-dots i,.dd36-ring.on{animation:none!important}}'
    ].join('\n');
    doc.head.appendChild(style);
  })();

  // ---------------------------------------------------------- الصوت (نطق)
  function speakText(text, force, onDone){
    var done = false;
    function finish(){
      if (done) return;
      done = true;
      LS.speechActive = false;
      try { if (typeof onDone === 'function') onDone(); } catch(e){}
    }
    if (!text) { finish(); return; }
    var allow = force || LS.voiceReply || (window.S && window.S.cfg && window.S.cfg.voice_reply);
    if (!allow) { finish(); return; }
    try {
      if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) { finish(); return; }
      speechSynthesis.cancel();
      var clean = String(text).replace(/[*#`_]/g, '').slice(0, 600);
      if (!clean) { finish(); return; }
      var utter = new SpeechSynthesisUtterance(clean);
      utter.lang = 'ar-SA';
      try {
        var voices = speechSynthesis.getVoices() || [];
        var ar = null;
        for (var i = 0; i < voices.length; i++) {
          if ((voices[i].lang || '').toLowerCase().indexOf('ar') === 0) { ar = voices[i]; break; }
        }
        if (ar) utter.voice = ar;
      } catch(e){}
      LS.speechActive = true;
      utter.onend = finish;
      utter.onerror = finish;
      speechSynthesis.speak(utter);
      setTimeout(finish, Math.min(20000, 1800 + clean.length * 90));
    } catch(e) { finish(); }
  }

  // ---------------------------------------------------------- عرض الحالات
  function bubbleEls(){
    var out = [];
    if (IS_FLOAT) {
      var fb = $('floatBubble');
      if (fb) out.push(fb);
    } else {
      var b = $('bubble');
      if (b) out.push(b);
    }
    return out;
  }
  function setRing(on){
    var el = $('floatRing');
    if (el) el.classList.toggle('on', !!on);
    var mr = $('mainRing');
    if (mr) mr.classList.toggle('on', !!on);
  }
  var mascotHoldT = null;
  function setMascot(src, holdMs){
    if (mascotHoldT) { clearTimeout(mascotHoldT); mascotHoldT = null; }
    if (IS_FLOAT) {
      var img = $('floatChar');
      if (img) {
        var want = '/assets/' + src;
        if (img.getAttribute('src') !== want) img.setAttribute('src', want);
      }
      if (holdMs > 0) {
        mascotHoldT = setTimeout(function(){
          mascotHoldT = null;
          var im = $('floatChar');
          if (im && (im.getAttribute('src') || '').indexOf(src) !== -1) setMascot('mascot_happy.jpg');
        }, holdMs);
      }
      return;
    }
    if (typeof window.setExpression === 'function') {
      var map = { 'mascot_happy.jpg': 'happy', 'mascot_sad.jpg': 'sad', 'mascot_cry.jpg': 'cry',
                  'mascot_angry.jpg': 'angry', 'mascot_think.jpg': 'think',
                  'mascot_surprised.jpg': 'surprised', 'mascot_laugh.jpg': 'laugh',
                  'icon_dazai.jpg': 'thinking' };
      var expr = map[src] || 'happy';
      if ((window.S && window.S.expr !== expr) || holdMs > 0) window.setExpression(expr, holdMs || 0);
    }
  }
  function fillBubble(el, state, text){
    el.innerHTML = '';
    el.className = el.className.split(' ').filter(function(c){
      return !/^dd36-/.test(c) && c !== 'thinking' && c !== 'done';
    }).join(' ');
    if (state) el.classList.add('dd36-' + state);
    if (state === 'thinking') {
      el.appendChild(ce('span', 'dd36-orb'));
      el.appendChild(doc.createTextNode(text || 'أفكر…'));
    } else if (state === 'writing') {
      el.appendChild(doc.createTextNode(text || 'أكتب…'));
      var dots = ce('span', 'dd36-dots');
      dots.appendChild(ce('i')); dots.appendChild(ce('i')); dots.appendChild(ce('i'));
      el.appendChild(dots);
    } else {
      el.textContent = text || (state === 'done' ? 'خلصت ✓' : (state === 'listening' ? 'أسمعك…' : 'جاهز'));
    }
  }
  function replyFaceRecent(){
    return !!(LS.replyExpr && (Date.now() - (LS.replyExprAt || 0) < 4000));
  }
  function keepEngineFace(){
    if (!replyFaceRecent()) return false;
    var cur = (window.S && window.S.expr) || '';
    return cur === 'sad' || cur === 'cry' || cur === 'angry' || cur === 'surprised';
  }
  function setVisual(state, text){
    LS.state = state || 'idle';
    var ring = (state === 'listening' || state === 'followup');
    setRing(ring);
    if (state === 'thinking' || state === 'tool' || state === 'writing') {
      LS.replyExpr = '';
      setMascot('mascot_think.jpg');
    } else if (state === 'approval') {
      LS.replyExpr = '';
      setMascot('mascot_surprised.jpg');
    } else if (state === 'error') {
      if (!keepEngineFace()) setMascot('mascot_surprised.jpg', 1600);
    } else if (state === 'done') {
      if (!keepEngineFace()) setMascot('mascot_laugh.jpg', 1800);
    } else {
      LS.replyExpr = '';
      setMascot('mascot_happy.jpg');
    }
    bubbleEls().forEach(function(el){
      var label = text;
      if (state === 'thinking' && !label) label = 'أفكر…';
      if (state === 'writing' && !label) label = 'أكتب…';
      if (state === 'done' && !label) label = 'خلصت ✓';
      if (state === 'idle' && !label) label = 'جاهز';
      fillBubble(el, state, label);
    });
    if (!IS_FLOAT) {
      try {
        if (state === 'listening') { if (window.setStatus) window.setStatus('يسمعك…', true); }
        else if (state === 'thinking') { if (window.setStatus) window.setStatus('يفكر…', true); }
        else if (state === 'done' || state === 'idle') { if (window.setStatus) window.setStatus('جاهز', false); }
      } catch(e){}
    }
  }
  function setBubbleText(text, opts){
    opts = opts || {};
    var state = opts.state || '';
    if (state === 'listening') setRing(true); else setRing(false);
    bubbleEls().forEach(function(el){ fillBubble(el, state, text); });
    if (!IS_FLOAT) {
      try {
        if (window.setExpression) {
          if (state === 'error') window.setExpression('surprised', 1600);
          else if (state === 'approval') window.setExpression('surprised');
          else if (state === 'thinking' || state === 'writing' || state === 'tool') window.setExpression('think');
          else if (state === 'done') window.setExpression('laugh', 1800);
          else window.setExpression('happy');
        }
      } catch(e){}
    } else {
      if (state === 'error') setMascot('mascot_surprised.jpg', 1600);
      else if (state === 'approval') setMascot('mascot_surprised.jpg');
      else if (state === 'thinking' || state === 'writing' || state === 'tool') setMascot('mascot_think.jpg');
      else if (state === 'done') setMascot('mascot_laugh.jpg', 1800);
      else setMascot('mascot_happy.jpg');
    }
  }

  // ---------------------------------------------------------- حالة النداء/الكتم
  function wakeAllowed(){
    if (!LS.enabled || LS.muted) return false;
    if (window.S && window.S.locked) return false;
    if (!IS_FLOAT && LS.floatWindow) return false; // الشخصية العائمة هي اللي تسمع
    return true;
  }
  function updateMuteUI(){
    var fb = $('floatMute');
    if (fb) {
      fb.textContent = LS.muted ? 'تشغيل الصوت' : 'كتم الصوت';
      fb.classList.toggle('muted', LS.muted);
    }
    var wt = $('wakeToggle');
    if (wt) {
      wt.textContent = LS.muted ? 'النداء: مكتوم' : (LS.enabled ? 'النداء: يعمل' : 'النداء: متوقف');
      wt.classList.toggle('dd36-muted', LS.muted || !LS.enabled);
    }
    var ow = $('optWake');
    if (ow) ow.checked = !!LS.enabled;
    var om = $('optWakeMute');
    if (om) om.checked = !!LS.muted;
    var od = $('optDlWatch');
    if (od && window.S && window.S.cfg) od.checked = window.S.cfg.downloads_watch !== false;
    var fs = $('floatStatus');
    if (fs) {
      if (LS.muted) fs.textContent = 'النداء مكتوم — اضغط تشغيل الصوت أو Ctrl+Alt+M';
      else if (!LS.enabled) fs.textContent = 'الاستماع للنداء متوقف من الإعدادات';
      else if (LS.useRecorderFallback) fs.textContent = 'النداء يعمل (تسجيل وإرسال لـWhisper)';
      else fs.textContent = 'قل «يا دزاي» — الاستماع شغال';
    }
  }
  function updateProactiveUI(){
    var cfg = (window.S && window.S.cfg) || {};
    var op = $('optProactive');
    if (op) op.checked = !!cfg.proactive;
    var oi = $('proactiveInterval');
    if (oi) oi.value = String(cfg.proactive_interval || 60);
    var og = $('optGaming');
    if (og) og.checked = !!cfg.gaming_mode;
  }
  function applyStateData(d){
    if (!d || d.locked) return;
    var c = d.cfg || {};
    LS.enabled = c.wake_word !== false;
    LS.muted = !!c.wake_muted;
    LS.name = d.name || d.windows_user || LS.name;
    LS.floatWindow = !!d.float_window;
    LS.transcribeReady = !!d.transcribe_ready;
    LS.voiceReply = !!c.voice_reply;
    if (window.S) {
      window.S.floatWindow = LS.floatWindow;
      window.S.transcribeReady = LS.transcribeReady;
      window.S.windowsUser = d.windows_user || '';
    }
    updateMuteUI();
    updateProactiveUI();
    syncWake();
  }

  // ---------------------------------------------------------- التسجيل والتفريغ (احتياطي Whisper)
  function blobToB64(blob){
    return new Promise(function(resolve){
      try {
        var rd = new FileReader();
        rd.onload = function(){
          var res = String(rd.result || '');
          resolve(res.slice(res.indexOf(',') + 1));
        };
        rd.onerror = function(){ resolve(''); };
        rd.readAsDataURL(blob);
      } catch(e){ resolve(''); }
    });
  }
  async function ensureMic(){
    if (LS.micStream) return LS.micStream;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error('no-mic-api');
    LS.micStream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
    return LS.micStream;
  }
  function stopMic(){
    try {
      if (LS.micStream) LS.micStream.getTracks().forEach(function(t){ try { t.stop(); } catch(e){} });
    } catch(e){}
    LS.micStream = null;
  }
  function recordSlice(ms){
    return new Promise(function(resolve){
      var chunks = [];
      try {
        var mr = new MediaRecorder(LS.micStream);
        mr.ondataavailable = function(e){ if (e.data && e.data.size) chunks.push(e.data); };
        mr.onstop = function(){
          var type = (mr.mimeType || 'audio/webm').split(';')[0];
          resolve(new Blob(chunks, {type: type || 'audio/webm'}));
        };
        mr.onerror = function(){ resolve(new Blob([], {type: 'audio/webm'})); };
        mr.start();
        setTimeout(function(){
          try { if (mr.state !== 'inactive') mr.stop(); }
          catch(e){ resolve(new Blob(chunks, {type: 'audio/webm'})); }
        }, ms);
      } catch(e){ resolve(new Blob([], {type: 'audio/webm'})); }
    });
  }
  async function transcribeBlob(blob){
    try {
      var b64 = await blobToB64(blob);
      if (!b64) return '';
      var r = await fetch('/api/transcribe', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({audio: b64, mime: 'audio/webm'})
      });
      var d = await r.json();
      if (d && d.text) return String(d.text);
      return '';
    } catch(e){ return ''; }
  }

  // ---------------------------------------------------------- الاستماع للنداء (Web Speech)
  function speechApi(){
    return window.SpeechRecognition || window.webkitSpeechRecognition || null;
  }
  function maybeStartFallback(){
    if (!LS.transcribeReady) {
      var fs = $('floatStatus');
      if (fs) fs.textContent = 'التعرف المستمر غير متاح — فعّل Cloudflare Whisper للاستماع بالخلفية';
      return;
    }
    LS.useRecorderFallback = true;
    updateMuteUI();
    recorderWakeLoop();
  }
  function stopWake(){
    wake.running = false;
    if (wake.restartT) { clearTimeout(wake.restartT); wake.restartT = null; }
    if (wake.rec) {
      try {
        wake.rec.onend = null; wake.rec.onerror = null; wake.rec.onresult = null; wake.rec.stop();
      } catch(e){}
      wake.rec = null;
    }
    LS.recLoopOn = false;
    LS.loopSeq++;
    stopMic();
  }
  function startWake(){
    if (!wakeAllowed()) { stopWake(); return; }
    if (wake.running || LS.voiceSession) return;
    if (LS.useRecorderFallback) {
      if (!LS.recLoopOn) recorderWakeLoop();
      return;
    }
    var SR = speechApi();
    if (!SR) { maybeStartFallback(); return; }
    try {
      var rec = new SR();
      rec.lang = 'ar-YE';
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      rec.onstart = function(){
        wake.running = true;
        wake.errors = 0;
        updateMuteUI();
      };
      rec.onresult = function(e){
        var text = '';
        try {
          for (var i = e.resultIndex; i < e.results.length; i++) {
            text += e.results[i][0].transcript + ' ';
          }
        } catch(err){}
        if (text && hasWake(text)) onWakeDetected(stripWake(text).trim());
      };
      rec.onerror = function(ev){
        wake.errors++;
        var code = ev && ev.error;
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          stopWake();
          var fs2 = $('floatStatus');
          if (fs2) fs2.textContent = 'الميكروفون غير مسموح — فعّله من إعدادات ويندوز.';
          return;
        }
        if (code === 'network' || code === 'language-not-supported' ||
            code === 'audio-capture' || wake.errors >= 4) {
          wake.errors = 0;
          stopWake();
          maybeStartFallback();
        }
      };
      rec.onend = function(){
        wake.running = false;
        if (!LS.voiceSession && wakeAllowed()) wake.restartT = setTimeout(startWake, 700);
      };
      wake.rec = rec;
      rec.start();
    } catch(e) {
      maybeStartFallback();
    }
  }
  function syncWake(){
    if (LS.voiceSession) return;
    if (wakeAllowed()) startWake();
    else stopWake();
    updateMuteUI();
  }

  async function recorderWakeLoop(){
    if (LS.recLoopOn || !LS.useRecorderFallback) return;
    LS.recLoopOn = true;
    wake.running = true;
    var loopId = ++LS.loopSeq;
    try {
      await ensureMic();
      while (LS.recLoopOn && loopId === LS.loopSeq && wakeAllowed() && !LS.voiceSession) {
        var blob = await recordSlice(3500);
        if (loopId !== LS.loopSeq) break;
        var txt = await transcribeBlob(blob);
        if (txt && hasWake(txt)) {
          onWakeDetected(stripWake(txt).trim());
          break;
        }
      }
    } catch(e){
      var fs = $('floatStatus');
      if (fs) fs.textContent = 'ما قدرت أفتح الميكروفون للاستماع بالخلفية.';
    }
    LS.recLoopOn = false;
    wake.running = false;
  }

  // ---------------------------------------------------------- كتم/تشغيل
  function toggleMute(force){
    var next = typeof force === 'boolean' ? force : !LS.muted;
    fetch('/api/mute', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({muted: next})
    }).then(function(r){ return r.json(); }).then(function(d){
      if (d && typeof d.muted === 'boolean') {
        LS.muted = d.muted;
        updateMuteUI();
        syncWake();
      }
    }).catch(function(){});
  }

  // ---------------------------------------------------------- أمر صوتي
  function submitVoiceCommand(text, mode){
    var cmd = stripWake(String(text || '')).trim();
    clearCaptureTimers();
    wake.captureActive = false;
    if (wake.cmdRec) {
      try {
        wake.cmdRec.onend = null; wake.cmdRec.onresult = null; wake.cmdRec.onerror = null; wake.cmdRec.stop();
      } catch(e){}
      wake.cmdRec = null;
    }
    LS.loopSeq++;
    LS.recLoopOn = false;
    if (!cmd) {
      if (mode === 'followup' || LS.voiceSession) endVoiceSession();
      else syncWake();
      return;
    }
    LS.commandPending = true;
    LS.lastEngineEventAt = Date.now();
    setVisual('thinking', 'أفكر…');
    if (IS_FLOAT) {
      fetch('/api/voice_command', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: cmd})
      }).catch(function(){});
      // احتياطي: إذا ما استلمت الصفحة الرئيسية الأمر خلال 4 ثوان، ترسله الشخصية العائمة مباشرة
      var sentAt = Date.now();
      setTimeout(function(){
        if (!LS.commandPending) return;
        if (LS.lastEngineEventAt > sentAt) return;
        LS.commandPending = false;
        fetch('/api/chat', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({text: cmd})
        }).then(function(r){ return r.json(); }).then(function(d){
          if (d && d.pending && d.pending.length) setVisual('approval', 'بانتظار موافقتك');
          else if (d && d.reply) handleSpokenReply(d.reply);
        }).catch(function(){ endVoiceSession(); });
      }, 4000);
    } else {
      sendMainVoiceCommand(cmd);
    }
  }
  async function sendMainVoiceCommand(cmd){
    if (!window.S) return;
    window.S._dd36SuppressSpeak = true;
    try {
      if (typeof window.sendChat === 'function') await window.sendChat(cmd);
    } catch(e){}
    try { window.S._dd36SuppressSpeak = false; } catch(e){}
  }

  function clearCaptureTimers(){
    if (wake.silenceT) { clearTimeout(wake.silenceT); wake.silenceT = null; }
    if (wake.maxT) { clearTimeout(wake.maxT); wake.maxT = null; }
  }
  function abortCapture(){
    clearCaptureTimers();
    wake.captureActive = false;
    if (wake.cmdRec) {
      try {
        wake.cmdRec.onend = null; wake.cmdRec.onresult = null; wake.cmdRec.onerror = null; wake.cmdRec.stop();
      } catch(e){}
      wake.cmdRec = null;
    }
    LS.loopSeq++;
    LS.recLoopOn = false;
  }
  function finishCaptureIdle(){
    abortCapture();
    endVoiceSession();
  }
  function endVoiceSession(msg){
    abortCapture();
    LS.voiceSession = false;
    LS.followupUsed = false;
    LS.commandPending = false;
    LS.captureMode = '';
    stopMic();
    if (msg === 'mic') setVisual('error', 'الميكروفون غير مسموح');
    else setVisual('idle', 'جاهز');
    syncWake();
  }
  function handleSpokenReply(reply){
    LS.commandPending = false;
    LS.lastEngineEventAt = Date.now();
    if (!reply) { endVoiceSession(); return; }
    LS.lastReply = reply;
    setBubbleText(String(reply).slice(0, 220), {state: 'done'});
    var after = function(){
      if (LS.voiceSession && wakeAllowed()) {
        if (!LS.followupUsed) {
          LS.followupUsed = true;
          startCommandCapture('followup');
        } else {
          endVoiceSession();
        }
      } else if (LS.voiceSession) {
        endVoiceSession();
      } else {
        syncWake();
      }
    };
    speakText(reply, true, after);
  }

  function onWakeDetected(initialCommand){
    if (!wakeAllowed() && !LS.voiceSession) return;
    LS.voiceSession = true;
    LS.followupUsed = false;
    LS.commandPending = false;
    LS.initialCommand = initialCommand || '';
    stopWake();
    setVisual('listening', 'أسمعك…');
    var greeting = 'مرحبا' + (LS.name ? ' يا ' + LS.name : '');
    setBubbleText(greeting, {state: 'done'});
    var started = false;
    function begin(){
      if (started) return;
      started = true;
      if (LS.initialCommand && LS.initialCommand.trim()) submitVoiceCommand(LS.initialCommand, 'command');
      else startCommandCapture('command');
    }
    speakText(greeting, true, begin);
    setTimeout(function(){ if (!started && LS.voiceSession) begin(); }, 4500);
  }

  function startCommandCapture(mode){
    if (!LS.voiceSession) return;
    if (!wakeAllowed() && !LS.voiceSession) { endVoiceSession(); return; }
    clearCaptureTimers();
    wake.captureActive = true;
    wake.captureMode = mode;
    wake.cmdText = '';
    wake.cmdStart = Date.now();
    wake.lastHeard = Date.now();
    LS.captureMode = mode;
    var label = mode === 'followup' ? 'أسمعك للمرة الثانية…' : 'أسمعك…';
    setVisual('listening', label);
    armSilence(mode);
    wake.maxT = setTimeout(function(){
      if (!wake.captureActive) return;
      var txt = (wake.cmdText || '').trim();
      if (txt) submitVoiceCommand(txt, mode);
      else finishCaptureIdle();
    }, 20000);
    if (LS.useRecorderFallback) { commandRecorderLoop(mode); return; }
    var SR = speechApi();
    if (!SR) { commandRecorderLoop(mode); return; }
    try {
      var rec = new SR();
      rec.lang = 'ar-YE';
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      rec.onresult = function(e){
        var finalAdd = '';
        var interim = '';
        try {
          for (var i = e.resultIndex; i < e.results.length; i++) {
            var r = e.results[i];
            if (r.isFinal) finalAdd += r[0].transcript + ' ';
            else interim += r[0].transcript;
          }
        } catch(err){}
        if (finalAdd.trim()) {
          wake.cmdText = (wake.cmdText + ' ' + finalAdd).trim();
          wake.lastHeard = Date.now();
          armSilence(mode);
        } else if (interim.trim()) {
          wake.lastHeard = Date.now();
          armSilence(mode);
        }
      };
      rec.onerror = function(ev){
        var code = ev && ev.error;
        if (code === 'not-allowed' || code === 'service-not-allowed') { endVoiceSession('mic'); return; }
        if (code === 'no-speech') return;
        try { rec.onend = null; rec.stop(); } catch(e){}
        if ((wake.cmdText || '').trim()) submitVoiceCommand(wake.cmdText, mode);
        else commandRecorderLoop(mode);
      };
      rec.onend = function(){
        if (!wake.captureActive) return;
        if ((wake.cmdText || '').trim()) { submitVoiceCommand(wake.cmdText, mode); return; }
        if (Date.now() - wake.cmdStart < 20000) {
          try { rec.start(); } catch(e){ commandRecorderLoop(mode); }
        } else {
          finishCaptureIdle();
        }
      };
      wake.cmdRec = rec;
      rec.start();
    } catch(e) {
      commandRecorderLoop(mode);
    }
  }
  function armSilence(mode){
    if (wake.silenceT) clearTimeout(wake.silenceT);
    wake.silenceT = setTimeout(function(){
      if (!wake.captureActive) return;
      var txt = (wake.cmdText || '').trim();
      if (txt) submitVoiceCommand(txt, mode);
      else finishCaptureIdle();
    }, 8000);
  }
  async function commandRecorderLoop(mode){
    var loopId = ++LS.loopSeq;
    wake.captureActive = true;
    try {
      await ensureMic();
      while (loopId === LS.loopSeq && wake.captureActive) {
        var blob = await recordSlice(2200);
        if (loopId !== LS.loopSeq || !wake.captureActive) break;
        var txt = await transcribeBlob(blob);
        if (txt) {
          var clean = stripWake(txt).trim();
          if (clean) {
            wake.cmdText = (wake.cmdText + ' ' + clean).trim();
            wake.lastHeard = Date.now();
          }
        }
        var silent = Date.now() - wake.lastHeard;
        if (wake.cmdText && silent >= 8000) { submitVoiceCommand(wake.cmdText, mode); return; }
        if (!wake.cmdText && silent >= 8000) { finishCaptureIdle(); return; }
        if (Date.now() - wake.cmdStart >= 22000) {
          if (wake.cmdText) submitVoiceCommand(wake.cmdText, mode);
          else finishCaptureIdle();
          return;
        }
      }
    } catch(e){
      endVoiceSession('mic');
    }
  }

  // ---------------------------------------------------------- الاقتراح الاستباقي (AYO)
  function handleProactiveSuggestion(ev){
    var text = String(ev.text || '').trim();
    if (!text) return;
    LS.proactiveSeen = LS.proactiveSeen || {};
    if (ev.id && LS.proactiveSeen[ev.id]) return;
    if (ev.id) LS.proactiveSeen[ev.id] = true;
    if (IS_FLOAT) {
      setBubbleText(('اقتراح: ' + text).slice(0, 180), {state: 'done'});
      if (LS.voiceSession || LS.voiceReply) speakText(text, false);
      return;
    }
    var box = $('messages');
    if (!box) return;
    var card = ce('div', 'dd36Suggest');
    card.id = 'dd36Sug_' + (ev.id || Date.now());
    if (ev.title) card.appendChild(ce('div', 'dd36SugTitle', 'اقتراح من سياق: ' + String(ev.title).slice(0, 90)));
    card.appendChild(ce('div', 'dd36SugText', text));
    var btns = ce('div', 'dd36SugBtns');
    var ok = ce('button', 'dd36SugOk', 'سويه');
    ok.type = 'button';
    var no = ce('button', 'dd36SugNo', 'ليس الآن');
    no.type = 'button';
    ok.onclick = function(){
      ok.disabled = true;
      fetch('/api/proactive', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id: ev.id || '', action: 'accept'})}).catch(function(){});
      if (card.parentNode) card.parentNode.removeChild(card);
      if (typeof window.sendChat === 'function') window.sendChat(text);
      else if (typeof window.quickTool === 'function') window.quickTool('read_screen', {question: text});
    };
    no.onclick = function(){
      fetch('/api/proactive', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id: ev.id || '', action: 'dismiss'})}).catch(function(){});
      if (card.parentNode) card.parentNode.removeChild(card);
    };
    btns.appendChild(ok); btns.appendChild(no);
    card.appendChild(btns);
    box.appendChild(card);
    box.scrollTop = box.scrollHeight;
  }

  // ---------------------------------------------------------- معالجة الأحداث
  function handleEvent36(ev){
    if (!ev || !ev.type) return;
    if (ev.type === 'live_state') {
      LS.lastEngineEventAt = Date.now();
      LS.commandPending = false;
      if (ev.state) setVisual(ev.state, ev.text || '');
      return;
    }
    if (ev.type === 'activity') {
      LS.lastEngineEventAt = Date.now();
      LS.commandPending = false;
      if (ev.stage === 'thinking') setVisual('thinking', 'أفكر…');
      else if (ev.stage === 'tool' || ev.stage === 'run') {
        setVisual('tool', 'أنجز: ' + (ev.name_ar || ev.text || ''));
      } else if (ev.stage === 'result') setVisual('writing', 'أكتب…');
      else if (ev.stage === 'error') setVisual('error', ev.text || 'صار خطأ');
      return;
    }
    if (ev.type === 'approval_needed') {
      LS.commandPending = false;
      setVisual('approval', 'بانتظار موافقتك');
      if (IS_FLOAT) {
        fetch('/api/window', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'show'})}).catch(function(){});
      }
      return;
    }
    if (ev.type === 'screen_explain') {
      LS.lastEngineEventAt = Date.now();
      var txt = String(ev.text || '').trim();
      if (txt) {
        setBubbleText(txt.slice(0, 300), {state: 'done'});
        if (IS_FLOAT || !LS.floatWindow) {
          speakText(txt, LS.voiceSession || LS.voiceReply, function(){
            if (LS.voiceSession) handleSpokenReply(txt);
          });
        }
      }
      return;
    }
    if (ev.type === 'mute_changed') {
      LS.muted = !!ev.muted;
      updateMuteUI();
      syncWake();
      return;
    }
    if (ev.type === 'voice_command' && !IS_FLOAT) {
      if (window.S && window.S.locked) return;
      setVisual('thinking', 'أفكر…');
      sendMainVoiceCommand(String(ev.text || ''));
      return;
    }
    if (ev.type === 'reply_done') {
      LS.lastEngineEventAt = Date.now();
      LS.commandPending = false;
      var reply = String(ev.reply || '');
      if (IS_FLOAT) {
        if (LS.voiceSession) {
          handleSpokenReply(reply);
        } else {
          setBubbleText(reply ? reply.slice(0, 200) : 'خلصت ✓', {state: 'done'});
          if (LS.voiceReply) {
            speakText(reply, false, function(){ setVisual('idle', 'جاهز'); syncWake(); });
          } else {
            setTimeout(function(){ if (!LS.voiceSession && LS.state === 'done') setVisual('idle', 'جاهز'); }, 9000);
          }
        }
      } else if (LS.floatWindow) {
        setVisual('done', 'خلصت ✓');
      }
      return;
    }
    if (ev.type === 'proactive_suggestion') {
      handleProactiveSuggestion(ev);
      return;
    }
    if (ev.type === 'suggestion' && ev.suggestion) {
      var s = ev.suggestion;
      if (s.action === 'downloads') {
        var msg = String(s.text || '');
        if (IS_FLOAT) {
          setBubbleText(msg.slice(0, 180), {state: 'done'});
          if (LS.voiceReply) speakText(msg, false);
        } else {
          var b = $('bubble');
          if (b) fillBubble(b, 'done', msg.slice(0, 160));
        }
      }
      return;
    }
  }

  // ---------------------------------------------------------- ربط الواجهة الرئيسية
  function injectMainUI(){
    if (IS_FLOAT) return;
    var persona = doc.querySelector('.persona');
    var mascotWrap = doc.querySelector('.mascotWrap');
    if (mascotWrap && !$('mainRing')) {
      var ring = ce('div', 'dd36-ring');
      ring.id = 'mainRing';
      mascotWrap.appendChild(ring);
    }
    if (persona && !$('wakeToggle')) {
      var row = ce('div', 'dd36-sideRow');
      var toggle = ce('button', 'small', 'النداء: يعمل');
      toggle.id = 'wakeToggle';
      toggle.type = 'button';
      toggle.title = 'كتم/تشغيل الاستماع لـ«يا دزاي» (Ctrl+Alt+M)';
      toggle.onclick = function(){ toggleMute(); };
      row.appendChild(toggle);
      var trayBtn = ce('button', 'small', 'للشريط');
      trayBtn.id = 'trayMinBtn';
      trayBtn.type = 'button';
      trayBtn.title = 'تصغير التطبيق إلى شريط النظام (الشخصية العائمة تبقى)';
      trayBtn.onclick = function(){
        fetch('/api/window', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'minimize'})}).then(function(r){ return r.json(); }).then(function(d){
          if (!d || !d.ok) {
            try { if (window.toast) window.toast((d && d.error) || 'ما قدرت أصغّر النافذة.'); } catch(e){}
          } else {
            try { if (window.toast) window.toast('التطبيق في شريط النظام — «يا دزاي» شغال من الشخصية العائمة.'); } catch(e){}
          }
        }).catch(function(){});
      };
      row.appendChild(trayBtn);
      var bubble = $('bubble');
      if (bubble && bubble.parentNode) bubble.parentNode.insertBefore(row, bubble.nextSibling);
      else persona.appendChild(row);
    }
    var settingsTab = $('tab-settings');
    if (settingsTab && !$('dd36Card')) {
      var card = ce('div', 'card');
      card.id = 'dd36Card';
      card.appendChild(ce('h3', '', 'الصوت والنداء والتنزيلات'));
      function mkToggle(id, label){
        var wrap = ce('label', 'dd36-toggle');
        wrap.appendChild(ce('span', '', label));
        var inp = ce('input');
        inp.type = 'checkbox';
        inp.id = id;
        wrap.appendChild(inp);
        card.appendChild(wrap);
        return inp;
      }
      var ow = mkToggle('optWake', 'الاستماع للنداء «يا دزاي» في الخلفية (يعمل تلقائيًا)');
      var om = mkToggle('optWakeMute', 'كتم الميكروفون مؤقتًا (اختصار Ctrl+Alt+M)');
      var od = mkToggle('optDlWatch', 'مراقب التنزيلات يقترح ترتيبها (بموافقتك)');
      var op = mkToggle('optProactive', 'الوضع الاستباقي (يقرأ عنوان النافذة الحالية ويقترح مساعدة وقت اللزوم)');
      var intervalWrap = ce('label', 'dd36-toggle');
      intervalWrap.appendChild(ce('span', '', 'كل كم ثانية يفحص الوضع الاستباقي'));
      var oi = ce('select');
      oi.id = 'proactiveInterval';
      [{v: '30', t: '30 ثانية'}, {v: '60', t: '60 ثانية'}, {v: '120', t: '120 ثانية'}].forEach(function(o){
        var opt = ce('option', '', o.t);
        opt.value = o.v;
        oi.appendChild(opt);
      });
      intervalWrap.appendChild(oi);
      card.appendChild(intervalWrap);
      var og = mkToggle('optGaming', 'وضع الألعاب (Gaming Mode) — يوقف الاقتراحات أثناء اللعب');
      ow.addEventListener('change', function(){
        LS.enabled = !!ow.checked;
        if (window.S && window.S.cfg) window.S.cfg.wake_word = LS.enabled;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({wake_word: LS.enabled})}).catch(function(){});
        updateMuteUI();
        syncWake();
      });
      om.addEventListener('change', function(){ toggleMute(!!om.checked); });
      od.addEventListener('change', function(){
        var v = !!od.checked;
        if (window.S && window.S.cfg) window.S.cfg.downloads_watch = v;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({downloads_watch: v})}).catch(function(){});
      });
      op.addEventListener('change', function(){
        var v = !!op.checked;
        if (window.S && window.S.cfg) window.S.cfg.proactive = v;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({proactive: v})}).catch(function(){});
      });
      oi.addEventListener('change', function(){
        var v = parseInt(oi.value, 10) || 60;
        if (window.S && window.S.cfg) window.S.cfg.proactive_interval = v;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({proactive_interval: v})}).catch(function(){});
      });
      og.addEventListener('change', function(){
        var v = !!og.checked;
        if (window.S && window.S.cfg) window.S.cfg.gaming_mode = v;
        fetch('/api/config', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({gaming_mode: v})}).catch(function(){});
      });
      card.appendChild(ce('div', 'hint',
        'الميكروفون يسمع «يا دزاي» أو «يا وكيل». إذا تعذّر التعرف المستمر بالمتصفح يتحوّل للتسجيل وإرسال المقاطع لـWhisper (Cloudflare) لتفريغها. كل أمر يُنفَّذ بعد موافقتك، والتثبيت/الحذف عبر winget لا يتم إلا من بطاقة الموافقة. الوضع الاستباقي يقرأ عنوان النافذة الحالية فقط كل دورة، ويأخذ لقطة فقط إذا كان السياق يستاهل، ولا يقترح مرتين لنفس الحالة ولا أثناء الألعاب.'));
      var saveBtn = $('saveCfg');
      var anchor = saveBtn && saveBtn.closest ? saveBtn.closest('.card') : null;
      if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(card, anchor);
      else settingsTab.appendChild(card);
      updateMuteUI();
      updateProactiveUI();
    }
  }

  function wireMainWraps(){
    if (IS_FLOAT) return;
    var origApplyReply = window.applyReply;
    if (typeof origApplyReply === 'function') {
      window.applyReply = function(d){
        var res = origApplyReply.apply(this, arguments);
        d = d || {};
        if (d.pending && d.pending.length) {
          LS.replyExpr = '';
          setVisual('approval', 'بانتظار موافقتك');
        } else if (d.reply) {
          LS.replyExpr = d.expression || 'happy';
          LS.replyExprAt = Date.now();
          setVisual('done', 'خلصت ✓');
          if (LS.voiceSession) handleSpokenReply(d.reply);
        }
        return res;
      };
    }
    var origSpeak = window.speak;
    if (typeof origSpeak === 'function') {
      window.speak = function(text){
        if (window.S && window.S._dd36SuppressSpeak) return;
        return origSpeak(text);
      };
    }
    var origSendChat = window.sendChat;
    if (typeof origSendChat === 'function') {
      window.sendChat = function(forcedText){
        setVisual('thinking', 'أفكر…');
        return origSendChat.apply(this, arguments);
      };
    }
    var origHandle = window.handleEvent;
    window.handleEvent = function(ev){
      if (ev && ev.id && ev.id > LS.eventSeq) LS.eventSeq = ev.id;
      handleEvent36(ev);
      if (typeof origHandle === 'function') return origHandle(ev);
    };
    var origLoadState = window.loadState;
    if (typeof origLoadState === 'function') {
      window.loadState = async function(){
        var r = await origLoadState.apply(this, arguments);
        try {
          if (window.S && window.S.cfg && !window.S.locked) {
            applyStateData({cfg: window.S.cfg, name: window.S.name,
                            float_window: window.S.floatWindow,
                            transcribe_ready: window.S.transcribeReady,
                            windows_user: window.S.windowsUser});
            if (window.S.floatWindow === undefined) {
              fetch('/api/state').then(function(x){ return x.json(); }).then(function(d){
                if (d && !d.locked) applyStateData(d);
              }).catch(function(){});
            }
          }
        } catch(e){}
        injectMainUI();
        return r;
      };
    }
  }

  // ---------------------------------------------------------- صفحة الشخصية العائمة
  function wireFloat(){
    function showMain(){
      fetch('/api/window', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({action: 'show'})}).catch(function(){});
    }
    var open = $('floatOpen');
    if (open) open.onclick = showMain;
    var bubble = $('floatBubble');
    if (bubble) bubble.onclick = showMain;
    var mute = $('floatMute');
    if (mute) mute.onclick = function(){ toggleMute(); };
    async function pollFloat(){
      try {
        var r = await fetch('/api/poll?since=' + LS.eventSeq);
        var d = await r.json();
        if (d && !d.locked) {
          (d.events || []).forEach(function(ev){
            if (ev.id && ev.id > LS.eventSeq) LS.eventSeq = ev.id;
            handleEvent36(ev);
          });
        }
      } catch(e){}
      setTimeout(pollFloat, 1200);
    }
    if (!LS.floatPollStarted) {
      LS.floatPollStarted = true;
      setTimeout(pollFloat, 400);
    }
  }

  // ---------------------------------------------------------- مفاتيح الكيبورد
  doc.addEventListener('keydown', function(e){
    if (e.ctrlKey && e.altKey && (e.key === 'm' || e.key === 'M' || e.code === 'KeyM')) {
      e.preventDefault();
      toggleMute();
    }
  });

  // ---------------------------------------------------------- بدء التشغيل
  async function initFloat(){
    try {
      var r = await fetch('/api/state');
      var d = await r.json();
      if (d && !d.locked) applyStateData(d);
    } catch(e){}
    setInterval(function(){
      fetch('/api/state').then(function(r){ return r.json(); }).then(function(d){
        if (d && !d.locked) {
          var oldMuted = LS.muted;
          LS.name = d.name || d.windows_user || LS.name;
          LS.floatWindow = !!d.float_window;
          LS.transcribeReady = !!d.transcribe_ready;
          LS.voiceReply = !!(d.cfg && d.cfg.voice_reply);
          if (oldMuted !== !!d.cfg.wake_muted) { LS.muted = !!d.cfg.wake_muted; syncWake(); }
          updateMuteUI();
        }
      }).catch(function(){});
    }, 8000);
    updateMuteUI();
    syncWake();
  }

  if (IS_FLOAT) {
    wireFloat();
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', initFloat);
    else initFloat();
  } else {
    wireMainWraps();
    function bootMain(){
      injectMainUI();
      setTimeout(function(){
        if (window.S && !window.S.locked) {
          if (window.S.floatWindow === undefined || window.S.transcribeReady === undefined) {
            fetch('/api/state').then(function(r){ return r.json(); }).then(function(d){
              if (d && !d.locked) applyStateData(d);
            }).catch(function(){});
          } else {
            applyStateData({cfg: window.S.cfg || {}, name: window.S.name,
                            float_window: window.S.floatWindow,
                            transcribe_ready: window.S.transcribeReady});
          }
        }
      }, 1500);
    }
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', bootMain);
    else bootMain();
  }
})();
