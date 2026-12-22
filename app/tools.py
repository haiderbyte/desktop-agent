# -*- coding: utf-8 -*-
"""أدوات التطبيق: تعريفاتها للموديل، معاينة كل أمر للموافقة، وتنفيذه."""
import base64
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

from app import desktop, monitor, pdf_tools, projects as projects_mod
from app import browser as browser_mod
from app.config import USER_HOME, load_config

S = {"type": "string"}
N = {"type": "number"}
B = {"type": "boolean"}


def _schema(props=None, required=None):
    out = {"type": "object", "properties": props or {}}
    if required:
        out["required"] = required
    return out


TOOLS = [
    {
        "name": "run_command",
        "description": "تنفيذ أمر PowerShell على الجهاز (بعد موافقة المستخدم).",
        "parameters": _schema({"command": S, "cwd": S}, ["command"]),
    },
    {
        "name": "list_dir",
        "description": "عرض محتويات مجلد.",
        "parameters": _schema({"path": S}, ["path"]),
    },
    {
        "name": "read_file",
        "description": "قراءة ملف نصي أو استخراج نص من PDF.",
        "parameters": _schema({"path": S}, ["path"]),
    },
    {
        "name": "write_file",
        "description": "كتابة أو إنشاء ملف نصي.",
        "parameters": _schema({"path": S, "content": S}, ["path", "content"]),
    },
    {
        "name": "search_files",
        "description": "بحث في ملفات الجهاز بالاسم والمعنى (كلمات مفتاحية).",
        "parameters": _schema({"query": S, "folder": S}, ["query"]),
    },
    {
        "name": "move_mouse",
        "description": "تحريك المؤشر الخاص (عصا سحرية) إلى إحداثيات الشاشة والضغط هناك.",
        "parameters": _schema({"x": N, "y": N}, ["x", "y"]),
    },
    {
        "name": "mouse_click",
        "description": "الضغط بزر الفأرة في المكان الحالي.",
        "parameters": _schema({"button": S, "double": B}),
    },
    {
        "name": "type_text",
        "description": "كتابة نص (يدعم العربية) في الحقل النشط.",
        "parameters": _schema({"text": S}, ["text"]),
    },
    {
        "name": "press_key",
        "description": "ضغط زر أو اختصار مثل enter أو ctrl+c.",
        "parameters": _schema({"key": S}, ["key"]),
    },
    {
        "name": "screenshot",
        "description": "التقاط صورة للشاشة وحفظها.",
        "parameters": _schema({}),
    },
    {
        "name": "read_screen",
        "description": "قراءة الشاشة وشرح الخطأ الظاهر فيها باستخدام نموذج يرى الصور.",
        "parameters": _schema({"question": S}),
    },
    {
        "name": "draw_overlay",
        "description": "الرسم فوق الشاشة: دوائر وأسهم وملاحظات لتعليم المستخدم مكان زر.",
        "parameters": _schema({"marks": S, "duration": N}, ["marks"]),
    },
    {
        "name": "open_url",
        "description": "فتح رابط في المتصفح الافتراضي.",
        "parameters": _schema({"url": S}, ["url"]),
    },
    {
        "name": "open_app",
        "description": "فتح برنامج مثبت على الجهاز بالاسم.",
        "parameters": _schema({"name": S}, ["name"]),
    },
    {
        "name": "clipboard",
        "description": "قراءة الحافظة أو الكتابة فيها.",
        "parameters": _schema({"action": S, "text": S}, ["action"]),
    },
    {
        "name": "pdf",
        "description": "أدوات PDF: split تقسيم، merge دمج، extract استخراج نص.",
        "parameters": _schema({"action": S, "path": S, "paths": {"type": "array", "items": S}, "pages": S, "out": S}, ["action"]),
    },
    {
        "name": "organize_downloads",
        "description": "ترتيب مجلد التنزيلات في مجلدات حسب نوع الملف.",
        "parameters": _schema({}),
    },
    {
        "name": "session_summary",
        "description": "جمع الملفات المتغيرة آخر فترة لتلخيص الجلسة.",
        "parameters": _schema({"minutes": N}),
    },
    {
        "name": "system_status",
        "description": "حالة الجهاز: معالج، ذاكرة، قرص، بطارية.",
        "parameters": _schema({}),
    },
    {
        "name": "browser",
        "description": "المتصفح الخاص المعزول: open رابط، text قراءة الصفحة، click على نص أو عنصر، type كتابة، enter، back، screenshot، close.",
        "parameters": _schema({"action": S, "url": S, "target": S, "value": S}, ["action"]),
    },
    {
        "name": "remember_fact",
        "description": "حفظ حقيقة عن المستخدم في الذاكرة المشفّرة.",
        "parameters": _schema({"text": S}, ["text"]),
    },
    {
        "name": "search_memory",
        "description": "البحث في الذاكرة عمّا تعلّمته عن المستخدم.",
        "parameters": _schema({"query": S}, ["query"]),
    },
    {
        "name": "local_model",
        "description": "النماذج المحلية: status حالة Ollama وLM Studio، advice نصيحة للجهاز، download تنزيل نموذج (choice: light أو strong).",
        "parameters": _schema({"action": S, "choice": S}, ["action"]),
    },
    {
        "name": "run_macro",
        "description": "تنفيذ قالب أمر محفوظ (ماكرو) بالاسم.",
        "parameters": _schema({"name": S}, ["name"]),
    },
    {
        "name": "draw_art",
        "description": "يرسم بالفأرة داخل الرسام (Paint) أو أي نافذة رسم: موضوع جاهز (dog كلب، cat قطة، rabbit أرنب، lion أسد، house بيت، flower زهرة، star نجمة، tree شجرة، car سيارة، face وجه) أو polylines حرة بإحداثيات من 0 إلى 1. يحتاج موافقة المستخدم.",
        "parameters": _schema({
            "subject": S,
            "polylines": {"type": "array", "items": {"type": "array", "items": {"type": "array", "items": N}}},
            "x": N, "y": N, "size": N, "verify": B,
        }),
    },
    {
        "name": "suggest_connect",
        "description": "يعرض بطاقة ربط تطبيق خارجي داخل المحادثة (Gmail، Google Calendar، GitHub، Drive، Notion، Slack، Linear، Todoist، Telegram، سيرفر MCP) فيها خانة المفتاح وزر «اربط». استخدمها إذا احتاج المستخدم تطبيقًا غير مربوط أو طلب ربطه، بدل قول «ما أعرف أربط».",
        "parameters": _schema({"connector": S, "reason": S}, ["connector"]),
    },
    {
        "name": "winget",
        "description": "تنزيل البرامج وتحديثها وحذفها عبر winget (مدير حزم ويندوز). action: install تثبيت برنامج، update تحديث برنامج أو كل البرامج، uninstall حذف تطبيق، list_upgrades عرض التحديثات المتوفرة، list البرامج المثبتة، search البحث. كل تثبيت أو تحديث أو حذف يُنفَّذ فقط بعد موافقة المستخدم في بطاقة الموافقة.",
        "parameters": _schema({"action": S, "name": S, "id": S}, ["action"]),
    },
    {
        "name": "close_app",
        "description": "إغلاق برنامج أو نافذة مفتوحة على الجهاز بالاسم (بعد موافقة المستخدم). استخدمها لما يقول «اقفل/أغلق برنامج كذا».",
        "parameters": _schema({"name": S, "force": B}, ["name"]),
    },
    {
        "name": "day_brief",
        "description": "يجمع مواعيد التقويم القادمة من Google Calendar والبريد غير المقروء من Gmail (إذا كانا مربوطين في قسم الربط) لتلخيص اليوم بالصوت أو بالكتابة. لا يحتاج أي إدخال.",
        "parameters": _schema({}),
    },
    {
        "name": "save_skill",
        "description": "يحفظ مهارة جديدة يعلّمها المستخدم للمساعد (مثل «علّمك مهارة: رتّب تنزيلاتي كل يوم» أو «احفظ هذا كمهارة»): اسم عربي، وصف التشغيل (متى تُستخدم)، خطوات مرتّبة (أدوات بوسائطها أو خطوات نصية)، وجدولة اختيارية مثل «كل يوم 09:00».",
        "parameters": _schema({
            "name": S,
            "trigger": S,
            "steps": {"type": "array", "items": {"type": "object"}},
            "schedule": S,
            "enabled": B,
        }, ["name", "trigger", "steps"]),
    },
    {
        "name": "list_skills",
        "description": "يعرض المهارات المحفوظة عند المستخدم مع وصف تشغيلها وحالتها.",
        "parameters": _schema({"query": S}),
    },
    {
        "name": "run_skill",
        "description": "يشغّل مهارة محفوظة بالاسم: ينفّذ خطواتها بالترتيب، وكل خطوة أداة تُنفَّذ بعد موافقة المستخدم (أو كلها بموافقة واحدة إذا كان خيار «شغّل المهارة بموافقة واحدة» مفعّلًا).",
        "parameters": _schema({"name": S}, ["name"]),
    },
    {
        "name": "delete_skill",
        "description": "يحذف مهارة محفوظة بالاسم.",
        "parameters": _schema({"name": S}, ["name"]),
    },
    {
        "name": "read_project_files",
        "description": "اقرأ ملفات مشروعي: بحث بالاسم أو المحتوى داخل أحد مشاريع المستخدم المحفوظة، أو قراءة ملف معيّن منه.",
        "parameters": _schema({"project": S, "query": S, "file": S}, ["project"]),
    },
    {
        "name": "build_project",
        "description": "ابني لي مشروع: ينشئ مجلد مشروع جديد بهيكل جاهز (صفحة HTML/JS أو أداة Python CLI أو واجهة ويب بدون React) من وصف، ثم يطلب موافقة المستخدم على كتابة كل ملف على حدة.",
        "parameters": _schema({"name": S, "description": S, "kind": S}, ["name", "description"]),
    },
    {
        "name": "web_search",
        "description": "بحث موثوق في الويب: يبحث في عدة نتائج، يفتح أهم المصادر ويقرأ محتواها، ويعيدها مرقّمة مع ملاحظات اتفاق/اختلاف. استخدمه لأي معلومة حالية أو تحتاج تأكيدًا (أسعار، إصدارات، أخبار، مواعيد، قوانين، حقائق) قبل الرد، واذكر مصدر كل معلومة في جوابك.",
        "parameters": _schema({"query": S, "max_sources": N}, ["query"]),
    },
]

# جدول البيانات الوصفية الوحيد لكل أداة: الاسم العربي، الشارة، والوصف القصير.
# صفحة «الأدوات» تُبنى من هذا الجدول + TOOLS عبر tool_catalog() حتى لا تختلف عن الأدوات الحقيقية.
TOOL_META = {
    "run_command": {
        "name": "تنفيذ أوامر PowerShell",
        "badge": "تتطلب موافقة",
        "description": "يفتح نوافذ الطرفية PowerShell وينفّذ أوامر على جهازك بعد موافقتك.",
        "short": "أوامر PowerShell على جهازك",
    },
    "list_dir": {
        "name": "عرض محتويات مجلد",
        "badge": "قراءة فقط",
        "description": "يعرض أسماء الملفات والمجلدات داخل مجلد تحدده.",
        "short": "عرض محتويات مجلد",
    },
    "read_file": {
        "name": "قراءة ملف",
        "badge": "قراءة فقط",
        "description": "يقرأ ملفًا نصيًا أو يستخرج النص من ملف PDF.",
        "short": "قراءة ملف أو PDF",
    },
    "write_file": {
        "name": "كتابة ملف",
        "badge": "تتطلب موافقة",
        "description": "يكتب أو ينشئ ملفًا نصيًا في المسار الذي تحدده بعد موافقتك.",
        "short": "كتابة أو إنشاء ملف",
    },
    "search_files": {
        "name": "البحث في الملفات",
        "badge": "قراءة فقط",
        "description": "يبحث في ملفاتك بالاسم أو بالمعنى باستخدام كلمات مفتاحية.",
        "short": "بحث في ملفاتك",
    },
    "move_mouse": {
        "name": "تحريك المؤشر",
        "badge": "تتطلب موافقة",
        "description": "يتحكم بالفأرة: يحرّك المؤشر الخاص إلى مكان على الشاشة ويضغط هناك بعد موافقتك.",
        "short": "تحريك الفأرة",
    },
    "mouse_click": {
        "name": "الضغط بالفأرة",
        "badge": "تتطلب موافقة",
        "description": "يتحكم بالفأرة: يضغط بزر الفأرة في المكان الحالي بعد موافقتك.",
        "short": "ضغطة فأرة",
    },
    "type_text": {
        "name": "كتابة نص",
        "badge": "تتطلب موافقة",
        "description": "يكتب نصًا في أي مكان (عربي وإنجليزي) بعد موافقتك.",
        "short": "كتابة نص في الحقل النشط",
    },
    "press_key": {
        "name": "ضغط زر من الكيبورد",
        "badge": "تتطلب موافقة",
        "description": "يضغط زرًا أو اختصارًا من الكيبورد مثل Enter أو Ctrl+C بعد موافقتك.",
        "short": "ضغط زر أو اختصار",
    },
    "screenshot": {
        "name": "تصوير الشاشة",
        "badge": "قراءة فقط",
        "description": "يصوّر الشاشة ويحفظ اللقطة عندك.",
        "short": "لقطة شاشة",
    },
    "read_screen": {
        "name": "قراءة الشاشة",
        "badge": "قراءة فقط",
        "description": "يقرأ المحتوى الظاهر على الشاشة ويشرح الأخطاء بنموذج يرى الصور.",
        "short": "قراءة المحتوى الظاهر وشرح الخطأ",
    },
    "draw_overlay": {
        "name": "الرسم فوق الشاشة",
        "badge": "تتطلب موافقة",
        "description": "يرسم دوائر وأسهمًا وملاحظات فوق الشاشة لتعليمك مكان زر بعد موافقتك.",
        "short": "تعليم مكان على الشاشة",
    },
    "open_url": {
        "name": "فتح رابط",
        "badge": "تتطلب موافقة",
        "description": "يفتح روابط في المتصفح الافتراضي بعد موافقتك.",
        "short": "فتح رابط في المتصفح",
    },
    "open_app": {
        "name": "فتح برنامج",
        "badge": "تتطلب موافقة",
        "description": "يفتح برنامجًا مثبتًا على جهازك بالاسم بعد موافقتك.",
        "short": "فتح برنامج مثبت",
    },
    "clipboard": {
        "name": "الحافظة",
        "badge": "تتطلب موافقة",
        "description": "يقرأ نص الحافظة أو يكتب فيها نصًا بعد موافقتك.",
        "short": "قراءة أو كتابة الحافظة",
    },
    "pdf": {
        "name": "أدوات PDF",
        "badge": "تتطلب موافقة",
        "description": "يطبع صفحات PDF ويقسّمها ويدمجها ويستخرج نصها بعد موافقتك.",
        "short": "تقسيم ودمج واستخراج PDF",
    },
    "organize_downloads": {
        "name": "ترتيب التنزيلات",
        "badge": "تتطلب موافقة",
        "description": "يرتّب مجلد التنزيلات في مجلدات حسب نوع الملف بعد موافقتك.",
        "short": "ترتيب مجلد التنزيلات",
    },
    "session_summary": {
        "name": "ملخص الجلسة",
        "badge": "قراءة فقط",
        "description": "يجمع الملفات التي تغيّرت خلال آخر فترة لتلخيص الجلسة.",
        "short": "ملفات تغيّرت مؤخرًا",
    },
    "system_status": {
        "name": "حالة الجهاز",
        "badge": "قراءة فقط",
        "description": "يعطيك وضع الجهاز (المعالج والذاكرة والقرص والبطارية).",
        "short": "المعالج والذاكرة والقرص",
    },
    "browser": {
        "name": "المتصفح الخاص",
        "badge": "تتطلب موافقة",
        "description": "يتحكم في المتصفح الخاص المعزول: يفتح صفحة ويقرؤها ويضغط ويكتب ويصوّرها بعد موافقتك.",
        "short": "المتصفح المعزول",
    },
    "remember_fact": {
        "name": "حفظ في الذاكرة",
        "badge": "تتطلب موافقة",
        "description": "يحفظ حقيقة عنك في الذاكرة المشفّرة ويتذكرها لاحقًا.",
        "short": "حفظ في الذاكرة",
    },
    "search_memory": {
        "name": "البحث في الذاكرة",
        "badge": "قراءة فقط",
        "description": "يبحث في الذاكرة عمّا تعلّمه عنك.",
        "short": "بحث في الذاكرة",
    },
    "local_model": {
        "name": "النماذج المحلية",
        "badge": "تتطلب موافقة",
        "description": "يشغّل النماذج المحلية: حالة Ollama وLM Studio، نصيحة لجهازك، وتنزيل نموذج بعد موافقتك.",
        "short": "Ollama وLM Studio",
    },
    "run_macro": {
        "name": "تنفيذ ماكرو",
        "badge": "تتطلب موافقة",
        "description": "ينفّذ قالب أمر محفوظ (ماكرو) بالاسم ويطبّق نصه على طلبك.",
        "short": "قالب أمر محفوظ",
    },
    "draw_art": {
        "name": "ارسم",
        "badge": "تتطلب موافقة",
        "description": "يرسم رسمة بسيطة بالفأرة داخل الرسام (كلب، قطة، أرنب، أسد، بيت، زهرة، نجمة، شجرة، سيارة، وجه) أو خطوطًا حرة، ثم يقرأ الشاشة ليتأكد.",
        "short": "رسم بالفأرة في الرسام",
    },
    "suggest_connect": {
        "name": "اقترح ربط",
        "badge": "قراءة فقط",
        "description": "يعرض داخل المحادثة بطاقة ربط لتطبيق خارجي فيها خانة المفتاح وزر «اربط»، بدون أي تنفيذ بدون موافقتك.",
        "short": "بطاقة ربط تطبيق في المحادثة",
    },
    "winget": {
        "name": "إدارة البرامج (winget)",
        "badge": "تتطلب موافقة",
        "description": "يحمّل البرامج ويحدّثها ويحذف التطبيقات عبر winget على ويندوز، وكل تثبيت أو تحديث أو حذف يمر ببطاقة الموافقة (موافق/رفض).",
        "short": "تنزيل وتحديث وحذف البرامج",
    },
    "close_app": {
        "name": "إغلاق برنامج",
        "badge": "تتطلب موافقة",
        "description": "يغلق نافذة برنامج مفتوح على جهازك بالاسم بعد موافقتك.",
        "short": "إغلاق نافذة برنامج",
    },
    "day_brief": {
        "name": "تلخيص اليوم",
        "badge": "قراءة فقط",
        "description": "يجمع مواعيدك القادمة من Google Calendar والبريد غير المقروء من Gmail (المربوطين) لتلخيص يومك.",
        "short": "مواعيدك وبريدك لتلخيص اليوم",
    },
    "save_skill": {
        "name": "حفظ مهارة",
        "badge": "تتطلب موافقة",
        "description": "يحفظ إجراءً علّمك إياه المستخدم: اسم عربي، متى تُستخدم، خطوات مرتّبة من الأدوات أو نص، وجدولة اختيارية. تُخزَّن مشفّرة محليًا.",
        "short": "حفظ مهارة جديدة",
    },
    "list_skills": {
        "name": "عرض المهارات",
        "badge": "قراءة فقط",
        "description": "يعرض المهارات المحفوظة عند المستخدم مع وصف تشغيلها وجدولتها.",
        "short": "عرض المهارات المحفوظة",
    },
    "run_skill": {
        "name": "تشغيل مهارة",
        "badge": "تتطلب موافقة",
        "description": "يشغّل مهارة محفوظة بالاسم: ينفّذ خطواتها بالترتيب، كل خطوة أداة بموافقة (أو الكل بموافقة واحدة إذا فعّل المستخدم خيار الموافقة الواحدة).",
        "short": "تشغيل مهارة محفوظة",
    },
    "delete_skill": {
        "name": "حذف مهارة",
        "badge": "تتطلب موافقة",
        "description": "يحذف مهارة محفوظة بالاسم بعد موافقة المستخدم.",
        "short": "حذف مهارة محفوظة",
    },
    "read_project_files": {
        "name": "اقرأ ملفات مشروعي",
        "badge": "قراءة فقط",
        "description": "يبحث داخل ملفات أحد مشاريعك بالاسم أو المحتوى، أو يقرأ ملفًا معيّنًا منه، ضمن حدود آمنة.",
        "short": "البحث في ملفات مشروع",
    },
    "build_project": {
        "name": "ابني لي مشروع",
        "badge": "تتطلب موافقة",
        "description": "ينشئ مجلد مشروع جديد بهيكل جاهز من وصفك (صفحة HTML/JS، أداة Python CLI، أو واجهة ويب بدون React) ثم يعرض كتابة كل ملف بموافقة مستقلة.",
        "short": "إنشاء مشروع جديد بهيكل جاهز",
    },
    "web_search": {
        "name": "بحث موثوق في الويب",
        "badge": "قراءة فقط",
        "description": "يبحث في عدة نتائج من أكثر من مصدر، يفتح أهم الصفحات ويقرأ محتواها، ويعيد المصادر مرقّمة مع ملاحظات اتفاق واختلاف ليقتبس المساعد كل معلومة بمصدرها.",
        "short": "بحث في عدة مصادر مع مقارنة",
    },
}


DESTRUCTIVE_TOOLS = {
    "run_command", "write_file", "organize_downloads", "draw_overlay", "draw_art",
    "move_mouse", "mouse_click", "type_text", "press_key", "open_url", "open_app",
    "browser", "clipboard", "pdf", "local_model", "run_macro", "remember_fact",
    "winget", "close_app", "save_skill", "run_skill", "delete_skill", "build_project",
}


def tool_name_ar(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("name"):
        return meta["name"]
    try:
        from app import connectors
        m = connectors.meta(name)
        if m.get("name"):
            return m["name"]
    except Exception:
        pass
    return name


def tool_short(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("short") or meta.get("description"):
        return meta.get("short") or meta.get("description")
    try:
        from app import connectors
        m = connectors.meta(name)
        if m.get("short"):
            return m["short"]
    except Exception:
        pass
    return name


def tool_desc(name):
    meta = TOOL_META.get(name) or {}
    if meta.get("description"):
        return meta["description"]
    try:
        from app import connectors
        m = connectors.meta(name)
        return m.get("description") or ""
    except Exception:
        return ""


def is_destructive(name):
    if name in DESTRUCTIVE_TOOLS:
        return True
    try:
        from app import connectors
        return connectors.is_destructive(name)
    except Exception:
        return False


def tool_catalog():
    """قائمة كل الأدوات الحقيقية مع بياناتها العربية — مصدرها TOOLS وTOOL_META فقط."""
    out = []
    for t in TOOLS:
        name = t["name"]
        meta = TOOL_META.get(name) or {}
        out.append({
            "name": name,
            "name_ar": meta.get("name") or name,
            "badge": meta.get("badge") or "تتطلب موافقة",
            "description": meta.get("description") or t.get("description") or "",
            "short": meta.get("short") or meta.get("name") or name,
        })
    return out

TOOL_NAMES = {t["name"] for t in TOOLS}


def preview(name, a):
    a = a or {}
    if name == "web_search":
        return "بحث موثوق في الويب عن: " + str(a.get("query") or "")[:300]
    if name == "read_project_files":
        p = str(a.get("project") or a.get("name") or "")
        if a.get("file"):
            return "قراءة الملف «%s» من مشروع: %s" % (a.get("file"), p)
        if a.get("query"):
            return "بحث داخل مشروع «%s» عن: %s" % (p, a.get("query"))
        return "قراءة ملفات مشروع: " + p
    if name == "build_project":
        nm = str(a.get("name") or "مشروع جديد")
        kind = str(a.get("kind") or "vanilla")
        desc = str(a.get("description") or a.get("about") or "")
        try:
            files = projects_mod.scaffold_files(nm, kind, desc)
            names = "، ".join(files.keys())
        except Exception:
            names = ""
        return ("إنشاء مجلد مشروع «%s» (%s) — %s\nثم كتابة الملفات بموافقة مستقلة لكل ملف: %s"
                % (nm, projects_mod.scaffold_kind_label(kind), desc[:200], names))
    if name == "run_command":
        c = str(a.get("command", ""))
        cwd = a.get("cwd")
        return "تنفيذ أمر PowerShell" + (" في " + cwd if cwd else "") + ":\n" + c[:600]
    if name == "list_dir":
        return "عرض محتويات المجلد: " + str(a.get("path", ""))
    if name == "read_file":
        return "قراءة الملف: " + str(a.get("path", ""))
    if name == "write_file":
        return "كتابة ملف: %s (%d حرف)" % (a.get("path", ""), len(str(a.get("content", ""))))
    if name == "search_files":
        return "بحث في الملفات عن: " + str(a.get("query", ""))
    if name == "move_mouse":
        return "تحريك المؤشر الخاص إلى (%s, %s) والضغط هناك" % (a.get("x"), a.get("y"))
    if name == "mouse_click":
        return "الضغط بزر الفأرة (%s)%s" % (a.get("button") or "left", " مرتين" if a.get("double") else "")
    if name == "type_text":
        return "كتابة نص في الحقل النشط:\n" + str(a.get("text", ""))[:300]
    if name == "press_key":
        return "ضغط الزر: " + str(a.get("key", ""))
    if name == "screenshot":
        return "التقاط صورة للشاشة"
    if name == "read_screen":
        return "قراءة الشاشة وشرح الخطأ"
    if name == "draw_overlay":
        return "الرسم فوق الشاشة (تعليم مكان)"
    if name == "open_url":
        return "فتح الرابط: " + str(a.get("url", ""))[:300]
    if name == "open_app":
        return "فتح البرنامج: " + str(a.get("name", ""))
    if name == "clipboard":
        base = "قراءة الحافظة" if a.get("action") == "read" else "الكتابة في الحافظة"
        return base + ((": " + str(a.get("text", ""))[:200]) if a.get("action") != "read" else "")
    if name == "pdf":
        return "عملية PDF (%s)%s" % (a.get("action", ""), (": " + str(a.get("path", ""))) if a.get("path") else "")
    if name == "organize_downloads":
        return "ترتيب مجلد التنزيلات في مجلدات حسب النوع"
    if name == "session_summary":
        return "جمع تغييرات الملفات آخر %s دقيقة" % (a.get("minutes") or 60)
    if name == "system_status":
        return "قراءة حالة الجهاز"
    if name == "browser":
        act = a.get("action", "")
        detail = a.get("url") or a.get("target") or a.get("value") or ""
        return "المتصفح الخاص: %s %s" % (act, str(detail)[:200])
    if name == "remember_fact":
        return "حفظ في الذاكرة: " + str(a.get("text", ""))[:300]
    if name == "search_memory":
        return "البحث في الذاكرة عن: " + str(a.get("query", ""))
    if name == "local_model":
        return "النماذج المحلية: " + str(a.get("action", "")) + ((" " + str(a.get("choice", ""))) if a.get("choice") else "")
    if name == "run_macro":
        return "تنفيذ قالب أمر: " + str(a.get("name", ""))
    if name == "draw_art":
        from app import drawing
        return drawing.preview(a)
    if name == "suggest_connect":
        cid = _resolve_connector_id(a.get("connector") or a.get("app") or "")
        return "عرض بطاقة ربط تطبيق في المحادثة" + ((": " + cid) if cid else "")
    if name == "winget":
        act = str(a.get("action") or "").strip().lower()
        labels = {
            "install": "تثبيت برنامج عبر winget", "add": "تثبيت برنامج عبر winget",
            "update": "تحديث برنامج عبر winget", "upgrade": "تحديث برنامج عبر winget",
            "uninstall": "حذف تطبيق عبر winget", "remove": "حذف تطبيق عبر winget",
            "list_upgrades": "عرض تحديثات winget المتوفرة", "upgrades": "عرض تحديثات winget المتوفرة",
            "outdated": "عرض تحديثات winget المتوفرة", "list": "عرض البرامج المثبتة",
            "search": "البحث في winget",
        }
        label = labels.get(act, "أمر winget")
        target = str(a.get("id") or a.get("name") or "").strip()
        return label + ((": " + target) if target else "") + "\n" + _winget_command(a)
    if name == "close_app":
        return "إغلاق البرنامج: %s%s" % (str(a.get("name", "")), " (بالقوة)" if a.get("force") else "")
    if name == "day_brief":
        return "تلخيص اليوم من التقويم والبريد المربوطين"
    if name == "save_skill":
        steps = a.get("steps")
        if isinstance(steps, str):
            try:
                steps = json.loads(steps)
            except Exception:
                steps = [x for x in steps.splitlines() if x.strip()]
        n_steps = len(steps) if isinstance(steps, (list, tuple)) else 0
        return ("حفظ مهارة: %s\nمتى تُستخدم: %s\nالخطوات: %d%s" %
                (a.get("name", ""), a.get("trigger", ""), n_steps,
                 ("\nالجدولة: " + str(a.get("schedule"))) if a.get("schedule") else ""))
    if name == "list_skills":
        q = str(a.get("query") or "").strip()
        return "عرض المهارات المحفوظة" + ((" — بحث: " + q) if q else "")
    if name == "run_skill":
        return "تشغيل مهارة: " + str(a.get("name", ""))
    if name == "delete_skill":
        return "حذف مهارة: " + str(a.get("name", ""))
    try:
        from app import connectors
        if connectors.is_tool(name):
            return connectors.preview(name, a)
    except Exception:
        pass
    return name + " " + json.dumps(a, ensure_ascii=False)[:200]


def clean_powershell_command(command):
    """يطهّر أمر PowerShell: اقتباسات مستقيمة، إزالة أحرف مخفية، وضبط here-strings لسطر صحيح."""
    s = str(command or "")
    s = s.replace("\u200b", "").replace("\ufeff", "")
    s = s.translate(str.maketrans({"“": '"', "”": '"', "„": '"', "‟": '"',
                                   "‘": "'", "’": "'", "‚": "'", "‛": "'"}))
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines = s.split("\n")
    out = []
    in_here = False
    here_q = ""
    for raw_line in lines:
        line = raw_line
        if not in_here:
            stripped = line.lstrip()
            m = None
            if not stripped.startswith("#"):
                m = re.search(r'(^|[\s=(,{;])(@["\'])(.*)$', line)
            if m:
                opener = m.group(2)
                rest = m.group(3)
                prefix = line[:m.start(2)]
                if rest.strip():
                    out.append((prefix + opener).rstrip())
                    out.append(rest.strip())
                else:
                    out.append((prefix + opener).rstrip())
                in_here = True
                here_q = opener[1]
            else:
                out.append(line)
        else:
            close = here_q + "@"
            idx = line.find(close)
            if idx != -1:
                before = line[:idx]
                after = line[idx + len(close):]
                if idx > 0 and before.strip():
                    out.append(before.rstrip())
                    out.append(close + after.rstrip())
                else:
                    out.append(line.rstrip())
                in_here = False
                here_q = ""
            else:
                out.append(line)
    return "\n".join(out).strip()


def validate_powershell_command(command):
    """يفحص الأمر قبل التنفيذ: فراغ، here-string، اقتباسات، وأقواس. يعيد قائمة مشاكل عربية."""
    cmd = str(command or "").strip()
    if not cmd:
        return ["الأمر فاضي — اكتب أمر PowerShell."]
    problems = []
    if len(cmd) > 12000:
        problems.append("الأمر طويل جدًا.")
    # فحص here-strings وأزلها قبل فحص الاقتباسات
    lines = cmd.split("\n")
    in_here = False
    here_q = ""
    rest_lines = []
    for line in lines:
        if not in_here:
            m = re.search(r'(@["\'])\s*$', line)
            if m and not line.lstrip().startswith("#"):
                in_here = True
                here_q = m.group(1)[1]
                continue
            if re.search(r'@["\']\S', line):
                problems.append("here-string لازم تبدأ @' أو @\" في نهاية السطر.")
                continue
            rest_lines.append(line)
        else:
            close = here_q + "@"
            if line.strip() == close or line.strip().startswith(close):
                in_here = False
                here_q = ""
            elif close in line:
                problems.append("إغلاق here-string لازم يكون في بداية السطر.")
                in_here = False
                here_q = ""
            else:
                rest_lines.append("")
    if in_here:
        problems.append("here-string مفتوحة بدون إغلاق (انقص @' أو @\").")
    text = "\n".join(rest_lines)
    # فحص توازن الاقتباسات
    i = 0
    quote = None
    while i < len(text):
        ch = text[i]
        if quote is None:
            if ch == "#":
                j = text.find("\n", i)
                i = len(text) if j < 0 else j
                continue
            if ch in ("'", '"'):
                quote = ch
        else:
            if quote == '"' and ch == "`":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        i += 1
    if quote is not None:
        problems.append("علامات الاقتباس غير متوازنة (فيه اقتباس بدون إغلاق).")
    # فحص توازن الأقواس
    pairs = {"(": ")", "{": "}", "[": "]"}
    closing = {v: k for k, v in pairs.items()}
    stack = []
    i = 0
    quote = None
    while i < len(text):
        ch = text[i]
        if quote is None:
            if ch == "#":
                j = text.find("\n", i)
                i = len(text) if j < 0 else j
                continue
            if ch in ("'", '"'):
                quote = ch
            elif ch in pairs:
                stack.append(pairs[ch])
            elif ch in closing:
                if not stack or stack[-1] != ch:
                    problems.append("الأقواس غير متوازنة.")
                    stack = []
                    break
                stack.pop()
        else:
            if quote == '"' and ch == "`":
                i += 2
                continue
            if ch == quote:
                if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                    i += 2
                    continue
                quote = None
        i += 1
    if stack and "الأقواس غير متوازنة." not in problems:
        problems.append("الأقواس غير متوازنة.")
    tail = text.rstrip()
    if tail.endswith("|") or tail.endswith("&&") or tail.endswith("||"):
        problems.append("الأمر ناقص بعد المعامل | أو &&.")
    return problems


def first_ps_error_line(text):
    """أول سطر مفيد من خطأ PowerShell (بدون At line/CategoryInfo)."""
    t = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", str(text or ""))
    lines = [l.strip() for l in t.splitlines() if l.strip()]
    for l in lines:
        low = l.lower()
        if low.startswith(("at line:", "at char:", "+", "~", "categoryinfo", "fullyqualifiederrorid",
                           "positionmessage", "parentcontainserrorrecordexception")):
            continue
        l = re.sub(r"^(powershell(\.exe)?\s*:\s*)", "", l, flags=re.I).strip()
        if not l:
            continue
        if re.match(r"^\+?\s*CategoryInfo", l, re.I):
            continue
        return l[:240]
    return lines[0][:240] if lines else ""


def ps_error_hint(err_line):
    low = str(err_line or "").lower()
    if "missing argument in parameter list" in low:
        return ("فيه فاصلة أو قوس أو اقتباس ناقص؛ أعد كتابة الأمر بمسافات صحيحة بين المعاملات "
                "(مثال: Get-ChildItem -Path . -Force).")
    if "parsererror" in low or "unexpected token" in low or "terminator" in low or "missing closing" in low:
        return "صيغة الأمر مكسورة (اقتباس أو قوس غير مغلق)؛ أبسط الأمر واستخدم اقتباسات مستقيمة فقط."
    if "not recognized" in low or "commandnotfound" in low:
        return "اسم الأمر أو البرنامج غير موجود؛ تأكد من الاسم أو استخدم مساره الكامل بين اقتباسين."
    if "cannot find path" in low or "could not find" in low or "itemnotfound" in low:
        return "المسار غلط أو غير موجود؛ تحقق من المسار وحط اقتباسات حوله إذا فيه مسافات."
    if "cannot bind argument" in low or "parameter" in low:
        return "معاملات الأمر غير مطابقة؛ راجع أسماء المعاملات وقيمها."
    if "access" in low or "permission" in low or "denied" in low:
        return "الأمر يحتاج صلاحية أعلى أو الملف مقفل؛ جرّب مسارًا مسموحًا أو تحقق من الصلاحية."
    return "بسّط الأمر إلى أمر PowerShell صحيح واحد وتأكد من توازن الاقتباسات والأقواس."


def _ps_error_reason_ar(err_line):
    low = str(err_line or "").lower()
    if "missing argument in parameter list" in low:
        return "فيه معامل ناقص في الأمر."
    if "not recognized" in low or "commandnotfound" in low:
        return "الأمر أو البرنامج غير موجود."
    if "parsererror" in low or "unexpected token" in low or "terminator" in low or "missing closing" in low:
        return "صيغة الأمر غير صحيحة."
    if "cannot find path" in low or "could not find" in low or "itemnotfound" in low:
        return "المسار غير موجود."
    if "access" in low or "permission" in low or "denied" in low:
        return "ما فيه صلاحية كافية لتنفيذ الأمر."
    return "رجع خطأ أثناء التنفيذ."


def detect_failure(name, result):
    """يكتشف فشل الأداة من نص ناتجها ويعيد (failed, reason, hint) لبطاقة الخطأ."""
    text = str(result or "")
    stripped = text.strip()
    if not stripped:
        return False, "", ""
    first = stripped.splitlines()[0].strip()
    hint = ""
    if "اقتراح التصحيح للموديل:" in stripped:
        try:
            hint = stripped.split("اقتراح التصحيح للموديل:", 1)[1].strip().splitlines()[0].strip()
        except Exception:
            hint = ""
    if stripped.startswith("فشل تشغيل الأداة") or first.startswith("تعذّر تنفيذ الأمر"):
        reason = first
        for line in stripped.splitlines()[1:]:
            if line.strip().lower().startswith("خطأ powershell:"):
                reason = "خطأ PowerShell: " + line.split(":", 1)[1].strip()
                break
        return True, reason[:240], hint
    if name == "run_command" and re.search(
            r"categoryinfo|fullyqualifiederrorid|\bparsererror\b|missing argument in parameter list|"
            r"is not recognized as|commandnotfoundexception", stripped, re.I):
        el = first_ps_error_line(stripped)
        return True, el[:240], hint or ps_error_hint(el)
    if re.match(r"^(تعذّر|فشل|ما قدرت|ما لقيت|خطأ)\b", first):
        return True, first[:240], hint
    return False, "", ""


def _ps_quote(s):
    return "'" + str(s or "").replace("'", "''") + "'"


def _term_emit(emit, payload):
    if not emit:
        return
    try:
        emit(payload)
    except Exception:
        pass


def _run_ps(command, cwd=None, timeout=120, emit=None, structured=False):
    raw_cmd = str(command or "")
    cmd_text = clean_powershell_command(raw_cmd)
    tid = uuid.uuid4().hex[:10]
    _term_emit(emit, {"type": "terminal", "phase": "start", "tid": tid,
                      "command": cmd_text, "cwd": cwd or ""})
    out_lines = []
    err_lines = []

    def fail(message):
        _term_emit(emit, {"type": "terminal", "phase": "done", "tid": tid,
                          "command": cmd_text, "cwd": cwd or "", "output": message,
                          "exit": None})
        return message

    problems = validate_powershell_command(cmd_text)
    if problems:
        if structured:
            msg = ("فشل تشغيل الأداة: أمر PowerShell غير صالح — %s\n"
                   "خطأ PowerShell: %s\n"
                   "اقتراح التصحيح للموديل: %s") % (
                       problems[0], "؛ ".join(problems), ps_error_hint(" ".join(problems)))
        else:
            msg = "تعذّر تنفيذ الأمر: " + problems[0]
        return fail(msg)

    try:
        proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", cmd_text],
            cwd=cwd or None, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, errors="replace", bufsize=1)
    except FileNotFoundError:
        return fail("ما لقيت PowerShell على الجهاز." if not structured else
                    "فشل تشغيل الأداة: ما لقيت PowerShell على الجهاز.\n"
                    "خطأ PowerShell: powershell not found\n"
                    "اقتراح التصحيح للموديل: تأكد من تثبيت PowerShell أو استخدم أداة أخرى.")
    except Exception as e:
        return fail(("ما قدرت أنفّذ الأمر: " + str(e)) if not structured else
                    "فشل تشغيل الأداة: ما قدرت أشغّل PowerShell.\n"
                    "خطأ PowerShell: " + str(e)[:180] + "\n"
                    "اقتراح التصحيح للموديل: تأكد من صحة الأمر وجرّب مرة ثانية.")

    def reader(stream, sink):
        try:
            for line in iter(stream.readline, ""):
                if not line:
                    break
                text = line.rstrip("\r\n")
                sink.append(text)
                _term_emit(emit, {"type": "terminal", "phase": "line", "tid": tid, "text": text})
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    t_out = threading.Thread(target=reader, args=(proc.stdout, out_lines), daemon=True)
    t_err = threading.Thread(target=reader, args=(proc.stderr, err_lines), daemon=True)
    t_out.start()
    t_err.start()
    exit_code = None
    timed_out = False
    try:
        exit_code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            proc.kill()
        except Exception:
            pass
    t_out.join(timeout=2)
    t_err.join(timeout=2)
    if timed_out:
        msg = "انتهى الوقت (%d ثانية) بدون ما يخلص الأمر." % timeout
        if structured:
            msg = ("فشل تشغيل الأداة: الأمر طال وما خلص خلال %d ثانية.\n"
                   "خطأ PowerShell: timeout after %d seconds\n"
                   "اقتراح التصحيح للموديل: بسّط الأمر أو زد المهلة.") % (timeout, timeout)
        _term_emit(emit, {"type": "terminal", "phase": "done", "tid": tid,
                          "command": cmd_text, "cwd": cwd or "", "output": msg,
                          "exit": None})
        return msg
    out_text = "\n".join(out_lines).strip()
    err_text = "\n".join(err_lines).strip()
    combined = "\n".join([x for x in (out_text, err_text) if x])
    err_blob = err_text + "\n" + out_text
    looks_failed = bool(re.search(
        r"categoryinfo|fullyqualifiederrorid|\bparsererror\b|missing argument in parameter list|"
        r"is not recognized as|commandnotfoundexception|cannot bind argument", err_blob, re.I))
    failed = (exit_code not in (0, None)) or looks_failed
    if failed and structured:
        err_line = first_ps_error_line(err_text + "\n" + out_text) or "غير معروف"
        reason_ar = _ps_error_reason_ar(err_line)
        hint = ps_error_hint(err_line)
        detail = combined[:1200] or "(بدون ناتج)"
        msg = ("فشل تشغيل الأداة: أمر PowerShell ما اشتغل — %s\n"
               "خطأ PowerShell: %s\n"
               "اقتراح التصحيح للموديل: %s\n"
               "الناتج: %s") % (reason_ar, err_line, hint, detail)
        _term_emit(emit, {"type": "terminal", "phase": "done", "tid": tid,
                          "command": cmd_text, "cwd": cwd or "", "output": msg,
                          "exit": exit_code})
        return msg
    out = (combined or "(بدون ناتج)")[:6000]
    _term_emit(emit, {"type": "terminal", "phase": "done", "tid": tid,
                      "command": cmd_text, "cwd": cwd or "", "output": out,
                      "exit": exit_code})
    return out


def _clipboard(action, text=""):
    if action == "read":
        return _run_ps("Get-Clipboard -Raw", timeout=20)
    try:
        b64 = base64.b64encode(str(text or "").encode("utf-8")).decode("ascii")
        ps = ("$t=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s'));"
              " Set-Clipboard -Value $t" % b64)
        subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, timeout=20)
        return "تمت الكتابة في الحافظة"
    except Exception:
        return "ما قدرت أكتب في الحافظة"


def _read_file(path):
    path = (path or "").strip().strip('"')
    if not os.path.exists(path):
        return "ما لقيت الملف: " + path
    if path.lower().endswith(".pdf"):
        try:
            return pdf_tools.extract_text(path)
        except Exception as e:
            return "تعذّر قراءة PDF: " + str(e)
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()[:12000]
    except Exception as e:
        return "ما قدرت أقرأ الملف: " + str(e)


def _search_files(query, folder=None):
    words = [w for w in re.split(r"\s+", (query or "").strip().lower()) if w]
    if not words:
        return "اكتب كلمة للبحث عنها."
    root = folder or USER_HOME
    skip = {"appdata", "node_modules", ".git", "windows", "program files", "program files (x86)",
            "$recycle.bin", "programdata", ".cache", "venv", "__pycache__"}
    text_ext = (".txt", ".md", ".py", ".js", ".ts", ".html", ".css", ".json", ".csv", ".xml", ".yml",
                ".yaml", ".ini", ".log", ".java", ".kt", ".dart")
    results = []
    scanned = 0
    content_checked = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d.lower() not in skip and not d.startswith(".")]
        for name in files:
            scanned += 1
            low = name.lower()
            score = sum(2 for w in words if w in low)
            path = os.path.join(base, name)
            if score == 0 and content_checked < 120 and low.endswith(text_ext):
                try:
                    if os.path.getsize(path) < 120 * 1024:
                        content_checked += 1
                        with open(path, encoding="utf-8", errors="ignore") as f:
                            body = f.read(4000).lower()
                        score += sum(1 for w in words if w in body)
                except Exception:
                    pass
            if score > 0:
                results.append((score, path))
            if scanned > 12000:
                break
        if scanned > 12000:
            break
    results.sort(key=lambda x: -x[0])
    lines = [p for _, p in results[:12]]
    return "\n".join(lines) if lines else "ما لقيت ملفات تطابق: " + query


def _organize_downloads(downloads=None):
    downloads = downloads or os.path.join(USER_HOME, "Downloads")
    if not os.path.isdir(downloads):
        return "ما لقيت مجلد التنزيلات."
    groups = {
        "صور": (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic"),
        "مستندات": (".pdf", ".doc", ".docx", ".txt", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".md"),
        "فيديو": (".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv"),
        "صوت": (".mp3", ".wav", ".ogg", ".m4a", ".flac"),
        "برامج": (".exe", ".msi", ".bat", ".cmd"),
        "مضغوطات": (".zip", ".rar", ".7z", ".tar", ".gz"),
        "أخرى": (),
    }
    moved = {}
    errors = 0
    for name in os.listdir(downloads):
        src = os.path.join(downloads, name)
        if not os.path.isfile(src) or name.lower().endswith((".crdownload", ".part", ".tmp")):
            continue
        ext = os.path.splitext(name)[1].lower()
        target = "أخرى"
        for g, exts in groups.items():
            if ext in exts:
                target = g
                break
        dst_dir = os.path.join(downloads, target)
        try:
            os.makedirs(dst_dir, exist_ok=True)
            dst = os.path.join(dst_dir, name)
            if os.path.exists(dst):
                base, e = os.path.splitext(name)
                dst = os.path.join(dst_dir, "%s-%d%s" % (base, int(time.time()), e))
            shutil.move(src, dst)
            moved[target] = moved.get(target, 0) + 1
        except Exception:
            errors += 1
    if not moved:
        return "التنزيلات مرتبة أصلًا." + ((" (%d ملف ما قدرت أنقله)" % errors) if errors else "")
    summary = "، ".join("%s: %d" % (k, v) for k, v in moved.items())
    return "رتبت التنزيلات — " + summary + ((" (فشل %d ملف)" % errors) if errors else "")


def _session_summary(minutes=60):
    minutes = max(5, min(int(minutes or 60), 720))
    cutoff = time.time() - minutes * 60
    roots = [os.path.join(USER_HOME, n) for n in ("Desktop", "Documents", "Downloads")]
    found = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("node_modules", "appdata")]
            for name in files:
                p = os.path.join(base, name)
                try:
                    st = os.stat(p)
                    if st.st_mtime >= cutoff:
                        found.append((st.st_mtime, p))
                except Exception:
                    pass
    found.sort(reverse=True)
    if not found:
        return "ما تغير ملف بعشرات الدقائق الأخيرة في سطح المكتب والمستندات والتنزيلات."
    return "ملفات تغيرت آخر %d دقيقة:\n" % minutes + "\n".join(p for _, p in found[:40])

CONNECT_ALIASES = {
    "gmail": "gmail", "mail": "gmail", "email": "gmail", "بريد": "gmail", "ايميل": "gmail",
    "إيميل": "gmail", "بريدك": "gmail",
    "google_calendar": "google_calendar", "calendar": "google_calendar", "تقويم": "google_calendar",
    "كالندر": "google_calendar",
    "github": "github", "جيت هب": "github", "جيتهاب": "github",
    "drive": "drive", "درايف": "drive", "جوجل درايف": "drive",
    "notion": "notion", "نوشن": "notion", "نوتيون": "notion",
    "slack": "slack", "سلاك": "slack",
    "linear": "linear", "لينير": "linear",
    "todoist": "todoist", "تودويست": "todoist", "تودو": "todoist",
    "telegram": "telegram", "تيليجرام": "telegram", "تلجرام": "telegram",
    "mcp": "mcp", "سيرفر": "mcp", "mcp server": "mcp",
}


def _resolve_connector_id(value):
    v = str(value or "").strip().lower()
    if not v:
        return ""
    if v in CONNECT_ALIASES:
        return CONNECT_ALIASES[v]
    for key, cid in CONNECT_ALIASES.items():
        if key in v:
            return cid
    return ""


def _winget_command(a):
    """يبني أمر winget من الوسائط (بدون تنفيذ)."""
    a = a or {}
    act = str(a.get("action") or "").strip().lower()
    name = str(a.get("name") or "").strip()
    wid = str(a.get("id") or "").strip()
    target = ""
    if wid:
        target = "--id " + _ps_quote(wid) + " -e"
    elif name:
        target = "--name " + _ps_quote(name) + " -e"
    common = "--accept-package-agreements --accept-source-agreements"
    if act in ("install", "add"):
        return "winget install %s %s" % (target, common)
    if act in ("update", "upgrade"):
        if target:
            return "winget upgrade %s %s" % (target, common)
        return "winget upgrade --all %s --silent" % common
    if act in ("uninstall", "remove"):
        return "winget uninstall %s %s" % (target, common)
    if act in ("list_upgrades", "upgrades", "outdated"):
        return "winget upgrade --include-unknown --accept-source-agreements"
    if act == "list":
        return "winget list"
    if act == "search":
        q = name or wid
        return "winget search %s --source winget --accept-source-agreements" % _ps_quote(q)
    return "winget " + act


def _winget(a, emit=None):
    act = str((a or {}).get("action") or "").strip().lower()
    if act not in ("install", "add", "update", "upgrade", "uninstall", "remove",
                   "list_upgrades", "upgrades", "outdated", "list", "search"):
        return "إجراء winget غير معروف. المتاح: install أو update أو uninstall أو list_upgrades أو list أو search."
    name = str((a or {}).get("name") or "").strip()
    wid = str((a or {}).get("id") or "").strip()
    if act in ("install", "add", "uninstall", "remove") and not name and not wid:
        return "اكتب اسم البرنامج أو معرّفه."
    if act == "search" and not name and not wid:
        return "اكتب كلمة للبحث في winget."
    inner = _winget_command(a)
    cmd = ("if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { 'WINGET_MISSING' } "
           "else { " + inner + " 2>&1 | Out-String }")
    timeout = 600 if act in ("install", "add", "update", "upgrade", "uninstall", "remove") else 120
    out = _run_ps(cmd, timeout=timeout, emit=emit)
    if out.strip() == "WINGET_MISSING" or "WINGET_MISSING" in out:
        return "ما لقيت winget على الجهاز. winget يجي مع تطبيق «مثبّت التطبيقات» (App Installer) في ويندوز 10/11."
    headers = {
        "install": "نتيجة التثبيت عبر winget:", "add": "نتيجة التثبيت عبر winget:",
        "update": "نتيجة التحديث عبر winget:", "upgrade": "نتيجة التحديث عبر winget:",
        "uninstall": "نتيجة الحذف عبر winget:", "remove": "نتيجة الحذف عبر winget:",
        "list_upgrades": "التحديثات المتوفرة:", "upgrades": "التحديثات المتوفرة:",
        "outdated": "التحديثات المتوفرة:", "list": "البرامج المثبتة:",
        "search": "نتائج البحث في winget:",
    }
    return headers.get(act, "نتيجة winget:") + "\n" + out[:4000]


def _close_app_ps(name, force=False):
    """أمر PowerShell يغلق نوافذ عملية بالاسم (CloseMainWindow أولًا ثم Kill عند force)."""
    ps = (
        "$n=%s;"
        "$p=Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 -and "
        "($_.ProcessName -ieq $n -or $_.ProcessName -like ('*'+$n+'*') -or $_.MainWindowTitle -like ('*'+$n+'*')) };"
        "if (-not $p) { 'NOT_FOUND' } else {"
        "$c=@($p).Count;"
        "$p | ForEach-Object { try { [void]$_.CloseMainWindow() } catch {} };"
        "Start-Sleep -Milliseconds 900;"
        "$still=@($p | Where-Object { -not $_.HasExited });"
        "if ($still.Count -gt 0 -and %s) { $still | ForEach-Object { try { $_.Kill() } catch {} } };"
        "'CLOSED:'+$c }"
    ) % (_ps_quote(name), "1" if force else "0")
    return ps


def _emit_connect_card(cid, reason, emit):
    if not emit:
        return
    try:
        from app import connectors
        cat = connectors.catalog(load_config())
        entry = next((c for c in cat if c.get("id") == cid), None)
        if entry:
            emit({"type": "connect_suggest", "connector": cid, "name": entry["name"],
                  "letter": entry["letter"], "color": entry["color"],
                  "description": entry["description"], "fields": entry.get("fields") or [],
                  "tools": entry.get("tools") or [], "reason": str(reason or "")[:200]})
    except Exception:
        pass


def _day_brief(ctx=None):
    """يجمع تقويم Google والبريد غير المقروء من Gmail إذا كانا مربوطين."""
    from app import connectors
    cfg = load_config()
    conns = cfg.get("connectors") or {}
    has_g = bool((conns.get("gmail") or {}).get("token"))
    has_c = bool((conns.get("google_calendar") or {}).get("token"))
    emit = (ctx or {}).get("emit")
    if not has_g and not has_c:
        _emit_connect_card("google_calendar", "عشان ألخص مواعيدك ويومك", emit)
        return "ما فيه بريد Gmail ولا تقويم Google مربوط. اربط Gmail أو Google Calendar من قسم «الربط» (أو من بطاقة الربط في المحادثة) وألخّص لك يومك."
    parts = []
    if has_c:
        try:
            parts.append("[مواعيد التقويم]\n" + str(connectors.execute("gcal_list_events", {"max_results": 10})))
        except Exception as e:
            parts.append("[مواعيد التقويم] تعذّر قراءة التقويم: " + str(e)[:160])
    else:
        parts.append("[مواعيد التقويم] Google Calendar غير مربوط.")
    if has_g:
        try:
            parts.append("[البريد غير المقروء]\n" + str(connectors.execute(
                "gmail_list_messages", {"query": "is:unread newer_than:1d", "max_results": 8})))
        except Exception as e:
            parts.append("[البريد غير المقروء] تعذّر قراءة البريد: " + str(e)[:160])
    else:
        parts.append("[البريد غير المقروء] Gmail غير مربوط.")
    return "\n\n".join(parts)


def _skill_store(ctx):
    ctx = ctx or {}
    engine = ctx.get("engine")
    if engine is not None and getattr(engine, "skills", None) is not None:
        return engine.skills
    store = ctx.get("skills")
    if store is not None:
        return store
    from app import skills as skills_mod
    return skills_mod.SkillsStore()


def _skill_tool(name, a, ctx):
    a = a or {}
    try:
        store = _skill_store(ctx)
    except Exception as e:
        return "تعذّر الوصول لمخزن المهارات: " + str(e)
    if name == "save_skill":
        skill, created = store.save_skill(
            a.get("name") or "",
            a.get("trigger") or a.get("when") or "",
            a.get("steps") or [],
            a.get("schedule") or "",
            a.get("enabled", True) is not False,
        )
        if not skill:
            return "اكتب اسم المهارة ووصف متى تُستخدم."
        n_steps = len(skill.get("steps") or [])
        head = "حفظت مهارة «%s»" % skill["name"] if created else "حدّثت مهارة «%s»" % skill["name"]
        return "%s — %d خطوة%s%s." % (
            head, n_steps,
            (" — جدولة: " + skill["schedule"]) if skill.get("schedule") else "",
            "" if skill.get("enabled", True) else " (موقوفة)",
        )
    if name == "list_skills":
        q = str(a.get("query") or "").strip().lower()
        skills = store.list()
        if q:
            skills = [s for s in skills if q in (s.get("name") or "").lower() or q in (s.get("trigger") or "").lower()]
        if not skills:
            return "ما فيه مهارات محفوظة بعد. علّمني: «علّمك مهارة: ...» أو احفظ مهمة كمهارة."
        lines = []
        for s in skills:
            state = "مفعّلة" if s.get("enabled") else "موقوفة"
            lines.append("- %s (%s) — %s%s" % (
                s.get("name"), state, s.get("trigger") or "",
                (" — جدولة: " + s.get("schedule")) if s.get("schedule") else ""))
            for i, st in enumerate(s.get("steps") or [], 1):
                if st.get("type") == "tool":
                    lines.append("   %d) أداة: %s" % (i, st.get("name")))
                else:
                    lines.append("   %d) نص: %s" % (i, str(st.get("prompt") or "")[:100]))
        return "\n".join(lines)
    if name == "run_skill":
        target = a.get("name") or a.get("id") or ""
        engine = (ctx or {}).get("engine")
        if engine is not None and hasattr(engine, "execute_skill_run"):
            return engine.execute_skill_run(target, ctx)
        skill = store.get(target)
        if not skill:
            return "ما لقيت مهارة باسم: " + str(target)
        return "تشغيل المهارة متاح من المحادثة فقط."
    if name == "delete_skill":
        target = a.get("name") or a.get("id") or ""
        skill = store.get(target)
        if not skill:
            return "ما لقيت مهارة باسم: " + str(target)
        ok = store.delete(skill.get("id"))
        return ("حذفت مهارة «%s»." % skill.get("name")) if ok else ("ما قدرت أحذف مهارة «%s»." % skill.get("name"))
    return "أداة مهارات غير معروفة."


def execute(name, a, ctx=None):
    """تنفيذ أداة بعد الموافقة. ctx يحمل memory_store وengine اختياريين."""
    ctx = ctx or {}
    a = a or {}
    try:
        if name == "web_search":
            from app import websearch
            try:
                return websearch.search(str(a.get("query") or ""), a.get("max_sources") or 3)
            except websearch.SearchError as e:
                return str(e)
            except Exception as e:
                return "ما قدرت أبحث الآن. تأكد من الاتصال وجرّب مرة ثانية. (%s)" % str(e)[:80]
        if name == "read_project_files":
            store = ctx.get("projects")
            if store is None:
                store = projects_mod.ProjectsStore()
            ref = str(a.get("project") or a.get("name") or "").strip()
            if not store.list():
                root = str(load_config().get("projects_dir") or "").strip()
                if root:
                    try:
                        store.set_root(root)
                        store.scan()
                    except Exception:
                        pass
            return projects_mod.read_project_files(store, ref, a.get("query") or "", a.get("file") or "")
        if name == "build_project":
            store = ctx.get("projects")
            if store is None:
                store = projects_mod.ProjectsStore()
            pname = str(a.get("name") or "").strip()
            if not pname:
                return "اكتب اسم المشروع أولًا."
            desc = str(a.get("description") or a.get("about") or "").strip()
            kind = str(a.get("kind") or "vanilla").strip()
            cfg = load_config()
            base = str(cfg.get("projects_dir") or "").strip() or None
            plan = projects_mod.prepare_scaffold(store, pname, kind, desc, base_dir=base)
            folder = plan["folder"]
            try:
                os.makedirs(folder, exist_ok=True)
            except Exception as e:
                return "ما قدرت أنشئ مجلد المشروع: " + str(e)
            files = plan["files"]
            engine = ctx.get("engine")
            if engine is not None and hasattr(engine, "pending"):
                queued = []
                for rel, content in files.items():
                    fpath = os.path.join(folder, rel)
                    cid = "call_" + uuid.uuid4().hex[:10]
                    fargs = {"path": fpath, "content": content}
                    item = {"id": cid, "name": "write_file", "args": fargs,
                            "preview": preview("write_file", fargs), "desc": tool_desc("write_file"),
                            "destructive": True, "quick": False}
                    engine.pending[cid] = item
                    engine.pending_order.append(cid)
                    queued.append({"id": cid, "name": "write_file", "args": fargs})
                if queued and hasattr(engine, "history"):
                    engine.history.append({"role": "assistant", "text": "", "calls": queued})
                store.register_plan(folder, plan["name"], kind, desc, list(files.keys()))
                names = "، ".join(files.keys())
                return ("جهّزت مشروع «%s» في %s — %d ملفات بانتظار موافقتك على الكتابة (%s)."
                        % (plan["name"], folder, len(files), names))
            written = []
            for rel, content in files.items():
                fpath = os.path.join(folder, rel)
                try:
                    with open(fpath, "w", encoding="utf-8") as f:
                        f.write(content)
                    written.append(rel)
                except Exception:
                    pass
            store.register_plan(folder, plan["name"], kind, desc, written or list(files.keys()))
            return ("أنشأت مشروع «%s» في %s (%d ملفات: %s)."
                    % (plan["name"], folder, len(written), "، ".join(written)))
        if name == "run_command":
            return _run_ps(str(a.get("command", "")), a.get("cwd"), emit=ctx.get("emit"), structured=True)
        if name == "list_dir":
            path = a.get("path") or USER_HOME
            try:
                items = os.listdir(path)
                return "\n".join(items[:200]) or "(المجلد فارغ)"
            except Exception as e:
                return "ما قدرت أقرأ المجلد: " + str(e)
        if name == "read_file":
            return _read_file(a.get("path", ""))
        if name == "write_file":
            p = str(a.get("path", "")).strip()
            if not p:
                return "ما حددت مسار الملف."
            try:
                os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(str(a.get("content", "")))
                return "تمت كتابة الملف: " + p
            except Exception as e:
                return "ما قدرت أكتب الملف: " + str(e)
        if name == "search_files":
            return _search_files(a.get("query", ""), a.get("folder"))
        if name == "move_mouse":
            if not ctx.get("allow_mouse", True):
                return "التحكم بالمؤشر مقفل من الإعدادات."
            return desktop.move_cursor(a.get("x", 0), a.get("y", 0))
        if name == "mouse_click":
            if not ctx.get("allow_mouse", True):
                return "التحكم بالمؤشر مقفل من الإعدادات."
            return desktop.click(a.get("button") or "left", bool(a.get("double")))
        if name == "type_text":
            return desktop.type_text(a.get("text", ""))
        if name == "press_key":
            return desktop.press_key(a.get("key", ""))
        if name == "screenshot":
            path, err = desktop.screenshot()
            if err:
                return err
            return "حفظت لقطة الشاشة: " + path
        if name == "read_screen":
            engine = ctx.get("engine")
            if engine is None:
                return "ما قدرت أقرأ الشاشة الآن."
            return engine.read_screen(a.get("question") or "وش ظاهر في الشاشة؟ وهل فيه خطأ؟ اشرحه ببساطة.")
        if name == "draw_overlay":
            marks = a.get("marks")
            if isinstance(marks, str):
                try:
                    marks = json.loads(marks)
                except Exception:
                    return "صيغة العلامات غلط. اكتبها JSON مثل [{\"type\":\"circle\",\"x\":100,\"y\":100,\"w\":80,\"h\":40}]"
            return desktop.draw_overlay(marks, float(a.get("duration") or 7))
        if name == "open_url":
            return desktop.open_url(str(a.get("url", "")))
        if name == "open_app":
            return desktop.open_app(str(a.get("name", "")))
        if name == "clipboard":
            return _clipboard(a.get("action") or "read", a.get("text", ""))
        if name == "pdf":
            act = (a.get("action") or "").lower()
            if act == "extract":
                return pdf_tools.extract_text(a.get("path", ""), a.get("pages"))
            if act == "split":
                return pdf_tools.split_pdf(a.get("path", ""), a.get("pages") or "", a.get("out"))
            if act == "merge":
                return pdf_tools.merge_pdfs(a.get("paths") or [], a.get("out"))
            return "عملية PDF غير معروفة."
        if name == "organize_downloads":
            return _organize_downloads()
        if name == "session_summary":
            return _session_summary(a.get("minutes") or 60)
        if name == "system_status":
            return monitor.status_text()
        if name == "browser":
            act = (a.get("action") or "").lower()
            b = browser_mod.BROWSER
            if act == "open":
                return b.open(str(a.get("url", "")))
            if act == "text":
                b.ensure()
                return b.text()
            if act == "click":
                b.ensure()
                return b.click(a.get("target") or "")
            if act == "type":
                b.ensure()
                return b.type_text(a.get("target"), a.get("value") or "")
            if act == "enter":
                b.ensure()
                return b.press_enter()
            if act == "back":
                b.ensure()
                return b.back()
            if act == "screenshot":
                b.ensure()
                return "حفظت صورة الصفحة: " + b.screenshot()
            if act == "close":
                return b.close()
            return "إجراء متصفح غير معروف."
        if name == "remember_fact":
            mem = ctx.get("memory")
            if mem is None:
                return "الذاكرة غير متاحة الآن."
            item = mem.add_fact(a.get("text", ""), "assistant")
            return "حفظت في الذاكرة: " + ((item or {}).get("text") or a.get("text", ""))
        if name == "search_memory":
            mem = ctx.get("memory")
            if mem is None:
                return "الذاكرة غير متاحة الآن."
            items = mem.search(a.get("query", ""))
            return "\n".join("- " + f["text"] for f in items) if items else "ما لقيت شي في الذاكرة عن هذا."
        if name == "local_model":
            from app import local_models
            act = (a.get("action") or "status").lower()
            if act == "status":
                d = local_models.detect()
                lines = []
                lines.append("Ollama: " + ("شغّال" if d["ollama"]["running"] else ("مثبّت لكن مو شغّال" if d["ollama"]["installed"] else "غير مثبّت")))
                if d["ollama"]["models"]:
                    lines.append("نماذج Ollama: " + "، ".join(d["ollama"]["models"]))
                lines.append("LM Studio: " + ("شغّال" if d["lmstudio"]["running"] else "غير شغّال"))
                if d["lmstudio"]["models"]:
                    lines.append("نماذج LM Studio: " + "، ".join(d["lmstudio"]["models"]))
                return "\n".join(lines)
            if act == "advice":
                return local_models.advice()["advice"]
            if act == "download":
                choice = (a.get("choice") or "light").lower()
                emit = ctx.get("emit") or (lambda m: None)
                local_models.download_async(choice, lambda msg: emit({"type": "local_progress", "text": msg}))
                return "ابدأت تنزيل النموذج المحلي (%s). بيوصلك التقدّم في الواجهة." % choice
            return "إجراء غير معروف للنماذج المحلية."
        if name == "run_macro":
            macro_name = str(a.get("name") or "").strip()
            cfg = load_config()
            for m in cfg.get("macros") or []:
                if isinstance(m, dict) and str(m.get("name") or "").strip() == macro_name:
                    return "قالب الأمر «%s»: %s" % (macro_name, m.get("prompt") or "")
            return "ما لقيت قالب أمر باسم: " + macro_name
        if name == "draw_art":
            from app import drawing
            return drawing.run(a, ctx)
        if name == "suggest_connect":
            from app import connectors
            raw = a.get("connector") or a.get("app") or ""
            cid = _resolve_connector_id(raw)
            cfg_live = load_config()
            cat = connectors.catalog(cfg_live)
            entry = next((c for c in cat if c.get("id") == cid), None)
            if not entry:
                avail = "، ".join("%s (%s)" % (c["name"], c["id"]) for c in cat)
                return "تطبيق غير معروف. المتاح: " + avail
            if entry.get("connected"):
                return "%s مربوط أصلًا، وأدواته متاحة." % entry["name"]
            emit = ctx.get("emit")
            if emit:
                emit({"type": "connect_suggest", "connector": cid, "name": entry["name"],
                      "letter": entry["letter"], "color": entry["color"],
                      "description": entry["description"], "fields": entry.get("fields") or [],
                      "tools": entry.get("tools") or [], "reason": str(a.get("reason") or "")[:200]})
            return "عرضت بطاقة ربط %s في المحادثة." % entry["name"]
        if name == "winget":
            return _winget(a, emit=ctx.get("emit"))
        if name == "close_app":
            nm = str(a.get("name") or "").strip()
            if not nm:
                return "اكتب اسم البرنامج اللي تبغى تقفله."
            out = _run_ps(_close_app_ps(nm, bool(a.get("force"))), timeout=60, emit=ctx.get("emit"))
            if "NOT_FOUND" in out:
                return "ما لقيت برنامج مفتوح اسمه: " + nm
            if "CLOSED:" in out:
                tail = out.split("CLOSED:")[-1].strip().split()
                cnt = tail[0] if tail else "1"
                try:
                    n_int = int(cnt)
                except Exception:
                    n_int = 1
                extra = " (لو ما قفل من أول مرة جرّب بالقوة)" if not a.get("force") else ""
                return "أغلقت %d نافذة لـ%s.%s" % (n_int, nm, extra)
            return "نتيجة إغلاق %s:\n%s" % (nm, out[:800])
        if name == "day_brief":
            return _day_brief(ctx)
        if name in ("save_skill", "list_skills", "run_skill", "delete_skill"):
            return _skill_tool(name, a, ctx)
        try:
            from app import connectors
            if connectors.is_tool(name):
                return connectors.execute(name, a, ctx)
        except Exception:
            pass
        return "أداة غير معروفة: " + name
    except Exception as e:
        return "تعذّر تنفيذ الأمر: " + str(e)
