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
