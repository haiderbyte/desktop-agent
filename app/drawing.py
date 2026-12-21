# -*- coding: utf-8 -*-
"""أداة «ارسم»: ترسم رسومات خطية بالفأرة داخل الرسام (Paint) أو أي نافذة رسم.

الرسومات تُبنى من خطوط (polylines) بإحداثيات طبيعية من 0 إلى 1 ثم تُحرك الفأرة
بخطوات ناعمة مع سحب زر الفأرة الأيسر. تظهر عصا المؤشر أثناء الرسم، ويتوقف الرسم
فورًا إذا تحرّك الماوس من المستخدم أو ضُغط اختصار Ctrl+Alt+S.
"""
import json
import math
import os
import time

from app import desktop

IS_WIN = os.name == "nt"

SUBJECTS_AR = {
    "dog": ("كلب", "كلبًا"),
    "cat": ("قطة", "قطة"),
    "rabbit": ("أرنب", "أرنبًا"),
    "lion": ("أسد", "أسدًا"),
    "house": ("بيت", "بيتًا"),
    "flower": ("زهرة", "زهرة"),
    "star": ("نجمة", "نجمة"),
    "tree": ("شجرة", "شجرة"),
    "car": ("سيارة", "سيارة"),
    "face": ("وجه", "وجهًا"),
}

ALIASES = {
    "كلب": "dog", "الكلب": "dog", "قطة": "cat", "قط": "cat", "القطة": "cat", "قطط": "cat",
    "أرنب": "rabbit", "ارنب": "rabbit", "الأرنب": "rabbit", "اسد": "lion", "أسد": "lion",
    "الأسد": "lion", "بيت": "house", "البيت": "house", "منزل": "house", "زهرة": "flower",
    "الزهرة": "flower", "وردة": "flower", "نجمة": "star", "النجمة": "star", "شجرة": "tree",
    "الشجرة": "tree", "سيارة": "car", "السيارة": "car", "وجه": "face", "الوجه": "face",
}


def _ellipse(cx, cy, rx, ry=None, n=18, a0=0.0, a1=2 * math.pi):
    ry = rx if ry is None else ry
    pts = []
    for i in range(n):
        a = a0 + (a1 - a0) * i / float(n - 1)
        pts.append([round(cx + rx * math.cos(a), 4), round(cy + ry * math.sin(a), 4)])
    return pts


def _line(x1, y1, x2, y2):
    return [[x1, y1], [x2, y2]]


def _poly(*pts):
    return [[p[0], p[1]] for p in pts]


def _build_shapes():
    shapes = {}

    shapes["face"] = [
        _ellipse(0.5, 0.5, 0.31, 0.37, 22),
        _ellipse(0.39, 0.42, 0.035, 0.05, 10),
        _ellipse(0.61, 0.42, 0.035, 0.05, 10),
        _line(0.5, 0.5, 0.47, 0.6),
        [[0.47, 0.6], [0.5, 0.63], [0.53, 0.6]],
        _ellipse(0.5, 0.72, 0.12, 0.075, 12, 0.15 * math.pi, 0.85 * math.pi),
        [[0.33, 0.28], [0.37, 0.15], [0.45, 0.22], [0.5, 0.12], [0.55, 0.22], [0.63, 0.15], [0.67, 0.28]],
    ]

    shapes["dog"] = [
        _ellipse(0.5, 0.62, 0.27, 0.16, 18),
        _ellipse(0.72, 0.4, 0.15, 0.14, 18),
        _poly([0.62, 0.29], [0.58, 0.12], [0.69, 0.22]),
        _poly([0.8, 0.27], [0.86, 0.12], [0.75, 0.21]),
        _ellipse(0.7, 0.38, 0.022, 0.028, 8),
        _ellipse(0.84, 0.44, 0.045, 0.035, 10),
        _ellipse(0.78, 0.5, 0.075, 0.045, 10, 0.1 * math.pi, 0.9 * math.pi),
        _line(0.34, 0.75, 0.34, 0.9), _line(0.24, 0.9, 0.4, 0.9),
        _line(0.48, 0.77, 0.48, 0.9), _line(0.4, 0.9, 0.56, 0.9),
        _line(0.62, 0.76, 0.62, 0.88), _line(0.55, 0.88, 0.69, 0.88),
        [[0.24, 0.58], [0.14, 0.5], [0.1, 0.36], [0.16, 0.3]],
    ]

    shapes["cat"] = [
        _ellipse(0.5, 0.38, 0.17, 0.15, 18),
        _poly([0.37, 0.3], [0.33, 0.12], [0.46, 0.24]),
        _poly([0.63, 0.3], [0.67, 0.12], [0.54, 0.24]),
        _ellipse(0.43, 0.36, 0.026, 0.033, 8),
        _ellipse(0.57, 0.36, 0.026, 0.033, 8),
        _ellipse(0.5, 0.45, 0.02, 0.014, 8),
        [[0.5, 0.47], [0.46, 0.5]], [[0.5, 0.47], [0.54, 0.5]],
        _line(0.4, 0.44, 0.26, 0.41), _line(0.4, 0.47, 0.27, 0.47),
        _line(0.6, 0.44, 0.74, 0.41), _line(0.6, 0.47, 0.73, 0.47),
        _ellipse(0.5, 0.68, 0.15, 0.17, 16),
        _line(0.42, 0.84, 0.42, 0.9), _line(0.58, 0.84, 0.58, 0.9),
        [[0.63, 0.74], [0.76, 0.78], [0.8, 0.64], [0.74, 0.52]],
    ]

    shapes["rabbit"] = [
        _ellipse(0.48, 0.45, 0.15, 0.13, 18),
        _ellipse(0.4, 0.2, 0.05, 0.16, 14),
        _ellipse(0.56, 0.18, 0.05, 0.16, 14),
        _ellipse(0.41, 0.43, 0.022, 0.028, 8),
        _ellipse(0.54, 0.43, 0.022, 0.028, 8),
        _ellipse(0.47, 0.5, 0.022, 0.016, 8),
        _ellipse(0.5, 0.72, 0.17, 0.18, 18),
        _ellipse(0.7, 0.8, 0.055, 0.055, 10),
        _ellipse(0.36, 0.88, 0.08, 0.04, 10),
        _ellipse(0.62, 0.88, 0.08, 0.04, 10),
    ]

    shapes["lion"] = [
        _ellipse(0.5, 0.42, 0.3, 0.28, 24),
        _ellipse(0.5, 0.42, 0.2, 0.19, 18),
        _ellipse(0.42, 0.39, 0.028, 0.033, 8),
        _ellipse(0.58, 0.39, 0.028, 0.033, 8),
        _poly([0.45, 0.48], [0.55, 0.48], [0.5, 0.53]),
        [[0.5, 0.53], [0.5, 0.57]],
        [[0.5, 0.57], [0.44, 0.59]], [[0.5, 0.57], [0.56, 0.59]],
        _ellipse(0.5, 0.78, 0.2, 0.12, 16),
        _line(0.38, 0.88, 0.38, 0.94), _line(0.62, 0.88, 0.62, 0.94),
    ]

    shapes["house"] = [
        _poly([0.22, 0.46], [0.22, 0.86], [0.78, 0.86], [0.78, 0.46], [0.22, 0.46]),
        _poly([0.16, 0.47], [0.5, 0.16], [0.84, 0.47]),
        _poly([0.43, 0.86], [0.43, 0.64], [0.57, 0.64], [0.57, 0.86]),
        _poly([0.62, 0.56], [0.62, 0.68], [0.74, 0.68], [0.74, 0.56], [0.62, 0.56]),
        _line(0.68, 0.56, 0.68, 0.68), _line(0.62, 0.62, 0.74, 0.62),
        _poly([0.68, 0.28], [0.68, 0.14], [0.76, 0.14], [0.76, 0.36]),
    ]

    petals = []
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        cx = 0.5 + 0.16 * math.cos(ang)
        cy = 0.34 + 0.16 * math.sin(ang)
        petals.append(_ellipse(cx, cy, 0.09, 0.12, 14))
    shapes["flower"] = petals + [
        _ellipse(0.5, 0.34, 0.07, 0.07, 12),
        [[0.5, 0.41], [0.5, 0.88]],
        [[0.5, 0.62], [0.36, 0.54], [0.32, 0.66], [0.5, 0.7]],
        [[0.5, 0.72], [0.64, 0.64], [0.68, 0.76], [0.5, 0.8]],
    ]

    star = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = 0.34 if i % 2 == 0 else 0.15
        star.append([round(0.5 + r * math.cos(ang), 4), round(0.5 + r * math.sin(ang), 4)])
    star.append(star[0])
    shapes["star"] = [star]

    shapes["tree"] = [
        _poly([0.44, 0.62], [0.44, 0.9], [0.56, 0.9], [0.56, 0.62]),
        _ellipse(0.5, 0.34, 0.22, 0.19, 18),
        _ellipse(0.34, 0.5, 0.17, 0.15, 16),
        _ellipse(0.66, 0.5, 0.17, 0.15, 16),
        _line(0.2, 0.92, 0.8, 0.92),
    ]

    shapes["car"] = [
        _poly([0.12, 0.62], [0.16, 0.5], [0.34, 0.5], [0.44, 0.3], [0.68, 0.3],
              [0.78, 0.5], [0.86, 0.52], [0.88, 0.62], [0.86, 0.72], [0.14, 0.72], [0.12, 0.62]),
        _poly([0.4, 0.48], [0.46, 0.34], [0.56, 0.34], [0.56, 0.48], [0.4, 0.48]),
        _poly([0.6, 0.48], [0.6, 0.34], [0.67, 0.34], [0.74, 0.48], [0.6, 0.48]),
        _ellipse(0.3, 0.74, 0.09, 0.09, 16),
        _ellipse(0.72, 0.74, 0.09, 0.09, 16),
        _line(0.2, 0.68, 0.2, 0.62),
    ]
    return shapes


SHAPES = _build_shapes()


def resolve_subject(name):
    n = str(name or "").strip().lower()
    if not n:
        return ""
    if n in SHAPES:
        return n
    if n in ALIASES:
        return ALIASES[n]
    for key, ar in SUBJECTS_AR.items():
        if n == ar[0] or n == ar[1]:
            return key
    return ""


def normalize_strokes(polylines):
    if isinstance(polylines, str):
        try:
            polylines = json.loads(polylines)
        except Exception:
            return None
    if not isinstance(polylines, list):
        return None
    out = []
    for stroke in polylines:
        if not isinstance(stroke, (list, tuple)):
            continue
        pts = []
        for p in stroke:
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                try:
                    pts.append((float(p[0]), float(p[1])))
                except Exception:
                    continue
        if len(pts) >= 2:
            out.append(pts[:400])
        if len(out) >= 60:
            break
    return out or None


def to_pixels(stroke, x0, y0, size, step_px=5.0):
    raw = [(x0 + px * size, y0 + py * size) for (px, py) in stroke]
    out = []
    for i in range(len(raw)):
        x1, y1 = raw[i]
        if i == 0:
            out.append((x1, y1))
            continue
        x0p, y0p = raw[i - 1]
        dist = math.hypot(x1 - x0p, y1 - y0p)
        steps = max(1, int(dist / step_px))
        for s in range(1, steps + 1):
            t = s / float(steps)
            out.append((x0p + (x1 - x0p) * t, y0p + (y1 - y0p) * t))
    return out


def preview(a):
    a = a if isinstance(a, dict) else {}
    subj = resolve_subject(a.get("subject"))
    if subj:
        return "سيرسم %s في الرسام" % SUBJECTS_AR[subj][1]
    strokes = normalize_strokes(a.get("polylines"))
    if strokes:
        return "سيرسم %d خطًا حرًا في الرسام" % len(strokes)
    return "سيرسم في الرسام"


def _stop_requested():
    if not IS_WIN:
        return True
    try:
        s_down = desktop.STATE.task_active is False
        u = desktop.user32
        ctrl = u.GetAsyncKeyState(0x11) & 0x8000
        alt = u.GetAsyncKeyState(0x12) & 0x8000
        s = u.GetAsyncKeyState(0x53) & 0x8000
        return bool(s_down or (ctrl and alt and s))
    except Exception:
        return True


def draw_strokes(strokes, x=None, y=None, size=None, emit=None):
    if not IS_WIN:
        return False, "الرسم بالفأرة متاح على ويندوز فقط."
    try:
        u = desktop.user32
        if u is None:
            return False, "التحكم بالفأرة غير متاح."
        vx, vy, vw, vh = desktop.screen_bounds()
        size = float(size or min(vw, vh) * 0.45)
        size = max(120.0, min(size, min(vw, vh) * 0.75))
        if x is None:
            x = vx + (vw - size) / 2.0
        if y is None:
            y = vy + (vh - size) / 2.0
        x = max(float(vx), min(float(x), float(vx + vw - size)))
        y = max(float(vy), min(float(y), float(vy + vh - size)))

        def emit_notice(text):
            if emit:
                try:
                    emit({"type": "notice", "text": text})
                except Exception:
                    pass

        desktop.STATE.begin_task(lambda reason: emit_notice(reason))
        points = 0
        stopped = False
        try:
            for stroke in strokes:
                pts = to_pixels(stroke, x, y, size)
                if len(pts) < 2:
                    continue
                if _stop_requested():
                    stopped = True
                    break
                px, py = pts[0]
                u.SetCursorPos(int(px), int(py))
                desktop.STATE.set_expected(int(px), int(py))
                desktop.OVERLAY.wand(px, py)
                time.sleep(0.05)
                u.mouse_event(0x0002, 0, 0, 0, 0)
                try:
                    for i, (qx, qy) in enumerate(pts[1:], 1):
                        if _stop_requested():
                            stopped = True
                            break
                        u.SetCursorPos(int(qx), int(qy))
                        desktop.STATE.set_expected(int(qx), int(qy))
                        points += 1
                        if i % 14 == 0:
                            desktop.OVERLAY.wand(qx, qy)
                        time.sleep(0.006)
                finally:
                    u.mouse_event(0x0004, 0, 0, 0, 0)
                time.sleep(0.05)
                if stopped:
                    break
        finally:
            desktop.STATE.end_task()
            desktop.hide_wand()
        if stopped:
            return False, "توقف الرسم (تحرّك الماوس أو ضُغط Ctrl+Alt+S)."
        return True, points
    except Exception as e:
        try:
            desktop.STATE.end_task()
            desktop.hide_wand()
        except Exception:
            pass
        return False, "ما قدرت أرسم بالفأرة: " + str(e)[:160]


def run(a, ctx=None):
    ctx = ctx or {}
    a = a if isinstance(a, dict) else {}
    subject = resolve_subject(a.get("subject"))
    strokes = SHAPES.get(subject) if subject else None
    label = SUBJECTS_AR[subject][1] if subject else ""
    if not strokes:
        strokes = normalize_strokes(a.get("polylines"))
        label = ""
    if not strokes:
        avail = "، ".join(v[0] for v in SUBJECTS_AR.values())
        return "ما حددت رسمة. اختر موضوعًا (%s) أو أرسل polylines بإحداثيات 0..1." % avail
    ok, info = draw_strokes(strokes, a.get("x"), a.get("y"), a.get("size"), emit=ctx.get("emit"))
    if not ok:
        return info
    if label:
        result = "رسمت %s في الرسام (%d خطًا، %d نقطة)." % (label, len(strokes), int(info))
    else:
        result = "رسمت %d خطًا حرًا في الرسام (%d نقطة)." % (len(strokes), int(info))
    verify = a.get("verify")
    if verify is None:
        verify = bool(ctx.get("engine"))
    engine = ctx.get("engine")
    if verify and engine is not None:
        try:
            desc = engine.read_screen("انظر إلى الشاشة: هل تظهر رسمة جديدة في نافذة الرسم؟ صفها بجملة قصيرة، وإن لم تظهر فقل ذلك.")
            if desc:
                result += "\nفحص الشاشة: " + str(desc)[:600]
        except Exception:
            pass
    return result
