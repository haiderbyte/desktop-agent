/* DazaiDesktop 4.2 — الشخصية الدائرية: قناع دائري (border-radius: 50%) مع object-fit: cover
   وحلقة نعناعية رقيقة للشخصية الرئيسية والعائمة وشاشة الترحيب والصور المصغّرة، مع بقاء
   تعبيرات الوجه وطبقة الفم/العينين وحركة الرأس تعمل داخل القناع الدائري.
   وأيضًا بطاقة خطأ الأداة: لو فشلت أداة تظهر بطاقة «فشل تشغيل الأداة» مع السبب الحقيقي
   بدل النص الطويل.
   تُحمَّل بعد ui_v41.js في الصفحة الرئيسية، وبعد ui_v39.js في /float. */
(function(){
  'use strict';
  var doc = document;
  var IS_FLOAT = !!window.__DAZAI_FLOAT__;

  (function injectStyle(){
    if (doc.getElementById('dd42Style')) return;
    var style = doc.createElement('style');
    style.id = 'dd42Style';
    style.textContent = [
      ':root{--dd42-ring:var(--accent,#58d7a5)}',
      /* الشخصية الرئيسية: إطار دائري بحلقة نعناعية رقيقة */
      '.mascotWrap{height:auto;min-height:136px;border-radius:0;background:transparent;overflow:visible;padding:4px 0 2px}',
      '.mascotWrap .dd37-frame{width:124px;height:124px;max-width:100%;border-radius:50%;overflow:hidden;border:2px solid var(--dd42-ring);box-shadow:0 0 0 3px rgba(88,215,165,.12),0 8px 22px rgba(0,0,0,.28);background:#0b1a13;box-sizing:border-box}',
      '.mascotWrap .dd37-frame>img{width:100%;height:100%;max-width:none;max-height:none;object-fit:cover;object-position:50% 50%;display:block;border-radius:50%}',
      /* الشخصية العائمة على سطح المكتب: الوجه ظاهر دائمًا (حتى صورة happy العريضة) */
      '#floatStage{width:104px;height:104px;border-radius:50%}',
      '#floatStage .dd37-frame{width:96px;height:96px;border-radius:50%;overflow:hidden;border:2px solid var(--dd42-ring);box-shadow:0 0 0 3px rgba(88,215,165,.14);box-sizing:border-box;background:var(--panel2,#0b1a13)}',
      '#floatStage .dd37-frame>img{width:100%;height:100%;object-fit:cover;object-position:100% 50%;display:block;border-radius:50%}',
      '#floatChar{border-radius:50%!important;object-fit:cover;object-position:100% 50%}',
      /* حلقة النبض تصير دائرية مثل الشخصية */
      '.dd36-ring{border-radius:50%!important}',
      '.mascotWrap .dd36-ring{inset:auto;left:50%;top:50%;width:136px;height:136px;margin:-68px 0 0 -68px}',
      '#floatStage .dd36-ring{inset:0}',
      /* الصورة المصغّرة (شعار التطبيق أعلى الشريط الجانبي، وصورة شاشة القفل) */
      '.brand img,.lockBox img{border-radius:50%!important;object-fit:cover;border:2px solid var(--dd42-ring)!important}',
      /* شاشة الترحيب */
      '.dd39-onbCharWrap{width:176px;height:176px;border-radius:50%;border:1px solid var(--line);box-shadow:0 0 0 3px rgba(88,215,165,.10)}',
      '.dd39-onbChar{width:100%;height:100%;object-fit:cover;object-position:100% 50%;border-radius:50%;border:2px solid var(--dd42-ring);box-sizing:border-box;background:#0b1a13}',
      /* صورة happy العريضة (260×145): نركّز الوجه داخل الدائرة ونضبط إحداثيات الفم والعينين */
      '.mascotWrap .dd37-frame[data-face="wide"]>img,#floatStage .dd37-frame[data-face="wide"]>img{object-position:100% 50%}',
      '.mascotWrap .dd37-frame[data-face="wide"],#floatStage .dd37-frame[data-face="wide"]{--m-x:67.7%;--m-y:79.5%;--m-w:9%;--m-h:1.8%;--e-lx:62.7%;--e-rx:71.3%;--e-y:70.5%;--e-w:4.7%}',
      '@media (prefers-reduced-motion: reduce){.mascotWrap .dd37-frame,#floatStage .dd37-frame{animation:none}}',
      /* بطاقة فشل الأداة (بدل النص الطويل) */
      '.dd42-failCard{background:rgba(180,87,87,.13);border:1px solid #b45757;border-radius:12px;padding:9px 11px;margin:7px 0;font-size:12.5px;line-height:1.7}',
      '.dd42-failHead{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:3px}',
      '.dd42-failTitle{color:#f2a3a3;font-weight:700;font-size:12.5px}',
      '.dd42-failTool{font-size:11px;color:var(--muted,#8fb3a2);border:1px solid var(--line,#1f4436);border-radius:99px;padding:1px 8px}',
      '.dd42-failWhy{color:var(--ink,#e9f4ee);word-break:break-word}',
      '.dd42-failCard details{margin-top:5px}',
      '.dd42-failCard summary{cursor:pointer;font-size:11.5px;color:var(--muted,#8fb3a2)}',
      '.dd42-failCard pre{margin:5px 0 0;padding:7px 9px;background:#060f0b;border:1px solid var(--line,#1f4436);border-radius:8px;direction:ltr;text-align:left;font-family:Consolas,monospace;font-size:11.5px;line-height:1.6;white-space:pre-wrap;max-height:150px;overflow:auto}',
      '.dd42-failTrim{display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}'
    ].join('\n');
    (doc.head || doc.documentElement).appendChild(style);
  })();

  if (IS_FLOAT) return;

  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function failReason(x){
    var t = String((x && (x.error || x.result)) || '');
    var m = t.match(/خطأ PowerShell:\s*([^\n]+)/);
    if (m) return ('خطأ PowerShell: ' + m[1]).trim().slice(0, 240);
    return t.replace(/\s+/g, ' ').trim().slice(0, 240);
  }
  function failCard(x){
    var card = ce('div', 'dd42-failCard');
    var head = ce('div', 'dd42-failHead');
    head.appendChild(ce('span', 'dd42-failTitle', 'فشل تشغيل الأداة'));
    head.appendChild(ce('span', 'dd42-failTool', (x && (x.name_ar || x.name)) || 'أداة'));
    card.appendChild(head);
    var reason = failReason(x);
    card.appendChild(ce('div', 'dd42-failWhy', 'السبب: ' + (reason || 'خطأ غير معروف')));
    if (x && x.hint) card.appendChild(ce('div', 'dd42-failWhy', 'اقتراح التصحيح: ' + String(x.hint).slice(0, 240)));
    var full = String((x && x.result) || '');
    if (full && full.length > reason.length + 20) {
      var det = ce('details');
      det.appendChild(ce('summary', '', 'تفاصيل الخطأ'));
      det.appendChild(ce('pre', '', full.slice(0, 1200)));
      card.appendChild(det);
    }
    return card;
  }
  function hookFailureCards(){
    var orig = window.addMsg;
    if (typeof orig !== 'function' || orig.__dd42Hooked) return;
    var wrapped = function(who, text, tools){
      var res = orig.apply(this, arguments);
      try {
        if (!tools || !tools.length) return res;
        var failed = [];
        for (var i = 0; i < tools.length; i++) {
          var x = tools[i];
          if (!x || x.approved === false) continue;
          if (x.failed === true || x.ok === false) failed.push(x);
        }
        if (!failed.length) return res;
        var box = doc.getElementById('messages');
        var last = box ? box.lastElementChild : null;
        if (!last) return res;
        var anchorEl = last.querySelector('.msgActivity') || last.querySelector('.msgToolsSummary');
        failed.forEach(function(x){
          var card = failCard(x);
          if (anchorEl && anchorEl.parentNode === last) last.insertBefore(card, anchorEl);
          else last.appendChild(card);
        });
        var resEls = last.querySelectorAll('.fx-cres');
        for (var r = 0; r < resEls.length; r++) {
          var el = resEls[r];
          var t = el.textContent || '';
          if (/فشل تشغيل الأداة|تعذّر تنفيذ الأمر|خطأ PowerShell/.test(t)) {
            var short = failReason({ result: t });
            el.textContent = short || t.slice(0, 160);
            el.classList.add('dd42-failTrim');
          }
        }
      } catch(e){}
      return res;
    };
    wrapped.__dd42Hooked = true;
    window.addMsg = wrapped;
  }

  try {
    var aboutEl = doc.getElementById('aboutText');
    if (aboutEl) aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 4.2');
  } catch(e){}

  try { hookFailureCards(); } catch(e){}
  try {
    var origLoad = window.loadState;
    if (typeof origLoad === 'function' && !origLoad.__dd42Hooked) {
      var wLoad = async function(){
        var r = await origLoad.apply(this, arguments);
        try { hookFailureCards(); } catch(e){}
        return r;
      };
      wLoad.__dd42Hooked = true;
      window.loadState = wLoad;
    }
  } catch(e){}

  window.DD42 = { version: '4.2.0', circular: true, failCards: true };
})();
