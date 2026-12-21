# -*- coding: utf-8 -*-
"""متصفح خاص معزول: Edge/Chrome بملف تعريف منفصل، يُدار عبر DevTools Protocol محلي."""
import atexit
import base64
import json
import os
import socket
import struct
import subprocess
import threading
import time
import urllib.parse
import urllib.request

from app.config import CFG_DIR

PROFILE_DIR = os.path.join(CFG_DIR, "browser-profile")
IDLE_SECONDS = 600


class CDPError(Exception):
    pass


class MiniWS:
    """عميل WebSocket بسيط يكفي للتواصل مع متصفح كروم المحلي."""

    def __init__(self, url, timeout=20):
        u = urllib.parse.urlparse(url)
        if u.scheme != "ws":
            raise CDPError("رابط المتصفح المحلي غير صالح")
        self.host = u.hostname or "127.0.0.1"
        self.port = u.port or 80
        self.path = u.path or "/"
        if u.query:
            self.path += "?" + u.query
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        self.sock.settimeout(timeout)
        self._buf = b""
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            "GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ) % (self.path, self.host, self.port, key)
        self.sock.sendall(req.encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise CDPError("انقطع الاتصال بالمتصفح")
            head += chunk
        head, rest = head.split(b"\r\n\r\n", 1)
        if b"101" not in head.split(b"\r\n")[0]:
            raise CDPError("تعذر فتح قناة التحكم بالمتصفح")
        self._buf = rest

    def _read_exact(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise CDPError("انقطع الاتصال بالمتصفح")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def send_text(self, text):
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        header += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _send_pong(self, payload):
        mask = os.urandom(4)
        header = bytearray([0x8A, 0x80 | len(payload)]) + mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        try:
            self.sock.sendall(bytes(header) + masked)
        except Exception:
            pass

    def recv_text(self):
        fragments = b""
        while True:
            b1, b2 = self._read_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length) if length else b""
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self._send_pong(payload)
                continue
            if opcode == 0x8:
                raise CDPError("قفل المتصفح الاتصال")
            if opcode in (0x1, 0x0):
                fragments += payload
                if fin:
                    return fragments.decode("utf-8", "replace")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def find_browser():
    if os.name != "nt":
        return None
    candidates = []
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        base = os.environ.get(env, "")
        if not base:
            continue
        for sub, exe in (
            ("Microsoft\\Edge\\Application\\", "msedge.exe"),
            ("Google\\Chrome\\Application\\", "chrome.exe"),
        ):
            candidates.append(os.path.join(base, sub, exe))
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _valid_ws_url(url, port):
    """نتأكد أن قناة التحكم للمتصفح على 127.0.0.1 وعلى نفس المنفذ العشوائي اللي فتحناه."""
    try:
        u = urllib.parse.urlparse(url)
        return (u.scheme == "ws" and u.hostname in ("127.0.0.1", "localhost")
                and int(u.port or 0) == int(port))
    except Exception:
        return False


class BrowserController:
    def __init__(self):
        self.lock = threading.RLock()
        self.proc = None
        self.ws = None
        self.port = None
        self.next_id = 1
        self.last_used = 0.0
        self._idle_started = False

    def active(self):
        return self.proc is not None and self.proc.poll() is None

    def _targets(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/json/list" % self.port, timeout=3) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception:
            return []

    def _find_ws_url(self, timeout=20):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for t in self._targets():
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
            time.sleep(0.4)
        return None

    def _start_idle(self):
        if not self._idle_started:
            self._idle_started = True
            threading.Thread(target=self._idle_loop, daemon=True).start()

    def _drop_ws(self):
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None

    def ensure(self):
        with self.lock:
            if self.active() and self.ws is not None:
                self.last_used = time.time()
                return
            if self.active() and self.port:
                ws_url = self._find_ws_url(timeout=4)
                if ws_url and _valid_ws_url(ws_url, self.port):
                    try:
                        self.ws = MiniWS(ws_url, timeout=25)
                        self.last_used = time.time()
                        self._start_idle()
                        return
                    except Exception:
                        pass
                self._kill()
            self._drop_ws()
            exe = find_browser()
            if not exe:
                raise CDPError("ما لقيت Edge ولا Chrome على جهازك.")
            os.makedirs(PROFILE_DIR, exist_ok=True)
            self.port = _free_port()
            try:
                self.proc = subprocess.Popen([
                    exe,
                    "--user-data-dir=" + PROFILE_DIR,
                    "--remote-debugging-port=%d" % self.port,
                    "--no-first-run", "--no-default-browser-check",
                    "--new-window", "about:blank",
                ])
            except Exception:
                raise CDPError("ما قدرت أفتح المتصفح الخاص.")
            ws_url = self._find_ws_url(timeout=20)
            if not ws_url or not _valid_ws_url(ws_url, self.port):
                self._kill()
                raise CDPError("المتصفح فتح لكن ما قدرت أتصل فيه. جرّب مرة ثانية.")
            self.ws = MiniWS(ws_url, timeout=25)
            self.last_used = time.time()
            self._start_idle()

    def _idle_loop(self):
        while True:
            time.sleep(30)
            try:
                if self.active() and time.time() - self.last_used > IDLE_SECONDS:
                    self.close()
            except Exception:
                pass

    def cmd(self, method, params=None):
        with self.lock:
            self.ensure()
            self.last_used = time.time()
            cid = self.next_id
            self.next_id += 1
            try:
                self.ws.send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
                deadline = time.time() + 30
                while time.time() < deadline:
                    self.ws.sock.settimeout(max(1, deadline - time.time()))
                    msg = json.loads(self.ws.recv_text())
                    if msg.get("id") == cid:
                        if "error" in msg:
                            raise CDPError(str((msg["error"] or {}).get("message") or "خطأ في المتصفح"))
                        return msg.get("result") or {}
                self._drop_ws()
                raise CDPError("المتصفح تأخر في الرد")
            except CDPError:
                raise
            except Exception:
                self._drop_ws()
                raise CDPError("انقطع الاتصال بالمتصفح. جرّب مرة ثانية.")

    def evaluate(self, expression):
        r = self.cmd("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        return (r.get("result") or {}).get("value")

    def open(self, url):
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        self.cmd("Page.navigate", {"url": url})
        for _ in range(30):
            time.sleep(0.5)
            try:
                state = self.evaluate("document.readyState")
                if state == "complete":
                    break
            except CDPError:
                pass
        title = self.evaluate("document.title") or ""
        return "فتحت الصفحة: %s" % (title or url)

    def text(self):
        val = self.evaluate("document.body ? document.body.innerText : ''")
        val = (val or "").strip()
        return val[:9000] if val else "(الصفحة ما فيها نص مقروء)"

    def click(self, target):
        target_js = json.dumps(target or "", ensure_ascii=False)
        js = """
        (function(){
          var t = %s;
          if (!t) return JSON.stringify({ok:false, msg:"ما حددت شي للضغط عليه"});
          var el = null;
          try { el = document.querySelector(t); } catch(e) {}
          if (!el) {
            var all = Array.prototype.slice.call(document.querySelectorAll('a,button,input,textarea,select,[role=button],[onclick]'));
            var low = t.trim().toLowerCase();
            el = all.find(function(e){
              var txt = (e.innerText || e.value || e.getAttribute('aria-label') || e.placeholder || '').trim().toLowerCase();
              return txt === low;
            }) || all.find(function(e){
              var txt = (e.innerText || e.value || e.getAttribute('aria-label') || '').trim().toLowerCase();
              return txt.indexOf(low) !== -1;
            });
          }
          if (!el) return JSON.stringify({ok:false, msg:"ما لقيت العنصر: " + t});
          el.scrollIntoView({block:'center'});
          el.focus();
          el.click();
          return JSON.stringify({ok:true, msg:(el.tagName || '') + ' ' + ((el.innerText||'')+'').slice(0,40)});
        })()
        """ % target_js
        val = self.evaluate(js)
        try:
            res = json.loads(val)
        except Exception:
            res = {"ok": False, "msg": "ما قدرت أضغط"}
        return res.get("msg") or ("تم الضغط" if res.get("ok") else "ما لقيت العنصر")

    def type_text(self, target, value):
        target_js = json.dumps(target or "", ensure_ascii=False)
        value_js = json.dumps(value or "", ensure_ascii=False)
        js = """
        (function(){
          var sel = %s, val = %s;
          var el = null;
          if (sel) { try { el = document.querySelector(sel); } catch(e) {} }
          if (!el) el = document.activeElement;
          if (!el) return JSON.stringify({ok:false, msg:"ما فيه حقل للكتابة"});
          el.focus();
          try {
            var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'INPUT' ? HTMLInputElement.prototype : null;
            if (proto) {
              var setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
              setter.call(el, val);
            } else { el.textContent = val; }
          } catch(e) { el.value = val; }
          el.dispatchEvent(new Event('input', {bubbles:true}));
          el.dispatchEvent(new Event('change', {bubbles:true}));
          return JSON.stringify({ok:true, msg:"كتبت في الحقل"});
        })()
        """ % (target_js, value_js)
        val = self.evaluate(js)
        try:
            return json.loads(val).get("msg") or "كتبت"
        except Exception:
            return "كتبت النص"

    def press_enter(self):
        self.cmd("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
        self.cmd("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
        return "ضغطت Enter"

    def back(self):
        self.evaluate("history.back()")
        return "رجعت للصفحة السابقة"

    def screenshot(self, save_dir=None):
        r = self.cmd("Page.captureScreenshot", {"format": "png"})
        data = base64.b64decode(r.get("data") or "")
        d = save_dir or os.path.join(os.path.expanduser("~"), "Pictures", "DazaiScreenshots")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, time.strftime("page-%Y%m%d-%H%M%S.png"))
        with open(path, "wb") as f:
            f.write(data)
        return path

    def _kill(self):
        p = self.proc
        self.proc = None
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None
        if p is not None and p.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                                   capture_output=True, timeout=15)
                else:
                    p.kill()
            except Exception:
                pass

    def close(self):
        with self.lock:
            if self.ws is not None:
                try:
                    self.ws.send_text(json.dumps({"id": 999999, "method": "Browser.close", "params": {}}))
                    time.sleep(0.4)
                except Exception:
                    pass
            self._kill()
            return "أغلقت المتصفح الخاص بالكامل"


BROWSER = BrowserController()


def _shutdown_browser():
    try:
        BROWSER._kill()
    except Exception:
        pass


atexit.register(_shutdown_browser)
