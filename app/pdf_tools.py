# -*- coding: utf-8 -*-
"""أدوات PDF: تقسيم، دمج، واستخراج نص."""
import os

try:
    from pypdf import PdfReader, PdfWriter
except Exception:
    PdfReader = None
    PdfWriter = None


def _need():
    if PdfReader is None:
        raise RuntimeError("أداة PDF غير متوفرة في هذا الإصدار.")


def parse_pages(spec, total):
    spec = (spec or "").strip()
    if not spec or spec.lower() in ("all", "الكل", "كل"):
        return list(range(total))
    out = []
    for part in spec.replace("،", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            try:
                start = int(a) if a.strip() else 1
                end = int(b) if b.strip() else total
            except ValueError:
                continue
            start = max(1, start)
            end = min(total, end)
            out.extend(range(start - 1, end))
        else:
            try:
                n = int(part)
            except ValueError:
                continue
            if 1 <= n <= total:
                out.append(n - 1)
    return out or list(range(total))


def extract_text(path, pages=None):
    _need()
    reader = PdfReader(path)
    total = len(reader.pages)
    idx = parse_pages(pages, total) if pages else list(range(total))
    parts = []
    for i in idx:
        try:
            parts.append("--- صفحة %d ---\n%s" % (i + 1, reader.pages[i].extract_text() or ""))
        except Exception:
            parts.append("--- صفحة %d ---\n(ما قدرت أقرأ الصفحة)" % (i + 1))
    return "\n".join(parts).strip()[:14000] or "(الملف ما فيه نص مقروء)"


def split_pdf(path, pages, out_dir=None):
    _need()
    reader = PdfReader(path)
    total = len(reader.pages)
    idx = parse_pages(pages, total)
    writer = PdfWriter()
    for i in idx:
        writer.add_page(reader.pages[i])
    out_dir = out_dir or os.path.dirname(os.path.abspath(path))
    base, _ = os.path.splitext(os.path.basename(path))
    out = os.path.join(out_dir, "%s-مقتطع.pdf" % base)
    with open(out, "wb") as f:
        writer.write(f)
    return "تم التقسيم: حفظت %d صفحة في %s" % (len(idx), out)


def merge_pdfs(paths, out=None):
    _need()
    paths = [p for p in (paths or []) if p and os.path.exists(p)]
    if len(paths) < 2:
        raise RuntimeError("ارفع ملفين PDF على الأقل للدمج.")
    writer = PdfWriter()
    for p in paths:
        reader = PdfReader(p)
        for page in reader.pages:
            writer.add_page(page)
    if not out:
        out = os.path.join(os.path.dirname(os.path.abspath(paths[0])), "مدموج.pdf")
    with open(out, "wb") as f:
        writer.write(f)
    return "تم الدمج: %d ملف في %s" % (len(paths), out)
