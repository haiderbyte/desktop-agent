# -*- coding: utf-8 -*-
"""مزوّدات الذكاء: قوائم النماذج، بناء الطلبات لكل مزوّد، ورسائل أخطاء عربية واضحة."""
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid


class ProviderError(Exception):
    """خطأ مفهوم بالعربية يظهر للمستخدم بدل رموز HTTP."""


PROVIDERS = {
    "gemini": {
        "name": "Google Gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "key_url": "https://aistudio.google.com/apikey",
        "kind": "gemini",
    },
    "openrouter": {
        "name": "OpenRouter",
        "base": "https://openrouter.ai/api/v1",
        "key_url": "https://openrouter.ai/keys",
        "kind": "openai",
    },
    "groq": {
        "name": "Groq",
        "base": "https://api.groq.com/openai/v1",
        "key_url": "https://console.groq.com/keys",
        "kind": "openai",
    },
    "openai": {
        "name": "OpenAI",
        "base": "https://api.openai.com/v1",
        "key_url": "https://platform.openai.com/api-keys",
        "kind": "openai",
    },
    "anthropic": {
        "name": "Anthropic Claude",
        "base": "https://api.anthropic.com/v1",
        "key_url": "https://console.anthropic.com/settings/keys",
        "kind": "anthropic",
    },
    "custom": {
        "name": "مزوّد خاص",
        "base": "",
        "key_url": "",
        "kind": "openai",
        "needs_base": True,
        "optional_key": True,
    },
    "ollama": {
        "name": "Ollama (محلي)",
        "base": "http://127.0.0.1:11434/v1",
        "key_url": "",
        "kind": "openai",
        "local": True,
        "optional_key": True,
    },
    "lmstudio": {
        "name": "LM Studio (محلي)",
        "base": "http://127.0.0.1:1234/v1",
        "key_url": "",
        "kind": "openai",
        "local": True,
        "optional_key": True,
    },
}

SKIP_MODEL_PARTS = (
    "tts", "text-to-speech", "embed", "embedding", "whisper", "moderation",
    "dall-e", "imagen", "image", "veo", "lyria", "audio", "speech", "transcribe",
    "realtime", "voice", "aqa", "learnlm",
)


def public_providers():
    out = {}
    for pid, p in PROVIDERS.items():
        out[pid] = {
            "name": p["name"],
            "key_url": p.get("key_url", ""),
            "local": bool(p.get("local")),
            "needs_base": bool(p.get("needs_base")),
            "optional_key": bool(p.get("optional_key")),
        }
    return out


def get_key(cfg, provider, key_override=None):
    if key_override is not None:
        return key_override.strip()
    return ((cfg.get("keys") or {}).get(provider) or "").strip()


def get_base(cfg, provider, base_override=None):
    p = PROVIDERS.get(provider) or {}
    if provider == "custom":
        base = (base_override or (cfg.get("base_urls") or {}).get("custom") or "").strip()
    else:
        base = p.get("base", "")
    return base.rstrip("/")


def _is_chat_model(mid):
    low = (mid or "").lower()
    if not low:
        return False
    return not any(part in low for part in SKIP_MODEL_PARTS)


def _http_error_message(code, provider_name):
    if code in (401, 403):
        return "مفتاح %s غير صحيح أو ما عنده صلاحية. تأكد من المفتاح في الإعدادات." % provider_name
    if code == 404:
        return "ما لقيت النموذج أو الرابط عند %s. تأكد من اسم النموذج، وللمزوّد الخاص تأكد من الرابط." % provider_name
    if code == 429:
        return "%s رفض الطلب: تجاوزت الحد المسموح أو نفد الرصيد. جرّب بعد قليل أو نموذج ثاني." % provider_name
    if code == 400:
        return "%s رفض الطلب. غالبًا اسم النموذج غلط أو الطلب فيه شي غير مدعوم." % provider_name
    if 500 <= code < 600:
        return "خدمة %s عليها ضغط الآن. جرّب بعد شوي." % provider_name
    return "صار خطأ في الاتصال مع %s. جرّب مرة ثانية." % provider_name


def request_json(url, payload=None, headers=None, timeout=180, provider_name="المزوّد"):
    h = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "ignore")
        try:
            return json.loads(raw)
        except Exception:
            raise ProviderError("رد غير متوقع من %s: ما رجع بيانات مفهومة." % provider_name)
    except urllib.error.HTTPError as e:
        raise ProviderError(_http_error_message(e.code, provider_name))
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, socket.timeout) or isinstance(e, socket.timeout):
            raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name)
        if isinstance(reason, ConnectionRefusedError):
            raise ProviderError("ما قدرت أوصل لـ%s. إذا كان محليًا تأكد إنه شغّال، وإلا تأكد من الرابط." % provider_name)
        raise ProviderError("ما فيه اتصال بالإنترنت أو ما قدر يوصل لـ%s." % provider_name)
    except (socket.timeout, TimeoutError):
        raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name)
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("صار خطأ غير متوقع أثناء الاتصال مع %s." % provider_name)


def list_models(provider, key=None, base=None):
    p = PROVIDERS.get(provider)
    if not p:
        raise ProviderError("المزوّد غير معروف.")
    name = p["name"]
    key = (key or "").strip()
    base = (base if provider == "custom" else p.get("base")) or ""
    base = (base or "").strip().rstrip("/")
    if p.get("needs_base") and not base:
        raise ProviderError("اكتب رابط المزوّد الخاص أولًا (مثل https://example.com/v1).")
    if not p.get("optional_key") and not p.get("local") and not key:
        raise ProviderError("اكتب مفتاح %s أولًا (بدون حفظ) ثم حدّث القائمة." % name)
    out = []
    if p["kind"] == "gemini":
        url = "%s/models?key=%s&pageSize=200" % (base, urllib.parse.quote(key))
        d = request_json(url, headers={}, timeout=40, provider_name=name)
        for m in d.get("models", []) or []:
            mid = (m.get("name") or "").split("/")[-1]
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods or not _is_chat_model(mid):
                continue
            out.append({
                "id": mid,
                "name": mid,
                "tools": mid.startswith(("gemini-1.5", "gemini-2", "gemini-3")),
                "files": True,
            })
        out.sort(key=lambda x: x["id"], reverse=True)
    elif p["kind"] == "anthropic":
        d = request_json(base + "/models?limit=100", headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                         timeout=40, provider_name=name)
        for m in d.get("data", []) or []:
            mid = m.get("id", "")
            if not _is_chat_model(mid):
                continue
            out.append({"id": mid, "name": m.get("display_name") or mid, "tools": True, "files": True})
    else:
        headers = {}
        if key:
            headers["Authorization"] = "Bearer " + key
        elif p.get("local"):
            headers["Authorization"] = "Bearer local"
        try:
            d = request_json(base + "/models", headers=headers, timeout=30, provider_name=name)
        except ProviderError:
            if provider == "custom":
                raise ProviderError("ما قدرت أجيب قائمة النماذج من هذا الرابط. اكتب اسم النموذج يدويًا تحت.")
            raise
        for m in d.get("data", []) or []:
            mid = m.get("id", "")
            if not _is_chat_model(mid):
                continue
            params = m.get("supported_parameters") or []
            if params:
                tools = "tools" in params
                files = any(k in str(params).lower() for k in ("image", "vision"))
            else:
                tools = True
                files = any(k in mid.lower() for k in ("vision", "vl", "image", "-4o", "omni"))
            out.append({"id": mid, "name": m.get("name") or mid, "tools": tools, "files": files})
        out.sort(key=lambda x: x["id"])
    return out[:400]


def _upper_types(schema):
    if isinstance(schema, dict):
        out = {}
        for k, v in schema.items():
            if k == "type" and isinstance(v, str):
                out[k] = v.upper()
            else:
                out[k] = _upper_types(v)
        return out
    if isinstance(schema, list):
        return [_upper_types(x) for x in schema]
    return schema


def _gemini_tools(tools):
    decls = []
    for t in tools or []:
        decls.append({
            "name": t["name"],
            "description": t.get("description", ""),
            "parameters": _upper_types(t.get("parameters") or {"type": "object", "properties": {}}),
        })
    return [{"functionDeclarations": decls}] if decls else None


def _openai_tools(tools):
    return [{
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t.get("description", ""),
            "parameters": t.get("parameters") or {"type": "object", "properties": {}},
        },
    } for t in (tools or [])]


def _anthropic_tools(tools):
    return [{
        "name": t["name"],
        "description": t.get("description", ""),
        "input_schema": t.get("parameters") or {"type": "object", "properties": {}},
    } for t in (tools or [])]


def _new_id():
    return "call_" + uuid.uuid4().hex[:12]


def _merge_gemini_contents(contents):
    merged = []
    for c in contents:
        if merged and merged[-1]["role"] == c["role"]:
            merged[-1]["parts"].extend(c["parts"])
        else:
            merged.append(c)
    return merged


def _call_gemini(provider_name, base, key, model, messages, system, tools, timeout):
    url = "%s/models/%s:generateContent?key=%s" % (base, urllib.parse.quote(model), urllib.parse.quote(key))
    contents = []
    for m in messages:
        role = m.get("role")
        if role == "user":
            parts = []
            if m.get("text"):
                parts.append({"text": m["text"]})
            for img in m.get("images") or []:
                parts.append({"inline_data": {"mime_type": img.get("mime") or "image/png", "data": img.get("data", "")}})
            if not parts:
                parts.append({"text": ""})
            contents.append({"role": "user", "parts": parts})
        elif role == "assistant":
            parts = []
            if m.get("text"):
                parts.append({"text": m["text"]})
            for c in m.get("calls") or []:
                parts.append({"functionCall": {"name": c["name"], "args": c.get("args") or {}}})
            if not parts:
                parts.append({"text": ""})
            contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            contents.append({"role": "user", "parts": [{
                "functionResponse": {
                    "name": m.get("name", ""),
                    "response": {"result": str(m.get("result", ""))},
                }
            }]})
    contents = _merge_gemini_contents(contents)
    payload = {"contents": contents, "generationConfig": {"temperature": 0.35}}
    if system:
        payload["system_instruction"] = {"parts": [{"text": system}]}
    if tools:
        payload["tools"] = _gemini_tools(tools)
    d = request_json(url, payload, timeout=timeout, provider_name=provider_name)
    cand = (d.get("candidates") or [{}])[0]
    parts = ((cand.get("content") or {}).get("parts") or [])
    texts = []
    calls = []
    for x in parts:
        if "functionCall" in x:
            fc = x["functionCall"] or {}
            calls.append({"id": _new_id(), "name": fc.get("name", ""), "args": fc.get("args") or {}})
        elif x.get("text") and not x.get("thought"):
            texts.append(x["text"])
    return {"text": "".join(texts).strip(), "calls": calls}


def _openai_content(m):
    text = m.get("text") or ""
    imgs = m.get("images") or []
    if not imgs:
        return text
    content = []
    if text:
        content.append({"type": "text", "text": text})
    for img in imgs:
        content.append({"type": "image_url", "image_url": {
            "url": "data:%s;base64,%s" % (img.get("mime") or "image/png", img.get("data", ""))}})
    return content


def _call_openai(provider_name, base, key, model, messages, system, tools, timeout):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    for m in messages:
        role = m.get("role")
        if role == "user":
            msgs.append({"role": "user", "content": _openai_content(m)})
        elif role == "assistant":
            entry = {"role": "assistant", "content": m.get("text") or ""}
            calls = m.get("calls") or []
            if calls:
                entry["tool_calls"] = [{
                    "id": c.get("id") or _new_id(),
                    "type": "function",
                    "function": {
                        "name": c["name"],
                        "arguments": json.dumps(c.get("args") or {}, ensure_ascii=False),
                    },
                } for c in calls]
                if not entry["content"]:
                    entry["content"] = None
            msgs.append(entry)
        elif role == "tool":
            msgs.append({"role": "tool", "tool_call_id": m.get("call_id") or "", "content": str(m.get("result", ""))})
    payload = {"model": model, "messages": msgs, "temperature": 0.35}
    if tools:
        payload["tools"] = _openai_tools(tools)
    headers = {}
    if key:
        headers["Authorization"] = "Bearer " + key
    d = request_json(base + "/chat/completions", payload, headers=headers, timeout=timeout, provider_name=provider_name)
    msg = ((d.get("choices") or [{}])[0]).get("message") or {}
    content = msg.get("content") or ""
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    calls = []
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function") or {}
        args = {}
        try:
            raw_args = fn.get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
        except Exception:
            args = {}
        calls.append({"id": tc.get("id") or _new_id(), "name": fn.get("name", ""), "args": args})
    return {"text": (content or "").strip(), "calls": calls}


def _append_anthropic(msgs, role, blocks):
    if msgs and msgs[-1]["role"] == role:
        msgs[-1]["content"].extend(blocks)
    else:
        msgs.append({"role": role, "content": list(blocks)})


def _call_anthropic(provider_name, base, key, model, messages, system, tools, timeout):
    msgs = []
    for m in messages:
        role = m.get("role")
        if role == "user":
            blocks = []
            if m.get("text"):
                blocks.append({"type": "text", "text": m["text"]})
            for img in m.get("images") or []:
                blocks.append({"type": "image", "source": {
                    "type": "base64", "media_type": img.get("mime") or "image/png", "data": img.get("data", "")}})
            if not blocks:
                blocks.append({"type": "text", "text": ""})
            _append_anthropic(msgs, "user", blocks)
        elif role == "assistant":
            blocks = []
            if m.get("text"):
                blocks.append({"type": "text", "text": m["text"]})
            for c in m.get("calls") or []:
                blocks.append({"type": "tool_use", "id": c.get("id") or _new_id(), "name": c["name"],
                               "input": c.get("args") or {}})
            if not blocks:
                blocks.append({"type": "text", "text": ""})
            _append_anthropic(msgs, "assistant", blocks)
        elif role == "tool":
            _append_anthropic(msgs, "user", [{
                "type": "tool_result",
                "tool_use_id": m.get("call_id") or "",
                "content": str(m.get("result", "")),
            }])
    payload = {"model": model, "max_tokens": 4096, "messages": msgs}
    if system:
        payload["system"] = system
    if tools:
        payload["tools"] = _anthropic_tools(tools)
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    d = request_json(base + "/messages", payload, headers=headers, timeout=timeout, provider_name=provider_name)
    blocks = d.get("content") or []
    texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
    calls = []
    for b in blocks:
        if b.get("type") == "tool_use":
            calls.append({"id": b.get("id") or _new_id(), "name": b.get("name", ""),
                          "args": b.get("input") or {}})
    return {"text": "".join(texts).strip(), "calls": calls}


def generate(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180):
    """يرسل للمزوّد ويعيد {"text": str, "calls": [...]} أو يرفع ProviderError."""
    p = PROVIDERS.get(provider)
    if not p:
        raise ProviderError("المزوّد غير معروف.")
    name = p["name"]
    model = (model or "").strip()
    if not model:
        raise ProviderError("اختر نموذجًا أولًا من الإعدادات.")
    key = (key or "").strip()
    if not p.get("optional_key") and not p.get("local") and not key:
        raise ProviderError("حط مفتاح %s في الإعدادات أولًا." % name)
    base = (base if provider == "custom" else p.get("base")) or ""
    base = base.strip().rstrip("/")
    if p.get("needs_base") and not base:
        raise ProviderError("حط رابط المزوّد الخاص في الإعدادات أولًا.")
    if p["kind"] == "gemini":
        return _call_gemini(name, base, key, model, messages, system, tools, timeout)
    if p["kind"] == "anthropic":
        return _call_anthropic(name, base, key, model, messages, system, tools, timeout)
    return _call_openai(name, base, key, model, messages, system, tools, timeout)
