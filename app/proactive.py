# -*- coding: utf-8 -*-
"""الوضع الاستباقي (مثل AYO): كل دورة يقرأ عنوان النافذة الحالية فقط (بدون صورة ولا إرسال)،
وإذا كان السياق يستاهل (VS Code أو متصفح باحتمال كود/خطأ واضح) يأخذ لقطة ويقترح اقتراحًا
واحدًا فقط ببطاقة «سويه» و«ليس الآن». ما يقترح مرتين لنفس الحالة، وما يزعج أثناء الألعاب.
"""
import base64
import ctypes
import os
import re
import tempfile
import threading
import time

from app import desktop, providers
from app.config import load_config

IS_WIN = os.name == "nt"

# كلمات ألعاب معروفة (اسم العملية أو عنوان النافذة) — لا اقتراحات أثناءها
GAME_KEYWORDS = (
    "valorant", "league of legends", "dota", "counter-strike", "cs2", "csgo", "pubg",
    "fortnite", "minecraft", "roblox", "fifa", "ea sports", "call of duty", "warzone",
    "free fire", "among us", "genshin", "honkai", "resident evil", "need for speed",
    "grand theft auto", "rocket league", "apex legends", "overwatch", "hearthstone",
    "world of warcraft", "elden ring", "cyberpunk 2077", "god of war",
    "brawlhalla", "clash royale", "clash of clans", "battle.net",
)

CODE_APPS = (
    "code", "code.exe", "cursor", "cursor.exe", "vscodium", "vscodium.exe",
    "windsurf", "windsurf.exe", "devenv", "devenv.exe", "pycharm64", "idea64",
    "webstorm64", "sublime_text", "notepad++",
)
BROWSER_APPS = (
    "chrome", "chrome.exe", "msedge", "msedge.exe", "firefox", "firefox.exe",
    "brave", "brave.exe", "opera", "opera.exe", "vivaldi", "vivaldi.exe",
    "arc", "arc.exe",
)
CODE_WORDS = (
    "visual studio code", "vs code", "cursor", "vscodium", "windsurf",
    "github", "stack overflow", "stackoverflow", "traceback", "exception",
    "syntaxerror", "typeerror", "referenceerror", "importerror", "modulenotfound",
    "build failed", "compile error", ".py", ".js", ".ts", ".tsx", ".jsx",
    ".html", ".css", "python", "javascript", "typescript", "react", "node.js",
    "npm", "api docs", "documentation", "debug", "خطأ", "كود", "برمجة",
)
CLEAR_ERROR_WORDS = ("error", "failed", "500", "404", "خطأ", "فشل")


class _ProactiveState:
    def __init__(self):
        self.lock = threading.Lock()
        self.last_check = 0.0
        self.last_sig = ""
        self.seen = set()
        self.last_suggest_at = 0.0
        self.pending = {}
        self.counter = 0
        self.last_title = ""
        self.last_process = ""
        self.last_status = "off"


ST = _ProactiveState()


def active_window():
    """يرجع (عنوان النافذة الحالية, اسم العملية) — بدون صورة وبدون إرسال أي شيء."""
    if not IS_WIN:
        return "", ""
    try:
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32.GetForegroundWindow.restype = wintypes.HWND
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "", ""
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 2)
        user32.GetWindowTextW(hwnd, buf, length + 2)
        title = (buf.value or "").strip()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc = ""
        if pid.value:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if h:
                try:
                    pbuf = ctypes.create_unicode_buffer(1024)
                    size = wintypes.DWORD(1024)
                    if kernel32.QueryFullProcessImageNameW(h, 0, pbuf, ctypes.byref(size)):
                        proc = os.path.basename(pbuf.value)
                finally:
                    try:
                        kernel32.CloseHandle(h)
                    except Exception:
                        pass
        return title, proc
    except Exception:
        return "", ""


def is_game(title, proc=""):
    text = ((title or "") + " " + (proc or "")).lower()
    return any(k in text for k in GAME_KEYWORDS)


def is_browser(title, proc=""):
    p = (proc or "").lower()
    t = (title or "").lower()
    if p in BROWSER_APPS:
        return True
    return any(b in t for b in ("google chrome", "microsoft edge", "mozilla firefox", "brave", "opera"))


def is_worthy(title, proc=""):
    """هل سياق الشاشة يستاهل اقتراحًا؟ عنوان فقط — بدون أي صورة."""
    title = (title or "").strip()
    if not title:
        return False
    if is_game(title, proc):
        return False
    t = title.lower()
    p = (proc or "").lower()
    if p in CODE_APPS or any(k in t for k in ("visual studio code", "vs code", "vscodium", "windsurf")):
        return True
    if is_browser(title, proc):
        if any(w in t for w in CODE_WORDS):
            return True
        if any(w in t for w in CLEAR_ERROR_WORDS) and any(
                w in t for w in ("python", "js", "code", "api", "github", "stack", "exception", "traceback", "search", "خطأ")):
            return True
    return False


def state_signature(title, proc=""):
    return ((proc or "").lower() + "|" + re.sub(r"\s+", " ", str(title or "")).strip().lower())


def _ask_model(cfg, title, image_b64):
    """يسأل النموذج عن اقتراح واحد فقط من لقطة الشاشة."""
    prov = cfg.get("provider") or "gemini"
    model = (cfg.get("model") or "").strip()
    if not model:
        return ""
    prompt = (
        "أنت مساعد استباقي على سطح مكتب المستخدم. عنوان النافذة الحالية: «%s».\n"
        "انظر إلى لقطة الشاشة: إذا كان المستخدم يكتب كودًا أو يواجه خطأً واضحًا ويمكنك تقديم "
        "مساعدة واحدة مفيدة ومحددة وقابلة للتنفيذ، فاكتب الاقتراح في سطر واحد قصير بالعربية "
        "يبدأ بفعل أمر (مثل: «أشرح لك الخطأ» أو «أصلح هذا السطر» أو «أفتح لك التوثيق»).\n"
        "إذا لم يكن هناك ما يستاهل أو الشاشة عادية فاكتب فقط: لا شيء.\n"
        "بدون إيموجي وبدون مقدمات." % str(title or "")[:160]
    )
    try:
        res = providers.generate(
            prov, model,
            [{"role": "user", "text": prompt, "images": [{"mime": "image/png", "data": image_b64}]}],
            tools=None,
            system="أنت مساعد استباقي مختصر. تقترح اقتراحًا واحدًا فقط أو تكتب «لا شيء». بدون إيموجي.",
            key=providers.get_key(cfg, prov),
            base=providers.get_base(cfg, prov),
            headers=providers.auth_headers(cfg, prov),
        )
        text = (res.get("text") or "").strip()
    except Exception:
        return ""
    text = re.sub(r"^[\-\*\d\.\s]+", "", text).strip().strip('"').strip("«»")
    if not text or "لا شيء" in text[:20] or len(text) < 8:
        return ""
    return text.split("\n")[0][:300]


def maybe_check(emit, cfg=None, now=None, force=False):
    """دورة فحص واحدة. ترجع عنصر الاقتراح إذا انعرض، وإلا None."""
    now = time.time() if now is None else now
    if cfg is None:
        try:
            cfg = load_config()
        except Exception:
            cfg = {}
    if not cfg.get("proactive", False):
        ST.last_status = "off"
        return None
    if cfg.get("gaming_mode", False):
        ST.last_status = "gaming"
        return None
    try:
        interval = int(cfg.get("proactive_interval", 60) or 60)
    except Exception:
        interval = 60
    if interval not in (30, 60, 120):
        interval = 60
    with ST.lock:
        if not force and (now - ST.last_check) < interval:
            return None
        ST.last_check = now
    title, proc = active_window()
    ST.last_title = title
    ST.last_process = proc
    if is_game(title, proc):
        ST.last_status = "game"
        ST.last_sig = ""
        return None
    if not is_worthy(title, proc):
        ST.last_status = "idle"
        ST.last_sig = ""
        return None
    sig = state_signature(title, proc)
    if sig == ST.last_sig:
        ST.last_status = "same"
        return None
    if sig in ST.seen:
        ST.last_status = "seen"
        return None
    if now - ST.last_suggest_at < 60:
        ST.last_status = "cooldown"
        return None
    ST.last_sig = sig
    try:
        tmpdir = os.path.join(tempfile.gettempdir(), "dazai_proactive")
        os.makedirs(tmpdir, exist_ok=True)
        path, err = desktop.screenshot(save_dir=tmpdir)
    except Exception:
        path, err = None, "screenshot_failed"
    if err or not path:
        ST.last_status = "no_screen"
        return None
    try:
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
    except Exception:
        ST.last_status = "no_screen"
        return None
    finally:
        try:
            os.remove(path)
        except Exception:
            pass
    suggestion = _ask_model(cfg, title, b64)
    if not suggestion:
        ST.last_status = "nothing"
        return None
    ST.seen.add(sig)
    ST.last_suggest_at = now
    ST.counter += 1
    sid = "p%d" % ST.counter
    item = {"id": sid, "text": suggestion[:300], "title": (title or "")[:200], "ts": int(now), "state_key": sig}
    ST.pending[sid] = item
    ST.last_status = "suggested"
    try:
        emit({"type": "proactive_suggestion", "id": sid, "text": item["text"],
              "title": item["title"], "ts": item["ts"]})
    except Exception:
        pass
    return item


def resolve(sid, action):
    """قرار المستخدم على بطاقة الاقتراح: accept (سويه) أو dismiss (ليس الآن)."""
    item = ST.pending.pop(str(sid or ""), None)
    if not item:
        return None
    action = str(action or "").strip().lower()
    return {"ok": True, "action": action, "text": item["text"] if action == "accept" else "",
            "title": item.get("title") or ""}
