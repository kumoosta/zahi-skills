#!/usr/bin/env python3
"""من كتاب لمهارة · استخراج النص العربي وتقسيمه لفصول · زاهي ستوديو

  python3 extract.py <ملف pdf|docx|epub|txt|md|html> [--out book-work] [--ocr]

يطلع:
  book-work/full.md            النص كامل بعد التنظيف
  book-work/chapters/NN-*.md   فصل لكل ملف
  book-work/report.json        إحصائيات + تنبيهات (صفحات بدون نص، نص معكوس، أشكال عرض…)

يعالج مشاكل PDF العربي الشائعة:
  - حروف بأشكال العرض (ﻻ ﺍﻟ…) → تتحول للحروف الأصلية (NFKC)
  - أسطر مقلوبة (ترتيب بصري) → تنعكس إذا كانت أغلبها مقلوبة
  - تطويل ـ ومسافات زايدة
  - PDF مصوّر بدون نص → يقترح --ocr (tesseract ara إذا موجود)
"""
import argparse, json, re, shutil, subprocess, sys, unicodedata, zipfile
from pathlib import Path

AR = re.compile(r"[؀-ۿ]")
PRES = re.compile(r"[ﭐ-﷿ﹰ-﻿]")
COMMON = ["الله", "على", "التي", "الذي", "هذا", "هذه", "إلى", "الى", "عن", "في", "من", "أن", "كان", "قال", "ذلك", "بين", "كل"]

def reverse_score(text):
    """كم كلمة شائعة تطلع مقلوبة مقابل الصحيحة"""
    ok = sum(text.count(f" {w} ") for w in COMMON)
    rev = sum(text.count(f" {w[::-1]} ") for w in COMMON if w[::-1] != w)
    return ok, rev

def clean(t):
    pres = len(PRES.findall(t))
    t = unicodedata.normalize("NFKC", t) if pres else t
    t = t.replace("ـ", "")                      # تطويل
    t = re.sub(r"[ \t ]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    ok, rev = reverse_score(" " + t + " ")
    flipped = False
    if rev > ok * 1.5 and rev > 5:
        t = "\n".join(l[::-1] for l in t.split("\n")); flipped = True
    return t.strip(), pres, flipped

BIDI = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
FREQ = set("""في من على إلى الى عن أن ان التي الذي هذا هذه ذلك كان لا ما هو هي أو او كل بين بعد قبل عند حين لكن إذا اذا ثم قد لم لن مع غير حتى كما أي أول الأول الأولى هنا هناك فقط أيضا أيضًا الذي يكون تكون يمكن عندما لأن لان العمل الوقت الناس""".split())

def ar_quality(t):
    toks = re.findall(r"[\u0600-\u06FF]+", t)
    if not toks: return 0.0
    good = sum(1 for x in toks if x in FREQ)
    bad = len(re.findall(r"األ|اإل|إال|\(cid:|\b[\u064B-\u0652]", t)) + sum(1 for x in toks if x[::-1] in FREQ and x not in FREQ)
    return (good - 2 * bad) / len(toks)

def unvisual(line):
    """سطر بترتيب بصري (مقلوب) → ترتيب منطقي، مع تصليح الحركات والأرقام"""
    r = line[::-1]
    r = re.sub(r"([\u064B-\u0652\u0670]+)([^\u064B-\u0652\u0670])", r"\2\1", r)
    r = re.sub(r"[0-9٠-٩A-Za-z][0-9٠-٩A-Za-z.,٫/:%-]*[0-9٠-٩A-Za-z]", lambda m: m.group()[::-1], r)
    return r.translate(str.maketrans("()[]{}<>", ")(][}{><"))

def fix_lam_alef(t):
    """إصلاح «لا» المفككة الشائعة في PDF المصدَّر من Word/LibreOffice: األول→الأول، إال→إلا، ال (منفردة)→لا"""
    t = re.sub(r"(?<![\u0600-\u06FF])ا([أإآ])ل", r"ال\1", t)
    t = re.sub(r"إال(?![\u0600-\u06FF])", "إلا", t)
    t = re.sub(r"(?<![\u0600-\u06FF])ال(?=\s)", "لا", t)
    t = re.sub(r"([\u0600-\u06FF])ا([أإآ]?)ل(?=[\u0600-\u06FF])", lambda m: m.group(0), t)
    t = re.sub(r"([\u0621-\u064A])\s([\u064B-\u0652])", r"\1\2", t)   # حركة منفصلة بمسافة
    return t

def pdf_candidates(p):
    c = {}
    try: c["pdftotext"] = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(p), "-"], capture_output=True, text=True, timeout=300).stdout
    except Exception: pass
    try:
        import pdfplumber
        with pdfplumber.open(p) as pdf: pl = "\f".join(pg.extract_text() or "" for pg in pdf.pages)
        c["pdfplumber"] = pl; c["pdfplumber-reversed"] = "\n".join(unvisual(l) for l in pl.split("\n"))
    except Exception: pass
    try:
        import pypdf; c["pypdf"] = "\f".join(pg.extract_text() or "" for pg in pypdf.PdfReader(str(p)).pages)
    except Exception: pass
    if "pdftotext" in c: c["pdftotext-fixed"] = fix_lam_alef(c["pdftotext"])
    return {k: BIDI.sub("", v) for k, v in c.items()}

def ocr_pdf(p):
    tmp = Path("/tmp/b2s_ocr"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    subprocess.run(["pdftoppm", "-r", "300", "-png", str(p), str(tmp / "p")], check=True)
    out = []
    for img in sorted(tmp.glob("p-*.png")):
        out.append(subprocess.run(["tesseract", str(img), "-", "-l", "ara+eng", "--psm", "4"], capture_output=True, text=True).stdout)
    return BIDI.sub("", "\f".join(out))

def from_pdf(p, ocr):
    cands = pdf_candidates(p)
    if ocr and shutil.which("tesseract") and shutil.which("pdftoppm"): cands["ocr"] = ocr_pdf(p)
    scores = {k: round(ar_quality(v), 3) for k, v in cands.items()}
    best = max(scores, key=scores.get) if scores else None
    text = cands.get(best, "")
    pages = text.split("\f"); empty = sum(1 for x in pages if len(x.strip()) < 20)
    pages = ["\n".join(l.strip() for l in pg.split("\n")) for pg in pages]
    return "\n\n".join(pages), {"pages": len(pages), "empty_pages": empty, "extractor": best, "extractor_scores": scores}

def from_pdf_old(p, ocr):
    pages, empty = [], 0
    try:
        out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(p), "-"], capture_output=True, text=True, timeout=300).stdout
        pages = out.split("\f")
    except Exception:
        import pdfplumber
        with pdfplumber.open(p) as pdf: pages = [pg.extract_text() or "" for pg in pdf.pages]
    empty = sum(1 for x in pages if len(x.strip()) < 20)
    if ocr and (empty > len(pages) * 0.5) and shutil.which("tesseract") and shutil.which("pdftoppm"):
        tmp = Path("/tmp/b2s_ocr"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        subprocess.run(["pdftoppm", "-r", "300", "-png", str(p), str(tmp / "p")], check=True)
        pages = []
        for img in sorted(tmp.glob("p-*.png")):
            r = subprocess.run(["tesseract", str(img), "-", "-l", "ara+eng"], capture_output=True, text=True); pages.append(r.stdout)
        empty = sum(1 for x in pages if len(x.strip()) < 20)
    # remove layout indentation (pdftotext -layout pads RTL lines)
    pages = ["\n".join(l.strip() for l in pg.split("\n")) for pg in pages]
    return "\n\n".join(pages), {"pages": len(pages), "empty_pages": empty}

def from_docx(p):
    from docx import Document
    d = Document(p); out = []
    for para in d.paragraphs:
        s = para.style.name.lower() if para.style is not None else ""
        txt = para.text.strip()
        if not txt: continue
        if s.startswith("heading 1") or s == "title": out.append("# " + txt)
        elif s.startswith("heading"): out.append("## " + txt)
        else: out.append(txt)
    return "\n\n".join(out), {}

def from_epub(p):
    from bs4 import BeautifulSoup
    out = []
    with zipfile.ZipFile(p) as z:
        names = [n for n in z.namelist() if n.endswith((".xhtml", ".html", ".htm"))]
        for n in sorted(names):
            soup = BeautifulSoup(z.read(n), "html.parser")
            for h in soup.find_all(["h1", "h2"]): h.insert_before("\n# " if h.name == "h1" else "\n## "); h.append("\n")
            out.append(soup.get_text("\n"))
    return "\n\n".join(out), {"files": len(names)}

def from_html(p):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(Path(p).read_text(encoding="utf-8", errors="ignore"), "html.parser")
    for h in soup.find_all(["h1", "h2"]): h.insert_before("\n# " if h.name == "h1" else "\n## ")
    return soup.get_text("\n"), {}

HEAD = re.compile(r"^(#{1,2} .+|(?:الفصل|الباب|المبحث|الجزء|القسم)\s+(?:ال)?[؀-ۿ0-9٠-٩]+.{0,60}|chapter\s+\d+.{0,60})$", re.I | re.M)

def split_chapters(t):
    hs = list(HEAD.finditer(t))
    if len(hs) < 2:  # fallback: fixed-size chunks of ~2500 words
        words = t.split(); size = 2500
        return [(f"جزء {i // size + 1}", " ".join(words[i:i + size])) for i in range(0, len(words), size)] or [("الكتاب", t)]
    out = []
    if hs[0].start() > 200: out.append(("مقدمة", t[:hs[0].start()]))
    for i, m in enumerate(hs):
        end = hs[i + 1].start() if i + 1 < len(hs) else len(t)
        out.append((m.group().lstrip("# ").strip(), t[m.end():end]))
    return [(h, b.strip()) for h, b in out if len(b.split()) > 30]

def slug(s, i):
    s = re.sub(r"[^\w؀-ۿ]+", "-", s).strip("-")[:40]
    return f"{i:02d}-{s or 'chapter'}"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("--out", default="book-work"); ap.add_argument("--ocr", action="store_true")
    a = ap.parse_args(); p = Path(a.src); ext = p.suffix.lower()
    if ext == ".pdf": raw, meta = from_pdf(p, a.ocr)
    elif ext == ".docx": raw, meta = from_docx(p)
    elif ext == ".epub": raw, meta = from_epub(p)
    elif ext in (".html", ".htm"): raw, meta = from_html(p)
    elif ext in (".txt", ".md"): raw, meta = p.read_text(encoding="utf-8", errors="ignore"), {}
    else: sys.exit("الصيغ المدعومة: pdf, docx, epub, html, txt, md")
    text, pres, flipped = clean(raw)
    out = Path(a.out); (out / "chapters").mkdir(parents=True, exist_ok=True)
    for f in (out / "chapters").glob("*.md"): f.unlink()
    (out / "full.md").write_text(text, encoding="utf-8")
    chs = split_chapters(text)
    for i, (h, b) in enumerate(chs, 1):
        (out / "chapters" / f"{slug(h, i)}.md").write_text(f"# {h}\n\n{b}\n", encoding="utf-8")
    words = len(text.split()); ar_ratio = len(AR.findall(text)) / max(1, len(re.findall(r"\w", text)))
    warn = []
    if meta.get("empty_pages") and meta["empty_pages"] > meta.get("pages", 1) * 0.3:
        warn.append(f"{meta['empty_pages']} من {meta['pages']} صفحة بدون نص: غالبًا PDF مصوّر. أعد التشغيل مع --ocr" + ("" if shutil.which("tesseract") else " (يحتاج tesseract مع اللغة العربية)"))
    if pres: warn.append(f"صلّحت {pres} حرف بأشكال العرض (presentation forms)")
    if flipped: warn.append("النص كان مقلوب (ترتيب بصري) وعكسته. راجع عيّنة")
    if meta.get("extractor_scores") and max(meta["extractor_scores"].values()) < 0.08:
        warn.append("جودة النص العربي ضعيفة في كل طرق الاستخراج. جرّب --ocr، أو اطلب نسخة docx أو epub من الكتاب")
    if re.search(r"األ|إال", text): warn.append("فيه حروف «لا» مفككة (مثل األول بدل الأول): جرّب --ocr")
    if ar_ratio < 0.3 and words > 200: warn.append("نسبة العربي قليلة: الكتاب غالبًا مو عربي، أو الاستخراج فيه مشكلة")
    rep = {"source": str(p), "words": words, "chapters": len(chs), "arabic_ratio": round(ar_ratio, 2), **meta, "warnings": warn,
           "chapter_list": [{"file": f"{slug(h, i)}.md", "title": h, "words": len(b.split())} for i, (h, b) in enumerate(chs, 1)]}
    (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{words} كلمة · {len(chs)} فصل · عربي {round(ar_ratio * 100)}٪")
    for c in rep["chapter_list"]: print(f"  {c['file']}  ({c['words']} كلمة)")
    for w in warn: print("⚠️", w)

if __name__ == "__main__":
    main()
