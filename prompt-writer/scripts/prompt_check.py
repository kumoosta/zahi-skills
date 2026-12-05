#!/usr/bin/env python3
"""فاحص البرومبت · كاتب البرومبت · زاهي ستوديو

  python3 prompt_check.py prompt.txt [--kind chat|image|video|build] [--png card.png --before old.txt]

يقيس وجود العناصر الأساسية حسب نوع الأداة، ويعلّم الكلمات المبهمة. مؤشر للمراجعة، مو حكم على جودة النتيجة.
"""
import argparse, html, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

CHECKS = {
    "chat": [
        ("المهمة", r"(اكتب|حلل|لخص|لخّص|ترجم|رتب|رتّب|صمم|صمّم|اقترح|قارن|حوّل|حول|استخرج|راجع|write|analy[sz]e|summari[sz]e|create|draft|list|compare|<المهمة>|<task>)"),
        ("السياق/الجمهور", r"(جمهور|عملاء|العميل|المستخدم|لمين|موجه ل|audience|for (a|an|the)|<السياق>|<context>|مشروع|متجر)"),
        ("شكل الناتج", r"(جدول|نقاط|قائمة|JSON|عناوين|فقرة|فقرات|كلمة|سطر|سطور|table|bullet|format|<شكل|<output)"),
        ("القيود", r"(لا |بدون|ممنوع|تجنب|لازم|يجب|حد|تحت \d|أقل من|must|avoid|don't|do not|<القيود>|<constraints>)"),
        ("اللهجة/الأسلوب", r"(لهجة|عامية|فصحى|نبرة|أسلوب|tone|style|voice)"),
    ],
    "image": [
        ("الموضوع", r"\b(of|a|an)\b|[a-z]{4,}"),
        ("الأسلوب", r"(photo|photograph|render|3d|illustration|watercolor|cinematic|flat|minimal|realistic)"),
        ("التكوين", r"(close-up|wide|top-down|overhead|rule of thirds|negative space|centered|portrait|composition)"),
        ("الإضاءة", r"(light|lighting|golden hour|studio|shadow|backlit|softbox)"),
        ("الألوان", r"(color|colour|palette|tones|amber|gold|warm|cool|pastel)"),
    ],
    "video": [
        ("اللقطة", r"(shot|wide|close-up|medium)"),
        ("الكاميرا", r"(dolly|pan|tilt|orbit|static|handheld|tracking|camera)"),
        ("الحركة", r"(walk|pour|turn|move|rise|open|spin|steam|reveal|slowly)"),
        ("المدة/المقاس", r"(second|sec|\d+s\b|9:16|16:9|1:1|vertical)"),
        ("الأسلوب", r"(cinematic|commercial|documentary|lighting|color)"),
    ],
    "build": [
        ("المشروع", r"(المشروع|موقع|تطبيق|منصة|app|website|platform)"),
        ("الصفحات", r"(صفحة|صفحات|شاشة|شاشات|page|screen)"),
        ("البيانات", r"(بيانات|جدول|حقول|حقل|data|table|fields)"),
        ("العربي/RTL", r"(rtl|RTL|عربي|العربية|arabic)"),
        ("خارج النطاق", r"(خارج النطاق|لا تسو|لاحقًا|لاحقا|out of scope|not now)"),
        ("معيار القبول", r"(تم إذا|معيار|اختبار|يقدر المستخدم|أقدر|acceptance|done when)"),
    ],
}
VAGUE = r"(حلو|احترافي|احترافية|ممتاز|أفضل|افضل|رهيب|جميل|مميز|إبداعي|ابداعي|عصري|بشكل جيد|professional|amazing|best|nice|beautiful|high quality)"

def check(text, kind):
    res = [(name, bool(re.search(rx, text, re.I))) for name, rx in CHECKS[kind]]
    vague = sorted(set(m.group() for m in re.finditer(VAGUE, text, re.I)))
    score = round(100 * sum(ok for _, ok in res) / len(res)) - 5 * len(vague)
    return max(0, min(100, score)), res, vague

def css():
    f = ROOT / "assets" / "fonts"
    return (f"@font-face{{font-family:Taj;src:url('{(f/'tajawal-arabic-800-normal.woff2').as_uri()}');font-weight:800}}"
            f"@font-face{{font-family:Plex;src:url('{(f/'ibm-plex-sans-arabic-arabic-400-normal.woff2').as_uri()}');font-weight:400}}"
            f"@font-face{{font-family:Plex;src:url('{(f/'ibm-plex-sans-arabic-arabic-700-normal.woff2').as_uri()}');font-weight:700}}"
            f"@font-face{{font-family:PlexL;src:url('{(f/'ibm-plex-sans-arabic-latin-400-normal.woff2').as_uri()}')}}")

def card(before, after, kind, out):
    sb, rb, vb = check(before, kind); sa, ra, va = check(after, kind)
    col = lambda s: "#ef4444" if s < 50 else ("#eab308" if s < 80 else "#22c55e")
    chips = "".join(f'<span class="{"ok" if ok else "no"}">{"✓" if ok else "✗"} {html.escape(n)}</span>' for n, ok in ra)
    page = f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{css()}
*{{box-sizing:border-box;margin:0}} body{{width:1080px;background:#0d0f14;color:#e5e7eb;font-family:Plex,PlexL;padding:56px}}
h1{{font-family:Taj;font-weight:800;font-size:58px;color:#fff}} h1 span{{color:#f5b301}}
.box{{background:#151922;border:2px solid #232a38;border-radius:24px;padding:24px 28px;margin-top:24px}}
.hd{{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}} .hd b{{font-family:Taj;font-weight:800;font-size:30px}}
.sc{{font-weight:700;font-size:44px}} .sc small{{font-size:22px;color:#6b7280}} pre{{white-space:pre-wrap;font-family:Plex,PlexL;font-size:22px;line-height:1.75;color:#d1d5db}}
.before pre{{font-size:30px;color:#9ca3af}} [dir=ltr]{{direction:ltr;text-align:left}}
.chips{{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}} .chips span{{padding:6px 14px;border-radius:999px;font-size:20px;font-weight:700}}
.ok{{background:#14301f;color:#4ade80}} .no{{background:#3a1515;color:#f87171}}
.foot{{text-align:center;color:#6b7280;font-size:20px;margin-top:22px}}</style></head><body>
<h1>كاتب <span>البرومبت</span></h1>
<div class="box before"><div class="hd"><b>طلبك</b><span class="sc" style="color:{col(sb)}">{(str(sb).translate(AR) if sb else 'صفر')}<small> / ١٠٠</small></span></div><pre>{html.escape(before.strip())}</pre></div>
<div class="box"><div class="hd"><b style="color:#22c55e">البرومبت</b><span class="sc" style="color:{col(sa)}">{str(sa).translate(AR)}<small> / ١٠٠</small></span></div>
<pre {'dir="ltr"' if not re.search(r"[؀-ۿ]", after[:80]) else ''}>{html.escape(after.strip())}</pre><div class="chips">{chips}</div></div>
<div class="foot">كاتب البرومبت · زاهي ستوديو</div></body></html>"""
    h = Path(out).with_suffix(".html"); h.write_text(page, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 400})
        pg.goto(h.resolve().as_uri()); pg.wait_for_timeout(400); pg.screenshot(path=str(out), full_page=True); b.close()
    h.unlink()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("prompt"); ap.add_argument("--kind", default="chat", choices=list(CHECKS))
    ap.add_argument("--png"); ap.add_argument("--before")
    a = ap.parse_args(); t = Path(a.prompt).read_text(encoding="utf-8")
    s, res, vague = check(t, a.kind)
    print(f"الدرجة: {s}/100 ({a.kind})")
    for n, ok in res: print(("✅ " if ok else "❌ ") + n)
    if vague: print("⚠️ كلمات مبهمة: " + "، ".join(vague) + " ← حطها بوصف محدد")
    if a.png:
        card(Path(a.before).read_text(encoding="utf-8") if a.before else "", t, a.kind, a.png); print(a.png)

if __name__ == "__main__":
    main()
