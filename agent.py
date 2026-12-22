# -*- coding: utf-8 -*-
"""DazaiDesktop 4.1 — مساعد سطح المكتب العربي: شخصية، أدوات بموافقة، ذاكرة مشفّرة،
نداء صوتي «يا دزاي»، شخصية عائمة على سطح المكتب، ووضع شريط النظام."""
import atexit
import ctypes
import os
import subprocess
import sys
import threading
import time
import webbrowser

from app import desktop, monitor, server, tray
from app.config import CFG_DIR, asset_path, ensure_dirs, load_config

PORT_FILE = os.path.join(CFG_DIR, "server.port")

# مراجع نوافذ التطبيق (الرئيسية + الشخصية العائمة) بعد إنشائها
WINDOWS = {"main": None, "float": None}
# حالة واجهة النافذة: هل الرئيسية مخفية في الشريط؟ وهل العائمة ظاهرة الآن؟
_UI = {"main_hidden": False, "float_seen": None, "float_visible": True}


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


def _existing_token():
    try:
        with open(server.TOKEN_FILE, encoding="utf-8") as f:
            return (f.read() or "").strip()
    except Exception:
        return ""


def _app_url(port, token):
    url = "http://127.0.0.1:%d/" % port
    if token:
        url += "#t=" + token
    return url


def _float_url(port, token):
    url = "http://127.0.0.1:%d/float" % port
    if token:
        url += "#t=" + token
    return url


def _remove_port_file():
    try:
        if os.path.exists(PORT_FILE):
            os.remove(PORT_FILE)
    except Exception:
        pass


def _set_window_icon(title):
    """يضع أيقونة دزاي على نافذة WebView2 عبر رسالة Windows أصلية (بدون مكتبات إضافية)."""
    if os.name != "nt":
        return
    try:
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = wintypes.HWND
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                      ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.SendMessageW.restype = wintypes.LPARAM
        hwnd = None
        for _ in range(30):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                break
            time.sleep(0.1)
        if not hwnd:
            return
        icon = asset_path("icon.ico")
        if not os.path.exists(icon):
            return
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        hicon = user32.LoadImageW(None, icon, IMAGE_ICON, 0, 0, LR_LOADFROMFILE)
        if not hicon:
            return
        user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon)
        user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon)
    except Exception:
        pass


def _float_should_show(main_visible, main_minimized, main_hidden, main_foreground):
    """الشخصية العائمة تظهر دائمًا إلا إذا كانت النافذة الرئيسية مفتوحة وأمام المستخدم."""
    if main_hidden or main_minimized or not main_visible:
        return True
    return not main_foreground


def _main_is_foreground():
    """هل نافذة التطبيق الرئيسية (مو نافذة الشخصية العائمة) هي النافذة الأمامية الآن؟"""
    try:
        if os.name == "nt":
            from ctypes import wintypes
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.GetForegroundWindow.restype = wintypes.HWND
            fg = user32.GetForegroundWindow()
            if not fg:
                return False
            length = user32.GetWindowTextLengthW(fg)
            buf = ctypes.create_unicode_buffer(length + 2)
            user32.GetWindowTextW(fg, buf, length + 2)
            title = (buf.value or "").strip()
            if title:
                return ("DazaiDesktop" in title) and ("Float" not in title)
    except Exception:
        pass
    try:
        from app import proactive
        t, _p = proactive.active_window()
        return ("DazaiDesktop" in (t or "")) and ("Float" not in (t or ""))
    except Exception:
        return False


def _main_window_state():
    """يرجع (ظاهرة؟, مصغّرة؟) لنافذة التطبيق الرئيسية."""
    hidden = bool(_UI.get("main_hidden"))
    if os.name == "nt":
        try:
            from ctypes import wintypes
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
            user32.FindWindowW.restype = wintypes.HWND
            user32.IsWindowVisible.argtypes = [wintypes.HWND]
            user32.IsWindowVisible.restype = wintypes.BOOL
            user32.IsIconic.argtypes = [wintypes.HWND]
            user32.IsIconic.restype = wintypes.BOOL
            hwnd = user32.FindWindowW(None, "DazaiDesktop")
            if hwnd:
                return bool(user32.IsWindowVisible(hwnd)), bool(user32.IsIconic(hwnd))
        except Exception:
            pass
    return (not hidden), False


def _float_eval(js):
    fw = WINDOWS.get("float")
    if not fw:
        return
    try:
        if hasattr(fw, "evaluate_js"):
            fw.evaluate_js(js)
    except Exception:
        pass


def _set_float_visible(visible):
    """يظهر/يخفي الشخصية العائمة بانتقال ناعم (نفس حركة الفم والرأس من ui_v37)."""
    fw = WINDOWS.get("float")
    if not fw:
        return
    visible = bool(visible)
    if _UI.get("float_seen") == visible:
        return
    _UI["float_seen"] = visible
    _UI["float_visible"] = visible
    try:
        server.APP.emit({"type": "float_visibility", "visible": visible})
    except Exception:
        pass
    if visible:
        try:
            fw.show()
        except Exception:
            pass
        _float_eval("document.body && document.body.classList.remove('dd39-float-hidden');")
    else:
        _float_eval("document.body && document.body.classList.add('dd39-float-hidden');")

        def _hide_later():
            time.sleep(0.38)
            if _UI.get("float_seen") is False:
                try:
                    fw.hide()
                except Exception:
                    pass

        threading.Thread(target=_hide_later, daemon=True).start()


def _float_visibility_loop():
    """تراقب النافذة الأمامية وتخفي العائمة لما تكون الرئيسية أمام المستخدم."""
    while True:
        time.sleep(0.6)
        try:
            if not WINDOWS.get("float"):
                continue
            visible, minimized = _main_window_state()
            want = _float_should_show(visible, minimized, bool(_UI.get("main_hidden")),
                                      _main_is_foreground())
            _set_float_visible(want)
        except Exception:
            pass


def _show_main():
    _UI["main_hidden"] = False
    w = WINDOWS.get("main")
    if not w:
        return
    try:
        w.show()
    except Exception:
        pass
    try:
        w.restore()
    except Exception:
        pass
    # الرئيسية صارت أمام المستخدم: نخفي الشخصية العائمة بانتقال ناعم
    if WINDOWS.get("float"):
        _set_float_visible(False)


def _hide_main():
    _UI["main_hidden"] = True
    w = WINDOWS.get("main")
    if not w:
        return
    try:
        w.hide()
    except Exception:
        pass
    if WINDOWS.get("float"):
        _set_float_visible(True)


def _quit_app():
    try:
        from app.browser import BROWSER
        if BROWSER.active():
            BROWSER.close()
    except Exception:
        pass
    try:
        if getattr(server.APP, "tray", None) is not None:
            server.APP.tray.stop()
    except Exception:
        pass
    try:
        server._remove_token_file()
    except Exception:
        pass
    try:
        _remove_port_file()
    except Exception:
        pass
    try:
        os._exit(0)
    except Exception:
        pass


def _window_action(action):
    """أوامر النافذة من الواجهة/الشخصية العائمة/شريط النظام: show, minimize, hide, quit."""
    act = str(action or "show").strip().lower()
    if act in ("show", "open", "restore"):
        _show_main()
        return "shown"
    if act in ("minimize", "tray", "hide"):
        _hide_main()
        return "hidden"
    if act == "quit":
        threading.Timer(0.25, _quit_app).start()
        return "quitting"
    return "unknown"


def _launch_webview(url, float_url=None):
    """يفتح التطبيق في نافذة Windows أصلية (WebView2) + نافذة الشخصية العائمة.
    يرجع True إذا اشتغلت النافذة وأُغلقت، وFalse إذا تعذّر إنشاء WebView2 (فنرجع لـ Edge --app)."""
    try:
        import webview
    except Exception:
        return False
    storage = os.path.join(CFG_DIR, "webview")
    try:
        os.makedirs(storage, exist_ok=True)
    except Exception:
        storage = None
    title = "DazaiDesktop"
    try:
        main_win = webview.create_window(
            title, url, width=1180, height=820, min_size=(920, 620), background_color="#07130e")
        WINDOWS["main"] = main_win
        WINDOWS["float"] = None
        if float_url:
            try:
                float_win = webview.create_window(
                    "DazaiDesktop Float", float_url, width=260, height=330,
                    frameless=True, on_top=True, resizable=False, background_color="#07130e")
                WINDOWS["float"] = float_win
            except Exception:
                try:
                    float_win = webview.create_window(
                        "DazaiDesktop Float", float_url, width=260, height=330, on_top=True)
                    WINDOWS["float"] = float_win
                except Exception:
                    WINDOWS["float"] = None
        server.APP.float_window = WINDOWS["float"] is not None

        _vis_started = {"done": False}

        def on_start():
            _set_window_icon(title)
            if not _vis_started["done"] and WINDOWS.get("float") is not None:
                _vis_started["done"] = True
                threading.Thread(target=_float_visibility_loop, daemon=True).start()

        kwargs = {"gui": "edgechromium"}
        if storage:
            kwargs["private_mode"] = False
            kwargs["storage_path"] = storage
        try:
            webview.start(on_start, **kwargs)
        except TypeError:
            # إصدارات pywebview أقدم: نجرب أبسط نداء
            webview.start(on_start, gui="edgechromium")
        return True
    except Exception:
        return False


def _launch_window(url):
    """طريقة احتياطية: نافذة Edge/Chrome بوضع --app إذا لم يتوفر WebView2."""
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
            url = _app_url(port, _existing_token())
            if not _launch_webview(url):
                _launch_window(url)
        return
    desktop.create_shortcut_if_missing()
    srv, port = server.serve()
    try:
        with open(PORT_FILE, "w", encoding="utf-8") as f:
            f.write(str(port))
    except Exception:
        pass
    atexit.register(_remove_port_file)
    server.APP.window_action = _window_action
    server.APP.start_background(port)

    # أيقونة شريط النظام (فتح / كتم الصوت / خروج)
    try:
        cfg = load_config()
        if cfg.get("tray", True):
            server.APP.tray = tray.start_tray(
                _show_main,
                lambda: server.APP.toggle_mute(),
                _quit_app,
                lambda: bool(load_config().get("wake_muted")),
            )
    except Exception:
        server.APP.tray = None

    url = _app_url(port, server.AUTH_TOKEN)
    furl = _float_url(port, server.AUTH_TOKEN)
    used_webview = _launch_webview(url, furl)
    if not used_webview:
        server.APP.float_window = False
        _launch_window(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    try:
        from app.browser import BROWSER
        if BROWSER.active():
            BROWSER.close()
    except Exception:
        pass
    try:
        if getattr(server.APP, "tray", None) is not None:
            server.APP.tray.stop()
    except Exception:
        pass
    try:
        os.remove(PORT_FILE)
    except Exception:
        pass


if __name__ == "__main__":
    main()
