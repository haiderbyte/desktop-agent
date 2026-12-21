# -*- coding: utf-8 -*-
"""تعديلات على سكربت الرقعة قبل تشغيله."""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "scripts", "v33_patch.py")


def rep(old, new):
    with io.open(P, "r", encoding="utf-8") as f:
        text = f.read()
    if old not in text:
        raise SystemExit("TWEAK ANCHOR NOT FOUND: " + old[:120])
    with io.open(P, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(old, new))


rep('check("drawing preview says «سيرسم ... في الرسام» and tool is «ارسم»",',
    'check("drawing preview says sirsim fil rassam and tool name is rasm",')

rep('          st == 200 and all(x in v33_text for x in ("connList", "cxCard", "cxConnect", "aiDockBtn", "المفاتيح تُخزَّن مشفّرة")), st)',
    '          st == 200 and all(x in v33_text for x in ("connList", "cxCard", "cxConnect", "aiDockBtn", "المفاتيح تُخزَّن مشفّرة"))\n'
    '          and "بوت تيليجرام (داخل التطبيق)" not in v33_text, st)')

rep("      head.appendChild(ce('b', '', 'الربط — وش الموجود فعلاً'));",
    "      head.appendChild(ce('b', '', 'التطبيقات المربوطة'));")

rep('''      var tgOk = !!(S.cfg && S.cfg.telegram && S.cfg.telegram.enabled && S.cfg.telegram.token && S.cfg.telegram.chat_id);
      panel.appendChild(addRow('بوت تيليجرام (داخل التطبيق)', tgOk,
        'يرسل لك تنبيهاتك ويتيح ترسل أوامرك للمساعد من تيليجرام.', '', true));
      (S.connectors || []).forEach(function(c){
        panel.appendChild(addRow(c.name, !!c.connected, c.description || '', c.id, false));
      });
''',
'''      var connected = (S.connectors || []).filter(function(c){ return !!c.connected; });
      if (!connected.length) {
        panel.appendChild(ce('div', 'rWhy', 'ما فيه تطبيقات مربوطة بعد.'));
      }
      connected.forEach(function(c){
        panel.appendChild(addRow(c.name, true, c.description || '', c.id, false));
      });
''')

rep('- **زر الذكاء والربط**: زر صغير بجانب مؤشر الحالة يعرض قائمة بكل ما هو موجود فعلاً (التطبيقات المربوطة/غير المربوطة، سيرفر MCP، بوت تيليجرام) مع حالة كل واحدة وفقرة فائدة وزر «اربط» أو «اديرها».',
    '- **زر الذكاء والربط**: زر صغير بجانب مؤشر الحالة يعرض قائمة بالتطبيقات المربوطة فقط (Gmail، التقويم، GitHub، Drive، Notion، Slack، Todoist، سيرفرات MCP...) مع وش تستفيد من كل واحدة وزر «اديرها».')

print("TWEAKS APPLIED")
