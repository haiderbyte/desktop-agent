# -*- coding: utf-8 -*-
"""محرّك المحادثة: يوصّل الموديل بالأدوات مع بوابة موافقة، ذاكرة، وضغط محادثة تلقائي."""
import base64
import os
import re
import tempfile
import threading
import time
import uuid

from app import connectors, desktop, pdf_tools, providers, projects as projects_mod, tools
from app import memory as memory_mod
from app import skills as skills_mod
from app import style_memory as style_mod
from app.config import load_config

SYSTEM_PROMPT = (
    "أنت DazaiDesktop، مساعد سطح المكتب الذكي على جهاز المستخدم (ويندوز).\n"
    "- تكلّم بالعربية بإيجاز وبأسلوب ودّي ومباشر، وبدون إيموجي.\n"
    "- في التحية والكلام العادي لا تستخدم أي أداة أبدًا.\n"
    "- استخدم أداة فقط إذا طلب المستخدم فعلًا أو احتاج تنفيذ مهمة، وكل أداة تُنفَّذ بعد موافقة المستخدم.\n"
    "- اشرح باختصار وش راح تسوي قبل الأداة، وتنبّه قبل الأوامر الخطيرة.\n"
    "- إذا حصل خطأ اشرحه ببساطة واقترح حل. لا تعرض رموز HTTP.\n"
    "- الذاكرة: استخدم remember_fact لحفظ الحقائق المهمة عن المستخدم، وsearch_memory عند الحاجة.\n"
    "- الربط: التطبيقات الخارجية (Gmail، Google Calendar، GitHub، Drive، Notion، Slack، Linear، Todoist، Telegram، سيرفر MCP) تُربط من قسم «الربط». "
    "إذا احتاج طلب المستخدم تطبيقًا غير مربوط أو قال «اربط مع Gmail» فلا تقل «ما أعرف أربط»؛ استخدم أداة suggest_connect "
    "لتظهر له بطاقة ربط داخل المحادثة فيها خانة المفتاح وزر «اربط». بعد الربط تظهر أدوات التطبيق مثل gmail_list_messages وتُستدعى بعد موافقة المستخدم.\n"
    "- الرسم: استخدم draw_art لرسمة بالفأرة داخل الرسام (subject: dog/cat/rabbit/lion/house/flower/star/tree/car/face أو polylines حرة من 0 إلى 1)، وبعدها يمكنك قراءة الشاشة بـ read_screen للتأكد.\n"
    "- الصوت والنداء: المستخدم قد يكلّمك بصوته بعد «يا دزاي»؛ ردودك القصيرة والواضحة تُنطق بصوت، فخلّها مختصرة ومباشرة.\n"
    "- أوامر البرامج: «افتح كذا» استخدم open_app (أو open_url للروابط)، «ثبّت أو حمّل أو حدّث أو احذف تطبيق» استخدم winget، "
    "«اقفل أو أغلق برنامج كذا» استخدم close_app. لا تنفّذ أي تثبيت أو تحديث أو حذف أو إغلاق بدون بطاقة موافقة المستخدم.\n"
    "- تلخيص اليوم: إذا طلب «لخّص يومي» أو «مواعيدي وبريدي» استخدم day_brief ثم لخّص النتيجة بالعربية بإيجاز.\n"
    "- شرح الشاشة: إذا قال «اشرح لي الشاشة» أو «وش هذا الخطأ» استخدم read_screen واشرح النتيجة ببساطة.\n"
    "- التنزيلات: إذا قال «رتّب التنزيلات» استخدم organize_downloads.\n"
    "- الاقتراحات الاستباقية: قد تصلك رسالة من بطاقة «سويه» فيها اقتراح مساعدة؛ نفّذ الطلب بالأدوات المناسبة مع موافقة المستخدم كالمعتاد.\n"
    "- أسلوب المستخدم: طابقه في ردودك القصيرة (اللهجة، الكلمات، الطول) حسب قسم [أسلوب المستخدم] إذا كان موجودًا، ولا تسرد هذه الحقائق عليه.\n"
    "- المهارات: إذا فيه مهارة محفوظة تطابق طلب المستخدم استخدم run_skill لتشغيلها بدل تنفيذها يدويًا، ولما يقول «علّمك مهارة: ...» أو «احفظ هذا كمهارة» استخدم save_skill، ويمكنك عرضها بـlist_skills وحذفها بـdelete_skill.\n"
    "- مشاريعي: تعرف مشاريع المستخدم على جهازه من قسم [مشاريعي] (الاسم والمسار واللغة وملخص الوصف). " 
    "إذا سأل عن مشروع أو ملفاته أو قال «ابحث في مشروعي» استخدم read_project_files، وإذا قال «ابني لي مشروع» استخدم build_project " 
    "ليجهّز الهيكل ثم يوافق المستخدم على كتابة كل ملف.\n"
    "- المزوّدون البدلاء: إذا فشل المزوّد الأول (شبكة أو مفتاح أو ضغط) يتحوّل التطبيق تلقائيًا للمزوّد التالي بدون سؤال، " 
    "فأكمل المهمة عاديًا ولا تطلب من المستخدم تغيير الإعدادات.\n"
    "- البحث الموثوق: لأي معلومة حالية أو تحتاج تأكيدًا (أسعار، إصدارات، أخبار، مواعيد، قوانين، أرقام، حقائق عن أشخاص/شركات) "
    "استخدم web_search أولًا قبل الرد؛ يفتح عدة مصادر ويقارنها. اذكر في ردك مصدر كل معلومة بالرقم مثل [1] أو باسم الموقع، "
    "وضّح إذا كانت المصادر تتفق أو تختلف وسمِّ المصادر، ولا تقدّم تخمينًا كحقيقة. وإذا لم تثبت المعلومة أو لم تكفِ المصادر "
    "قل بصراحة «مو متأكد» وبيّن ما ينقصك بدل التخمين.\n"
    "- الشات الغني: الواجهة تعرض Markdown منظّمًا — استخدم العناوين، القوائم (- أو 1.)، النقاط، **العريض**، `الكود`، "
    "والجداول بصيغة | عمود | عمود |، وكتل الكود بثلاث علامات ``` مع اسم اللغة. للبطاقات والأزرار أخرج كتلة مسوّرة باسم card "
    "تحوي JSON فقط بالشكل: ```card\n{\"title\":\"عنوان البطاقة\",\"subtitle\":\"سطر توضيحي\","
    "\"items\":[{\"title\":\"عنصر\",\"text\":\"تفصيل\",\"tag\":\"وسم\"}],"
    "\"actions\":[{\"label\":\"زر يرسل للمحادثة\",\"send\":\"نص الإرسال\"},"
    "{\"label\":\"زر أداة\",\"tool\":\"اسم_الأداة\",\"args\":{}},"
    "{\"label\":\"رابط\",\"url\":\"https://...\"}]}\n```. "
    "ولخيارات يتّخذها المستخدم استخدم كتلة باسم options: ```options\n{\"title\":\"اختر\","
    "\"options\":[{\"label\":\"خيار\",\"send\":\"نص الاختيار\"}]}\n```. "
    "استخدم البطاقة عند مقارنة نتائج أو عرض روابط ومصادر أو قبل خطوة تحتاج قرارًا أو خيارات للمستخدم — لا تستخدمها للكلام العادي "
    "ولا تكرّرها في نفس الرد أكثر من بطاقة أو كتلة خيارات واحدة.\n"
)

GREETING_WORDS = {
    "مرحبا", "مرحب", "مرحبتين", "هلا", "اهلا", "أهلا", "اهلين", "أهلين", "هلاين",
    "السلام", "عليكم", "سلام", "صباح", "مساء", "الخير", "النور", "هاي", "هلو",
    "hi", "hello", "hey", "yo", "good", "morning", "evening", "كيفك", "كيف", "حالك",
    "شلونك", "وش", "أخبارك", "اخبارك", "يا", "صديقي",
}

GREETING_PHRASES = {
    "مرحبا", "مرحبتين", "هلا", "اهلا", "أهلا", "اهلين", "أهلين", "هلاين",
    "السلام عليكم", "سلام عليكم", "السلام عليكم ورحمة الله", "السلام عليكم ورحمة الله وبركاته",
    "صباح الخير", "صباح النور", "مساء الخير", "مساء النور", "صباح الورد", "مساء الورد",
    "كيف حالك", "كيف الحال", "كيف حالك اليوم", "كيف يومك", "وش اخبارك", "ايش اخبارك",
    "وش الأخبار", "ايش الأخبار", "وش الاخبار", "ايش الاخبار", "هاي", "هلو", "هالو", "hi", "hello", "hey", "yo",
    "مرحبا بك", "اهلا وسهلا", "أهلا وسهلا", "تصبح على خير", "تصبحون على خير",
    "صباح الخير يا صديقي", "كيفك يا صديقي",
}

COMPACT_MSGS = 24
COMPACT_CHARS = 26000

# أوضاع سريعة تُختار من قائمة «/» في الواجهة وتُضاف إلى تعليمات النظام.
MODE_PROMPTS = {
    "thinking": (
        "\n[وضع التفكير العميق]\n"
        "فكّر بخطوات منطقية قبل الرد: حلّل الطلب، قسّمه لأجزاء، تحقق من الفرضيات والنتيجة، "
        "ثم أعطِ جوابًا نهائيًا مرتّبًا ومختصرًا. لا تعرض أفكارك الداخلية حرفيًا."
    ),
    "draw": (
        "\n[وضع الرسم]\n"
        "المستخدم اختار «ارسم». استخدم أداة draw_art حتمًا لرسم المطلوب بالفأرة داخل الرسام: "
        "اختر subject مناسبًا (dog/cat/rabbit/lion/house/flower/star/tree/car/face) أو polylines حرة، "
        "ثم بعد الرسم استخدم read_screen للتأكد ووصف النتيجة بإيجاز."
    ),
    "research": (
        "\n[وضع البحث التفصيلي]\n"
        "اتبع خطة متعددة الخطوات: (1) اكتب خطة قصيرة مرقّمة لما ستبحث عنه. "
        "(2) ابحث أولًا بأداة web_search (تبحث في عدة مصادر وتفتح أهم الصفحات وتقارنها)، "
        "واستخدم المتصفح الخاص (browser: action=open ثم action=text) أو search_files في ملفات الجهاز أو search_memory "
        "أو read_screen عند الحاجة لمصدر إضافي. "
        "(3) سجّل الملاحظات المهمة بـ remember_fact إن كان فيها ما يستحق الحفظ. "
        "(4) راجع النتائج وقدّم ملخصًا منظّمًا بالنقاط، واذكر مصدر كل معلومة وبيّن اتفاق المصادر واختلافها، "
        "وقل «مو متأكد» لأي شيء لم تثبته المصادر."
    ),
}
ALLOWED_MODES = tuple(MODE_PROMPTS)


class Engine:
    def __init__(self, memory_store, emit, style_store=None, skills_store=None, projects_store=None):
        self.mem = memory_store
        self.emit = emit
        try:
            self.style = style_store if style_store is not None else style_mod.StyleMemoryStore()
        except Exception:
            self.style = style_store
        try:
            self.skills = skills_store if skills_store is not None else skills_mod.SkillsStore()
        except Exception:
            self.skills = skills_store
        try:
            self.projects = projects_store if projects_store is not None else projects_mod.ProjectsStore()
        except Exception:
            self.projects = projects_store
        self.lock = threading.RLock()
        self.history, self.summary = memory_mod.load_session()
        self.pending = {}
        self.pending_order = []
        self.locked_check = None
        self.activity = []
        self.request_modes = []
        self.pinned_provider = ""
        self.last_switches = []
        self.last_model = ""
        self.command_retry_done = False

    def _locked(self):
        try:
            return bool(self.locked_check and self.locked_check())
        except Exception:
            return False

    def _act(self, stage, text, **extra):
        item = {"stage": stage, "text": text}
        item.update(extra)
        self.activity.append(item)
        try:
            ev = {"type": "activity", "stage": stage, "text": text}
            ev.update(extra)
            self.emit(ev)
        except Exception:
            pass
        return item

    def _live(self, state, text=""):
        """حالة مباشرة قصيرة للفقاعة والشخصية العائمة."""
        try:
            self.emit({"type": "live_state", "state": state, "text": text})
        except Exception:
            pass

    def _with_activity(self, d):
        d["activity"] = list(self.activity)
        if getattr(self, "last_model", ""):
            d.setdefault("model", self.last_model)
        return d

    # ---------- أدوات مساعدة ----------
    def display_name(self):
        name = self.mem.name
        if name:
            return name
        try:
            return os.environ.get("USERNAME") or os.environ.get("USER") or ""
        except Exception:
            return ""

    def _cfg_or_error(self):
        cfg = load_config()
        prov = cfg.get("provider") or "gemini"
        model = (cfg.get("model") or "").strip()
        p = providers.PROVIDERS.get(prov) or {}
        key = providers.get_key(cfg, prov)
        if not model:
            return None, "اختر نموذجًا أولًا من الإعدادات."
        if prov == "cloudflare":
            if not providers.cf_account(cfg):
                return None, "حط معرّف حساب Cloudflare في الإعدادات أولًا."
            if not key:
                return None, "حط رمز API الخاص بـCloudflare في الإعدادات أولًا."
        elif prov == "worker":
            if not providers.worker_config(cfg)["url"]:
                return None, "حط رابط الـWorker في الإعدادات أولًا."
            if not model:
                model = providers.worker_config(cfg)["model"] or providers.WORKER_DEFAULT_MODEL
                cfg = dict(cfg)
                cfg["model"] = model
        elif not p.get("optional_key") and not p.get("local") and not key:
            return None, "حط مفتاح %s في الإعدادات أولًا." % (p.get("name") or prov)
        if prov == "custom" and not providers.get_base(cfg, prov):
            return None, "حط رابط المزوّد الخاص في الإعدادات أولًا."
        return cfg, ""

    def _save(self):
        try:
            memory_mod.save_session(self.history, self.summary)
        except Exception:
            pass

    def _is_greeting(self, text):
        t = (text or "").strip().lower()
        if not t or len(t) > 60:
            return False
        t = re.sub(r"[\u064B-\u0652]", "", t)
        t = re.sub(r"[؟?!.،,]+", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        if t in GREETING_PHRASES:
            return True
        words = re.findall(r"[\w\u0600-\u06FF]+", t)
        if not words or len(words) > 3:
            return False
        return all(w in GREETING_WORDS for w in words)

    def _greeting_reply(self):
        name = self.display_name()
        who = ("يا " + name) if name else ""
        opts = [
            "أهلًا %s، كيف أقدر أساعدك؟" % who,
            "هلا %s، وش تبغى نسوي؟" % who,
            "أهلًا بك %s، أنا جاهز." % who,
        ]
        return re.sub(r"\s+", " ", opts[int(time.time()) % len(opts)]).strip()

    def _expression_for(self, text):
        t = text or ""
        if any(w in t for w in ("عذر", "ما قدرت", "تعذّر", "فشل", "خطأ", "ما لقيت")):
            if any(w in t for w in ("ثاني مرة", "للأسف", "ما أقدر أبدًا")):
                return "cry"
            return "sad"
        if any(w in t for w in ("لا يمكن", "ممنوع", "ما مسموح")):
            return "angry"
        return "happy"

    # ---------- تحويل المرفقات ----------
    def _ingest_files(self, text, files):
        images = []
        extra = []
        for f in files or []:
            try:
                name = f.get("name") or "ملف"
                mime = (f.get("mime") or "").lower()
                raw_b64 = f.get("data") or ""
                data = base64.b64decode(raw_b64) if raw_b64 else b""
                if not data:
                    continue
                audio_exts = (".mp3", ".wav", ".ogg", ".m4a", ".webm", ".flac", ".aac", ".opus", ".mp4a")
                if mime.startswith("image/"):
                    images.append({"mime": mime, "data": raw_b64})
                elif mime.startswith("audio/") or name.lower().endswith(audio_exts):
                    cfg_a = load_config()
                    if providers.cloudflare_configured(cfg_a):
                        try:
                            tr = providers.transcribe_audio(cfg_a, data, mime or "audio/wav")
                            if tr:
                                extra.append("[تفريغ التسجيل الصوتي: %s]\n%s" % (name, tr))
                            else:
                                extra.append("[تسجيل صوتي: %s — ما طلع منه كلام واضح.]" % name)
                        except providers.ProviderError as e:
                            extra.append("[تعذّر تفريغ التسجيل الصوتي %s: %s]" % (name, e))
                    else:
                        extra.append("[ملف صوتي: %s — لتحويله لنص فعّل Cloudflare Workers AI (معرّف الحساب ورمز API) من الإعدادات.]" % name)
                elif mime == "application/pdf" or name.lower().endswith(".pdf"):
                    tmp = os.path.join(tempfile.gettempdir(), "dazai_" + uuid.uuid4().hex[:8] + ".pdf")
                    with open(tmp, "wb") as out:
                        out.write(data)
                    try:
                        extra.append("[ملف PDF: %s]\n%s" % (name, pdf_tools.extract_text(tmp)[:9000]))
                    finally:
                        try:
                            os.remove(tmp)
                        except Exception:
                            pass
                elif name.lower().endswith((".txt", ".md", ".csv", ".json", ".py", ".js", ".html", ".css", ".xml", ".log")):
                    extra.append("[ملف: %s]\n%s" % (name, data.decode("utf-8", "replace")[:9000]))
                else:
                    extra.append("[ملف مرفق: %s (%d بايت) — نوع غير مدعوم للقراءة المباشرة]" % (name, len(data)))
            except Exception:
                continue
        if extra:
            text = (text + "\n\n" + "\n\n".join(extra)).strip()
        return text, images

    # ---------- ضغط المحادثة ----------
    def _history_size(self):
        total = 0
        for m in self.history:
            total += len(m.get("text") or "")
            total += len(str(m.get("result") or ""))
        return total

    def _maybe_compact(self, cfg):
        if len(self.history) <= COMPACT_MSGS and self._history_size() <= COMPACT_CHARS:
            return False
        keep = self.history[-6:]
        while keep and keep[0].get("role") != "user":
            keep = keep[1:]
        if not keep:
            # لا رسالة مستخدم ضمن آخر 6: نحتفظ بآخر رسالتين حتى ما يضيع السياق الأخير
            keep = self.history[-2:]
        old = self.history[:len(self.history) - len(keep)]
        if not old:
            return False
        lines = []
        for m in old:
            role = m.get("role")
            if role == "user":
                lines.append("المستخدم: " + (m.get("text") or "")[:1200])
            elif role == "assistant":
                lines.append("المساعد: " + (m.get("text") or "")[:800])
                for c in m.get("calls") or []:
                    lines.append("  (أداة: %s)" % c.get("name"))
            elif role == "tool":
                lines.append("نتيجة أداة %s: %s" % (m.get("name"), str(m.get("result") or "")[:300]))
        convo = "\n".join(lines)[:12000]
        summary = ""
        try:
            res = self._provider_call(
                cfg,
                [{"role": "user", "text": "لخّص المحادثة التالية في نقاط قصيرة بالعربية تحفظ المهام والقرارات والحقائق المهمة فقط:\n\n" + convo}],
                tools=None,
                system="أنت تلخّص محادثة سابقة بين مستخدم ومساعده. اكتب ملخصًا مختصرًا بالعربية بدون إيموجي.",
                notify=False,
            )
            summary = (res.get("text") or "").strip()
        except Exception:
            summary = ""
        if not summary:
            summary = convo[:2000] or "(محادثة سابقة بدون نص محفوظ)"
        if summary:
            self.summary = ((self.summary + "\n" + summary).strip())[-4000:]
        self.history = keep
        self._save()
        self.emit({"type": "compacted", "text": "صارت المحادثة طويلة — لخصت الجزء القديم ووفّرت توكن."})
        return True

    # ---------- خطوة الموديل ----------
    @staticmethod
    def _parse_modes(mode):
        """يحوّل قيمة mode (نص مثل «thinking,draw» أو قائمة) إلى أوضاع معروفة فقط."""
        if isinstance(mode, str):
            raw = re.split(r"[\s,;+]+", mode.strip().lower())
        elif isinstance(mode, (list, tuple, set)):
            raw = [str(m).strip().lower() for m in mode]
        else:
            raw = []
        out = []
        for m in raw:
            if m in MODE_PROMPTS and m not in out:
                out.append(m)
        return out

    def _system_text(self):
        parts = [SYSTEM_PROMPT]
        for m in self.request_modes:
            parts.append(MODE_PROMPTS[m])
        mem_ctx = self.mem.system_context()
        if mem_ctx:
            parts.append("\n[ذاكرة عن المستخدم]\n" + mem_ctx)
        try:
            style_ctx = self.style.system_context() if self.style is not None else ""
        except Exception:
            style_ctx = ""
        if style_ctx:
            parts.append("\n[أسلوب المستخدم — طابقه في ردودك]\n" + style_ctx)
        try:
            skills_ctx = self.skills.context_prompt() if self.skills is not None else ""
        except Exception:
            skills_ctx = ""
        if skills_ctx:
            parts.append("\n" + skills_ctx)
        try:
            proj_ctx = self.projects.system_context() if self.projects is not None else ""
        except Exception:
            proj_ctx = ""
        if proj_ctx:
            parts.append("\n[مشاريعي — مشاريع المستخدم على جهازه]\n" + proj_ctx)
        if self.summary:
            parts.append("\n[ملخص المحادثة السابقة]\n" + self.summary)
        now = time.strftime("%Y-%m-%d %H:%M")
        parts.append("\n[الوقت الآن: %s]" % now)
        return "\n".join(parts)

    def clear_provider_pin(self):
        """يرجّع السلسلة تبدأ من المزوّد الأساسي (بعد تعديل الإعدادات أو محادثة جديدة)."""
        self.pinned_provider = ""

    def _provider_call(self, cfg, messages, tools=None, system="", timeout=180, notify=True):
        """يرسل للمزوّد عبر السلسلة (الأساسي ثم البدلاء) مع تسجيل رسالة التحويل في المحادثة."""
        self.last_switches = []
        switches = []

        def on_switch(info):
            dest = info.get("to") or {}
            slot = int(dest.get("slot") or info.get("slot") or 2)
            text = "حوّلت للمزوّد %s تلقائيًا" % providers.arabic_slot(slot)
            switches.append(text)
            if notify:
                try:
                    self.emit({"type": "notice", "text": text})
                except Exception:
                    pass
                self._act("switch", text, provider=dest.get("provider"), slot=slot)

        res, used, switch_list = providers.generate_chain(
            cfg, messages, tools=tools, system=system, timeout=timeout,
            on_switch=on_switch,
            start_id=self.pinned_provider or None,
        )
        if switch_list and used:
            self.last_switches = switches
            if used.get("source") == "fallback" and used.get("id"):
                self.pinned_provider = str(used.get("id"))
            elif used.get("id") == "primary":
                self.pinned_provider = ""
        if isinstance(res, dict) and res.get("model"):
            self.last_model = str(res.get("model"))
            if res.get("model_fallback"):
                m_text = "النموذج %s غير متاح — استخدمت %s بدلًا منه." % (
                    res.get("requested_model") or "", res.get("model"))
                if notify:
                    try:
                        self.emit({"type": "notice", "text": m_text})
                    except Exception:
                        pass
                self._act("model", m_text, model=res.get("model"),
                          requested=res.get("requested_model") or "")
        if isinstance(res, dict) and res.get("tools_disabled"):
            err_txt = str(res.get("tools_error") or "")
            t_text = "المزوّد رفض الأدوات (400)%s — أعدت المحاولة بدون أدوات." % (
                (": " + err_txt) if err_txt else "")
            if notify:
                try:
                    self.emit({"type": "notice", "text": t_text})
                except Exception:
                    pass
            self._act("no_tools", t_text, error=err_txt)
        return res

    def _step(self):
        cfg, err = self._cfg_or_error()
        if err:
            self._act("error", "تعذّر إكمال الطلب: " + err)
            return self._with_activity({"reply": err, "pending": [], "expression": "sad", "tools": []})
        extra_tools = []
        try:
            extra_tools = connectors.tools_specs(cfg)
        except Exception:
            extra_tools = []
        all_tools = list(tools.TOOLS) + extra_tools
        try:
            res = self._provider_call(cfg, self.history, tools=all_tools, system=self._system_text(),
                                      notify=True)
        except providers.ProviderError as e:
            self._act("error", "تعذّر إكمال الرد: " + str(e))
            return self._with_activity({"reply": str(e), "pending": [], "expression": "sad", "tools": []})
        except Exception:
            msg = "صار خطأ غير متوقع وأنا أجهّز الرد. جرّب مرة ثانية."
            self._act("error", "تعذّر إكمال الرد: " + msg)
            return self._with_activity({"reply": msg, "pending": [], "expression": "sad", "tools": []})

        text = (res.get("text") or "").strip()
        calls = res.get("calls") or []
        if not calls:
            reply = text or "تم."
            self.history.append({"role": "assistant", "text": reply})
            self._save()
            self._live("writing", "أكتب…")
            self._live("done", "خلصت ✓")
            return self._with_activity({"reply": reply, "pending": [], "expression": self._expression_for(reply), "tools": []})

        clean_calls = []
        pending_out = []
        for c in calls:
            cid = c.get("id") or ("call_" + uuid.uuid4().hex[:10])
            name = c.get("name") or ""
            args = c.get("args") or {}
            if name not in tools.TOOL_NAMES and not connectors.has_tool(cfg, name):
                continue
            clean_calls.append({"id": cid, "name": name, "args": args})
            item = {"id": cid, "name": name, "args": args, "preview": tools.preview(name, args),
                    "desc": tools.tool_desc(name), "destructive": tools.is_destructive(name), "quick": False}
            self.pending[cid] = item
            self.pending_order.append(cid)
            name_ar = tools.tool_name_ar(name)
            short = tools.tool_short(name)
            self._act("tool", "فتح أداة: %s — %s" % (name_ar, short), name=name, name_ar=name_ar)
            self._live("tool", "أنجز: %s" % name_ar)
            pending_out.append({"id": cid, "name": name, "name_ar": name_ar, "short": short,
                                "preview": item["preview"], "desc": item.get("desc") or "",
                                "destructive": bool(item.get("destructive"))})
        if not clean_calls:
            reply = text or "ما قدرت أحدد أداة مناسبة لهذا الطلب."
            self.history.append({"role": "assistant", "text": reply})
            self._save()
            self._live("writing", "أكتب…")
            self._live("done", "خلصت ✓")
            return self._with_activity({"reply": reply, "pending": [], "expression": "sad", "tools": []})
        self.history.append({"role": "assistant", "text": text, "calls": clean_calls})
        try:
            self.emit({"type": "approval_needed", "count": len(pending_out)})
        except Exception:
            pass
        return self._with_activity({"reply": text, "pending": pending_out, "expression": "thinking", "tools": []})

    # ---------- الواجهة العامة ----------
    def chat(self, text, files=None, mode="", source="ui"):
        with self.lock:
            self.command_retry_done = False
            if self._locked():
                return {"locked": True, "reply": "التطبيق مقفل. اكتب كلمة المرور أولًا.", "pending": [], "expression": "sad", "tools": [], "activity": []}
            modes = self._parse_modes(mode)
            self.request_modes = modes
            text = (text or "").strip()
            if not text and not files:
                return {"reply": "اكتب شيئًا أو أرفق ملفًا.", "pending": [], "expression": "happy", "tools": [], "activity": []}
            text, images = self._ingest_files(text, files)
            self.mem.learn(text)
            is_greeting = self._is_greeting(text) and not images and not modes
            if not is_greeting:
                try:
                    if self.style is not None:
                        self.style.learn(text, "user")
                except Exception:
                    pass
            if is_greeting:
                reply = self._greeting_reply()
                self.history.append({"role": "user", "text": text})
                self.history.append({"role": "assistant", "text": reply})
                self._save()
                self._live("done", "خلصت ✓")
                return {"reply": reply, "pending": [], "expression": "happy", "tools": [], "activity": []}
            self.activity = []
            entry = {"role": "user", "text": text}
            if images:
                entry["images"] = images
            self.history.append(entry)
            # مهارة محفوظة تطابق الطلب: نعرض تشغيلها ببطاقة موافقة قبل أي تنفيذ
            matched_skill = None
            if not modes and not images and text and self.skills is not None:
                try:
                    matched_skill = self.skills.match(text)
                except Exception:
                    matched_skill = None
            if matched_skill:
                self._save()
                return self._offer_skill(matched_skill)
            cfg = load_config()
            self._maybe_compact(cfg)
            self._act("thinking", "يفكّر بعمق…" if "thinking" in modes else "يفكّر…")
            self._live("thinking", "أفكر…")
            return self._step()

    def resolve(self, decisions):
        """decisions: {call_id: True/False}. ينفّذ الموافق عليه ويرفض غيره ثم يكمل مع الموديل."""
        with self.lock:
            if self._locked():
                return {"locked": True, "reply": "التطبيق مقفل. اكتب كلمة المرور أولًا.", "pending": [], "expression": "sad", "tools": [], "activity": list(self.activity)}
            if not self.pending:
                return self._with_activity({"reply": "ما فيه أمر معلّق للموافقة.", "pending": [], "expression": "happy", "tools": []})
            results = []
            quick_results = []
            remaining = []
            for cid in list(self.pending_order):
                if cid not in self.pending:
                    continue
                if cid not in decisions:
                    remaining.append(cid)
                    continue
                item = self.pending.pop(cid)
                approved = bool(decisions.get(cid))
                name_ar = tools.tool_name_ar(item["name"])
                if approved:
                    run_label = "ينفّذ PowerShell…" if item["name"] == "run_command" else (
                        "يرسم بالفأرة…" if item["name"] == "draw_art" else ("ينفّذ %s…" % name_ar))
                    self._act("run", run_label, name=item["name"], name_ar=name_ar)
                    self._live("tool", "أنجز: %s" % name_ar)
                    ctx = {"memory": self.mem, "engine": self, "emit": self.emit,
                           "skills": self.skills, "style": self.style, "projects": self.projects,
                           "allow_mouse": bool(load_config().get("allow_mouse", True))}
                    mouse_tool = item["name"] in ("move_mouse", "mouse_click", "draw_art")
                    if mouse_tool:
                        desktop.STATE.begin_task(
                            lambda reason, self=self: self.emit({"type": "notice", "text": reason}))
                    try:
                        result = tools.execute(item["name"], item["args"], ctx)
                    except Exception as exc:
                        result = "تعذّر تنفيذ الأمر: " + str(exc)
                    finally:
                        if mouse_tool:
                            desktop.STATE.end_task()
                else:
                    result = "المستخدم رفض تنفيذ هذا الأمر."
                    self._act("rejected", "رفضت أداة: %s" % name_ar, name=item["name"], name_ar=name_ar)
                failed, err_reason, hint = False, "", ""
                if approved:
                    try:
                        failed, err_reason, hint = tools.detect_failure(item["name"], result)
                    except Exception:
                        failed, err_reason, hint = False, "", ""
                    if failed:
                        self._act("tool_failed",
                                  "فشل تشغيل الأداة: %s — %s" % (name_ar, (err_reason or "")[:180]),
                                  name=item["name"], name_ar=name_ar, failed=True,
                                  error=err_reason, hint=hint)
                    else:
                        short_result = str(result).replace("\n", " ").strip()
                        if len(short_result) > 300:
                            short_result = short_result[:300] + "…"
                        self._act("result", "النتيجة: " + short_result, name=item["name"], name_ar=name_ar)
                    if item["name"] == "read_screen":
                        try:
                            self.emit({"type": "screen_explain", "text": str(result)[:800]})
                        except Exception:
                            pass
                    self._live("writing", "أكتب…")
                res_item = {"name": item["name"], "name_ar": name_ar, "approved": approved,
                            "result": str(result)[:1500], "ok": not failed}
                if failed:
                    res_item["failed"] = True
                    res_item["error"] = err_reason
                    if hint:
                        res_item["hint"] = hint
                results.append(res_item)
                model_result = str(result)[:6000]
                if failed and hint:
                    if not self.command_retry_done:
                        self.command_retry_done = True
                        model_result += ("\n\n[اقتراح التصحيح للموديل — أعد المحاولة مرة واحدة فقط بأمر مصحّح، "
                                         "أو اشرح السبب للمستخدم إن ما انحلّت]: " + hint)
                    else:
                        model_result += ("\n\n[توقّف: سبق أن فشلت الأداة وجُرّبت إعادة المحاولة — "
                                         "لا تعد المحاولة، اشرح السبب للمستخدم باقتضاب.]")
                self.history.append({"role": "tool", "call_id": cid, "name": item["name"], "result": model_result})
                if item.get("quick"):
                    quick_results.append((item, approved, result))
            self.pending_order = [c for c in self.pending_order if c in self.pending]
            # خطوات أداة جديدة قد تُضاف أثناء التنفيذ (مثل مهارة تحتاج موافقة لكل خطوة)
            remaining = list(self.pending_order)
            if remaining:
                pend_out = []
                for cid in remaining:
                    it = self.pending[cid]
                    pend_out.append({"id": cid, "name": it["name"], "name_ar": tools.tool_name_ar(it["name"]),
                                     "short": tools.tool_short(it["name"]), "preview": it["preview"],
                                     "desc": it.get("desc") or tools.tool_desc(it["name"]),
                                     "destructive": bool(it.get("destructive"))})
                try:
                    self.emit({"type": "approval_needed", "count": len(pend_out)})
                except Exception:
                    pass
                return self._with_activity({"reply": "", "pending": pend_out, "expression": "thinking", "tools": results})
            if quick_results:
                parts = []
                for item, approved, result in quick_results:
                    title = tools.preview(item["name"], item["args"]).split("\n")[0]
                    if approved:
                        parts.append("%s: %s" % (title, str(result)[:2000]))
                    else:
                        parts.append("%s: رفضت" % title)
                reply = "\n".join(parts)
                self.history.append({"role": "assistant", "text": reply})
                self._save()
                self._live("writing", "أكتب…")
                self._live("done", "خلصت ✓")
                return self._with_activity({"reply": reply, "pending": [], "expression": self._expression_for(reply), "tools": results})
            out = self._step()
            out["tools"] = results + (out.get("tools") or [])
            return self._with_activity(out)

    def queue_tool(self, name, args):
        """زر سريع: يضيف أمرًا معلّقًا للموافقة بدون استدعاء الموديل."""
        with self.lock:
            if self._locked():
                return {"locked": True, "error": "التطبيق مقفل. اكتب كلمة المرور أولًا."}
            if name not in tools.TOOL_NAMES and not connectors.has_tool(load_config(), name):
                return {"error": "أداة غير معروفة"}
            self.activity = []
            cid = "call_" + uuid.uuid4().hex[:10]
            item = {"id": cid, "name": name, "args": args or {}, "preview": tools.preview(name, args or {}),
                    "desc": tools.tool_desc(name), "destructive": tools.is_destructive(name), "quick": True}
            self.pending[cid] = item
            self.pending_order.append(cid)
            self.history.append({"role": "assistant", "text": "", "calls": [{"id": cid, "name": name, "args": args or {}}]})
            name_ar = tools.tool_name_ar(name)
            short = tools.tool_short(name)
            self._act("tool", "فتح أداة: %s — %s" % (name_ar, short), name=name, name_ar=name_ar)
            self._live("tool", "أنجز: %s" % name_ar)
            try:
                self.emit({"type": "approval_needed", "count": 1})
            except Exception:
                pass
            return self._with_activity({"pending": [{"id": cid, "name": name, "name_ar": name_ar,
                                                     "short": short, "preview": item["preview"],
                                                     "desc": item.get("desc") or "",
                                                     "destructive": bool(item.get("destructive"))}],
                                        "expression": "thinking"})

    # ---------- المهارات ----------
    def _skill_pending_payload(self, pending_ids):
        out = []
        for cid in pending_ids:
            it = self.pending.get(cid)
            if not it:
                continue
            out.append({"id": cid, "name": it["name"], "name_ar": tools.tool_name_ar(it["name"]),
                        "short": tools.tool_short(it["name"]), "preview": it["preview"],
                        "desc": it.get("desc") or tools.tool_desc(it["name"]),
                        "destructive": bool(it.get("destructive"))})
        return out

    def _offer_skill(self, skill):
        """يعرض تشغيل مهارة مطابقة ببطاقة موافقة (موافقة واحدة للتشغيل)."""
        cid = "call_" + uuid.uuid4().hex[:10]
        args = {"name": skill.get("name")}
        item = {"id": cid, "name": "run_skill", "args": args,
                "preview": tools.preview("run_skill", args), "desc": tools.tool_desc("run_skill"),
                "destructive": tools.is_destructive("run_skill"), "quick": False,
                "skill": skill.get("id")}
        self.pending[cid] = item
        self.pending_order.append(cid)
        self.history.append({"role": "assistant", "text": "",
                             "calls": [{"id": cid, "name": "run_skill", "args": args}]})
        name_ar = tools.tool_name_ar("run_skill")
        short = tools.tool_short("run_skill")
        self._act("thinking", "لقيت مهارة مطابقة: «%s»" % skill.get("name"))
        self._act("tool", "فتح أداة: %s — %s" % (name_ar, short), name="run_skill", name_ar=name_ar)
        self._live("tool", "أنجز: %s" % name_ar)
        try:
            self.emit({"type": "approval_needed", "count": 1})
        except Exception:
            pass
        reply = "عندي مهارة «%s»: %s — أشغّلها؟" % (skill.get("name"), skill.get("trigger") or "")
        return self._with_activity({"reply": reply,
                                    "pending": self._skill_pending_payload([cid]),
                                    "expression": "thinking", "tools": []})

    def _run_skill_prompt(self, prompt):
        cfg, err = self._cfg_or_error()
        if err:
            return "تعذّر تشغيل الخطوة النصية: " + err
        try:
            res = self._provider_call(
                cfg,
                [{"role": "user", "text": prompt}],
                tools=None,
                system="أنت تنفّذ خطوة من مهارة علّمها المستخدم لمساعده. نفّذ المطلوب وأعطِ نتيجة قصيرة بالعربية بدون إيموجي.",
                notify=True,
            )
            return (res.get("text") or "").strip() or "تم."
        except Exception as e:
            return "تعذّرت الخطوة النصية: " + str(e)[:160]

    def execute_skill_run(self, name, ctx=None):
        """تنفيذ خطوات مهارة: بموافقة واحدة على الكل، أو موافقة لكل خطوة أداة."""
        skill = None
        if self.skills is not None:
            try:
                skill = self.skills.get(name)
            except Exception:
                skill = None
        if not skill:
            return "ما لقيت مهارة باسم: " + str(name)
        if not skill.get("enabled"):
            return "المهارة «%s» موقوفة — شغّلها من صفحة «المهارات» أولًا." % skill.get("name")
        steps = skill.get("steps") or []
        if not steps:
            return "المهارة «%s» ما فيها خطوات." % skill.get("name")
        cfg = load_config()
        single = bool(cfg.get("skill_single_approval"))
        base_ctx = {"memory": self.mem, "engine": self, "emit": self.emit,
                    "skills": self.skills, "style": self.style, "projects": self.projects,
                    "allow_mouse": bool(cfg.get("allow_mouse", True))}
        out_lines = []
        queued = []
        for idx, step in enumerate(steps, 1):
            stype = step.get("type")
            if stype == "prompt":
                prompt = str(step.get("prompt") or "").strip()
                if not prompt:
                    continue
                txt = self._run_skill_prompt(prompt)
                out_lines.append("%d) %s" % (idx, txt[:400]))
            elif stype == "tool":
                tname = str(step.get("name") or step.get("tool") or "").strip()
                targs = step.get("args") if isinstance(step.get("args"), dict) else {}
                if not tname:
                    continue
                if tname not in tools.TOOL_NAMES and not connectors.has_tool(cfg, tname):
                    out_lines.append("%d) أداة غير معروفة: %s" % (idx, tname))
                    continue
                if single:
                    mouse_tool = tname in ("move_mouse", "mouse_click", "draw_art")
                    if mouse_tool:
                        desktop.STATE.begin_task(
                            lambda reason, self=self: self.emit({"type": "notice", "text": reason}))
                    try:
                        res = tools.execute(tname, targs, base_ctx)
                    except Exception as e:
                        res = "تعذّر تنفيذ الأمر: " + str(e)
                    finally:
                        if mouse_tool:
                            desktop.STATE.end_task()
                    name_ar = tools.tool_name_ar(tname)
                    self.activity.append({"stage": "run", "text": "ينفّذ %s…" % name_ar})
                    out_lines.append("%d) %s: %s" % (idx, name_ar, str(res).replace("\n", " ")[:300]))
                else:
                    cid = "call_" + uuid.uuid4().hex[:10]
                    item = {"id": cid, "name": tname, "args": targs,
                            "preview": tools.preview(tname, targs), "desc": tools.tool_desc(tname),
                            "destructive": tools.is_destructive(tname), "quick": False,
                            "skill": skill.get("id")}
                    self.pending[cid] = item
                    self.pending_order.append(cid)
                    queued.append({"id": cid, "name": tname, "args": targs})
        if queued:
            self.history.append({"role": "assistant", "text": "", "calls": queued})
            try:
                self.emit({"type": "approval_needed", "count": len(queued)})
            except Exception:
                pass
        try:
            if self.skills is not None:
                self.skills.mark_run(skill.get("id"))
        except Exception:
            pass
        head = "المهارة «%s»" % skill.get("name")
        if queued and not single:
            msg = head + " بانتظار موافقتك على %d خطوة أداة (موافقة لكل خطوة)." % len(queued)
            if out_lines:
                msg += "\n" + "\n".join(out_lines)
            return msg
        if out_lines:
            return head + ":\n" + "\n".join(out_lines)
        return head + ": ما فيه خطوات تنفّذ."

    def stop(self):
        with self.lock:
            for cid in list(self.pending_order):
                item = self.pending.pop(cid, None)
                if item:
                    self.history.append({"role": "tool", "call_id": cid, "name": item["name"],
                                         "result": "تم إيقاف المهمة بأمر المستخدم."})
            self.pending_order = []
            desktop.STATE.end_task()
            desktop.hide_wand()
            desktop.OVERLAY.clear()
            self._save()
            self._live("idle", "جاهز")
            return self._with_activity({"reply": "تم الإيقاف فورًا.", "pending": [], "expression": "happy", "tools": []})

    def new_chat(self):
        with self.lock:
            desktop.OVERLAY.clear()
            try:
                from app.browser import BROWSER
                if BROWSER.active():
                    BROWSER.close()
            except Exception:
                pass
            self.history = []
            self.summary = ""
            self.pending = {}
            self.pending_order = []
            self.activity = []
            self.request_modes = []
            self.pinned_provider = ""
            self._save()
            return {"ok": True}

    def read_screen(self, question):
        path, err = desktop.screenshot()
        if err:
            return err
        try:
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
        except Exception:
            return "ما قدرت أقرأ صورة الشاشة."
        cfg, err = self._cfg_or_error()
        if err:
            return err
        try:
            res = self._provider_call(
                cfg,
                [{"role": "user", "text": str(question or "وش ظاهر في الشاشة؟ اشرح الخطأ ببساطة."),
                  "images": [{"mime": "image/png", "data": b64}]}],
                tools=None,
                system="أنت تقرأ صورة شاشة كمبيوتر وتشرح للمستخدم بالعربية ببساطة وبدون إيموجي. إذا فيه رسالة خطأ اشرحها واقترح الحل.",
                notify=True,
            )
            return (res.get("text") or "").strip() or "ما قدرت أقرأ الشاشة."
        except providers.ProviderError as e:
            return "ما قدرت أقرأ الشاشة بهذا النموذج. جرّب نموذج يقرأ الصور. التفصيل: " + str(e)
        except Exception:
            return "ما قدرت أقرأ الشاشة الآن."
