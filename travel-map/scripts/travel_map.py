#!/usr/bin/env python3
"""
خريطة الرحلة (Travel Map) · زاهي ستوديو
فيديو موشن لرحلة على خريطة تضاريس: الكاميرا تلحق الطيارة من نقطة لنقطة، والخط يترسم وراها.

الأوامر:
  python3 travel_map.py find <اسم المدينة>            ابحث عن إحداثيات مدينة (عربي أو إنجليزي)
  python3 travel_map.py build  <config.json> <work>    يبني الخريطة ومشهد scene.html
  python3 travel_map.py stills <work> <t1> [t2 ...]   يصوّر لقطات ثابتة + contact.png للمراجعة
  python3 travel_map.py render <work> <out.mp4> [--audio voice.wav] [--jobs 2]
  python3 travel_map.py all    <config.json> <work> <out.mp4> [--audio voice.wav]

config.json: شوف SKILL.md أو examples/riyadh-jeddah.json
"""
import json, math, os, re, shutil, subprocess, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
DATA = ASSETS / "data"

SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350), "16:9": (1920, 1080)}

THEMES = {
    "dark": dict(sea="#070b14", seaGlow="#12233a", landLow="#1a202d", landHigh="#3d4456", hs=0.55,
                 grid="rgba(255,255,255,.05)", contour="rgba(255,255,255,.13)", contourIdx="rgba(255,255,255,.26)",
                 border="rgba(255,255,255,.24)", coast="rgba(150,185,230,.50)", route="#f5b301",
                 routeGlow="rgba(245,179,1,.26)", pin="#ffffff", pinHalo="rgba(245,179,1,.38)",
                 labelBg="#f8fafc", labelFg="#0d0f14", labelSub="#e2e8f0", vehicle="#ffffff",
                 vehicleStroke="#0d0f14", shadow="rgba(0,0,0,.95)", text="#ffffff", textSub="#cbd5e1",
                 chipBg="#f5b301", chipFg="#111111", vignette="rgba(0,0,0,.55)"),
    "sand": dict(sea="#86b3c6", seaGlow="#b9d6df", landLow="#f1e6cc", landHigh="#b08a5f", hs=0.42,
                 grid="rgba(80,60,40,.07)", contour="rgba(110,80,50,.22)", contourIdx="rgba(110,80,50,.40)",
                 border="rgba(90,60,40,.38)", coast="rgba(50,85,105,.55)", route="#c2410c",
                 routeGlow="rgba(194,65,12,.20)", pin="#ffffff", pinHalo="rgba(194,65,12,.32)",
                 labelBg="#1f2937", labelFg="#ffffff", labelSub="#1f2937", vehicle="#1f2937",
                 vehicleStroke="#ffffff", shadow="rgba(70,45,20,.55)", text="#1f2937", textSub="#374151",
                 chipBg="#1f2937", chipFg="#ffffff", vignette="rgba(80,55,25,.22)"),
    "night": dict(sea="#020617", seaGlow="#0b2447", landLow="#0b1220", landHigh="#1e2a44", hs=0.5,
                  grid="rgba(56,189,248,.06)", contour="rgba(56,189,248,.14)", contourIdx="rgba(56,189,248,.30)",
                  border="rgba(148,163,184,.25)", coast="rgba(56,189,248,.55)", route="#38bdf8",
                  routeGlow="rgba(56,189,248,.28)", pin="#ffffff", pinHalo="rgba(56,189,248,.40)",
                  labelBg="#f8fafc", labelFg="#020617", labelSub="#bae6fd", vehicle="#ffffff",
                  vehicleStroke="#020617", shadow="rgba(0,0,0,.95)", text="#ffffff", textSub="#bae6fd",
                  chipBg="#38bdf8", chipFg="#020617", vignette="rgba(0,0,0,.6)"),
}

# ---------------------------------------------------------------- geo helpers
def merc(lon, lat):
    lat = max(-85.0, min(85.0, lat))
    return (lon + 180.0) / 360.0, (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2


def unmerc_lat(y):
    import numpy as np
    return np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y))))


def hav_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def gc_points(a, b, n):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    v1 = (math.cos(la1) * math.cos(lo1), math.cos(la1) * math.sin(lo1), math.sin(la1))
    v2 = (math.cos(la2) * math.cos(lo2), math.cos(la2) * math.sin(lo2), math.sin(la2))
    om = math.acos(max(-1, min(1, sum(x * y for x, y in zip(v1, v2)))))
    out = []
    for i in range(n + 1):
        f = i / n
        if om < 1e-9:
            v = v1
        else:
            s1, s2 = math.sin((1 - f) * om) / math.sin(om), math.sin(f * om) / math.sin(om)
            v = tuple(s1 * x + s2 * y for x, y in zip(v1, v2))
        lat = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
        lon = math.degrees(math.atan2(v[1], v[0]))
        out.append(merc(lon, lat))
    # unwrap across the antimeridian
    for i in range(1, len(out)):
        while out[i][0] - out[i - 1][0] > .5: out[i] = (out[i][0] - 1, out[i][1])
        while out[i][0] - out[i - 1][0] < -.5: out[i] = (out[i][0] + 1, out[i][1])
    return out


# ---------------------------------------------------------------- find
def norm_ar(s):
    s = re.sub(r"[ً-ْـ]", "", s.lower().strip())
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"^ال", "", s)
    return re.sub(r"[\s\-'’.]", "", s)


def find(q, limit=8):
    P = json.load(open(DATA / "places.json", encoding="utf-8"))["places"]
    nq = norm_ar(q)
    hits = []
    for name, asc, ar, cc, lat, lon, pop in P:
        keys = [norm_ar(name), norm_ar(asc), norm_ar(ar)]
        if nq in keys: score = 0
        elif any(k.startswith(nq) for k in keys if k): score = 1
        elif any(nq in k for k in keys if k): score = 2
        else: continue
        hits.append((score, -pop, dict(name=name, name_ar=ar, country=cc, lat=lat, lon=lon, pop=pop)))
    hits.sort(key=lambda h: (h[0], h[1]))
    return [h[2] for h in hits[:limit]]


# ---------------------------------------------------------------- build
def load_cfg(path):
    cfg = json.load(open(path, encoding="utf-8"))
    stops = []
    for s in cfg["stops"]:
        if "lat" not in s or "lon" not in s:
            r = find(s.get("find") or s["name"], 1)
            if not r:
                sys.exit(f"ما لقيت «{s.get('find') or s['name']}» في البيانات. حط lat و lon يدويًا.")
            s = {**s, "lat": r[0]["lat"], "lon": r[0]["lon"]}
            print(f"📍 {s['name']}: {s['lat']}, {s['lon']} ({r[0]['name']})")
        stops.append(s)
    if len(stops) < 2:
        sys.exit("لازم نقطتين على الأقل في stops.")
    cfg["stops"] = stops
    return cfg


def build(cfg_path, work):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    from scipy import ndimage
    Image.MAX_IMAGE_PIXELS = None
    cfg = load_cfg(cfg_path)
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True)
    W, H = SIZES.get(cfg.get("size", "9:16"), SIZES["9:16"])
    S = min(W, H) / 1080
    theme = {**THEMES.get(cfg.get("theme", "dark"), THEMES["dark"]), **cfg.get("colors", {})}
    stops = cfg["stops"]
    vehicle = cfg.get("vehicle", "plane")
    speed = float(cfg.get("speed", 1.0))

    # ---- legs in mercator
    legs = []
    for a, b in zip(stops, stops[1:]):
        km = hav_km(a, b)
        if km > 1500 and vehicle in ("plane", "none"):
            pts = gc_points(a, b, 360)
        else:
            A, B = merc(a["lon"], a["lat"]), merc(b["lon"], b["lat"])
            if B[0] - A[0] > .5: B = (B[0] - 1, B[1])
            if B[0] - A[0] < -.5: B = (B[0] + 1, B[1])
            cv = float(cfg.get("curve", 0.18 if vehicle in ("plane", "none") else 0.0))
            mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
            dx, dy = B[0] - A[0], B[1] - A[1]
            nx, ny = -dy, dx                 # perpendicular
            if ny > 0: nx, ny = -nx, -ny     # bulge toward north (up)
            cx, cy = mx + nx * cv, my + ny * cv
            pts = [((1 - u) ** 2 * A[0] + 2 * (1 - u) * u * cx + u * u * B[0],
                    (1 - u) ** 2 * A[1] + 2 * (1 - u) * u * cy + u * u * B[1]) for u in (i / 300 for i in range(301))]
        legs.append(dict(km=km, m=pts))
    allp = np.array([p for L in legs for p in L["m"]])
    stopm = [legs[0]["m"][0]] + [L["m"][-1] for L in legs]

    # ---- camera extents (mercator units)
    asp = W / H
    x0, y0 = allp.min(0); x1, y1 = allp.max(0)
    bw, bh = x1 - x0, y1 - y0
    lat_mid = (min(s["lat"] for s in stops) + max(s["lat"] for s in stops)) / 2
    km_per_unit = 40075.0 * math.cos(math.radians(lat_mid))
    ow = max(bw, bh * asp) * 1.55
    ow = max(ow, 420.0 / km_per_unit)
    zr = float(cfg.get("zoom_ratio", 3.4))
    wmin = max(ow / zr, float(cfg.get("min_view_km", 230)) / km_per_unit)
    ow = max(ow, wmin * 1.6)
    ocx, ocy = (x0 + x1) / 2, (y0 + y1) / 2
    if cfg.get("title"):            # leave room for the title at the top of the overview
        ow *= 1.12
        ocy -= (ow / asp) * 0.09
    oh = ow / asp
    ext_w, ext_h = max(ow, wmin * 1.6 + bw) * 1.3, max(oh, wmin * 1.6 / asp + bh) * 1.3
    X0, Y0 = ocx - ext_w / 2, ocy - ext_h / 2

    # base coordinate system: R px per mercator unit (1:1 output pixels at the closest zoom)
    R = W / wmin
    BW, BH = ext_w * R, ext_h * R
    to_b = lambda p: ((p[0] - X0) * R, (p[1] - Y0) * R)

    # ---- raster resolution (the relief data is ~3.7 km/px; no point going much finer)
    Ri = R
    IW, IH = int(ext_w * Ri), int(ext_h * Ri)
    sc = max(IW, IH) / 5200
    if sc > 1: Ri /= sc; IW, IH = int(ext_w * Ri), int(ext_h * Ri)
    print(f"🗺️ base {IW}x{IH}px · view {wmin*km_per_unit:.0f}–{ow*km_per_unit:.0f} km")

    xs = X0 + (np.arange(IW) + .5) / Ri
    ys = Y0 + (np.arange(IH) + .5) / Ri
    lon = (xs * 360.0 - 180.0)
    lon = (lon + 180) % 360 - 180
    lat = unmerc_lat(ys)

    def sample(img, lon_v, lat_v, lat_top, lat_span, smooth=0):
        a = np.asarray(img, dtype=np.float32)
        h, w = a.shape
        gx = (lon_v + 180) / 360 * w - .5
        gy = (lat_top - lat_v) / lat_span * h - .5
        GX, GY = np.meshgrid(gx, gy)
        out = ndimage.map_coordinates(a, [GY.clip(0, h - 1), GX % w], order=3, mode="nearest")
        return ndimage.gaussian_filter(out, smooth) if smooth else out

    relief = Image.open(DATA / "relief.jpg")
    elev = Image.open(DATA / "elevation.png").convert("L")
    L = sample(relief, lon, lat, 75.0, 135.0)
    E = sample(elev, lon, lat, 90.0, 180.0, smooth=max(1.0, IW / 900))

    # ---- land mask (Natural Earth 50m), 2x supersampled
    shapes = json.load(open(DATA / "shapes.json"))
    step = shapes["step"]

    def decode(d):
        a = np.array(d, dtype=np.float64).reshape(-1, 2).cumsum(0) * step
        return a

    def rings_px(key, scale, lon_shift=True):
        out = []
        for d in shapes[key]:
            a = decode(d)
            mx = (a[:, 0] + 180) / 360.0
            la = np.clip(a[:, 1], -85, 85)
            my = (1 - np.log(np.tan(np.radians(la)) + 1 / np.cos(np.radians(la))) / np.pi) / 2
            for sh in ((-1, 0, 1) if lon_shift else (0,)):
                px, py = (mx + sh - X0) * scale, (my - Y0) * scale
                if px.max() < -5 or px.min() > ext_w * scale + 5 or py.max() < -5 or py.min() > ext_h * scale + 5:
                    continue
                out.append(np.stack([px, py], 1))
        return out

    ss_ = 2
    mask = Image.new("L", (IW * ss_, IH * ss_), 0)
    dr = ImageDraw.Draw(mask)
    for r in rings_px("land", Ri * ss_):
        if len(r) > 2: dr.polygon([tuple(p) for p in r], fill=255)
    for r in rings_px("lakes", Ri * ss_):
        if len(r) > 2: dr.polygon([tuple(p) for p in r], fill=0)
    M = np.asarray(mask.resize((IW, IH), Image.LANCZOS), dtype=np.float32) / 255.0

    # ---- colours
    def rgb(h):
        h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
    land_px = E[M > .5]
    lo_e, hi_e = (np.percentile(land_px, 3), np.percentile(land_px, 99.7)) if land_px.size > 50 else (0, 255)
    en = np.clip((E - lo_e) / max(1, hi_e - lo_e), 0, 1) ** .8
    L = ndimage.gaussian_filter(L, max(0.6, Ri / 27000))
    hs = L - ndimage.gaussian_filter(L, 12 * max(1, Ri / 27000))
    hs = np.clip(hs / (np.percentile(np.abs(hs), 98) + 1e-3), -1, 1)
    land = rgb(theme["landLow"])[None, None] * (1 - en[..., None]) + rgb(theme["landHigh"])[None, None] * en[..., None]
    land = land * (1 + theme["hs"] * hs[..., None] * .6)
    dist = ndimage.distance_transform_edt(M < .5) / max(1.0, IW / 1080)
    glow = np.exp(-dist / 38.0)[..., None]
    sea = rgb(theme["sea"])[None, None] * (1 - glow * .7) + rgb(theme["seaGlow"])[None, None] * glow * .7
    sea = sea * (1 + .08 * hs[..., None])
    img = sea * (1 - M[..., None]) + land * M[..., None]

    # ---- vectors (base px coordinates), rasterised later into two zoom layers
    coast = [np.vstack([r, r[:1]]) for r in rings_px("land", R) + rings_px("lakes", R) if len(r) > 2]
    border = rings_px("borders", R)

    # contours on a coarse grid, sea masked
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f = max(1, int(round(IW / 700)))
    Ec = ndimage.gaussian_filter(E, 1.2)[::f, ::f]
    Mc = M[::f, ::f]
    Ec = np.where(Mc > .5, Ec, lo_e - 50)
    span = hi_e - lo_e
    stepc = max(1.5, span / 22)
    levels = np.arange(lo_e + stepc * .5, hi_e, stepc)
    cont, conti = [], []
    if len(levels):
        fig = plt.figure()
        cs = plt.contour(np.arange(Ec.shape[1]) * f + f / 2, np.arange(Ec.shape[0]) * f + f / 2, Ec, levels=levels)
        k = R / Ri
        for li, segs in enumerate(cs.allsegs):
            for sgm in segs:
                if len(sgm) < 6: continue
                (conti if li % 4 == 3 else cont).append(sgm * k)
        plt.close(fig)
    # graticule
    view_deg = ow * 360
    gstep = next(g for g in (1, 2, 5, 10, 15, 30, 45) if view_deg / g <= 9 or g == 45)
    grid = []
    lon_a, lon_b = X0 * 360 - 180, (X0 + ext_w) * 360 - 180
    lat_a, lat_b = float(unmerc_lat(np.array(Y0 + ext_h))), float(unmerc_lat(np.array(Y0)))
    for gl in np.arange(math.floor(lon_a / gstep) * gstep, lon_b + gstep, gstep):
        x = ((gl + 180) / 360 - X0) * R
        grid.append(np.array([[x, 0], [x, BH]]))
    for gt in np.arange(math.floor(lat_a / gstep) * gstep, lat_b + gstep, gstep):
        y = (merc(0, gt)[1] - Y0) * R
        grid.append(np.array([[0, y], [BW, y]]))

    # ---- raster layers: "near" (1:1 at the closest zoom) and "far" (1:1 at the overview)
    def rgba(c):
        c = c.strip()
        if c.startswith("#"):
            v = rgb(c) / 255; return (*v, 1.0)
        m = re.match(r"rgba?\(([^)]+)\)", c); v = [float(x) for x in m.group(1).split(",")]
        return (v[0] / 255, v[1] / 255, v[2] / 255, v[3] if len(v) > 3 else 1.0)

    from matplotlib.collections import LineCollection

    def with_lines(terrain, scale):
        h, w = terrain.shape[:2]
        fig = plt.figure(figsize=(w / 72, h / 72), dpi=72)
        ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, w); ax.set_ylim(h, 0); ax.axis("off")
        fig.patch.set_alpha(0); ax.patch.set_alpha(0)
        layers = [(grid, theme["grid"], 1.2, None), (cont, theme["contour"], 1.3, None),
                  (conti, theme["contourIdx"], 2.0, None), (border, theme["border"], 2.2, (0, (5, 4))),
                  (coast, theme["coast"], 2.4, None)]
        for segs, col, lw_, dash in layers:
            if not segs: continue
            lc = LineCollection([np.asarray(g) * scale for g in segs], colors=[rgba(col)], linewidths=lw_ * S,
                                linestyles=dash or "solid", capstyle="round", joinstyle="round", antialiased=True)
            ax.add_collection(lc)
        fig.canvas.draw()
        a = np.asarray(fig.canvas.buffer_rgba()).astype(np.float32)[:h, :w] / 255.0
        plt.close(fig)
        al = a[..., 3:4]
        rgbl = a[..., :3] * 255   # Agg buffer is straight (not premultiplied) alpha
        return terrain * (1 - al) + rgbl * al

    near = with_lines(img, Ri / R)
    Image.fromarray(np.clip(near, 0, 255).astype(np.uint8)).save(work / "base.jpg", quality=90)
    Ro = W / ow
    FW, FH = max(64, int(ext_w * Ro)), max(64, int(ext_h * Ro))
    far_t = np.asarray(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((FW, FH), Image.LANCZOS), np.float32)
    far = with_lines(far_t, Ro / R)
    Image.fromarray(np.clip(far, 0, 255).astype(np.uint8)).save(work / "far.jpg", quality=90)

    # ---- timeline (seconds)
    intro, hold, arr, ov, end = 1.6, 1.1, 1.3, 2.4, 1.8
    t = intro
    legs_out, km_before = [], 0.0
    stops_out = []
    for i, Lg in enumerate(legs):
        pts = np.array([to_b(p) for p in Lg["m"]])
        seg = np.hypot(*np.diff(pts, axis=0).T)
        cum = np.concatenate([[0], np.cumsum(seg)])
        dur = min(7.5, max(3.2, 2.8 + Lg["km"] / 450)) / speed
        if i > 0: t += hold
        lx0, ly0 = pts.min(0); lx1, ly1 = pts.max(0)
        wpeak = max(W * 1.0, max(lx1 - lx0, (ly1 - ly0) * asp) * 1.35)
        ang0 = math.atan2(pts[3][0] - pts[0][0], -(pts[3][1] - pts[0][1]))
        ang1 = math.atan2(pts[-1][0] - pts[-4][0], -(pts[-1][1] - pts[-4][1]))
        legs_out.append(dict(pts=np.round(pts, 1).tolist(), cum=np.round(cum, 2).tolist(), len=float(cum[-1]),
                             km=Lg["km"], kmBefore=km_before, t0=t, t1=t + dur,
                             wpeak=float(wpeak * R / R), mid=[float((lx0 + lx1) / 2), float((ly0 + ly1) / 2)],
                             ang0=ang0, ang1=ang1))
        km_before += Lg["km"]; t += dur
    ov0 = t + arr
    total = ov0 + ov + end
    for i, s in enumerate(stops):
        bx, by = to_b(stopm[i])
        show = 0.0 if i == 0 else legs_out[i - 1]["t1"] - 0.3
        stops_out.append(dict(x=bx, y=by, name=s["name"], sub=s.get("sub", ""), tShow=show))

    portrait = H > W * 1.2
    Lay = dict(title=(250 if portrait else 80) * S, dist=(H - 560 * S) if portrait else H - 150 * S,
               handle=(H - 470 * S) if portrait else H - 70 * S)
    unit = cfg.get("unit", "كم")
    D = dict(W=W, H=H, S=S, BW=BW, BH=BH, wmin=W, colors=theme, stops=stops_out, legs=legs_out,
             T=dict(intro=intro, ov0=ov0, ov=ov, total=total),
             overview=dict(x=(ocx - X0) * R, y=(ocy - Y0) * R, w=ow * R),
             vehicle=vehicle, trail=cfg.get("trail", "solid"), title=cfg.get("title", ""),
             subtitle=cfg.get("subtitle", ""), handle=cfg.get("handle", ""),
             titleFromStart=bool(cfg.get("title_at_start", False)),
             showDistance=bool(cfg.get("show_distance", True)), unit=unit,
             arabicDigits=bool(cfg.get("arabic_digits", True)), L=Lay, fps=int(cfg.get("fps", 30)))
    # wmin is expressed in base px: at the closest zoom the view is exactly W base px wide
    html = (ASSETS / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(D, ensure_ascii=False))
    (work / "scene.html").write_text(html, encoding="utf-8")
    if (work / "fonts").exists(): shutil.rmtree(work / "fonts")
    shutil.copytree(ASSETS / "fonts", work / "fonts")
    json.dump(dict(W=W, H=H, fps=D["fps"], total=total, legs=[[l["t0"], l["t1"]] for l in legs_out], ov0=ov0,
                   km=round(km_before)), open(work / "meta.json", "w"))
    print(f"✅ scene.html · {total:.1f}s · {round(km_before)} km · legs " +
          ", ".join(f"{l['t0']:.1f}–{l['t1']:.1f}s" for l in legs_out))
    return work


# ---------------------------------------------------------------- render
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
    th = 360
    tw = int(th * meta["W"] / meta["H"])
    sheet = Image.new("RGB", (tw * min(6, len(paths)), th * ((len(paths) + 5) // 6)), "black")
    for i, fp in enumerate(paths):
        sheet.paste(Image.open(fp).convert("RGB").resize((tw, th)), ((i % 6) * tw, (i // 6) * th))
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
    if cmd == "find":
        for r in find(" ".join(a[1:])):
            print(f"{r['name']} | {r['name_ar']} | {r['country']} | lat {r['lat']} lon {r['lon']} | pop {r['pop']:,}")
    elif cmd == "build":
        build(a[1], a[2])
    elif cmd == "stills":
        stills(a[1], [float(x) for x in a[2:]])
    elif cmd == "_range":
        _render_range(a[1], int(a[2]), int(a[3]), a[4])
    elif cmd in ("render", "all"):
        audio = a[a.index("--audio") + 1] if "--audio" in a else None
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 2
        if cmd == "all":
            build(a[1], a[2]); render(a[2], a[3], audio, jobs)
        else:
            render(a[1], a[2], audio, jobs)
    else:
        print(__doc__); sys.exit(1)
