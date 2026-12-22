# -*- coding: utf-8 -*-
"""خادم HTTP المحلي: يقدّم الواجهة وواجهات API للتطبيق."""
import atexit
import base64
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import connectors, local_models, monitor, proactive, providers, tools
from app import projects as projects_mod
from app import desktop
from app import memory as memory_mod
from app import skills as skills_mod
from app import style_memory as style_mod
from app.browser import BROWSER
from app.clipboard import start_clipboard_watcher
from app.config import (ASSETS_DIR, CFG_DIR, FLOAT_FILE, UI_FILE, USER_HOME, asset_path,
                        load_config, save_config)
from app.engine import Engine
from app.memory import MemoryStore
from app.telegram_bot import TelegramBot

VERSION = "4.2.0"

# سكربت صغير يُدسّ في صفحة الواجهة وقت التقديم: يقرأ رمز الجلسة من شريحة الرابط (#t=...)
# ويضيفه لكل طلب API — الرمز ما يظهر أبدًا في نص الصفحة نفسها.
UI_BOOT_SCRIPT = """<script>
(function(){
  var TOKEN = '';
  try {
    var m = (location.hash || '').match(/[#&]t=([^&]+)/);
    if (m) {
      TOKEN = decodeURIComponent(m[1]);
      try { sessionStorage.setItem('dd_token', TOKEN); } catch(e){}
      try { history.replaceState(null, '', location.pathname + location.search); } catch(e){}
    } else {
      TOKEN = sessionStorage.getItem('dd_token') || '';
    }
  } catch(e) {}
  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (nativeFetch) {
    window.fetch = function(input, init){
      init = init || {};
      try {
        var h = new Headers(init.headers || {});
        h.set('X-Auth-Token', TOKEN);
        init.headers = h;
      } catch(e) {}
      return nativeFetch(input, init);
    };
  }
  try {
    var desc = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
    if (desc && desc.set) {
      Object.defineProperty(HTMLImageElement.prototype, 'src', {
        configurable: true,
        enumerable: desc.enumerable,
        get: function(){ return desc.get.call(this); },
        set: function(v){
          try {
            if (TOKEN && typeof v === 'string' && v.indexOf('/api/') === 0) {
              v += (v.indexOf('?') >= 0 ? '&' : '?') + 't=' + encodeURIComponent(TOKEN);
            }
          } catch(e) {}
          desc.set.call(this, v);
        }
      });
    }
  } catch(e) {}
  if (!TOKEN) {
    document.addEventListener('DOMContentLoaded', function(){
      document.body.innerHTML = '<div style="padding:40px;font-family:Tahoma,sans-serif;direction:rtl;text-align:center">التطبيق يجب أن يُفتح من اختصاره (DazaiDesktop). أغلق هذه النافذة وافتحه من جديد.</div>';
    });
  }
})();
</script>"""

# رمز جلسة يتجدّد مع كل تشغيل: يُكتب في ملف لا يقرأه إلا صاحب الحساب،
# والواجهة ترسله مع كل طلب حتى ما يقدر أي برنامج آخر على الجهاز يقرأ الحالة أو يتحكم بالتطبيق.
AUTH_TOKEN = ""
TOKEN_FILE = os.path.join(CFG_DIR, "server.token")


def _write_token_file(token):
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
    except Exception:
        pass
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
        fd = os.open(TOKEN_FILE, flags, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token)
        try:
            os.chmod(TOKEN_FILE, 0o600)
        except Exception:
            pass
    except Exception:
        try:
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                f.write(token)
        except Exception:
            pass


def _remove_token_file():
    try:
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
    except Exception:
        pass


# حماية من تخمين كلمة مرور الخزنة: بعد 5 محاولات غلط يتوقف الفتح مؤقتًا.
_VAULT_LOCK = threading.Lock()
_VAULT_FAILS = {"count": 0, "until": 0.0}
VAULT_FREE_ATTEMPTS = 5


def _vault_wait_seconds():
    with _VAULT_LOCK:
        left = _VAULT_FAILS["until"] - time.time()
        return int(left) + 1 if left > 0 else 0


def _vault_note_fail():
    with _VAULT_LOCK:
        _VAULT_FAILS["count"] += 1
        if _VAULT_FAILS["count"] >= VAULT_FREE_ATTEMPTS:
            extra = _VAULT_FAILS["count"] - VAULT_FREE_ATTEMPTS
            _VAULT_FAILS["until"] = time.time() + min(300, 30 * (2 ** min(extra, 4)))
        left = _VAULT_FAILS["until"] - time.time()
        return int(left) + 1 if left > 0 else 0


def _vault_reset():
    with _VAULT_LOCK:
        _VAULT_FAILS["count"] = 0
        _VAULT_FAILS["until"] = 0.0


class AppContext:
    def __init__(self):
        self.memory = MemoryStore()
        try:
            self.style = style_mod.StyleMemoryStore()
        except Exception:
            self.style = None
        try:
            self.skills = skills_mod.SkillsStore()
        except Exception:
            self.skills = None
        try:
            self.projects = projects_mod.ProjectsStore()
        except Exception:
            self.projects = None
        self.lock = threading.Lock()
        self.events = []
        self.terminal = []
        self.event_id = 0
        self.engine = Engine(self.memory, self.emit, style_store=self.style,
                             skills_store=self.skills, projects_store=self.projects)
        self.telegram = TelegramBot(self.engine, self.emit)
        cfg = load_config()
        self.locked = bool((cfg.get("vault") or {}).get("enabled"))
        self.engine.locked_check = lambda: self.locked
        self.window_action = None
        self.float_window = False
        self.tray = None

    def toggle_mute(self, force=None):
        """يكتم/يشغّل الاستماع للنداء (يا دزاي) ويحدّث الإعدادات."""
        cfg = load_config()
        before = bool(cfg.get("wake_muted"))
        new = (not before) if force is None else bool(force)
        if new != before:
            cfg["wake_muted"] = new
            save_config(cfg)
            self.emit({"type": "mute_changed", "muted": new})
            self.emit({"type": "notice",
                       "text": "تم كتم الاستماع للنداء (Ctrl+Alt+M)" if new
                               else "تم تشغيل الاستماع للنداء (Ctrl+Alt+M)"})
        return new

    def after_engine_result(self, res):
        """يبثّ حالة الفقاعة العائمة بعد رد المحرّك: انتظار موافقة أو رد جاهز."""
        if not isinstance(res, dict):
            return
        pend = res.get("pending") or []
        if pend:
            self.emit({"type": "approval_needed", "count": len(pend)})
        elif res.get("reply"):
            self.emit({"type": "reply_done", "reply": str(res.get("reply"))[:1500],
                       "expression": res.get("expression") or "happy"})

    def emit(self, ev):
        with self.lock:
            self.event_id += 1
            item = dict(ev)
            item["id"] = self.event_id
            if item.get("type") == "terminal":
                self.terminal.append(item)
                self.terminal = self.terminal[-400:]
            self.events.append(item)
            self.events = self.events[-400:]

    def events_since(self, since):
        with self.lock:
            return [e for e in self.events if e.get("id", 0) > since]

    def terminal_log(self):
        with self.lock:
            return list(self.terminal)

    def start_background(self, http_port):
        def monitor_loop():
            import time
            while True:
                time.sleep(15)
                try:
                    cfg = load_config()
                    if cfg.get("monitor", True) and not self.locked:
                        monitor.check_and_suggest(self.emit, cfg)
                except Exception:
                    pass

        threading.Thread(target=monitor_loop, daemon=True).start()

        def proactive_loop():
            while True:
                time.sleep(4)
                try:
                    if not self.locked:
                        proactive.maybe_check(self.emit, load_config())
                except Exception:
                    pass

        threading.Thread(target=proactive_loop, daemon=True).start()

        def skills_loop():
            while True:
                time.sleep(30)
                try:
                    if self.locked or self.skills is None:
                        continue
                    for sk in self.skills.due_skills():
                        res = self.engine.queue_tool("run_skill", {"name": sk.get("name")})
                        self.after_engine_result(res)
                        self.skills.mark_scheduled(sk.get("id"))
                except Exception:
                    pass

        threading.Thread(target=skills_loop, daemon=True).start()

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

        def mute_hotkey_cb(reason):
            self.toggle_mute()

        desktop.start_mute_hotkey(mute_hotkey_cb)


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


def app_trigger(body):
    return str((body or {}).get("trigger") or (body or {}).get("when") or "")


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
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    MAX_BODY = 32 * 1024 * 1024

    def _read_body(self):
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return None
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except Exception:
            n = -1
        if n < 0 or n > self.MAX_BODY:
            self.close_connection = True
            return None
        if n == 0:
            return {}
        try:
            raw = self.rfile.read(n)
            obj = json.loads(raw.decode("utf-8") or "{}")
            return obj if isinstance(obj, dict) else {}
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

    def _check_token(self):
        tok = (self.headers.get("X-Auth-Token") or "").strip()
        if not tok:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            tok = ((q.get("t") or [""])[0] or "").strip()
        return bool(AUTH_TOKEN) and hmac.compare_digest(tok, AUTH_TOKEN)

    def _guard(self):
        if APP.locked:
            self._json({"locked": True, "error": "التطبيق مقفل. اكتب كلمة المرور."})
            return False
        return True

    @staticmethod
    def _public_cfg(cfg):
        """نسخة آمنة للواجهة: توكن الـWorker ومفاتيح المزوّدين البدلاء ما ترجع أبدًا."""
        out = json.loads(json.dumps(cfg, ensure_ascii=False))
        w = dict(out.get("worker") or {})
        w["has_token"] = bool(w.get("token"))
        w["token"] = ""
        out["worker"] = w
        fbs = []
        for fb in out.get("fallbacks") or []:
            if not isinstance(fb, dict):
                continue
            item = dict(fb)
            item["has_key"] = bool(item.get("key"))
            item["key"] = ""
            fbs.append(item)
        out["fallbacks"] = fbs
        return out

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
            "cfg": self._public_cfg(cfg),
            "default_provider": providers.default_provider(cfg),
            "providers": providers.public_providers(),
            "name": APP.engine.display_name(),
            "memory_name": APP.memory.name,
            "monitor": snap,
            "browser_active": BROWSER.active(),
            "windows_user": os.environ.get("USERNAME", ""),
            "local": local_models.detect(),
            "has_icon": os.path.exists(asset_path("icon_dazai.jpg")),
            "float_window": bool(getattr(APP, "float_window", False)),
            "window_control": callable(getattr(APP, "window_action", None)),
            "transcribe_ready": bool(providers.cloudflare_configured(cfg)),
            "style_items": len(APP.style.items()) if APP.style is not None else 0,
            "skills_count": len(APP.skills.list()) if APP.skills is not None else 0,
            "projects_count": len(APP.projects.list()) if APP.projects is not None else 0,
            "projects_root": APP.projects.root() if APP.projects is not None else "",
            "fallbacks_max": providers.MAX_FALLBACKS,
            "chain": providers.public_chain(cfg),
            "last_model": getattr(APP.engine, "last_model", ""),
        }

    # ---------------- GET ----------------
    def do_GET(self):
        if not self._same_origin_ok():
            return self._json({"error": "طلب مرفوض"}, 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        q = urllib.parse.parse_qs(parsed.query)
        if path.startswith("/api/") and not self._check_token():
            return self._json({"error": "الجلسة غير مصرّح بها. افتح التطبيق من اختصاره."}, 401)
        if path in ("/", "/index.html"):
            try:
                with open(UI_FILE, "rb") as f:
                    page = f.read().decode("utf-8", "replace")
                if "<head>" in page:
                    page = page.replace("<head>", "<head>\n" + UI_BOOT_SCRIPT, 1)
                extra_tag = '<script src="/assets/ui_extra.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v33.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v34.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v36.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v37.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v39.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v40.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v41.js"></script>'
                extra_tag += '\n<script src="/assets/ui_v42.js"></script>'
                if "</body>" in page:
                    page = page.replace("</body>", extra_tag + "\n</body>", 1)
                else:
                    page = page + "\n" + extra_tag
                return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            except Exception:
                return self._send(500, "الواجهة غير موجودة", "text/plain; charset=utf-8")
        if path == "/float":
            try:
                with open(FLOAT_FILE, "rb") as f:
                    page = f.read().decode("utf-8", "replace")
                if "<head>" in page:
                    page = page.replace("<head>", "<head>\n" + UI_BOOT_SCRIPT, 1)
                return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            except Exception:
                return self._send(404, "", "text/plain")
        if path.startswith("/assets/"):
            name = os.path.basename(path)
            fp = os.path.join(ASSETS_DIR, name)
            if os.path.exists(fp) and os.path.isfile(fp):
                ext = os.path.splitext(name)[1].lower()
                ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                         ".ico": "image/x-icon", ".js": "application/javascript; charset=utf-8",
                         ".css": "text/css; charset=utf-8"}.get(ext, "application/octet-stream")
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
        if path == "/api/tools":
            if not self._guard():
                return
            return self._json({"tools": tools.tool_catalog()})
        if path == "/api/connectors":
            if not self._guard():
                return
            return self._json({"connectors": connectors.catalog(load_config())})
        if path == "/api/terminal":
            if not self._guard():
                return
            return self._json({"entries": APP.terminal_log()})
        if path == "/api/memory":
            if not self._guard():
                return
            return self._json({"facts": APP.memory.facts(), "name": APP.memory.name})
        if path == "/api/style":
            if not self._guard():
                return
            return self._json({"items": APP.style.items() if APP.style is not None else []})
        if path == "/api/skills":
            if not self._guard():
                return
            return self._json({"skills": APP.skills.list() if APP.skills is not None else [],
                               "single_approval": bool(load_config().get("skill_single_approval"))})
        if path == "/api/projects":
            if not self._guard():
                return
            cfg = load_config()
            return self._json({"projects": APP.projects.list() if APP.projects is not None else [],
                               "root": APP.projects.root() if APP.projects is not None else (cfg.get("projects_dir") or ""),
                               "scanned_at": APP.projects.scanned_at() if APP.projects is not None else 0})
        if path == "/api/fallbacks":
            if not self._guard():
                return
            cfg = load_config()
            fbs = []
            for i, fb in enumerate(cfg.get("fallbacks") or []):
                fbs.append(providers.public_fallback(cfg, fb, slot=i + 2))
            return self._json({"fallbacks": fbs, "max": providers.MAX_FALLBACKS,
                               "chain": providers.public_chain(cfg)})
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
        path = urllib.parse.urlparse(self.path).path
        if not path.startswith("/api/"):
            return self._json({"error": "مسار غير معروف"}, 404)
        if not self._check_token():
            return self._json({"error": "الجلسة غير مصرّح بها. افتح التطبيق من اختصاره."}, 401)
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return self._json({"error": "نوع المحتوى غير مدعوم"}, 415)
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
        if path == "/api/provider_status":
            return self._provider_status(body)
        if path == "/api/transcribe":
            return self._transcribe(body)
        if path == "/api/chat":
            res = APP.engine.chat(body.get("text") or "", body.get("files") or [],
                                  mode=body.get("mode") or "")
            APP.after_engine_result(res)
            return self._json(res)
        if path == "/api/approve":
            res = APP.engine.resolve(body.get("decisions") or {})
            APP.after_engine_result(res)
            return self._json(res)
        if path == "/api/quicktool":
            res = APP.engine.queue_tool(body.get("name") or "", body.get("args") or {})
            APP.after_engine_result(res)
            return self._json(res)
        if path == "/api/mute":
            m = body.get("muted")
            muted = APP.toggle_mute(True if m is True else (False if m is False else None))
            return self._json({"ok": True, "muted": muted})
        if path == "/api/window":
            act = str(body.get("action") or "show")
            fn = getattr(APP, "window_action", None)
            if not callable(fn):
                return self._json({"ok": False, "error": "التحكم بالنافذة متاح داخل نافذة التطبيق."})
            try:
                fn(act)
            except Exception as e:
                return self._json({"ok": False, "error": str(e)[:120]})
            return self._json({"ok": True})
        if path == "/api/proactive":
            res = proactive.resolve(body.get("id") or "", body.get("action") or "")
            if not res:
                return self._json({"ok": False, "error": "الاقتراح انتهى أو انرفض."})
            return self._json(res)
        if path == "/api/voice_command":
            txt = str(body.get("text") or "").strip()
            if not txt:
                return self._json({"error": "ما وصل أمر صوتي."}, 400)
            APP.emit({"type": "voice_command", "text": txt[:2000]})
            return self._json({"ok": True})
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
        if path == "/api/style":
            return self._style(body)
        if path == "/api/skills":
            return self._skills(body)
        if path == "/api/projects":
            return self._projects(body)
        if path == "/api/fallbacks":
            return self._fallbacks(body)
        if path == "/api/local":
            return self._local(body)
        if path == "/api/telegram":
            return self._telegram(body)
        if path == "/api/connectors":
            return self._connectors(body)
        if path == "/api/reveal":
            desktop.reveal_in_explorer(body.get("path") or "")
            return self._json({"ok": True})
        if path == "/api/clipboard":
            if (body.get("action") or "read") != "read":
                return self._json({"error": "الكتابة في الحافظة تمر بموافقة الأدوات من المحادثة."}, 400)
            res = tools.execute("clipboard", {"action": "read"}, {})
            return self._json({"result": res})
        return self._json({"error": "مسار غير معروف"}, 404)

    def _provider_status(self, body):
        provider = str(body.get("provider") or "cloudflare").strip()
        cfg = load_config()
        if provider == "cloudflare":
            cf = dict(cfg.get("cloudflare") or {})
            if body.get("account_id"):
                cf["account_id"] = str(body.get("account_id") or "").strip()
            cfg["cloudflare"] = cf
            if body.get("key"):
                keys = dict(cfg.get("keys") or {})
                keys["cloudflare"] = str(body.get("key")).strip()
                cfg["keys"] = keys
        elif provider == "worker":
            w = dict(cfg.get("worker") or {})
            if body.get("url"):
                w["url"] = str(body.get("url") or "").strip()
            if body.get("auth_mode"):
                mode = str(body.get("auth_mode") or "bearer").strip().lower()
                w["auth_mode"] = "x-api-key" if mode in ("x-api-key", "x_api_key", "apikey") else "bearer"
            if body.get("key"):
                w["token"] = str(body.get("key")).strip()
            cfg["worker"] = w
        return self._json(providers.provider_status(cfg, provider))

    def _transcribe(self, body):
        audio_b64 = body.get("audio") or ""
        mime = str(body.get("mime") or "audio/webm").strip().lower()
        if not audio_b64:
            return self._json({"error": "ما وصل تسجيل صوتي."}, 400)
        try:
            data = base64.b64decode(audio_b64)
        except Exception:
            return self._json({"error": "التسجيل الصوتي تالف."}, 400)
        if not data:
            return self._json({"error": "ما وصل تسجيل صوتي."}, 400)
        if len(data) > 25 * 1024 * 1024:
            return self._json({"error": "التسجيل الصوتي كبير جدًا (الحد 25 ميجا)."}, 413)
        try:
            text = providers.transcribe_audio(load_config(), data, mime)
            return self._json({"text": text})
        except providers.ProviderError as e:
            return self._json({"error": str(e)})

    def _config(self, body):
        cfg = load_config()
        before_cf = providers.cloudflare_configured(cfg)
        before_worker = providers.worker_configured(cfg)
        before_muted = bool(cfg.get("wake_muted"))
        for k in ("provider", "model", "theme", "allow_mouse", "persona", "voice_reply",
                  "monitor", "clipboard_watch", "wake_word", "wake_muted", "downloads_watch",
                  "tray", "proactive", "proactive_interval", "gaming_mode",
                  "skill_single_approval", "sound_events", "onboarding_done", "macros",
                  "projects_dir", "font_size"):
            if k in body:
                cfg[k] = body[k]
        if "projects_dir" in cfg:
            cfg["projects_dir"] = str(cfg.get("projects_dir") or "").strip()
        try:
            fs = int(cfg.get("font_size") or 15)
        except Exception:
            fs = 15
        cfg["font_size"] = max(12, min(24, fs))
        try:
            pi = int(cfg.get("proactive_interval") or 60)
        except Exception:
            pi = 60
        cfg["proactive_interval"] = pi if pi in (30, 60, 120) else 60
        cfg["proactive"] = bool(cfg.get("proactive", False))
        cfg["gaming_mode"] = bool(cfg.get("gaming_mode", False))
        cfg["skill_single_approval"] = bool(cfg.get("skill_single_approval", False))
        cfg["sound_events"] = bool(cfg.get("sound_events", False))
        cfg["onboarding_done"] = bool(cfg.get("onboarding_done", False))
        if "default_provider" in body:
            dp = str(body.get("default_provider") or "").strip()
            if dp == "" or dp in providers.PROVIDERS:
                cfg["default_provider"] = dp
        if "keys" in body and isinstance(body["keys"], dict):
            keys = dict(cfg.get("keys") or {})
            for pid, val in body["keys"].items():
                if val is None:
                    continue
                keys[pid] = str(val).strip()
            cfg["keys"] = keys
        if "cloudflare" in body and isinstance(body["cloudflare"], dict):
            cf = dict(cfg.get("cloudflare") or {})
            src = body["cloudflare"]
            if "account_id" in src:
                cf["account_id"] = str(src.get("account_id") or "").strip()
            if "model" in src:
                cf["model"] = str(src.get("model") or "").strip()
            cfg["cloudflare"] = cf
        if "worker" in body and isinstance(body["worker"], dict):
            w = dict(cfg.get("worker") or {})
            src = body["worker"]
            if "url" in src:
                w["url"] = str(src.get("url") or "").strip()
            if "auth_mode" in src:
                mode = str(src.get("auth_mode") or "bearer").strip().lower()
                w["auth_mode"] = "x-api-key" if mode in ("x-api-key", "x_api_key", "apikey") else "bearer"
            if "model" in src:
                w["model"] = str(src.get("model") or "").strip()
            if "token" in src and str(src.get("token") or "").strip():
                w["token"] = str(src.get("token")).strip()
            cfg["worker"] = w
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
        now_cf = providers.cloudflare_configured(cfg)
        now_worker = providers.worker_configured(cfg)
        explicit_provider = str(body.get("provider") or "").strip()
        if now_cf and not before_cf:
            if not cfg.get("default_provider"):
                cfg["default_provider"] = "cloudflare"
            if not explicit_provider:
                cfg["provider"] = "cloudflare"
                cf_model = str((cfg.get("cloudflare") or {}).get("model") or "").strip()
                cfg["model"] = str(body.get("model") or "").strip() or cf_model or providers.CLOUDFLARE_DEFAULT_MODEL
        elif now_worker and not before_worker and not cfg.get("default_provider") and not now_cf:
            cfg["default_provider"] = "worker"
            if not explicit_provider:
                cfg["provider"] = "worker"
                w_model = str((cfg.get("worker") or {}).get("model") or "").strip()
                cfg["model"] = str(body.get("model") or "").strip() or w_model
        if cfg.get("provider") == "cloudflare":
            cf = dict(cfg.get("cloudflare") or {})
            if (cfg.get("model") or "").strip():
                cf["model"] = str(cfg.get("model")).strip()
            elif str(cf.get("model") or "").strip() or now_cf:
                cfg["model"] = str(cf.get("model") or "").strip() or providers.CLOUDFLARE_DEFAULT_MODEL
            cfg["cloudflare"] = cf
        if cfg.get("provider") == "worker":
            w = dict(cfg.get("worker") or {})
            if not (cfg.get("model") or "").strip():
                cfg["model"] = str(w.get("model") or "").strip() or providers.WORKER_DEFAULT_MODEL
            w["model"] = str(cfg.get("model")).strip()
            cfg["worker"] = w
        save_config(cfg)
        if any(k in body for k in ("provider", "model", "keys", "worker", "cloudflare",
                                   "base_urls", "default_provider")):
            try:
                APP.engine.clear_provider_pin()
            except Exception:
                pass
        if bool(cfg.get("wake_muted")) != before_muted:
            APP.emit({"type": "mute_changed", "muted": bool(cfg.get("wake_muted"))})
        return self._json({"ok": True, "cfg": self._public_cfg(cfg),
                           "default_provider": providers.default_provider(cfg)})

    def _models(self, body):
        provider = body.get("provider") or "gemini"
        cfg = load_config()
        key = (body.get("key") or "").strip()
        base = (body.get("base") or "").strip()
        account_id = (body.get("account_id") or "").strip()
        auth_mode = (body.get("auth_mode") or "").strip().lower()
        if provider == "cloudflare":
            cf = dict(cfg.get("cloudflare") or {})
            if account_id:
                cf["account_id"] = account_id
            if body.get("model"):
                cf["model"] = str(body.get("model") or "").strip()
            cfg["cloudflare"] = cf
            if not key:
                key = providers.get_key(cfg, "cloudflare")
            base = providers.get_base(cfg, "cloudflare")
        elif provider == "worker":
            w = dict(cfg.get("worker") or {})
            if body.get("url"):
                w["url"] = str(body.get("url") or "").strip()
            if auth_mode:
                w["auth_mode"] = "x-api-key" if auth_mode in ("x-api-key", "x_api_key", "apikey") else "bearer"
            if key:
                w["token"] = key
            cfg["worker"] = w
            key = providers.get_key(cfg, "worker")
            base = providers.get_base(cfg, "worker")
        else:
            if not key:
                key = providers.get_key(cfg, provider)
            if provider == "custom" and not base:
                base = providers.get_base(cfg, provider)
        try:
            ms = providers.list_models(provider, key=key, base=base, cfg=cfg,
                                       account_id=account_id, auth_mode=auth_mode)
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

    def _style(self, body):
        if APP.style is None:
            return self._json({"error": "ذاكرة الأسلوب غير متاحة الآن."})
        action = str(body.get("action") or "").strip()
        if action == "add":
            item = APP.style.add(body.get("text") or "", kind=body.get("kind") or "fact", source="user")
            if not item:
                return self._json({"ok": False, "error": "اكتب شيًا صحيحًا (3 أحرف على الأقل)."}, 400)
            return self._json({"ok": True, "item": item, "items": APP.style.items()})
        if action == "update":
            item = APP.style.update(str(body.get("id") or ""), body.get("text") or "")
            if not item:
                return self._json({"ok": False, "error": "ما لقيت العنصر أو النص قصير."}, 400)
            return self._json({"ok": True, "item": item, "items": APP.style.items()})
        if action == "delete":
            ok = APP.style.delete(str(body.get("id") or ""))
            return self._json({"ok": ok, "items": APP.style.items()})
        if action == "clear":
            APP.style.clear()
            return self._json({"ok": True, "items": []})
        if action in ("learn_from_chat", "learn", "learn_from_conversation"):
            added = []
            try:
                added = APP.style.learn_from_history(APP.engine.history)
            except Exception:
                added = []
            return self._json({"ok": True, "added": added, "count": len(added),
                               "items": APP.style.items()})
        return self._json({"error": "إجراء غير معروف"}, 400)

    def _skills(self, body):
        if APP.skills is None:
            return self._json({"error": "مخزن المهارات غير متاح الآن."})
        action = str(body.get("action") or "").strip()
        if action == "save":
            skill, created = APP.skills.save_skill(
                body.get("name") or "", body.get("trigger") or app_trigger(body),
                body.get("steps") or [], body.get("schedule") or "",
                body.get("enabled", True) is not False,
            )
            if not skill:
                return self._json({"ok": False, "error": "اكتب اسم المهارة ووصف متى تُستخدم."}, 400)
            return self._json({"ok": True, "created": created, "skill": skill,
                               "skills": APP.skills.list()})
        if action == "delete":
            target = str(body.get("id") or body.get("name") or "").strip()
            ok = APP.skills.delete(target)
            return self._json({"ok": ok, "skills": APP.skills.list()})
        if action == "toggle":
            target = str(body.get("id") or body.get("name") or "").strip()
            skill = APP.skills.set_enabled(target, bool(body.get("enabled")))
            return self._json({"ok": skill is not None, "skill": skill,
                               "skills": APP.skills.list()})
        if action == "run":
            target = str(body.get("id") or body.get("name") or "").strip()
            skill = APP.skills.get(target)
            if not skill:
                return self._json({"ok": False, "error": "ما لقيت مهارة باسم: " + target})
            if not skill.get("enabled"):
                return self._json({"ok": False, "error": "المهارة «%s» موقوفة — شغّلها أولًا." % skill.get("name")})
            res = APP.engine.queue_tool("run_skill", {"name": skill.get("name")})
            APP.after_engine_result(res)
            res = dict(res or {})
            res["ok"] = True
            return self._json(res)
        return self._json({"error": "إجراء غير معروف"}, 400)

    def _projects(self, body):
        if APP.projects is None:
            return self._json({"ok": False, "error": "مخزن المشاريع غير متاح الآن."}, 500)
        action = str(body.get("action") or "").strip()
        if action in ("scan", "refresh"):
            root = str(body.get("root") or body.get("path") or "").strip()
            cfg = load_config()
            if not root:
                root = str(cfg.get("projects_dir") or body.get("projects_dir") or APP.projects.root() or "").strip()
            if root:
                cfg["projects_dir"] = root
                save_config(cfg)
                APP.projects.set_root(root)
            projects = APP.projects.scan(root or None)
            return self._json({"ok": True, "projects": projects, "root": APP.projects.root(),
                               "scanned_at": APP.projects.scanned_at(), "count": len(projects)})
        if action == "set_dir":
            root = str(body.get("root") or body.get("path") or body.get("projects_dir") or "").strip()
            cfg = load_config()
            cfg["projects_dir"] = root
            save_config(cfg)
            APP.projects.set_root(root)
            return self._json({"ok": True, "root": APP.projects.root()})
        if action == "delete":
            ok = APP.projects.remove(str(body.get("id") or ""))
            return self._json({"ok": ok, "projects": APP.projects.list()})
        if action == "clear":
            APP.projects.clear()
            return self._json({"ok": True, "projects": []})
        if action == "read":
            out = projects_mod.read_project_files(APP.projects, str(body.get("project") or body.get("id") or ""),
                                                  body.get("query") or "", body.get("file") or "")
            return self._json({"ok": True, "result": out})
        return self._json({"error": "إجراء غير معروف"}, 400)

    def _fallbacks(self, body):
        cfg = load_config()
        fbs = list(cfg.get("fallbacks") or [])
        action = str(body.get("action") or "").strip()

        def _public_list():
            out = []
            for i, fb in enumerate(cfg.get("fallbacks") or []):
                out.append(providers.public_fallback(cfg, fb, slot=i + 2))
            return out

        if action == "save":
            fid = str(body.get("id") or "").strip()
            idx = next((i for i, fb in enumerate(fbs) if str(fb.get("id")) == fid), -1) if fid else -1
            existing = fbs[idx] if idx >= 0 else None
            if existing is None and len(fbs) >= providers.MAX_FALLBACKS:
                return self._json({"ok": False, "error": "الحد الأقصى %d مزوّدين بدلاء." % providers.MAX_FALLBACKS}, 400)
            entry = providers.normalize_fallback(body, existing)
            if existing is not None:
                fbs[idx] = entry
            else:
                fbs.append(entry)
            cfg["fallbacks"] = fbs[:providers.MAX_FALLBACKS]
            save_config(cfg)
            try:
                APP.engine.clear_provider_pin()
            except Exception:
                pass
            return self._json({"ok": True, "entry": providers.public_fallback(cfg, entry),
                               "fallbacks": _public_list(), "chain": providers.public_chain(cfg)})
        if action == "delete":
            fid = str(body.get("id") or "").strip()
            cfg["fallbacks"] = [fb for fb in fbs if str(fb.get("id")) != fid]
            save_config(cfg)
            try:
                APP.engine.clear_provider_pin()
            except Exception:
                pass
            return self._json({"ok": True, "fallbacks": _public_list(), "chain": providers.public_chain(cfg)})
        if action in ("move", "reorder"):
            if action == "reorder":
                order = [str(x) for x in (body.get("order") or [])]
                by_id = {str(fb.get("id")): fb for fb in fbs}
                new_list = [by_id[i] for i in order if i in by_id]
                new_list += [fb for fb in fbs if str(fb.get("id")) not in order]
            else:
                fid = str(body.get("id") or "").strip()
                direction = str(body.get("direction") or body.get("dir") or "").strip().lower()
                idx = next((i for i, fb in enumerate(fbs) if str(fb.get("id")) == fid), -1)
                if idx < 0:
                    return self._json({"ok": False, "error": "ما لقيت المزوّد البديل."}, 404)
                new_idx = idx - 1 if direction in ("up", "forwards", "أعلى") else idx + 1
                if 0 <= new_idx < len(fbs):
                    fbs[idx], fbs[new_idx] = fbs[new_idx], fbs[idx]
                new_list = fbs
            cfg["fallbacks"] = new_list[:providers.MAX_FALLBACKS]
            save_config(cfg)
            try:
                APP.engine.clear_provider_pin()
            except Exception:
                pass
            return self._json({"ok": True, "fallbacks": _public_list(), "chain": providers.public_chain(cfg)})
        if action == "check":
            fid = str(body.get("id") or "").strip()
            existing = next((fb for fb in fbs if str(fb.get("id")) == fid), None) if fid else None
            raw = dict(existing or {})
            for k in ("provider", "model", "url", "auth_mode", "account_id", "label", "key"):
                if k in body and body.get(k) is not None:
                    if k == "key" and not str(body.get("key") or "").strip():
                        continue
                    raw[k] = body.get(k)
            res = providers.check_fallback(cfg, raw)
            res["id"] = fid
            return self._json(res)
        if action == "list":
            return self._json({"fallbacks": _public_list(), "max": providers.MAX_FALLBACKS,
                               "chain": providers.public_chain(cfg)})
        return self._json({"error": "إجراء غير معروف"}, 400)

    def _vault(self, body):
        action = body.get("action") or ""
        pw = body.get("password") or ""
        cfg = load_config()
        if action == "set":
            if APP.locked:
                return self._json({"locked": True, "error": "التطبيق مقفل. اكتب كلمة المرور أولًا."})
            if len(pw) < 4:
                return self._json({"error": "كلمة المرور لازم تكون 4 أحرف على الأقل."})
            if len(pw) > 200:
                return self._json({"error": "كلمة المرور طويلة جدًا."})
            memory_mod.set_vault_password(cfg, pw)
            save_config(cfg)
            APP.locked = False
            _vault_reset()
            return self._json({"ok": True, "locked": False})
        if action == "unlock":
            wait = _vault_wait_seconds()
            if wait:
                return self._json({"locked": True, "error": "محاولات كثيرة غلط. انتظر %d ثانية وجرّب." % wait})
            if memory_mod.verify_vault_password(cfg, pw):
                APP.locked = False
                _vault_reset()
                return self._json({"ok": True, "locked": False})
            wait = _vault_note_fail()
            if wait:
                return self._json({"locked": True, "error": "محاولات كثيرة غلط. انتظر %d ثانية وجرّب." % wait})
            return self._json({"locked": True, "error": "كلمة المرور غلط."})
        if action == "lock":
            if (cfg.get("vault") or {}).get("enabled"):
                APP.locked = True
            return self._json({"ok": True, "locked": APP.locked})
        if action == "remove":
            wait = _vault_wait_seconds()
            if wait:
                return self._json({"locked": True, "error": "محاولات كثيرة غلط. انتظر %d ثانية وجرّب." % wait})
            if not memory_mod.verify_vault_password(cfg, pw):
                wait = _vault_note_fail()
                if wait:
                    return self._json({"locked": True, "error": "محاولات كثيرة غلط. انتظر %d ثانية وجرّب." % wait})
                return self._json({"error": "كلمة المرور غلط."})
            memory_mod.clear_vault_password(cfg)
            save_config(cfg)
            APP.locked = False
            _vault_reset()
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
            if tg["chat_id"] and not re.fullmatch(r"-?\d{3,20}", tg["chat_id"]):
                return self._json({"error": "معرّف المحادثة لازم يكون رقم. اضغط «جلب المعرّف» بعد ما ترسل للبوت رسالة."})
            tg["enabled"] = bool(body.get("enabled"))
            cfg["telegram"] = tg
            save_config(cfg)
            if tg["enabled"] and tg["token"] and tg["chat_id"]:
                APP.telegram.restart()
            else:
                APP.telegram.stop()
            pub = dict(tg)
            pub["token"] = ""
            return self._json({"ok": True, "telegram": pub})
        if action == "test":
            ok, err = APP.telegram.send("تجربة من DazaiDesktop: البوت يشتغل.")
            return self._json({"ok": ok, "error": err})
        return self._json({"error": "إجراء غير معروف"})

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
    AUTH_TOKEN = secrets.token_urlsafe(24)
    _write_token_file(AUTH_TOKEN)
    atexit.register(_remove_token_file)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port
