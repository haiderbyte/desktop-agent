# -*- coding: utf-8 -*-
"""المهارات: إجراءات يعلّمها المستخدم للمساعد — اسم عربي، وصف تشغيل (متى تُستخدم)،
خطوات مرتّبة (أداة بوسائطها أو خطوة نصية)، وجدولة اختيارية. تُحفظ مشفّرة بـDPAPI
في skills.enc وتُطابَق تلقائيًا مع طلبات المستخدم."""
import json
import os
import re
import threading
import time
import uuid

from app.config import CFG_DIR, ensure_dirs
from app.memory import _protect, _unprotect

SKILLS_FILE = os.path.join(CFG_DIR, "skills.enc")

MAX_SKILLS = 60
MAX_STEPS = 20

STOP_WORDS = {
    "كل", "يوم", "من", "في", "على", "عن", "الى", "إلى", "يا", "لو", "هذا", "هذه",
    "ذا", "اللي", "التي", "الذي", "عشان", "بعد", "قبل", "ثم", "و", "او", "أو",
    "ما", "لا", "هو", "هي", "انا", "أنت", "انت", "لي", "عني", "الي", "هنا",
    "الآن", "الان", "ابغي", "أبغي", "ابغى", "أبغى", "بدي", "اريد", "أريد",
}

DAY_NAMES = {
    "السبت": 5,
    "الاحد": 6,
    "الأحد": 6,
    "الاثنين": 0,
    "الإثنين": 0,
    "الثلاثاء": 1,
    "الاربعاء": 2,
    "الأربعاء": 2,
    "الخميس": 3,
    "الجمعة": 4,
}

TOOL_LINE_RE = re.compile(r"^(?:أداة|tool)\s*[:：]?\s*([a-zA-Z_][\w]*)\s*(.*)$", re.I)


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[\u064B-\u0652\u0640]", "", s)
    s = re.sub(r"[إأآ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\w\u0600-\u06FF]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _tokens(text):
    out = []
    for w in norm(text).split():
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        if w and w not in STOP_WORDS and len(w) > 1:
            out.append(w)
    return out


def _parse_json_lenient(txt):
    """قراءة JSON متسامحة: يقبل الفواصل العادية والاقتباس المفرد والمسارات الويندوزية الخام."""
    raw = str(txt if txt is not None else "").strip()
    if not raw:
        return {}
    for candidate in (raw, raw.replace("'", '"')):
        try:
            return json.loads(candidate)
        except Exception:
            pass
    fixed = re.sub(r'(?<!\\)\\(?![\\/"bfnrtu])', r'\\\\', raw)
    try:
        return json.loads(fixed)
    except Exception:
        return {}


def normalize_steps(steps):
    """يحوّل الخطوات من نص/قائمة/JSON إلى قائمة موحّدة: tool أو prompt."""
    if steps is None:
        return []
    if isinstance(steps, str):
        s = steps.strip()
        if not s:
            return []
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                steps = parsed
            elif isinstance(parsed, dict):
                steps = [parsed]
            else:
                steps = [x for x in s.splitlines() if x.strip()]
        except Exception:
            steps = [x for x in s.splitlines() if x.strip()]
    if isinstance(steps, dict):
        steps = [steps]
    if not isinstance(steps, (list, tuple)):
        return []
    out = []
    for raw in steps:
        if len(out) >= MAX_STEPS:
            break
        if isinstance(raw, dict):
            tool = str(raw.get("tool") or raw.get("name") or "").strip()
            prompt = str(raw.get("prompt") or raw.get("text") or "").strip()
            if tool and not prompt:
                args = raw.get("args")
                if args is None:
                    args = raw.get("arguments")
                if args is None:
                    args = {}
                if isinstance(args, str):
                    args = _parse_json_lenient(args)
                if not isinstance(args, dict):
                    args = {}
                out.append({"type": "tool", "name": tool[:60], "args": args})
            elif prompt:
                out.append({"type": "prompt", "prompt": prompt[:1000]})
            elif tool:
                out.append({"type": "tool", "name": tool[:60], "args": {}})
        elif isinstance(raw, str):
            line = raw.strip()
            if not line:
                continue
            m = TOOL_LINE_RE.match(line)
            if m:
                args = {}
                rest = (m.group(2) or "").strip()
                if rest:
                    args = _parse_json_lenient(rest)
                if not isinstance(args, dict):
                    args = {}
                out.append({"type": "tool", "name": m.group(1)[:60], "args": args})
            else:
                p = re.sub(r"^(?:نص|prompt)\s*[:：]\s*", "", line, flags=re.I)
                out.append({"type": "prompt", "prompt": p[:1000]})
    return out


def parse_schedule(schedule):
    """يقبل نصًا فيه وقت HH:MM وربما اسم يوم. يرجع dict أو None."""
    s = str(schedule or "").strip()
    if not s:
        return None
    m = re.search(r"(\d{1,2})\s*[:：]\s*(\d{2})", s)
    if not m:
        return None
    h = int(m.group(1))
    mi = int(m.group(2))
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    ns = norm(s)
    weekday = None
    for name, wd in DAY_NAMES.items():
        if norm(name) in ns:
            weekday = wd
            break
    return {"hour": h, "minute": mi, "weekday": weekday}


class SkillsStore:
    def __init__(self, path=None):
        self.path = path or SKILLS_FILE
        self._lock = threading.RLock()
        self.data = {"skills": []}
        self._load()

    def _load(self):
        try:
            with open(self.path, "rb") as f:
                raw = f.read()
            if not raw:
                return
            obj = json.loads(_unprotect(raw).decode("utf-8"))
            if isinstance(obj, dict) and isinstance(obj.get("skills"), list):
                self.data = {"skills": obj["skills"]}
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
            try:
                raw = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
                with open(self.path, "wb") as f:
                    f.write(_protect(raw))
            except Exception:
                pass

    # ---------- CRUD ----------
    def list(self):
        with self._lock:
            return [dict(s) for s in (self.data.get("skills") or [])]

    def get(self, name_or_id):
        key = str(name_or_id or "").strip()
        if not key:
            return None
        with self._lock:
            for s in self.data.get("skills") or []:
                if s.get("id") == key:
                    return dict(s)
            nk = norm(key)
            for s in self.data.get("skills") or []:
                if norm(s.get("name")) == nk:
                    return dict(s)
            matches = [s for s in (self.data.get("skills") or []) if nk and nk in norm(s.get("name"))]
            if len(matches) == 1:
                return dict(matches[0])
        return None

    def save_skill(self, name, trigger, steps=None, schedule="", enabled=True, skill_id=None):
        name = re.sub(r"\s+", " ", str(name or "").strip())[:60]
        trigger = re.sub(r"\s+", " ", str(trigger or "").strip())[:200]
        if not name:
            return None, False
        if not trigger:
            trigger = name
        clean_steps = normalize_steps(steps)
        schedule = str(schedule or "").strip()[:80]
        now = int(time.time())
        with self._lock:
            items = self.data.setdefault("skills", [])
            existing = None
            if skill_id:
                existing = next((s for s in items if s.get("id") == skill_id), None)
            if existing is None:
                nk = norm(name)
                existing = next((s for s in items if norm(s.get("name")) == nk), None)
            if existing is not None:
                existing["name"] = name
                existing["trigger"] = trigger
                existing["steps"] = clean_steps
                existing["schedule"] = schedule
                existing["enabled"] = bool(enabled)
                existing["updated"] = now
                self._save()
                return dict(existing), False
            skill = {
                "id": "sk_" + uuid.uuid4().hex[:8],
                "name": name,
                "trigger": trigger,
                "steps": clean_steps,
                "schedule": schedule,
                "enabled": bool(enabled),
                "created": now,
                "updated": now,
                "last_run": 0,
                "last_scheduled": 0,
                "runs": 0,
            }
            items.append(skill)
            if len(items) > MAX_SKILLS:
                self.data["skills"] = items[-MAX_SKILLS:]
            self._save()
            return dict(skill), True

    def delete(self, name_or_id):
        key = str(name_or_id or "").strip()
        if not key:
            return False
        with self._lock:
            items = self.data.get("skills") or []
            skill = self.get(key)
            if not skill:
                return False
            before = len(items)
            self.data["skills"] = [s for s in items if s.get("id") != skill.get("id")]
            if len(self.data["skills"]) != before:
                self._save()
                return True
        return False

    def set_enabled(self, name_or_id, enabled):
        with self._lock:
            skill = self.get(name_or_id)
            if not skill:
                return None
            for s in self.data.get("skills") or []:
                if s.get("id") == skill.get("id"):
                    s["enabled"] = bool(enabled)
                    s["updated"] = int(time.time())
                    self._save()
                    return dict(s)
        return None

    def mark_run(self, skill_id, when=None):
        now = int(when if when is not None else time.time())
        with self._lock:
            for s in self.data.get("skills") or []:
                if s.get("id") == skill_id:
                    s["last_run"] = now
                    s["runs"] = int(s.get("runs") or 0) + 1
                    self._save()
                    return True
        return False

    def mark_scheduled(self, skill_id, when=None):
        now = int(when if when is not None else time.time())
        with self._lock:
            for s in self.data.get("skills") or []:
                if s.get("id") == skill_id:
                    s["last_scheduled"] = now
                    self._save()
                    return True
        return False

    # ---------- المطابقة والجدولة ----------
    def _score(self, skill, text):
        req = _tokens(text)
        trig = _tokens(skill.get("trigger") or "")
        if not req or not trig:
            return 0.0
        req_s = set(req)
        trig_s = set(trig)
        ov = len(trig_s & req_s)
        if not ov:
            return 0.0
        score = ov / float(len(trig_s))
        nt = " " + norm(text) + " "
        ntr = norm(skill.get("trigger") or "")
        if len(ntr) >= 3 and (" " + ntr + " ") in nt:
            score += 0.25
        return score

    def match(self, text):
        """أفضل مهارة مفعّلة يطابق وصف تشغيلها طلب المستخدم."""
        t = str(text or "").strip()
        if not t:
            return None
        best = None
        best_score = 0.0
        with self._lock:
            skills = [dict(s) for s in (self.data.get("skills") or []) if s.get("enabled")]
        for s in skills:
            sc = self._score(s, t)
            if sc > best_score + 1e-9:
                best = s
                best_score = sc
        if best is not None and best_score >= 0.6:
            return best
        return None

    def due_skills(self, now=None):
        """المهارات المفعّلة اللي جاء وقت جدولتها اليوم ولم تُشغَّل جدولةً بعد."""
        now_ts = float(now if now is not None else time.time())
        lt = time.localtime(now_ts)
        today_minutes = lt.tm_hour * 60 + lt.tm_min
        today_date = (lt.tm_year, lt.tm_mon, lt.tm_mday)
        due = []
        with self._lock:
            skills = [dict(s) for s in (self.data.get("skills") or []) if s.get("enabled")]
        for s in skills:
            sched = parse_schedule(s.get("schedule"))
            if not sched:
                continue
            if sched["weekday"] is not None and lt.tm_wday != sched["weekday"]:
                continue
            if today_minutes < sched["hour"] * 60 + sched["minute"]:
                continue
            last = int(s.get("last_scheduled") or 0)
            if last:
                llt = time.localtime(last)
                if (llt.tm_year, llt.tm_mon, llt.tm_mday) == today_date:
                    continue
            due.append(s)
        return due

    # ---------- نص للموديل ----------
    def context_prompt(self):
        with self._lock:
            skills = [dict(s) for s in (self.data.get("skills") or []) if s.get("enabled")]
        if not skills:
            return ""
        lines = []
        for s in skills[:30]:
            line = "- %s — متى تُستخدم: %s" % (s.get("name"), s.get("trigger") or s.get("name"))
            if s.get("schedule"):
                line += " (مجدولة: %s)" % s.get("schedule")
            lines.append(line)
        return "\n[مهارات محفوظة عند المستخدم — استخدم run_skill لتشغيلها عند الطلب]\n" + "\n".join(lines)

    def describe(self, skill):
        if not skill:
            return ""
        steps = skill.get("steps") or []
        parts = []
        for i, st in enumerate(steps, 1):
            if st.get("type") == "tool":
                parts.append("%d) أداة %s" % (i, st.get("name")))
            else:
                parts.append("%d) نص: %s" % (i, str(st.get("prompt") or "")[:80]))
        return "%s — %s%s%s" % (
            skill.get("name"),
            skill.get("trigger") or "",
            (" — الخطوات: " + "، ".join(parts)) if parts else "",
            (" — جدولة: " + skill.get("schedule")) if skill.get("schedule") else "",
        )
