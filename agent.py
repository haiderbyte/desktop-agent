# -*- coding: utf-8 -*-
"""DazaiDesktop 3.0 — مساعد سطح المكتب العربي: شخصية، أدوات بموافقة، ذاكرة مشفّرة، ومتصفح خاص."""
import ctypes
import os
import subprocess
import sys
import webbrowser

from app import desktop, monitor, server
from app.config import CFG_DIR, ensure_dirs, load_config


def _single_instance():
    if os.name != "nt":
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\\\DazaiDesktop_v3")
        if kernel32.GetLastError() == 183:
            return None
        return handle
    except Exception:
        return None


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
        return
    desktop.create_shortcut_if_missing()
    srv, port = server.serve()
    server.APP.start_background(port)
    url = "http://127.0.0.1:%d/" % port
    _launch_window(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            from app.browser import BROWSER
            if BROWSER.active():
                BROWSER.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
