# -*- coding: utf-8 -*-
"""بحث موثوق متعدد المصادر: يبحث في أكثر من محرك/مصدر، يفتح أهم الصفحات ويستخرج نصها،
يعيد المصادر مرقّمة مع ملاحظات اتفاق/اختلاف ليقتبس النموذج كل معلومة بمصدرها."""
import html
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DazaiDesktop/4.2"
MAX_RESULTS = 8
MAX_SOURCES = 4
MAX_PAGE_CHARS = 4200
MAX_OUTPUT_CHARS = 11000


class SearchError(Exception):
    """خطأ مفهوم بالعربية في البحث."""


def _decode(raw, ctype=""):
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I)
    enc = m.group(1) if m else "utf-8"
    try:
        return raw.decode(enc, "replace")
    except Exception:
        return raw.decode("utf-8", "replace")


def _http_get(url, timeout=12, max_bytes=700000, headers=None, data=None):
    """طلب HTTP واحد (نقطة اتصال واحدة يسهل استبدالها في الفحص)."""
    h = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json,application/rss+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ar,en;q=0.8",
    }
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type") or ""
        raw = r.read(max_bytes)
    return _decode(raw, ctype)


# ---------------------------------------------------------------- المحركات
class _DDGParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self)
        self.items = []
        self._cur = None
        self._grab = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "")
        if tag == "a" and ("result__a" in cls or "result-link" in cls):
            href = a.get("href") or ""
            self._cur = {"title": "", "url": href, "snippet": ""}
            self._grab = "title"
        elif tag == "a" and "result__snippet" in cls and self._cur is not None:
            self._grab = "snippet"
        elif self._cur is not None and tag in ("td",) and "result-snippet" in cls:
            self._grab = "snippet"

    def handle_data(self, data):
        if self._cur is not None and self._grab:
            self._cur[self._grab] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._cur is not None and self._grab == "title":
            self._finish()
        elif tag in ("a", "td") and self._cur is not None and self._grab == "snippet":
            self._grab = ""

    def _finish(self):
        item = self._cur
        self._cur = None
        self._grab = ""
        if item and item.get("url") and item.get("title"):
            self.items.append(item)


def _clean_url(url):
    url = html.unescape(url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    if "uddg=" in url:
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if q.get("uddg"):
                return q["uddg"][0]
        except Exception:
            pass
    if url.startswith("/l/?") or url.startswith("https://duckduckgo.com/l/?"):
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if q.get("uddg"):
                return q["uddg"][0]
        except Exception:
            pass
    return url


def _ddg_search(query, timeout=12):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    page = _http_get(url, timeout=timeout)
    p = _DDGParser()
    p.feed(page)
    out = []
    for it in p.items:
        u = _clean_url(it.get("url"))
        if not u.startswith("http"):
            continue
        out.append({"title": html.unescape(it["title"]).strip(),
                    "url": u, "snippet": html.unescape(it.get("snippet") or "").strip(),
                    "engine": "DuckDuckGo"})
        if len(out) >= 6:
            break
    return out


def _bing_rss_search(query, timeout=12):
    url = "https://www.bing.com/search?format=rss&q=" + urllib.parse.quote(query)
    xml_text = _http_get(url, timeout=timeout)
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        desc = html.unescape(re.sub(r"\s+", " ", desc)).strip()
        if title and link.startswith("http"):
            out.append({"title": title, "url": link, "snippet": desc, "engine": "Bing"})
        if len(out) >= 6:
            break
    return out


def _wikipedia_search(query, timeout=12):
    q = (query or "").strip()
    if not q:
        return []
    langs = ["ar", "en"] if re.search(r"[\u0600-\u06FF]", q) else ["en"]
    out = []
    for lang in langs:
        try:
            api = ("https://%s.wikipedia.org/w/api.php?action=query&list=search&srsearch=%s"
                   "&format=json&srlimit=2" % (lang, urllib.parse.quote(q)))
            d = json.loads(_http_get(api, timeout=timeout, headers={"Accept": "application/json"}))
            for r in (d.get("query") or {}).get("search") or []:
                title = r.get("title") or ""
                snippet = re.sub(r"<[^>]+>", " ", r.get("snippet") or "")
                snippet = html.unescape(re.sub(r"\s+", " ", snippet)).strip()
                page_url = "https://%s.wikipedia.org/wiki/%s" % (lang, urllib.parse.quote(title.replace(" ", "_")))
                out.append({"title": "%s — ويكيبيديا" % title if lang == "ar" else "%s — Wikipedia" % title,
                            "url": page_url, "snippet": snippet, "engine": "Wikipedia", "wiki": lang,
                            "wiki_title": title})
        except Exception:
            continue
    return out


# ---------------------------------------------------------------- قراءة الصفحات
class _TextParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "header", "footer", "nav", "form", "aside"}

    def __init__(self):
        HTMLParser.__init__(self)
        self.parts = []
        self._skip = 0
        self._title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "div", "li", "br", "h1", "h2", "h3", "h4", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip > 0:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self._title += data
        if self._skip == 0:
            self.parts.append(data)

    def text(self):
        t = "".join(self.parts)
        t = re.sub(r"[ \t\u00a0]+", " ", t)
        t = re.sub(r"\n\s*\n+", "\n", t)
        return t.strip()


def extract_text(page_html):
    """نص مقروء من صفحة HTML (بدون سكربتات وقوائم التنقل)."""
    if not page_html:
        return ""
    p = _TextParser()
    try:
        p.feed(page_html)
    except Exception:
        pass
    return p.text()


def fetch_page(url, timeout=12):
    """يفتح رابط http/https ويعيد نصه المقروء (محدود الطول)."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return "", "رابط غير مدعوم"
        raw = _http_get(url, timeout=timeout)
        if raw.lstrip().startswith("{"):
            try:
                obj = json.loads(raw)
                txt = json.dumps(obj, ensure_ascii=False)[:MAX_PAGE_CHARS]
                return txt, ""
            except Exception:
                pass
        text = extract_text(raw)
        return text[:MAX_PAGE_CHARS], ""
    except Exception as e:
        return "", str(e)[:120]


# ---------------------------------------------------------------- المقارنة
_STOP = set("""
من في على عن إلى الى عن هذا هذه ذلك التي الذي الذين مع بعد قبل عند حتى بين كان كانت يكون
هو هي هم أنا أنت نحن كل بعض غير أو ثم كما لكن إذا قد ما لا لم لن هل كيف ماذا متى أين
the and for with that this from have has are was were will would can could not but you your
into about more than over there their they them its it's been being also such may might
""".split())


def _tokens(text):
    t = (text or "").lower()
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    words = re.findall(r"[\w\u0600-\u06FF][\w\u0600-\u06FF\.\-]*", t)
    out = set()
    for w in words:
        w = w.strip(".-")
        if len(w) >= 4 and w not in _STOP:
            out.add(w)
    return out


def _numbers(text):
    return set(re.findall(r"(?<!\w)\d[\d,\.]{1,}(?!\w)", text or ""))


def compare_sources(sources, query=""):
    """مقارنة تقريبية بين المصادر: تشابه المحتوى، النقاط المشتركة، والأرقام الفريدة."""
    usable = [s for s in sources if (s.get("text") or s.get("snippet"))]
    if len(usable) < 2:
        return "مصدر واحد متاح — لا يمكن المقارنة بين مصادر متعددة."
    sets = []
    nums = []
    for s in usable:
        blob = (s.get("text") or "") + " " + (s.get("snippet") or "") + " " + (s.get("title") or "")
        sets.append(_tokens(blob))
        nums.append(_numbers((s.get("text") or "") + " " + (s.get("snippet") or "")))
    jac = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            union = sets[i] | sets[j]
            inter = sets[i] & sets[j]
            jac.append((len(inter) / len(union)) if union else 0.0)
    avg = sum(jac) / len(jac) if jac else 0.0
    if avg >= 0.16:
        verdict = "المصادر تتفق في أغلب المضمون (تشابه عالٍ: %d%%)" % int(avg * 100)
    elif avg <= 0.06:
        verdict = "المصادر تختلف وتغطي جوانب مختلفة (تشابه منخفض: %d%%) — راجعها قبل الجزم" % int(avg * 100)
    else:
        verdict = "المصادر متقاربة جزئيًا (تشابه %d%%) — قارن النقاط التالية" % int(avg * 100)
    shared = set()
    for s in sets:
        if shared:
            shared &= s
        else:
            shared = set(s)
    common = sorted(shared)[:6]
    all_nums = set()
    for n in nums:
        all_nums |= n
    only_one = []
    for idx, n in enumerate(nums):
        others = set()
        for j, m in enumerate(nums):
            if j != idx:
                others |= m
        for x in sorted(n - others)[:3]:
            if x not in only_one:
                only_one.append(x)
    parts = [verdict]
    if common:
        parts.append("كلمات مشتركة بين المصادر: " + "، ".join(common))
    if only_one:
        parts.append("أرقام وردت في مصدر واحد فقط (تأكد منها): " + "، ".join(only_one[:6]))
    return "؛ ".join(parts)


# ---------------------------------------------------------------- البحث الكامل
def _rank_items(items):
    seen = set()
    by_domain = {}
    out = []
    pref = {"Wikipedia": 0, "DuckDuckGo": 1, "Bing": 2}
    items.sort(key=lambda x: pref.get(x.get("engine"), 3))
    for it in items:
        u = it.get("url") or ""
        dom = urllib.parse.urlparse(u).netloc.lower().replace("www.", "")
        if not u or u in seen:
            continue
        if by_domain.get(dom, 0) >= 2:
            continue
        seen.add(u)
        by_domain[dom] = by_domain.get(dom, 0) + 1
        out.append(it)
        if len(out) >= MAX_RESULTS:
            break
    return out


def search(query, max_sources=3, timeout=12):
    """بحث متعدد المصادر مع فتح أهم الصفحات ومقارنتها. يعيد نصًا منسّقًا للموديل."""
    q = re.sub(r"\s+", " ", (query or "").strip())
    if not q:
        raise SearchError("اكتب ما تبحث عنه.")
    try:
        max_sources = max(1, min(int(max_sources or 3), MAX_SOURCES))
    except Exception:
        max_sources = 3
    collected = []
    engine_errors = []
    for fn in (_ddg_search, _bing_rss_search, _wikipedia_search):
        try:
            collected.extend(fn(q, timeout=timeout) or [])
        except Exception as e:
            engine_errors.append(str(e)[:80])
    results = _rank_items(collected)
    if not results:
        if engine_errors:
            raise SearchError("ما قدرت أبحث الآن (تعذّر الوصول لمحركات البحث). تأكد من الاتصال وجرّب مرة ثانية.")
        raise SearchError("ما لقيت نتائج عن: " + q)

    sources = []
    for it in results[:max_sources]:
        src = {"title": it.get("title") or it.get("url"), "url": it.get("url"),
               "snippet": it.get("snippet") or "", "engine": it.get("engine") or "",
               "domain": urllib.parse.urlparse(it.get("url") or "").netloc.replace("www.", ""),
               "text": "", "ok": False, "error": ""}
        text, err = fetch_page(src["url"], timeout=timeout)
        if text:
            src["text"] = text
            src["ok"] = True
        else:
            src["error"] = err
        sources.append(src)

    lines = ["نتائج البحث الموثوق عن: «%s» (عدد المصادر: %d)" % (q, len(sources)), ""]
    for i, s in enumerate(sources, 1):
        lines.append("[%d] %s" % (i, s["title"]))
        lines.append("الرابط: " + s["url"])
        if s.get("snippet"):
            lines.append("مقتطف: " + s["snippet"][:300])
        if s.get("text"):
            lines.append("المحتوى: " + s["text"][:MAX_PAGE_CHARS])
        elif s.get("error"):
            lines.append("(تعذّر فتح الصفحة — يُستخدم المقتطف فقط)")
        lines.append("")
    lines.append("ملاحظة المقارنة: " + compare_sources(sources, q))
    lines.append("تعليمات للموديل: اذكر مصدر كل معلومة بالرقم مثل [1] أو باسم الموقع، "
                 "وضّح أين تتفق المصادر وأين تختلف وسمِّ المصادر، وإذا لم تثبت المعلومة قل «مو متأكد» بدل التخمين.")
    out = "\n".join(lines)
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[:MAX_OUTPUT_CHARS] + "\n…(تم اقتصار النتائج)"
    return out
