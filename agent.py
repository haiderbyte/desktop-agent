# -*- coding: utf-8 -*-
"""DazaiDesktop 3.0 — مساعد سطح المكتب العربي: شخصية، أدوات بموافقة، ذاكرة مشفّرة، ومتصفح خاص."""
import ctypes
import os
import subprocess
import sys
import time
import webbrowser

from app import desktop, monitor, server
from app.config import CFG_DIR, ensure_dirs, load_config

PORT_FILE = os.path.join(CFG_DIR, "server.port")


def _single_instance():
    if os.name != "nt":
        return None
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        handle = kernel32.CreateMutexW(None, 0, "Local\\DazaiDesktop_v3")
        if not handle or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            return None
        return handle
    except Exception:
        return None


def _existing_port():
    try:
        with open(PORT_FILE, encoding="utf-8") as f:
            return int((f.read() or "").strip())
    except Exception:
        return 0


def _launch_window(url):
    profile = os.path.join(CFG_DIR, "app-window")
    os.makedirs(profile, exist_ok=True)
    for exe in ("msedge.exe", "chrome.exe"):
        for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                     os.environ.get("LocalAppData", "")):
            for sub in ("Microsoft\\Edge\\Application\\", "Google\\Chrome\\Application\\"):
                p = os.path.join(base, sub, exe)
                if base and os.path.exists(p):
                    try:
                        subprocess.Popen([
                            p,
                            "--app=" + url,
                            "--window-size=1180,820",
                            "--user-data-dir=" + profile,
                            "--no-first-run",
                        ])
                        return True
                    except Exception:
                        pass
    try:
        webbrowser.open(url)
        return True
    except Exception:
        return False


def main():
    ensure_dirs()
    mutex = _single_instance()
    if mutex is None and os.name == "nt":
        port = _existing_port()
        if port:
            _launch_window("http://127.0.0.1:%d/" % port)
        return
    desktop.create_shortcut_if_missing()
    srv, port = server.serve()
    try:
        with open(PORT_FILE, "w", encoding="utf-8") as f:
            f.write(str(port))
    except Exception:
        pass
    server.APP.start_background(port)
    url = "http://127.0.0.1:%d/" % port
    _launch_window(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            from app.browser import BROWSER
            if BROWSER.active():
                BROWSER.close()
        except Exception:
            pass
        try:
            os.remove(PORT_FILE)
        except Exception:
            pass


if __name__ == "__main__":
    main()
