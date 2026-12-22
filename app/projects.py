# -*- coding: utf-8 -*-
"""«مشاريعي»: فهرس مشاريع المستخدم على قرصه (مشفّر بـDPAPI في projects.enc)،
مسح محدود العمق مع تجاهل مجلدات الضخامة، اكتشاف اللغة والأطر وملخص README،
بحث داخل ملفات أي مشروع، وتوليد هيكل مشروع جديد من وصف عربي."""
import json
import os
import re
import threading
import time
import uuid

from app.config import CFG_DIR, USER_HOME, ensure_dirs
from app.memory import _protect, _unprotect

PROJECTS_FILE = os.path.join(CFG_DIR, "projects.enc")

MAX_PROJECTS = 80
MAX_DEPTH = 3
MAX_SCAN_DIRS = 400
MAX_FILES_PER_PROJECT = 400
MAX_TEXT_SIZE = 200 * 1024
MAX_SEARCH_RESULTS = 12

SKIP_DIRS = {
    "node_modules", ".git", "build", "dist", "out", ".next", ".nuxt", "__pycache__",
    ".venv", "venv", "env", "target", "coverage", ".idea", ".vscode", ".gradle",
    ".dart_tool", "pods", ".cache", ".parcel-cache", "vendor", "bin", "obj",
}

MARKER_FILES = (
    "package.json", "requirements.txt", "pyproject.toml", "setup.py",
    "pubspec.yaml", "build.gradle", "build.gradle.kts", "go.mod", "cargo.toml",
    "pom.xml", "composer.json", "index.html", "androidmanifest.xml",
)

KEY_ENTRY_NAMES = (
    "package.json", "requirements.txt", "pyproject.toml", "pubspec.yaml",
    "build.gradle", "build.gradle.kts", "go.mod", "cargo.toml", "pom.xml",
    "readme.md", "main.py", "agent.py", "app.py", "server.py", "index.html",
    "ui.html", "main.dart", "src", "app", "lib", "assets", "pages", "components",
    "tests", "public", "styles.css", "app.js",
)

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".html": "HTML", ".css": "CSS",
    ".kt": "Kotlin", ".java": "Java", ".dart": "Dart", ".go": "Go", ".rs": "Rust",
    ".php": "PHP", ".cs": "C#", ".rb": "Ruby", ".swift": "Swift", ".vue": "Vue",
    ".svelte": "Svelte", ".sh": "Shell", ".ps1": "PowerShell",
}

TEXT_EXTS = tuple(LANG_BY_EXT) + (
    ".txt", ".md", ".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".csv",
    ".xml", ".gradle", ".properties", ".sql", ".bat", ".cmd", ".c", ".h", ".cpp",
)


def _read_text(path, limit=65536):
    try:
        if os.path.getsize(path) > 1024 * 1024:
            return ""
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except Exception:
        return ""


def _clean_readme(text):
    t = re.sub(r"```[\s\S]*?```", " ", text or "")
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"[*_`>#|]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:240]


def _safe_list(path, limit=200):
    try:
        return os.listdir(path)[:limit]
    except Exception:
        return []


def _is_project_dir(path):
    names = _safe_list(path)
    if not names:
        return False
    low = {n.lower() for n in names}
    for m in MARKER_FILES:
        if m in low:
            return True
    if "app/src/main/androidmanifest.xml" in low:
        return True
    # مشروع بايثون بسيط: ملف .py في جذر المجلد
    return any(n.lower().endswith(".py") for n in names)


def _project_id(path):
    return "prj_" + uuid.uuid5(uuid.NAMESPACE_URL, os.path.normcase(os.path.abspath(path))).hex[:10]


def detect_project(path):
    """يكتشف مشروعًا في مجلد: الاسم واللغة والأطر وملخص README والملفات المهمة وآخر تعديل."""
    path = os.path.abspath(path)
    names = _safe_list(path, 300)
    low_map = {n.lower(): n for n in names}
    langs = []
    frameworks = []

    def add_lang(x):
        if x and x not in langs:
            langs.append(x)

    def add_fw(x):
        if x and x not in frameworks:
            frameworks.append(x)

    # package.json
    if "package.json" in low_map:
        raw = _read_text(os.path.join(path, low_map["package.json"]))
        try:
            pkg = json.loads(raw) if raw else {}
        except Exception:
            pkg = {}
        add_lang("JavaScript")
        if "tsconfig.json" in low_map:
            add_lang("TypeScript")
        deps = {}
        for k in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(pkg.get(k), dict):
                deps.update(pkg[k])
        dl = {str(k).lower() for k in deps}
        if "typescript" in dl:
            add_lang("TypeScript")
        for dep, label in (("react", "React"), ("next", "Next.js"), ("vue", "Vue"),
                           ("svelte", "Svelte"), ("express", "Express"), ("electron", "Electron"),
                           ("react-native", "React Native"), ("vite", "Vite"),
                           ("tailwindcss", "Tailwind")):
            if dep in dl:
                add_fw(label)
    # requirements.txt / pyproject.toml / setup.py
    py_blob = ""
    for fname in ("requirements.txt", "pyproject.toml", "setup.py", "setup.cfg"):
        if fname in low_map:
            add_lang("Python")
            py_blob += "\n" + _read_text(os.path.join(path, low_map[fname])).lower()
    if py_blob:
        for dep, label in (("flask", "Flask"), ("django", "Django"), ("fastapi", "FastAPI"),
                           ("streamlit", "Streamlit"), ("pyqt", "PyQt"), ("tkinter", "Tkinter"),
                           ("discord", "Discord"), ("telegram", "Telegram")):
            if dep in py_blob:
                add_fw(label)
    # pubspec.yaml
    if "pubspec.yaml" in low_map:
        add_lang("Dart")
        blob = _read_text(os.path.join(path, low_map["pubspec.yaml"])).lower()
        if "flutter" in blob:
            add_fw("Flutter")
    # Gradle / Android
    if "build.gradle" in low_map or "build.gradle.kts" in low_map:
        blob = _read_text(os.path.join(path, low_map.get("build.gradle.kts") or low_map.get("build.gradle")))
        if "android" in blob.lower() or "com.android" in blob.lower():
            add_fw("Android")
        else:
            add_fw("Gradle")
        add_lang("Kotlin" if "kotlin" in blob.lower() else "Java")
    if "androidmanifest.xml" in low_map or os.path.isfile(os.path.join(path, "app", "src", "main", "AndroidManifest.xml")):
        add_fw("Android")
    if "settings.gradle" in low_map and "Android" not in frameworks:
        pass
    if "go.mod" in low_map:
        add_lang("Go")
    if "cargo.toml" in low_map:
        add_lang("Rust")
    if "pom.xml" in low_map:
        add_lang("Java")
        add_fw("Maven")
    if "composer.json" in low_map:
        add_lang("PHP")
    if "manage.py" in low_map:
        add_lang("Python")
        add_fw("Django")

    # جولة قصيرة داخل المشروع لجمع اللغات وعدد الملفات وآخر تعديل
    files_count = 0
    last_mtime = 0.0
    stack = [(path, 0)]
    visited = 0
    while stack and files_count < MAX_FILES_PER_PROJECT and visited < 240:
        cur, depth = stack.pop(0)
        visited += 1
        try:
            entries = list(os.scandir(cur))
        except Exception:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() in SKIP_DIRS or e.name.startswith("."):
                        continue
                    if depth < 2:
                        stack.append((e.path, depth + 1))
                    continue
                if not e.is_file(follow_symlinks=False):
                    continue
                files_count += 1
                ext = os.path.splitext(e.name)[1].lower()
                if ext in LANG_BY_EXT:
                    add_lang(LANG_BY_EXT[ext])
                if e.name.lower().endswith(".csproj"):
                    add_lang("C#")
                try:
                    mt = e.stat().st_mtime
                    if mt > last_mtime:
                        last_mtime = mt
                except Exception:
                    pass
                if files_count >= MAX_FILES_PER_PROJECT:
                    break
            except Exception:
                continue
    if not last_mtime:
        try:
            last_mtime = os.path.getmtime(path)
        except Exception:
            last_mtime = time.time()

    readme = ""
    for cand in ("readme.md", "readme.txt", "readme"):
        if cand in low_map:
            readme = _clean_readme(_read_text(os.path.join(path, low_map[cand])))
            break

    key_files = []
    for cand in KEY_ENTRY_NAMES:
        if cand in low_map and low_map[cand] not in key_files:
            key_files.append(low_map[cand])
        if len(key_files) >= 8:
            break

    name = os.path.basename(path.rstrip("\\/")) or path
    if "package.json" in low_map:
        try:
            pkg = json.loads(_read_text(os.path.join(path, low_map["package.json"])) or "{}")
            if isinstance(pkg, dict) and pkg.get("name"):
                name = str(pkg["name"])[:60]
        except Exception:
            pass

    return {
        "id": _project_id(path),
        "name": name,
        "path": path,
        "languages": langs[:4],
        "language": langs[0] if langs else "",
        "frameworks": frameworks[:4],
        "readme": readme,
        "key_files": key_files,
        "files_count": files_count,
        "last_modified": int(last_mtime),
        "source": "scan",
    }


def scan_dir(root):
    """يمسح مجلد المشاريع بعمق محدود ويعيد قائمة مشاريع مكتشفة."""
    root = os.path.abspath(os.path.expanduser(root or ""))
    if not root or not os.path.isdir(root):
        return []

    if _is_project_dir(root):
        return [detect_project(root)][:MAX_PROJECTS]

    found = []
    visited = 0
    queue = [(root, 0)]
    while queue and visited < MAX_SCAN_DIRS and len(found) < MAX_PROJECTS:
        cur, depth = queue.pop(0)
        visited += 1
        try:
            entries = list(os.scandir(cur))
        except Exception:
            continue
        for e in entries:
            if len(found) >= MAX_PROJECTS or visited >= MAX_SCAN_DIRS:
                break
            try:
                if not e.is_dir(follow_symlinks=False):
                    continue
                low = e.name.lower()
                if low in SKIP_DIRS or e.name.startswith("."):
                    continue
                if _is_project_dir(e.path):
                    found.append(detect_project(e.path))
                    continue
                if depth + 1 < MAX_DEPTH:
                    queue.append((e.path, depth + 1))
            except Exception:
                continue
    return found


def normalize_project_ref(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _scaffold_slug(name):
    s = (name or "").strip()
    s = re.sub(r"[\\/:*?\"<>|]+", " ", s)
    s = re.sub(r"\s+", "-", s).strip("-.")
    s = s[:50]
    if not s:
        s = "مشروع-جديد"
    return s


def scaffold_files(name, kind, description):
    """ملفات هيكل مشروع جديد (بدون لمس القرص): {اسم الملف: المحتوى}."""
    k = (kind or "").strip().lower()
    if k in ("python", "py", "cli", "بايثون", "سطر أوامر", "أداة طرفية"):
        k = "python"
    elif k in ("html", "صفحة", "صفحة ويب", "web"):
        k = "html"
    else:
        k = "vanilla"
    title = (name or "مشروع جديد").strip() or "مشروع جديد"
    desc = (description or "").strip() or "مشروع جديد أنشأه المساعد."
    if k == "python":
        main_py = (
            "#!/usr/bin/env python3\n"
            "# -*- coding: utf-8 -*-\n"
            '"""%s — %s"""\n'
            "import argparse\n\n\n"
            "def main():\n"
            '    parser = argparse.ArgumentParser(description="%s")\n'
            '    parser.add_argument("name", nargs="?", default="", help="اسم للترحيب (اختياري)")\n'
            "    args = parser.parse_args()\n"
            '    greeting = "أهلًا" + ((" يا " + args.name) if args.name else "")\n'
            '    print(greeting + " — %s جاهز.")\n\n\n'
            'if __name__ == "__main__":\n'
            "    main()\n"
        ) % (title, desc.replace('"', "'"), title, title)
        readme = (
            "# %s\n\n%s\n\n## التشغيل\n\n```\npython main.py\n```\n" % (title, desc)
        )
        return {"README.md": readme, "main.py": main_py}
    index_html = (
        '<!DOCTYPE html>\n'
        '<html lang="ar" dir="rtl">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "  <title>%s</title>\n"
        '  <link rel="stylesheet" href="styles.css">\n'
        "</head>\n"
        "<body>\n"
        '  <main class="card">\n'
        "    <h1>%s</h1>\n"
        '    <p class="lead">%s</p>\n'
        '    <div id="app"></div>\n'
        "  </main>\n"
        '  <script src="app.js"></script>\n'
        "</body>\n"
        "</html>\n"
    ) % (title, title, desc)
    styles_css = (
        ":root { color-scheme: dark; }\n"
        "* { box-sizing: border-box; }\n"
        "body { margin: 0; min-height: 100vh; display: grid; place-items: center; "
        "font-family: Tahoma, 'Segoe UI', sans-serif; background: #0b1410; color: #e6efe9; }\n"
        ".card { width: min(560px, 92vw); padding: 26px 24px; border-radius: 16px; "
        "background: #10201a; border: 1px solid #1e3a2d; }\n"
        "h1 { margin: 0 0 8px; font-size: 22px; }\n"
        ".lead { margin: 0 0 16px; color: #9fb3a8; line-height: 1.8; }\n"
    )
    app_js = (
        "// %s — %s\n"
        "(function () {\n"
        "  'use strict';\n"
        "  var box = document.getElementById('app');\n"
        "  if (!box) return;\n"
        "  box.textContent = 'المشروع جاهز — ابدأ التعديل من app.js.';\n"
        "})();\n"
    ) % (title, desc.replace("\n", " "))
    readme = (
        "# %s\n\n%s\n\n## التشغيل\n\nافتح `index.html` في المتصفح مباشرة.\n\n"
        "## الملفات\n\n- `index.html` الصفحة\n- `styles.css` التنسيق\n- `app.js` المنطق\n"
    ) % (title, desc)
    return {"index.html": index_html, "styles.css": styles_css, "app.js": app_js, "README.md": readme}


def scaffold_kind_label(kind):
    k = (kind or "").strip().lower()
    if k in ("python", "py", "cli", "بايثون", "سطر أوامر", "أداة طرفية"):
        return "Python CLI"
    if k in ("html", "صفحة", "صفحة ويب", "web"):
        return "صفحة HTML/JS"
    return "واجهة ويب بدون React"


class ProjectsStore:
    def __init__(self, path=None):
        self.path = path or PROJECTS_FILE
        self._lock = threading.RLock()
        self.data = {"root": "", "scanned_at": 0, "projects": []}
        self._load()

    def _load(self):
        try:
            with open(self.path, "rb") as f:
                raw = f.read()
            if not raw:
                return
            obj = json.loads(_unprotect(raw).decode("utf-8"))
            if isinstance(obj, dict):
                self.data["root"] = obj.get("root") or ""
                try:
                    self.data["scanned_at"] = int(obj.get("scanned_at") or 0)
                except Exception:
                    self.data["scanned_at"] = 0
                self.data["projects"] = obj.get("projects") if isinstance(obj.get("projects"), list) else []
        except Exception:
            pass

    def _save(self):
        ensure_dirs()
        try:
            d = os.path.dirname(self.path)
            if d:
                os.makedirs(d, exist_ok=True)
            raw = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
            tmp = self.path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(_protect(raw))
            os.replace(tmp, self.path)
        except Exception:
            pass

    def list(self):
        with self._lock:
            return list(self.data.get("projects") or [])

    def root(self):
        with self._lock:
            return self.data.get("root") or ""

    def scanned_at(self):
        with self._lock:
            return int(self.data.get("scanned_at") or 0)

    def set_root(self, root):
        with self._lock:
            self.data["root"] = os.path.abspath(os.path.expanduser(str(root or "").strip())) if str(root or "").strip() else ""
            self._save()
            return self.data["root"]

    def scan(self, root=None):
        with self._lock:
            if root is not None and str(root).strip():
                self.data["root"] = os.path.abspath(os.path.expanduser(str(root).strip()))
            found = scan_dir(self.data.get("root") or "")
            found_paths = {os.path.normcase(p["path"]) for p in found}
            kept = []
            for p in self.data.get("projects") or []:
                if p.get("source") in ("scaffold", "manual") and os.path.normcase(p.get("path") or "") not in found_paths:
                    kept.append(p)
            merged = found + kept
            self.data["projects"] = merged[:MAX_PROJECTS]
            self.data["scanned_at"] = int(time.time())
            self._save()
            return self.list()

    def upsert(self, project):
        with self._lock:
            items = [p for p in (self.data.get("projects") or [])
                     if os.path.normcase(p.get("path") or "") != os.path.normcase(project.get("path") or "")]
            items.insert(0, project)
            self.data["projects"] = items[:MAX_PROJECTS]
            self._save()
            return project

    def register(self, path, source="scaffold", description="", kind=""):
        entry = detect_project(path)
        entry["source"] = source
        if description and not entry.get("readme"):
            entry["readme"] = (description or "")[:240]
        if kind and not entry.get("kind"):
            entry["kind"] = scaffold_kind_label(kind)
        self.upsert(entry)
        return entry

    def register_plan(self, folder, name, kind, description, files):
        files_list = list(files or [])
        lang = "Python" if "main.py" in files_list else "HTML"
        entry = {
            "id": _project_id(folder),
            "name": name,
            "path": os.path.abspath(folder),
            "languages": [lang] + (["JavaScript"] if "app.js" in files_list else []),
            "language": lang,
            "frameworks": [],
            "readme": (description or "")[:240],
            "key_files": files_list[:8],
            "files_count": len(files_list),
            "last_modified": int(time.time()),
            "source": "scaffold",
            "kind": scaffold_kind_label(kind),
        }
        self.upsert(entry)
        return entry

    def get(self, ref):
        """يبحث عن مشروع بالمعرّف أو الاسم أو جزء من المسار."""
        r = normalize_project_ref(ref)
        if not r:
            return None
        items = self.list()
        for p in items:
            if str(p.get("id")) == str(ref).strip():
                return p
        for p in items:
            if normalize_project_ref(p.get("name")) == r:
                return p
        for p in items:
            if r in normalize_project_ref(p.get("name")) or r in normalize_project_ref(p.get("path")):
                return p
        return None

    def remove(self, pid):
        with self._lock:
            n = len(self.data.get("projects") or [])
            self.data["projects"] = [p for p in (self.data.get("projects") or [])
                                     if str(p.get("id")) != str(pid)]
            if len(self.data["projects"]) != n:
                self._save()
                return True
        return False

    def clear(self):
        with self._lock:
            self.data["projects"] = []
            self.data["scanned_at"] = 0
            self._save()

    def system_context(self, limit=10):
        """ملخص مختصر للمشاريع يُحقن في تعليمات النظام (توفيرًا للتوكن)."""
        items = self.list()[:limit]
        if not items:
            return ""
        lines = []
        total = 0
        for p in items:
            langs = "، ".join((p.get("languages") or [])[:2]) or (p.get("language") or "غير معروفة")
            fws = (" — " + "، ".join(p.get("frameworks") or [])) if p.get("frameworks") else ""
            try:
                when = time.strftime("%Y-%m-%d", time.localtime(int(p.get("last_modified") or 0)))
            except Exception:
                when = ""
            line = "- %s (%s%s) — %s" % (p.get("name") or "مشروع", langs, fws, p.get("path") or "")
            if when:
                line += " — آخر تعديل " + when
            if p.get("readme"):
                line += " — " + str(p.get("readme"))[:120]
            if total + len(line) > 1200:
                break
            lines.append(line)
            total += len(line) + 1
        all_count = len(self.list())
        if all_count > len(lines):
            lines.append("- ...و%d مشاريع أخرى." % (all_count - len(lines)))
        return "\n".join(lines)


def iter_project_files(project_path, max_files=MAX_FILES_PER_PROJECT):
    """جولة ملفات نصية داخل مشروع مع تجاهل المجلدات الثقيلة."""
    project_path = os.path.abspath(project_path)
    count = 0
    stack = [project_path]
    while stack and count < max_files:
        cur = stack.pop(0)
        try:
            entries = list(os.scandir(cur))
        except Exception:
            continue
        for e in entries:
            if count >= max_files:
                break
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() in SKIP_DIRS or e.name.startswith("."):
                        continue
                    stack.append(e.path)
                    continue
                if not e.is_file(follow_symlinks=False):
                    continue
                ext = os.path.splitext(e.name)[1].lower()
                if ext not in TEXT_EXTS and e.name.lower() not in ("readme", "makefile", "dockerfile"):
                    continue
                count += 1
                yield e.path
            except Exception:
                continue


def read_project_files(store, project_ref, query="", file=""):
    """بحث بالاسم والمحتوى داخل مشروع، أو قراءة ملف محدد منه."""
    proj = store.get(project_ref) if store is not None else None
    if not proj:
        names = "، ".join(p.get("name") or "" for p in (store.list() if store is not None else [])[:8])
        return "ما لقيت مشروعًا باسم «%s»." % (project_ref or "") + ((" المشاريع المتاحة: " + names) if names else "")
    root = os.path.abspath(proj.get("path") or "")
    if not os.path.isdir(root):
        return "مجلد المشروع مو موجود: " + root

    def _inside(candidate):
        real = os.path.realpath(candidate)
        base = os.path.realpath(root)
        return real == base or real.startswith(base + os.sep)

    if str(file or "").strip():
        rel = str(file).strip().replace("\\", "/")
        cand = os.path.abspath(os.path.join(root, rel))
        if not _inside(cand) or not os.path.isfile(cand):
            # بحث بالاسم داخل المشروع
            base_name = os.path.basename(rel).lower()
            match = None
            for fp in iter_project_files(root, 600):
                if os.path.basename(fp).lower() == base_name:
                    match = fp
                    break
            if not match:
                return "ما لقيت الملف «%s» داخل مشروع %s." % (file, proj.get("name"))
            cand = match
        text = _read_text(cand, 12000)
        rel_out = os.path.relpath(cand, root)
        return "[%s/%s]\n%s" % (proj.get("name"), rel_out, text or "(الملف فارغ أو غير نصي)")

    words = [w for w in re.split(r"\s+", str(query or "").strip().lower()) if w]
    if not words:
        listing = "\n".join("- " + os.path.relpath(fp, root) for fp in list(iter_project_files(root, 40)))
        head = "%s — %s\nاللغة: %s%s\nآخر تعديل: %s" % (
            proj.get("name"), root,
            "، ".join(proj.get("languages") or []) or "غير معروفة",
            (" — " + "، ".join(proj.get("frameworks") or [])) if proj.get("frameworks") else "",
            time.strftime("%Y-%m-%d %H:%M", time.localtime(int(proj.get("last_modified") or 0))),
        )
        if proj.get("readme"):
            head += "\nالوصف: " + str(proj.get("readme"))
        return head + ("\n\nملفات من المشروع:\n" + listing if listing else "")

    hits = []
    for fp in iter_project_files(root, 400):
        rel = os.path.relpath(fp, root)
        name_low = os.path.basename(fp).lower()
        score = sum(2 for w in words if w in name_low or w in rel.lower())
        snippet = ""
        try:
            if os.path.getsize(fp) <= MAX_TEXT_SIZE:
                with open(fp, encoding="utf-8", errors="ignore") as f:
                    body = f.read(60000)
                if score == 0:
                    low = body.lower()
                    score += sum(1 for w in words if w in low)
                if score > 0:
                    for line in body.splitlines():
                        ll = line.strip()
                        if ll and any(w in ll.lower() for w in words):
                            snippet = ll[:180]
                            break
        except Exception:
            pass
        if score > 0:
            hits.append((score, rel, snippet))
    if not hits:
        return "ما لقيت شي يطابق «%s» داخل مشروع %s." % (query, proj.get("name"))
    hits.sort(key=lambda x: (-x[0], x[1]))
    lines = []
    for _, rel, snippet in hits[:MAX_SEARCH_RESULTS]:
        lines.append("- %s%s" % (rel, (" — " + snippet) if snippet else ""))
    return "نتائج البحث في مشروع %s عن «%s»:\n%s" % (proj.get("name"), query, "\n".join(lines))


def default_projects_base():
    return os.path.join(USER_HOME, "Documents", "DazaiProjects")


def prepare_scaffold(store, name, kind, description, base_dir=None):
    """يجهّز خطة مشروع جديد: المجلد والملفات. لا يكتب ملفات."""
    folder_name = _scaffold_slug(name)
    base = os.path.abspath(os.path.expanduser(base_dir)) if base_dir else default_projects_base()
    target = os.path.join(base, folder_name)
    suffix = 2
    while os.path.exists(target):
        target = os.path.join(base, "%s-%d" % (folder_name, suffix))
        suffix += 1
    files = scaffold_files(folder_name, kind, description)
    return {"folder": target, "name": os.path.basename(target), "kind": kind,
            "description": description or "", "files": files}
