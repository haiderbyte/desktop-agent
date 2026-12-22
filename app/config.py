# -*- coding: utf-8 -*-
"""إعدادات التطبيق ومسارات الملفات (تُحفظ في %APPDATA%\\DazaiDesktop).

الأسرار (مفاتيح المزوّدات وتوكن تيليجرام) تُحفظ مشفّرة بـDPAPI في secrets.enc
ولا تُكتب في config.json أبدًا. على أنظمة غير ويندوز (للتطوير فقط) تُحفظ بلا تشفير.
"""
import copy
import ctypes
import json
import os
import sys
import threading
import uuid

APP_NAME = "DazaiDesktop"


def _here():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


HERE = _here()
CFG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
CFG_FILE = os.path.join(CFG_DIR, "config.json")
SECRETS_FILE = os.path.join(CFG_DIR, "secrets.enc")
UI_FILE = os.path.join(HERE, "ui.html")
FLOAT_FILE = os.path.join(HERE, "float.html")
ASSETS_DIR = os.path.join(HERE, "assets")
USER_HOME = os.path.expanduser("~")

DEFAULT_CONFIG = {
    "version": 5,
    "provider": "gemini",
    "model": "",
    "keys": {},
    "default_provider": "",
    "cloudflare": {"account_id": "", "model": ""},
    "worker": {"url": "", "auth_mode": "bearer", "model": "", "token": ""},
    "fallbacks": [],
    "projects_dir": "",
    "font_size": 15,
    "base_urls": {"custom": ""},
    "custom_models": {},
    "theme": "dazai",
    "allow_mouse": True,
    "persona": True,
    "voice_reply": False,
    "vault": {"enabled": False, "salt": "", "hash": ""},
    "telegram": {"enabled": False, "token": "", "chat_id": ""},
    "monitor": True,
    "clipboard_watch": True,
    "wake_word": True,
    "wake_muted": False,
    "downloads_watch": True,
    "tray": True,
    "proactive": False,
    "proactive_interval": 60,
    "gaming_mode": False,
    "skill_single_approval": False,
    "sound_events": False,
    "onboarding_done": False,
    "macros": [],
    "connectors": {},
}

_SAVE_LOCK = threading.RLock()
_CRYPTO = {"crypt32": None, "kernel32": None}


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.c_void_p)]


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
            ctypes.byref(inp), "DazaiDesktop-Secrets", None, None, None, 1, ctypes.byref(out))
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


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif v is not None:
            out[k] = v
    return out


def ensure_dirs():
    os.makedirs(CFG_DIR, exist_ok=True)


def _load_secrets():
    try:
        with open(SECRETS_FILE, "rb") as f:
            raw = f.read()
        if not raw:
            return {}
        obj = json.loads(_unprotect(raw).decode("utf-8"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _save_secrets(sec):
    ensure_dirs()
    try:
        raw = json.dumps(sec, ensure_ascii=False).encode("utf-8")
        tmp = SECRETS_FILE + ".tmp"
        with open(tmp, "wb") as f:
            f.write(_protect(raw))
        os.replace(tmp, SECRETS_FILE)
    except Exception:
        pass


def _write_config(clean):
    ensure_dirs()
    tmp = CFG_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CFG_FILE)
    except Exception:
        try:
            with open(CFG_FILE, "w", encoding="utf-8") as f:
                json.dump(clean, f, ensure_ascii=False, indent=1)
        except Exception:
            pass


def load_config():
    with _SAVE_LOCK:
        try:
            with open(CFG_FILE, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        cfg = _merge(DEFAULT_CONFIG, data)
        sec = _load_secrets()
        keys = {}
        for pid, val in (sec.get("keys") or {}).items():
            if val:
                keys[str(pid)] = str(val)
        legacy_keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
        for pid, val in legacy_keys.items():
            if val and str(pid) not in keys:
                keys[str(pid)] = str(val)
        cfg["keys"] = keys
        worker = dict(cfg.get("worker") or {})
        wtoken = str(sec.get("worker_token") or "").strip()
        legacy_worker_token = str((data.get("worker") or {}).get("token") or "").strip()
        if not wtoken and legacy_worker_token:
            wtoken = legacy_worker_token
        worker["token"] = wtoken
        mode = str(worker.get("auth_mode") or "bearer").strip().lower()
        worker["auth_mode"] = "x-api-key" if mode == "x-api-key" else "bearer"
        cfg["worker"] = worker
        tg = dict(cfg.get("telegram") or {})
        token = str(sec.get("telegram_token") or "").strip()
        legacy_token = str(((data.get("telegram") or {}).get("token")) or "").strip()
        if not token and legacy_token:
            token = legacy_token
        tg["token"] = token
        cfg["telegram"] = tg
        conns = sec.get("connectors") if isinstance(sec.get("connectors"), dict) else {}
        legacy_conns = data.get("connectors") if isinstance(data.get("connectors"), dict) else {}
        if not conns and legacy_conns:
            conns = legacy_conns
        cfg["connectors"] = conns
        fb_sec = sec.get("fallback_keys") if isinstance(sec.get("fallback_keys"), dict) else {}
        raw_fbs = data.get("fallbacks") if isinstance(data.get("fallbacks"), list) else []
        out_fbs = []
        legacy_fb = {}
        for fb in raw_fbs:
            if not isinstance(fb, dict):
                continue
            item = dict(fb)
            fid = str(item.get("id") or "").strip() or ("fb_" + uuid.uuid4().hex[:8])
            item["id"] = fid
            fb_key = str(fb_sec.get(fid) or "").strip()
            plain_key = str(item.get("key") or "").strip()
            if plain_key and not fb_key:
                fb_key = plain_key
                legacy_fb[fid] = plain_key
            item["key"] = fb_key
            out_fbs.append(item)
        cfg["fallbacks"] = out_fbs[:3]
        if legacy_keys or legacy_token or legacy_conns or legacy_worker_token or legacy_fb:
            # ترحيل: نقل الأسرار من config.json النصي إلى الملف المشفّر
            merged_fb = dict(fb_sec)
            merged_fb.update(legacy_fb)
            _save_secrets({"keys": keys, "telegram_token": token, "connectors": conns,
                           "worker_token": wtoken, "fallback_keys": merged_fb})
            clean = copy.deepcopy(cfg)
            clean.pop("keys", None)
            clean.pop("connectors", None)
            if isinstance(clean.get("telegram"), dict):
                clean["telegram"]["token"] = ""
            if isinstance(clean.get("worker"), dict):
                clean["worker"]["token"] = ""
            for fb in clean.get("fallbacks") or []:
                if isinstance(fb, dict):
                    fb["key"] = ""
            _write_config(clean)
        return cfg


def save_config(cfg):
    with _SAVE_LOCK:
        ensure_dirs()
        keys = {}
        for pid, val in (cfg.get("keys") or {}).items():
            if val is not None:
                keys[str(pid)] = str(val)
        tg_token = str((cfg.get("telegram") or {}).get("token") or "")
        conns = cfg.get("connectors") if isinstance(cfg.get("connectors"), dict) else {}
        worker = copy.deepcopy(cfg.get("worker") or {})
        wtoken = str((worker or {}).get("token") or "")
        fb_keys = {}
        fbs = cfg.get("fallbacks") if isinstance(cfg.get("fallbacks"), list) else []
        clean_fbs = []
        for fb in fbs[:3]:
            if not isinstance(fb, dict):
                continue
            item = dict(fb)
            fid = str(item.get("id") or "").strip() or ("fb_" + uuid.uuid4().hex[:8])
            item["id"] = fid
            fkey = str(item.get("key") or "")
            if fkey:
                fb_keys[fid] = fkey
            item["key"] = ""
            clean_fbs.append(item)
        _save_secrets({"keys": keys, "telegram_token": tg_token, "connectors": conns,
                       "worker_token": wtoken, "fallback_keys": fb_keys})
        clean = copy.deepcopy(cfg)
        clean.pop("keys", None)
        clean.pop("connectors", None)
        clean["fallbacks"] = clean_fbs
        if isinstance(clean.get("telegram"), dict):
            clean["telegram"]["token"] = ""
        if isinstance(clean.get("worker"), dict):
            clean["worker"]["token"] = ""
        _write_config(clean)


def asset_path(name):
    return os.path.join(ASSETS_DIR, name)
