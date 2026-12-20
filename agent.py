# -*- coding: utf-8 -*-
"""مساعد سطح المكتب v2 — واجهة ويب محلية جميلة + عدة مزوّدات ذكاء + أدوات تتحكم في الجهاز."""
import base64, ctypes, io, json, os, re, socket, subprocess, sys, threading, time, urllib.parse, urllib.request, urllib.error, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = "DazaiDesktop"
CFG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP)
CFG_FILE = os.path.join(CFG_DIR, "config.json")
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

DEFAULT_CFG = {"provider": "gemini", "keys": {}, "model": "", "theme": "midnight", "allow_mouse": True}

PROVIDERS = {
    "gemini": {"name": "Google Gemini", "base": "https://generativelanguage.googleapis.com/v1beta",
               "key_url": "https://aistudio.google.com/apikey"},
    "openrouter": {"name": "OpenRouter", "base": "https://openrouter.ai/api/v1",
                   "key_url": "https://openrouter.ai/keys"},
    "groq": {"name": "Groq", "base": "https://api.groq.com/openai/v1",
             "key_url": "https://console.groq.com/keys"},
    "openai": {"name": "OpenAI", "base": "https://api.openai.com/v1",
               "key_url": "https://platform.openai.com/api-keys"},
    "anthropic": {"name": "Anthropic Claude", "base": "https://api.anthropic.com/v1",
                  "key_url": "https://console.anthropic.com/settings/keys"},
}

SYSTEM = (
    "أنت مساعد ذكي يتحكم في جهاز المستخدم (ويندوز): تنفّذ أوامر PowerShell، تقرأ وتكتب الملفات، "
    "تتعامل مع الفأرة ولوحة المفاتيح، تلتقط صور الشاشة، وتفتح الروابط. "
    "أجب بالعربية بإيجاز، واشرح ما ستفعله قبل كل أداة. لا تنفّذ أمرًا مدمّرًا إلا بعد تنبيه المستخدم."
)


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            d = json.load(f)
        cfg.update({k: v for k, v in d.items() if v is not None})
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(CFG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)


def post(url, payload, headers=None, timeout=180):
    data = json.dumps(payload).encode("utf-8")
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def run_command(command, cwd=None):
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", command], cwd=cwd or None,
                           capture_output=True, text=True, timeout=120)
        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
        return (out.strip() or "(بدون ناتج)")[:8000]
    except subprocess.TimeoutExpired:
        return "انتهى الوقت (120 ثانية)"
    except Exception as e:
        return "خطأ: " + str(e)


def mouse_move(x, y):
    ctypes.windll.user32.SetCursorPos(int(x), int(y))
    return "انتقل المؤشر إلى %s,%s" % (x, y)


def mouse_click(button="left", double=False):
    u = ctypes.windll.user32
    down, up = (0x0002, 0x0004) if button == "left" else (0x0008, 0x0010)
    for _ in range(2 if double else 1):
        u.mouse_event(down, 0, 0, 0, 0)
        u.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.08)
    return "تم الضغط (%s)%s" % (button, " مرتين" if double else "")


def type_text(text):
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $input"], input=text, text=True)
    u = ctypes.windll.user32
    u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(0x56, 0, 0, 0)
    u.keybd_event(0x56, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)
    return "تم لصق النص"


def screenshot():
    try:
        from PIL import ImageGrab
    except Exception:
        return "التصوير غير متوفر في هذا الإصدار"
    p = os.path.join(CFG_DIR, "screenshot.png")
    os.makedirs(CFG_DIR, exist_ok=True)
    ImageGrab.grab().save(p)
    return "حفظت الصورة في " + p


def do_tool(name, a):
    if name == "run_command":
        return run_command(a.get("command", ""), a.get("cwd"))
    if name == "list_dir":
        try:
            return "\n".join(os.listdir(a.get("path", "."))[:300])
        except Exception as e:
            return "خطأ: " + str(e)
    if name == "read_file":
        try:
            return open(a.get("path", ""), encoding="utf-8", errors="replace").read()[:8000]
        except Exception as e:
            return "خطأ: " + str(e)
    if name == "write_file":
        try:
            p = a.get("path", "")
            os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
            open(p, "w", encoding="utf-8").write(a.get("content", ""))
            return "تمت الكتابة: " + p
        except Exception as e:
            return "خطأ: " + str(e)
    if name == "mouse_move":
        return mouse_move(a.get("x", 0), a.get("y", 0))
    if name == "mouse_click":
        return mouse_click(a.get("button", "left"), bool(a.get("double", False)))
    if name == "type_text":
        return type_text(a.get("text", ""))
    if name == "screenshot":
        return screenshot()
    if name == "open_url":
        webbrowser.open(a.get("url", ""))
        return "فتحت الرابط"
    return "أداة غير معروفة: " + name


def gemini_tools():
    def decl(n, d, props, req):
        return {"name": n, "description": d, "parameters": {"type": "OBJECT", "properties": props, "required": req}}
    S = {"type": "STRING"}
    N = {"type": "NUMBER"}
    B = {"type": "BOOLEAN"}
    return [{"functionDeclarations": [
        decl("run_command", "تنفيذ أمر PowerShell", {"command": S, "cwd": S}, ["command"]),
        decl("list_dir", "عرض محتويات مجلد", {"path": S}, ["path"]),
        decl("read_file", "قراءة ملف نصي", {"path": S}, ["path"]),
        decl("write_file", "كتابة ملف", {"path": S, "content": S}, ["path", "content"]),
        decl("mouse_move", "تحريك مؤشر الفأرة إلى إحداثيات", {"x": N, "y": N}, ["x", "y"]),
        decl("mouse_click", "الضغط بزر الفأرة", {"button": S, "double": B}, []),
        decl("type_text", "كتابة نص في المكان النشط", {"text": S}, ["text"]),
        decl("screenshot", "التقاط صورة للشاشة", {}, []),
        decl("open_url", "فتح رابط في المتصفح", {"url": S}, ["url"]),
    ]}]


OAI_TOOLS = [{"type": "function", "function": {
    "name": t["name"], "description": t["description"], "parameters": t["parameters"]}}
    for t in gemini_tools()[0]["functionDeclarations"]]

ANTH_TOOLS = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
              for t in gemini_tools()[0]["functionDeclarations"]]


def list_models(cfg, provider):
    key = (cfg.get("keys") or {}).get(provider, "")
    p = PROVIDERS[provider]
    out = []
    if not key:
        return []
    if provider == "gemini":
        d = get(p["base"] + "/models?key=" + urllib.parse.quote(key) + "&pageSize=100")
        for m in d.get("models", []):
            name = m["name"].split("/")[-1]
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            out.append({"id": name, "name": name,
                        "tools": name.startswith(("gemini-1.5", "gemini-2")), "files": True})
    elif provider == "anthropic":
        d = get(p["base"] + "/models", {"x-api-key": key, "anthropic-version": "2023-06-01"})
        for m in d.get("data", []):
            out.append({"id": m["id"], "name": m.get("display_name", m["id"]), "tools": True, "files": True})
    else:
        d = get(p["base"] + "/models", {"Authorization": "Bearer " + key})
        for m in d.get("data", []):
            mid = m.get("id", "")
            params = m.get("supported_parameters") or []
            tools = True if not params else ("tools" in params)
            files = ("vision" in str(params)) or ("image" in mid) or ("vision" in mid) or ("vl" in mid)
            out.append({"id": mid, "name": m.get("name") or mid, "tools": tools, "files": files})
        out.sort(key=lambda x: x["id"])
    return out[:300]


def chat_gemini(cfg, model, hist, attachments):
    key = (cfg["keys"] or {}).get("gemini", "")
    url = "%s/models/%s:generateContent?key=%s" % (PROVIDERS["gemini"]["base"], model, urllib.parse.quote(key))
    contents = []
    for h in hist:
        parts = [{"text": h.get("text", "")}]
        for att in h.get("files", []) or []:
            if att.get("mime", "").startswith("image/"):
                parts.append({"inline_data": {"mime_type": att["mime"], "data": att["data"]}})
        contents.append({"role": "user" if h["role"] == "user" else "model", "parts": parts})
    log = []
    for _ in range(10):
        d = post(url, {"system_instruction": {"parts": [{"text": SYSTEM}]}, "contents": contents,
                       "tools": gemini_tools(), "generationConfig": {"temperature": 0.4}})
        cand = (d.get("candidates") or [{}])[0]
        parts = ((cand.get("content") or {}).get("parts") or [])
        calls = [x["functionCall"] for x in parts if "functionCall" in x]
        texts = [x.get("text", "") for x in parts if x.get("text")]
        if not calls:
            return "".join(texts).strip() or "(رد فارغ)", log
        contents.append({"role": "model", "parts": parts})
        resp = []
        for c in calls:
            r = do_tool(c["name"], c.get("args") or {})
            log.append({"name": c["name"], "args": c.get("args") or {}, "result": str(r)[:300]})
            resp.append({"functionResponse": {"name": c["name"], "response": {"result": r}}})
        contents.append({"role": "user", "parts": resp})
    return "توقفت بعد 10 خطوات", log


def chat_openai_like(cfg, provider, model, hist):
    key = (cfg.get("keys") or {}).get(provider, "")
    base = PROVIDERS[provider]["base"]
    msgs = [{"role": "system", "content": SYSTEM}]
    for h in hist:
        if h["role"] == "user":
            content = [{"type": "text", "text": h.get("text", "")}]
            for att in h.get("files", []) or []:
                if att.get("mime", "").startswith("image/"):
                    content.append({"type": "image_url",
                                    "image_url": {"url": "data:%s;base64,%s" % (att["mime"], att["data"])}})
            msgs.append({"role": "user", "content": content})
        else:
            msgs.append({"role": "assistant", "content": h.get("text", "")})
    log = []
    for _ in range(10):
        d = post(base + "/chat/completions", {"model": model, "messages": msgs, "tools": OAI_TOOLS,
                                              "temperature": 0.4},
                 {"Authorization": "Bearer " + key})
        m = (d.get("choices") or [{}])[0].get("message", {})
        tcs = m.get("tool_calls") or []
        if not tcs:
            return (m.get("content") or "").strip() or "(رد فارغ)", log
        msgs.append(m)
        for tc in tcs:
            fn = tc["function"]
            args = {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                pass
            r = do_tool(fn["name"], args)
            log.append({"name": fn["name"], "args": args, "result": str(r)[:300]})
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": str(r)})
    return "توقفت بعد 10 خطوات", log


def chat_anthropic(cfg, model, hist):
    key = (cfg.get("keys") or {}).get("anthropic", "")
    msgs = []
    for h in hist:
        blocks = [{"type": "text", "text": h.get("text", "")}]
        for att in h.get("files", []) or []:
            if att.get("mime", "").startswith("image/"):
                blocks.append({"type": "image", "source": {"type": "base64", "media_type": att["mime"],
                                                            "data": att["data"]}})
        msgs.append({"role": h["role"], "content": blocks})
    log = []
    for _ in range(10):
        d = post(PROVIDERS["anthropic"]["base"] + "/messages",
                 {"model": model, "max_tokens": 2000, "system": SYSTEM, "messages": msgs,
                  "tools": ANTH_TOOLS}, {"x-api-key": key, "anthropic-version": "2023-06-01"})
        content = d.get("content") or []
        uses = [c for c in content if c.get("type") == "tool_use"]
        texts = [c.get("text", "") for c in content if c.get("type") == "text"]
        if not uses:
            return "".join(texts).strip() or "(رد فارغ)", log
        msgs.append({"role": "assistant", "content": content})
        res = []
        for u in uses:
            r = do_tool(u["name"], u.get("input") or {})
            log.append({"name": u["name"], "args": u.get("input") or {}, "result": str(r)[:300]})
            res.append({"type": "tool_result", "tool_use_id": u["id"], "content": str(r)})
        msgs.append({"role": "user", "content": res})
    return "توقفت بعد 10 خطوات", log


HIST = []
LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "ui.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if self.path.startswith("/api/state"):
            cfg = load_cfg()
            return self._send(200, json.dumps({"cfg": cfg, "providers": PROVIDERS}, ensure_ascii=False))
        if self.path.startswith("/api/models"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            prov = (q.get("provider") or ["gemini"])[0]
            try:
                ms = list_models(load_cfg(), prov)
                return self._send(200, json.dumps({"models": ms}, ensure_ascii=False))
            except Exception as e:
                return self._send(200, json.dumps({"models": [], "error": str(e)}, ensure_ascii=False))
        return self._send(404, "{}")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            body = {}
        if self.path == "/api/config":
            cfg = load_cfg()
            for k in ("provider", "model", "theme", "allow_mouse"):
                if k in body:
                    cfg[k] = body[k]
            if "keys" in body and isinstance(body["keys"], dict):
                keys = dict(cfg.get("keys") or {})
                keys.update({k: v for k, v in body["keys"].items() if v is not None})
                cfg["keys"] = keys
            save_cfg(cfg)
            return self._send(200, json.dumps({"ok": True, "cfg": cfg}, ensure_ascii=False))
        if self.path == "/api/reset":
            with LOCK:
                del HIST[:]
            return self._send(200, json.dumps({"ok": True}))
        if self.path == "/api/chat":
            text = (body.get("text") or "").strip()
            files = body.get("files") or []
            if not text and not files:
                return self._send(200, json.dumps({"reply": "اكتب شيئًا أو أرفق ملفًا.", "tools": []}, ensure_ascii=False))
            cfg = load_cfg()
            prov = cfg.get("provider") or "gemini"
            model = cfg.get("model") or ""
            if not model:
                return self._send(200, json.dumps({"reply": "اختر نموذجًا من الإعدادات أولًا.", "tools": []}, ensure_ascii=False))
            if not (cfg.get("keys") or {}).get(prov):
                return self._send(200, json.dumps({"reply": "حط مفتاح المزوّد (%s) في الإعدادات." % prov, "tools": []}, ensure_ascii=False))
            with LOCK:
                HIST.append({"role": "user", "text": text, "files": files})
                try:
                    if prov == "gemini":
                        reply, log = chat_gemini(cfg, model, HIST, files)
                    elif prov == "anthropic":
                        reply, log = chat_anthropic(cfg, model, HIST)
                    else:
                        reply, log = chat_openai_like(cfg, prov, model, HIST)
                    HIST.append({"role": "assistant", "text": reply, "files": []})
                except urllib.error.HTTPError as e:
                    detail = e.read().decode("utf-8", "ignore")[:300]
                    reply, log = "HTTP %s: %s" % (e.code, detail), []
                except Exception as e:
                    reply, log = "خطأ: " + str(e), []
            return self._send(200, json.dumps({"reply": reply, "tools": log}, ensure_ascii=False))
        return self._send(404, "{}")


def main():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % port
    for exe in ("msedge.exe", "chrome.exe"):
        for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LocalAppData", "")):
            for sub in ("Microsoft\\Edge\\Application\\", "Google\\Chrome\\Application\\"):
                p = os.path.join(base, sub, exe)
                if base and os.path.exists(p):
                    subprocess.Popen([p, "--app=" + url, "--window-size=1040,760"])
                    srv.serve_forever()
                    return
    webbrowser.open(url)
    srv.serve_forever()


if __name__ == "__main__":
    main()
