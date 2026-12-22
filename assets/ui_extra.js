/* DazaiDesktop 3.1 — طبقة الواجهة الإضافية: صفحة الأدوات، النشاط المباشر، الطرفية المرئية،
   ولمسات حركة خفيفة مستوحاة من أنماط معرض UI Moments (رخصة MIT) بدون تعديل ui.html.
   تُحمَّل بعد السكربت الأساسي في ui.html وتكمل عليه بدون تعديله. */
(function(){
  'use strict';

  var S = window.S;
  if (!S) return;
  S.toolCatalog = S.toolCatalog || [];
  S.termEntries = S.termEntries || [];
  S.termSeen = S.termSeen || {};
  S.live = null;
  S.liveMsg = null;

  var reduceMotion = (window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null);
  function motionOk(){
    return !(reduceMotion && reduceMotion.matches);
  }
  function play(el, frames, opts){
    if (!el || !motionOk() || typeof el.animate !== 'function') return null;
    try { return el.animate(frames, opts); } catch(e) { return null; }
  }

  function ce(tag, cls, text){
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }

  // ---------- أنماط الإضافات واللمسة البصرية ----------
  var style = document.createElement('style');
  style.textContent = [
    'body{font-family:"Segoe UI","Dubai","Tahoma",system-ui,sans-serif;font-size:14px;-webkit-font-smoothing:antialiased}',
    'aside{width:250px;min-width:250px;padding:14px 12px;gap:12px;border-left:1px solid var(--line)}',
    '.brand{padding:2px 4px 6px;font-size:15px;letter-spacing:.2px}',
    '.brand img{width:34px;height:34px;border-radius:10px}',
    'nav{display:flex;flex-direction:column;gap:4px;margin-top:2px}',
    'nav button{display:flex;align-items:center;gap:10px;text-align:right;width:100%;padding:9px 11px;border-radius:11px;border:1px solid transparent;background:transparent;color:var(--muted);font-size:13.5px;line-height:1.4;transition:background .15s,border-color .15s,color .15s}',
    'nav button:hover{background:var(--panel2);border-color:transparent;color:var(--ink)}',
    'nav button.on{background:var(--panel2);border-color:var(--line);color:var(--ink);font-weight:600}',
    'nav button .navIcon{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;flex:none;color:var(--muted)}',
    'nav button.on .navIcon{color:var(--accent)}',
    'nav button .navLabel{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    'nav button svg{width:18px;height:18px;display:block}',
    '.persona{padding:10px 10px 8px;border-radius:14px}',
    '.mascotWrap{height:128px;margin-bottom:8px}',
    '.bubble{font-size:12.5px;line-height:1.65;padding:8px 10px;border-radius:10px}',
    '.status{font-size:11.5px;margin-top:6px}',
    '#stopBtn{width:100%;border-radius:11px;padding:9px 12px;font-size:13px}',
    'aside .hint{font-size:11.5px;color:var(--muted);line-height:1.6;padding:0 4px}',
    'main{background:var(--bg)}',
    '.tab{padding:20px 24px 22px;gap:12px}',
    'h2{font-size:16.5px;font-weight:700;letter-spacing:.1px;margin:0 0 6px;color:var(--ink)}',
    'h3{font-size:12.5px;font-weight:600;color:var(--muted);margin:12px 0 6px;letter-spacing:.2px}',
    '.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 15px;margin-bottom:10px}',
    '.chatHead{padding:2px 2px 6px;margin-bottom:2px;border-bottom:1px solid var(--line)}',
    '.chatHead strong{font-size:16px}',
    '.smallText{font-size:12px;line-height:1.7;color:var(--muted)}',
    '#messages{flex:1;overflow:auto;display:flex;flex-direction:column;gap:12px;padding:10px 2px 12px}',
    '.msg{max-width:76%;padding:10px 14px;border-radius:14px;line-height:1.85;font-size:14px;white-space:pre-wrap;word-break:break-word;position:relative}',
    '.msg.user{align-self:flex-start;background:var(--panel2);border:1px solid var(--line);border-start-start-radius:6px}',
    '.msg.bot{align-self:flex-end;background:var(--panel);border:1px solid var(--line);border-start-end-radius:6px}',
    '.msg.grouped{margin-top:-8px}',
    '.msg.note,.msg.system{align-self:center;font-size:11.5px;line-height:1.7;max-width:88%;padding:5px 11px}',
    '.msg.live{background:transparent;border:1px dashed var(--line);padding:8px 11px;max-width:76%}',
    '.msg.live .msgActivity{margin-top:0}',
    '.msgActions{gap:6px;margin-top:8px;opacity:.85}',
    '.msgActions button{padding:3px 8px;font-size:11px;border-radius:7px}',
    '.msg img.shot{border-radius:10px;margin-top:8px}',
    '.msgActivity{font-size:12px;color:var(--muted);line-height:1.75;margin-top:8px;padding:8px 10px;background:var(--panel2);border:1px solid var(--line);border-radius:10px}',
    '.msgActivity .actStep{display:block;position:relative;padding-right:13px;margin:2px 0;word-break:break-word}',
    '.msgActivity .actStep::before{content:"";position:absolute;right:0;top:.72em;width:5px;height:5px;border-radius:50%;background:var(--accent);opacity:.8}',
    '.msgActivity .actError{color:var(--danger)}',
    '.msgActivity .actError::before{background:var(--danger)}',
    '.msgToolsSummary{margin-top:8px;background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:12px;color:var(--muted)}',
    '.msgToolsSummary summary{cursor:pointer;color:var(--accent);font-weight:600;line-height:1.7;list-style-position:inside}',
    '.msgToolsSummary ul{margin:6px 0 0;padding:0 14px 0 0;line-height:1.75}',
    '.msgToolsSummary li{margin-bottom:5px;padding-bottom:5px;border-bottom:1px dashed var(--line);white-space:pre-wrap;word-break:break-word}',
    '.msgToolsSummary li:last-child{border-bottom:0;margin-bottom:0;padding-bottom:0}',
    '.composer{padding-top:10px;border-top:1px solid var(--line);gap:8px}',
    'textarea#box{min-height:46px;max-height:140px;line-height:1.7;border-radius:12px;padding:10px 12px}',
    '.composerRow button{height:44px;min-width:62px;border-radius:11px}',
    '.pendingBox{max-width:760px;width:100%;align-self:center;margin:2px auto}',
    '.approveCard{background:var(--panel);border:1px solid var(--warn);border-radius:12px;padding:11px 12px;font-size:13px}',
    '.approveCard .pv{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 9px;line-height:1.65;max-height:150px;overflow:auto;font-family:Consolas,"Courier New",monospace;font-size:12px;direction:rtl}',
    '.approveCard .btns{gap:8px;margin-top:8px}',
    '.provs{gap:8px}',
    '.prov{border-radius:11px;padding:9px 8px;font-size:12.5px}',
    '.themes{gap:8px}',
    '.sw{width:40px;height:40px;border-radius:11px}',
    '.toolRow{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:11px 13px;margin-bottom:8px;transition:border-color .15s}',
    '.toolRow:hover{border-color:var(--accent)}',
    '.toolRow .toolHead{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}',
    '.toolName{font-weight:600;font-size:13.5px;color:var(--ink)}',
    '.badge{font-size:10.5px;border-radius:99px;padding:2px 9px;border:1px solid var(--line);color:var(--muted);white-space:nowrap;font-weight:600}',
    '.badge.read{border-color:var(--accent);color:var(--accent);background:rgba(90,215,166,.08)}',
    '.badge.approve{border-color:var(--warn);color:var(--warn);background:rgba(224,180,92,.08)}',
    '.toolDesc{font-size:12.5px;color:var(--muted);line-height:1.75;margin-top:5px}',
    '.termPanel{background:#040706;border:1px solid #14382a;border-radius:12px;padding:12px 13px;font-family:Consolas,"Courier New",monospace;font-size:12.5px;line-height:1.7;height:380px;overflow:auto;color:#d9f4e5;white-space:pre-wrap;word-break:break-word;box-shadow:inset 0 0 0 1px rgba(0,0,0,.4)}',
    '.termPanel .tEntry{margin-bottom:14px;padding-bottom:10px;border-bottom:1px dashed #17382a}',
    '.termPanel .tEntry:last-child{border-bottom:0;margin-bottom:0;padding-bottom:0}',
    '.termPanel .tCmd{color:#63dfad;direction:ltr;text-align:left;unicode-bidi:plaintext;white-space:pre-wrap;margin-bottom:6px}',
    '.termPanel .tOut{direction:ltr;text-align:left;unicode-bidi:plaintext;white-space:pre-wrap;margin-bottom:6px;color:#d9f4e5}',
    '.termPanel .tMeta{color:#6f8f80;font-size:11px;direction:rtl;text-align:right}',
    '.memoryItem{background:var(--panel);border-radius:10px;padding:9px 11px}',
    '.toast{border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.35)}',
    '::-webkit-scrollbar{width:8px;height:8px}',
    '::-webkit-scrollbar-thumb{background:var(--line);border-radius:8px}',

    /* ---------- حركة خفيفة: تحويلات وشفافية فقط ---------- */
    'nav{position:relative}',
    '.fx-nav-ind{position:absolute;top:0;right:-6px;width:3px;height:0;border-radius:99px;background:var(--accent);pointer-events:none;opacity:.9;transition:transform .38s cubic-bezier(.3,1.45,.5,1),height .3s cubic-bezier(.3,1.45,.5,1)}',
    'nav button{position:relative;overflow:hidden}',
    '.fx-ripple{position:absolute;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;background:var(--accent);opacity:.2;pointer-events:none;transform:scale(.2);animation:fx-ripple .5s ease-out forwards}',
    '@keyframes fx-ripple{to{transform:scale(1);opacity:0}}',

    '.msgActions button.fx-copy{display:inline-flex;align-items:center;gap:5px}',
    '.fx-copy .fx-ci{position:relative;display:inline-grid;place-items:center;width:13px;height:13px;flex:none}',
    '.fx-copy .fx-ci svg{grid-area:1/1;width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}',
    '.fx-copy .fx-clip{transition:transform .35s cubic-bezier(.3,1.45,.5,1),opacity .2s}',
    '.fx-copy .fx-check{opacity:0;stroke-dasharray:16;stroke-dashoffset:16;transition:stroke-dashoffset .35s cubic-bezier(.16,1,.3,1) .06s,opacity .15s}',
    '.fx-copy[data-done] .fx-clip{transform:scale(.4);opacity:0}',
    '.fx-copy[data-done] .fx-check{opacity:1;stroke-dashoffset:0}',
    '.fx-copy[data-done]{color:var(--accent);border-color:var(--accent)}',

    '#sendBtn.fx-send{display:inline-flex;align-items:center;justify-content:center;gap:6px;overflow:hidden}',
    '.fx-plane{display:inline-flex;flex:none;transition:transform .35s cubic-bezier(.3,1.45,.5,1),opacity .22s}',
    '.fx-plane svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}',
    '#sendBtn.fx-send[data-done] .fx-plane{transform:translate(24px,-16px) rotate(18deg) scale(.4);opacity:0}',
    '.fx-swap{display:grid;overflow:hidden}',
    '.fx-swap>*{grid-area:1/1;transition:transform .35s cubic-bezier(.3,1.45,.5,1),opacity .22s}',
    '.fx-swap .fx-sent{transform:translateY(115%);opacity:0}',
    '#sendBtn.fx-send[data-done] .fx-sent{transform:none;opacity:1}',
    '#sendBtn.fx-send[data-done] .fx-swap>*:first-child{transform:translateY(-115%);opacity:0}',

    'label.fx-switch-row{display:flex;align-items:center;gap:10px;cursor:pointer;user-select:none;margin:10px 0 5px;font-size:13.5px;color:var(--ink)}',
    'input.fx-switch-input{position:absolute;opacity:0;width:1px;height:1px;margin:0;pointer-events:none}',
    '.fx-switch{position:relative;display:inline-block;flex:none;width:38px;height:22px;border-radius:99px;background:var(--panel2);border:1px solid var(--line);transition:background-color .25s,border-color .25s}',
    '.fx-switch-thumb{position:absolute;top:2px;right:2px;width:16px;height:16px;border-radius:50%;background:var(--muted);transition:transform .35s cubic-bezier(.3,1.45,.5,1),background-color .25s}',
    '.fx-switch-input:checked + .fx-switch{background:var(--accent);border-color:var(--accent)}',
    '.fx-switch-input:checked + .fx-switch .fx-switch-thumb{transform:translateX(-16px);background:var(--accentInk)}',
    '.fx-switch-input:focus-visible + .fx-switch{outline:2px solid var(--accent);outline-offset:2px}',

    '.msgToolsSummary li{display:flex;gap:8px;align-items:flex-start}',
    '.fx-cbox{position:relative;flex:none;display:grid;place-items:center;width:16px;height:16px;margin-top:3px;border-radius:5px;border:1.5px solid var(--line);background:var(--panel);transition:background-color .25s,border-color .25s}',
    '.fx-cbox svg{width:11px;height:11px;fill:none;stroke:var(--accentInk);stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:15;stroke-dashoffset:15;transition:stroke-dashoffset .32s cubic-bezier(.16,1,.3,1) .08s}',
    'details.msgToolsSummary[open] .fx-cbox{background:var(--accent);border-color:var(--accent)}',
    'details.msgToolsSummary[open] .fx-cbox svg{stroke-dashoffset:0}',
    'details.msgToolsSummary[open] .fx-cbox:not(.fx-no){animation:fx-pop .38s cubic-bezier(.3,1.45,.5,1) both}',
    '.fx-cbox.fx-no{background:transparent!important;border-color:var(--danger)!important}',
    '.fx-cbox.fx-no svg{stroke:var(--danger)}',
    '@keyframes fx-pop{0%{transform:scale(.72)}60%{transform:scale(1.12)}100%{transform:scale(1)}}',
    '.fx-cbody{flex:1;min-width:0}',
    '.fx-cname{position:relative;display:inline;font-weight:600;color:var(--ink);transition:color .3s}',
    '.fx-cname::after{content:"";position:absolute;left:0;right:0;top:52%;height:1.5px;border-radius:2px;background:currentColor;transform:scaleX(0);transform-origin:right center;transition:transform .38s cubic-bezier(.16,1,.3,1) .12s}',
    'details.msgToolsSummary[open] .fx-cname{color:var(--muted)}',
    'details.msgToolsSummary[open] .fx-cname::after{transform:scaleX(1)}',
    '.fx-cname.fx-no::after{display:none}',
    '.fx-cres{display:block;margin-top:2px;color:var(--muted);white-space:pre-wrap;word-break:break-word}',

    '.stat .v{font-variant-numeric:tabular-nums;line-height:1.25}',
    '.fx-odo-num{display:inline-flex;direction:ltr;unicode-bidi:isolate;vertical-align:baseline}',
    '.fx-odo-d{display:inline-block;height:1.15em;min-width:.6em;overflow:hidden;line-height:1.15em;text-align:center}',
    '.fx-odo-strip{display:flex;flex-direction:column;transition:transform .45s cubic-bezier(.2,.9,.3,1)}',
    '.fx-odo-strip>span{display:block;height:1.15em;line-height:1.15em}',

    '.tab.fx-drawer{animation:fx-drawer .34s cubic-bezier(.16,1,.3,1)}',
    '@keyframes fx-drawer{from{transform:translateX(20px);opacity:0}to{transform:none;opacity:1}}',

    '.msgActivity .actStep.fx-thinking{display:flex;align-items:center;gap:7px;padding-right:0}',
    '.msgActivity .actStep.fx-thinking::before{display:none}',
    '.fx-orb{display:inline-block;flex:none;width:11px;height:11px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px rgba(128,128,128,.14);opacity:.85;animation:fx-breathe 2.4s ease-in-out infinite}',
    '@keyframes fx-breathe{0%,100%{transform:scale(.78);opacity:.55}50%{transform:scale(1.14);opacity:1}}',

    '.status{position:relative}',
    '.fx-ring{position:absolute;width:10px;height:10px;border-radius:50%;border:2px solid var(--accent);pointer-events:none;opacity:0}',
    '.fx-spark{position:absolute;width:5px;height:5px;border-radius:50%;background:var(--accent);pointer-events:none;opacity:0}',

    '.fx-hold{position:relative;overflow:hidden;touch-action:none;user-select:none}',
    '.fx-hold-fill{position:absolute;inset:0;border-radius:inherit;background:var(--danger);opacity:.28;transform:scaleX(0);transform-origin:right center;pointer-events:none}',
    'button.danger .fx-hold-fill{background:#fff;opacity:.3}',

    '@media (prefers-reduced-motion: reduce){',
    '  .fx-ripple,.fx-orb,details.msgToolsSummary[open] .fx-cbox:not(.fx-no),.tab.fx-drawer{animation:none!important}',
    '  .fx-nav-ind,.fx-plane,.fx-swap>*,.fx-copy .fx-clip,.fx-copy .fx-check,.fx-cbox,.fx-cbox svg,.fx-cname,.fx-cname::after,.fx-switch,.fx-switch-thumb,.fx-odo-strip{transition:none!important}',
    '}'
  ].join('\n');
  document.head.appendChild(style);

  // ---------- أيقونات موحّدة للشريط الجانبي ----------
  var NAV_ICONS = {
    chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    memory: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1z"/></svg>',
    monitor: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    browser: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.6 2.6 4 5.9 4 9s-1.4 6.4-4 9c-2.6-2.6-4-5.9-4-9s1.4-6.4 4-9z"/></svg>',
    tools: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.2 2.2-2.6-.4-.4-2.6 2.2-2.2z"/></svg>',
    terminal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><polyline points="7 9 10 12 7 15"/><line x1="13" y1="15" x2="17" y2="15"/></svg>',
    games: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="6" width="20" height="12" rx="4"/><line x1="6" y1="12" x2="10" y2="12"/><line x1="8" y1="10" x2="8" y2="14"/><circle cx="15" cy="12" r="1"/><circle cx="18" cy="10" r="1"/></svg>',
    settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="4" y1="7" x2="14" y2="7"/><circle cx="17" cy="7" r="2"/><line x1="4" y1="12" x2="8" y2="12"/><circle cx="11" cy="12" r="2"/><line x1="14" y1="12" x2="20" y2="12"/><line x1="4" y1="17" x2="12" y2="17"/><circle cx="15" cy="17" r="2"/><line x1="18" y1="17" x2="20" y2="17"/></svg>'
  };
  function decorateNav(){
    if (!nav) return;
    Array.prototype.forEach.call(nav.querySelectorAll('button'), function(b){
      if (b.dataset.iconDone) return;
      b.dataset.iconDone = '1';
      var tab = b.dataset.tab || '';
      var label = b.textContent.trim();
      b.innerHTML = '<span class="navIcon">' + (NAV_ICONS[tab] || NAV_ICONS.tools) + '</span><span class="navLabel"></span>';
      var span = b.querySelector('.navLabel');
      if (span) span.textContent = label;
    });
  }

  // ---------- إضافة قسم الطرفية وزرها في الشريط ----------
  var nav = document.getElementById('nav');
  if (nav && !nav.querySelector('[data-tab="terminal"]')) {
    var termBtn = ce('button', '', 'الطرفية');
    termBtn.dataset.tab = 'terminal';
    var settingsBtn = nav.querySelector('[data-tab="settings"]');
    if (settingsBtn) nav.insertBefore(termBtn, settingsBtn); else nav.appendChild(termBtn);
  }

  decorateNav();

  var main = document.querySelector('main');
  if (main && !document.getElementById('tab-terminal')) {
    var termSec = ce('section', 'tab');
    termSec.id = 'tab-terminal';
    var head = ce('div', 'row');
    head.style.justifyContent = 'space-between';
    var h2 = ce('h2', '', 'الطرفية');
    h2.style.margin = '0';
    var clearBtn = ce('button', 'small', 'تفريغ العرض');
    clearBtn.id = 'termClear';
    head.appendChild(h2); head.appendChild(clearBtn);
    termSec.appendChild(head);
    var hint = ce('div', 'hint', 'الأوامر التي ينفّذها المساعد على جهازك تظهر هنا مع ناتجها. الأوامر باتجاه LTR والنص العربي يبقى مقروءًا.');
    termSec.appendChild(hint);
    var termPanel = ce('div', 'termPanel');
    termPanel.id = 'termPanel';
    termSec.appendChild(termPanel);
    var gamesSec = document.getElementById('tab-games');
    if (gamesSec && gamesSec.parentNode) gamesSec.parentNode.insertBefore(termSec, gamesSec);
    else main.appendChild(termSec);
  }

  // ---------- قسم فهرس الأدوات في أعلى تبويب «الأدوات» ----------
  var toolsSec = document.getElementById('tab-tools');
  if (toolsSec && !document.getElementById('toolsCatalog')) {
    var block = ce('div');
    block.id = 'toolsCatalogBlock';
    var thead = ce('div', 'row');
    thead.style.justifyContent = 'space-between';
    var th2 = ce('h2', '', 'الأدوات');
    th2.style.margin = '0';
    var refreshBtn = ce('button', 'small', 'تحديث');
    refreshBtn.id = 'toolsRefresh';
    thead.appendChild(th2); thead.appendChild(refreshBtn);
    block.appendChild(thead);
    block.appendChild(ce('div', 'hint', 'كل الأدوات التي يملكها المساعد، مبنية من جدول الأدوات في الخادم مباشرة. ما ينفّذ أي أداة إلا بعد موافقتك.'));
    var catalog = ce('div', 'smallText', 'جاري تحميل الأدوات...');
    catalog.id = 'toolsCatalog';
    catalog.style.marginTop = '8px';
    block.appendChild(catalog);
    toolsSec.insertBefore(block, toolsSec.firstChild);
  }

  // ---------- عناصر النشاط والملخص ----------
  function stepEl(s){
    var txt = (s && s.text) || '';
    var line = ce('div', 'actStep');
    if (s && (s.stage === 'thinking' || txt.indexOf('يفكّر') !== -1)) {
      line.classList.add('fx-thinking');
      line.appendChild(ce('span', 'fx-orb'));
      line.appendChild(document.createTextNode(txt));
    } else {
      line.textContent = txt;
    }
    if (s && (s.stage === 'error' || s.stage === 'rejected')) line.classList.add('actError');
    else if (/تعذّر|فشل|خطأ|ما لقيت|ما قدرت/.test(txt)) line.classList.add('actError');
    return line;
  }
  function activityEl(steps){
    var box = ce('div', 'msgActivity');
    (steps || []).forEach(function(s){ box.appendChild(stepEl(s)); });
    return box;
  }
  function toolSummaryEl(tools){
    var det = ce('details', 'msgToolsSummary');
    det.appendChild(ce('summary', '', 'ما تم'));
    var ul = ce('ul');
    tools.forEach(function(x, i){
      var nm = x.name_ar || x.name || 'أداة';
      var rejected = x.approved === false;
      var li = ce('li', '');
      var box = ce('span', 'fx-cbox' + (rejected ? ' fx-no' : ''));
      box.setAttribute('aria-hidden', 'true');
      box.innerHTML = '<svg viewBox="0 0 16 16"><path d="' + (rejected ? 'M3.5 8h9' : 'M3.5 8.5l3 3 6-7') + '"/></svg>';
      box.style.animationDelay = (i * 55) + 'ms';
      var body = ce('div', 'fx-cbody');
      var name = ce('span', 'fx-cname' + (rejected ? ' fx-no' : ''), nm + (rejected ? ' — مرفوض' : ''));
      body.appendChild(name);
      var res = String(x.result || '');
      if (res) body.appendChild(ce('span', 'fx-cres', res));
      li.appendChild(box);
      li.appendChild(body);
      ul.appendChild(li);
    });
    det.appendChild(ul);
    return det;
  }

  // ---------- نشاط مباشر تحت رسالة المساعد ----------
  function pushLiveActivity(step){
    if (!S.live || !S.live.el || !step) return;
    var last = S.live.steps[S.live.steps.length - 1];
    if (last && last.text === step.text) return;
    S.live.steps.push(step);
    S.live.el.appendChild(stepEl(step));
    var box = document.getElementById('messages');
    if (box) box.scrollTop = box.scrollHeight;
  }
  function replaceLiveActivity(steps){
    if (!S.live || !S.live.el) return;
    S.live.el.innerHTML = '';
    S.live.steps = [];
    (steps || []).forEach(function(s){ pushLiveActivity(s); });
  }
  function startLiveActivity(){
    endLiveActivity();
    var box = document.getElementById('messages');
    if (!box) return;
    var d = ce('div', 'msg bot live');
    var body = ce('div', 'msgActivity');
    d.appendChild(body);
    box.appendChild(d);
    S.liveMsg = d;
    S.live = {el: body, steps: []};
    pushLiveActivity({stage: 'thinking', text: 'يفكّر…'});
  }
  function endLiveActivity(){
    if (S.liveMsg && S.liveMsg.parentNode) S.liveMsg.parentNode.removeChild(S.liveMsg);
    S.liveMsg = null;
    S.live = null;
  }
  window.pushPallyActivity = pushLiveActivity;

  // ---------- الطرفية ----------
  function renderTerminal(){
    var panel = document.getElementById('termPanel');
    if (!panel) return;
    panel.innerHTML = '';
    if (!S.termEntries.length) {
      panel.appendChild(ce('div', 'tMeta', 'ما فيه أوامر بعد. أول أمر PowerShell ينفّذه المساعد يظهر هنا.'));
      return;
    }
    S.termEntries.forEach(function(e){
      var wrap = ce('div', 'tEntry');
      var cmd = ce('div', 'tCmd', 'PS> ' + (e.cwd ? ('cd ' + e.cwd + ' && ') : '') + (e.command || ''));
      wrap.appendChild(cmd);
      var outText = e.done ? (e.output || '(بدون ناتج)') : ((e.lines || []).join('\n') || '…');
      wrap.appendChild(ce('div', 'tOut', outText));
      var meta = e.done ? ('انتهى' + (e.exit != null ? (' — رمز الخروج ' + e.exit) : '')) : 'قيد التنفيذ…';
      wrap.appendChild(ce('div', 'tMeta', meta));
      panel.appendChild(wrap);
    });
    panel.scrollTop = panel.scrollHeight;
  }
  function handleTerminalEvent(ev, quiet){
    if (!ev) return;
    if (ev.id != null) {
      if (S.termSeen[ev.id]) return;
      S.termSeen[ev.id] = true;
    }
    var list = S.termEntries;
    var entry = null;
    if (ev.tid) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].tid === ev.tid) { entry = list[i]; break; }
      }
    }
    if (!entry && ev.phase === 'start') {
      entry = {tid: ev.tid || ('t' + Date.now()), command: ev.command || '', cwd: ev.cwd || '',
               lines: [], output: '', exit: null, done: false};
      list.push(entry);
      if (list.length > 100) list.shift();
    }
    if (!entry && ev.phase === 'line') {
      entry = list[list.length - 1];
      if (!entry) {
        entry = {tid: ev.tid || 't', command: '', cwd: '', lines: [], output: '', exit: null, done: false};
        list.push(entry);
      }
    }
    if (!entry) return;
    if (ev.phase === 'line') {
      entry.lines = entry.lines || [];
      entry.lines.push(ev.text || '');
      if (entry.lines.length > 400) entry.lines.shift();
    } else if (ev.phase === 'done') {
      entry.done = true;
      entry.command = ev.command || entry.command;
      if (ev.cwd != null) entry.cwd = ev.cwd;
      entry.output = ev.output || '';
      entry.exit = ev.exit;
    }
    if (!quiet) renderTerminal();
  }
  async function loadTerminal(){
    try {
      var r = await fetch('/api/terminal');
      var d = await r.json();
      if (d && Array.isArray(d.entries)) {
        S.termEntries = [];
        d.entries.forEach(function(ev){ handleTerminalEvent(ev, true); });
        renderTerminal();
      }
    } catch(e) {}
  }

  // ---------- صفحة الأدوات ----------
  async function loadTools(){
    var box = document.getElementById('toolsCatalog');
    if (!box) return;
    try {
      var r = await fetch('/api/tools');
      var d = await r.json();
      if (!d || d.error || !Array.isArray(d.tools)) {
        box.textContent = (d && d.error) || 'ما قدرت أجلب قائمة الأدوات.';
        return;
      }
      S.toolCatalog = d.tools;
      box.innerHTML = '';
      d.tools.forEach(function(t){
        var row = ce('div', 'toolRow');
        var head = ce('div', 'toolHead');
        head.appendChild(ce('span', 'toolName', t.name_ar || t.name));
        var b = ce('span', 'badge ' + (t.badge === 'قراءة فقط' ? 'read' : 'approve'), t.badge || '');
        head.appendChild(b);
        row.appendChild(head);
        row.appendChild(ce('div', 'toolDesc', t.description || ''));
        box.appendChild(row);
      });
    } catch(e) {
      box.textContent = 'ما قدرت أجلب قائمة الأدوات. جرّب تحديث الصفحة.';
    }
  }

  // ================================================================
  //  اللمسات الخفيفة: تبويب منزلق، ترشيح، تبديل، نسخ، إرسال، خطوات، عدّاد، نبض، تأكيد بالضغط
  // ================================================================

  // 1) مؤشر التبويب المنزلق + ترشيح الضغط على أيقونات الشريط الجانبي
  var navBox = document.getElementById('nav');
  var navInd = null;
  if (navBox) {
    navInd = ce('span', 'fx-nav-ind');
    navInd.setAttribute('aria-hidden', 'true');
    navBox.appendChild(navInd);
    navBox.addEventListener('pointerdown', function(e){
      var b = e.target && e.target.closest ? e.target.closest('button') : null;
      if (!b || !motionOk()) return;
      var r = b.getBoundingClientRect();
      var sp = ce('span', 'fx-ripple');
      sp.style.left = (e.clientX - r.left) + 'px';
      sp.style.top = (e.clientY - r.top) + 'px';
      b.appendChild(sp);
      setTimeout(function(){ if (sp.parentNode) sp.parentNode.removeChild(sp); }, 540);
    });
  }
  function updateNavIndicator(){
    if (!navBox || !navInd) return;
    var on = navBox.querySelector('button.on');
    if (!on) { navInd.style.opacity = '0'; return; }
    navInd.style.opacity = '.9';
    navInd.style.height = Math.max(12, on.offsetHeight - 14) + 'px';
    navInd.style.transform = 'translateY(' + (on.offsetTop + 7) + 'px)';
  }
  var navResizeT = null;
  window.addEventListener('resize', function(){
    if (navResizeT) clearTimeout(navResizeT);
    navResizeT = setTimeout(updateNavIndicator, 120);
  });

  // 2) انزلاق لوحتي الأدوات والإعدادات
  function slidePanel(tab){
    if (!motionOk()) return;
    if (tab !== 'tools' && tab !== 'settings') return;
    var sec = document.getElementById('tab-' + tab);
    if (!sec) return;
    sec.classList.remove('fx-drawer');
    void sec.offsetWidth;
    sec.classList.add('fx-drawer');
    sec.addEventListener('animationend', function onEnd(){
      sec.classList.remove('fx-drawer');
      sec.removeEventListener('animationend', onEnd);
    });
  }

  // 3) مفاتيح Ink Switch في الإعدادات
  function decorateSwitches(){
    ['optVoice', 'optPersona', 'optMouse', 'optMonitor', 'optClip', 'tgEnabled'].forEach(function(id){
      var inp = document.getElementById(id);
      if (!inp || inp.dataset.fxSwitch) return;
      inp.dataset.fxSwitch = '1';
      inp.classList.add('fx-switch-input');
      var label = inp.closest ? inp.closest('label') : inp.parentNode;
      if (label) label.classList.add('fx-switch-row');
      var sw = ce('span', 'fx-switch');
      sw.setAttribute('aria-hidden', 'true');
      sw.appendChild(ce('span', 'fx-switch-thumb'));
      if (inp.nextSibling) inp.parentNode.insertBefore(sw, inp.nextSibling);
      else inp.parentNode.appendChild(sw);
      inp.addEventListener('change', function(){
        play(sw, [{transform: 'scaleX(1)'}, {transform: 'scaleX(1.06)'}, {transform: 'scaleX(1)'}], {duration: 260, easing: 'ease-out'});
      });
    });
  }
  decorateSwitches();

  // 4) زر الإرسال: طائرة ورقية تنطلق وتتحول العبارة إلى «أُرسل»
  var sendBtnEl = document.getElementById('sendBtn');
  if (sendBtnEl && !sendBtnEl.dataset.fxSend) {
    sendBtnEl.dataset.fxSend = '1';
    sendBtnEl.classList.add('fx-send');
    sendBtnEl.innerHTML = '<span class="fx-plane" aria-hidden="true">' +
      '<svg viewBox="0 0 20 20"><path d="M17.5 2.5 9 11M17.5 2.5l-5 15-3.5-6.5L2.5 7.5l15-5Z"/></svg></span>' +
      '<span class="fx-swap"><span>إرسال</span><span class="fx-sent" aria-hidden="true">أُرسل</span></span>';
  }
  var sendTimer = null;
  function pulseSend(){
    if (!sendBtnEl) return;
    sendBtnEl.dataset.done = '1';
    if (sendTimer) clearTimeout(sendTimer);
    sendTimer = setTimeout(function(){
      delete sendBtnEl.dataset.done;
      var plane = sendBtnEl.querySelector('.fx-plane');
      play(plane, [
        {transform: 'translate(-16px, 10px) rotate(8deg) scale(.5)', opacity: 0},
        {transform: 'none', opacity: 1}
      ], {duration: 420, easing: 'cubic-bezier(.2,.8,.3,1.15)'});
    }, 900);
  }

  // 5) تباين/نبض صغير عند نجاح مهمة (حلقة وشرارات حول مؤشر الحالة)
  function successBurst(){
    if (!motionOk()) return;
    var status = document.querySelector('.status');
    var dot = document.getElementById('dot');
    if (!status || !dot) return;
    var sr = status.getBoundingClientRect();
    var dr = dot.getBoundingClientRect();
    var cx = dr.left + dr.width / 2 - sr.left;
    var cy = dr.top + dr.height / 2 - sr.top;
    var ring = ce('span', 'fx-ring');
    ring.style.left = (cx - 5) + 'px';
    ring.style.top = (cy - 5) + 'px';
    status.appendChild(ring);
    var ra = play(ring, [
      {transform: 'scale(.4)', opacity: .9},
      {transform: 'scale(1.9)', opacity: 0}
    ], {duration: 520, easing: 'cubic-bezier(.2,.7,.3,1)'});
    if (ra) ra.onfinish = function(){ if (ring.parentNode) ring.parentNode.removeChild(ring); };
    else setTimeout(function(){ if (ring.parentNode) ring.parentNode.removeChild(ring); }, 560);
    for (var i = 0; i < 6; i++) {
      var ang = (i / 6) * Math.PI * 2 + 0.2;
      var dist = (i % 2) ? 20 : 26;
      var sp = ce('span', 'fx-spark');
      sp.style.left = (cx - 2.5) + 'px';
      sp.style.top = (cy - 2.5) + 'px';
      status.appendChild(sp);
      play(sp, [
        {transform: 'translate(0,0) scale(1)', opacity: 1},
        {transform: 'translate(' + (Math.cos(ang) * dist).toFixed(1) + 'px,' + (Math.sin(ang) * dist).toFixed(1) + 'px) scale(.2)', opacity: 0}
      ], {duration: 540, delay: 60, easing: 'cubic-bezier(.15,.75,.3,1)'});
      (function(s){
        setTimeout(function(){ if (s.parentNode) s.parentNode.removeChild(s); }, 720);
      })(sp);
    }
    play(dot, [{transform: 'scale(1)'}, {transform: 'scale(1.35)'}, {transform: 'scale(1)'}], {duration: 420, easing: 'ease-out'});
  }

  // 6) عدّاد أرقام دوّار لبطاقات المعالج والذاكرة (النِسب المئوية فقط)
  var odoPrev = {};
  function buildOdometer(el, value, key){
    var m = /^(\d+)(%)([\s\S]*)$/.exec(value);
    if (!m) return false;
    var digits = m[1];
    var rest = m[3];
    var prev = odoPrev[key];
    var prevDigits = (prev && prev.length === digits.length) ? prev : null;
    var numWrap = ce('span', 'fx-odo-num');
    numWrap.setAttribute('dir', 'ltr');
    var base = 1.15;
    for (var i = 0; i < digits.length; i++) {
      var dNow = parseInt(digits.charAt(i), 10);
      var dPrev = prevDigits ? parseInt(prevDigits.charAt(i), 10) : dNow;
      var cell = ce('span', 'fx-odo-d');
      var strip = ce('span', 'fx-odo-strip');
      for (var n = 0; n < 10; n++) strip.appendChild(ce('span', '', String(n)));
      strip.style.transition = 'none';
      strip.style.transform = 'translateY(' + (-dPrev * base) + 'em)';
      cell.appendChild(strip);
      numWrap.appendChild(cell);
      if (motionOk() && dPrev !== dNow) {
        (function(s, to){
          void s.offsetHeight;
          s.style.transition = '';
          requestAnimationFrame(function(){
            requestAnimationFrame(function(){
              s.style.transform = 'translateY(' + (-to * base) + 'em)';
            });
          });
        })(strip, dNow);
      } else {
        strip.style.transition = 'none';
        strip.style.transform = 'translateY(' + (-dNow * base) + 'em)';
      }
    }
    numWrap.appendChild(ce('span', '', '%'));
    el.innerHTML = '';
    el.appendChild(numWrap);
    if (rest) el.appendChild(document.createTextNode(rest));
    odoPrev[key] = digits;
    return true;
  }
  function enhanceMonitor(){
    var cards = document.querySelectorAll('#monCards .stat');
    Array.prototype.forEach.call(cards, function(card, idx){
      var v = card.querySelector('.v');
      if (!v) return;
      var raw = v.textContent;
      if (!/^\d+%/.test(raw)) return;
      var k = card.querySelector('.k');
      var key = (k ? k.textContent : '') + ':' + idx;
      buildOdometer(v, raw, key);
    });
  }
  var origRenderMonitor = window.renderMonitor;
  window.renderMonitor = function(){
    if (typeof origRenderMonitor === 'function') origRenderMonitor();
    enhanceMonitor();
  };

  // 7) تأكيد بالضغط المطوّل للأفعال اللا رجعية (حذف / إغلاق)
  var HOLD_MS = 900;
  var holdState = null;
  function isHoldTarget(el){
    if (!el || !el.closest) return null;
    var b = el.closest('button');
    if (!b) return null;
    if (b.id === 'memClear' || b.id === 'vaultRemove' || b.id === 'brClose') return b;
    if (b.closest('.memoryItem') && b.textContent.trim() === 'حذف') return b;
    return null;
  }
  function addHoldBtn(b){
    if (!b || b.dataset.fxHold) return;
    b.dataset.fxHold = '1';
    b.classList.add('fx-hold');
    b.title = 'اضغط مطولًا للتأكيد';
    var fill = ce('span', 'fx-hold-fill');
    fill.setAttribute('aria-hidden', 'true');
    b.appendChild(fill);
  }
  function holdStart(b){
    if (!b || holdState) return;
    addHoldBtn(b);
    var fill = b.querySelector('.fx-hold-fill');
    if (fill) {
      fill.style.transition = 'none';
      fill.style.transform = 'scaleX(0)';
    }
    var done = false;
    var timer = setTimeout(function(){
      done = true;
      b.dataset.fxHoldDone = '1';
      cleanup();
      try { b.click(); } catch(e) {}
    }, HOLD_MS);
    if (fill) {
      requestAnimationFrame(function(){
        if (!holdState || holdState.btn !== b) return;
        fill.style.transition = motionOk() ? ('transform ' + HOLD_MS + 'ms linear') : 'none';
        fill.style.transform = 'scaleX(1)';
      });
    }
    function cleanup(){
      clearTimeout(timer);
      if (fill) {
        fill.style.transition = 'transform .16s ease-out';
        fill.style.transform = 'scaleX(0)';
      }
      holdState = null;
    }
    holdState = {btn: b, cancel: function(){ if (done) return; cleanup(); }};
  }
  function holdCancel(){ if (holdState) holdState.cancel(); }
  ['memClear', 'vaultRemove', 'brClose'].forEach(function(id){
    var b = document.getElementById(id);
    if (b) addHoldBtn(b);
  });
  document.addEventListener('pointerdown', function(e){
    if (e.button !== undefined && e.button !== 0) return;
    var b = isHoldTarget(e.target);
    if (b) holdStart(b);
  }, true);
  document.addEventListener('pointerup', holdCancel, true);
  document.addEventListener('pointercancel', holdCancel, true);
  document.addEventListener('click', function(e){
    var b = isHoldTarget(e.target);
    if (!b) return;
    if (b.dataset.fxHoldDone) {
      delete b.dataset.fxHoldDone;
      return;
    }
    e.preventDefault();
    e.stopPropagation();
    if (e.stopImmediatePropagation) e.stopImmediatePropagation();
  }, true);
  document.addEventListener('keydown', function(e){
    if (e.key !== 'Enter' && e.key !== ' ') return;
    if (e.repeat) { if (holdState) e.preventDefault(); return; }
    var b = isHoldTarget(e.target);
    if (!b) return;
    e.preventDefault();
    holdStart(b);
  }, true);
  document.addEventListener('keyup', function(e){
    if (e.key !== 'Enter' && e.key !== ' ') return;
    holdCancel();
  }, true);

  // ---------- ربط الدوال بالواجهة الأصلية ----------
  var origAddMsg = window.addMsg;
  window.addMsg = function(who, text, tools, activity){
    if (typeof origAddMsg !== 'function') return;
    origAddMsg(who, text, null);
    var box = document.getElementById('messages');
    if (!box) return;
    var d = box.lastElementChild;
    if (!d) return;
    if (who === 'bot' || who === 'user') {
      var prev = d.previousElementSibling;
      while (prev && !(prev.classList && prev.classList.contains('msg'))) prev = prev.previousElementSibling;
      if (prev && prev.classList.contains(who)) d.classList.add('grouped');
      // زر النسخ بأيقونة وخط علامة يترسو عند النسخ
      var acts = d.querySelector('.msgActions');
      if (acts) {
        var btns = acts.querySelectorAll('button');
        for (var bi = 0; bi < btns.length; bi++) {
          var cb = btns[bi];
          if (cb.dataset.fxCopy) continue;
          var labTxt = cb.textContent.trim();
          if (labTxt !== 'نسخ' && labTxt !== 'تم النسخ') continue;
          cb.dataset.fxCopy = '1';
          cb.classList.add('fx-copy');
          cb.innerHTML = '<span class="fx-ci" aria-hidden="true">' +
            '<svg class="fx-clip" viewBox="0 0 20 20"><rect x="6.5" y="6.5" width="10" height="10" rx="2.5"/><path d="M13.5 6.5V5a1.5 1.5 0 0 0-1.5-1.5H5A1.5 1.5 0 0 0 3.5 5v7A1.5 1.5 0 0 0 5 13.5h1.5"/></svg>' +
            '<svg class="fx-check" viewBox="0 0 20 20"><path d="M4.5 10.5l3.5 3.5 7.5-8"/></svg></span>' +
            '<span class="fx-ct">نسخ</span>';
          (function(button, msgText){
            button.onclick = function(){
              try { if (navigator.clipboard) navigator.clipboard.writeText(msgText || ''); } catch(e) {}
              var lab = button.querySelector('.fx-ct');
              button.dataset.done = '1';
              if (lab) lab.textContent = 'تم النسخ';
              play(button, [{transform: 'scale(.92)'}, {transform: 'scale(1.04)'}, {transform: 'scale(1)'}], {duration: 320, easing: 'cubic-bezier(.3,1.45,.5,1)'});
              if (button._fxT) clearTimeout(button._fxT);
              button._fxT = setTimeout(function(){
                delete button.dataset.done;
                if (lab) lab.textContent = 'نسخ';
              }, 1400);
            };
          })(cb, text);
        }
      }
    }
    function insert(el){
      if (acts && acts.parentNode === d) d.insertBefore(el, acts); else d.appendChild(el);
    }
    if (activity && activity.length) insert(activityEl(activity));
    if (tools && tools.length) insert(toolSummaryEl(tools));
    box.scrollTop = box.scrollHeight;
  };

  window.renderPending = function(){
    var pendingEl = document.getElementById('pendingBox');
    if (!pendingEl) return;
    pendingEl.innerHTML = '';
    (S.pending || []).forEach(function(p){
      var card = ce('div', 'approveCard');
      var title = ce('div', '', 'يطلب موافقتك: ' + (p.name_ar || p.name));
      title.style.fontWeight = '600';
      title.style.marginBottom = '6px';
      card.appendChild(title);
      card.appendChild(ce('div', 'pv', p.preview || ''));
      var btns = ce('div', 'btns');
      var ok = ce('button', 'pri small', 'موافق');
      var no = ce('button', 'danger small', 'رفض');
      ok.onclick = function(){ window.decide(p.id, true); };
      no.onclick = function(){ window.decide(p.id, false); };
      btns.appendChild(ok); btns.appendChild(no);
      card.appendChild(btns);
      pendingEl.appendChild(card);
    });
  };

  // v3.8: ملامح يضحك/مندهش حسب نتيجة الرد (نجاح، مزحة، مفاجأة، أول نتيجة)
  var dd38FirstResult = false;
  function dd38PositiveReply(text){
    var t = String(text || '').trim();
    if (!t) return false;
    if (t === 'تم' || t === 'تمّ' || t === 'تمت' || t === 'تم ✓') return true;
    return /(ههه|😂|🤣|😄|😁|😆|نكتة|مزحة|تمّ|تم بنجاح|بنجاح|خلصت|خلص |نجح|أنجز|ممتاز|رائع|مبروك|يعطيك العافية|✓)/.test(t);
  }
  function dd38SurprisingReply(text){
    return /(أول مرة|لأول مرة|ما توقعت|مفاجأة|مفاجئ|عجيب|مندهش|تخيل|واو|😲|😮|😱)/.test(String(text || ''));
  }

  window.applyReply = function(d){
    d = d || {};
    S.pending = d.pending || [];
    var act = d.activity || (S.live ? S.live.steps.slice() : []);
    if (S.pending.length) {
      window.renderPending();
      if (!S.live) startLiveActivity();
      replaceLiveActivity(act);
      window.setStatus('بانتظار موافقتك', true);
      window.setExpression('surprised');
    } else {
      window.renderPending();
      endLiveActivity();
      var anyOk = false;
      if (d.tools && d.tools.length) {
        window.addMsg('bot', d.reply || 'نتيجة الأمر:', d.tools, act);
        for (var ti = 0; ti < d.tools.length; ti++) {
          if (d.tools[ti].approved !== false) { anyOk = true; break; }
        }
        if (anyOk) successBurst();
      }
      else if (d.reply) window.addMsg('bot', d.reply, null, act);
      window.setStatus(S.online ? 'جاهز' : 'بدون إنترنت', false);
      var expr = d.expression || 'happy';
      var hold = 0;
      if (expr === 'happy') {
        if (d.tools && d.tools.length && anyOk && !dd38FirstResult) {
          dd38FirstResult = true;
          expr = 'surprised';
          hold = 1800;
        } else if ((d.tools && d.tools.length && anyOk) || dd38PositiveReply(d.reply)) {
          expr = 'laugh';
          hold = 1800;
        } else if (dd38SurprisingReply(d.reply)) {
          expr = 'surprised';
          hold = 1800;
        }
      }
      window.setExpression(expr, hold);
    }
    if (d.reply && S.cfg && S.cfg.voice_reply && typeof window.speak === 'function') window.speak(d.reply);
    if (d.error && !d.reply) window.addMsg('system', d.error);
  };

  window.sendChat = async function(forcedText){
    var boxEl = document.getElementById('box');
    var text = forcedText != null ? forcedText : (boxEl ? boxEl.value.trim() : '');
    var files = (S.files || []).slice();
    if (!text && !files.length) return;
    pulseSend();
    window.addMsg('user', text || '(ملف مرفق)');
    if (forcedText == null && boxEl) boxEl.value = '';
    S.files = [];
    if (typeof window.renderChips === 'function') window.renderChips();
    window.setStatus('يفكر…', true);
    window.setExpression('thinking');
    startLiveActivity();
    var d = await window.post('/api/chat', {text: text, files: files});
    if (d && d.reply) window.setStatus('يكتب…', true);
    window.applyReply(d || {});
  };

  window.quickTool = async function(name, args){
    window.switchTab('chat');
    startLiveActivity();
    var d = await window.post('/api/quicktool', {name: name, args: args || {}});
    if (d && d.pending) {
      S.pending = d.pending;
      window.applyReply(d);
    } else if (d && d.error) {
      endLiveActivity();
      window.addMsg('system', d.error);
    }
  };

  var origHandleEvent = window.handleEvent;
  window.handleEvent = function(ev){
    if (!ev) return;
    if (ev.type === 'activity') {
      pushLiveActivity({stage: ev.stage, text: ev.text});
    } else if (ev.type === 'terminal') {
      handleTerminalEvent(ev, false);
    }
    if (typeof origHandleEvent === 'function') origHandleEvent(ev);
  };

  var origSwitchTab = window.switchTab;
  window.switchTab = function(tab){
    if (typeof origSwitchTab === 'function') origSwitchTab(tab);
    if (tab === 'tools') loadTools();
    if (tab === 'terminal') renderTerminal();
    updateNavIndicator();
    slidePanel(tab);
  };

  var origLoadState = window.loadState;
  window.loadState = async function(){
    if (typeof origLoadState === 'function') await origLoadState();
    if (!S.locked) { loadTools(); loadTerminal(); }
    decorateSwitches();
    updateNavIndicator();
    setTimeout(updateNavIndicator, 350);
  };

  // أزرار الإضافات
  var clearBtn2 = document.getElementById('termClear');
  if (clearBtn2) clearBtn2.onclick = function(){ S.termEntries = []; renderTerminal(); };
  var refreshBtn2 = document.getElementById('toolsRefresh');
  if (refreshBtn2) refreshBtn2.onclick = loadTools;

  var aboutEl = document.getElementById('aboutText');
  if (aboutEl && aboutEl.textContent.indexOf('3.0') !== -1) {
    aboutEl.textContent = aboutEl.textContent.replace('3.0', '3.1');
  }

  updateNavIndicator();
  window.addEventListener('load', function(){ updateNavIndicator(); });

  renderTerminal();
})();
