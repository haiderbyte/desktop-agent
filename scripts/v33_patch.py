# -*- coding: utf-8 -*-
"""رقعة 3.3.0: تدمج أدوات الربط والرسم والاقتراح داخل الملفات القائمة."""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path):
    with io.open(os.path.join(ROOT, path), "r", encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with io.open(os.path.join(ROOT, path), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rep(path, old, new, count=1):
    text = read(path)
    if old not in text:
        raise SystemExit("ANCHOR NOT FOUND in %s:\n%s" % (path, old[:300]))
    n = text.count(old)
    if count and n != count:
        raise SystemExit("ANCHOR COUNT %d != %d in %s:\n%s" % (n, count, path, old[:200]))
    text = text.replace(old, new)
    write(path, text)
    print("patched", path, "(+%d chars)" % (len(new) - len(old)))


# ------------------------------------------------------------ config.py
rep("app/config.py",
    '    "macros": [],\n}',
    '    "macros": [],\n    "connectors": {},\n}')

rep("app/config.py",
    '''        tg["token"] = token
        cfg["telegram"] = tg
        if legacy_keys or legacy_token:
            # ترحيل: نقل الأسرار من config.json النصي إلى الملف المشفّر
            _save_secrets({"keys": keys, "telegram_token": token})
            clean = copy.deepcopy(cfg)
            clean.pop("keys", None)
            if isinstance(clean.get("telegram"), dict):
                clean["telegram"]["token"] = ""
            _write_config(clean)
''',
    '''        tg["token"] = token
        cfg["telegram"] = tg
        conns = sec.get("connectors") if isinstance(sec.get("connectors"), dict) else {}
        legacy_conns = data.get("connectors") if isinstance(data.get("connectors"), dict) else {}
        if not conns and legacy_conns:
            conns = legacy_conns
        cfg["connectors"] = conns
        if legacy_keys or legacy_token or legacy_conns:
            # ترحيل: نقل الأسرار من config.json النصي إلى الملف المشفّر
            _save_secrets({"keys": keys, "telegram_token": token, "connectors": conns})
            clean = copy.deepcopy(cfg)
            clean.pop("keys", None)
            clean.pop("connectors", None)
            if isinstance(clean.get("telegram"), dict):
                clean["telegram"]["token"] = ""
            _write_config(clean)
''')

rep("app/config.py",
    '''        tg_token = str((cfg.get("telegram") or {}).get("token") or "")
        _save_secrets({"keys": keys, "telegram_token": tg_token})
        clean = copy.deepcopy(cfg)
        clean.pop("keys", None)
        if isinstance(clean.get("telegram"), dict):
            clean["telegram"]["token"] = ""
        _write_config(clean)
''',
    '''        tg_token = str((cfg.get("telegram") or {}).get("token") or "")
        conns = cfg.get("connectors") if isinstance(cfg.get("connectors"), dict) else {}
        _save_secrets({"keys": keys, "telegram_token": tg_token, "connectors": conns})
        clean = copy.deepcopy(cfg)
        clean.pop("keys", None)
        clean.pop("connectors", None)
        if isinstance(clean.get("telegram"), dict):
            clean["telegram"]["token"] = ""
        _write_config(clean)
''')

# ------------------------------------------------------------ server.py
rep("app/server.py",
    "from app import local_models, monitor, providers, tools",
    "from app import connectors, local_models, monitor, providers, tools")

rep("app/server.py", 'VERSION = "3.1.0"', 'VERSION = "3.3.0"')

rep("app/server.py",
    "                extra_tag = '<script src=\"/assets/ui_extra.js\"></script>'\n",
    "                extra_tag = '<script src=\"/assets/ui_extra.js\"></script>'\n"
    "                extra_tag += '\\n<script src=\"/assets/ui_v33.js\"></script>'\n")

rep("app/server.py",
    '''        if path == "/api/tools":
            if not self._guard():
                return
            return self._json({"tools": tools.tool_catalog()})
''',
    '''        if path == "/api/tools":
            if not self._guard():
                return
            return self._json({"tools": tools.tool_catalog()})
        if path == "/api/connectors":
            if not self._guard():
                return
            return self._json({"connectors": connectors.catalog(load_config())})
''')

rep("app/server.py",
    '''        if path == "/api/telegram":
            return self._telegram(body)
        if path == "/api/reveal":
''',
    '''        if path == "/api/telegram":
            return self._telegram(body)
        if path == "/api/connectors":
            return self._connectors(body)
        if path == "/api/reveal":
''')

rep("app/server.py",
    '''

def serve():
    global AUTH_TOKEN
''',
    '''
    def _connectors(self, body):
        action = (body.get("action") or "").strip().lower()
        cid = str(body.get("id") or "").strip()
        cfg = load_config()
        if action == "save":
            values = body.get("values") if isinstance(body.get("values"), dict) else {}
            res = connectors.save(cfg, cid, values)
            if res.get("error"):
                return self._json({"error": res["error"]}, 400)
            return self._json({"ok": True, "connectors": connectors.catalog(load_config()),
                               "connector": res.get("connector")})
        if action == "test":
            values = body.get("values") if isinstance(body.get("values"), dict) else None
            res = connectors.test(cfg, cid, values)
            return self._json({"ok": bool(res.get("ok")), "message": res.get("message") or "",
                               "error": res.get("error") or "",
                               "connectors": connectors.catalog(load_config())})
        if action == "disconnect":
            connectors.disconnect(cfg, cid)
            return self._json({"ok": True, "connectors": connectors.catalog(load_config())})
        return self._json({"error": "إجراء غير معروف"}, 400)


def serve():
    global AUTH_TOKEN
''')

# ------------------------------------------------------------ engine.py
rep("app/engine.py",
    "from app import desktop, pdf_tools, providers, tools",
    "from app import connectors, desktop, pdf_tools, providers, tools")

rep("app/engine.py",
    '    "- الذاكرة: استخدم remember_fact لحفظ الحقائق المهمة عن المستخدم، وsearch_memory عند الحاجة.\\n"\n)',
    '    "- الذاكرة: استخدم remember_fact لحفظ الحقائق المهمة عن المستخدم، وsearch_memory عند الحاجة.\\n"\n'
    '    "- الربط: التطبيقات الخارجية (Gmail، Google Calendar، GitHub، Drive، Notion، Slack، Linear، Todoist، Telegram، سيرفر MCP) تُربط من قسم «الربط». "\n'
    '    "إذا احتاج طلب المستخدم تطبيقًا غير مربوط أو قال «اربط مع Gmail» فلا تقل «ما أعرف أربط»؛ استخدم أداة suggest_connect "\n'
    '    "لتظهر له بطاقة ربط داخل المحادثة فيها خانة المفتاح وزر «اربط». بعد الربط تظهر أدوات التطبيق مثل gmail_list_messages وتُستدعى بعد موافقة المستخدم.\\n"\n'
    '    "- الرسم: استخدم draw_art لرسمة بالفأرة داخل الرسام (subject: dog/cat/rabbit/lion/house/flower/star/tree/car/face أو polylines حرة من 0 إلى 1)، وبعدها يمكنك قراءة الشاشة بـ read_screen للتأكد.\\n"\n)')

rep("app/engine.py",
    '''        try:
            res = providers.generate(
                cfg.get("provider"), cfg.get("model"), self.history,
                tools=tools.TOOLS, system=self._system_text(),
''',
    '''        extra_tools = []
        try:
            extra_tools = connectors.tools_specs(cfg)
        except Exception:
            extra_tools = []
        all_tools = list(tools.TOOLS) + extra_tools
        try:
            res = providers.generate(
                cfg.get("provider"), cfg.get("model"), self.history,
                tools=all_tools, system=self._system_text(),
''')

rep("app/engine.py",
    '''            if name not in tools.TOOL_NAMES:
                continue
''',
    '''            if name not in tools.TOOL_NAMES and not connectors.has_tool(cfg, name):
                continue
''')

rep("app/engine.py",
    '''            item = {"id": cid, "name": name, "args": args, "preview": tools.preview(name, args), "quick": False}
''',
    '''            item = {"id": cid, "name": name, "args": args, "preview": tools.preview(name, args),
                    "desc": tools.tool_desc(name), "destructive": tools.is_destructive(name), "quick": False}
''')

rep("app/engine.py",
    '''            pending_out.append({"id": cid, "name": name, "name_ar": name_ar, "short": short,
                                "preview": item["preview"]})
''',
    '''            pending_out.append({"id": cid, "name": name, "name_ar": name_ar, "short": short,
                                "preview": item["preview"], "desc": item.get("desc") or "",
                                "destructive": bool(item.get("destructive"))})
''')

rep("app/engine.py",
    '''                    run_label = "ينفّذ PowerShell…" if item["name"] == "run_command" else ("ينفّذ %s…" % name_ar)
''',
    '''                    run_label = "ينفّذ PowerShell…" if item["name"] == "run_command" else (
                        "يرسم بالفأرة…" if item["name"] == "draw_art" else ("ينفّذ %s…" % name_ar))
''')

rep("app/engine.py",
    '''                    mouse_tool = item["name"] in ("move_mouse", "mouse_click")
''',
    '''                    mouse_tool = item["name"] in ("move_mouse", "mouse_click", "draw_art")
''')

rep("app/engine.py",
    '''                    pend_out.append({"id": cid, "name": it["name"], "name_ar": tools.tool_name_ar(it["name"]),
                                     "short": tools.tool_short(it["name"]), "preview": it["preview"]})
''',
    '''                    pend_out.append({"id": cid, "name": it["name"], "name_ar": tools.tool_name_ar(it["name"]),
                                     "short": tools.tool_short(it["name"]), "preview": it["preview"],
                                     "desc": it.get("desc") or tools.tool_desc(it["name"]),
                                     "destructive": bool(it.get("destructive"))})
''')

rep("app/engine.py",
    '''            if name not in tools.TOOL_NAMES:
                return {"error": "أداة غير معروفة"}
''',
    '''            if name not in tools.TOOL_NAMES and not connectors.has_tool(load_config(), name):
                return {"error": "أداة غير معروفة"}
''')

rep("app/engine.py",
    '''            item = {"id": cid, "name": name, "args": args or {}, "preview": tools.preview(name, args or {}), "quick": True}
''',
    '''            item = {"id": cid, "name": name, "args": args or {}, "preview": tools.preview(name, args or {}),
                    "desc": tools.tool_desc(name), "destructive": tools.is_destructive(name), "quick": True}
''')

rep("app/engine.py",
    '''            return self._with_activity({"pending": [{"id": cid, "name": name, "name_ar": name_ar,
                                                     "short": short, "preview": item["preview"]}],
                                        "expression": "thinking"})
''',
    '''            return self._with_activity({"pending": [{"id": cid, "name": name, "name_ar": name_ar,
                                                     "short": short, "preview": item["preview"],
                                                     "desc": item.get("desc") or "",
                                                     "destructive": bool(item.get("destructive"))}],
                                        "expression": "thinking"})
''')

# ------------------------------------------------------------ tools.py
rep("app/tools.py",
    '''    {
        "name": "run_macro",
        "description": "تنفيذ قالب أمر محفوظ (ماكرو) بالاسم.",
        "parameters": _schema({"name": S}, ["name"]),
    },
]
''',
    '''    {
        "name": "run_macro",
        "description": "تنفيذ قالب أمر محفوظ (ماكرو) بالاسم.",
        "parameters": _schema({"name": S}, ["name"]),
    },
    {
        "name": "draw_art",
        "description": "يرسم بالفأرة داخل الرسام (Paint) أو أي نافذة رسم: موضوع جاهز (dog كلب، cat قطة، rabbit أرنب، lion أسد، house بيت، flower زهرة، star نجمة، tree شجرة، car سيارة، face وجه) أو polylines حرة بإحداثيات من 0 إلى 1. يحتاج موافقة المستخدم.",
        "parameters": _schema({
            "subject": S,
            "polylines": {"type": "array", "items": {"type": "array", "items": {"type": "array", "items": N}}},
            "x": N, "y": N, "size": N, "verify": B,
        }),
    },
    {
        "name": "suggest_connect",
        "description": "يعرض بطاقة ربط تطبيق خارجي داخل المحادثة (Gmail، Google Calendar، GitHub، Drive، Notion، Slack، Linear، Todoist، Telegram، سيرفر MCP) فيها خانة المفتاح وزر «اربط». استخدمها إذا احتاج المستخدم تطبيقًا غير مربوط أو طلب ربطه، بدل قول «ما أعرف أربط».",
        "parameters": _schema({"connector": S, "reason": S}, ["connector"]),
    },
]
''')

rep("app/tools.py",
    '''    "run_macro": {
        "name": "تنفيذ ماكرو",
        "badge": "تتطلب موافقة",
        "description": "ينفّذ قالب أمر محفوظ (ماكرو) بالاسم ويطبّق نصه على طلبك.",
        "short": "قالب أمر محفوظ",
    },
}
''',
    '''    "run_macro": {
        "name": "تنفيذ ماكرو",
        "badge": "تتطلب موافقة",
        "description": "ينفّذ قالب أمر محفوظ (ماكرو) بالاسم ويطبّق نصه على طلبك.",
        "short": "قالب أمر محفوظ",
    },
    "draw_art": {
        "name": "ارسم",
        "badge": "تتطلب موافقة",
        "description": "يرسم رسمة بسيطة بالفأرة داخل الرسام (كلب، قطة، أرنب، أسد، بيت، زهرة، نجمة، شجرة، سيارة، وجه) أو خطوطًا حرة، ثم يقرأ الشاشة ليتأكد.",
        "short": "رسم بالفأرة في الرسام",
    },
    "suggest_connect": {
        "name": "اقترح ربط",
        "badge": "قراءة فقط",
        "description": "يعرض داخل المحادثة بطاقة ربط لتطبيق خارجي فيها خانة المفتاح وزر «اربط»، بدون أي تنفيذ بدون موافقتك.",
        "short": "بطاقة ربط تطبيق في المحادثة",
    },
}
''')

rep("app/tools.py",
    '''def tool_name_ar(name):
    meta = TOOL_META.get(name) or {}
    return meta.get("name") or name


def tool_short(name):
    meta = TOOL_META.get(name) or {}
    return meta.get("short") or meta.get("description") or name
''',
    '''DESTRUCTIVE_TOOLS = {
    "run_command", "write_file", "organize_downloads", "draw_overlay", "draw_art",
    "move_mouse", "mouse_click", "type_text", "press_key", "open_url", "open_app",
    "browser", "clipboard", "pdf", "local_model", "run_macro", "remember_fact",
}


def tool_name_ar(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("name"):
        return meta["name"]
    try:
        from app import connectors
        m = connectors.meta(name)
        if m.get("name"):
            return m["name"]
    except Exception:
        pass
    return name


def tool_short(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("short") or meta.get("description"):
        return meta.get("short") or meta.get("description")
    try:
        from app import connectors
        m = connectors.meta(name)
        if m.get("short"):
            return m["short"]
    except Exception:
        pass
    return name


def tool_desc(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("description"):
        return meta["description"]
    try:
        from app import connectors
        m = connectors.meta(name)
        return m.get("description") or ""
    except Exception:
        return ""


def is_destructive(name):
    if name in DESTRUCTIVE_TOOLS:
        return True
    try:
        from app import connectors
        return connectors.is_destructive(name)
    except Exception:
        return False
''')

rep("app/tools.py",
    '''    if name == "run_macro":
        return "تنفيذ قالب أمر: " + str(a.get("name", ""))
    return name + " " + json.dumps(a, ensure_ascii=False)[:200]
''',
    '''    if name == "run_macro":
        return "تنفيذ قالب أمر: " + str(a.get("name", ""))
    if name == "draw_art":
        from app import drawing
        return drawing.preview(a)
    if name == "suggest_connect":
        cid = _resolve_connector_id(a.get("connector") or a.get("app") or "")
        return "عرض بطاقة ربط تطبيق في المحادثة" + ((": " + cid) if cid else "")
    try:
        from app import connectors
        if connectors.is_tool(name):
            return connectors.preview(name, a)
    except Exception:
        pass
    return name + " " + json.dumps(a, ensure_ascii=False)[:200]
''')

rep("app/tools.py",
    '''
def execute(name, a, ctx=None):
''',
    '''CONNECT_ALIASES = {
    "gmail": "gmail", "mail": "gmail", "email": "gmail", "بريد": "gmail", "ايميل": "gmail",
    "إيميل": "gmail", "بريدك": "gmail",
    "google_calendar": "google_calendar", "calendar": "google_calendar", "تقويم": "google_calendar",
    "كالندر": "google_calendar",
    "github": "github", "جيت هب": "github", "جيتهاب": "github",
    "drive": "drive", "درايف": "drive", "جوجل درايف": "drive",
    "notion": "notion", "نوشن": "notion", "نوتيون": "notion",
    "slack": "slack", "سلاك": "slack",
    "linear": "linear", "لينير": "linear",
    "todoist": "todoist", "تودويست": "todoist", "تودو": "todoist",
    "telegram": "telegram", "تيليجرام": "telegram", "تلجرام": "telegram",
    "mcp": "mcp", "سيرفر": "mcp", "mcp server": "mcp",
}


def _resolve_connector_id(value):
    v = str(value or "").strip().lower()
    if not v:
        return ""
    if v in CONNECT_ALIASES:
        return CONNECT_ALIASES[v]
    for key, cid in CONNECT_ALIASES.items():
        if key in v:
            return cid
    return ""


def execute(name, a, ctx=None):
''')

rep("app/tools.py",
    '''            return "ما لقيت قالب أمر باسم: " + macro_name
        return "أداة غير معروفة: " + name
''',
    '''            return "ما لقيت قالب أمر باسم: " + macro_name
        if name == "draw_art":
            from app import drawing
            return drawing.run(a, ctx)
        if name == "suggest_connect":
            from app import connectors
            raw = a.get("connector") or a.get("app") or ""
            cid = _resolve_connector_id(raw)
            cfg_live = load_config()
            cat = connectors.catalog(cfg_live)
            entry = next((c for c in cat if c.get("id") == cid), None)
            if not entry:
                avail = "، ".join("%s (%s)" % (c["name"], c["id"]) for c in cat)
                return "تطبيق غير معروف. المتاح: " + avail
            if entry.get("connected"):
                return "%s مربوط أصلًا، وأدواته متاحة." % entry["name"]
            emit = ctx.get("emit")
            if emit:
                emit({"type": "connect_suggest", "connector": cid, "name": entry["name"],
                      "letter": entry["letter"], "color": entry["color"],
                      "description": entry["description"], "fields": entry.get("fields") or [],
                      "tools": entry.get("tools") or [], "reason": str(a.get("reason") or "")[:200]})
            return "عرضت بطاقة ربط %s في المحادثة." % entry["name"]
        try:
            from app import connectors
            if connectors.is_tool(name):
                return connectors.execute(name, a, ctx)
        except Exception:
            pass
        return "أداة غير معروفة: " + name
''')

# ------------------------------------------------------------ installer
rep("installer/DazaiDesktop.iss",
    '; سكربت Inno Setup لتثبيت DazaiDesktop 3.1',
    '; سكربت Inno Setup لتثبيت DazaiDesktop 3.3')
rep("installer/DazaiDesktop.iss",
    '#define MyAppVersion "3.1.0"',
    '#define MyAppVersion "3.3.0"')

# ------------------------------------------------------------ README
rep("README.md", '# DazaiDesktop 3.1', '# DazaiDesktop 3.3')
rep("README.md",
    '- **مثبّت**: Setup يثبّت في Program Files',
    '''- **الربط**: صفحة «الربط» تربط Gmail وGoogle Calendar وGitHub وDrive وNotion وSlack وLinear وTodoist وتيليجرام وأي سيرفر MCP عبر HTTP (JSON-RPC 2.0). لكل تطبيق أيقونة حرفية بلونه ووصف عربي وحقول مفتاح وزر «اختبار الاتصال». المفاتيح تُخزَّن مشفّرة على جهازك، وأدوات كل تطبيق تمر بنفس بوابة الموافقة (موافق/رفض).
- **اقترح ربط**: أداة `suggest_connect` تعرض داخل المحادثة بطاقة ربط للتطبيق (أيقونته واسمه وفائدته وخانات المفتاح وزر «اربط»)؛ بعد التحقق تُحفظ المفاتيح مشفّرة وتتحول البطاقة إلى «تم الربط ✓» مع زر «استخدمه الآن» — بدون تنقّل لقسم الربط.
- **زر الذكاء والربط**: زر صغير بجانب مؤشر الحالة يعرض قائمة بكل ما هو موجود فعلاً (التطبيقات المربوطة/غير المربوطة، سيرفر MCP، بوت تيليجرام) مع حالة كل واحدة وفقرة فائدة وزر «اربط» أو «اديرها».
- **بطاقات موافقة أوضح**: بطاقة أكبر بأيقونة واسم الأداة العربي ووصفها والمعاينة الكاملة بخط أحادي، مع زر «موافق» أساسي و«رفض»، والأوامر الحسّاسة تحتاج ضغطًا مطولًا للتأكيد.
- **الرسم بالفأرة («ارسم»)**: يرسم داخل الرسام (Paint) أو أي نافذة رسم: كلب، قطة، أرنب، أسد، بيت، زهرة، نجمة، شجرة، سيارة، وجه، أو خطوط حرة. تتحرك عصا المؤشر مع الرسم، ويتوقف فورًا إذا تحرّك الماوس أو ضُغط Ctrl+Alt+S، وبعد الرسم يقرأ الشاشة ليتأكد.
- **مثبّت**: Setup يثبّت في Program Files''')
rep("README.md",
    '- الإعدادات في `%APPDATA%\\DazaiDesktop\\config.json`، ومفاتيح المزوّدات وتوكن تيليجرام مشفّرة بـWindows DPAPI في `secrets.enc` بجانبه ولا تُكتب في config.json.',
    '- الإعدادات في `%APPDATA%\\DazaiDesktop\\config.json`، ومفاتيح المزوّدات وتوكن تيليجرام ومفاتيح الربط (توكنات التطبيقات وسيرفر MCP) مشفّرة بـWindows DPAPI في `secrets.enc` بجانبه ولا تُكتب في config.json ولا يعيدها الخادم.')

# ------------------------------------------------------------ smoke_check
smoke_add = '''
    # --- الربط: الكتالوج، التخزين المشفّر، بوابة الموافقة، طبقة الواجهة ---
    st, body = req(port, "GET", "/assets/ui_v33.js")
    v33_text = body if isinstance(body, str) else body.decode("utf-8", "ignore") if isinstance(body, bytes) else ""
    check("UI v3.3 layer served (connectors/approval/connect card/dock)",
          st == 200 and all(x in v33_text for x in ("connList", "cxCard", "cxConnect", "aiDockBtn", "المفاتيح تُخزَّن مشفّرة")), st)
    st, d = req(port, "GET", "/api/connectors")
    check("GET /api/connectors without token -> 401", st == 401, st)
    st, d = req(port, "GET", "/api/connectors", token=tok)
    conns = (d or {}).get("connectors") if isinstance(d, dict) else None
    want_ids = {"gmail", "google_calendar", "github", "drive", "notion", "slack", "linear", "todoist", "telegram", "mcp"}
    have_ids = {c.get("id") for c in (conns or [])}
    check("connectors catalogue lists every connectable app", st == 200 and want_ids <= have_ids, sorted(have_ids))
    check("connectors have icon mark, Arabic description and fields",
          bool(conns) and all(c.get("name") and c.get("letter") and c.get("color") and c.get("description")
                              and isinstance(c.get("fields"), list) for c in conns), (conns or [])[:1])
    mcp_entry = next((c for c in (conns or []) if c.get("id") == "mcp"), {})
    check("MCP connector exposes a URL field",
          any(f.get("key") == "url" for f in (mcp_entry.get("fields") or [])), mcp_entry)

    from app import connectors as connectors_mod  # noqa: E402
    gmail_token = "ya29-smoke-token-xyz"
    st, d = req(port, "POST", "/api/connectors", {"action": "save", "id": "gmail", "values": {"token": gmail_token}}, token=tok)
    check("save connector token via /api/connectors", st == 200 and d.get("ok") is True, (st, d))
    try:
        with open(config.CFG_FILE, encoding="utf-8") as f:
            cfg_text2 = f.read()
    except Exception:
        cfg_text2 = ""
    check("connector token stays out of config.json", gmail_token not in cfg_text2, cfg_text2[:200])
    check("connector token loads from encrypted store",
          (config.load_config().get("connectors") or {}).get("gmail", {}).get("token") == gmail_token)
    st, d = req(port, "GET", "/api/connectors", token=tok)
    gm = next((c for c in ((d or {}).get("connectors") or []) if c.get("id") == "gmail"), {})
    check("gmail shows connected and API never returns the raw token",
          gm.get("connected") is True and gmail_token not in json.dumps(d, ensure_ascii=False), gm)
    cfg_conn = config.load_config()
    ext_names = [t.get("name") for t in connectors_mod.tools_specs(cfg_conn)]
    check("connected connector exposes tools to the engine",
          "gmail_list_messages" in ext_names and "gmail_send_email" in ext_names, ext_names)
    check("connector tools carry Arabic names and approval previews",
          bool(connectors_mod.meta("gmail_list_messages").get("name"))
          and "بريد" in connectors_mod.preview("gmail_list_messages", {"query": "invoice"})
          and connectors_mod.is_destructive("gmail_send_email") is True)
    saved_cfg2 = config.load_config()
    saved_gen2 = providers.generate
    try:
        cfg_c = config.load_config()
        cfg_c["provider"] = "ollama"
        cfg_c["model"] = "smoke-model"
        config.save_config(cfg_c)
        seq2 = [{"text": "", "calls": [{"id": "conn_call_1", "name": "gmail_list_messages", "args": {"max_results": 3}}]},
                {"text": "تم.", "calls": []}]
        providers.generate = lambda *a2, **k2: seq2.pop(0)
        e_conn = EngineClass(MemoryStore(), lambda ev: None)
        rc = e_conn.chat("افحص بريدي")
        check("connector tool call goes through the approval gate",
              isinstance(rc, dict) and len(rc.get("pending") or []) == 1
              and rc["pending"][0]["name"] == "gmail_list_messages"
              and rc["pending"][0].get("name_ar"), rc)
    finally:
        providers.generate = saved_gen2
        config.save_config(saved_cfg2)
    st, d = req(port, "POST", "/api/connectors", {"action": "disconnect", "id": "gmail"}, token=tok)
    check("disconnect connector clears its secret",
          st == 200 and not ((config.load_config().get("connectors") or {}).get("gmail") or {}).get("token"), (st, d))

    # --- اقترح ربط: بطاقة الربط داخل المحادثة بدون تنفيذ ---
    check("suggest_connect tool is registered with Arabic meta",
          any(t["name"] == "suggest_connect" for t in tools_mod.TOOLS)
          and tools_mod.TOOL_META.get("suggest_connect", {}).get("name") == "اقترح ربط",
          tools_mod.TOOL_META.get("suggest_connect"))
    evs = []
    out = tools_mod.execute("suggest_connect", {"connector": "gmail", "reason": "عشان ألخص بريدك"}, {"emit": evs.append})
    card_ev = next((e for e in evs if e.get("type") == "connect_suggest"), None)
    check("suggest_connect emits a connect card for gmail (no external call)",
          bool(card_ev) and card_ev.get("connector") == "gmail" and card_ev.get("name") == "Gmail"
          and card_ev.get("description") and isinstance(card_ev.get("fields"), list)
          and any(f.get("key") == "token" for f in card_ev.get("fields") or []), (out, card_ev))
    check("suggest_connect resolves Arabic app names",
          tools_mod._resolve_connector_id("اربط مع Gmail") == "gmail"
          and tools_mod._resolve_connector_id("تقويم") == "google_calendar",
          (tools_mod._resolve_connector_id("اربط مع Gmail"), tools_mod._resolve_connector_id("تقويم")))

    # --- الرسم بالفأرة («ارسم») ---
    from app import drawing as drawing_mod  # noqa: E402
    check("drawing shapes cover the ten subjects",
          all(k in drawing_mod.SHAPES and drawing_mod.SHAPES[k] for k in
              ("dog", "cat", "rabbit", "lion", "house", "flower", "star", "tree", "car", "face")),
          sorted(drawing_mod.SHAPES))
    check("drawing preview says «سيرسم ... في الرسام» and tool is «ارسم»",
          "سيرسم" in tools_mod.preview("draw_art", {"subject": "cat"})
          and "الرسام" in tools_mod.preview("draw_art", {"subject": "cat"})
          and tools_mod.TOOL_META.get("draw_art", {}).get("name") == "ارسم",
          tools_mod.preview("draw_art", {"subject": "cat"}))
    pts = drawing_mod.to_pixels([[0.1, 0.1], [0.9, 0.9]], 0, 0, 100)
    check("drawing paths are smoothed into mouse steps", len(pts) > 10, len(pts))
    check("read_screen tool remains wired for checking the drawing",
          any(t["name"] == "read_screen" for t in tools_mod.TOOLS))

'''

rep("tests/smoke_check.py",
    "    # --- ملف المنفذ والرابط ---",
    smoke_add + "    # --- ملف المنفذ والرابط ---")

# ------------------------------------------------------------ ui_v33: زر الذكاء (dock)
ui_dock = '''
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
      head.appendChild(ce('b', '', 'الربط — وش الموجود فعلاً'));
      var close = ce('button', 'small', 'إغلاق');
      close.onclick = closePanel;
      head.appendChild(close);
      panel.appendChild(head);
      var tgOk = !!(S.cfg && S.cfg.telegram && S.cfg.telegram.enabled && S.cfg.telegram.token && S.cfg.telegram.chat_id);
      panel.appendChild(addRow('بوت تيليجرام (داخل التطبيق)', tgOk,
        'يرسل لك تنبيهاتك ويتيح ترسل أوامرك للمساعد من تيليجرام.', '', true));
      (S.connectors || []).forEach(function(c){
        panel.appendChild(addRow(c.name, !!c.connected, c.description || '', c.id, false));
      });
      document.body.appendChild(panel);
    }

    aiBtn.onclick = function(e){ e.stopPropagation(); buildDock(); };
    document.addEventListener('click', function(e){
      if (panel && !panel.contains(e.target) && e.target !== aiBtn && !aiBtn.contains(e.target)) closePanel();
    });
  })();

'''

rep("assets/ui_v33.js",
    "  renderConnectors();\n})();\n",
    ui_dock + "  renderConnectors();\n})();\n")

print("ALL PATCHES APPLIED")
