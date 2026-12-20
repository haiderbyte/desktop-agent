# -*- coding: utf-8 -*-
"""مساعد سطح المكتب — وكيل ذكاء اصطناعي يتحكم في جهاز ويندوز (أوامر طرفية وملفات).
يعمل بمفتاح Google Gemini المجاني. واجهة عربية RTL بسيطة."""
import json, os, subprocess, sys, threading, urllib.request, urllib.error
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, scrolledtext

APP = "DazaiDesktop"
CFG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP)
CFG_FILE = os.path.join(CFG_DIR, "config.json")
DEFAULT_MODEL = "gemini-2.5-flash"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

SYSTEM = (
    "أنت مساعد ذكي يشتغل داخل جهاز المستخدم (ويندوز) ويتحكم فيه: ينفّذ أوامر الطرفية، "
    "يقرأ ويكتب الملفات، ويستعرض المجلدات. أنت تقع في بيئة ويندوز وتعرف أوامر PowerShell وcmd. "
    "شرح خطواتك بالعربية باختصار. لا تنفّذ أمرًا خطيرًا (حذف واسع، فورمات، إيقاف النظام) إلا بعد تنبيه المستخدم. "
    "عندما تحتاج أداة استدعها، وأعد النتيجة للمستخدم بلغة واضحة."
)

TOOLS = [{
    "functionDeclarations": [
        {"name": "run_command", "description": "تنفيذ أمر في الطرفية (PowerShell) على جهاز المستخدم وإرجاع الناتج.",
         "parameters": {"type": "OBJECT", "properties": {
             "command": {"type": "STRING", "description": "الأمر المطلوب تنفيذه"},
             "cwd": {"type": "STRING", "description": "مجلد العمل (اختياري)"}}, "required": ["command"]}},
        {"name": "read_file", "description": "قراءة محتوى ملف نصي.",
         "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
        {"name": "write_file", "description": "إنشاء أو تعديل ملف نصي بمحتوى معيّن.",
         "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "content": {"type": "STRING"}},
             "required": ["path", "content"]}},
        {"name": "list_dir", "description": "عرض محتويات مجلد.",
         "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
    ]
}]


def load_cfg():
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(cfg):
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(CFG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)


def post_json(url, payload, timeout=120):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def run_command(command, cwd=None):
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                           cwd=cwd or None, capture_output=True, text=True,
                           timeout=90, shell=False)
        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
        out = out.strip()
        return out[:6000] if out else "(بدون ناتج)"
    except subprocess.TimeoutExpired:
        return "انتهى الوقت (90 ثانية) والأمر لسه شغال"
    except Exception as e:
        return "خطأ: " + str(e)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("مساعد سطح المكتب")
        self.geometry("820x620")
        self.minsize(640, 480)
        self.cfg = load_cfg()
        self.contents = []
        self.busy = False

        bar = ttk.Frame(self, padding=6)
        bar.pack(fill="x")
        self.status = tk.StringVar(value="جاهز")
        ttk.Label(bar, textvariable=self.status).pack(side="right")
        ttk.Button(bar, text="الإعدادات", command=self.settings).pack(side="left")
        ttk.Button(bar, text="محادثة جديدة", command=self.new_chat).pack(side="left", padx=6)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.log = scrolledtext.ScrolledText(body, wrap="word", state="disabled",
                                             font=("Segoe UI", 11), bg="#121412", fg="#e8e8e2",
                                             insertbackground="#e8e8e2", relief="flat", padx=10, pady=10)
        self.log.pack(fill="both", expand=True)
        self.log.tag_config("user", foreground="#8fd3ff")
        self.log.tag_config("bot", foreground="#e8e8e2")
        self.log.tag_config("tool", foreground="#8d9288")
        self.log.tag_config("err", foreground="#ff8a8a")

        row = ttk.Frame(self, padding=(8, 0, 8, 8))
        row.pack(fill="x")
        self.entry = tk.Text(row, height=2, font=("Segoe UI", 11), wrap="word",
                             bg="#1b1f1b", fg="#e8e8e2", insertbackground="#e8e8e2",
                             relief="flat", padx=8, pady=6)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self.on_enter)
        self.sendbtn = ttk.Button(row, text="إرسال", command=self.send)
        self.sendbtn.pack(side="left", padx=(8, 0))

        self.add("مرحبًا! أنا مساعدك على هذا الجهاز.\nاكتب طلبك (مثال: اعرض الملفات في سطح المكتب، أو شغّل calculator).", "bot")
        if not self.cfg.get("key"):
            self.after(400, self.settings)

    def add(self, text, tag):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def on_enter(self, e):
        if not (e.state & 0x0001):
            self.send()
            return "break"

    def settings(self):
        k = simpledialog.askstring("الإعدادات", "مفتاح Google Gemini API (من aistudio.google.com/apikey):",
                                   initialvalue=self.cfg.get("key", ""), show="*", parent=self)
        if k is not None:
            self.cfg["key"] = k.strip()
            self.cfg.setdefault("model", DEFAULT_MODEL)
            save_cfg(self.cfg)
            self.status.set("تم حفظ المفتاح")

    def new_chat(self):
        self.contents = []
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.add("محادثة جديدة. اسألني عن أي شي في جهازك.", "bot")

    def send(self):
        if self.busy:
            return
        text = self.entry.get("1.0", "end").strip()
        if not text:
            return
        self.entry.delete("1.0", "end")
        self.add("أنت: " + text, "user")
        self.contents.append({"role": "user", "parts": [{"text": text}]})
        self.busy = True
        self.sendbtn.configure(state="disabled")
        self.status.set("أفكر…")
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        try:
            for _ in range(12):
                data = self.ask()
                cand = (data.get("candidates") or [{}])[0]
                parts = ((cand.get("content") or {}).get("parts") or [])
                calls = [p["functionCall"] for p in parts if "functionCall" in p]
                texts = [p.get("text", "") for p in parts if p.get("text")]
                if texts and not calls:
                    self.add("المساعد: " + "".join(texts).strip(), "bot")
                    self.contents.append({"role": "model", "parts": [{"text": "".join(texts)}]})
                    break
                if not calls:
                    self.add("(رد فارغ)", "tool")
                    break
                self.contents.append({"role": "model", "parts": parts})
                results = []
                for c in calls:
                    out = self.exec_tool(c["name"], c.get("args") or {})
                    results.append({"functionResponse": {"name": c["name"], "response": {"result": out}}})
                self.contents.append({"role": "user", "parts": results})
            else:
                self.add("توقفت بعد 12 خطوة", "tool")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")[:400]
            self.add("HTTP %s %s" % (e.code, body), "err")
        except Exception as e:
            self.add(str(e), "err")
        finally:
            self.busy = False
            self.after(0, lambda: (self.sendbtn.configure(state="normal"), self.status.set("جاهز")))

    def ask(self):
        key = self.cfg.get("key") or ""
        model = self.cfg.get("model") or DEFAULT_MODEL
        url = API_URL.format(model=model, key=key)
        payload = {"system_instruction": {"parts": [{"text": SYSTEM}]},
                   "contents": self.contents, "tools": [TOOLS],
                   "generationConfig": {"temperature": 0.4}}
        return post_json(url, payload)

    def confirm(self, title, body):
        box = {"ok": False}
        ev = threading.Event()

        def show():
            box["ok"] = messagebox.askyesno(title, body, parent=self)
            ev.set()
        self.after(0, show)
        ev.wait()
        return box["ok"]

    def exec_tool(self, name, args):
        if name == "run_command":
            cmd = args.get("command", "")
            cwd = args.get("cwd") or None
            self.add("⚙ أمر: " + cmd, "tool")
            if not self.confirm("تنفيذ أمر", "تنفيذ هذا الأمر؟\n\n" + cmd):
                return "رفض المستخدم تنفيذ الأمر"
            out = run_command(cmd, cwd)
            self.add("↳ " + out[:600], "tool")
            return out
        if name == "read_file":
            p = args.get("path", "")
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    t = f.read()
                self.add("⚙ قراءة: " + p, "tool")
                return t[:8000]
            except Exception as e:
                return "خطأ: " + str(e)
        if name == "write_file":
            p = args.get("path", "")
            c = args.get("content", "")
            self.add("⚙ كتابة: " + p, "tool")
            if not self.confirm("كتابة ملف", "إنشاء/تعديل هذا الملف؟\n\n" + p):
                return "رفض المستخدم كتابة الملف"
            try:
                os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(c)
                return "تمت الكتابة (%d حرف)" % len(c)
            except Exception as e:
                return "خطأ: " + str(e)
        if name == "list_dir":
            p = args.get("path", ".")
            try:
                items = os.listdir(p)
                self.add("⚙ مجلد: " + p, "tool")
                return "\n".join(items[:300]) or "(فارغ)"
            except Exception as e:
                return "خطأ: " + str(e)
        return "أداة غير معروفة: " + name


if __name__ == "__main__":
    App().mainloop()
