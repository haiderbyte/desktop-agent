# -*- coding: utf-8 -*-
"""خادم HTTP المحلي: يقدّم الواجهة وواجهات API للتطبيق."""
import json
import os
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import local_models, monitor, providers, tools
from app import desktop
from app import memory as memory_mod
from app.browser import BROWSER
from app.clipboard import start_clipboard_watcher
from app.config import (ASSETS_DIR, CFG_DIR, UI_FILE, USER_HOME, asset_path, load_config,
                        save_config)
from app.engine import Engine
from app.memory import MemoryStore
from app.telegram_bot import TelegramBot

VERSION = "3.0.0"


class AppContext:
    def __init__(self):
        self.memory = MemoryStore()
        self.lock = threading.Lock()
        self.events = []
        self.event_id = 0
        self.engine = Engine(self.memory, self.emit)
        self.telegram = TelegramBot(self.engine, self.emit)
        cfg = load_config()
        self.locked = bool((cfg.get("vault") or {}).get("enabled"))

    def emit(self, ev):
        with self.lock:
            self.event_id += 1
            item = dict(ev)
            item["id"] = self.event_id
            self.events.append(item)
            self.events = self.events[-200:]

    def events_since(self, since):
        with self.lock:
            return [e for e in self.events if e.get("id", 0) > since]

    def start_background(self, http_port):
        def monitor_loop():
            import time
            while True:
                time.sleep(15)
                try:
                    cfg = load_config()
                    if cfg.get("monitor", True):
                        monitor.check_and_suggest(self.emit)
                except Exception:
                    pass

        threading.Thread(target=monitor_loop, daemon=True).start()

        def clip_cfg():
            cfg = load_config()
            return bool(cfg.get("clipboard_watch", True)) and not self.locked

        start_clipboard_watcher(self.emit, clip_cfg)
        cfg = load_config()
        tg = cfg.get("telegram") or {}
        if tg.get("enabled") and tg.get("token") and tg.get("chat_id"):
            self.telegram.start()

        def hotkey_cb(reason):
            self.engine.stop()
            self.emit({"type": "notice", "text": "تم الإيقاف فورًا (" + reason + ")"})

        desktop.start_stop_hotkey(hotkey_cb)


APP = AppContext()


def _allowed_image_path(path):
    try:
        p = os.path.realpath(path)
        if os.path.splitext(p)[1].lower() not in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
            return None
        roots = [
            os.path.realpath(os.path.join(USER_HOME, "Pictures", "DazaiScreenshots")),
            os.path.realpath(CFG_DIR),
        ]
        for r in roots:
            if p == r or p.startswith(r + os.sep):
                return p
    except Exception:
        pass
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    MAX_BODY = 64 * 1024 * 1024

    def _read_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except Exception:
            n = 0
        if n > self.MAX_BODY:
            return None
        try:
            raw = self.rfile.read(n) if n else b"{}"
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return {}

    def _same_origin_ok(self):
        """يرفض الطلبات القادمة من مواقع أو نطاقات أخرى (حماية من CSRF وDNS rebinding)."""
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
            return False
        origin = (self.headers.get("Origin") or "").strip().lower().rstrip("/")
        if origin and origin not in ("http://127.0.0.1:%d" % port, "http://localhost:%d" % port):
            return False
        ref = (self.headers.get("Referer") or "").strip().lower()
        if ref and not ref.startswith(("http://127.0.0.1:%d/" % port, "http://localhost:%d/" % port)):
            return False
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if site and site not in ("same-origin", "none"):
            return False
        return True

    def _guard(self):
        if APP.locked:
            self._json({"locked": True, "error": "التطبيق مقفل. اكتب كلمة المرور."})
            return False
        return True

    def _state_payload(self):
        if APP.locked:
            return {"locked": True, "version": VERSION}
        cfg = load_config()
        try:
            snap = monitor.snapshot()
        except Exception:
            snap = {}
        return {
            "locked": False,
            "version": VERSION,
            "cfg": cfg,
            "providers": providers.public_providers(),
            "name": APP.engine.display_name(),
            "memory_name": APP.memory.name,
            "monitor": snap,
            "browser_active": BROWSER.active(),
            "windows_user": os.environ.get("USERNAME", ""),
            "local": local_models.detect(),
            "has_icon": os.path.exists(asset_path("icon_dazai.jpg")),
        }

    # ---------------- GET ----------------
    def do_GET(self):
        if not self._same_origin_ok():
            return self._json({"error": "طلب مرفوض"}, 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        q = urllib.parse.parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            try:
                with open(UI_FILE, "rb") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            except Exception:
                return self._send(500, "الواجهة غير موجودة", "text/plain; charset=utf-8")
        if path.startswith("/assets/"):
            name = os.path.basename(path)
            fp = os.path.join(ASSETS_DIR, name)
            if os.path.exists(fp) and os.path.isfile(fp):
                ext = os.path.splitext(name)[1].lower()
                ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                         ".ico": "image/x-icon"}.get(ext, "application/octet-stream")
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), ctype)
            return self._send(404, "", "text/plain")
        if path == "/favicon.ico":
            for n in ("icon.ico", "icon_dazai.jpg"):
                fp = os.path.join(ASSETS_DIR, n)
                if os.path.exists(fp):
                    with open(fp, "rb") as f:
                        return self._send(200, f.read(), "image/x-icon" if n.endswith(".ico") else "image/jpeg")
            return self._send(404, "", "text/plain")
        if path == "/api/state":
            return self._json(self._state_payload())
        if path == "/api/poll":
            since = 0
            try:
                since = int((q.get("since") or ["0"])[0])
            except Exception:
                pass
            if APP.locked:
                return self._json({"events": [], "locked": True})
            return self._json({"events": APP.events_since(since), "locked": False,
                               "browser_active": BROWSER.active(), "now": APP.event_id})
        if path == "/api/memory":
            if not self._guard():
                return
            return self._json({"facts": APP.memory.facts(), "name": APP.memory.name})
        if path == "/api/file":
            if not self._guard():
                return
            fp = _allowed_image_path((q.get("path") or [""])[0])
            if not fp or not os.path.exists(fp):
                return self._send(404, "", "text/plain")
            ext = os.path.splitext(fp)[1].lower()
            ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext, "application/octet-stream")
            with open(fp, "rb") as f:
                return self._send(200, f.read(), ctype)
        return self._send(404, "{}")

    # ---------------- POST ----------------
    def do_OPTIONS(self):
        return self._json({"error": "طلب مرفوض"}, 403)

    def do_POST(self):
        if not self._same_origin_ok():
            return self._json({"error": "طلب مرفوض"}, 403)
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return self._json({"error": "نوع المحتوى غير مدعوم"}, 415)
        path = urllib.parse.urlparse(self.path).path
        body = self._read_body()
        if body is None:
            return self._json({"error": "الطلب كبير جدًا"}, 413)
        if path == "/api/state":
            return self._json(self._state_payload())
        if path == "/api/vault":
            return self._vault(body)
        if not self._guard():
            return
        if path == "/api/config":
            return self._config(body)
        if path == "/api/models":
            return self._models(body)
        if path == "/api/chat":
            res = APP.engine.chat(body.get("text") or "", body.get("files") or [])
            return self._json(res)
        if path == "/api/approve":
            res = APP.engine.resolve(body.get("decisions") or {})
            return self._json(res)
        if path == "/api/quicktool":
            res = APP.engine.queue_tool(body.get("name") or "", body.get("args") or {})
            return self._json(res)
        if path == "/api/stop":
            return self._json(APP.engine.stop())
        if path == "/api/reset":
            return self._json(APP.engine.new_chat())
        if path == "/api/suggestion":
            sid = body.get("id") or ""
            res = monitor.accept(sid) if body.get("accept") else monitor.dismiss(sid)
            return self._json({"result": res})
        if path == "/api/memory":
            return self._memory(body)
        if path == "/api/local":
            return self._local(body)
        if path == "/api/telegram":
            return self._telegram(body)
        if path == "/api/reveal":
            desktop.reveal_in_explorer(body.get("path") or "")
            return self._json({"ok": True})
        if path == "/api/clipboard":
            res = tools.execute("clipboard", {"action": body.get("action") or "write",
                                               "text": body.get("text") or ""}, {})
            return self._json({"result": res})
        return self._json({"error": "مسار غير معروف"}, 404)

    def _config(self, body):
        cfg = load_config()
        for k in ("provider", "model", "theme", "allow_mouse", "persona", "voice_reply",
                  "monitor", "clipboard_watch", "macros"):
            if k in body:
                cfg[k] = body[k]
        if "keys" in body and isinstance(body["keys"], dict):
            keys = dict(cfg.get("keys") or {})
            for pid, val in body["keys"].items():
                if val is None:
                    continue
                keys[pid] = str(val).strip()
            cfg["keys"] = keys
        if "base_urls" in body and isinstance(body["base_urls"], dict):
            bu = dict(cfg.get("base_urls") or {})
            for k, v in body["base_urls"].items():
                if v is None:
                    continue
                val = str(v).strip()
                if k == "custom" and not val and body.get("provider") != "custom":
                    continue
                bu[k] = val
            cfg["base_urls"] = bu
        if "custom_models" in body and isinstance(body["custom_models"], dict):
            cm = dict(cfg.get("custom_models") or {})
            cm.update(body["custom_models"])
            cfg["custom_models"] = cm
        save_config(cfg)
        return self._json({"ok": True, "cfg": cfg})

    def _models(self, body):
        provider = body.get("provider") or "gemini"
        cfg = load_config()
        key = (body.get("key") or "").strip()
        if not key:
            key = providers.get_key(cfg, provider)
        base = (body.get("base") or "").strip()
        if provider == "custom" and not base:
            base = providers.get_base(cfg, provider)
        try:
            ms = providers.list_models(provider, key=key, base=base)
            return self._json({"models": ms})
        except providers.ProviderError as e:
            return self._json({"models": [], "error": str(e)})
        except Exception:
            return self._json({"models": [], "error": "ما قدرت أجيب قائمة النماذج. جرّب مرة ثانية."})

    def _memory(self, body):
        action = body.get("action") or ""
        if action == "add":
            item = APP.memory.add_fact(body.get("text") or "", "user")
            return self._json({"ok": True, "item": item, "facts": APP.memory.facts()})
        if action == "delete":
            ok = APP.memory.delete_fact(body.get("id") or "")
            return self._json({"ok": ok, "facts": APP.memory.facts()})
        if action == "clear":
            APP.memory.clear()
            return self._json({"ok": True, "facts": []})
        if action == "name":
            APP.memory.set_name(body.get("name") or "")
            return self._json({"ok": True, "name": APP.memory.name})
        return self._json({"error": "إجراء غير معروف"})

    def _vault(self, body):
        action = body.get("action") or ""
        pw = body.get("password") or ""
        cfg = load_config()
        if action == "set":
            if APP.locked:
                return self._json({"locked": True, "error": "التطبيق مقفل. اكتب كلمة المرور أولًا."})
            if len(pw) < 4:
                return self._json({"error": "كلمة المرور لازم تكون 4 أحرف على الأقل."})
            memory_mod.set_vault_password(cfg, pw)
            save_config(cfg)
            APP.locked = False
            return self._json({"ok": True, "locked": False})
        if action == "unlock":
            if memory_mod.verify_vault_password(cfg, pw):
                APP.locked = False
                return self._json({"ok": True, "locked": False})
            return self._json({"locked": True, "error": "كلمة المرور غلط."})
        if action == "lock":
            if (cfg.get("vault") or {}).get("enabled"):
                APP.locked = True
            return self._json({"ok": True, "locked": APP.locked})
        if action == "remove":
            if not memory_mod.verify_vault_password(cfg, pw):
                return self._json({"error": "كلمة المرور غلط."})
            memory_mod.clear_vault_password(cfg)
            save_config(cfg)
            APP.locked = False
            return self._json({"ok": True, "locked": False})
        return self._json({"error": "إجراء غير معروف"})

    def _local(self, body):
        action = body.get("action") or "detect"
        if action == "detect":
            return self._json(local_models.detect())
        if action == "advice":
            return self._json(local_models.advice())
        if action == "download":
            choice = body.get("choice") or "light"
            local_models.download_async(choice, lambda msg: APP.emit({"type": "local_progress", "text": msg}))
            return self._json({"ok": True})
        return self._json({"error": "إجراء غير معروف"})

    def _telegram(self, body):
        action = body.get("action") or ""
        cfg = load_config()
        tg = dict(cfg.get("telegram") or {"enabled": False, "token": "", "chat_id": ""})
        if action == "detect":
            token = (body.get("token") or tg.get("token") or "").strip()
            if not token:
                return self._json({"error": "حط توكن البوت أولًا."})
            chat_id, err = APP.telegram.detect_chat_id(token)
            if err:
                return self._json({"error": err})
            return self._json({"chat_id": chat_id})
        if action == "save":
            tg["token"] = (body.get("token") if body.get("token") is not None else tg.get("token") or "").strip()
            tg["chat_id"] = str(body.get("chat_id") if body.get("chat_id") is not None else tg.get("chat_id") or "").strip()
            tg["enabled"] = bool(body.get("enabled"))
            cfg["telegram"] = tg
            save_config(cfg)
            if tg["enabled"] and tg["token"] and tg["chat_id"]:
                APP.telegram.restart()
            else:
                APP.telegram.stop()
            return self._json({"ok": True, "telegram": tg})
        if action == "test":
            ok, err = APP.telegram.send("تجربة من DazaiDesktop: البوت يشتغل.")
            return self._json({"ok": ok, "error": err})
        return self._json({"error": "إجراء غير معروف"})


def serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port
