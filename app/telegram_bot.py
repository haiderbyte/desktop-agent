# -*- coding: utf-8 -*-
"""بوت تيليجرام: أوامر المستخدم من جواله، والموافقة على الأدوات بأزرار."""
import json
import threading
import time
import urllib.request


def _scrub(token, text):
    """لا نسرّب توكن البوت في رسائل الخطأ."""
    text = str(text or "")
    if token:
        text = text.replace(token, "***")
    return text


class TelegramBot:
    def __init__(self, engine, emit):
        self.engine = engine
        self.emit = emit
        self.thread = None
        self.stop_flag = threading.Event()
        self.offset = None

    def _cfg(self):
        from app.config import load_config
        return load_config()

    def _api(self, token, method, params=None, timeout=40):
        url = "https://api.telegram.org/bot%s/%s" % (token, method)
        data = json.dumps(params or {}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))

    def send(self, text):
        cfg = self._cfg()
        token = (cfg.get("telegram") or {}).get("token") or ""
        chat_id = (cfg.get("telegram") or {}).get("chat_id") or ""
        if not token or not chat_id:
            return False, "بوت تيليجرام غير مضبوط."
        return self._send_text(token, chat_id, text or "")

    def _send_text(self, token, chat_id, text, keyboard=None):
        text = (text or "").strip()
        if not text:
            return True, ""
        parts = [text[i:i + 3900] for i in range(0, len(text), 3900)] or [""]
        for i, part in enumerate(parts):
            payload = {"chat_id": chat_id, "text": part}
            if keyboard and i == len(parts) - 1:
                payload["reply_markup"] = {"inline_keyboard": keyboard}
            try:
                self._api(token, "sendMessage", payload, timeout=30)
            except Exception as e:
                return False, "ما قدرت أرسل لتيليجرام: " + _scrub(token, str(e))[:120]
        return True, ""

    def detect_chat_id(self, token):
        try:
            d = self._api(token, "getMe", {}, timeout=15)
            if not d.get("ok"):
                return None, "التوكن غلط أو البوت موقوف."
            updates = self._api(token, "getUpdates", {"timeout": 1, "limit": 10}, timeout=20)
            for u in reversed(updates.get("result") or []):
                msg = u.get("message") or u.get("edited_message") or (u.get("callback_query") or {}).get("message") or {}
                chat = msg.get("chat") or {}
                if chat.get("id"):
                    return str(chat["id"]), ""
            return None, "افتح البوت في تيليجرام وأرسل له أي رسالة، ثم اضغط «جلب المعرّف» مرة ثانية."
        except Exception:
            return None, "ما قدرت أتصل بتيليجرام. تأكد من الإنترنت ومن التوكن."

    def _start_thread(self):
        flag = threading.Event()
        self.stop_flag = flag
        self.thread = threading.Thread(target=self._loop, args=(flag,), daemon=True)
        self.thread.start()

    def start(self):
        if self.thread and self.thread.is_alive() and not self.stop_flag.is_set():
            return
        self._start_thread()

    def stop(self):
        try:
            self.stop_flag.set()
        except Exception:
            pass

    def restart(self):
        self.stop()
        self._start_thread()

    def _loop(self, stop_flag):
        while not stop_flag.is_set():
            cfg = self._cfg()
            tg = cfg.get("telegram") or {}
            token = (tg.get("token") or "").strip()
            chat_id = (tg.get("chat_id") or "").strip()
            if not (tg.get("enabled") and token and chat_id):
                time.sleep(3)
                continue
            try:
                # أول مرة بعد التشغيل: نتجاهل الرسائل القديمة المعلّقة حتى ما تنفّذ أوامر قديمة مرة ثانية
                if self.offset is None:
                    d0 = self._api(token, "getUpdates", {"timeout": 1, "limit": 100}, timeout=20)
                    ups = d0.get("result") or []
                    if ups:
                        self.offset = max(int(u.get("update_id", 0)) for u in ups) + 1
                    else:
                        self.offset = 0
                    continue
                params = {"timeout": 25, "limit": 20, "offset": self.offset}
                d = self._api(token, "getUpdates", params, timeout=40)
                for u in d.get("result") or []:
                    self.offset = u.get("update_id", 0) + 1
                    self._handle_update(token, chat_id, u)
            except Exception:
                time.sleep(5)

    def _handle_update(self, token, chat_id, u):
        if "callback_query" in u:
            cq = u["callback_query"]
            msg = cq.get("message") or {}
            from_chat = str((msg.get("chat") or {}).get("id") or "")
            if from_chat != chat_id:
                return
            try:
                self._api(token, "answerCallbackQuery", {"callback_query_id": cq.get("id")}, timeout=10)
            except Exception:
                pass
            data = cq.get("data") or ""
            with self.engine.lock:
                ids = list(self.engine.pending.keys())
            if not ids:
                self._send_text(token, chat_id, "ما فيه أمر معلّق.")
                return
            decisions = {cid: (data == "approve") for cid in ids}
            res = self.engine.resolve(decisions)
            self._send_result(token, chat_id, res)
            return
        msg = u.get("message") or u.get("edited_message") or {}
        if not msg:
            return
        from_chat = str((msg.get("chat") or {}).get("id") or "")
        if from_chat != chat_id:
            return
        text = msg.get("text")
        if not text:
            return
        if text.strip() in ("/start", "/help"):
            self._send_text(token, chat_id, "أرسل أمرك بالعربي وأنا أنفّذه على جهازك بعد موافقتك.")
            return
        self._send_text(token, chat_id, "أشوف طلبك...")
        res = self.engine.chat(text, source="telegram")
        self._send_result(token, chat_id, res)

    def _send_result(self, token, chat_id, res):
        reply = (res or {}).get("reply") or ""
        pending = (res or {}).get("pending") or []
        if reply:
            self._send_text(token, chat_id, reply)
        if pending:
            lines = ["أحتاج موافقتك على:"]
            for p in pending:
                lines.append("- " + (p.get("preview") or p.get("name") or "").replace("\n", " ")[:300])
            self._send_text(token, chat_id, "\n".join(lines), keyboard=[
                [{"text": "موافق", "callback_data": "approve"}],
                [{"text": "رفض", "callback_data": "reject"}],
            ])


def test_message(bot):
    return bot.send("تجربة من DazaiDesktop: البوت يشتغل.")
