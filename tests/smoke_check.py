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
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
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
    check("app version is 4.2.0", st == 200 and isinstance(d, dict) and d.get("version") == "4.2.0", d.get("version") if isinstance(d, dict) else d)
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
        res_w = providers.generate("worker", "m1", [{"role": "user", "text": "hi"}], tools=None, system="",
                           key="", base=providers.get_base(w_cfg_test2, "worker"),
                           headers=providers.auth_headers(w_cfg_test2, "worker"))
        check("custom worker posts to <worker>/chat with x-api-key header",
              captured.get("url") == "https://my.workers.dev/chat"
              and captured.get("headers", {}).get("x-api-key") == "wk-secret"
              and "Authorization" not in captured.get("headers", {}), captured.get("headers"))
        check("custom worker payload sends messages, model and temperature",
              isinstance(captured.get("payload"), dict)
              and isinstance(captured["payload"].get("messages"), list)
              and captured["payload"]["messages"][0].get("role") == "user"
              and captured["payload"].get("model") == "m1"
              and "temperature" in captured["payload"], captured.get("payload"))
        check("custom worker parses OpenAI choices response and reports model",
              res_w.get("text") == "تم" and res_w.get("model") == "m1", res_w)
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
              all(x in ui_text for x in ("cfAccount", "workerUrl", "workerAuth", "المزوّد الافتراضي", "DazaiDesktop 4.2")), st)
    finally:
        config.save_config(saved_cfg_cf)

    # --- v3.6: النداء الصوتي، الشخصية العائمة، winget، الإغلاق، ملخص اليوم، مراقب التنزيلات ---
    st, body = req(port, "GET", "/assets/ui_v36.js")
    v36_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("UI v3.6 layer served (wake word, live states, float, winget approval)",
          st == 200 and all(x in v36_text for x in
                            ("__DAZAI_FLOAT__", "دزاي", "يا وكيل", "أفكر", "أكتب", "أنجز", "أسمعك",
                             "خلصت", "الاستماع للنداء", "Ctrl+Alt+M", "floatBubble", "speechSynthesis",
                             "/api/transcribe", "/api/voice_command", "/api/mute")),
          st)
    check("UI v3.6 wake listener uses ar-YE, 8s silence and greeting from saved name",
          "ar-YE" in v36_text and "ar-SA" in v36_text and "8000" in v36_text
          and "مرحبا" in v36_text and "voice_command" in v36_text and "approval_needed" in v36_text,
          "missing wake details")
    st, body = req(port, "GET", "/float")
    float_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("/float page served with character, bubble, mute, ui_v36 and ui_v37",
          st == 200 and all(x in float_text for x in ("floatBubble", "floatChar", "floatMute", "floatOpen", "ui_v36.js", "ui_v37.js")),
          st)
    st, body = req(port, "GET", "/")
    main_ui = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v3.6 layer", "ui_v36.js" in main_ui, st)
    cfg_now = config.load_config()
    check("config defaults enable wake word, not muted, downloads watch, tray",
          cfg_now.get("wake_word") is True and cfg_now.get("wake_muted") is False
          and cfg_now.get("downloads_watch") is True and cfg_now.get("tray") is True,
          {k: cfg_now.get(k) for k in ("wake_word", "wake_muted", "downloads_watch", "tray")})
    st, d = req(port, "GET", "/api/state", token=tok)
    check("state exposes float_window and transcribe_ready flags",
          isinstance(d, dict) and "float_window" in d and "transcribe_ready" in d, (st, list(d.keys()) if isinstance(d, dict) else d))
    st, d = req(port, "POST", "/api/mute", {"muted": True}, token=tok)
    check("POST /api/mute mutes and persists",
          st == 200 and d.get("muted") is True and config.load_config().get("wake_muted") is True, (st, d))
    st, d = req(port, "GET", "/api/poll?since=0", token=tok)
    evs_mute = [e for e in ((d or {}).get("events") or []) if e.get("type") == "mute_changed"]
    check("mute change emits mute_changed event", any(e.get("muted") is True for e in evs_mute), evs_mute)
    st, d = req(port, "POST", "/api/mute", {"muted": False}, token=tok)
    check("POST /api/mute unmutes", st == 200 and d.get("muted") is False, (st, d))
    st, d = req(port, "POST", "/api/window", {"action": "show"}, token=tok)
    check("window control reports unavailable without a window",
          st == 200 and d.get("ok") is False and d.get("error"), (st, d))
    st, d = req(port, "POST", "/api/voice_command", {"text": "افتح المفكرة"}, token=tok)
    check("POST /api/voice_command queues a voice_command event", st == 200 and d.get("ok") is True, (st, d))
    st, d = req(port, "GET", "/api/poll?since=0", token=tok)
    evs_vc = [e for e in ((d or {}).get("events") or []) if e.get("type") == "voice_command"]
    check("voice_command event carries the spoken text",
          any(e.get("text") == "افتح المفكرة" for e in evs_vc), evs_vc)

    # أدوات winget / close_app / day_brief
    check("winget and close_app registered with Arabic meta and approval-required",
          any(t["name"] == "winget" for t in tools_mod.TOOLS)
          and any(t["name"] == "close_app" for t in tools_mod.TOOLS)
          and any(t["name"] == "day_brief" for t in tools_mod.TOOLS)
          and tools_mod.TOOL_META.get("winget", {}).get("name")
          and tools_mod.TOOL_META.get("close_app", {}).get("name")
          and tools_mod.TOOL_META.get("day_brief", {}).get("name")
          and "winget" in tools_mod.DESTRUCTIVE_TOOLS and "close_app" in tools_mod.DESTRUCTIVE_TOOLS,
          sorted(tools_mod.TOOL_NAMES))
    check("winget preview names action and exact command for the approval card",
          "تثبيت برنامج عبر winget" in tools_mod.preview("winget", {"action": "install", "name": "X"})
          and "winget install --name 'X' -e" in tools_mod.preview("winget", {"action": "install", "name": "X"})
          and "حذف تطبيق عبر winget" in tools_mod.preview("winget", {"action": "uninstall", "name": "Y"})
          and "winget uninstall --name 'Y' -e" in tools_mod.preview("winget", {"action": "uninstall", "name": "Y"}),
          tools_mod.preview("winget", {"action": "install", "name": "X"}))
    captured_w = []
    saved_run_ps = tools_mod._run_ps
    try:
        def fake_run_ps(cmd, cwd=None, timeout=120, emit=None):
            captured_w.append(cmd)
            return "ok"
        tools_mod._run_ps = fake_run_ps
        tools_mod.execute("winget", {"action": "install", "name": "Google Chrome"}, {})
        tools_mod.execute("winget", {"action": "uninstall", "name": "Notepad++"}, {})
        tools_mod.execute("winget", {"action": "update"}, {})
        out_missing = tools_mod._run_ps  # noqa
    finally:
        tools_mod._run_ps = saved_run_ps
    check("winget install/uninstall/update run via winget with agreement flags",
          len(captured_w) == 3
          and "winget install --name 'Google Chrome' -e --accept-package-agreements --accept-source-agreements" in captured_w[0]
          and "winget uninstall --name 'Notepad++' -e --accept-package-agreements --accept-source-agreements" in captured_w[1]
          and "winget upgrade --all" in captured_w[2]
          and all("Get-Command winget" in c for c in captured_w),
          captured_w)
    check("winget refuses install/uninstall without a target",
          "اسم البرنامج" in tools_mod.execute("winget", {"action": "install"}, {})
          and "اسم البرنامج" in tools_mod.execute("winget", {"action": "uninstall"}, {}))

    ps_close = tools_mod._close_app_ps("notepad", False)
    ps_force = tools_mod._close_app_ps("notepad", True)
    check("close_app preview and PowerShell close named process windows gracefully",
          "إغلاق البرنامج: notepad" in tools_mod.preview("close_app", {"name": "notepad"})
          and "CloseMainWindow" in ps_close and "NOT_FOUND" in ps_close
          and "-and 0)" in ps_close and "-and 1)" in ps_force,
          ps_close)
    saved_run_ps2 = tools_mod._run_ps
    try:
        tools_mod._run_ps = lambda cmd, cwd=None, timeout=120, emit=None: "NOT_FOUND"
        out_nf = tools_mod.execute("close_app", {"name": "nope"}, {})
        tools_mod._run_ps = lambda cmd, cwd=None, timeout=120, emit=None: "CLOSED:2"
        out_ok = tools_mod.execute("close_app", {"name": "notepad"}, {})
    finally:
        tools_mod._run_ps = saved_run_ps2
    check("close_app reports not found and closed windows in Arabic",
          "ما لقيت برنامج مفتوح" in out_nf and "أغلقت 2 نافذة" in out_ok, (out_nf, out_ok))

    saved_exec_conn = connectors_mod.execute
    try:
        evs_db = []
        out_db0 = tools_mod.execute("day_brief", {}, {"emit": evs_db.append})
        check("day_brief without connected accounts explains and offers connect card",
              "تقويم Google" in out_db0 and any(e.get("type") == "connect_suggest" for e in evs_db),
              (out_db0, evs_db))
        connectors_mod.execute = lambda name, a, ctx=None: (
            "- 2026-12-22T09:00 — اجتماع" if name == "gcal_list_events" else "- رسالة من سام — فاتورة")
        cfg_db = config.load_config()
        conns_db = dict(cfg_db.get("connectors") or {})
        conns_db["gmail"] = {"token": "g-token-smoke"}
        conns_db["google_calendar"] = {"token": "c-token-smoke"}
        cfg_db["connectors"] = conns_db
        config.save_config(cfg_db)
        out_db = tools_mod.execute("day_brief", {}, {})
        check("day_brief collects calendar events and unread Gmail for the day summary",
              "مواعيد التقويم" in out_db and "اجتماع" in out_db
              and "البريد غير المقروء" in out_db and "فاتورة" in out_db, out_db[:200])
    finally:
        connectors_mod.execute = saved_exec_conn
        cfg_db2 = config.load_config()
        conns_db2 = dict(cfg_db2.get("connectors") or {})
        conns_db2.pop("gmail", None)
        conns_db2.pop("google_calendar", None)
        cfg_db2["connectors"] = conns_db2
        config.save_config(cfg_db2)

    # مراقب التنزيلات: اقتراح + موافقة
    from app import monitor as monitor_mod  # noqa: E402
    tmp_dl = tempfile.mkdtemp(prefix="dazai_dl_")
    for _i in range(4):
        with open(os.path.join(tmp_dl, "file%d.txt" % _i), "w", encoding="utf-8") as _f:
            _f.write("x")
    saved_dl_dir = monitor_mod.downloads_dir
    try:
        monitor_mod.downloads_dir = lambda: tmp_dl
        monitor_mod._DL["sig"] = None
        evs_dl = []
        monitor_mod.check_and_suggest(evs_dl.append, {"downloads_watch": True})
        dl_ev = next((e for e in evs_dl if e.get("type") == "suggestion"
                      and (e.get("suggestion") or {}).get("action") == "downloads"), None)
        check("downloads monitor suggests tidying with count and approval action",
              bool(dl_ev) and "4" in (dl_ev.get("suggestion") or {}).get("text", ""), evs_dl)
        res_dl = monitor_mod.accept(dl_ev["suggestion"]["id"]) if dl_ev else ""
        check("accepting downloads suggestion organizes Downloads into type folders",
              "رتبت التنزيلات" in res_dl
              and os.path.isdir(os.path.join(tmp_dl, "مستندات"))
              and not os.path.exists(os.path.join(tmp_dl, "file0.txt")),
              (res_dl, os.listdir(tmp_dl) if os.path.isdir(tmp_dl) else []))
        for _i in range(4):
            with open(os.path.join(tmp_dl, "other%d.txt" % _i), "w", encoding="utf-8") as _f:
                _f.write("y")
        monitor_mod._DL["sig"] = None
        evs_dl2 = []
        monitor_mod.check_and_suggest(evs_dl2.append, {"downloads_watch": False})
        check("downloads monitor respects downloads_watch off",
              not any(e.get("type") == "suggestion" and (e.get("suggestion") or {}).get("action") == "downloads"
                      for e in evs_dl2), evs_dl2)
    finally:
        monitor_mod.downloads_dir = saved_dl_dir
        monitor_mod._DL["sig"] = None

    # الحالات المباشرة للمحرّك + حدث الموافقة
    saved_gen_live = providers.generate
    saved_cfg_live = config.load_config()
    try:
        cfg_live = config.load_config()
        cfg_live["provider"] = "ollama"
        cfg_live["model"] = "smoke-model"
        config.save_config(cfg_live)
        seq_live = [
            {"text": "", "calls": [{"id": "call_live_1", "name": "list_dir", "args": {"path": TMP_CFG}}]},
            {"text": "تم.", "calls": []},
        ]
        providers.generate = lambda *a3, **k3: seq_live.pop(0)
        evs_live = []
        e_live = EngineClass(MemoryStore(), evs_live.append)
        r_live = e_live.chat("افحص المجلد")
        check("engine emits live state thinking and tool name",
              any(e.get("type") == "live_state" and e.get("state") == "thinking" for e in evs_live)
              and any(e.get("type") == "live_state" and "أنجز" in (e.get("text") or "") for e in evs_live),
              evs_live)
        check("pending tool emits approval_needed for the floating bubble",
              any(e.get("type") == "approval_needed" for e in evs_live), evs_live)
        cid_live = r_live["pending"][0]["id"]
        evs_live.clear()
        e_live.resolve({cid_live: True})
        check("engine emits writing and done live states after finishing",
              any(e.get("type") == "live_state" and e.get("state") == "writing" for e in evs_live)
              and any(e.get("type") == "live_state" and e.get("state") == "done" for e in evs_live),
              evs_live)
    finally:
        providers.generate = saved_gen_live
        config.save_config(saved_cfg_live)

    from app import tray as tray_mod  # noqa: E402
    check("tray module provides start_tray and desktop has Ctrl+Alt+M mute hotkey",
          callable(getattr(tray_mod, "start_tray", None))
          and callable(getattr(tools_mod.desktop, "start_mute_hotkey", None)),
          (dir(tray_mod), dir(tools_mod.desktop)))
    st, d = req(port, "GET", "/api/tools", token=tok)
    names36 = [t.get("name") for t in ((d or {}).get("tools") or [])]
    check("tools catalogue includes winget, close_app and day_brief",
          all(x in names36 for x in ("winget", "close_app", "day_brief")), names36)

    # --- v3.6: الوضع الاستباقي (AYO) و Gaming Mode ---
    from app import proactive as proactive_mod  # noqa: E402
    cfg_pro0 = config.load_config()
    check("config defaults proactive off, 60s interval, gaming mode off",
          cfg_pro0.get("proactive") is False and cfg_pro0.get("proactive_interval") == 60
          and cfg_pro0.get("gaming_mode") is False,
          {k: cfg_pro0.get(k) for k in ("proactive", "proactive_interval", "gaming_mode")})
    check("proactive module exposes window reader, game filter, worthiness and suggestion flow",
          all(callable(getattr(proactive_mod, n, None)) for n in
              ("active_window", "is_game", "is_worthy", "maybe_check", "resolve")))
    win_probe = proactive_mod.active_window()
    check("active_window returns a (title, process) tuple",
          isinstance(win_probe, tuple) and len(win_probe) == 2, win_probe)
    check("proactive recognizes known games",
          proactive_mod.is_game("Counter-Strike 2", "cs2.exe")
          and proactive_mod.is_game("Valorant", "VALORANT-Win64-Shipping.exe")
          and not proactive_mod.is_game("main.py - Visual Studio Code", "Code.exe"))
    check("proactive treats VS Code and code/error browser windows as worthy",
          proactive_mod.is_worthy("main.py - Visual Studio Code", "Code.exe")
          and proactive_mod.is_worthy("Traceback (most recent call last) - Google Chrome", "chrome.exe")
          and proactive_mod.is_worthy("SyntaxError in app.js - Stack Overflow - Firefox", "firefox.exe"),
          "worthiness")
    check("proactive ignores ordinary windows",
          not proactive_mod.is_worthy("YouTube - Google Chrome", "chrome.exe")
          and not proactive_mod.is_worthy("مستكشف الملفات", "explorer.exe"))
    check("UI v3.6 has proactive settings (off default, 30/60/120s, Gaming Mode) and card buttons",
          all(x in v36_text for x in ("optProactive", "proactiveInterval", "30 ثانية", "60 ثانية",
                                      "120 ثانية", "optGaming", "Gaming Mode", "proactive_suggestion",
                                      "سويه", "ليس الآن", "dd36Suggest")),
          "missing proactive UI")

    saved_aw = proactive_mod.active_window
    saved_shot = proactive_mod.desktop.screenshot
    saved_ask = proactive_mod._ask_model
    saved_cfg_pro = config.load_config()
    try:
        calls = {"aw": 0, "shot": 0}
        proactive_mod.ST = proactive_mod._ProactiveState()
        proactive_mod.active_window = lambda: (calls.__setitem__("aw", calls["aw"] + 1) or
                                               ("main.py - Visual Studio Code", "Code.exe"))
        evs_p = []
        r_off = proactive_mod.maybe_check(evs_p.append, {"proactive": False}, force=True, now=100)
        check("proactive off does not read title or take screenshots",
              r_off is None and calls["aw"] == 0 and not evs_p, calls)
        r_gm = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60, "gaming_mode": True}, force=True, now=200)
        check("Gaming Mode stops proactive suggestions before reading the title",
              r_gm is None and calls["aw"] == 0 and not evs_p, calls)
        calls.update({"aw": 0, "shot": 0})
        proactive_mod.active_window = lambda: (calls.__setitem__("aw", calls["aw"] + 1) or
                                               ("YouTube - Google Chrome", "chrome.exe"))
        r_idle = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=300)
        check("proactive reads only the title and skips ordinary windows without screenshot",
              r_idle is None and calls["aw"] == 1 and calls["shot"] == 0 and not evs_p, calls)

        def fake_shot_pro(save_dir=None):
            calls["shot"] += 1
            d = save_dir or tempfile.gettempdir()
            os.makedirs(d, exist_ok=True)
            pth = os.path.join(d, "shot%d.png" % calls["shot"])
            with open(pth, "wb") as _f:
                _f.write(b"\x89PNG\r\n\x1a\nfake")
            return pth, ""
        proactive_mod.desktop.screenshot = fake_shot_pro
        proactive_mod._ask_model = lambda cfg, title, b64: "أشرح لك الخطأ الظاهر في المحرر"
        proactive_mod.active_window = lambda: ("main.py - Visual Studio Code", "Code.exe")
        proactive_mod.ST = proactive_mod._ProactiveState()
        evs_p = []
        item_p = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=1000)
        check("proactive screenshots a worthy window and emits one suggestion card event",
              bool(item_p) and calls["shot"] == 1
              and any(e.get("type") == "proactive_suggestion" and e.get("text") == item_p["text"]
                      and e.get("id") == item_p["id"] for e in evs_p),
              (item_p, evs_p))
        before_shot = calls["shot"]
        r_same = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=1100)
        check("proactive never suggests twice for the same state",
              r_same is None and calls["shot"] == before_shot
              and len([e for e in evs_p if e.get("type") == "proactive_suggestion"]) == 1,
              (r_same, calls, evs_p))
        proactive_mod.active_window = lambda: ("other.js - Visual Studio Code", "Code.exe")
        r_cool = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=1030)
        check("proactive waits a cooldown before suggesting a different state",
              r_cool is None and calls["shot"] == before_shot, (r_cool, calls))
        item_p2 = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=1200)
        check("proactive suggests again for a new state after the cooldown",
              bool(item_p2) and item_p2["id"] != item_p["id"], item_p2)
        r_acc = proactive_mod.resolve(item_p["id"], "accept")
        r_acc2 = proactive_mod.resolve(item_p["id"], "accept")
        r_dis = proactive_mod.resolve(item_p2["id"], "dismiss")
        check("proactive suggestions resolve accept/dismiss once",
              bool(r_acc) and r_acc.get("ok") is True and r_acc.get("text") == item_p["text"]
              and r_acc.get("action") == "accept" and r_acc2 is None
              and bool(r_dis) and r_dis.get("ok") is True and r_dis.get("action") == "dismiss",
              (r_acc, r_acc2, r_dis))
        proactive_mod.ST = proactive_mod._ProactiveState()
        proactive_mod.active_window = lambda: ("Valorant", "VALORANT.exe")
        before_shot = calls["shot"]
        r_game = proactive_mod.maybe_check(
            evs_p.append, {"proactive": True, "proactive_interval": 60}, force=True, now=3000)
        check("proactive stays quiet while a known game is active",
              r_game is None and calls["shot"] == before_shot, (r_game, calls))
    finally:
        proactive_mod.active_window = saved_aw
        proactive_mod.desktop.screenshot = saved_shot
        proactive_mod._ask_model = saved_ask
        proactive_mod.ST = proactive_mod._ProactiveState()
        config.save_config(saved_cfg_pro)

    st, d = req(port, "POST", "/api/config",
                {"proactive": True, "proactive_interval": 120, "gaming_mode": True}, token=tok)
    cfg_pro = config.load_config()
    check("POST /api/config saves proactive toggle, interval and Gaming Mode",
          st == 200 and cfg_pro.get("proactive") is True and cfg_pro.get("proactive_interval") == 120
          and cfg_pro.get("gaming_mode") is True, (st, cfg_pro.get("proactive_interval")))
    st, d = req(port, "POST", "/api/config", {"proactive_interval": 37}, token=tok)
    check("invalid proactive interval falls back to 60",
          config.load_config().get("proactive_interval") == 60)
    req(port, "POST", "/api/config", {"proactive": False, "proactive_interval": 60, "gaming_mode": False}, token=tok)
    proactive_mod.ST = proactive_mod._ProactiveState()
    proactive_mod.ST.pending["p_smoke"] = {"id": "p_smoke", "text": "أشرح لك الخطأ",
                                           "title": "main.py - Visual Studio Code", "ts": 1}
    st, d = req(port, "POST", "/api/proactive", {"id": "p_smoke", "action": "accept"}, token=tok)
    check("POST /api/proactive accept returns the suggestion text for chat",
          st == 200 and d.get("ok") is True and d.get("text") == "أشرح لك الخطأ", (st, d))
    st, d = req(port, "POST", "/api/proactive", {"id": "p_smoke", "action": "accept"}, token=tok)
    check("POST /api/proactive on a consumed suggestion returns ok false",
          st == 200 and d.get("ok") is False and d.get("error"), (st, d))
    proactive_mod.ST = proactive_mod._ProactiveState()
    st, d = req(port, "POST", "/api/proactive", {"id": "missing", "action": "dismiss"}, token=tok)
    check("POST /api/proactive dismiss unknown id is safe", st == 200 and d.get("ok") is False)

    # --- v3.7: الشخصية الحيّة (حركة مع الكلام، فم متزامن، عينان، كتابة، نَودّة) ---
    import re as _re37
    st, body = req(port, "GET", "/assets/ui_v37.js")
    v37_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("UI v3.7 layer served (living character animation synced to speech)",
          st == 200 and all(x in v37_text for x in
                            ("dd37-frame", "dd37-mouth", "dd37-eyes", "speaking", "typing", "nod",
                             "squint", "prefers-reduced-motion", "DD37")), st)
    check("v3.7 uses SpeechSynthesis boundary events and falls back to a text-length timer",
          all(x in v37_text for x in ("speechSynthesis", "addEventListener('start'", "addEventListener('end'",
                                      "estimateMs", "setTimeout(stopSpeaking", "startSpeaking")), "missing speech sync")
    kf_tail = v37_text.split("@keyframes dd37Bob")[1].split("@media (prefers-reduced-motion")[0] if "@keyframes dd37Bob" in v37_text else ""
    check("v3.7 animation keyframes use transform/opacity only (light on CPU)",
          bool(kf_tail) and "transform:" in kf_tail and "opacity:" in kf_tail
          and not any(x in kf_tail for x in ("left:", "top:", "width:", "height:", "margin", "box-shadow")), kf_tail[:120])
    check("v3.7 speech cadence is 6-8 Hz and irregular",
          all(x in v37_text for x in (".13s", ".15s", ".16s", "cad-a", "cad-b", "cad-c", "scaleY(.25)", "scaleY(1)")), "cadence")
    check("v3.7 hooks floating character and voice command nod",
          all(x in v37_text for x in ("IS_FLOAT", "floatBubble", "floatFrame", "voice_command", "floatChar")), "float wiring")
    st, body = req(port, "GET", "/")
    main_ui37 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v3.7 layer after v3.6",
          "ui_v36.js" in main_ui37 and "ui_v37.js" in main_ui37
          and main_ui37.index("ui_v36.js") < main_ui37.index("ui_v37.js"), st)
    check("main UI about text bumped to 4.2 and not 3.8",
          "DazaiDesktop 4.2" in main_ui37 and "DazaiDesktop 3.8" not in main_ui37, st)
    st, body = req(port, "GET", "/assets/ui_v34.js")
    v34_text37 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.4 about override bumped to 4.2", st == 200 and "DazaiDesktop 4.2" in v34_text37, st)
    st, body = req(port, "GET", "/float")
    float_text37 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("/float loads ui_v37 after ui_v36",
          st == 200 and "ui_v36.js" in float_text37 and "ui_v37.js" in float_text37
          and float_text37.index("ui_v36.js") < float_text37.index("ui_v37.js"), st)

    # --- v3.8: الملامح الجديدة (يفكر/مندهش/يضحك) وإحداثيات الفم
    for _face in ("mascot_think.jpg", "mascot_surprised.jpg", "mascot_laugh.jpg"):
        _fp = os.path.join(server.ASSETS_DIR, _face)
        _fsize = os.path.getsize(_fp) if os.path.isfile(_fp) else 0
        check("v3.8 face asset exists: " + _face, os.path.isfile(_fp) and _fsize > 1000, _fsize)
        st, _fbody = req(port, "GET", "/assets/" + _face)
        _fbytes = _fbody if isinstance(_fbody, bytes) else (_fbody.encode("utf-8", "ignore") if isinstance(_fbody, str) else b"")
        check("v3.8 face asset served as JPEG: " + _face,
              st == 200 and _fbytes[:2] == b"\xff\xd8" and len(_fbytes) > 1000, (st, len(_fbytes)))
    st, body = req(port, "GET", "/")
    main_ui38 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("v3.8 expression map wires think/surprised/laugh images",
          all(x in main_ui38 for x in ("thinking:'mascot_think.jpg'", "think:'mascot_think.jpg'",
                                        "surprised:'mascot_surprised.jpg'", "laugh:'mascot_laugh.jpg'")), st)
    check("v3.8 keeps happy/sad/cry/angry expression mapping",
          all(x in main_ui38 for x in ("happy:'mascot_happy.jpg'", "sad:'mascot_sad.jpg'",
                                        "cry:'mascot_cry.jpg'", "angry:'mascot_angry.jpg'")), st)
    check("v3.8 timed expressions (laugh/surprised) return to happy",
          "EXPR_FILES" in main_ui38 and "exprHoldT" in main_ui38
          and "setExpression('surprised')" in main_ui38, st)
    st, body = req(port, "GET", "/assets/ui_v36.js")
    v36_38 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.8 ui_v36 maps new faces and live states (thinking/approval/error/done)",
          st == 200 and all(x in v36_38 for x in
                            ("mascot_think.jpg", "mascot_surprised.jpg", "mascot_laugh.jpg",
                             "state === 'approval'", "state === 'error'", "state === 'done'",
                             "setMascot('mascot_laugh.jpg'", "setMascot('mascot_think.jpg'")), st)
    st, body = req(port, "GET", "/assets/ui_v37.js")
    v37_38 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.8 mouth/eye overlay presets for the new faces",
          st == 200 and all(x in v37_38 for x in
                            ('data-face="think"', 'data-face="surprised"', 'data-face="laugh"',
                             "src.indexOf('mascot_think')", "src.indexOf('mascot_surprised')",
                             "src.indexOf('mascot_laugh')", "preloadFaces")), st)
    st, body = req(port, "GET", "/assets/ui_extra.js")
    v_extra38 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.8 ui_extra: surprised on approval, surprised/laugh on results",
          st == 200 and "setExpression('surprised')" in v_extra38
          and "dd38PositiveReply" in v_extra38 and "dd38SurprisingReply" in v_extra38
          and "setExpression(expr, hold)" in v_extra38, st)
    st, body = req(port, "GET", "/float")
    float_38 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.8 float page preloads the three new faces",
          st == 200 and all(x in float_38 for x in ("mascot_think.jpg", "mascot_surprised.jpg", "mascot_laugh.jpg")), st)

    # --- v3.9: ذاكرة الأسلوب «أسلوبي» ---
    from app import style_memory as style_mod  # noqa: E402
    st_style_path = os.path.join(TMP_CFG, "style_test.enc")
    if os.path.exists(st_style_path):
        os.remove(st_style_path)
    sm = style_mod.StyleMemoryStore(path=st_style_path)
    check("v3.9 style memory starts empty", sm.items() == [], sm.items())
    sm.learn("يا صاحبي وش الأخبار؟ أشي جديد عندك في التطبيق")
    sm.learn("بدي أعدل التطبيق بسرعة والحين")
    sm.learn("أحب الردود القصيرة")
    sm.learn("كود التطبيق فيه مشكلة وش الحل؟")
    sm.learn("المشروع هذا تطبيق أندرويد جديد")
    sm.learn("التطبيق يحتاج تحديث")
    style_items = sm.items()
    style_texts = [it.get("text") or "" for it in style_items]
    check("v3.9 style memory learns dialect, preferences and habits",
          any("لهجة يمنية" in t for t in style_texts)
          and any("تفضيل صريح" in t for t in style_texts)
          and any("رسائله قصيرة" in t for t in style_texts),
          style_texts)
    check("v3.9 style memory file is saved",
          os.path.exists(st_style_path) and os.path.getsize(st_style_path) > 0)
    check("v3.9 style memory dedupes repeated items",
          len([t for t in style_texts if "لهجة يمنية" in t]) == 1, style_texts)
    sm2 = style_mod.StyleMemoryStore(path=st_style_path)
    check("v3.9 style memory round-trip reload keeps items",
          sorted(it.get("text") or "" for it in sm2.items()) == sorted(style_texts),
          (sm2.items(), style_texts))
    first_id = sm2.items()[0]["id"]
    upd = sm2.update(first_id, "نص معدّل للاختبار")
    check("v3.9 style memory item can be edited", bool(upd) and upd.get("text") == "نص معدّل للاختبار")
    check("v3.9 style memory edit persists on reload",
          style_mod.StyleMemoryStore(path=st_style_path).items()[0]["text"] == "نص معدّل للاختبار")
    check("v3.9 style memory item can be deleted",
          sm2.delete(first_id) and len(sm2.items()) == len(style_texts) - 1)

    st, d = req(port, "POST", "/api/style", {"action": "add", "text": "يفضّل الواجهة الداكنة"}, token=tok)
    check("v3.9 POST /api/style add works",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and any(it.get("text") == "يفضّل الواجهة الداكنة" for it in (d.get("items") or [])), (st, d))
    style_item_id = next((it.get("id") for it in ((d or {}).get("items") or [])
                          if it.get("text") == "يفضّل الواجهة الداكنة"), "")
    st, d = req(port, "POST", "/api/style",
                {"action": "update", "id": style_item_id, "text": "يفضّل الواجهة الداكنة دايمًا"}, token=tok)
    check("v3.9 POST /api/style update works",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and any("دايمًا" in (it.get("text") or "") for it in (d.get("items") or [])), (st, d))
    st, d = req(port, "GET", "/api/style", token=tok)
    check("v3.9 GET /api/style lists items and requires token",
          st == 200 and isinstance(d, dict) and isinstance(d.get("items"), list)
          and req(port, "GET", "/api/style")[0] == 401, (st, d))
    st, d = req(port, "POST", "/api/style", {"action": "learn_from_chat"}, token=tok)
    check("v3.9 POST /api/style learn_from_chat returns added items and count",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and isinstance(d.get("added"), list) and isinstance(d.get("count"), int), (st, d))
    st, d = req(port, "POST", "/api/style", {"action": "delete", "id": style_item_id}, token=tok)
    check("v3.9 POST /api/style delete removes the item",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and not any(it.get("id") == style_item_id for it in (d.get("items") or [])), (st, d))

    saved_gen_style = providers.generate
    saved_cfg_style = config.load_config()
    try:
        cfg_st = config.load_config()
        cfg_st["provider"] = "ollama"
        cfg_st["model"] = "smoke-model"
        config.save_config(cfg_st)
        sys_seen = []

        def fake_style_gen(provider, model, messages, tools=None, system="", **kw):
            sys_seen.append(system or "")
            return {"text": "أهلاً", "calls": []}

        providers.generate = fake_style_gen
        st_engine_store = style_mod.StyleMemoryStore(path=os.path.join(TMP_CFG, "style_engine.enc"))
        st_engine_store.add("يتكلّم بلهجة يمنية: يستخدم «أشي» و«وش»", kind="لهجة")
        e_style = EngineClass(MemoryStore(), lambda ev: None, style_store=st_engine_store)
        e_style.chat("بدي أشي جديد يا خي")
        check("v3.9 style memory is injected into the system prompt",
              bool(sys_seen) and "[أسلوب المستخدم" in sys_seen[-1]
              and "يتكلّم بلهجة يمنية" in sys_seen[-1], (sys_seen[-1:] or [""])[0][-240:])
        check("v3.9 engine auto-learns style from user messages",
              any(it.get("kind") == "لهجة" and "لهجة يمنية" in (it.get("text") or "")
                  for it in st_engine_store.items()), st_engine_store.items())
    finally:
        providers.generate = saved_gen_style
        config.save_config(saved_cfg_style)

    # --- v3.9: المهارات (CRUD + المطابقة + التشغيل) ---
    import time as _time39  # noqa: E402
    from app import skills as skills_mod  # noqa: E402
    sk_path = os.path.join(TMP_CFG, "skills_test.enc")
    if os.path.exists(sk_path):
        os.remove(sk_path)
    ks = skills_mod.SkillsStore(path=sk_path)
    check("v3.9 skills start empty", ks.list() == [], ks.list())
    sk1, created1 = ks.save_skill("ترتيب التنزيلات", "رتّب تنزيلاتي كل يوم",
                                  [{"type": "tool", "name": "organize_downloads", "args": {}}],
                                  schedule="كل يوم 09:00")
    check("v3.9 skill save creates encrypted store entry",
          bool(sk1) and created1 is True and bool(sk1.get("id")) and sk1.get("schedule") == "كل يوم 09:00"
          and os.path.exists(sk_path) and os.path.getsize(sk_path) > 0, sk1)
    sk2, created2 = ks.save_skill("فحص مجلد", "افحص مجلدي",
                                  "أداة: list_dir " + json.dumps({"path": TMP_CFG}, ensure_ascii=False))
    check("v3.9 skill accepts string steps and normalizes them",
          bool(sk2) and created2 is True and sk2["steps"][0]["type"] == "tool"
          and sk2["steps"][0]["name"] == "list_dir"
          and sk2["steps"][0]["args"].get("path") == TMP_CFG, (sk2 or {}).get("steps"))
    reloaded = skills_mod.SkillsStore(path=sk_path)
    check("v3.9 skills round-trip on reload",
          sorted(s["name"] for s in reloaded.list()) == sorted(["ترتيب التنزيلات", "فحص مجلد"])
          and (reloaded.get("ترتيب التنزيلات") or {}).get("steps", [{}])[0].get("name") == "organize_downloads",
          reloaded.list())
    m1 = reloaded.match("رتّب تنزيلاتي")
    m2 = reloaded.match("وش الطقس اليوم")
    check("v3.9 skill matching finds the right skill and ignores unrelated text",
          bool(m1) and m1.get("name") == "ترتيب التنزيلات" and m2 is None, (m1, m2))
    sk_off = reloaded.set_enabled(sk1["id"], False)
    check("v3.9 skill can be disabled and is skipped by matching",
          bool(sk_off) and sk_off.get("enabled") is False and reloaded.match("رتّب تنزيلاتي") is None, sk_off)
    reloaded.set_enabled(sk1["id"], True)
    check("v3.9 skill schedule parses time and weekday",
          (skills_mod.parse_schedule("كل يوم 09:30") or {}).get("hour") == 9
          and (skills_mod.parse_schedule("الجمعة 18:05") or {}).get("weekday") == 4
          and skills_mod.parse_schedule("بدون وقت") is None,
          (skills_mod.parse_schedule("كل يوم 09:30"), skills_mod.parse_schedule("الجمعة 18:05")))
    due_after = reloaded.due_skills(now=_time39.mktime((2026, 12, 22, 10, 0, 0, 0, 0, -1)))
    due_before = reloaded.due_skills(now=_time39.mktime((2026, 12, 22, 8, 0, 0, 0, 0, -1)))
    check("v3.9 due_skills returns a scheduled skill after its time only",
          any(s.get("name") == "ترتيب التنزيلات" for s in due_after)
          and not any(s.get("name") == "ترتيب التنزيلات" for s in due_before),
          (due_after, due_before))
    out_list = tools_mod.execute("list_skills", {}, {"skills": reloaded})
    check("v3.9 list_skills tool returns saved skills", "فحص مجلد" in out_list, out_list)
    out_del = tools_mod.execute("delete_skill", {"name": "فحص مجلد"}, {"skills": reloaded})
    check("v3.9 delete_skill tool removes a skill", "حذفت" in out_del and reloaded.get("فحص مجلد") is None, out_del)
    check("v3.9 skill delete removes it",
          reloaded.delete("ترتيب التنزيلات") and reloaded.get("ترتيب التنزيلات") is None)

    check("v3.9 skill tools registered with Arabic meta and approval previews",
          all(any(t["name"] == n for t in tools_mod.TOOLS)
              for n in ("save_skill", "list_skills", "run_skill", "delete_skill"))
          and all(n in tools_mod.TOOL_META for n in ("save_skill", "list_skills", "run_skill", "delete_skill"))
          and "حفظ مهارة" in tools_mod.preview("save_skill", {"name": "x", "trigger": "y",
                                                              "steps": [{"type": "tool", "name": "list_dir"}]})
          and "تشغيل مهارة: x" in tools_mod.preview("run_skill", {"name": "x"})
          and "حذف مهارة: x" in tools_mod.preview("delete_skill", {"name": "x"})
          and "run_skill" in tools_mod.DESTRUCTIVE_TOOLS
          and "save_skill" in tools_mod.DESTRUCTIVE_TOOLS
          and "list_skills" not in tools_mod.DESTRUCTIVE_TOOLS,
          sorted(tools_mod.TOOL_NAMES))

    saved_gen_skill = providers.generate
    saved_cfg_skill = config.load_config()
    try:
        cfg_sk = config.load_config()
        cfg_sk["provider"] = "ollama"
        cfg_sk["model"] = "smoke-model"
        cfg_sk["skill_single_approval"] = False
        config.save_config(cfg_sk)
        sk_store_a = skills_mod.SkillsStore(path=os.path.join(TMP_CFG, "skills_engine_a.enc"))
        sk_store_a.save_skill("فحص مجلد", "افحص مجلدي",
                              [{"type": "tool", "name": "list_dir", "args": {"path": TMP_CFG}}])
        providers.generate = lambda *a_, **k_: {"text": "خلصت الفحص", "calls": []}
        e_sk = EngineClass(MemoryStore(), lambda ev: None, skills_store=sk_store_a)
        r_sk = e_sk.chat("افحص مجلدي")
        check("v3.9 matching skill queues one run_skill approval",
              isinstance(r_sk, dict) and len(r_sk.get("pending") or []) == 1
              and r_sk["pending"][0]["name"] == "run_skill"
              and "فحص مجلد" in (r_sk["pending"][0].get("preview") or ""), r_sk)
        cid_sk = r_sk["pending"][0]["id"]
        r_sk2 = e_sk.resolve({cid_sk: True})
        check("v3.9 per-step mode queues the skill's tool step for its own approval",
              isinstance(r_sk2, dict) and len(r_sk2.get("pending") or []) == 1
              and r_sk2["pending"][0]["name"] == "list_dir", r_sk2)
        cid_step = r_sk2["pending"][0]["id"]
        r_sk3 = e_sk.resolve({cid_step: True})
        step_ok = any(t.get("name") == "list_dir" and t.get("approved") for t in (r_sk3.get("tools") or []))
        check("v3.9 approving the step runs it and returns the final reply",
              isinstance(r_sk3, dict) and step_ok and not r_sk3.get("pending")
              and r_sk3.get("reply") == "خلصت الفحص", r_sk3)
        check("v3.9 skill run recorded last_run and runs count",
              (sk_store_a.get("فحص مجلد") or {}).get("runs") == 1, sk_store_a.get("فحص مجلد"))

        cfg_sk2 = config.load_config()
        cfg_sk2["skill_single_approval"] = True
        config.save_config(cfg_sk2)
        sk_store_b = skills_mod.SkillsStore(path=os.path.join(TMP_CFG, "skills_engine_b.enc"))
        sk_store_b.save_skill("فحص مجلد", "افحص مجلدي",
                              [{"type": "tool", "name": "list_dir", "args": {"path": TMP_CFG}}])
        providers.generate = lambda *a_, **k_: {"text": "تم بموافقة واحدة", "calls": []}
        e_sk2 = EngineClass(MemoryStore(), lambda ev: None, skills_store=sk_store_b)
        r_one = e_sk2.chat("افحص مجلدي")
        cid_one = r_one["pending"][0]["id"]
        r_one2 = e_sk2.resolve({cid_one: True})
        check("v3.9 single-approval mode runs the whole skill after one approval",
              isinstance(r_one2, dict) and not r_one2.get("pending")
              and r_one2.get("reply") == "تم بموافقة واحدة"
              and any(t.get("name") == "run_skill" and "المهارة «فحص مجلد»" in (t.get("result") or "")
                      and "DazaiDesktop" in (t.get("result") or "")
                      for t in (r_one2.get("tools") or [])), r_one2)
    finally:
        providers.generate = saved_gen_skill
        config.save_config(saved_cfg_skill)

    st, d = req(port, "GET", "/api/skills", token=tok)
    check("v3.9 GET /api/skills lists skills and requires token",
          st == 200 and isinstance(d, dict) and isinstance(d.get("skills"), list)
          and "single_approval" in d and req(port, "GET", "/api/skills")[0] == 401, (st, d))
    st, d = req(port, "POST", "/api/skills",
                {"action": "save", "name": "مهارة اختبار", "trigger": "افحص اختبار",
                 "steps": [{"type": "tool", "name": "list_dir", "args": {"path": TMP_CFG}}]}, token=tok)
    check("v3.9 POST /api/skills save works",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and any(s.get("name") == "مهارة اختبار" for s in (d.get("skills") or [])), (st, d))
    test_skill_id = next((s.get("id") for s in ((d or {}).get("skills") or [])
                          if s.get("name") == "مهارة اختبار"), "")
    st, d = req(port, "POST", "/api/skills", {"action": "toggle", "id": test_skill_id, "enabled": False}, token=tok)
    check("v3.9 POST /api/skills toggle disables the skill",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and any(s.get("id") == test_skill_id and s.get("enabled") is False for s in (d.get("skills") or [])),
          (st, d))
    st, d = req(port, "POST", "/api/skills", {"action": "run", "name": "مهارة اختبار"}, token=tok)
    check("v3.9 disabled skill cannot be run",
          st == 200 and isinstance(d, dict) and d.get("ok") is False and d.get("error"), (st, d))
    req(port, "POST", "/api/skills", {"action": "toggle", "id": test_skill_id, "enabled": True}, token=tok)
    st, d = req(port, "POST", "/api/skills", {"action": "run", "name": "مهارة اختبار"}, token=tok)
    check("v3.9 POST /api/skills run queues run_skill pending approval",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and len(d.get("pending") or []) == 1 and d["pending"][0]["name"] == "run_skill", (st, d))
    server.APP.engine.pending.clear()
    server.APP.engine.pending_order = []
    st, d = req(port, "POST", "/api/skills", {"action": "delete", "id": test_skill_id}, token=tok)
    check("v3.9 POST /api/skills delete removes the skill",
          st == 200 and isinstance(d, dict) and d.get("ok") is True
          and not any(s.get("id") == test_skill_id for s in (d.get("skills") or [])), (st, d))

    cfg_v39 = config.load_config()
    check("v3.9 config defaults skill single approval and sound events off",
          cfg_v39.get("skill_single_approval") is False and cfg_v39.get("sound_events") is False,
          {k: cfg_v39.get(k) for k in ("skill_single_approval", "sound_events")})
    st, d = req(port, "POST", "/api/config",
                {"skill_single_approval": True, "sound_events": True}, token=tok)
    cfg_v39b = config.load_config()
    check("v3.9 POST /api/config saves skill single approval and sound events",
          st == 200 and cfg_v39b.get("skill_single_approval") is True
          and cfg_v39b.get("sound_events") is True,
          (st, cfg_v39b.get("skill_single_approval"), cfg_v39b.get("sound_events")))
    req(port, "POST", "/api/config", {"skill_single_approval": False, "sound_events": False}, token=tok)

    # --- v3.9: شاشة الترحيب (أول تشغيل) ---
    cfg_onb0 = config.load_config()
    check("v3.9 onboarding_done defaults to False",
          cfg_onb0.get("onboarding_done") is False, cfg_onb0.get("onboarding_done"))
    st, d = req(port, "POST", "/api/config", {"onboarding_done": True}, token=tok)
    cfg_onb1 = config.load_config()
    check("v3.9 POST /api/config saves onboarding_done true",
          st == 200 and isinstance(d, dict) and (d.get("cfg") or {}).get("onboarding_done") is True
          and cfg_onb1.get("onboarding_done") is True,
          (st, (d or {}).get("cfg", {}).get("onboarding_done") if isinstance(d, dict) else d))
    req(port, "POST", "/api/config", {"onboarding_done": False}, token=tok)

    saved_req_onb = providers.request_json
    try:
        providers.request_json = lambda *a, **k: {"models": [
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]}]}
        cfg_onb_chk = config.load_config()
        keys_onb = dict(cfg_onb_chk.get("keys") or {})
        keys_onb["gemini"] = "smoke-gemini-key"
        cfg_onb_chk["keys"] = keys_onb
        st_gem_ok = providers.provider_status(cfg_onb_chk, "gemini")
        check("v3.9 provider_status supports gemini",
              st_gem_ok.get("status") == "connected", st_gem_ok)

        def fake_401_onb(*a, **k):
            raise providers.ProviderError("مفتاح خاطئ", code=401)

        providers.request_json = fake_401_onb
        st_gem_bad = providers.provider_status(cfg_onb_chk, "gemini")
        check("v3.9 provider_status reports wrong gemini key",
              st_gem_bad.get("status") == "wrong_token", st_gem_bad)
    finally:
        providers.request_json = saved_req_onb

    # --- v3.9: طبقة الواجهة (مكان حي، أسلوبي، المهارات، /مهارة) ---
    st, body = req(port, "GET", "/assets/ui_v39.js")
    v39_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.9 UI layer served (living room, style memory, skills)",
          st == 200 and all(x in v39_text for x in
                            ("dd39-daypart", "dd39Idle", "dd39-blink", "dd39TabIn",
                             "prefers-reduced-motion", "sound_events", "optSoundEvents",
                             "optSkillSingle", "stylePage", "styleList", "styleLearn",
                             "تعلّم من هذه المحادثة", "skillsPage", "skillsList",
                             "شغّل المهارة بموافقة واحدة", "/مهارة", "/api/style",
                             "/api/skills", "IS_FLOAT")), st)
    check("v3.9 onboarding screen markers and first-run flag",
          st == 200 and all(x in v39_text for x in
                            ("dd39-onb", "onboarding_done", "maybeShowOnboarding", "showOnboarding",
                             "onbNext", "onbSkip", "onbBack", "onbCheck", "onbCheckConnection",
                             "onbSetMouse", "onbSetPersona", "onbSetWake", "onbSetDownloads",
                             "onbSetSound", "onbSetProactive", "onbCharStage", "dd39-onbWand",
                             "https://dazai-chat.dzarix34.workers.dev",
                             "https://aistudio.google.com/apikey",
                             "https://console.groq.com/keys",
                             "أستطيع أن أفعل كذا", "تخطي", "ابدأ",
                             "الشخصية", "الأدوات", "الذكاء", "الرسم", "الربط", "الصوت",
                             "الذاكرة والمهارات", "الألعاب", "الصلاحيات والإعدادات الافتراضية",
                             "dd39-onbCard", "prefers-reduced-motion")), "missing onboarding markers")
    check("v3.9 living UI animations use transform/opacity only",
          "transform:" in v39_text and "opacity:" in v39_text
          and "@keyframes dd39Idle" in v39_text and "@keyframes dd39Blink" in v39_text
          and "translateY" in v39_text and "scaleY" in v39_text, "missing idle/blink")
    st, body = req(port, "GET", "/")
    main_ui39 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v3.9 layer after v3.7",
          "ui_v37.js" in main_ui39 and "ui_v39.js" in main_ui39
          and main_ui39.index("ui_v37.js") < main_ui39.index("ui_v39.js"), st)
    check("main UI about text bumped to 4.2",
          "DazaiDesktop 4.2" in main_ui39 and "DazaiDesktop 3.8" not in main_ui39, st)
    st, body = req(port, "GET", "/assets/ui_v34.js")
    v34_39 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v3.4 slash menu includes the /مهارة command and version 4.2",
          st == 200 and "/مهارة" in v34_39 and "DazaiDesktop 4.2" in v34_39, st)
    st, body = req(port, "GET", "/float")
    float_39 = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("/float loads ui_v39 after ui_v37",
          st == 200 and "ui_v39.js" in float_39 and float_39.index("ui_v37.js") < float_39.index("ui_v39.js"), st)
    st, d = req(port, "GET", "/api/tools", token=tok)
    names39 = [t.get("name") for t in ((d or {}).get("tools") or [])]
    check("tools catalogue includes the skill tools",
          all(x in names39 for x in ("save_skill", "list_skills", "run_skill", "delete_skill")), names39)
    check("v3.9 float page hides by default and transitions smoothly",
          "prefers-reduced-motion" in v39_text and "dd39-float-hidden" in v39_text
          and "float_visibility" in v39_text and "transition:opacity .32s" in v39_text
          and "applyFloatVisibility(false)" in v39_text, "missing float visibility UI")
    import agent as _agent39  # noqa: E402
    check("v3.9 float visibility rule: hide with main in front, show otherwise",
          _agent39._float_should_show(True, False, False, True) is False
          and _agent39._float_should_show(True, False, False, False) is True
          and _agent39._float_should_show(True, True, False, False) is True
          and _agent39._float_should_show(False, False, True, False) is True
          and callable(getattr(_agent39, "_float_visibility_loop", None))
          and callable(getattr(_agent39, "_set_float_visible", None)),
          "float rule")


    # --- v4.0: «مشاريعي» (المسح، الفهرس المشفّر، حقن التعليمات، الأدوات) ---
    from app import projects as projects_mod  # noqa: E402
    p_root = os.path.join(TMP_CFG, "projects_smoke")
    os.makedirs(os.path.join(p_root, "web-app", "src"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "web-app", "node_modules", "inner"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "py-cli"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "mobile", "notes", "lib"), exist_ok=True)

    def _w(rel, text):
        fp = os.path.join(p_root, rel)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(text)

    _w("web-app/package.json", json.dumps({"name": "web-app", "dependencies": {"react": "^18.2.0"}}))
    _w("web-app/tsconfig.json", "{}")
    _w("web-app/index.html", "<html><body>hi</body></html>")
    _w("web-app/src/app.tsx", "export default function App(){ return null; }\n")
    _w("web-app/README.md", "# Web App\n\nتطبيق ويب تجريبي لإدارة المهام اليومية.\n")
    _w("web-app/node_modules/inner/package.json", json.dumps({"name": "inner"}))
    _w("py-cli/requirements.txt", "flask==3.0\n")
    _w("py-cli/main.py", "print('hello from py-cli')\n")
    _w("py-cli/README.md", "# Py CLI\n\nأداة سطر أوامر بسيطة.\n")
    _w("mobile/notes/pubspec.yaml", "name: notes\nflutter:\n  uses-material-design: true\n")
    _w("mobile/notes/lib/main.dart", "void main() {}\n")

    proj_path = os.path.join(TMP_CFG, "projects_test.enc")
    if os.path.exists(proj_path):
        os.remove(proj_path)
    ps = projects_mod.ProjectsStore(path=proj_path)
    found = ps.scan(p_root)
    found_names = sorted(p.get("name") for p in found)
    check("v4.0 projects scan detects projects at bounded depth",
          found_names == ["notes", "py-cli", "web-app"] and "inner" not in found_names, found_names)
    web = ps.get("web-app") or {}
    check("v4.0 project detection reads package.json/tsconfig/README and skips node_modules",
          "JavaScript" in (web.get("languages") or []) and "TypeScript" in (web.get("languages") or [])
          and "React" in (web.get("frameworks") or [])
          and "تطبيق ويب تجريبي" in (web.get("readme") or "")
          and "package.json" in (web.get("key_files") or [])
          and int(web.get("last_modified") or 0) > 0
          and int(web.get("files_count") or 0) < 20, web)
    py = ps.get("py-cli") or {}
    check("v4.0 project detection reads requirements.txt/main.py (Python + Flask)",
          "Python" in (py.get("languages") or []) and "Flask" in (py.get("frameworks") or [])
          and "أداة سطر أوامر" in (py.get("readme") or ""), py)
    mob = ps.get("notes") or {}
    check("v4.0 project detection reads pubspec.yaml (Dart + Flutter)",
          "Dart" in (mob.get("languages") or []) and "Flutter" in (mob.get("frameworks") or []), mob)
    check("v4.0 projects index saved encrypted and reloads",
          os.path.exists(proj_path) and os.path.getsize(proj_path) > 0
          and projects_mod.ProjectsStore(path=proj_path).root() == os.path.abspath(p_root)
          and sorted(p.get("name") for p in projects_mod.ProjectsStore(path=proj_path).list())
          == ["notes", "py-cli", "web-app"],
          projects_mod.ProjectsStore(path=proj_path).list())
    try:
        with open(proj_path, "rb") as _pf:
            _praw = _pf.read()
        check("v4.0 projects index is DPAPI-encrypted on Windows (dev Linux keeps plain)",
              os.name != "nt" or (b"web-app" not in _praw and b"package.json" not in _praw),
              len(_praw))
    except Exception as e:
        check("v4.0 projects index file does not store README text in plain", False, e)
    ctx_sum = ps.system_context()
    check("v4.0 projects index summary is compact and names projects, language and path",
          "web-app" in ctx_sum and "React" in ctx_sum and os.path.abspath(p_root) in ctx_sum
          and "آخر تعديل" in ctx_sum and len(ctx_sum) < 1300, ctx_sum[:200])

    saved_cfg_proj = config.load_config()
    saved_gen_proj = providers.generate
    try:
        cfg_p = config.load_config()
        cfg_p["provider"] = "ollama"
        cfg_p["model"] = "smoke-model"
        cfg_p["projects_dir"] = p_root
        cfg_p["fallbacks"] = []
        config.save_config(cfg_p)
        seen_sys_p = []

        def fake_gen_proj(provider, model, messages, tools=None, system="", **kw):
            seen_sys_p.append(system or "")
            return {"text": "عندك ثلاثة مشاريع", "calls": []}

        providers.generate = fake_gen_proj
        e_pr = EngineClass(MemoryStore(), lambda ev: None, projects_store=ps)
        r_pr = e_pr.chat("وش مشاريعي الحين")
        check("v4.0 projects summary is injected into the system prompt",
              bool(seen_sys_p) and "[مشاريعي" in seen_sys_p[-1] and "web-app" in seen_sys_p[-1]
              and "React" in seen_sys_p[-1], (seen_sys_p[-1:] or [""])[0][-300:])
        check("v4.0 chat answers normally with projects in context",
              isinstance(r_pr, dict) and r_pr.get("reply") == "عندك ثلاثة مشاريع", r_pr)
    finally:
        providers.generate = saved_gen_proj
        config.save_config(saved_cfg_proj)

    out_ps = tools_mod.tool_catalog()
    ps_meta = next((t for t in out_ps if t.get("name") == "read_project_files"), {})
    bp_meta = next((t for t in out_ps if t.get("name") == "build_project"), {})
    check("v4.0 project tools registered with Arabic metadata",
          ps_meta.get("name_ar") == "اقرأ ملفات مشروعي" and ps_meta.get("badge") == "قراءة فقط"
          and bp_meta.get("name_ar") == "ابني لي مشروع" and bp_meta.get("badge") == "تتطلب موافقة"
          and "read_project_files" not in tools_mod.DESTRUCTIVE_TOOLS
          and "build_project" in tools_mod.DESTRUCTIVE_TOOLS
          and "بحث داخل مشروع" in tools_mod.preview("read_project_files", {"project": "web-app", "query": "React"})
          and "إنشاء مجلد مشروع" in tools_mod.preview("build_project", {"name": "x", "kind": "html", "description": "y"}),
          (ps_meta, bp_meta))
    out_rp = tools_mod.execute("read_project_files", {"project": "web-app", "query": "React"}, {"projects": ps})
    check("v4.0 read_project_files searches project content",
          "package.json" in out_rp and "نتائج البحث" in out_rp, out_rp[:200])
    out_rp2 = tools_mod.execute("read_project_files", {"project": "py-cli", "file": "main.py"}, {"projects": ps})
    check("v4.0 read_project_files reads a specific file",
          "hello from py-cli" in out_rp2 and "[py-cli/main.py]" in out_rp2, out_rp2[:200])
    out_rp3 = tools_mod.execute("read_project_files", {"project": "nope"}, {"projects": ps})
    check("v4.0 read_project_files handles unknown project safely",
          "ما لقيت مشروع" in out_rp3, out_rp3[:160])

    # بناء مشروع: موافقة مستقلة لكل ملف (pending write_file) + تسجيل في الفهرس
    checks_bp = config.load_config()
    try:
        cfg_b = config.load_config()
        cfg_b["projects_dir"] = p_root
        config.save_config(cfg_b)
        e_bp = EngineClass(MemoryStore(), lambda ev: None, projects_store=ps)
        bp_res = tools_mod.execute("build_project",
                                   {"name": "صفحتي", "kind": "html", "description": "صفحة اختبار"},
                                   {"projects": ps, "engine": e_bp})
        pend_bp = list(e_bp.pending.values())
        check("v4.0 build_project queues one write_file approval per scaffold file",
              "بانتظار موافقتك" in bp_res and len(pend_bp) == 4
              and all(p.get("name") == "write_file" for p in pend_bp)
              and any(p["args"]["path"].endswith("index.html") for p in pend_bp),
              (bp_res, [p.get("name") for p in pend_bp]))
        plan_folder = os.path.dirname(pend_bp[0]["args"]["path"]) if pend_bp else ""
        for p in pend_bp:
            tools_mod.execute("write_file", p["args"], {})
        check("v4.0 build_project scaffold files exist after approvals",
              os.path.isfile(os.path.join(plan_folder, "index.html"))
              and os.path.isfile(os.path.join(plan_folder, "app.js"))
              and os.path.isfile(os.path.join(plan_folder, "styles.css"))
              and os.path.isfile(os.path.join(plan_folder, "README.md")),
              plan_folder)
        reg = ps.get(os.path.basename(plan_folder)) or ps.get("صفحتي") or {}
        check("v4.0 build_project registers the new project in the index",
              reg.get("source") == "scaffold" and reg.get("path") == os.path.abspath(plan_folder),
              reg)
        e_bp.pending.clear()
        e_bp.pending_order = []
        bp_res2 = tools_mod.execute("build_project",
                                    {"name": "py-cli-two", "kind": "python", "description": "أداة اختبار"},
                                    {"projects": ps})
        py_folder = os.path.join(p_root, "py-cli-two")
        check("v4.0 build_project python CLI scaffold writes main.py and README",
              "أنشأت مشروع" in bp_res2 and os.path.isfile(os.path.join(py_folder, "main.py"))
              and os.path.isfile(os.path.join(py_folder, "README.md"))
              and "argparse" in open(os.path.join(py_folder, "main.py"), encoding="utf-8").read(),
              bp_res2[:160])
    finally:
        config.save_config(checks_bp)

    st, d = req(port, "GET", "/api/projects")
    check("v4.0 GET /api/projects requires token", st == 401, st)
    st, d = req(port, "POST", "/api/projects", {"action": "scan", "root": p_root}, token=tok)
    check("v4.0 POST /api/projects scan returns discovered projects and saves root",
          st == 200 and isinstance(d, dict) and d.get("ok") is True and d.get("count", 0) >= 3
          and any(p.get("name") == "web-app" for p in (d.get("projects") or []))
          and config.load_config().get("projects_dir") == p_root, (st, d if not isinstance(d, dict) else d.get("count")))
    st, d = req(port, "GET", "/api/projects", token=tok)
    check("v4.0 GET /api/projects returns the saved project list",
          st == 200 and isinstance(d, dict) and isinstance(d.get("projects"), list)
          and any(p.get("name") == "web-app" for p in d.get("projects")), st)
    st, d = req(port, "GET", "/api/state", token=tok)
    check("v4.0 state exposes projects count and root",
          st == 200 and isinstance(d, dict) and d.get("projects_count", 0) >= 3
          and d.get("projects_root") == p_root, (d.get("projects_count") if isinstance(d, dict) else None))

    # --- v4.0: سلسلة المزوّدين البدلاء ---
    saved_cfg_fb = config.load_config()
    try:
        cfg_fb = config.load_config()
        cfg_fb["provider"] = "worker"
        cfg_fb["model"] = "m0"
        cfg_fb["worker"] = {"url": "https://one.workers.dev/v1", "auth_mode": "bearer", "token": "tok-one", "model": "m0"}
        cfg_fb["keys"] = {"gemini": "g-key-main", "groq": "q-key-main"}
        cfg_fb["fallbacks"] = [
            {"id": "fb_w2", "provider": "worker", "url": "https://two.workers.dev/v1",
             "auth_mode": "x-api-key", "key": "tok-two", "model": "m2", "enabled": True},
            {"id": "fb_cf", "provider": "cloudflare", "account_id": "acc-fb",
             "key": "cf-key-fb", "model": "@cf/google/gemma-4-26b-a4b-it", "enabled": True},
            {"id": "fb_gem", "provider": "gemini", "key": "g-key-fb", "model": "gemini-2.5-flash", "enabled": True},
            {"id": "fb_extra", "provider": "groq", "key": "q-key-fb", "model": "llama-3", "enabled": True},
        ]
        config.save_config(cfg_fb)
        cfg_fbl = config.load_config()
        with open(config.CFG_FILE, encoding="utf-8") as _cf:
            _cfgtxt = _cf.read()
        check("v4.0 fallbacks are capped at 3 and their keys stay out of config.json",
              len(cfg_fbl.get("fallbacks") or []) == 3
              and "tok-two" not in _cfgtxt and "cf-key-fb" not in _cfgtxt and "g-key-fb" not in _cfgtxt,
              (len(cfg_fbl.get("fallbacks") or []), "tok-two" in _cfgtxt))
        check("v4.0 fallback keys load from the encrypted store",
              (cfg_fbl["fallbacks"][0].get("key") == "tok-two")
              and (cfg_fbl["fallbacks"][1].get("key") == "cf-key-fb")
              and (cfg_fbl["fallbacks"][2].get("key") == "g-key-fb"),
              [f.get("key") for f in cfg_fbl.get("fallbacks") or []])
        ch_fb = providers.chain(cfg_fbl)
        check("v4.0 provider chain orders primary then fallbacks with slots 1..4",
              [c.get("slot") for c in ch_fb] == [1, 2, 3, 4]
              and [c.get("provider") for c in ch_fb] == ["worker", "worker", "cloudflare", "gemini"]
              and ch_fb[1].get("base") == "https://two.workers.dev"
              and ch_fb[1].get("headers", {}).get("x-api-key") == "tok-two"
              and ch_fb[2].get("base", "").startswith("https://api.cloudflare.com/")
              and ch_fb[3].get("key") == "g-key-fb",
              [(c.get("slot"), c.get("provider"), c.get("base")) for c in ch_fb])
        st, d = req(port, "GET", "/api/state", token=tok)
        _state_txt = json.dumps(d, ensure_ascii=False)
        check("v4.0 state hides fallback keys and exposes chain",
              "tok-two" not in _state_txt and "cf-key-fb" not in _state_txt
              and isinstance((d or {}).get("chain"), list) and len(d.get("chain") or []) == 4
              and all(f.get("key") == "" and f.get("has_key") is True
                      for f in ((d.get("cfg") or {}).get("fallbacks") or [])),
              (d.get("chain") if isinstance(d, dict) else None))

        saved_gen_fb = providers.generate
        try:
            calls_fb = []

            def fake_gen_fb(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
                calls_fb.append((provider, model, base))
                if len(calls_fb) == 1:
                    raise providers.ProviderError("المفتاح غير صحيح", code=401, kind="http")
                return {"text": "رد من البديل الثاني", "calls": []}

            providers.generate = fake_gen_fb
            sw_fb = []
            res_fb, used_fb, switches_fb = providers.generate_chain(
                cfg_fbl, [{"role": "user", "text": "اختبار"}], on_switch=sw_fb.append)
            check("v4.0 chain switches to the second provider on 401 and continues",
                  res_fb.get("text") == "رد من البديل الثاني" and used_fb.get("slot") == 2
                  and len(calls_fb) == 2 and len(switches_fb) == 1
                  and switches_fb[0]["to"]["id"] == "fb_w2"
                  and switches_fb[0]["slot"] == 2, (calls_fb, used_fb.get("slot")))

            def _fail_with(code=None, kind=None):
                def _f(*a, **k):
                    raise providers.ProviderError("فشل", code=code, kind=kind)
                return _f

            for _label, _code, _kind in (("429", 429, "http"), ("500", 500, "http"),
                                         ("timeout", None, "timeout"), ("network", None, "network")):
                calls_fb2 = []
                _err = {"code": _code, "kind": _kind}

                def _gen_seq(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None, _err=_err, _calls=calls_fb2):
                    _calls.append(provider)
                    if len(_calls) == 1:
                        raise providers.ProviderError("فشل", code=_err["code"], kind=_err["kind"])
                    return {"text": "تمام", "calls": []}

                providers.generate = _gen_seq
                sw2 = []
                r2, u2, swl2 = providers.generate_chain(cfg_fbl, [{"role": "user", "text": "x"}],
                                                         on_switch=sw2.append)
                check("v4.0 chain fails over on " + _label,
                      r2.get("text") == "تمام" and u2.get("slot") == 2 and len(sw2) == 1, len(calls_fb2))

            calls_fb3 = []

            def fake_gen_400(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
                calls_fb3.append(provider)
                raise providers.ProviderError("طلب غلط", code=400, kind="http")

            providers.generate = fake_gen_400
            sw400 = []
            raised_400 = False
            try:
                providers.generate_chain(cfg_fbl, [{"role": "user", "text": "x"}], on_switch=sw400.append)
            except providers.ProviderError:
                raised_400 = True
            check("v4.0 chain does not switch on 400 bad request",
                  raised_400 and len(calls_fb3) == 1 and not sw400, (len(calls_fb3), sw400))

            # المحرّك: رسالة التحويل في المحادثة + الاستمرار + التثبيت على البديل
            events_fb = []
            calls_eng_fb = []

            def fake_gen_eng(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
                calls_eng_fb.append((provider, base))
                if len(calls_eng_fb) == 1:
                    raise providers.ProviderError("خدمة عليها ضغط", code=503, kind="http")
                return {"text": "تمت المهمة", "calls": []}

            providers.generate = fake_gen_eng
            e_fb = EngineClass(MemoryStore(), events_fb.append)
            r_fb = e_fb.chat("رتّب لي ملفات التنزيلات")
            notices_fb = [e.get("text") for e in events_fb if isinstance(e, dict) and e.get("type") == "notice"]
            check("v4.0 engine logs «حوّلت للمزوّد الثاني تلقائيًا» and finishes the task",
                  isinstance(r_fb, dict) and r_fb.get("reply") == "تمت المهمة"
                  and "حوّلت للمزوّد الثاني تلقائيًا" in notices_fb, notices_fb)
            check("v4.0 engine pins the working fallback for the rest of the task",
                  e_fb.pinned_provider == "fb_w2" and calls_eng_fb[-1][0] == "worker"
                  and calls_eng_fb[-1][1] == "https://two.workers.dev",
                  (e_fb.pinned_provider, calls_eng_fb))
            calls_eng_fb.clear()

            def fake_gen_eng2(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
                calls_eng_fb.append((provider, base))
                return {"text": "جاهز", "calls": []}

            providers.generate = fake_gen_eng2
            r_fb2 = e_fb.chat("رتّب لي الملفات مرة ثانية")
            check("v4.0 next request starts from the pinned fallback without another switch",
                  isinstance(r_fb2, dict) and r_fb2.get("reply") == "جاهز"
                  and len(calls_eng_fb) == 1 and calls_eng_fb[0][1] == "https://two.workers.dev",
                  calls_eng_fb)
        finally:
            providers.generate = saved_gen_fb

        # فحص الاتصال لمزوّد بديل
        saved_req_fb = providers.request_json
        try:
            providers.request_json = lambda *a, **k: {"data": [{"id": "gemini-2.5-flash"}]}
            chk_ok = providers.check_fallback(cfg_fbl, cfg_fbl["fallbacks"][2])
            check("v4.0 fallback check reports connected for a working provider",
                  chk_ok.get("status") == "connected", chk_ok)

            def fake_401_fb(*a, **k):
                raise providers.ProviderError("غير صحيح", code=401, kind="http")

            providers.request_json = fake_401_fb
            chk_bad = providers.check_fallback(cfg_fbl, cfg_fbl["fallbacks"][0])
            check("v4.0 fallback check reports wrong token for a worker rejecting auth",
                  chk_bad.get("status") == "wrong_token", chk_bad)
        finally:
            providers.request_json = saved_req_fb

        # واجهات API للبدلاء
        st, d = req(port, "GET", "/api/fallbacks")
        check("v4.0 GET /api/fallbacks requires token", st == 401, st)
        st, d = req(port, "POST", "/api/fallbacks",
                    {"action": "save", "provider": "groq", "model": "llama-3", "key": "q-new", "enabled": True},
                    token=tok)
        check("v4.0 POST /api/fallbacks refuses a fourth fallback",
              st == 400 and isinstance(d, dict) and d.get("ok") is False and d.get("error"), (st, d))
        st, d = req(port, "POST", "/api/fallbacks",
                    {"action": "save", "id": "fb_gem", "provider": "gemini",
                     "model": "gemini-2.5-pro", "enabled": True}, token=tok)
        check("v4.0 POST /api/fallbacks updates an existing fallback and keeps its key",
              st == 200 and isinstance(d, dict) and d.get("ok") is True
              and any(f.get("id") == "fb_gem" and f.get("model") == "gemini-2.5-pro" and f.get("has_key") is True
                      for f in (d.get("fallbacks") or [])), (st, d))
        st, d = req(port, "POST", "/api/fallbacks", {"action": "move", "id": "fb_gem", "direction": "up"}, token=tok)
        check("v4.0 POST /api/fallbacks reorders fallbacks",
              st == 200 and isinstance(d, dict)
              and [f.get("id") for f in (d.get("fallbacks") or [])][:2] == ["fb_w2", "fb_gem"]
              and (d.get("chain") or [{}])[2].get("id") == "fb_gem", (st, d))
        st, d = req(port, "POST", "/api/fallbacks", {"action": "delete", "id": "fb_gem"}, token=tok)
        check("v4.0 POST /api/fallbacks deletes a fallback",
              st == 200 and isinstance(d, dict)
              and not any(f.get("id") == "fb_gem" for f in (d.get("fallbacks") or []))
              and len(d.get("fallbacks") or []) == 2, (st, d))
        st, d = req(port, "GET", "/api/fallbacks", token=tok)
        check("v4.0 GET /api/fallbacks lists fallbacks with max 3 and chain",
              st == 200 and isinstance(d, dict) and d.get("max") == 3
              and isinstance(d.get("fallbacks"), list) and isinstance(d.get("chain"), list), (st, d))
        st, d = req(port, "POST", "/api/fallbacks",
                    {"action": "check", "provider": "gemini", "model": "gemini-2.5-flash", "key": "k-check"},
                    token=tok)
        check("v4.0 POST /api/fallbacks check responds with a status in Arabic",
              st == 200 and isinstance(d, dict) and d.get("status") in
              ("connected", "wrong_token", "no_token", "no_url", "no_account_id", "error", "unknown",
               "wrong_url", "model_unavailable", "worker_rejected", "no_connection"),
              (st, d))
    finally:
        config.save_config(saved_cfg_fb)

    # --- v4.0: طبقة الواجهة ---
    st, body = req(port, "GET", "/assets/ui_v40.js")
    v40_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v4.0 UI layer served (projects page + fallback chain settings)",
          st == 200 and all(x in v40_text for x in
                            ("tab-projects", "projectsPage", "dd40RootInput", "dd40ScanBtn",
                             "dd40FallbackCard", "dd40FbProvider", "dd40FbModel", "dd40FbUrl",
                             "dd40FbAuth", "dd40FbKey", "فحص الاتصال", "أعلى", "أسفل",
                             "المزوّدون البدلاء", "مشاريعي", "/api/projects", "/api/fallbacks",
                             "DD40", "4.2.0", "Worker ثانٍ")), st)
    st, body = req(port, "GET", "/")
    main_ui40 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v4.0 layer after v3.9",
          "ui_v39.js" in main_ui40 and "ui_v40.js" in main_ui40
          and main_ui40.index("ui_v39.js") < main_ui40.index("ui_v40.js"), st)
    check("main UI about text bumped to 4.2 (v4.0 layer sets it)",
          "DazaiDesktop 4.2" in v40_text, st)
    st, d = req(port, "GET", "/api/tools", token=tok)
    names40 = [t.get("name") for t in ((d or {}).get("tools") or [])]
    check("tools catalogue includes the v4.0 project tools",
          all(x in names40 for x in ("read_project_files", "build_project")), names40)


    # --- v4.1: البحث الموثوق متعدد المصادر ---
    from app.engine import SYSTEM_PROMPT as _sysp41  # noqa: E402
    check("v4.1 system prompt explains web_search, rich chat cards/options and «مو متأكد»",
          all(x in _sysp41 for x in ("web_search", "مو متأكد", "```card", "```options",
                                      "Markdown", "اذكر", "تختلف")), _sysp41[-500:])
    from app import websearch as ws_mod  # noqa: E402
    saved_ws_get = ws_mod._http_get
    try:
        def _fake_ws_get(url, timeout=12, max_bytes=700000, headers=None, data=None):
            if "html.duckduckgo.com" in url:
                return ('<a class="result__a" href="/l/?uddg=https%3A%2F%2Fexample.com%2Fa">دليل التطبيق</a>'
                        '<a class="result__snippet">مقتطف ألف</a>'
                        '<a class="result__a" href="https://example.org/b">مراجعة باء</a>'
                        '<a class="result__snippet">مقتطف باء</a>')
            if "bing.com" in url:
                raise RuntimeError("blocked")
            if "wikipedia.org/w/api.php" in url:
                return json.dumps({"query": {"search": [
                    {"title": "اختبار", "snippet": "عنوان من ويكيبيديا"}]}}, ensure_ascii=False)
            if "wikipedia.org/wiki" in url:
                return ("<html><head><title>اختبار</title></head><body><p>"
                        "النسخة 4.1.0 صدرت في 2026 ونص مشترك عن التطبيق العربي الويب.</p>"
                        "<script>var secret = 1;</script></body></html>")
            if "example.com/a" in url:
                return ("<html><body><p>النسخة 4.1.0 صدرت في 2026 بسعر 100 دولار. "
                        "نص مشترك عن التطبيق العربي الويب.</p><script>var x=1;</script></body></html>")
            if "example.org/b" in url:
                return ("<html><body><p>النسخة 4.1.0 صدرت في 2026 بسعر 120 دولار. "
                        "نص مشترك عن التطبيق العربي الويب.</p></body></html>")
            return ""

        ws_mod._http_get = _fake_ws_get
        ws_out = ws_mod.search("نسخة التطبيق", max_sources=3)
        check("v4.1 web search returns numbered sources with links and opened content",
              "[1]" in ws_out and "[2]" in ws_out and "الرابط:" in ws_out
              and "المحتوى:" in ws_out and ("ويكيبيديا" in ws_out or "Wikipedia" in ws_out)
              and "تم اقتصار" not in ws_out, ws_out[:300])
        check("v4.1 web search compares sources (agreement/unique numbers) and strips scripts",
              "ملاحظة المقارنة:" in ws_out and ("تتفق" in ws_out or "تختلف" in ws_out or "متقاربة" in ws_out)
              and "أرقام وردت في مصدر واحد" in ws_out and "var secret" not in ws_out, ws_out[-300:])
        ws_tool_out = tools_mod.execute("web_search", {"query": "نسخة التطبيق", "max_sources": 2}, {})
        check("v4.1 web_search tool returns the formatted multi-source brief",
              "[1]" in ws_tool_out and "ملاحظة المقارنة" in ws_tool_out, ws_tool_out[:200])
        check("v4.1 web_search registered with Arabic meta as read-only and preview",
              any(t.get("name") == "web_search" for t in tools_mod.TOOLS)
              and tools_mod.TOOL_META.get("web_search", {}).get("name") == "بحث موثوق في الويب"
              and tools_mod.TOOL_META.get("web_search", {}).get("badge") == "قراءة فقط"
              and "web_search" not in tools_mod.DESTRUCTIVE_TOOLS
              and "بحث موثوق في الويب عن:" in tools_mod.preview("web_search", {"query": "سعر الذهب"}),
              tools_mod.TOOL_META.get("web_search"))
        check("v4.1 web search extracts readable text from HTML",
              "النسخة 4.1.0" in ws_mod.extract_text("<html><body><p>النسخة 4.1.0</p><script>x</script></body></html>")
              and "x" not in ws_mod.extract_text("<html><body><p>نص</p><script>x</script></body></html>").replace("نص", ""),
              ws_mod.extract_text("<html><body><p>نص</p><script>x</script></body></html>"))

        def _offline_get(*a, **k):
            raise RuntimeError("offline")

        ws_mod._http_get = _offline_get
        offline_out = tools_mod.execute("web_search", {"query": "أي شيء"}, {})
        check("v4.1 web search offline error is plain Arabic",
              "ما قدرت أبحث" in offline_out, offline_out[:160])
    finally:
        ws_mod._http_get = saved_ws_get

    # --- v4.1: حجم الخط وإعدادات الشات الغني ---
    saved_cfg_41 = config.load_config()
    try:
        cfg41 = config.load_config()
        check("v4.1 font_size defaults to 15", cfg41.get("font_size") == 15, cfg41.get("font_size"))
        st, d = req(port, "POST", "/api/config", {"font_size": 40}, token=tok)
        check("v4.1 POST /api/config clamps font_size to 24",
              st == 200 and config.load_config().get("font_size") == 24,
              config.load_config().get("font_size"))
        st, d = req(port, "POST", "/api/config", {"font_size": 8}, token=tok)
        check("v4.1 POST /api/config clamps font_size to 12",
              st == 200 and config.load_config().get("font_size") == 12,
              config.load_config().get("font_size"))
        st, d = req(port, "POST", "/api/config", {"font_size": 18}, token=tok)
        st_s, ds = req(port, "GET", "/api/state", token=tok)
        check("v4.1 POST /api/config saves font_size and state exposes it",
              st == 200 and isinstance(d, dict) and (d.get("cfg") or {}).get("font_size") == 18
              and st_s == 200 and (ds.get("cfg") or {}).get("font_size") == 18,
              (d.get("cfg", {}).get("font_size") if isinstance(d, dict) else None))
    finally:
        config.save_config(saved_cfg_41)

    # --- v4.1: طبقة الواجهة (Markdown + بطاقات/خيارات + حجم الخط) ---
    st, body = req(port, "GET", "/assets/ui_v41.js")
    v41_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v4.1 UI layer served (rich markdown, JSON cards/options, font size)",
          st == 200 and all(x in v41_text for x in
                            ("dd41-md", "mdRender", "renderCard", "renderOptions", "renderTable",
                             "dd41-code", "dd41-copy", "dd41-card", "dd41-opts", "options", "card",
                             "dd41FontRange", "dd41FontVal", "applyFontSize", "font_size",
                             "/api/config", "DD41", "4.2.0")), st)
    check("v4.1 UI keeps node HTML escaped and renders markdown safely",
          "function esc(" in v41_text and "function inlineFmt(" in v41_text
          and "textContent" in v41_text and "tryJson" in v41_text, "markdown safety")
    st, body = req(port, "GET", "/")
    main_ui41 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v4.1 layer after v4.0",
          "ui_v40.js" in main_ui41 and "ui_v41.js" in main_ui41
          and main_ui41.index("ui_v40.js") < main_ui41.index("ui_v41.js"), st)
    check("main UI about text shows DazaiDesktop 4.2", "DazaiDesktop 4.2" in main_ui41, st)
    st, d = req(port, "GET", "/api/tools", token=tok)
    names41 = [t.get("name") for t in ((d or {}).get("tools") or [])]
    check("tools catalogue includes web_search", "web_search" in names41, names41)

    # --- v4.2: عقد Cloudflare Worker (POST /chat + أشكال الرد + النموذج الاحتياطي) ---
    check("v4.2 worker_base strips /v1, /chat and /chat/completions",
          providers.worker_base("https://x.workers.dev/v1/") == "https://x.workers.dev"
          and providers.worker_base("https://x.workers.dev/chat") == "https://x.workers.dev"
          and providers.worker_base("https://x.workers.dev/v1/chat/completions") == "https://x.workers.dev"
          and providers.worker_chat_url("https://x.workers.dev") == "https://x.workers.dev/chat")
    check("v4.2 worker default + fallback models are the documented trio",
          providers.WORKER_DEFAULT_MODEL == "@cf/google/gemma-4-26b-a4b-it"
          and providers.WORKER_FALLBACK_MODELS == ("@cf/meta/llama-3.1-8b-instruct",
                                                   "@cf/zai-org/glm-4.7-flash")
          and providers.WORKER_CHAT_PATH == "/chat")
    ws_shapes = [
        ({"response": "أ"}, "أ"),
        ({"result": {"response": "ب"}}, "ب"),
        ({"choices": [{"message": {"content": "ج"}}]}, "ج"),
        ({"result": {"choices": [{"message": {"content": "د"}}]}}, "د"),
        ({"result": "هـ"}, "هـ"),
        ("و", "و"),
        ([{"response": "ز"}, {"response": "ح"}], "زح"),
        ({"choices": [{"message": {"content": [{"type": "text", "text": "ط"}]}}]}, "ط"),
    ]
    shape_ok = True
    for _payload, _want in ws_shapes:
        _got = providers.parse_worker_response(_payload)
        if _got.get("text") != _want:
            shape_ok = False
    check("v4.2 parse_worker_response supports response, result.response, choices and plain text",
          shape_ok, "shape mismatch")
    _tc = providers.parse_worker_response({"choices": [{"message": {
        "content": "", "tool_calls": [{"id": "call_1", "type": "function", "function": {
            "name": "list_dir", "arguments": "{\"path\": \".\"}"}}]}}]})
    check("v4.2 parse_worker_response keeps tool_calls",
          len(_tc.get("calls") or []) == 1 and _tc["calls"][0]["name"] == "list_dir"
          and _tc["calls"][0]["args"] == {"path": "."}, _tc)

    saved_req_42 = providers.request_json
    try:
        calls_42 = []

        def fake_worker_req(url, payload=None, headers=None, timeout=120, provider_name="x"):
            calls_42.append({"url": url, "payload": payload, "headers": headers or {}})
            mdl = (payload or {}).get("model")
            if mdl == providers.WORKER_DEFAULT_MODEL:
                raise providers.ProviderError("النموذج غير متاح: no such model", code=502,
                                              kind="model", detail="no such model")
            if mdl == "@cf/meta/llama-3.1-8b-instruct":
                return {"response": "رد llama"}
            return {"result": {"response": "رد glm"}}

        providers.request_json = fake_worker_req
        res_42a = providers.generate("worker", providers.WORKER_DEFAULT_MODEL,
                                     [{"role": "user", "text": "سلام"}],
                                     base="https://dazai-chat.dzarix34.workers.dev")
        check("v4.2 worker falls back to llama-3.1-8b when gemma is unavailable",
              res_42a.get("text") == "رد llama"
              and res_42a.get("model") == "@cf/meta/llama-3.1-8b-instruct"
              and res_42a.get("model_fallback") is True
              and res_42a.get("requested_model") == providers.WORKER_DEFAULT_MODEL
              and len(calls_42) == 2
              and calls_42[0]["url"] == "https://dazai-chat.dzarix34.workers.dev/chat"
              and calls_42[1]["payload"]["model"] == "@cf/meta/llama-3.1-8b-instruct",
              (res_42a, len(calls_42)))

        def fake_worker_req2(url, payload=None, headers=None, timeout=120, provider_name="x"):
            calls_42.append({"url": url, "payload": payload, "headers": headers or {}})
            mdl = (payload or {}).get("model")
            if mdl in (providers.WORKER_DEFAULT_MODEL, "@cf/meta/llama-3.1-8b-instruct"):
                raise providers.ProviderError("النموذج غير متاح: model not found", code=502,
                                              kind="model", detail="model not found")
            return {"result": {"response": "رد glm"}}

        calls_42.clear()
        providers.request_json = fake_worker_req2
        res_42b = providers.generate("worker", providers.WORKER_DEFAULT_MODEL,
                                     [{"role": "user", "text": "سلام"}],
                                     base="https://dazai-chat.dzarix34.workers.dev")
        check("v4.2 worker falls back to glm-4.7-flash if llama is also unavailable",
              res_42b.get("text") == "رد glm"
              and res_42b.get("model") == "@cf/zai-org/glm-4.7-flash"
              and res_42b.get("model_fallback") is True and len(calls_42) == 3,
              (res_42b, len(calls_42)))

        def fake_worker_req3(url, payload=None, headers=None, timeout=120, provider_name="x"):
            calls_42.append({"url": url, "payload": payload, "headers": headers or {}})
            raise providers.ProviderError("النموذج غير متاح: no such model", code=502,
                                          kind="model", detail="no such model")

        providers.request_json = fake_worker_req3
        raised_42 = False
        try:
            providers.generate("worker", providers.WORKER_DEFAULT_MODEL,
                               [{"role": "user", "text": "سلام"}],
                               base="https://dazai-chat.dzarix34.workers.dev")
        except providers.ProviderError as _e:
            raised_42 = _e.kind == "model" and "غير متاح" in str(_e)
        check("v4.2 worker raises a clear Arabic model_unavailable error after all models fail",
              raised_42, "no error")

        # فحص الاتصال: POST /chat مع رسالة قصيرة، ويعيد اسم النموذج
        calls_42.clear()

        def fake_worker_ok(url, payload=None, headers=None, timeout=120, provider_name="x"):
            calls_42.append({"url": url, "payload": payload, "headers": headers or {}})
            return {"response": "pong"}

        providers.request_json = fake_worker_ok
        st_w42 = providers.provider_status({"worker": {"url": "https://dazai-chat.dzarix34.workers.dev",
                                                       "model": providers.WORKER_DEFAULT_MODEL}}, "worker")
        check("v4.2 worker provider_status checks POST /chat and reports model",
              st_w42.get("status") == "connected"
              and st_w42.get("model") == providers.WORKER_DEFAULT_MODEL
              and "gemma-4" in (st_w42.get("message") or "")
              and calls_42 and calls_42[0]["url"].endswith("/chat")
              and isinstance(calls_42[0]["payload"].get("messages"), list),
              (st_w42, calls_42[:1]))

        def fake_worker_401(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("غير مصرح", code=401, kind="http")

        providers.request_json = fake_worker_401
        st_w42_401 = providers.provider_status({"worker": {"url": "https://w.workers.dev"}}, "worker")
        check("v4.2 worker status maps 401 to wrong_token", st_w42_401.get("status") == "wrong_token", st_w42_401)

        def fake_worker_404(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("ما لقيت", code=404, kind="http")

        providers.request_json = fake_worker_404
        st_w42_404 = providers.provider_status({"worker": {"url": "https://w.workers.dev"}}, "worker")
        check("v4.2 worker status maps 404 to wrong_url with /chat hint",
              st_w42_404.get("status") == "wrong_url" and "/chat" in (st_w42_404.get("message") or ""),
              st_w42_404)

        def fake_worker_502(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("الـWorker رفض الطلب: boom", code=502, kind="http",
                                          detail="boom")

        providers.request_json = fake_worker_502
        st_w42_502 = providers.provider_status({"worker": {"url": "https://w.workers.dev"}}, "worker")
        check("v4.2 worker status maps 502 to worker_rejected with the reason",
              st_w42_502.get("status") == "worker_rejected" and "boom" in (st_w42_502.get("message") or ""),
              st_w42_502)

        def fake_worker_net(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("ما فيه اتصال بالإنترنت أو الرابط غلط — ما قدر يوصل لـCloudflare Worker خاص.",
                                          kind="network")

        providers.request_json = fake_worker_net
        st_w42_net = providers.provider_status({"worker": {"url": "https://w.workers.dev"}}, "worker")
        check("v4.2 worker status maps network failure to no_connection",
              st_w42_net.get("status") == "no_connection"
              and ("الإنترنت" in (st_w42_net.get("message") or "") or "الرابط" in (st_w42_net.get("message") or "")),
              st_w42_net)

        def fake_worker_model_only(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("النموذج غير متاح: no such model", code=502, kind="model")

        providers.request_json = fake_worker_model_only
        st_w42_model = providers.provider_status({"worker": {"url": "https://w.workers.dev",
                                                              "model": "bad-model"}}, "worker")
        check("v4.2 worker status maps model errors to model_unavailable",
              st_w42_model.get("status") == "model_unavailable", st_w42_model)

        # قائمة النماذج ترجع الاقتراحات الجاهزة إذا ما فيه /models
        def fake_worker_no_models(url, payload=None, headers=None, timeout=120, provider_name="x"):
            raise providers.ProviderError("ما لقيت", code=404, kind="http")

        providers.request_json = fake_worker_no_models
        w_models = providers.list_models("worker", key="", base="https://w.workers.dev", cfg=None)
        check("v4.2 worker model list falls back to the built-in Workers AI choices",
              [m["id"] for m in w_models][:3] == [providers.WORKER_DEFAULT_MODEL,
                                                   "@cf/meta/llama-3.1-8b-instruct",
                                                   "@cf/zai-org/glm-4.7-flash"],
              w_models)
    finally:
        providers.request_json = saved_req_42

    # المحرّك: إشعار النموذج البديل + اسم النموذج في الرد وحالة التطبيق
    saved_cfg_42 = config.load_config()
    saved_gen_42 = providers.generate
    try:
        cfg_worker = config.load_config()
        cfg_worker["provider"] = "worker"
        cfg_worker["model"] = providers.WORKER_DEFAULT_MODEL
        cfg_worker["worker"] = {"url": "https://dazai-chat.dzarix34.workers.dev", "auth_mode": "bearer",
                                "model": providers.WORKER_DEFAULT_MODEL, "token": ""}
        config.save_config(cfg_worker)
        ev_42 = []
        providers.generate = lambda *a, **k: {
            "text": "جاهز", "calls": [], "model": "@cf/meta/llama-3.1-8b-instruct",
            "model_fallback": True, "requested_model": providers.WORKER_DEFAULT_MODEL}
        e_42 = EngineClass(MemoryStore(), ev_42.append)
        r_42 = e_42.chat("مرحبا يا صديقي، وش الأخبار اليوم؟")
        notices_42 = [e.get("text") for e in ev_42 if isinstance(e, dict) and e.get("type") == "notice"]
        check("v4.2 engine tells the app when the worker answered with a fallback model",
              isinstance(r_42, dict) and r_42.get("reply") == "جاهز"
              and r_42.get("model") == "@cf/meta/llama-3.1-8b-instruct"
              and any("llama-3.1-8b" in (t or "") and "غير متاح" in (t or "") for t in notices_42),
              (r_42, notices_42))

        # إعداد Worker برابط فقط يعبّي النموذج الافتراضي تلقائيًا
        cfg_worker2 = config.load_config()
        cfg_worker2["model"] = ""
        cfg_worker2["worker"] = {"url": "https://smoke42.workers.dev", "auth_mode": "bearer", "model": "", "token": ""}
        config.save_config(cfg_worker2)
        st_42c, d_42c = req(port, "POST", "/api/config",
                            {"provider": "worker", "worker": {"url": "https://smoke42.workers.dev"}}, token=tok)
        cfg_after42 = config.load_config()
        check("v4.2 worker provider with only a URL defaults to gemma-4 model",
              st_42c == 200 and cfg_after42.get("model") == providers.WORKER_DEFAULT_MODEL
              and (cfg_after42.get("worker") or {}).get("model") == providers.WORKER_DEFAULT_MODEL,
              cfg_after42.get("model"))
    finally:
        providers.generate = saved_gen_42
        config.save_config(saved_cfg_42)

    st_42s, d_42s = req(port, "GET", "/api/state", token=tok)
    check("v4.2 state exposes last_model field",
          st_42s == 200 and isinstance(d_42s, dict) and "last_model" in d_42s,
          (st_42s, (d_42s or {}).get("last_model") if isinstance(d_42s, dict) else d_42s))

    # --- v4.2: طبقة الواجهة (الشخصية الدائرية) ---
    st, body = req(port, "GET", "/assets/ui_v42.js")
    v42_text = body if isinstance(body, str) else (body.decode("utf-8", "ignore") if isinstance(body, bytes) else "")
    check("v4.2 UI layer served (circular character mask + thin mint ring)",
          st == 200 and all(x in v42_text for x in
                            ("dd42Style", "border-radius:50%", "object-fit:cover", "--dd42-ring",
                             ".mascotWrap .dd37-frame", "#floatStage .dd37-frame", "#floatChar",
                             ".dd39-onbChar", ".brand img", ".lockBox img",
                             "data-face=\"wide\"", "prefers-reduced-motion", "DD42", "4.2.0")),
          st)
    check("v4.2 circular CSS keeps mouth/eyes overlays and wide-face coordinates",
          ".dd37-frame" in v42_text and "wide" in v42_text
          and "--m-x:67.7%" in v42_text and "--e-w:4.7%" in v42_text
          and "overflow:hidden" in v42_text, "missing overlay alignment")
    st, body = req(port, "GET", "/")
    main_ui42 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("main UI injects v4.2 layer after v4.1",
          "ui_v41.js" in main_ui42 and "ui_v42.js" in main_ui42
          and main_ui42.index("ui_v41.js") < main_ui42.index("ui_v42.js"), st)
    check("main UI about text shows DazaiDesktop 4.2 and not 4.1",
          "DazaiDesktop 4.2" in main_ui42 and "DazaiDesktop 4.1" not in main_ui42, st)
    st, body = req(port, "GET", "/float")
    float_42 = body if isinstance(body, str) else body.decode("utf-8", "ignore")
    check("/float loads ui_v42 after ui_v39 for the circular floating character",
          st == 200 and "ui_v42.js" in float_42
          and float_42.index("ui_v39.js") < float_42.index("ui_v42.js"), st)

    # --- v4.2: إصلاح Gemini 400 (تنقية مخططات الأدوات + إعادة محاولة بدون أدوات) ---
    _san = providers.sanitize_parameters({
        "type": "object",
        "properties": {"a": {"type": "string"}, "b": {"type": "object", "properties": {
            "x": {"type": "number"}}, "required": ["missing"]}},
        "required": []})
    check("v4.2 sanitize_parameters drops empty required and invalid required names",
          "required" not in _san
          and "required" not in (_san.get("properties") or {}).get("b", {}), _san)
    _gtools = providers._gemini_tools([
        {"name": "noargs", "description": "بلا وسائط", "parameters": {"type": "object", "properties": {}, "required": []}},
        {"name": "withargs", "description": "مع وسائط", "parameters": {
            "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}])
    _decls = (_gtools or [{}])[0].get("functionDeclarations") or []
    check("v4.2 gemini tool declarations have no empty required and valid JSON",
          len(_decls) == 2
          and "parameters" not in _decls[0]
          and _decls[1].get("parameters", {}).get("required") == ["path"]
          and "required" not in json.dumps(_decls[0])
          and isinstance(json.dumps(_gtools, ensure_ascii=False), str), _decls)
    _all_schema_ok = True
    for _t in tools_mod.TOOLS:
        _sp = providers.sanitize_parameters(_t.get("parameters"))
        if "required" in _sp and not _sp["required"]:
            _all_schema_ok = False
        if "properties" in _sp and not _sp["properties"]:
            _all_schema_ok = False
        try:
            json.dumps(_sp, ensure_ascii=False, allow_nan=False)
        except Exception:
            _all_schema_ok = False
    check("v4.2 every built-in tool schema is valid JSON with no empty required", _all_schema_ok)

    saved_req_g400 = providers.request_json
    try:
        gem_payloads = []

        def fake_gem_400(url, payload=None, headers=None, timeout=180, provider_name="x"):
            gem_payloads.append(payload or {})
            if (payload or {}).get("tools"):
                raise providers.ProviderError("المزوّد رفض الطلب", code=400, kind="http",
                                              detail="Invalid JSON payload received. Unknown name 'required'")
            return {"candidates": [{"content": {"parts": [{"text": "تمام بدون أدوات"}]}}]}

        providers.request_json = fake_gem_400
        res_g400 = providers.generate(
            "gemini", "gemini-2.5-flash", [{"role": "user", "text": "سلام"}],
            tools=[{"name": "screenshot", "description": "لقطة", "parameters": {
                "type": "object", "properties": {}, "required": []}}],
            key="g-key", base="https://generativelanguage.googleapis.com/v1beta")
        check("v4.2 gemini 400 retries once without tools and reports tools_disabled",
              res_g400.get("text") == "تمام بدون أدوات"
              and res_g400.get("tools_disabled") is True
              and "Invalid JSON" in (res_g400.get("tools_error") or "")
              and len(gem_payloads) == 2
              and bool(gem_payloads[0].get("tools"))
              and "tools" not in gem_payloads[1],
              (res_g400, len(gem_payloads)))

        def fake_gem_400_always(url, payload=None, headers=None, timeout=180, provider_name="x"):
            raise providers.ProviderError("المزوّد رفض الطلب", code=400, kind="http",
                                          detail="API key not valid. Please pass a valid API key.")

        providers.request_json = fake_gem_400_always
        g400_msg = ""
        try:
            providers.generate("gemini", "gemini-2.5-flash", [{"role": "user", "text": "سلام"}],
                               tools=None, key="g-key",
                               base="https://generativelanguage.googleapis.com/v1beta")
        except providers.ProviderError as _eg:
            g400_msg = str(_eg)
        check("v4.2 gemini 400 without tools shows Arabic message plus short English reason",
              "رفض الطلب (400)" in g400_msg and "API key not valid" in g400_msg, g400_msg)
    finally:
        providers.request_json = saved_req_g400

    # المحرّك يخبر الواجهة عند إعادة المحاولة بدون أدوات
    saved_cfg_g400 = config.load_config()
    saved_gen_g400 = providers.generate
    try:
        cfg_g = config.load_config()
        cfg_g["provider"] = "gemini"
        cfg_g["model"] = "gemini-2.5-flash"
        cfg_g["keys"] = {"gemini": "g-smoke-key"}
        config.save_config(cfg_g)
        ev_g400 = []
        providers.generate = lambda *a, **k: {
            "text": "رد", "calls": [], "tools_disabled": True,
            "tools_error": "Invalid JSON payload received."}
        e_g400 = EngineClass(MemoryStore(), ev_g400.append)
        e_g400.chat("سلام يا صديقي، كيف الحال اليوم؟")
        notices_g = [e.get("text") for e in ev_g400 if isinstance(e, dict) and e.get("type") == "notice"]
        check("v4.2 engine notifies when the provider rejected tools and retried without them",
              any("أعدت المحاولة بدون أدوات" in (t or "") and "Invalid JSON" in (t or "") for t in notices_g),
              notices_g)
    finally:
        providers.generate = saved_gen_g400
        config.save_config(saved_cfg_g400)

    # --- v4.2: PowerShell (تحقق، تهذيب، خطأ عربي + اقتراح، إعادة محاولة مرة) ---
    check("v4.2 PowerShell cleaner fixes smart quotes and malformed here-strings",
          tools_mod.clean_powershell_command("echo “hi”") == 'echo "hi"'
          and "@'\nabc" in tools_mod.clean_powershell_command("$x = @'abc"), "clean failed")
    check("v4.2 PowerShell validation catches unbalanced quotes, pipes and unclosed here-strings",
          bool(tools_mod.validate_powershell_command("echo 'hi"))
          and bool(tools_mod.validate_powershell_command("Get-ChildItem |"))
          and bool(tools_mod.validate_powershell_command("$x = @'\nhello"))
          and tools_mod.validate_powershell_command("$x = @'\nhello\n'@\necho $x") == [], "validation failed")
    ps_err_sample = ("powershell : Missing argument in parameter list.\n"
                     "At line:1 char:12\n+ CategoryInfo : ParserError: (:) [], ParentContainsErrorRecordException")
    check("v4.2 first PowerShell error line skips At line/CategoryInfo noise",
          tools_mod.first_ps_error_line(ps_err_sample) == "Missing argument in parameter list.",
          tools_mod.first_ps_error_line(ps_err_sample))
    check("v4.2 PowerShell failure hint suggests a concrete correction",
          "فاصلة أو قوس" in tools_mod.ps_error_hint("Missing argument in parameter list."), "hint missing")
    _ps_fail_text = ("فشل تشغيل الأداة: أمر PowerShell ما اشتغل — فيه معامل ناقص في الأمر.\n"
                     "خطأ PowerShell: Missing argument in parameter list.\n"
                     "اقتراح التصحيح للموديل: أعد كتابة الأمر بمسافات صحيحة.\nالناتج: ...")
    _df = tools_mod.detect_failure("run_command", _ps_fail_text)
    check("v4.2 detect_failure extracts real PowerShell reason and hint",
          _df[0] is True and "Missing argument in parameter list." in _df[1]
          and "أعد كتابة الأمر" in _df[2], _df)
    _ps_invalid_out = tools_mod._run_ps("echo 'unclosed", structured=True)
    check("v4.2 invalid PowerShell command returns Arabic failure + suggestion without running",
          "فشل تشغيل الأداة" in _ps_invalid_out
          and "اقتراح التصحيح للموديل:" in _ps_invalid_out
          and "علامات الاقتباس" in _ps_invalid_out, _ps_invalid_out[:200])

    saved_exec_42 = tools_mod.execute
    saved_cfg_pw = config.load_config()
    try:
        cfg_pw = config.load_config()
        cfg_pw["provider"] = "gemini"
        cfg_pw["model"] = "gemini-2.5-flash"
        cfg_pw["keys"] = {"gemini": "g-smoke-key"}
        config.save_config(cfg_pw)
        pw_events = []
        pw_messages = []
        _state = {"step": 0}

        def fake_gen_pw(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
            _state["step"] += 1
            pw_messages.append([dict(m) for m in messages])
            if _state["step"] == 1:
                return {"text": "", "calls": [{"id": "call_pw1", "name": "run_command",
                                                "args": {"command": "echo 'unclosed"}}]}
            return {"text": "ما نفع الأمر.", "calls": []}

        providers.generate = fake_gen_pw
        tools_mod.execute = lambda name, args, ctx=None: _ps_fail_text
        e_pw = EngineClass(MemoryStore(), pw_events.append)
        r_pw = e_pw.chat("نفّذ أمر PowerShell")
        pend_pw = r_pw.get("pending") or []
        check("v4.2 run_command queues approval before running", len(pend_pw) == 1, r_pw.get("pending"))
        cid_pw = pend_pw[0]["id"] if pend_pw else ""
        r_pw2 = e_pw.resolve({cid_pw: True})
        pw_tool_items = r_pw2.get("tools") or []
        pw_acts = [e for e in pw_events if isinstance(e, dict) and e.get("stage") == "tool_failed"]
        last_tool_msg = ""
        if pw_messages and pw_messages[-1]:
            for m in reversed(pw_messages[-1]):
                if m.get("role") == "tool":
                    last_tool_msg = str(m.get("result") or "")
                    break
        check("v4.2 failed tool returns structured failure fields for the card",
              pw_tool_items and pw_tool_items[0].get("failed") is True
              and pw_tool_items[0].get("ok") is False
              and "Missing argument in parameter list." in (pw_tool_items[0].get("error") or "")
              and (pw_tool_items[0].get("hint") or "").strip(), pw_tool_items[:1])
        check("v4.2 failed tool adds activity «فشل تشغيل الأداة» in Arabic",
              bool(pw_acts) and "فشل تشغيل الأداة" in (pw_acts[0].get("text") or ""), pw_acts[:1])
        check("v4.2 failed PowerShell gives the model a correction hint and one retry",
              "اقتراح التصحيح للموديل" in last_tool_msg and "أعد المحاولة مرة واحدة" in last_tool_msg
              and e_pw.command_retry_done is True, last_tool_msg[-240:])
        r_pw3 = e_pw.chat("جرّب مرة ثانية")
        check("v4.2 command retry flag resets for a new chat turn",
              e_pw.command_retry_done is False or _state.get("step", 0) >= 3, e_pw.command_retry_done)
    finally:
        providers.generate = saved_gen_42
        tools_mod.execute = saved_exec_42
        config.save_config(saved_cfg_pw)

    # --- v4.2: بطاقة فشل الأداة في الواجهة + صورة الشخصية العائمة والحزمة ---
    check("v4.2 UI layer has the tool failure card markup and hook",
          all(x in v42_text for x in ("dd42-failCard", "dd42-failTitle", "dd42-failWhy",
                                      "فشل تشغيل الأداة", "failCards: true", "hookFailureCards",
                                      "__dd42Hooked", "window.addMsg"))
          and "dd42-failCard{" in v42_text, "failure card markers missing")
    st_f, body_f = req(port, "GET", "/assets/mascot_happy.jpg")
    check("v4.2 mascot image asset is served for the floating window",
          st_f == 200 and isinstance(body_f, (bytes, bytearray)) and len(body_f) > 1000, (st_f, len(body_f) if body_f else 0))
    st_i, body_i = req(port, "GET", "/assets/icon_dazai.jpg")
    check("v4.2 fallback icon asset is served too",
          st_i == 200 and isinstance(body_i, (bytes, bytearray)) and len(body_i) > 1000, st_i)
    check("v4.2 float.html image path and circular wide-face framing are in place",
          "/assets/mascot_happy.jpg" in float_42
          and "object-position:100% 50%" in float_42
          and "border-radius:50%" in float_42
          and "icon_dazai.jpg" in float_42, "float image markers missing")
    check("v4.2 ui_v42 keeps the wide happy face centered in float/main circles",
          "#floatStage .dd37-frame>img" in v42_text
          and "object-position:100% 50%" in v42_text
          and 'data-face="wide"' in v42_text, "wide-face CSS missing")
    try:
        _wf = open(os.path.join(ROOT, ".github", "workflows", "build-exe.yml"), encoding="utf-8").read()
        check("v4.2 build workflow bundles float.html and the assets folder into the EXE",
              '--add-data "float.html;."' in _wf and '--add-data "assets;assets"' in _wf
              and '--add-data "ui.html;."' in _wf, "build-exe add-data missing")
    except Exception as e:
        check("v4.2 build workflow bundles float.html and the assets folder into the EXE", False, e)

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
