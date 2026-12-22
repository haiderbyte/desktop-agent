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

    def __init__(self, message, code=None, kind=None):
        Exception.__init__(self, message)
        self.code = code
        self.kind = kind


PROVIDERS = {
    "gemini": {
        "name": "Google Gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "key_url": "https://aistudio.google.com/apikey",
        "kind": "gemini",
    },
    "cloudflare": {
        "name": "Cloudflare Workers AI",
        "base": "",
        "key_url": "https://dash.cloudflare.com/profile/api-tokens",
        "kind": "openai",
        "needs_account": True,
    },
    "worker": {
        "name": "Cloudflare Worker خاص",
        "base": "",
        "key_url": "",
        "kind": "openai",
        "needs_url": True,
        "optional_key": True,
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

CLOUDFLARE_API = "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai"
CLOUDFLARE_DEFAULT_MODEL = "@cf/google/gemma-4-26b-a4b-it"
CLOUDFLARE_TRANSCRIBE_MODEL = "@cf/openai/whisper-large-v3-turbo"
CLOUDFLARE_RECOMMENDED = (
    {"id": "@cf/google/gemma-4-26b-a4b-it", "name": "@cf/google/gemma-4-26b-a4b-it",
     "tools": True, "files": True, "note": "أدوات + صور، رخيص"},
    {"id": "@cf/moonshotai/kimi-k2.6", "name": "@cf/moonshotai/kimi-k2.6",
     "tools": True, "files": False, "note": "أدوات"},
    {"id": "@cf/deepseek-ai/deepseek-v4.1-flash-1017", "name": "@cf/deepseek-ai/deepseek-v4.1-flash-1017",
     "tools": True, "files": False, "note": "أدوات"},
    {"id": "@cf/meta/llama-4-scout-17b-16e-instruct", "name": "@cf/meta/llama-4-scout-17b-16e-instruct",
     "tools": True, "files": False, "note": "أدوات"},
    {"id": "@cf/zai-org/glm-4.7-flash", "name": "@cf/zai-org/glm-4.7-flash",
     "tools": True, "files": False, "note": "أدوات"},
)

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
            "needs_account": bool(p.get("needs_account")),
            "needs_url": bool(p.get("needs_url")),
            "optional_key": bool(p.get("optional_key")),
        }
    return out


def cf_account(cfg):
    return str((((cfg or {}).get("cloudflare") or {}).get("account_id")) or "").strip()


def cloudflare_configured(cfg):
    return bool(cf_account(cfg) and get_key(cfg, "cloudflare"))


def worker_config(cfg):
    w = (cfg or {}).get("worker") or {}
    mode = str(w.get("auth_mode") or "bearer").strip().lower()
    if mode not in ("bearer", "x-api-key"):
        mode = "bearer"
    return {
        "url": str(w.get("url") or "").strip(),
        "auth_mode": mode,
        "token": str(w.get("token") or "").strip(),
        "model": str(w.get("model") or "").strip(),
    }


def worker_configured(cfg):
    return bool(worker_config(cfg)["url"])


def worker_base(url):
    u = (url or "").strip().rstrip("/")
    if u.endswith("/chat/completions"):
        u = u[:-len("/chat/completions")].rstrip("/")
    return u


def default_provider(cfg):
    dp = str((cfg or {}).get("default_provider") or "").strip()
    if dp in PROVIDERS:
        return dp
    if cloudflare_configured(cfg):
        return "cloudflare"
    if worker_configured(cfg):
        return "worker"
    return "gemini"


def get_key(cfg, provider, key_override=None):
    if key_override is not None:
        return key_override.strip()
    if provider == "worker":
        return worker_config(cfg)["token"]
    return ((cfg.get("keys") or {}).get(provider) or "").strip()


def get_base(cfg, provider, base_override=None):
    p = PROVIDERS.get(provider) or {}
    if provider == "custom":
        base = (base_override or (cfg.get("base_urls") or {}).get("custom") or "").strip()
    elif provider == "cloudflare":
        acct = cf_account(cfg)
        base = (CLOUDFLARE_API.format(account_id=acct) + "/v1") if acct else ""
    elif provider == "worker":
        base = worker_base(worker_config(cfg)["url"])
    else:
        base = p.get("base", "")
    return (base or "").rstrip("/")


def auth_headers(cfg, provider):
    """هيدرات المصادقة للمزوّدين من نوع OpenAI (Bearer أو x-api-key للـWorker)."""
    if provider == "worker":
        w = worker_config(cfg)
        if not w["token"]:
            return {}
        if w["auth_mode"] == "x-api-key":
            return {"x-api-key": w["token"]}
        return {"Authorization": "Bearer " + w["token"]}
    key = get_key(cfg, provider)
    return {"Authorization": "Bearer " + key} if key else {}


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
            raise ProviderError("رد غير متوقع من %s: ما رجع بيانات مفهومة." % provider_name, kind="format")
    except urllib.error.HTTPError as e:
        raise ProviderError(_http_error_message(e.code, provider_name), code=e.code, kind="http")
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, socket.timeout) or isinstance(e, socket.timeout):
            raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name, kind="timeout")
        if isinstance(reason, ConnectionRefusedError):
            raise ProviderError("ما قدرت أوصل لـ%s. إذا كان محليًا تأكد إنه شغّال، وإلا تأكد من الرابط." % provider_name, kind="network")
        raise ProviderError("ما فيه اتصال بالإنترنت أو ما قدر يوصل لـ%s." % provider_name, kind="network")
    except (socket.timeout, TimeoutError):
        raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name, kind="timeout")
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("صار خطأ غير متوقع أثناء الاتصال مع %s." % provider_name, kind="network")


def _cf_supports_functions(entry):
    fields = []
    for k in ("function_calling", "tools", "supported_parameters", "capabilities", "properties"):
        if k in entry:
            fields.append(entry.get(k))
    if not fields:
        return True  # ما فيه معلومات قدرات: نبقيه
    for val in fields:
        if val is True:
            return True
        if isinstance(val, (list, tuple)):
            txt = " ".join(str(x).lower() for x in val)
        else:
            txt = str(val).lower()
        if "function calling" in txt or "function_calling" in txt or "tool" in txt:
            return True
    return False


def _cf_supports_images(entry, mid):
    blob = json.dumps(entry, ensure_ascii=False).lower()
    if any(k in blob for k in ("image input", "vision", "image_url", "multimodal", "image-to-text")):
        return True
    low = (mid or "").lower()
    return any(k in low for k in ("vision", "-vl", "gemma-4", "llama-4-scout"))


def filter_cloudflare_models(payload):
    """يفلتر نتائج بحث نماذج Cloudflare إلى نماذج محادثة نصية تدعم استدعاء الأدوات."""
    items = payload.get("result") if isinstance(payload, dict) else payload
    out = []
    seen = set()
    for entry in items or []:
        if not isinstance(entry, dict):
            continue
        mid = str(entry.get("id") or entry.get("name") or "").strip()
        if not mid or mid in seen or not _is_chat_model(mid):
            continue
        task = entry.get("task")
        task_txt = ""
        if isinstance(task, dict):
            task_txt = str(task.get("name") or task.get("id") or "")
        elif task:
            task_txt = str(task)
        if "task" in entry and task_txt and "text generation" not in task_txt.lower():
            continue
        if not _cf_supports_functions(entry):
            continue
        seen.add(mid)
        out.append({"id": mid, "name": str(entry.get("name") or mid),
                    "tools": True, "files": _cf_supports_images(entry, mid), "note": ""})
    order = {m["id"]: i for i, m in enumerate(CLOUDFLARE_RECOMMENDED)}
    out.sort(key=lambda x: (order.get(x["id"], 999), x["id"]))
    return out


def _post_raw(url, data, headers=None, timeout=120, provider_name="Cloudflare Workers AI"):
    h = {"Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "ignore")
        try:
            return json.loads(raw)
        except Exception:
            raise ProviderError("رد غير متوقع من %s: ما رجع بيانات مفهومة." % provider_name, kind="format")
    except urllib.error.HTTPError as e:
        raise ProviderError(_http_error_message(e.code, provider_name), code=e.code, kind="http")
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, socket.timeout) or isinstance(e, socket.timeout):
            raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name, kind="timeout")
        raise ProviderError("ما فيه اتصال بالإنترنت أو ما قدر يوصل لـ%s." % provider_name, kind="network")
    except (socket.timeout, TimeoutError):
        raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name, kind="timeout")
    except ProviderError:
        raise
    except Exception:
        raise ProviderError("صار خطأ غير متوقع أثناء الاتصال مع %s." % provider_name, kind="network")


def transcribe_audio(cfg, audio_bytes, mime="audio/wav", timeout=120):
    """يحوّل تسجيلًا صوتيًا إلى نص عربي عبر Whisper في Cloudflare Workers AI."""
    if not cloudflare_configured(cfg):
        raise ProviderError("تفريغ الصوت يحتاج إعداد Cloudflare Workers AI أولًا (معرّف الحساب ورمز API).")
    if not audio_bytes:
        raise ProviderError("ما فيه صوت أرسله.")
    url = CLOUDFLARE_API.format(account_id=cf_account(cfg)) + "/run/" + CLOUDFLARE_TRANSCRIBE_MODEL
    headers = {
        "Authorization": "Bearer " + get_key(cfg, "cloudflare"),
        "Content-Type": (mime or "application/octet-stream").split(";")[0].strip() or "application/octet-stream",
    }
    d = _post_raw(url, audio_bytes, headers=headers, timeout=timeout, provider_name="Cloudflare Workers AI")
    if isinstance(d, dict) and d.get("success") is False:
        errs = d.get("errors") or []
        msg = ""
        if errs and isinstance(errs[0], dict):
            msg = str(errs[0].get("message") or "")
        raise ProviderError("ما قدرت أفرّغ التسجيل: %s" % (msg or "خطأ من Cloudflare"))
    res = d.get("result") if isinstance(d, dict) else {}
    text = ""
    if isinstance(res, dict):
        text = res.get("text") or ""
    elif isinstance(res, str):
        text = res
    if not text and isinstance(d, dict):
        text = d.get("text") or ""
    return str(text or "").strip()


def provider_status(cfg, provider):
    """حالة المزوّد بكلمات بسيطة: connected / wrong_token / no_account_id ..."""
    if provider == "cloudflare":
        name = "Cloudflare Workers AI"
        if not cf_account(cfg):
            return {"provider": "cloudflare", "status": "no_account_id",
                    "message": "ما فيه معرّف حساب — اكتب معرّف الحساب من Cloudflare أولًا."}
        if not get_key(cfg, "cloudflare"):
            return {"provider": "cloudflare", "status": "no_token",
                    "message": "ما فيه رمز API — اكتب رمز Cloudflare أولًا."}
        try:
            request_json(CLOUDFLARE_API.format(account_id=cf_account(cfg)) + "/models/search",
                         headers={"Authorization": "Bearer " + get_key(cfg, "cloudflare")},
                         timeout=20, provider_name=name)
            return {"provider": "cloudflare", "status": "connected",
                    "message": "متصل — Cloudflare Workers AI جاهز."}
        except ProviderError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                return {"provider": "cloudflare", "status": "wrong_token",
                        "message": "المفتاح غير صحيح أو ما عنده صلاحية Workers AI."}
            if code == 404:
                return {"provider": "cloudflare", "status": "wrong_account",
                        "message": "ما لقيت هذا الحساب في Cloudflare. تأكد من معرّف الحساب."}
            return {"provider": "cloudflare", "status": "error", "message": str(e)}
    if provider == "worker":
        name = "Cloudflare Worker خاص"
        w = worker_config(cfg)
        if not w["url"]:
            return {"provider": "worker", "status": "no_url",
                    "message": "ما فيه رابط — اكتب رابط الـWorker أولًا."}
        try:
            request_json(worker_base(w["url"]) + "/models", headers=auth_headers(cfg, "worker"),
                         timeout=20, provider_name=name)
            return {"provider": "worker", "status": "connected", "message": "متصل — الـWorker يرد."}
        except ProviderError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                return {"provider": "worker", "status": "wrong_token",
                        "message": "كلمة السر أو التوكن غير صحيحة."}
            if code == 404:
                return {"provider": "worker", "status": "connected",
                        "message": "الـWorker موجود، لكن ما فيه قائمة نماذج — اكتب اسم النموذج يدويًا."}
            return {"provider": "worker", "status": "error", "message": str(e)}
    if provider in ("gemini", "groq", "openrouter", "openai"):
        name = PROVIDERS.get(provider, {}).get("name", provider)
        key = get_key(cfg, provider)
        if not key:
            return {"provider": provider, "status": "no_token",
                    "message": "ما فيه مفتاح — الصق مفتاح %s أولًا." % name}
        try:
            list_models(provider, key=key, cfg=cfg)
            return {"provider": provider, "status": "connected",
                    "message": "متصل — %s جاهز." % name}
        except ProviderError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                return {"provider": provider, "status": "wrong_token",
                        "message": "المفتاح غير صحيح أو منتهي — تأكد منه وجرّب مرة ثانية."}
            return {"provider": provider, "status": "error", "message": str(e)}
    if provider == "anthropic":
        name = "Anthropic Claude"
        key = get_key(cfg, provider)
        if not key:
            return {"provider": provider, "status": "no_token",
                    "message": "ما فيه مفتاح — الصق مفتاح %s أولًا." % name}
        try:
            list_models(provider, key=key, cfg=cfg)
            return {"provider": provider, "status": "connected",
                    "message": "متصل — %s جاهز." % name}
        except ProviderError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                return {"provider": provider, "status": "wrong_token",
                        "message": "المفتاح غير صحيح أو منتهي — تأكد منه وجرّب مرة ثانية."}
            return {"provider": provider, "status": "error", "message": str(e)}
    if provider == "custom":
        base = get_base(cfg, "custom")
        if not base:
            return {"provider": provider, "status": "no_url",
                    "message": "ما فيه رابط — اكتب رابط المزوّد الخاص أولًا."}
        try:
            list_models("custom", key=get_key(cfg, "custom"), base=base, cfg=cfg)
            return {"provider": provider, "status": "connected",
                    "message": "متصل — المزوّد الخاص يرد."}
        except ProviderError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                return {"provider": provider, "status": "wrong_token",
                        "message": "المفتاح غير صحيح — تأكد منه وجرّب مرة ثانية."}
            return {"provider": provider, "status": "error", "message": str(e)}
    if provider in ("ollama", "lmstudio"):
        name = PROVIDERS[provider]["name"]
        try:
            list_models(provider, key=get_key(cfg, provider), cfg=cfg)
            return {"provider": provider, "status": "connected",
                    "message": "متصل — %s جاهز." % name}
        except ProviderError as e:
            return {"provider": provider, "status": "error", "message": str(e)}
    return {"provider": provider, "status": "unknown", "message": "حالة غير معروفة."}


def list_models(provider, key=None, base=None, cfg=None, account_id=None, auth_mode=None):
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
    if provider == "cloudflare":
        account = (account_id or cf_account(cfg) or "").strip()
        if not account:
            raise ProviderError("اكتب معرّف حساب Cloudflare أولًا.")
        if not key:
            raise ProviderError("اكتب رمز API الخاص بـCloudflare أولًا.")
        try:
            d = request_json(CLOUDFLARE_API.format(account_id=account) + "/models/search",
                             headers={"Authorization": "Bearer " + key},
                             timeout=30, provider_name=name)
        except ProviderError as e:
            if getattr(e, "code", None) in (401, 403):
                raise ProviderError("مفتاح Cloudflare غير صحيح أو ما عنده صلاحية Workers AI. تأكد من الرمز في الإعدادات.",
                                    code=e.code)
            return [dict(m) for m in CLOUDFLARE_RECOMMENDED]
        out_cf = filter_cloudflare_models(d)
        return (out_cf or [dict(m) for m in CLOUDFLARE_RECOMMENDED])[:400]
    if provider == "worker":
        w = worker_config(cfg) if cfg is not None else {
            "url": base or "", "auth_mode": auth_mode or "bearer", "token": key or ""}
        base_url = worker_base(base or w["url"])
        if not base_url:
            raise ProviderError("اكتب رابط الـWorker أولًا.")
        headers = {}
        tok = key or w["token"]
        if tok:
            if w["auth_mode"] == "x-api-key":
                headers["x-api-key"] = tok
            else:
                headers["Authorization"] = "Bearer " + tok
        try:
            d = request_json(base_url + "/models", headers=headers, timeout=25, provider_name=name)
        except ProviderError as e:
            if getattr(e, "code", None) in (401, 403):
                raise ProviderError("كلمة السر أو التوكن غير صحيحة.", code=e.code)
            raise ProviderError("ما قدرت أجيب قائمة النماذج من الـWorker. اكتب اسم النموذج يدويًا تحت.")
        out_w = []
        for m in d.get("data", []) or []:
            mid = m.get("id", "") if isinstance(m, dict) else ""
            if not mid or not _is_chat_model(mid):
                continue
            out_w.append({"id": mid, "name": m.get("name") or mid, "tools": True,
                          "files": any(k in mid.lower() for k in ("vision", "vl", "image"))})
        out_w.sort(key=lambda x: x["id"])
        return out_w[:400]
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


def _call_openai(provider_name, base, key, model, messages, system, tools, timeout, extra_headers=None):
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
    headers = dict(extra_headers or {})
    if key and "Authorization" not in headers and "x-api-key" not in headers:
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


def generate(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
    """يرسل للمزوّد ويعيد {"text": str, "calls": [...]} أو يرفع ProviderError."""
    p = PROVIDERS.get(provider)
    if not p:
        raise ProviderError("المزوّد غير معروف.", kind="config")
    name = p["name"]
    model = (model or "").strip()
    if not model:
        raise ProviderError("اختر نموذجًا أولًا من الإعدادات.", kind="config")
    key = (key or "").strip()
    if not p.get("optional_key") and not p.get("local") and not key:
        raise ProviderError("حط مفتاح %s في الإعدادات أولًا." % name, kind="config")
    if provider in ("custom", "cloudflare", "worker"):
        base = (base or "").strip()
    else:
        base = (p.get("base") or "").strip()
    base = base.rstrip("/")
    if provider == "custom" and not base:
        raise ProviderError("حط رابط المزوّد الخاص في الإعدادات أولًا.", kind="config")
    if provider == "cloudflare" and not base:
        raise ProviderError("حط معرّف حساب Cloudflare في الإعدادات أولًا.", kind="config")
    if provider == "worker" and not base:
        raise ProviderError("حط رابط الـWorker في الإعدادات أولًا.", kind="config")
    if provider == "worker":
        base = worker_base(base)
    if p["kind"] == "gemini":
        return _call_gemini(name, base, key, model, messages, system, tools, timeout)
    if p["kind"] == "anthropic":
        return _call_anthropic(name, base, key, model, messages, system, tools, timeout)
    if headers is None and key and provider not in ("worker",):
        headers = {"Authorization": "Bearer " + key}
    return _call_openai(name, base, key, model, messages, system, tools, timeout, extra_headers=headers)


# ==================== سلسلة المزوّدين البدلاء (4.0) ====================
MAX_FALLBACKS = 3

ARABIC_SLOTS = {1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع"}


def arabic_slot(slot):
    try:
        return ARABIC_SLOTS.get(int(slot), str(slot))
    except Exception:
        return str(slot)


def normalize_fallback(raw, existing=None):
    """ينظّف مدخل مزوّد بديل: النوع، النموذج، الرابط، الهيدر، معرّف الحساب، وعلامة التفعيل."""
    raw = raw if isinstance(raw, dict) else {}
    existing = existing if isinstance(existing, dict) else {}
    provider = str(raw.get("provider") or existing.get("provider") or "").strip().lower()
    if provider not in PROVIDERS:
        provider = "worker"
    mode = str(raw.get("auth_mode") or existing.get("auth_mode") or "bearer").strip().lower()
    if mode not in ("bearer", "x-api-key"):
        mode = "bearer"
    entry = {
        "id": str(raw.get("id") or existing.get("id") or ("fb_" + uuid.uuid4().hex[:8])).strip(),
        "provider": provider,
        "model": str(raw.get("model") if raw.get("model") is not None else existing.get("model") or "").strip(),
        "url": str(raw.get("url") if raw.get("url") is not None else existing.get("url") or "").strip(),
        "auth_mode": mode,
        "account_id": str(raw.get("account_id") if raw.get("account_id") is not None else existing.get("account_id") or "").strip(),
        "label": str(raw.get("label") if raw.get("label") is not None else existing.get("label") or "").strip()[:60],
        "enabled": bool(raw.get("enabled", existing.get("enabled", True))),
        "key": "",
    }
    if str(raw.get("key") or "").strip():
        entry["key"] = str(raw.get("key")).strip()
    elif existing.get("key"):
        entry["key"] = str(existing.get("key") or "").strip()
    return entry


def _fallback_label(entry):
    p = entry.get("provider")
    pname = (PROVIDERS.get(p) or {}).get("name") or p
    if entry.get("label"):
        return entry["label"]
    if p == "worker" and entry.get("url"):
        try:
            host = urllib.parse.urlparse(entry["url"]).netloc or entry["url"]
        except Exception:
            host = entry["url"]
        return "%s (%s)" % (pname, host)
    if p == "custom" and entry.get("url"):
        try:
            host = urllib.parse.urlparse(entry["url"]).netloc or entry["url"]
        except Exception:
            host = entry["url"]
        return "مزوّد خاص (%s)" % host
    return pname


def resolve_fallback(cfg, fb):
    """يحوّل مدخل بديل إلى إعداد جاهز للاستدعاء، أو None إذا ناقص."""
    if not isinstance(fb, dict):
        return None
    provider = str(fb.get("provider") or "").strip().lower()
    pdef = PROVIDERS.get(provider)
    if not pdef:
        return None
    cfg = cfg or {}
    keys = cfg.get("keys") or {}
    model = str(fb.get("model") or "").strip()
    key = str(fb.get("key") or "").strip()
    base = ""
    headers = {}
    if provider == "worker":
        w = worker_config(cfg)
        url = str(fb.get("url") or "").strip() or w["url"]
        if not url:
            return None
        mode = str(fb.get("auth_mode") or "bearer").strip().lower()
        if mode not in ("bearer", "x-api-key"):
            mode = "bearer"
        token = key or w["token"]
        base = worker_base(url)
        if token and mode == "x-api-key":
            headers["x-api-key"] = token
        elif token:
            headers["Authorization"] = "Bearer " + token
        key = token
        if not model and provider == str(cfg.get("provider") or ""):
            model = str(cfg.get("model") or "").strip()
        if not model:
            model = w["model"]
    elif provider == "cloudflare":
        acct = str(fb.get("account_id") or "").strip() or cf_account(cfg)
        key = key or str(keys.get("cloudflare") or "").strip()
        if not acct or not key:
            return None
        base = CLOUDFLARE_API.format(account_id=acct) + "/v1"
        headers = {"Authorization": "Bearer " + key}
        if not model:
            model = str((cfg.get("cloudflare") or {}).get("model") or "").strip() or CLOUDFLARE_DEFAULT_MODEL
    elif provider == "custom":
        base = str(fb.get("url") or "").strip() or str((cfg.get("base_urls") or {}).get("custom") or "").strip()
        if not base:
            return None
        base = base.rstrip("/")
        key = key or str(keys.get("custom") or "").strip()
        if key:
            headers = {"Authorization": "Bearer " + key}
    elif pdef.get("local"):
        base = str(fb.get("url") or "").strip() or pdef.get("base") or ""
        if not base:
            return None
        base = base.rstrip("/")
        key = key or "local"
        headers = {"Authorization": "Bearer local"}
    else:
        key = key or str(keys.get(provider) or "").strip()
        if not key:
            return None
        base = pdef.get("base") or ""
        if pdef["kind"] == "openai":
            headers = {"Authorization": "Bearer " + key}
    if not model:
        return None
    return {
        "id": str(fb.get("id") or ""),
        "slot": 0,
        "provider": provider,
        "model": model,
        "key": key,
        "base": base,
        "headers": headers,
        "label": _fallback_label(fb),
        "source": "fallback",
    }


def fallback_ready(cfg, fb):
    r = resolve_fallback(cfg, fb)
    if not r:
        return False
    if r["provider"] == "worker":
        return bool(r["base"])
    return bool(r["base"] and r["model"] and (r["key"] or (PROVIDERS.get(r["provider"]) or {}).get("optional_key")
                                               or (PROVIDERS.get(r["provider"]) or {}).get("local")))


def chain(cfg, start_id=None):
    """سلسلة المزوّدين بالترتيب: الأساسي (1) ثم البدلاء المفعّلون (2..4)."""
    entries = []
    prov = str((cfg or {}).get("provider") or "gemini")
    pdef = PROVIDERS.get(prov) or {}
    model = str((cfg or {}).get("model") or "").strip()
    entries.append({
        "id": "primary",
        "slot": 1,
        "provider": prov,
        "model": model,
        "key": get_key(cfg, prov),
        "base": get_base(cfg, prov),
        "headers": auth_headers(cfg, prov),
        "label": (pdef.get("name") or prov) + ((" / " + model) if model else ""),
        "source": "primary",
    })
    slot = 2
    for fb in (cfg or {}).get("fallbacks") or []:
        if not isinstance(fb, dict):
            continue
        if fb.get("enabled", True) is False:
            continue
        r = resolve_fallback(cfg, fb)
        if not r:
            continue
        if not fallback_ready(cfg, fb):
            continue
        r["slot"] = slot
        entries.append(r)
        slot += 1
        if slot > MAX_FALLBACKS + 1:
            break
    if start_id and len(entries) > 1:
        idx = next((i for i, e in enumerate(entries) if e.get("id") == start_id), 0)
        if idx > 0:
            entries = [entries[idx]] + entries[:idx] + entries[idx + 1:]
    return entries


def should_failover(err):
    """هل الخطأ يستوجب التحويل للمزوّد التالي؟ شبكة/مهلة/401/403/429/5xx."""
    if isinstance(err, (socket.timeout, TimeoutError, ConnectionError)):
        return True
    if not isinstance(err, ProviderError):
        return False
    kind = getattr(err, "kind", None)
    if kind in ("timeout", "network"):
        return True
    code = getattr(err, "code", None)
    if not isinstance(code, int):
        return False
    return code in (401, 403, 408, 429) or (500 <= code < 600)


def generate_chain(cfg, messages, tools=None, system="", timeout=180, on_switch=None, start_id=None):
    """يرسل للمزوّد الأول؛ وإذا فشل بخطأ يستوجب التحويل يجرّب اللي بعده تلقائيًا.

    يعيد (الرد، المدخل المستخدم، قائمة مرات التحويل). يرفع ProviderError إذا فشل الكل.
    """
    entries = chain(cfg, start_id=start_id)
    switches = []
    last_err = None
    for idx, entry in enumerate(entries):
        try:
            res = generate(entry["provider"], entry["model"], messages, tools=tools, system=system,
                           key=entry.get("key"), base=entry.get("base"), timeout=timeout,
                           headers=entry.get("headers") or None)
            return res, entry, switches
        except Exception as e:
            last_err = e
            can_next = idx < len(entries) - 1 and should_failover(e)
            if not can_next:
                if isinstance(e, ProviderError):
                    raise
                raise ProviderError("صار خطأ في الاتصال مع المزوّد. جرّب مرة ثانية.", kind="network")
            dest = entries[idx + 1]
            info = {"from": entry, "to": dest, "slot": dest.get("slot") or (idx + 2),
                    "error": str(e), "code": getattr(e, "code", None)}
            switches.append(info)
            if on_switch:
                try:
                    on_switch(info)
                except Exception:
                    pass
    if isinstance(last_err, ProviderError):
        raise last_err
    raise ProviderError("ما فيه مزوّد جاهز. أضف مفتاحًا أو مزوّدًا بديلًا من الإعدادات.", kind="config")


def _fallback_effective_cfg(cfg, fb):
    """نسخة إعدادات تحمل مفاتيح المدخل البديل فقط، لفحص الاتصال."""
    import copy as _copy
    ecfg = _copy.deepcopy(cfg or {})
    prov = str(fb.get("provider") or "").strip().lower()
    model = str(fb.get("model") or "").strip()
    key = str(fb.get("key") or "").strip()
    if prov == "worker":
        w = dict(ecfg.get("worker") or {})
        if str(fb.get("url") or "").strip():
            w["url"] = str(fb.get("url")).strip()
        if str(fb.get("auth_mode") or "").strip():
            w["auth_mode"] = "x-api-key" if str(fb.get("auth_mode")).strip().lower() in ("x-api-key", "x_api_key", "apikey") else "bearer"
        if key:
            w["token"] = key
        if model:
            w["model"] = model
        ecfg["worker"] = w
    elif prov == "cloudflare":
        cf = dict(ecfg.get("cloudflare") or {})
        if str(fb.get("account_id") or "").strip():
            cf["account_id"] = str(fb.get("account_id")).strip()
        if model:
            cf["model"] = model
        ecfg["cloudflare"] = cf
        if key:
            ecfg.setdefault("keys", {})["cloudflare"] = key
    elif prov == "custom":
        if str(fb.get("url") or "").strip():
            ecfg.setdefault("base_urls", {})["custom"] = str(fb.get("url")).strip()
        if key:
            ecfg.setdefault("keys", {})["custom"] = key
    elif prov in ("ollama", "lmstudio"):
        if str(fb.get("url") or "").strip():
            ecfg.setdefault("base_urls", {})[prov] = str(fb.get("url")).strip()
    else:
        if key:
            ecfg.setdefault("keys", {})[prov] = key
    return ecfg


def check_fallback(cfg, fb):
    """فحص اتصال مدخل مزوّد بديل (يحفظ أو غير محفوظ)."""
    entry = normalize_fallback(fb, fb if isinstance(fb, dict) else None)
    prov = entry.get("provider")
    pdef = PROVIDERS.get(prov)
    if not pdef:
        return {"provider": prov, "status": "unknown", "message": "المزوّد غير معروف."}
    if prov == "worker" and not (entry.get("url") or worker_config(cfg)["url"]):
        return {"provider": prov, "status": "no_url", "message": "ما فيه رابط — اكتب رابط الـWorker أولًا."}
    if prov == "custom" and not (entry.get("url") or get_base(cfg, "custom")):
        return {"provider": prov, "status": "no_url", "message": "ما فيه رابط — اكتب رابط المزوّد أولًا."}
    ecfg = _fallback_effective_cfg(cfg, entry)
    res = provider_status(ecfg, prov)
    if res.get("status") == "connected" and not str(entry.get("model") or (cfg.get("cloudflare") or {}).get("model") or "").strip() and prov not in ("worker",):
        # النماذج غير مطلوبة لفحص الاتصال
        pass
    return res


def public_fallback(cfg, fb, slot=None):
    prov = str(fb.get("provider") or "")
    out = {
        "id": str(fb.get("id") or ""),
        "provider": prov,
        "provider_name": (PROVIDERS.get(prov) or {}).get("name") or prov,
        "model": str(fb.get("model") or ""),
        "url": str(fb.get("url") or ""),
        "auth_mode": str(fb.get("auth_mode") or "bearer"),
        "account_id": str(fb.get("account_id") or ""),
        "label": _fallback_label(fb),
        "enabled": bool(fb.get("enabled", True)),
        "has_key": bool(str(fb.get("key") or "").strip()),
        "ready": bool(fallback_ready(cfg, fb)),
    }
    if slot is not None:
        out["slot"] = slot
    return out


def public_chain(cfg):
    """وصف مختصر للسلسلة الفعلية (للواجهة والفحص)."""
    out = []
    for e in chain(cfg):
        out.append({"id": e.get("id"), "slot": e.get("slot"), "provider": e.get("provider"),
                    "provider_name": (PROVIDERS.get(e.get("provider")) or {}).get("name") or e.get("provider"),
                    "model": e.get("model"), "label": e.get("label"), "source": e.get("source")})
    return out
