/* DazaiDesktop 4.1 — شات غني: حجم الخط + Markdown منظّم + بطاقات وخيارات وأزرار من JSON.
   1) تحكم بحجم الخط: أزرار − / + في رأس المحادثة وشريط في الإعدادات (12–24) يُحفظ في config.json.
   2) عرض Markdown في ردود المساعد: عناوين، قوائم، عريض/مائل، كود داخلي، جداول، وكتل كود مع زر نسخ.
   3) كتل ```card و```options (JSON بسيط) تتحول إلى بطاقة أنيقة أو أزرار خيارات بدون HTML من النموذج.
   تُحمَّل بعد ui_v40.js. */
(function(){
  'use strict';
  if (window.__DAZAI_FLOAT__) return;
  var doc = document;
  var S = window.S || null;
  var MIN_FS = 12, MAX_FS = 24, DEF_FS = 15;

  function $(id){ return doc.getElementById(id); }
  function ce(tag, cls, text){
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }
  function esc(s){
    return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }
  function clampFs(v){
    var n = parseInt(v, 10);
    if (isNaN(n)) n = DEF_FS;
    return Math.max(MIN_FS, Math.min(MAX_FS, n));
  }
  function currentFs(){
    if (S && S.cfg && S.cfg.font_size) return clampFs(S.cfg.font_size);
    return DEF_FS;
  }

  // ---------------------------------------------------------------- الأنماط
  (function injectStyle(){
    if ($('dd41Style')) return;
    var style = doc.createElement('style');
    style.id = 'dd41Style';
    style.textContent = [
      ':root{--dd41-fs:14px}',
      '#messages .msg{font-size:var(--dd41-fs, 14px);line-height:1.85}',
      '#messages .msg.dd41-md{white-space:normal}',
      '.dd41-md p{margin:0 0 8px}',
      '.dd41-md p:last-child{margin-bottom:0}',
      '.dd41-md h4,.dd41-md h5,.dd41-md h6{margin:10px 0 6px;font-weight:700;color:var(--ink);line-height:1.5}',
      '.dd41-md h4{font-size:1.12em}',
      '.dd41-md h5{font-size:1.04em}',
      '.dd41-md h6{font-size:0.98em;color:var(--muted)}',
      '.dd41-md ul,.dd41-md ol{margin:4px 0 8px;padding-right:20px;padding-left:0}',
      '.dd41-md li{margin:2px 0;line-height:1.8}',
      '.dd41-md code{font-family:Consolas,monospace;direction:ltr;unicode-bidi:embed;background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:1px 5px;font-size:0.9em}',
      '.dd41-md blockquote{margin:6px 0;padding:4px 10px;border-right:3px solid var(--accent);color:var(--muted)}',
      '.dd41-md hr{border:0;border-top:1px solid var(--line);margin:10px 0}',
      '.dd41-md a{color:var(--accent);text-decoration:underline;text-underline-offset:2px}',
      '.dd41-md table{border-collapse:collapse;width:100%;margin:8px 0;font-size:0.94em}',
      '.dd41-md th,.dd41-md td{border:1px solid var(--line);padding:6px 9px;text-align:right;vertical-align:top}',
      '.dd41-md th{background:var(--panel2);font-weight:700;color:var(--accent)}',
      '.dd41-code{background:#060f0b;border:1px solid var(--line);border-radius:10px;margin:8px 0;overflow:hidden}',
      '.dd41-codeHead{display:flex;justify-content:space-between;align-items:center;padding:4px 10px;background:var(--panel2);border-bottom:1px solid var(--line);font-size:11px;color:var(--muted);direction:ltr}',
      '.dd41-codeHead button{padding:2px 8px;font-size:11px;border-radius:6px}',
      '.dd41-code pre{margin:0;padding:10px 12px;overflow:auto;direction:ltr;text-align:left;font-family:Consolas,monospace;font-size:12.5px;line-height:1.65;white-space:pre}',
      '.dd41-card{background:var(--panel2);border:1px solid var(--accent);border-radius:13px;padding:12px 13px;margin:8px 0}',
      '.dd41-cardTop{display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
      '.dd41-cardTitle{font-weight:700;font-size:1.04em;color:var(--ink)}',
      '.dd41-cardTag{font-size:10.5px;border-radius:99px;padding:1px 8px;border:1px solid var(--accent);color:var(--accent);white-space:nowrap}',
      '.dd41-cardSub{font-size:0.9em;color:var(--muted);line-height:1.7;margin-top:3px}',
      '.dd41-cardLines{margin:6px 0 0;padding-right:18px;font-size:0.94em;line-height:1.8}',
      '.dd41-cardItems{display:flex;flex-direction:column;gap:6px;margin-top:8px}',
      '.dd41-cardItem{border:1px solid var(--line);border-radius:10px;padding:7px 10px;background:var(--panel)}',
      '.dd41-cardItemT{font-weight:600;font-size:0.95em}',
      '.dd41-cardItemX{font-size:0.88em;color:var(--muted);line-height:1.7;margin-top:2px}',
      '.dd41-cardActions{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}',
      '.dd41-cardActions button{padding:6px 12px;font-size:12.5px}',
      '.dd41-cardActions button.pri{border-color:var(--accent)}',
      '.dd41-opts{display:flex;flex-direction:column;gap:6px;margin:8px 0}',
      '.dd41-opt{text-align:right;padding:8px 11px;border-radius:10px;font-size:0.95em;line-height:1.6;white-space:normal}',
      '.dd41-opt:hover{border-color:var(--accent)}',
      '.dd41-fontBtns{display:inline-flex;gap:4px;align-items:center}',
      '.dd41-fontBtns button{padding:2px 8px;font-size:12px}',
      '.dd41-fontVal{font-size:11px;color:var(--muted);min-width:26px;text-align:center}'
    ].join('\n');
    (doc.head || doc.documentElement).appendChild(style);
  })();

  function applyFontSize(px, save){
    var fs = clampFs(px);
    doc.documentElement.style.setProperty('--dd41-fs', fs + 'px');
    if (S && S.cfg) S.cfg.font_size = fs;
    var rng = $('dd41FontRange');
    if (rng) rng.value = fs;
    var lab = $('dd41FontVal');
    if (lab) lab.textContent = fs + 'px';
    var head = $('dd41FontValHead');
    if (head) head.textContent = fs + '';
    if (save && typeof window.post === 'function') {
      window.post('/api/config', {font_size: fs}).catch(function(){});
    }
    return fs;
  }

  // ---------------------------------------------------------------- Markdown
  function inlineFmt(s){
    var codes = [];
    s = s.replace(/`([^`]+)`/g, function(_, c){
      codes.push(c);
      return '\u0001' + (codes.length - 1) + '\u0001';
    });
    s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!،؛؟]|$)/g, '$1<em>$2</em>');
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, function(_, t, u){
      return '<a href="' + u + '" target="_blank" rel="noopener">' + t + '</a>';
    });
    s = s.replace(/\u0001(\d+)\u0001/g, function(_, i){
      return '<code>' + codes[parseInt(i, 10)] + '</code>';
    });
    return s;
  }

  function mdRender(text){
    var comps = [];
    var lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
    var out = [];
    var i = 0;
    function nextComp(type, data){
      var id = 'c' + comps.length + '_' + Math.random().toString(36).slice(2, 7);
      comps.push({id: id, type: type, data: data});
      return '<div class="dd41-comp" data-comp="' + id + '"></div>';
    }
    function tryJson(raw){
      try { return JSON.parse(raw); } catch(e) {
        try { return JSON.parse(raw.replace(/,\s*([}\]])/g, '$1')); } catch(e2){ return null; }
      }
    }
    while (i < lines.length) {
      var line = lines[i];
      var fence = line.match(/^\s*```\s*([A-Za-z0-9_+-]*)\s*$/);
      if (fence) {
        var lang = (fence[1] || '').toLowerCase();
        var buf = [];
        i++;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) { buf.push(lines[i]); i++; }
        i++;
        var raw = buf.join('\n');
        var handled = false;
        if (lang === 'card' || lang === 'options' || lang === 'choices' || lang === 'buttons' || lang === 'json' || lang === 'table') {
          var obj = tryJson(raw);
          if (obj && typeof obj === 'object') {
            var t = lang;
            if (lang === 'json') t = String(obj.type || obj.kind || '').toLowerCase();
            if (t === 'card' || (t === '' && (obj.title || obj.items || obj.actions))) { out.push(nextComp('card', obj)); handled = true; }
            else if (t === 'options' || t === 'choices' || t === 'buttons') { out.push(nextComp('options', obj)); handled = true; }
            else if (t === 'table') { out.push(nextComp('table', obj)); handled = true; }
          }
        }
        if (!handled) {
          out.push('<div class="dd41-code"><div class="dd41-codeHead"><span>' + esc(lang || 'code') +
                   '</span><button type="button" class="dd41-copy small">نسخ</button></div><pre><code>' +
                   esc(raw) + '</code></pre></div>');
        }
        continue;
      }
      if (!line.trim()) { i++; continue; }
      // جدول Markdown
      if (line.indexOf('|') !== -1 && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(lines[i + 1])) {
        var cells = function(l){
          var t = l.trim();
          if (t.charAt(0) === '|') t = t.slice(1);
          if (t.charAt(t.length - 1) === '|') t = t.slice(0, -1);
          return t.split('|').map(function(x){ return x.trim(); });
        };
        var head = cells(line);
        i += 2;
        var rows = [];
        while (i < lines.length && lines[i].indexOf('|') !== -1 && lines[i].trim()) { rows.push(cells(lines[i])); i++; }
        var html = '<table><thead><tr>' + head.map(function(c){ return '<th>' + inlineFmt(esc(c)) + '</th>'; }).join('') + '</tr></thead><tbody>';
        rows.forEach(function(r){
          html += '<tr>' + r.map(function(c){ return '<td>' + inlineFmt(esc(c)) + '</td>'; }).join('') + '</tr>';
        });
        html += '</tbody></table>';
        out.push(html);
        continue;
      }
      var hm = line.match(/^(#{1,4})\s+(.+)$/);
      if (hm) {
        var lvl = Math.min(6, 3 + hm[1].length);
        out.push('<h' + lvl + '>' + inlineFmt(esc(hm[2].trim())) + '</h' + lvl + '>');
        i++;
        continue;
      }
      if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { out.push('<hr>'); i++; continue; }
      if (/^\s*>\s?/.test(line)) {
        var qbuf = [];
        while (i < lines.length && /^\s*>\s?/.test(lines[i])) { qbuf.push(lines[i].replace(/^\s*>\s?/, '')); i++; }
        out.push('<blockquote>' + inlineFmt(esc(qbuf.join(' '))) + '</blockquote>');
        continue;
      }
      if (/^\s*([-*+]|\d+[.)])\s+/.test(line)) {
        var ordered = /^\s*\d+[.)]\s+/.test(line);
        var items = [];
        while (i < lines.length && /^\s*([-*+]|\d+[.)])\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*([-*+]|\d+[.)])\s+/, ''));
          i++;
        }
        var tag = ordered ? 'ol' : 'ul';
        out.push('<' + tag + '>' + items.map(function(x){ return '<li>' + inlineFmt(esc(x)) + '</li>'; }).join('') + '</' + tag + '>');
        continue;
      }
      // فقرة: حتى سطر فاضي أو بداية عنصر خاص
      var pbuf = [];
      while (i < lines.length && lines[i].trim() &&
             !/^\s*```/.test(lines[i]) && !/^(#{1,4})\s+/.test(lines[i]) &&
             !/^\s*>\s?/.test(lines[i]) && !/^\s*([-*+]|\d+[.)])\s+/.test(lines[i])) {
        if (lines[i].indexOf('|') !== -1 && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(lines[i + 1])) break;
        pbuf.push(lines[i]);
        i++;
      }
      if (pbuf.length) out.push('<p>' + pbuf.map(function(x){ return inlineFmt(esc(x)); }).join('<br>') + '</p>');
      else i++;
    }
    return {html: out.join(''), comps: comps};
  }

  // ---------------------------------------------------------------- المكوّنات
  function doSend(text){
    var t = String(text || '').trim();
    if (!t) return;
    if (typeof window.switchTab === 'function') window.switchTab('chat');
    if (typeof window.sendChat === 'function') { window.sendChat(t); return; }
    var box = $('box'), btn = $('sendBtn');
    if (box) box.value = t;
    if (btn) btn.click();
  }

  function actionButton(a){
    if (!a || typeof a !== 'object') return null;
    var label = String(a.label || a.title || a.text || a.name || '').trim();
    if (!label) return null;
    var b = ce('button', a.pri ? 'small pri' : 'small', label);
    b.type = 'button';
    b.onclick = function(){
      if (a.url && /^https?:\/\//i.test(String(a.url))) {
        try { window.open(String(a.url), '_blank', 'noopener'); } catch(e){}
        return;
      }
      if (a.copy) {
        try { if (navigator.clipboard) navigator.clipboard.writeText(String(a.copy)); } catch(e){}
        b.textContent = 'تم النسخ';
        setTimeout(function(){ b.textContent = label; }, 1200);
        return;
      }
      if (a.tool || (a.action === 'tool' && a.name)) {
        var tname = a.tool || a.name;
        if (typeof window.quickTool === 'function') window.quickTool(tname, (a.args && typeof a.args === 'object') ? a.args : {});
        return;
      }
      doSend(a.send != null ? a.send : (a.value != null ? a.value : label));
    };
    return b;
  }

  function renderCard(el, data){
    el.textContent = '';
    var card = ce('div', 'dd41-card');
    var top = ce('div', 'dd41-cardTop');
    if (data.title) top.appendChild(ce('span', 'dd41-cardTitle', String(data.title)));
    if (data.tag) top.appendChild(ce('span', 'dd41-cardTag', String(data.tag)));
    if (top.childNodes.length) card.appendChild(top);
    if (data.subtitle || data.sub) card.appendChild(ce('div', 'dd41-cardSub', String(data.subtitle || data.sub)));
    if (Array.isArray(data.lines) && data.lines.length) {
      var ul = ce('ul', 'dd41-cardLines');
      data.lines.forEach(function(l){ ul.appendChild(ce('li', '', String(l))); });
      card.appendChild(ul);
    }
    if (Array.isArray(data.items) && data.items.length) {
      var box = ce('div', 'dd41-cardItems');
      data.items.forEach(function(it){
        if (it == null) return;
        if (typeof it !== 'object') it = {text: String(it)};
        var row = ce('div', 'dd41-cardItem');
        if (it.title) row.appendChild(ce('div', 'dd41-cardItemT', String(it.title)));
        if (it.text || it.value) row.appendChild(ce('div', 'dd41-cardItemX', String(it.text || it.value)));
        if (it.tag) row.appendChild(ce('span', 'dd41-cardTag', String(it.tag)));
        box.appendChild(row);
      });
      card.appendChild(box);
    }
    var acts = data.actions || data.buttons || [];
    if (Array.isArray(acts) && acts.length) {
      var ab = ce('div', 'dd41-cardActions');
      acts.forEach(function(a){ var b = actionButton(a); if (b) ab.appendChild(b); });
      if (ab.childNodes.length) card.appendChild(ab);
    }
    el.appendChild(card);
  }

  function renderOptions(el, data){
    el.textContent = '';
    if (!data || typeof data !== 'object') data = {options: data};
    var wrap = ce('div');
    if (data.title) wrap.appendChild(ce('div', 'dd41-cardTitle', String(data.title)));
    if (data.subtitle) wrap.appendChild(ce('div', 'dd41-cardSub', String(data.subtitle)));
    var list = ce('div', 'dd41-opts');
    var opts = data.options || data.choices || data.buttons || data.items || [];
    if (Array.isArray(opts)) {
      opts.forEach(function(o){
        if (o == null) return;
        if (typeof o !== 'object') o = {label: String(o), send: String(o)};
        var label = String(o.label || o.title || o.send || o.value || '').trim();
        if (!label) return;
        var b = ce('button', 'dd41-opt', label + (o.desc || o.hint ? ' — ' + String(o.desc || o.hint) : ''));
        b.type = 'button';
        b.onclick = function(){ doSend(o.send != null ? o.send : (o.value != null ? o.value : label)); };
        list.appendChild(b);
      });
    }
    wrap.appendChild(list);
    el.appendChild(wrap);
  }

  function renderTable(el, data){
    el.textContent = '';
    var cols = Array.isArray(data.columns) ? data.columns : [];
    var rows = Array.isArray(data.rows) ? data.rows : [];
    if (!cols.length && rows.length && Array.isArray(rows[0])) {
      cols = rows[0].map(function(_, i){ return String(i + 1); });
      rows = rows.slice(1);
    }
    var t = ce('table');
    if (cols.length) {
      var thead = ce('thead');
      var trh = ce('tr');
      cols.forEach(function(c){ trh.appendChild(ce('th', '', String(c))); });
      thead.appendChild(trh);
      t.appendChild(thead);
    }
    var tb = ce('tbody');
    rows.forEach(function(r){
      var tr = ce('tr');
      (Array.isArray(r) ? r : [r]).forEach(function(c){ tr.appendChild(ce('td', '', String(c))); });
      tb.appendChild(tr);
    });
    t.appendChild(tb);
    el.appendChild(t);
  }

  function renderBody(body, text){
    var r = mdRender(text);
    body.innerHTML = r.html;
    body.classList.add('dd41-md');
    var map = {};
    r.comps.forEach(function(c){ map[c.id] = c; });
    Array.prototype.forEach.call(body.querySelectorAll('[data-comp]'), function(el){
      var c = map[el.getAttribute('data-comp')];
      if (!c) return;
      try {
        if (c.type === 'card') renderCard(el, c.data);
        else if (c.type === 'options') renderOptions(el, c.data);
        else if (c.type === 'table') renderTable(el, c.data);
      } catch(e){ el.textContent = ''; }
    });
    Array.prototype.forEach.call(body.querySelectorAll('.dd41-code'), function(box){
      var btn = box.querySelector('.dd41-copy');
      var code = box.querySelector('code');
      if (btn && code) {
        btn.onclick = function(){
          try { if (navigator.clipboard) navigator.clipboard.writeText(code.textContent || ''); } catch(e){}
          btn.textContent = 'تم النسخ';
          setTimeout(function(){ btn.textContent = 'نسخ'; }, 1200);
        };
      }
    });
  }

  // ---------------------------------------------------------------- التحكم بالخط
  function addHeaderButtons(){
    if ($('dd41FontBtns')) return;
    var head = doc.querySelector('.chatHead');
    if (!head) return;
    var wrap = ce('span', 'dd41-fontBtns');
    wrap.id = 'dd41FontBtns';
    var minus = ce('button', 'small', '−');
    minus.type = 'button';
    minus.title = 'تصغير خط المحادثة';
    var val = ce('span', 'dd41-fontVal', currentFs() + '');
    val.id = 'dd41FontValHead';
    var plus = ce('button', 'small', '+');
    plus.type = 'button';
    plus.title = 'تكبير خط المحادثة';
    minus.onclick = function(){ applyFontSize(currentFs() - 1, true); };
    plus.onclick = function(){ applyFontSize(currentFs() + 1, true); };
    wrap.appendChild(minus); wrap.appendChild(val); wrap.appendChild(plus);
    var reset = $('resetBtn');
    if (reset && reset.parentNode === head) head.insertBefore(wrap, reset);
    else head.appendChild(wrap);
  }

  function injectSettingsCard(){
    var settingsTab = $('tab-settings');
    if (!settingsTab || $('dd41Card')) return;
    var saveBtn = $('saveCfg');
    var anchor = saveBtn && saveBtn.closest ? saveBtn.closest('.card') : null;
    var parent = (anchor && anchor.parentNode) ? anchor.parentNode : settingsTab;
    var card = ce('div', 'card');
    card.id = 'dd41Card';
    card.appendChild(ce('h3', '', 'حجم الخط والشات الغني'));
    var row = ce('div', 'row');
    var lab = ce('span', 'smallText', 'حجم خط المحادثة');
    var rng = ce('input');
    rng.type = 'range';
    rng.min = String(MIN_FS); rng.max = String(MAX_FS); rng.step = '1';
    rng.id = 'dd41FontRange';
    rng.style.maxWidth = '220px';
    rng.value = String(currentFs());
    var val = ce('span', 'dd41-fontVal', currentFs() + 'px');
    val.id = 'dd41FontVal';
    var minus = ce('button', 'small', 'تصغير');
    minus.type = 'button';
    var plus = ce('button', 'small', 'تكبير');
    plus.type = 'button';
    rng.oninput = function(){ applyFontSize(rng.value, false); };
    rng.onchange = function(){ applyFontSize(rng.value, true); };
    minus.onclick = function(){ applyFontSize(currentFs() - 1, true); };
    plus.onclick = function(){ applyFontSize(currentFs() + 1, true); };
    row.appendChild(lab); row.appendChild(minus); row.appendChild(rng); row.appendChild(plus); row.appendChild(val);
    card.appendChild(row);
    card.appendChild(ce('div', 'hint',
      'الشات الغني: ردود المساعد تُعرض بتنسيق Markdown منظّم (عناوين، قوائم، جداول، كود مع زر نسخ)، ' +
      'وكتل ```card و```options تتحول إلى بطاقة أنيقة أو أزرار خيارات قابلة للنقر. يُحفظ حجم الخط في إعداداتك.'));
    parent.insertBefore(card, anchor || null);
  }

  // ---------------------------------------------------------------- الربط
  function hookMain(){
    var origAdd = window.addMsg;
    if (typeof origAdd === 'function' && !origAdd.__dd41Hooked) {
      var wAdd = function(who, text, tools){
        var res = origAdd.apply(this, arguments);
        try {
          if (who === 'bot' || who === 'user') {
            var box = doc.getElementById('messages');
            var last = box ? box.lastElementChild : null;
            var body = last ? last.firstElementChild : null;
            if (body && typeof text === 'string') renderBody(body, text);
          }
        } catch(e){}
        return res;
      };
      wAdd.__dd41Hooked = true;
      window.addMsg = wAdd;
    }
    var origLoad = window.loadState;
    if (typeof origLoad === 'function' && !origLoad.__dd41Hooked) {
      var wLoad = async function(){
        var r = await origLoad.apply(this, arguments);
        try {
          if (S && S.cfg && S.cfg.font_size) applyFontSize(S.cfg.font_size, false);
          addHeaderButtons();
          injectSettingsCard();
        } catch(e){}
        return r;
      };
      wLoad.__dd41Hooked = true;
      window.loadState = wLoad;
    }
    try {
      var aboutEl = $('aboutText');
      if (aboutEl) aboutEl.textContent = aboutEl.textContent.replace(/DazaiDesktop\s+[0-9.]+/, 'DazaiDesktop 4.1');
    } catch(e){}
  }

  function boot41(){
    applyFontSize(currentFs(), false);
    hookMain();
  }
  boot41();
  window.DD41 = {
    version: '4.1.0',
    mdRender: mdRender,
    applyFontSize: applyFontSize,
    renderBody: renderBody
  };
})();
