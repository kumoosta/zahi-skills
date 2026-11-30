#!/usr/bin/env python3
"""
صانع الكاروسيل · تحويل slides.html إلى صور PNG + PDF + لوحة مراجعة.

الاستخدام:
    python3 scripts/render.py <slides.html> <مجلد_المخرجات>

- slides.html نسخة من assets/template.html بعد تعبئة DATA، ومعها مجلد fonts/ جنبها.
- يحتاج Chromium عبر Playwright. لو ما توفر يحاول يثبته، ولو فشل يطبع السبب ويطلع برمز 2.
"""
import os, sys, subprocess, pathlib


def ensure_playwright():
    try:
        from playwright.sync_api import sync_playwright  # noqa
        return True
    except ImportError:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], capture_output=True)
        if r.returncode != 0:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "playwright"], capture_output=True)
        return r.returncode == 0


def launch(p):
    # جرّب متصفح النظام أول، ثم Chromium حق Playwright، ثم ثبّته
    for exe in ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if os.path.exists(exe):
            return p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
    try:
        return p.chromium.launch(args=["--no-sandbox"])
    except Exception:
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True)
        return p.chromium.launch(args=["--no-sandbox"])


def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(1)
    src = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2]).resolve(); out.mkdir(parents=True, exist_ok=True)
    if not (src.parent / "fonts").is_dir():
        print("⚠️ مجلد fonts/ مو جنب الملف، الخط بيطلع افتراضي. انسخ assets/fonts جنب slides.html")
    if not ensure_playwright():
        print("NO_RENDERER: ما قدرت أثبّت Playwright. سلّم slides.html واشرح للمستخدم يفتحه في Chrome ويصوّر كل شريحة.")
        sys.exit(2)
    from playwright.sync_api import sync_playwright
    pngs = []
    with sync_playwright() as p:
        try:
            b = launch(p)
        except Exception as e:
            print("NO_RENDERER:", e); sys.exit(2)
        pg = b.new_page(viewport={"width": 1300, "height": 2100}, device_scale_factor=1)
        pg.goto(src.as_uri())
        pg.wait_for_function("document.body.dataset.ready==='1'")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(500)
        bad = pg.evaluate("""[...document.querySelectorAll('.slide')].map((s,i)=>{
            const b=s.querySelector('.body');return b.scrollHeight>b.clientHeight+2?i+1:0}).filter(Boolean)""")
        for i, el in enumerate(pg.query_selector_all(".slide"), 1):
            f = out / f"slide-{i:02d}.png"
            el.screenshot(path=str(f)); pngs.append(f)
        b.close()
    # PDF (لينكدإن يقبل الكاروسيل كملف PDF)
    from PIL import Image
    ims = [Image.open(f).convert("RGB") for f in pngs]
    ims[0].save(out / "carousel.pdf", save_all=True, append_images=ims[1:], resolution=144)
    # لوحة مراجعة مصغرة
    w, h = ims[0].size; tw = 270; th = int(h * tw / w); cols = min(5, len(ims)); rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 12, rows * th + (rows + 1) * 12), (40, 40, 40))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((tw, th)), (12 + (k % cols) * (tw + 12), 12 + (k // cols) * (th + 12)))
    sheet.save(out / "contact-sheet.png")
    print(f"OK {len(pngs)} slides {w}x{h} → {out}")
    if bad:
        print("⚠️ نص طالع عن حدود الشريحة في:", ", ".join(map(str, bad)), "← اختصر النص أو قسّم الشريحة")


if __name__ == "__main__":
    main()
