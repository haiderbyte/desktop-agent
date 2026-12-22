# -*- coding: utf-8 -*-
"""مزوّدات الذكاء: قوائم النماذج، بناء الطلبات لكل مزوّد، ورسائل أخطاء عربية واضحة."""
import json
import re
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
import uuid


class ProviderError(Exception):
    """خطأ مفهوم بالعربية يظهر للمستخدم بدل رموز HTTP."""

    def __init__(self, message, code=None, kind=None, detail=None):
        Exception.__init__(self, message)
        self.code = code
        self.kind = kind
        self.detail = detail or ""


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
# عقد Cloudflare Worker الخاص: POST <worker>/chat، ويقبل عدة أشكال للرد.
WORKER_CHAT_PATH = "/chat"
WORKER_DEFAULT_MODEL = CLOUDFLARE_DEFAULT_MODEL
WORKER_FALLBACK_MODELS = (
    "@cf/meta/llama-3.1-8b-instruct",
    "@cf/zai-org/glm-4.7-flash",
)
WORKER_MODEL_CHOICES = (WORKER_DEFAULT_MODEL,) + WORKER_FALLBACK_MODELS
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
    """يطبّع رابط الـWorker: يشيل /chat أو /chat/completions أو /v1 الزائدة."""
    u = (url or "").strip().rstrip("/")
    low = u.lower()
    for suf in ("/chat/completions", "/chat"):
        if low.endswith(suf):
            u = u[:-len(suf)].rstrip("/")
            break
    if u.lower().endswith("/v1"):
        u = u[:-3].rstrip("/")
    return u


def worker_chat_url(url):
    return worker_base(url) + WORKER_CHAT_PATH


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


MODEL_ERROR_HINTS = (
    "not found", "no such", "not available", "unavailable", "not exist",
    "does not exist", "no access", "not have access", "access to", "entitle",
    "permission", "unsupported", "invalid model", "unknown model", "no model",
    "not enabled", "not allowed", "not included", "does not support", "plan",
)


def _extract_error_text(payload):
    """يستخرج نص الخطأ من رد JSON مهما كان شكله (error/message/errors/result)."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        txt = payload.strip()
        if not txt or txt.startswith("<"):
            return ""
        return txt[:300]
    if isinstance(payload, dict):
        for key in ("error", "message", "detail"):
            v = payload.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()[:300]
            if isinstance(v, dict):
                t = _extract_error_text(v)
                if t:
                    return t
        errs = payload.get("errors")
        if isinstance(errs, list):
            for item in errs:
                t = _extract_error_text(item)
                if t:
                    return t
        for key in ("response", "result"):
            if isinstance(payload.get(key), (dict, list)):
                t = _extract_error_text(payload[key])
                if t:
                    return t
    if isinstance(payload, list):
        for item in payload:
            t = _extract_error_text(item)
            if t:
                return t
    return ""


def _looks_like_model_unavailable(text):
    low = (text or "").lower()
    if not low:
        return False
    for tok in ("no such model", "model not found", "model_not_found",
                "model is not available", "model unavailable", "unknown model",
                "invalid model", "ai.run failed", "no such model"):
        if tok in low:
            return True
    if "model" in low and any(h in low for h in MODEL_ERROR_HINTS):
        return True
    if ("ai.run" in low or "ai_error" in low or "workers ai" in low):
        return any(h in low for h in ("not available", "not found", "no such",
                                      "access", "entitle", "5006", "3040"))
    return False


def _http_error_message(code, provider_name, detail=""):
    d = (" — " + detail) if detail else ""
    if code in (401, 403):
        return "مفتاح %s غير صحيح أو ما عنده صلاحية. تأكد من المفتاح في الإعدادات.%s" % (provider_name, d)
    if code == 404:
        return "ما لقيت النموذج أو الرابط عند %s. تأكد من اسم النموذج، وللمزوّد الخاص تأكد من الرابط.%s" % (provider_name, d)
    if code == 429:
        return "%s رفض الطلب: تجاوزت الحد المسموح أو نفد الرصيد. جرّب بعد قليل أو نموذج ثاني.%s" % (provider_name, d)
    if code == 400:
        return "%s رفض الطلب. غالبًا اسم النموذج غلط أو الطلب فيه شي غير مدعوم.%s" % (provider_name, d)
    if 500 <= code < 600:
        return "خدمة %s رفضت الطلب (HTTP %d)%s. جرّب بعد شوي أو نموذج ثاني." % (provider_name, code, d)
    return "صار خطأ في الاتصال مع %s (HTTP %d)%s. جرّب مرة ثانية." % (provider_name, code, d)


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
        detail = ""
        try:
            raw_err = e.read().decode("utf-8", "ignore")
            try:
                detail = _extract_error_text(json.loads(raw_err))
            except Exception:
                detail = _extract_error_text(raw_err)
        except Exception:
            detail = ""
        if detail and _looks_like_model_unavailable(detail):
            raise ProviderError("النموذج غير متاح: %s" % detail, code=e.code, kind="model", detail=detail)
        raise ProviderError(_http_error_message(e.code, provider_name, detail),
                            code=e.code, kind="http", detail=detail)
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, socket.timeout) or isinstance(e, socket.timeout):
            raise ProviderError("%s تأخر في الرد. جرّب مرة ثانية." % provider_name, kind="timeout")
        if isinstance(reason, ConnectionRefusedError):
            raise ProviderError("الرابط غلط أو الخدمة ما شغّالة على %s." % provider_name, kind="network",
                                detail="connection refused")
        if isinstance(reason, ssl.SSLError):
            raise ProviderError("تعذّر الاتصال الآمن بـ%s: الرابط غلط أو الشهادة غير صالحة." % provider_name,
                                kind="network", detail="ssl error")
        if isinstance(reason, socket.gaierror):
            raise ProviderError("ما فيه اتصال بالإنترنت أو الرابط غلط — ما قدر يوصل لـ%s." % provider_name,
                                kind="network", detail="dns")
        raise ProviderError("ما فيه اتصال بالإنترنت أو ما قدر يوصل لـ%s." % provider_name, kind="network",
                            detail=str(reason or ""))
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


def _worker_status_from_error(e):
    """يحوّل خطأ الـWorker إلى حالة عربية واضحة تبيّن السبب الحقيقي."""
    kind = getattr(e, "kind", None)
    code = getattr(e, "code", None)
    if code in (401, 403):
        return {"provider": "worker", "status": "wrong_token",
                "message": "الـWorker رفض التوكن — كلمة السر أو التوكن غير صحيحة."}
    if kind == "model":
        return {"provider": "worker", "status": "model_unavailable", "message": str(e)}
    if code in (404, 405):
        return {"provider": "worker", "status": "wrong_url",
                "message": "الرابط غلط — ما لقيت مسار /chat عند هذا الـWorker. حط رابط الـWorker الأساسي مثل https://name.workers.dev."}
    if kind == "format":
        return {"provider": "worker", "status": "worker_rejected",
                "message": "رد الـWorker غير مفهوم — تأكد إنه يقبل POST /chat ويرجع JSON فيه response أو choices."}
    if kind == "timeout":
        return {"provider": "worker", "status": "no_connection",
                "message": "الـWorker تأخر في الرد — تحقق من الإنترنت ومن صحة الرابط."}
    if kind == "network":
        return {"provider": "worker", "status": "no_connection", "message": str(e)}
    if kind in ("worker_rejected", "http") or code:
        return {"provider": "worker", "status": "worker_rejected", "message": str(e)}
    return {"provider": "worker", "status": "error", "message": str(e)}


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
        headers = auth_headers(cfg, "worker")
        try:
            res = _call_worker(name, worker_base(w["url"]), w["token"],
                               w["model"] or WORKER_DEFAULT_MODEL,
                               [{"role": "user", "text": "ping"}], "", None, 20,
                               extra_headers=headers or None)
            used = res.get("model") or w["model"] or WORKER_DEFAULT_MODEL
            msg = "متصل — الـWorker يرد (النموذج: %s)." % used
            out = {"provider": "worker", "status": "connected", "message": msg, "model": used}
            if res.get("model_fallback"):
                out["model_fallback"] = True
                msg += " استُخدم بدلًا من %s لأن الأول غير متاح." % (res.get("requested_model") or "")
                out["message"] = msg
            return out
        except ProviderError as e:
            return _worker_status_from_error(e)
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
    raw_base = (base or "").strip()
    base = (raw_base if provider in ("custom", "worker") else p.get("base")) or ""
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
            "url": raw_base, "auth_mode": auth_mode or "bearer", "token": key or ""}
        base_url = worker_base(base or raw_base or w["url"])
        if not base_url:
            raise ProviderError("اكتب رابط الـWorker أولًا.")
        headers = {}
        tok = key if key else w["token"]
        if tok:
            if w["auth_mode"] == "x-api-key":
                headers["x-api-key"] = tok
            else:
                headers["Authorization"] = "Bearer " + tok
        out_w = []
        try:
            d = request_json(base_url + "/models", headers=headers, timeout=20, provider_name=name)
            items = d.get("data") if isinstance(d, dict) else None
            if not items and isinstance(d, dict) and isinstance(d.get("result"), list):
                items = d.get("result")
            for m in items or []:
                mid = m.get("id", "") if isinstance(m, dict) else ""
                if not mid or not _is_chat_model(mid):
                    continue
                out_w.append({"id": mid, "name": m.get("name") or mid, "tools": True,
                              "files": any(k in mid.lower() for k in ("vision", "vl", "image"))})
        except ProviderError as e:
            if getattr(e, "code", None) in (401, 403):
                raise ProviderError("الـWorker رفض التوكن — كلمة السر أو التوكن غير صحيحة.", code=e.code)
        if out_w:
            out_w.sort(key=lambda x: x["id"])
            return out_w[:400]
        # الـWorker قد لا يعرض /models: نعرض النماذج المدعومة في Workers AI كاقتراحات جاهزة
        fallback = []
        for mid in WORKER_MODEL_CHOICES:
            fallback.append({"id": mid, "name": mid, "tools": True,
                             "files": any(k in mid.lower() for k in ("vision", "vl", "image", "gemma", "scout"))})
        u = str(w.get("model") or "").strip() if isinstance(w, dict) else ""
        if u and all(m["id"] != u for m in fallback):
            fallback.insert(0, {"id": u, "name": u, "tools": True, "files": False})
        return fallback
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


VALID_SCHEMA_TYPES = ("object", "string", "number", "integer", "boolean", "array", "null")


def _clean_schema_node(node, depth=0):
    """ينقّي مخطط JSON: يشيل required الفاضي، ويحذف الحقول غير الصالحة، ويضمّن الخصائص المتداخلة."""
    if not isinstance(node, dict) or depth > 8:
        return {}
    out = {}
    t = node.get("type")
    if isinstance(t, str) and t.lower() in VALID_SCHEMA_TYPES:
        out["type"] = t.lower()
    elif isinstance(t, list):
        ts = [str(x).lower() for x in t if str(x).lower() in VALID_SCHEMA_TYPES and str(x).lower() != "null"]
        if ts:
            out["type"] = ts[0]
    for key in ("description", "format", "enum", "minimum", "maximum", "minItems", "maxItems", "nullable"):
        if key in node and node.get(key) not in (None, "", [], {}):
            out[key] = node[key]
    if isinstance(node.get("properties"), dict):
        props = {}
        for k, v in node["properties"].items():
            if not isinstance(k, str) or not k:
                continue
            cleaned = _clean_schema_node(v, depth + 1) if isinstance(v, dict) else {"type": "string"}
            if not cleaned.get("type"):
                cleaned["type"] = "string"
            props[k] = cleaned
        if props:
            out["properties"] = props
    if "items" in node and isinstance(node["items"], dict):
        it = _clean_schema_node(node["items"], depth + 1)
        if it:
            if not it.get("type"):
                it["type"] = "string"
            out["items"] = it
    req = node.get("required")
    if isinstance(req, list):
        props = out.get("properties") or {}
        req2 = []
        for x in req:
            if isinstance(x, str) and x and x not in req2:
                if not props or x in props:
                    req2.append(x)
        if req2:
            out["required"] = req2
    if not out.get("type"):
        if "properties" in out:
            out["type"] = "object"
        elif "items" in out:
            out["type"] = "array"
    return out


def sanitize_parameters(params):
    """مخطط آمن لكل المزوّدين: JSON صالح، بلا required فاضي، وبلا properties فاضية."""
    if not isinstance(params, dict):
        return {"type": "object", "properties": {}}
    try:
        cleaned = _clean_schema_node(params)
    except Exception:
        cleaned = {}
    if not isinstance(cleaned, dict):
        cleaned = {}
    cleaned.setdefault("type", "object")
    if cleaned.get("type") == "object" and not cleaned.get("properties"):
        cleaned.pop("properties", None)
        cleaned.pop("required", None)
    try:
        json.dumps(cleaned, ensure_ascii=False, allow_nan=False)
    except Exception:
        return {"type": "object", "properties": {}}
    return cleaned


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
        params = sanitize_parameters(t.get("parameters"))
        decl = {"name": t["name"], "description": t.get("description", "")}
        if params.get("properties") or params.get("required"):
            decl["parameters"] = _upper_types(params)
        decls.append(decl)
    return [{"functionDeclarations": decls}] if decls else None


def _openai_tools(tools):
    return [{
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t.get("description", ""),
            "parameters": sanitize_parameters(t.get("parameters")),
        },
    } for t in (tools or [])]


def _anthropic_tools(tools):
    return [{
        "name": t["name"],
        "description": t.get("description", ""),
        "input_schema": sanitize_parameters(t.get("parameters")),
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


def _openai_messages(messages, system):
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
    return msgs


def _content_to_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, dict):
                if "text" in item or item.get("type") in ("text", "output_text"):
                    parts.append(str(item.get("text") or item.get("content") or ""))
                elif "response" in item:
                    parts.append(_content_to_text(item.get("response")))
                else:
                    parts.append(_content_to_text(item))
            else:
                parts.append(_content_to_text(item))
        return "".join(parts)
    if isinstance(value, dict):
        for key in ("content", "text", "output_text", "response", "result", "message", "output"):
            if key in value:
                t = _content_to_text(value.get(key))
                if t:
                    return t
    return ""


def _parse_calls(raw_calls):
    calls = []
    for tc in raw_calls or []:
        if not isinstance(tc, dict):
            continue
        fn = tc.get("function") if isinstance(tc.get("function"), dict) else tc
        name = fn.get("name") or tc.get("name") or ""
        if not name:
            continue
        if "arguments" in fn:
            raw_args = fn.get("arguments")
        elif "args" in tc:
            raw_args = tc.get("args")
        elif "input" in tc:
            raw_args = tc.get("input")
        else:
            raw_args = {}
        args = raw_args
        if isinstance(raw_args, str):
            try:
                args = json.loads(raw_args or "{}")
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}
        calls.append({"id": tc.get("id") or _new_id(), "name": str(name), "args": args})
    return calls


def parse_worker_response(d):
    """يحوّل رد الـWorker إلى {"text","calls"} مهما كان شكله:
    {response} أو {result:{response}} أو {choices:[{message:{content}}]} أو OpenAI داخل result، أو نص مباشر."""
    if isinstance(d, str):
        return {"text": d.strip(), "calls": []}
    if isinstance(d, list):
        texts = []
        calls = []
        for item in d:
            sub = parse_worker_response(item)
            texts.append(sub.get("text") or "")
            calls.extend(sub.get("calls") or [])
        return {"text": "".join(texts).strip(), "calls": calls}
    if not isinstance(d, dict):
        return {"text": "", "calls": []}
    if d.get("success") is False:
        err_txt = _extract_error_text(d) or "خطأ من الـWorker"
        if _looks_like_model_unavailable(err_txt):
            raise ProviderError("النموذج غير متاح: %s" % err_txt, kind="model", detail=err_txt)
        raise ProviderError("الـWorker رفض الطلب: %s" % err_txt, kind="worker_rejected", detail=err_txt)
    if d.get("error") and not (d.get("response") is not None or d.get("result") is not None
                               or d.get("choices") is not None):
        err_txt = _extract_error_text(d) or str(d.get("error"))
        if _looks_like_model_unavailable(err_txt):
            raise ProviderError("النموذج غير متاح: %s" % err_txt, kind="model", detail=err_txt)
        raise ProviderError("الـWorker رفض الطلب: %s" % err_txt, kind="worker_rejected", detail=err_txt)
    node = d
    if isinstance(node.get("result"), dict) and node.get("choices") is None and "response" not in node:
        node = node["result"]
    choices = node.get("choices") if isinstance(node, dict) else None
    if isinstance(choices, list) and choices:
        first = choices[0] if isinstance(choices[0], dict) else {}
        msg = first.get("message") if isinstance(first.get("message"), dict) else first
        text = _content_to_text(msg.get("content") if isinstance(msg, dict) else "")
        if not text and isinstance(first, dict):
            text = _content_to_text(first.get("text") or first.get("response"))
        calls = _parse_calls(msg.get("tool_calls") if isinstance(msg, dict) else None)
        if not calls and isinstance(first, dict):
            calls = _parse_calls(first.get("tool_calls"))
        return {"text": (text or "").strip(), "calls": calls}
    for key in ("response", "text", "content", "output_text", "output"):
        if key in node:
            text = _content_to_text(node.get(key))
            calls = _parse_calls(node.get("tool_calls"))
            return {"text": (text or "").strip(), "calls": calls}
    if isinstance(node.get("result"), str):
        return {"text": node["result"].strip(), "calls": []}
    if isinstance(node.get("message"), (str, dict, list)):
        text = _content_to_text(node.get("message"))
        calls = _parse_calls(node.get("tool_calls"))
        return {"text": (text or "").strip(), "calls": calls}
    return {"text": "", "calls": []}


def _call_worker(provider_name, base, key, model, messages, system, tools, timeout, extra_headers=None):
    """يرسل POST <worker>/chat بصيغة {messages, model?, tools?, temperature?} ويقبل أشكال الرد المتعددة.
    إذا رفض الـWorker النموذج (غير متاح على Workers AI) يجرّب النماذج الاحتياطية ويعيد اسم النموذج الذي رد."""
    base_url = worker_base(base)
    if not base_url:
        raise ProviderError("حط رابط الـWorker في الإعدادات أولًا.", kind="config")
    requested = (model or "").strip()
    candidates = []
    if requested:
        candidates.append(requested)
    else:
        candidates.append(WORKER_DEFAULT_MODEL)
    for m in WORKER_FALLBACK_MODELS:
        if m not in candidates:
            candidates.append(m)
    msgs = _openai_messages(messages, system)
    headers = dict(extra_headers or {})
    if not headers and key:
        headers["Authorization"] = "Bearer " + key
    url = base_url + WORKER_CHAT_PATH
    last_model_err = None
    for idx, mdl in enumerate(candidates):
        payload = {"messages": msgs, "model": mdl, "temperature": 0.35}
        if tools:
            payload["tools"] = _openai_tools(tools)
        try:
            d = request_json(url, payload, headers=headers, timeout=timeout, provider_name=provider_name)
            parsed = parse_worker_response(d)
        except ProviderError as e:
            if getattr(e, "kind", None) == "model":
                last_model_err = e
                if idx < len(candidates) - 1:
                    continue
                raise ProviderError(
                    "ما قدر الـWorker يشغّل أي نموذج متاح (%s): %s" % ("، ".join(candidates), str(e)),
                    kind="model", code=getattr(e, "code", None),
                    detail=getattr(e, "detail", "") or str(e))
            raise
        text = parsed.get("text") or ""
        calls = parsed.get("calls") or []
        if not text and not calls:
            last_model_err = ProviderError("رد فارغ من الـWorker مع النموذج %s" % mdl, kind="model")
            if idx < len(candidates) - 1:
                continue
            raise ProviderError("الـWorker رد برد فارغ — تأكد إنه يرجع JSON فيه response أو choices.",
                                kind="format")
        res = {"text": text, "calls": calls, "model": mdl}
        base_model = requested or WORKER_DEFAULT_MODEL
        if mdl != base_model:
            res["model_fallback"] = True
            res["requested_model"] = base_model
        return res
    if isinstance(last_model_err, ProviderError):
        raise last_model_err
    raise ProviderError("ما قدر الـWorker يرد.", kind="worker_rejected")


def _call_openai(provider_name, base, key, model, messages, system, tools, timeout, extra_headers=None):
    msgs = _openai_messages(messages, system)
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


def _short_english_detail(text):
    """يختصر نص خطأ المزوّد (عادةً إنجليزي) لسطر واحد صالح للعرض تحت الرسالة العربية."""
    t = str(text or "")
    try:
        t = re.sub(r"<[^>]+>", " ", t)
    except Exception:
        pass
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return ""
    return t[:220] + ("…" if len(t) > 220 else "")


def generate(provider, model, messages, tools=None, system="", key=None, base=None, timeout=180, headers=None):
    """يرسل للمزوّد ويعيد {"text": str, "calls": [...]} أو يرفع ProviderError."""
    p = PROVIDERS.get(provider)
    if not p:
        raise ProviderError("المزوّد غير معروف.", kind="config")
    name = p["name"]
    model = (model or "").strip()
    if not model and provider != "worker":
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
        return _call_worker(name, base, key, model, messages, system, tools, timeout, extra_headers=headers)
    if headers is None and key and provider not in ("worker",):
        headers = {"Authorization": "Bearer " + key}

    def _invoke(use_tools):
        if p["kind"] == "gemini":
            return _call_gemini(name, base, key, model, messages, system, use_tools, timeout)
        if p["kind"] == "anthropic":
            return _call_anthropic(name, base, key, model, messages, system, use_tools, timeout)
        return _call_openai(name, base, key, model, messages, system, use_tools, timeout, extra_headers=headers)

    try:
        return _invoke(tools)
    except ProviderError as e:
        if getattr(e, "code", None) == 400:
            detail = _short_english_detail(getattr(e, "detail", "") or str(e))
            if tools:
                try:
                    res = _invoke(None)
                except ProviderError as e2:
                    if getattr(e2, "code", None) == 400:
                        d2 = _short_english_detail(getattr(e2, "detail", "") or detail)
                        raise ProviderError(
                            "المزوّد رفض الطلب (400) حتى بدون أدوات — غالبًا الطلب أو النموذج غير مدعوم.%s" %
                            (("\nالسبب: " + d2) if d2 else ""),
                            code=400, kind="http", detail=getattr(e2, "detail", "") or detail)
                    raise
                res["tools_disabled"] = True
                res["tools_error"] = detail
                return res
            raise ProviderError(
                "المزوّد رفض الطلب (400) — غالبًا مخطط الأدوات أو حقل غير مدعوم.%s" %
                (("\nالسبب: " + detail) if detail else ""),
                code=400, kind="http", detail=getattr(e, "detail", "") or detail)
        raise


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
