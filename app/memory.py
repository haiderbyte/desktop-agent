# -*- coding: utf-8 -*-
"""ذاكرة محلية مشفّرة بـDPAPI وجلسة محفوظة، مع تعلّم تلقائي بسيط من كلام المستخدم."""
import base64
import ctypes
import hashlib
import hmac
import json
import os
import re
import threading
import time
import uuid

from app.config import CFG_DIR, ensure_dirs

MEM_FILE = os.path.join(CFG_DIR, "memory.enc")
SESSION_FILE = os.path.join(CFG_DIR, "session.enc")


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.c_void_p)]


_CRYPTO = {"crypt32": None, "kernel32": None}


def _win_crypto():
    if _CRYPTO["crypt32"] is None:
        crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        blob_p = ctypes.POINTER(_BLOB)
        crypt32.CryptProtectData.argtypes = [
            blob_p, ctypes.c_wchar_p, blob_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_uint32, blob_p]
        crypt32.CryptProtectData.restype = ctypes.c_int
        crypt32.CryptUnprotectData.argtypes = [
            blob_p, ctypes.c_void_p, blob_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_uint32, blob_p]
        crypt32.CryptUnprotectData.restype = ctypes.c_int
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        _CRYPTO["crypt32"] = crypt32
        _CRYPTO["kernel32"] = kernel32
    return _CRYPTO["crypt32"], _CRYPTO["kernel32"]


def _protect(data):
    if os.name != "nt" or not data:
        return data
    try:
        crypt32, kernel32 = _win_crypto()
        buf = ctypes.create_string_buffer(data, len(data))
        inp = _BLOB(len(data), ctypes.cast(buf, ctypes.c_void_p))
        out = _BLOB()
        ok = crypt32.CryptProtectData(
            ctypes.byref(inp), "DazaiDesktop", None, None, None, 1, ctypes.byref(out))
        if not ok:
            return data
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)
    except Exception:
        return data


def _unprotect(data):
    if os.name != "nt" or not data:
        return data
    try:
        crypt32, kernel32 = _win_crypto()
        buf = ctypes.create_string_buffer(data, len(data))
        inp = _BLOB(len(data), ctypes.cast(buf, ctypes.c_void_p))
        out = _BLOB()
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(inp), None, None, None, None, 1, ctypes.byref(out))
        if not ok:
            return data
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)
    except Exception:
        return data


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


class MemoryStore:
    def __init__(self):
        self._lock = threading.RLock()
        self.data = {"facts": [], "name": ""}
        self._load()

    def _load(self):
        try:
            with open(MEM_FILE, "rb") as f:
                raw = f.read()
            if not raw:
                return
            obj = json.loads(_unprotect(raw).decode("utf-8"))
            if isinstance(obj, dict):
                self.data["facts"] = obj.get("facts") if isinstance(obj.get("facts"), list) else []
                self.data["name"] = obj.get("name") or ""
        except Exception:
            pass

    def _save(self):
        ensure_dirs()
        try:
            raw = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
            with open(MEM_FILE, "wb") as f:
                f.write(_protect(raw))
        except Exception:
            pass

    @property
    def name(self):
        with self._lock:
            return self.data.get("name") or ""

    def set_name(self, name):
        name = (name or "").strip()[:40]
        with self._lock:
            if name and name != self.data.get("name"):
                self.data["name"] = name
                self._save()
                return True
        return False

    def facts(self):
        with self._lock:
            return list(self.data.get("facts") or [])

    def add_fact(self, text, source="user"):
        text = re.sub(r"\s+", " ", (text or "").strip())[:500]
        if len(text) < 3:
            return None
        with self._lock:
            if any(_norm(f.get("text")) == _norm(text) for f in self.data["facts"]):
                return None
            item = {"id": uuid.uuid4().hex[:10], "text": text, "source": source, "ts": int(time.time())}
            self.data["facts"].append(item)
            self.data["facts"] = self.data["facts"][-300:]
            self._save()
            return item

    def delete_fact(self, fid):
        with self._lock:
            n = len(self.data["facts"])
            self.data["facts"] = [f for f in self.data["facts"] if f.get("id") != fid]
            if len(self.data["facts"]) != n:
                self._save()
                return True
        return False

    def clear(self):
        with self._lock:
            self.data = {"facts": [], "name": self.data.get("name") or ""}
            self._save()

    def search(self, query):
        words = [w for w in _norm(query).split() if len(w) > 1]
        if not words:
            return self.facts()[-20:]
        out = []
        for f in self.facts():
            t = _norm(f.get("text"))
            score = sum(1 for w in words if w in t)
            if score:
                out.append((score, f))
        out.sort(key=lambda x: (-x[0], -x[1].get("ts", 0)))
        return [f for _, f in out[:12]]

    def learn(self, text):
        """يحفظ الاسم والحقائق الصريحة من كلام المستخدم ويعيد ما حُفظ."""
        added = []
        t = (text or "").strip()
        if not t:
            return added
        m = re.search(r"(?:اسمي|إسمي|انا اسمي|أنا اسمي)\s+([^\s،,.!؟\n]{2,20})", t)
        if m:
            name = m.group(1).strip()
            if name and name not in ("وش", "ايش", "مين"):
                self.set_name(name)
        for m in re.finditer(r"(?:تذكر|احفظ|لا تنسى|خليك فاكر|سجل عندك)\s*[:：]?\s*(.{3,200})", t):
            item = self.add_fact(m.group(1), "user")
            if item:
                added.append(item)
        for m in re.finditer(r"(?:^|[،.!\n])\s*((?:أنا|انا)\s+(?:أحب|أكره|أفضل|أسكن|أشتغل|أعمل|أدرس)\s[^.!؟\n]{2,120})", t):
            item = self.add_fact(m.group(1), "user")
            if item:
                added.append(item)
        return added

    def system_context(self, limit=30):
        facts = self.facts()[-limit:]
        lines = []
        if self.name:
            lines.append("اسم المستخدم: " + self.name)
        if facts:
            lines.append("حقائق تتذكرها عن المستخدم:")
            lines.extend("- " + f["text"] for f in facts)
        return "\n".join(lines)


def save_session(history, summary):
    ensure_dirs()
    try:
        raw = json.dumps({"history": history, "summary": summary}, ensure_ascii=False).encode("utf-8")
        with open(SESSION_FILE, "wb") as f:
            f.write(_protect(raw))
    except Exception:
        pass


def load_session():
    try:
        with open(SESSION_FILE, "rb") as f:
            raw = f.read()
        if not raw:
            return [], ""
        obj = json.loads(_unprotect(raw).decode("utf-8"))
        hist = obj.get("history") if isinstance(obj.get("history"), list) else []
        summ = obj.get("summary") or ""
        return hist, summ
    except Exception:
        return [], ""


def set_vault_password(cfg, password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120000)
    cfg["vault"] = {
        "enabled": True,
        "salt": base64.b64encode(salt).decode(),
        "hash": base64.b64encode(digest).decode(),
    }
    return cfg


def clear_vault_password(cfg):
    cfg["vault"] = {"enabled": False, "salt": "", "hash": ""}
    return cfg


def verify_vault_password(cfg, password):
    v = cfg.get("vault") or {}
    if not v.get("enabled"):
        return True
    try:
        salt = base64.b64decode(v.get("salt") or "")
        expect = base64.b64decode(v.get("hash") or "")
        digest = hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), salt, 120000)
        return hmac.compare_digest(digest, expect)
    except Exception:
        return False
