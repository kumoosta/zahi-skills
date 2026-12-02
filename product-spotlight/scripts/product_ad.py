#!/usr/bin/env python3
"""
إعلان منتج من صورة (Product Spotlight) · زاهي ستوديو

  python3 product_ad.py cut    <photo> [out.png]                يشيل الخلفية (أول مرة ينزّل نموذج ~١٨٠MB)
  python3 product_ad.py fill   <photo> [out.png]                يرجّع أجزاء انمسحت داخل المنتج (زجاج شفاف) ويحفظ النتيجة
  python3 product_ad.py grid   <photo>                          شبكة إحداثيات على الصورة عشان تحدد أماكن المميزات
  python3 product_ad.py build  <ad.json> <work>                 يبني المشهد ويطبع التوقيت
  python3 product_ad.py stills <work> <t1> <t2> ...             لقطات + contact.png
  python3 product_ad.py render <work> <out.mp4> [--audio voice.wav] [--jobs 2]
  python3 product_ad.py all    <ad.json> <work> <out.mp4> [--audio voice.wav]
"""
import colorsys, json, math, os, shutil, subprocess, sys, pathlib, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}

THEMES = {
    "luxury": dict(bg1="#3b2a19", bg2="#0c0907", text="#f6ecd9", textSub="#c9b896", accent="#d9b25a", accentFg="#1a1208",
                   card="rgba(22,16,10,.93)", cardFg="#f6ecd9", cardSub="#c9b896", cardBorder="rgba(217,178,90,.55)",
                   podium="linear-gradient(#2c2117,#120d09)", podiumRim="#7a5f2c", shadow=.6, dust="rgba(240,205,130,A)",
                   ray="rgba(255,220,150,.10)", strike="#d94a3a", glow="rgba(217,178,90,.45)", patternStroke="rgba(255,255,255,.2)"),
    "fresh": dict(bg1="#fffaf3", bg2="#eadfce", text="#1d1a16", textSub="#6b6358", accent=None, accentFg="#ffffff",
                  card="#ffffff", cardFg="#1d1a16", cardSub="#7a7266", cardBorder="rgba(0,0,0,.06)",
                  podium="linear-gradient(#f3e9dc,#dccbb3)", podiumRim="#cdb898", shadow=.3, dust="rgba(255,255,255,A)",
                  ray="rgba(255,255,255,0)", strike="#e0453a", glow="rgba(0,0,0,.2)", patternStroke="rgba(0,0,0,.08)"),
    "bold": dict(bg1=None, bg2=None, text="#ffffff", textSub="rgba(255,255,255,.85)", accent="#ffd400", accentFg="#111111",
                 card="#ffffff", cardFg="#111111", cardSub="#555555", cardBorder="rgba(0,0,0,0)",
                 podium="rgba(0,0,0,.18)", podiumRim="rgba(255,255,255,.25)", shadow=.45, dust="rgba(255,255,255,A)",
                 ray="rgba(255,255,255,0)", strike="#ff3b30", glow="rgba(0,0,0,.35)", patternStroke="rgba(255,255,255,.32)"),
}
AR = "٠١٢٣٤٥٦٧٨٩"


def dg(s, on=True):
    return "".join(AR[int(c)] if on and c.isdigit() else c for c in str(s))


# ------------------------------------------------------------------ image tools
def has_alpha(path):
    from PIL import Image
    im = Image.open(path)
    if im.mode not in ("RGBA", "LA", "PA") and not (im.mode == "P" and "transparency" in im.info): return False
    a = im.convert("RGBA").getchannel("A")
    return a.getextrema()[0] < 250


def cut(path, out=None):
    """يشيل الخلفية. لو rembg ما اشتغل (بدون نت)، يجرب يشيل خلفية سادة من الأطراف."""
    from PIL import Image
    path = pathlib.Path(path)
    out = pathlib.Path(out) if out else path.with_name(path.stem + "_cut.png")
    im = Image.open(path).convert("RGB")
    try:
        try:
            import rembg  # noqa
        except ImportError:
            for extra in ([], ["--break-system-packages"]):
                if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "rembg", "onnxruntime"], capture_output=True).returncode == 0: break
        from rembg import remove, new_session
        res = remove(im, session=new_session("isnet-general-use"), post_process_mask=True)
        method = "rembg"
    except Exception as e:
        res = flood_cut(im); method = f"flood ({type(e).__name__})"
    bb = res.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if not bb: sys.exit("❌ ما لقيت منتج في الصورة")
    res.save(out)
    print(f"✂️ {out} · {method} · المنتج داخل {bb}")
    return out


def flood_cut(im, tol=28):
    """خلفية سادة: يعبّي من الأطراف بلون الزاوية ويخليه شفاف."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = im.size
    mask = Image.new("L", (w, h), 0)
    work = im.copy()
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1)]:
        ImageDraw.floodfill(work, xy, (255, 0, 255), thresh=tol)
    px = work.load(); m = mask.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] != (255, 0, 255): m[x, y] = 255
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    out = im.convert("RGBA"); out.putalpha(mask)
    return out


def fill_holes(im, close=None):
    """يرجّع الأجزاء اللي انمسحت داخل المنتج (زجاج شفاف، فراغات). يسد الشقوق الصغيرة، ويعبّي أي فراغ محاط بالمنتج."""
    from PIL import Image, ImageDraw, ImageFilter
    a = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    bb = a.getbbox()
    k = close or max(3, int(max(bb[2] - bb[0], bb[3] - bb[1]) * .012) | 1)
    closed = a.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    pad = Image.new("L", (closed.width + 2, closed.height + 2), 0); pad.paste(closed, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    holes = pad.crop((1, 1, pad.width - 1, pad.height - 1)).point(lambda v: 255 if v != 128 else 0)
    alpha = Image.eval(Image.merge("RGB", [im.getchannel("A"), holes, holes]).convert("L"), lambda v: v)
    from PIL import ImageChops
    alpha = ImageChops.lighter(im.getchannel("A"), holes.filter(ImageFilter.GaussianBlur(1)))
    out = im.copy(); out.putalpha(alpha)
    return out


def grid(path):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(path).convert("RGB")
    w, h = im.size
    step = max(50, round(max(w, h) / 16 / 50) * 50)
    d = ImageDraw.Draw(im)
    try: f = ImageFont.truetype("DejaVuSans-Bold.ttf", max(14, step // 4))
    except Exception: f = ImageFont.load_default()
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=(255, 0, 90) if x % (step * 2) == 0 else (0, 160, 255), width=1)
        d.text((x + 3, 3), str(x), fill=(255, 0, 90), font=f)
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=(255, 0, 90) if y % (step * 2) == 0 else (0, 160, 255), width=1)
        d.text((3, y + 3), str(y), fill=(255, 0, 90), font=f)
    out = pathlib.Path(path).with_name(pathlib.Path(path).stem + "_grid.png"); im.save(out)
    print(f"🔲 {out}  ({w}×{h}, كل خط {step} بكسل)")


def accent_from(im):
    """أوضح لون مشبّع في المنتج (للثيم fresh و bold)."""
    small = im.copy(); small.thumbnail((160, 160))
    px = [p for p in small.getdata() if p[3] > 200]
    best, score = (200, 150, 60), -1
    buckets = {}
    for r, g, b, a in px:
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if s < .3 or l < .18 or l > .85: continue
        k = int(h * 18)
        buckets.setdefault(k, []).append((r, g, b, s))
    for k, v in buckets.items():
        sc = len(v) * (sum(x[3] for x in v) / len(v))
        if sc > score:
            score = sc; best = tuple(int(sum(x[i] for x in v) / len(v)) for i in range(3))
    return best


def hexc(c): return "#%02x%02x%02x" % tuple(int(v) for v in c)


def shade(c, f):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in c))
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l * f)), s)
    return (r * 255, g * 255, b * 255)


def emoji_file(e, work):
    if not e: return None
    cps = [f"{ord(ch):x}" for ch in e if ord(ch) not in (0xfe0f,)]
    name = "-".join(cps)
    dst = work / "icons" / f"{name}.svg"
    if (ASSETS / "icons" / f"{name}.svg").exists():
        shutil.copy(ASSETS / "icons" / f"{name}.svg", dst); return name
    try:
        url = f"https://raw.githubusercontent.com/jdecked/twemoji/main/assets/svg/{name}.svg"
        dst.write_bytes(urllib.request.urlopen(url, timeout=10).read()); return name
    except Exception:
        print(f"⚠️ ما لقيت أيقونة {e}، بتطلع الميزة بدون أيقونة"); return None


# ------------------------------------------------------------------ build
def build(cfg_path, work):
    from PIL import Image
    cfg_path = pathlib.Path(cfg_path).resolve(); base = cfg_path.parent
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    work = pathlib.Path(work).resolve(); work.mkdir(parents=True, exist_ok=True)
    (work / "icons").mkdir(exist_ok=True)
    W, H = SIZES.get(cfg.get("size", "9:16"), SIZES["9:16"])
    S = min(W, H) / 1080; portrait = H > W * 1.1; land = W > H * 1.2
    ad = bool(cfg.get("arabic_digits", True))

    # ---- product images (first = main; features point at it)
    srcs = cfg.get("images") or [cfg["image"]]
    imgs, offs = [], []
    for k, s in enumerate(srcs):
        p = (base / s).resolve()
        if not has_alpha(p):
            cached = p.with_name(p.stem + "_cut.png")
            if not cached.exists(): cut(p, cached)
            src_rgb = Image.open(p).convert("RGB")
            p = cached
        else: src_rgb = None
        im = Image.open(p).convert("RGBA")
        if cfg.get("fill_holes", True):
            if src_rgb is not None and src_rgb.size == im.size:   # refill from the original photo pixels
                al = im.getchannel("A"); im = src_rgb.convert("RGBA"); im.putalpha(al)
            im = fill_holes(im)
            im.save(work / f"cut{k}_filled.png")
        bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        pad = int(max(bb[2] - bb[0], bb[3] - bb[1]) * .03)
        box = (max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))
        im = im.crop(box)
        imgs.append(im); offs.append(box)
    main = imgs[0]
    PW, PH = main.size
    for k, im in enumerate(imgs):
        if k: im = im.resize((round(im.width * PH / im.height), PH)) if im.height else im
        canvas = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
        if k:
            if im.width > PW: im = im.resize((PW, round(im.height * PW / im.width)))
            canvas.alpha_composite(im, ((PW - im.width) // 2, PH - im.height))
        else: canvas = im
        canvas.save(work / f"prod{k}.png")
    a = main.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    bottom = a[3]

    theme = cfg.get("theme", "luxury")
    C = dict(THEMES.get(theme, THEMES["luxury"]))
    acc = accent_from(main)
    if theme == "fresh" and not C["accent"]: C["accent"] = hexc(shade(acc, .85)); C["glow"] = hexc(acc) + "66"
    if theme == "bold":
        C["bg1"] = hexc(shade(acc, 1.05)); C["bg2"] = hexc(shade(acc, .55))
    C.update(cfg.get("colors", {}))
    if C["accent"] is None: C["accent"] = hexc(acc)

    # ---- layout
    if land:
        L = dict(side=True, prodX=W * .29, prodY=H * .54, boxW=W * .40, boxH=H * .74, textX0=W * .52, textX1=W * .95,
                 hookY=H * .30, hookSize=84 * S, brandY=H * .32, brandSize=96 * S, priceY=H * .17, offerY=H * .47, ctaY=H * .72,
                 priceStays=True, cardSize=46 * S, nowSize=150 * S, wasSize=52 * S, ctaSize=54 * S, margin=60 * S,
                 safeTop=60 * S, safeBot=60 * S)
        price_cam = (W * .29, H * .54, .92)
    elif portrait:
        L = dict(side=False, prodX=W * .5, prodY=H * .6, boxW=W * .72, boxH=H * .48,
                 hookY=H * .1, hookSize=92 * S, brandY=H * .11, brandSize=104 * S, priceY=H * .47, offerY=H * .645, ctaY=H * .835,
                 priceStays=True, cardSize=56 * S, nowSize=170 * S, wasSize=56 * S, ctaSize=60 * S, margin=50 * S,
                 safeTop=H * .2, safeBot=H * .12)
        price_cam = (W * .5, H * .255, None)
    else:
        sq = H / W
        L = dict(side=False, prodX=W * .5, prodY=H * .6, boxW=W * .62, boxH=H * .56,
                 hookY=H * .07, hookSize=74 * S, brandY=H * .08, brandSize=88 * S, priceY=H * .29, offerY=H * .53, ctaY=H * .8,
                 priceStays=True, cardSize=46 * S, nowSize=110 * S, wasSize=44 * S, ctaSize=44 * S, margin=40 * S,
                 safeTop=H * .14, safeBot=H * .08)
        price_cam = (W * .5, H * .155, None)
    s0 = min(L["boxW"] / PW, L["boxH"] / PH)
    if portrait or not land:
        ph = (H * .33 if portrait else H * .2)
        ps = min(ph / PH, W * .6 / PW)
    else:
        ps = s0 * price_cam[2]
    L["badgeX"] = max(40 * S, L["prodX"] - PW * s0 / 2 - 30 * S) if not land else L["textX0"]
    L["badgeY"] = L["prodY"] - PH * s0 / 2 + 10 * S if not land else H * .14
    L["offPos"] = [price_cam[0] + PW * ps * .5 + 150 * S, price_cam[1] - PH * ps * .1]

    # ---- timeline
    hook_words = []
    for w in str(cfg.get("hook", "")).split():
        hi = w.startswith("*") and w.endswith("*") and len(w) > 2
        hook_words.append(dict(t=w.strip("*"), hi=hi))
    hook_d = float(cfg.get("hook_time", 2.6))
    hw_t = [0.25 + i * min(.16, 1.2 / max(1, len(hook_words))) for i in range(len(hook_words))]
    hero0 = hook_d - .2
    nflip = len(imgs) - 1
    hero_d = float(cfg.get("hero_time", 2.0 + 1.1 * nflip))
    hero1 = hero0 + hero_d
    flips = [hero0 + .8 + k * 1.1 for k in range(nflip)]
    cam = []
    def K(t, fx, fy, x, y, s, e=None):
        d = dict(t=round(t, 3), fx=round(fx, 1), fy=round(fy, 1), x=round(x, 1), y=round(y, 1), s=round(s, 4))
        if e: d["e"] = e
        cam.append(d)
    cx, cy = PW / 2, PH / 2
    K(0, L["prodX"], L["prodY"] + H * .95, cx, cy, s0 * .9)
    K(1.15, L["prodX"], L["prodY"], cx, cy, s0, "back")
    K(hero0, L["prodX"], L["prodY"], cx, cy, s0 * 1.02)
    K(hero1, L["prodX"], L["prodY"], cx, cy, s0 * 1.08)
    t = hero1
    feats = []
    move = float(cfg.get("move", .75)); hold = float(cfg.get("hold", 1.8))
    ox, oy = offs[0][0], offs[0][1]
    for i, f in enumerate(cfg.get("features", [])):
        if "at" in f: fx_, fy_ = f["at"][0] - ox, f["at"][1] - oy
        else:
            fx_ = PW * (.3 if i % 2 == 0 else .7); fy_ = PH * (.25 + .5 * (i / max(1, len(cfg["features"]) - 1)))
        if "t" in f: t = max(t, float(f["t"]) - move)
        arrive = t + move
        side = -1 if fx_ < PW / 2 else 1
        if "side" in f: side = -1 if f["side"] in ("left", -1) else 1
        z = float(f.get("zoom", cfg.get("zoom", 1.7)))
        sF = s0 * z
        if land: focus_x = W * (.62 if side < 0 else .38)
        else: focus_x = W * (.64 if side < 0 else .36)
        K(arrive, focus_x, H * (.5 if not land else .52), fx_, fy_, sF)
        t1 = arrive + float(f.get("hold", hold))
        if "until" in f: t1 = float(f["until"])
        K(t1, focus_x, H * (.5 if not land else .52), fx_, fy_, sF * 1.05)
        feats.append(dict(text=f["text"], sub=f.get("sub", ""), icon=emoji_file(f.get("icon"), work), x=fx_, y=fy_,
                          side=side, t0=arrive - .3, t1=t1 + .2, dy=f.get("dy", -200 if portrait else -120)))
        t = t1
    feat0 = feats[0]["t0"] if feats else 99; feat1 = feats[-1]["t1"] if feats else 99
    price = cfg.get("price")
    price0 = t + .1
    if price and "price_t" in cfg: price0 = max(price0, float(cfg["price_t"]) - .1)
    K(price0 + .8, price_cam[0], price_cam[1], cx, cy, ps)
    pdur = float(cfg.get("price_time", 2.8)) if price else 0.4
    offer0 = price0 + pdur
    if "offer_t" in cfg: offer0 = max(offer0, float(cfg["offer_t"]))
    odur = float(cfg.get("offer_time", 3.6))
    end = float(cfg.get("until", offer0 + odur))
    K(end, price_cam[0], price_cam[1], cx, cy, ps * 1.04)
    if price:
        pr = dict(now=float(price["now"]), was=float(price["was"]) if price.get("was") else None,
                  currency=price.get("currency", "ر.س"), note=price.get("note", ""))
        if pr["was"] and pr["was"] > pr["now"]:
            pr["off"] = round((pr["was"] - pr["now"]) / pr["was"] * 100)
            pr["offText"] = price.get("off_text", f"خصم {dg(pr['off'], ad)}٪")
        else: pr["off"] = 0
    else: pr = None
    offer = cfg.get("offer")
    if isinstance(offer, str): offer = dict(text=offer)
    T = dict(hook1=hook_d, hookWords=hw_t, badge=.9, hero0=hero0, hero1=hero1, feat0=feat0, feat1=feat1,
             price0=price0, offer0=offer0, cta=offer0 + float(cfg.get("cta_delay", .9)), end=end,
             back=(hero1 - .6) if nflip else 99)
    D = dict(W=W, H=H, S=S, colors=C, theme=theme, L=L, T=T, cam=cam,
             prod=dict(w=PW, h=PH, bottom=bottom, images=[f"prod{k}.png" for k in range(len(imgs))]),
             flips=flips, sweeps=[1.25, hero0 + 1.0 + nflip * 1.1, price0 + .5],
             tilt=float(cfg.get("tilt", 12 if not nflip else 0)), podium=bool(cfg.get("podium", True)),
             hook=hook_words, hookPlain=" ".join(w["t"] for w in hook_words), badge=cfg.get("badge", ""),
             brand=cfg.get("brand", ""), tagline=cfg.get("tagline", ""), features=feats, price=pr, offer=offer,
             code=cfg.get("code", ""), cta=cfg.get("cta", "اطلب الآن"), link=cfg.get("link", ""),
             arabicDigits=ad, fps=int(cfg.get("fps", 30)))
    html = (ASSETS / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(D, ensure_ascii=False))
    (work / "scene.html").write_text(html, encoding="utf-8")
    if (work / "fonts").exists(): shutil.rmtree(work / "fonts")
    shutil.copytree(ASSETS / "fonts", work / "fonts")
    json.dump(dict(W=W, H=H, fps=D["fps"], total=end), open(work / "meta.json", "w"))
    print(f"✅ scene.html · {end:.1f}s · {W}x{H} · {theme} · accent {C['accent']}")
    print(f"   0.0–{hook_d:.1f}s هوك · {hero0:.1f}–{hero1:.1f}s المنتج{' + ' + str(nflip) + ' زوايا' if nflip else ''}")
    for f in feats: print(f"   {f['t0']:.1f}–{f['t1']:.1f}s  ميزة: {f['text']}  (نقطة {f['x']:.0f},{f['y']:.0f} · كرت {'يسار' if f['side'] < 0 else 'يمين'})")
    if pr: print(f"   {price0:.1f}s السعر" + (f" · خصم {pr['off']}٪" if pr['off'] else ""))
    print(f"   {offer0:.1f}s العرض · {T['cta']:.1f}s الزر · النهاية {end:.1f}s")
    return work


# ------------------------------------------------------------------ rendering (Playwright → ffmpeg)
def ensure_playwright():
    try:
        import playwright  # noqa
        return True
    except ImportError:
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "playwright"], capture_output=True).returncode == 0:
                return True
        return False


ARGS = ["--no-sandbox", "--allow-file-access-from-files"]


def launch(p):
    for exe in ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if os.path.exists(exe):
            return p.chromium.launch(executable_path=exe, args=ARGS)
    try:
        return p.chromium.launch(args=ARGS)
    except Exception:
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True)
        return p.chromium.launch(args=ARGS)


def ffmpeg_bin():
    f = shutil.which("ffmpeg")
    if f: return f
    try:
        import imageio_ffmpeg
    except ImportError:
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "imageio-ffmpeg"], capture_output=True).returncode == 0:
                break
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def page_for(p, work, meta):
    b = launch(p)
    pg = b.new_page(viewport={"width": meta["W"], "height": meta["H"]}, device_scale_factor=1)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((pathlib.Path(work) / "scene.html").resolve().as_uri())
    try:
        pg.wait_for_function("document.body.dataset.ready==='1'", timeout=60000)
    except Exception:
        sys.exit("❌ المشهد ما اشتغل: " + "; ".join(errs[:3]))
    pg.wait_for_timeout(200)
    return b, pg


def stills(work, times):
    from PIL import Image
    if not ensure_playwright(): sys.exit("NO_RENDERER")
    from playwright.sync_api import sync_playwright
    meta = json.load(open(pathlib.Path(work) / "meta.json"))
    paths = []
    with sync_playwright() as p:
        b, pg = page_for(p, work, meta)
        for t in times:
            pg.evaluate(f"render({t})")
            fp = pathlib.Path(work) / f"still_{t:05.2f}.png"
            pg.screenshot(path=str(fp)); paths.append(fp)
        b.close()
    th = 400; tw = int(th * meta["W"] / meta["H"]); cols = min(6, len(paths))
    sheet = Image.new("RGB", (tw * cols, th * ((len(paths) + cols - 1) // cols)), "black")
    for i, fp in enumerate(paths):
        sheet.paste(Image.open(fp).convert("RGB").resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    sheet.save(pathlib.Path(work) / "contact.png")
    print("🖼️", pathlib.Path(work) / "contact.png")


def _render_range(work, a, b, out):
    from playwright.sync_api import sync_playwright
    meta = json.load(open(pathlib.Path(work) / "meta.json"))
    fps = meta["fps"]
    ff = subprocess.Popen([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps),
                           "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-r", str(fps), out + ".tmp.mp4"], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        br, pg = page_for(p, work, meta)
        for k in range(a, b):
            pg.evaluate(f"render({k / fps})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
        br.close()
    ff.stdin.close()
    if ff.wait() == 0: os.replace(out + ".tmp.mp4", out)


def render(work, out, audio=None, jobs=2):
    if not ensure_playwright(): sys.exit("NO_RENDERER")
    work = pathlib.Path(work).resolve()
    out = str(pathlib.Path(out).resolve())
    if audio: audio = str(pathlib.Path(audio).resolve())
    meta = json.load(open(work / "meta.json"))
    n = int(round(meta["total"] * meta["fps"]))
    jobs = max(1, min(jobs, 4))
    cuts = [round(n * i / jobs) for i in range(jobs + 1)]
    parts = [str(work / f"part{i}.mp4") for i in range(jobs)]
    procs = [subprocess.Popen([sys.executable, __file__, "_range", str(work), str(cuts[i]), str(cuts[i + 1]), parts[i]])
             for i in range(jobs)]
    if any(pr.wait() != 0 for pr in procs) or not all(os.path.exists(x) for x in parts):
        sys.exit("❌ فشل الرندر")
    lst = work / "parts.txt"
    lst.write_text("".join(f"file '{x}'\n" for x in parts))
    ff = ffmpeg_bin()
    silent = str(work / "video.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", silent], check=True)
    if audio:
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    else:
        shutil.copy(silent, out)
    print(f"🎬 {out} · {meta['total']:.1f}s · {meta['W']}x{meta['H']}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(1)
    cmd = a[0]
    if cmd == "cut": cut(a[1], a[2] if len(a) > 2 else None)
    elif cmd == "grid": grid(a[1])
    elif cmd == "fill":
        from PIL import Image
        ph = pathlib.Path(a[1]); cp = ph.with_name(ph.stem + "_cut.png")
        if not cp.exists(): cut(ph, cp)
        im = Image.open(ph).convert("RGBA"); im.putalpha(Image.open(cp).getchannel("A"))
        dst = a[2] if len(a) > 2 else str(ph.with_name(ph.stem + "_filled.png")); fill_holes(im).save(dst); print("🩹", dst)
    elif cmd == "build": build(a[1], a[2])
    elif cmd == "stills": stills(a[1], [float(x) for x in a[2:]])
    elif cmd == "_range": _render_range(a[1], int(a[2]), int(a[3]), a[4])
    elif cmd in ("render", "all"):
        audio = a[a.index("--audio") + 1] if "--audio" in a else None
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 2
        if cmd == "all":
            build(a[1], a[2]); render(a[2], a[3], audio, jobs)
        else:
            render(a[1], a[2], audio, jobs)
    else:
        print(__doc__); sys.exit(1)
