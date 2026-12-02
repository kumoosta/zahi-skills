#!/usr/bin/env python3
"""
جولة في موقعك (Site Tour) · زاهي ستوديو
فيديو موشن يتجول في موقعك: الكاميرا تنزل في الصفحة وتقرّب على الأقسام المهمة، مع إضاءة وتعليق وماوس يضغط.

الأوامر:
  python3 site_tour.py grid    <screenshot.png>                 شبكة إحداثيات فوق اللقطة عشان تحدد المربعات
  python3 site_tour.py check   <screenshot.png> x y w h [...]   ارسم مربع (أو أكثر) فوق اللقطة وتأكد إنه مضبوط
  python3 site_tour.py capture <url> <out.png> [--mobile]       صوّر صفحة كاملة (يحتاج إنترنت يوصل للموقع)
  python3 site_tour.py build   <config.json> <work>
  python3 site_tour.py stills  <work> <t1> [t2 ...]
  python3 site_tour.py render  <work> <out.mp4> [--audio voice.wav] [--jobs 2]
  python3 site_tour.py all     <config.json> <work> <out.mp4> [--audio voice.wav]
"""
import json, math, os, shutil, subprocess, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}

THEMES = {
    "dark": dict(bg="#0b0d12", glow="rgba(245,179,1,.10)", dots="rgba(255,255,255,.06)", device="#111318",
                 deviceEdge="#2a2f3a", accent="#f5b301", accentFg="#111111", capBg="#f8fafc", capFg="#0b0d12",
                 text="#ffffff", textSub="#cbd5e1", urlBg="#1c2029", urlFg="#cbd5e1", dim=0.62, subBg="rgba(15,17,24,.88)", subFg="#e2e8f0"),
    "light": dict(bg="#eef1f6", glow="rgba(59,130,246,.10)", dots="rgba(15,23,42,.07)", device="#0f1115",
                  deviceEdge="#2a2f3a", accent="#2563eb", accentFg="#ffffff", capBg="#0f172a", capFg="#ffffff",
                  text="#0f172a", textSub="#334155", urlBg="#1c2029", urlFg="#cbd5e1", dim=0.55, subBg="rgba(255,255,255,.92)", subFg="#0f172a"),
}

# device geometry in world units (screen width fixed, height follows the device)
DEVICES = {
    "phone": dict(sw=600, aspect=932 / 430, bez=26, rad=96, srad=72, bar=0),
    "browser": dict(sw=1500, aspect=0.62, bez=0, rad=26, srad=0, bar=74),
    "none": dict(sw=900, aspect=1.7, bez=0, rad=28, srad=28, bar=0),
}


# ---------------------------------------------------------------- helpers for picking rects
def grid(path):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(path).convert("RGB")
    W, H = im.size
    scale = 1000 / W if W > 1000 else 1.0           # keep the sheet readable
    sm = im.resize((int(W * scale), int(H * scale)))
    d = ImageDraw.Draw(sm, "RGBA")
    step = 100 if W <= 1600 else 200
    try:
        f = ImageFont.truetype("DejaVuSans-Bold.ttf", 16)
    except Exception:
        f = ImageFont.load_default()
    for x in range(0, W, step):
        d.line([(x * scale, 0), (x * scale, H * scale)], fill=(255, 0, 80, 110 if x % (step * 5) else 200), width=1)
        d.text((x * scale + 3, 3), str(x), fill=(255, 0, 80, 255), font=f)
    for y in range(0, H, step):
        d.line([(0, y * scale), (W * scale, y * scale)], fill=(0, 200, 255, 110 if y % (step * 5) else 200), width=1)
        d.text((3, y * scale + 3), str(y), fill=(0, 200, 255, 255), font=f)
    # tall pages: cut into readable tiles
    out = []
    tile = int(1600)
    for i, y0 in enumerate(range(0, sm.size[1], tile)):
        p = pathlib.Path(path).with_name(pathlib.Path(path).stem + f"_grid{i + 1}.png")
        sm.crop((0, y0, sm.size[0], min(sm.size[1], y0 + tile))).save(p); out.append(p)
    print(f"📐 {W}x{H}px · grid every {step}px (labels = real pixels)")
    for p in out: print("  ", p)


def check(path, nums):
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    W, H = im.size
    d = ImageDraw.Draw(im, "RGBA")
    rects = [nums[i:i + 4] for i in range(0, len(nums) - 3, 4)]
    for i, (x, y, w, h) in enumerate(rects):
        d.rectangle([x, y, x + w, y + h], outline=(255, 0, 80, 255), width=max(3, W // 300), fill=(255, 0, 80, 40))
    # crop around the rects so Claude can look closely
    xs = [r[0] for r in rects] + [r[0] + r[2] for r in rects]; ys = [r[1] for r in rects] + [r[1] + r[3] for r in rects]
    pad = max(60, W // 10)
    crop = im.crop((max(0, min(xs) - pad), max(0, min(ys) - pad), min(W, max(xs) + pad), min(H, max(ys) + pad)))
    if crop.size[0] > 1000: crop = crop.resize((1000, int(crop.size[1] * 1000 / crop.size[0])))
    p = pathlib.Path(path).with_name(pathlib.Path(path).stem + "_check.png")
    crop.save(p); print("🔍", p)


def capture(url, out, mobile=False):
    if not ensure_playwright(): sys.exit("NO_RENDERER")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = launch(p)
        if mobile:
            ctx = b.new_context(viewport={"width": 430, "height": 932}, device_scale_factor=3, is_mobile=True, has_touch=True,
                                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        else:
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        pg = ctx.new_page()
        try:
            pg.goto(url, wait_until="networkidle", timeout=60000)
        except Exception as e:
            sys.exit(f"NO_NETWORK: ما قدرت أفتح {url} ({e.__class__.__name__}). اطلب لقطة كاملة من المستخدم.")
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); pg.wait_for_timeout(1200)
        pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(600)
        pg.screenshot(path=out, full_page=True)
        b.close()
    print("📸", out)


# ---------------------------------------------------------------- build
def build(cfg_path, work):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    cfg_path = pathlib.Path(cfg_path).resolve()
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    work = pathlib.Path(work).resolve(); work.mkdir(parents=True, exist_ok=True)
    W, H = SIZES.get(cfg.get("size", "9:16"), SIZES["9:16"])
    S = min(W, H) / 1080
    asp = W / H
    colors = {**THEMES.get(cfg.get("theme", "dark"), THEMES["dark"]), **cfg.get("colors", {})}

    # ---- screens laid out left→right in world space
    screens, x = [], 0.0
    for i, sc in enumerate(cfg["screens"]):
        src = (cfg_path.parent / sc["src"]).resolve()
        if not src.exists(): sys.exit(f"ما لقيت اللقطة: {src}")
        im = Image.open(src)
        iw, ih = im.size
        dev = sc.get("device", "phone")
        g = DEVICES[dev]
        sw = g["sw"]; k = sw / iw
        sh = min(sw * g["aspect"], ih * k) if dev != "none" else min(sw * g["aspect"], ih * k)
        bez, bar = g["bez"], g["bar"]
        dw, dh = sw + 2 * bez, sh + 2 * bez + bar
        name = f"screen{i}{src.suffix.lower()}"
        # big PNGs make every frame slow: store as high-quality JPEG
        if src.suffix.lower() == ".png":
            name = f"screen{i}.jpg"; im.convert("RGB").save(work / name, quality=93)
        else:
            shutil.copy(src, work / name)
        screens.append(dict(id=sc.get("id", f"s{i}"), src=name, device=dev, url=sc.get("url", ""), x=x, y=0.0, dw=dw, dh=dh,
                            sx=bez, sy=bez + bar, sw=sw, sh=sh, k=k, imgW=iw, imgH=ih, rad=g["rad"], srad=g["srad"]))
        x += dw + 160
    portrait = H > W * 1.2
    if portrait and len(screens) > 1:
        # stack vertically for tall videos (wide devices first), centred on x=0
        y = 0.0
        for s in sorted(screens, key=lambda s: -s["dw"] / s["dh"]):
            s["x"], s["y"] = -s["dw"] / 2, y; y += s["dh"] + 140
    else:
        for s in screens: s["y"] = -s["dh"] / 2
    byid = {s["id"]: s for s in screens}

    # ---- overview camera (all devices + room for the title)
    minx = min(s["x"] for s in screens); maxx = max(s["x"] + s["dw"] for s in screens)
    miny = min(s["y"] for s in screens); maxy = max(s["y"] + s["dh"] for s in screens)
    ow = max(maxx - minx, (maxy - miny) * asp) * 1.18
    has_sub = bool(cfg.get("intro", {}).get("sub") or cfg.get("outro", {}).get("sub"))
    title_room = (0.22 if has_sub else 0.14) if portrait else (0.22 if has_sub else 0.16)
    ov = dict(x=(minx + maxx) / 2, y=(miny + maxy) / 2 - (ow / asp) * title_room * 0.5, w=ow * (1 + title_room))

    # ---- stops
    max_mag = float(cfg.get("max_zoom", 2.2))   # never blow an image pixel up more than this
    stops_in = cfg.get("stops", [])
    t = float(cfg.get("intro", {}).get("duration", 1.8))
    move, hold_d = float(cfg.get("move", 1.1)), float(cfg.get("hold", 2.4))
    scroll0 = {s["id"]: 0.0 for s in screens}
    keys = [dict(t=0.0, cam=dict(ov, w=ov["w"] * 1.06), scroll=dict(scroll0)), dict(t=t, cam=dict(ov), scroll=dict(scroll0))]
    cur_scroll = dict(scroll0)
    stops = []
    for sp in stops_in:
        s = byid[sp.get("screen", screens[0]["id"])]
        rx, ry, rw, rh = sp["rect"]
        k = s["k"]
        scr_h_img = s["sh"] / k
        cy_img = ry + rh / 2
        sc_target = sp.get("scroll")
        if sc_target is None:
            sc_target = cy_img - scr_h_img * 0.42 if rh < scr_h_img * .85 else ry - scr_h_img * .06
        sc_target = max(0.0, min(s["imgH"] - scr_h_img, sc_target))
        # rect in world after scrolling
        wx, wy = s["x"] + s["sx"] + rx * k, s["y"] + s["sy"] + (ry - sc_target) * k
        ww, wh = rw * k, rh * k
        need_w = max(ww * 1.12, wh * 1.25 * asp / 0.62)     # leave ~38% of the height for the caption
        need_w = max(need_w, W * k / max_mag)             # zoom limit
        need_w = min(need_w, s["dw"] * float(sp.get("max_w", 1.25)))
        need_w *= float(sp.get("zoom_out", 1.0))
        vh = need_w / asp
        cam = dict(x=wx + ww / 2, y=wy + wh / 2 + vh * 0.12, w=need_w)
        if "t" in sp:
            t1 = float(sp["t"]); t0 = max(t1 - move, keys[-1]["t"])
        else:
            t0 = keys[-1]["t"]; t1 = t0 + move
        t2 = t1 + float(sp.get("hold", hold_d))
        if "until" in sp: t2 = float(sp["until"])
        new_scroll = dict(cur_scroll); new_scroll[s["id"]] = sc_target
        if t0 > keys[-1]["t"] + 1e-3:
            keys.append(dict(t=t0, cam=dict(keys[-1]["cam"]), scroll=dict(cur_scroll)))
        keys.append(dict(t=t1, cam=cam, scroll=new_scroll))
        keys.append(dict(t=t2, cam=dict(cam, w=cam["w"] * 0.97), scroll=dict(new_scroll)))
        cur_scroll = new_scroll
        stops.append(dict(screen=s["id"], rect=[rx, ry, rw, rh], caption=sp.get("caption", ""), sub=sp.get("sub", ""),
                          style=sp.get("style", "spot"), click=bool(sp.get("click", False)), t0=t0, t1=t1, t2=t2))
    # ---- outro: back to the overview, page scrolled to the top
    out_cfg = cfg.get("outro", {})
    t_out0 = keys[-1]["t"]
    if "t" in out_cfg: t_out0 = max(t_out0, float(out_cfg["t"]) - 1.2)
    t_out = t_out0 + 1.2
    keys.append(dict(t=t_out, cam=dict(ov), scroll=dict(scroll0)))
    total = float(out_cfg.get("until", t_out + float(out_cfg.get("duration", 2.8))))
    keys.append(dict(t=total, cam=dict(ov, w=ov["w"] * .96), scroll=dict(scroll0)))

    L = dict(title=(210 if portrait else 60) * S, cta=(H - 520 * S) if portrait else H - 170 * S,
             safeTop=(170 if portrait else 40) * S, safeBottom=(H - 400 * S) if portrait else H - 60 * S)
    intro = cfg.get("intro", {})
    D = dict(W=W, H=H, S=S, colors=colors, screens=screens, keys=keys, stops=stops, L=L,
             intro=dict(title=intro.get("title", ""), sub=intro.get("sub", ""), t=float(intro.get("duration", 1.8))),
             outro=dict(title=out_cfg.get("title", ""), sub=out_cfg.get("sub", ""), cta=out_cfg.get("cta", ""), t0=t_out0),
             fps=int(cfg.get("fps", 30)))
    html = (ASSETS / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(D, ensure_ascii=False))
    (work / "scene.html").write_text(html, encoding="utf-8")
    if (work / "fonts").exists(): shutil.rmtree(work / "fonts")
    shutil.copytree(ASSETS / "fonts", work / "fonts")
    json.dump(dict(W=W, H=H, fps=D["fps"], total=total, stops=[[round(s["t1"], 2), round(s["t2"], 2)] for s in stops],
                   outro=round(t_out0, 2)), open(work / "meta.json", "w"))
    print(f"✅ scene.html · {total:.1f}s · stops " + ", ".join(f"{s['t1']:.1f}–{s['t2']:.1f}" for s in stops) + f" · outro {t_out0:.1f}")
    return work


# ---------------------------------------------------------------- render (same engine as travel-map)
def ensure_playwright():
    try:
        import playwright  # noqa
        return True
    except ImportError:
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, "playwright"], capture_output=True).returncode == 0:
                return True
        return False


def launch(p):
    for exe in ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if os.path.exists(exe):
            return p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
    try:
        return p.chromium.launch(args=["--no-sandbox"])
    except Exception:
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True)
        return p.chromium.launch(args=["--no-sandbox"])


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
    pg.goto((pathlib.Path(work) / "scene.html").resolve().as_uri())
    pg.wait_for_function("document.body.dataset.ready==='1'", timeout=60000)
    pg.wait_for_timeout(300)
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
    th = 400
    tw = int(th * meta["W"] / meta["H"])
    cols = min(6, len(paths))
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
    if cmd == "grid": grid(a[1])
    elif cmd == "check": check(a[1], [float(x) for x in a[2:]])
    elif cmd == "capture": capture(a[1], a[2], "--mobile" in a)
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
