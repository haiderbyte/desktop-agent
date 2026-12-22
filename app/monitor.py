# -*- coding: utf-8 -*-
"""مراقب النظام: معالج وذاكرة وقرص وبطارية. يقترح فقط، والمستخدم يوافق."""
import ctypes
import ctypes.wintypes as wt
import os
import shutil
import subprocess
import tempfile
import threading
import time

IS_WIN = os.name == "nt"


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wt.DWORD), ("dwHighDateTime", wt.DWORD)]


def _ft(t):
    return (t.dwHighDateTime << 32) + t.dwLowDateTime


class _MonitorData:
    def __init__(self):
        self.lock = threading.Lock()
        self.prev = None
        self.suggestions = {}
        self.counter = 0
        self.cooldown = {}
        self.latest = {}

    def cpu(self):
        if not IS_WIN:
            return 0.0
        idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
        now = (_ft(idle), _ft(kernel), _ft(user))
        with self.lock:
            prev = self.prev
            self.prev = now
        if not prev:
            return 0.0
        d_idle = now[0] - prev[0]
        d_kernel = now[1] - prev[1]
        d_user = now[2] - prev[2]
        total = d_kernel + d_user
        if total <= 0:
            return 0.0
        return max(0.0, min(100.0, round((total - d_idle) * 100.0 / total, 1)))


DATA = _MonitorData()


def memory():
    if not IS_WIN:
        return {"total_gb": 0, "used_pct": 0, "avail_gb": 0}
    class MEM(ctypes.Structure):
        _fields_ = [
            ("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]
    m = MEM()
    m.dwLength = ctypes.sizeof(MEM)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return {
        "total_gb": round(m.ullTotalPhys / (1024 ** 3), 1),
        "used_pct": int(m.dwMemoryLoad),
        "avail_gb": round(m.ullAvailPhys / (1024 ** 3), 1),
    }


def disk():
    root = (os.environ.get("SystemDrive", "C:") + "\\") if IS_WIN else "/"
    try:
        u = shutil.disk_usage(root)
        return {
            "drive": root,
            "total_gb": round(u.total / (1024 ** 3), 1),
            "free_gb": round(u.free / (1024 ** 3), 1),
            "free_pct": int(u.free * 100 / u.total) if u.total else 0,
        }
    except Exception:
        return {"drive": root, "total_gb": 0, "free_gb": 0, "free_pct": 100}


def battery():
    if not IS_WIN:
        return {"present": False, "percent": -1, "plugged": True}
    class SPS(ctypes.Structure):
        _fields_ = [("ACLineStatus", wt.BYTE), ("BatteryFlag", wt.BYTE),
                    ("BatteryLifePercent", wt.BYTE), ("Reserved1", wt.BYTE),
                    ("BatteryLifeTime", wt.DWORD), ("BatteryFullLifeTime", wt.DWORD)]
    s = SPS()
    try:
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))
    except Exception:
        return {"present": False, "percent": -1, "plugged": True}
    pct = int(s.BatteryLifePercent)
    if pct > 100:
        pct = -1
    return {"present": pct >= 0, "percent": pct, "plugged": bool(s.ACLineStatus == 1)}


def snapshot():
    snap = {"cpu": DATA.cpu(), "ram": memory(), "disk": disk(), "battery": battery(), "time": int(time.time())}
    DATA.latest = snap
    return snap


def status_text():
    s = snapshot()
    lines = [
        "المعالج: %.0f%%" % s["cpu"],
        "الذاكرة: %d%% مستخدمة من %.1f جيجا" % (s["ram"]["used_pct"], s["ram"]["total_gb"]),
        "القرص %s: %.1f جيجا حرة (%d%%)" % (s["disk"]["drive"], s["disk"]["free_gb"], s["disk"]["free_pct"]),
    ]
    b = s["battery"]
    if b.get("present"):
        lines.append("البطارية: %d%%%s" % (b["percent"], " (موصول بالشاحن)" if b.get("plugged") else ""))
    return "\n".join(lines)


def _new_suggestion(text, action, cooldown_key, seconds=600):
    now = time.time()
    if now - DATA.cooldown.get(cooldown_key, 0) < seconds:
        return None
    DATA.cooldown[cooldown_key] = now
    DATA.counter += 1
    sid = "s%d" % DATA.counter
    item = {"id": sid, "text": text, "action": action, "ts": int(now)}
    DATA.suggestions[sid] = item
    return item


def check_and_suggest(emit, cfg=None):
    """يفحص العتبات ويرسل اقتراحات (بدون تنفيذ أي شي)."""
    s = snapshot()
    out = []
    if s["ram"]["used_pct"] >= 88:
        it = _new_suggestion(
            "الذاكرة وصلت %d%% — تبغى أعرض لك أكثر التطبيقات اللي آخذه ذاكرة؟" % s["ram"]["used_pct"], "ram", "ram")
        if it:
            out.append(it)
    if s["cpu"] >= 90:
        streak = DATA.__dict__.get("cpu_high", 0) + 1
        DATA.__dict__["cpu_high"] = streak
        if streak >= 3:
            DATA.__dict__["cpu_high"] = 0
            it = _new_suggestion(
                "المعالج مشغول %.0f%% من فترة — تبغى أشوف أكثر البرامج استهلاكًا؟" % s["cpu"], "cpu", "cpu")
            if it:
                out.append(it)
    else:
        DATA.__dict__["cpu_high"] = 0
    if 0 < s["disk"]["free_pct"] <= 8:
        it = _new_suggestion(
            "المساحة الحرة على %s قليلة (%d%%) — تبغى أنظف الملفات المؤقتة القديمة؟" % (
                s["disk"]["drive"], s["disk"]["free_pct"]),
            "disk", "disk")
        if it:
            out.append(it)
    b = s["battery"]
    if b.get("present") and not b.get("plugged") and 0 <= b["percent"] <= 20:
        it = _new_suggestion("البطارية %d%% — وصّل الشاحن قبل لا تنطفئ." % b["percent"], "battery", "battery", 1800)
        if it:
            out.append(it)
    for it in out:
        try:
            emit({"type": "suggestion", "suggestion": it})
        except Exception:
            pass
    try:
        _check_downloads(emit, cfg)
    except Exception:
        pass
    return out


def _top_processes(by):
    if not IS_WIN:
        return "هذي الميزة على ويندوز فقط."
    prop = "WorkingSet64" if by == "ram" else "CPU"
    ps = ("Get-Process | Sort-Object %s -Descending | Select-Object -First 6 Name, "
          "@{N='MB';E={[math]::Round($_.WorkingSet64/1MB)}}, CPU | Format-Table -AutoSize | Out-String") % prop
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=25).stdout.strip()
        return out[:1500] or "ما طلع لي شيء."
    except Exception:
        return "ما قدرت أقرأ قائمة البرامج."


def _clean_temp():
    removed = 0
    freed = 0
    cutoff = time.time() - 7 * 86400
    root = tempfile.gettempdir()
    for base, _dirs, files in os.walk(root):
        for name in files:
            p = os.path.join(base, name)
            try:
                st = os.stat(p)
                if st.st_mtime < cutoff:
                    size = st.st_size
                    os.remove(p)
                    removed += 1
                    freed += size
            except Exception:
                continue
    return "حذفت %d ملفًا مؤقتًا قديمًا وفرّت %.1f ميجا." % (removed, freed / (1024 * 1024))


def downloads_dir():
    """مجلد التنزيلات (دالة مستقلة عشان الاختبار يقدر يغيّرها)."""
    return os.path.join(os.path.expanduser("~"), "Downloads")


_DL = {"sig": None}


def _downloads_files():
    d = downloads_dir()
    if not os.path.isdir(d):
        return []
    out = []
    try:
        for name in os.listdir(d):
            p = os.path.join(d, name)
            if os.path.isfile(p) and not name.lower().endswith((".crdownload", ".part", ".tmp")):
                out.append(name)
    except Exception:
        return []
    out.sort()
    return out


def _check_downloads(emit, cfg=None):
    """يراقب التنزيلات: إذا تجمّع 3 ملفات أو أكثر يقترح الترتيب (بدون تنفيذ)."""
    if cfg is None:
        try:
            from app.config import load_config
            cfg = load_config()
        except Exception:
            cfg = {}
    if cfg.get("downloads_watch") is False:
        return None
    files = _downloads_files()
    sig = tuple(files)
    if sig == _DL.get("sig"):
        return None
    _DL["sig"] = sig
    if len(files) < 3:
        return None
    it = _new_suggestion(
        "عندك %d ملفات في مجلد التنزيلات — تبغى أرتبها في مجلدات حسب النوع؟" % len(files),
        "downloads", "downloads", 1800)
    if it:
        try:
            emit({"type": "suggestion", "suggestion": it})
        except Exception:
            pass
    return it


def accept(sid):
    item = DATA.suggestions.pop(sid, None)
    if not item:
        return "الاقتراح انتهى أو انرفض."
    action = item.get("action")
    if action == "ram":
        return "أكثر البرامج استهلاكًا للذاكرة:\n" + _top_processes("ram")
    if action == "cpu":
        return "أكثر البرامج استهلاكًا للمعالج:\n" + _top_processes("cpu")
    if action == "disk":
        return _clean_temp()
    if action == "downloads":
        _DL["sig"] = None
        try:
            from app import tools
            return tools._organize_downloads(downloads_dir())
        except Exception as e:
            return "ما قدرت أرتب التنزيلات: " + str(e)
    return "تم."


def dismiss(sid):
    DATA.suggestions.pop(sid, None)
    return "تم."
