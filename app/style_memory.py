# -*- coding: utf-8 -*-
"""ذاكرة الأسلوب «أسلوبي»: تتعلّم من كلام المستخدم لهجته وكلماته وعاداته
(لهجة، عبارات، ترقيم وطول الرسائل، مواضيع، تفضيلات، عادات) وتُحقن في تعليمات
النظام ليطابقه المساعد في رده. تُحفظ مشفّرة بـDPAPI في style.enc مثل بقية الذاكرة."""
import json
import os
import re
import threading
import time
import uuid

from app.config import CFG_DIR, ensure_dirs
from app.memory import _protect, _unprotect

STYLE_FILE = os.path.join(CFG_DIR, "style.enc")

MAX_ITEMS = 120
MAX_TEXT = 400

YEMENI_WORDS = [
    "أشي", "اشي", "وش", "وشتي", "بدي", "أبغى", "ابغى", "أبغي", "ابغي",
    "تبغى", "تبغي", "ياخي", "يا خي", "معهوش", "حياك", "دحين", "عساك",
    "وش رايك", "وش رأيك", "كذا", "زين", "ترى",
]
YEMENI_STRONG = {"أشي", "اشي", "وشتي", "معهوش", "ياخي", "يا خي", "تبغى", "تبغي", "حياك", "عساك"}
GULF_WORDS = ["ابي", "أبي", "ودي", "يبغى", "شلون", "شلونك", "هلا", "الحين", "ما فيه", "عطني", "سوي"]
EGYPT_WORDS = ["ازاي", "إزاي", "عايز", "عاوز", "كده", "دلوقتي", "ماشي", "خالص"]
LEVANT_WORDS = ["شو", "هيك", "منيح", "كتير", "هلق", "ليش", "مو"]

EXPRESSIONS = [
    "يا خي", "ياخي", "والله", "خلاص", "تمام", "طيب", "حلو", "ماشي", "كذا",
    "على طول", "بصراحة", "صراحة", "زين", "اوكي", "أوكي", "يعني", "بس",
]

TOPICS = {
    "تطوير التطبيقات والبرمجة": [
        "كود", "برمجه", "برمجة", "تطبيق", "تطبيقات", "بايثون", "اندرويد", "أندرويد",
        "جافا", "react", "vercel", "github", "html", "css", "جافاسكربت", "api",
        "سيرفر", "نسخه", "نسخة", "apk", "تحديث", "بناء",
    ],
    "الذكاء الاصطناعي والنماذج": [
        "ذكاء", "اصطناعي", "نموذج", "نماذج", "gemini", "gpt", "كلود", "شات",
        "ai", "مفتاح", "توكن",
    ],
    "التصميم وواجهات الاستخدام": [
        "تصميم", "واجهه", "واجهة", "ui", "ux", "الوان", "ألوان", "ايقونات",
        "أيقونات", "انيميشن",
    ],
    "المشاريع والعمل": [
        "مشروع", "مشاريع", "عميل", "شغل", "تسليم", "خطه", "خطة", "مهمه", "مهمة",
    ],
}

PREF_RE = re.compile(
    r"(?:^|[\s،,.!؟\n])((?:أنا\s+)?(?:أحب|احب|أكره|اكره|أفضل|افضل|ما\s+أحب|ما\s+احب|ما\s+أكره|ما\s+اكره|يهمني|ما\s+يهمني)\s+[^.!؟\n،]{3,100})"
)
FAST_RE = re.compile(r"(بسرعة|بأسرع|اسرع|أسرع|على طول|الحين|فورا|فورًا|بسرعه)")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]"
)


def _norm(s):
    s = str(s or "").strip().lower()
    s = re.sub(r"[\u064B-\u0652\u0640]", "", s)
    s = re.sub(r"[إأآ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", s)


def _hour_bucket(hour):
    try:
        h = int(hour) % 24
    except Exception:
        h = 12
    if 5 <= h < 12:
        return "في الصباح"
    if 12 <= h < 17:
        return "وقت الظهيرة"
    if 17 <= h < 22:
        return "في المساء"
    return "بالليل"


class StyleMemoryStore:
    def __init__(self, path=None):
        self.path = path or STYLE_FILE
        self._lock = threading.RLock()
        self.data = {"items": [], "stats": {}}
        self._load()

    def _load(self):
        try:
            with open(self.path, "rb") as f:
                raw = f.read()
            if not raw:
                return
            obj = json.loads(_unprotect(raw).decode("utf-8"))
            if isinstance(obj, dict):
                items = obj.get("items")
                stats = obj.get("stats")
                self.data = {
                    "items": items if isinstance(items, list) else [],
                    "stats": stats if isinstance(stats, dict) else {},
                }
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
    def items(self):
        with self._lock:
            return [dict(it) for it in self.data.get("items") or []]

    def count(self):
        with self._lock:
            return len(self.data.get("items") or [])

    def add(self, text, kind="fact", source="user"):
        text = re.sub(r"\s+", " ", str(text or "").strip())[:MAX_TEXT]
        if len(text) < 3:
            return None
        with self._lock:
            key = "manual:" + _norm(text)[:80]
            item, _new = self._upsert(kind, key, text, source)
            self._save()
            return item

    def update(self, item_id, text):
        text = re.sub(r"\s+", " ", str(text or "").strip())[:MAX_TEXT]
        if len(text) < 3:
            return None
        with self._lock:
            for it in self.data.get("items") or []:
                if it.get("id") == item_id:
                    it["text"] = text
                    it["ts"] = int(time.time())
                    it["edited"] = True
                    self._save()
                    return dict(it)
        return None

    def delete(self, item_id):
        with self._lock:
            before = len(self.data.get("items") or [])
            self.data["items"] = [it for it in (self.data.get("items") or []) if it.get("id") != item_id]
            if len(self.data["items"]) != before:
                self._save()
                return True
        return False

    def clear(self):
        with self._lock:
            self.data = {"items": [], "stats": {}}
            self._save()

    # ---------- استخراج وتعلّم ----------
    def _upsert(self, kind, key, text, source="auto"):
        text = re.sub(r"\s+", " ", str(text or "").strip())[:MAX_TEXT]
        if len(text) < 3:
            return None, False
        now = int(time.time())
        for it in self.data.setdefault("items", []):
            if it.get("key") == key:
                changed = False
                if it.get("text") != text and not it.get("edited"):
                    it["text"] = text
                    changed = True
                it["hits"] = int(it.get("hits") or 0) + 1
                it["ts"] = now
                if changed:
                    it["id"] = it.get("id") or uuid.uuid4().hex[:10]
                return (dict(it) if changed else None), False
        item = {
            "id": uuid.uuid4().hex[:10],
            "key": key,
            "kind": kind,
            "text": text,
            "source": source,
            "hits": 1,
            "ts": now,
        }
        items = self.data.setdefault("items", [])
        items.append(item)
        if len(items) > MAX_ITEMS:
            self.data["items"] = items[-MAX_ITEMS:]
        return dict(item), True

    def learn(self, text, source="user"):
        """يتعلّم من رسالة المستخدم: لهجة، عبارات، ترقيم وطول، مواضيع، تفضيلات، عادات."""
        t = re.sub(r"\s+", " ", str(text or "").strip())
        if len(t) < 2:
            return []
        added = []
        with self._lock:
            stats = self.data.setdefault("stats", {})
            stats["msgs"] = int(stats.get("msgs") or 0) + 1
            words = re.findall(r"[\w\u0600-\u06FF]+", t)
            stats["words_sum"] = int(stats.get("words_sum") or 0) + len(words)
            hour = time.localtime().tm_hour
            hours = stats.get("hours")
            if not (isinstance(hours, list) and len(hours) == 24):
                hours = [0] * 24
            hours[hour] = int(hours[hour] or 0) + 1
            stats["hours"] = hours

            stripped = t.rstrip()
            if stripped and stripped[-1] not in ".!؟?،,":
                stats["no_punct"] = int(stats.get("no_punct") or 0) + 1
            if "؟" in t or "?" in t:
                stats["q"] = int(stats.get("q") or 0) + 1
            if EMOJI_RE.search(t):
                stats["emoji"] = int(stats.get("emoji") or 0) + 1
            if FAST_RE.search(t):
                stats["fast"] = int(stats.get("fast") or 0) + 1

            ntext = " " + _norm(t) + " "
            ntokens = set(_norm(t).split())

            def has_marker(marker):
                nm = _norm(marker)
                if not nm:
                    return False
                if " " in nm:
                    return (" " + nm + " ") in ntext
                return nm in ntokens

            # اللهجة
            dialect_hits = []
            for w in YEMENI_WORDS:
                if has_marker(w) and w not in dialect_hits:
                    dialect_hits.append(w)
            if len(dialect_hits) >= 2 or any(w in YEMENI_STRONG for w in dialect_hits):
                samples = "، ".join("«%s»" % w for w in dialect_hits[:4])
                it, _n = self._upsert("لهجة", "dialect:yemeni",
                                      "يتكلّم بلهجة يمنية: يستخدم %s" % samples, source)
                if it:
                    added.append(it)
            else:
                for label, words_list in (("خليجية", GULF_WORDS), ("مصرية", EGYPT_WORDS), ("شامية", LEVANT_WORDS)):
                    hits = [w for w in words_list if has_marker(w)]
                    if len(hits) >= 2:
                        samples = "، ".join("«%s»" % w for w in hits[:3])
                        it, _n = self._upsert("لهجة", "dialect:" + _norm(label),
                                              "يتكلّم بلهجة %s: يستخدم %s" % (label, samples), source)
                        if it:
                            added.append(it)
                        break

            # العبارات المفضّلة
            expr = stats.get("expr")
            if not isinstance(expr, dict):
                expr = {}
            for ph in EXPRESSIONS:
                if has_marker(ph):
                    expr[ph] = int(expr.get(ph) or 0) + 1
                    if expr[ph] >= 2:
                        it, _n = self._upsert("عبارة", "expr:" + _norm(ph),
                                              "يستخدم عبارة «%s» كثيرًا" % ph, source)
                        if it:
                            added.append(it)
            stats["expr"] = expr

            # المواضيع
            topic_counts = stats.get("topics")
            if not isinstance(topic_counts, dict):
                topic_counts = {}
            for topic, kws in TOPICS.items():
                if any(_norm(k) in ntext for k in kws):
                    topic_counts[topic] = int(topic_counts.get(topic) or 0) + 1
                    if topic_counts[topic] >= 3:
                        it, _n = self._upsert("موضوع", "topic:" + _norm(topic),
                                              "يتكلم كثير عن %s" % topic, source)
                        if it:
                            added.append(it)
            stats["topics"] = topic_counts

            # تفضيلات صريحة (مرة واحدة لكل رسالة)
            m = PREF_RE.search(t)
            if m:
                clause = re.sub(r"\s+", " ", m.group(1)).strip()[:180]
                if len(clause) >= 5:
                    it, _n = self._upsert("تفضيل", "pref:" + _norm(clause)[:70],
                                          "تفضيل صريح: " + clause, source)
                    if it:
                        added.append(it)

            # عادات (بعد عدة رسائل)
            msgs = int(stats.get("msgs") or 0)
            if msgs >= 4:
                if int(stats.get("fast") or 0) >= 2:
                    it, _n = self._upsert("عادة", "habit:fast",
                                          "يحب السرعة والتنفيذ الفوري في طلباته", source)
                    if it:
                        added.append(it)
                if int(stats.get("no_punct") or 0) / float(msgs) >= 0.7:
                    it, _n = self._upsert("ترقيم", "punct:none",
                                          "يكتب عادة بدون نقطة في نهاية الجمل", source)
                    if it:
                        added.append(it)
                if int(stats.get("q") or 0) / float(msgs) >= 0.3:
                    it, _n = self._upsert("ترقيم", "punct:q",
                                          "يستخدم علامة الاستفهام «؟» في أسئلته", source)
                    if it:
                        added.append(it)
                if int(stats.get("emoji") or 0) / float(msgs) >= 0.3:
                    it, _n = self._upsert("عادة", "habit:emoji",
                                          "يحب الإيموجي في كلامه", source)
                    if it:
                        added.append(it)
                avg = int(stats.get("words_sum") or 0) / float(msgs)
                if 0 < avg <= 7:
                    it, _n = self._upsert("عادة", "habit:short",
                                          "رسائله قصيرة ومختصرة (حوالي %d كلمات في الرسالة)" % int(round(avg)), source)
                    if it:
                        added.append(it)
                if msgs >= 5:
                    buckets = {}
                    for h in range(24):
                        c = int(hours[h] or 0)
                        if c:
                            b = _hour_bucket(h)
                            buckets[b] = buckets.get(b, 0) + c
                    if buckets:
                        best = max(buckets.items(), key=lambda kv: kv[1])
                        if best[1] / float(msgs) >= 0.5:
                            it, _n = self._upsert("عادة", "habit:time",
                                                  "غالبًا يراسل %s" % best[0], source)
                            if it:
                                added.append(it)

            self._save()
        return added

    def learn_from_history(self, history):
        """يتعلّم من رسائل المستخدم في المحادثة الحالية."""
        added = []
        for m in history or []:
            if not isinstance(m, dict) or m.get("role") != "user":
                continue
            t = str(m.get("text") or "").strip()
            if not t:
                continue
            if len(t) > 1500:
                t = t[:1500]
            try:
                for it in self.learn(t, source="chat"):
                    added.append(it)
            except Exception:
                continue
        return added

    def system_context(self, limit=40):
        with self._lock:
            items = [it for it in (self.data.get("items") or []) if it.get("text")][-limit:]
        lines = []
        for it in items:
            kind = it.get("kind") or ""
            lines.append("- %s%s" % (("[" + kind + "] ") if kind else "", it.get("text")))
        return "\n".join(lines)
