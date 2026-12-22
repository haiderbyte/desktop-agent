# -*- coding: utf-8 -*-
"""الربط: تطبيقات خارجية (Gmail وأخواتها) وسيرفر MCP عبر HTTP.

كل المفاتيح تُحفظ داخل cfg["connectors"] الذي يخزّنه config.py مشفّرًا بـDPAPI في
secrets.enc ولا يُكتب في config.json. أدوات كل تطبيق مربوطة تُعرَض للنموذج مثل
أدوات التطبيق نفسها وتمر بنفس بوابة الموافقة (موافق/رفض).
"""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from email.mime.text import MIMEText

UA = "DazaiDesktop/4.2"
TIMEOUT = 20
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"
GCAL_API = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
GITHUB_API = "https://api.github.com"
NOTION_API = "https://api.notion.com/v1"
SLACK_API = "https://slack.com/api"
LINEAR_API = "https://api.linear.app/graphql"
TODOIST_API = "https://api.todoist.com/api/v1"

S = {"type": "string"}
N = {"type": "number"}
B = {"type": "boolean"}


def _obj(props=None, required=None):
    out = {"type": "object", "properties": props or {}}
    if required:
        out["required"] = required
    return out


# ---------------------------------------------------------------- الكتالوج
CATALOG = [
    {
        "id": "gmail",
        "name": "Gmail",
        "letter": "G",
        "color": "#EA4335",
        "description": "يقرأ بريدك ويلخّصه ويرد بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "OAuth Access Token", "secret": True,
             "placeholder": "ya29....", "hint": "تذكرة وصول OAuth لحسابك في Google بصلاحية Gmail"},
        ],
        "required": ["token"],
    },
    {
        "id": "google_calendar",
        "name": "Google Calendar",
        "letter": "C",
        "color": "#4285F4",
        "description": "يقرأ مواعيدك ويضيف أحداثًا لتقويمك بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "OAuth Access Token", "secret": True,
             "placeholder": "ya29....", "hint": "تذكرة وصول OAuth بصلاحية Calendar"},
        ],
        "required": ["token"],
    },
    {
        "id": "github",
        "name": "GitHub",
        "letter": "G",
        "color": "#30363d",
        "description": "يقرأ حسابك وقضايا مستودعاتك، وينشئ قضايا بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "Personal Access Token", "secret": True,
             "placeholder": "ghp_...", "hint": "توكن GitHub بصلاحية repo أو قراءة عامة"},
        ],
        "required": ["token"],
    },
    {
        "id": "drive",
        "name": "Google Drive",
        "letter": "D",
        "color": "#0F9D58",
        "description": "يعرض أحدث ملفاتك في درايف أو يبحث فيها بالاسم.",
        "fields": [
            {"key": "token", "label": "OAuth Access Token", "secret": True,
             "placeholder": "ya29....", "hint": "تذكرة وصول OAuth بصلاحية Drive"},
        ],
        "required": ["token"],
    },
    {
        "id": "notion",
        "name": "Notion",
        "letter": "N",
        "color": "#9aa0a6",
        "description": "يبحث في صفحاتك وقواعد بياناتك في نوتيون.",
        "fields": [
            {"key": "token", "label": "Integration Token", "secret": True,
             "placeholder": "ntn_...", "hint": "توكن التكامل الداخلي من إعدادات نوتيون"},
        ],
        "required": ["token"],
    },
    {
        "id": "slack",
        "name": "Slack",
        "letter": "S",
        "color": "#4A154B",
        "description": "يرسل رسائل لقنوات سلاك بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "Bot/User Token", "secret": True,
             "placeholder": "xoxb-...", "hint": "توكن بوت أو مستخدم بصلاحية chat:write"},
        ],
        "required": ["token"],
    },
    {
        "id": "linear",
        "name": "Linear",
        "letter": "L",
        "color": "#5E6AD2",
        "description": "يعرض القضايا المسندة إليك في Linear.",
        "fields": [
            {"key": "token", "label": "API Key", "secret": True,
             "placeholder": "lin_api_...", "hint": "مفتاح API الشخصي من إعدادات Linear"},
        ],
        "required": ["token"],
    },
    {
        "id": "todoist",
        "name": "Todoist",
        "letter": "T",
        "color": "#E44332",
        "description": "يعرض مهامك ويضيف مهامًا جديدة بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "API Token", "secret": True,
             "placeholder": "...", "hint": "التوكن من إعدادات تكامل Todoist"},
        ],
        "required": ["token"],
    },
    {
        "id": "telegram",
        "name": "Telegram",
        "letter": "T",
        "color": "#229ED9",
        "description": "يرسل رسائل لنفسك عبر بوت تيليجرام الخاص بك بعد موافقتك.",
        "fields": [
            {"key": "token", "label": "Bot Token", "secret": True,
             "placeholder": "123456:ABC...", "hint": "توكن البوت من BotFather"},
            {"key": "chat_id", "label": "معرّف المحادثة (chat id)", "secret": False,
             "placeholder": "123456789", "hint": "أرسل رسالة للبوت ثم استخدم @userinfobot"},
        ],
        "required": ["token", "chat_id"],
    },
    {
        "id": "mcp",
        "name": "سيرفر MCP مخصص",
        "letter": "M",
        "color": "#2f9e7a",
        "description": "يربط أي سيرفر MCP عبر HTTP (JSON-RPC 2.0) ويستدعي أدواته بعد موافقتك.",
        "fields": [
            {"key": "url", "label": "رابط سيرفر MCP (HTTP/HTTPS)", "secret": False,
             "placeholder": "https://example.com/mcp", "hint": "نقطة نهاية Streamable HTTP لسيرفر MCP"},
            {"key": "token", "label": "مفتاح Authorization (اختياري)", "secret": True,
             "placeholder": "Bearer token", "hint": "يُرسل كـ Authorization: Bearer إذا وُجد"},
        ],
        "required": ["url"],
    },
]

_SPEC_BY_ID = {c["id"]: c for c in CATALOG}

# ------------------------------------------------------------ أدوات الربط
CONNECTOR_TOOLS = {
    "gmail_list_messages": {
        "cid": "gmail", "name_ar": "قراءة قائمة البريد", "short": "آخر رسائل بريدك",
        "description": "يعرض رسائل بريد Gmail (مع بحث اختياري مثل from:x أو is:unread) بعد موافقتك.",
        "parameters": _obj({"query": S, "max_results": N}),
    },
    "gmail_read_message": {
        "cid": "gmail", "name_ar": "قراءة رسالة بريد", "short": "نص رسالة من بريدك",
        "description": "يقرأ رسالة من بريد Gmail بمعرّفها ويعرض المرسل والموضوع والنص.",
        "parameters": _obj({"message_id": S}, ["message_id"]),
    },
    "gmail_send_email": {
        "cid": "gmail", "name_ar": "إرسال بريد", "short": "إرسال بريد من حسابك",
        "description": "يرسل بريدًا من حساب Gmail الخاص بك بعد موافقتك.",
        "parameters": _obj({"to": S, "subject": S, "body": S}, ["to", "subject", "body"]),
        "destructive": True,
    },
    "gcal_list_events": {
        "cid": "google_calendar", "name_ar": "قراءة التقويم", "short": "أقرب مواعيدك",
        "description": "يعرض أقرب أحداث تقويم Google.",
        "parameters": _obj({"max_results": N}),
    },
    "gcal_create_event": {
        "cid": "google_calendar", "name_ar": "إضافة موعد للتقويم", "short": "حدث جديد في تقويمك",
        "description": "يضيف حدثًا لتقويم Google بعد موافقتك (الأوقات ISO 8601).",
        "parameters": _obj({"summary": S, "start": S, "end": S, "description": S}, ["summary", "start", "end"]),
        "destructive": True,
    },
    "github_me": {
        "cid": "github", "name_ar": "بيانات حساب GitHub", "short": "من أنت في GitHub",
        "description": "يعرض بيانات حساب GitHub المربوط.",
        "parameters": _obj({}),
    },
    "github_list_issues": {
        "cid": "github", "name_ar": "قضايا مستودع", "short": "قضايا GitHub",
        "description": "يعرض قضايا مستودع GitHub (owner/repo).",
        "parameters": _obj({"repo": S, "state": S}, ["repo"]),
    },
    "github_create_issue": {
        "cid": "github", "name_ar": "إنشاء قضية", "short": "قضية جديدة في GitHub",
        "description": "ينشئ قضية جديدة في مستودع GitHub بعد موافقتك.",
        "parameters": _obj({"repo": S, "title": S, "body": S}, ["repo", "title"]),
        "destructive": True,
    },
    "drive_list_files": {
        "cid": "drive", "name_ar": "ملفات درايف", "short": "أحدث ملفات Google Drive",
        "description": "يعرض أحدث ملفات Google Drive أو يبحث فيها بالاسم.",
        "parameters": _obj({"query": S}),
    },
    "notion_search": {
        "cid": "notion", "name_ar": "بحث في نوتيون", "short": "صفحات Notion",
        "description": "يبحث في صفحات وقواعد بيانات Notion.",
        "parameters": _obj({"query": S}),
    },
    "slack_post_message": {
        "cid": "slack", "name_ar": "إرسال رسالة سلاك", "short": "رسالة لقناة Slack",
        "description": "يرسل رسالة لقناة Slack بعد موافقتك.",
        "parameters": _obj({"channel": S, "text": S}, ["channel", "text"]),
        "destructive": True,
    },
    "linear_list_issues": {
        "cid": "linear", "name_ar": "قضايا Linear", "short": "قضاياك المسندة في Linear",
        "description": "يعرض القضايا المسندة إليك في Linear.",
        "parameters": _obj({"limit": N}),
    },
    "todoist_list_tasks": {
        "cid": "todoist", "name_ar": "مهام Todoist", "short": "مهامك المفتوحة",
        "description": "يعرض مهامك المفتوحة في Todoist.",
        "parameters": _obj({}),
    },
    "todoist_add_task": {
        "cid": "todoist", "name_ar": "إضافة مهمة Todoist", "short": "مهمة جديدة",
        "description": "يضيف مهمة جديدة في Todoist بعد موافقتك.",
        "parameters": _obj({"content": S, "due_string": S}, ["content"]),
        "destructive": True,
    },
    "telegram_send_message": {
        "cid": "telegram", "name_ar": "رسالة تيليجرام", "short": "رسالة لبوت تيليجرام",
        "description": "يرسل رسالة عبر بوت تيليجرام الخاص بك بعد موافقتك.",
        "parameters": _obj({"text": S}, ["text"]),
        "destructive": True,
    },
    "mcp_list_tools": {
        "cid": "mcp", "name_ar": "أدوات سيرفر MCP", "short": "قائمة أدوات MCP",
        "description": "يسأل سيرفر MCP عن أدواته المتاحة.",
        "parameters": _obj({}),
    },
    "mcp_call": {
        "cid": "mcp", "name_ar": "استدعاء أداة MCP", "short": "تنفيذ أداة على سيرفر MCP",
        "description": "يستدعي أداة على سيرفر MCP بالاسم مع وسائط JSON بعد موافقتك.",
        "parameters": _obj({"tool": S, "arguments": {"type": "object"}}, ["tool"]),
        "destructive": True,
    },
}


def _conns(cfg):
    c = (cfg or {}).get("connectors")
    return c if isinstance(c, dict) else {}


def _saved(cfg, cid):
    v = _conns(cfg).get(cid)
    return v if isinstance(v, dict) else {}


def _is_connected(cid, conns):
    spec = _SPEC_BY_ID.get(cid)
    if not spec:
        return False
    saved = conns.get(cid) if isinstance(conns.get(cid), dict) else {}
    for key in spec.get("required") or []:
        if not str(saved.get(key) or "").strip():
            return False
    return True


def _slug(name):
    out = "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in str(name or ""))
    return out.strip("_")[:48] or "tool"


def _mcp_cached(cfg):
    tools = (_saved(cfg, "mcp").get("tools") or [])
    return tools if isinstance(tools, list) else []


def _dynamic_name_map(cfg):
    out = {}
    for t in _mcp_cached(cfg)[:40]:
        if isinstance(t, dict) and t.get("name"):
            out["mcp__" + _slug(t.get("name"))] = t.get("name")
    return out


def tools_specs(cfg):
    """تعريفات أدوات الموديل للتطبيقات المربوطة + سيرفر MCP (تُضاف لأدوات التطبيق)."""
    conns = _conns(cfg)
    out = []
    for name, meta in CONNECTOR_TOOLS.items():
        if _is_connected(meta["cid"], conns):
            out.append({"name": name, "description": meta["description"], "parameters": meta["parameters"]})
    if _is_connected("mcp", conns):
        for full, orig in _dynamic_name_map(cfg).items():
            t = next((x for x in _mcp_cached(cfg) if isinstance(x, dict) and x.get("name") == orig), {})
            schema = t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else _obj({})
            desc = (t.get("description") or ("أداة من سيرفر MCP: " + orig))[:400]
            out.append({"name": full, "description": "سيرفر MCP: " + desc, "parameters": schema})
    return out


def is_tool(name):
    name = str(name or "")
    return name in CONNECTOR_TOOLS or name.startswith("mcp__")


def has_tool(cfg, name):
    name = str(name or "")
    if name in CONNECTOR_TOOLS:
        return _is_connected(CONNECTOR_TOOLS[name]["cid"], _conns(cfg))
    if name.startswith("mcp__"):
        return _is_connected("mcp", _conns(cfg)) and name in _dynamic_name_map(cfg)
    return False


def meta(name):
    name = str(name or "")
    m = CONNECTOR_TOOLS.get(name)
    if m:
        return {"name": m["name_ar"], "short": m["short"],
                "description": m["description"], "badge": "تتطلب موافقة"}
    if name.startswith("mcp__"):
        return {"name": "أداة MCP", "short": "استدعاء أداة من سيرفر MCP",
                "description": "يستدعي أداة خارجية من سيرفر MCP بعد موافقتك.", "badge": "تتطلب موافقة"}
    return {}


def is_destructive(name):
    name = str(name or "")
    if name in CONNECTOR_TOOLS:
        return bool(CONNECTOR_TOOLS[name].get("destructive"))
    return name.startswith("mcp__")


def preview(name, a):
    a = a or {}
    name = str(name or "")
    if name == "gmail_list_messages":
        q = a.get("query")
        return "سأقرأ رسائل بريدك" + ((" بحث: " + str(q)[:120]) if q else "") + " (%s كحد أقصى)" % (a.get("max_results") or 5)
    if name == "gmail_read_message":
        return "سأفتح الرسالة: " + str(a.get("message_id") or "")
    if name == "gmail_send_email":
        return "سأرسل بريدًا إلى: %s\nالموضوع: %s\n\n%s" % (
            a.get("to", ""), a.get("subject", ""), str(a.get("body", ""))[:500])
    if name == "gcal_list_events":
        return "سأقرأ أقرب مواعيد تقويمك"
    if name == "gcal_create_event":
        return "سأضيف موعدًا: %s\nمن %s إلى %s" % (a.get("summary", ""), a.get("start", ""), a.get("end", ""))
    if name == "github_me":
        return "سأقرأ بيانات حساب GitHub المربوط"
    if name == "github_list_issues":
        return "سأعرض قضايا المستودع: %s" % (a.get("repo", ""),)
    if name == "github_create_issue":
        return "سأنشئ قضية في %s:\nالعنوان: %s\n%s" % (
            a.get("repo", ""), a.get("title", ""), str(a.get("body", ""))[:400])
    if name == "drive_list_files":
        return "سأعرض ملفات درايف" + ((" بحث: " + str(a.get("query"))[:100]) if a.get("query") else "")
    if name == "notion_search":
        return "سأبحث في نوتيون" + ((": " + str(a.get("query"))[:120]) if a.get("query") else "")
    if name == "slack_post_message":
        return "سأرسل رسالة سلاك إلى %s:\n%s" % (a.get("channel", ""), str(a.get("text", ""))[:500])
    if name == "linear_list_issues":
        return "سأعرض قضايا Linear المسندة إليك"
    if name == "todoist_list_tasks":
        return "سأعرض مهامك المفتوحة في Todoist"
    if name == "todoist_add_task":
        return "سأضيف مهمة Todoist: " + str(a.get("content", ""))[:200]
    if name == "telegram_send_message":
        return "سأرسل رسالة تيليجرام:\n" + str(a.get("text", ""))[:500]
    if name == "mcp_list_tools":
        return "سأقرأ قائمة أدوات سيرفر MCP"
    if name == "mcp_call":
        return "سأستدعي أداة MCP: %s\n%s" % (a.get("tool", ""), json.dumps(a.get("arguments") or {}, ensure_ascii=False)[:400])
    if name.startswith("mcp__"):
        return "سأستدعي أداة MCP: %s\n%s" % (name[5:], json.dumps(a, ensure_ascii=False)[:400])
    return "أداة ربط: %s %s" % (name, json.dumps(a, ensure_ascii=False)[:200])


# ---------------------------------------------------------------- HTTP

def _parse_raw(raw, headers):
    text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")
    ctype = (headers.get("content-type") or "").lower()
    stripped = text.lstrip()
    if "text/event-stream" in ctype or stripped.startswith("event:") or stripped.startswith("data:"):
        last = None
        for line in text.splitlines():
            if line.startswith("data:"):
                chunk = line[5:].strip()
                try:
                    last = json.loads(chunk)
                except Exception:
                    pass
        if last is not None:
            return last
    try:
        return json.loads(text)
    except Exception:
        return text


def _http(method, url, headers=None, body=None, timeout=TIMEOUT):
    h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*"}
    h.update(headers or {})
    data = None
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        elif isinstance(body, str):
            data = body.encode("utf-8")
        else:
            data = body
    req = urllib.request.Request(url, data=data, headers=h, method=(method or "GET").upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            status = getattr(resp, "status", 200)
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except Exception:
            raw = b""
        hdrs = {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
        status = e.code
    except Exception as e:
        raise RuntimeError("تعذّر الوصول للخدمة: " + str(e)[:140])
    return status, hdrs, _parse_raw(raw, hdrs)


def _bearer(token):
    return {"Authorization": "Bearer " + str(token or "").strip()}


def _err_text(status, data):
    msg = ""
    if isinstance(data, dict):
        msg = str(data.get("error_description") or data.get("message") or "")
        if not msg and isinstance(data.get("error"), dict):
            msg = str(data["error"].get("message") or data["error"].get("status") or "")
        elif not msg and data.get("error"):
            msg = str(data.get("error"))
    return "الخدمة رفضت الطلب (%s)%s" % (status, (": " + msg[:160]) if msg else "")


def _need(status, data):
    if status >= 400:
        raise RuntimeError(_err_text(status, data))
    return data


def _gmail_headers(token, extra=None):
    h = _bearer(token)
    h["Content-Type"] = "application/json"
    h.update(extra or {})
    return h


def _gmail_list(token, a):
    n = max(1, min(int(a.get("max_results") or 5), 10))
    q = urllib.parse.urlencode({"maxResults": n, "q": str(a.get("query") or "")})
    st, _, data = _http("GET", GMAIL_API + "/messages?" + q, _gmail_headers(token))
    data = _need(st, data)
    ids = [m.get("id") for m in (data.get("messages") or []) if m.get("id")]
    if not ids:
        return "ما فيه رسائل مطابقة في بريدك."
    lines = []
    for mid in ids:
        st2, _, msg = _http("GET", GMAIL_API + "/messages/%s?format=metadata&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Date" % mid, _gmail_headers(token))
        if st2 >= 400:
            continue
        headers = {}
        for hitem in ((msg.get("payload") or {}).get("headers") or []):
            headers[str(hitem.get("name", "")).lower()] = hitem.get("value", "")
        lines.append("- [%s] %s — %s (%s)" % (mid, headers.get("from", "؟"), headers.get("subject", "(بدون موضوع)"), headers.get("date", "")))
    return "\n".join(lines) if lines else "ما قدرت أقرأ تفاصيل الرسائل."


def _gmail_read(token, a):
    mid = str(a.get("message_id") or "").strip()
    if not mid:
        return "حدد معرّف الرسالة."
    st, _, msg = _http("GET", GMAIL_API + "/messages/%s?format=full" % urllib.parse.quote(mid), _gmail_headers(token))
    msg = _need(st, msg)
    headers = {}
    for hitem in ((msg.get("payload") or {}).get("headers") or []):
        headers[str(hitem.get("name", "")).lower()] = hitem.get("value", "")

    def gather(part, out):
        if not isinstance(part, dict):
            return
        mime = (part.get("mimeType") or "").lower()
        body = part.get("body") or {}
        if body.get("data") and (mime.startswith("text/") or not part.get("parts")):
            try:
                raw = base64.urlsafe_b64decode(body["data"] + "=" * (-len(body["data"]) % 4))
                out.append((mime, raw.decode("utf-8", "replace")))
            except Exception:
                pass
        for p in part.get("parts") or []:
            gather(p, out)

    chunks = []
    gather(msg.get("payload") or {}, chunks)
    text = ""
    for mime, body in chunks:
        if mime == "text/plain":
            text = body
            break
    if not text and chunks:
        text = chunks[0][1]
    return "من: %s\nالموضوع: %s\nالتاريخ: %s\n\n%s" % (
        headers.get("from", "؟"), headers.get("subject", "(بدون موضوع)"), headers.get("date", ""),
        (text or "(بدون نص)").strip()[:4000])


def _gmail_send(token, a):
    to = str(a.get("to") or "").strip()
    subject = str(a.get("subject") or "").strip()
    body = str(a.get("body") or "")
    if not to or not subject:
        return "حدد المرسل إليه والموضوع."
    msg = MIMEText(body, "plain", "utf-8")
    msg["to"] = to
    msg["subject"] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
    st, _, data = _http("POST", GMAIL_API + "/messages/send", _gmail_headers(token), {"raw": raw})
    data = _need(st, data)
    return "أرسلت البريد إلى %s (المعرّف: %s)" % (to, data.get("id") or "—")


def _gcal_list(token, a):
    n = max(1, min(int(a.get("max_results") or 8), 20))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    q = urllib.parse.urlencode({"maxResults": n, "singleEvents": "true", "orderBy": "startTime", "timeMin": now})
    st, _, data = _http("GET", GCAL_API + "?" + q, _bearer(token))
    data = _need(st, data)
    items = data.get("items") or []
    if not items:
        return "ما فيه مواعيد قادمة في تقويمك."
    lines = []
    for it in items:
        start = (it.get("start") or {}).get("dateTime") or (it.get("start") or {}).get("date") or ""
        lines.append("- %s — %s" % (start, it.get("summary") or "(بدون عنوان)"))
    return "\n".join(lines)


def _gcal_create(token, a):
    body = {"summary": str(a.get("summary") or ""),
            "start": {"dateTime": str(a.get("start") or "")},
            "end": {"dateTime": str(a.get("end") or "")}}
    if a.get("description"):
        body["description"] = str(a.get("description"))
    if not body["summary"] or not body["start"]["dateTime"] or not body["end"]["dateTime"]:
        return "حدد العنوان ووقت البداية والنهاية (ISO 8601)."
    h = _bearer(token)
    h["Content-Type"] = "application/json"
    st, _, data = _http("POST", GCAL_API, h, body)
    data = _need(st, data)
    return "أضفت الموعد: %s (%s)" % (data.get("summary") or body["summary"], data.get("htmlLink") or data.get("id") or "تم")


def _github(token, method, path, body=None):
    h = _bearer(token)
    h["Accept"] = "application/vnd.github+json"
    h["X-GitHub-Api-Version"] = "2022-11-28"
    if body is not None:
        h["Content-Type"] = "application/json"
    st, _, data = _http(method, GITHUB_API + path, h, body)
    return _need(st, data)


def _github_me(token, a):
    d = _github(token, "GET", "/user")
    return "الحساب: %s (%s)%s" % (d.get("login"), d.get("name") or "بدون اسم", ("\n%s" % d.get("html_url")) if d.get("html_url") else "")


def _github_list_issues(token, a):
    repo = str(a.get("repo") or "").strip()
    if "/" not in repo:
        return "اكتب المستودع بصيغة owner/repo."
    state = str(a.get("state") or "open")
    q = urllib.parse.urlencode({"state": state, "per_page": 10})
    items = _github(token, "GET", "/repos/%s/issues?%s" % (repo, q))
    if not isinstance(items, list) or not items:
        return "ما فيه قضايا في %s." % repo
    return "\n".join("- #%s %s [%s]" % (it.get("number"), it.get("title"), it.get("state")) for it in items[:10])


def _github_create_issue(token, a):
    repo = str(a.get("repo") or "").strip()
    if "/" not in repo:
        return "اكتب المستودع بصيغة owner/repo."
    d = _github(token, "POST", "/repos/%s/issues" % repo, {"title": str(a.get("title") or ""), "body": str(a.get("body") or "")})
    return "أنشأت القضية #%s: %s" % (d.get("number"), d.get("html_url") or d.get("title") or "")


def _drive_list(token, a):
    params = {"pageSize": 10, "orderBy": "modifiedTime desc",
              "fields": "files(id,name,mimeType,modifiedTime)"}
    if a.get("query"):
        safe = str(a.get("query")).replace("'", "")
        params["q"] = "name contains '%s'" % safe[:80]
    st, _, data = _http("GET", DRIVE_API + "?" + urllib.parse.urlencode(params), _bearer(token))
    data = _need(st, data)
    files = data.get("files") or []
    if not files:
        return "ما فيه ملفات مطابقة في درايف."
    return "\n".join("- %s (%s)" % (f.get("name"), (f.get("modifiedTime") or "")[:10]) for f in files)


def _notion_search(token, a):
    h = _bearer(token)
    h["Notion-Version"] = "2022-06-28"
    h["Content-Type"] = "application/json"
    st, _, data = _http("POST", NOTION_API + "/search", h,
                        {"query": str(a.get("query") or ""), "page_size": 10})
    data = _need(st, data)
    results = data.get("results") or []
    if not results:
        return "ما لقيت نتائج في نوتيون."
    lines = []
    for r in results[:10]:
        title = ""
        props = r.get("properties") or {}
        for v in props.values():
            if isinstance(v, dict) and v.get("title"):
                title = "".join(t.get("plain_text", "") for t in v["title"] if isinstance(t, dict))
                break
        if not title and isinstance(r.get("title"), list):
            title = "".join(t.get("plain_text", "") for t in r["title"] if isinstance(t, dict))
        lines.append("- %s%s" % (title or "(بدون عنوان)", (" — " + r.get("url")) if r.get("url") else ""))
    return "\n".join(lines)


def _slack_post(token, a):
    channel = str(a.get("channel") or "").strip()
    text = str(a.get("text") or "").strip()
    if not channel or not text:
        return "حدد القناة ونص الرسالة."
    h = _bearer(token)
    h["Content-Type"] = "application/json"
    st, _, data = _http("POST", SLACK_API + "/chat.postMessage", h, {"channel": channel, "text": text})
    data = _need(st, data)
    if not data.get("ok"):
        return "سلاك رفض الإرسال: " + str(data.get("error") or "خطأ")
    return "أرسلت الرسالة إلى %s." % channel


def _linear_list(token, a):
    limit = max(1, min(int(a.get("limit") or 10), 30))
    query = "{ viewer { assignedIssues(first: %d) { nodes { identifier title state { name } } } } }" % limit
    h = {"Authorization": str(token or "").strip(), "Content-Type": "application/json"}
    st, _, data = _http("POST", LINEAR_API, h, {"query": query})
    data = _need(st, data)
    nodes = (((data.get("data") or {}).get("viewer") or {}).get("assignedIssues") or {}).get("nodes") or []
    if not nodes:
        return "ما فيه قضايا مسندة إليك في Linear."
    return "\n".join("- %s %s [%s]" % (n.get("identifier"), n.get("title"), ((n.get("state") or {}).get("name") or "")) for n in nodes)


def _todoist(token, method, path, body=None):
    h = _bearer(token)
    if body is not None:
        h["Content-Type"] = "application/json"
    st, _, data = _http(method, TODOIST_API + path, h, body)
    return _need(st, data)


def _todoist_list(token, a):
    data = _todoist(token, "GET", "/tasks?limit=20")
    items = data.get("results") if isinstance(data, dict) else data
    items = items if isinstance(items, list) else []
    if not items:
        return "ما فيه مهام مفتوحة في Todoist."
    return "\n".join("- %s" % (t.get("content") or "") for t in items[:20])


def _todoist_add(token, a):
    content = str(a.get("content") or "").strip()
    if not content:
        return "اكتب نص المهمة."
    body = {"content": content}
    if a.get("due_string"):
        body["due_string"] = str(a.get("due_string"))
    data = _todoist(token, "POST", "/tasks", body)
    return "أضفت مهمة Todoist: " + str((data or {}).get("content") or content)


def _telegram_send(token, chat_id, a):
    text = str(a.get("text") or "").strip()
    if not text:
        return "اكتب نص الرسالة."
    url = "https://api.telegram.org/bot%s/sendMessage" % str(token or "").strip()
    st, _, data = _http("POST", url, {"Content-Type": "application/json"},
                        {"chat_id": str(chat_id or ""), "text": text})
    data = _need(st, data)
    if isinstance(data, dict) and data.get("ok") is False:
        return "تيليجرام رفض الإرسال."
    return "أرسلت رسالة تيليجرام."


# ------------------------------------------------------------------ MCP

def _mcp_rpc(url, token, method, params=None, rid=None, session=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = "Bearer " + str(token)
    if session:
        headers["Mcp-Session-Id"] = session
    payload = {"jsonrpc": "2.0", "method": method}
    if rid is not None:
        payload["id"] = rid
    if params is not None:
        payload["params"] = params
    st, hdrs, data = _http("POST", url, headers, payload)
    if st >= 400:
        raise RuntimeError("سيرفر MCP رفض الطلب (%s)." % st)
    if isinstance(data, dict) and data.get("error"):
        err = data.get("error")
        emsg = err.get("message") if isinstance(err, dict) else str(err)
        raise RuntimeError("سيرفر MCP رجع خطأ: " + str(emsg or "؟")[:160])
    return (data if isinstance(data, dict) else {}), hdrs


def _mcp_connect(url, token):
    res, hdrs = _mcp_rpc(url, token, "initialize", {
        "protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "DazaiDesktop", "version": "4.2.0"}}, rid=1)
    session = hdrs.get("mcp-session-id") or ""
    try:
        _mcp_rpc(url, token, "notifications/initialized", {}, rid=None, session=session)
    except Exception:
        pass
    return res, session


def mcp_list_tools(url, token):
    _mcp_connect(url, token)
    res, _ = _mcp_rpc(url, token, "tools/list", {}, rid=2)
    result = res.get("result") if isinstance(res, dict) else {}
    tools = (result or {}).get("tools") if isinstance(result, dict) else []
    out = []
    for t in tools or []:
        if not isinstance(t, dict) or not t.get("name"):
            continue
        out.append({"name": str(t.get("name")), "description": str(t.get("description") or "")[:300],
                    "inputSchema": t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else _obj({})})
    return out


def mcp_call_tool(url, token, tool, arguments):
    _mcp_connect(url, token)
    res, _ = _mcp_rpc(url, token, "tools/call", {"name": str(tool), "arguments": arguments if isinstance(arguments, dict) else {}}, rid=3)
    result = res.get("result") if isinstance(res, dict) else {}
    if not isinstance(result, dict):
        return str(result)[:2000]
    parts = []
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            parts.append(str(item.get("text") or ""))
        elif isinstance(item, dict) and item.get("type") == "resource":
            parts.append(str(item.get("text") or ""))
    text = "\n".join(p for p in parts if p).strip()
    if result.get("isError"):
        return "أداة MCP رجعت خطأ: " + (text[:1500] or "بدون تفاصيل")
    return text[:4000] or json.dumps(result, ensure_ascii=False)[:2000]


# ----------------------------------------------------------- الواجهة العامة

def catalog(cfg):
    conns = _conns(cfg)
    out = []
    for spec in CATALOG:
        cid = spec["id"]
        saved = _saved(cfg, cid)
        fields = []
        for f in spec["fields"]:
            raw = str(saved.get(f["key"]) or "")
            fields.append({
                "key": f["key"], "label": f["label"], "secret": bool(f.get("secret")),
                "placeholder": f.get("placeholder") or "", "hint": f.get("hint") or "",
                "value": ("••••••" if raw else "") if f.get("secret") else raw,
                "has_value": bool(raw),
            })
        tool_names = [n for n, m in CONNECTOR_TOOLS.items() if m["cid"] == cid]
        if cid == "mcp":
            tool_names += ["mcp__" + _slug(t.get("name")) for t in _mcp_cached(cfg) if isinstance(t, dict) and t.get("name")]
        tools_list = [{"name": n, "name_ar": meta(n).get("name") or n} for n in tool_names]
        out.append({
            "id": cid, "name": spec["name"], "letter": spec["letter"], "color": spec["color"],
            "description": spec["description"], "fields": fields,
            "connected": _is_connected(cid, conns), "tools": tools_list,
        })
    return out


def save(cfg, cid, values):
    spec = _SPEC_BY_ID.get(str(cid or ""))
    if not spec:
        return {"error": "تطبيق غير معروف"}
    values = values if isinstance(values, dict) else {}
    conns = dict(_conns(cfg))
    current = dict(conns.get(cid) or {}) if isinstance(conns.get(cid), dict) else {}
    keys = {f["key"] for f in spec["fields"]}
    for k in keys:
        if k not in values:
            continue
        val = values.get(k)
        if val is None:
            continue
        val = str(val).strip()
        if val in ("••••••",):
            continue
        if val == "":
            current.pop(k, None)
        else:
            current[k] = val
    if cid == "mcp" and not current.get("url"):
        current.pop("tools", None)
    conns[cid] = current
    cfg["connectors"] = conns
    from app.config import save_config
    save_config(cfg)
    return {"connector": next((c for c in catalog(cfg) if c["id"] == cid), None)}


def disconnect(cfg, cid):
    conns = dict(_conns(cfg))
    conns.pop(str(cid or ""), None)
    cfg["connectors"] = conns
    from app.config import save_config
    save_config(cfg)
    return {"ok": True}


def _probe(cid, vals):
    token = str(vals.get("token") or "").strip()
    if cid == "gmail":
        st, _, d = _http("GET", GMAIL_API + "/profile", _bearer(token))
        d = _need(st, d)
        return True, "تم الاتصال بـ Gmail: " + str(d.get("emailAddress") or "حسابك"), None
    if cid == "google_calendar":
        st, _, d = _http("GET", "https://www.googleapis.com/calendar/v3/users/me/calendarList", _bearer(token))
        d = _need(st, d)
        items = d.get("items") or []
        return True, "تم الاتصال بـ Google Calendar: %d تقويم" % len(items), None
    if cid == "github":
        d = _github(token, "GET", "/user")
        return True, "تم الاتصال بـ GitHub: " + str(d.get("login") or ""), None
    if cid == "drive":
        st, _, d = _http("GET", DRIVE_API + "?pageSize=1&fields=files(id)", _bearer(token))
        _need(st, d)
        return True, "تم الاتصال بـ Google Drive", None
    if cid == "notion":
        h = _bearer(token)
        h["Notion-Version"] = "2022-06-28"
        st, _, d = _http("GET", NOTION_API + "/users/me", h)
        d = _need(st, d)
        return True, "تم الاتصال بـ Notion: " + str((d.get("name") or d.get("id") or "")), None
    if cid == "slack":
        st, _, d = _http("POST", SLACK_API + "/auth.test", _bearer(token), {})
        d = _need(st, d)
        if not isinstance(d, dict) or not d.get("ok"):
            raise RuntimeError("سلاك رفض التوكن: " + str((d or {}).get("error") or "خطأ"))
        return True, "تم الاتصال بـ Slack: " + str(d.get("team") or d.get("user") or ""), None
    if cid == "linear":
        h = {"Authorization": token, "Content-Type": "application/json"}
        st, _, d = _http("POST", LINEAR_API, h, {"query": "{ viewer { id name } }"})
        d = _need(st, d)
        viewer = ((d.get("data") or {}).get("viewer") or {}) if isinstance(d, dict) else {}
        if not viewer.get("id"):
            raise RuntimeError("Linear رفض المفتاح.")
        return True, "تم الاتصال بـ Linear: " + str(viewer.get("name") or viewer.get("id")), None
    if cid == "todoist":
        st, _, d = _http("GET", TODOIST_API + "/projects?limit=1", _bearer(token))
        _need(st, d)
        return True, "تم الاتصال بـ Todoist", None
    if cid == "telegram":
        chat_id = str(vals.get("chat_id") or "").strip()
        if not chat_id:
            raise RuntimeError("حط معرّف المحادثة chat_id.")
        url = "https://api.telegram.org/bot%s/getMe" % token
        st, _, d = _http("GET", url)
        d = _need(st, d)
        if isinstance(d, dict) and d.get("ok") is False:
            raise RuntimeError("تيليجرام رفض التوكن.")
        return True, "تم الاتصال بـ Telegram: @" + str(((d or {}).get("result") or {}).get("username") or "بوتك"), None
    if cid == "mcp":
        url = str(vals.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            raise RuntimeError("حط رابط سيرفر MCP يبدأ بـ http:// أو https://")
        tools = mcp_list_tools(url, token)
        return True, "تم الاتصال بسيرفر MCP: %d أداة متاحة" % len(tools), tools
    raise RuntimeError("تطبيق غير معروف")


def test(cfg, cid, values=None):
    cid = str(cid or "")
    spec = _SPEC_BY_ID.get(cid)
    if not spec:
        return {"ok": False, "error": "تطبيق غير معروف", "message": "تطبيق غير معروف"}
    saved = dict(_saved(cfg, cid))
    vals = dict(saved)
    if isinstance(values, dict):
        for k, v in values.items():
            if v is None:
                continue
            sv = str(v).strip()
            if sv == "••••••":
                continue
            if sv:
                vals[k] = sv
    for key in spec.get("required") or []:
        if not str(vals.get(key) or "").strip():
            return {"ok": False, "error": "املأ الحقول المطلوبة أولًا", "message": "املأ الحقول المطلوبة أولًا"}
    try:
        ok, msg, extra = _probe(cid, vals)
    except RuntimeError as e:
        return {"ok": False, "error": str(e), "message": str(e)}
    except Exception as e:
        return {"ok": False, "error": "فشل الاختبار: " + str(e)[:160], "message": "فشل الاختبار"}
    if cid == "mcp" and ok:
        conns = dict(_conns(cfg))
        m = dict(conns.get("mcp") or {})
        m["tools"] = extra or []
        conns["mcp"] = m
        cfg["connectors"] = conns
        try:
            from app.config import save_config
            save_config(cfg)
        except Exception:
            pass
    return {"ok": True, "message": msg}


def execute(name, a, ctx=None):
    a = a if isinstance(a, dict) else {}
    name = str(name or "")
    from app.config import load_config
    cfg = load_config()
    conns = _conns(cfg)
    if not has_tool(cfg, name):
        return "تطبيق غير مربوط أو أداة غير متاحة: " + name
    try:
        if name.startswith("mcp__"):
            m = _saved(cfg, "mcp")
            orig = _dynamic_name_map(cfg).get(name)
            if not orig:
                return "أداة MCP غير معروفة."
            return mcp_call_tool(str(m.get("url") or ""), str(m.get("token") or ""), orig, a)
        cid = CONNECTOR_TOOLS[name]["cid"]
        s = _saved(cfg, cid)
        token = str(s.get("token") or "")
        if name == "gmail_list_messages":
            return _gmail_list(token, a)
        if name == "gmail_read_message":
            return _gmail_read(token, a)
        if name == "gmail_send_email":
            return _gmail_send(token, a)
        if name == "gcal_list_events":
            return _gcal_list(token, a)
        if name == "gcal_create_event":
            return _gcal_create(token, a)
        if name == "github_me":
            return _github_me(token, a)
        if name == "github_list_issues":
            return _github_list_issues(token, a)
        if name == "github_create_issue":
            return _github_create_issue(token, a)
        if name == "drive_list_files":
            return _drive_list(token, a)
        if name == "notion_search":
            return _notion_search(token, a)
        if name == "slack_post_message":
            return _slack_post(token, a)
        if name == "linear_list_issues":
            return _linear_list(token, a)
        if name == "todoist_list_tasks":
            return _todoist_list(token, a)
        if name == "todoist_add_task":
            return _todoist_add(token, a)
        if name == "telegram_send_message":
            return _telegram_send(token, s.get("chat_id"), a)
        if name == "mcp_list_tools":
            url = str(s.get("url") or "")
            tools = mcp_list_tools(url, token)
            m = dict(s)
            m["tools"] = tools
            conns = dict(conns)
            conns["mcp"] = m
            cfg["connectors"] = conns
            try:
                from app.config import save_config
                save_config(cfg)
            except Exception:
                pass
            if not tools:
                return "سيرفر MCP ما عنده أدوات."
            return "\n".join("- %s: %s" % (t["name"], t.get("description") or "") for t in tools[:40])
        if name == "mcp_call":
            return mcp_call_tool(str(s.get("url") or ""), token, a.get("tool") or "", a.get("arguments") or {})
        return "أداة ربط غير معروفة: " + name
    except RuntimeError as e:
        return str(e)
    except Exception as e:
        return "تعذّر تنفيذ أداة الربط: " + str(e)[:160]
