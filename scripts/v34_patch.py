# -*- coding: utf-8 -*-
"""تطبيق رقعة 3.4: قائمة الأوامر السريعة «/» — يُشغَّل مرة واحدة ثم يُحذف."""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EDITS = {
    'app/engine.py': [
        (r'''COMPACT_CHARS = 26000


class Engine:
''', r'''COMPACT_CHARS = 26000

# أوضاع سريعة تُختار من قائمة «/» في الواجهة وتُضاف إلى تعليمات النظام.
MODE_PROMPTS = {
    "thinking": (
        "\n[وضع التفكير العميق]\n"
        "فكّر بخطوات منطقية قبل الرد: حلّل الطلب، قسّمه لأجزاء، تحقق من الفرضيات والنتيجة، "
        "ثم أعطِ جوابًا نهائيًا مرتّبًا ومختصرًا. لا تعرض أفكارك الداخلية حرفيًا."
    ),
    "draw": (
        "\n[وضع الرسم]\n"
        "المستخدم اختار «ارسم». استخدم أداة draw_art حتمًا لرسم المطلوب بالفأرة داخل الرسام: "
        "اختر subject مناسبًا (dog/cat/rabbit/lion/house/flower/star/tree/car/face) أو polylines حرة، "
        "ثم بعد الرسم استخدم read_screen للتأكد ووصف النتيجة بإيجاز."
    ),
    "research": (
        "\n[وضع البحث التفصيلي]\n"
        "اتبع خطة متعددة الخطوات: (1) اكتب خطة قصيرة مرقّمة لما ستبحث عنه. "
        "(2) ابحث في المصادر المتاحة: المتصفح الخاص (browser: action=open ثم action=text) لفتح صفحات البحث وقراءتها، "
        "وsearch_files في ملفات الجهاز، وsearch_memory في الذاكرة، وread_screen إذا احتاج قراءة الشاشة. "
        "(3) سجّل الملاحظات المهمة بـ remember_fact إن كان فيها ما يستحق الحفظ. "
        "(4) راجع النتائج وقدّم ملخصًا منظّمًا بالنقاط مع الخطوة التالية."
    ),
}
ALLOWED_MODES = tuple(MODE_PROMPTS)


class Engine:
'''),
        (r'''        self.activity = []

''', r'''        self.activity = []
        self.request_modes = []

'''),
        (r'''    # ---------- خطوة الموديل ----------
    def _system_text(self):
''', r'''    # ---------- خطوة الموديل ----------
    @staticmethod
    def _parse_modes(mode):
        """يحوّل قيمة mode (نص مثل «thinking,draw» أو قائمة) إلى أوضاع معروفة فقط."""
        if isinstance(mode, str):
            raw = re.split(r"[\s,;+]+", mode.strip().lower())
        elif isinstance(mode, (list, tuple, set)):
            raw = [str(m).strip().lower() for m in mode]
        else:
            raw = []
        out = []
        for m in raw:
            if m in MODE_PROMPTS and m not in out:
                out.append(m)
        return out

    def _system_text(self):
'''),
        (r'''        parts = [SYSTEM_PROMPT]
        mem_ctx = self.mem.system_context()
''', r'''        parts = [SYSTEM_PROMPT]
        for m in self.request_modes:
            parts.append(MODE_PROMPTS[m])
        mem_ctx = self.mem.system_context()
'''),
        (r'''    # ---------- الواجهة العامة ----------
    def chat(self, text, files=None, source="ui"):
        with self.lock:
''', r'''    # ---------- الواجهة العامة ----------
    def chat(self, text, files=None, mode="", source="ui"):
        with self.lock:
'''),
        (r'''                return {"locked": True, "reply": "التطبيق مقفل. اكتب كلمة المرور أولًا.", "pending": [], "expression": "sad", "tools": [], "activity": []}
            text = (text or "").strip()
''', r'''                return {"locked": True, "reply": "التطبيق مقفل. اكتب كلمة المرور أولًا.", "pending": [], "expression": "sad", "tools": [], "activity": []}
            modes = self._parse_modes(mode)
            self.request_modes = modes
            text = (text or "").strip()
'''),
        (r'''            self.mem.learn(text)
            if self._is_greeting(text) and not images:
                reply = self._greeting_reply()
''', r'''            self.mem.learn(text)
            if self._is_greeting(text) and not images and not modes:
                reply = self._greeting_reply()
'''),
        (r'''            self._maybe_compact(cfg)
            self._act("thinking", "يفكّر…")
            return self._step()
''', r'''            self._maybe_compact(cfg)
            self._act("thinking", "يفكّر بعمق…" if "thinking" in modes else "يفكّر…")
            return self._step()
'''),
        (r'''            self.activity = []
            self._save()
''', r'''            self.activity = []
            self.request_modes = []
            self._save()
'''),
    ],
    'app/server.py': [
        (r'''
VERSION = "3.3.0"

''', r'''
VERSION = "3.4.0"

'''),
        (r'''                extra_tag += '\n<script src="/assets/ui_v33.js"></script>'
                if "</body>" in page:
''', r'''                extra_tag += '\n<script src="/assets/ui_v33.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v34.js"></script>'
                if "</body>" in page:
'''),
        (r'''        if path == "/api/chat":
            res = APP.engine.chat(body.get("text") or "", body.get("files") or [])
            return self._json(res)
''', r'''        if path == "/api/chat":
            res = APP.engine.chat(body.get("text") or "", body.get("files") or [],
                                  mode=body.get("mode") or "")
            return self._json(res)
'''),
    ],
    'app/connectors.py': [
        (r'''
UA = "DazaiDesktop/3.3"
TIMEOUT = 20
''', r'''
UA = "DazaiDesktop/3.4"
TIMEOUT = 20
'''),
        (r'''        "protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "DazaiDesktop", "version": "3.3.0"}}, rid=1)
    session = hdrs.get("mcp-session-id") or ""
''', r'''        "protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "DazaiDesktop", "version": "3.4.0"}}, rid=1)
    session = hdrs.get("mcp-session-id") or ""
'''),
    ],
    'installer/DazaiDesktop.iss': [
        (r'''; سكربت Inno Setup لتثبيت DazaiDesktop 3.3
; نافذة التطبيق بمحرك WebView2 المدمج في ويندوز 10/11 (يُحزم داخل الـexe عبر pywebview)،
''', r'''; سكربت Inno Setup لتثبيت DazaiDesktop 3.4
; نافذة التطبيق بمحرك WebView2 المدمج في ويندوز 10/11 (يُحزم داخل الـexe عبر pywebview)،
'''),
        (r'''#define MyAppName "DazaiDesktop"
#define MyAppVersion "3.3.0"
; pywebview/pythonnet وملفات WebView2 المجمّعة داخل DazaiDesktop.exe
''', r'''#define MyAppName "DazaiDesktop"
#define MyAppVersion "3.4.0"
; pywebview/pythonnet وملفات WebView2 المجمّعة داخل DazaiDesktop.exe
'''),
    ],
    'ui.html': [
        (r'''          <button id="micBtn" class="small" style="height:44px">صوت</button>
          <textarea id="box" placeholder="اكتب أمرك هنا... مثلاً: افتح المتصفح وابحث عن الطقس"></textarea>
          <button id="sendBtn" class="pri" style="height:44px">إرسال</button>
''', r'''          <button id="micBtn" class="small" style="height:44px">صوت</button>
          <textarea id="box" placeholder="اكتب أمرك هنا... أو اكتب / للأوامر"></textarea>
          <button id="sendBtn" class="pri" style="height:44px">إرسال</button>
'''),
        (r'''        <h3>حول</h3>
        <p class="smallText" id="aboutText">DazaiDesktop 3.0 — مساعد سطح مكتب عربي محلي، إعداداتك تُحفظ في %APPDATA%\DazaiDesktop وتبقى بعد التحديث.</p>
      </div>
''', r'''        <h3>حول</h3>
        <p class="smallText" id="aboutText">DazaiDesktop 3.4 — مساعد سطح مكتب عربي محلي، إعداداتك تُحفظ في %APPDATA%\DazaiDesktop وتبقى بعد التحديث.</p>
      </div>
'''),
    ],
    'README.md': [
        (r'''# DazaiDesktop 3.3

''', r'''# DazaiDesktop 3.4

'''),
        (r'''- **الرسم بالفأرة («ارسم»)**: يرسم داخل الرسام (Paint) أو أي نافذة رسم: كلب، قطة، أرنب، أسد، بيت، زهرة، نجمة، شجرة، سيارة، وجه، أو خطوط حرة. تتحرك عصا المؤشر مع الرسم، ويتوقف فورًا إذا تحرّك الماوس أو ضُغط Ctrl+Alt+S، وبعد الرسم يقرأ الشاشة ليتأكد.
- **مثبّت**: Setup يثبّت في Program Files مع اختصار سطح المكتب وقائمة ابدأ ومدخل في إضافة/إزالة البرامج، والتحديثات تحفظ إعداداتك في `%APPDATA%\DazaiDesktop`.
''', r'''- **الرسم بالفأرة («ارسم»)**: يرسم داخل الرسام (Paint) أو أي نافذة رسم: كلب، قطة، أرنب، أسد، بيت، زهرة، نجمة، شجرة، سيارة، وجه، أو خطوط حرة. تتحرك عصا المؤشر مع الرسم، ويتوقف فورًا إذا تحرّك الماوس أو ضُغط Ctrl+Alt+S، وبعد الرسم يقرأ الشاشة ليتأكد.
- **أوامر سريعة من «/»**: مربع الكتابة يقول «اكتب / للأوامر»؛ اكتب «/» أو اضغط زر «/» الصغير بجانب زر الإرسال فتفتح لوحة داكنة مستديرة فوق المربع فيها أوامر سريعة بأيقونات خطية وعناوين عربية: «ارسم» (يبدأ وضع الرسم ويسألك وش تبغى أرسم؟)، «تفكير عميق» (يضيف تعليمات تفكير خطوة بخطوة إلى تعليمات النظام ويعرض كرة التنفّس بجانب الوضع النشط)، «البحث التفصيلي» (خطة بحث متعددة الخطوات عبر المتصفح الخاص والملفات والذاكرة)، «تعلّم» (يحفظ معلومة عنك في الذاكرة ويسأل «ماذا أتعلم عنك؟»)، «GitHub» (يفتح بطاقة ربط GitHub داخل المحادثة)، و«لقطة شاشة» و«تلخيص الجلسة» و«قراءة الشاشة» و«حالة الجهاز». تنقّل بالأسهم، واختيار بـEnter، وإغلاق بـEsc، وتصفية أثناء الكتابة بعد «/»، والأوضاع النشطة تظهر كشرائح فوق المربع يمكن إلغاؤها.
- **مثبّت**: Setup يثبّت في Program Files مع اختصار سطح المكتب وقائمة ابدأ ومدخل في إضافة/إزالة البرامج، والتحديثات تحفظ إعداداتك في `%APPDATA%\DazaiDesktop`.
'''),
    ],
    'tests/smoke_check.py': [
        (r'''    check("state includes cfg", st == 200 and isinstance(d, dict) and isinstance(d.get("cfg"), dict))
    st, d = req(port, "GET", "/api/state?t=" + urllib.parse.quote(tok))
''', r'''    check("state includes cfg", st == 200 and isinstance(d, dict) and isinstance(d.get("cfg"), dict))
    check("app version is 3.4.0", st == 200 and isinstance(d, dict) and d.get("version") == "3.4.0", d.get("version") if isinstance(d, dict) else d)
    st, d = req(port, "GET", "/api/state?t=" + urllib.parse.quote(tok))
'''),
        (r'''    check("UI injects extra UI layer (tools/activity/terminal)", marks_ok)
    st, body = req(port, "GET", "/assets/ui_extra.js")
''', r'''    check("UI injects extra UI layer (tools/activity/terminal)", marks_ok)
    if isinstance(body, bytes):
        v34_ok = b"ui_v34.js" in body and "اكتب / للأوامر".encode("utf-8") in body
    else:
        v34_ok = "ui_v34.js" in str(body) and "اكتب / للأوامر" in str(body)
    check("UI injects v3.4 slash menu layer and keeps the / hint", v34_ok)
    st, body = req(port, "GET", "/assets/ui_extra.js")
'''),
        (r'''          and "بوت تيليجرام (داخل التطبيق)" not in v33_text, st)
    st, d = req(port, "GET", "/api/connectors")
''', r'''          and "بوت تيليجرام (داخل التطبيق)" not in v33_text, st)
    st, body = req(port, "GET", "/assets/ui_v34.js")
    v34_text = body if isinstance(body, str) else body.decode("utf-8", "ignore") if isinstance(body, bytes) else ""
    slash_labels = ("ارسم", "تفكير عميق", "البحث التفصيلي", "تعلّم", "GitHub", "تلخيص الجلسة", "لقطة شاشة")
    check("UI v3.4 slash menu layer served with all quick commands",
          st == 200 and all(x in v34_text for x in slash_labels), st)
    check("slash menu has dark panel, line icons, keyboard nav, Esc and filtering",
          st == 200 and all(x in v34_text for x in ("slashPanel", "slashItem", "slashBtn", "slashList",
                                                     "ArrowDown", "ArrowUp", "Escape", "اكتب / للأوامر",
                                                     "<svg", "mode"))
          and "تعلّم — ماذا أتعلم عنك؟" in v34_text, st)
    st, d = req(port, "GET", "/api/connectors")
'''),
        (r'''
    # --- ملف المنفذ والرابط ---
''', r'''
    # --- الأوامر السريعة: أوضاع النظام (تفكير عميق/رسم/بحث تفصيلي) ---
    saved_gen3 = providers.generate
    saved_cfg3 = config.load_config()
    try:
        cfg_m = config.load_config()
        cfg_m["provider"] = "ollama"
        cfg_m["model"] = "smoke-model"
        config.save_config(cfg_m)
        systems = []

        def fake_modes(provider, model, messages, tools=None, system="", **kw):
            systems.append(system or "")
            return {"text": "طيب", "calls": []}

        providers.generate = fake_modes
        e_m = EngineClass(MemoryStore(), lambda ev: None)
        r_m = e_m.chat("فكّر", mode="thinking")
        check("thinking mode adds reasoning instruction to system prompt",
              bool(systems) and "وضع التفكير العميق" in systems[-1], (systems[-1:] or [""])[0][:160])
        check("thinking mode shows deep thinking step (breathing orb activity)",
              any("يفكّر بعمق" in (a.get("text") or "") for a in (r_m.get("activity") or [])),
              r_m.get("activity"))
        e_m.chat("ارسم قطة", mode="draw")
        check("draw mode instructs the model to use draw_art",
              "وضع الرسم" in systems[-1] and "draw_art" in systems[-1])
        e_m.chat("ابحث عن الموضوع", mode="research,thinking")
        check("deep research mode adds a multi-step plan instruction",
              "وضع البحث التفصيلي" in systems[-1] and "وضع التفكير العميق" in systems[-1]
              and "browser" in systems[-1] and "remember_fact" in systems[-1])
        e_m.chat("مرة ثانية", mode="bogus")
        check("unknown modes ignored and modes reset between messages",
              e_m.request_modes == [] and "وضع التفكير العميق" not in systems[-1], e_m.request_modes)
        check("mode parser accepts lists and dedupes",
              EngineClass._parse_modes(["Thinking", "draw", "draw", "x"]) == ["thinking", "draw"],
              EngineClass._parse_modes(["Thinking", "draw", "draw", "x"]))
    finally:
        providers.generate = saved_gen3
        config.save_config(saved_cfg3)

    # --- واجهة /api/chat تمرر الوضع إلى المحرّك ---
    orig_chat_api = server.APP.engine.chat
    captured_mode = {}

    def fake_chat_api(text, files=None, mode="", **kw):
        captured_mode["mode"] = mode
        return {"reply": "تم", "pending": [], "expression": "happy", "tools": [], "activity": []}

    server.APP.engine.chat = fake_chat_api
    try:
        st, d = req(port, "POST", "/api/chat", {"text": "ارسم قطة", "mode": "draw"}, token=tok)
        check("POST /api/chat forwards mode to the engine",
              st == 200 and captured_mode.get("mode") == "draw", (st, d, captured_mode))
    finally:
        server.APP.engine.chat = orig_chat_api

    # --- ملف المنفذ والرابط ---
'''),
    ],
}


def main():
    for rel, pairs in EDITS.items():
        p = os.path.join(ROOT, rel)
        with io.open(p, 'r', encoding='utf-8', newline='') as f:
            raw = f.read()
        crlf = '\r\n' in raw
        s = raw.replace('\r\n', '\n')
        for old, new in pairs:
            if old in s:
                s = s.replace(old, new, 1)
            elif new not in s:
                raise SystemExit('patch block missing in ' + rel + ' :: ' + old[:70])
        if crlf:
            s = s.replace('\n', '\r\n')
        with io.open(p, 'w', encoding='utf-8', newline='') as f:
            f.write(s)
        print('patched ' + rel)
    print('PATCH 3.4 APPLIED')


if __name__ == '__main__':
    main()
