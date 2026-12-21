# -*- coding: utf-8 -*-
"""إعدادات التطبيق ومسارات الملفات (تُحفظ في %APPDATA%\\DazaiDesktop)."""
import copy
import json
import os
import sys

APP_NAME = "DazaiDesktop"


def _here():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


HERE = _here()
CFG_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
CFG_FILE = os.path.join(CFG_DIR, "config.json")
UI_FILE = os.path.join(HERE, "ui.html")
ASSETS_DIR = os.path.join(HERE, "assets")
USER_HOME = os.path.expanduser("~")

DEFAULT_CONFIG = {
    "version": 3,
    "provider": "gemini",
    "model": "",
    "keys": {},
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
    "macros": [],
}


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


def load_config():
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    return _merge(DEFAULT_CONFIG, data)


def save_config(cfg):
    ensure_dirs()
    tmp = CFG_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        os.replace(tmp, CFG_FILE)
    except Exception:
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)


def asset_path(name):
    return os.path.join(ASSETS_DIR, name)
