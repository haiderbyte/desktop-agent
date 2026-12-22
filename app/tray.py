# -*- coding: utf-8 -*-
"""أيقونة شريط النظام (Tray): فتح، كتم الصوت، خروج.

تستخدم pystray مع Pillow (صور دزاي). إذا المكتبة غير متوفرة ترجع None بهدوء
والتطبيق يكمل عمله بدون أيقونة.
"""
import threading

from app.config import asset_path


def start_tray(open_cb, mute_cb, quit_cb, is_muted):
    """يشغّل أيقونة شريط النظام في خيط خلفي ويرجع كائن الأيقونة (أو None)."""
    try:
        import pystray
        from PIL import Image
    except Exception:
        return None
    try:
        img = Image.open(asset_path("icon_dazai.jpg")).convert("RGBA")
    except Exception:
        return None

    def _label_mute(item=None):
        try:
            return "تشغيل الصوت (Ctrl+Alt+M)" if is_muted() else "كتم الصوت (Ctrl+Alt+M)"
        except Exception:
            return "كتم الصوت"

    def _open(icon, item):
        try:
            open_cb()
        except Exception:
            pass

    def _mute(icon, item):
        try:
            mute_cb()
        except Exception:
            pass
        try:
            icon.update_menu()
        except Exception:
            pass

    def _quit(icon, item):
        try:
            quit_cb()
        except Exception:
            pass

    try:
        menu = pystray.Menu(
            pystray.MenuItem("فتح", _open, default=True),
            pystray.MenuItem(_label_mute, _mute),
            pystray.MenuItem("خروج", _quit),
        )
        icon = pystray.Icon("DazaiDesktop", img, "DazaiDesktop", menu)
        threading.Thread(target=icon.run, daemon=True).start()
        return icon
    except Exception:
        return None
