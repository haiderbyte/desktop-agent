# -*- coding: utf-8 -*-
"""النماذج المحلية: كشف Ollama وLM Studio، فحص الجهاز، وتنزيل نموذج بضغطة."""
import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request

MODELS = {
    "light": {"id": "qwen2.5:1.5b", "label": "خفيف (~1 جيجا)", "min_ram": 4},
    "strong": {"id": "qwen2.5:7b", "label": "أقوى (~4.7 جيجا)", "min_ram": 16},
}

_cache = {"hardware": None, "time": 0}


def _ram_gb():
    if os.name != "nt":
        return 0.0, 0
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
    return round(m.ullTotalPhys / (1024 ** 3), 1), round(m.dwMemoryLoad, 0)


def _gpu():
    if os.name != "nt":
        return ""
    try:
        ps = ("Get-CimInstance Win32_VideoController | "
              "Select-Object -First 1 Name, AdapterRAM | ConvertTo-Json -Compress")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=12).stdout.strip()
        if out:
            d = json.loads(out)
            if isinstance(d, list):
                d = d[0]
            name = d.get("Name") or ""
            vram = int(d.get("AdapterRAM") or 0) / (1024 ** 3)
            if vram > 0 and vram < 40:
                return "%s (%.0f جيجا)" % (name, vram)
            return name
    except Exception:
        pass
    return ""


def hardware(force=False):
    if _cache["hardware"] and not force and time.time() - _cache["time"] < 120:
        return _cache["hardware"]
    total_ram, used = _ram_gb() if os.name == "nt" else (0, 0)
    try:
        free_disk = round(shutil.disk_usage("C:\\" if os.name == "nt" else ".").free / (1024 ** 3), 1)
    except Exception:
        free_disk = 0
    info = {
        "ram_gb": total_ram,
        "ram_used_pct": used,
        "cpu_cores": os.cpu_count() or 0,
        "cpu": (os.environ.get("PROCESSOR_IDENTIFIER") or "").strip(),
        "gpu": _gpu(),
        "disk_free_gb": free_disk,
    }
    _cache["hardware"] = info
    _cache["time"] = time.time()
    return info


def advice():
    info = hardware()
    ram = info.get("ram_gb") or 0
    disk = info.get("disk_free_gb") or 0
    lines = []
    lines.append("جهازك: ذاكرة %.1f جيجا، %d أنوية معالج، مساحة حرة %.0f جيجا%s." % (
        ram, info.get("cpu_cores") or 0, disk, ("، كرت شاشة " + info["gpu"]) if info.get("gpu") else ""))
    if ram >= 16 and disk >= 12:
        choice = "strong"
        lines.append("يناسب جهازك النموذج الأقوى (~4.7 جيجا) ويشتغل بسلاسة، والخفيف بعد أسرع.")
    elif ram >= 4 and disk >= 4:
        choice = "light"
        lines.append("أنصح بالنموذج الخفيف (~1 جيجا): يمشي على جهازك زين، والأقوى بيثقل الذاكرة.")
    else:
        choice = "none"
        lines.append("جهازك ما يناسبه نموذج محلي ثقيل — استخدم مزوّد سحابي أخف على جهازك.")
    return {"hardware": info, "advice": " ".join(lines), "recommended": choice, "models": MODELS}


def _http_json(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return None


def detect():
    ollama_models = []
    d = _http_json("http://127.0.0.1:11434/api/tags", 1.5)
    ollama_up = d is not None
    if d:
        ollama_models = [m.get("name", "") for m in d.get("models", []) or []]
    lm_models = []
    d2 = _http_json("http://127.0.0.1:1234/v1/models", 1.5)
    lm_up = d2 is not None
    if d2:
        lm_models = [m.get("id", "") for m in d2.get("data", []) or []]
    return {
        "ollama": {"running": ollama_up, "installed": bool(ollama_path()), "models": ollama_models},
        "lmstudio": {"running": lm_up, "models": lm_models},
    }


def ollama_path():
    p = shutil.which("ollama")
    if p:
        return p
    if os.name == "nt":
        for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")):
            for cand in (os.path.join(base, "Programs", "Ollama", "ollama.exe"),
                         os.path.join(base, "Ollama", "ollama.exe")):
                if os.path.exists(cand):
                    return cand
    return ""


def _wait_ollama(timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _http_json("http://127.0.0.1:11434/api/version", 1.5):
            return True
        time.sleep(1)
    return False


def _install_ollama(emit):
    emit("ما لقيت Ollama على جهازك — أنزّل نسخة رسمية بضغطة...")
    url = "https://ollama.com/download/OllamaSetup.exe"
    tmp = os.path.join(tempfile.gettempdir(), "OllamaSetup.exe")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DazaiDesktop"})
        with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception:
        raise RuntimeError("ما قدرت أنزّل Ollama. تأكد من الاتصال بالإنترنت وجرّب مرة ثانية.")
    emit("جارٍ تثبيت Ollama...")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        subprocess.run([tmp, "/VERYSILENT", "/NORESTART"], timeout=300, creationflags=flags)
    except Exception:
        raise RuntimeError("فشل تثبيت Ollama. جرّب تثبيته من ollama.com ثم أعد المحاولة.")
    if not ollama_path():
        raise RuntimeError("تثبيت Ollama ما اكتمل. جرّب تشغيل التطبيق من جديد أو ثبّته من ollama.com.")


def _pull(model, emit):
    payload = json.dumps({"name": model, "stream": True}).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/pull", data=payload,
                                 headers={"Content-Type": "application/json"})
    last_pct = -1
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            for line in r:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line.decode("utf-8", "ignore"))
                except Exception:
                    continue
                if d.get("error"):
                    raise RuntimeError("النموذج رفض التنزيل: " + str(d["error"])[:200])
                total = d.get("total") or 0
                done = d.get("completed") or 0
                if total:
                    pct = int(done * 100 / total)
                    if pct != last_pct and pct % 5 == 0:
                        last_pct = pct
                        emit("تنزيل %s: %d%%" % (model, pct))
                elif d.get("status"):
                    emit(str(d["status"]))
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError("انقطع تنزيل النموذج. جرّب مرة ثانية.")


def download_async(choice, emit):
    """ينزّل النموذج المطلوب في الخلفية. emit رسالة نصية للتقدّم."""
    m = MODELS.get(choice)
    if not m:
        emit("ما حددت حجم النموذج (light أو strong).")
        return

    def run():
        try:
            path = ollama_path()
            if not path:
                _install_ollama(emit)
                path = ollama_path()
            if not _wait_ollama(5):
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                subprocess.Popen([path, "serve"], creationflags=flags,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if not _wait_ollama(30):
                    raise RuntimeError("ما قدرت أشغّل Ollama. جرّب افتحه من قائمة ابدأ ثم أعد المحاولة.")
            emit("بدأت تنزيل النموذج %s" % m["id"])
            _pull(m["id"], emit)
            emit("تم تنزيل النموذج %s. اختر Ollama من المزوّدات والنموذج %s." % (m["id"], m["id"]))
        except Exception as e:
            emit("تعذّر تنزيل النموذج: " + str(e))

    threading.Thread(target=run, daemon=True).start()
