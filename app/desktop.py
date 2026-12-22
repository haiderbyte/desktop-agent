# -*- coding: utf-8 -*-
"""تحكّم في سطح المكتب: الفأرة ولوحة المفاتيح، لقطات الشاشة، المؤشر الخاص (عصا سحرية)، الرسم فوق الشاشة، واختصار الإيقاف."""
import ctypes
import ctypes.wintypes as wt
import os
import queue
import subprocess
import sys
import threading
import time
import webbrowser

from app.config import CFG_DIR, asset_path

IS_WIN = os.name == "nt"
if IS_WIN:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                    ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]

    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.GetCursorPos.restype = ctypes.c_int
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    user32.SetCursorPos.restype = ctypes.c_int
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.GetParent.argtypes = [ctypes.c_void_p]
    user32.GetParent.restype = ctypes.c_void_p
    user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
    user32.SetWindowLongW.restype = ctypes.c_long
    user32.mouse_event.argtypes = [wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, ULONG_PTR]
    user32.mouse_event.restype = None
    user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = ctypes.c_uint
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
else:
    user32 = None

VK = {
    "enter": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09, "space": 0x20,
    "backspace": 0x08, "delete": 0x2E, "up": 0x26, "down": 0x28, "left": 0x25,
    "right": 0x27, "home": 0x24, "end": 0x23, "ctrl": 0x11, "alt": 0x12,
    "shift": 0x10, "win": 0x5B,
}


def _require_win():
    if not IS_WIN:
        raise RuntimeError("هذي الميزة تشتغل على ويندوز فقط.")


def get_cursor():
    if not IS_WIN:
        return (0, 0)
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return (pt.x, pt.y)


def screen_bounds():
    if not IS_WIN:
        return (0, 0, 1920, 1080)
    vx = user32.GetSystemMetrics(76)
    vy = user32.GetSystemMetrics(77)
    vw = user32.GetSystemMetrics(78)
    vh = user32.GetSystemMetrics(79)
    if vw <= 0:
        vw, vh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    return (vx, vy, vw, vh)


class _DesktopState:
    def __init__(self):
        self.lock = threading.Lock()
        self.expected = None
        self.last_program_move = 0.0
        self.task_active = False
        self.stop_callback = None
        self.watcher_started = False

    def set_expected(self, x, y):
        self.expected = (int(x), int(y))
        self.last_program_move = time.time()

    def begin_task(self, cb=None):
        with self.lock:
            self.task_active = True
            if cb:
                self.stop_callback = cb
        self._ensure_watcher()

    def end_task(self):
        with self.lock:
            self.task_active = False
            self.expected = None

    def _ensure_watcher(self):
        with self.lock:
            if self.watcher_started:
                return
            self.watcher_started = True
        threading.Thread(target=self._watch_loop, daemon=True).start()

    def _watch_loop(self):
        while True:
            time.sleep(0.12)
            if not IS_WIN or not self.task_active or self.expected is None:
                continue
            if time.time() - self.last_program_move < 0.35:
                continue
            x, y = get_cursor()
            ex, ey = self.expected
            if abs(x - ex) + abs(y - ey) > 16:
                cb = self.stop_callback
                self.expected = None
                self.task_active = False
                hide_wand()
                if cb:
                    try:
                        cb("تحرّك الماوس — رجّعتلك التحكم")
                    except Exception:
                        pass


STATE = _DesktopState()


class _Overlay:
    """طبقة شفافة فوق الشاشة: عصا سحرية كمؤشر خاص، ودوائر وأسهم وملاحظات للشرح."""

    def __init__(self):
        self.q = queue.Queue()
        self.ready = threading.Event()
        self.started = False
        self.lock = threading.Lock()
        self.root = None
        self.wand_img = None
        self.canvas = None
        self.wand_win = None
        self.clear_job = None

    def _start(self):
        with self.lock:
            if self.started:
                return
            self.started = True
        threading.Thread(target=self._run, daemon=True).start()
        self.ready.wait(3)

    def _run(self):
        try:
            import tkinter as tk
        except Exception:
            self.ready.set()
            return
        try:
            root = tk.Tk()
            root.withdraw()
            root.overrideredirect(True)
            root.attributes("-topmost", True)
            vx, vy, vw, vh = screen_bounds()
            root.geometry("%dx%d+%d+%d" % (vw, vh, vx, vy))
            root.configure(bg="#010203")
            try:
                root.attributes("-transparentcolor", "#010203")
            except Exception:
                pass
            self.root = root
            self.canvas = tk.Canvas(root, bg="#010203", highlightthickness=0)
            self.canvas.pack(fill="both", expand=True)
            try:
                path = asset_path("cursor_wand.png")
                if os.path.exists(path):
                    self.wand_img = tk.PhotoImage(file=path)
            except Exception:
                self.wand_img = None
            self._make_clickthrough(root)
            self.ready.set()
            root.after(40, self._process)
            root.mainloop()
        except Exception:
            self.ready.set()

    def _make_clickthrough(self, win):
        if not IS_WIN:
            return
        try:
            win.update_idletasks()
            hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
            GWL_EXSTYLE = -20
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ex |= 0x20 | 0x80000 | 0x08000000
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        except Exception:
            pass

    def _process(self):
        try:
            while True:
                cmd = self.q.get_nowait()
                if cmd[0] == "wand":
                    self._show_wand(cmd[1], cmd[2])
                elif cmd[0] == "hide_wand":
                    self._hide_wand()
                elif cmd[0] == "marks":
                    self._draw_marks(cmd[1], cmd[2])
                elif cmd[0] == "clear":
                    self.canvas.delete("all")
        except queue.Empty:
            pass
        try:
            self.root.after(40, self._process)
        except Exception:
            pass

    def _show_wand(self, x, y):
        if self.wand_img is None:
            return
        if self.wand_win is None:
            import tkinter as tk
            self.wand_win = tk.Toplevel(self.root)
            self.wand_win.overrideredirect(True)
            self.wand_win.attributes("-topmost", True)
            self.wand_win.configure(bg="#010203")
            try:
                self.wand_win.attributes("-transparentcolor", "#010203")
            except Exception:
                pass
            lbl = tk.Label(self.wand_win, image=self.wand_img, bg="#010203", bd=0)
            lbl.pack()
            self._make_clickthrough(self.wand_win)
        self.wand_win.geometry("+%d+%d" % (int(x) + 6, int(y) + 6))
        self.wand_win.deiconify()

    def _hide_wand(self):
        if self.wand_win is not None:
            try:
                self.wand_win.withdraw()
            except Exception:
                pass

    def _draw_marks(self, marks, duration):
        self.canvas.delete("all")
        vx, vy, vw, vh = screen_bounds()
        for m in marks or []:
            kind = (m.get("type") or "circle").lower()
            x = float(m.get("x", 0)) - vx
            y = float(m.get("y", 0)) - vy
            color = m.get("color") or "#58d7a5"
            if kind == "circle":
                w = float(m.get("w", 120))
                h = float(m.get("h", 80))
                self.canvas.create_oval(x - w / 2, y - h / 2, x + w / 2, y + h / 2,
                                        outline=color, width=4)
            elif kind == "arrow":
                if "x2" in m:
                    x2 = float(m.get("x2", 0)) - vx
                    y2 = float(m.get("y2", 0)) - vy
                else:
                    x2 = x + float(m.get("dx", 80))
                    y2 = y + float(m.get("dy", 0))
                self.canvas.create_line(x, y, x2, y2, fill=color, width=4, arrow="last",
                                        arrowshape=(14, 18, 6))
            elif kind == "note":
                text = str(m.get("text", ""))
                if text:
                    self.canvas.create_rectangle(x - 6, y - 22, x + max(60, len(text) * 8), y + 8,
                                                 fill="#0d231a", outline=color, width=1)
                    self.canvas.create_text(x, y - 8, text=text, anchor="w", fill="#e9f4ee",
                                            font=("Segoe UI", 11))
        if duration and duration > 0:
            if self.clear_job is not None:
                try:
                    self.root.after_cancel(self.clear_job)
                except Exception:
                    pass
            self.clear_job = self.root.after(int(duration * 1000), lambda: self.canvas.delete("all"))

    def wand(self, x, y):
        self._start()
        self.q.put(("wand", x, y))

    def hide_wand(self):
        if self.started:
            self.q.put(("hide_wand",))

    def marks(self, marks, duration=7):
        self._start()
        self.q.put(("marks", marks, duration))

    def clear(self):
        if self.started:
            self.q.put(("clear",))


OVERLAY = _Overlay()


def hide_wand():
    OVERLAY.hide_wand()


def move_cursor(x, y):
    _require_win()
    x, y = int(x), int(y)
    STATE.set_expected(x, y)
    user32.SetCursorPos(x, y)
    OVERLAY.wand(x, y)
    return "تحرّك المؤشر إلى (%d, %d)" % (x, y)


def click(button="left", double=False):
    _require_win()
    x, y = get_cursor()
    STATE.set_expected(x, y)
    down, up = (0x0002, 0x0004) if button != "right" else (0x0008, 0x0010)
    for _ in range(2 if double else 1):
        user32.mouse_event(down, 0, 0, 0, 0)
        user32.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.08)
    OVERLAY.wand(x, y)
    return "تم الضغط (%s)%s" % (button, " مرتين" if double else "")


def _send_inputs(items):
    n = len(items)
    arr = (INPUT * n)(*items)
    return user32.SendInput(n, arr, ctypes.sizeof(INPUT))


def _key_event(vk, up=False):
    flags = 0x0002 if up else 0
    return INPUT(type=1, u=_INPUTUNION(ki=KEYBDINPUT(vk, 0, flags, 0, 0)))


def text_to_units(ch):
    data = ch.encode("utf-16-le")
    return [int.from_bytes(data[i:i + 2], "little") for i in range(0, len(data), 2)]


def type_text(text):
    _require_win()
    text = str(text or "")
    items = []
    for ch in text:
        if ch == "\n":
            items.append(_key_event(0x0D, False))
            items.append(_key_event(0x0D, True))
            continue
        for u in text_to_units(ch):
            items.append(INPUT(type=1, u=_INPUTUNION(ki=KEYBDINPUT(0, u, 0x0004, 0, 0))))
            items.append(INPUT(type=1, u=_INPUTUNION(ki=KEYBDINPUT(0, u, 0x0004 | 0x0002, 0, 0))))
    for i in range(0, len(items), 40):
        _send_inputs(items[i:i + 40])
        time.sleep(0.02)
    return "تمت كتابة النص (%d حرف)" % len(text)


def press_key(combo):
    _require_win()
    parts = [p.strip().lower() for p in str(combo or "").split("+") if p.strip()]
    if not parts:
        return "ما فيه زر محدد"
    vks = []
    for p in parts:
        if p in VK:
            vks.append(VK[p])
        elif len(p) == 1:
            vks.append(ord(p.upper()))
        else:
            return "زر غير معروف: " + p
    items = [_key_event(v, False) for v in vks]
    items += [_key_event(v, True) for v in reversed(vks)]
    _send_inputs(items)
    return "تم الضغط على " + combo


def draw_overlay(marks, duration=7):
    OVERLAY.marks(marks or [], duration)
    return "رسمت %d علامة فوق الشاشة" % len(marks or [])


def screenshot(save_dir=None):
    try:
        from PIL import ImageGrab
    except Exception:
        return None, "التصوير غير متوفر في هذا الإصدار (مكتبة الصور ناقصة)."
    try:
        d = save_dir or os.path.join(os.path.expanduser("~"), "Pictures", "DazaiScreenshots")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, time.strftime("shot-%Y%m%d-%H%M%S.png"))
        img = ImageGrab.grab(all_screens=True)
        img.save(path)
        return path, ""
    except Exception as e:
        return None, "ما قدرت آخذ لقطة الشاشة: " + str(e)


def open_url(url):
    try:
        webbrowser.open(url)
        return "فتحت الرابط"
    except Exception:
        return "ما قدرت أفتح الرابط"


def open_app(name):
    name = (name or "").strip()
    if not name:
        return "اكتب اسم البرنامج"
    try:
        if IS_WIN:
            subprocess.Popen(["cmd", "/c", "start", "", name], shell=False)
        else:
            subprocess.Popen([name])
        return "فتحت " + name
    except Exception:
        return "ما لقيت البرنامج: " + name


def reveal_in_explorer(path):
    try:
        if IS_WIN and os.path.exists(path):
            subprocess.Popen(["explorer", "/select,", os.path.abspath(path)])
        elif IS_WIN:
            subprocess.Popen(["explorer", os.path.dirname(os.path.abspath(path))])
    except Exception:
        pass


def create_shortcut_if_missing():
    """ينشئ اختصار سطح المكتب لأول تشغيل للنسخة المحمولة (المثبّتة ينشئ المثبّت اختصاراتها)."""
    if not IS_WIN or not getattr(sys, "frozen", False):
        return
    try:
        exe = sys.executable
        low = exe.lower()
        if "program files" in low:
            return
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        lnk = os.path.join(desktop, "Dazai Desktop.lnk")
        if os.path.exists(lnk):
            return
        ps = (
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');"
            "$s.TargetPath='%s';$s.IconLocation='%s,0';$s.Save()"
        ) % (lnk.replace("'", "''"), exe.replace("'", "''"), exe.replace("'", "''"))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=20)
    except Exception:
        pass


def start_stop_hotkey(callback):
    """Ctrl+Alt+S يوقف أي مهمة شغّالة فورًا."""
    if not IS_WIN:
        return

    def loop():
        s_down = False
        while True:
            time.sleep(0.1)
            try:
                ctrl = user32.GetAsyncKeyState(0x11) & 0x8000
                alt = user32.GetAsyncKeyState(0x12) & 0x8000
                s = user32.GetAsyncKeyState(0x53) & 0x8000
                if ctrl and alt and s:
                    if not s_down:
                        s_down = True
                        callback("اختصار الإيقاف Ctrl+Alt+S")
                else:
                    s_down = False
            except Exception:
                time.sleep(1)

    threading.Thread(target=loop, daemon=True).start()


def start_mute_hotkey(callback):
    """Ctrl+Alt+M يكتم أو يشغّل الاستماع للنداء (يا دزاي)."""
    if not IS_WIN:
        return

    def loop():
        m_down = False
        while True:
            time.sleep(0.1)
            try:
                ctrl = user32.GetAsyncKeyState(0x11) & 0x8000
                alt = user32.GetAsyncKeyState(0x12) & 0x8000
                m = user32.GetAsyncKeyState(0x4D) & 0x8000
                if ctrl and alt and m:
                    if not m_down:
                        m_down = True
                        callback("اختصار الكتم Ctrl+Alt+M")
                else:
                    m_down = False
            except Exception:
                time.sleep(1)

    threading.Thread(target=loop, daemon=True).start()
