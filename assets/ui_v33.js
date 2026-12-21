/* DazaiDesktop 3.3 — طبقة الواجهة: صفحة «الربط»، بطاقات موافقة جديدة أوضح،
   وبطاقة ربط التطبيقات داخل المحادثة. تُحمّل بعد ui_extra.js ولا تعدّل ui.html. */
(function(){
  'use strict';

  var S = window.S;
  if (!S) return;

  S.connectors = S.connectors || [];
  S.connMsgs = S.connMsgs || {};

  function ce(tag, cls, text){
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }

  // ---------------------------------------------------------------- أنماط
  var style = document.createElement('style');
  style.textContent = [
    '.connWrap{display:flex;flex-direction:column;gap:10px}',
    '.connCard{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:14px 15px;transition:border-color .15s,box-shadow .15s}',
    '.connCard:hover{border-color:var(--accent)}',
    '.connCard.connected{border-color:var(--accent)}',
    '.connCard.flash{box-shadow:0 0 0 2px var(--accent);animation:cxFlash .9s ease-out}',
    '@keyframes cxFlash{0%{box-shadow:0 0 0 6px rgba(90,215,166,.35)}100%{box-shadow:0 0 0 0 rgba(90,215,166,0)}}',
    '.connHead{display:flex;align-items:center;gap:11px}',
    '.connMark{width:40px;height:40px;flex:none;border-radius:12px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;color:#fff;letter-spacing:.3px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.14)}',
    '.connTitles{flex:1;min-width:0}',
    '.connName{font-size:14.5px;font-weight:700;color:var(--ink)}',
    '.connDesc{font-size:12.5px;color:var(--muted);line-height:1.7;margin-top:2px}',
    '.connBadge{font-size:11px;border-radius:99px;padding:3px 10px;border:1px solid var(--line);color:var(--muted);font-weight:600;white-space:nowrap}',
    '.connBadge.on{border-color:var(--accent);color:var(--accent);background:rgba(90,215,166,.08)}',
    '.connFields{display:grid;grid-template-columns:1fr;gap:8px;margin-top:11px}',
    '.connField label{margin:0 0 4px;font-size:11.5px}',
    '.connField input{width:100%;direction:ltr;text-align:left;unicode-bidi:plaintext}',
    '.connHint{font-size:11px;color:var(--muted);margin-top:4px;line-height:1.6}',
    '.connTools{font-size:11.5px;color:var(--muted);margin-top:9px;line-height:1.65}',
    '.connActions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:11px}',
    '.connMsg{font-size:12px;line-height:1.6;margin-top:8px}',
    '.connMsg.ok{color:var(--accent)}',
    '.connMsg.err{color:var(--danger)}',
    '.connNote{background:var(--panel2);border:1px dashed var(--line);border-radius:12px;padding:10px 12px;font-size:12px;color:var(--muted);line-height:1.7}',

    /* بطاقة الموافقة الجديدة */
    '.cxCard{background:var(--panel);border:1px solid var(--warn);border-radius:18px;padding:16px 17px;font-size:13.5px;box-shadow:0 8px 26px rgba(0,0,0,.22)',
    '.cxHead{display:flex;align-items:flex-start;gap:12px}',
    '.cxIcon{width:42px;height:42px;flex:none;border-radius:13px;background:var(--panel2);border:1px solid var(--line);display:flex;align-items:center;justify-content:center;color:var(--accent)}',
    '.cxIcon svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}',
    '.cxMeta{flex:1;min-width:0}',
    '.cxKicker{font-size:11px;color:var(--warn);font-weight:700;letter-spacing:.2px}',
    '.cxTitle{font-size:15px;font-weight:700;color:var(--ink);margin-top:2px}',
    '.cxDesc{font-size:12.5px;color:var(--muted);line-height:1.7;margin-top:3px}',
    '.cxPvWrap{margin-top:12px;border:1px solid var(--line);border-radius:13px;background:var(--panel2);overflow:hidden}',
    '.cxPvLabel{font-size:11px;color:var(--muted);padding:6px 11px;border-bottom:1px solid var(--line);background:rgba(0,0,0,.12)}',
    '.cxPv{margin:0;padding:11px 12px;font-family:Consolas,"Courier New",monospace;font-size:12px;line-height:1.7;white-space:pre-wrap;word-break:break-word;max-height:190px;overflow:auto;direction:rtl;color:var(--ink)}',
    '.cxBtns{display:flex;gap:10px;align-items:center;margin-top:13px;flex-wrap:wrap}',
    '.cxBtns button{border-radius:12px;padding:10px 22px;font-size:13.5px;font-weight:600}',
    '.cxHoldHint{font-size:11px;color:var(--muted)}',
    '.cxOk{position:relative;overflow:hidden;touch-action:none;user-select:none}',
    '.cxOk .cxHoldFill{position:absolute;inset:0;background:rgba(255,255,255,.35);transform:scaleX(0);transform-origin:right center;pointer-events:none}',
    '.cxOk.holding .cxHoldFill{transform:scaleX(1)}',
    '.cxOk.done{box-shadow:0 0 0 2px var(--accent)}',

    /* بطاقة الربط داخل المحادثة */
    '.cxConnect{align-self:flex-end;max-width:86%;background:var(--panel);border:1px solid var(--accent);border-radius:18px;padding:15px 16px;box-shadow:0 8px 24px rgba(0,0,0,.2)}',
    '.cxConnect.done{border-color:var(--accent)}',
    '.cxConnect.dismissed{opacity:.6}',
    '.cxConnect .cxFields{display:grid;gap:8px;margin-top:11px}',
    '.cxConnect .cxField label{margin:0 0 4px;font-size:11.5px}',
    '.cxConnect .cxField input{width:100%;direction:ltr;text-align:left;unicode-bidi:plaintext}',
    '.cxConnect .cxMsg{font-size:12px;line-height:1.6;margin-top:8px}',
    '.cxConnect .cxMsg.err{color:var(--danger)}',
    '.cxConnect .cxMsg.ok{color:var(--accent)}',
    '.cxConnect .cxDone{font-size:13.5px;font-weight:700;color:var(--accent);margin-top:10px}',
    '.cxConnect .cxActions{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}',
    '@media (prefers-reduced-motion: reduce){.connCard.flash{animation:none}}'
  ].join('\n');
  document.head.appendChild(style);

  // ------------------------------------------------------------ تبويب الربط
  var nav = document.getElementById('nav');
  if (nav && !nav.querySelector('[data-tab="connectors"]')) {
    var btn = ce('button');
    btn.dataset.tab = 'connectors';
    btn.innerHTML = '<span class="navIcon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.1 0l3-3a5 5 0 0 0-7.1-7.1l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.1 0l-3 3a5 5 0 0 0 7.1 7.1l1.5-1.5"/></svg></span><span class="navLabel">الربط</span>';
    var settingsBtn = nav.querySelector('[data-tab="settings"]');
    if (settingsBtn) nav.insertBefore(btn, settingsBtn); else nav.appendChild(btn);
    btn.onclick = function(){ window.switchTab('connectors'); };
  }

  var main = document.querySelector('main');
  if (main && !document.getElementById('tab-connectors')) {
    var sec = ce('section', 'tab');
    sec.id = 'tab-connectors';
    var h2 = ce('h2', '', 'الربط');
    h2.style.margin = '0';
    sec.appendChild(h2);
    var note = ce('div', 'connNote', 'اربط تطبيقاتك الخارجية وسيرفر MCP. المفاتيح تُخزَّن مشفّرة على جهازك (DPAPI) ولا تظهر في config.json. كل استدعاء لأي تطبيق يمر ببطاقة موافقة (موافق/رفض) قبل أي تنفيذ.');
    sec.appendChild(note);
    var list = ce('div', 'connWrap');
    list.id = 'connList';
    list.textContent = 'جاري تحميل التطبيقات...';
    sec.appendChild(list);
    var gamesSec = document.getElementById('tab-games');
    if (gamesSec && gamesSec.parentNode) gamesSec.parentNode.insertBefore(sec, gamesSec);
    else main.appendChild(sec);
  }

  function mark(letter, color){
    var m = ce('div', 'connMark', letter || '?');
    m.style.background = color || 'var(--panel2)';
    return m;
  }

  function fieldInput(f, value){
    var wrap = ce('div', 'connField');
    var lab = ce('label', '', f.label || f.key);
    wrap.appendChild(lab);
    var inp = document.createElement('input');
    inp.type = f.secret ? 'password' : 'text';
    inp.autocomplete = 'off';
    inp.dataset.key = f.key;
    inp.dataset.secret = f.secret ? '1' : '';
    inp.placeholder = f.has_value && f.secret ? 'محفوظ مشفّرًا — اكتب واحدًا جديدًا لتغييره' : (f.placeholder || '');
    if (value != null) inp.value = value;
    wrap.appendChild(inp);
    if (f.hint) wrap.appendChild(ce('div', 'connHint', f.hint));
    return wrap;
  }

  function gatherValues(card){
    var vals = {};
    var inputs = card.querySelectorAll('input[data-key]');
    Array.prototype.forEach.call(inputs, function(inp){
      var k = inp.dataset.key;
      var v = inp.value;
      if (inp.dataset.secret) {
        if (v && v !== '••••••') vals[k] = v;
      } else {
        vals[k] = v;
      }
    });
    return vals;
  }

  function renderConnectors(){
    var box = document.getElementById('connList');
    if (!box) return;
    box.innerHTML = '';
    if (!S.connectors.length) {
      box.textContent = 'ما لقيت تطبيقات للربط.';
      return;
    }
    S.connectors.forEach(function(c){
      var card = ce('div', 'connCard' + (c.connected ? ' connected' : ''));
      card.dataset.cid = c.id;
      var head = ce('div', 'connHead');
      head.appendChild(mark(c.letter, c.color));
      var titles = ce('div', 'connTitles');
      titles.appendChild(ce('div', 'connName', c.name));
      titles.appendChild(ce('div', 'connDesc', c.description || ''));
      head.appendChild(titles);
      head.appendChild(ce('span', 'connBadge' + (c.connected ? ' on' : ''), c.connected ? 'متصل' : 'غير متصل'));
      card.appendChild(head);

      var fields = ce('div', 'connFields');
      (c.fields || []).forEach(function(f){
        fields.appendChild(fieldInput(f, f.secret ? '' : (f.value || '')));
      });
      card.appendChild(fields);

      if (c.tools && c.tools.length) {
        var names = c.tools.map(function(t){ return t.name_ar || t.name; });
        card.appendChild(ce('div', 'connTools', 'الأدوات المتاحة بعد الربط: ' + names.join('، ')));
      }

      var acts = ce('div', 'connActions');
      var saveBtn = ce('button', 'small pri', 'حفظ');
      var testBtn = ce('button', 'small', 'اختبار الاتصال');
      acts.appendChild(saveBtn);
      acts.appendChild(testBtn);
      var discBtn = null;
      if (c.connected) {
        discBtn = ce('button', 'small', 'فصل');
        acts.appendChild(discBtn);
      }
      card.appendChild(acts);

      var msg = ce('div', 'connMsg');
      var prev = S.connMsgs[c.id];
      if (prev) {
        msg.textContent = prev.text || '';
        msg.classList.add(prev.ok ? 'ok' : 'err');
        msg.style.color = prev.ok ? 'var(--accent)' : 'var(--danger)';
      }
      card.appendChild(msg);

      saveBtn.onclick = async function(){
        saveBtn.disabled = true;
        var vals = gatherValues(card);
        var d = await window.post('/api/connectors', {action: 'save', id: c.id, values: vals});
        saveBtn.disabled = false;
        if (d && d.connectors) { S.connectors = d.connectors; renderConnectors(); }
        else if (d && d.error) { msg.textContent = d.error; msg.style.color = 'var(--danger)'; }
      };
      testBtn.onclick = async function(){
        testBtn.disabled = true;
        msg.textContent = 'جاري اختبار الاتصال...';
        msg.style.color = 'var(--muted)';
        var vals = gatherValues(card);
        var d = await window.post('/api/connectors', {action: 'test', id: c.id, values: vals});
        testBtn.disabled = false;
        if (d && d.connectors) { S.connectors = d.connectors; }
        var text = (d && (d.message || d.error)) || 'ما قدرت أختبر الاتصال.';
        S.connMsgs[c.id] = {ok: !!(d && d.ok), text: text};
        renderConnectors();
      };
      if (discBtn) {
        discBtn.onclick = async function(){
          var d = await window.post('/api/connectors', {action: 'disconnect', id: c.id});
          if (d && d.connectors) { S.connectors = d.connectors; }
          delete S.connMsgs[c.id];
          renderConnectors();
        };
      }
      box.appendChild(card);
    });
  }

  async function loadConnectors(){
    try {
      var r = await fetch('/api/connectors');
      var d = await r.json();
      if (d && Array.isArray(d.connectors)) {
        S.connectors = d.connectors;
        renderConnectors();
      }
    } catch(e) {
      var box = document.getElementById('connList');
      if (box) box.textContent = 'ما قدرت أجلب قائمة التطبيقات.';
    }
  }

  // ------------------------------------------- أيقونات بطاقة الموافقة
  function toolIcon(name){
    var n = String(name || '');
    if (n.indexOf('run_command') === 0 || n.indexOf('draw_overlay') === 0) {
      return '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><polyline points="7 9 10 12 7 15"/><line x1="13" y1="15" x2="17" y2="15"/></svg>';
    }
    if (n.indexOf('draw_art') === 0 || n.indexOf('move_mouse') === 0 || n.indexOf('mouse_click') === 0) {
      return '<svg viewBox="0 0 24 24"><path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="M2 2l7.586 7.586"/><circle cx="11" cy="11" r="2"/></svg>';
    }
    if (/file|pdf|list_dir|read_|write_|search_files|macro|downloads/.test(n)) {
      return '<svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>';
    }
    if (/gmail|mail|telegram|slack|notion|linear|todoist|github|drive|connect|calendar|mcp/.test(n)) {
      return '<svg viewBox="0 0 24 24"><path d="M10 13a5 5 0 0 0 7.1 0l3-3a5 5 0 0 0-7.1-7.1l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.1 0l-3 3a5 5 0 0 0 7.1 7.1l1.5-1.5"/></svg>';
    }
    if (/browser|open_url|open_app/.test(n)) {
      return '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.6 2.6 4 5.9 4 9s-1.4 6.4-4 9c-2.6-2.6-4-5.9-4-9s1.4-6.4 4-9z"/></svg>';
    }
    if (/screen|screenshot|clipboard|type_text|press_key/.test(n)) {
      return '<svg viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>';
    }
    return '<svg viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.2 2.2-2.6-.4-.4-2.6 2.2-2.2z"/></svg>';
  }

  var DESTRUCTIVE = {
    run_command: 1, write_file: 1, organize_downloads: 1, draw_overlay: 1, draw_art: 1,
    move_mouse: 1, mouse_click: 1, type_text: 1, press_key: 1, open_url: 1, open_app: 1,
    browser: 1, clipboard: 1, pdf: 1, local_model: 1, run_macro: 1, remember_fact: 1
  };
  function isDestructive(p){
    if (p && p.destructive != null) return !!p.destructive;
    return !!(p && DESTRUCTIVE[p.name]);
  }
  function toolDesc(p){
    if (p && p.desc) return p.desc;
    var cat = S.toolCatalog || [];
    for (var i = 0; i < cat.length; i++) {
      if (cat[i].name === p.name) return cat[i].description || cat[i].short || '';
    }
    return p.short || '';
  }

  var HOLD_MS = 850;

  window.renderPending = function(){
    var box = document.getElementById('pendingBox');
    if (!box) return;
    box.innerHTML = '';
    (S.pending || []).forEach(function(p){
      var card = ce('div', 'cxCard');
      var head = ce('div', 'cxHead');
      var ic = ce('div', 'cxIcon');
      ic.innerHTML = toolIcon(p.name);
      head.appendChild(ic);
      var meta = ce('div', 'cxMeta');
      meta.appendChild(ce('div', 'cxKicker', 'يطلب موافقتك'));
      meta.appendChild(ce('div', 'cxTitle', p.name_ar || p.name || 'أداة'));
      var desc = toolDesc(p);
      if (desc) meta.appendChild(ce('div', 'cxDesc', desc));
      head.appendChild(meta);
      card.appendChild(head);

      var pvWrap = ce('div', 'cxPvWrap');
      pvWrap.appendChild(ce('div', 'cxPvLabel', 'التفاصيل'));
      var pv = ce('pre', 'cxPv', p.preview || '');
      pvWrap.appendChild(pv);
      card.appendChild(pvWrap);

      var btns = ce('div', 'cxBtns');
      var ok = ce('button', 'pri cxOk', 'موافق');
      var no = ce('button', 'danger cxNo', 'رفض');
      var dest = isDestructive(p);
      var fill = null;
      if (dest) {
        ok.classList.add('cxOk');
        fill = ce('span', 'cxHoldFill');
        fill.setAttribute('aria-hidden', 'true');
        ok.appendChild(fill);
        btns.appendChild(ok);
        btns.appendChild(no);
        btns.appendChild(ce('span', 'cxHoldHint', 'الأمر حسّاس: اضغط «موافق» مطولًا للتأكيد'));
        var holdTimer = null;
        var holdDone = false;
        var startHold = function(){
          if (holdDone) return;
          ok.classList.add('holding');
          if (fill) {
            fill.style.transition = 'none';
            fill.style.transform = 'scaleX(0)';
            void fill.offsetWidth;
            fill.style.transition = 'transform ' + HOLD_MS + 'ms linear';
            fill.style.transform = 'scaleX(1)';
          }
          clearTimeout(holdTimer);
          holdTimer = setTimeout(function(){
            holdDone = true;
            ok.classList.remove('holding');
            ok.classList.add('done');
            ok.textContent = 'تم التأكيد';
            window.decide(p.id, true);
          }, HOLD_MS);
        };
        var cancelHold = function(){
          clearTimeout(holdTimer);
          ok.classList.remove('holding');
          if (fill) {
            fill.style.transition = 'transform .15s ease-out';
            fill.style.transform = 'scaleX(0)';
          }
        };
        ok.addEventListener('pointerdown', function(e){ e.preventDefault(); startHold(); });
        ok.addEventListener('pointerup', cancelHold);
        ok.addEventListener('pointerleave', cancelHold);
        ok.addEventListener('pointercancel', cancelHold);
        ok.addEventListener('keydown', function(e){
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); startHold(); }
        });
        ok.addEventListener('keyup', function(e){
          if (e.key === 'Enter' || e.key === ' ') cancelHold();
        });
        ok.addEventListener('click', function(e){ e.preventDefault(); });
      } else {
        btns.appendChild(ok);
        btns.appendChild(no);
        ok.onclick = function(){ window.decide(p.id, true); };
      }
      no.onclick = function(){ window.decide(p.id, false); };
      card.appendChild(btns);
      box.appendChild(card);
    });
  };

  // ------------------------------------- بطاقة الربط داخل المحادثة
  function renderConnectCard(ev){
    var box = document.getElementById('messages');
    if (!box || !ev) return;
    var card = ce('div', 'cxConnect');
    card.dataset.cid = ev.connector || '';

    var head = ce('div', 'cxHead');
    head.appendChild(mark(ev.letter || (ev.name || '?').charAt(0), ev.color));
    var meta = ce('div', 'cxMeta');
    meta.appendChild(ce('div', 'cxKicker', 'ربط تطبيق'));
    meta.appendChild(ce('div', 'cxTitle', ev.name || 'تطبيق'));
    meta.appendChild(ce('div', 'cxDesc', ev.description || ''));
    head.appendChild(meta);
    card.appendChild(head);

    if (ev.reason) {
      var why = ce('div', 'connHint', ev.reason);
      why.style.marginTop = '8px';
      card.appendChild(why);
    }

    var fieldsBox = ce('div', 'cxFields');
    (ev.fields || []).forEach(function(f){
      var fw = ce('div', 'cxField');
      var lab = ce('label', '', f.label || f.key);
      fw.appendChild(lab);
      var inp = document.createElement('input');
      inp.type = f.secret ? 'password' : 'text';
      inp.autocomplete = 'off';
      inp.dataset.key = f.key;
      inp.dataset.secret = f.secret ? '1' : '';
      inp.placeholder = f.placeholder || '';
      fw.appendChild(inp);
      if (f.hint) fw.appendChild(ce('div', 'connHint', f.hint));
      fieldsBox.appendChild(fw);
    });
    card.appendChild(fieldsBox);

    var msg = ce('div', 'cxMsg');
    card.appendChild(msg);

    var acts = ce('div', 'cxActions');
    var connectBtn = ce('button', 'pri', 'اربط');
    var laterBtn = ce('button', 'ghost', 'لاحقًا');
    acts.appendChild(connectBtn);
    acts.appendChild(laterBtn);
    card.appendChild(acts);

    function collect(){
      var vals = {};
      Array.prototype.forEach.call(card.querySelectorAll('input[data-key]'), function(inp){
        if (inp.dataset.secret && !inp.value) return;
        vals[inp.dataset.key] = inp.value;
      });
      return vals;
    }

    connectBtn.onclick = async function(){
      connectBtn.disabled = true;
      msg.className = 'cxMsg';
      msg.textContent = 'جاري التحقق من الاتصال...';
      var vals = collect();
      var d = await window.post('/api/connectors', {action: 'test', id: ev.connector, values: vals});
      if (!d || !d.ok) {
        connectBtn.disabled = false;
        msg.className = 'cxMsg err';
        msg.textContent = (d && (d.message || d.error)) || 'ما قدرت أتحقق من الاتصال.';
        if (d && d.connectors) { S.connectors = d.connectors; }
        return;
      }
      var s = await window.post('/api/connectors', {action: 'save', id: ev.connector, values: vals});
      if (s && s.connectors) S.connectors = s.connectors;
      connectBtn.disabled = false;
      msg.className = 'cxMsg';
      msg.textContent = '';
      fieldsBox.remove();
      acts.remove();
      card.classList.add('done');
      card.appendChild(ce('div', 'cxDone', 'تم الربط ✓'));
      var doneActs = ce('div', 'cxActions');
      var useBtn = ce('button', 'pri', 'استخدمه الآن');
      var closeBtn = ce('button', 'ghost', 'إغلاق');
      doneActs.appendChild(useBtn);
      doneActs.appendChild(closeBtn);
      card.appendChild(doneActs);
      var note = ce('div', 'connHint', (ev.name || 'التطبيق') + ' صار في قائمة المربوطات وأدواته متاحة للمساعد.');
      card.appendChild(note);
      useBtn.onclick = function(){
        card.remove();
        try { window.sendChat('ربطت ' + (ev.name || 'التطبيق') + '، استخدمه الآن.'); } catch(e) {}
      };
      closeBtn.onclick = function(){ card.remove(); };
      box.scrollTop = box.scrollHeight;
    };
    laterBtn.onclick = function(){
      card.remove();
      var note = ce('div', 'msg note', 'في وقت لاحق تقدر تربط ' + (ev.name || 'التطبيق') + ' من قسم «الربط».');
      box.appendChild(note);
      box.scrollTop = box.scrollHeight;
    };

    box.appendChild(card);
    box.scrollTop = box.scrollHeight;
  }

  // ---------------------------------------------- ربط الدوال بالواجهة
  var origHandleEvent = window.handleEvent;
  window.handleEvent = function(ev){
    if (ev && ev.type === 'connect_suggest') {
      renderConnectCard(ev);
      return;
    }
    if (typeof origHandleEvent === 'function') origHandleEvent(ev);
  };

  var origSwitchTab = window.switchTab;
  window.switchTab = function(tab){
    if (typeof origSwitchTab === 'function') origSwitchTab(tab);
    if (tab === 'connectors') loadConnectors();
  };

  var origLoadState = window.loadState;
  window.loadState = async function(){
    if (typeof origLoadState === 'function') await origLoadState();
    if (!S.locked) loadConnectors();
  };

  // تحديث السطر التعريفي في «حول»
  var aboutEl = document.getElementById('aboutText');
  if (aboutEl) {
    aboutEl.textContent = aboutEl.textContent.replace('3.1', '3.3').replace('3.0', '3.3');
  }


  // ----------------------------------------- زر الذكاء: قائمة الربط الفعلية
  function openConnectorCard(cid){
    try { window.switchTab('connectors'); } catch(e) {}
    setTimeout(function(){
      var card = document.querySelector('.connCard[data-cid="' + cid + '"]');
      if (!card) return;
      card.scrollIntoView({behavior: 'smooth', block: 'center'});
      card.classList.add('flash');
      setTimeout(function(){ card.classList.remove('flash'); }, 1200);
      var inp = card.querySelector('input[data-key]');
      if (inp) inp.focus();
    }, 320);
  }
  window.openConnectorCard = openConnectorCard;

  (function(){
    var persona = document.querySelector('.persona');
    if (!persona || document.getElementById('aiDockBtn')) return;
    var aiStyle = document.createElement('style');
    aiStyle.textContent = [
      '.aiDockWrap{text-align:center;margin-top:9px}',
      '.aiDockBtn{display:inline-flex;align-items:center;gap:6px;padding:5px 13px;border-radius:99px;font-size:11.5px;font-weight:600;background:var(--panel);border:1px solid var(--line);color:var(--muted);cursor:pointer}',
      '.aiDockBtn:hover{border-color:var(--accent);color:var(--ink)}',
      '.aiDockBtn .aiSpark{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px rgba(90,215,166,.15);display:inline-block}',
      '.aiDockPanel{position:fixed;z-index:80;top:118px;right:266px;width:min(370px,calc(100vw - 290px));max-height:72vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:12px;box-shadow:0 14px 40px rgba(0,0,0,.45)}',
      '.aiDockHead{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}',
      '.aiDockHead b{font-size:13.5px;color:var(--ink)}',
      '.aiDockRow{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 11px;margin-bottom:8px}',
      '.aiDockRow.on{border-color:var(--accent)}',
      '.aiDockRow .rHead{display:flex;align-items:center;gap:8px}',
      '.aiDockRow .rDot{width:8px;height:8px;border-radius:50%;background:var(--muted);flex:none}',
      '.aiDockRow.on .rDot{background:var(--accent)}',
      '.aiDockRow .rName{font-weight:700;font-size:12.5px;color:var(--ink);flex:1}',
      '.aiDockRow .rState{font-size:10.5px;border-radius:99px;padding:2px 8px;border:1px solid var(--line);color:var(--muted);white-space:nowrap}',
      '.aiDockRow.on .rState{border-color:var(--accent);color:var(--accent)}',
      '.aiDockRow .rWhy{font-size:11.5px;color:var(--muted);line-height:1.6;margin-top:5px}',
      '.aiDockRow .rAct{margin-top:7px}'
    ].join(String.fromCharCode(10));
    document.head.appendChild(aiStyle);

    var wrap = ce('div', 'aiDockWrap');
    var aiBtn = ce('button', 'aiDockBtn');
    aiBtn.id = 'aiDockBtn';
    aiBtn.innerHTML = '<span class="aiSpark"></span><span>الذكاء · الربط</span>';
    wrap.appendChild(aiBtn);
    persona.appendChild(wrap);

    var panel = null;
    function closePanel(){
      if (panel && panel.parentNode) panel.parentNode.removeChild(panel);
      panel = null;
    }

    function addRow(title, connected, why, cid, isSettings){
      var row = ce('div', 'aiDockRow' + (connected ? ' on' : ''));
      var head = ce('div', 'rHead');
      head.appendChild(ce('span', 'rDot'));
      head.appendChild(ce('span', 'rName', title));
      head.appendChild(ce('span', 'rState', connected ? 'مربوط' : 'غير مربوط'));
      row.appendChild(head);
      row.appendChild(ce('div', 'rWhy', why));
      var actWrap = ce('div', 'rAct');
      var b = ce('button', 'small' + (connected ? '' : ' pri'), connected ? 'اديرها' : 'اربط');
      b.onclick = function(){
        closePanel();
        if (isSettings) {
          try { window.switchTab('settings'); } catch(e) {}
          var tg = document.getElementById('tgToken');
          if (tg) { tg.scrollIntoView({behavior: 'smooth', block: 'center'}); tg.focus(); }
        } else {
          openConnectorCard(cid);
        }
      };
      actWrap.appendChild(b);
      row.appendChild(actWrap);
      return row;
    }

    async function buildDock(){
      try {
        var r = await fetch('/api/connectors');
        var d = await r.json();
        if (d && Array.isArray(d.connectors)) S.connectors = d.connectors;
      } catch(e) {}
      if (panel) { closePanel(); return; }
      panel = ce('div', 'aiDockPanel');
      var head = ce('div', 'aiDockHead');
      head.appendChild(ce('b', '', 'التطبيقات المربوطة'));
      var close = ce('button', 'small', 'إغلاق');
      close.onclick = closePanel;
      head.appendChild(close);
      panel.appendChild(head);
      var connected = (S.connectors || []).filter(function(c){ return !!c.connected; });
      if (!connected.length) {
        panel.appendChild(ce('div', 'rWhy', 'ما فيه تطبيقات مربوطة بعد.'));
      }
      connected.forEach(function(c){
        panel.appendChild(addRow(c.name, true, c.description || '', c.id, false));
      });
      document.body.appendChild(panel);
    }

    aiBtn.onclick = function(e){ e.stopPropagation(); buildDock(); };
    document.addEventListener('click', function(e){
      if (panel && !panel.contains(e.target) && e.target !== aiBtn && !aiBtn.contains(e.target)) closePanel();
    });
  })();

  renderConnectors();
})();
