#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فحص سريع للخادم المحلي والأمان — بدون واجهة وبدون إنترنت.

شغّله من جذر المستودع:
    python tests/smoke_check.py

يتحقق من: رمز الجلسة (بدونه 401)، فحص Host/Origin، حدود حجم الطلب،
تشفير المفاتيح، قفل الخزنة ومنع محاولات التخمين، مسار التحية بدون شبكة،
وسلامة ضغط المحادثة.
"""
import http.client
import json
import os
import socket
import stat
import sys
import tempfile
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TMP_CFG = tempfile.mkdtemp(prefix="dazai_smoke_")
os.environ["APPDATA"] = TMP_CFG

from app import config, server  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    if cond:
        print("ok   - " + name)
    else:
        print("FAIL - " + name + ((" :: " + str(detail)) if detail else ""))
        FAILS.append(name)


def req(port, method, path, body=None, token=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    h = dict(headers or {})
    if token is not None:
        h["X-Auth-Token"] = token
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=data, headers=h)
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception:
        parsed = raw
    return r.status, parsed


def raw_request(port, text):
    s = socket.create_connection(("127.0.0.1", port), timeout=8)
    try:
        s.sendall(text.encode("utf-8"))
        return s.recv(4096).decode("utf-8", "ignore")
    finally:
        s.close()


def main():
    srv, port = server.serve()
    tok = server.AUTH_TOKEN
    check("token generated", bool(tok) and len(tok) >= 20)
    check("token file inside app data dir",
          os.path.abspath(server.TOKEN_FILE).startswith(os.path.abspath(TMP_CFG)))
    try:
        with open(server.TOKEN_FILE, encoding="utf-8") as f:
            check("token file matches run token", f.read().strip() == tok)
    except Exception as e:
        check("token file matches run token", False, e)
    if os.name != "nt":
        try:
            mode = stat.S_IMODE(os.stat(server.TOKEN_FILE).st_mode)
            check("token file is owner-only (0600)", mode == 0o600, oct(mode))
        except Exception as e:
            check("token file is owner-only (0600)", False, e)

    # --- رمز الجلسة ---
    st, d = req(port, "GET", "/api/state")
    check("GET /api/state without token -> 401", st == 401, st)
    st, d = req(port, "GET", "/api/state", token="wrong-token")
    check("GET /api/state with wrong token -> 401", st == 401, st)
    st, d = req(port, "GET", "/api/state", token=tok)
    check("GET /api/state with token -> 200", st == 200 and isinstance(d, dict) and d.get("locked") is False, (st, d))
    check("state includes cfg", st == 200 and isinstance(d, dict) and isinstance(d.get("cfg"), dict))
    check("app version is 3.5.0", st == 200 and isinstance(d, dict) and d.get("version") == "3.5.0", d.get("version") if isinstance(d, dict) else d)
    st, d = req(port, "GET", "/api/state?t=" + urllib.parse.quote(tok))
    check("token via query param works (used by images)", st == 200, st)
    st, d = req(port, "GET", "/api/poll?since=0")
    check("GET /api/poll without token -> 401", st == 401, st)
    st, d = req(port, "POST", "/api/chat", {"text": "hi"})
    check("POST /api/chat without token -> 401", st == 401, st)

    # --- فحص Host/Origin/Content-Type ---
    st, d = req(port, "GET", "/api/state", token=tok, headers={"Host": "evil.example"})
    check("foreign Host header -> 403", st == 403, st)
    st, d = req(port, "POST", "/api/config", {"theme": "dazai"}, token=tok,
                headers={"Origin": "http://evil.example"})
    check("foreign Origin -> 403", st == 403, st)
    st, d = req(port, "POST", "/api/config", {"theme": "dazai"}, token=tok,
                headers={"Content-Type": "text/plain"})
    check("non-JSON Content-Type -> 415", st == 415, st)

    # --- حدود حجم الطلب ---
    resp = raw_request(port, (
        "POST /api/config HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
        "Content-Type: application/json\r\nX-Auth-Token: %s\r\n"
        "Content-Length: 999999999\r\n\r\n" % (port, tok)))
    check("huge Content-Length -> 413", " 413 " in resp.split("\r\n")[0], resp[:80])
    resp = raw_request(port, (
        "POST /api/config HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
        "Content-Type: application/json\r\nX-Auth-Token: %s\r\n"
        "Content-Length: -1\r\n\r\n" % (port, tok)))
    check("negative Content-Length -> 413", " 413 " in resp.split("\r\n")[0], resp[:80])

    # --- الملفات الساكنة والمسارات ---
    st, body = req(port, "GET", "/")
    check("UI served without token", st == 200 and b"DazaiDesktop" in body)
    check("UI uses per-run token header", st == 200 and b"X-Auth-Token" in body)
    if isinstance(body, bytes):
        marks_ok = b"ui_extra.js" in body
    else:
        marks_ok = "ui_extra.js" in str(body)
    check("UI injects extra UI layer (tools/activity/terminal)", marks_ok)
    if isinstance(body, bytes):
        v34_ok = b"ui_v34.js" in body and "اكتب / للأوامر".encode("utf-8") in body
    else:
        v34_ok = "ui_v34.js" in str(body) and "اكتب / للأوامر" in str(body)
    check("UI injects v3.4 slash menu layer and keeps the / hint", v34_ok)
    st, body = req(port, "GET", "/assets/ui_extra.js")
    js_text = body if isinstance(body, str) else body.decode("utf-8", "ignore") if isinstance(body, bytes) else ""
    check("extra UI script served with tools/activity/terminal UI",
          st == 200 and all(x in js_text for x in ("toolsCatalog", "termPanel", "ما تم", "يفكّر")), st)

    # --- كتالوج الأدوات (صفحة «الأدوات») ---
    st, d = req(port, "GET", "/api/tools")
    check("GET /api/tools without token -> 401", st == 401, st)
    st, d = req(port, "GET", "/api/tools", token=tok)
    cat = (d or {}).get("tools") if isinstance(d, dict) else None
    from app import tools as tools_mod  # noqa: E402
    names = [t.get("name") for t in (cat or [])]
    check("/api/tools returns every real tool once",
          st == 200 and isinstance(cat, list) and sorted(names) == sorted(t["name"] for t in tools_mod.TOOLS),
          (st, names))
    check("tools catalogue has Arabic name, badge, description and short label",
          bool(cat) and all(t.get("name_ar") and t.get("badge") in ("قراءة فقط", "تتطلب موافقة")
                            and t.get("description") and t.get("short") for t in cat), (cat or [])[:2])
    check("tools metadata table covers all tools",
          all(t["name"] in tools_mod.TOOL_META for t in tools_mod.TOOLS),
          [t["name"] for t in tools_mod.TOOLS if t["name"] not in tools_mod.TOOL_META])
    st, d = req(port, "GET", "/api/terminal")
    check("GET /api/terminal without token -> 401", st == 401, st)
    st, d = req(port, "GET", "/api/terminal", token=tok)
    check("/api/terminal returns entries list",
          st == 200 and isinstance(d, dict) and isinstance(d.get("entries"), list), (st, d))
    st, _ = req(port, "GET", "/assets/../config.json")
    check("asset path traversal -> 404", st == 404, st)
    st, _ = req(port, "GET", "/api/file?path=" + urllib.parse.quote("/etc/passwd"), token=tok)
    check("file endpoint refuses outside image roots", st == 404, st)

    # --- الحافظة: القراءة فقط بدون موافقة ---
    st, d = req(port, "POST", "/api/clipboard", {"action": "write", "text": "x"}, token=tok)
    check("/api/clipboard write is refused", st == 400 and isinstance(d, dict) and d.get("error"), (st, d))

    # --- التحية بدون نموذج/شبكة ---
    st, d = req(port, "POST", "/api/chat", {"text": "مرحبا"}, token=tok)
    reply = (d or {}).get("reply", "") if isinstance(d, dict) else ""
    check("greeting works offline without tools",
          st == 200 and isinstance(d, dict) and reply and not d.get("pending")
          and "اختر نموذجًا" not in reply, (st, d))

    # --- تشفير المفاتيح ---
    secret = "sk-smoke-secret-123"
    st, d = req(port, "POST", "/api/config", {"keys": {"gemini": secret}}, token=tok)
    check("save key via config", st == 200, (st, d))
    try:
        with open(config.CFG_FILE, encoding="utf-8") as f:
            cfg_text = f.read()
    except Exception:
        cfg_text = ""
    check("config.json has no plaintext key", secret not in cfg_text, cfg_text[:120])
    check("secrets.enc exists", os.path.exists(config.SECRETS_FILE))
    check("key loads from encrypted store", config.load_config()["keys"].get("gemini") == secret)
    # ما نترك مفتاح وهمي في الإعدادات يكسر اختبارات لاحقة
    req(port, "POST", "/api/config", {"keys": {"gemini": ""}}, token=tok)

    # --- ضغط المحادثة: لا يضيّع آخر الرسائل ---
    from app.engine import Engine
    from app.memory import MemoryStore
    cfg = config.load_config()
    cfg["model"] = ""
    eng = Engine(MemoryStore(), lambda ev: None)
    eng.history = [{"role": "assistant", "text": "a"} for _ in range(30)]
    compacted = eng._maybe_compact(cfg)
    check("compaction handles history with no user message",
          compacted and len(eng.history) == 2 and bool(eng.summary), (compacted, len(eng.history)))
    eng2 = Engine(MemoryStore(), lambda ev: None)
    eng2.history = []
    for i in range(15):
        eng2.history.append({"role": "user", "text": "u%d" % i})
        eng2.history.append({"role": "assistant", "text": "a%d" % i})
    compacted2 = eng2._maybe_compact(cfg)
    check("compaction keeps last 6 starting with user",
          compacted2 and len(eng2.history) == 6 and eng2.history[0].get("role") == "user",
          (compacted2, len(eng2.history)))

    # --- المحرّك: تحية بلا أدوات، ومتابعة للموديل بعد نتيجة الأداة ---
    from app import providers
    from app.engine import Engine as EngineClass
    saved_generate = providers.generate
    saved_cfg = config.load_config()
    try:
        cfg_test = config.load_config()
        cfg_test["provider"] = "ollama"
        cfg_test["model"] = "smoke-model"
        config.save_config(cfg_test)

        def fake_greeting(*args, **kwargs):
            raise AssertionError("greeting must not call the model")

        providers.generate = fake_greeting
        e_greet = EngineClass(MemoryStore(), lambda ev: None)
        r_greet = e_greet.chat("مرحبا")
        check("greeting never calls model or tools",
              isinstance(r_greet, dict) and r_greet.get("reply")
              and not r_greet.get("pending") and not r_greet.get("tools"), r_greet)

        calls = []
        seen_history = []
        seq = [
            {"text": "", "calls": [{"id": "smoke_call_1", "name": "list_dir", "args": {"path": TMP_CFG}}]},
            {"text": "تم فحص المجلد.", "calls": []},
        ]

        def fake_chat(provider, model, messages, tools=None, system="", **kw):
            calls.append(1)
            seen_history.append(list(messages))
            return seq.pop(0)

        providers.generate = fake_chat
        e = EngineClass(MemoryStore(), lambda ev: None)
        r1 = e.chat("افحص المجلد")
        check("tool call is queued for approval",
              isinstance(r1, dict) and len(r1.get("pending") or []) == 1, r1)
        check("activity shows thinking and tool steps",
              any("يفكّر" in (a.get("text") or "") for a in (r1.get("activity") or []))
              and any("فتح أداة" in (a.get("text") or "") for a in (r1.get("activity") or [])),
              r1.get("activity"))
        cid = r1["pending"][0]["id"]
        r2 = e.resolve({cid: True})
        check("engine continues to model after tool result",
              isinstance(r2, dict) and r2.get("reply") == "تم فحص المجلد."
              and not r2.get("pending") and len(calls) == 2, r2)
        check("tool result was sent back to the model",
              bool(seen_history) and any(m.get("role") == "tool" and m.get("name") == "list_dir"
                                         for m in seen_history[-1]), seen_history[-1] if seen_history else None)
        check("activity includes run and result steps",
              any("ينفّذ" in (a.get("text") or "") for a in (r2.get("activity") or []))
              and any("النتيجة" in (a.get("text") or "") for a in (r2.get("activity") or [])),
              r2.get("activity"))
    finally:
        providers.generate = saved_generate
        config.save_config(saved_cfg)


    # --- الربط: الكتالوج، التخزين المشفّر، بوابة الموافقة، طبقة الواجهة ---
    st, body = req(port, "GET", "/assets/ui_v33.js")
    v33_text = body if isinstance(body, str) else body.decode("utf-8", "ignore") if isinstance(body, bytes) else ""
    check("UI v3.3 layer served (connectors/approval/connect card/dock)",
          st == 200 and all(x in v33_text for x in ("connList", "cxCard", "cxConnect", "aiDockBtn", "المفاتيح تُخزَّن مشفّرة"))
          and "بوت تيليجرام (داخل التطبيق)" not in v33_text, st)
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
    check("drawing preview says sirsim fil rassam and tool name is rasm",
          "سيرسم" in tools_mod.preview("draw_art", {"subject": "cat"})
          and "الرسام" in tools_mod.preview("draw_art", {"subject": "cat"})
          and tools_mod.TOOL_META.get("draw_art", {}).get("name") == "ارسم",
          tools_mod.preview("draw_art", {"subject": "cat"}))
    pts = drawing_mod.to_pixels([[0.1, 0.1], [0.9, 0.9]], 0, 0, 100)
    check("drawing paths are smoothed into mouse steps", len(pts) > 10, len(pts))
    check("read_screen tool remains wired for checking the drawing",
          any(t["name"] == "read_screen" for t in tools_mod.TOOLS))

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

    # --- Cloudflare Workers AI والـWorker الخاص وتفريغ الصوت ---
    check("cloudflare and worker providers are registered",
          "cloudflare" in providers.PROVIDERS and "worker" in providers.PROVIDERS, sorted(providers.PROVIDERS))
    pub = providers.public_providers()
    check("cloudflare flags account field and worker flags url field",
          pub.get("cloudflare", {}).get("needs_account") is True
          and pub.get("worker", {}).get("needs_url") is True, pub.get("cloudflare"))
    check("default provider is gemini without cloudflare/worker config",
          providers.default_provider({"provider": "gemini"}) == "gemini")
    cf_cfg_test = {"cloudflare": {"account_id": "acc123"}, "keys": {"cloudflare": "cf-tok"}}
    check("default provider becomes cloudflare when configured",
          providers.default_provider(cf_cfg_test) == "cloudflare")
    w_cfg_test = {"worker": {"url": "https://w.example.workers.dev/v1", "token": "t"}}
    check("default provider becomes worker when only worker is configured",
          providers.default_provider(w_cfg_test) == "worker")
    check("explicit default_provider wins",
          providers.default_provider({"default_provider": "openrouter"}) == "openrouter")

    sample_cf = {"success": True, "result": [
        {"id": "@cf/google/gemma-4-26b-a4b-it", "task": {"name": "Text Generation"},
         "capabilities": ["function calling", "image input"]},
        {"id": "@cf/baai/bge-m3", "task": {"name": "Text Embeddings"}},
        {"id": "@cf/meta/llama-chat-nofc", "task": {"name": "Text Generation"}, "capabilities": ["chat"]},
        {"id": "@cf/stabilityai/stable-diffusion-xl", "task": {"name": "Text-to-Image"}},
        {"id": "@cf/meta/llama-4-scout-17b-16e-instruct", "task": {"name": "Text Generation"}, "function_calling": True},
        {"id": "@cf/openai/whisper-large-v3-turbo", "task": {"name": "Automatic Speech Recognition"}},
    ]}
    cf_ids = [m["id"] for m in providers.filter_cloudflare_models(sample_cf)]
    check("cloudflare model filter keeps text-generation + function-calling models only",
          cf_ids == ["@cf/google/gemma-4-26b-a4b-it", "@cf/meta/llama-4-scout-17b-16e-instruct"], cf_ids)
    check("curated cloudflare list starts with gemma (tools + images)",
          providers.CLOUDFLARE_DEFAULT_MODEL == "@cf/google/gemma-4-26b-a4b-it"
          and providers.CLOUDFLARE_RECOMMENDED[0]["id"] == providers.CLOUDFLARE_DEFAULT_MODEL
          and providers.CLOUDFLARE_RECOMMENDED[0]["tools"] and providers.CLOUDFLARE_RECOMMENDED[0]["files"])

    saved_req = providers.request_json
    captured = {}

    def fake_req(url, payload=None, headers=None, timeout=30, provider_name="x"):
        captured["url"] = url
        captured["payload"] = payload
        captured["headers"] = headers or {}
        return {"choices": [{"message": {"content": "تم"}}]}

    try:
        providers.request_json = fake_req
        cf_base = providers.get_base(cf_cfg_test, "cloudflare")
        res_cf = providers.generate(
            "cloudflare", "@cf/google/gemma-4-26b-a4b-it",
            [{"role": "user", "text": "اشرح الصورة", "images": [{"mime": "image/png", "data": "AAAA"}]}],
            tools=[{"name": "list_dir", "description": "x", "parameters": {"type": "object"}}],
            system="sys", key="cf-tok", base=cf_base, headers=providers.auth_headers(cf_cfg_test, "cloudflare"))
        check("cloudflare request goes to the account's OpenAI-compatible chat endpoint",
              captured.get("url") == "https://api.cloudflare.com/client/v4/accounts/acc123/ai/v1/chat/completions",
              captured.get("url"))
        check("cloudflare request sends Bearer token, model and tools",
              captured.get("headers", {}).get("Authorization") == "Bearer cf-tok"
              and captured["payload"]["model"] == "@cf/google/gemma-4-26b-a4b-it"
              and captured["payload"].get("tools"), captured.get("headers"))
        parts_cf = captured["payload"]["messages"][-1]["content"]
        check("cloudflare vision sends OpenAI-style image_url data URLs",
              isinstance(parts_cf, list)
              and any(pp.get("type") == "image_url" and pp["image_url"]["url"] == "data:image/png;base64,AAAA" for pp in parts_cf),
              parts_cf)
        check("cloudflare response text is parsed", res_cf.get("text") == "تم", res_cf)

        w_cfg_test2 = {"worker": {"url": "https://my.workers.dev/v1/", "auth_mode": "x-api-key", "token": "wk-secret"}}
        captured.clear()
        providers.generate("worker", "m1", [{"role": "user", "text": "hi"}], tools=None, system="",
                           key="", base=providers.get_base(w_cfg_test2, "worker"),
                           headers=providers.auth_headers(w_cfg_test2, "worker"))
        check("custom worker request uses its url and x-api-key header",
              captured.get("url") == "https://my.workers.dev/v1/chat/completions"
              and captured.get("headers", {}).get("x-api-key") == "wk-secret"
              and "Authorization" not in captured.get("headers", {}), captured.get("headers"))
        w_cfg_test3 = {"worker": {"url": "https://my.workers.dev/v1", "auth_mode": "bearer", "token": "wk2"}}
        captured.clear()
        providers.generate("worker", "m1", [{"role": "user", "text": "hi"}], tools=None, system="",
                           key="", base=providers.get_base(w_cfg_test3, "worker"),
                           headers=providers.auth_headers(w_cfg_test3, "worker"))
        check("custom worker can use Authorization: Bearer instead",
              captured.get("headers", {}).get("Authorization") == "Bearer wk2", captured.get("headers"))
    finally:
        providers.request_json = saved_req

    saved_raw = providers._post_raw
    captured_raw = {}

    def fake_raw(url, data, headers=None, timeout=120, provider_name="Cloudflare Workers AI"):
        captured_raw["url"] = url
        captured_raw["data"] = data
        captured_raw["headers"] = headers or {}
        return {"success": True, "result": {"text": "مرحبا من التسجيل"}}

    try:
        providers._post_raw = fake_raw
        tr_text = providers.transcribe_audio(cf_cfg_test, b"RIFF-audio-bytes", "audio/wav")
        check("audio transcription posts audio bytes to whisper-large-v3-turbo",
              captured_raw.get("url") == "https://api.cloudflare.com/client/v4/accounts/acc123/ai/run/@cf/openai/whisper-large-v3-turbo"
              and captured_raw.get("data") == b"RIFF-audio-bytes"
              and captured_raw.get("headers", {}).get("Authorization") == "Bearer cf-tok", captured_raw.get("url"))
        check("audio transcription returns the Arabic transcript", tr_text == "مرحبا من التسجيل", tr_text)
        try:
            providers.transcribe_audio({}, b"x", "audio/wav")
            check("audio transcription requires cloudflare config", False)
        except providers.ProviderError:
            check("audio transcription requires cloudflare config", True)
    finally:
        providers._post_raw = saved_raw

    saved_req2 = providers.request_json

    def fake_401(url, payload=None, headers=None, timeout=30, provider_name="x"):
        raise providers.ProviderError("مفتاح خاطئ", code=401)

    try:
        providers.request_json = fake_401
        st_cf = providers.provider_status(cf_cfg_test, "cloudflare")
        check("cloudflare status reports wrong token in simple Arabic",
              st_cf.get("status") == "wrong_token" and "غير صحيح" in st_cf.get("message", ""), st_cf)
        st_noacc = providers.provider_status({}, "cloudflare")
        check("cloudflare status reports missing account id",
              st_noacc.get("status") == "no_account_id", st_noacc)
    finally:
        providers.request_json = saved_req2

    saved_cfg_cf = config.load_config()
    try:
        cf_secret = "cf-smoke-token-777"
        st, d = req(port, "POST", "/api/config",
                    {"cloudflare": {"account_id": "acc-smoke"}, "keys": {"cloudflare": cf_secret}}, token=tok)
        ok_cfg = (d or {}).get("cfg") if isinstance(d, dict) else {}
        check("saving cloudflare config preselects it as provider and default",
              st == 200 and ok_cfg.get("provider") == "cloudflare"
              and (d or {}).get("default_provider") == "cloudflare",
              (st, (d or {}).get("default_provider")))
        check("cloudflare default model is chosen when model is empty",
              ok_cfg.get("model") == providers.CLOUDFLARE_DEFAULT_MODEL, ok_cfg.get("model"))
        try:
            with open(config.CFG_FILE, encoding="utf-8") as f:
                cfg_text_cf = f.read()
        except Exception:
            cfg_text_cf = ""
        check("cloudflare token stays out of config.json", cf_secret not in cfg_text_cf)
        check("cloudflare token loads from encrypted store",
              providers.get_key(config.load_config(), "cloudflare") == cf_secret)

        worker_secret = "wk-smoke-secret-999"
        st, d = req(port, "POST", "/api/config",
                    {"provider": "worker", "model": "my-model",
                     "worker": {"url": "https://smoke.workers.dev/v1", "auth_mode": "x-api-key", "token": worker_secret}},
                    token=tok)
        wcfg = ((d or {}).get("cfg") or {}).get("worker", {}) if isinstance(d, dict) else {}
        try:
            with open(config.CFG_FILE, encoding="utf-8") as f:
                cfg_text_w = f.read()
        except Exception:
            cfg_text_w = ""
        check("worker token saved encrypted and never returned to the UI",
              st == 200 and worker_secret not in cfg_text_w
              and wcfg.get("has_token") is True and wcfg.get("token") == ""
              and config.load_config()["worker"].get("token") == worker_secret,
              wcfg)
        st, d = req(port, "GET", "/api/state", token=tok)
        check("state hides worker token", worker_secret not in json.dumps(d, ensure_ascii=False))
        check("state reports default provider",
              isinstance(d, dict) and d.get("default_provider") == "cloudflare", (d or {}).get("default_provider"))

        saved_req3 = providers.request_json
        try:
            providers.request_json = fake_401
            st, d = req(port, "POST", "/api/provider_status", {"provider": "cloudflare"}, token=tok)
            check("POST /api/provider_status reports wrong token",
                  st == 200 and isinstance(d, dict) and d.get("status") == "wrong_token", (st, d))
        finally:
            providers.request_json = saved_req3

        import base64 as _b64
        saved_raw2 = providers._post_raw
        try:
            providers._post_raw = lambda url, data, headers=None, timeout=120, provider_name="x": {"success": True, "result": {"text": "نص عربي"}}
            st, d = req(port, "POST", "/api/transcribe",
                        {"audio": _b64.b64encode(b"abc").decode(), "mime": "audio/webm"}, token=tok)
            check("POST /api/transcribe returns Arabic transcript",
                  st == 200 and isinstance(d, dict) and d.get("text") == "نص عربي", (st, d))
        finally:
            providers._post_raw = saved_raw2

        saved_gen_audio = providers.generate
        saved_raw3 = providers._post_raw
        try:
            providers._post_raw = lambda url, data, headers=None, timeout=120, provider_name="x": {"success": True, "result": {"text": "مرحبا من الصوت"}}
            seen_audio = []

            def fake_gen_audio(provider, model, messages, tools=None, system="", **kw):
                seen_audio.append(list(messages))
                return {"text": "وصلني الصوت", "calls": []}

            providers.generate = fake_gen_audio
            cfg_a = config.load_config()
            cfg_a["provider"] = "cloudflare"
            cfg_a["model"] = providers.CLOUDFLARE_DEFAULT_MODEL
            config.save_config(cfg_a)
            e_a = EngineClass(MemoryStore(), lambda ev: None)
            ra = e_a.chat("", [{"name": "voice.webm", "mime": "audio/webm", "data": _b64.b64encode(b"voice-bytes").decode()}])
            last_msg = seen_audio[-1][-1] if seen_audio and seen_audio[-1] else {}
            check("attached audio is transcribed and passed into the chat",
                  ra.get("reply") == "وصلني الصوت"
                  and "مرحبا من الصوت" in str(last_msg.get("text") or ""), (ra, last_msg))
        finally:
            providers.generate = saved_gen_audio
            providers._post_raw = saved_raw3

        st, body = req(port, "GET", "/")
        ui_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
        check("settings UI has cloudflare account, worker url/auth and default badge",
              all(x in ui_text for x in ("cfAccount", "workerUrl", "workerAuth", "المزوّد الافتراضي", "DazaiDesktop 3.5")), st)
    finally:
        config.save_config(saved_cfg_cf)

    # --- ملف المنفذ والرابط ---
    import agent  # noqa: E402
    try:
        with open(agent.PORT_FILE, "w", encoding="utf-8") as f:
            f.write(str(port))
        check("single-instance port file readable", agent._existing_port() == port)
    except Exception as e:
        check("single-instance port file readable", False, e)
    check("app url carries token fragment", agent._app_url(port, "abc").endswith("/#t=abc"))

    # --- الخزنة: القفل، المنع، والتابع ---
    st, d = req(port, "POST", "/api/vault", {"action": "set", "password": "smoke1234"}, token=tok)
    check("vault set", st == 200 and d.get("ok") is True, (st, d))
    st, d = req(port, "POST", "/api/vault", {"action": "lock"}, token=tok)
    check("vault lock", st == 200 and d.get("locked") is True, (st, d))
    st, d = req(port, "GET", "/api/state", token=tok)
    check("state hides cfg while locked",
          st == 200 and d.get("locked") is True and "cfg" not in d, (st, d))
    st, d = req(port, "POST", "/api/chat", {"text": "مرحبا"}, token=tok)
    check("chat blocked while locked", d.get("locked") is True, (st, d))
    st, d = req(port, "POST", "/api/quicktool", {"name": "system_status", "args": {}}, token=tok)
    check("quicktool blocked while locked", d.get("locked") is True, (st, d))
    st, d = req(port, "POST", "/api/vault", {"action": "unlock", "password": "wrong"}, token=tok)
    check("wrong vault password refused", d.get("locked") is True and d.get("error"), (st, d))
    st, d = req(port, "POST", "/api/vault", {"action": "unlock", "password": "smoke1234"}, token=tok)
    check("correct vault password unlocks", st == 200 and d.get("ok") is True, (st, d))

    # محاولات التخمين: بعد 5 محاولات غلط يتوقف الفتح مؤقتًا
    last = {}
    for _ in range(5):
        st, last = req(port, "POST", "/api/vault", {"action": "unlock", "password": "still-wrong"}, token=tok)
    check("vault throttles after 5 wrong attempts",
          isinstance(last, dict) and "محاولات" in (last.get("error") or ""), last)
    st, d = req(port, "POST", "/api/vault", {"action": "unlock", "password": "smoke1234"}, token=tok)
    check("vault stays blocked during cooldown",
          isinstance(d, dict) and d.get("locked") is True and "محاولات" in (d.get("error") or ""), d)

    try:
        srv.shutdown()
        srv.server_close()
    except Exception:
        pass
    server._remove_token_file()
    check("token file removed on shutdown", not os.path.exists(server.TOKEN_FILE))

    print("")
    if FAILS:
        print("FAILED: %d check(s): %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
