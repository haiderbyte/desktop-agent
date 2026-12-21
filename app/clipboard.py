# -*- coding: utf-8 -*-
"""مراقب الحافظة الذكي: يقترح لخّص/ترجم/افتح عند نسخ نص مهم، وما ينفّذ شي لحاله."""
import ctypes
import ctypes.wintypes as wt
import os
import re
import threading
import time

IS_WIN = os.name == "nt"
_API = {"user32": None, "kernel32": None}


def _win_api():
    if _API["user32"] is None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_int
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = ctypes.c_int
        user32.GetClipboardData.argtypes = [ctypes.c_uint]
        user32.GetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_int
        _API["user32"] = user32
        _API["kernel32"] = kernel32
    return _API["user32"], _API["kernel32"]


def _get_clipboard_text():
    if not IS_WIN:
        return ""
    try:
        user32, kernel32 = _win_api()
        if not user32.OpenClipboard(None):
            return ""
        try:
            CF_UNICODETEXT = 13
            handle = user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr)
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
    except Exception:
        return ""


def _looks_like_code(text):
    markers = ("function ", "const ", "def ", "class ", "import ", "#include", "SELECT ",
               "<html", "console.log", "=>", "{\n")
    return any(m in text for m in markers) and len(text) > 40


def _suggestions(text):
    t = (text or "").strip()
    acts = []
    if re.match(r"^https?://\S+$", t):
        acts.append({"label": "افتح الرابط", "kind": "tool", "tool": "open_url", "args": {"url": t}})
        acts.append({"label": "لخّص الصفحة", "kind": "chat", "text": "لخّص لي هذي الصفحة: " + t})
        return acts
    if _looks_like_code(t):
        acts.append({"label": "اشرح الكود", "kind": "chat", "text": "اشرح لي هذا الكود ببساطة:\n" + t[:3000]})
        acts.append({"label": "ترجم الكود/التعليقات", "kind": "chat", "text": "ترجم شرح هذا الكود للعربية:\n" + t[:3000]})
        return acts
    if len(t) > 120:
        acts.append({"label": "لخّص", "kind": "chat", "text": "لخّص هذا النص:\n" + t[:4000]})
        acts.append({"label": "ترجم للعربية", "kind": "chat", "text": "ترجم هذا النص للعربية:\n" + t[:4000]})
        if re.match(r"^[A-Za-z\s.,!?'\"-]+$", t):
            acts.append({"label": "ترجم للإنجليزي", "kind": "chat", "text": "Translate to English:\n" + t[:4000]})
    return acts


def start_clipboard_watcher(emit, should_run):
    if not IS_WIN:
        return

    def loop():
        last = ""
        last_sent = 0.0
        while True:
            time.sleep(1.6)
            try:
                if not should_run():
                    continue
                text = _get_clipboard_text()
                if not text:
                    continue
                if text == last:
                    continue
                last = text
                acts = _suggestions(text)
                if not acts or time.time() - last_sent < 3:
                    continue
                last_sent = time.time()
                emit({
                    "type": "clipboard",
                    "preview": text.strip().replace("\n", " ")[:140],
                    "actions": acts,
                })
            except Exception:
                continue

    threading.Thread(target=loop, daemon=True).start()
